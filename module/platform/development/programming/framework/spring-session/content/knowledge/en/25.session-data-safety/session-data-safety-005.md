# CSRF, SameSite, and the Limits of Cookie-Only Protection

Spring Session allows applications to use cookies to carry the session ID between browser and server while storing session data in Redis, JDBC, or another repository. Cookies allow the browser to automatically send the session ID on matching requests. That very automatic-sending behavior creates Cross-Site Request Forgery (CSRF) risk: another website can cause an authenticated user's browser to send requests to the application.

The `SameSite` attribute helps browsers restrict cookie transmission in certain cross-site contexts. It is a useful defense layer, yet it does not replace CSRF tokens and request validation checks. Cookie flags `HttpOnly`, `Secure`, and `SameSite` address different risks; none of them proves on its own that the user intentionally initiated a state-changing action.

## Objectives

After this lesson, you will be able to:

- Explain CSRF and why session cookies create an automatic authentication mechanism.
- Distinguish same-origin from same-site and understand the impact of `SameSite`.
- Choose `Strict`, `Lax`, or `None` based on real navigation flows.
- Configure secure session cookies in Spring Session.
- Enable and test CSRF protection using Spring Security.
- Recognize the limits of CORS, `Origin`, `Referer`, `HttpOnly`, and `Secure`.
- Design tests for forms, SPAs, SSO, iframes, and cookie-based APIs.

## 1. How Browsers Send Session Cookies

After the application creates a session, the server typically returns a `Set-Cookie` response header containing the session ID:

~~~http
HTTP/1.1 200 OK
Set-Cookie: SESSION=abc123; Path=/; HttpOnly; Secure; SameSite=Lax
~~~

On the next request within the cookie's scope, the browser automatically attaches the cookie:

~~~http
GET /account HTTP/1.1
Host: app.example.com
Cookie: SESSION=abc123
~~~

The server uses the session ID to locate the session in the Spring Session repository. With Redis/JDBC, the session ID is the lookup key referencing server-side data; the cookie itself does not hold the entire session state.

A crucial characteristic is that the browser sends cookies automatically without JavaScript reading the value or attaching a separate authentication header. This is convenient for web applications, but also means another website can trigger the browser to send cookies to the target domain in contexts allowed by cookie policy.

A session cookie is typically a bearer credential: anyone who has a valid session ID and can send it may be treated as that session unless the application adds further controls. Therefore, you must protect the cookie from theft while protecting endpoints from forged requests.

## 2. What Is CSRF?

Cross-Site Request Forgery is an attack in which an attacker tricks an authenticated user's browser into sending an unintended request to a target application. Because the browser may automatically attach a valid session cookie, the server sees an authenticated request.

For example, suppose a user logs into `bank.example.com` and later opens an untrusted page. That page might try to submit a form to a funds-transfer endpoint:

~~~html
<form action="https://bank.example.com/transfer" method="POST">
  <input type="hidden" name="to" value="attacker-account">
  <input type="hidden" name="amount" value="1000">
</form>
<script>
  document.forms[0].submit();
</script>
~~~

If the browser sends the session cookie to `bank.example.com` and the server only checks for a valid session, the request may be processed as a user action. The attacker does not need to read the response; causing the state-changing action to happen is enough.

CSRF differs from session theft:

- CSRF exploits the browser's automatic transmission of valid credentials to trigger unintended requests.
- Session theft obtains the session ID or credential to impersonate the user.
- XSS allows malicious code to run within the application's origin; it can read page content and issue same-origin requests, undermining many CSRF defenses.

A system needs defenses against all three risk categories. CSRF tokens do not replace protecting session cookies against XSS or theft.

## 3. Same-Origin and Same-Site Are Not the Same

Browsers use two distinct concepts:

| Concept | Compared Components | Example |
|---|---|---|
| Same-origin | Scheme, host, and port | `https://app.example.com` and `https://api.example.com` are different origins |
| Same-site | Scheme and registrable domain per public suffix rules | Two HTTPS subdomains of `example.com` are generally considered same-site |

Examples:

- `https://app.example.com` calling `https://api.example.com`: cross-origin, yet typically same-site.
- `https://app.example.com` calling `https://evil.test`: cross-origin and cross-site.
- `http://app.example.com` and `https://app.example.com`: different schemes; under schemeful same-site, they are not the same site.

This matters because `SameSite` governs cookies at the site level, whereas CORS governs whether JavaScript from another origin may read responses. A cross-origin yet same-site request might not be blocked by `SameSite`; conversely, CORS does not automatically prevent all state-changing requests.

Avoid using the phrase "same domain" vaguely. Explicitly identify origin, site, subdomain, scheme, and port when designing cookies, CORS, and CSRF protection.

## 4. What Does SameSite Control?

The `SameSite` attribute instructs the browser when to send cookies on cross-site requests. Three common values exist:

| Value | General Behavior | Scenarios |
|---|---|---|
| `Strict` | Sends cookies only in same-site contexts | Sensitive apps that do not need to preserve login when arriving from external links |
| `Lax` | Allows cookies in same-site and certain safe cross-site top-level navigations, typically GET | Balanced default for many web applications |
| `None` | Allows cookies even in cross-site contexts | Cross-site integrations like iframes or certain SSO flows; requires `Secure` in modern browsers |

`Lax` generally omits cookies on cross-site requests such as form POSTs, iframes, or cross-site fetches. However, exact behavior depends on browsers and versions; some browsers apply special compatibility rules when SameSite is omitted. Do not rely on unconfigured default behavior.

### 4.1. SameSite=Strict

With `Strict`, cookies are omitted on cross-site requests, even when a user clicks a link from an email or external website to open the application. The user may have to reload or sign in again depending on application design.

Choose `Strict` when:

- The application is sensitive and accepts stricter navigation ergonomics.
- The session cookie is not needed on return flows from external providers.
- Deep links, login links, and email-driven navigation flows have been tested.

Do not set `Strict` blindly if the application expects callbacks or cross-site navigations carrying a session. Some federated login flows can break.

### 4.2. SameSite=Lax

`Lax` is a practical option for many web applications with standard navigation. Cookies are typically sent when the user performs a top-level navigation to the target site using a safe method such as GET, while withheld on many background cross-site requests or POSTs.

This mitigates several CSRF vectors while still allowing users to click links from other sites into the application. However, state-changing endpoints must never use GET. If a GET endpoint has side effects, `Lax` may not protect top-level navigation flows.

### 4.3. SameSite=None

`None` permits cookies in cross-site contexts, often needed when an application runs inside an iframe on another site or when a multi-site architecture requires cookies on cross-site requests.

Modern browsers require `SameSite=None` cookies to carry `Secure`, meaning HTTPS only. Some browsers or privacy modes may still block third-party cookies altogether. Thus, `SameSite=None; Secure` does not guarantee cookies will work in every environment.

If cross-site authentication is required, test third-party cookie support, browser privacy policies, and alternatives such as top-level redirects, authorization code flows, or appropriate token exchanges. Do not widen `SameSite=None` beyond actual need.

## 5. SameSite Is a Defense Layer, Not Complete CSRF Protection

`SameSite` reduces the likelihood of session cookies being sent automatically in certain cross-site requests, but it has limits:

- Subdomains under the same site can count as same-site despite being different origins. If one subdomain is compromised or hosts untrusted content, cookies may still be sent.
- Cross-site top-level GET navigations can carry `Lax` cookies; therefore, GET must remain safe and side-effect-free.
- Certain flows require `SameSite=None`, increasing reliance on CSRF tokens and request validation.
- Browsers, versions, and privacy modes vary.
- SameSite does not prevent same-origin XSS and does not stop an attacker who has already stolen the session cookie.

Treat `SameSite` as defense-in-depth. Applications using session cookies should still keep CSRF protection enabled per their authentication model and framework.

## 6. How CSRF Tokens Work

A CSRF token is an unpredictable value bound by the server to a session or user context. Legitimate pages obtain the token and send it along with state-changing requests. Because of the same-origin policy, an attacker's page cannot read the token from the application's origin, making forged valid requests difficult.

For traditional HTML forms:

~~~html
<form method="post" action="/profile/email">
  <input type="hidden" name="_csrf" value="TOKEN_FROM_SERVER">
  <input type="email" name="email">
  <button type="submit">Save</button>
</form>
~~~

The server compares the submitted token against the expected token. If missing or invalid, the request is rejected, typically with HTTP 403.

CSRF tokens do not replace the session ID. The two values serve distinct roles:

- The session cookie identifies the authenticated session to the server.
- The CSRF token proves the state-changing request carries information issued to a legitimate page.

Never put CSRF tokens into URLs, logs, analytics, or error messages. URLs can appear in browser history, referrers, and proxy logs.

## 7. Enabling CSRF Protection in Spring Security

For Servlet applications using Spring Security and session cookies, CSRF protection is typically enabled by default for state-changing HTTP methods. Do not disable it simply because the application uses `SameSite=Lax` or `HttpOnly`.

Default configuration example with form login:

~~~java
@Configuration
@EnableWebSecurity
public class SecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/", "/assets/**").permitAll()
                        .anyRequest().authenticated())
                .formLogin(Customizer.withDefaults())
                .build();
    }
}
~~~

In this configuration, do not call `csrf.disable()`. Spring Security uses a default CSRF token repository suited to Servlet applications. Integrated template engines such as Thymeleaf can inject tokens into forms automatically when their integration is active; with raw HTML, render the token under application control.

For SPAs where JavaScript needs to read the token from a dedicated CSRF cookie, you can configure `CookieCsrfTokenRepository`:

~~~java
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http)
        throws Exception {
    return http
            .csrf(csrf -> csrf
                    .csrfTokenRepository(
                            CookieCsrfTokenRepository.withHttpOnlyFalse()))
            .authorizeHttpRequests(auth -> auth
                    .anyRequest().authenticated())
            .build();
}
~~~

In this model:

- The CSRF cookie is typically named `XSRF-TOKEN`.
- JavaScript reads the CSRF token and sends it back in the `X-XSRF-TOKEN` header per matching default configuration.
- The session cookie should remain `HttpOnly`; `withHttpOnlyFalse()` applies to the CSRF cookie so the SPA can read the token.
- The CSRF token is not a session ID and must not be used to authenticate users.

Cookie names, headers, request handlers, and how tokens are exposed can vary across Spring Security versions. In particular, newer releases feature deferred tokens and XOR encoding to mitigate BREACH attacks. Follow the documentation for your exact version and test real requests instead of copying SPA snippets from a different version.

## 8. Configuring Session Cookies in Spring Session

Spring Boot allows configuring session cookies via `server.servlet.session.cookie` in supported versions:

~~~yaml
server:
  servlet:
    session:
      cookie:
        name: SESSION
        http-only: true
        secure: true
        same-site: lax
        path: /
~~~

Meaning:

| Attribute | Purpose | Limitation |
|---|---|---|
| `HttpOnly` | Prevents JavaScript from reading the cookie via `document.cookie` | Does not stop browsers from sending cookies and does not prevent CSRF |
| `Secure` | Sends the cookie only over HTTPS | Does not encrypt server-side data or protect endpoints from CSRF |
| `SameSite` | Restricts cookies in certain cross-site contexts | Does not replace CSRF tokens; same-site can include multiple origins |
| `Path` | Limits URL paths receiving the cookie | Not a strong security boundary between apps on the same host |
| `Domain` | Defines hosts/domains receiving the cookie | A broad domain exposes cookies to multiple subdomains |
| `Max-Age`/`Expires` | Controls browser cookie persistence | Does not solely dictate server-side session lifetime |

With Spring Session Servlet, the default cookie resolver typically uses the cookie name `SESSION` and can be customized via `CookieSerializer` or corresponding Boot properties. If the application configures `DefaultCookieSerializer` manually, set attributes consistently:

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
        serializer.setCookieName("SESSION");
        serializer.setUseHttpOnlyCookie(true);
        serializer.setUseSecureCookie(true);
        serializer.setSameSite("Lax");
        serializer.setCookiePath("/");
        return serializer;
    }
}
~~~

Choose a single configuration style matching your project's version and auto-configuration setup. Avoid declaring multiple competing `CookieSerializer` beans. If the application sits behind a TLS-terminating reverse proxy, configure forwarded headers and detect the external scheme accurately so `Secure` cookies are emitted properly. Do not disable `Secure` in production simply because internal proxy-to-app hops use HTTP.

## 9. Why HttpOnly Does Not Prevent CSRF

`HttpOnly` prevents scripts from reading the cookie value through JavaScript APIs. It helps reduce direct theft of session cookies in some XSS scenarios.

However, the browser still attaches `HttpOnly` cookies per cookie rules. A malicious page does not need to read the session ID; it only needs to make the browser send a request to the application. The server still receives the cookie and may authenticate the session.

Therefore:

- `HttpOnly` helps prevent JavaScript from reading cookies.
- `SameSite` restricts cookie transmission in some cross-site contexts.
- CSRF tokens verify that state-changing requests carry a valid token.
- Content Security Policy, output encoding, and input validation reduce XSS risk.

Never use one cookie attribute as a substitute for other protection layers.

## 10. Why Secure Does Not Prevent CSRF

`Secure` only instructs the browser to transmit the cookie over HTTPS connections. It protects the cookie from leaking over unencrypted HTTP, but does not prove the request originated from a legitimate page.

A malicious site hosted on HTTPS can still submit a form to an HTTPS application. If the cookie is allowed to be sent and the server does not verify a CSRF token or request origin, unintended actions can still succeed.

Enable HTTPS everywhere, use `Secure` cookies, configure HSTS appropriately, and keep CSRF protection active on cookie-authenticated endpoints.

## 11. CORS Is Not CSRF Protection

CORS primarily controls whether JavaScript from another origin may read responses or send certain preflighted requests. CORS does not prevent all cross-site requests from being transmitted.

For instance, HTML forms can submit certain simple requests without triggering a CORS preflight. The browser sends that request even though external JavaScript cannot read the response. If the session cookie is attached, the server must still enforce CSRF validation.

Do not rely on:

- `Access-Control-Allow-Origin` as the sole anti-CSRF mechanism.
- Leaving CORS disabled as a guarantee against cross-site requests.
- `Content-Type: application/json` as complete protection; inspect all endpoints, accepted content types, and browser submission behaviors.
- CORS wildcards or unvalidated allow-origin reflection without verifying credentials and origins.

If an API requires CORS with cookie credentials, configure a specific origin allowlist, enable credentials carefully, never use wildcard `*` on credentialed responses, and keep CSRF tokens for cookie-authenticated state-changing requests.

## 12. Checking Origin, Referer, and Fetch Metadata

The server can inspect `Origin` or `Referer` headers on state-changing requests. If present and not matching an allowed origin list, the server rejects the request. This serves as an additional defense layer, especially for sensitive endpoints.

However, do not treat these headers as the sole control:

- Some clients or privacy configurations strip `Referer`.
- Internal requests, proxies, or native clients may have different semantics.
- Public origins must be resolved accurately behind reverse proxies.
- Allowlists must compare scheme, host, and port—not substring matches on domains.

Fetch Metadata headers such as `Sec-Fetch-Site`, `Sec-Fetch-Mode`, and `Sec-Fetch-Dest` can help the server identify request context. For example, the server can reject certain `cross-site` requests to sensitive endpoints. This is defense-in-depth; it does not replace CSRF tokens when the application relies on session cookies.

## 13. GET Must Be Safe and Side-Effect-Free

CSRF protection typically focuses on state-changing methods such as POST, PUT, PATCH, and DELETE. Accordingly, GET endpoints must be read-only:

~~~http
GET /account
GET /orders/123
~~~

Do not design endpoints that mutate data over GET:

~~~http
GET /account/delete
GET /transfer?to=attacker&amount=1000
~~~

A link, embedded image, or top-level navigation can trigger a GET request. With `SameSite=Lax`, certain cross-site top-level navigations still send cookies. If GET produces side effects, SameSite cannot stop the action.

State-changing actions must use appropriate HTTP methods and require a CSRF token or equivalent verification. Never use HEAD, OPTIONS, or GET to perform business mutations.

## 14. Cross-Site Flows Requiring Special Design

Some architectures require cookies to function in cross-site contexts:

| Flow | Issue | Resolution |
|---|---|---|
| Application inside third-party iframe | `Lax`/`Strict` cookies may not be sent | If needed, consider `SameSite=None; Secure`, test third-party cookie blocking, and add CSRF protection |
| SSO via top-level redirect | `Strict` cookie may be missing on the return hop | Test callbacks, use state/nonce and proper protocol flows |
| Frontend and API on different origins, same site | CORS applies even though cookies may be same-site | Configure credentialed CORS allowlists and CSRF tokens |
| Frontend and API on different sites | Cookies need `SameSite=None; Secure` for cookie auth | Check third-party cookie policies; consider BFF or token flows |
| Subdomains with unequal trust | May be same-site with a wide cookie domain | Narrow domains, isolate origins, and do not trust all subdomains |

With OAuth 2.0/OIDC, callbacks must validate `state`, and OIDC must validate `nonce` when used. Never treat session cookies or SameSite as a substitute for protocol-level state validation.

## 15. Session Fixation and Rotating Session IDs

CSRF tokens and SameSite do not prevent session fixation. When users log in or change privilege levels, the session ID must be protected against prior fixation by an attacker.

Spring Security includes session fixation protection, typically rotating the session ID after successful authentication. Do not disable this protection without clear justification. Verify that:

- Pre-login and post-login session IDs are handled per application security policy.
- Data that must survive login is migrated properly.
- Logout invalidates the session and clears the appropriate cookie.
- The newly issued cookie retains proper `HttpOnly`, `Secure`, `SameSite`, `Path`, and `Domain` attributes.

When the session ID rotates, the CSRF token may also need regeneration or reloading per Spring Security's mechanism. SPAs must know how to obtain a fresh token after login/logout.

## 16. Testing CSRF and Cookies in Browsers

Controller unit tests cannot verify browser cookie policies. Integration and browser tests are needed for real-world scenarios.

Test matrix:

| Scenario | Expected Outcome |
|---|---|
| Valid POST with session cookie and CSRF token | Request succeeds if user is authorized |
| POST with session cookie but missing token | Rejected, typically 403 |
| POST with wrong token or token from another session | Rejected |
| Cross-site GET to read-only endpoint | May send cookie under `Lax`; mutates no data |
| GET to endpoint with side effects | Endpoint must be redesigned; do not rely on SameSite |
| Cross-site POST with `Lax` cookie | Modern browsers typically omit cookies here; still validate token server-side |
| `SameSite=None` cookie in iframe | Depends on third-party cookie policy; test target browsers |
| Session cookie | Has `HttpOnly`, `Secure`, and configured SameSite |
| SPA CSRF cookie | Readable by JavaScript if intentionally configured; session cookie stays HttpOnly |
| Logout | Session is invalidated, cookie expired, and old token invalidated |

With Spring Security MockMvc, you can use the `csrf()` request post-processor to submit requests with a valid token:

~~~java
mockMvc.perform(post("/profile/email")
        .with(csrf())
        .param("email", "new@example.com"))
    .andExpect(status().is3xxRedirection());
~~~

Testing a request missing the token:

~~~java
mockMvc.perform(post("/profile/email")
        .param("email", "new@example.com"))
    .andExpect(status().isForbidden());
~~~

These examples require the corresponding static imports from Spring Security Test, such as `SecurityMockMvcRequestPostProcessors.csrf` and `MockMvcRequestBuilders.post`. To verify `SameSite`, `Secure`, cookie domain, and third-party behavior, inspect the `Set-Cookie` header and run browser automation across target browsers.

## 17. Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Cross-site POST still authenticates | Cookie is sent in that context and server skips token check | Enable CSRF protection and validate tokens |
| SSO login loses session | `SameSite=Strict` or cookie policy incompatible with callback | Test redirect flows; select appropriate cookie policy and verify state/nonce |
| SPA fails to send CSRF token | Token cookie not exposed or header name mismatch | Check `CookieCsrfTokenRepository`, CORS, and request headers |
| Assuming `HttpOnly` blocks CSRF | Confusing cookie readability with automatic browser sending | Keep CSRF tokens and SameSite |
| CORS configured yet forged requests still run | CORS does not block all form/simple requests | Keep CSRF protection for cookie authentication |
| Cookie not sent inside iframe | `SameSite=Lax/Strict` or browser blocks third-party cookies | Evaluate `None; Secure`, test privacy policies, and review architecture |
| Cookie missing `Secure` behind reverse proxy | App sees internal request as HTTP or misconfigured forwarded headers | Configure proxy headers and cookie serializer |
| GET mutates data | Endpoint violates HTTP semantics | Move side effects to POST/PUT/PATCH/DELETE and require CSRF tokens |
| Old CSRF token invalid after login | Session ID/token rotated upon authentication | Fetch fresh token per Spring Security flow |

## 18. Session Cookie Security Checklist

- [ ] Use HTTPS for all login and session flows.
- [ ] Ensure session cookies have `Secure` and `HttpOnly`.
- [ ] Choose `SameSite` based on actual flows, preferring the strictest policy that still meets product needs.
- [ ] Narrow cookie `Domain` and `Path` whenever possible.
- [ ] Never use GET for state-changing actions.
- [ ] Keep Spring Security CSRF protection enabled for cookie-based authentication.
- [ ] Validate CSRF tokens on POST, PUT, PATCH, and DELETE.
- [ ] Configure a CORS allowlist if frontend and API differ in origin; never treat CORS as CSRF defense.
- [ ] Check `Origin`/`Referer` or Fetch Metadata as an extra layer where appropriate.
- [ ] Defend against XSS since XSS can bypass many CSRF boundaries.
- [ ] Test login, session ID rotation, logout, and CSRF token re-issuance.
- [ ] Test SameSite in real browsers, especially iframes, SSO, and third-party cookie cases.
- [ ] Never log session IDs or CSRF tokens in logs, URLs, or analytics.

Cookies are how browsers carry session IDs to the server, yet automatic transmission of cookies does not prove a request reflects legitimate user intent. `SameSite` reduces certain cross-site requests, `HttpOnly` prevents JavaScript from reading cookies, and `Secure` requires HTTPS; each attribute addresses a separate threat. For Spring Session with cookie authentication, combine proper cookie configuration, Spring Security CSRF tokens, read-only GET endpoints, properly configured CORS/Origin checks, and testing across target browsers.
