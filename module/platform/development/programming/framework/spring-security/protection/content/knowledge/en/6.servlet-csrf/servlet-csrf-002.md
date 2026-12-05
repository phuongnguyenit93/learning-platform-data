# `CsrfTokenRepository` and Its Responsibility for Generating, Saving, and Loading Tokens

In **Spring Security Servlet** CSRF protection, `CsrfTokenRepository` manages **the lifecycle of the server-expected token**: generating a new token, persisting it for verification on subsequent requests, loading the existing token, and removing it when no longer valid. This component does not decide which URLs require protection, nor does it directly compare the token submitted by the client. Those responsibilities belong to `CsrfFilter` and `CsrfTokenRequestHandler`.

This lesson belongs to the **CSRF on Servlet** chapter in the **SPRING_SECURITY_HTTP_PROTECTION** module. The module examines HTTP and browser defense layers such as CSRF, CORS, security headers, CSP, HSTS, the HTTP firewall, and session protection, across both Servlet and Reactive stacks. This lesson specifically uses the **Servlet API** (`HttpServletRequest`, `HttpServletResponse`) to explain `CsrfTokenRepository`; on the Reactive side, the corresponding interface is `ServerCsrfTokenRepository`.

## 1. Scenario: Knowing Which Token Is Valid

Suppose an application has a form for updating a shipping address:

```http
POST /account/shipping-address HTTP/1.1
Host: shop.example
Cookie: JSESSIONID=...
Content-Type: application/x-www-form-urlencoded

city=Hue&_csrf=<token-provided-by-application>
```

When receiving this request, the application cannot merely ask, "Is there a `_csrf` parameter?" The server needs **an expected token value** to compare against. `CsrfTokenRepository` handles that part: where the expected token comes from, where it is kept, how many requests it spans, and when it is cleared.

Visualizing the interaction flow:

```mermaid
sequenceDiagram
    participant B as Browser
    participant F as CsrfFilter
    participant H as CsrfTokenRequestHandler
    participant R as CsrfTokenRepository
    participant A as Controller
    B->>F: GET /account/edit
    F->>R: loadDeferredToken(request, response)
    R-->>F: DeferredCsrfToken
    F->>H: handle(..., Supplier<CsrfToken>)
    F->>A: Forward GET request
    A->>H: View accesses _csrf
    H->>R: Token needed: loadToken or generateToken + saveToken
    R-->>H: Expected CsrfToken
    A-->>B: Form with token
    B->>F: POST /account/shipping-address + token
    F->>R: Load expected token
    F->>H: resolveCsrfTokenValue(...)
    H-->>F: Token received from client
    F->>F: Compare tokens
    alt Match
        F->>A: Forward POST request
        A-->>B: Execute business logic
    else Invalid
        F-->>B: 403 Forbidden
    end
```

The diagram depicts an application rendering a form that accesses `_csrf`. Whether a `GET` request **actually reads and saves a token** depends on whether the token is accessed, because modern Spring Security versions support on-demand token loading.

## 2. The `CsrfTokenRepository` Contract: Three Core Operations

The Servlet interface lives in `org.springframework.security.web.csrf.CsrfTokenRepository`. Abbreviated primary signatures:

```java
public interface CsrfTokenRepository {
    CsrfToken generateToken(HttpServletRequest request);

    void saveToken(
            CsrfToken token,
            HttpServletRequest request,
            HttpServletResponse response);

    CsrfToken loadToken(HttpServletRequest request);

    // Modern Spring Security versions also support
    // loadDeferredToken(request, response) for on-demand loading.
}
```

| Method | Responsibility | Key Point |
| --- | --- | --- |
| `generateToken(request)` | Creates a new `CsrfToken` with an unpredictable value | **Generating** does not mean **saving** |
| `saveToken(token, request, response)` | Persists the token in the appropriate store | Needs the response as well because storage may use `Set-Cookie` |
| `loadToken(request)` | Reads the saved token associated with the request | May return `null` if never saved, cleared, or expired |
| `loadDeferredToken(request, response)` | Provides a `DeferredCsrfToken`, deferring load/generation until needed | An important default mechanism in recent versions |

`CsrfToken` holds three commonly used pieces of information:

```java
String tokenValue = csrfToken.getToken();             // Secret value to verify
String parameterName = csrfToken.getParameterName();  // E.g., "_csrf"
String headerName = csrfToken.getHeaderName();        // E.g., "X-CSRF-TOKEN"
```

The parameter and header names are **token metadata**. They tell the client how to send the token back; the repository itself does not decide which requests need protection and does not verify the client-submitted token.

### How Does `generateToken` Differ from `saveToken`?

An illustrative sequence when storing tokens in the session:

```text
New request without a token:
  loadToken(request)                  -> null
  generateToken(request)              -> CsrfToken A
  saveToken(A, request, response)      -> saves A

Subsequent request in the same session:
  loadToken(request)                  -> CsrfToken A

When explicitly invalidating the token:
  saveToken(null, request, response)   -> clears saved token state
```

Do not call `generateToken` manually on every request and compare against an old client token: doing so creates a different value, causing previously rendered forms to fail. `CsrfFilter` and `DeferredCsrfToken` coordinate loading, generating, and saving tokens according to current state.

## 3. Roles Across Repository, Request Handler, and Filter

The three objects have clear boundaries:

| Component | What It Does | What It Is Not Primarily Responsible For |
| --- | --- | --- |
| `CsrfTokenRepository` | Generates raw token, saves, loads, clears expected token | Choosing which HTTP methods/endpoints to check |
| `CsrfTokenRequestHandler` | Exposes token on the request for views/clients; resolves client-sent token | Managing where the expected token is stored |
| `CsrfFilter` | Identifies requests to check; fetches expected and client tokens; compares and rejects mismatches | Designing token storage |

In a standard setup, `CsrfFilter` uses the repository to prepare the token. It only requires the client to prove a valid token for requests matching the CSRF-protected matcher (by default typically `POST`, `PUT`, `PATCH`, `DELETE`). On mismatch, `CsrfFilter` handles an `AccessDeniedException` and typically returns `403 Forbidden` **before the request reaches the controller**. Do not confuse this with `AuthorizationFilter` permission checks.

A CSRF token is **anti-forgery proof for a request** within a specific threat model—not an access token, not a carrier of user permissions, and not a substitute for authentication/authorization.

## 4. `HttpSessionCsrfTokenRepository`: Storing Tokens in the HTTP Session

`HttpSessionCsrfTokenRepository` is Spring Security Servlet's common default. It stores the server-expected token in the `HttpSession` associated with the request, typically identified to the client via the `JSESSIONID` cookie.

Basic flow:

1. A form is rendered and accesses `_csrf`: the repository reads the token stored in the session.
2. If none exists yet, Spring Security generates a new token and saves it into the session.
3. When the user submits the form, the client sends both the session cookie and the token in the form/header.
4. The repository loads the session's token again; `CsrfFilter` compares it against the token sent by the client.
5. When the session expires or is lost, the old token is no longer in the accessed session; older forms will typically be rejected.

Configuration example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;

@Configuration
class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/login", "/css/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(csrf -> csrf.csrfTokenRepository(
                new HttpSessionCsrfTokenRepository()));

        return http.build();
    }
}
```

Declaring `HttpSessionCsrfTokenRepository` explicitly here highlights the active component; in standard Servlet CSRF setups, Spring Security already selects this repository by default. `formLogin` illustrates an application model using cookie-backed login sessions.

### What Happens If a User Has Two Tabs Open?

If two tabs share the same session and the raw token is still valid, both can submit matching tokens. When the token is cleared or the session changes, a tab holding an older rendered form may send a stale token. This commonly happens after re-logging in, logging out, session timeout, or logging in from another window.

**Session fixation protection** and **CSRF token rotation** are separate aspects. Changing the session ID alone does not indicate whether the CSRF token was rotated. Verify Spring Security's actual token-refresh behavior and your active authentication flow.

### Does Every `GET` Create a Session?

No. With the modern `DeferredCsrfToken` mechanism, `CsrfFilter` can set up token access without **immediately calling** `loadToken` or `generateToken`. If a `GET` request does not need to render or output the token, loading/saving may not occur at all. When a view reads `_csrf.token`, the token value is fetched and, if missing, generated and saved.

This avoids creating unnecessary sessions for read-only pages and endpoints. Conversely, an endpoint intentionally supplying a token to an SPA must **explicitly access the token** to ensure it is materialized.

## 5. `CookieCsrfTokenRepository`: Storing Tokens in a Cookie

`CookieCsrfTokenRepository` is an alternative storage strategy: the server writes the token via `Set-Cookie`, then reads the value from the cookie the browser sends on the next request. Common default names are:

| Attribute | Typical Value |
| --- | --- |
| Cookie | `XSRF-TOKEN` |
| Header sent back by client | `X-XSRF-TOKEN` |
| Form parameter | `_csrf` |
| `HttpOnly` cookie flag | Enabled by default; `withHttpOnlyFalse()` lets JavaScript read the cookie |

Flow with a same-origin SPA:

```mermaid
sequenceDiagram
    participant S as SPA (JavaScript)
    participant B as Browser
    participant F as Spring Security Servlet
    S->>F: GET endpoint providing CSRF token
    F-->>B: Set-Cookie: XSRF-TOKEN=<token>
    S->>B: Read XSRF-TOKEN cookie (if HttpOnly=false)
    B-->>S: Raw token
    S->>F: POST /api/profile; X-XSRF-TOKEN: <token>
    B->>F: XSRF-TOKEN cookie sent per cookie policy
    F->>F: Compare expected token with header token
    F-->>S: Continue processing or 403
```

Unlike the session repository, the expected token here is recovered from **the cookie on the request**, rather than an entry looked up in `HttpSession`. The client must send the token value in a header (or compatible form parameter) **in addition to** the browser automatically sending the cookie.

Do not treat `CookieCsrfTokenRepository` as a drop-in replacement for the session repository across every system. Cookies can be affected by domain/path scope, `SameSite` policy, `Secure`, untrusted subdomains, and XSS. Avoid setting overly broad `Domain` attributes; protect cookie issuance and reading over HTTPS; clearly define which origin owns the token.

### Why Does `withHttpOnlyFalse()` Exist?

Some SPAs need JavaScript to read the `XSRF-TOKEN` cookie to copy its value into the `X-XSRF-TOKEN` header. When a cookie has `HttpOnly=true`, JavaScript cannot read it. Spring Security therefore provides:

```java
CookieCsrfTokenRepository repository =
    CookieCsrfTokenRepository.withHttpOnlyFalse();
```

This setting **does not automatically make tokens valid**. It only allows scripts to access the cookie. If your architecture can issue the token through another secure mechanism without needing JS to read the cookie, keeping `HttpOnly` may be preferable. Either way, XSS must be mitigated: malicious scripts running in the same origin can generally abuse the page's data and privileges.

## 6. Raw Tokens, Masked Tokens, and `CsrfTokenRequestHandler`

In modern Spring Security versions, the default request handler can use **`XorCsrfTokenRequestAttributeHandler`** to expose a randomly masked representation of the token. This mitigates token leakage via BREACH attacks when tokens are reflected in compressed HTTP responses.

Key points:

- The repository manages the **raw token** used for comparison.
- Views rendering forms may receive a **masked token**; the displayed value can vary across responses even while the raw token stays unchanged.
- When the client sends a masked token, the appropriate request handler must decode it before `CsrfFilter` compares.
- An SPA reading the `XSRF-TOKEN` cookie typically obtains the **raw token**; if the handler only expects a masked value, the header may be rejected even though both server and client appear to see the same underlying string.

Therefore, repository and request handler configuration must align with how the client receives and returns the token.

### Sample Configuration for an SPA Sending the Raw Token in a Header

The example below illustrates a deliberate strategy: keep masked-token handling for forms, while reading the raw token from headers sent by an SPA. The APIs belong to Spring Security Servlet 6.x; verify against your exact version when applying.

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.util.function.Supplier;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;
import org.springframework.security.web.csrf.CsrfTokenRequestHandler;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;
import org.springframework.util.StringUtils;

final class SpaCsrfTokenRequestHandler implements CsrfTokenRequestHandler {
    private final CsrfTokenRequestHandler plain =
        new CsrfTokenRequestAttributeHandler();
    private final CsrfTokenRequestHandler xor =
        new XorCsrfTokenRequestAttributeHandler();

    @Override
    public void handle(
            HttpServletRequest request,
            HttpServletResponse response,
            Supplier<CsrfToken> csrfToken) {
        xor.handle(request, response, csrfToken);
        csrfToken.get(); // Eagerly load/generate the token so the cookie is issued when needed.
    }

    @Override
    public String resolveCsrfTokenValue(
            HttpServletRequest request,
            CsrfToken csrfToken) {
        String headerValue = request.getHeader(csrfToken.getHeaderName());
        CsrfTokenRequestHandler handler = StringUtils.hasText(headerValue)
            ? plain
            : xor;
        return handler.resolveCsrfTokenValue(request, csrfToken);
    }
}
```

Wiring the handler into the chain:

```java
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

CookieCsrfTokenRepository repository =
    CookieCsrfTokenRepository.withHttpOnlyFalse();

http.csrf(csrf -> csrf
    .csrfTokenRepository(repository)
    .csrfTokenRequestHandler(new SpaCsrfTokenRequestHandler()));
```

The second snippet sits **inside the `SecurityFilterChain` configuration method that receives `HttpSecurity http`**. If the SPA sends a header, the handler reads the raw value from the header; if a form sends a parameter, the handler uses the masked-token resolver. Ensure the token-issuing endpoint is actually called by the client before any state-changing request.

Do not blindly apply this snippet if your application uses another handler, a framework that injects tokens in its own way, or an incompatible cookie policy. This technique solves **how tokens are exposed and read**, and does not replace origin checks, session management, CORS, or authorization.

## 7. `DeferredCsrfToken`: Passing Through the Filter Doesn't Always Issue a Token

In Spring Security versions supporting lazy loading, the repository can return a `DeferredCsrfToken` via `loadDeferredToken(request, response)`. Typical cases:

| Request | Needs Immediate Token Load/Creation? | Explanation |
| --- | --- | --- |
| `GET /assets/app.js` | Usually no | Not CSRF-checked and does not read the token request attribute |
| `GET /form` with view referencing `_csrf.token` | Yes, when the view reads it | Needs a token representation to embed in the form |
| `POST /profile` | Yes | `CsrfFilter` needs the expected token to verify |
| `GET /csrf` explicitly returning token to SPA | Yes, when the endpoint accesses the token | SPA needs a token before issuing unsafe requests |
| `GET` with an SPA handler eagerly calling `csrfToken.get()` | Yes | Handler forces loading so the token cookie is issued when needed |

**Deferred** does not mean a token lives forever or that the system never creates a session. It simply defers the cost of reading/generating/saving until some processing step actually requires the token. If implementing a custom repository, consider deferred behavior rather than incurring heavy I/O upfront during request preparation.

### Expired, Cleared, or Rotated Tokens

Spring Security includes mechanisms to clear old tokens during authentication/logout flows, typically via `CsrfAuthenticationStrategy` and `CsrfLogoutHandler`. Clearing uses the idea of `saveToken(null, request, response)`, after which a new token is generated the next time one is needed.

Consequences:

1. An SPA may still hold a stale token after login/logout.
2. Session expiration can leave client-side forms holding an invalid token.
3. A new token may not be sent immediately if a response does not access the token due to lazy loading.

Client designs should include an **explicit token fetch or refresh flow** after login/logout, with sensible handling when a session expires. Never work around errors by endlessly retrying a `POST` with an old token.

## 8. Choosing a Repository by Application Model

| Use Case | Typical Fit | Things to Watch |
| --- | --- | --- |
| Server-rendered Web MVC forms with session cookie auth | `HttpSessionCsrfTokenRepository` | Hidden field/header, session cookie, and session timeout |
| SPA reading CSRF token from a cookie | `CookieCsrfTokenRepository` with matching request handler | `HttpOnly`, raw/masked header, XSS, cookie scope, token refresh |
| SPA issued a token via a dedicated server endpoint | Session or repository depending on architecture | Endpoint must expose current token; protect origin and session |
| API accepting only bearer tokens explicitly placed in `Authorization` | Assess threat model before deciding CSRF needs | If auto-sent cookies are still used for auth, CSRF risk remains |
| Third-party webhooks | Usually cannot provide the web app's CSRF token | Endpoint-specific exemption plus signature/source verification |
| Multi-instance systems | Repository with appropriate state sharing/storage | Session replication, sticky sessions, or compatible cookie architecture |

`SessionCreationPolicy.STATELESS` does not automatically make every authentication type immune to CSRF: if the browser still auto-sends a cookie used as credentials, the risk still needs evaluation. Conversely, do not enable or disable CSRF based solely on the label "REST API".

### Servlet vs. Reactive

`CsrfTokenRepository` here operates on `HttpServletRequest`/`HttpServletResponse`. In WebFlux, the counterpart is `ServerCsrfTokenRepository` using reactive types, and the main filter is `CsrfWebFilter`. Do not plug a Servlet implementation directly into `ServerHttpSecurity`; the two models have different contracts.

## 9. When Should You Write a Custom `CsrfTokenRepository`?

Consider a custom repository only when the default implementations do not fit real requirements—for example, when the system must store tokens in a centralized session store, manage specialized lifecycles, or synchronize tokens across instances under an analyzed architecture.

An implementation must preserve these properties:

- **Unpredictability:** tokens must be generated using a cryptographically secure random source; never use usernames, timestamps, order IDs, or guessable strings.
- **Proper context binding:** loading must bind to the exact session/browser/protected subject per your chosen model; one user's token must never validate for another user.
- **Consistent lifecycle:** `generateToken` creates, `saveToken` writes or deletes, `loadToken` reads; TTL, logout, invalidation, and race conditions must be accounted for.
- **Concurrency safety:** multiple tabs or concurrent requests must not arbitrarily corrupt or overwrite token state.
- **Data protection:** never place tokens in URLs, access logs, analytics, or error messages; prevent leakage through caches or public responses.
- **Performance:** avoid slowing down every `GET` with repository lookups when no token is needed; consider `loadDeferredToken`.

Example of a delegating implementation, useful for seeing the exact interface boundary before swapping the token store:

```java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRepository;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;

public final class DelegatingCsrfTokenRepository
        implements CsrfTokenRepository {

    private final CsrfTokenRepository delegate =
        new HttpSessionCsrfTokenRepository();

    @Override
    public CsrfToken generateToken(HttpServletRequest request) {
        return delegate.generateToken(request);
    }

    @Override
    public void saveToken(
            CsrfToken token,
            HttpServletRequest request,
            HttpServletResponse response) {
        delegate.saveToken(token, request, response);
    }

    @Override
    public CsrfToken loadToken(HttpServletRequest request) {
        return delegate.loadToken(request);
    }
}
```

This class **adds no new security capabilities**; it illustrates the exact three methods to implement. In practice, if wrapping a repository, also inspect and test `loadDeferredToken(...)` behavior because the lazy-loading path can affect store access frequency or when a session is created.

Never write a repository that stores a single application-wide token in a static variable: sharing one token across all users defeats binding tokens to the proper context.

## 10. Testing the Lifecycle with `spring-test`

Repository-layer tests should verify **create, save, load, and delete state**, distinct from end-to-end request tests through `CsrfFilter`. JUnit 5 example using `MockHttpServletRequest` and `MockHttpServletResponse`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.HttpSessionCsrfTokenRepository;

import static org.junit.jupiter.api.Assertions.*;

class SessionCsrfTokenRepositoryTest {

    @Test
    void createSaveLoadAndDeleteToken() {
        HttpSessionCsrfTokenRepository repository =
            new HttpSessionCsrfTokenRepository();
        MockHttpServletRequest request =
            new MockHttpServletRequest();
        MockHttpServletResponse response =
            new MockHttpServletResponse();

        assertNull(repository.loadToken(request));

        CsrfToken generated = repository.generateToken(request);
        assertNotNull(generated.getToken());
        assertNull(repository.loadToken(request)); // generated but not saved yet

        repository.saveToken(generated, request, response);
        CsrfToken loaded = repository.loadToken(request);
        assertNotNull(loaded);
        assertEquals(generated.getToken(), loaded.getToken());

        repository.saveToken(null, request, response);
        assertNull(repository.loadToken(request));
    }
}
```

This tests the repository lifecycle within **the same simulated request/session**. To test tokens working across two real requests, preserve the session between requests in an integration test.

### Testing the Cookie Repository: Response Sets Cookie, Next Request Sends It Back

```java
import jakarta.servlet.http.Cookie;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;
import org.springframework.security.web.csrf.CsrfToken;

import static org.junit.jupiter.api.Assertions.*;

class CookieCsrfTokenRepositoryTest {

    @Test
    void writeCookieAndReadItOnNextRequest() {
        CookieCsrfTokenRepository repository =
            CookieCsrfTokenRepository.withHttpOnlyFalse();
        MockHttpServletRequest firstRequest =
            new MockHttpServletRequest();
        MockHttpServletResponse firstResponse =
            new MockHttpServletResponse();

        CsrfToken token = repository.generateToken(firstRequest);
        repository.saveToken(token, firstRequest, firstResponse);

        String setCookie = firstResponse.getHeader("Set-Cookie");
        assertNotNull(setCookie);
        assertTrue(setCookie.startsWith("XSRF-TOKEN="));

        MockHttpServletRequest secondRequest =
            new MockHttpServletRequest();
        secondRequest.setCookies(
            new Cookie("XSRF-TOKEN", token.getToken()));
        CsrfToken loaded = repository.loadToken(secondRequest);

        assertNotNull(loaded);
        assertEquals(token.getToken(), loaded.getToken());

        MockHttpServletResponse deleteResponse =
            new MockHttpServletResponse();
        repository.saveToken(null, secondRequest, deleteResponse);
        String deletion = deleteResponse.getHeader("Set-Cookie");
        assertNotNull(deletion);
        assertTrue(deletion.contains("Max-Age=0"));
    }
}
```

In a cookie-based repository, `saveToken(null, ...)` typically emits an **expired cookie** on the response so the browser deletes it before the next request; it cannot remove a cookie already sitting in the **current request**. Therefore, do not assert `loadToken(secondRequest) == null` right after deletion to conclude it failed.

### Testing the Full Filter Chain with MockMvc

When verifying whether a `POST` request is blocked or accepted, use `spring-security-test` and `MockMvc`:

```java
import static org.springframework.security.test.web.servlet
    .request.SecurityMockMvcRequestPostProcessors.csrf;

// Illustrative calls inside a test with MockMvc configured with Spring Security:
mockMvc.perform(post("/profile"))               // missing token
    .andExpect(status().isForbidden());

mockMvc.perform(post("/profile").with(csrf()))    // valid token
    .andExpect(status().isOk());

mockMvc.perform(post("/profile")
    .with(csrf().useInvalidToken()))               // invalid token
    .andExpect(status().isForbidden());
```

This MockMvc snippet is **illustrative**, assuming `/profile` exists, the user is authenticated/authorized, and the controller returns `200` on success. In an actual test file, add imports, MockMvc configuration, and an appropriate test user. The `.with(csrf())` post-processor supplies an appropriate value to test the filter path; it **does not** replace cookie/session round-trip tests when you need to verify exactly how the repository stores and restores tokens.

## 11. Diagnosing Repository-Related Errors

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| Freshly loaded form submits `POST` and gets `403` | Form omitted token, token was not exposed, or handler reads wrong field name | Inspect rendered HTML, request parameters/headers, and handler |
| Valid token sent, yet `403` occurs after some time | Session timeout, lost session cookie, stale token | Compare session between render and submit; check login/logout timing |
| SPA lacks `XSRF-TOKEN` cookie after `GET` | Token still deferred, response did not force loading, or wrong cookie scope | Check where `csrfToken.get()` is called and inspect `Set-Cookie` header |
| SPA has matching cookie and header yet gets `403` | Handler expects masked token while SPA sends raw token | Check `CsrfTokenRequestHandler` and Spring Security version |
| Token cleared yet browser still sends old cookie on same request | Cookie deletion applies to response/subsequent requests | Check `Set-Cookie` with `Max-Age=0` and the next request |
| Multi-instance app fails only when switching nodes | Inconsistent session storage or differing cookie settings | Check session sharing, routing, and cookie scope |
| `POST` with valid token still returns `403` | Likely rejected by authorization filter or another layer | Check whether the exception originates from `CsrfFilter` or a downstream filter |

A practical investigation checklist:

1. Identify **which `SecurityFilterChain` matches** and what CSRF config it has.
2. Identify **which repository** is active; do not confuse session tokens with cookie tokens.
3. Check whether and where the initial request created/exposed a token.
4. Inspect the session cookie, CSRF cookie, HTTP headers, or form parameters **without writing sensitive token values to shared logs**.
5. Verify the request handler and raw/masked token handling.
6. If the token is still rejected, check when the session expired or the token was cleared; only then investigate permissions and other HTTP filters.

**Never disable CSRF globally just to make a `403` on POST go away.** A web app using session cookies can still be tricked by another website into having the browser send credentialed requests. CORS, CSP, HSTS, security headers, the HTTP firewall, and session protection add complementary barriers, not replacements for proper token management.

## 12. Common Design Mistakes

| Pitfall | Why It Is Wrong | Better Approach |
| --- | --- | --- |
| Generating a token on every render without saving it | Returned token has no saved expected value to compare against | Use a repository and Spring Security's managed load/save path |
| Using a single static token shared by everyone | No longer bound to a user/session context | Use unpredictable tokens with isolated lifecycle management |
| Thinking the `XSRF-TOKEN` cookie alone is enough | Browser sends cookies automatically; an explicit client-supplied value is also needed | Send a matching header or form parameter for the request handler |
| Mixing masked and raw tokens | Header/form looks populated yet fails decoding | Pair the right handler with how the client receives/sends tokens |
| Putting the token in the query string | Easily leaks via URLs, browser history, logs, or `Referer` | Pass tokens via hidden form fields or HTTP headers |
| Assuming `permitAll()` bypasses CSRF | Authorization does not govern repository token verification | Keep CSRF for unsafe requests, including login where appropriate |
| Testing only `.with(csrf())` and concluding cookies work | That tests the filter, not cookie persistence/loading | Add tests verifying `Set-Cookie` and the follow-up request |

## 13. Self-Check Questions

1. Why cannot `generateToken()` replace the `saveToken()` and `loadToken()` pair?
2. When using `HttpSessionCsrfTokenRepository`, what happens if the client sends a valid token from an old session while the `JSESSIONID` cookie has changed?
3. Where does `CookieCsrfTokenRepository` read the expected token from, and why must the client still send a header or form parameter?
4. How does `DeferredCsrfToken` change when a session or cookie is created during a `GET` request that does not use `_csrf`?
5. For an SPA sending the raw token in the `X-XSRF-TOKEN` header, why must you pay attention to `CsrfTokenRequestHandler`?
6. How can you test the difference between a repository error, a request handler error, and a `403` from authorization?

**Remember:** `CsrfTokenRepository` is responsible for **generating, saving, loading, and clearing the expected token**. `CsrfTokenRequestHandler` decides how the token is exposed to the client and how the client-submitted token is read; `CsrfFilter` enforces the check and rejects invalid requests. When diagnosing Servlet CSRF errors, verify all three layers alongside the session/cookie lifecycle—especially in SPAs and after login/logout.
