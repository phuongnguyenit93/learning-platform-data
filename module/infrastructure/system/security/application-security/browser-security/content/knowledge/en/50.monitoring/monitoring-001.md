# Security header metric

> **Chapter:** Monitoring  
> **Topic:** Security header metric  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyze the security boundaries between the browser, origin, cookie, and web application to understand Same-Origin Policy, CORS, and isolation mechanisms. Practice defending against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying real-world behavior.

## Learning Objectives

After this lesson, you will be able to:

1. Build a metric set to measure the deployment level of security headers by route group and response type.
2. Distinguish between header coverage, policy correctness, runtime violation, and configuration drift.
3. Select the right headers to monitor based on content type, transport, and application architecture.
4. Collect CSP violation reports without leaking sensitive data or creating excessive metric cardinality.
5. Define dashboards, alerts, and SLOs with clear actionable thresholds.
6. Verify headers on the final response after redirects, CDN, reverse proxy, and application server.
7. Implement a simple audit job and export metrics in Prometheus format.
8. Interpret results to prioritize remediation instead of just producing a single aggregate security score.

## 1. What is a security header metric?

A security header metric is an indicator used to track whether HTTP security headers are properly deployed and maintained on the responses served by an application. Metrics help answer operational questions:

- What percentage of HTML documents have an appropriate CSP?
- How many responses include `X-Content-Type-Options: nosniff`?
- Did any route suddenly lose `Referrer-Policy` after a deployment?
- Is HSTS being sent on all protected HTTPS hosts?
- How many violation reports is CSP generating, which directives are being violated, and is the trend increasing?
- Are headers emitted by the origin being overwritten or stripped by a CDN or proxy?

Security should not be measured solely by whether a header is present. For example, `Content-Security-Policy: default-src * 'unsafe-inline' 'unsafe-eval'` has the header present, but the policy is very permissive. Similarly, `Access-Control-Allow-Origin: *` is not a security header that protects every application; its appropriateness depends on functionality and the exposed data.

A good monitoring program separates four groups:

| Metric group | Question | Example |
|---|---|---|
| Coverage | Is the header/policy applied on required responses? | Percentage of HTML with CSP |
| Quality | Do the values meet the baseline? | CSP without unsafe-eval, HSTS with max-age meeting the threshold |
| Runtime behavior | What does the browser actually encounter? | CSP violations by directive/disposition |
| Drift/availability | Has the configuration changed unexpectedly? | Route missing header, CDN returning a different policy from origin |

Metrics are signals to aid investigation and improvement. They do not prove that the application is free from XSS, CSRF, or authorization vulnerabilities.

## 2. Classifying security headers by scope of application

Not every header must appear on every response. Define the baseline by route class, content type, transport, and functionality.

| Header | Primary purpose | Scope typically monitored |
|---|---|---|
| `Content-Security-Policy` | Restricts sources and content behavior of a document | HTML documents; policy may vary by app/page |
| `Content-Security-Policy-Report-Only` | Observes a candidate policy without enforcing it | Rollout phase or experimental policy |
| `Strict-Transport-Security` | Instructs the browser to use HTTPS for the host | HTTPS responses on hosts ready for HSTS deployment |
| `X-Content-Type-Options: nosniff` | Prevents certain MIME sniffing for scripts/styles | Static resources, APIs, and responses susceptible to MIME misinterpretation |
| `Referrer-Policy` | Controls referrer information sent outward | Typically set on documents; may be set more broadly depending on architecture |
| `Permissions-Policy` | Restricts browser features | Documents/iframes with specific feature requirements |
| `X-Frame-Options` | Restricts framing via legacy mechanism | Documents requiring older browser compatibility; CSP frame-ancestors is the modern choice |
| `Cross-Origin-Opener-Policy` (COOP) | Isolates browsing context groups | Documents requiring appropriate isolation |
| `Cross-Origin-Embedder-Policy` (COEP) | Enforces conditions for embedding cross-origin resources | Documents actively deploying cross-origin isolation |
| `Cross-Origin-Resource-Policy` (CORP) | Controls which contexts are allowed to load a resource | Resources with a specific cross-origin embedding policy |
| `Cache-Control` | Controls caching behavior | Responses with freshness/privacy requirements; not a security header replacing the headers above |

### 2.1. CSP requires policy-based metrics, not just presence

CSP quality signals may include:

- Policy is sent on HTML documents.
- Has `default-src` or appropriate specific source directives.
- `object-src 'none'` if the application does not need object plugins.
- `base-uri` is restricted.
- `frame-ancestors` reflects the framing policy.
- No `unsafe-eval` if the application does not need this feature.
- `unsafe-inline` is removed or controlled via nonce/hash when architecture permits.
- Nonce is generated randomly per response and is not improperly reused.
- Enforce and Report-Only policies are clearly distinguished.

Do not use a single regex to score CSP. CSP is a policy language with its own directives, fallbacks, source expressions, and semantics. The checker should parse the policy or use an appropriate CSP evaluator, then apply the per-application baseline.

### 2.2. HSTS is only meaningful over HTTPS

HSTS is learned by the browser from HTTPS responses. A header received over HTTP has no effect under the standard HSTS mechanism. Therefore, HSTS metrics must classify responses by scheme:

- HTTPS hosts requiring HSTS: the header must be present, `max-age` must meet the baseline, and `includeSubDomains`/`preload` must only be enabled after evaluating all subdomains.
- HTTP redirect endpoints: check the redirect to HTTPS; do not evaluate HSTS as if the HTTP response installed the policy.
- Localhost/dev: usually excluded from production HSTS coverage or given a separate baseline.

`includeSubDomains` can affect all subdomains, including legacy hosts or third-party services under the same domain. `preload` creates a long-term operational commitment and must comply with the preload program requirements; do not enable it merely to boost metrics.

### 2.3. X-Frame-Options and frame-ancestors

`X-Frame-Options` has legacy values such as `DENY` and `SAMEORIGIN`. For modern policies, CSP `frame-ancestors` offers more flexible expression and is the preferred mechanism. Metrics should verify the effective framing policy and compatibility requirements rather than forcing every response to carry both headers in all cases.

### 2.4. COOP, COEP, and CORP are not universal baselines

Cross-origin isolation headers can break integrations with OAuth popups, payments, analytics, workers, or third-party resources if deployed improperly. Only evaluate them on routes/apps that require isolation. Metrics must specify the expected policy and owner, and should not flag a system-wide gap simply because an application does not need COEP.

## 3. Designing actionable metrics

A good metric has a clear definition, a stable denominator, a defined scope, and an accountable owner.

### 3.1. Header coverage

For a header `h` and route class `r`:

```text
coverage(h, r) =
  eligible responses with header h
  ----------------------------------- × 100%
  total eligible responses in route class r
```

For example: out of 500 HTML document responses in the `customer-app` group, 485 responses have CSP:

```text
CSP coverage = 485 / 500 × 100% = 97%
```

The denominator must include only responses to which that header applies. Do not include JSON APIs, images, or redirects in the CSP document coverage denominator if the baseline does not require CSP on them.

### 3.2. Policy compliance

Presence does not equal compliance. Define a response as compliant when all applicable rules pass:

```text
policy_compliance =
  eligible responses passing all rules
  ------------------------------------ × 100%
  total audited eligible responses
```

For example, an HTML response has CSP but contains `unsafe-eval` while the baseline forbids it, HSTS lacks `max-age`, or Referrer-Policy has an unacceptable value. That response counts toward header coverage, but fails policy compliance.

### 3.3. Missing and invalid counts

Track separately:

- `security_header_missing_total`: number of responses missing a required header.
- `security_header_invalid_total`: number of responses where the header is present but the value fails the baseline.
- `security_header_audit_total`: total audited responses.
- `security_header_audit_errors_total`: number of audit runs that failed to fetch the response or parse headers.

Do not merge audit errors into missing headers. A timeout or 502 from the scanner is an observability issue; it does not prove the origin dropped the header.

### 3.4. Drift metrics

Drift is an unexpected change from the approved baseline. You can track:

- A header disappearing after deployment.
- CSP value changing or a new source expression appearing.
- HSTS `max-age` dropping abnormally.
- Duplicate headers or headers overwritten by a proxy.
- Origin and edge returning different policies.
- A new route not yet in the inventory.

Drift alerts should include route class, environment, release/build ID, and header name. Avoid sending full URLs with query strings containing tokens or personal information in alerts.

### 3.5. Runtime violation metrics

CSP reports can indicate that the browser blocked or observed a policy-violating action. Track:

- Report count by `effective-directive`.
- Report count by `disposition` (`enforce` or `report`).
- Report count by application/route class.
- Rate of increase compared to the baseline over time.
- Report count by browser version or release cohort if data is normalized.

A CSP report is not necessarily an attack. It can result from a legitimate script missing from the allowlist, browser extensions, browser plugins, deployment bugs, or third-party content. Triage before raising critical alerts.

## 4. Defining inventory and baseline

Before building dashboards, create an inventory of the surfaces to measure:

| Attribute | Example |
|---|---|
| Application | `customer-portal` |
| Environment | `production` |
| Route class | `html-document`, `api-private`, `static-asset`, `download` |
| Transport | `https`, `http-redirect`, `local-dev` |
| Owner | Responsible team |
| Header baseline | CSP, HSTS, nosniff, Referrer-Policy... |
| Audit source | Origin probe, CDN probe, browser report |
| Frequency | Per deploy, hourly, or daily |

### 4.1. Example baseline by route class

| Route class | Expected headers | Rationale |
|---|---|---|
| HTML document | CSP, Referrer-Policy, nosniff, Permissions-Policy, COOP if needed | Protect documents and browser capabilities |
| Private API | nosniff, appropriate cache policy; CORS only for approved integrations | APIs are not HTML documents; control data and caching |
| Public static asset | nosniff, accurate Content-Type, CORP if needed | Prevent MIME mismatch and define embedding |
| User download | nosniff, Content-Disposition attachment, private/no-store when sensitive | Prevent unintended active content rendering |
| HTTPS host | HSTS per host policy | Enforce HTTPS in browsers after HSTS is received |

Do not mechanically apply the HTML baseline to APIs or file downloads. An API may not need CSP; a public image may or may not need CORP depending on how it is embedded; COEP is only appropriate once the application has satisfied all cross-origin resource requirements.

### 4.2. Baselines must have versions and owners

Store baselines alongside source code or reviewed configuration. Each change requires:

1. Business/technical justification.
2. Affected route classes and environments.
3. Compatibility risks.
4. Approver.
5. Effective date and rollback plan.

Do not lower metric thresholds to make the dashboard green if the actual policy has not been evaluated. If a policy needs to be relaxed, record a time-bound exception with an owner and compensating controls.

## 5. Collecting CSP violation reports

CSP can send reports when the browser detects a policy violation. Reports help identify scripts, styles, frames, or resources incompatible with the deployed CSP.

### 5.1. Report-Only during rollout

When deploying a new policy, you can send both an enforced policy and an observation policy:

```http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; report-uri /csp-report
```

The Report-Only policy logs violations without blocking resources. It helps identify missing dependencies before switching the policy to enforce. Report-Only is not evidence that an enforced policy is active.

### 5.2. report-uri and Reporting API

`report-uri` is a legacy mechanism that remains useful for compatibility:

```http
Content-Security-Policy: default-src 'self'; object-src 'none'; report-uri /csp-report
```

The modern Reporting API can configure endpoints as follows:

```http
Reporting-Endpoints: csp-endpoint="https://reports.example.test/csp"
Content-Security-Policy: default-src 'self'; object-src 'none'; report-to csp-endpoint; report-uri /csp-report
```

Support for `report-to` and report formats varies by browser/version; `report-uri` can be kept as a fallback during compatibility transitions. Test on target browsers and confirm report requests actually reach the collector.

### 5.3. Collecting reports safely

CSP reports are client-supplied input. The collector must:

- Accept only supported content types/formats.
- Enforce body size limits and rate limit by source.
- Parse JSON safely; reject malformed or oversized payloads.
- Retain only fields needed for analysis, such as directive, disposition, and resource type.
- Redact or strip document URI, blocked URI, referrer, sample, and query strings if they may contain sensitive data.
- Never render report fields directly into an HTML dashboard; escape output on display.
- Never treat reports as authenticated proof about the sender; clients can spoof requests.

Do not place raw `document-uri`, `blocked-uri`, `source-file`, nonces, or samples into metric labels. These values can contain dynamic URLs, sensitive queries, or attacker-controlled data.

### 5.4. Normalizing directives and dispositions

Metrics should map `effective-directive` to a bounded list, for example:

- `script-src`
- `style-src`
- `img-src`
- `connect-src`
- `frame-src`
- `object-src`
- `base-uri`
- `form-action`
- `default-src`
- `other`

Disposition should be restricted to `enforce`, `report`, or `unknown`. If a report contains an unrecognized value, map it to `other` rather than creating new labels for unbounded strings.

A report may be sent multiple times by the browser or spoofed. Use sampling/deduplication if needed, without losing the ability to detect a new wave of violations. Metrics counting reports are telemetry, not verified attack counts.

## 6. Dashboards, alerts, and SLOs

Dashboards must help operators see coverage, quality, and changes over time. Include at least these panels:

1. Coverage ratio by application, environment, route class, and header.
2. Policy compliance ratio by route class.
3. Missing/invalid response counts by header.
4. Audit errors and timestamp of the most recent successful audit.
5. CSP reports by directive/disposition over time.
6. Drift events by deployment/build.
7. HSTS coverage by HTTPS host.

### 6.1. Prometheus-style metric exposition

Example metrics:

```text
security_header_coverage_ratio{
  application="customer-portal",
  environment="production",
  route_class="html-document",
  header="content-security-policy"
} 1.0

security_header_policy_compliance_ratio{
  application="customer-portal",
  environment="production",
  route_class="html-document"
} 0.98

security_header_missing_responses{
  application="customer-portal",
  environment="production",
  route_class="html-document",
  header="referrer-policy"
} 2

csp_violation_reports_total{
  application="customer-portal",
  environment="production",
  route_class="html-document",
  effective_directive="script-src",
  disposition="enforce"
} 12
```

Coverage ratio ranges from 0 to 1. Missing responses is a gauge of the latest audit; CSP report count is a cumulative counter.

### 6.2. Avoiding cardinality explosion

Use only labels with bounded, stable value sets:

- `application`
- `environment`
- `route_class`
- `header`
- `effective_directive`
- `disposition`

Do not use raw URLs/paths containing IDs, query strings, user IDs, session IDs, IPs, `blocked-uri`, or CSP samples as labels. These values can generate millions of series, slowing monitoring and increasing costs.

If a specific report needs investigation, store the redacted version in a log/event store with appropriate retention and access control; metrics should only hold aggregated groups.

### 6.3. Impact-based alerting

Example alerts:

| Alert | Illustrative condition | Action |
|---|---|---|
| Required header missing | Coverage below 100% on critical route class in two consecutive audits | Check deployment, middleware, and CDN |
| Policy drift | Header value differs from approved baseline | Compare origin/edge and release |
| Audit unavailable | No successful audit within the configured time window | Check scanner, DNS, TLS, and endpoint |
| CSP violation spike | Report rate spikes sharply compared to baseline | Triage release, directive, and resource source |
| HSTS regression | Production HTTPS host loses HSTS or max-age drops below threshold | Check TLS termination and proxy config |

Do not fire critical alerts for every single CSP report. Use rate, severity, route class, and trend; group repeated reports to reduce noise.

### 6.4. Setting realistic SLOs

Example SLOs might be:

- 100% of critical HTML route classes achieve header coverage.
- 99.9% of eligible responses achieve policy compliance over a 30-day window.
- Zero HSTS regressions on production HTTPS hosts.
- Audit job maintains >99% success rate and data staleness under 24 hours.

Thresholds must be based on risk, architecture, and operational capability. Do not apply a single generic SLO to all headers and routes.

## 7. Metric collection architecture

A practical pipeline typically includes these components:

```mermaid
flowchart LR
  A[Application / Origin] --> B[CDN / Reverse Proxy]
  B --> C[Synthetic Header Probe]
  C --> D[Baseline Evaluator]
  D --> E[Metrics Endpoint]
  E --> F[Prometheus / Collector]
  F --> G[Dashboard and Alerts]
  A --> H[Browser CSP Reports]
  H --> I[Report Collector]
  I --> F
```

### 7.1. Synthetic probe

The probe calls representative URLs for each route class, reads the final response headers, and compares them against the baseline. Check both origin and public edge:

- Origin probes help determine what the application server emitted.
- Edge probes help detect whether a CDN/reverse proxy stripped, added, or overwrote headers.
- Redirect probes should record each hop or at least the final response and target URL.
- Probes must enforce timeouts, response body limits, and host allowlists to avoid becoming an SSRF proxy.

Do not allow the scanner to accept arbitrary URLs from external requests. Target lists must be trusted configuration with scheme/host/port allowlists and must disallow access to metadata IPs or private networks outside test scope.

### 7.2. Browser telemetry

Synthetic probes do not know every resource real users load or CSP violations that occur only in certain browser contexts. CSP reports add runtime signals but are subject to sampling, duplicates, browser support, and spoofing.

Combine both sources:

- Probes measure repeatable server configuration.
- Browser reports measure policy behavior observed in real clients.

Do not rely on browser reports as the sole source to conclude coverage. Users might not visit a route, or reports may be blocked or spoofed.

### 7.3. Checking the final response

Headers can change across multiple layers:

1. Application middleware.
2. Web server/reverse proxy.
3. CDN/edge worker.
4. Redirect and error handlers.
5. Object storage/static hosting.

Measure at the browser-facing response and diff against the origin when drift occurs. Watch out for duplicate headers: browsers may combine or handle them differently depending on the header; do not assume two CSP headers merge into a single simple policy. Multiple coexisting CSP policies are typically enforced simultaneously, yielding a stricter effective policy.

## 8. Hands-on: security header metrics with Node.js

This lab creates a server with multiple route classes and an audit endpoint. The audit job calls routes in the inventory, checks header presence and values against the baseline, and then exports coverage/compliance and missing/invalid counts in Prometheus text format.

The lab includes a document route intentionally configured weakly to illustrate the difference between coverage and compliance. This is a simulated flaw for metric testing; do not use that configuration in real applications.

### 8.1. Create `security-header-metric-lab.cjs`

```js
const http = require('node:http');

const HOST = '127.0.0.1';
const PORT = 3000;
const BASE_URL = 'http://' + HOST + ':' + PORT;
const APPLICATION = 'security-header-lab';
const ENVIRONMENT = 'local';

const documentHtml = [
  '<!doctype html>',
  '<html lang="en"><head><meta charset="utf-8">',
  '<meta name="viewport" content="width=device-width, initial-scale=1">',
  '<title>Security header metric lab</title></head><body>',
  '<h1>Security header metric lab</h1>',
  '<p>This route has baseline-compliant headers.</p>',
  '<a href="/csp-report-demo">Open CSP Report-Only demo</a>',
  '</body></html>',
].join('\n');

const driftHtml = [
  '<!doctype html>',
  '<html lang="en"><head><meta charset="utf-8">',
  '<title>Intentional header drift</title></head><body>',
  '<h1>Intentional weak policy for metric testing</h1>',
  '</body></html>',
].join('\n');

const cspDemoHtml = [
  '<!doctype html><html lang="en"><meta charset="utf-8">',
  '<title>CSP report-only demo</title><body>',
  '<h1>CSP Report-Only demo</h1>',
  '<p>Inline script runs, while the Report-Only policy should report it.</p>',
  '<script>document.body.dataset.reportOnlyDemo = "executed";</script>',
  '</body></html>',
].join('\n');

function send(res, status, headers, body = '') {
  res.writeHead(status, headers);
  res.end(body);
}

function commonDocumentHeaders() {
  return {
    'Content-Type': 'text/html; charset=utf-8',
    'X-Content-Type-Options': 'nosniff',
    'Referrer-Policy': 'strict-origin-when-cross-origin',
    'Permissions-Policy': 'camera=(), microphone=(), geolocation=()',
    'Cross-Origin-Opener-Policy': 'same-origin',
    'Content-Security-Policy': "default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; report-uri /csp-report",
    'Cache-Control': 'no-store',
  };
}

async function readLimitedBody(req, limit = 16384) {
  const chunks = [];
  let size = 0;
  for await (const chunk of req) {
    size += chunk.length;
    if (size > limit) throw new Error('Report body too large');
    chunks.push(chunk);
  }
  return Buffer.concat(chunks).toString('utf8');
}

const knownDirectives = new Set([
  'script-src', 'style-src', 'img-src', 'connect-src',
  'frame-src', 'object-src', 'base-uri', 'form-action', 'default-src',
]);
const cspCounts = new Map();
const reportWindows = new Map();

function allowCspReport(req) {
  const now = Date.now();
  for (const [key, window] of reportWindows) {
    if (now - window.startedAt >= 60000) reportWindows.delete(key);
  }

  const key = req.socket.remoteAddress || 'unknown';
  const current = reportWindows.get(key);
  if (!current || now - current.startedAt >= 60000) {
    reportWindows.set(key, { startedAt: now, count: 1 });
    return true;
  }
  if (current.count >= 60) return false;
  current.count += 1;
  return true;
}

function normalizeDirective(value) {
  if (typeof value !== 'string') return 'other';
  const normalized = value.toLowerCase().trim().split(/\s+/)[0];
  return knownDirectives.has(normalized) ? normalized : 'other';
}

function normalizeDisposition(value) {
  return value === 'enforce' || value === 'report' ? value : 'unknown';
}

function recordCspReport(payload) {
  const reports = Array.isArray(payload)
    ? payload.map((item) => item?.body || item)
    : payload?.['csp-report']
      ? [payload['csp-report']]
      : [payload];

  for (const report of reports) {
    const directive = normalizeDirective(
      report?.['effective-directive'] || report?.['violated-directive']
    );
    const disposition = normalizeDisposition(report?.disposition);
    const key = directive + '|' + disposition;
    cspCounts.set(key, (cspCounts.get(key) || 0) + 1);
  }
}

const server = http.createServer(async (req, res) => {
  const url = new URL(req.url, BASE_URL);

  if (req.method === 'GET' && url.pathname === '/document') {
    return send(res, 200, commonDocumentHeaders(), documentHtml);
  }

  if (req.method === 'GET' && url.pathname === '/document-drift') {
    return send(res, 200, {
      'Content-Type': 'text/html; charset=utf-8',
      'X-Content-Type-Options': 'nosniff',
      'Permissions-Policy': 'camera=(), microphone=(), geolocation=()',
      'Content-Security-Policy': "default-src * 'unsafe-inline' 'unsafe-eval'; object-src *",
      'Cache-Control': 'no-store',
    }, driftHtml);
  }

  if (req.method === 'GET' && url.pathname === '/csp-report-demo') {
    return send(res, 200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Content-Security-Policy-Report-Only': "default-src 'self'; script-src 'self'; object-src 'none'; report-uri /csp-report",
      'X-Content-Type-Options': 'nosniff',
      'Cache-Control': 'no-store',
    }, cspDemoHtml);
  }

  if (req.method === 'GET' && url.pathname === '/api/private') {
    return send(res, 200, {
      'Content-Type': 'application/json; charset=utf-8',
      'X-Content-Type-Options': 'nosniff',
      'Cache-Control': 'private, no-store',
    }, JSON.stringify({ ok: true, scope: 'private-api' }));
  }

  if (req.method === 'GET' && url.pathname === '/assets/app.js') {
    return send(res, 200, {
      'Content-Type': 'text/javascript; charset=utf-8',
      'X-Content-Type-Options': 'nosniff',
      'Cross-Origin-Resource-Policy': 'same-origin',
      'Cache-Control': 'public, max-age=31536000, immutable',
    }, 'console.log("static asset");');
  }

  if (req.method === 'GET' && url.pathname === '/download/file') {
    return send(res, 200, {
      'Content-Type': 'application/octet-stream',
      'Content-Disposition': 'attachment; filename="sample.bin"',
      'X-Content-Type-Options': 'nosniff',
      'Cache-Control': 'private, no-store',
    }, 'synthetic download');
  }

  if (req.method === 'POST' && url.pathname === '/csp-report') {
    if (!allowCspReport(req)) {
      return send(res, 429, { 'Cache-Control': 'no-store' }, 'Report rate limit exceeded');
    }
    try {
      const contentType = String(req.headers['content-type'] || '')
        .split(';')[0]
        .trim()
        .toLowerCase();
      if (!['application/csp-report', 'application/reports+json', 'application/json'].includes(contentType)) {
        return send(res, 415, { 'Cache-Control': 'no-store' }, 'Unsupported report content type');
      }
      const raw = await readLimitedBody(req);
      const payload = raw ? JSON.parse(raw) : {};
      recordCspReport(payload);
      return send(res, 204, { 'Cache-Control': 'no-store' });
    } catch {
      return send(res, 400, { 'Cache-Control': 'no-store' }, 'Invalid or oversized report');
    }
  }

  if (req.method === 'GET' && url.pathname === '/metrics') {
    try {
      const result = await runAudit();
      return send(res, 200, {
        'Content-Type': 'text/plain; version=0.0.4; charset=utf-8',
        'Cache-Control': 'no-store',
      }, result);
    } catch (error) {
      console.error('[audit] failed:', error.message);
      return send(res, 503, { 'Cache-Control': 'no-store' }, 'Audit unavailable');
    }
  }

  return send(res, 404, {
    'Content-Type': 'text/plain; charset=utf-8',
    'X-Content-Type-Options': 'nosniff',
    'Cache-Control': 'no-store',
  }, 'Not found');
});

const inventory = [
  {
    path: '/document',
    routeClass: 'html-document',
    rules: [
      ['content-security-policy', (v) =>
        ["default-src 'self'", "object-src 'none'", "base-uri 'self'", "frame-ancestors 'none'"]
          .every((part) => v.includes(part)) &&
        !v.includes("'unsafe-eval'") && !v.includes("'unsafe-inline'")],
      ['x-content-type-options', (v) => v.toLowerCase() === 'nosniff'],
      ['referrer-policy', (v) => v.toLowerCase() === 'strict-origin-when-cross-origin'],
      ['permissions-policy', (v) =>
        ['camera=()', 'microphone=()', 'geolocation=()'].every((part) => v.includes(part))],
      ['cross-origin-opener-policy', (v) => v.toLowerCase() === 'same-origin'],
    ],
  },
  {
    path: '/document-drift',
    routeClass: 'html-document',
    rules: [
      ['content-security-policy', (v) =>
        ["default-src 'self'", "object-src 'none'", "base-uri 'self'", "frame-ancestors 'none'"]
          .every((part) => v.includes(part)) &&
        !v.includes("'unsafe-eval'") && !v.includes("'unsafe-inline'")],
      ['x-content-type-options', (v) => v.toLowerCase() === 'nosniff'],
      ['referrer-policy', (v) => v.toLowerCase() === 'strict-origin-when-cross-origin'],
      ['permissions-policy', (v) =>
        ['camera=()', 'microphone=()', 'geolocation=()'].every((part) => v.includes(part))],
      ['cross-origin-opener-policy', (v) => v.toLowerCase() === 'same-origin'],
    ],
  },
  {
    path: '/api/private',
    routeClass: 'api-private',
    rules: [
      ['x-content-type-options', (v) => v.toLowerCase() === 'nosniff'],
      ['cache-control', (v) => /private/i.test(v) && /no-store/i.test(v)],
    ],
  },
  {
    path: '/assets/app.js',
    routeClass: 'static-asset',
    rules: [
      ['x-content-type-options', (v) => v.toLowerCase() === 'nosniff'],
      ['cross-origin-resource-policy', (v) => v.toLowerCase() === 'same-origin'],
      ['cache-control', (v) => /immutable/i.test(v)],
      ['content-type', (v) => /javascript/i.test(v)],
    ],
  },
  {
    path: '/download/file',
    routeClass: 'download',
    rules: [
      ['x-content-type-options', (v) => v.toLowerCase() === 'nosniff'],
      ['content-disposition', (v) => /attachment/i.test(v)],
      ['cache-control', (v) => /private/i.test(v) && /no-store/i.test(v)],
    ],
  },
];

function label(value) {
  return String(value).replace(/\\/g, '\\\\').replace(/"/g, '\\"').replace(/\n/g, '\\n');
}

async function runAudit() {
  const headerStats = new Map();
  const classStats = new Map();
  const auditErrors = new Map();

  for (const item of inventory) {
    const classStat = classStats.get(item.routeClass) || { eligible: 0, compliant: 0 };
    classStats.set(item.routeClass, classStat);

    try {
      const response = await fetch(BASE_URL + item.path, { redirect: 'manual' });
      await response.body?.cancel();
      if (response.status < 200 || response.status >= 300) {
        throw new Error('Unexpected status ' + response.status);
      }

      classStat.eligible += 1;
      let responseCompliant = true;
      for (const [header, validate] of item.rules) {
        const key = item.routeClass + '|' + header;
        const stat = headerStats.get(key) || { eligible: 0, present: 0, compliant: 0, missing: 0, invalid: 0 };
        stat.eligible += 1;
        const value = response.headers.get(header);

        if (value === null) {
          stat.missing += 1;
          responseCompliant = false;
        } else {
          stat.present += 1;
          if (validate(value)) {
            stat.compliant += 1;
          } else {
            stat.invalid += 1;
            responseCompliant = false;
          }
        }
        headerStats.set(key, stat);
      }

      if (responseCompliant) classStats.get(item.routeClass).compliant += 1;
    } catch (error) {
      auditErrors.set(item.routeClass, (auditErrors.get(item.routeClass) || 0) + 1);
      console.error('[audit] route failed:', item.routeClass, error.message);
    }
  }

  const lines = [];
  function emit(name, help, type, samples) {
    lines.push('# HELP ' + name + ' ' + help);
    lines.push('# TYPE ' + name + ' ' + type);
    lines.push(...samples);
  }

  const coverageSamples = [];
  const missingSamples = [];
  const invalidSamples = [];
  for (const [key, stat] of headerStats) {
    const [routeClass, header] = key.split('|');
    const labels = 'application="' + APPLICATION + '",environment="' + ENVIRONMENT +
      '",route_class="' + routeClass + '",header="' + header + '"';
    coverageSamples.push('security_header_coverage_ratio{' + labels + '} ' + (stat.present / stat.eligible));
    missingSamples.push('security_header_missing_responses{' + labels + '} ' + stat.missing);
    invalidSamples.push('security_header_invalid_responses{' + labels + '} ' + stat.invalid);
  }
  emit('security_header_coverage_ratio', 'Fraction of eligible responses containing a required header.', 'gauge', coverageSamples);
  emit('security_header_missing_responses', 'Missing required headers in the latest audit.', 'gauge', missingSamples);
  emit('security_header_invalid_responses', 'Present but non-compliant headers in the latest audit.', 'gauge', invalidSamples);

  const complianceSamples = [];
  const eligibleSamples = [];
  const errorSamples = [];
  for (const [routeClass, stat] of classStats) {
    const labels = 'application="' + APPLICATION + '",environment="' + ENVIRONMENT +
      '",route_class="' + routeClass + '"';
    if (stat.eligible > 0) {
      complianceSamples.push('security_header_policy_compliance_ratio{' + labels + '} ' +
        (stat.compliant / stat.eligible));
    }
    eligibleSamples.push('security_header_audit_eligible_responses{' + labels + '} ' + stat.eligible);
    errorSamples.push('security_header_audit_errors{' + labels + '} ' + (auditErrors.get(routeClass) || 0));
  }
  emit('security_header_policy_compliance_ratio', 'Fraction of eligible responses passing all applicable rules.', 'gauge', complianceSamples);
  emit('security_header_audit_eligible_responses', 'Eligible responses evaluated in the latest audit.', 'gauge', eligibleSamples);
  emit('security_header_audit_errors', 'Probe errors in the latest audit, separate from missing headers.', 'gauge', errorSamples);
  lines.push('# TYPE security_header_audit_timestamp_seconds gauge');
  lines.push('security_header_audit_timestamp_seconds ' + Math.floor(Date.now() / 1000));

  const cspSamples = [];
  for (const [key, count] of cspCounts) {
    const [directive, disposition] = key.split('|');
    cspSamples.push('csp_violation_reports_total{application="' + APPLICATION +
      '",environment="' + ENVIRONMENT + '",route_class="html-document",effective_directive="' +
      label(directive) + '",disposition="' + label(disposition) + '"} ' + count);
  }
  emit('csp_violation_reports_total', 'Accepted CSP reports grouped by normalized directive and disposition.', 'counter', cspSamples);

  return lines.join('\n') + '\n';
}

server.listen(PORT, HOST, () => {
  console.log('Open ' + BASE_URL + '/document');
  console.log('Metrics at ' + BASE_URL + '/metrics');
});
```

### 8.2. Running the lab and reading metrics

```sh
node security-header-metric-lab.cjs
```

Open the URLs:

- `http://127.0.0.1:3000/document` — baseline-compliant HTML.
- `http://127.0.0.1:3000/document-drift` — HTML intentionally configured with weak CSP and missing Referrer-Policy/COOP.
- `http://127.0.0.1:3000/api/private` — private API.
- `http://127.0.0.1:3000/assets/app.js` — static JavaScript.
- `http://127.0.0.1:3000/download/file` — download response.
- `http://127.0.0.1:3000/metrics` — runs the audit and returns Prometheus metrics.

The audit will show:

- `html-document` has 100% CSP coverage because both documents include the header.
- CSP policy compliance is lower because `/document-drift` contains overly broad sources and `unsafe-*`.
- Referrer-Policy coverage is below 100% because the drift route is missing the header.
- APIs, assets, and downloads are evaluated according to each route class's dedicated rules.

The lab runs on HTTP localhost, so HSTS is not evaluated. HSTS must be probed against real HTTPS hosts; do not count HSTS as missing for local HTTP routes.

### 8.3. Sending test CSP reports

You can open `http://127.0.0.1:3000/csp-report-demo` in a browser to observe the Report-Only policy. Or send a synthetic mock report:

```sh
curl -i -X POST http://127.0.0.1:3000/csp-report \
  -H "Content-Type: application/csp-report" \
  --data "{\"csp-report\":{\"effective-directive\":\"script-src\",\"disposition\":\"report\"}}"
```

Then reload `/metrics` and look for `csp_violation_reports_total`. The lab only retains normalized directive/disposition; it does not store raw URLs, samples, or report bodies.

The collector in the lab accepts only `application/csp-report`, `application/reports+json`, or `application/json`, enforces a 16 KiB body limit, and applies a fixed-window rate limit of 60 reports/minute/IP. This is an illustrative single-process mechanism; production requires distributed rate limiting, retention, appropriate authentication/network controls, and dedicated collector monitoring.

Audit errors are counted separately and excluded from the policy compliance denominator. Only successfully fetched and evaluated responses count as eligible; if a probe fails, the audit error metric increases so dashboards do not mistake observability errors for policy failures.

### 8.4. Checking with curl

```sh
curl -sSI http://127.0.0.1:3000/document
curl -sSI http://127.0.0.1:3000/document-drift
curl -sS http://127.0.0.1:3000/metrics
```

Curl verifies response headers and metric exposition, but it does not enforce CSP or HSTS like a browser. To test runtime CSP reports, open the demo page in a browser and inspect Network/Console.

## 9. Interpreting results and remediation

When metrics degrade, investigate in order:

1. Identify which route class and rule failed.
2. Fetch the final response headers from the browser-facing endpoint.
3. Compare against the origin response to pinpoint the layer that altered the header.
4. Check deployment, middleware, proxy, CDN, and error handlers.
5. Determine whether the policy change was intentional or a regression.
6. Assess functional impact before rolling back or tightening the policy.
7. Update the baseline after the change is reviewed and approved.

Do not fix policies by adding wildcards or `unsafe-inline` just to eliminate CSP reports. First identify which resources need to be trusted; use nonces/hashes, self-hosting, or narrow allowlists as appropriate.

## 10. Security header metrics operational checklist

- [ ] Inventory exists for applications, environments, route classes, and owners.
- [ ] Baseline defines applicable headers by response type and transport.
- [ ] Coverage and policy compliance are measured separately.
- [ ] Missing headers are distinguished from invalid values and audit errors.
- [ ] CSP is evaluated by directive/semantics, not presence alone.
- [ ] Report-Only and enforce are distinguished in telemetry.
- [ ] CSP collector has body limits, rate limits, safe parsing, and redaction.
- [ ] Metric labels use bounded value sets; no raw URLs or user data.
- [ ] HSTS is evaluated only on eligible HTTPS hosts.
- [ ] COOP/COEP/CORP are required only on apps/routes that need them.
- [ ] Probes check the final response through CDN/proxy and diff against origin.
- [ ] Redirects, error responses, and static hosting have dedicated tests.
- [ ] Audit errors and last-success timestamps have dashboards/alerts.
- [ ] Alerts are based on critical routes, trends, and impact.
- [ ] Exceptions have an owner, justification, and expiration date.
- [ ] Rollback and review procedures exist for baseline changes.
- [ ] Browser telemetry is treated as a signal, not authenticated proof.

## 11. Self-check questions

**1.** What does header coverage measure?  
**Answer:** The ratio of eligible responses containing the required header to total eligible responses within the corresponding route class.

**2.** Why doesn't 100% coverage prove a policy is secure?  
**Answer:** A header may be present with an overly permissive value or fail the baseline; policy compliance must be measured separately.

**3.** Why shouldn't JSON APIs be included in the CSP document coverage denominator?  
**Answer:** The CSP document baseline applies to HTML documents; the denominator must only contain responses to which the rule actually applies.

**4.** Why shouldn't HSTS be evaluated from local HTTP responses?  
**Answer:** Browsers only learn HSTS from HTTPS responses; local HTTP environments are not a valid sample for HSTS coverage.

**5.** How does Content-Security-Policy-Report-Only differ from enforce?  
**Answer:** Report-Only records violations without blocking resources; enforce both records and applies the policy.

**6.** Why aren't CSP reports treated as definitive proof of an attack?  
**Answer:** Reports can originate from legitimate dependencies, deployment bugs, extensions, or spoofed clients.

**7.** Why shouldn't blocked-uri be used as a metric label?  
**Answer:** Its values are unbounded, may contain sensitive URLs/queries, and cause very high cardinality.

**8.** How do synthetic probes and browser CSP reports complement each other?  
**Answer:** Probes measure repeatable server configuration; browser reports provide runtime signals from real clients.

**9.** When a header is present at the origin but missing in the browser-facing response, where should you check?  
**Answer:** Reverse proxy, CDN, edge workers, redirects, error handlers, and static hosting.

**10.** Why shouldn't COEP or HSTS preload be enabled solely to raise metric scores?  
**Answer:** They carry broad compatibility and operational impacts; deploy them only when the architecture and all domains/resources are ready.

## Summary

Security header metrics must measure coverage, policy quality, runtime behavior, and configuration drift by route class and transport. Header presence does not equate to a secure policy; CSP must be evaluated by directives, HSTS is only meaningful over HTTPS, and COOP/COEP/CORP should only be required where isolation is needed. CSP reports add runtime signals but must be bounded, normalized, and redacted. Synthetic probes verify the final response behind CDN/proxies, while browser reports help observe violations in clients. Dashboards and alerts need bounded labels, accurate denominators, separation of audit errors from missing headers, and an owner for every exception. Metrics help prioritize action and detect regressions; they do not replace policy reviews or application security testing.
