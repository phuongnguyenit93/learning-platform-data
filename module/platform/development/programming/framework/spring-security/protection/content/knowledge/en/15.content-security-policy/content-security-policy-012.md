# Violation Reporting and the Roadmap from Observation to Blocking

> **Chapter:** Content Security Policy (CSP)  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. Learners configure both Servlet and Reactive, test web attack scenarios, and diagnose security conflicts during deployment.

## 1. Context: A Strict CSP Can Break a Live Application

A live Spring Boot application has a dashboard UI, UI libraries, external APIs, a payment system, and a rich-text editor. The team wants to move from having no CSP to:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'
~~~

This is a good starting point for discussion, yet turning on blocking immediately can break legitimate features:

- Pages still use an inline `<script>...</script>` block to initialize data.
- A UI library generates dynamic `<style>` elements without matching nonces/hashes.
- Product images load from a CDN absent from `img-src`.
- Frontend calls an API on another origin or opens a WebSocket absent from `connect-src`.
- SSO or payment forms POST to an origin outside `'self'`.

The practical rollout approach is not adding `'unsafe-inline'`, `'unsafe-eval'`, `*`, or `https:` by default to silence errors. Instead, use **violation reporting** to observe a proposed policy (*candidate policy*), remediate legitimate violations, and then transition step-by-step to **enforcement**.

**Lesson objectives:** distinguish enforcing headers from observing headers; understand violation report structures across reporting mechanisms; build a collector handling untrusted data; design a triage, testing, canary, and rollback workflow; and configure and test on both Spring Security Servlet and Reactive/WebFlux.

## 2. Enforcement and Report-Only: Two Different Purposes

The browser has two ways to receive a CSP policy via a document's HTTP response headers:

~~~http
Content-Security-Policy: script-src 'self'; object-src 'none'; base-uri 'self'
~~~

and:

~~~http
Content-Security-Policy-Report-Only: script-src 'self'; object-src 'none'; base-uri 'self'
~~~

| Characteristic | `Content-Security-Policy` | `Content-Security-Policy-Report-Only` |
|---|---|---|
| Purpose | **Enforce** policy restrictions | **Observe** a candidate policy |
| When an action violates it | Browser can **block** the action | Browser does not block **solely due to** the Report-Only policy |
| Console/violation event | Can appear | Can appear with corresponding disposition |
| Sends reports to endpoint | Yes, if configured and supported by browser | Yes, if configured and supported by browser |
| Suitable for | Active protection applied to users | Measuring impact before tightening policy |
| Guarantees not breaking the UI? | No | Errors can still arise from other mechanisms or another enforcing CSP |

Important: **Report-Only does not "enable light protection."** It does not stop scripts or connections under the candidate policy; it only generates observation signals within what the browser supports. If the application has no enforcing CSP at all, a script violating the candidate policy can still run.

### Both Headers Can Coexist

A common transition approach is keeping a stable enforcing policy while simultaneously testing a stricter candidate:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'unsafe-inline'; object-src 'none'
Content-Security-Policy-Report-Only: default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'self' https://api.example.net; object-src 'none'; base-uri 'none'; form-action 'self'
~~~

The first policy continues enforcing. The second reports behaviors that **would not comply** if it were enabled under the browser's support model. For example, an inline script may still execute because the enforcing policy allows `'unsafe-inline'`, while simultaneously generating a violation report against the `script-src 'self'` candidate.

Conversely, if another enforcing CSP already blocks a script, adding Report-Only cannot make that script run again. **Every enforcing CSP applies simultaneously; Report-Only only observes.**

### Report-Only Is Not a Complete Test for Every Directive

Some directives do not take effect or are not evaluated like an enforcing policy when placed in Report-Only. For example, `frame-ancestors` is a directive that must be verified using an enforcing CSP; never treat the absence of reports in observation mode as proof that clickjacking protection works. Support and reporting mechanics also vary across browser versions.

Therefore, use Report-Only to **collect signals**, not to replace full enforcement testing in browsers.

## 3. Three Stages in Upgrading CSP

A safe roadmap should have three distinct stages:

~~~mermaid
flowchart TD
    A[Inventory pages, resources, and execution paths] --> B[Design strict candidate CSP]
    B --> C[Emit Content-Security-Policy-Report-Only]
    C --> D[Collect and triage violations]
    D --> E{Are legitimate behaviors impacted?}
    E -- Yes --> F[Fix frontend or allow exact source]
    F --> C
    E -- No or resolved --> G[Test enforced CSP on staging]
    G --> H{Do business flows pass testing?}
    H -- Not yet --> F
    H -- Pass --> I[Canary / phased rollout]
    I --> J[Monitor errors, violations, and functionality]
    J --> K{Severe regression?}
    K -- Yes --> L[Rollback policy, investigate, and fix]
    L --> C
    K -- No --> M[Expand enforcement and maintain]
~~~

| Stage | Required Output | What Not to Do |
|---|---|---|
| **Observe** | Map of valid sources, remaining frontend issues, triaged violations | Assume zero reports means safe |
| **Verify blocking** | Browser genuinely rejects unauthorized actions while valid features run | Only check headers or rely solely on Report-Only |
| **Rollout** | Versioned policy, monitored, with a rollback path | Open wildcards/unsafe app-wide just to avoid a single error |

All metrics regarding violation rates, rollback thresholds, or observation windows must be set by the project team from **actual metrics**. There is no single fixed threshold fitting every application.

## 4. How Does CSP Send Violation Reports?

There are two mechanism families you commonly encounter in the browser ecosystem:

1. **`report-uri`:** the longstanding CSP mechanism instructing the browser to send JSON reports to a declared URL.
2. **`report-to` with Reporting API:** the policy references an endpoint group; the endpoint is declared via the corresponding reporting header, common in newer deployments.

Support varies by browser and version; production apps need testing on the actual browsers users run.

### 4.1. report-uri: Widely Compatible Option

Example candidate CSP:

~~~http
Content-Security-Policy-Report-Only: default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; font-src 'self'; connect-src 'self' https://api.example.net; object-src 'none'; report-uri /_csp/legacy-report
~~~

`/_csp/legacy-report` is an endpoint on the application's same origin. When a supporting browser decides to send a report, it typically uses:

~~~http
POST /_csp/legacy-report HTTP/1.1
Content-Type: application/csp-report
~~~

The body is JSON containing a `csp-report` object with fields describing the violation. Browsers may not send immediately or may not send every violation; the endpoint should not expect one request per user error occurrence.

`report-uri` is an older mechanism yet still valuable for compatibility. Do not equate it with `report-to`: payload shapes and endpoint specification differ.

### 4.2. report-to and Reporting-Endpoints

Example configuration using the Reporting API:

~~~http
Reporting-Endpoints: csp-endpoint="https://app.example.com/_csp/reports"
Content-Security-Policy-Report-Only: default-src 'none'; script-src 'self'; object-src 'none'; report-to csp-endpoint
~~~

Here:

- `Reporting-Endpoints` defines endpoint name `csp-endpoint` pointing to the report collection URL.
- `report-to csp-endpoint` inside CSP references **the endpoint name**, not a direct URL.
- Browsers supporting the Reporting API use the corresponding reporting format; payloads and delivery behavior do not necessarily match `application/csp-report`.

In environments with mixed browsers, both mechanisms can be declared:

~~~http
Reporting-Endpoints: csp-endpoint="https://app.example.com/_csp/reports"
Content-Security-Policy-Report-Only: default-src 'none'; script-src 'self'; object-src 'none'; report-uri /_csp/legacy-report; report-to csp-endpoint
~~~

In browsers supporting `report-to`, the newer mechanism may take precedence and ignore `report-uri` for that policy; non-supporting browsers may use `report-uri`. Do not assume browsers will send **two** reports per event. Test on target browsers.

Some systems also use the older `Report-To` group-declaration header. Its syntax and support are not strictly identical to `Reporting-Endpoints`; never mix examples from the two mechanisms without verification.

### 4.3. Why Prefer a Same-Origin Endpoint?

Early on, a reporting endpoint on the same origin as the page usually reduces extra transport and cross-origin reporting configuration. If using a collector on an independent origin, evaluate Reporting API requirements, privacy, TLS, cross-origin restrictions, and target browser policies.

More important than endpoint placement: it **actually receives reports from target browsers**, handles untrusted data safely, and never brings down the main application if the collector fails.

## 5. Reading Report Payloads: report-uri vs. Reporting API

The two mechanisms can differ in field names, structure, and content types. Never write a parser accepting only one format while pointing both mechanisms to the same indiscriminate path.

### 5.1. Example Payload from report-uri

This is an **illustrative sample** of a common format, not a guarantee that every browser always sends all fields:

~~~json
{
  "csp-report": {
    "document-uri": "https://app.example.com/dashboard",
    "violated-directive": "script-src-elem",
    "effective-directive": "script-src-elem",
    "original-policy": "default-src 'none'; script-src 'self'; report-uri /_csp/legacy-report",
    "blocked-uri": "inline",
    "disposition": "report",
    "source-file": "https://app.example.com/dashboard",
    "line-number": 27,
    "column-number": 5,
    "status-code": 200
  }
}
~~~

Meaning of key fields:

| Field | What It Helps Understand | Limitations |
|---|---|---|
| `document-uri` | HTML document carrying the CSP | May be stripped or omit certain URL parts |
| `effective-directive` | Directive that actually decided the check | Important when falling back from `default-src` |
| `violated-directive` | Directive name in the report | Some browsers emit similar or legacy values |
| `original-policy` | Policy that triggered the report | Long; normalize to a policy version for aggregation |
| `blocked-uri` | Rejected source/action, e.g., `inline` or host | Browsers may strip cross-origin URLs for privacy |
| `disposition` | `report` (Report-Only) or `enforce` (enforcing) | Separates observation signals from real blocks |
| `source-file`, `line-number`, `column-number` | Location associated with the violation | Not every report includes them or has exact accuracy |
| `status-code` | Associated HTTP status in the report | May be 0 or omitted in some situations |

The example above shows an inline script flagged by a candidate policy. Since `disposition: "report"`, it does not prove the script was blocked: check whether another enforcing CSP or a JavaScript error stopped it.

### 5.2. Example Report in Reporting API Format

Some browsers using the Reporting API may send an array of reports with camelCase `body` fields and `type`:

~~~json
[
  {
    "type": "csp-violation",
    "url": "https://app.example.com/dashboard",
    "user_agent": "Browser report metadata",
    "body": {
      "documentURL": "https://app.example.com/dashboard",
      "effectiveDirective": "connect-src",
      "blockedURL": "https://unknown.example",
      "originalPolicy": "default-src 'none'; connect-src 'self'; report-to csp-endpoint",
      "disposition": "report",
      "statusCode": 200
    }
  }
]
~~~

This too is only a **structural example**: exact fields, naming, and sent data depend on browser/version. `url`, `blockedURL`, or source details may be truncated to avoid leaking cross-origin details.

An endpoint serving the Reporting API typically needs to accept `Content-Type: application/reports+json`. Legacy `report-uri` endpoints typically expect `application/csp-report`. When designing a collector, **retain format detection** and normalize into one internal model rather than assuming both payloads share identical keys.

### 5.3. report-sample Can Include a Code Snippet

Adding the `'report-sample'` keyword to the matching directive lets supporting browsers include **a short sample of the rejected inline snippet** in the report:

~~~http
Content-Security-Policy-Report-Only: script-src 'self' 'report-sample'; style-src 'self' 'report-sample'; report-uri /_csp/legacy-report
~~~

This helps identify which inline script/style was affected, yet risks **collecting sensitive data or internal code**. Enable it only after assessing necessity, retention policies, and log access controls. Never collect entire requests/DOM trees or ship raw user data solely to "debug CSP."

## 6. Receiving No Reports Does Not Mean the Policy Is Correct

Violation reporting is observational, **not an absolute audit log**:

- Browsers may lack support for a directive, report format, or reporting endpoint.
- Reports may be sent asynchronously, batched, rate-limited, or dropped when tabs close, browsers go offline, or endpoints fail.
- Privacy settings, extensions, proxies, and network restrictions can affect delivery.
- A feature not visited by users during the observation window produces no signal.
- Zero reports does not guarantee the policy will not block or break a rare flow.
- CSP headers on a JSON API do not protect an HTML document served by another CDN/origin.
- Report-Only has limitations on certain directives, especially navigation/embedding mechanisms.

Therefore combine **CSP reports + Network/Console + browser testing + feature metrics + server logs**. A report alone also does not prove an attack occurred: a new font, a CDN hostname change, or an extension can trigger violations too.

### Observing Directly in the Browser

In an application or demo page controlled by your team:

1. Open DevTools → Network; select the **HTML document** response and inspect the actual CSP headers received.
2. Distinguish `Content-Security-Policy` from `Content-Security-Policy-Report-Only`.
3. Open Console/Issues to view violation messages, effective directives, and involved sources.
4. In Network, filter requests to `/_csp/legacy-report` or `/_csp/reports` when the browser decides to send a report.
5. Check collector requests in server logs/metrics to confirm the expected payload format arrives.
6. Run the same tests on target browsers and through real proxies/CDNs.

Do not rely solely on executing JavaScript directly in the **DevTools Console** to draw conclusions about a document's CSP, because user-entered Console code can be handled differently from code executed by the HTML parser or application scripts.

## 7. Designing a Secure Report-Receiving Endpoint

A CSP collector is typically an HTTP endpoint to which browsers send reports **without an application login session or CSRF token**. That means the endpoint can receive untrusted client data and even forged payloads.

Minimum requirements:

1. **Accept only required methods and content types:** typically POST with `application/csp-report` or `application/reports+json` on two clearly scoped routes.
2. **Limit body size:** enforce limits at proxy/gateway and application layers to avoid large report payloads exhausting memory.
3. **Rate-limit and control load:** protect the endpoint against floods and avoid heavy processing on the request path.
4. **Never trust report contents:** every URL, directive, user-agent, line number, or `original-policy` is client-supplied data; never treat it as ground truth.
5. **Do not log raw payloads by default:** normalize and sanitize fields, avoiding writing tokens, query strings, inline samples, or source code into shared logs.
6. **Return a brief response:** e.g., HTTP 204; do not force browsers to wait on lengthy analysis.
7. **Isolate collector failure from the main app:** reporting-system outages must never disrupt users accessing main pages.
8. **Retention and access policy:** restrict read access, retention windows, and analysis scope; reports can contain browsing metadata.

### CSRF and Authorization for Reporting Endpoints

Browser-sent CSP reports are not regular HTML forms carrying an application CSRF token. If the endpoint passes through Spring Security with CSRF protection, POSTs may receive 403 before reaching the controller. Configure a **CSRF exemption scoped strictly to the reporting routes**—never disable CSRF application-wide just to accept reports.

Similarly, if the collector requires login, browsers may fail to deliver reports in unauthenticated contexts like the login page. You can permit unauthenticated POSTs to the reporting endpoint, paired with size limits, rate limiting, validation, and payload distrust. A report **never** represents a request to mutate user business data.

Never feed values received from reports into CSP configuration to auto-open sources: malicious actors can forge reports to coerce allowlist expansion.

## 8. Servlet/Spring MVC Collector Example

This minimal controller illustrates the path for both payload types. It simply returns HTTP 204 without logging raw payloads:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CspReportController {

    @PostMapping(
        path = "/_csp/legacy-report",
        consumes = "application/csp-report"
    )
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void receiveLegacy(@RequestBody String reportJson) {
        // Illustration: validate size, parse JSON against schema,
        // strip sensitive data, then forward normalized event to pipeline.
        // Never trust URLs or content from reportJson.
    }

    @PostMapping(
        path = "/_csp/reports",
        consumes = "application/reports+json"
    )
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public void receiveReportingApi(@RequestBody String reportsJson) {
        // Reporting API can send a JSON array of reports.
        // Never log raw reportsJson; never auto-allowlist sources.
    }
}
~~~

**This is not a complete production collector.** Using `@RequestBody String` requires enforcing body size limits **before** loading the entire payload into memory. A real application needs schema validation, normalization, rate limiting, and internal telemetry. If additional MIME variations are needed, update mappings after evidence from target browsers; never open `*/*` out of habit.

### Spring Security Config Permitting Only Collector Routes

Servlet example illustrating part of the configuration for an app needing a public collector:

~~~java
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.util.matcher.AntPathRequestMatcher;

// Place inside the HttpSecurity config of the chain handling these routes.
http.authorizeHttpRequests(auth -> auth
    .requestMatchers(
        HttpMethod.POST,
        "/_csp/legacy-report",
        "/_csp/reports"
    ).permitAll()
    .anyRequest().authenticated()
);

http.csrf(csrf -> csrf
    .ignoringRequestMatchers(
        new AntPathRequestMatcher("/_csp/legacy-report", "POST"),
        new AntPathRequestMatcher("/_csp/reports", "POST")
    )
);
~~~

Here only the two POST report-collection routes are exempted from CSRF. **Every other state-changing form or API still requires proper CSRF protection.** This example authorization snippet must be merged with the project's actual security chain rules, static resources, and login setup; do not copy `anyRequest().authenticated()` if it breaks legitimate public flows. Matcher APIs can vary across Spring Security versions; verify against your project's exact version.

## 9. Reactive/WebFlux Collector Example

With WebFlux, a controller can receive reports asynchronously via `Mono`:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Mono;

@RestController
public class ReactiveCspReportController {

    @PostMapping(
        path = "/_csp/legacy-report",
        consumes = "application/csp-report"
    )
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public Mono<Void> receiveLegacy(@RequestBody Mono<String> body) {
        return body.then(); // Illustration receiving and discarding payload.
    }

    @PostMapping(
        path = "/_csp/reports",
        consumes = "application/reports+json"
    )
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public Mono<Void> receiveModern(@RequestBody Mono<String> body) {
        return body.then(); // Real pipeline must parse/validate/rate-limit.
    }
}
~~~

On the reactive stack as well, enforce body size limits at the HTTP/message codec or gateway layer; `Mono<String>` does not protect against oversized payloads on its own. A real collector can push **sanitized events** into a queue or downstream processor, without unbounded storage or blocking operations on the event loop.

CSRF exemption scoped strictly to **the exact reporting endpoints** must be configured in `ServerHttpSecurity` using appropriate request matchers. Never copy `HttpServletRequest` or Servlet filters into WebFlux; the two stacks use distinct APIs. When frontend and API live on separate origins, identify which server actually serves HTML and where reports are collected.

## 10. Configuring Report-Only in Spring Security Servlet

Spring Security provides a CSP DSL. In a Servlet app, the example below configures a candidate policy with `report-uri`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ServletCspReportOnlyConfig {

    private static final String CANDIDATE_POLICY =
        "default-src 'none'; " +
        "script-src 'self'; " +
        "style-src 'self'; " +
        "img-src 'self' https://images.example.net; " +
        "font-src 'self'; " +
        "connect-src 'self' https://api.example.net; " +
        "object-src 'none'; " +
        "base-uri 'none'; " +
        "form-action 'self'; " +
        "report-uri /_csp/legacy-report";

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http.headers(headers -> headers
            .contentSecurityPolicy(csp -> csp
                .policyDirectives(CANDIDATE_POLICY)
                .reportOnly()
            )
        );
        return http.build();
    }
}
~~~

`reportOnly()` instructs **this CSP configuration** to emit `Content-Security-Policy-Report-Only` instead of an enforcing CSP. That does not mean other CSPs in the application are disabled. If a reverse proxy or another security chain still emits `Content-Security-Policy`, browsers continue blocking under that enforcing policy.

With `report-to`, the application must also add the corresponding reporting-endpoint declaration header (such as `Reporting-Endpoints`) at the HTML-serving layer; `policyDirectives(...)` only puts the policy string into CSP and does not create a collector or endpoint automatically.

### Moving to Enforcement

Once the candidate policy passes verification steps:

~~~java
http.headers(headers -> headers
    .contentSecurityPolicy(csp -> csp
        .policyDirectives(ENFORCED_POLICY)
        // Omit reportOnly() to emit an enforcing CSP.
    )
);
~~~

`ENFORCED_POLICY` represents the tested and reviewed directive string. You can keep `report-uri`/`report-to` inside the **enforcing CSP** to continue collecting violations with the corresponding `disposition`. Do not automatically strip reporting endpoints upon enforcing if ongoing monitoring is still needed.

In some deployments, teams keep an **enforced baseline** and a **Report-Only candidate** active simultaneously. Configure both headers intentionally using appropriate header components (Spring, filter, or proxy), verify real responses, and avoid writers overwriting or duplicating unintended policies. Never repeat the CSP DSL assuming two independent headers will automatically emerge.

## 11. Configuring Report-Only in Spring Security Reactive/WebFlux

WebFlux uses `ServerHttpSecurity` and `SecurityWebFilterChain`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveCspReportOnlyConfig {

    @Bean
    SecurityWebFilterChain springSecurityFilterChain(ServerHttpSecurity http) {
        String candidatePolicy =
            "default-src 'none'; " +
            "script-src 'self'; " +
            "style-src 'self'; " +
            "img-src 'self' https://images.example.net; " +
            "font-src 'self'; " +
            "connect-src 'self' https://api.example.net; " +
            "object-src 'none'; " +
            "base-uri 'none'; " +
            "form-action 'self'; " +
            "report-uri /_csp/legacy-report";

        http.headers(headers -> headers
            .contentSecurityPolicy(csp -> csp
                .policyDirectives(candidatePolicy)
                .reportOnly()
            )
        );
        return http.build();
    }
}
~~~

Report-Only semantics are governed by the browser and **do not change between Servlet and WebFlux**. The only differences are the server configuration API and HTML serving path.

When switching to enforcement in WebFlux, remove `reportOnly()` from the corresponding configuration after policy verification. Note that DSL names and capabilities can vary across Spring Security versions; verify against your project's actual dependency when running tests.

### Decoupled Frontend and Backend

If Spring WebFlux returns only JSON or SSE at `https://api.example.net` while HTML is served by a CDN at `https://app.example.com`, attaching Report-Only to JSON responses **does not observe the HTML document's CSP**. To capture frontend violations, the Report-Only header must be emitted alongside **HTML responses** from the frontend-serving system, while the collector endpoint can live on a dedicated backend.

## 12. Triaging Violations: Legitimate Bug or Anomalous Signal?

To avoid missteps, classify each report by **behavior + page + policy version + browser + environment**:

| Violation Symptom | Possible Legitimate Cause | Remediation Path |
|---|---|---|
| `script-src-elem` flags inline script | Template needs bootstrap script | Move to file or issue nonce/hash properly |
| `script-src-attr` flags `onclick`/`onerror` | Legacy inline handler | Refactor to `addEventListener` |
| `style-src-elem` flags style block | CSS-in-JS or template inline CSS | Move CSS to file or integrate nonce/hash |
| `style-src-attr` flags style attribute | UI uses `style="..."` | Switch to CSS classes or compatible styling |
| `img-src` flags image CDN | Image host uninventoried | Vet source; open only the exact CDN |
| `font-src` flags webfont | Font hosted on different origin from stylesheet | Fix `font-src`; check font CORS separately |
| `connect-src` flags API | API/WebSocket/SSE outside allowlist | Verify protocol, port, host, and business need |
| `form-action` flags submission | Cross-origin SSO/payment form | Allow exact approved target; check server |
| `base-uri` flags `<base>` tag | Frontend uses base tag for routing | Check URLs; prefer removing base if unneeded |
| `script-src` flags `eval` | Development build or legacy library | Use production build; remove eval need |
| Many unfamiliar URLs from extensions | Browser extensions or injected content | Never auto-allow; triage by browser/context |

### Questions Before Adding a Source

1. Which **feature** does the blocked URL or code belong to?
2. Who owns and operates that source? Are user uploads or tenants present?
3. Which routes, versions, and browsers exhibit the violation?
4. Can the **frontend be fixed** instead of adding `'unsafe-inline'`, `'unsafe-eval'`, `*`, or `https:`?
5. What extra behaviors would adding this source open beyond the failing feature?
6. Is CSP the primary cause, or are CORS, authentication, CSRF, 404/500, cookies, WSS, or proxies involved?

A single report does not prove an external host belongs in CSP. Automatically adding source expressions from `blocked-uri` is especially dangerous: client-sent reports can be forged to pressure allowlist expansion.

## 13. Normalizing and Aggregating Violation Data

Do not accumulate millions of raw logs and read them manually. A straightforward reporting pipeline:

~~~mermaid
flowchart LR
    A[Browser CSP violation] --> B[POST report-uri or Reporting API]
    B --> C[Collector enforces size and rate limits]
    C --> D[Parse, validate, strip sensitive data]
    D --> E[Normalize directive, policy version, document route]
    E --> F[Group and aggregate metrics]
    F --> G[Dashboard and operational alerts]
    G --> H[Review: fix code or update policy]
~~~

Fields useful for **grouping**:

- **Policy version:** e.g., release tag or policy hash to compare before/after deploy.
- **Disposition:** `report` or `enforce`.
- **Effective directive:** `script-src-elem`, `connect-src`, `img-src`, etc.
- **Route pattern:** `/dashboard`, `/checkout`; strip query strings if they hold sensitive data.
- **Blocked resource origin:** when safely derivable; never assume full URLs are always supplied.
- **Browser / environment:** if collection is permitted and reliable.
- **Timestamp and build:** helps correlate with deployments/feature flags.

### Why Strip Sensitive Data?

A report can carry document URLs, resource URLs, the full policy, or an inline code snippet when `'report-sample'` is enabled. Such data may contain tokens in query strings, identifying addresses, search parameters, or internal code.

Therefore:

- Do not store full URLs unnecessarily; keep sanitized origin and path.
- Strip potentially sensitive tokens/queries/fragments; cap field character lengths.
- Never treat `source-file` or `blocked-uri` as trusted URLs for the server to fetch (prevent SSRF).
- Never render raw CSP reports into HTML pages or log viewers without escaping.
- Restrict report dashboard read permissions to authorized personnel.

### Do Not Equate "Report Count" with "Affected User Count"

A single page load can trigger multiple violations of the same type; a browser may batch or drop reports; users who have not visited a feature produce no data. Hence **raw report counts are not functional error rates**.

Teams should combine report data with E2E tests, frontend error rates, feature telemetry, and other operational signals. If tracking a "page loads with CSP violation rate," define the denominator and browser coverage before using it for rollout decisions.

## 14. Designing a Phased Policy

Suppose an application initially has:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' https:; connect-src 'self' https:
~~~

The team wants to reduce risk yet cannot refactor the entire frontend in one release. Changes can be staged:

| Phase | Main Change | Verification |
|---|---|---|
| 0. Baseline | Record current CSP, features, and resource origins | Browser + asset/network inventory |
| 1. Candidate | Report-Only with narrow source lists and no unsafe keywords | Violations per directive, route, and browser |
| 2. Refactor | Move inline handlers/scripts, remove eval, drop unused CDNs | Unit/integration/E2E tests |
| 3. Staging enforcement | Enable candidate as enforcing CSP in test env | Verify intentional blocks and valid features |
| 4. Canary | Enable enforced CSP on a controlled subset of responses/users | JS/UI/API errors, conversion/checkout, CSP reports |
| 5. Expand | Broaden scope and establish new baseline | Zero unhandled regressions |
| 6. Maintain | Version policy, review sources and reporting | QA after frontend/CDN changes |

For policies containing nonces, generate a **fresh nonce per HTML response**, keeping the CSP header synchronized with trusted script/style elements. For hashes, compute digests over final inline content and update whenever builds change. Never retain unsafe inline code via indefinite `'unsafe-inline'` without an explicit risk sign-off.

### Canary by Response or Feature Group

You can enable enforced CSP first on a lower-complexity route or a pilot user group, then expand. When branching per response, ensure:

- Exact HTML responses get the right policy; do not attach enforcement candidates mistakenly only to JSON APIs.
- Reverse proxies/CDNs do not mix policies across cached variants with differing content.
- With dynamic nonces, each response's header and HTML stay matched.
- A **pre-tested** rollback mechanism and clear owner exist.
- Rollback procedures never accidentally disable other security headers such as HSTS.

A configuration "enabled for 1%" that gets cached at a CDN and served to everyone else can create unintended blast radius. Verify where policy decisions happen and how caching behaves before running a canary.

## 15. Rollout Quality: When Is It Ready to Block?

There is no formula based solely on "0 reports." A policy is generally ready for enforcement trials when:

1. **Scope is clear:** primary HTML routes, supported browsers, and truly needed asset/API origins are known.
2. **Critical legitimate violations are resolved:** login, navigation, forms/checkout, uploads, printing, real-time dashboards, and UI libraries do not break in testing.
3. **Source list is reviewed:** new sources have owners and justification; unnecessary wildcards/unsafe keywords are avoided.
4. **Reporting works well enough to observe:** collector receives demo reports from target browsers with an assigned dashboard/team.
5. **Staging enforcement passes:** tests cover both deliberately blocked scripts/images/APIs and valid business flows.
6. **Rollback is ready:** the exact change/feature flag/config that restores a stable baseline without breaking other security headers is verified.

During canary, additionally monitor JavaScript health, UX, key business task success rates, CSRF/CORS issues, WebSocket reconnects, and HTTP 4xx/5xx rates. A sudden report spike can mean the tight policy is accurately catching untrusted sources—or that a legitimate feature just broke—so triage rather than blindly rolling everything back.

## 16. Server Testing: Servlet with MockMvc

Server tests verify Spring Security returns **the exact header name**. Assuming the app has HTML route `/dashboard` and MockMvc uses Spring Security filters:

~~~java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;

mockMvc.perform(get("/dashboard"))
    .andExpect(header().string(
        "Content-Security-Policy-Report-Only",
        containsString("script-src 'self'")
    ))
    .andExpect(header().string(
        "Content-Security-Policy-Report-Only",
        containsString("report-uri /_csp/legacy-report")
    ));
~~~

When switching to enforcement, tests expect header:

~~~java
mockMvc.perform(get("/dashboard"))
    .andExpect(header().string(
        "Content-Security-Policy",
        containsString("script-src 'self'")
    ));
~~~

### Testing the Legacy Collector

Assuming `CspReportController` and exact endpoint CSRF exemption are configured:

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

String reportJson =
    "{\"csp-report\":{\"document-uri\":\"https://app.example.com/dashboard\"," +
    "\"effective-directive\":\"script-src-elem\",\"blocked-uri\":\"inline\"}}";

mockMvc.perform(post("/_csp/legacy-report")
    .contentType("application/csp-report")
    .content(reportJson))
    .andExpect(status().isNoContent());
~~~

This 204 test only proves the request reached the endpoint. To verify a real reporting system, add tests for parsing/schema validation, size limits, rate limits, sensitive-data stripping, and event dispatch into the pipeline. Never use a passing collector test to conclude browsers definitely deliver reports.

## 17. Server Testing: Reactive with WebTestClient

With a WebFlux app, test the HTML response:

~~~java
webTestClient.get()
    .uri("/dashboard")
    .exchange()
    .expectHeader()
    .valueMatches(
        "Content-Security-Policy-Report-Only",
        ".*script-src 'self'.*"
    );
~~~

Test the report-receiving endpoint, assuming matching routes and security config:

~~~java
webTestClient.post()
    .uri("/_csp/legacy-report")
    .header("Content-Type", "application/csp-report")
    .bodyValue("""
        {"csp-report":{"effective-directive":"connect-src",
                       "blocked-uri":"https://unknown.example"}}
        """)
    .exchange()
    .expectStatus().isNoContent();
~~~

The `"""` syntax requires a Java version supporting text blocks; on older Java versions, replace with a standard JSON string. In real browser tests, verify `Content-Security-Policy-Report-Only` on **HTML responses**, not only on 204 report responses or JSON APIs.

## 18. Browser Testing: Comparing Reports Against Real Blocking

A minimal demo can use HTML:

~~~html
<!doctype html>
<html lang="en">
<head><meta charset="UTF-8"><title>CSP rollout demo</title></head>
<body>
  <p>Evaluating CSP policy</p>

  <!-- Inline script to observe violation; harmless content -->
  <script>console.log("CSP inline test");</script>

  <img src="https://untrusted.example/demo.png" alt="Test image">
  <button id="reload" type="button">Test API fetch</button>

  <!-- Same-origin JS file registering click handler -->
  <script src="/js/csp-demo.js" defer></script>
</body>
</html>
~~~

In `/js/csp-demo.js`:

~~~javascript
document.getElementById("reload").addEventListener("click", async () => {
  try {
    await fetch("https://untrusted.example/demo-api");
  } catch (error) {
    console.warn("Request failed or blocked:", error);
  }
});
~~~

Test the candidate:

~~~http
Content-Security-Policy-Report-Only: default-src 'none'; script-src 'self'; img-src 'self'; connect-src 'self'; object-src 'none'; report-uri /_csp/legacy-report
~~~

**Expectation:** supporting browsers can report violations for the inline script, unlisted image, and unlisted fetch; yet none of those actions **are blocked solely by Report-Only**. The image or fetch might still fail due to network, DNS, CORS, or other causes, so do not use their standalone success/failure to measure Report-Only effectiveness.

Then test enforcement:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'self'; img-src 'self'; connect-src 'self'; object-src 'none'; report-uri /_csp/legacy-report
~~~

In this mode, the browser blocks unauthorized actions within policy scope. `/js/csp-demo.js` can still run due to `script-src 'self'`; the inline script lacking a nonce/hash will be refused. Watch DevTools to distinguish `disposition: "enforce"` from `disposition: "report"` when reports appear.

### Verification Matrix

| Test Case | Report-Only | Enforcement |
|---|---|---|
| Inline script without nonce/hash | Can generate violation; not blocked by this policy | Blocked if policy disallows inline |
| Same-origin JS file | No violation under `script-src 'self'` | Allowed under CSP |
| Image from host outside `img-src` | Can report violation; not blocked by this policy | Blocked by CSP |
| `fetch` to host outside `connect-src` | Can report violation; not blocked by this policy | Blocked by CSP |
| Collector returns 404/403 | Report may not be saved | Policy can still block; reporting fails |
| HTML route carries another enforcing CSP | Another enforcing policy can block | Must satisfy all enforcing CSPs |

**Do not test with non-existent external URLs and guess outcomes**: a connection failing due to DNS does not prove CSP blocked it. In learning environments, use controlled test origins and read the browser's policy messages directly.

## 19. Troubleshooting: Missing Reports, Wrong Reports, Unexpected Blocks

| Symptom | Cause to Check | Resolution |
|---|---|---|
| No reports arrive | Browser lacks support, wrong endpoint, no violations triggered, network/extensions, or rate limit | Check HTML headers, Console, Network, target browsers |
| Console shows violation yet collector gets nothing | Wrong `report-uri`/`report-to`, endpoint 403/404, missing `Reporting-Endpoints` | Test sample payload, check collector and requests |
| Report POST gets 403 in Spring | CSRF protection or authorization blocks endpoint | Exempt CSRF and permit only the exact collector POST routes |
| Collector returns 415 | Content-type mapping mismatch | Distinguish `application/csp-report` and `application/reports+json` |
| Collector overwhelmed by volume | Many violations, floods, or missing limits | Size limits, rate limits, sampling/dedup, and queueing |
| Reports arrive yet shape differs from samples | Different browser, mechanism, or stripped fields | Parse flexibly with schema validation; rely on effective directive |
| Script runs yet Report-Only logs violations | Report-Only does not enforce | Check enforcing CSP separately |
| Script still blocked after removing enforcing CSP in code | Proxy/CDN or another chain still emits CSP | Inspect all response headers |
| Duplicate reports for one violation | Multiple policies, repeated triggers, browser retries | Group by policy, directive, route |
| `enforce` reports appear after rollout | Enforced CSP now blocks real cases | Triage and correlate with functional metrics |
| API host is in candidate yet `fetch` fails | CORS/auth/network; not just CSP | Inspect Network, preflight, status, and logs |
| WebSocket fails despite `connect-src` allowing it | WSS/proxy/Origin/server auth | Check handshake and backend logs |
| Browser omits `frame-ancestors` in Report-Only | Directive has limitations in Report-Only | Test enforced policy in a controlled environment |
| HTML CSP unchanged after deploy | CDN/cache serves HTML with stale headers | Check final responses and cache behavior |
| Nonce matches on server yet mismatches HTML | Filter/template/cache emits mismatched values | Synchronize nonce per response; fix caching |

### Example with Multiple Enforcing CSPs

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' https://static.example.net
Content-Security-Policy: default-src 'self'; script-src 'self'
~~~

A script from `https://static.example.net` can be blocked by the second policy even though the first allows it. The browser does not pick the "latest header" to overwrite earlier policies; **all enforcing CSPs take effect**. If Report-Only is also present, distinguish its signals by disposition/policy version.

## 20. A Complete Rollout Scenario

**Context:** A Spring MVC ordering system has a dashboard, checkout page, POST-form SSO, a CSS library, a CDN for images, and a cross-origin API. The team wants to remove `'unsafe-inline'` from the script policy and tighten allowlists.

### Phase A — Inventory and Baseline Measurement

The team collects a list:

| Feature | Active Source / Behavior | Directive to Evaluate |
|---|---|---|
| Dashboard bootstrap | Static inline script | `script-src` + nonce/hash or external file |
| Action buttons | Inline `onclick` | `script-src-attr`; should refactor |
| UI CSS | CDN stylesheet | `style-src` |
| Fonts | Font CDN on different host from stylesheet | `font-src` and font CORS |
| Product images | Image CDN | `img-src` |
| API calls | HTTPS API | `connect-src` and CORS |
| Checkout form | Same-origin form POST | `form-action 'self'` |
| SSO redirect/form POST | Cross-origin IdP | Inspect actual flow; may need `form-action` |

### Phase B — Report-Only Candidate

The team tests a policy without `'unsafe-inline'`:

~~~http
Content-Security-Policy-Report-Only: default-src 'none'; script-src 'self'; script-src-attr 'none'; style-src 'self' https://styles.example.net; img-src 'self' https://images.example.net; font-src 'self' https://fonts.example.net; connect-src 'self' https://api.example.net; object-src 'none'; base-uri 'none'; form-action 'self' https://idp.example.net; report-uri /_csp/legacy-report
~~~

After observing, the team **does not** add `'unsafe-inline'` just because the dashboard logged violations. They move inline handlers into JavaScript using `addEventListener`; the static bootstrap script is moved to a file or given a valid hash. They verify `https://idp.example.net` is genuinely the SSO form target instead of opening `form-action https:`.

### Phase C — Enforced on Staging

The team promotes the refined policy to `Content-Security-Policy` on staging and tests:

1. Login/logout, SSO, dashboard, and checkout.
2. CSS, fonts, images, responsive images, and rich-text editor.
3. APIs, WebSockets, or SSE if present, checking CORS and Origin validation too.
4. Unauthorized inline scripts: the browser must refuse them.
5. Error pages, redirects, and routes handled by different chains/proxies.

When issues arise, the team reads the **effective directive** in Console, analyzes the root cause, fixes code or updates the reviewed allowlist, and retests. Never turn off CSP/CSRF/CORS system-wide just to get one flow working.

### Phase D — Canary, Monitoring, and Rollback

The team rolls out enforcement to a selected set of routes or user cohorts, ensuring CDN caching does not mix policies. During canary, they monitor:

- `enforce` violations by directive and route.
- JavaScript errors and incomplete user flows.
- Success rates for login, checkout, and critical operations.
- Collector health, malformed report rates, and 4xx/5xx responses.
- New reports following CDN/script/font deployments.

If a severe regression occurs, the team reverts to the previous known-good policy version while keeping other protections intact, then fixes the root cause. Rollback does not mean deleting all CSP; the goal is returning to **the safest compatible baseline**, then resuming tightening.

## 21. Hands-On Exercise

**Task:** Implement CSP monitoring and one trial transition from observation to blocking on a Spring Security application you control.

1. Create an HTML route `/csp-lab` with a small inline script, a same-origin script file, and an image from a test host outside the allowlist.
2. Configure Spring Security Servlet to emit `Content-Security-Policy-Report-Only` with `script-src 'self'` and `img-src 'self'`; add `report-uri /_csp/legacy-report`.
3. Create a POST endpoint accepting `application/csp-report` and returning HTTP 204. Exempt CSRF only for the reporting route—never disable CSRF app-wide. Set suitable size/rate limits in test config.
4. In DevTools, trigger violations and inspect Console/Network; verify whether the collector receives demo reports.
5. Read `effective-directive`, `blocked-uri`, and `disposition` in reports and compare with observed page behavior.
6. Test the Reporting API with `Reporting-Endpoints` and `report-to` on a supporting browser; compare content type, payload structure, and coverage with `report-uri`.
7. Fix the inline script by moving it to an external file or properly applying a hash/nonce. Never add `'unsafe-inline'` just to eliminate reports.
8. Switch the candidate to enforcing CSP in a test environment; verify unauthorized elements are blocked by the browser while legitimate features still work.
9. Write MockMvc/WebTestClient tests checking headers across both phases and the collector's 204 response.
10. Draft a canary plan: scope, business metrics, report reviewers, rollback triggers, cache-isolation measures, and fallback policy version.

### Self-Assessment Questions

1. Does `Content-Security-Policy-Report-Only` block violating scripts? What happens if another enforcing CSP shares the same response?
2. Why cannot receiving zero CSP reports be treated as proof that a page is secure?
3. What is the difference between `report-uri` and `report-to`? Why is supporting both sometimes necessary?
4. Which endpoint typically accepts `application/csp-report`, and which accepts `application/reports+json`?
5. What do `disposition: "report"` and `disposition: "enforce"` help distinguish?
6. Why should a CSP collector not require a CSRF token like a regular business form? How do you scope the exemption safely?
7. Why must sensitive data be stripped before storing reports, especially when `'report-sample'` is enabled?
8. If a report's `blocked-uri` points to an unfamiliar domain, should that domain be added automatically to the allowlist?
9. Why must a satisfactory Report-Only policy still undergo enforcement testing in browsers?
10. When Spring Boot serves only JSON while a CDN serves HTML, where should the Report-Only header be emitted?
11. A response carries two enforcing CSPs—one allows a CDN and one blocks it. How does the browser handle this?
12. When should a team roll back, and why should a rollback retain a stable protective baseline rather than stripping all security headers?

## 22. Key Takeaways

**An effective CSP rollout does not stop at adding one header.** Start by inventorying sources and features, use `Content-Security-Policy-Report-Only` to observe a candidate, collect and triage violation reports, fix frontend code or open sources intentionally, and test enforcing `Content-Security-Policy` before canary/rollout. `report-uri` and `report-to`/Reporting API differ in coverage and payload formats; collectors must treat all reports as untrusted data, bound resources, protect privacy, and avoid introducing new vulnerabilities.

With Spring Security **Servlet** or **Reactive/WebFlux**, place CSP on the **HTML responses browsers actually render**, verify exact header names and collector routing. Report-Only does not replace real enforcement testing; raw report counts do not fully measure impact. CSP must operate alongside escaping/sanitization, CORS, CSRF, HSTS, HTTP firewall, authentication/authorization, and session protection from `SPRING_SECURITY_HTTP_PROTECTION`.
