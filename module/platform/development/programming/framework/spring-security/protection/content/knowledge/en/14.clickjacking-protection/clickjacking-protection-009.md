# Testing Embedding from Same-Origin and Cross-Origin Pages

## 1. Lab Objectives

In the **SPRING_SECURITY_HTTP_PROTECTION** module, learners apply Spring Security's HTTP and browser defenses for both **Servlet** and **Reactive/WebFlux**, and verify actual behavior rather than looking only at Java configuration. In the **Clickjacking Protection** chapter, a key requirement is proving the application stops *clickjacking* while still permitting legitimate business iframes.

Clickjacking occurs when a malicious website embeds an application UI in an `<iframe>` and arranges visual layers so users accidentally click a button or form on the target page. Even though external JavaScript cannot read a cross-origin DOM, that **does not automatically stop** user clicks from reaching the UI inside the iframe. The **`X-Frame-Options`** (XFO) and **CSP `frame-ancestors`** HTTP response headers let the target page control who may embed it.

We will test three response types from the application at `http://localhost:8080`:

| HTML endpoint | Anti-embedding policy | Intent |
| --- | --- | --- |
| `/protected/deny` | `X-Frame-Options: DENY` and `frame-ancestors 'none'` | Do not allow any page to embed. |
| `/protected/same` | `X-Frame-Options: SAMEORIGIN` and `frame-ancestors 'self'` | Allow iframes from same origin only. |
| `/protected/partner` | CSP `frame-ancestors 'self' http://localhost:9090`; no XFO emitted | Allow same origin and a portal on port 9090. |

Two parent page origins to test are **`http://localhost:8080` (same origin)** and **`http://localhost:9090` (cross-origin)**, plus `http://localhost:9091` as an **unauthorized** external source. The HTML pages contain only test markers, with no real sensitive actions.

After this lesson, you will be able to:

1. Predict which pages are allowed to embed an endpoint based on XFO/CSP.
2. Distinguish **an HTTP response loading successfully** from **a document rendering inside a frame**.
3. Set up same-origin, cross-origin, and multi-level iframe tests.
4. Test headers with **MockMvc** and **WebTestClient**, then verify in a browser/DevTools.
5. Diagnose issues caused by redirects, authorization, cookies, parent CSP, proxies, and overlapping policies.

## 2. Defining "Same Origin" Before Starting

For HTTP(S) URLs, an **origin** is defined by the tuple **scheme, host, and port**. Two paths on the same website do not change the origin, whereas changing scheme, hostname, or port can create a different origin.

Suppose the target document is at `http://localhost:8080/protected/same`:

| Parent page source | Same origin as target? | Why |
| --- | --- | --- |
| `http://localhost:8080/lab/same-parent` | Yes | Same HTTP, host `localhost`, port 8080. |
| `http://localhost:9090/frame-test.html` | No | Different port (9090 vs. 8080). |
| `http://localhost:9091/frame-test.html` | No | Different port (9091 vs. 8080). |
| `http://127.0.0.1:8080/page` | No | Host `127.0.0.1` differs from `localhost`. |
| `https://localhost:8080/page` | No | HTTPS differs from HTTP. |
| `http://localhost:8080/another-path` | Yes | Path is not part of the origin. |

**Same-site differs from same-origin.** `localhost:8080` and `localhost:9090` are **cross-origin** yet may share a site from a cookie standpoint; this exercise demonstrates origin-based iframe policies and **does not fully represent browser third-party cookie blocking between two real-world websites**.

Do not test `SAMEORIGIN` by changing only the path or using domains from the same company and assuming they are equivalent. In production, `https://portal.example.com` and `https://app.example.com` are two distinct origins.

## 3. How the Browser Decides Whether to Render an iframe

```mermaid
flowchart TD
    A["Parent page has iframe<br/>src to target document"] --> B{"Does parent's CSP frame-src<br/>allow loading?"}
    B -- "No" --> C["Blocked on parent side"]
    B -- "Yes or unrestricted" --> D["HTTP request to<br/>target document"]
    D --> E["Receive response, including<br/>XFO / CSP headers"]
    E --> F{"Does enforced frame-ancestors<br/>allow all ancestors?"}
    F -- "No" --> G["Do not render inside frame"]
    F -- "Yes" --> H["May render if not blocked<br/>by other conditions"]
    E -. "If no applicable CSP,<br/>browser checks XFO when supported" .-> I["Check DENY / SAMEORIGIN"]
    I --> G
    I --> H
```

The diagram simplifies the processing branches: on modern CSP-compliant browsers, **enforced `frame-ancestors` takes precedence over XFO**. When that directive is absent, valid XFO can still refuse embedding. Older browsers may not enforce CSP completely.

**Never treat HTTP `200 OK` as proof that the iframe rendered.** The browser may send the request and receive `200` with HTML, yet refuse to render after reading `X-Frame-Options` or `frame-ancestors`. The error typically appears in **DevTools Console** rather than as a `403` in Network.

### Two Directions of iframe Policy

- **`frame-ancestors` on the child page** decides *who may embed the child page*.
- **`frame-src` on the parent page** decides *where the parent page may load iframes from*.

When the parent page has no CSP `frame-src` or restrictive fallback via `child-src`/`default-src`, the parent side may not block the iframe request. Even then, the child page retains the right to refuse being embedded. CORS/`Access-Control-Allow-Origin` does not substitute for these two directives.

## 4. Expected Result Matrix to Predict Before Testing

A solid configuration must permit the right legitimate parent pages and reject unauthorized parent pages.

| Parent page | `/protected/deny` | `/protected/same` | `/protected/partner` |
| --- | --- | --- | --- |
| `http://localhost:8080` | **Blocked** despite same origin | **Allowed** | **Allowed** via `'self'` |
| `http://localhost:9090` | **Blocked** | **Blocked** due to different origin | **Allowed** because portal is in CSP |
| `http://localhost:9091` | **Blocked** | **Blocked** | **Blocked** because not in CSP |

The implicit condition for "Allowed" cells is that the target page loads cleanly, the user is authorized, the parent's CSP does not block the iframe source, and factors like cookies/sandboxing do not break the flow. "Blocked" means **the browser refuses to render the document inside the frame**, not necessarily that no request was sent.

To verify policy accuracy, test:

- **Positive cases:** same-origin embeds `SAMEORIGIN`, and portal 9090 embeds `/protected/partner`.
- **Negative cases:** same-origin cannot embed `DENY`; 9090 cannot embed `SAMEORIGIN`; 9091 cannot embed `/protected/partner`.
- **Outside iframe:** open all three URLs directly to distinguish rendering blocks from endpoint errors.
- **Nested frames:** 9091 embeds a 9090 page, and 9090 embeds `/protected/partner`; the child page must block because ancestor 9091 is unauthorized.

## 5. Preparing a Test Spring Boot Servlet Application

This example uses Spring Security with `HttpSecurity` and multiple `SecurityFilterChain` beans. `permitAll()` below **is solely for a lab with dummy content**, making it easy to observe headers without configuring login. **Never apply `permitAll()` to real account or data pages**; production must enforce proper authentication, authorization, and CSRF.

### 5.1. Security Configuration for the Three Endpoints

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class FrameLabSecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain sameOriginFrame(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/protected/same")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().permitAll())
            .headers(headers -> headers
                .frameOptions(frame -> frame.sameOrigin())
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives("frame-ancestors 'self'")))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain partnerFrame(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/protected/partner")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().permitAll())
            .headers(headers -> headers
                .frameOptions(frame -> frame.disable())
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives(
                        "frame-ancestors 'self' http://localhost:9090")))
            .build();
    }

    @Bean
    @Order(3)
    SecurityFilterChain defaultPages(HttpSecurity http)
            throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().permitAll())
            .headers(headers -> headers
                .frameOptions(frame -> frame.deny())
                .contentSecurityPolicy(csp -> csp
                    .policyDirectives("frame-ancestors 'none'")))
            .build();
    }
}
```

The three chains establish three protection levels:

1. `/protected/same`: allows ancestors matching the response's origin.
2. `/protected/partner`: allows same-origin and `http://localhost:9090`; disables default XFO specifically to avoid conflicts with the external origin.
3. `/protected/deny` and all other URLs: blocks every iframe using `DENY` and `'none'`.

Spring Security normally adds `X-Frame-Options: DENY` by default when security headers are enabled. `frameOptions(frame -> frame.disable())` in **chain 2** stops writing XFO only for that request group without disabling CSP or other security headers.

Never use `headers(headers -> headers.disable())` just to open one iframe; it disables all other protective headers managed by Spring Security.

### 5.2. Creating Three Target Pages with a Test Marker

A controller returns harmless HTML. The same marker is used across all three URLs so we observe **differences caused by headers**, not HTML content:

```java
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class FrameLabController {

    @GetMapping(
        value = {"/protected/deny", "/protected/same", "/protected/partner"},
        produces = MediaType.TEXT_HTML_VALUE)
    public String protectedDemo() {
        return """
            <!doctype html>
            <html lang="en">
            <head><meta charset="utf-8"><title>Frame target</title></head>
            <body>
                <h1 id="frame-marker">Demo content rendered</h1>
                <button type="button">Mock button, processes no data</button>
            </body>
            </html>
            """;
    }

    @GetMapping(
        value = "/lab/same-parent",
        produces = MediaType.TEXT_HTML_VALUE)
    public String sameOriginParent() {
        return """
            <!doctype html>
            <html lang="en">
            <head><meta charset="utf-8"><title>Parent same origin</title></head>
            <body>
                <h1>Parent page on port 8080</h1>
                <iframe id="deny" src="/protected/deny"
                        title="Deny" width="600" height="130"></iframe>
                <iframe id="same" src="/protected/same"
                        title="Same origin" width="600" height="130"></iframe>
                <iframe id="partner" src="/protected/partner"
                        title="Partner" width="600" height="130"></iframe>
            </body>
            </html>
            """;
    }
}
```

`"""` text blocks require **Java with text-block support (Java 15 or newer)**; this is illustrative demo code for a modern Spring Boot project. Applications can use separate HTML templates instead of returning strings from a controller. When opening `http://localhost:8080/protected/deny` directly, the marker still displays because XFO/CSP `frame-ancestors` governs **embedding**, not top-level navigation.

## 6. Creating Two Cross-Origin Parent Pages

On two separate static servers—one on `http://localhost:9090` and one on `http://localhost:9091`—serve the same `frame-test.html` content below. Any test web server works as long as the browser genuinely hits those two ports; **do not open the file via `file://`** because local file origins do not match the HTTP origins of this lab.

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Cross-origin iframe test</title>
</head>
<body>
  <h1>Testing iframes from a cross-origin parent page</h1>
  <h2>DENY Endpoint</h2>
  <iframe id="deny"
    src="http://localhost:8080/protected/deny"
    title="Deny" width="600" height="130"></iframe>

  <h2>SAMEORIGIN Endpoint</h2>
  <iframe id="same"
    src="http://localhost:8080/protected/same"
    title="Same origin" width="600" height="130"></iframe>

  <h2>Endpoint Allowing Portal 9090</h2>
  <iframe id="partner"
    src="http://localhost:8080/protected/partner"
    title="Partner" width="600" height="130"></iframe>
</body>
</html>
```

**Why must pages 9090 and 9091 use absolute URLs?** Using `src="/protected/same"` would make the browser request `localhost:9090/protected/same` or `localhost:9091/protected/same`. You would be hitting the wrong server and could mistake a `404` error for an anti-embedding block.

When opening `http://localhost:8080/lab/same-parent`, all three iframes use same-origin 8080 URLs. When opening `http://localhost:9090/frame-test.html`, the iframes target 8080 while the parent page is 9090, so only `partner` is permitted to render. On 9091, all three must be blocked.

## 7. Running Tests in the Browser and DevTools

### Step 1. Test Endpoints Directly

Open each in turn:

```text
http://localhost:8080/protected/deny
http://localhost:8080/protected/same
http://localhost:8080/protected/partner
```

If all three display `Demo content rendered` in a **direct tab**, the controller works. If you get `404`, `500`, or an auth failure, fix the request flow before evaluating XFO/CSP.

### Step 2. Test the Same-Origin Parent Page

Open `http://localhost:8080/lab/same-parent`:

- `deny`: does not render the marker, even though the parent is same-origin.
- `same`: renders the marker.
- `partner`: renders the marker because CSP declares `'self'`.

This is a mandatory test to confirm `DENY` behaves **differently from** `SAMEORIGIN`.

### Step 3. Test the Valid Cross-Origin Parent Page

Open `http://localhost:9090/frame-test.html`:

- `deny`: blocked.
- `same`: blocked due to different port.
- `partner`: renders the marker because `http://localhost:9090` is in `frame-ancestors`.

### Step 4. Test the Unauthorized Cross-Origin Parent Page

Open `http://localhost:9091/frame-test.html`. All three iframes must be refused. If `partner` still renders, check whether CSP was sent on the real response or if the test build accidentally used an overly broad CSP such as `frame-ancestors http:` or `frame-ancestors *`.

### Step 5. Inspect Network and Console

In **DevTools → Network**, select the request for **each iframe URL itself**. Verify headers on the **target response**:

```http
# /protected/deny
X-Frame-Options: DENY
Content-Security-Policy: frame-ancestors 'none'

# /protected/same
X-Frame-Options: SAMEORIGIN
Content-Security-Policy: frame-ancestors 'self'

# /protected/partner
Content-Security-Policy: frame-ancestors 'self' http://localhost:9090
```

Lines starting with `#` above are just grouping comments for the example, not real HTTP headers. For `/protected/partner`, the expected result is **no `X-Frame-Options` emitted by the application**.

In the **Console** tab, look for messages referencing `X-Frame-Options` or CSP `frame-ancestors`. Exact message wording varies by browser/version; rely on the meaning of the message and headers rather than exact text matching.

**Important:** the child page can return HTTP `200 OK` and still fail to render. Testing must inspect **actual headers**, **Console**, and the **marker inside the frame**.

## 8. Testing Response Headers with MockMvc (Servlet)

With `spring-security-test` and `MockMvc`, you can catch regressions caused by matcher changes or header misconfiguration. The snippet below is the **test body**, requiring `MockMvc` setup, the demo controller, and static imports from `MockMvcRequestBuilders`/`MockMvcResultMatchers`:

```java
mockMvc.perform(get("/protected/deny"))
    .andExpect(status().isOk())
    .andExpect(header().string("X-Frame-Options", "DENY"))
    .andExpect(header().string(
        "Content-Security-Policy", "frame-ancestors 'none'"));

mockMvc.perform(get("/protected/same"))
    .andExpect(status().isOk())
    .andExpect(header().string("X-Frame-Options", "SAMEORIGIN"))
    .andExpect(header().string(
        "Content-Security-Policy", "frame-ancestors 'self'"));

mockMvc.perform(get("/protected/partner"))
    .andExpect(status().isOk())
    .andExpect(header().doesNotExist("X-Frame-Options"))
    .andExpect(header().string(
        "Content-Security-Policy",
        "frame-ancestors 'self' http://localhost:9090"));
```

This is an **HTTP header test**, not a browser simulation. It proves the security chain produces the expected response; it **does not yet prove** page 9090 can embed, page 9091 is blocked, or nested iframes work properly.

In real applications whose CSP includes `default-src`, `script-src`, or other directives, assert the **required `frame-ancestors` directive** rather than always matching the full string verbatim. In multi-chain systems, also test routes just outside the exception scope—such as `/protected/partner-other`—to prevent unintended embedding exposure.

## 9. Testing Response Headers with WebTestClient (Reactive)

Spring Security WebFlux uses `ServerHttpSecurity` and `SecurityWebFilterChain` instead of `HttpSecurity`. With equivalent protection, WebFlux also defaults XFO to `DENY` unless customized. The header sections for the three policy groups can be written as:

```java
// Snippet for a SecurityWebFilterChain applied
// specifically to /protected/same:
.headers(headers -> headers
    .frameOptions(frame -> frame.mode(
        XFrameOptionsServerHttpHeadersWriter.Mode.SAMEORIGIN))
    .contentSecurityPolicy(csp -> csp
        .policyDirectives("frame-ancestors 'self'")))

// Snippet for the /protected/partner chain:
.headers(headers -> headers
    .frameOptions(frame -> frame.disable())
    .contentSecurityPolicy(csp -> csp
        .policyDirectives(
            "frame-ancestors 'self' http://localhost:9090")))

// Snippet for the default chain:
.headers(headers -> headers
    .frameOptions(frame -> frame.mode(
        XFrameOptionsServerHttpHeadersWriter.Mode.DENY))
    .contentSecurityPolicy(csp -> csp
        .policyDirectives("frame-ancestors 'none'")))
```

`XFrameOptionsServerHttpHeadersWriter` lives in `org.springframework.security.web.server.header`. These snippets are **the `headers(...)` branches of three separate chains**, not a standalone Java block. In WebFlux, use `securityMatcher(new PathPatternParserServerWebExchangeMatcher("/protected/same"))` for the same-origin group and a matching matcher for partner, plus a lower-priority default chain.

Test body with `WebTestClient` and accessible demo routes:

```java
webTestClient.get().uri("/protected/deny")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals("X-Frame-Options", "DENY")
    .expectHeader().valueEquals(
        "Content-Security-Policy", "frame-ancestors 'none'");

webTestClient.get().uri("/protected/same")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals("X-Frame-Options", "SAMEORIGIN")
    .expectHeader().valueEquals(
        "Content-Security-Policy", "frame-ancestors 'self'");

webTestClient.get().uri("/protected/partner")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().doesNotExist("X-Frame-Options")
    .expectHeader().valueEquals(
        "Content-Security-Policy",
        "frame-ancestors 'self' http://localhost:9090");
```

If a real application requires login, Servlet tests use `.with(user("tester"))` in MockMvc; Reactive tests use `.mutateWith(mockUser("tester"))` in WebTestClient via `spring-security-test` utilities. Supply appropriate authorities and verify the endpoint returns the expected HTML, avoiding mistaking a login page for the target embeddable page.

## 10. End-to-End Testing with Playwright

HTTP tests do not simulate the browser verifying the **parent page's** origin, because a standalone HTTP request has no concept of ancestor pages. To complement them, create end-to-end tests with Playwright on a test machine running all three servers.

The example below uses **TypeScript and Playwright Test**, assuming iframe IDs `deny`, `same`, and `partner` as in the HTML above, and `id="frame-marker"` on the child page.

```typescript
import { test, expect } from "@playwright/test";

test("same-origin iframe: DENY blocks, SAMEORIGIN allows", async ({ page }) => {
  await page.goto("http://localhost:8080/lab/same-parent", {
    waitUntil: "load"
  });

  await expect(
    page.frameLocator("iframe#same").locator("#frame-marker")
  ).toBeVisible();

  await expect(
    page.frameLocator("iframe#partner").locator("#frame-marker")
  ).toBeVisible();

  await expect(
    page.frameLocator("iframe#deny").locator("#frame-marker")
  ).toHaveCount(0);
});

test("cross-origin iframe: only valid portal displays", async ({ page }) => {
  await page.goto("http://localhost:9090/frame-test.html", {
    waitUntil: "load"
  });

  await expect(
    page.frameLocator("iframe#partner").locator("#frame-marker")
  ).toBeVisible();

  await expect(
    page.frameLocator("iframe#same").locator("#frame-marker")
  ).toHaveCount(0);
  await expect(
    page.frameLocator("iframe#deny").locator("#frame-marker")
  ).toHaveCount(0);
});

test("origin outside allowlist cannot embed", async ({ page }) => {
  await page.goto("http://localhost:9091/frame-test.html", {
    waitUntil: "load"
  });

  for (const id of ["deny", "same", "partner"]) {
    await expect(
      page.frameLocator("iframe#" + id).locator("#frame-marker")
    ).toHaveCount(0);
  }
});
```

Checks asserting "marker not visible" are **behavioral signals** that must be paired with **header assertions** and Console/Network inspection to avoid false positives: a marker can be absent due to `404`, JavaScript errors, timeouts, or unloaded documents. `waitUntil: "load"` synchronizes the main page navigation, but does not replace checking the iframe response and rejection reason.

You can configure Playwright to run the same suite across supported Chromium, Firefox, and WebKit engines and compare differences as needed. **Never extrapolate compatibility for historical browser versions** from a single run on current engines.

## 11. Testing Nested iframes

Suppose `http://localhost:9091` embeds `http://localhost:9090/outer.html`, while `outer.html` embeds `http://localhost:8080/protected/partner`:

```text
http://localhost:9091            (top-level page, unauthorized)
  └── http://localhost:9090       (authorized portal)
        └── http://localhost:8080/protected/partner
```

In the partner page's response:

```http
Content-Security-Policy: frame-ancestors 'self' http://localhost:9090
```

Browsers enforcing `frame-ancestors` must check **all ancestors** of `/protected/partner`. Page 9090 is allowed, yet page 9091 is not, so **the innermost iframe is refused**. Having the authorized portal immediately above the target document **is not enough** to pass the policy.

This test highlights how CSP differs from inconsistent legacy browser behavior around `X-Frame-Options: SAMEORIGIN` in multi-level iframes. Never open `frame-ancestors http:` or wildcards to patch multi-level errors; only add new sources after verifying trust across the entire ancestor chain.

## 12. Checking Parent CSP and Conflicting Policy Scenarios

### 12.1. The Parent Page Can Block Its Own iframe

If page 9090 sends:

```http
Content-Security-Policy: frame-src 'none'
```

the portal **forbids itself from loading iframes** even though `/protected/partner` allows 9090 as an ancestor. This is a **parent-side error**, not a child-side `frame-ancestors` error.

If the portal needs to embed from 8080, the portal's CSP can declare:

```http
Content-Security-Policy: frame-src http://localhost:8080
```

However, the portal's `frame-src` **does not grant permission** for `/protected/deny` or `/protected/same` to be embedded from 9090. Both control directions remain independent.

### 12.2. Conflicting XFO and CSP

If `/protected/partner` simultaneously emits:

```http
X-Frame-Options: DENY
Content-Security-Policy: frame-ancestors 'self' http://localhost:9090
```

the policies are **inconsistent in intent**. Modern browsers compliant with enforced CSP prioritize `frame-ancestors` and may allow 9090 to embed; older XFO-only browsers may reject it. For endpoints needing external origins, follow the lab pattern: **omit XFO** on that endpoint, use an explicit CSP allowlist, and define browser support boundaries.

### 12.3. Multiple CSPs on the Response

If Spring Security sends:

```http
Content-Security-Policy: frame-ancestors http://localhost:9090
```

while a gateway adds:

```http
Content-Security-Policy: frame-ancestors 'none'
```

the browser enforces **both CSP policies**, and `'none'` still blocks the iframe. Multiple CSPs do not combine by taking the union of allowed sources. In DevTools, inspect **every `Content-Security-Policy` header**, not only the first line.

### 12.4. Meta and Report-Only Do Not Create Enforced Anti-Embedding Policies

`frame-ancestors` must be sent via the **`Content-Security-Policy` HTTP response header**. Placing it in:

```html
<meta http-equiv="Content-Security-Policy"
      content="frame-ancestors 'none'">
```

has no effect. Likewise, configuring only `Content-Security-Policy-Report-Only` does not block iframes. `default-src 'none'` also does **not** automatically substitute for `frame-ancestors 'none'`, because `frame-ancestors` has no fallback from `default-src`.

## 13. Diagnosing Unexpected Results

| Symptom | Possible cause | How to distinguish |
| --- | --- | --- |
| `/protected/same` blocked from same-origin page | Another CSP/XFO present; redirected URL or parent has different host/port | Compare URLs, final response, all CSPs, and Console. |
| `/protected/partner` blocked on 9090 | Proxy adds XFO/CSP; parent has `frame-src`; iframe nested under another ancestor | Inspect both parent/child responses and ancestor chain. |
| `/protected/partner` renders on 9091 | Enforced CSP missing; policy too broad; different response than expected | Inspect iframe response and `frame-ancestors` header. |
| Network shows 200 yet iframe is blank | Browser blocks render per XFO/CSP; or DOM/subresource load error | Read Console, check marker, verify URL and HTML response. |
| Iframe redirects to login | Cookie/session, third-party cookie, `SameSite`, unauthenticated user | Check post-redirect URL and sign in before testing framing. |
| Fails only on HTTPS production | Mixed content, HSTS, proxy-added headers, different origin from lab | Inspect live URL and security headers behind proxy. |
| Browser tests see no marker in any frame | Endpoint down, server unreachable, test runs too early, parent CSP blocks | Test direct navigation, Console/Network, and positive test cases. |

### Avoid Confusing Cookie Issues with Origin Issues

Two different ports on `localhost` are **cross-origin**, which suffices for testing `SAMEORIGIN`. However, `SameSite` cookies operate on **site**, not directly on port. Therefore, the 8080/9090 experiment may not expose third-party cookie behavior that occurs between two real websites.

In real environments, `SameSite=Strict`/`Lax` cookies or browser third-party cookie blocking can leave a CSP-permitted iframe **without a session**. Never hurriedly relax cookie settings site-wide just to make an iframe appear; first verify authentication design and associated CSRF risks.

### Checking the Post-Redirect URL

A request to `/protected/partner` may receive a `302` redirect to `/login`. The login page still sends `X-Frame-Options: DENY` or CSP `frame-ancestors 'none'` and refuses to render. This is the result of the **final response**, even though the initial request targeted an exception endpoint.

For login pages and sensitive operations, keeping embedding forbidden is usually appropriate. Consider top-level login or an explicit SSO flow instead of opening the entire login page inside an iframe.

## 14. Principles for Adding Tests to CI

- **Run header tests and browser tests together:** MockMvc/WebTestClient verifies the server emits the policy; the browser verifies enforcement against parent origins.
- **Include at least one positive case per exception:** if you only assert that an iframe does not appear, a `404` or stopped server can falsely make the suite PASS.
- **Test routes outside exceptions:** a similar path like `/protected/partner-other` must receive the default policy, catching overly broad matchers that accidentally open embedding.
- **Verify URLs and headers behind proxies:** app-level HTTP tests can PASS while a gateway/CDN injects a different XFO/CSP before the response reaches the browser.
- **Test same-origin, valid cross-origin, unauthorized cross-origin, and multi-level iframe parents.**
- **Keep authorization independent:** CSP allowing a portal as an ancestor never grants permission to read another account's or tenant's data.
- **Do not treat all browsers as identical:** run on supported versions; for legacy browsers, verify XFO/CSP handling and document limitations.

## 15. Self-Assessment Exercises

**Exercise A — Predict the outcome.** A widget at `https://app.example.com/chart` sends `X-Frame-Options: SAMEORIGIN` and `Content-Security-Policy: frame-ancestors 'self'`. It is embedded from `https://app.example.com/dashboard` and `https://portal.example.com/dashboard`. Which page is allowed? Why does sharing a domain family not guarantee same-origin?

**Exercise B — Diagnose a 200 OK.** An iframe returns `200 OK` in Network yet shows no content. List the steps to determine whether the cause is XFO/CSP, CSS/DOM, or a redirect to login.

**Exercise C — Single-portal exception.** `/embed/report` must allow `https://partner.example.org` to embed while `/account` must reject everyone. Write the expected XFO/CSP policies for both responses and propose a pair of browser tests.

**Exercise D — Two-level iframe.** Unauthorized page A embeds portal B, and B embeds report C. Report C lists only B in `frame-ancestors`. Will the report render, and why?

**Exercise E — Preventing false-negative tests.** A Playwright suite only asserts that the marker does not appear on an external page. The test app accidentally returns 404, yet the test still PASSES. Describe the positive check and header assertions that should be added.

**Hints:** A — only `app.example.com` is allowed; `portal.example.com` has a different host. B — check the final request, response headers, and Console before concluding. C — `/embed/report` uses CSP `frame-ancestors https://partner.example.org` without conflicting XFO; `/account` uses `DENY`/`'none'`. D — no, every ancestor must be permitted. E — verify direct URL navigation returns real content, add a valid-portal test asserting the marker is visible, and assert headers on the target response.

## 16. Conclusion

Clickjacking tests must prove **both sides of the policy**: iframes from authorized parent pages render when permitted, while iframes from unauthorized sources are rejected. URLs sharing scheme, host, and port are **same origin**; changing just the port creates a **cross-origin** context, though that alone does not simulate all cross-site cookie rules.

With Spring Security Servlet and Reactive, the reliable workflow is **configure XFO/CSP per endpoint → verify HTTP responses with MockMvc/WebTestClient → test iframes from independent parent pages in a browser → inspect Console/Network and verify responses through proxies**. A `200` status code does not prove an iframe rendered, just as a blank iframe does not automatically prove clickjacking protection is working. Solid verification requires **positive tests**, **negative tests**, and root-cause verification.
