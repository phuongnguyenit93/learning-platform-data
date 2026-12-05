# `X-XSS-Protection` and the Historical Role of Browser XSS Filters

In the **Upgrades and Compatibility** chapter of **SPRING_SECURITY_HTTP_PROTECTION**, the HTTP header `X-XSS-Protection` is a classic example of a security mechanism that was once widely used but is no longer suitable for modern browsers. It originally allowed websites to control the **built-in Cross-Site Scripting (XSS) filter in certain older browsers**. Today, re-enabling the filter can introduce risks, and many browsers have removed the mechanism entirely.

Modern Spring Security sends by default:

~~~http
X-XSS-Protection: 0
~~~

The value `0` instructs **supporting browsers to disable the legacy XSS filter**. It **does not mean Spring Security disables all XSS defenses**: real protection requires combining context-aware output encoding, safe DOM APIs, sanitization for allowed HTML, Content Security Policy (CSP), and data-flow testing. These principles apply to both Servlet and Reactive/WebFlux, alongside the module's other HTTP defenses such as CSRF, CORS, security headers, HSTS, HTTP firewall, and sessions.

After this lesson, learners will be able to:

1. Distinguish reflected, stored, and DOM-based XSS, and state precisely the problem legacy XSS filters tried to solve.
2. Understand `0`, `1`, `1; mode=block`, `1; report=...`, and browser support limits.
3. Explain why XSS Auditor was removed and why filters could alter page logic and leak information.
4. Preserve or customize the header in Spring Security Servlet/WebFlux with the right API, avoiding confusing `HeaderValue.DISABLED` with `xssProtection(...).disable()`.
5. Design a migration path to CSP and output encoding, test in real browsers, and address outdated scanner alerts.

## 1. What Is XSS and Why Did Browsers Once Have Filters?

**Cross-Site Scripting (XSS)** occurs when untrusted data is inserted into a page in a way that causes the browser to interpret it as executable code or directives rather than plain data. There are three typical forms:

| XSS Type | Source of untrusted data | Example | Relation to legacy XSS filters |
|---|---|---|---|
| **Reflected XSS** | URL parameters, forms, or requests echoed back in HTML in the same response | A controller concatenates `q` directly into a search results page | Legacy filters could detect *some* reflected patterns, but incompletely. |
| **Stored XSS** | Content persisted in a database, comments, forums, CMS, or profiles | One user posts dangerous HTML; another loads the page | Usually outside the scope of matching current request to response. |
| **DOM-based XSS** | Page JavaScript reads an untrusted value and passes it into a DOM sink | Reading `location.hash` and assigning to `innerHTML` | Reflected XSS filters do not cover client-side data flows. |

Consider this Spring MVC endpoint (intentionally flawed for explanation):

~~~java
// UNSAFE PATTERN: never use this as a production controller.
@GetMapping(value = "/search", produces = MediaType.TEXT_HTML_VALUE)
@ResponseBody
String search(@RequestParam String q) {
    return "<h1>Results for: " + q + "</h1>";
}
~~~

If `q` contains HTML characters, the browser may parse that data as HTML nodes or unwanted event handlers. **The root cause is concatenating unescaped data into an HTML context.**

Older browsers tried to detect traces of code flowing from request into response and strip or block the HTML. This mechanism relied purely on **heuristics**: browsers cannot know the business structure of every page, especially with multi-layer encoding or content generated after initial HTML load.

## 2. Timeline and Scope of XSS Filter / XSS Auditor

Several browsers previously included reflected filters:

- **Internet Explorer:** XSS Filter in older versions, notably IE8 and subsequent releases.
- **Chrome/Chromium:** `XSS Auditor`, attempting to detect reflected attack code from the request while parsing HTML.
- **Safari/WebKit:** previously supported header-controlled filtering in certain versions.
- **Firefox:** must not be assumed to have an equivalent XSS filter simply because the server sends the header. Rely on actual features of each browser and version rather than broad assumptions.

Sequence diagram illustrating the historical mechanism:

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser with legacy XSS filter
    participant S as Spring MVC or WebFlux
    U->>B: Open /search?q=...
    B->>S: GET /search?q=...
    S-->>B: HTML containing reflected string q
    B->>B: Compare request input against HTML
    alt Suspicious pattern detected
        B->>B: Strip part of content or block rendering
    else Not detected
        B->>B: Render normally
    end
~~~

Chromium documentation records announcing the intent to deprecate XSS Auditor on **July 15, 2019**, permanently disabling it on **August 5, 2019**, and removing it in **Chrome 78**. Reasons included known filter bypasses and the potential to cause **cross-site information leaks**. Therefore, sending `1; mode=block` today **does not mean modern Chrome runs XSS Auditor**.

Key compatibility point: version numbers and browser behavior change over time. **The list of browsers your organization actually supports** and real testing matter far more than a header line appearing in the Network tab.

## 3. Historical Header Values

`X-XSS-Protection` is a response header **outside modern HTTP standards**, currently marked *deprecated* and *non-standard* by MDN.

A response should use **at most one** of the options below:

~~~http
X-XSS-Protection: 0
~~~

~~~http
X-XSS-Protection: 1
~~~

~~~http
X-XSS-Protection: 1; mode=block
~~~

~~~http
X-XSS-Protection: 1; report=/security/xss-report
~~~

| Value | Historical meaning | Current recommendation |
|---|---|---|
| `0` | Disables the built-in XSS filter in supporting older browsers. | **Recommended if sending the header**; also modern Spring Security's default. |
| `1` | Enables filtering; browser may try to sanitize HTML/JS deemed malicious. | Do not use as a primary defense; risks breaking page logic. |
| `1; mode=block` | When reflected XSS is suspected, browser may refuse to render the entire page rather than partially stripping it. | Legacy compatibility option only; can cause false positives or side channels. |
| `1; report=URI` | Legacy Chromium-specific reporting when an attack is detected. | Do not treat as reliable telemetry in modern browsers; distinct from CSP reporting. |

Distinguish commonly confused meanings:

- `X-XSS-Protection: 0` disables only the **legacy filter**, not output encoding, CSP, `HttpOnly` cookies, CSRF, or authorization.
- `1; mode=block` has no direct relation to CSP directives `block-all-mixed-content` or `frame-ancestors`.
- `report=` is a legacy mechanism in certain browsers, distinct from `Content-Security-Policy-Report-Only`.
- **Omitting the header** can differ from **sending `0`** in some older browsers, which may have their own default filter state.
- In browsers that removed the filter, `0`, `1`, and `1; mode=block` may have no behavioral effect.

## 4. Why Can Enabling the Filter Create Vulnerabilities?

Legacy XSS filters did not merely “add extra protection”. Because they modified HTML/JavaScript automatically, they could force an otherwise safe page **down a different logic branch**.

Hypothetical example:

~~~html
<!-- Script initializing a protective guard. -->
<script>
  window.isDebugMode = false;
</script>

<!-- Later on the page: -->
<script>
  if (window.isDebugMode !== false) {
    openLegacyDebugPanel();
  }
</script>
~~~

In a legacy browser with a heuristic filter, an attacker could try crafting a request causing the first script to be **mistaken for reflected content** and stripped. The variable then remains uninitialized, `undefined !== false` evaluates to `true`, and the branch intended never to run may execute. This illustrates the **risk mechanism**, not a guarantee that an arbitrary payload succeeds on every browser.

Important consequences:

1. **False positives:** legitimate script-like strings cause normal pages to be altered or blocked.
2. **Altered application logic:** stripping a safe script snippet makes remaining code execute under the wrong state.
3. **Information leakage:** external sites can observe differences in blocking/loading behavior to infer information.
4. **Local denial of service:** `mode=block` can prevent users from loading legitimate pages.
5. **Inconsistent protection:** different browsers receive the same header yet behave differently.

Both MDN and OWASP recommend against relying on this filter; **strict CSP combined with context-aware data handling** is the current recommended defense.

## 5. Comparison with Modern Defense Layers

| Control | What does it mitigate/block? | Key limitations |
|---|---|---|
| `X-XSS-Protection` | Legacy reflected XSS filter in supporting browsers | No guarantee against stored or DOM XSS; deprecated. |
| **Context-aware output encoding** | Inserts untrusted text into HTML, attributes, URLs, JS, etc. as data | Must choose the right encoder per **target context**; no single escape function works everywhere. |
| **HTML sanitization** | Preserves valid rich text while stripping disallowed nodes/attributes/URLs | Must use a trusted library/policy instead of custom regexes. |
| **Safe DOM APIs** | Avoids execution when rendering dynamic data | `textContent`/`createTextNode` differ fundamentally from `innerHTML`. |
| **Content Security Policy (CSP)** | Restricts script sources and disallowed execution paths | Does not fix buggy code automatically; policies must be designed and tested properly. |
| `X-Content-Type-Options: nosniff` | Restricts browser MIME sniffing of scripts/styles | Distinct from XSS filters; requires accurate `Content-Type`. |
| `HttpOnly` / `Secure` / `SameSite` | Reduces cookie exposure via scripts, transport, and cross-site requests | Does not stop malicious scripts running in the same origin if XSS occurs. |
| **CSRF** | Prevents state-changing requests exploiting sessions | Does not replace XSS defenses; XSS scripts can bypass many CSRF assumptions. |
| **CORS** | Controls cross-origin JavaScript response reads | Does not prevent reflected XSS or replace server-side authorization. |

In particular, a page protected by CSRF and CORS **can still suffer XSS** if data is rendered unsafely. Conversely, an old XSS-filter header cannot stop data theft through API endpoints within the active session.

## 6. Current Spring Security Default: `X-XSS-Protection: 0`

Spring Security adds several HTTP response headers by default, including:

~~~http
Cache-Control: no-cache, no-store, max-age=0, must-revalidate
Pragma: no-cache
Expires: 0
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
X-XSS-Protection: 0
~~~

When a request is recognized as HTTPS, Spring Security may also emit HSTS. The list above excerpts relevant headers; customized deployments need not return every exact value verbatim.

Per Spring Security documentation, `X-XSS-Protection: 0` is an **intentional default** to disable legacy filters. Spring Security **does not set a default CSP** for every project because it cannot know which scripts, CDNs, iframes, and resources an application needs.

### Three Distinct Configuration Actions

| Configuration | Response emitted by Spring | Effect |
|---|---|---|
| Default or `HeaderValue.DISABLED` | `X-XSS-Protection: 0` | Instructs legacy filters to turn off. |
| `.xssProtection(xss -> xss.disable())` | **No header** emitted by this writer | Does not explicitly instruct older browsers to disable filtering. |
| `HeaderValue.ENABLED` or `ENABLED_MODE_BLOCK` | `1` or `1; mode=block` | Attempts to re-enable filtering in supporting browsers; generally not recommended. |

**Important note:** calling `disable()` on the header configurer means **stop emitting the header**, whereas enum value `DISABLED` means **send `0`**. Do not confuse this with `headers.disable()`, which disables all security headers managed by Spring Security.

## 7. Spring Security Servlet Configuration

### 7.1. Keeping or Explicitly Declaring `0`

In Spring Security 6/7, you can rely on the default or declare it explicitly for audit clarity:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.XXssProtectionHeaderWriter;

@Configuration
class ServletSecurityConfiguration {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/", "/search").permitAll()
                .anyRequest().authenticated())
            .headers(headers -> headers
                .xssProtection(xss -> xss.headerValue(
                    XXssProtectionHeaderWriter.HeaderValue.DISABLED
                ))
            );

        return http.build();
    }
}
~~~

Expected header:

~~~http
X-XSS-Protection: 0
~~~

This example illustrates header configuration; in real applications, retain authentication, CSRF, session/logout, and authorization per business needs. Choosing `0` is never a reason to disable CSRF.

### 7.2. Omitting Only This Header When Justified

If you need to stop emitting this header at the Spring Security layer:

~~~java
http.headers(headers -> headers
    .xssProtection(xss -> xss.disable())
);
~~~

This disables only the **`X-XSS-Protection`** writer; other default security headers remain active per configuration. However, a CDN, proxy, or another servlet filter may still inject the header downstream. Verify against public URLs.

### 7.3. Configuring `mode=block` Only for Legacy Research

~~~java
http.headers(headers -> headers
    .xssProtection(xss -> xss.headerValue(
        XXssProtectionHeaderWriter.HeaderValue.ENABLED_MODE_BLOCK
    ))
);
~~~

Corresponding response:

~~~http
X-XSS-Protection: 1; mode=block
~~~

This is a **legacy compatibility example**, not a pattern for new products. If supporting a very old browser is mandatory, know its exact version, filter behavior, test for false positives, and keep a rollback plan.

## 8. Reactive/WebFlux Configuration

The Reactive API uses `ServerHttpSecurity` and a writer from a different package than Servlet:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.header.XXssProtectionServerHttpHeadersWriter;

@Configuration
class ReactiveSecurityConfiguration {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .pathMatchers("/", "/search").permitAll()
                .anyExchange().authenticated())
            .headers(headers -> headers
                .xssProtection(xss -> xss.headerValue(
                    XXssProtectionServerHttpHeadersWriter.HeaderValue.DISABLED
                ))
            )
            .build();
    }
}
~~~

To omit the header in WebFlux:

~~~java
http.headers(headers -> headers
    .xssProtection(xss -> xss.disable())
);
~~~

If demonstrating the legacy configuration:

~~~java
http.headers(headers -> headers
    .xssProtection(xss -> xss.headerValue(
        XXssProtectionServerHttpHeadersWriter.HeaderValue.ENABLED_MODE_BLOCK
    ))
);
~~~

Never confuse Servlet's `XXssProtectionHeaderWriter` with Reactive's `XXssProtectionServerHttpHeadersWriter`. In both models, test the final response in browsers—the server only emits the header while the browser decides whether any filter runs.

## 9. Migrating from Legacy Configuration

A long-lived application might use legacy Java DSL chains or XML configuration, such as:

~~~xml
<!-- Historical configuration example -->
<headers>
    <xss-protection headerValue="1; mode=block" />
</headers>
~~~

When upgrading to the lambda API, **never mechanically copy `ENABLED_MODE_BLOCK`** just to keep scanner output unchanged. Re-evaluate the policy based on the browsers actually supported.

Recommended process:

1. **Inventory:** locate `X-XSS-Protection`, `xssProtection`, `XXssProtectionHeaderWriter`, `ENABLED_MODE_BLOCK`, CDN/gateway header rules, and custom filters.
2. **Identify browser targets:** list supported engines/versions explicitly, especially if Internet Explorer or older WebKit remains required.
3. **Assess real XSS vectors:** audit HTML-concatenating controllers, Thymeleaf `th:utext`, rich text, DOM sinks like `innerHTML`, and URL/JSON flows.
4. **Choose header state:** most modern apps should keep default `0` per OWASP/Spring Security. If omitting the header, understand legacy browser differences.
5. **Build CSP:** start with Report-Only, monitor violations, fix inline scripts and CDN dependencies, then move to enforcement.
6. **Test both web stacks if used:** Servlet with MockMvc; Reactive with WebTestClient; public paths through proxies/CDNs that may alter headers.
7. **Roll out in phases:** re-verify login/logout, OAuth redirects, iframes, third-party scripts, CSRF token flows, and legitimate features.
8. **Update scanners/team standards:** retire outdated rules automatically demanding `1` or `mode=block`.

| Observed state | Practical handling | Mistake to avoid |
|---|---|---|
| `X-XSS-Protection: 1` | Review historical reason; switch to `0` once legacy requirements are gone. | Treating an enabled filter as proof XSS is fixed. |
| `X-XSS-Protection: 1; mode=block` | Check whether target browsers still support it; replace with CSP/encoding and `0` default. | Assuming modern Chrome blocks like pre-2019 builds. |
| Header absent | Check product requirements and browser behavior; keep default `0` or document omission. | Reporting “XSS enabled” solely from header absence. |
| Header overwritten by CDN | Pick one owner, fix edge policy, and measure public responses. | Changing Spring without checking CDN config. |
| `headers.disable()` used just to drop XSS header | Replace with `xssProtection(...).disable()` if omitting only this header. | Stripping HSTS, `nosniff`, frame, and cache headers too. |

## 10. CSP and Output Encoding Are the Foundation of Modern XSS Defense

### 10.1. CSP Constrains Execution Instead of Guessing Payloads

A starting policy **for apps needing no inline JavaScript**:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
X-XSS-Protection: 0
X-Content-Type-Options: nosniff
~~~

Meaning:

- `script-src 'self'` restricts scripts to same-origin in this example and disallows inline scripts.
- `object-src 'none'` blocks legacy plugin/object embeds.
- `base-uri 'self'` restricts altering how the browser resolves relative URLs in the document.
- `frame-ancestors 'none'` prevents the page from being framed (adjust if business rules permit iframes).
- `X-Content-Type-Options: nosniff` enforces MIME compliance, distinct from legacy XSS filters.

This example is **conditional**: apps using CDNs, third-party scripts, WebSockets, iframes, or inline scripts need a tailored policy—copying verbatim can break features.

For Servlet:

~~~java
http.headers(headers -> headers
    .xssProtection(xss -> xss.headerValue(
        XXssProtectionHeaderWriter.HeaderValue.DISABLED
    ))
    .contentSecurityPolicy(csp -> csp.policyDirectives(
        "default-src 'self'; script-src 'self'; "
      + "object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
    ))
);
~~~

Similarly for Reactive:

~~~java
http.headers(headers -> headers
    .contentSecurityPolicy(csp -> csp.policyDirectives(
        "default-src 'self'; script-src 'self'; "
      + "object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
    ))
);
~~~

In both examples, Spring Security **does not auto-generate dynamic nonces** wired into application templates. If authorized inline scripts are used, generate a **fresh per-response** random nonce or exact hash rather than opening `'unsafe-inline'`.

### 10.2. Gradual Rollout via Report-Only

During observation:

~~~http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; report-uri /csp-reports
~~~

Report-Only reports violating scripts without **blocking execution**. After resolving legitimate violations and browser compatibility issues, switch to `Content-Security-Policy` to enforce. CSP report collection must limit sensitive data and volume; `report-uri` or `report-to` browser support varies and should not be treated as guaranteed telemetry.

### 10.3. Context-Aware Output Encoding

| Injection context | Solution |
|---|---|
| HTML text | Auto-escaping template engine (e.g., Thymeleaf `th:text`) or HTML text encoder. |
| HTML attribute | Attribute-specific encoder and properly quoted attribute structure. |
| URL | Validate scheme/host/path and URL-encode components; HTML escaping alone does not block `javascript:`. |
| JavaScript string | Avoid direct interpolation; serialize contextually; never substitute an HTML encoder for a JS encoder. |
| DOM text | `textContent` or `createTextNode`. |
| Rich text allowing HTML | Use a sanitizer with an allowlist policy per node/attribute/URL. |

JavaScript example:

~~~javascript
// Text from the API is rendered strictly as text.
const message = apiResponse.message;
document.querySelector("#notice").textContent = message;

// Never do this with untrusted messages:
document.querySelector("#notice").innerHTML = message;
~~~

Thymeleaf example:

~~~html
<!-- query is inserted as text and escaped -->
<h1 th:text="${query}">Search keyword</h1>

<!-- th:utext does not escape HTML; never apply directly to raw input -->
~~~

Note: when HTML renders stored content from other users, **stored data remains untrusted input**; living in a database does not make it safe.

## 11. Testing in Spring Security and Browsers

### 11.1. Servlet: MockMvc Verifies Headers

Assuming the project has a `GET /search` endpoint returning HTTP 200 and the Servlet config from section 7, with `spring-security-test`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class XssHeaderServletTest {

    @Autowired MockMvc mvc;

    @Test
    void springSecurityWritesLegacyFilterOff() throws Exception {
        mvc.perform(get("/search").param("q", "abc"))
            .andExpect(status().isOk())
            .andExpect(header().string("X-XSS-Protection", "0"))
            .andExpect(header().string("X-Content-Type-Options", "nosniff"));
    }
}
~~~

This test checks only the **HTTP response emitted by the app**. It does not prove browsers turned off/on a filter or that XSS is handled safely. If configured to omit the header instead of sending `0`, replace the assertion with:

~~~java
.andExpect(header().doesNotExist("X-XSS-Protection"));
~~~

### 11.2. Reactive: WebTestClient

Hypothetical WebFlux project with a `GET /search` handler returning 200:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.reactive.AutoConfigureWebTestClient;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
@AutoConfigureWebTestClient
class XssHeaderReactiveTest {

    @Autowired WebTestClient client;

    @Test
    void reactiveSecurityWritesLegacyFilterOff() {
        client.get().uri("/search")
            .exchange()
            .expectStatus().isOk()
            .expectHeader().valueEquals("X-XSS-Protection", "0");
    }
}
~~~

To run this test, you need a real WebFlux application and matching endpoint. Avoid mixing Servlet and Reactive dependencies to test a feature independent of controllers.

### 11.3. Headers Observed from Public URLs

Proxies or CDNs can add or overwrite headers, so inspect the real response via the public URL:

~~~bash
curl -sS -D - -o /dev/null https://app.example.com/search?q=abc
~~~

Verify against the test environment origin:

- Does `X-XSS-Protection` appear **once** with the decided value?
- Does the CDN re-inject `1` even when Spring sends `0`?
- Do CSP, HSTS, `X-Content-Type-Options`, and `Cache-Control` remain accurate behind the proxy?
- Do `401/403` responses, login redirects, HTML, and JSON carry intended headers?
- Does the browser enforce CSP, report violations, and render the UI properly?

**`curl` does not run browser XSS filters or CSP.** It only verifies raw HTTP response bytes and headers.

### 11.4. Testing XSS Where Data Flows

In an authorized test environment, use inputs with special characters such as `<`, `>`, `"`, `'`, and `&`, tracing where data enters the DOM and responses:

1. **Reflected path:** test queries/forms and confirm HTML text is escaped without creating unexpected elements or handlers.
2. **Stored path:** save a comment/draft, log in as another test user, and confirm safe rendering.
3. **DOM path:** pass payloads via URL, `location.hash`, JSON APIs, or messages and inspect sinks (`innerHTML`, `eval`, `document.write`).
4. **CSP:** valid scripts run; disallowed scripts are blocked under CSP enforcement while Report-Only logs them.
5. **Other security policies:** confirm login/logout, CSRF, CORS, and sessions still behave properly after header changes.

Never evaluate solely by whether a scanner sees `X-XSS-Protection`: inspect **context and real impact**.

## 12. Troubleshooting During Upgrades or Deployment

| Symptom | Cause to investigate | Resolution |
|---|---|---|
| Scanner flags `X-XSS-Protection: 0` as risky | Outdated rule demanding `1; mode=block` | Cite OWASP/MDN and CSP/encoding evidence; update the rule rather than enabling legacy filters. |
| Spring test returns `0` yet browser sees `1` | CDN/gateway/custom filter adding the header | Designate one policy owner, remove overrides, test public URLs. |
| Header missing on one endpoint | Different route/chain, CDN cache, or error handler responding before filter | Compare origin vs. edge responses; identify chain/policy to apply. |
| Browser reports script errors after enabling CSP | `script-src` misses valid sources or inline JS lacks nonce/hash | Inspect CSP violations, fix scripts/nonces, use Report-Only before enforcing. |
| Site breaks only on legacy browsers | Legacy filter alters or blocks valid HTML | Check version, headers, console, and behavior after setting `0`. |
| HTML templates are safe yet SPA still has XSS | Dangerous DOM sinks (`innerHTML`, URL/JSON handling) | Switch to safe APIs/sanitization and test DOM paths. |
| Team wants to call `headers.disable()` to remove one header | Misunderstood config API | Use `xssProtection(xss -> xss.disable())` if omitting only that header; keep other defaults. |

In particular, if DevTools shows **“Refused to execute inline script”**, the cause is usually **CSP**, not evidence of XSS Auditor running. Check `script-src`, nonces/hashes, script sources, and the current browser.

## 13. Practical Exercise: App Behind a CDN Emitting Conflicting Headers

**Scenario:** an admin portal using Spring Security Servlet is upgraded behind a CDN. Spring returns:

~~~http
X-XSS-Protection: 0
~~~

Yet the CDN injects:

~~~http
X-XSS-Protection: 1; mode=block
~~~

The portal also has a search page rendering queries in HTML, database-stored comments, and an SPA using `innerHTML` to render API messages. Most workstations run modern Chromium, while a few departments require a legacy browser.

**Questions:**

1. Why cannot the CDN's `mode=block` header be treated as proof of XSS protection?
2. Which data flows must be tested before completing the upgrade?
3. Which layer should own the header decision, and where must it be verified?
4. How should you handle the legacy-browser workstations?
5. Which changes reduce XSS while keeping login/logout and CSP stable?

**Solution Hints:**

- Pick one header owner; if appropriate for requirements, keep `0` from Spring Security and remove the `1; mode=block` rule at the CDN to avoid conflicting header values.
- Fix/refactor the search controller for context-aware HTML escaping; render stored comments safely or sanitize allowed rich text.
- Replace `innerHTML` with `textContent` for plain text messages; audit other DOM sinks and user-controlled URLs.
- Roll out CSP Report-Only to discover inline JS and third-party sources, remediate them, then enforce; retain `X-Content-Type-Options: nosniff` and other protections.
- Test both modern browsers and the **specifically identified** legacy browser. If legacy support remains mandatory, document filter behavior differences and header risks.
- Measure responses **after the CDN**, run Servlet/DOM tests, and confirm CSRF, CORS, sessions, and HTTP redirects are unaffected.

## 14. Release Checklist

| Check | Completion criteria |
|---|---|
| Headers from app and edge | Exact final value confirmed with no conflicting duplicates. |
| Browser targets | Supported versions listed with matching test results. |
| Reflected XSS | Every reflection point is context-appropriately output-encoded. |
| Stored XSS | Database-sourced data is rendered as untrusted input. |
| DOM-based XSS | Dangerous sinks replaced or guarded by trusted sanitization. |
| CSP | App-tailored policy rolled out via Report-Only then enforcement. |
| Spring Security Servlet/Reactive | Correct DSL/package chosen; other default security headers preserved. |
| Related features | Login, logout, CSRF, CORS, HSTS, cookies/sessions, and HTML pages work properly. |
| Scanners | Deprecated rules updated based on OWASP/MDN guidance. |
| Post-release checks | Monitor CSP violations, JS errors, and verify responses through CDN. |

## References

- [MDN — X-XSS-Protection header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-XSS-Protection): syntax, deprecation, security warnings, and browser compatibility.
- [OWASP — HTTP Security Response Headers Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html): recommends omitting or setting `X-XSS-Protection: 0`.
- [Chrome for Developers — Chrome 78 Deprecations and Removals](https://developer.chrome.com/blog/chrome-78-deps-rems): removal of XSS Auditor.
- [Chromium — XSS Auditor Design](https://new.chromium.org/developers/design-documents/xss-auditor/): reflected XSS detection approach and limitations.
- [Spring Security — Security HTTP Response Headers](https://docs.spring.io/spring-security/reference/features/exploits/headers.html): `X-XSS-Protection: 0` default and other protection layers.
- [Spring Security — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): configuring `XXssProtectionHeaderWriter` and CSP.
- [Spring Security — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): configuring `XXssProtectionServerHttpHeadersWriter`.
- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): context-aware encoding, sanitization, and safe sinks.
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP): CSP, nonces/hashes, and reporting.
