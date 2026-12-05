# ContentSecurityPolicyHeaderWriter and Application-Provided Directives

> **Chapter:** Content Security Policy (CSP)  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — HTTP and browser protection in Spring Security, covering CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection; hands-on practice on both Servlet and Reactive, testing web attack scenarios, and diagnosing deployment conflicts.

## 1. The Problem to Solve

A web page may contain internal scripts, UI libraries from a CDN, user-uploaded images, APIs on a separate domain, and WebSockets for real-time notifications. The browser needs to know **which sources are allowed to load or execute**. That is the purpose of **Content Security Policy (CSP)**, a policy the application sends via an HTTP header for the browser to enforce when processing the page.

In Spring Security Servlet, `ContentSecurityPolicyHeaderWriter` is the component dedicated to writing the CSP header to the HTTP response. The key point of this lesson is: **Spring Security provides the header-writing mechanism; the application is responsible for deciding the CSP directive string appropriate for its own resources and risks.** Spring Security does not automatically know which CDN, nonce, WebSocket, or iframe a page requires and does not generate a custom CSP policy for your architecture.

For example, the application sends:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=UTF-8
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'
~~~

The browser uses the *directives* in the header value to restrict document behavior. `script-src 'self'` allows loading scripts from the **same origin**, but does not allow regular inline JavaScript. `object-src 'none'` rejects plugin-style embedded content. `base-uri 'self'` restricts the URL of `<base>`, and `form-action 'self'` restricts form submission targets.

Objectives after this lesson:

1. Describe the function, inputs, and outputs of `ContentSecurityPolicyHeaderWriter`.
2. Build a directive string yourself based on application needs and understand common misconfigurations.
3. Configure CSP via DSL or directly via the writer for Spring Security Servlet; know the corresponding API on Reactive/WebFlux.
4. Set up Report-Only, test headers, observe in the browser, and resolve deployment conflicts.

## 2. What Does ContentSecurityPolicyHeaderWriter Do?

In Spring Security's Servlet branch, the class resides at:

~~~java
org.springframework.security.web.header.writers.ContentSecurityPolicyHeaderWriter
~~~

This class implements the `HeaderWriter` interface. When Spring Security's security header writing mechanism runs, the writer puts the policy value into the HTTP response. Depending on the mode, the header name is:

| Mode | HTTP Header | Effect |
|---|---|---|
| Enforcing | `Content-Security-Policy` | Browser checks and blocks actions that violate active directives |
| Monitoring | `Content-Security-Policy-Report-Only` | Browser evaluates and records violations, but does not block solely due to this Report-Only policy |

The writer **does not** parse templates to discover used hosts, does not automatically choose `script-src`, does not generate nonces, and does not inspect user input. It merely takes the **directive value configured by the application** to write the header. That work happens on the server side; interpreting and enforcing CSP is the browser's responsibility.

~~~mermaid
flowchart TD
    A[Application defines CSP sources and rules] --> B[Build policy directives string]
    B --> C[Spring Security Headers / CSP HeaderWriter]
    C --> D[HTTP response with CSP header]
    D --> E[Browser receives HTML document]
    E --> F{Does resource or behavior comply with CSP?}
    F -- Yes --> G[Continue normal checks and processing]
    F -- No --> H[Block when policy is enforcing]
    F -- Report-Only --> I[Record violation without blocking by that policy]
~~~

**Note:** CSP is not enabled out of the box by Spring Security with a specific application policy like some other default headers. You must actively configure it so the response includes CSP. Even when the header is present, CSP remains a supplementary defense layer; the application still needs context-aware data escaping, safe templates, untrusted HTML sanitization when needed, and dedicated session/CSRF protection.

### Key Servlet APIs to Remember

| Component | Function |
|---|---|
| `new ContentSecurityPolicyHeaderWriter(policyDirectives)` | Creates a writer with the directive string provided by the application |
| `setPolicyDirectives(policyDirectives)` | Sets/updates the writer's directive string |
| `setReportOnly(true)` | Chooses to output the `Content-Security-Policy-Report-Only` header |
| `writeHeaders(request, response)` | Writes security headers on the Servlet response; normally invoked by Spring Security via `HeaderWriterFilter` |
| `HttpSecurity.headers(...).contentSecurityPolicy(...)` | Equivalent configuration via the Spring Security DSL without manually creating the writer |
| `HttpSecurity.headers(...).addHeaderWriter(writer)` | Registers a custom `HeaderWriter` in the Servlet security chain |

You do not always need to instantiate the writer manually. **The DSL is the simpler choice** when you only need a fixed policy; instantiating the writer directly is useful when centralizing configuration or plugging a `HeaderWriter` into an existing application mechanism.

## 3. What Exactly Does the Application Provide?

The writer's primary input is **a directive string**, with individual directives separated by semicolons:

~~~text
default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'
~~~

General format:

~~~text
<directive-name> <source-expression-1> <source-expression-2>; <directive-name> <source-expression-1>
~~~

For example, `script-src 'self' https://static.example.com` means scripts may be loaded from the page's same origin or the exact origin `https://static.example.com`. Values like `'self'`, `'none'`, `'unsafe-inline'`, and `'nonce-...'` are written in single quotes as required by CSP syntax. `'self'` compares the **origin** (scheme, hostname, and port per browser rules) and does not automatically trust all subdomains.

### Directives to Choose Based on Application Functionality

| Directive | What It Restricts | Example Reason an Application Needs to Declare It |
|---|---|---|
| `default-src` | Fallback value for several resource-fetching directives | Default to same-origin sources only |
| `script-src` | JavaScript sources and execution methods | Allow first-party scripts, reject injected scripts and external sources |
| `style-src` | Stylesheets and inline styles under corresponding rules | Authorize the app's CSS or a chosen CDN |
| `img-src` | Image sources | Allow static images, image buckets, or `data:` if genuinely needed |
| `font-src` | Font sources | Allow self-hosted fonts or trusted font hosts |
| `connect-src` | Script-initiated connections such as fetch, XHR, and WebSocket | Open only the needed APIs and `wss://...` endpoints |
| `object-src` | Sources for `object`/`embed` | Usually set to `'none'` to reduce plugin attack surface |
| `base-uri` | Value of the `<base>` tag | Prevent altering relative path resolution toward external sources |
| `form-action` | Form submission targets | Restrict forms to endpoints trusted by the application |
| `frame-ancestors` | Who may embed **the current page** in a frame | Prevent the application from being embedded on unwanted pages |
| `frame-src` | Frames that the current page may load | Allow the application to embed only necessary pages |

**Not every directive inherits `default-src`.** In particular, `base-uri`, `form-action`, and `frame-ancestors` must be declared explicitly. Therefore, `default-src 'none'` **does not automatically** block all form submission targets or all pages embedding the application.

### Design Example from Real Requirements

Suppose a dashboard page serves HTML, JavaScript, and CSS from `https://app.example.com`, calls an API at `https://api.example.com`, and connects to a WebSocket at `wss://events.example.com`. The application uses no external scripts, does not allow other pages to frame it, and only submits forms to the page's own origin.

A starting policy:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; connect-src 'self' https://api.example.com wss://events.example.com; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'
~~~

The policy above is a **design example**, not a configuration to copy verbatim for every product. Here:

- `script-src 'self'` rejects inline scripts and scripts from external domains; scripts on the same origin remain allowed if they pass other checks.
- `connect-src` lists the API and WebSocket with their exact origin/protocol; browsers can handle `'self'` differently for WebSockets, so declaring `wss://events.example.com` explicitly is clearer.
- `form-action 'self'` only allows forms to submit to the same origin; if a form must submit to an external payment system, review that target separately.
- `frame-ancestors 'none'` rejects any page embedding the dashboard in a frame.
- If inline CSS is used, this policy may block that CSS; a broken layout is not a reason to automatically add `'unsafe-inline'`.

This case also shows **CSP and CORS solve two different problems**. `connect-src` may allow the frontend to send a `fetch` to the API, yet the browser may still prevent the frontend from reading the response if the API server does not return appropriate CORS headers. Conversely, CORS allowing the frontend to read a response does not mean CSP will allow opening a connection to that origin.

## 4. Configuring via the Spring Security Servlet DSL

With the lambda DSL in a Spring MVC/Servlet application, the most common approach is declaring CSP inside `SecurityFilterChain`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class SecurityConfig {

    private static final String CSP_POLICY =
            "default-src 'self'; " +
            "script-src 'self'; " +
            "style-src 'self'; " +
            "img-src 'self'; " +
            "font-src 'self'; " +
            "connect-src 'self' https://api.example.com " +
                "wss://events.example.com; " +
            "object-src 'none'; " +
            "base-uri 'self'; " +
            "form-action 'self'; " +
            "frame-ancestors 'none'";

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http.headers(headers -> headers
            .contentSecurityPolicy(csp -> csp
                .policyDirectives(CSP_POLICY)
            )
        );
        return http.build();
    }
}
~~~

Here, `policyDirectives(CSP_POLICY)` is the exact point where **the application supplies the directives**. Spring Security uses that value to produce the CSP header on responses passing through the matching security chain. It does not automatically open `script-src` for a new CDN when the frontend starts using a library from that CDN.

In an application with **multiple `SecurityFilterChain` beans**, identify which chain handles requests for HTML pages. If you only configure CSP on the `/api/**` chain while pages are served by another chain, HTML responses may not receive CSP.

## 5. Using ContentSecurityPolicyHeaderWriter Directly in Servlet

You can instantiate the writer and register it via `addHeaderWriter`. This is an **alternative configuration approach** to the DSL in Section 4; pick one of the two when deploying a single CSP policy.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.ContentSecurityPolicyHeaderWriter;

@Configuration
class SecurityConfig {

    private static final String CSP_POLICY =
            "default-src 'self'; " +
            "script-src 'self'; " +
            "style-src 'self'; " +
            "connect-src 'self'; " +
            "object-src 'none'; " +
            "base-uri 'self'; " +
            "form-action 'self'; " +
            "frame-ancestors 'none'";

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        ContentSecurityPolicyHeaderWriter writer =
                new ContentSecurityPolicyHeaderWriter(CSP_POLICY);

        http.headers(headers -> headers.addHeaderWriter(writer));
        return http.build();
    }
}
~~~

After a response passes through the chain containing the writer, the browser can receive:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'
~~~

If code needs to change the value during configuration, the writer provides `setPolicyDirectives(String)`. Calling the setter on a shared writer **after the application is serving requests** is not an appropriate mechanism for choosing a per-user or per-response CSP. When per-request nonces or customization are needed, design a consistent per-request policy generation mechanism instead of mutating shared writer state.

### Switching to Report-Only Mode

Still using the Servlet writer:

~~~java
ContentSecurityPolicyHeaderWriter writer =
        new ContentSecurityPolicyHeaderWriter(
            "default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'"
        );
writer.setReportOnly(true);

http.headers(headers -> headers.addHeaderWriter(writer));
~~~

The writer then outputs:

~~~http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'
~~~

Report-Only is useful when a new policy might break active libraries or features. The browser still permits behaviors that only violate this policy while displaying violation warnings in DevTools. **Report-Only does not mean every browser automatically sends reports to the server**: centralized collection requires configuring a reporting mechanism and an appropriate receiving endpoint, as well as checking browser support.

If a response contains both an **enforcing** CSP header and a **Report-Only** CSP header, the enforcing CSP's restrictions remain active; Report-Only does not "re-open" resources already blocked by the enforcing CSP.

### When to Choose the Writer Directly?

| Need | Appropriate Approach |
|---|---|
| Only setting a fixed policy for a security chain | DSL `contentSecurityPolicy(...).policyDirectives(...)` |
| Already have a mechanism for registering custom `HeaderWriter` instances | Instantiate `ContentSecurityPolicyHeaderWriter` and call `addHeaderWriter(...)` |
| Want to test a policy in Report-Only | Can set `setReportOnly(true)` on the writer |
| Policy contains a dynamic per-HTTP-response nonce | Need a design generating the nonce and emitting synchronized header/HTML per request; a fixed-policy writer does not handle this automatically |
| Application runs on WebFlux | Use Reactive's security header API; do not put the Servlet writer into a Reactive chain |

## 6. Spring Security Reactive/WebFlux Uses Its Corresponding API

The `ContentSecurityPolicyHeaderWriter` above belongs to the **Servlet stack** and works with `HttpServletRequest`/`HttpServletResponse`. With Spring WebFlux, configure CSP via `ServerHttpSecurity` and `SecurityWebFilterChain`:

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
                    "style-src 'self'; " +
                    "connect-src 'self' https://api.example.com; " +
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

Across both stacks, the common ground is that **the application owns the policy string**, Spring Security writes that string to the response, and the browser enforces it. The difference lies in the filter chain API and server request/response types.

A common point of confusion: a WebFlux backend returns only JSON at `api.example.com`, while HTML is served from `app.example.com` via a CDN or separate frontend server. A CSP header on the API's JSON response **does not set CSP for the HTML document returned by the frontend server**. The policy must be deployed on the HTML document responses at the frontend's actual origin.

## 7. Static Policy, Dynamic Nonce, and Hash: Who Is Responsible?

A static writer works well for applications using separate JavaScript and CSS files. However, many frontend frameworks or server-side rendered HTML pages include legitimate inline scripts. In that case, using `script-src 'self'` alone can break functionality.

There are three ways to handle this, in typical order of preference:

1. Move inline scripts into JavaScript files from a CSP-allowed source and attach handlers via JavaScript instead of `onclick` attributes.
2. For stable inline scripts, use a **CSP hash** of the exact script content, such as `'sha256-...'`. When the script content changes, the hash must change accordingly.
3. For dynamic inline scripts, use an unpredictable **nonce** that differs for each HTTP response. Put the nonce in `script-src` and in the `nonce` attribute of trusted script tags.

The example below only shows the **matching structure**—do not use the illustrative nonce value as a fixed nonce in production:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'nonce-EXAMPLE_RANDOM_PER_RESPONSE'; object-src 'none'; base-uri 'none'
~~~

~~~html
<script nonce="EXAMPLE_RANDOM_PER_RESPONSE">
    initializePage();
</script>
~~~

To implement nonces securely, the application must:

- Generate a strong, unpredictable, fresh value for **each response** containing HTML that needs it.
- Include the exact same value in the CSP header and trusted `script` tags of **that exact response**.
- Ensure nonce generation occurs before template rendering and before the response commits.
- Avoid caching HTML/headers in ways that cause nonce values to repeat or mismatch.
- Never let user-controlled data determine the nonce, inject the nonce into user-supplied script tags, or ship fixed sample secrets/nonces in production code.

**`ContentSecurityPolicyHeaderWriter` does not generate nonces.** Configuring `policyDirectives("script-src 'nonce-...'")` with a constant string is not a secure nonce implementation. If per-request nonces are needed, separate responsibilities clearly: a component generating the per-request nonce, the view/template consuming that nonce, and the component emitting the CSP header using the same nonce—all tested against real HTTP responses.

For applications with advanced CSP requirements, `'strict-dynamic'` can be considered alongside nonces/hashes to propagate trust to dynamically loaded scripts. This requires understanding the script loading flow and compatibility testing; do not include it by default without a clear need.

## 8. Testing the Writer Itself and Real Responses

Two verification levels are needed: (1) the writer outputs the expected header when invoked; (2) the **HTML response users actually receive** contains the expected CSP. Afterward, browser testing is still necessary because server-side tests cannot prove a payload is blocked by CSP.

### 8.1. Unit Test for the Servlet Writer

Example with JUnit 5 and `spring-test`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.mock.web.MockHttpServletResponse;
import org.springframework.security.web.header.writers.ContentSecurityPolicyHeaderWriter;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

class ContentSecurityPolicyHeaderWriterTest {

    @Test
    void writesEnforcedPolicy() {
        String policy = "default-src 'self'; script-src 'self'; object-src 'none'";
        ContentSecurityPolicyHeaderWriter writer =
                new ContentSecurityPolicyHeaderWriter(policy);

        MockHttpServletResponse response = new MockHttpServletResponse();
        writer.writeHeaders(new MockHttpServletRequest(), response);

        assertEquals(policy, response.getHeader("Content-Security-Policy"));
        assertNull(response.getHeader("Content-Security-Policy-Report-Only"));
    }

    @Test
    void writesReportOnlyPolicy() {
        String policy = "default-src 'self'; script-src 'self'";
        ContentSecurityPolicyHeaderWriter writer =
                new ContentSecurityPolicyHeaderWriter(policy);
        writer.setReportOnly(true);

        MockHttpServletResponse response = new MockHttpServletResponse();
        writer.writeHeaders(new MockHttpServletRequest(), response);

        assertEquals(
                policy,
                response.getHeader("Content-Security-Policy-Report-Only")
        );
        assertNull(response.getHeader("Content-Security-Policy"));
    }
}
~~~

This test verifies **the writer's behavior**. It does not prove the writer is registered in the security chain, nor does it prove CSP actually mitigates XSS in the UI.

### 8.2. Integration Test for the HTTP Response

In a Servlet application with a testable HTML route (for instance, `/dashboard`), use MockMvc with Spring Security filters:

~~~java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;

mockMvc.perform(get("/dashboard"))
       .andExpect(header().string(
           "Content-Security-Policy",
           containsString("script-src 'self'")
       ));
~~~

If running on WebFlux with WebTestClient:

~~~java
webTestClient.get()
    .uri("/dashboard")
    .exchange()
    .expectHeader()
    .valueMatches("Content-Security-Policy", ".*script-src 'self'.*");
~~~

These tests assume the route exists and the test environment enables Spring Security configuration. When a response redirects to login or is modified by a reverse proxy, inspect the **final HTML response** rather than just an intermediate response.

### 8.3. Verification in the Browser

A hands-on verification workflow:

1. Open the page in DevTools Network, select the HTML document request, and check `Response Headers` to confirm `Content-Security-Policy` has the expected value.
2. In a controlled test environment, inject `<img src="x" onerror="alert('xss')">` into an HTML rendering point designed for practice; with `script-src 'self'`, the regular inline handler must be blocked by CSP.
3. Try loading a script from an origin not in `script-src` and observe the rejection message in the Console.
4. Try loading a JS file from the same origin to confirm the policy does not block legitimate resources; if a `nonce` or other policies are present, read the full violation message before drawing conclusions.
5. If using Report-Only, observe that violations are reported while behaviors may still proceed; switch to an enforcing policy once legitimate violations are resolved.

Do not use arbitrary commands run in the **DevTools Console** as sole evidence regarding XSS: how the browser handles Console execution can differ from scripts actually injected into the DOM.

### 8.4. Reading Headers from the Command Line

~~~bash
curl -I http://localhost:8080/dashboard
~~~

Depending on the server, route, and HTTP HEAD handling, the result may differ from a GET response. When in doubt, use GET and inspect the actual request's response headers (e.g., `curl -i http://localhost:8080/dashboard` in a practice environment). Always inspect the **exact origin serving the HTML**; a CSP returned by an API cannot impose a policy on an HTML page served by another origin.

## 9. Diagnosing Errors from Application-Provided Directives

Because the application sets its own directives, mistakes typically surface when changing the frontend, deploying behind a proxy, or adding new integrations.

| Symptom | What to Check | Resolution |
|---|---|---|
| No CSP header seen | Does the request pass through the security chain with the config? Did a reverse proxy/CDN alter headers? | Inspect browser headers and the config of the chain actually handling the page |
| CSP is on API responses, yet the page lacks CSP | HTML is served by a separate frontend system/host | Place CSP where the HTML page is returned |
| Legitimate script from CDN is blocked | Does `script-src` declare the exact CDN origin? | Prefer self-hosting scripts; if a CDN is required, add the exact controlled source |
| Buttons or widgets do not run | Inline handlers/inline scripts are refused | Move logic to a script file or implement a secure nonce/hash |
| CSS is missing, fonts fail to load | `style-src`, `font-src`, or inline styles do not match | Open only the required sources; avoid automatically adding wildcards |
| API works in Postman but is blocked by the browser | `connect-src` or CORS mismatch | Check CSP in Console and CORS on API responses separately |
| WebSocket is refused | `connect-src` is missing the `wss://...` endpoint | Declare the needed origin/endpoint and test on target browsers |
| Page still runs scripts even though DevTools logs violations | Only `Content-Security-Policy-Report-Only` is used | Understand reporting mode and roll out enforcement at the right time |
| Page blocks more than the policy being read | Multiple CSP headers or a proxy CSP may exist | Audit all headers; coexisting enforcing policies are all applied |
| Policy works on staging but fails in production | Differences in domain, CDN, port, WebSocket, or rendering setup | Inventory sources per environment; manage configuration cleanly |

### Configuration Mistakes Easy to Overlook

**1. Using `'unsafe-inline'` to fix JavaScript errors.** With `script-src`, it usually removes a critical barrier against injected script code. Choose frontend refactoring or proper nonces/hashes; never add `'unsafe-inline'` just to silence warnings.

**2. Using overly broad sources.** `script-src *` or bare `https:` grants permission to far too many script providers. An allowed origin that distributes untrusted code can still lead to XSS.

**3. Confusing directive order with precedence.** Browsers evaluate each directive according to CSP rules. Writing `default-src 'none'` before or after `script-src 'self'` does not make the policy loosen itself; the specialized directive governs its corresponding resource type. Avoid repeating the same directive name because duplicate-directive handling may not match what the author expects.

**4. Configuring both the DSL and a custom writer for the same CSP.** When multiple headers are returned by the app or proxy, the browser enforces multiple policies with cumulative restriction effects. A resource can be blocked even if looking at one policy in isolation makes it appear allowed. Maintain a single clear configuration source per page and inspect all response headers.

**5. Inserting request values into the policy without validation.** Application-provided directives must come from trusted configuration. Never concatenate user-supplied URLs, hostnames, or strings directly into the CSP header; if source selection is needed, use an approved allowlist and normalize inputs.

**6. Using CSP as a replacement for other defenses.** CSP does not remove malicious HTML from the DOM, does not fix output encoding bugs, and does not replace CSRF tokens, CORS, or secure session cookies. Each mechanism in the HTTP protection module addresses different risk categories.

## 10. Deployment Workflow When the Application Evolves

For real-world applications, the CSP policy should be managed as part of the frontend architecture and release workflow:

1. **Inventory sources:** identify the origins actually serving scripts, stylesheets, fonts, images, APIs, WebSockets, and frames; document which features need them.
2. **Choose the minimal policy:** use `default-src` as an appropriate fallback, prefer `object-src 'none'`, and add `base-uri`, `form-action`, and `frame-ancestors` per actual needs.
3. **Configure where HTML is returned:** use the DSL or writer on Servlet, Reactive APIs on WebFlux, or the corresponding HTML-serving layer if the frontend is separated.
4. **Test in Report-Only:** use DevTools and a reporting pipeline if set up; distinguish legitimate frontend violations from injected content or browser extensions.
5. **Fix the root cause of violations:** move inline scripts to files, add specific sources or nonces/hashes as appropriate, and avoid loosening the whole policy for one library.
6. **Enable enforcement and monitor:** test target browsers, verify login pages, error pages, proxies/CDNs, and security chains; update the policy when new integrations change resource-loading needs.

A checklist template to help review configurations:

| Decision | Example | Question to Answer During Review |
|---|---|---|
| Scripts | `script-src 'self'` | Are CDN/inline scripts truly necessary? |
| Connections | `connect-src 'self' https://api.example.com` | Why does the browser need to call this API? Are there WebSockets? |
| Forms | `form-action 'self'` | Are there payment or SSO flows submitting forms to another origin? |
| Frames | `frame-ancestors 'none'` | Do legitimate partners need to embed this page? |
| Deployment | HTTP header at frontend origin | Which HTML responses apply it? Does a proxy/CDN overwrite headers? |
| Monitoring | Report-Only then enforcement | Are there any unresolved legitimate violations? |

## 11. Hands-On Exercise and Self-Assessment

**Hands-on exercise:** Build a demo dashboard using one same-origin JS file, one cross-origin API, and an optional iframe. Create two Servlet configurations in turn, enabling only one approach at a time: (a) `contentSecurityPolicy(...).policyDirectives(...)`, (b) `new ContentSecurityPolicyHeaderWriter(...)` and `addHeaderWriter(...)`.

1. Read the HTML page's response headers and confirm your configured policy string is sent intact.
2. Add `connect-src 'self' https://api.example.com`, then test calling an allowed endpoint and an unlisted endpoint. Note the difference between being blocked by CSP and being blocked by CORS.
3. Switch the writer to Report-Only and observe the header name and browser behavior when a resource violates it.
4. Switch back to enforcing CSP; test an injected inline handler in a test environment. Match the Console message to the declared directive.
5. Add a dedicated `SecurityFilterChain` for the API if the demo has multiple chains, then verify which chain handles HTML responses.
6. If the demo includes WebFlux, configure the same policy via `ServerHttpSecurity` and compare the actual received HTTP headers.

**Self-assessment questions:**

1. Which part of the work does `ContentSecurityPolicyHeaderWriter` perform, and which part does the browser perform?
2. Why must the application decide the source list inside `policyDirectives(...)` itself?
3. Does adding `default-src 'self'` automatically configure `form-action` and `frame-ancestors`?
4. What is the difference between an enforcing CSP header and a Report-Only header?
5. When the frontend is served from a separate CDN, is CSP on API JSON responses sufficient to protect the page?
6. Why is a fixed nonce inside the writer's Java string not a secure CSP nonce implementation?
7. What distinct aspects do a writer unit test, an HTTP integration test, and browser testing each prove?

## 12. Key Takeaways

`ContentSecurityPolicyHeaderWriter` is the mechanism for **writing the CSP header to Servlet responses** in Spring Security. This API simply outputs the directives **chosen and provided by the application**; it does not auto-discover frontend resource origins or generate nonces. For Servlet apps, it can be configured concisely via `HttpSecurity.headers(...).contentSecurityPolicy(...)` or by registering the writer directly; for Reactive apps, use the corresponding `ServerHttpSecurity` API.

Protection effectiveness depends on choosing the right directives, placing the header on the HTML responses that need protection, avoiding overly broad sources, and actually testing in the browser. CSP adds mitigation against the impact of injected content, while safe data handling, CSRF, CORS, session security, and other HTTP defense mechanisms must still be implemented independently.
