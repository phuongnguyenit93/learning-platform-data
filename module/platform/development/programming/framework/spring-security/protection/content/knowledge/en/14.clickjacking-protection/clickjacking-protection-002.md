# X-Frame-Options with the DENY Policy

## 1. Goal and Protected Scenarios

Within the **Clickjacking Protection** topic group of the `SPRING_SECURITY_HTTP_PROTECTION` module, a direct defense against **clickjacking** is sending the HTTP response header:

```http
X-Frame-Options: DENY
```

This header instructs the browser **not to render the returned document inside a frame**, even when the parent and child pages share the same origin. It is the right policy for pages that have no embedding requirement, such as login, password change, payment confirmation, user administration, or account settings pages.

### A Concrete Scenario

Suppose a user is logged in at `https://bank.example`. An attacker-controlled page tries to embed the transfer confirmation page inside a transparent iframe overlaid on top of a "View Offer" button. If the browser is allowed to render the iframe, clicking the decoy button can be routed to the banking UI. The attacker does not necessarily need to read the iframe's DOM: they exploit the **click position** and the user's authenticated context.

When the bank page's response includes `X-Frame-Options: DENY` and the browser enforces it, the bank page's content **is not rendered inside the iframe**. The attacker no longer has the target UI underneath to capture the click that way.

```mermaid
flowchart TD
    A["Any page creates an iframe<br/>pointing to the protected page"] --> B["Browser sends request<br/>and receives HTTP response"]
    B --> C{"Does response have<br/>X-Frame-Options: DENY?"}
    C -- "Yes" --> D["Refuse to render<br/>document inside frame"]
    C -- "No" --> E["Evaluate other policies<br/>and browser conditions"]
    D --> F["No target UI exists<br/>to receive iframe click"]
```

**Protection scope:** `DENY` prevents rendering the document inside an embedded frame. It does **not** turn the URL into a secret resource, replace authentication/authorization, block network requests by itself, serve as a CSRF control, or prevent users from opening the URL directly in a normal tab.

## 2. How Does the Header Work?

A typical HTML response:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
X-Frame-Options: DENY

<!doctype html>
<html lang="en">
  <head><title>Account</title></head>
  <body><h1>Account Information</h1></body>
</html>
```

When a page attempts to load this response through an `<iframe>` or `<frame>` element, a supporting browser checks the policy and refuses to render the document inside the frame. Sending the header only matters when it appears on the **response of the embedded page**; sending the header from the parent page cannot decide on behalf of the target page's administrator who is allowed to embed the target page.

Comparing the main options side by side:

| Policy | Cross-origin parent | Same-origin parent | Typical use case |
| --- | --- | --- | --- |
| `X-Frame-Options: DENY` | Denied | **Denied** | Pages that never need to be embedded in any form. |
| `X-Frame-Options: SAMEORIGIN` | Denied | May be allowed | Widgets or features requiring internal same-origin iframes. |
| No `X-Frame-Options` | Not blocked by this header | Not blocked by this header | Acceptable only if another appropriate mechanism exists, especially CSP `frame-ancestors`. |

An **origin** is defined by the tuple `scheme + host + port`:

- `https://app.example.com/account` and `https://app.example.com/dashboard`: same origin.
- `http://app.example.com` and `https://app.example.com`: different origins due to different schemes.
- `http://localhost:8080` and `http://localhost:9090`: different origins due to different ports.

With `DENY`, these differences do not affect the outcome: **every parent page is denied**.

Do not use the `ALLOW-FROM` value to configure embedding for a partner origin: this legacy value is not consistently supported by modern browsers. When an explicit origin list is needed, use CSP `frame-ancestors`.

## 3. Why Is DENY Usually a Safe Default?

Applying `DENY` does not require developers to know in advance which origin an attacker will host their page on. For pages that are not embeddable components, the application eliminates a class of risk with concise, easily verifiable configuration.

Key benefits:

1. **Blocks both cross-origin and same-origin iframes**: helpful even if the application has subpages or user-uploaded content on the same origin.
2. **Enforced by the browser**: does not depend on defensive JavaScript loading and executing at the right moment.
3. **Attached to the response**: easily inspected in the Network tab or HTTP header tests.
4. **Matches Spring Security's default**: in a standard HTTP security configuration where default security headers have not been disabled, Spring Security already sends `X-Frame-Options: DENY`.

The most important trade-off: `DENY` also blocks **legitimate** iframes. For instance, if a same-origin dashboard needs to embed `/widgets/chart`, a chart returning `DENY` will fail to render in the iframe. When the product truly needs embedding, identify the exact URL scope to open and choose the appropriate policy.

## 4. Spring Security Servlet: Keep the Default or Configure DENY Explicitly

Spring Security adds security headers via `SecurityFilterChain`. In a typical configuration, the default header set includes `X-Frame-Options: DENY`. You can state this intent explicitly:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class SecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .anyRequest().authenticated())
            .headers(headers -> headers
                .frameOptions(frame -> frame.deny()))
            .build();
    }
}
```

For requests passing through this chain, Spring Security writes the `X-Frame-Options: DENY` header to the response via its header writer mechanism. `authorizeHttpRequests` in the example only expresses requiring authentication: a real application must also configure endpoint authorization and appropriate login handling. Setting `DENY` does not alter the semantics of authentication or CSRF.

If no customization is needed, you can **omit the entire `.headers(...)` section** in the example and still receive the default `DENY`, as long as Spring Security's security headers remain enabled. Writing `.frameOptions(frame -> frame.deny())` is useful when you want to document the rule explicitly in source code and regression tests.

### A Configuration That Easily Drops Protection

```java
// Example to avoid if the entire website still needs anti-embedding protection.
.headers(headers -> headers.disable())
```

The statement above disables **all** security header writing managed by Spring Security, not just `X-Frame-Options`. Likewise, `.frameOptions(frame -> frame.disable())` disables the `X-Frame-Options` header specifically for the chain being configured. Use it only when a replacement anti-embedding policy has been designed, thoroughly tested, and scoped to the exact endpoint group.

### Multiple SecurityFilterChain Beans Can Cause Policy Drift

In an application with multiple chains, a request is handled by the first matching chain in priority order—for example, a chain for `/api/**`, a chain for `/admin/**`, and a fallback chain for the website. If headers are customized in only one chain, endpoints handled by other chains must be verified separately.

For an HTML page like `/admin/settings`, ensure the response actually passes through the configured chain and keeps `DENY`. A route that matches no chain or a response served by a component outside Spring Security may not receive the expected header.

## 5. Spring Security Reactive / WebFlux: DENY on ServerHttpSecurity

Reactive applications use `ServerHttpSecurity` and `SecurityWebFilterChain` instead of `HttpSecurity` and `SecurityFilterChain`. With standard security headers enabled, Spring Security WebFlux also uses `X-Frame-Options: DENY` by default.

Example specifying `DENY` explicitly:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.header.XFrameOptionsServerHttpHeadersWriter;

@Configuration
@EnableWebFluxSecurity
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(exchanges -> exchanges
                .anyExchange().authenticated())
            .headers(headers -> headers
                .frameOptions(frame -> frame
                    .mode(XFrameOptionsServerHttpHeadersWriter.Mode.DENY)))
            .build();
    }
}
```

Syntax differences to keep in mind:

| Servlet | Reactive / WebFlux |
| --- | --- |
| `HttpSecurity` | `ServerHttpSecurity` |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `authorizeHttpRequests(...)` | `authorizeExchange(...)` |
| `frameOptions(frame -> frame.deny())` | `frameOptions(frame -> frame.mode(...Mode.DENY))` |

Both produce the same **HTTP response header**. When testing, do not assume behavior differs merely because Servlet uses filters while WebFlux uses web filters.

## 6. Configuring DENY Together with CSP frame-ancestors

`X-Frame-Options` is a long-standing anti-embedding defense. CSP `frame-ancestors` lets you declare which ancestor sources are allowed to embed the page:

```http
X-Frame-Options: DENY
Content-Security-Policy: frame-ancestors 'none'
```

Both policies in this example mean **no one may embed this page**. To add CSP while keeping the default `DENY` on Servlet:

```java
.headers(headers -> headers
    .frameOptions(frame -> frame.deny())
    .contentSecurityPolicy(csp -> csp
        .policyDirectives("frame-ancestors 'none'")))
```

On Reactive / WebFlux:

```java
.headers(headers -> headers
    .frameOptions(frame -> frame
        .mode(XFrameOptionsServerHttpHeadersWriter.Mode.DENY))
    .contentSecurityPolicy(csp -> csp
        .policyDirectives("frame-ancestors 'none'")))
```

These are **replacements for the `headers(...)` section** of the previous configuration; they are not standalone Java files. Spring Security does not automatically add a general CSP policy by default, because CSP policies depend on how each application loads resources and embeds content.

### Distinguishing Cases When Both Headers Are Present

| Target page response | Result and notes |
| --- | --- |
| Only `X-Frame-Options: DENY` | Browsers supporting XFO refuse embedding. |
| `DENY` with `frame-ancestors 'none'` | Consistent policies: deny all ancestors. |
| `DENY` with `frame-ancestors 'self'` | **Conflicting intent**: CSP allows same-origin ancestors while XFO denies them. With an enforced CSP containing `frame-ancestors`, modern browsers prioritize CSP; behavior may differ in older browsers. |
| No XFO, has `frame-ancestors 'none'` | Browsers supporting CSP `frame-ancestors` refuse embedding; consider target browser support requirements. |

**Do not place `frame-ancestors` inside `<meta http-equiv="Content-Security-Policy">`**: this directive only takes effect via an HTTP response header. Also do not confuse `frame-ancestors` with `frame-src`: `frame-ancestors` specifies **who may embed the current response**, whereas `frame-src` specifies **which sources the current response may embed**.

If the product needs to allow an iframe from an external partner origin, `DENY` cannot satisfy that requirement. In that case, design a CSP `frame-ancestors` policy specifically for the embeddable endpoint and manage `X-Frame-Options` to avoid conflicting policies, while continuing to apply `DENY` to most remaining pages.

## 7. Hands-On in the Browser: Verifying Blocking from Both Origins

This exercise uses **an application you control**, without needing any third-party accounts or systems.

### Step 1: Prepare the Target Page

In a Spring Boot Servlet or WebFlux application running at `http://localhost:8080`, create an HTML page `/demo/target` and enable `X-Frame-Options: DENY` for its response. The page can simply contain:

```html
<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Test Target Page</title></head>
<body>
  <h1>Test Feature</h1>
  <button type="button">Confirm Simulation</button>
</body>
</html>
```

If the application requires authentication, sign in with a test account before observing. There is no need to build an actual sensitive action.

### Step 2: Create the Test Embedding Page

Place the following page at `http://localhost:9090/test-frame.html`:

```html
<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>X-Frame-Options Test</title></head>
<body>
  <h1>iframe Check</h1>
  <iframe
    title="Target page with DENY header"
    src="http://localhost:8080/demo/target"
    width="800"
    height="400"></iframe>
</body>
</html>
```

Open the parent page in a browser. The `/demo/target` content is not rendered inside the iframe. The **Console** tab typically indicates that the browser refused to display the document due to `X-Frame-Options: DENY` or an active CSP.

### Step 3: Check the Same-Origin Case as Well

Create the same embedding page content served from `http://localhost:8080` itself (for example `/demo/test-frame`). With `DENY`, the iframe is still blocked even though both documents share the same origin. This test clearly distinguishes `DENY` from `SAMEORIGIN`.

### Step 4: Verify the HTTP Response

```bash
curl -i http://localhost:8080/demo/target
```

Look for `X-Frame-Options: DENY` in the response. If the application requires login, `curl` may receive a `302` redirect or `401` instead of the expected HTML page: verify the **actual target page response** using a test account, the Network tab, or an appropriately authenticated request. When a reverse proxy/CDN is present, verify the real response through the address users access.

**Limitation of `curl`:** seeing the header proves the server sent it on that request, but does not confirm the browser refused to render the iframe. Conversely, a blank iframe alone does not prove XFO caused it: the page might be blocked by CSP, missing a session, failing HTTPS/mixed content checks, or encountering an application error.

## 8. Automated Testing in Spring Security

Testing headers helps catch cases where someone disables default security headers, alters chains, or overrides configuration.

### 8.1. Servlet: MockMvc

With the `spring-security-test` dependency, `/demo/target` can be tested as follows:

```java
mockMvc.perform(get("/demo/target").with(user("tester")))
    .andExpect(status().isOk())
    .andExpect(header().string("X-Frame-Options", "DENY"));
```

The snippet above is the **test body**: you need `MockMvc` setup, a controller returning `200 OK`, and static imports from `MockMvcRequestBuilders`, `SecurityMockMvcRequestPostProcessors`, and `MockMvcResultMatchers`. If you only need to confirm the header is present on a protected response, you can assert the appropriate status directly without requiring `200`.

### 8.2. Reactive: WebTestClient

With WebFlux and `spring-security-test`:

```java
webTestClient.mutateWith(mockUser("tester"))
    .get()
    .uri("/demo/target")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals("X-Frame-Options", "DENY");
```

`mockUser` can be statically imported from `SecurityMockServerConfigurers`. The endpoint must actually exist and the test user's authorities must be appropriate. If the application has multiple security chains, pick at least one representative URL for **each route group serving sensitive HTML**.

### 8.3. Regression Verification Matrix

| Case | Expectation when target page uses `DENY` |
| --- | --- |
| Embedded from cross-origin page | Target content does not render. |
| Embedded from same-origin page | Target content does not render. |
| Opening target page directly in a tab | Renders if the user is authorized to access it. |
| 200 response of sensitive HTML page | Contains `X-Frame-Options: DENY`. |
| Path matched by a second security chain | Still has the header per the intended policy. |
| Served via gateway or CDN | Header reaching the browser matches the designed policy. |
| Also includes CSP `frame-ancestors 'none'` | Both headers are consistent in the final response. |

## 9. Diagnosing When DENY Fails to Apply or Blocks Unintentionally

**Issue 1: `DENY` is configured, but the response lacks the header.** Check the exact URL called, matching chain, matcher order, and whether `headers().disable()` or `frameOptions().disable()` is applied elsewhere. With a proxy or CDN, inspect response headers at each layer. An endpoint that does not pass through Spring Security will not automatically receive headers from another chain.

**Issue 2: The header appears on the parent page, yet the target page still gets embedded.** The anti-embedding header must be on the **target page's response**, not merely on the parent page's response. Open the Network tab, select the iframe request, and inspect `Response Headers` of the URL returning the final HTML.

**Issue 3: An internal dashboard fails to load a same-origin widget.** `DENY` rejects same-origin iframes as well. If the widget truly needs embedding, consider `SAMEORIGIN` or CSP `frame-ancestors 'self'` on the **widget endpoint**, keeping `DENY` on pages that do not need iframes. Avoid opening embedding application-wide just to fix one widget.

**Issue 4: CORS is configured properly, yet the iframe is still blocked.** CORS does not control permission to render a response inside an iframe. Setting `Access-Control-Allow-Origin` does not remove the effect of `X-Frame-Options: DENY`.

**Issue 5: Works differently on localhost than when deployed.** Compare the final response over HTTPS, route changes, cookies/sessions, redirects to a login page, additional CSP headers, and headers overwritten by a gateway. Check the specific Console message rather than guessing from a blank iframe.

**Issue 6: Both `DENY` and CSP are present, yet a browser still embeds the page.** Check whether CSP `frame-ancestors` allows ancestors, whether CSP is sent as an enforced header or only in Report-Only mode, and whether the browser prioritizes CSP. To forbid embedding completely, use **two consistent policies**: `DENY` and `frame-ancestors 'none'`.

## 10. Implementation Rules in Production Systems

When applying clickjacking protection in Spring Security for both Servlet and Reactive:

1. **Default to `DENY` for sensitive HTML**, especially admin, account, and data-modifying screens.
2. **Keep default security headers** when no customization is needed; if customizing, avoid disabling all header writers.
3. **Evaluate iframe needs per endpoint** before granting exceptions. When opening an exception, identify parent origins and use exact CSP `frame-ancestors`.
4. **Defend in depth:** server-side authorization, CSRF for state-changing actions, explicit confirmation for dangerous operations, and appropriate cookies/sessions. `DENY` only addresses the UI-embedding attack vector.
5. **Test from both sides:** unit/integration tests verify response headers; browsers verify iframe behavior; staging/production verifies proxies do not alter the policy.
6. **Resolve CSP/XFO conflicts intentionally:** if setting CSP `frame-ancestors 'none'`, ensure it is sent as an HTTP header and aligns with `DENY`.

### Policy Decision Example

An online learning platform has the URLs `/profile/security`, `/admin/users`, and `/lesson/view`. If all three are opened only as regular pages, `DENY` is appropriate. If `/lesson/view` later needs to appear inside an iframe within the platform itself, you can choose `SAMEORIGIN` or CSP `frame-ancestors 'self'` **only on the lesson page**, while continuing to deny embedding on `/profile/security` and `/admin/users`. This decision is driven by actual embedding requirements rather than merely whether the URLs share the same domain.

## 11. Summary

`X-Frame-Options: DENY` is the clearest clickjacking defense when a page **does not need to be embedded**: the browser refuses to render that document in an iframe, even a same-origin iframe. Spring Security provides `DENY` in its default security headers for both Servlet and WebFlux. Explicit configuration, testing the final response, and keeping CSP `frame-ancestors` consistent help prevent drift when applications have multiple security chains or proxies. For pages that truly must be embedded, design per-URL exceptions rather than disabling protection across the entire application.
