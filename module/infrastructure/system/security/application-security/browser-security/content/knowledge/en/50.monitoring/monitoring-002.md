# CSP violation

Content Security Policy (CSP) helps browsers restrict which resources and actions a web page is allowed to perform. When content violates the policy, the browser can block that action and generate a violation report. CSP violation monitoring collects, analyzes, and tracks these reports to detect misconfigurations, unexpected changes, inappropriate third-party integrations, or signs of exploitation.

A CSP report is a technical signal; it does not automatically prove an attack occurred. It may appear when an application deploys a new script, when an extension injects code, when a browser blocks a legitimate resource under the current policy, or when untrusted content attempts to execute. Reports must be correlated with the active policy, URL, browser, release version, and actual behavior to determine the root cause.

This lesson belongs to the <code>SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY</code> module, focusing on the security boundaries between the browser, origin, cookies, and web application. It covers how to monitor CSP violations to support XSS, CSRF, and clickjacking defenses; how to ingest reports safely; how to triage noise; and how to use observed data to improve security policies.

## Objectives

After this lesson, you will be able to:

- Explain when browsers generate CSP violations and distinguish enforce policies from Report-Only policies.
- Configure report-receiving endpoints using legacy compatibility mechanisms and the Reporting API.
- Read key fields in legacy reports, Reporting API reports, and <code>securitypolicyviolation</code> events.
- Build an endpoint that ingests untrusted input, enforces size limits, normalizes fields, and minimizes sensitive data.
- Classify violations into misconfigurations, application changes, third-party integrations, extension behavior, or indicators of attack.
- Track trends, detect regressions, and use reports to roll out CSP safely.

## 1. What is a CSP violation?

CSP is a policy sent by the application server to the browser, typically via the <code>Content-Security-Policy</code> HTTP response header. The policy can restrict sources for scripts, styles, images, fonts, network connections, frames, objects, workers, and many other behaviors. When an action does not satisfy the policy, the browser handles it according to the policy mode and may generate a violation.

For example, a page only allows scripts from its own origin:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'
~~~

If the page attempts to load a script from a disallowed origin, the browser can block the request and generate a report. If the page attempts to execute an inline script block when the policy disallows inline scripts, the browser can block execution and generate a corresponding report.

A violation may involve:

- Disallowed inline scripts or styles.
- JavaScript using <code>eval()</code> or equivalent mechanisms when disallowed by the policy.
- Scripts, stylesheets, images, fonts, or media loaded from sources not in the allowlist.
- <code>fetch()</code>, XHR, WebSocket, or other network requests restricted by <code>connect-src</code>.
- Iframes or embedded windows failing <code>frame-src</code>, <code>child-src</code>, or <code>frame-ancestors</code>.
- Forms submitting data to targets not permitted by <code>form-action</code>.
- Documents with a <code>base</code> URL incompatible with <code>base-uri</code>.
- Workers or plugins restricted by their corresponding directives.

CSP violations do not occur solely from XSS payloads. A frontend deployment that changes the CDN domain, adds analytics, alters the bundler, or introduces new inline styles can also trigger reports.

### Violations in enforce and Report-Only modes

There are two modes to distinguish:

| Mode | Header | Behavior | Purpose |
|---|---|---|---|
| Enforce | <code>Content-Security-Policy</code> | The browser applies the policy and blocks violating actions | Protect users |
| Report-Only | <code>Content-Security-Policy-Report-Only</code> | The browser logs violations without blocking under this policy | Observe a policy before enforcing |

When a policy in Report-Only mode logs an inline script, that script can still run unless blocked by another enforced policy. Therefore, do not interpret a report with a <code>disposition</code> of <code>report</code> as proof that the browser blocked the content.

A response can carry multiple CSP policies. Enforced policies are applied independently; adding a stricter policy does not weaken an older one. Report-Only policies can also generate additional reports for the same action. During analysis, you must know exactly which policy produced each report.

<code>Content-Security-Policy-Report-Only</code> must be sent via an HTTP response header; do not use a <code>meta</code> tag to replace this mechanism. Some directives are only meaningful in headers, and reporting capabilities also depend on the browser.

## 2. CSP monitoring flow

A basic monitoring system consists of these steps:

1. The application returns a CSP policy along with reporting endpoint information.
2. The browser loads the page and evaluates actions against the policy.
3. Upon detecting a violation, the browser applies enforce or Report-Only behavior.
4. The browser may send a report to the endpoint using a supported mechanism.
5. The endpoint validates the format, enforces size limits, and normalizes data fields.
6. The system stores minimized events, groups them, and detects trends.
7. The development team verifies the root cause, adjusts the application or policy, and continues monitoring.

~~~mermaid
flowchart TD
    A["HTTP response with CSP"] --> B["Browser evaluates action"]
    B --> C{"Policy violation?"}
    C -->|No| D["Continue per policy"]
    C -->|Yes| E["Enforce or Report-Only"]
    E --> F["Generate violation event/report"]
    F --> G["Endpoint receives report"]
    G --> H["Validate, limit, and normalize"]
    H --> I["Store minimized event"]
    I --> J["Group and analyze"]
    J --> K["Investigate, fix app or policy"]
~~~

Reports are sent asynchronously and may be batched or delayed by the browser. Do not treat the report-receiving endpoint as a request-blocking control. CSP enforcement happens inside the browser according to the policy; the endpoint only receives observational signals.

Reports may fail to reach the server because the browser does not support the configured mechanism, the endpoint is unreachable, the network drops, the user closes the tab, privacy policies interfere, or report throttling applies. Thus, never use report counts as the sole metric to conclude that CSP is active.

## 3. Configuring reporting endpoints

CSP has two common reporting mechanisms: <code>report-uri</code> and <code>report-to</code> paired with the Reporting API. <code>report-uri</code> is the legacy mechanism, still useful for compatibility. <code>report-to</code> uses an endpoint group declared via the <code>Reporting-Endpoints</code> header on supporting browsers.

To support multiple browser versions, both can be configured during transition periods, verifying actual behavior across the product's browser matrix.

### Configuring the Reporting API

Example response headers:

~~~http
Reporting-Endpoints: csp-endpoint="https://app.example.test/csp-reports"
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; report-to csp-endpoint; report-uri /csp-reports
~~~

In the example:

- <code>Reporting-Endpoints</code> maps the group name <code>csp-endpoint</code> to the report-receiving URL.
- <code>report-to csp-endpoint</code> instructs supporting browsers to use the declared endpoint group.
- <code>report-uri /csp-reports</code> provides a compatibility path for browsers still using the legacy mechanism.
- The header used is <code>Content-Security-Policy-Report-Only</code>, so this policy only reports and does not block content.

Once the policy is verified, the application can switch to the enforce header:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; report-to csp-endpoint; report-uri /csp-reports
~~~

Endpoints should use HTTPS and belong to organization-controlled infrastructure. For example, using the same origin simplifies configuration and operations. Never put tokens, emails, session IDs, or personal data in the endpoint URL or query string.

### Configuring legacy report-uri

Minimal configuration for the legacy mechanism:

~~~http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; report-uri /csp-reports
~~~

Browsers supporting <code>report-uri</code> may send a POST request with a Content-Type typically set to <code>application/csp-report</code>. The JSON body usually has a <code>csp-report</code> wrapper:

~~~json
{
  "csp-report": {
    "document-uri": "https://app.example.test/account",
    "referrer": "https://app.example.test/",
    "violated-directive": "script-src-elem",
    "effective-directive": "script-src-elem",
    "original-policy": "default-src 'self'; script-src 'self'; report-uri /csp-reports",
    "blocked-uri": "https://cdn.example.invalid/widget.js",
    "status-code": 200,
    "source-file": "https://app.example.test/account",
    "line-number": 42,
    "column-number": 3
  }
}
~~~

Field names in the legacy format typically use hyphens. Do not assume all fields are present; browsers may omit certain values or truncate URLs for privacy reasons.

### Configuring and inspecting headers

Use the Network panel in DevTools to confirm the actual response contains the expected headers. Check both main HTML pages and critical routes because CSP is often configured per route at the reverse proxy, CDN, or application server.

Common configuration mistakes:

- Missing <code>Reporting-Endpoints</code> header or endpoint name mismatch with <code>report-to</code>.
- Endpoint using HTTP when the environment requires HTTPS.
- Report-Only policy placed in a meta tag instead of an HTTP header.
- CSP headers unexpectedly overwritten or duplicated at a proxy/CDN.
- Endpoint returning redirects or 4xx/5xx errors.
- Configuring only one reporting mechanism when the product must support older browsers.
- Exposing sensitive data in the endpoint URL.

Do not remove an existing enforced policy solely to test a reporting endpoint. You can add a parallel Report-Only policy in a test environment to observe changes without weakening active protections.

## 4. Reading report structures

### Important fields

A CSP violation report can contain the following fields. Field names differ between the legacy format and the Reporting API:

| Meaning | Legacy report-uri | Reporting API |
|---|---|---|
| Document URL | <code>document-uri</code> | <code>body.documentURL</code> |
| Effective directive | <code>effective-directive</code> | <code>body.effectiveDirective</code> |
| Violated directive | <code>violated-directive</code> | Typically uses <code>body.effectiveDirective</code> |
| Original policy | <code>original-policy</code> | <code>body.originalPolicy</code> |
| Blocked resource | <code>blocked-uri</code> | <code>body.blockedURL</code> |
| Referrer | <code>referrer</code> | <code>body.referrer</code> |
| Source origin | <code>source-file</code> | <code>body.sourceFile</code> |
| Line and column | <code>line-number</code>, <code>column-number</code> | <code>body.lineNumber</code>, <code>body.columnNumber</code> |
| HTTP status | <code>status-code</code> | <code>body.statusCode</code> |
| Mode | Typically inferred from policy | <code>body.disposition</code> |
| Report type | No separate wrapper type | <code>type</code> on report item |

In the Reporting API, the payload is typically an array of reports. Each item may include <code>type</code>, <code>url</code>, <code>user_agent</code>, and a <code>body</code> object. For CSP, the type is usually <code>csp-violation</code>. A single request may contain multiple reports.

### effective-directive and violated-directive

<code>effective-directive</code> indicates the directive actually applied to evaluate the action. This is a critical field for analysis because CSP has fallback rules. For instance, if a policy does not declare <code>script-src-elem</code>, the browser may fall back to <code>script-src</code> or <code>default-src</code> for script elements. The report can reveal the effective directive rather than the directive the policy author assumed was applied.

Use the effective directive to group events, then cross-reference against the entire policy. Never infer the offending directive solely from the blocked resource's name.

### blocked-uri

<code>blocked-uri</code> or <code>blockedURL</code> describes the source rejected by the policy. Its value can be a full URL, an origin, a truncated path, or a label such as <code>inline</code>, <code>eval</code>, <code>data</code>, or <code>blob</code>.

Browsers may strip paths, queries, or fragments to limit data leakage. Therefore:

- Do not require this field to always be an absolute URL.
- Never use it as a URL for the server to automatically fetch or load resources.
- Do not treat every unfamiliar hostname as an attack; it may be a CDN, extension, or legitimate integration.
- Normalize and enforce length limits before storage.

### disposition

<code>disposition</code> typically distinguishes <code>enforce</code> from <code>report</code>. When disposition is <code>report</code>, the corresponding policy is in Report-Only mode. When it is <code>enforce</code>, the policy is applied to block violating actions.

If a legacy format lacks this field, correlate against the policy header deployed at the time of the event. Do not infer the mode merely from the fact that the endpoint received a report.

### source-file, line-number, and column-number

Location fields help pinpoint where an action originated, though they do not always point accurately to the original source file. Bundling, minification, inline scripts, source maps, and extensions can shift locations relative to the source code the team reads.

Use these fields as clues. Cross-reference with releases, internal source maps, and traces in development environments. Do not expose public source maps or logs containing internal paths just to make reports easier to read.

### original-policy and sample

<code>original-policy</code> helps identify which policy the browser evaluated. It is useful when multiple routes or rollout versions apply different policies. However, you do not need to store the full policy string repeatedly in every record if it can be mapped to a managed policy ID or hash.

Some policies may use the <code>report-sample</code> expression to instruct the browser to include a short snippet of the violating inline script or style in the report. Samples can contain sensitive data or user-controlled content. Enable it only when there is a clear investigative need, restrict access and retention, and avoid logging raw samples into general logs.

## 5. Collecting in-page events

Beyond a report endpoint, a page can listen for the <code>securitypolicyviolation</code> event. This is useful during development, testing, or displaying internal diagnostics. The event does not replace endpoint configuration because it only observes within the current document and can be lost when the page closes or navigates.

~~~js
document.addEventListener("securitypolicyviolation", (event) => {
  const detail = {
    effectiveDirective: event.effectiveDirective,
    violatedDirective: event.violatedDirective,
    disposition: event.disposition,
    blockedURI: event.blockedURI,
    sourceFile: event.sourceFile,
    lineNumber: event.lineNumber,
    columnNumber: event.columnNumber,
    statusCode: event.statusCode
  };

  console.info("CSP violation", detail);
});
~~~

Properties of <code>SecurityPolicyViolationEvent</code> may include:

- <code>documentURI</code>: URL of the document where the violation occurred.
- <code>blockedURI</code>: blocked source or truncated value.
- <code>effectiveDirective</code> and <code>violatedDirective</code>: relevant directives.
- <code>originalPolicy</code>: original policy.
- <code>disposition</code>: enforce or report.
- <code>sourceFile</code>, <code>lineNumber</code>, <code>columnNumber</code>: determinable location.
- <code>statusCode</code>: HTTP status of the document.
- <code>sample</code>: short snippet if provided by the browser and requested by the policy.

Do not send the entire event object to a public telemetry service. Select only needed fields, strip query/fragment from URLs, enforce length limits, and avoid collecting samples unless necessary. If an endpoint already receives browser reports, sending the same event from JavaScript can create duplicate records.

In-page events can also be useful to confirm a specific test case. In automated tests, register the listener before triggering the potentially violating action:

~~~js
const violationPromise = new Promise((resolve) => {
  document.addEventListener("securitypolicyviolation", resolve, {
    once: true
  });
});

const script = document.createElement("script");
script.textContent = "window.__cspTestMarker = true";
document.body.append(script);

const event = await violationPromise;
console.log(event.effectiveDirective, event.disposition);
~~~

The example above only illustrates observing an event in a fixture with an appropriate policy. When writing real tests, set a timeout on the promise, verify the marker remains unchanged in enforce mode, and run the corresponding case in Report-Only to confirm the script is still allowed to execute under that policy. Never use this inline script snippet on production pages.

## 6. Building a secure report-receiving endpoint

A CSP report endpoint is a public endpoint receiving browser-sent data. Report contents may reflect URLs, directives, source files, user agents, and certain page content details. This data must be treated as untrusted input.

A secure endpoint should:

- Accept only expected methods and Content-Types.
- Limit request size and per-field lengths.
- Support legacy and Reporting API payloads based on compatibility needs.
- Validate JSON structure before processing.
- Normalize field names, data types, and URLs.
- Never execute, render HTML, or automatically fetch URLs from reports.
- Never store cookies, tokens, sensitive queries, or raw samples unnecessarily.
- Apply rate limiting and offload storage processing to a queue under high traffic.
- Return a small response, without redirects or echoing the payload back to the client.

### Node.js Express endpoint example

The example below illustrates an endpoint accepting both legacy JSON and Reporting API report arrays. Adapt middleware, logger, and queuing to your actual application:

~~~js
import express from "express";

const app = express();

const acceptedTypes = [
  "application/csp-report",
  "application/reports+json",
  "application/json"
];

function readText(value, maxLength = 512) {
  if (typeof value !== "string") return undefined;
  return value.slice(0, maxLength);
}

function readNumber(value) {
  return Number.isInteger(value) && value >= 0 ? value : undefined;
}

function safeBlockedValue(value) {
  const text = readText(value, 1024);
  if (!text) return undefined;

  const specialValues = [
    "inline",
    "eval",
    "wasm-eval",
    "data",
    "blob",
    "self"
  ];

  if (specialValues.includes(text)) return text;

  try {
    const url = new URL(text);
    return (url.origin + url.pathname).slice(0, 1024);
  } catch {
    return text.slice(0, 128);
  }
}

function normalizeReport(item) {
  const body = item?.body ?? item?.["csp-report"] ?? item;

  if (!body || typeof body !== "object" || Array.isArray(body)) {
    return null;
  }

  return {
    type: readText(item?.type, 64) ?? "legacy-csp-report",
    disposition: readText(body.disposition, 32),
    effectiveDirective: readText(
      body.effectiveDirective ?? body["effective-directive"],
      128
    ),
    violatedDirective: readText(body["violated-directive"], 128),
    blockedURI: safeBlockedValue(
      body.blockedURL ?? body["blocked-uri"]
    ),
    documentURL: safeBlockedValue(
      body.documentURL ?? body["document-uri"]
    ),
    sourceFile: safeBlockedValue(
      body.sourceFile ?? body["source-file"]
    ),
    statusCode: readNumber(
      body.statusCode ?? body["status-code"]
    ),
    lineNumber: readNumber(
      body.lineNumber ?? body["line-number"]
    ),
    columnNumber: readNumber(
      body.columnNumber ?? body["column-number"]
    )
  };
}

app.post(
  "/csp-reports",
  express.raw({ type: acceptedTypes, limit: "32kb" }),
  (req, res) => {
    if (!Buffer.isBuffer(req.body)) {
      return res.sendStatus(415);
    }

    let payload;

    try {
      payload = JSON.parse(req.body.toString("utf8"));
    } catch {
      return res.sendStatus(400);
    }

    const items = Array.isArray(payload) ? payload : [payload];

    if (items.length > 50) {
      return res.sendStatus(413);
    }

    for (const item of items) {
      const normalized = normalizeReport(item);
      if (!normalized) continue;

      // Push the normalized record to a queue or structured logger.
      logger.info({
        event: "csp_violation",
        ...normalized
      });
    }

    return res.status(204).end();
  }
);
~~~

The example focuses on ingestion and normalization. In production systems, initialize the logger and queue before use; add rate limiting at the reverse proxy or middleware; and track parse errors and dropped requests using aggregate metrics. Never log the raw request body.

The normalization function in the example truncates string fields and strips URL queries and fragments. Re-check organizational retention requirements before keeping any URLs, source files, or user agents. Full URLs can be replaced with normalized origins and routes if granular details are unnecessary for investigation.

### Handling invalid payloads

The endpoint must handle the following scenarios in a controlled manner:

| Input | Recommended handling |
|---|---|
| Unsupported Content-Type | Return 415 |
| Malformed JSON | Return 400, increment aggregate metric |
| Oversized body | Reject with 413 |
| Oversized report array | Reject or truncate to defined limit |
| Invalid field type | Drop that field or drop the report |
| Excessively long string | Truncate before storage |
| Report missing directive | Record as missing data or reject per schema |
| Unparseable URL | Store safe truncated label or drop field |
| Temporary storage failure | Record metric and handle via queue/fallback |

Do not let a malformed report crash the endpoint. Never respond with HTML containing submitted data. Never use the contents of <code>blocked-uri</code> to trigger server-side requests; doing so can turn the endpoint into an SSRF vector.

### Rate limiting and abuse prevention

A public page can generate high report volume due to misconfigurations or exploited content. Attackers may also intentionally flood the endpoint. You should:

- Limit body size, report count per request, and request rate.
- Set short timeouts for request ingestion.
- Process logging and analysis via an asynchronous queue.
- Define alert thresholds for sudden traffic spikes.
- Group repeated reports to reduce costs.
- Keep the endpoint decoupled from page-serving paths; endpoint failures must not take down the main application.
- Track valid report rates, dropped reports, and storage errors.

Do not require users to be logged in for browsers to send reports. Do not rely on Origin, Referer, or User-Agent headers as proof of authenticity because they may be missing, truncated, or untrusted. Design the endpoint as a public data ingestion gateway.

## 7. Protecting report privacy

CSP reports can reveal more than standard metrics. For instance, a document URL may contain order IDs, emails, or tokens if the application uses unsafe URL designs. Source files and samples can also expose internal structure.

Apply data minimization principles:

- Strip query strings and fragments from URLs before storage.
- Keep paths only when investigating specific routes; consider replacing dynamic IDs with route patterns.
- Never store cookies, Authorization headers, or request bodies.
- Restrict read access to reports and audit data access.
- Set retention periods for detailed reports and aggregate metrics.
- Mask or strip samples; enable <code>report-sample</code> only within necessary scopes.
- Avoid forwarding reports to third-party analytics systems without assessing potential data exposure.
- Never render raw reports into HTML dashboards without output encoding.

Do not assume browsers always strip sensitive data. Inspect application-generated URLs and content to ensure secrets are not placed where reports might capture them.

If user-level analysis is needed, prefer short-lived random correlation IDs containing no identifying information. Usually, analyzing by route, release, browser, and directive is sufficient to identify root causes without tying reports to specific accounts.

## 8. Triaging and investigating CSP violations

Do not treat every report as an incident. First, identify the policy, mode, directive, and affected action.

### Common root cause categories

| Category | Indicators | How to verify |
|---|---|---|
| Application configuration | Legitimate resources blocked after release | Compare policies, routes, and pre/post-release state |
| Third-party integration | New analytics, payment, or CDN host | Verify vendor and approved source list |
| Inline script/style | <code>blocked-uri</code> is <code>inline</code> | Check templates, framework, nonces/hashes |
| Eval or dynamic code | Directive involves <code>script-src</code>, value <code>eval</code> | Locate APIs or libraries generating dynamic code |
| Extension | URL has extension scheme or source outside the app | Reproduce on a clean profile |
| XSS or injection | Unfamiliar source, sensitive route, unexplained behavior | Reproduce safely, check inputs/outputs and related logs |
| Inconsistent policy | Same route receives multiple original policies | Check CDN, proxy, and multiple response headers |
| Browser or tooling | Appears only in one browser/profile | Check version, extensions, WebView, and fixtures |

### Investigation workflow

1. Determine whether the report came from an enforce or Report-Only policy.
2. Retrieve <code>effective-directive</code> and <code>original-policy</code> to understand the applied rule.
3. Normalize the document URL, source URL, and release to identify affected routes.
4. Check if the resource is a legitimate, approved integration.
5. Reproduce on a clean profile and the reported browser/version.
6. Inspect Network, Console, internal source maps, and relevant server logs.
7. Determine impact: content blocked, feature broken, or unwanted behavior prevented.
8. Document findings, required changes, and post-fix verification steps.

If a report shows <code>blocked-uri</code> as <code>inline</code>, do not automatically add <code>'unsafe-inline'</code>. Determine if that inline script/style is necessary; prefer nonces or hashes per CSP design. If a new CDN domain appears, verify its ownership and required resource scope before adding the source to the allowlist.

### Distinguishing extensions from application behavior

Extensions can inject scripts or styles into pages and trigger CSP violations. Some reports may reference extension schemes or non-application sources. To verify:

- Open a clean profile with no extensions installed.
- Disable extensions in a controlled test environment.
- Compare browser, route, and timestamp of occurrence.
- Inspect the request initiator and source file in DevTools.
- Never add extension origins to the CSP allowlist simply to silence reports.

If violations appear only when specific extensions are present, record this as an environmental condition. If reproducible on a clean profile, continue investigating the application or third-party content.

## 9. Noise reduction and report grouping

A single release can generate thousands of identical reports. Dashboards should group by sufficiently stable fields:

- Policy ID or policy hash.
- Effective directive.
- Disposition.
- Normalized document origin and route.
- Truncated blocked URI value.
- Browser family/version if data is reliable enough.
- Release or build.
- Time window.

Do not use full URLs with query strings as grouping keys because they create very high cardinality and store sensitive data. Never use samples or raw reports as metric labels.

You can calculate report counts, affected route counts, distinct browser counts, and first/last seen timestamps. Separate aggregate metrics from detailed report stores so dashboards do not require raw data access.

### Deduplication and classification

A deduplication key can be based on policy ID, disposition, effective directive, normalized route, and truncated blocked URI within a time window. Do not merge enforce and report-only reports into one group because their impact differs.

Identical reports within a short window can be collapsed into one group with a counter. However, retain a minimized representative sample for investigation and to track changes across releases.

### Priority levels

| Priority | Example | Action |
|---|---|---|
| Urgent | Indicators of unexpected script on sensitive routes, potentially executing or accessing data | Investigate immediately, coordinate app and security teams |
| High | Enforce policy blocking authentication, payment, or critical workflows | Determine user scope and restore functionality safely |
| Medium | Legitimate integration blocked post-release or Report-Only policy detects unapproved source | Verify owner, update configuration under control |
| Low | Repeated reports from known extensions or test environments | Log, filter per rules, and continue monitoring |

Do not use raw report count alone to determine severity. One report could reflect a critical blocked action; thousands of reports might just be an extension or a repeated misconfiguration.

## 10. Using Report-Only to deploy CSP

Report-Only helps evaluate policies before enforcement. A safe rollout process may include:

1. Define the threat model and the resource types the application actually needs.
2. Draft an initial policy based on legitimate sources, preferring nonces/hashes for scripts.
3. Send the policy via the Report-Only header in staging or a suitable deployment cohort.
4. Collect reports across multiple user flows, browsers, and routes.
5. Triage each violation group, verifying sources and business needs.
6. Fix the application or integrations to eliminate unnecessary sources.
7. Add only verified sources to the policy.
8. Enforce the policy within the appropriate scope and monitor post-deployment reports.

Do not transfer all hosts appearing in reports into the allowlist. Reports may stem from extensions, malicious input, blocked scripts, or unverified sources. Every source requires an owner, a business justification, and a clear directive scope.

### Do not turn reports into an automatic allowlist

A system that automatically adds <code>blocked-uri</code> to <code>script-src</code> turns untrusted input into execution privileges. Attackers could deliberately generate reports to inject their domains into the policy. Policy updates must undergo review, domain ownership verification, content inspection, and validation of actual necessity.

### Gradual transition to enforce

Rollouts can proceed by route or user cohort to reduce risk. Before each step:

- Confirm the policy version and reporting endpoint are working.
- Run smoke tests on login, payment, upload, download, and embedded content flows.
- Verify target browsers.
- Prepare a policy rollback mechanism if critical features are blocked.
- Monitor application errors and enforce reports after rollout.

Rollback should restore a previously vetted policy. Never delete CSP completely when a single directive breaks; adjust the necessary scope while maintaining remaining protections.

## 11. Testing endpoints and browser behavior

A CSP monitoring test suite should verify the policy, browser, and endpoint:

| ID | Scenario | Expected outcome |
|---|---|---|
| CSPV-01 | Report-Only blocks per simulated policy | Report is generated; action remains permitted under that policy |
| CSPV-02 | Enforce blocks disallowed inline script | Script does not execute and violation occurs |
| CSPV-03 | Script from non-allowlisted host | Request/execution blocked per directive |
| CSPV-04 | Reporting-Endpoints and report-to group name match | Supporting browser sends report to endpoint |
| CSPV-05 | report-uri fallback | Browser supporting legacy mechanism sends legacy report |
| CSPV-06 | Endpoint receives legacy JSON | Parses and normalizes successfully |
| CSPV-07 | Endpoint receives Reporting API array | Parses each valid item |
| CSPV-08 | Malformed JSON | Endpoint returns 400, does not log raw body |
| CSPV-09 | Oversized body | Endpoint rejects with 413 |
| CSPV-10 | Unsupported Content-Type | Endpoint returns 415 |
| CSPV-11 | Wrong field type or excessive length | Data dropped or safely truncated |
| CSPV-12 | URL with sensitive query/fragment | Stored record has sensitive parts stripped |
| CSPV-13 | Endpoint temporarily unavailable | Browser still enforces CSP |
| CSPV-14 | Extension generates violation | Can be classified via clean profile and source origin |
| CSPV-15 | Multiple duplicate reports | Dashboard groups without losing counts |
| CSPV-16 | Multiple policies applied simultaneously | Reports correlate to exact policy and disposition |

### Checking in DevTools

In a test environment:

1. Open Network and enable Preserve log if needed.
2. Load a page with CSP headers.
3. Perform an intentional violating action.
4. Inspect Console to identify the affected directive and resource.
5. Check the POST request to the endpoint if the browser supports that reporting mechanism.
6. Inspect the payload and identify whether it is legacy or Reporting API format.
7. Compare against the in-page <code>securitypolicyviolation</code> event.
8. Verify actual behavior: whether the resource was blocked or merely reported.

A Console message does not guarantee a POST report was sent. Conversely, reports may be delayed or batched. Verify the endpoint and browser behavior independently.

### Checking in-page events

Register the listener before triggering the violating content. Record <code>effectiveDirective</code>, <code>disposition</code>, and <code>blockedURI</code>. In enforce mode, confirm the marker does not change; in Report-Only, confirm the marker changes unless blocked by another enforced policy.

### Independent endpoint testing

You can send sample payloads via HTTP tools to verify the parser and data limits:

~~~bash
curl -i https://app.example.test/csp-reports \
  -H "Content-Type: application/csp-report" \
  --data '{"csp-report":{"effective-directive":"script-src","blocked-uri":"inline","document-uri":"https://app.example.test/lab"}}'
~~~

This is an endpoint test with mock data; it does not prove browsers send reports. Run a separate browser test to verify headers, CSP behavior, and report delivery.

## 12. Operational observability and alerting

A useful dashboard should display:

- Report volume over time and by disposition.
- Top effective directives and normalized blocked URIs.
- Affected routes and releases.
- Browser family/version if appropriate data is available.
- Rates of parsed, dropped, rate-limited, and storage-failed reports.
- New report groups appearing post-release.
- Differences between report-only and enforce.

Alerts should be based on meaningful changes: a new violation group on a sensitive route, a sharp spike in enforce rates, an unapproved script source, or prolonged report-endpoint failures. Use baselines by release and operating hours to reduce noisy alerts.

Monitor pipeline health independently from CSP:

- Incoming requests and response statuses.
- Parse success rate.
- Payload size and report count per request.
- Queue latency and storage errors.
- Rate limits, rejected requests, and anomalous traffic sources.
- Latency from report receipt to dashboard visibility.

Never alert solely because there are zero reports. An application with no violations, browsers not sending reports, or a broken endpoint can all produce zero counts. Maintain a dedicated health check for the endpoint and synthetic tests in a controlled environment.

## 13. Common implementation mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Checking Console only | No centralized data or history | Configure endpoints, metrics, and dashboards |
| Using report-uri only | Newer browsers may use other mechanisms | Combine appropriate mechanisms and test compatibility |
| Using report-only and assuming it blocks | Content can still execute | Distinguish disposition and enforce policies |
| Auto-adding blocked-uri to allowlist | Attackers can expand permissions | Manually review sources and business needs |
| Storing raw reports indefinitely | Increases risk of URL and sample leaks | Normalize, minimize, and set retention |
| Endpoint parses JSON without limits | Vulnerable to huge payloads or overload | Limit body size, item count, and rate |
| Rendering reports as HTML | Can introduce XSS in dashboards | Encode output and use text nodes |
| Fetching blocked-uri from server | Can cause SSRF | Never access URLs inside reports |
| Treating every report as an attack | Generates excessive false positives | Classify by policy, profile, release, and behavior |
| Endpoint errors disrupt the app | Monitoring impacts availability | Decouple reporting pipeline from page-serving paths |

## 14. Practice

Create a lab page you control at <code>https://app.example.test/csp-lab</code> and an endpoint at <code>/csp-reports</code>. Use mock data; do not use production pages or real user data.

### Part A: Report-Only

Return the following headers for the lab page:

~~~http
Reporting-Endpoints: csp-endpoint="https://app.example.test/csp-reports"
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; report-to csp-endpoint; report-uri /csp-reports
~~~

Create an inline script that modifies a marker on the page. Observe Console, the <code>securitypolicyviolation</code> event, and the report request if supported by the browser. Confirm the script still runs under the Report-Only policy.

### Part B: Enforce

Switch the lab policy to the <code>Content-Security-Policy</code> header. Reload the page and trigger the same action. Confirm the script does not execute, the browser generates a violation, and the endpoint receives the report if the mechanism is supported.

Compare <code>disposition</code> and behavior between the two modes. Do not compare Console wording alone.

### Part C: Normalizing and hardening the endpoint

Send legacy payloads and Reporting API array payloads to the endpoint. Verify the parser handles wrappers and camelCase/hyphenated fields properly. Test malformed JSON, oversized bodies, wrong field types, and URLs with mock queries containing sensitive data.

Verify the endpoint enforces data limits, strips queries/fragments per policy, does not log raw bodies, and returns appropriate status codes. Check that dashboards display only encoded data.

### Part D: Noise analysis

Generate a report from an invalid script source in the lab. Then rerun using a profile with a test extension and a clean profile. Compare source origins, directives, URLs, and releases. Record findings in a table:

| Field | Value |
|---|---|
| Browser/engine/version | |
| Policy ID and disposition | |
| Effective directive | |
| Normalized document route | |
| Truncated blocked URI | |
| Profile and extensions | |
| Actual behavior | |
| Expected root cause | |
| Evidence | |
| Next action | |

Finally, clean up lab data and confirm the endpoint does not retain raw reports beyond the test retention window.

## 15. Takeaways

- A CSP violation is a signal that an action failed to satisfy a policy; it does not automatically prove an attack.
- Enforce blocks violating actions; Report-Only only observes under that policy.
- <code>report-uri</code> is a legacy mechanism; <code>Reporting-Endpoints</code> combined with <code>report-to</code> supports the Reporting API on supporting browsers.
- Legacy and Reporting API payloads differ in structure; endpoints must normalize the formats supported by the product.
- <code>effective-directive</code>, <code>disposition</code>, <code>blocked-uri</code>, and <code>original-policy</code> are critical fields during investigation.
- Browsers may truncate URLs, delay, batch, or drop reports; do not treat report counts as a complete measurement.
- Endpoints must enforce size limits, validate structure, minimize data, rate limit, and never fetch URLs provided in reports.
- Do not automatically add violating sources to allowlists; every source must be verified and reviewed.
- Dashboards must encode output and separate aggregate metrics from detailed reports.
- Monitor endpoint health independently from CSP enforcement state in the browser.
