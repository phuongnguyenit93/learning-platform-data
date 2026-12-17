# Report-Only Before Enforcement

Content Security Policy (CSP) restricts the sources and behaviors a browser is permitted to use on a page, such as scripts, styles, images, network connections, frames, and plugins. An overly strict policy can break legitimate functionality; an overly broad policy diminishes protection against XSS and unintended resource loading. Therefore, before enabling a policy in blocking mode, engineering teams should deploy `Content-Security-Policy-Report-Only` to observe violations in a real environment.

Report-Only lets the browser evaluate the policy and send reports when content violates it, without blocking resources or actions solely due to that Report-Only policy. This is an evidence-gathering phase to tune the policy, distinguish legitimate sources from unexpected content, and reduce risk when switching to enforcement. Report-Only is not an actively blocking protective layer against XSS; if no enforcing CSP is present, resource loading still proceeds according to other browser rules.

## 1. Distinguishing Report-Only and Enforce

CSP has two main response headers:

| Header | Behavior |
|---|---|
| `Content-Security-Policy` | Enforced policy; the browser blocks violating behavior/resources and may send reports if reporting is configured in the policy |
| `Content-Security-Policy-Report-Only` | Policy is only evaluated and reported; violating behavior/resources are not blocked by this policy |

Example response:

~~~http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; report-uri https://app.example.com/csp-report
~~~

If the page loads a script from another origin, the browser can send a Report-Only policy violation report, yet that script will still load unless another enforcing policy blocks it.

If a response carries both an enforcing CSP and a Report-Only CSP, the two policies are evaluated independently. The enforcing policy still blocks per its rules; Report-Only adds visibility for the policy being tested. Report-Only never relaxes, overrides, or weakens an existing enforcing policy.

Multiple enforcing CSP headers can be sent; enforcing policies apply simultaneously and combine toward greater restriction. Adding a new policy does not open permissions that an earlier policy already blocked. When testing a new policy, be sure you understand existing headers and the deployment order across CDN, reverse proxy, and application.

## 2. Why Deploy Report-Only First?

A CSP drafted in a development environment may miss resource sources that only appear in production. Real pages may load analytics scripts, fonts, CDN images, APIs, payment widgets, maps, or partner content.

Report-Only helps:

- Observe existing resources and behaviors that would violate the proposed policy.
- Detect inline scripts/styles that still rely on `unsafe-inline` or lack a nonce/hash.
- Identify third-party integrations needing allowlisting, replacement, or removal.
- Discover differences across routes, tenants, page types, and frontend versions.
- Assess impact before blocking legitimate user resources.
- Monitor regressions when deploying code or changing CDN/configuration.

A report alone does not tell you whether a violation is a security bug or legitimate functionality. For example, a reported script could be approved analytics, a leftover inline snippet, a browser extension, or an XSS payload. Cross-reference with source code, network requests, releases, and business flows before modifying the policy.

## 3. Specifying Report Destinations

CSP can send reports via two common mechanisms:

- `report-to`: uses the Reporting API and an endpoint group declared via the `Reporting-Endpoints` response header.
- `report-uri`: an older CSP reporting mechanism, still useful as a fallback for browsers that do not yet fully support `report-to`.

Example response headers:

~~~http
Reporting-Endpoints: csp="https://reports.example.com/csp"
Content-Security-Policy-Report-Only: default-src 'self'; object-src 'none'; base-uri 'self'; report-to csp; report-uri https://app.example.com/csp-report
~~~

The group name `csp` in `report-to csp` must match the name declared in `Reporting-Endpoints`. When supporting multiple browser generations, both `report-to` and `report-uri` can be configured; test target browsers to confirm which mechanism actually sends reports.

The report-receiving endpoint should use HTTPS, enforce size limits, and tolerate traffic bursts. Reports are sent automatically by browsers, so you cannot assume requests carry an application session cookie. Design a dedicated ingestion endpoint that does not require standard web session authentication.

Do not use a `<meta http-equiv>` tag to enable `Content-Security-Policy-Report-Only`. Report-Only must be sent via an HTTP response header. CSP in meta tags also does not support all directives; for policies requiring framing controls or reporting, configure headers at the server/CDN.

## 4. Example Report-Only Configuration with Nonce

A trial policy should reflect the protective posture the team intends to enforce later. The example below allows same-origin resources, a specific API, and inline scripts/styles with a per-response nonce:

~~~js
import { randomBytes } from 'node:crypto';

app.use((req, res, next) => {
  const nonce = randomBytes(16).toString('base64');
  res.locals.cspNonce = nonce;

  res.setHeader(
    'Reporting-Endpoints',
    'csp="https://reports.example.com/csp"'
  );

  const policy = [
    "default-src 'self'",
    `script-src 'self' 'nonce-${nonce}'`,
    `style-src 'self' 'nonce-${nonce}'`,
    "img-src 'self' data:",
    "font-src 'self'",
    "connect-src 'self' https://api.example.com",
    "object-src 'none'",
    "base-uri 'self'",
    "frame-ancestors 'none'",
    "report-to csp",
    "report-uri https://app.example.com/csp-report"
  ].join('; ');

  res.setHeader('Content-Security-Policy-Report-Only', policy);
  next();
});
~~~

In templates, attach the nonce only to application-controlled inline scripts/styles:

~~~html
<script nonce="{{ cspNonce }}">
  initializePage();
</script>
~~~

The nonce must be generated by a cryptographic random number generator, be sufficiently unpredictable, and be unique per response. Do not take nonces from query parameters, client-set cookies, or static configuration. Templates must properly escape attributes; server-generated Base64 values use a safe character set. A nonce applies to the corresponding inline `<script>` or `<style>` element; it does not automatically permit `style="..."` attributes. For style attributes, prefer application-controlled CSS classes or an appropriate separate policy.

This example is a starting policy for observation, not a complete allowlist for every application. Add only origins the application genuinely needs. `data:` in `img-src` should be kept only if features require data URL images; otherwise remove it. Do not add `'unsafe-inline'`, `'unsafe-eval'`, or wildcards just to make reports disappear.

If the response already has an enforcing CSP, the Report-Only header above simply tests the new policy in parallel. If no enforcing policy exists yet, the directives in the example do not block resource loading; they only generate reports.

## 5. Nonces, Hashes, and Handling Inline Code

Report-Only often surfaces existing inline scripts and styles. There are three ways to address them:

- **Nonce:** the server generates a new nonce per response and attaches the same value to `script-src`/`style-src` directives and legitimate inline elements.
- **Hash:** compute the hash of fixed inline content and declare the corresponding hash in CSP. Suitable for stable, reviewed inline snippets that rarely change.
- **Refactor to external files:** move inline logic into JavaScript/CSS files on the same origin or an approved source.

Do not use a static nonce across responses. When caching HTML, ensure the nonce in the header and body match while avoiding nonce reuse across users or responses. For CDN-cached HTML, consider edge nonce generation or avoid caching HTML containing static nonces.

Hashes must be computed over the exact bytes/content per CSP rules, not over a file that went through a different formatting step. Any whitespace or inline content change can cause a hash mismatch. Automatically updating hashes from user-controlled content defeats the protection.

Nonces/hashes are not a way to legitimize user-submitted scripts. Apply them only to reviewed, application-owned inline code. Untrusted content must be rendered as text or sanitized according to context.

## 6. Reading and Classifying Violation Reports

A report typically includes information about the violating page, directive, blocked URI, source location, and policy mode. Field names differ between the legacy CSP report format and the Reporting API; normalize them before analysis.

Commonly useful fields:

| Field | Meaning | Usage |
|---|---|---|
| `document-uri` / `documentURL` | URL of the document where the violation occurred | Group by route/page; strip sensitive queries before storing |
| `violated-directive` / `effectiveDirective` | Violated directive | Identify script, style, image, connect, frame, etc. |
| `blocked-uri` / `blockedURL` | Blocked/violating URI or source | Identify host or resource type; value may be truncated |
| `source-file` / `sourceFile` | Related source file if provided by the browser | Cross-reference bundle/release; may be absent |
| `line-number`, `column-number` | Approximate origin location | Assists investigation, not always exact |
| `disposition` | `report` or `enforce` | Distinguish report-only policies from enforcing policies |
| `status-code` | HTTP status of the document | Correlate route and response |

Not all browsers send every field. Some URIs may be truncated; line/column data might not be sufficient to pinpoint the exact code. Use reports as investigative signals rather than a complete log of all activity.

An example legacy CSP report payload might look like:

~~~json
{
  "csp-report": {
    "document-uri": "https://app.example.com/account",
    "violated-directive": "script-src-elem",
    "effective-directive": "script-src-elem",
    "blocked-uri": "https://cdn.example.net/widget.js",
    "disposition": "report",
    "status-code": 200
  }
}
~~~

The Reporting API uses a different envelope, typically containing `type`, `url`, `age`, and `body`; do not assume every report has a `csp-report` key. The ingestion parser must detect content type/format, validate schema, and normalize into an internal model.

## 7. Triaging Reports: Legitimate, Misconfiguration, or Attack Indicator

A triage process can categorize reports into groups:

1. **Undeclared legitimate source:** e.g., an API or CDN genuinely used by the product. Verify owner, hostname, scheme, and environment before adding the specific source.
2. **Application inline code:** identify the generating template or bundle; migrate to nonce/hash or external files instead of adding `'unsafe-inline'`.
3. **Third-party integration:** verify that the script is truly necessary, its source is controlled, and its directive scope is minimal. Prefer removal or sandboxing if risk is high.
4. **Extensions or browser tooling:** some reports come from browser extensions, DevTools, or the user's environment. Distinguish these from application-issued requests.
5. **Markup or script injection:** anomalous reports on unexpected routes, payloads, or locations may indicate an XSS attempt or untrusted data rendered improperly.
6. **Misconfigured or missing directive:** e.g., `connect-src` missing a needed API or `font-src` missing a valid CDN.

Do not automatically add `blocked-uri` to the allowlist. Attackers can craft reports containing arbitrary domains; if a system automatically grants permissions based on reports, the observation mechanism becomes a way to weaken CSP.

When a source must be added, confirm with the application owner and add it only to the appropriate directive. A host needed for images should not automatically be added to `script-src`; avoid subdomain wildcards when only a specific hostname is used.

## 8. Securing the Report Endpoint

The report endpoint receives data from browsers and can be called directly by non-browser clients. Treat payloads as untrusted input:

- Limit request body size, reports per request, and field lengths.
- Accept only supported content types/formats; parse JSON using a standard parser.
- Validate schemas and strip extra fields or unneeded data.
- Rate limit by IP, route, or appropriate signals; prevent report floods from exhausting storage.
- Do not require session cookies for automated report ingestion; do not treat reports as configuration-change commands.
- Do not perform DNS lookups, fetches, or open URLs from the report-supplied `blocked-uri`.
- Store with appropriate retention, access controls, and partitioning.
- Deduplicate by fingerprint to reduce noise while preserving counts and frequency.

Reports may contain URLs, filenames, internal routes, or information reflecting user data. Do not expose tokens, emails, sensitive query strings, or raw payloads in broadly accessible dashboards. Before storing, strip queries/fragments or apply policy-based redaction; retain only the minimum data needed for investigation.

When displaying reports in a dashboard, render fields as text, bound their length, and encode for the HTML context. Do not use `innerHTML` to render `blocked-uri`, `document-uri`, or other report data. Do not treat report contents as trustworthy just because they came from a browser.

## 9. Protecting Privacy and Avoiding Excessive Report Sampling

The `report-sample` directive can instruct browsers to include a snippet of relevant inline source in violation reports in supported cases. Samples may contain sensitive data, variable names, URLs, or content fragments that should not leave the browser.

Enable `report-sample` only for specific investigative needs after evaluating what data could be collected. Do not collect samples site-wide by default. Consider stripping query strings from URLs, limiting retention, and restricting read access to reports.

CSP reports are not audit logs with full user identities. Do not try to infer users solely from IP or URL. If correlation is needed, use a non-sensitive request ID and associate user details on the server side under a separate policy.

## 10. Phased Rollout

A practical rollout should define checkpoints and promotion criteria:

| Phase | Activity | Exit Criteria |
|---|---|---|
| 1. Inventory | List scripts, styles, APIs, images, fonts, frames, and third-party sources by route | Owners assigned for primary sources and features |
| 2. Baseline | Create a Report-Only policy close to the desired enforcing policy | Report endpoint receives reports and dashboard classifies them |
| 3. Observe | Collect across staging and representative production/canary user flows | Key routes, roles, tenants, and browsers covered |
| 4. Triage | Classify violations, fix inline code, and verify legitimate sources | No unexplained violations affecting critical functionality |
| 5. Enforce pilot | Enable CSP enforcement for a select group of routes or users | Monitor functional errors and reports over a sufficient period |
| 6. Expand | Gradually expand enforcement scope | No severe regressions; rollback plan ready |
| 7. Maintain | Monitor reports post-release and across dependency changes | Owners, alerts, and allowlist review process in place |

Do not switch to enforce solely because the report count is zero. The report endpoint may be broken, browsers may not be sending reports, users may not have traversed rare paths, or tests may not cover critical routes. Combine telemetry with automated browser tests, source inventories, and functional verification.

Nor do you need to wait until reports drop to absolute zero. Some reports from extensions or uncontrolled environments will continue appearing. What matters is classifying sources, understanding impact, and proving the policy does not break legitimate functionality.

## 11. Measuring Effectiveness and Setting Alert Thresholds

Monitor at least:

- Total reports over time and by directive.
- Number of documents/routes with violations.
- Number of unclassified hosts/sources.
- Rate of new reports after each release.
- Ratio of `report` vs. `enforce` disposition reports.
- Report endpoint error rate, latency, queue lag, and ingestion drops.
- Violations on login, payment, admin, and rich HTML routes.

Alerts should focus on anomalous changes, unapproved sources, or critical directives. Do not alert on every single report; excessive noise causes operations teams to ignore signals. Deduplicate by effective directive, blocked host, route, and release version while retaining counts to spot spikes.

Attach a release ID or build version server-side in telemetry if possible without exposing sensitive data. Comparing before and after deployments speeds up regression detection.

## 12. Transitioning from Report-Only to Enforce

Before enforcing:

1. Confirm the evaluated policy is the target policy, not a temporarily relaxed draft.
2. Verify every legitimate source has an owner and is scoped to the required directives.
3. Remove unnecessary inline scripts/styles or migrate them to nonces/hashes.
4. Confirm `object-src`, `base-uri`, `frame-ancestors`, `form-action`, and critical directives align with architecture.
5. Test routes, login, checkout, upload, rich text, iframes, and third-party flows.
6. Enable enforcement by canary/route, monitor errors, and retain configuration rollback capability.
7. Keep report telemetry after enforcement to observe violations that are actually blocked.

You can keep a second Report-Only policy to test a stricter policy while the current enforcing policy protects production. When doing so, clearly label which policy is blocking and which is observing; do not mix reports from the two goals.

After switching to enforcement, you can continue receiving reports from the enforcing policy via `report-to`/`report-uri`. `disposition` distinguishes reports originating from a report-only policy vs. an enforcing policy. Test actual browsers and formats because reporting capabilities differ.

## 13. Common Implementation Mistakes

| Incorrect Practice | Risk | Proper Handling |
|---|---|---|
| Thinking Report-Only blocks scripts | Creates false sense of security; violating content still runs | Use enforce for blocking policies; Report-Only is observation only |
| Switching to enforce immediately after adding the header | Can break uninventoried functionality | Observe, triage, and roll out in phases |
| Relying solely on zero report counts | Endpoint might be broken or traffic unrepresentative | Check ingestion, browser coverage, and functional tests |
| Adding every blocked host to the allowlist | Attackers can broaden policy via forged reports | Verify owner and source before modifying policy |
| Adding `'unsafe-inline'` to eliminate reports | Severely weakens XSS protection for scripts/styles | Use nonces, hashes, or refactor inline code |
| Using a static nonce | Attackers can reuse the nonce if they learn the value | Fresh random nonce per response |
| Omitting `Vary`/cache policy for dynamic responses | Headers or nonces can be mis-cached across responses | Design caching and nonces together |
| Configuring only `report-to` without checking support | Some browsers may not send reports as expected | Test browsers; consider `report-uri` fallback |
| Using a meta tag for Report-Only | Browsers do not apply Report-Only from meta tags | Send HTTP response headers |
| Storing raw reports indefinitely | Wastes storage and increases data exposure risk | Enforce limits, redaction, deduplication, and retention |

## 14. Testing Report-Only

Testing should verify both policy evaluation and report ingestion:

- Responses carry the correct `Content-Security-Policy-Report-Only` header on monitored routes.
- A resource violating the trial policy still loads if not blocked by another enforcing CSP.
- Browsers send reports to the configured endpoint; the endpoint receives the expected browser format.
- `report-to` group matches `Reporting-Endpoints`; `report-uri` fallback works on target browsers.
- When an enforcing CSP runs alongside, the resource is blocked by enforcement even though the Report-Only policy does not block.
- Report endpoint rejects oversized bodies, invalid JSON, overly long fields, and request floods.
- Dashboard renders reports as text, redacts URLs, and never executes report contents.
- Nonce changes across responses and matches between header and inline elements.
- Browser extensions/noise are categorized without automatically opening the allowlist.
- After the enforce pilot, critical functions continue working and reports reflect the expected `disposition`.

Use browser automation across real user flows and inspect both the network panel and server-side ingestion. Do not rely solely on `curl` to infer CORS/CSP browser behavior because HTTP CLI tools do not enforce CSP like a browser.

## 15. Implementation Checklist

- [ ] Define the target CSP policy and the routes/browsers to observe.
- [ ] Send `Content-Security-Policy-Report-Only` via HTTP response headers.
- [ ] Do not confuse Report-Only with enforce; check any existing enforcing CSP.
- [ ] Configure `Reporting-Endpoints` and `report-to` with matching groups; add `report-uri` fallback when needed.
- [ ] Ensure the report endpoint uses HTTPS and enforces body limits, schema validation, rate limits, and retention.
- [ ] Generate per-response random nonces or hashes for reviewed static inline code.
- [ ] Do not use wildcards, `'unsafe-inline'`, or `'unsafe-eval'` as default ways to silence reports.
- [ ] Collect representative traffic across key routes, roles, tenants, browsers, and business flows.
- [ ] Triage reports; verify ownership before adding any source to the allowlist.
- [ ] Redact URLs/queries and omit `report-sample` unless needed.
- [ ] Render reports as text; treat payloads as untrusted input and guard against report floods.
- [ ] Set metrics/alerts for new violations, ingestion failures, and per-release regressions.
- [ ] Roll out enforcement via canary after triage; retain a rollback plan and post-enforce telemetry.
- [ ] Test resource loading, nonces/hashes, report formats, caching, and browser behavior.

Report-Only is the phase for observing a CSP policy before enabling blocking. Send the policy via HTTP headers, configure controlled report destinations, collect representative traffic, and triage violations based on evidence. Transition to enforcement only once legitimate sources are understood, inline code is handled, the report pipeline works, and critical flows have been tested. Throughout the process, never treat reports as trusted data or automatically expand allowlists from what browsers report back.
