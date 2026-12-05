# Checking Secure, HttpOnly, SameSite, Path, and Domain on Set-Cookie

Spring Session sends the session ID to the client via a cookie or another resolver mechanism. For Servlet applications using cookies, the response typically includes a `Set-Cookie` header so the browser stores the session ID. The `Secure`, `HttpOnly`, `SameSite`, `Path`, and `Domain` attributes determine whether the browser accepts the cookie, which requests carry the cookie, and which hosts/paths share it.

You cannot inspect a configuration bean alone and conclude that cookies are secure. What must be verified is the actual `Set-Cookie` header after the request has passed through `SessionRepositoryFilter`, Spring Security, the servlet container, and any reverse proxy. A valid configuration in the application context can still be overridden by another resolver, another filter, or a proxy. This lesson guides you through designing cookies for Spring Session, reading each attribute accurately, writing integration tests with MockMvc, and verifying real browser behavior.

## 1. Set-Cookie in the Spring Session lifecycle

In a Servlet application, Spring Session typically replaces the container's `HttpSession` storage with a `SessionRepository`. `SessionRepositoryFilter` wraps the request/response, reads the session ID through `HttpSessionIdResolver`, and saves the session to a repository such as Redis or JDBC.

When a new session must be created or a new ID is issued, the resolver writes the cookie to the response. The browser receives `Set-Cookie` and automatically sends the cookie on subsequent requests according to its attributes.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant P as Reverse Proxy
    participant F as SessionRepositoryFilter
    participant R as SessionRepository
    B->>P: HTTPS request
    P->>F: Forward request
    F->>R: Find or create session
    R-->>F: Session
    F->>F: Controller updates session
    F->>R: Save session
    F->>B: Set-Cookie: SESSION=...
    B->>P: Next request + Cookie
    P->>F: Forward Cookie
    F->>R: Find session by ID
    R-->>F: Stored session
~~~

The `Set-Cookie` header is the first piece of evidence to verify that a cookie is issued. However, it does not yet prove the browser will store or send the cookie properly. Browsers also enforce rules for `Secure`, `SameSite`, `Domain`, `Path`, prefixes, and privacy cookie policies.

In a multi-instance system, all nodes must agree on the cookie name and cookie attributes. One node issuing a cookie named `SESSION` while another only reads `APPSESSION` will make sessions appear to vanish randomly as the load balancer routes requests.

## 2. Configuring DefaultCookieSerializer

Spring Session Servlet provides `CookieHttpSessionIdResolver` and `DefaultCookieSerializer`. The resolver reads the session ID from request cookies and writes the ID to the response. The serializer controls the cookie name along with the emitted attributes.

Example host-only cookie configuration for a production HTTPS application:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.session.web.http.CookieSerializer;
import org.springframework.session.web.http.DefaultCookieSerializer;

@Configuration
public class SessionCookieConfiguration {

    @Bean
    CookieSerializer cookieSerializer() {
        DefaultCookieSerializer serializer =
                new DefaultCookieSerializer();

        serializer.setCookieName("__Host-SESSION");
        serializer.setCookiePath("/");
        serializer.setUseSecureCookie(true);
        serializer.setUseHttpOnlyCookie(true);
        serializer.setSameSite("Lax");

        // Do not set Domain: the browser creates a host-only cookie.
        return serializer;
    }
}
~~~

The configuration above assumes the application issues session cookies only for HTTPS environments. The `__Host-` cookie prefix has mandatory requirements: it must have `Secure`, `Path=/`, and must not have `Domain`. If the application needs to share session cookies across subdomains, do not use the `__Host-` prefix; carefully re-evaluate the trust boundary of those subdomains.

The `CookieSerializer` bean must actually be used by the Spring Session resolver. If the application declares its own `HttpSessionIdResolver` or configures multiple resolvers, verify which bean is active. Do not assume an arbitrary serializer bean automatically affects every cookie in the application.

The `DefaultCookieSerializer` API may vary across Spring Session versions. If `setSameSite` or another property does not exist in your current dependency, check the documentation for your exact version instead of constructing a parallel header manually in a controller.

## 3. Meaning of Secure

`Secure` instructs the browser to send the cookie only over a secure connection, normally HTTPS. If a session cookie lacks `Secure`, the browser can send it in plain HTTP requests to a matching host/path, increasing the risk of exposing the session ID on the network.

Sample header:

~~~http
Set-Cookie: __Host-SESSION=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

For production applications:

- Enable `Secure` on the session cookie.
- Use HTTPS for the entire login flow and all requests carrying a session.
- Do not issue session cookies from HTTP endpoints.
- Verify the TLS certificate and hostname.
- Do not downgrade to HTTP when TLS fails.
- If TLS terminates at a proxy, verify forwarded-header configuration and how the serializer determines `Secure`.

`DefaultCookieSerializer` can infer `Secure` from the request state if not explicitly configured. When TLS terminates at ingress, the application may receive internal requests over HTTP, and `request.isSecure()` returns `false` if forwarded headers are not processed. For production session cookies, setting `Secure=true` explicitly is usually easier to verify.

`Secure` only protects cookie transmission over the transport layer. It does not stop XSS from making requests that automatically carry the cookie, does not hide cookies from application logs, and does not encrypt session data in Redis/JDBC.

## 4. Meaning of HttpOnly

`HttpOnly` prevents JavaScript from reading the cookie via `document.cookie`. This is an important attribute for session IDs because JavaScript does not need to know the ID value for the browser to attach the cookie automatically on matching requests.

Example:

~~~http
Set-Cookie: SESSION=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

When `HttpOnly` is enabled:

- `document.cookie` does not expose the session cookie.
- The browser still sends the cookie automatically according to `Domain`, `Path`, `Secure`, and `SameSite`.
- JavaScript can still send requests to the application via `fetch`; the browser may attach the cookie.
- XSS can still perform actions with the user's privileges even without reading the ID.

Therefore, `HttpOnly` does not replace XSS defenses or CSRF protection. The application still needs output encoding, a proper Content Security Policy, third-party script controls, server-side authorization, and CSRF tokens when authenticating via cookies.

Do not disable `HttpOnly` just so frontend code can read the session ID and put it into a header. If the frontend calls same-origin APIs, the browser sends the cookie automatically without JavaScript needing access to its value.

## 5. Meaning of SameSite

`SameSite` restricts when browsers send cookies in cross-site contexts. It acts as a layer that reduces CSRF risk, but the choice must align with login redirects, SSO, iframes, and external integrations.

| Value | High-level behavior | Considerations |
|---|---|---|
| `Strict` | Restricts cookies in cross-site navigations/requests | Suitable when the application does not need return flows from other sites |
| `Lax` | Allows certain safe top-level navigations while restricting many cross-site requests | Common starting point for web applications |
| `None` | Allows cookies in cross-site contexts per browser policy | Use only when SSO/iframes or cross-site flows genuinely require it |

`SameSite=Lax` is usually more compatible than `Strict` with flows where users return from an external website. However, callbacks may use POST or iframes, so real-world testing is still required. `SameSite=None` requires `Secure` in modern browsers. Issuing `None` without `Secure` can cause browsers to reject the cookie.

`SameSite` operates on the browser's concept of a "site", which is not identical to an "origin". Two subdomains can be considered same-site in certain cases while still being different origins. CORS and `SameSite` solve different problems.

Configuration:

~~~java
serializer.setSameSite("Lax");
~~~

Do not disable CSRF just because you set `SameSite=Lax` or `Strict`. `SameSite` is defense-in-depth; keep CSRF protection on state-changing requests whenever the browser sends authentication cookies automatically.

## 6. Meaning of Path

`Path` defines the request paths for which the browser sends the cookie. For example:

- `Path=/` sends the cookie to every matching path on the host.
- `Path=/app` sends the cookie to `/app` and subpaths according to cookie path-matching rules.
- `Path=/admin` restricts the cookie to the corresponding path prefix.

Sample header:

~~~http
Set-Cookie: SESSION=<redacted>; Path=/app; Secure; HttpOnly; SameSite=Lax
~~~

If the application sets a context path of `/portal` and wants the cookie scoped to that area, you can configure `Path` accordingly after testing how it is deployed. With the `__Host-` cookie prefix, `Path=/` is mandatory.

`Path` is not a reliable security boundary between applications on the same host. Do not rely on `Path` to fully isolate two applications with different trust levels on the same domain. If strong isolation is needed, use separate hosts or separate authentication mechanisms.

For applications using a session across the entire site, `Path=/` is usually the simplest and easiest to test. Do not set `Path` so narrowly that login callbacks, logout, or API endpoints stop receiving the cookie.

## 7. Meaning of Domain

`Domain` determines which hosts can receive the cookie. If you omit the `Domain` attribute, the browser creates a host-only cookie: the cookie is sent only to the exact host that issued it.

For example, a host-only cookie issued by `app.example.com` is not automatically sent to `admin.example.com`. If `Domain=example.com` is configured, the cookie can be sent to matching subdomains.

| Configuration | Scope |
|---|---|
| No `Domain` | Host-only cookie |
| `Domain=app.example.com` | Domain cookie scoped to that host/domain per browser rules |
| `Domain=example.com` | Can be shared across matching subdomains |
| Overly broad `Domain` | Increases the surface where the cookie can be sent/overwritten |

If you do not need to share sessions across subdomains, omitting `Domain` is the better choice. A less secure or compromised subdomain increases risk when cookies are shared at the parent domain.

`DefaultCookieSerializer` supports static domain names or patterns in corresponding versions. Use a domain pattern only when there is a concrete multi-tenant/subdomain requirement and you have tested how the regex selects the domain. Never use a regex so permissive that an untrusted `Host` header could cause cookies to be issued for an unintended domain.

The `__Host-` cookie prefix cannot be combined with `Domain`. If you need `Domain=example.com` or cross-subdomain sharing, use a different cookie name and evaluate the risk of widening the scope.

## 8. The `__Host-` and `__Secure-` cookie prefixes

Modern browsers support cookie prefix conventions:

| Prefix | Essential requirements |
|---|---|
| `__Secure-` | Cookie must have `Secure` |
| `__Host-` | Must have `Secure`, `Path=/`, and no `Domain` |

Using `__Host-SESSION` strengthens host-only cookie guarantees. Browsers reject a cookie with this prefix if any required condition is missing.

Valid example:

~~~http
Set-Cookie: __Host-SESSION=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Invalid example with the `__Host-` prefix:

~~~http
Set-Cookie: __Host-SESSION=<redacted>; Domain=example.com; Path=/; Secure
~~~

The second example includes `Domain`, so browsers must reject the cookie under prefix rules. Merely naming a cookie starting with `__Host-` does not create protection by itself; the header must satisfy all requirements.

If using the `__Secure-` prefix, you must still verify `Domain` and `Path` yourself. This prefix only enforces `Secure`; it does not require host-only or `Path=/`.

## 9. Configuring host-only cookies vs. subdomain-shared cookies

For a single-host application, configure without setting `Domain`:

~~~java
DefaultCookieSerializer serializer =
        new DefaultCookieSerializer();

serializer.setCookieName("SESSION");
serializer.setCookiePath("/");
serializer.setUseSecureCookie(true);
serializer.setUseHttpOnlyCookie(true);
serializer.setSameSite("Lax");
// Do not call setDomainName.
~~~

In this case, the `Set-Cookie` header must not contain a `Domain` attribute. This should be tested directly.

If sharing between `app.example.com` and `api.example.com` is required, you can configure the parent domain after assessing the risk:

~~~java
serializer.setCookieName("APPSESSION");
serializer.setCookiePath("/");
serializer.setDomainName("example.com");
serializer.setUseSecureCookie(true);
serializer.setUseHttpOnlyCookie(true);
serializer.setSameSite("Lax");
~~~

Do not combine this `Domain` configuration with the `__Host-` prefix. Additionally, the subdomains must share the same trust level, HTTPS policy, and session repository understanding. If the applications use different session stores or different serializers, sharing a cookie ID is not enough to share a session successfully.

## 10. Cookie configuration in Spring Boot and reverse proxies

When TLS terminates at a load balancer/ingress, the application may receive plain HTTP requests from the proxy. Spring Boot must be configured to process forwarded headers properly when the application needs to know the external scheme/host.

Example:

~~~yaml
server:
  forward-headers-strategy: framework
~~~

Depending on the Spring Boot version and servlet container, you can use `framework`, `native`, or `none`. Choose one mechanism and avoid processing forwarded headers multiple times.

Only trust forwarded headers from controlled proxies:

- The proxy must strip client-supplied `Forwarded`/`X-Forwarded-*` headers.
- The proxy itself sets the accurate scheme, host, and port values.
- The application must not accept direct traffic from untrusted sources if it trusts those headers.
- Do not expose backend ports directly to the Internet just for convenience.
- Test requests through the real ingress.

With `Secure` hardcoded to `true`, inferring the scheme no longer determines the cookie's `Secure` attribute. Still, forwarded headers affect redirects, absolute URLs, and other logic. Never treat client-sent `X-Forwarded-Proto` as proof of HTTPS.

## 11. Verifying actual Set-Cookie headers with MockMvc

MockMvc can inspect the response after a request passes through Spring MVC and the filter chain. For the test to be meaningful, the real `SessionRepositoryFilter` must be enabled in the test context and you must call an endpoint that genuinely creates a session.

Example test endpoint:

~~~java
@RestController
class SessionProbeController {

    @GetMapping("/test/session")
    String createSession(HttpServletRequest request) {
        HttpSession session = request.getSession(true);
        session.setAttribute("test.marker", "created");
        return "ok";
    }
}
~~~

Integration test:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class SessionCookieIntegrationTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void emitsProtectedHostOnlySessionCookie() throws Exception {
        MvcResult result = mockMvc.perform(
                get("/test/session").secure(true)
            )
            .andExpect(status().isOk())
            .andReturn();

        Collection<String> setCookies =
                result.getResponse().getHeaders(HttpHeaders.SET_COOKIE);

        String cookie = setCookies.stream()
            .filter(value -> value.startsWith("__Host-SESSION="))
            .findFirst()
            .orElseThrow();

        String normalized = cookie.toLowerCase(Locale.ROOT);

        assertThat(normalized).contains("; path=/");
        assertThat(normalized).contains("; secure");
        assertThat(normalized).contains("; httponly");
        assertThat(normalized).contains("; samesite=lax");
        assertThat(normalized).doesNotContain("; domain=");
    }
}
~~~

This test assumes the application configured `CookieSerializer` as in the example and has AssertJ and the necessary static imports. The endpoint is for the test profile only and does not need to be shipped to production.

Retrieve all `Set-Cookie` values using `getHeaders`. Do not use `getHeader` when a response might contain multiple cookies. Never join multiple `Set-Cookie` headers into one string and split by commas, because the `Expires` attribute can contain commas.

Never print cookie values to the console or test reports. When an assertion fails, avoid letting the framework dump entire sensitive headers.

## 12. Verifying Secure when the request is marked HTTPS

MockMvc can simulate a secure request:

~~~java
mockMvc.perform(get("/test/session").secure(true))
       .andExpect(status().isOk());
~~~

This checks how the application responds to the request state supplied by MockMvc. It does not test the TLS handshake, certificates, ingress, or a real browser.

If `CookieSerializer` sets `useSecureCookie=true`, the cookie must include `Secure` even when tested via a mock request. If the application relies on `request.isSecure()`, add tests for both `secure=false` and `secure=true` to confirm the desired behavior.

Do not treat `secure(true)` in MockMvc as proof that the production reverse proxy is properly configured. You need an integration test through staging ingress to verify TLS termination and forwarded headers.

## 13. Verifying HttpOnly and SameSite

MockMvc does not execute JavaScript or fully emulate browser cookie policies. It only allows inspecting emitted headers.

For `HttpOnly`, check that the header contains the attribute:

~~~java
assertThat(normalized).contains("; httponly");
~~~

For `SameSite`, check the value case-insensitively:

~~~java
assertThat(normalized).contains("; samesite=lax");
~~~

Test different configurations per profile or flow:

- `Lax` for typical web applications.
- `Strict` for applications that do not need cross-site navigation.
- `None` for clearly defined cross-site flows, always paired with `Secure`.

Do not just assert configuration properties. Tests must read `Set-Cookie` from an actual response to detect an unused serializer, another resolver writing the cookie, or a proxy modifying headers.

## 14. Verifying Path and Domain

For `Path`, assertions must confirm the exact value:

~~~java
assertThat(normalized).contains("; path=/");
~~~

If the application requires `Path=/portal`, assert `Path=/portal` specifically and verify that browsers send the cookie to all necessary endpoints.

For host-only cookies, confirm `Domain` is absent:

~~~java
assertThat(normalized).doesNotContain("; domain=");
~~~

For domain cookies, confirm the exact value:

~~~java
assertThat(normalized).contains("; domain=example.com");
~~~

Do not use an assertion that simply searches for `example.com` anywhere, because that string might appear inside the cookie value or another attribute. Check attribute boundaries and the cookie name first.

Host-only and domain cookie tests should use separate configurations. Never use the `__Host-` cookie prefix for tests that include `Domain`. When testing domains on `localhost`, browsers can apply rules different from normal DNS domains; use a test hostname such as `app.example.test` in a controlled environment.

## 15. Handling multiple Set-Cookie headers in the same response

A response can include multiple `Set-Cookie` headers: the session cookie, remember-me cookie, CSRF cookie, or cookies from other components. Never assume there is only a single header.

Example of selecting the right cookie:

~~~java
Collection<String> headers =
        response.getHeaders(HttpHeaders.SET_COOKIE);

String sessionCookie = headers.stream()
    .filter(value -> value.startsWith("SESSION="))
    .findFirst()
    .orElseThrow();
~~~

The cookie name must match the application's `CookieSerializer` configuration. If you rename the cookie, update tests, logout, and related clients together.

Do not merge `Set-Cookie` values into a single comma-separated header. Under HTTP handling rules, `Set-Cookie` headers must remain separate values; commas inside `Expires` can break naive parsers.

## 16. Checking cookies on logout or invalidation

Logout must revoke the session in the repository and make the browser expire the cookie. Clearing the cookie on the client alone does not revoke a copied session ID.

When deleting the cookie, the name, `Path`, and `Domain` must match the original cookie. For a host-only cookie, the deletion response must also omit `Domain`. For a `__Host-` prefix cookie, keep `Secure` and `Path=/`.

Example logout configuration:

~~~java
http.logout(logout -> logout
    .invalidateHttpSession(true)
    .clearAuthentication(true)
    .deleteCookies("__Host-SESSION")
);
~~~

Depending on the Spring Session integration, the resolver may emit an expired cookie when the session is invalidated. Tests must inspect the actual response rather than only checking the logout configuration.

Conditions to verify:

- The session has been deleted or invalidated in the repository.
- The response emits `Set-Cookie` for the matching cookie name.
- The cookie has `Max-Age=0` or an `Expires` date in the past depending on how the serializer/container implements it.
- `Path` and `Domain` match the original cookie.
- `Secure`/`HttpOnly`/`SameSite` match policy.
- Resending the old cookie does not restore the revoked session.

When using Spring Security CSRF, logout is normally a POST and requires a valid CSRF token. Do not change logout to GET just to simplify tests.

## 17. Checking cookies after session fixation protection

After login, Spring Security can rotate the session ID to defend against session fixation. The response must issue the new ID in a cookie with the same protective attributes.

Tests should:

1. Create a session before login.
2. Record the initial cookie in a test variable without printing its value.
3. Perform a successful login.
4. Extract the new `Set-Cookie`.
5. Confirm the session ID changed according to the active mechanism.
6. Confirm `Secure`, `HttpOnly`, `SameSite`, `Path`, and `Domain` remain correct.
7. Send the next request using the new cookie.
8. Confirm the old cookie is no longer accepted.

Do not compare the entire raw cookie header if the value is encoded or formatting validly changes across versions. Split cookie name/value from attributes, and compare ID values only in test memory.

## 18. Verifying cookies in a real browser

MockMvc verifies that the server emits headers. Browser E2E verifies whether the browser accepts and sends cookies under real rules.

With Playwright, you can inspect cookie metadata without printing the value:

~~~javascript
const cookies = await page.context().cookies("https://app.example.test");
const session = cookies.find(c => c.name === "__Host-SESSION");

expect(session).toBeDefined();
expect(session.secure).toBe(true);
expect(session.httpOnly).toBe(true);
expect(session.sameSite).toBe("Lax");
expect(session.path).toBe("/");
expect(session.domain).toBe("app.example.test");
~~~

Browser APIs may represent a host-only domain using the cookie's hostname. Cross-check both the `Set-Cookie` header and browser cookie metadata to confirm whether `Domain` was actually emitted.

Scenarios to verify in a browser:

- `Secure` cookies are not sent over HTTP.
- `HttpOnly` cookies do not appear in `document.cookie`.
- `SameSite=Lax` during cross-site top-level navigation.
- `SameSite=Strict` when returning from an external site.
- `SameSite=None` only works when `Secure` and accepted by the browser.
- Host-only cookies are not sent to another subdomain.
- Domain cookies are sent to matching subdomains.
- `Path` restricts requests according to cookie path-matching.
- Logout removes the cookie from browser storage.
- `__Host-` prefix cookies are rejected if any required condition is missing.

Run browser automation in a test environment with simulated domains and valid TLS. Never use production session cookies for testing.

## 19. SameSite and CSRF: testing by user flow

If the application uses session cookies, browsers can attach cookies automatically when sending requests. Test CSRF according to the actual flows:

| Flow | What to confirm |
|---|---|
| Same-site form POST | Valid CSRF token is accepted |
| Cross-site form POST | Request without a valid CSRF token is rejected |
| Top-level GET navigation from another site | Behavior aligns with `SameSite=Lax` |
| SSO callback GET | Cookie is sent as designed |
| SSO callback POST | `SameSite` policy and state validation work |
| Cross-site iframe | If needed, `SameSite=None; Secure` and browser policy are tested |
| Cross-origin API fetch | CORS, credentials, and CSRF are verified separately |

CORS does not replace CSRF. CORS primarily governs whether JavaScript can read cross-origin responses; it is not a mechanism for revoking cookies or confirming user intent.

Do not disable CSRF just because `SameSite=Strict` is set. Whenever browsers automatically attach authentication cookies, retain appropriate CSRF defenses.

## 20. Checking cookies through a reverse proxy and ingress

Proxies can add, strip, or overwrite response headers. Therefore, testing directly with MockMvc is insufficient if production has an ingress, gateway, CDN, or WAF.

A staging test should:

1. Send an HTTPS request through the ingress to a session-creating endpoint.
2. Capture the `Set-Cookie` header in a test harness with redaction.
3. Verify `Secure`, `HttpOnly`, `SameSite`, `Path`, and `Domain`.
4. Verify the proxy did not strip or add unintended attributes.
5. Send the next request through the ingress with the cookie.
6. Confirm the application loads the right session.
7. Hit a public HTTP endpoint and confirm no session cookie is issued over HTTP.
8. Verify spoofed forwarded headers are stripped by the proxy.
9. Verify the logout response clears the exact cookie.

Never log raw `Set-Cookie` headers in CI or staging pipelines. You can log PASS/FAIL assertion status and non-sensitive attributes, while masking the ID value.

## 21. Common pitfalls when testing Set-Cookie

| Symptom | Possible cause | How to diagnose |
|---|---|---|
| Cookie missing `Secure` in production | App receives internal HTTP requests or serializer lacks explicit config | Check `Secure` config and ingress |
| Cookie missing `HttpOnly` | Different resolver/serializer is in use | Inspect active beans and actual headers |
| Browser drops `SameSite=None` cookie | Missing `Secure` or browser policy | Inspect header and browser console |
| SSO callback has no session | `SameSite` too strict or callback uses POST | Test the actual SSO flow |
| Cookie not sent to API path | `Path` too narrow | Check `Path` and request URL |
| Cookie shared unintentionally | Broad `Domain` configured | Omit `Domain` or narrow scope |
| `__Host-` cookie rejected | Has `Domain`, missing `Secure`, or `Path` not `/` | Check all three conditions |
| Logout does not delete cookie | Mismatched name, `Path`, or `Domain` | Compare initial `Set-Cookie` with expiration header |
| Test sees only one cookie | Used `getHeader` instead of `getHeaders` | Read all `Set-Cookie` values |
| Test passes but browser does not store cookie | MockMvc does not simulate browser policies | Add browser E2E tests |
| Cookie altered in production | Proxy/gateway rewrites response headers | Test through ingress |
| Test report exposes session ID | Assertion failure prints full header | Redact cookie values and logs |

## 22. Minimum testing matrix

Before release, include the following checks:

| Attribute | MockMvc/Integration | Browser E2E | Pass criteria |
|---|---|---|---|
| `Secure` | Check `Set-Cookie` contains `Secure` | Cookie not sent over HTTP | `Secure` present in production |
| `HttpOnly` | Check header | Unreadable via `document.cookie` | `HttpOnly` present |
| `SameSite` | Check header value | Cross-site flows match policy | Matches chosen `Lax`/`Strict`/`None` |
| `Path` | Check exact `Path` | Cookie sent only on path-match | Neither too broad nor too narrow |
| `Domain` | Check presence/absence of `Domain` | Host/subdomain receives cookie properly | Host-only if sharing is not needed |
| Prefix | Check name and attributes | Browser accepts cookie | `__Host-` or `__Secure-` satisfies conditions |
| Logout | Check expired header and repository | Browser removes cookie | Old ID can no longer be used |
| Session fixation | Check cookie after login | Browser uses new ID | Old ID is revoked |
| Proxy | Test through ingress | Browser connects over real HTTPS | Headers not improperly rewritten |
| CSRF | Test token and status | Cross-site form/fetch | Invalid requests rejected |

For production environments, tests should run with the exact supported Spring Session version, servlet container, reverse proxy, and browsers. MockMvc is the fast CI check layer; browser E2E and staging ingress confirm final behavior.

## 23. Practical rules

- Configure `CookieSerializer` explicitly for production.
- Use `Secure` and `HttpOnly` for session cookies.
- Choose `SameSite` based on actual login/SSO flows.
- Omit `Domain` for host-only cookies unless subdomain sharing is required.
- Choose a `Path` that covers every endpoint needing the session.
- If using `__Host-`, enforce `Secure`, `Path=/`, and no `Domain`.
- Never put session IDs in URLs.
- Keep CSRF protection whenever browsers automatically send authentication cookies.
- Ensure logout invalidates the repository and expires the cookie with matching scope.
- Inspect all `Set-Cookie` values rather than assuming a single header.
- Never print cookie values in logs or test reports.
- Inspect responses behind the reverse proxy, not only in MockMvc.
- Use browser E2E for `SameSite`, `Domain`, `Path`, and `Secure` behavior.
- Keep cookie names and attributes synchronized across all instances.

`Set-Cookie` is the contract between Spring Session and the browser. `Secure` protects cookie transmission over the transport, `HttpOnly` restricts JavaScript from reading the ID, `SameSite` mitigates certain cross-site requests, `Path` limits the URLs receiving the cookie, and `Domain` determines host scope. Inspect the actual headers emitted through `SessionRepositoryFilter`, verify browsers accept and send the cookie as expected, and repeat tests through a production-like ingress. A configuration is only correct when the cookie is issued, stored, resent, and cleared properly across the entire session lifecycle.

## References

- [Spring Session — HttpSession Integration](https://docs.spring.io/spring-session/reference/http-session.html)
- [Spring Session — CookieSerializer API](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/web/http/CookieSerializer.html)
- [Spring Session — DefaultCookieSerializer API](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/web/http/DefaultCookieSerializer.html)
- [Spring Session — CookieHttpSessionIdResolver API](https://docs.spring.io/spring-session/reference/api/java/org/springframework/session/web/http/CookieHttpSessionIdResolver.html)
- [Spring Security — CSRF Protection](https://docs.spring.io/spring-security/reference/servlet/exploits/csrf.html)
- [Spring Boot — Forwarded Headers](https://docs.spring.io/spring-boot/how-to/webserver.html#howto.webserver.use-behind-a-proxy-server)
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie)
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html)
