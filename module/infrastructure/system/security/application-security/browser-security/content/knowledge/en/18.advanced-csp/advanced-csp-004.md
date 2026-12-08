# Report-only mode: testing CSP before applying enforcement

**Chapter:** Advanced CSP  
**Module:** `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` — analyzing security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy (SOP), CORS, and isolation mechanisms; practicing XSS, CSRF, and clickjacking defenses with CSP, Trusted Types, security headers, and verifying actual behavior.

**Content-Security-Policy-Report-Only** is a CSP deployment mode instructing the browser to evaluate a policy and send reports when a page violates that policy, **without blocking the violating resource or behavior**. This is a useful testing step before promoting a policy to `Content-Security-Policy` for enforcement, especially for large applications with many routes, third-party scripts, inline code, iframes, and hard-to-inventory dependencies.

Report-only gives development teams visibility into what the planned policy would block in a real user environment. However, reports are only signals to investigate: a violation may be a legitimate feature not yet added to the allowlist, a legacy dependency, a misconfiguration, or an attack attempt. Conversely, having zero reports does not prove the application has no XSS or that the policy has complete coverage.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain the difference between CSP enforcement and Report-only mode.
2. Properly configure the `Content-Security-Policy-Report-Only` header on HTTP responses.
3. Set up report-receiving endpoints using `report-uri` and `report-to`/`Reporting-Endpoints`.
4. Read key fields in violation reports and classify false positives, missing configurations, or suspicious activity.
5. Roll out policies in stages, from observation to enforcement.
6. Protect reporting endpoints against spam, sensitive data exposure, and unnecessary storage costs.
7. Write tests proving Report-only does not break functionality and that the proposed policy detects unintended behavior.

## 2. How do CSP enforcement and Report-only differ?

CSP has two main headers:

| Header | Browser behavior | Purpose |
| --- | --- | --- |
| `Content-Security-Policy` | Applies policy and blocks violating behavior per directive | Protect users via enforcement |
| `Content-Security-Policy-Report-Only` | Evaluates policy and sends reports, while allowing violating behavior to continue | Observe impact before enforcing |

Response example:

```http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; report-uri /csp-report
```

If the page contains an inline script, the policy above can generate a violation report because `script-src 'self'` does not allow inline scripts. Yet in Report-only mode, that script **still runs**. When the same policy is sent via the `Content-Security-Policy` header, the browser will block disallowed inline scripts.

Do not confuse Report-only with a "soft-enforcing" policy. It does not block a subset of directives and does not make requests safer. It only provides observability data on what would happen if the policy were enforced.

### 2.1. Limitations to keep in mind

- Report-only must be sent via an **HTTP response header**. This mode cannot be enabled using a `<meta http-equiv>` tag.
- Report-only does not replace an existing enforcing CSP header. If a response has both headers, the existing enforcing policy continues blocking according to its rules; the Report-only policy is evaluated independently and generates separate reports.
- If multiple CSP policies exist, the browser applies each policy; all concurrently enforced policies must be satisfied. An additional Report-only policy never relaxes an enforced policy.
- Report-only is not a complete automated testing mechanism: some behaviors only appear on specific routes, browsers, authenticated states, or devices.
- Receiving no reports can be caused by a browser not supporting reporting, a broken endpoint, network blocking of reports, report batching, or the policy not yet triggering violations.

### 2.2. Why not turn on enforcement immediately?

An overly strict policy can block:

- inline scripts rendered by frameworks or servers;
- script bundles from CDNs;
- inline styles or style attributes;
- fonts, images, or media from uninventoried hosts;
- legitimate APIs, WebSockets, workers, or iframes;
- payment flows, federated logins, or third-party widgets.

If enforced before dependencies are understood, the application may break on certain routes or only fail for a subset of users. Report-only allows collecting real-world data, identifying legitimate sources, removing redundant dependencies, and preparing nonces/hashes/allowlists before switching modes.

## 3. Setting Report-only on response headers

Initial policy example:

```http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; report-uri /csp-report
```

This policy is an example for observation, not a policy suitable for every application. If the page uses inline scripts, inline styles, or external resources, the browser will report the corresponding violations. In Report-only, those resources still load and code still runs.

### 3.1. Using an enforced policy and report-only simultaneously

You can keep a currently enforced CSP while sending a new policy in Report-only mode:

```http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self' 'nonce-{RANDOM_NONCE}'; style-src 'self'; object-src 'none'; base-uri 'self'; report-uri /csp-report
```

In this example:

- The first policy continues protecting under the currently enforced directives.
- The second policy only reports what would violate the new policy.
- Violations from the enforced policy and violations from report-only can produce separate reports; inspect the `disposition` field to distinguish them.

Do not add a weaker CSP header intending to relax an existing policy. Multiple policies combine restrictively; a new policy does not overwrite an older one.

### 3.2. Nonces and hashes during the testing phase

For legitimate inline scripts, modern policies typically use a per-response random nonce or a hash of stable script content:

```http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self' 'nonce-{RANDOM_NONCE_PER_RESPONSE}' 'sha256-{BASE64_HASH}'; object-src 'none'; base-uri 'self'; report-uri /csp-report
```

`{RANDOM_NONCE_PER_RESPONSE}` and `{BASE64_HASH}` are placeholders only. Nonces must be unpredictable, generated by a cryptographically secure random generator, and never reused across responses. The same nonce must be attached to the exact script tags authorized by the server.

Hashes must be computed from exact script content per the CSP algorithm; changing whitespace or script content causes a hash mismatch. For inline event handlers, a better approach is usually removing the handler and using `addEventListener` instead of trying to allowlist all handlers.

## 4. Where are violation reports sent?

A Report-only policy needs an endpoint to receive reports if you want to aggregate browser data. There are two mechanisms to know:

- `report-uri` is the legacy CSP directive, still supported by many browsers but marked deprecated in the specification.
- `report-to` points to a reporting endpoint group declared by the `Reporting-Endpoints` header under the modern Reporting API.

During transition periods, many systems configure both for better compatibility. Browsers supporting the new mechanism can use `report-to`; browsers supporting only `report-uri` can use the legacy endpoint.

### 4.1. Configuring modern endpoints and fallback

Response example:

```http
Reporting-Endpoints: csp-endpoint="https://reports.example.test/csp"
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; report-to csp-endpoint; report-uri https://reports.example.test/csp
```

Explanation:

- `Reporting-Endpoints` declares the group name `csp-endpoint` and the URL receiving reports.
- The `report-to csp-endpoint` directive binds the CSP policy to the declared group.
- `report-uri` acts as a fallback for browsers that do not yet support the newer Reporting API mechanism.
- The endpoint should use HTTPS, enforce a request body limit, and only accept report data matching the expected schema.

Do not confuse `Reporting-Endpoints` with the older `Report-To` header. For new deployments, prefer the `Reporting-Endpoints` header; keep older configurations only when compatibility with specific browsers/versions is needed.

### 4.2. Configuring on a Node.js server

Conceptual handler example:

```javascript
import { createServer } from "node:http";

const app = createServer((req, res) => {
  if (req.method === "POST" && req.url === "/csp") {
    const chunks = [];
    let size = 0;
    let tooLarge = false;
    req.on("data", chunk => {
      size += chunk.length;
      if (size > 64 * 1024) {
        tooLarge = true;
        return;
      }
      if (!tooLarge) chunks.push(chunk);
    });

    req.on("end", () => {
      if (tooLarge) {
        res.writeHead(413);
        res.end();
        return;
      }
      const body = Buffer.concat(chunks).toString("utf8");
      // Parse JSON as untrusted data.
      try {
        const report = JSON.parse(body);
        storeCspReport(report);
      } catch {
        // Do not reflect invalid payloads back in the response.
      }

      res.writeHead(204, { "Cache-Control": "no-store" });
      res.end();
    });
    return;
  }

  res.writeHead(200, {
    "Content-Type": "text/html; charset=utf-8",
    "Reporting-Endpoints": 'csp-endpoint="http://localhost:3000/csp"',
    "Content-Security-Policy-Report-Only":
      "default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; report-to csp-endpoint; report-uri http://localhost:3000/csp"
  });
  res.end("<!doctype html><title>Report-only</title><h1>Policy preview</h1>");
});

app.listen(3000);
```

This is an illustrative skeleton, not a complete production collector. In a real server, you must safely handle size-limited streams, timeouts, content types, rate limits, log injection defenses, TTL-bounded storage, and error monitoring. Never let an oversized request body grow memory unbounded.

### 4.3. Do not assume each violation sends exactly one request

The Reporting API can batch reports and send them asynchronously. Browsers may delay, rate-limit, drop, or retry reports per internal policies. Therefore:

- Do not use report counts as exact attack counts.
- Do not assume reports arrive immediately after page render.
- Do not use a report collector as a transaction metering system or audit log.
- Build pipelines capable of handling duplicate, missing, or delayed reports.

## 5. Reading the structure of a CSP violation report

The two reporting mechanisms have different formats. Legacy `report-uri` typically sends JSON with a `csp-report` object; Reporting API typically sends an array of reports with a `type` such as `csp-violation` and a `body` object.

### 5.1. Legacy report example

```json
{
  "csp-report": {
    "document-uri": "https://app.example.test/profile",
    "referrer": "https://app.example.test/",
    "blocked-uri": "inline",
    "violated-directive": "script-src-elem",
    "effective-directive": "script-src-elem",
    "original-policy": "default-src 'self'; script-src 'self'; report-uri /csp",
    "disposition": "report",
    "status-code": 200,
    "script-sample": ""
  }
}
```

### 5.2. Reporting API report example

```json
[
  {
    "type": "csp-violation",
    "url": "https://app.example.test/profile",
    "body": {
      "documentURL": "https://app.example.test/profile",
      "blockedURL": "inline",
      "effectiveDirective": "script-src-elem",
      "disposition": "report",
      "originalPolicy": "default-src 'self'; script-src 'self'",
      "statusCode": 200
    }
  }
]
```

Field names and detail levels may differ across formats/browsers. Collectors should store size-limited raw reports alongside normalized fields while keeping format/version metadata for later analysis.

For legacy reports, browsers typically send media type `application/csp-report`; Reporting API uses `application/reports+json`. Do not assume every browser sends the exact same content type or JSON structure. Validate media types, limit bodies, parse against the appropriate schema, and safely reject malformed data.

### 5.3. Useful fields

| Field | Meaning during analysis |
| --- | --- |
| `document-uri` / `documentURL` | Page where the violation occurred |
| `blocked-uri` / `blockedURL` | Source or content flagged by the policy |
| `effective-directive` / `effectiveDirective` | Directive that actually triggered the violation |
| `violated-directive` | Violated directive in legacy reports |
| `original-policy` / `originalPolicy` | Policy being evaluated by the browser |
| `disposition` | `report` or `enforce` depending on report type |
| `source-file` / `sourceFile` | Related source file, if provided by the browser |
| `line-number` / `lineNumber` | Related source line, if available |
| `script-sample` / `sample` | Code snippet if the policy requested report samples and the browser supports it |

`disposition` is especially important when a response has both an enforced policy and a Report-only policy. A report with disposition `report` indicates a violation reported without being blocked by that policy; `enforce` indicates a violation belonging to an enforcing policy.

### 5.4. `securitypolicyviolation` event in the page

Besides sending reports to an endpoint, the browser can fire a `securitypolicyviolation` event in the document:

```javascript
document.addEventListener("securitypolicyviolation", event => {
  console.log({
    directive: event.effectiveDirective,
    blockedURI: event.blockedURI,
    disposition: event.disposition,
    sourceFile: event.sourceFile,
    lineNumber: event.lineNumber
  });
});
```

This event is helpful for debugging in development. Do not rely on JavaScript event listeners as a replacement for a server collector: scripts might not run, the page may close, and clients can be tampered with. Do not display raw report content to users.

## 6. Classifying reports and handling false positives

A violation report is an investigative lead, not a verdict that an attack occurred. Classify each report by route, directive, browser, release, dependency owner, and reproducibility.

| Category | Indicator | Action |
| --- | --- | --- |
| Undeclared legitimate feature | Script/style/image from a CDN or service used by the product | Verify owner, necessity, and integrity; update policy minimally |
| Remaining inline code | Violation in `script-src-elem`, `script-src-attr`, or `style-src-attr` | Move to external files, nonces/hashes, or appropriate DOM APIs |
| Third-party dependency | New source appearing after upgrading an SDK/widget | Check version, documentation, loading chain, and supply chain risk |
| Deployment misconfiguration | Policy differs across routes, CDN, staging, and production | Standardize headers at ingress/app; inspect actual responses |
| Suspicious activity | Unfamiliar sources, unusual schemes, inline code not in the release | Investigate by request ID, route, timestamp, and related telemetry |
| Browser extension or user environment | Violation does not reproduce on a clean profile | Record browser/context; do not automatically allowlist unknown sources |

### 6.1. Do not blindly allowlist per report

A report from an unfamiliar host is not a reason to add that host to `script-src`. Before changing a policy, verify:

1. Does the resource belong to an approved feature?
2. Is the host controlled by the organization or a trusted vendor?
3. Can the dependency be self-hosted or removed?
4. Can a nonce/hash be used instead of allowing inline or an entire host?
5. Could the host serve user-controlled content or redirect to other sources?
6. Would adding the source make the policy broader than necessary?

Allowing a CDN host can allow any script served by that host, depending on the directive and loading method. Prefer nonces/hashes for controlled inline scripts and narrow script sources. Avoid wildcards, `https:`, or `'unsafe-inline'` just to make reports disappear.

### 6.2. Report-only does not prove full policy coverage

The browser only reports behaviors it observes when users visit. Infrequently used routes, error states, checkout flows, users with extensions, mobile devices, or feature flags may not have been exercised yet. Combine real-world reports with test automation, manual testing of critical flows, and a dependency inventory.

## 7. Privacy and security of the report collector

Violation reports can contain page URLs, blocked resource URLs, referrers, source files, code lines, or policy details. These values sometimes expose account IDs, identifiers, query strings, or internal structure.

Handling principles:

- Collect only fields needed for CSP investigation.
- Strip or redact sensitive query parameters before storing and displaying.
- Do not enable `report-sample` unless genuinely needed; samples may contain code snippets or sensitive data.
- Set short retention periods, enforce access controls, and audit report access.
- Do not write cookies, Authorization headers, CSRF tokens, or user request bodies into report logs.
- Escape data when displaying in dashboards to prevent log/report injection.
- Limit body size, report count, request rate, and storage volume.
- Tolerate duplicate and malformed reports; the collector must not disrupt the main application.
- Monitor report rates by release, route, directive, and browser; do not treat a single spike as proof of an attack.

Report endpoints are usually called automatically by browsers and should not depend on a user's logged-in session. Treat requests and JSON reports as untrusted input; do not allow report endpoints to perform business actions or reflect report contents into pages.
## 8. Rollout process from Report-only to enforcement

Do not promote a policy to enforcement solely because report volume drops low. Define the observation scope, triage reports by owner, and verify critical flows.

### 8.1. Phase 1 — inventory and initial policy creation

1. List scripts, styles, images, fonts, media, APIs, workers, and frames that the application actually uses.
2. Identify first-party, third-party, inline code, and user-controlled resources.
3. Create a deployable minimal policy, starting from meaningful directives like `default-src`, `script-src`, `object-src`, and `base-uri`.
4. Deploy the policy to staging and send the Report-only header.
5. Confirm actual responses carry the right header across all routes, redirects, error pages, and CDN-cached HTML responses.

### 8.2. Phase 2 — collection and classification

1. Collect reports from target browsers over a period covering representative usage cycles.
2. Group by `effective-directive`, route, blocked URI, browser/version, and release.
3. Assign owners to each legitimate resource source.
4. Reproduce reports in a clean environment to distinguish real dependencies from extensions or local environments.
5. Do not add new sources to the allowlist without verifying the owner and necessity.

### 8.3. Phase 3 — fixing the application and policy

- Move inline scripts to external files, or use nonces/hashes for inline blocks truly needed.
- Replace inline event handlers with `addEventListener`.
- Replace unsafe DOM sinks with appropriate text/DOM APIs.
- Remove unused dependencies; self-host assets where feasible.
- Narrow sources to specific hosts; do not use wildcards for quick fixes.
- Add specialized directives like `connect-src`, `img-src`, `font-src`, `frame-src`, and `worker-src` per the inventory.
- Add Trusted Types if supported by the architecture and after addressing necessary sinks.

### 8.4. Phase 4 — pre-enforcement verification

Re-run unit, integration, and browser tests on key flows:

- login, logout, password reset, and MFA;
- checkout, uploads, downloads, and data-mutating actions;
- dashboards, editors, rich text, and user-generated content;
- analytics, chat, video, widgets, and third-party SDKs;
- error routes, direct page loads, redirects, and server-rendered pages.

If remaining reports are only well-understood violations, document the acceptance reason and owner. If reports are unexplained, keep investigating. Do not aim for "zero reports" by loosening the policy for every source.

### 8.5. Phase 5 — controlled enforcement

1. Promote the approved policy to `Content-Security-Policy`.
2. Optionally keep a stricter policy in Report-only to evaluate the next hardening step.
3. Monitor CSP violations, frontend errors, business flow completion rates, and support tickets.
4. Prepare a controlled rollback if critical functionality is found blocked.
5. Post-rollout, continue triaging reports from the enforced policy and the Report-only policy separately.

Report-only can be kept long-term for a stricter target policy. It does not have to be used only once before enabling CSP.

## 9. Test matrix for Report-only mode

| ID | Test | Expected result |
| --- | --- | --- |
| RO-01 | Response has valid Report-only header | DevTools shows the policy and browser evaluates it |
| RO-02 | Inline script violates `script-src 'self'` | Report generated; script still runs |
| RO-03 | Inline style violates `style-src 'self'` | Report generated; style is still applied |
| RO-04 | External script outside allowlist | Report generated; script still loads under Report-only |
| RO-05 | Same policy switched to enforced header | Violating behavior is blocked per directive |
| RO-06 | Old enforced CSP header and new Report-only coexist | Old enforced policy keeps working; new policy only reports |
| RO-07 | Using `<meta http-equiv>` for Report-only | Does not enable Report-only mode |
| RO-08 | Endpoint receives legacy report | Collector parses the `csp-report` object |
| RO-09 | Endpoint receives Reporting API report | Collector parses the report array and `body` field |
| RO-10 | Report has `disposition: report` | Dashboard classifies it as Report-only |
| RO-11 | Browser does not support report-to | Fallback `report-uri` is used if browser supports that directive |
| RO-12 | Endpoint returns error or network offline | Main application still works; reports may be lost |
| RO-13 | Duplicate or delayed reports | Collector handles idempotently and does not skew statistics |
| RO-14 | Query string contains sensitive data | Collector redacts before storing/displaying per privacy policy |
| RO-15 | CSP policy changes across releases | Dashboard retains policy/release context for comparison |

### 9.1. Verifying functionality is not blocked

In Report-only, violating behavior must still proceed. This test verifies the mode's semantics:

- inline script test markers still execute;
- inline styles are still applied;
- violating resources are still fetched by the browser unless blocked by another enforced policy;
- reports still appear if supported by the browser and endpoint.

If a resource is blocked during this phase, check whether the response has another enforced CSP, an extension, mixed-content policy, CORS, network error, or another browser mechanism taking effect.

## 10. Lab: observing Report-only with Node.js

The lab creates a local HTTP server with two pages:

- `/` has an inline script and inline style violating the test policy.
- `/clean` has no inline code, serving as a positive control for a page not triggering violations from those two directives.

The server sends `Content-Security-Policy-Report-Only`, receives reports at `/csp-report`, and prints them to the terminal. Because it is in Report-only, the inline script and style on `/` continue to work.

### 10.1. Create the server

Create `csp-report-only-lab.mjs`:

```javascript
import { createServer } from "node:http";

const reportPath = "/csp-report";
const reportLimit = 64 * 1024;

const noisyPage = [
  "<!doctype html>",
  '<html lang="en">',
  "<meta charset=\"utf-8\">",
  "<title>CSP Report-only lab</title>",
  "<style>body { color: teal; }</style>",
  '<h1 id="status">Loading...</h1>',
  "<script>",
  'document.querySelector("#status").textContent = "Inline script still ran";',
  'document.addEventListener("securitypolicyviolation", event => {',
  '  console.log("CSP violation", {',
  "    directive: event.effectiveDirective,",
  "    disposition: event.disposition,",
  "    blockedURI: event.blockedURI",
  "  });",
  "});",
  "</script>",
  "</html>"
].join("\n");

const cleanPage = [
  "<!doctype html>",
  '<html lang="en">',
  "<meta charset=\"utf-8\">",
  "<title>Clean control</title>",
  "<h1>Page without inline script or style</h1>",
  "</html>"
].join("\n");

function sendPage(res, html) {
  res.writeHead(200, {
    "Content-Type": "text/html; charset=utf-8",
    "Cache-Control": "no-store",
    "Reporting-Endpoints": 'csp-endpoint="http://localhost:3000/csp-report"',
    "Content-Security-Policy-Report-Only":
      "default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'; base-uri 'self'; report-to csp-endpoint; report-uri http://localhost:3000/csp-report"
  });
  res.end(html);
}

const server = createServer((req, res) => {
  if (req.method === "POST" && req.url === reportPath) {
    const chunks = [];
    let size = 0;
    let tooLarge = false;

    req.on("data", chunk => {
      size += chunk.length;
      if (size > reportLimit) {
        tooLarge = true;
        return;
      }
      if (!tooLarge) chunks.push(chunk);
    });

    req.on("end", () => {
      if (tooLarge) {
        res.writeHead(413);
        res.end();
        return;
      }
      const raw = Buffer.concat(chunks).toString("utf8");
      try {
        const report = JSON.parse(raw);
        console.log("CSP report received:");
        console.log(JSON.stringify(report, null, 2));
      } catch {
        console.log("Invalid JSON report received");
      }

      res.writeHead(204, { "Cache-Control": "no-store" });
      res.end();
    });
    return;
  }

  if (req.method === "GET" && req.url === "/") {
    return sendPage(res, noisyPage);
  }

  if (req.method === "GET" && req.url === "/clean") {
    return sendPage(res, cleanPage);
  }

  res.writeHead(404);
  res.end("Not found");
});

server.listen(3000, () => {
  console.log("Open http://localhost:3000/");
  console.log("Clean control: http://localhost:3000/clean");
});
```

Run:

```bash
node csp-report-only-lab.mjs
```

Open `http://localhost:3000/` in the browser. If the browser does not send reports over HTTP localhost under the Reporting API configuration, inspect Console/Network and consider running the lab over local HTTPS with a trusted dev certificate. Do not bypass certificate warnings for real websites.

### 10.2. Observing the violating page

On `http://localhost:3000/`:

1. The heading changes to **Inline script still ran**. This proves Report-only does not block scripts.
2. The text is colored teal. The inline style is still applied.
3. DevTools → Console may display the `securitypolicyviolation` event.
4. DevTools → Network may show a POST to `/csp-report`. Reporting API may send reports with a delay or batch them.
5. The terminal prints the received JSON report, typically showing the relevant directive `script-src-elem` or `style-src-elem` and disposition `report`.

### 10.3. Comparing with the clean page

Open `http://localhost:3000/clean`. The page has no inline scripts or styles, so `script-src` and `style-src` should not emit violations from that content. The browser can still send reports for other resources if they violate the policy.

The clean page acts as a positive control helping confirm the collector is not simply receiving reports due to an endpoint misconfiguration or a common violating source.

### 10.4. Testing the switch to enforcement

In the lab environment, change the header name in `sendPage` from `Content-Security-Policy-Report-Only` to `Content-Security-Policy` and reload `/`.

Expected results:

- inline script is blocked and the heading stays `Loading...`;
- inline style is blocked;
- the browser logs violations with disposition `enforce`;
- reports may still be sent if the reporting endpoint remains configured in the enforced policy.

Revert the header back to Report-only to continue the lesson. Stop the server with Ctrl+C. This is a local lab; do not deploy the demo collector to the Internet.

## 11. Common misconceptions

**"Report-only blocks resources to see if the app breaks."** False. It reports violations while letting violating behavior continue, unless another enforced policy blocks it.

**"No reports means the policy is safe."** False. Browsers may not have hit that route, may lack reporting support, may delay reports, or may be blocked by networks/extensions.

**"Just put `Content-Security-Policy-Report-Only` in a meta tag."** False. Report-only must be sent via an HTTP response header.

**"CORS controls CSP reports."** False. CORS and CSP are distinct mechanisms; reporting endpoints must be configured per Reporting API/CSP with dedicated request handling.

**"`report-uri` and `report-to` are completely interchangeable in all browsers."** False. Support varies; both are often configured during transitions.

**"A report is definitive proof of an attack."** False. It could be a legitimate dependency, an extension, an incomplete policy, or a deployment bug. Investigate before changing the policy.

**"Adding the violating host to `script-src` is the standard fix."** False. Verify the source and control first; broad allowlists weaken CSP.

**"Report-only replaces browser testing."** False. Reports only reflect observed behavior; automation and manual testing for less-used flows are still required.

**"Data sent to the report endpoint is trustworthy because browsers send it."** False. Requests can be spoofed or spammed; reports and their fields must be treated as untrusted input.

**"A report collector can serve as a security audit log."** False. Reports can be missing, duplicated, delayed, or dropped by browsers; business audit logs require server-side sources of truth.

## 12. Report-only rollout checklist

Before rolling out, verify:

1. **Header:** CSP Report-only is sent via HTTP response headers on every HTML route to observe.
2. **Policy:** directives fit the actual inventory; no wildcards or unsafe directives just to reduce reports.
3. **Existing enforcement:** currently enforced policies are kept and tested independently.
4. **Nonce/hash:** per-response nonces; hashes match exact content; nonces are never reused.
5. **Reporting endpoints:** declare `Reporting-Endpoints` and `report-to`; keep `report-uri` fallback when compatibility is needed.
6. **Collector:** body limit, rate limit, timeout, safe JSON parsing, fast response, and no impact on the main app.
7. **Privacy:** redact sensitive URLs/queries; restrict `report-sample`; set retention and access controls.
8. **Classification:** categorize reports by directive, route, browser, release, and owner; never auto-allowlist.
9. **Coverage:** test login, checkout, editors, uploads, widgets, error routes, target browsers, and feature flags.
10. **Semantics:** verify violations under Report-only still run; test enforcement separately in a controlled environment.
11. **Monitoring:** track reports by release and browser; distinguish `report` from `enforce`.
12. **Promotion:** move to enforcement only after reports are investigated and business flows are tested.
13. **Rollback:** have a controlled recovery path and owner if an enforced policy blocks a feature.
14. **Continuous hardening:** after enforcement, keep Report-only for a stricter target policy if useful.

## 13. Self-check questions

**Question 1.** A page has an inline script violating `script-src 'self'` under Report-only. Will the browser run the script?  
**Answer:** Yes, if no other enforced policy blocks it. Report-only only emits a violation report.

**Question 2.** Can Report-only be declared via `<meta http-equiv>`?  
**Answer:** No. The Report-only header must be sent in the HTTP response.

**Question 3.** When a response includes both an enforced CSP and a Report-only CSP, is the enforced policy replaced?  
**Answer:** No. The enforced policy continues applying; the Report-only policy is evaluated independently.

**Question 4.** Why should both `report-to` and `report-uri` be configured?  
**Answer:** `report-to` uses the Reporting API with an endpoint group; `report-uri` acts as a fallback for browsers that do not yet support the newer mechanism.

**Question 5.** What does `disposition: report` mean?  
**Answer:** The violation was reported in Report-only mode; that policy did not block the behavior.

**Question 6.** Should every blocked host automatically be added to `script-src`?  
**Answer:** No. Verify the owner, purpose, loading chain, and risks first; prefer narrow policies.

**Question 7.** Why do report endpoints need rate limits and retention policies?  
**Answer:** Reports can be spammed, duplicated, or contain sensitive URLs and source information; cost and privacy controls are needed.

**Question 8.** Does receiving zero reports in a day prove there are no CSP violations?  
**Answer:** No. Browsers might not have observed violating behavior, might lack reporting support, or reports may be delayed/lost.

## 14. Key takeaway

`Content-Security-Policy-Report-Only` lets the browser evaluate a CSP policy and send violation reports without blocking the violating behavior. It is useful for inventorying dependencies, discovering inline code, testing nonces/hashes, and preparing policies before enforcement. The header must be sent via an HTTP response; Report-only cannot be enabled with a meta tag.

Use `Reporting-Endpoints` with `report-to` for the modern Reporting API and consider `report-uri` as a compatibility fallback. Classify reports by directive, route, browser, and release; protect collectors from spam and data leaks; never blindly allowlist sources. **Report-only is an observation and rollout risk-reduction tool, not an XSS-blocking mechanism and not proof that a policy is complete.**

### References

- [MDN — Content-Security-Policy-Report-Only](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy-Report-Only).
- [MDN — Content Security Policy (CSP)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP).
- [MDN — Reporting API](https://developer.mozilla.org/en-US/docs/Web/API/Reporting_API).
- [MDN — Reporting-Endpoints header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Reporting-Endpoints).
- [W3C — Content Security Policy Level 3](https://www.w3.org/TR/CSP3/).
- [W3C — Reporting API](https://www.w3.org/TR/reporting-1/).
- [OWASP — Content Security Policy Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html).
