# Referrer-Policy and Data Sent on Link Navigation

## 1. Why Can Even a Single Link Click Leak Information?

In the **SPRING_SECURITY_HTTP_PROTECTION** module, HTTP defense does not stop at authentication, CSRF, CORS, security headers, CSP, and HSTS. Browsers also have a mechanism that automatically sends information about the **source page** when a user clicks a link, when a website loads an image or script, or when an iframe is created. Under the topic **Browser Permissions and Isolation**, we therefore need to pay attention to **`Referrer-Policy`**: an HTTP response header that limits how much information about the source page's address is forwarded to the next request.

Suppose a user is viewing the page:

```text
https://app.example.com/account/recovery?flow=demo123&email=user%40example.com
```

This page contains a link to an external support website:

```html
<a href="https://support.partner.example/help">
  Open support guide
</a>
```

When the user clicks the link, the browser **may** send a request with the header:

```http
Referer: https://app.example.com/
```

If the application uses a less restrictive referrer policy, the browser may send both the path and query of the source URL. In that case, values such as an email address, user identifier, password reset code, short-lived access token, or business workflow details in the URL risk being recorded in the logs of the receiving website.

**`Referrer-Policy` limits how much source URL information the browser sends out.** It is not a URL encryption mechanism and does not replace avoiding sensitive data in URLs in the first place.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain the difference between **`Referrer-Policy`** (the configuration header name) and **`Referer`** (the request header name).
2. Predict which parts of the source URL are sent during **same-origin**, **cross-origin**, and **HTTPS-to-HTTP** navigations.
3. Choose an appropriate policy for regular pages and sensitive pages.
4. Configure the policy with **Spring Security Servlet** and **Reactive/WebFlux**, including per-endpoint exceptions.
5. Verify behavior on HTTP responses, browsers, and DevTools; distinguish configuration errors from browser- or proxy-driven behavior.

## 2. Two Similar Names with Different Roles

In HTTP, the spelling **`Referer`** (missing one `r` compared to the English word *referrer*) is a historical field name still used for the **request header**. Meanwhile, **`Referrer-Policy`** is the official name of the **response header** that specifies how referrer information is generated.

| Header | Direction | Example | Meaning |
| --- | --- | --- | --- |
| `Referrer-Policy` | Server → browser, in response | `Referrer-Policy: strict-origin-when-cross-origin` | Sets the rule for the referrer of subsequent requests originating within the document context. |
| `Referer` | Browser → destination server, in request | `Referer: https://app.example.com/` | Informs the destination server about the source page URL, subject to the policy and browser restrictions. |

Illustration of the flow:

```mermaid
sequenceDiagram
    participant U as User
    participant A as app.example.com
    participant B as support.partner.example
    U->>A: GET /account/recovery
    A-->>U: HTML + Referrer-Policy: no-referrer
    U->>B: Click link and GET /help
    Note over U,B: No Referer sent due to source page policy
    B-->>U: Support page
```

**Direction of application is the key point:** the policy attached to the **source page** determines how the browser sends `Referer` when the user leaves that page or when that page loads subresources. Adding `Referrer-Policy` to the **destination page's response** cannot retroactively change the request that was already sent to access the destination page.

If page A links to B, inspect **A's response** to understand the outgoing policy; inspect the **request to B** to observe the result. Looking only at B's response is not enough.

## 3. Which Parts of the Source URL Can Appear in Referer?

Example:

```text
https://app.example.com:8443/courses/42?tab=progress&user=demo#details
└─scheme─┘ └─────host────┘ └port┘ └──path──┘ └────query─────┘ └fragment┘
```

When a policy allows the **full URL**, the information may include scheme, host, port, path, and query. The **fragment** starting with `#` is not sent in `Referer`; username/password credentials in the URL (userinfo), if any, are also omitted from `Referer` under referrer processing rules.

When a policy only allows the **origin**, the data sent takes the form:

```http
Referer: https://app.example.com:8443/
```

The path and query have been stripped. An HTTPS URL using the default port may be normalized to `https://app.example.com/`.

**Origin** is defined by **scheme + host + port**. Two URLs under the same domain family that differ in subdomain or port can still be different origins. For example, `https://app.example.com` and `https://portal.example.com` are two distinct origins.

### Why Is the Query String Particularly Sensitive?

A legacy application might place the following data in the URL:

- Email address, profile ID, customer ID, or tenant identifier.
- Verification code, recovery code, share token, or signed link.
- Internal document name, search parameters, or filters reflecting personal information.
- Temporary values of an authentication flow.

If the referrer includes the query and is forwarded to an external server, those values can appear in **access logs**, analytics systems, or the recipient's infrastructure components. Do not place sensitive tokens in URLs merely because you use `Referrer-Policy: no-referrer`: the URL can still appear in browser history, the application's own logs, proxies, screenshots, or other channels.

## 4. The Eight Referrer-Policy Values and Their Practical Impact

Commonly used values include:

| Value | Same origin | Cross origin, no security downgrade | HTTPS → HTTP navigation |
| --- | --- | --- | --- |
| `no-referrer` | Do not send `Referer` | Do not send | Do not send |
| `same-origin` | Send source URL, excluding fragment | Do not send | Do not send if cross-origin |
| `origin` | Send origin only | Send origin only | May send origin |
| `strict-origin` | Send origin only | Send origin only | Do not send |
| `origin-when-cross-origin` | Send source URL | Send origin only | May send origin |
| `strict-origin-when-cross-origin` | Send source URL | Send origin only | Do not send |
| `no-referrer-when-downgrade` | Send source URL | Send source URL | Do not send |
| `unsafe-url` | Send source URL | Send source URL | May send source URL |

In the table above, **source URL** is the URL that may include path/query but excludes fragment and userinfo. For the "Cross origin" column, the typical scenario is **HTTPS → HTTPS** or HTTP → HTTP; some values apply special rules when the connection's security level changes. "May send" also depends on navigation restrictions, the browser environment, and other security policies.

### 4.1. `strict-origin-when-cross-origin` — A Balanced Starting Point

```http
Referrer-Policy: strict-origin-when-cross-origin
```

- **Same-origin** requests: the browser can send the path and query of the source page, allowing internal flows to know the navigating page.
- **Cross-origin requests without security downgrade**: sends only the origin, e.g., `https://app.example.com/`.
- **HTTPS-to-HTTP** requests: does not send `Referer`.

This is the **common default in modern browsers** when no explicit policy is set. However, you should not rely solely on the default if the application needs a testable and controllable guarantee across multiple browsers or proxies.

### 4.2. `no-referrer` — Suitable for Especially Sensitive Documents

```http
Referrer-Policy: no-referrer
```

The browser does not send `Referer` for requests originating from the context where the policy applies, even to the same origin. Suitable for account recovery pages, pages containing sensitive business data, or flows where **there is no trustworthy reason to disclose the source URL**.

Trade-off: some analytics systems, traffic-source tracking, or legacy apps relying on `Referer` may receive less data. This is a reason to run business testing, **not a reason to disable protection without assessment**.

### 4.3. `same-origin` and `strict-origin` — Two Different Strategies

`same-origin` allows the full source URL **only for same-origin requests**, sending nothing cross-origin. `strict-origin` sends only the **origin**, both same-origin and cross-origin when there is no downgrade. If the goal is to block all information about the website when leaving the origin, `same-origin` is more suitable; if the application wants to keep the origin so partners know the source without exposing paths, `strict-origin` may fit.

### 4.4. `unsafe-url` and `no-referrer-when-downgrade` — Do Not Choose Arbitrarily

`unsafe-url` can send the path/query to external origins **even when navigating from HTTPS down to HTTP**; its name reflects the risk of information leakage. `no-referrer-when-downgrade` does not send on HTTPS → HTTP, but can send the **full URL** on HTTPS → HTTPS across external origins.

These less restrictive values may exist in legacy systems. Keeping them solely because a tracking system needs the path/query must be treated as a **risk exception**, requiring control over URL data and a review of alternatives.

## 5. Illustrative Scenario Matrix

The source page is at:

```text
https://learn.example.com/profile/settings?section=private#password
```

Assume the browser loaded the document over HTTPS, there is no separate `referrerpolicy` on the link, and no other mechanism overrides the policy.

| Link destination | `strict-origin-when-cross-origin` | `no-referrer` | `same-origin` |
| --- | --- | --- | --- |
| `https://learn.example.com/help` | `https://learn.example.com/profile/settings?section=private` | No `Referer` | Source URL without fragment |
| `https://support.example.net/help` | `https://learn.example.com/` | No `Referer` | No `Referer` |
| `http://support.example.net/help` | No `Referer` | No `Referer` | No `Referer` |

Note: `#password` does not appear in `Referer` in any case, **not because `Referrer-Policy` specifically protects fragments**, but because referrer generation rules inherently omit fragments.

Testing same-origin cases matters: even `strict-origin-when-cross-origin` can still send the **query string** on requests within the application. Therefore, this policy is not sufficient for every sensitive page if same-origin logs also need to avoid recording detailed source URLs.

## 6. Referrer Does Not Only Appear When Clicking an Anchor Tag

Browsers can apply the referrer policy to many types of requests originating from a page:

- Navigation via `<a href="...">` and related navigation scenarios.
- Loading images, scripts, stylesheets, or embedded content, depending on context.
- Navigation into an `<iframe>`.
- JavaScript requests such as `fetch`, according to the request's `referrerPolicy` and browser policy.

Therefore, a page with a sensitive URL **does not require the user to click an external link** to risk leaking the referrer. Simply having the browser load a cross-origin resource means the policy for that request also needs consideration.

### Document-Level Header

If the HTML response of the source page includes:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
Referrer-Policy: no-referrer
```

then requests originating within the document are typically governed by this policy, unless another applicable rule or setting applies to a specific request.

### Per-Link Override

You do not necessarily have to change the policy of **every** page to block `Referer` for a specific link:

```html
<a href="https://support.partner.example/help"
   referrerpolicy="no-referrer">
  Open external support
</a>
```

For HTML links, `rel="noreferrer"` is also a way to request not sending referrer information:

```html
<a href="https://support.partner.example/help"
   rel="noreferrer">
  Open help without sending source page address
</a>
```

**Different scopes:** `Referrer-Policy` in the response sets a document-level policy; `referrerpolicy` or `rel="noreferrer"` controls a specific navigation/resource load. Precedence rules and attribute support depend on the element and browser; inspect actual requests rather than assuming all links share the same `Referer`.

### Iframe and fetch

```html
<iframe
  src="https://docs.partner.example/embed"
  title="Partner documentation"
  referrerpolicy="no-referrer">
</iframe>
```

The `referrerpolicy` attribute on an iframe controls the **referrer of the request that loads the iframe**. It **does not replace CSP `frame-ancestors` or X-Frame-Options** on the child page's response: the browser can still refuse to render the iframe according to anti-framing policies.

With JavaScript:

```javascript
fetch("https://api.partner.example/public-info", {
  method: "GET",
  referrerPolicy: "no-referrer"
});
```

The `referrerPolicy` option only adjusts the referrer information for this request; **it does not grant CORS permission**, does not make the response readable when the server disallows it, and does not replace authorization.

### CSP Meta and Referrer-Policy Meta Are Not the Same

Some browsers support:

```html
<meta name="referrer" content="no-referrer">
```

However, for Spring Security applications, the **HTTP response header `Referrer-Policy` is the centralized, easily testable way to configure it**. Do not confuse the `name="referrer"` meta tag with CSP `frame-ancestors`; the `frame-ancestors` directive has no effect when placed in a CSP meta tag, and these are two distinct mechanisms.

## 7. Choosing a Policy for Each Page Group

The entire application does not have to use the exact same referrer-sharing level. Classify by **data in the URL and business requirements**:

| Page type | Policy direction | Rationale |
| --- | --- | --- |
| Public content pages, articles, course pages without sensitive data in URL | `strict-origin-when-cross-origin` | Balances internal navigation data with protecting path/query when going to external origins. |
| Account recovery, identity verification, links with one-time codes | `no-referrer` | Sends no source page address, even for same-origin requests. |
| Account pages with many internal resources that must not disclose the origin externally | `same-origin` | Shares `Referer` only for internal same-origin requests. |
| Legacy pages using `unsafe-url` for tracking | Review before replacing; prefer a stricter policy | Risks sending path/query externally, even on downgrade. |
| Embedded report pages with personalized URLs | `no-referrer` or an appropriately strict level | Iframe permissions and source URL disclosure are two independent decisions. |

**Do not use `Referer` as an authorization basis.** The request header may be absent due to browser behavior, privacy settings, extensions, or non-browser clients; nor is it cryptographic proof. For state-changing operations, use properly designed CSRF protection and server-side authentication/authorization checks.

## 8. Spring Security Servlet: Configuring the Default Header

In Spring Security Servlet, security headers are configured through `HttpSecurity` and `SecurityFilterChain`. **`Referrer-Policy` is not a default header automatically added by Spring Security in a standard configuration**, because the policy must match the application's needs. We should choose a value and declare it explicitly.

Example with the lambda-based DSL:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.ReferrerPolicyHeaderWriter;

@Configuration
@EnableWebSecurity
public class SecurityConfig {

    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                .referrerPolicy(referrer -> referrer
                    .policy(ReferrerPolicyHeaderWriter.ReferrerPolicy
                        .STRICT_ORIGIN_WHEN_CROSS_ORIGIN)))
            .build();
    }
}
```

Expected response when a request passes through the security chain:

```http
Referrer-Policy: strict-origin-when-cross-origin
```

The `authenticated()` part only illustrates an authentication requirement. A real application also needs proper login mechanisms and authorization rules. **Referrer-Policy does not change who is allowed to access a URL.**

### Exceptions for Sensitive Pages

If pages at `/account/recovery/**` must use `no-referrer`, while the rest use `strict-origin-when-cross-origin`, separate the two chains clearly:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.ReferrerPolicyHeaderWriter;

@Configuration
public class ScopedReferrerPolicyConfig {

    @Bean
    @Order(1)
    SecurityFilterChain recoveryPages(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/account/recovery/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                .referrerPolicy(referrer -> referrer
                    .policy(ReferrerPolicyHeaderWriter.ReferrerPolicy
                        .NO_REFERRER)))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain otherPages(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                .referrerPolicy(referrer -> referrer
                    .policy(ReferrerPolicyHeaderWriter.ReferrerPolicy
                        .STRICT_ORIGIN_WHEN_CROSS_ORIGIN)))
            .build();
    }
}
```

This is an **alternative** to the single-chain configuration above; do not declare both configuration classes with overlapping chains in the same application. `@Order(1)` ensures the specific matcher is evaluated before the unrestricted URL chain. `securityMatcher` selects the **security chain that writes the response header**; `requestMatchers` inside `authorizeHttpRequests` alone does not create a separate policy for the URL.

**Note:** If password recovery has publicly accessible endpoints, build authentication/`permitAll` rules matching the business requirements and validate tokens properly; the `authenticated()` example only keeps the focus on headers and is not a recommendation to apply `authenticated()` to every recovery page.

**Do not use `headers(headers -> headers.disable())`** to "fix" a referrer issue: that call turns off all security headers managed by Spring Security, including other layers of protection. Adding or adjusting `referrerPolicy` directly is sufficient.

## 9. Spring Security Reactive / WebFlux: Corresponding Configuration

On WebFlux, the application uses `ServerHttpSecurity` and `SecurityWebFilterChain`. The meaning of the HTTP response header is the same as in Servlet, but the configuration classes and header writer enum belong to the Reactive stack:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.header.ReferrerPolicyServerHttpHeadersWriter;

@Configuration
@EnableWebFluxSecurity
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain webSecurity(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .referrerPolicy(referrer -> referrer
                    .policy(ReferrerPolicyServerHttpHeadersWriter.ReferrerPolicy
                        .STRICT_ORIGIN_WHEN_CROSS_ORIGIN)))
            .build();
    }
}
```

To set per-route policies in WebFlux, use `SecurityWebFilterChain` beans with the corresponding `securityMatcher`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.header.ReferrerPolicyServerHttpHeadersWriter;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

@Configuration
@EnableWebFluxSecurity
public class ScopedReactiveReferrerPolicyConfig {

    @Bean
    @Order(1)
    SecurityWebFilterChain recoveryPages(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher(
                    "/account/recovery/**"))
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .referrerPolicy(referrer -> referrer
                    .policy(ReferrerPolicyServerHttpHeadersWriter.ReferrerPolicy
                        .NO_REFERRER)))
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain otherPages(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .referrerPolicy(referrer -> referrer
                    .policy(ReferrerPolicyServerHttpHeadersWriter.ReferrerPolicy
                        .STRICT_ORIGIN_WHEN_CROSS_ORIGIN)))
            .build();
    }
}
```

Just like in Servlet, **the two chains in the second snippet are an alternative** to the application-wide single chain in the first example. Responses for `/account/recovery/**` receive `no-referrer`; responses for remaining URLs receive `strict-origin-when-cross-origin`. When a system has multiple other chains, verify which routes actually traverse which chain and avoid overlapping matchers or unexpected ordering.

## 10. Hands-on Browser Testing

Test on systems under your control:

- **Source page A** at `http://localhost:8080/lab/source?sample=public`.
- **Cross-origin receiver B** at `http://localhost:9090/inspect`.
- **Same-origin receiver A** at `http://localhost:8080/inspect`.

Here, changing the **port** creates a distinct origin—enough to test `strict-origin-when-cross-origin`, though it does not fully simulate HTTPS → HTTP. All query values in the lab are **dummy data**.

### 10.1. Create the Source Page

Serve the HTML below from origin 8080 and ensure the response includes:

```http
Referrer-Policy: strict-origin-when-cross-origin
```

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Testing Referrer-Policy</title>
</head>
<body>
  <h1>Observing Referer on the Destination Request</h1>
  <p>Source page URL has test query: sample=public</p>

  <a href="http://localhost:8080/inspect" target="_blank">
    Open same-origin page
  </a>

  <a href="http://localhost:9090/inspect" target="_blank">
    Open cross-origin page
  </a>

  <a href="http://localhost:9090/inspect"
     target="_blank" referrerpolicy="no-referrer">
    Open cross-origin page without sending Referer
  </a>
</body>
</html>
```

To avoid factors outside the lesson, only use an `/inspect` endpoint that returns harmless request information and collects no personal data. If you do not build an echo endpoint, you can inspect the **Network → Request Headers** tab for the navigation request; in some cases, a navigation request opening another tab requires inspecting DevTools on the destination tab.

### 10.2. Expected Results

| Request originating from page A | Expected `Referer` value |
| --- | --- |
| A → `http://localhost:8080/inspect` | `http://localhost:8080/lab/source?sample=public` |
| A → `http://localhost:9090/inspect` | `http://localhost:8080/` |
| A → 9090 with `referrerpolicy="no-referrer"` | No `Referer` header |
| A → 9090 when response A uses `no-referrer` | No `Referer` header |

**Do not put real tokens in the query during practice.** `strict-origin-when-cross-origin` on the same origin can still send the query as shown in the first row. In production, observe the real policy over HTTPS because downgrade behavior differs from the HTTP→HTTP lab.

### 10.3. Testing HTTPS → HTTP

To verify the downgrade branch, you need a source page served over **real HTTPS** linking to HTTP. With `strict-origin-when-cross-origin`, the policy requires **not sending `Referer`** for HTTPS → HTTP navigation.

Downgrade experiments may be subject to additional browser restrictions or mechanisms such as mixed-content blocking; if the navigation is blocked completely, that result is **not standalone proof** that `Referrer-Policy` stripped the header. Distinguish "the request did not occur" from "the request occurred without `Referer`".

### 10.4. What to Observe in DevTools?

1. Select the **HTML response of the source page** and confirm `Referrer-Policy`.
2. Click the link; locate the **request to the destination page** and inspect **Request Headers → Referer**.
3. Test same-origin, cross-origin, and a link with `referrerpolicy="no-referrer"`.
4. Compare the chosen policy against the query/path actually sent.
5. Repeat through proxy/CDN in staging to ensure the response header is not overwritten.

**The `Referer` header can be absent for many reasons**: source page policy, link attributes, security extensions, privacy settings, the request not being executed, or browser-specific restrictions. Do not draw conclusions from a single isolated request.

## 11. Automated Testing in Spring Security

MockMvc and WebTestClient verify that **the server emits the right `Referrer-Policy`**. However, these HTTP tests **do not simulate a source page triggering navigation**, so they do not prove what `Referer` a browser will send. Pair header tests with browser testing.

### 11.1. Servlet: MockMvc

Assume controllers/handlers are configured to return responses for both URLs, using `spring-security-test`:

```java
mockMvc.perform(get("/account/recovery/start").with(user("tester")))
    .andExpect(status().isOk())
    .andExpect(header().string("Referrer-Policy", "no-referrer"));

mockMvc.perform(get("/courses/42").with(user("tester")))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Referrer-Policy", "strict-origin-when-cross-origin"));
```

This is an **illustrative test body**, requiring `MockMvc`, controllers, and static imports `get`, `user`, `status`, `header`. If a sensitive endpoint returns a redirect, target the actual HTML response that the user opens to confirm the appropriate policy.

### 11.2. Reactive: WebTestClient

```java
webTestClient.mutateWith(mockUser("tester"))
    .get().uri("/account/recovery/start")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals("Referrer-Policy", "no-referrer");

webTestClient.mutateWith(mockUser("tester"))
    .get().uri("/courses/42")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "Referrer-Policy", "strict-origin-when-cross-origin");
```

`mockUser` is a helper from `SecurityMockServerConfigurers` in `spring-security-test`. In both Servlet and WebFlux, add tests for routes near the boundary of exceptions or handled by other chains to avoid unintended policy changes.

### 11.3. Regression Matrix to Maintain

| Scenario | What to verify |
| --- | --- |
| Regular content page | Response has `strict-origin-when-cross-origin`. |
| Account recovery page | Response has `no-referrer`. |
| Same-origin link from regular page | `Referer` request header may include source page path/query. |
| Cross-origin link without downgrade | `Referer` request header contains only origin. |
| Link with `referrerpolicy="no-referrer"` | No `Referer` sent for this link. |
| Sensitive page clicking external link | No `Referer` sent if the page uses `no-referrer`. |
| HTTPS → HTTP | No `Referer` sent under `strict-origin-when-cross-origin` when the request actually occurs. |
| Response through proxy/CDN | No weaker policy added or duplicate headers causing ambiguity. |

## 12. Common Implementation Pitfalls

### "Referrer-Policy is configured, yet the initial request still has Referer"

Check **which page was the source of the initial request**. The policy on the destination response governs requests originating **after** the browser receives the response and uses that context; it cannot retroactively strip `Referer` from the request that already reached the server.

### "strict-origin-when-cross-origin still sends the query inside the website"

This is expected behavior for **same-origin** requests. This policy only truncates to the origin for **cross-origin** requests without downgrade. For truly sensitive pages, consider `no-referrer` or `same-origin` depending on what data is allowed to be shared.

### "A subdomain still receives Referer even with same-origin"

If the source is `https://app.example.com` and the destination is `https://help.example.com`, they are **cross-origin**. Under `same-origin`, the browser does not send `Referer` for this request. If the header still appears, check the actual policy loaded, per-element HTML attributes, proxies, and which request is being observed.

### "A partner site suddenly lost analytics details"

When migrating from `no-referrer-when-downgrade` to `strict-origin-when-cross-origin`, partners may no longer receive the full path/query of the source URL. This is usually the **intended information-protection goal**, not necessarily a bug. If business needs campaign attribution, consider explicit, data-minimized tracking mechanisms rather than restoring `unsafe-url` site-wide.

### "Set no-referrer, yet the secret URL still appears in logs"

`Referrer-Policy` only controls **referrer information on applicable requests**. The original URL can still be recorded in the application's access logs, history, proxies, and telemetry; a same-origin script can also read the current URL while running in the document. The right solution is to **avoid long-lived secrets in URLs**, use short-lived/one-time tokens with secure handling, sanitize logs, and review caching.

### "Disabled Referer, yet CSRF can still occur"

`Referrer-Policy` **is not a CSRF defense**. Checking `Origin` or `Referer` is sometimes an auxiliary server-side signal, but `Referer` can be legitimately absent. Applications still need CSRF tokens and session/cookie controls appropriate to their architecture.

### "App configuration is right, yet production returns a different policy"

A reverse proxy, ingress, web server, or CDN may add or overwrite `Referrer-Policy`. Compare the **actual response reaching the browser** with the response in Spring Security tests. When multiple values or headers exist, browsers process them according to policy-list syntax and value support; do not rely on an uncontrolled duplicate configuration.

### "Adding referrerpolicy to an iframe stops clickjacking"

Incorrect. `referrerpolicy` on an iframe limits **the source page information sent with the request loading the iframe**; it does not control **who is allowed to embed the iframe document**. Clickjacking requires protection via `X-Frame-Options` or CSP `frame-ancestors` on the **embedded page's response**, while still maintaining authentication and authorization.

## 13. Coordinating with Other Defense Layers

| Mechanism | What it solves | What it cannot replace |
| --- | --- | --- |
| `Referrer-Policy` | Level of source URL disclosure via `Referer` on requests. | CSRF, CORS, authentication, CSP framing. |
| CORS | Cross-origin response readability by JavaScript when CORS applies. | Referrer policy and iframe embedding rights. |
| CSP `frame-ancestors` / XFO | Which websites may embed the document in a frame. | Hiding the source URL when loading links, images, or scripts. |
| CSP `frame-src` | Which iframe sources the parent page may load. | Child page's permission to be embedded and Referrer-Policy. |
| Cookie `SameSite` | Limits certain scenarios for sending cookies across sites. | Preventing URL query strings from being sent in `Referer`. |
| HSTS | Helps transition connections for the covered host to HTTPS according to HSTS rules. | Referrer data policy and authorization. |
| CSRF tokens and authorization | Prevents unauthorized actions / enforces data access permissions. | Minimizing source URL information sent to other websites. |

More broadly, **Referrer-Policy is a data-leakage reduction layer**, not a mechanism controlling who can access which page. For sensitive URLs, prefer designs that keep secrets out of URLs; use `no-referrer` where appropriate; and control requests/responses across the relevant layers.

## 14. Exercises and Self-Assessment Questions

**Exercise A — Predict the header.** A source page at `https://app.example.com/profile?tab=private#section` has the policy `strict-origin-when-cross-origin`. Predict `Referer` when clicking through to (1) `https://app.example.com/help`, (2) `https://partner.example.net/help`, and (3) `http://partner.example.net/help`.

**Exercise B — Change policy for a sensitive page.** An application team uses `strict-origin-when-cross-origin` across all routes, but `/account/recovery/**` carries one-time information in the URL. Design two Servlet or WebFlux `SecurityFilterChain` beans so recovery pages send no `Referer` while the rest keep the team's default policy.

**Exercise C — Distinguish direction of application.** Server B has `Referrer-Policy: no-referrer` configured, yet a request arrives at B with `Referer: https://a.example.com/`. Why is this not necessarily a bug on B? Which document's policy must be checked?

**Exercise D — Link exception.** A public page needs to send its origin to a partner for analytics, but a link to a medical support page must not send `Referer`. Propose an HTML attribute on that specific link without changing the site-wide policy.

**Exercise E — Check defense layers.** An application sets `Referrer-Policy: no-referrer` and assumes CSRF tokens are unnecessary on POST actions because requests will have no `Referer`. Identify the flaw and the controls that must be maintained.

**Answer hints:** A — (1) Source URL including path/query without fragment; (2) only `https://app.example.com/`; (3) no `Referer` sent. B — A chain with `securityMatcher("/account/recovery/**")` using `NO_REFERRER`, and the remaining chain using `STRICT_ORIGIN_WHEN_CROSS_ORIGIN`, testing both. C — The policy of **page A** originating the request decides the referrer sent to B; B's response does not retroactively alter the request. D — Use `referrerpolicy="no-referrer"` or `rel="noreferrer"` on the link to protect. E — CSRF is an unauthorized-action problem that cannot be replaced by omitting the `Referer` header; keep CSRF checks, access controls, and session protections as designed.

## 15. Release Checklist and Conclusion

Before deploying a `Referrer-Policy` configuration to production:

1. **Inventory data in URLs:** do queries/paths contain tokens, emails, user IDs, or sensitive data?
2. **Choose policies by risk:** `strict-origin-when-cross-origin` for most regular pages; `no-referrer` or an appropriate level for pages requiring stricter confidentiality.
3. **Check same-origin requests too:** do not assume the browser's default policy strips queries from every request.
4. **Test from the source page:** compare the source's `Referrer-Policy` response against the `Referer` request sent to the destination.
5. **Check HTML/JavaScript exceptions:** `referrerpolicy`, `rel="noreferrer"`, and API requests can alter the outcome.
6. **Test on Servlet and WebFlux:** place headers on the right security chain without disabling other security headers.
7. **Verify behind proxy/CDN:** check the final response and impact on legitimate analytics/SSO flows.
8. **Do not make Referer the sole security mechanism:** maintain authentication, CSRF, session controls, CSP, and other defense layers.

**Conclusion:** `Referrer-Policy` helps Spring Security applications control the **level of source page URL disclosure** when users follow links or browsers initiate requests. `strict-origin-when-cross-origin` typically balances utility and privacy; `no-referrer` suits particularly sensitive contexts. The decisive insight is understanding that **the policy resides on the source page's response, while the effect is observed in the `Referer` header of the subsequent request**. Design URLs to avoid carrying secrets, limit outgoing information according to need, and verify behavior in a real browser.

### References

- [MDN — Referrer-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy): policy values, application mechanism, and security considerations.
- [MDN — Referer](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referer): request header syntax and information that can appear in a referrer.
- [Spring Security — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): configuring `Referrer-Policy` with `HttpSecurity`.
- [Spring Security — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): configuring `Referrer-Policy` with `ServerHttpSecurity`.
- [W3C — Referrer Policy](https://www.w3.org/TR/referrer-policy/): model for generating and applying referrer policies in browsers.
