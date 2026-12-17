# Monitoring Violations to Detect Regressions

Content Security Policy (CSP) is a browser-side defensive layer that restricts the sources and ways resources are allowed to load or execute on a page. When the policy blocks an inappropriate script, style, frame, connection, or resource, the browser can send a CSP violation report to a configured endpoint. Monitoring these reports helps teams detect unexpected changes after a release: a new bundle requiring an unapproved source, a missing nonce, a relaxed policy, or a third-party integration beginning to load resources from another host.

A CSP report is an observational signal, not proof that the application is under attack or definitely has a bug. A report may originate from recently changed legitimate code, browser extensions, third-party integrations, stale open tabs, a Report-Only policy, or malicious requests blocked by the browser. Reports must be evaluated in the context of route, release version, directive, enforcement mode, and resource source to distinguish regressions from normal activity.

Within the input/output security module, collecting CSP violations is also an untrusted-data handling problem. Report contents are sent by browsers over the network; URLs, referrers, blocked URIs, user agents, and original policies can contain sensitive data or user-controlled values. The collector must validate structure, bound resources, normalize data, and avoid reflecting raw contents into logs or dashboards.

## 1. What Do CSP Violations Tell Us?

When a page is served with CSP, the browser compares resource loading or execution behavior against the policy's directives. If an action violates the policy, the browser can raise a violation event and send a report if a reporting endpoint is configured.

For example, the policy permits same-origin scripts, yet a page attempts to load a script from another host:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; report-uri /_reports/csp
~~~

If the page requests a script from a disallowed host, the browser blocks loading that script under the enforcing policy and may send a report to the endpoint. In Report-Only mode, the browser logs the violating behavior without blocking it under that Report-Only policy.

Distinguish the two modes:

| Mode | Header | Behavior | Report Meaning |
|---|---|---|---|
| Enforce | **Content-Security-Policy** | Browser applies the policy and blocks violating behavior | Indicates an action was blocked by an enforced policy |
| Report-Only | **Content-Security-Policy-Report-Only** | Browser observes the policy without blocking under it | Indicates behavior that would violate the policy if enforced |

A response may carry an enforcing policy and a Report-Only policy simultaneously. Each policy can generate its own reports, so the collector or analytics pipeline must distinguish policy source and disposition. Never sum all reports into a single number and label it as blocked requests.

Violation reports typically provide information such as:

- Effective directive, e.g., **script-src**, **style-src**, **img-src**, **connect-src**, **frame-src**, or **default-src**.
- URI of the document, blocked resource, or source triggering the violation.
- Processing mode, such as enforce or report.
- HTTP status of the document and location details such as file, line, or column if provided by the browser.
- Original policy or a snippet of script/style sample if the policy requests sample reporting and the browser supports it.

Fields and property names depend on report format and browser. Reports may omit fields, truncate values, or not be sent at all. Treat the schema as variable data and handle optional fields safely.

## 2. Configuring Reporting Endpoints

Two mechanisms are commonly used:

- **Reporting API with `report-to`:** declare an endpoint group in the **Reporting-Endpoints** header, then reference that group via the **report-to** directive in CSP.
- **`report-uri`:** an older mechanism, still useful as a compatibility path for browsers that do not yet fully support the Reporting API.

Configuration example:

~~~http
Reporting-Endpoints: csp="https://reports.example.net/csp"
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self' 'nonce-{RANDOM_PER_RESPONSE}'; object-src 'none'; base-uri 'self'; report-to csp; report-uri /_reports/csp
~~~

The nonce value in the example is solely a placeholder. The application must generate an unpredictable random nonce per HTML response and use that same nonce in the policy and authorized script/style tags. Never reuse static nonces across requests or write secret nonces to logs.

If older browsers are supported, retain **report-uri** as a fallback during the transition period. Which mechanism a browser uses depends on support levels; do not assume all browsers send the same format or report every violation. Deploy the endpoint before enabling a Report-Only policy or an enforcing policy with reporting.

The endpoint may reside on the same origin or on a separate telemetry collection service. When choosing where to host it, consider:

- Reachability from users' browsers and relevant network/CORS policies.
- Traffic spikes during releases or when a policy triggers many violations.
- Request body limits, rate limiting, abuse protection, and batch handling capacity.
- Access controls, encryption in transit, retention duration, and data storage location.
- Separating the collector from business APIs so a large report surge does not degrade critical requests.

A CSP report endpoint is a public endpoint to which browsers need to send data; it should not require user login session cookies or application tokens. Because reports can be forged or sent directly by other clients, never use them to trigger business actions, lock accounts, modify policies, or prove that a specific user performed a particular action.

## 3. Understanding the Two Common Report Formats

### Legacy CSP Report

With **report-uri**, browsers typically send JSON containing a **csp-report** object. Common field names include:

~~~json
{
  "csp-report": {
    "document-uri": "https://app.example.com/account",
    "referrer": "https://app.example.com/",
    "violated-directive": "script-src-elem",
    "effective-directive": "script-src-elem",
    "original-policy": "default-src 'self'; script-src 'self'; object-src 'none'",
    "blocked-uri": "https://cdn.other.example/widget.js",
    "disposition": "report",
    "status-code": 200,
    "source-file": "https://app.example.com/assets/account.js",
    "line-number": 42,
    "column-number": 9
  }
}
~~~

Properties can vary across browser versions. Fields such as **referrer**, **source-file**, or **blocked-uri** may be absent, truncated, or contain only the origin instead of the full URL. **violated-directive** may reflect the directive in the policy, while **effective-directive** indicates the directive actually applied to that behavior; when both exist, preserve both in normalized data for investigation.

### Reporting API Report

With **report-to**, browsers may send a batch of reports in the Reporting API format. The payload is typically an array of reports, each having a type such as **csp-violation**, alongside properties like **age**, **url**, **user_agent**, and a **body** object. Inside `body`, camelCase fields such as **documentURL**, **blockedURL**, **effectiveDirective**, **originalPolicy**, **sourceFile**, **disposition**, or **statusCode** may appear.

~~~json
[
  {
    "type": "csp-violation",
    "age": 120,
    "url": "https://app.example.com/account",
    "user_agent": "Example browser",
    "body": {
      "documentURL": "https://app.example.com/account",
      "blockedURL": "https://cdn.other.example/widget.js",
      "effectiveDirective": "script-src-elem",
      "originalPolicy": "default-src 'self'; script-src 'self'; object-src 'none'",
      "disposition": "report",
      "statusCode": 200
    }
  }
]
~~~

This is an abbreviated example to illustrate structure; not all browsers send all properties above. The collector should inspect `type`, validate data types, and map both formats into a single internal model. Never assume the body is always a single object or that every request holds only one report.

## 4. Building a Controlled Collection Pipeline

A basic pipeline can be structured as follows:

~~~mermaid
flowchart TD
    A[Browser detects CSP violation] --> B[Reporting API or report-uri]
    B --> C[Public collector]
    C --> D[Size and rate limits]
    D --> E[Content type and schema validation]
    E --> F[Normalize URL, directive, and disposition]
    F --> G[Strip or redact sensitive data]
    G --> H[Queue / telemetry store]
    H --> I[Aggregate by route, release, directive]
    I --> J[Dashboard and regression alerts]
    J --> K[Investigate policy or application changes]
~~~

The collector needs these protective layers:

1. **Input limits:** bound body size, number of reports per batch, string lengths, and parse time. Reject or truncate oversized batches under explicit rules; do not allow large payloads to consume unbounded memory.
2. **Format validation:** verify supported content types, valid JSON, top-level structure, report type, and field types. Do not trust that a request came from a real browser simply because it matches a browser schema.
3. **Schema normalization:** map legacy and Reporting API field names into a unified internal structure. Leave missing values missing; do not fabricate dummy data to fill fields.
4. **Filtering and data minimization:** strip query strings, fragments, credentials, and unnecessary URL parts; do not store raw policies, script samples, or full referrers without clear justification.
5. **Rate limiting and deduplication:** apply per-IP/edge quotas and global limits. Aggregate identical reports within a time window to reduce noise, while retaining observation counts and first/last-seen timestamps.
6. **Decoupling ingestion from analysis:** push normalized events into a queue or telemetry store. Dashboards and alerts read aggregated data rather than directly processing public request bodies.
7. **Collector monitoring:** track parse error rates, rate-limited requests, queue backlog, dropped events, and processing latency. A pipeline dropping reports can make a dashboard appear falsely quiet.

Reports can be resent, delayed, or lost due to browsers, networks, privacy policies, or platform limits. Report counts are therefore trend indicators rather than exact violation counts.

## 5. Normalizing Events for Regression Analysis

Define a small, stable internal event model. For example:

| Normalized Field | Possible Sources | Rule |
|---|---|---|
| **received_at** | Collector receipt timestamp | Recorded by the server; never trust client-claimed timestamps |
| **document_origin** | `document-uri` or `documentURL` | Parse URL, keep only scheme/host/port if needed; strip query and fragment |
| **route_key** | Normalized document URL | Map to a known route template or path group; do not retain paths containing personal IDs |
| **effective_directive** | `effective-directive` or `effectiveDirective` | Normalize directive name; store `unknown` if unrecognized |
| **violated_directive** | `violated-directive` or equivalent | Keep separately if present; do not conflate with effective directive |
| **blocked_origin** | `blocked-uri` or `blockedURL` | Keep only origin or classify `inline`/`eval`/`data`/`blob`/`other`; strip query and fragment |
| **source_origin** | `source-file` or `sourceFile` | Parse and keep only origin when needed |
| **disposition** | `disposition` | Normalize to `enforce`, `report`, or `unknown` |
| **http_status** | `status-code` or `statusCode` | Accept only integers within valid range |
| **browser_family** | Classified user agent | Use browser family/version at needed granularity; avoid storing full UA strings |
| **release_id** | Release context from deployment system | Attached server-side per route/host/deployment, never taken from report body |
| **policy_id** | Application-managed policy version | Attached per deployed configuration; do not trust `original-policy` from reports |

Never use raw URLs, script samples, full user agents, nonces, or policy strings as metric labels. These values have high cardinality, may contain secrets, and make telemetry systems expensive. Maintain a normalized fingerprint, such as the tuple of route key, effective directive, blocked origin, disposition, and release ID.

**blocked_origin** can be grouped into categories for investigation:

- **self:** same origin as the document.
- **known-third-party:** host approved and listed in the integration catalog.
- **unknown-third-party:** host not recorded in the inventory.
- **inline:** inline behavior blocked by policy.
- **eval:** eval-style execution blocked by policy.
- **data/blob:** `data:` or `blob:` source.
- **browser-extension:** extension source if the browser provides sufficient indicators.
- **opaque-or-missing:** insufficient data to classify.

Do not automatically discard all reports from extensions or third parties. Label them separately and examine by route, browser, and frequency; an extension may create noise, yet a new third-party source may represent a genuine regression.

## 6. Distinguishing Regressions from Noise

A regression typically correlates with a change in code, resources, configuration, or policy. For example:

- After releasing a new bundle, **script-src** shows violations from a CDN missing from the inventory.
- A new template fails to attach nonces properly, causing legitimate inline scripts to be blocked.
- The build pipeline changes asset names or static hosts, yet the CSP allowlist was not updated.
- A third-party widget adds a new iframe or connection, triggering **frame-src** or **connect-src** violations.
- A policy change drops a specific directive and falls back to **default-src**, causing unexpected behavior.
- Stale pages still open in browsers after deployment send reports based on the previous version's policy.

Common noise signals:

- Browser extensions injecting scripts or styles into the page.
- Ad-blocking plugins or privacy tools altering requests.
- A third-party integration behaving inconsistently across browsers or regions.
- Resent reports, duplicate batches, or crawlers opening pages in environments unlike real users.
- Report-Only logging behaviors that the current enforcing policy still permits.
- Old pages, sleeping tabs, or service workers persisting after a deployment has changed.

The investigation workflow should follow a clear order:

1. Check **disposition** and policy ID: was the violation blocked by enforcement or merely logged under Report-Only?
2. Check **effective directive**: which directive actually applied and which source was blocked?
3. Group by **route_key**, browser family, and release ID: on which route or version did the issue begin?
4. Inspect recent changes in policy, HTML templates, bundlers, asset hosts, and third-party integrations.
5. Compare against the approved source inventory and prior reports with the same fingerprint.
6. Reproduce on a clean browser without extensions using the exact application version and policy.
7. Decide whether to fix code, adjust policy under review, update inventory, or classify as justified noise.

Never add a host to the allowlist just to turn a dashboard green. Before expanding a policy, verify ownership, necessity, trustworthiness, and the exact resource scope required. If a regression stems from inline scripts, prefer appropriate nonces or hashes rather than adding **unsafe-inline**. If reports come from unknown sources, keep them blocked in the enforcing policy and investigate instead of automatically permitting them.

## 7. Dashboards and Baseline-Based Alerting

Dashboards should answer operational questions rather than merely displaying total report counts.

Useful views:

| View | Question to Answer |
|---|---|
| Enforce vs. Report-Only | How many violations were blocked vs. pre-enforce warnings? |
| By release ID | Which release introduced the regression? |
| By route key | Which page or endpoint group experienced the change? |
| By effective directive | Is the issue in scripts, styles, frames, images, or connections? |
| By blocked origin class | Did self, third-party, inline, extension, or unknown sources increase? |
| By browser family | Does the issue occur only on a specific browser or version? |
| Over time | Is this a brief spike, duplicate reports, or a sustained trend? |
| Collector health | Are reports being dropped, parse errors rising, or backlogs growing? |

Use baselines from recent stable releases to detect changes. Signals that can trigger alerts include:

- A new fingerprint appearing on a critical route after deployment.
- Enforce violations rising significantly over baseline within the same route/browser group.
- An unapproved blocked origin beginning to appear.
- Anomalous changes in sensitive directives such as **script-src** or **object-src**.
- Report-Only counts surging ahead of transitioning a policy to enforce.
- Collector parse failure rates, dropped events, or backlogs exceeding operational thresholds.

Thresholds must be calibrated to each service's traffic and criticality; no single number fits all applications. Use both rates per eligible page view/request and new fingerprint counts rather than raw totals alone. A low-traffic route can exhibit a highly significant new violation despite a small total count.

Annotate charts with deployment events to compare before and after releases. Alerts can be windowed to require a sustained rise or appearance across multiple user sessions to cut false positives. For new sources or execution-impacting violations, notify route and policy owners promptly.

Do not turn each individual report into its own alert. Aggregate by fingerprint and time, cap open alerts, and link to dashboard queries. Otherwise, a misconfiguration generating thousands of reports will desensitize operations teams to alerts.

## 8. Example Report-Normalizing Collector

The snippet below illustrates a simple Node.js collector. It accepts both legacy objects and Reporting API batches, extracts only needed fields, caps report counts, and avoids echoing raw input.

~~~javascript
const MAX_BODY_BYTES = 64 * 1024;
const MAX_BATCH_ITEMS = 50;

function safeOrigin(raw) {
  if (typeof raw !== "string" || raw.length > 2048) return null;

  try {
    const url = new URL(raw);
    if (!["http:", "https:"].includes(url.protocol)) return null;
    return url.origin;
  } catch {
    return null;
  }
}

function safeDirective(value) {
  if (typeof value !== "string" || value.length > 80) return "unknown";
  return /^[a-z][a-z0-9-]*$/i.test(value) ? value.toLowerCase() : "unknown";
}

function normalizeReport(item, receivedAt, releaseContext) {
  const legacy = item && item["csp-report"];
  const body = legacy || (item && item.body) || {};
  const documentUrl = legacy
    ? body["document-uri"]
    : body.documentURL || (item && item.url);
  const blockedUrl = legacy
    ? body["blocked-uri"]
    : body.blockedURL;
  const directive = legacy
    ? body["effective-directive"] || body["violated-directive"]
    : body.effectiveDirective;
  const disposition = body.disposition;

  return {
    receivedAt,
    documentOrigin: safeOrigin(documentUrl),
    blockedOrigin: safeOrigin(blockedUrl),
    effectiveDirective: safeDirective(directive),
    disposition: disposition === "enforce" || disposition === "report"
      ? disposition
      : "unknown",
    releaseId: releaseContext.releaseId,
    policyId: releaseContext.policyId
  };
}

async function handleCspReports(req, res) {
  const raw = await readBodyWithLimit(req, MAX_BODY_BYTES);
  let parsed;

  try {
    parsed = JSON.parse(raw);
  } catch {
    return res.status(400).json({ code: "INVALID_REPORT" });
  }

  const isLegacy = parsed && typeof parsed === "object" && parsed["csp-report"];
  const isBatch = Array.isArray(parsed);

  if (!isLegacy && !isBatch) {
    return res.status(400).json({ code: "INVALID_REPORT" });
  }

  const items = isLegacy ? [parsed] : parsed;
  if (items.length > MAX_BATCH_ITEMS) {
    return res.status(413).json({ code: "REPORT_BATCH_TOO_LARGE" });
  }

  const events = items
    .filter((item) => isLegacy || item?.type === "csp-violation")
    .map((item) => normalizeReport(item, new Date().toISOString(), req.releaseContext));

  await telemetryQueue.publishBatch(events);
  return res.status(204).end();
}
~~~

This is an illustrative skeleton, not production-ready middleware as-is. **readBodyWithLimit** must genuinely enforce the byte limit while reading the stream, rather than buffering the entire body before checking. **releaseContext** must be attached server-side based on host/deployment, never taken from the JSON report. A production collector also needs content-type validation, queue error handling, rate limiting, timeouts, empty-batch checks, detailed schema checks, and safe logging.

The example also intentionally retains only the origin rather than the full URL. If routes are needed for investigation, map the document URL to a route template from the application inventory, strip query strings and fragments, and store the route key. Do not store **originalPolicy**, **script-sample**, full referrers, or full user agents unless a clear need is established.

## 9. Protecting Privacy and Telemetry Data

CSP reports can contain more data than necessary for detecting regressions:

- **document-uri/documentURL:** may contain query strings, identifiers, or sensitive parameters.
- **blocked-uri/blockedURL:** may contain paths or queries of third-party services.
- **referrer:** may disclose the previous page and URL data.
- **source-file/sourceFile:** may reveal internal directory paths or filenames.
- **original-policy/originalPolicy:** may contain nonces or configuration details.
- **script-sample/sample:** may contain code snippets or sensitive data inside inline scripts/styles.
- **user_agent:** may enable device fingerprinting when combined with other attributes.

Recommended protections:

1. Collect the minimum fields needed to analyze directive, blocked source, route, and release.
2. Parse URLs with a library, retaining only origin or route template; strip userinfo, queries, fragments, and path segments containing identifiers.
3. Do not enable **report-sample** unless there is a specific investigative need, privacy review, and restricted access.
4. Do not write policy strings, nonces, script samples, or raw bodies into application logs.
5. Limit retention of detailed data; retain aggregated metrics longer if needed for trend tracking.
6. Restrict access to dashboards and telemetry stores; mask sensitive data in support tools and exports.
7. Do not use URLs, user agents, nonces, or sample contents as metric labels or high-cardinality partition keys.
8. Document collection purpose, data owner, retention period, and deletion procedures.

Reports sent to the collector are untrusted input. Never display raw report values in HTML dashboards; use context-aware output encoding, bound string lengths, and escape control characters when logging. The collector should also avoid returning parser errors or received content in responses, since reporting endpoints do not need to reflect data to function.

## 10. Testing and Operations During Policy Releases

Both CSP policies and the report pipeline must be tested before broad rollout.

**Policy and application tests:**

- Verify HTML responses carry the expected CSP header, policy ID, and fresh per-response nonce.
- Confirm legitimate scripts/styles load or execute while disallowed sources are blocked in enforce mode.
- Run Report-Only across representative routes and browsers before enabling enforcement for a new policy.
- Test both specific directives and fallbacks, such as **script-src-elem**, **script-src-attr**, and **default-src**.
- Test changes to bundlers, asset hosts, iframes, workers, WebSocket/API endpoints, and third-party integrations.
- Test the endpoint with legacy reports and Reporting API batches; test malformed bodies, oversized batches, and reports with missing fields.
- Test duplicate reports, reports without URLs, `inline`/`eval`/`data`/`blob` blocked URIs, and values containing control characters.
- Verify dashboards do not render HTML from reports and logs do not store query strings, tokens, or sensitive samples.

**Recommended rollout workflow:**

1. Author the new policy and attach a policy ID/version in the release system.
2. Enable Report-Only at an appropriate scope and collect baselines by route and browser.
3. Investigate new fingerprints; separate application bugs, approved integrations, and client-environment noise.
4. Fix code or policy with justification, then re-run automated and browser tests.
5. Transition to enforce by route group or traffic percentage if the architecture permits.
6. Monitor blocked violations, collector errors, and application metrics after enforcement.
7. Retain the ability to roll back the policy to a known-safe version if a regression impacts users.

Do not purge all reports after each release. Keep baselines and release history to recognize recurring regressions. When a policy is intentionally changed, record the rationale, owner, added/removed sources, and effective date so dashboards can explain the shift.

## 11. Checklist for Detecting Regressions via CSP Reports

- [ ] Policy has a configured reporting endpoint and the collector was verified before enabling the policy.
- [ ] Enforce and Report-Only are clearly separated in data, dashboards, and alerts.
- [ ] Collector handles both legacy CSP reports and Reporting API batches, validates schemas, and bounds sizes.
- [ ] Reports are normalized by route, effective directive, blocked origin, disposition, and release.
- [ ] Query strings, fragments, nonces, raw policies, script samples, and sensitive data are stripped or protected.
- [ ] Duplicate reports are aggregated; forged reports cannot trigger business actions.
- [ ] Dashboards maintain stable baselines and filter by release, route, browser, and directive.
- [ ] Alerts trigger on new fingerprints, baseline spikes, and impact; individual reports do not alert.
- [ ] Processes exist to investigate extensions, third parties, stale tabs, and noise sources.
- [ ] Allowlists are never expanded merely to clear violations; every policy change has an owner and rationale.
- [ ] Collector is monitored for parse errors, rate limits, queue backlogs, and dropped events.
- [ ] Regression tests cover policies, nonces, asset hosts, iframes, workers, and connection endpoints.

CSP violation monitoring is effective when each report is treated as a contextual signal: which directive was violated, which page triggered it, which source was blocked, whether the policy was enforcing or report-only, and which release change relates to it. By normalizing and safeguarding report data properly, teams can detect regressions early, keep CSP strict, and avoid turning telemetry systems into storage or distribution channels for untrusted data.
