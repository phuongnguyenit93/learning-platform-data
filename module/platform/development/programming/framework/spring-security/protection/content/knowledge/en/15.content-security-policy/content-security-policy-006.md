# Per-Response Nonce and Passing It to Templates

> **Chapter:** Content Security Policy (CSP)  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. Learners configure both Servlet and Reactive, test web attack scenarios, and diagnose security conflicts during deployment.

## 1. Problem: A Page Needs Legitimate Inline Scripts While CSP Must Block Injected Scripts

Consider a Spring MVC application using Thymeleaf. The dashboard page has a small initialization snippet directly inside the HTML:

~~~html
<script>
  initializeDashboard();
</script>
~~~

The application wants to set CSP:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'
~~~

The policy `script-src 'self'` allows loading JavaScript files from the same origin, **not** inline `<script>...</script>` blocks. Consequently, the browser blocks the initialization snippet in the example. Relaxing it with `'unsafe-inline'` gives many attacker-injected scripts a chance to run as well, significantly weakening CSP's effectiveness against XSS.

The controlled solution is a **nonce** (*number used once*): the server generates a fresh random value for **each HTTP response containing HTML that needs inline scripts/styles**, publishes that value in the CSP header, and attaches the exact same value to trusted `<script>` or `<style>` elements.

Illustrative example:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-DEMO_NONCE'; style-src 'self' 'nonce-DEMO_NONCE'; object-src 'none'; base-uri 'self'
~~~

~~~html
<script nonce="DEMO_NONCE">
  initializeDashboard();
</script>
~~~

`DEMO_NONCE` here only shows that both places must **match**; using such a fixed string in production is wrong. A real nonce must have strong randomness, be unpredictable, and be regenerated for each response.

Lesson objectives:

1. Distinguish a per-**HTML-response** nonce from a value fixed per application, login session, or API request.
2. Explain the CSP policy, nonce generation lifecycle, and passing the nonce into templates.
3. Implement a consistent approach on Spring Security Servlet/Thymeleaf and Reactive/WebFlux.
4. Verify that the CSP header's nonce **matches the HTML within the same response**, while differing across independent responses.
5. Diagnose real-world issues with filter order, multiple CSP headers, caching, error pages, and unsafe templates.

## 2. What Does a Nonce Authorize?

Suppose a page has four ways code is introduced:

~~~html
<!-- 1. Application-owned inline script tag -->
<script nonce="NONCE_MATCHES_HEADER">
  initializeDashboard();
</script>

<!-- 2. Inline script without a nonce -->
<script>alert("untrusted");</script>

<!-- 3. Inline event handler -->
<button onclick="alert('clicked')">Click</button>

<!-- 4. Inline style attribute -->
<div style="color: red">Notice</div>
~~~

If CSP specifies `script-src 'self' 'nonce-NONCE_MATCHES_HEADER'` and `style-src 'self' 'nonce-NONCE_MATCHES_HEADER'`, in nonce-supporting browsers:

| Content | Expected Outcome | Explanation |
|---|---|---|
| `<script>` tag with matching nonce | Allowed to execute by CSP | Trusted element with valid nonce |
| `<script>` tag without valid nonce/hash | Blocked | No inline allowance |
| `onclick="..."` or `onerror="..."` | Blocked when no other rule allows it | `<script>` nonce does not apply to event handlers |
| `<style nonce="...">` tag | Allowed by CSP if `style-src` allows that nonce | Style element has matching nonce |
| `style="..."` attribute | Not authorized by nonce | Style attribute differs from `<style>` element |

**A nonce does not fix HTML injection bugs by itself.** If an application puts untrusted strings into the DOM as HTML, an attacker can still inject spoofed content or exploit remaining permitted execution paths. You must still escape data contextually, use safe templates, and sanitize HTML when the product genuinely allows HTML input.

An easily missed detail: a nonce on a `<script>` tag can authorize a **script element**, including some tags loading external scripts. Therefore, never automatically attach a nonce to *every* script tag in HTML without controlling its source or content. Only add nonces to elements that the application owns and trusts.

### A Nonce Is Not a Password

A nonce is not an access token, session ID, CSRF token, or long-lived secret. It is sent to the browser via the response's CSP header and HTML. Scripts already running legitimately in the document can access the DOM context, so a nonce **does not protect against malicious code that was already authorized to execute**. The value of a nonce lies in the fact that an attacker who can only inject untrusted markup cannot easily guess the fresh nonce of the current response.

## 3. Lifecycle of a Per-Response Nonce

A proper implementation must generate the nonce **before the template is rendered**, while emitting the CSP header **before the HTTP response is committed**:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant F as Filter or WebFilter
    participant C as Controller
    participant T as Template renderer
    B->>F: GET /dashboard
    F->>F: Generate fresh random nonce
    F->>F: Store nonce in request context
    F->>F: Set CSP header containing nonce
    F->>C: Forward request
    C->>T: Pass nonce into model
    T->>T: Attach nonce to trusted script/style elements
    T-->>B: HTML with matching CSP header nonce
    Note over B: Browser runs only elements complying with CSP
~~~

Across two independent page loads:

| Response | CSP header | Rendered HTML |
|---|---|---|
| Request A | `script-src 'nonce-A_RANDOM_VALUE'` | `<script nonce="A_RANDOM_VALUE">` |
| Request B | `script-src 'nonce-B_RANDOM_VALUE'` | `<script nonce="B_RANDOM_VALUE">` |

Values A and B **must differ with overwhelming probability**; they must never be derived from a fixed constant, username, session ID, or predictable timestamp. On each load, the CSP header and HTML must use **the exact same nonce**.

### "Per Response" Does Not Mean "Per Line of JavaScript"

If a single response has three legitimate script blocks, they can **share that response's nonce**. There is no need to generate a separate nonce per tag:

~~~html
<script nonce="SAME_NONCE_IN_THIS_RESPONSE">initA();</script>
<script nonce="SAME_NONCE_IN_THIS_RESPONSE">initB();</script>
<style nonce="SAME_NONCE_IN_THIS_RESPONSE">.banner { color: navy; }</style>
~~~

In an SPA, client-side navigation might not create a new HTML document; the issued nonce belongs to **the current document**. When the server sends a new HTML response for another document load, a new nonce is generated for the new response. There is no need to rotate the nonce on every `fetch` API call returning only JSON.

## 4. Generating Nonces with SecureRandom in Java

A nonce generator should use a cryptographically secure random generator. Java example:

~~~java
import java.security.SecureRandom;
import java.util.Base64;

public final class CspNonce {
    public static final String ATTRIBUTE = CspNonce.class.getName() + ".nonce";
    private static final SecureRandom SECURE_RANDOM = new SecureRandom();

    private CspNonce() { }

    public static String create() {
        byte[] bytes = new byte[24]; // 192 bits of randomness
        SECURE_RANDOM.nextBytes(bytes);
        return Base64.getEncoder()
                .withoutPadding()
                .encodeToString(bytes);
    }

    public static String policy(String nonce) {
        return "default-src 'self'; " +
                "script-src 'self' 'nonce-" + nonce + "'; " +
                "script-src-attr 'none'; " +
                "style-src 'self' 'nonce-" + nonce + "'; " +
                "style-src-attr 'none'; " +
                "img-src 'self'; " +
                "font-src 'self'; " +
                "connect-src 'self'; " +
                "object-src 'none'; " +
                "base-uri 'self'; " +
                "form-action 'self'; " +
                "frame-ancestors 'none'";
    }
}
~~~

`CspNonce.create()` produces a different Base64 string on every call; 24 random bytes provide 192 bits of entropy before encoding. Base64 is only a **representation** and does not increase randomness. A low-entropy nonce remains guessable even after Base64 encoding.

`CspNonce.policy(nonce)` places the nonce in both `script-src` and `style-src`. This is an illustrative policy for a page using same-origin resources; for CDNs, separate API domains, WebSockets, or legitimate iframes, the application must add the necessary directives. Never concatenate user-supplied hosts or nonce values directly into the header. The nonce input to the method above comes solely from `SecureRandom`.

The `CspNonce` class contains no HTTP APIs, so the same utility can be reused across both Servlet and WebFlux. In a real project, place it in an appropriate package and keep policy configuration centralized in one place.

## 5. Spring Security Servlet: Creating the Nonce in a Filter and Passing It to Thymeleaf

In Spring MVC/Servlet, a `OncePerRequestFilter` can generate the nonce, store it as an `HttpServletRequest` attribute, and write the CSP header before the MVC controller renders the template.

### 5.1. Filter Generating the Nonce and CSP Header

~~~java
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.web.filter.OncePerRequestFilter;

import java.io.IOException;

public final class CspNonceFilter extends OncePerRequestFilter {

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain filterChain
    ) throws ServletException, IOException {
        String nonce = CspNonce.create();

        // Request scope: the model/template for this exact response reads this value.
        request.setAttribute(CspNonce.ATTRIBUTE, nonce);

        // The header must be set before the HTML response is committed.
        response.setHeader("Content-Security-Policy", CspNonce.policy(nonce));

        filterChain.doFilter(request, response);
    }
}
~~~

The filter writes one CSP header on responses passing through it. Spring Security's other default security headers can still operate. **Do not configure another static CSP policy on the same response** unintentionally: multiple coexisting enforcing policies can cause scripts with valid nonces to still be blocked.

The example above uses `OncePerRequestFilter` and does not distinguish HTML pages from APIs, static files, or redirects on its own. For an accurate deployment, determine the security chain, response types, and behavior on redirects/errors/async; apply the policy only to application-owned HTML pages if that is your system requirement. However, even if the filter writes CSP on JSON responses, that **does not set CSP for HTML pages on another origin**.

### 5.2. Registering the Filter in the Right SecurityFilterChain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.HeaderWriterFilter;

@Configuration
public class ServletSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        // HeaderWriterFilter is an anchor position in Spring Security's filter chain.
        // CspNonceFilter runs before it to set the nonce/header early.
        http.addFilterBefore(new CspNonceFilter(), HeaderWriterFilter.class);

        // The application's authorizeHttpRequests, CSRF, session rules, etc.
        // are configured independently of CSP nonce generation.
        return http.build();
    }
}
~~~

`new CspNonceFilter()` in this configuration is registered **inside the Spring Security chain**. Avoid simultaneously annotating that filter with `@Component` or registering an extra Servlet `FilterRegistrationBean`, which would make it run twice in two different places. In applications with multiple `SecurityFilterChain` beans, identify the chain handling HTML pages that require nonces.

**Why not use `contentSecurityPolicy(...).policyDirectives("...nonce...")` with a constant string?** The DSL/header writer writes the configured policy; it does not generate per-response nonces or pass nonces to Thymeleaf. A constant `'nonce-fixed-value'` repeats across responses, defeating nonce unpredictability. The filter above illustrates one way to create both the header and the request attribute in the same flow.

### 5.3. Passing the Nonce into the Controller Model

A Spring MVC controller retrieves the nonce from the request and adds it to the model:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;

@Controller
public class DashboardController {

    @GetMapping("/dashboard")
    public String dashboard(HttpServletRequest request, Model model) {
        String nonce = (String) request.getAttribute(CspNonce.ATTRIBUTE);
        if (nonce == null) {
            throw new IllegalStateException("CSP nonce was not initialized");
        }

        model.addAttribute("cspNonce", nonce);
        return "dashboard";
    }
}
~~~

This example assumes the filter ran for `/dashboard`. If the controller sees `null`, that signals a need to inspect security chain matching, filter order, or template serving rather than silently rendering a fixed nonce.

Across multiple MVC pages, populating the model can be extracted into a `@ControllerAdvice` with `@ModelAttribute` or a shared model mechanism. Either way, only the **single nonce generated** for the request is used to render each response.

### 5.4. Attaching the Nonce in a Thymeleaf Template

In `templates/dashboard.html`:

~~~html
<!doctype html>
<html lang="en" xmlns:th="http://www.thymeleaf.org">
<head>
    <meta charset="UTF-8">
    <title>Dashboard</title>
    <link rel="stylesheet" th:href="@{/css/dashboard.css}">

    <!-- Only attach nonce to style blocks trusted by the application -->
    <style th:attr="nonce=${cspNonce}">
        .dashboard-title { font-weight: 700; }
    </style>
</head>
<body>
    <h1 class="dashboard-title">Dashboard</h1>
    <button id="reload" type="button">Reload</button>

    <!-- Same-origin scripts do not need a nonce when matching script-src 'self' -->
    <script th:src="@{/js/dashboard.js}" defer></script>

    <!-- Trusted inline script needs a nonce matching the CSP header -->
    <script th:attr="nonce=${cspNonce}">
        window.dashboardInitialized = true;
    </script>
</body>
</html>
~~~

After rendering, the browser receives `nonce="..."` attributes containing the actual value for that response. `th:attr="nonce=${cspNonce}"` is the syntax for placing a model attribute into an HTML attribute; do not put the literal string `${cspNonce}` into static HTML without Thymeleaf processing it.

Attach nonces only to scripts/styles the application **actively controls**. Never write a template that automatically attaches nonces to arbitrary user-entered HTML or script tags extracted from untrusted content. When rendering plain-text comments, use Thymeleaf's escaping expression:

~~~html
<p th:text="${comment}"></p>
~~~

Avoid replacing this with `th:utext` for user content that has not been properly sanitized: even when CSP blocks scripts, HTML injection can still alter the rendered interface.

## 6. Spring Security Reactive/WebFlux: Nonce in ServerWebExchange

WebFlux has no `HttpServletRequest` or `OncePerRequestFilter`; the principle remains the same as Servlet, except the HTTP request wrapper is `ServerWebExchange`, and the cross-cutting request processor is `WebFilter`.

### 6.1. WebFilter Generating the Nonce and CSP Header

Reusing the `CspNonce` utility defined in Section 4:

~~~java
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebFilter;
import org.springframework.web.server.WebFilterChain;
import reactor.core.publisher.Mono;

@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
public final class CspNonceWebFilter implements WebFilter {

    @Override
    public Mono<Void> filter(ServerWebExchange exchange, WebFilterChain chain) {
        String nonce = CspNonce.create();

        // Per-request/response data, not a shared instance field.
        exchange.getAttributes().put(CspNonce.ATTRIBUTE, nonce);

        exchange.getResponse().getHeaders().set(
                "Content-Security-Policy",
                CspNonce.policy(nonce)
        );

        return chain.filter(exchange);
    }
}
~~~

`@Order(Ordered.HIGHEST_PRECEDENCE)` places the WebFilter early so the header is set before the response commits; actual ordering must still be reviewed alongside other WebFilters in the application. `@Component` registers the WebFilter with Spring once. Do not simultaneously configure another nonce-generating WebFilter or static CSP header writer for the same response unless they are designed to coordinate.

**Reactive execution note:** each `filter(...)` invocation receives a distinct `ServerWebExchange`. Store the nonce in `exchange.getAttributes()`, never in a shared field or `ThreadLocal`, because reactive execution can switch threads. Asynchronous Mono/Flux pipelines must obtain the nonce from the appropriate exchange/model rather than relying on the "current thread."

### 6.2. WebFlux Controller Passing the Nonce to the Model

~~~java
import org.springframework.stereotype.Controller;
import org.springframework.ui.Model;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.server.ServerWebExchange;

@Controller
public class ReactiveDashboardController {

    @GetMapping("/dashboard")
    public String dashboard(ServerWebExchange exchange, Model model) {
        String nonce = exchange.getAttribute(CspNonce.ATTRIBUTE);
        if (nonce == null) {
            throw new IllegalStateException("CSP nonce was not initialized");
        }

        model.addAttribute("cspNonce", nonce);
        return "dashboard";
    }
}
~~~

With Thymeleaf's view renderer for WebFlux, the template in Section 5.4 uses the exact same `${cspNonce}` from the model. There is no difference in HTML nonce syntax: the only difference is how the server stores and passes per-response data to the view.

### 6.3. Relationship with ServerHttpSecurity

CSP is a security header; Spring Security WebFlux also has a DSL like:

~~~java
http.headers(headers -> headers
    .contentSecurityPolicy(csp -> csp
        .policyDirectives("default-src 'self'; script-src 'self'")
    )
);
~~~

The snippet above uses a **static policy**, so it does not solve dynamic nonces on its own. With the dynamic WebFilter approach in Section 6.1, avoid simultaneously enabling static CSP config like the one above unless you have verified the final headers and all enforcing CSPs reaching the browser. Authentication/authorization, CSRF, CORS, HSTS, and session protection can still be configured in `ServerHttpSecurity` for their respective duties.

## 7. Why Should Nonces Not Be Stored in a Session, Singleton, or Database?

A common mistaken implementation is generating the nonce at application startup:

~~~java
// WRONG: reuses a single value for all responses over the application's lifetime.
private static final String CSP_NONCE = CspNonce.create();
~~~

Or storing the nonce in the HTTP session:

~~~java
// WRONG: shares a fixed nonce across different pages in a session.
session.setAttribute("cspNonce", CspNonce.create());
~~~

When a nonce repeats across multiple responses, an attacker may be able to learn or predict it from a previously viewed page, undermining the goal of "authorizing only the current response." Furthermore, if HTML and CSP headers are generated by separate layers, a long-lived nonce source can mask synchronization bugs between header and template.

| Storage Location | Should It Hold CSP Nonces? | Reason |
|---|---|---|
| `static final` field / singleton | No | Fixed reuse across multiple responses |
| HTTP session | No | Nonce persists per session instead of per response |
| Shared database / cache | Not for reusing nonces | Increases reuse risk and lifecycle confusion |
| Servlet `request.setAttribute(...)` | Yes | Data scoped to the HTTP request rendering the HTML |
| Reactive `exchange.getAttributes()` | Yes | Data scoped to the current ServerWebExchange |
| Template model | Yes, per request | Bridge from server code to trusted inline elements |

A nonce does not need long-term persistence after the response has rendered. Retaining it long-term creates extra state to manage, whereas the browser only needs the nonce of the document it received.

## 8. Caching, CDNs, ETag, and HTML Responses Containing Nonces

Per-response nonces naturally conflict with HTML caching systems that serve fixed content. Consider a reverse proxy caching the first response:

~~~http
Content-Security-Policy: script-src 'nonce-AAA'
~~~

~~~html
<script nonce="AAA">initializeDashboard();</script>
~~~

If the cache keeps serving **this exact header and body** to different clients, nonce `AAA` gets reused. If a CDN replaces only the header with `'nonce-BBB'` while still serving HTML with `nonce="AAA"`, inline scripts will be blocked due to the mismatch. Both setups must be avoided.

Architectural options:

- For dynamic/sensitive HTML pages, consider an appropriate cache policy such as `Cache-Control: private, no-store` if the application truly needs to prevent caching. Do not put `no-store` on all static assets unnecessarily.
- Cache **static JS/CSS files** normally; nonces typically pertain to HTML responses and do not require regenerating JS/CSS file contents per request.
- If you want shared HTML caching at a CDN, you need a strategy that generates a nonce and **transforms both header and HTML synchronously** for each served response; modifying only one side is insufficient.
- When `ETag`, `304 Not Modified`, edge-side rendering, or template streaming is involved, verify how the browser combines cached body/metadata so that CSP and in-body nonces never diverge or repeat indefinitely.
- Another option for **stable** inline scripts is a CSP **hash**, which does not rely on a per-response nonce; moving inline code to JS/CSS files is usually the most cache-friendly option of all.

**Practical verification rule:** inspect the *HTML response received by the browser*, not just the `nonce` variable in server logs. Behind a proxy/CDN, compare the final header and final markup from the same page load.

## 9. Easily Missed Flows: Login, Error, Redirect, and Streaming

In real applications, not all HTML passes through a simple controller:

| Scenario | What Can Happen | How to Check |
|---|---|---|
| Spring Security login page | HTML generated by framework/filter, not your Thymeleaf controller | Inspect CSP and nonce generation on the actual login form |
| 404/500 error pages | Error dispatch may traverse a different filter chain or come from container/proxy | Verify error headers and markup; do not assume MVC filters always run |
| 302 redirect followed by GET target | Two separate HTTP responses exist | The critical HTML policy belongs on the target page response; never reuse nonces across responses |
| Async/streaming controllers | Headers may commit before the final HTML chunk is written | Generate nonce/set CSP early; avoid altering headers post-commit |
| Multiple SecurityFilterChain beans | Page route handled by a different chain than the one with the filter | Identify which chain matches HTML routes and test those routes |
| Frontend on CDN, API on Spring Boot | CDN serves HTML while API returns only JSON | CSP must be set where HTML is served; API headers do not apply policies to frontend documents |
| HTML with dynamic fragments or third-party widgets | Fragments may not receive the same nonce | Design clear nonce propagation and grant it only to trusted fragments/scripts |

In Servlet, `OncePerRequestFilter` has specific rules for async/error dispatches; do not assume a sample filter automatically runs on every error path. In WebFlux, WebFilter ordering and response commit timing also matter. Test against the **actual response types users see** to avoid leaving critical pages unprotected.

## 10. Testing: Different Nonces Across Responses, Matching Within the Same Response

Simply checking that the CSP header is present is not enough. A proper test must verify **the link between the header and the HTML**.

### 10.1. Integration Test with Spring MVC/MockMvc

Assuming the application has `/dashboard`, the controller from Section 5, and test configuration allowing requests to that route:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import java.util.regex.Matcher;
import java.util.regex.Pattern;

import static org.junit.jupiter.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

@SpringBootTest
@AutoConfigureMockMvc
class CspNonceIntegrationTest {

    private static final Pattern NONCE_PATTERN =
            Pattern.compile("'nonce-([A-Za-z0-9+/]+)'");

    @Autowired
    MockMvc mvc;

    private String assertMatchingNonce() throws Exception {
        MvcResult result = mvc.perform(get("/dashboard")).andReturn();
        assertEquals(200, result.getResponse().getStatus());

        String policy = result.getResponse()
                .getHeader("Content-Security-Policy");
        assertNotNull(policy);

        Matcher matcher = NONCE_PATTERN.matcher(policy);
        assertTrue(matcher.find(), "CSP header must contain a nonce");
        String nonce = matcher.group(1);

        String html = result.getResponse().getContentAsString();
        assertTrue(html.contains("nonce=\"" + nonce + "\""),
                "HTML nonce must match the nonce in CSP header");
        return nonce;
    }

    @Test
    void nonceMatchesHtmlAndChangesBetweenResponses() throws Exception {
        String nonceA = assertMatchingNonce();
        String nonceB = assertMatchingNonce();
        assertNotEquals(nonceA, nonceB,
                "Two independent responses must use fresh nonces");
    }
}
~~~

If the route requires authentication, the test must set up appropriate mock authentication before expecting status 200; otherwise HTTP 302/401/403 reflects authorization rather than nonce correctness.

**Test limitation:** this checks that the server generates and passes nonces consistently. It does not prove the browser blocks all XSS vectors. Browser testing is needed to evaluate which scripts are permitted or actually blocked.

### 10.2. Testing with WebFlux/WebTestClient

In a WebFlux test with `WebTestClient` connected to an HTML route:

~~~java
import org.springframework.test.web.reactive.server.EntityExchangeResult;

import java.util.regex.Matcher;
import java.util.regex.Pattern;

import static org.junit.jupiter.api.Assertions.*;

EntityExchangeResult<String> result = webTestClient.get()
    .uri("/dashboard")
    .exchange()
    .expectStatus().isOk()
    .expectBody(String.class)
    .returnResult();

String policy = result.getResponseHeaders()
    .getFirst("Content-Security-Policy");
assertNotNull(policy);

Matcher matcher = Pattern
    .compile("'nonce-([A-Za-z0-9+/]+)'")
    .matcher(policy);
assertTrue(matcher.find());
assertTrue(result.getResponseBody()
    .contains("nonce=\"" + matcher.group(1) + "\""));
~~~

Add a second independent GET request and compare nonces just like the Servlet test. If the application uses HTML streaming, the body may need to be consumed differently; pick test utilities suited to that response mode.

### 10.3. Manual Verification in the Browser

1. Open DevTools → Network; select the HTML document request, inspect `Response Headers`, and locate `script-src 'nonce-...'`.
2. Inspect the HTML of **that exact response**; verify trusted `<script>`/`<style>` tags carry the matching nonce. Some browsers hide the `nonce` value from DOM `getAttribute`, so inspect the raw response source and how the browser represents the nonce attribute.
3. Reload the page as a new HTML request; verify the nonce changed.
4. In a controlled demo environment, inject a `<script>alert('demo')</script>` tag without a valid nonce; the browser must block it under the active enforcing CSP.
5. Verify trusted inline scripts/styles **with a matching nonce** still work.
6. Test `onclick="..."`, `onerror="..."`, and `style="..."` attributes. Nonces in `script-src`/`style-src` do not automatically grant permission to these attributes.
7. Test on target browsers and inspect all enforcing CSP headers, especially if a reverse proxy/CDN also attaches policies.

Do not evaluate solely by running code from the **DevTools Console**: code deliberately typed into the Console can face different rules from code parsed from HTML by the browser.

## 11. Diagnosing Nonce and Template Errors

| Symptom | Common Cause | How to Verify and Fix |
|---|---|---|
| Trusted script is still blocked | Nonce in HTML is missing, wrong, or does not match header | Compare CSP header and HTML from the exact same response |
| Reloading page keeps the same nonce | Nonce is constant, stored in session, or HTML/header is cached | Check nonce generator and all caching layers |
| Template renders literal `${cspNonce}` | HTML not processed by Thymeleaf or expression in wrong context | Check template resolver, model, and `th:attr` syntax |
| Controller reads `null` nonce | Filter did not run on route or ran in wrong order | Check chain mapping, filter registration, and attribute assignment |
| Two CSP headers exist, script stays blocked | Proxy or Spring Security adds another enforcing policy | Inspect all headers; unify the source responsible for CSP |
| Works locally, fails in production | CDN caches HTML, build differs, or nonce not propagated to template | Compare final response through proxy/CDN |
| Nonce valid on script yet `onclick` fails | Nonce does not authorize inline handlers | Refactor to `addEventListener` inside trusted JS |
| Nonce valid on `<style>` yet `style="..."` blocked | Nonce does not apply to style attributes | Move styles to CSS classes or evaluate a dedicated policy carefully |
| No CSP error on JS, yet API call fails | `connect-src` or API CORS mismatch | Separate connection CSP errors from CORS errors |
| Login/error pages lack nonce | Route bypasses normal page nonce mechanism | Inspect framework-generated responses and error dispatch |
| Multiple nonces generated per response | Header and view invoke generator separately, or filter runs twice | Generate **one nonce**, store on request/exchange, and reuse during rendering |

### What Not to Do as a "Quick Fix"

- **Do not add `'unsafe-inline'` to `script-src`** just to make an un-nonced script block run; it can authorize many inline XSS payloads.
- **Do not use a static nonce** or derive nonces from guessable data such as timestamps, user IDs, or session IDs.
- **Do not generate a new nonce inside each template fragment** if the CSP header carries a different nonce.
- **Do not automatically attach nonces to untrusted HTML** or arbitrary third-party scripts; attaching a nonce is granting execution authority.
- **Do not disable CSRF/CORS/session security** to troubleshoot CSP errors. They protect different surfaces in Spring Security.
- **Do not treat nonces as absolute proof against XSS:** a legitimate script with a DOM XSS flaw or a malicious script that somehow received a nonce can still execute.

## 12. Nonce, Hash, and Static Files: Choosing Based on Page Rendering

| Characteristic | Same-Origin External Script/Style | CSP Hash | CSP Nonce |
|---|---|---|---|
| Best suited for | JS/CSS separable into files | Stable inline blocks that rarely change | Inline blocks varying per response or needing SSR |
| Allowance condition | Source list such as `'self'` | Content matches hash in CSP | Element carries nonce matching header |
| Generate fresh value per response | No | No, if content stays constant | **Yes** |
| Interaction with HTML caching | Usually straightforward | Good when HTML/script is stable | Requires tight control of header/body/cache |
| Deployment risk | Overly broad sources or untrusted files | Hash mismatch after build/formatting | Nonce reuse, wrong element tagged, header/HTML mismatch |

For pages using only file-based JavaScript/CSS, configuring `script-src 'self'; style-src 'self'` can be much simpler than building a nonce pipeline. For stable inline blocks in cached HTML, CSP hashes are sometimes a better fit. Nonces shine when a page **genuinely needs trusted inline code** and the server controls synchronized per-response nonce generation.

`'strict-dynamic'` can be considered alongside nonces/hashes for dynamic script-loading systems; it is an advanced CSP mechanism that affects how host allowlists apply in supporting browsers. Do not enable it by default before clearly mapping the script-loading chain and browser compatibility.

## 13. Hands-On Exercise

**Context:** A Thymeleaf-rendered Spring Boot dashboard has a same-origin JS file and an inline block initializing UI state. The requirement is to keep the legitimate inline block working while blocking an injected script tag lacking a nonce.

1. Create a `CspNonce` utility class using `SecureRandom`, generating a fresh Base64 string per response and building the policy `script-src 'self' 'nonce-...'`.
2. For Servlet, register `CspNonceFilter` in the appropriate security chain, placing the nonce in a request attribute and the CSP header before the controller renders.
3. Pass the nonce from the request to the Thymeleaf model under `cspNonce`, attaching it to the trusted `<script>` block via `th:attr="nonce=${cspNonce}"`.
4. Issue two independent HTML requests; verify the nonces in headers differ and each matches its own response's HTML.
5. Test another script block without a nonce in a demo environment; observe the CSP error in the browser. Also try adding `onclick` to see that nonces do not allow inline handlers.
6. Enable a test HTML cache layer and analyze what happens if the cache returns an old nonce or replaces the header without updating the body.
7. Implement a WebFlux version using `WebFilter` and `ServerWebExchange`, proving the template receives the nonce without relying on `ThreadLocal`.
8. Check the login page, error pages, and final HTML responses if the system sits behind a reverse proxy/CDN; trace the path of both the nonce and CSP header.

**Self-assessment questions:**

1. Why must a CSP nonce not be held in a `static final` field or HTTP session?
2. Why must the header and template use a nonce generated **once** for the same response?
3. Does a nonce authorize `onclick`, `style="..."`, or `eval(...)`?
4. Does using `ContentSecurityPolicyHeaderWriter` with fixed `policyDirectives` automatically generate and pass nonces to templates?
5. In Servlet, how are request attributes and the model related? In WebFlux, what role does `ServerWebExchange` take?
6. Why can HTML caching cause nonce reuse or header/body mismatches?
7. When frontend HTML is served by a CDN and Spring Boot only provides APIs, where must the CSP nonce be generated?
8. When is moving inline scripts to static files or using hashes preferable to a nonce design?

## 14. Key Takeaways

**A CSP nonce must be fresh for every HTML HTTP response that needs it, unpredictable, and used consistently in both the CSP header and trusted `<script>`/`<style>` tags of that exact response.** Never generate a nonce once per application or login session, never put a fixed value in `policyDirectives(...)`, and never generate independent nonces inside separate template fragments.

With Spring Security Servlet, you can generate the nonce in a filter, store it in `HttpServletRequest`, and pass it to the Thymeleaf model. With Reactive/WebFlux, use `WebFilter` and `ServerWebExchange`. Both approaches must control response commit timing, cache/proxy behavior, security chains, and HTML serving paths. Nonces are one layer mitigating injected content impact; escaping/sanitization, CSRF, CORS, security headers, HSTS, HTTP firewall, and session protection still require dedicated design for their respective roles.
