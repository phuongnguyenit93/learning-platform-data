# Content-Security-Policy and Report-Only Mode

> **Chapter:** Content Security Policy (CSP)  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. Learners configure both Servlet and Reactive, test web attack scenarios, and diagnose security conflicts during deployment.

## 1. Two CSP Modes Solving Two Different Stages

**Content Security Policy (CSP)** is a set of rules published by a server so the browser restricts resource sources and certain behaviors of a web document. For example, a policy can forbid inline JavaScript, allow scripts only from the same origin, limit API call endpoints, or prevent the page from being embedded in an iframe.

An application wants both to **stop dangerous behavior immediately** and to **observe the impact of a new policy before rolling it out**. Two HTTP response headers serve those goals:

| Header | Role | If a script violates this policy |
|---|---|---|
| `Content-Security-Policy` | **Enforcement** — enforcing policy | Browser blocks execution/loading per the violated directive and may emit notifications and reports |
| `Content-Security-Policy-Report-Only` | **Report-Only** — experimental, observation policy | Browser logs the violation, but **does not block solely due to this Report-Only policy** |

Example of two **separate** responses:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'
~~~

~~~http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'
~~~

The directive values look identical, yet the header name determines the consequence: **blocking** or **observing only**. A Report-Only policy is very useful for testing on a live system without breaking the UI yet. However, it is not a defensive barrier in place of an enforcing policy.

After this lesson, you will be able to:

1. Explain accurately the difference between enforcement and Report-Only when only one is present or both coexist.
2. Construct a directive string tailored to a Spring Security application's resources.
3. Configure and test both modes on Servlet and Reactive/WebFlux.
4. Collect, read, and evaluate violation reports with an understanding of limitations and privacy.
5. Plan a transition from observation to blocking, avoiding breaking the frontend or inadvertently loosening the policy.

## 2. How Does the Browser Apply Each Header Type?

Suppose a page contains an untrusted HTML snippet:

~~~html
<img src="/missing-image" onerror="alert('XSS demo')">
~~~

If the browser treats this snippet as HTML and processes the `onerror` attribute, it may attempt to run inline JavaScript. With `script-src 'self'` and no suitable inline allowance mechanism:

- **Only `Content-Security-Policy`:** the inline handler is typically blocked; the Console shows a violation message.
- **Only `Content-Security-Policy-Report-Only`:** the handler is not blocked by that policy, even though the browser may report a violation. Other defense layers or another enforcing policy might still stop it from running.
- **Both present:** the browser evaluates **every policy**. The enforcing policy determines whether the behavior is blocked; the Report-Only policy provides additional signal about the candidate policy under test.

~~~mermaid
flowchart TD
    A[Page receives HTTP response] --> B[Browser reads CSP headers]
    B --> C[Page requests to load or execute content]
    C --> D[Evaluate all enforcing policies]
    C --> E[Evaluate Report-Only policy]
    D --> F{Violates enforcing CSP?}
    F -- Yes --> G[Block behavior per CSP]
    F -- No --> H[Continue normal processing]
    E --> I[If violated: log / send report when supported and configured]
    G --> I
~~~

Report-Only **does not allow bypassing** an enforcing policy. If a response contains:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self' https://cdn.example.net; object-src 'none'
~~~

then a script at `https://cdn.example.net` **is still blocked** by the enforcing policy, even though the Report-Only policy considers that source valid. You cannot use Report-Only to "re-open" a resource rejected by an enforcing policy.

### A Single Response Can Contain Multiple Policies

If the server, Spring Security, and a reverse proxy all return multiple `Content-Security-Policy` headers, the browser applies **all enforcing policies**; one policy does not relax another. This is a common reason a frontend gets blocked even when one header being inspected appears to allow the source.

Similarly, multiple Report-Only policies can exist for observation. When analyzing violations, you must determine which policy the message belongs to. Do not try to troubleshoot by assuming the last-appearing policy overrides earlier ones.

## 3. Writing Directives for Enforcing and Experimental Policies

Both headers' values use CSP syntax: directives separated by `;`, each defining a group of sources or behaviors.

| Directive | What It Restricts | Deployment Notes |
|---|---|---|
| `default-src` | Fallback source for fetch directives that support fallback | Does not cover all directives |
| `script-src` | JavaScript sources and execution methods | `'self'` does not automatically allow inline scripts or handlers |
| `style-src` | CSS sources and inline style usage | CSS-in-JS or inline styles may be blocked |
| `img-src` / `font-src` | Image/font sources | Evaluate CDNs, external fonts, and data URLs based on need |
| `connect-src` | Script-initiated connections, e.g., `fetch`, XHR, and WebSocket | Must verify exact API origins or `wss://...` |
| `object-src` | `object`/`embed` content | Usually prefer `'none'` |
| `base-uri` | Value of the `<base>` tag | Declare explicitly; does not inherit `default-src` |
| `form-action` | Form submission targets | Declare explicitly; check payment/SSO flows |
| `frame-ancestors` | Pages allowed to embed **the current page** | Distinct from `frame-src`; does not inherit `default-src` |
| `report-to` / `report-uri` | Where violation reports are sent | Not a resource-loading permission directive |

Example enforcing policy for an application using only same-origin resources, calling same-origin APIs, and disallowing framing by other pages:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'
~~~

This policy **does not automatically allow** inline JavaScript, `onerror`, `onclick`, or a script from an external CDN. However, scripts on the allowed origin itself can still be dangerous if the application serves untrusted files. CSP must always accompany context-aware output encoding, avoiding unsafe DOM APIs, and managing script sources.

### High-Impact Mistakes

- Adding `'unsafe-inline'` to `script-src` can strip away the barrier against many forms of injected script content. Do not use it as a quick UI fix.
- Using `script-src *` or overly broad sources makes it easier for malicious scripts to satisfy the policy.
- Forgetting `form-action`, `base-uri`, or `frame-ancestors` under the assumption that `default-src` covers them.
- Putting CSP on JSON responses from a backend API but **not** on HTML responses returned by the frontend server/CDN. The document's policy must be received by the browser along with that document.
- Using `<meta http-equiv="Content-Security-Policy">` instead of an HTTP header when Report-Only is needed. **Report-Only is only available via HTTP headers**; meta tags do not support this mode. Meta tags also have other limitations, such as not supporting `frame-ancestors`.

## 4. Using Report-Only Before Turning On Blocking

An SPA page currently uses a script from `https://static.example.net`. The development team wants to gradually move all scripts to `'self'`. Enabling `script-src 'self'` immediately in enforcing mode could break the application.

Instead, keep the active enforcing policy and test the new policy:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' https://static.example.net; object-src 'none'; base-uri 'self'
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; report-uri /_csp/report
~~~

When the page loads the script from `https://static.example.net`:

1. The **enforcing** policy permits that source from CSP's perspective; the browser can proceed to load the script.
2. The **Report-Only** policy detects that the source does not match `script-src 'self'` and generates a violation.
3. The development team checks whether that script can be moved to the same origin or requires a genuine exception.
4. Once legitimate violations are addressed, the team replaces the enforcing policy with the stricter version.

Key takeaway: **a violation in Report-Only is not always an attack**. Violations can stem from developer-written scripts, third-party libraries, inline CSS, monitoring tools, browser extensions, or CDN misconfigurations.

### Both Modes in a Single Rollout

A controlled approach is using:

- **Enforced baseline:** a policy the application has verified as stable and is actively blocking with.
- **Report-Only candidate:** a stricter policy that needs measurement before replacing the baseline.

Do not use a Report-Only policy as grounds to conclude the website is already protected against every payload that violates it. Only an enforcing policy provides blocking enforcement.

## 5. Configuring Enforcement and Report-Only with Spring Security Servlet

Spring Security for Servlet provides CSP configuration via `HttpSecurity.headers(...).contentSecurityPolicy(...)`. The next two examples are **two choices for the same security chain**; do not chain both sequentially in a single DSL assuming the second will create an independent extra header.

### 5.1. Enabling Only Enforcing CSP

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfig {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http.headers(headers -> headers
            .contentSecurityPolicy(csp -> csp
                .policyDirectives(
                    "default-src 'self'; " +
                    "script-src 'self'; " +
                    "style-src 'self'; " +
                    "object-src 'none'; " +
                    "base-uri 'self'; " +
                    "form-action 'self'; " +
                    "frame-ancestors 'none'"
                )
            )
        );
        return http.build();
    }
}
~~~

Responses for documents handled by the chain include the `Content-Security-Policy` header.

### 5.2. Enabling Only Report-Only CSP

With the same structure while testing a policy, add `reportOnly()`:

~~~java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
    http.headers(headers -> headers
        .contentSecurityPolicy(csp -> csp
            .policyDirectives(
                "default-src 'self'; " +
                "script-src 'self'; " +
                "object-src 'none'; " +
                "base-uri 'self'; " +
                "report-uri /_csp/report"
            )
            .reportOnly()
        )
    );
    return http.build();
}
~~~

This example is a **Report-Only** configuration: a `script-src` violation will be logged, yet the header configured here will not cause the browser to block the script. For `/_csp/report` to receive reports, the application must implement a handler and appropriate server policies; Spring Security does not automatically create a collector.

### 5.3. Returning Both Headers Simultaneously to Test a New Policy

When you need an enforced baseline and a Report-Only candidate at the same time, you can register two `ContentSecurityPolicyHeaderWriter` instances with different modes:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.ContentSecurityPolicyHeaderWriter;

@Configuration
class SecurityConfig {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        ContentSecurityPolicyHeaderWriter enforced =
            new ContentSecurityPolicyHeaderWriter(
                "default-src 'self'; " +
                "script-src 'self' https://static.example.net; " +
                "object-src 'none'; base-uri 'self'"
            );

        ContentSecurityPolicyHeaderWriter candidate =
            new ContentSecurityPolicyHeaderWriter(
                "default-src 'self'; " +
                "script-src 'self'; " +
                "object-src 'none'; " +
                "base-uri 'self'; " +
                "report-uri /_csp/report"
            );
        candidate.setReportOnly(true);

        http.headers(headers -> headers
            .addHeaderWriter(enforced)
            .addHeaderWriter(candidate)
        );
        return http.build();
    }
}
~~~

Expected result:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' https://static.example.net; object-src 'none'; base-uri 'self'
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; report-uri /_csp/report
~~~

This is an example of **a single configuration source intentionally emitting two headers for two purposes**. If the application also receives a default CSP from another layer or a proxy, inspect all actual responses because additional policies can tighten behavior unexpectedly.

### When Multiple SecurityFilterChain Beans Exist

A Servlet application may split chains by URL. Only responses traversing a chain with the corresponding CSP configuration receive headers from that chain. Confirm that login pages, dashboard pages, error pages, and HTML routes fall within the intended scope. If HTML is returned by another frontend server, configure it on that server instead of putting CSP only on Spring APIs.

## 6. Corresponding Configuration with Reactive/WebFlux

In Spring Security Reactive, use `ServerHttpSecurity` and `SecurityWebFilterChain`. Enforcing policy example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveSecurityConfig {
    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        http.headers(headers -> headers
            .contentSecurityPolicy(csp -> csp
                .policyDirectives(
                    "default-src 'self'; " +
                    "script-src 'self'; " +
                    "object-src 'none'; " +
                    "base-uri 'self'; " +
                    "form-action 'self'"
                )
            )
        );
        return http.build();
    }
}
~~~

To run **Report-Only**, configure the corresponding policy with the `reportOnly()` option of the Reactive CSP API:

~~~java
@Bean
SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
    http.headers(headers -> headers
        .contentSecurityPolicy(csp -> csp
            .policyDirectives(
                "default-src 'self'; script-src 'self'; " +
                "object-src 'none'; report-uri /_csp/report"
            )
            .reportOnly()
        )
    );
    return http.build();
}
~~~

The corresponding example is for **a separate WebFlux application**, with the same `import` statements and `@Configuration` as the first configuration. Do not use Servlet's `ContentSecurityPolicyHeaderWriter` directly in a reactive chain: that API operates on Servlet requests/responses.

In both stacks, Spring Security only emits headers; **the browser** evaluates content and script sources and decides whether to block or report. An API endpoint allowing CORS also does not set CSP for an HTML page served from a different frontend origin.

## 7. Where Do Violation Reports Go? Console, report-uri, and Reporting API

A common mistake when trying Report-Only is expecting that simply enabling the header automatically gives the backend a list of violations. In reality, there are **two observation channels**:

1. **DevTools:** browsers typically log violation messages in Console/Issues. Display formats may vary by browser and version.
2. **Reports sent over HTTP:** the browser only sends them to a declared destination via a supported reporting mechanism; the application needs an endpoint to collect, process, and protect the data.

### 7.1. Legacy Approach: report-uri

Example:

~~~http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; report-uri /_csp/report
~~~

With the `report-uri` mechanism, supporting browsers can POST violation reports to `/_csp/report`. The legacy data format is typically JSON with content type `application/csp-report`, shown abbreviated below:

~~~http
POST /_csp/report HTTP/1.1
Content-Type: application/csp-report

{
  "csp-report": {
    "document-uri": "https://app.example.com/dashboard",
    "effective-directive": "script-src-elem",
    "blocked-uri": "https://unexpected.example.net/widget.js",
    "disposition": "report",
    "original-policy": "default-src 'self'; script-src 'self'; object-src 'none'; report-uri /_csp/report"
  }
}
~~~

The sample above illustrates the format. Actual fields, stripped URLs, and detail levels may differ by browser and privacy context. A report also does not prove the page was attacked: it can originate from a legitimate feature.

### 7.2. Modern Approach: Reporting API and report-to

The modern Reporting API mechanism can use the `Reporting-Endpoints` header to declare an endpoint name and the `report-to` directive referencing that name:

~~~http
Reporting-Endpoints: csp-endpoint="https://app.example.com/_csp/reports"
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; report-to csp-endpoint
~~~

In supporting browsers, CSP reports can be sent in the Reporting API format (such as `application/reports+json`, an array of reports), with fields structured differently from `report-uri`. Implement your collector to parse according to the **actual content type and schema received**; do not assume every browser sends the exact same payload shape.

Because support for Reporting API, `Reporting-Endpoints`, and `report-to` varies across browsers, a policy can specify both `report-to` and `report-uri` for compatibility:

~~~http
Reporting-Endpoints: csp-endpoint="https://app.example.com/_csp/reports"
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; report-to csp-endpoint; report-uri /_csp/report
~~~

Browsers supporting `report-to` may prefer that mechanism and ignore `report-uri`, while other browsers may only use `report-uri`. **Do not rely on a reporting mechanism that has not been tested on the browsers your product supports.**

### 7.3. Designing the Report-Receiving Endpoint

If using Spring MVC or WebFlux to collect CSP reports, the endpoint is an HTTP POST handler you implement. It is not created simply by turning on the CSP header. Key considerations:

- Accept content types matching the mechanisms/reports your product supports; legacy and Reporting API schemas differ.
- Limit request size, submission rate, HTTP methods, and retention time to prevent overload or abuse.
- Treat the report body as **untrusted data**: validate, parse, never re-render as HTML, and do not blindly trust any URL or field sent by the client.
- Avoid logging full URLs, query strings, script samples, or page details containing sensitive data; restrict access to the report store and apply a retention policy.
- Some reports will miss fields, be truncated, or never be sent. Report data is useful for discovering issues, but it is not an exhaustive log of every violation.
- Check the CSRF policy for endpoints receiving browser POSTs: if an exemption is needed because reports do not carry a CSRF token, scope the exemption to **that exact endpoint**, and never disable CSRF application-wide just for the collector.

A good collector typically normalizes fields needed for analysis such as: timestamp, frontend version, page, effective directive, blocked source, disposition, privacy-reduced user agent, and report count. Grouping and counting by deployment version is more useful than storing raw JSON indefinitely.

### Does Report-Only Require an Endpoint to Work?

**A collector is not required for manual testing via DevTools**, though a configured endpoint and browser support are required if the goal is centralized collection over HTTP. A configuration with only `Content-Security-Policy-Report-Only` and no `report-uri`/`report-to` does not create an automatic server-side collection system.

## 8. From Warnings to Enforcement Decisions

Suppose a frontend team wants to eliminate all inline JavaScript, yet currently has several legacy widgets. Experimental policy:

~~~http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; report-uri /_csp/report
~~~

The rollout workflow can be divided into steps:

| Step | Action | Review Criteria |
|---|---|---|
| 1. Inventory | List HTML origins, scripts, CSS, CDNs, APIs, WebSockets, frames, and error/login pages | Documentation of actively used sources exists |
| 2. Observe | Enable Report-Only on real HTML responses; collect Console/reports across target browsers | Violations from legitimate features are identified |
| 3. Triage | Correlate violations with frontend version, directive, and resource | Distinguish false positives, extensions, config errors, and attack signals |
| 4. Remediate | Move scripts to files, remove inline handlers, configure nonces/hashes properly, or allow exact needed hosts | Features work under the candidate CSP |
| 5. Gradual enforcement | Promote candidate to `Content-Security-Policy` in a controlled scope | Browser tests, core flows, and actual error pages pass |
| 6. Monitor | Watch violations, UI health, and user reports post-rollout | Adjust intentionally; do not open wildcards arbitrarily |

**Every single report** does not need to vanish before deployment: extensions, crawlers, or untrusted activity can continue generating violations, and blocking those violations is itself a goal of CSP. What you must confirm is that there are no **legitimate violations breaking functionality** and that remaining alerts are accounted for.

### Relationship Between Nonces/Hashes and Report-Only

When the application has legitimate inline scripts, you can create an experimental policy using nonces/hashes:

~~~http
Content-Security-Policy-Report-Only: script-src 'self' 'nonce-EXAMPLE_PER_RESPONSE'; object-src 'none'; base-uri 'none'; report-uri /_csp/report
~~~

The nonce must be freshly generated and unpredictable **for each HTML response**, then attached consistently to the CSP header and trusted script tags in that response. The `EXAMPLE_PER_RESPONSE` example only illustrates syntax, not a production value. Configuring a static nonce can weaken defenses.

For stable inline scripts, a hash of the script content in CSP syntax can be used. When the script content changes, the hash must be updated. Never add `'unsafe-inline'` to `script-src` just to silence warnings; it can permit injected scripts that the policy is meant to block.

## 9. Testing on the Server and in the Browser

Thorough testing separates three questions:

1. Did the server send **the right header name** and **the right directive string**?
2. Does the browser **block** or only **report** when an action actually violates the policy?
3. Does the reporting system **receive valid data** from supported browsers?

### 9.1. Unit/Integration Test for Servlet

If the Servlet configuration returns both enforced and Report-Only candidate headers as in Section 5.3, you can verify the HTML response with MockMvc:

~~~java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;

// In a test class already configured with MockMvc and Spring Security filters
mockMvc.perform(get("/dashboard"))
    .andExpect(header().string(
        "Content-Security-Policy",
        containsString("script-src 'self' https://static.example.net")
    ))
    .andExpect(header().string(
        "Content-Security-Policy-Report-Only",
        containsString("script-src 'self'")
    ));
~~~

The `/dashboard` route in the example must exist in the test application. The test verifies headers, not that the browser blocked XSS.

### 9.2. WebFlux Headers

If configuring **Report-Only** on WebFlux:

~~~java
// In a test class configured with WebTestClient and the "/dashboard" route
webTestClient.get()
    .uri("/dashboard")
    .exchange()
    .expectHeader()
    .valueMatches(
        "Content-Security-Policy-Report-Only",
        ".*script-src 'self'.*"
    );
~~~

For enforcing mode, change the expected header to `Content-Security-Policy`. If the endpoint returns a redirect or HTML pages come from a separate CDN/frontend, inspect the final response rendered by the browser.

### 9.3. Verifying the Difference in the Browser

In a learning environment you control:

1. Create a test page with a legitimate same-origin script file and an HTML input area illustrating an injection bug.
2. Serve the page with **Report-Only** CSP containing `script-src 'self'`. Trigger a handler such as `<img src="missing" onerror="alert('demo')">` in the test injection point; observe the violation in Console and see whether the behavior still executes.
3. Switch to **enforcing** CSP with the same directive string, reload the page, and test the same behavior. The regular inline handler must be blocked by the enforcing CSP.
4. Try loading a script from an unlisted origin; inspect the network request, Console, and the browser's stated reason.
5. Enable the report-receiving endpoint; test across target browsers and compare payload formats, directives, and disposition values.
6. Repeat on the login page, dashboard page, error pages, and behind a reverse proxy/CDN if the real deployment includes those layers.

Note that executing code in the **DevTools Console** can behave differently from the browser parsing scripts inside the page. To verify CSP, use a properly constructed HTML/DOM scenario in a test environment rather than concluding from a manual Console command alone.

### Expected Results Comparison Table

With `script-src 'self'` and no inline permission:

| Test | Enforcing CSP Only | Report-Only Only |
|---|---|---|
| Script from an undeclared different origin | Blocked by CSP | Can load/run; reports violation if browser supports it |
| Inline handler from HTML injection | Blocked by CSP | Not blocked by this policy itself; reports violation |
| Same-origin `/js/app.js` file | Allowed by CSP | Allowed by CSP |
| Report logged in DevTools | Usually yes on violation | Usually yes on violation |
| Server receives reports automatically without an endpoint | No | No |

"Allowed" only means **not rejected by this specific CSP policy**; other enforcing policies, browser mechanisms, and network errors can still prevent the resource.

## 10. Diagnosing Deployment Conflicts

| Symptom | How to Identify Cause | Resolution |
|---|---|---|
| Enabling CSP breaks UI functionality | Console logs `Refused to execute inline script` or external host script error | Refactor script/handler, consider nonce/hash or specific sources |
| Report-Only logs violations yet feature still runs | Check header name, `disposition`, and other enforcing policies | This is the purpose of Report-Only; analyze before enabling blocking |
| Script is blocked even though Report-Only allows it | Response also has a stricter enforcing CSP | Read **all** CSP headers from the browser; find which policy is blocking |
| DevTools shows violations, server receives no reports | No endpoint declared, wrong path, browser lacks reporting support, or endpoint rejects POST | Check `report-uri`/`report-to`, Network, HTTP status, and collector |
| Collector returns 403 | POST endpoint is blocked by CSRF/security chain or lacks authorization | Fix security specifically for the report endpoint; do not disable CSRF globally |
| Works on staging, fails in production | Origin, port, CDN, or proxy differs between environments | Inventory real sources per environment; inspect final headers |
| CORS error when frontend calls API | CSP `connect-src` or API CORS may block at different stages | Determine whether the failure is at the CSP or CORS step; fix the right mechanism |
| Browser A sends reports, browser B does not | Support for Reporting API/`report-to`/`report-uri` differs | Test across the browser matrix and provide appropriate fallback |
| Too many reports or sensitive URLs appear | Extensions, crawlers, repeated legitimate errors, or uncontrolled payloads | Categorize, aggregate, rate-limit, and minimize data |

**Do not equate CSP with other protection layers.** CSP governs resource behavior inside a web document; CORS governs whether JavaScript can read cross-origin responses; CSRF protection defends state-changing operations against forged requests; HSTS instructs browsers to use HTTPS for a host. Sessions, cookies, and HTTP firewalls also address separate surfaces. These layers work together, but they cannot replace one another.

## 11. Capstone Practice Exercise

A dashboard application uses:

- Internal script: `https://app.example.com/js/app.js`.
- A legacy script from a CDN: `https://static.example.net/widget.js`.
- API: `https://api.example.com`.
- WebSocket: `wss://events.example.com`.

The goal is to move the CDN script to the same origin without breaking the live version.

**Practice requirements:**

1. Configure enforcing CSP for same-origin scripts and the current CDN, while declaring `connect-src` suitable for the API/WebSocket.
2. Add a Report-Only policy allowing only same-origin scripts and configure a report-receiving endpoint. Verify both headers appear on the HTML response.
3. Test the CDN widget, record the Report-Only violation, and confirm the feature still works while the enforcing policy allows the CDN.
4. Move the widget to a file served by the application. Re-check Console, Network, and reports; prove legitimate resources no longer violate the candidate.
5. Promote the candidate to enforcing CSP. Test an external-origin script and an inline handler in a test environment to verify blocking.
6. Test `fetch` to the API: if CSP permits it yet the browser still reports CORS, inspect API configuration rather than loosening `script-src`.
7. If the application has separate Servlet and WebFlux services, map out where HTML responses are served and which component is responsible for attaching CSP.

**Self-assessment questions:**

1. Why can a script load successfully even when the browser reports a `Content-Security-Policy-Report-Only` violation?
2. If a response includes both an enforcing CSP and a Report-Only CSP, which policy has authority to block behavior?
3. Why does adding `report-uri` not mean the server already has a report-receiving endpoint?
4. What is the difference between legacy `report-uri` reports and Reporting API `report-to` reports?
5. Why cannot the number of CSP reports be treated as the number of real attacks?
6. When should a candidate move from Report-Only to enforcement? Do all warnings need to disappear?
7. Why cannot CSP on API responses replace CSP on an HTML document served from a CDN?

## 12. Key Takeaways

`Content-Security-Policy` is the **enforcing policy**: when the browser detects behavior violating an active directive, it can **block** that behavior. `Content-Security-Policy-Report-Only` is used to **test and observe** violations of a policy without blocking behavior solely due to the experimental policy. Both policies can appear together on a response to maintain existing protection while evaluating new rules.

With Spring Security, configure the right header **where HTML pages are served**, use the appropriate Servlet/WebFlux DSL, design a reporting endpoint if centralized collection is needed, distinguish legitimate reports from attack signals, and verify in real browsers. CSP is a supplementary defense layer in the HTTP protection module; its effectiveness depends on intentional directive selection, testing, and change management.
