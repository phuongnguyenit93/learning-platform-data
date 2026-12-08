# Reporting API

The Reporting API is a browser mechanism for recording and sending reports about certain events related to a web page. For example, the browser can generate a report when a resource is blocked by Content Security Policy (CSP), when a page uses a deprecated feature, or when the browser applies an intervention. Applications can receive these reports on the server to track compatibility issues, detect misconfigured security policies, and prioritize fixes based on real-world behavior.

The Reporting API is especially useful when rolling out CSP, Permissions Policy, or isolation policies in phases. In production, development teams struggle to reproduce every page, device, and user flow. Reports from the browser provide additional evidence about what occurred on the client.

The Reporting API is not a system for capturing all JavaScript errors, nor is it an attack-blocking mechanism. It provides a report collection channel for the event types supported by the browser. Policies like CSP still decide which resources are allowed to load; the Reporting API simply helps observe and analyze some of those decisions or events.

## Components and workflow

A reporting system typically has four components:

1. **Report source:** the browser detects a reportable event, such as a CSP violation or deprecation.
2. **Browser buffer:** the browser creates the report, queues it, and may batch multiple reports before sending.
3. **Report endpoint:** the application declares one or more URLs for the browser to send data to.
4. **Processing pipeline:** the server validates format, strips sensitive data, stores, aggregates, and surfaces metrics to the operations team.

~~~mermaid
flowchart TD
    E[Event in browser] --> R[Browser creates report]
    R --> Q[Browser report queue]
    Q -->|Batched HTTP POST| EP[Reporting endpoint]
    EP --> V[Validate schema and limits]
    V --> S[Normalize and minimize sensitive data]
    S --> D[Data store / observability system]
    D --> A[Trend analysis and alerting]
    R --> O[ReportingObserver in page]
    O --> L[Client-side telemetry if needed]
~~~

The browser decides when to send reports. Delivery may be delayed, batched, or omitted if the browser closes, the device is offline, the report expires, or browser policy disallows sending. Therefore, the system should not assume every event produces exactly one immediate request. Reports are useful observational signals, not guaranteed complete audit logs.

## Common report types

Report types depend on the browser, version, and features in use. Some types commonly encountered in the Chromium ecosystem include:

| Report type | Event that can generate a report | Usage |
|---|---|---|
| `csp-violation` | Resource or behavior violating CSP policy | Detect overly strict policies, misconfigurations, or suspicious activity |
| `deprecation` | Page uses an API or behavior marked deprecated | Locate code needing updates before API removal |
| `intervention` | Browser intervenes in behavior for performance, safety, or UX reasons | Detect features restricted by the browser |
| `permissions-policy-violation` | A feature blocked by Permissions Policy in browsers supporting the corresponding report | Audit document and iframe permission policies |
| Reports on COOP/COEP or network errors | Certain isolation mechanisms or Network Error Logging generate reports per configuration and browser support | Investigate compatibility, resource loading, and browsing context isolation issues |

Not all browsers support the same report types or the same data fields. Before designing dashboards or alerts, check the actual list of supported report types on target browsers and test against deployed versions.

The Reporting API also does not automatically capture all JavaScript errors such as uncaught exceptions, Promise rejections, or business logic errors. These errors generally require `window.onerror`, `unhandledrejection`, or a dedicated error-tracking SDK. Do not lump all signals under a single "Reporting API" label when their sources and reliability differ.

## Declaring endpoints with Reporting-Endpoints

A website declares endpoints using the `Reporting-Endpoints` response header. Each entry maps an endpoint group name to a report-receiving URL. For example:

~~~http
Reporting-Endpoints: csp-endpoint="https://reports.example.com/csp", default="https://reports.example.com/browser"
~~~

A policy supporting the Reporting API can then reference the endpoint name. For CSP, the `report-to` directive uses the declared group name:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; report-to csp-endpoint
~~~

Here, `csp-endpoint` is the group name mapped in `Reporting-Endpoints`. The browser can send CSP violation reports to the corresponding URL. If the page needs compatibility with older browsers that do not yet support `report-to` or `Reporting-Endpoints`, `report-uri` can be maintained as a fallback during the transition phase:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; report-to csp-endpoint; report-uri https://reports.example.com/csp
~~~

`report-uri` is an older mechanism and does not replace all capabilities of the newer Reporting API. Support and fallback behavior vary across browsers; test against a real browser matrix. The legacy `Report-To` header has been replaced by `Reporting-Endpoints` in the newer design, so do not start a new deployment by configuring only `Report-To`.

### Using Report-Only to observe before blocking

When rolling out a new CSP, enforcing policy changes immediately can break legitimate functionality. `Content-Security-Policy-Report-Only` can be used so the browser generates reports on hypothetical violations without blocking resources under that policy:

~~~http
Reporting-Endpoints: csp-endpoint="https://reports.example.com/csp"
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; report-to csp-endpoint; report-uri https://reports.example.com/csp
~~~

During this phase, the development team observes reports, identifies missing legitimate scripts or hosts, adjusts the policy, and retests. Once violations are understood and the policy is verified, gradually switch to `Content-Security-Policy` so the browser actually enforces it. Report-Only does not block resources; therefore, it cannot replace an enforced policy and is not a standalone defense.

## Observing reports in JavaScript with ReportingObserver

`ReportingObserver` allows JavaScript code in a document to receive reports that the browser exposes to observers. This is suitable for supplementing client-side telemetry, testing in development, or capturing certain report types directly in the application.

~~~javascript
if ('ReportingObserver' in window) {
  const observer = new ReportingObserver((reports) => {
    for (const report of reports) {
      // Extract only fields needed for diagnostic purposes.
      const item = {
        type: report.type,
        url: report.url,
        body: report.body
      };

      console.info('Browser report', item);
    }
  }, {
    types: ['deprecation', 'intervention', 'csp-violation'],
    buffered: true
  });

  observer.observe();
}
~~~

`types` restricts which report types the observer cares about. `buffered: true` tells the observer to also receive matching reports already buffered by the browser prior to `observe()`. Without this option, the observer mainly receives new reports generated after observation begins.

Useful methods:

- `observe()` starts receiving reports.
- `takeRecords()` retrieves pending reports in the observer's queue.
- `disconnect()` stops the observer and releases observation.
- `report.type`, `report.url`, and `report.body` provide the report type, associated URL, and browser-supplied details.

Not every report sent by the browser to an endpoint is necessarily exposed to observers in the document, and vice versa. `ReportingObserver` and sending reports to an endpoint are two distinct collection paths. Check browser support before relying on this API:

~~~javascript
const reportingObserverSupported = 'ReportingObserver' in window;
~~~

Do not send raw `report.body` to a third-party service without a privacy review. The body can contain URLs, source locations, directives, resource names, or page-related content samples. Pick only the minimal required fields and apply the same data minimization policy as the server endpoint.

## Report format and server-side ingestion

Browsers typically send reports to endpoints via HTTP POST. With the newer Reporting API format, requests may use media type `application/reports+json` and contain an array of reports. Each element typically has fields such as `age`, `type`, `url`, `user_agent`, and `body`; the structure of `body` varies by report type.

Abbreviated example of a CSP report:

~~~json
[
  {
    "age": 120,
    "type": "csp-violation",
    "url": "https://app.example.com/account",
    "user_agent": "Browser information",
    "body": {
      "blockedURL": "https://cdn.example.net/widget.js",
      "effectiveDirective": "script-src-elem",
      "disposition": "report",
      "statusCode": 200
    }
  }
]
~~~

This is an illustrative example; actual fields may differ by report type and browser. Endpoints must accept multi-element batches, validate schema per `type`, and tolerate duplicate or delayed reports.

The example below illustrates ingestion with Express. Normalization stores only selected fields; actual storage and routing functions must be implemented for the application's system:

~~~javascript
import express from 'express';

const app = express();
const allowedOrigins = new Set(['https://app.example.com']);

app.post(
  '/csp',
  express.json({
    type: ['application/reports+json', 'application/json'],
    limit: '64kb'
  }),
  async (req, res) => {
    if (!Array.isArray(req.body) || req.body.length > 50) {
      return res.sendStatus(400);
    }

    const accepted = [];

    for (const report of req.body) {
      if (!report || typeof report !== 'object') continue;
      if (typeof report.type !== 'string' || typeof report.url !== 'string') continue;

      let pageUrl;
      try {
        pageUrl = new URL(report.url);
      } catch {
        continue;
      }

      if (pageUrl.protocol !== 'https:' || !allowedOrigins.has(pageUrl.origin)) {
        continue;
      }

      if (report.type === 'csp-violation') {
        const body = report.body && typeof report.body === 'object'
          ? report.body
          : {};

        accepted.push({
          type: 'csp-violation',
          pageOrigin: pageUrl.origin,
          effectiveDirective: typeof body.effectiveDirective === 'string'
            ? body.effectiveDirective.slice(0, 100)
            : null,
          disposition: typeof body.disposition === 'string'
            ? body.disposition.slice(0, 20)
            : null
        });
      }
    }

    await storeReports(accepted);
    return res.sendStatus(204);
  }
);
~~~

`storeReports` is an illustrative storage function to be provided by the application. The example retains only the origin and two CSP fields to avoid storing full URLs or entire bodies. In production implementations, add per-type schemas, batch limits, malformed JSON handling, rate limiting, and overload protection. Never use report data directly to construct SQL statements, HTML, or system commands.

## Protecting endpoints and report data

Reports are generated client-side and sent over public networks. A request arriving at an endpoint does not prove it was actually generated by a trusted browser. Any client capable of sending HTTP requests can forge JSON shaped like a report. Therefore, reports should be treated strictly as telemetry, not identity proof or sole evidence that an attack occurred.

Report-receiving endpoints should be designed like public APIs susceptible to abuse:

- **Input validation:** verify content type, valid JSON, data types, string lengths, batch report count, and per-type schema.
- **Resource limits:** cap body size, request rate, reports per batch, and queue capacity. Quotas can be applied per endpoint, origin, or network signal; do not rely solely on IP because many users may share NAT.
- **Do not trust identifying metadata:** `user_agent`, URLs, timestamps, and all fields in `body` may be missing, stale, or spoofed. Never use them as authentication credentials.
- **Prevent injection:** encode data when displaying, use parameterized queries when storing, strip control characters in logs, and never render reports as HTML.
- **Avoid SSRF:** never automatically fetch URLs appearing in `blockedURL`, `sourceFile`, `documentURL`, or other fields. Those URLs are report data, not directives for the server to fetch.
- **Concise responses:** after accepting or discarding reports per policy, return an appropriate success status, typically `204 No Content`; do not return internal data or stack traces.
- **Isolate processing:** push reports into a queue or asynchronous pipeline so heavy analysis cannot stall the ingestion endpoint.

Report collection endpoints often need to accept requests without an active application login session. Avoid relying on user session cookies to authenticate reports. CORS, `Origin`, or `Referer` headers can assist source analysis in some flows, but do not replace validation and resource limits since arbitrary clients can spoof requests.

### Minimizing sensitive data

A CSP report can contain the document URL, blocked resource URL, source file location, line and column, directive, referrer, or code sample if the policy requests samples. URLs may contain identifiers, emails, tokens, or search parameters. Therefore:

1. Avoid placing secrets in query strings or paths that can appear in URLs.
2. Store only the origin, normalized route, or route template if analysis does not require the full URL.
3. Do not enable `report-sample` unless source samples are genuinely needed for investigation and data exposure risks have been evaluated.
4. Scrub or truncate `blockedURL`, `sourceFile`, `referrer`, and free-form fields before storing.
5. Enforce retention periods, access controls, and deletion workflows for reports; avoid letting the entire operations team view raw data unnecessarily.
6. Do not log full reports into default application logs, since logs are often replicated across many systems and kept for long periods.

If an endpoint serves multiple websites, clearly define which origins are allowed to submit and how tenant data is separated. Origin allowlists help reduce junk reports but do not turn reports into authenticated data. The system must still handle clients spoofing origins or sending invalid payloads.

## Analyzing reports and avoiding false alerts

A high volume of reports does not necessarily mean an attack is underway. CSP Report-Only can generate many reports because the policy is still being tested. Browser extensions, add-ons, or third-party scripts can trigger behavior outside typical user flows. Some browsers also resend reports when connectivity recovers or batch multiple events.

When analyzing, group by useful dimensions:

- `type` and directive, such as `csp-violation` with `script-src-elem`.
- Document origin or normalized route.
- Blocked resource origin, after stripping sensitive paths/queries.
- Application version, policy version, and rollout stage.
- Browser family or version at sufficient granularity for compatibility analysis.
- Time window, frequency, and estimated affected client count.

Do not count every report as an independent incident. Deduplicate by combining type, directive, origin, route template, and time window. When alerting, correlate reports with server logs, deployment changes, and other evidence. A forged report can pollute dashboards or trigger false alerts, so never automatically lock accounts or block users based solely on an unverified report.

## Reporting API rollout workflow

A practical rollout can follow these steps:

1. **Choose signals:** identify which report types to track, such as CSP violations and deprecations; avoid collecting everything without a clear purpose.
2. **Design the endpoint:** define the URL, endpoint group, request limits, schema, storage location, access controls, and retention period.
3. **Enable observation mode:** configure `Reporting-Endpoints` and a Report-Only policy for a subset of users or staging environment.
4. **Verify data:** confirm reports arrive at the right endpoint, batches parse properly, sensitive fields are truncated, and malformed reports are rejected.
5. **Analyze:** classify legitimate violations, misconfigurations, extensions or third-party scripts, and signals warranting investigation.
6. **Tune policy:** adjust allowlists or application code based on evidence; do not add broad sources just to clear the dashboard.
7. **Enforce in phases:** promote the verified policy to enforced CSP, continue monitoring reports, and maintain a rollback plan.
8. **Operate:** monitor endpoint health, dropped report rate, storage volume, retention, and browser support changes.

## Testing in development environments

To verify the reporting flow, use a test page and a team-controlled endpoint. Never deploy a relaxed policy on a production website just for testing.

**Check headers:** open DevTools, select the HTML document request, and inspect response headers. Verify `Reporting-Endpoints` and CSP have the correct group name, URL, and `report-to` directive.

**Trigger a controlled violation:** in a test environment, configure CSP Report-Only allowing scripts only from the test origin. Then reference a harmless test script on another team-managed origin. Because the policy is in Report-Only mode, the browser does not block the script under that policy but can generate a report. When testing an enforced policy, use a harmless test resource and confirm the browser blocks out-of-allowlist resources.

**Test ReportingObserver:** create an observer with `buffered: true`, logging `report.type` and selected fields. Verify code uses feature detection and does not break the application when the browser lacks API support.

**Test the endpoint:** observe POST requests, content types, batches, and response statuses. Also send malformed JSON payloads, oversized batches, wrong field types, and URLs outside allowed origins to verify the endpoint safely rejects or discards them. Perform these tests against the test endpoint.

**Test privacy:** create a test URL with a mock sensitive query string, then verify the storage pipeline strips the query and fragment. Never use real tokens or personal data for testing.

**Test reliability:** disconnect the network or close the browser right after triggering an event, then observe that reports may be delayed or never arrive. This verifies dashboards do not assume absolute completeness of the reporting channel.

## Review checklist

- [ ] Report types to collect and corresponding browser support have been identified.
- [ ] `Reporting-Endpoints` declares the correct group name and report-receiving URL.
- [ ] CSP uses `report-to` properly; compatibility fallback exists for target browsers if needed.
- [ ] Report-Only is used for observation before switching the policy to enforce.
- [ ] `ReportingObserver` uses feature detection and observes only needed report types.
- [ ] Endpoint handles batches, content type, schema, body size, and rate limiting.
- [ ] Report data is treated as untrusted input that can be spoofed.
- [ ] URLs, query strings, source samples, and user information are minimized before storage.
- [ ] Pipeline does not fetch URLs from reports and does not render raw data as HTML.
- [ ] Retention policy, access controls, and per-tenant data handling are in place.
- [ ] Dashboards distinguish observational telemetry from verified security evidence.
- [ ] Tested on target browsers, including endpoint failures and browsers lacking API support.

## Self-check questions

1. How does the Reporting API differ from `window.onerror` and `unhandledrejection` in purpose and report sources?
2. Which directive links `Reporting-Endpoints` to CSP? What role does `report-uri` still play during compatibility transitions?
3. Why is CSP Report-Only useful before switching to an enforced policy?
4. Why must a report-receiving endpoint treat payloads as untrusted data even when sent by a browser?
5. Which fields in a CSP report can expose sensitive data, and how can they be minimized?
6. Why should receiving zero reports not be treated as conclusive proof that no violations exist?

The Reporting API helps development teams observe how browsers enforce policies and handle web features in real environments. Its value depends on proper configuration, abuse-resistant endpoints, minimized data, and interpreting reports while accounting for browser limitations. Use reports to spot issues and identify where to investigate; actual security enforcement still comes from CSP, Permissions Policy, isolation mechanisms, and proper application design.
