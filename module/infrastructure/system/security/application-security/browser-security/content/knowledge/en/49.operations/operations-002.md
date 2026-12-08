# Staged CSP deployment: from observation to enforcement

## Learning objectives

After this lesson, learners will be able to:

1. Inventory scripts, styles, frames, workers, API endpoints, and resources loaded by the application.
2. Design a Content Security Policy (CSP) aligned with the architecture and threat model.
3. Deploy `Content-Security-Policy-Report-Only` to observe behavior without breaking functionality.
4. Collect, triage, and remediate violation reports without leaking sensitive data.
5. Transition incrementally from broad allowlists to nonces/hashes and tighter policies.
6. Control third-party scripts, CDNs, analytics, tag managers, and inline content.
7. Roll out CSP by environment, route, user cohort, and traffic percentage.
8. Define criteria for transitioning from Report-Only to enforcement.
9. Monitor post-deployment errors, roll back safely, and maintain policies across releases.
10. Run regression tests using DevTools, automated tests, and CSP reports.

> **Context:** The Browser Security module analyzes security boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; while practicing XSS, CSRF, and clickjacking defenses using CSP, Trusted Types, and security headers. CSP is an allowlist-oriented defense layer: the browser only loads or executes resources permitted by the policy. Production deployment requires inventorying, observation, compatibility remediation, and controlled rollout so policies tighten without breaking legitimate functionality.

## 1. Why deploy CSP in stages?

Content Security Policy (CSP) allows the server to declare resource sources and certain behaviors that the browser is permitted to perform inside a document. CSP can reduce the impact of XSS by restricting inline scripts, external scripts, objects/plugins, frames, and network connections.

An overly broad policy such as:

    Content-Security-Policy: default-src * 'unsafe-inline' 'unsafe-eval' data: blob:

nearly eliminates many benefits of CSP. Conversely, abruptly enabling a strict policy on an application with many dependencies can break:

- Legitimate inline scripts or styles.
- Scripts rendered by frameworks or the server.
- Backend API endpoints.
- Fonts, images, media, and workers.
- Payment, login, or customer support iframes.
- CDN resources and tag managers.
- Upload, download, or preview flows.

Therefore, deploying CSP is an operational change. You must know what the application loads, which routes the policy affects, how reports are collected, who triages violations, and what criteria authorize moving to enforcement.

### Two primary modes

| Mode | Header | Behavior |
| --- | --- | --- |
| Report-Only | Content-Security-Policy-Report-Only | Browser reports violations but does not block resources for this policy |
| Enforce | Content-Security-Policy | Browser enforces the policy and blocks violating behavior |

Both headers can be deployed simultaneously: the enforced policy actively protects the application while the Report-Only policy observes a stricter policy for the next phase.

Report-Only is not a protective control replacing enforcement. It only provides visibility before turning on the real policy.

## 2. Deployment roadmap

A typical rollout consists of the following phases:

    Inventory
       |
       v
    Baseline and threat model
       |
       v
    Report-Only on staging
       |
       v
    Triage violations and fix legitimate sources
       |
       v
    Canary Report-Only on production
       |
       v
    Enforce baseline policy on canary
       |
       v
    Expand by route/traffic
       |
       v
    Monitor, test regressions, and tighten policy periodically

Do not advance phases merely because a fixed amount of time has passed. Advance only with evidence that the policy reflects legitimate dependencies, reports are of sufficient quality, and critical flows have been tested.

### Roles to involve

| Role | Responsibilities |
| --- | --- |
| Application developer | Inventory sources, remediate inline code and dependencies |
| Platform/DevOps | Configure response headers at the app, reverse proxy, or CDN |
| Security engineer | Design policy, threat model, and review exceptions |
| QA | Verify business flows and browser compatibility |
| SRE/Operations | Monitor error rates, report volume, and rollbacks |
| Privacy/Data protection | Review data in violation reports and retention |

## 3. Phase 0 — Scope definition and baseline

Before writing a policy, identify the applications, origins, and flows requiring protection.

### Inventory by route

List:

- Login, logout, and callback pages.
- Dashboard pages and SPA routes.
- Administration pages.
- Pages with forms, uploads, downloads, or previews.
- Pages embedding iframes or embedded by other websites.
- Payment, identity provider, or third-party widget pages.
- Error, maintenance, and static content pages.

One origin may serve multiple applications or multiple document types. Do not apply a single policy if routes have different trust boundaries.

### Resource inventory

For each route, record:

| Category | Examples to find |
| --- | --- |
| Script | External scripts, inline scripts, modules, dynamic imports |
| Style | Stylesheets, inline styles, style attributes, CSS-in-JS |
| Image | CDNs, data URLs, blob URLs, avatars |
| Font | Font CDNs and self-hosted fonts |
| Connect | Fetch, XHR, WebSocket, EventSource, beacons |
| Frame | Identity providers, payments, support widgets |
| Worker | Dedicated workers, shared workers, service workers |
| Media | Audio, video, and MediaSource |
| Object | PDF/object/embed if the application still uses them |
| Form | Form actions and redirects |
| Base URL | `base` tags and URL resolution |

### Collecting a baseline from the browser

1. Open each route on staging.
2. Open DevTools → Network.
3. Enable Preserve log.
4. Perform complete business workflows.
5. Filter by resource type and host.
6. Record redirects, dynamic requests, and resources that only appear after interaction.
7. Check Console for existing CSP errors.

Network logs only reflect flows executed during the test session. They do not replace code inventorying or testing rarely used features.

### Measuring functional error baseline

Record before deployment:

- JavaScript error rate.
- API error rate.
- Login/callback success rate.
- Payment, upload, and download errors.
- Iframe/widget errors.
- Frontend error rate by browser.
- Backend error rate and latency.

A baseline helps distinguish pre-existing errors from errors appearing after CSP is enabled.

## 4. Phase 1 — Designing a baseline policy

A policy must start from the application's actual requirements rather than copying a sample header directly into production.

### Commonly used directives

| Directive | Controls | Example |
| --- | --- | --- |
| default-src | Fallback for many resource types | default-src 'self' |
| script-src | Scripts and script execution sources | script-src 'self' |
| style-src | Stylesheets and certain style sources | style-src 'self' |
| img-src | Images | img-src 'self' data: |
| font-src | Fonts | font-src 'self' |
| connect-src | Fetch, XHR, WebSocket, EventSource, and beacons | connect-src 'self' |
| frame-src | Embedded document sources | frame-src 'self' |
| frame-ancestors | Who is allowed to embed the current document | frame-ancestors 'none' |
| object-src | object, embed, and plugin content | object-src 'none' |
| base-uri | Valid base URLs | base-uri 'self' |
| form-action | Where forms may be submitted | form-action 'self' |
| worker-src | Worker sources | worker-src 'self' |
| media-src | Audio and video | media-src 'self' |
| manifest-src | Web app manifests | manifest-src 'self' |
| upgrade-insecure-requests | Upgrades HTTP requests to HTTPS where supported | upgrade-insecure-requests |

### Directives without fallback from default-src

Do not assume `default-src 'self'` automatically governs every behavior. Directives such as `base-uri`, `form-action`, and `frame-ancestors` do not fall back to `default-src`. Declare these critical directives explicitly.

### Reference baseline policy

For a simple server-rendered application, a starting policy might look roughly like:

    Content-Security-Policy: default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'; frame-src 'self'; worker-src 'self'

This is only an example to begin inventorying. Real applications may need nonces/hashes, specific CDNs, API hosts, iframe providers, `blob:`, or route-specific policies.

### Do not broaden wildcards to silence reports

Never resolve violations by adding:

- `*` to every directive.
- `unsafe-inline` for scripts.
- `unsafe-eval` without evaluation.
- `data:` or `blob:` to `default-src`.
- CDN domains broader than necessary.

Every exception must have an owner, rationale, scope, review date, and removal plan if possible.

## 5. Phase 2 — Enabling Report-Only on staging

Report-Only lets you observe behaviors the proposed policy would block.

Example:

    Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; form-action 'self'; report-to csp-endpoint; report-uri /csp-report

`report-to` uses the Reporting API and a group name declared via the `Reporting-Endpoints` response header. `report-uri` is an older mechanism but remains useful as a fallback in browsers that still support it. Check target browsers and actual report formats.

### Declaring the reporting endpoint

Example response header:

    Reporting-Endpoints: csp-endpoint="https://reports.example.test/csp"

The report-receiving endpoint must:

- Accept only required HTTP methods and content types.
- Enforce body size limits and request rate limits.
- Not require user session cookies to accept reports.
- Never reflect reports into HTML or execute report contents.
- Redact query parameters/tokens and sensitive data before storage.
- Have clear retention and access controls.

### CSP reports may contain sensitive data

Reports can include `document-uri`, `blocked-uri`, `source-file`, line numbers, directives, and code samples depending on the browser/policy. URLs may carry query parameters containing emails, tokens, or identifiers. If the `report-sample` keyword is added to `script-src` or `style-src`, supporting browsers may include an inline code snippet in the report.

Do not enable `report-sample` broadly without a privacy assessment. Redact URL queries/fragments, avoid storing raw reports longer than necessary, and restrict who can view them.

### Testing the endpoint before rollout

1. Send test reports from staging.
2. Confirm the endpoint receives payloads.
3. Verify the parser supports the actual report formats sent by browsers.
4. Confirm reports are not stored as executable HTML.
5. Verify rate limiting and anti-spam controls.
6. Verify sensitive data is redacted.

## 6. Phase 3 — Triaging violation reports

Not every violation is XSS or an attack. Report-Only frequently surfaces legitimate dependencies missing from the policy.

### Cause categories

| Category | Indicators | Action |
| --- | --- | --- |
| Legitimate dependency | Scripts/styles from approved CDNs or providers | Verify owner and scope; prefer self-hosting or nonces/hashes |
| Legitimate inline code | Scripts generated by templates/frameworks | Move to external files, nonces, or hashes |
| Dynamic code | `eval`, `Function`, or string timers | Remove or replace with code/data APIs |
| Third-party widget | Iframes/scripts from vendors | Verify contract, origin, and necessity; sandbox where appropriate |
| Unused resource | Requests from legacy features or leftover dependencies | Remove the dependency and code path |
| Extension/browser injection | Sources from extensions or browser tools | Verify environment and do not allowlist extensions in production |
| Scanner/test | Requests generated by QA or security scanners | Tag as test traffic and separate from user traffic |
| Attack/noise | Unknown hosts, strange schemes, or anomalous payloads | Investigate; never allowlist merely to silence reports |
| Browser compatibility | Behavioral differences across browsers/versions | Reproduce and identify the relevant directive/API |

### Triaging per report group

For each violation group:

1. Identify route and browser.
2. Identify the violated directive.
3. Identify the blocked/reported resource or inline code.
4. Identify the initiator and corresponding feature.
5. Verify the owner and resource origin.
6. Classify as legitimate, unnecessary, test noise, or suspicious.
7. Record the decision: fix code, add a scoped exception, or investigate.
8. Add a regression test.

### Do not allowlist blocked-uri automatically

An attacker can cause a page to request malicious URLs. If an automated pipeline adds every `blocked-uri` to `script-src` or `connect-src`, reporting becomes a channel for attackers to widen the policy.

Every new source must be independently verified with an owner and business justification.

### Grouping reports rather than handling individual events

A single page can emit thousands of identical reports. Aggregate by:

- Normalized `document-uri`.
- `effective-directive`.
- Redacted `blocked-uri`.
- `source-file` and line number when helpful.
- Browser family/version.
- Release/build.
- User cohort or route group.

Do not use full URLs containing tokens as grouping keys.

## 7. Phase 4 — Updating the application to reduce exceptions

Before enforcing, reduce reliance on inline code and broad sources.

### Moving inline scripts to external files

Before:

    <script>
      initializeApplication();
    </script>

After:

    <script src="/assets/app.js" defer></script>

If a script needs server data, pass it via safe JSON serialization or properly encoded data structures. Never concatenate user data into JavaScript source.

### Using nonces for necessary inline scripts

The server generates a random, unpredictable nonce per response and places it in both the CSP header and authorized script tags:

    Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-RANDOM_PER_RESPONSE'; object-src 'none'; base-uri 'self'

HTML:

    <script nonce="RANDOM_PER_RESPONSE">
      initializeApplication();
    </script>

A nonce must:

- Be generated with a cryptographically secure random number generator.
- Differ across document responses.
- Never be reused statically in templates or configuration.
- Be attached only to trusted scripts.
- Not be leaked through unnecessary logs or telemetry.

### Caching and nonces

If HTML contains a nonce and a CDN caches that HTML for long periods, the nonce may be reused across users or responses. Cache architecture must ensure nonces are generated and distributed properly. Options include dynamic HTML, securely engineered edge substitution, or hashes for static scripts.

Do not generate nonces on the client after the page has loaded; the browser needs the nonce in both the response policy and markup from the start.

### Using hashes for static inline scripts

Hashes fit well when inline content is static:

    Content-Security-Policy: script-src 'self' 'sha256-BASE64_HASH'; object-src 'none'; base-uri 'self'

The hash must match the exact bytes of the script content according to CSP rules. Even a single whitespace or character change invalidates the hash.

Hashes suit static snippets; nonces are usually more convenient for server-generated dynamic inline scripts.

### Restricting unsafe-inline and unsafe-eval

`unsafe-inline` permits many forms of inline scripts/styles depending on directives and browser behavior, weakening CSP's ability to mitigate XSS. `unsafe-eval` enables string-to-code mechanisms such as `eval`/`Function`.

Do not retain these keywords as a permanent solution merely because an older framework requires them. Upgrade frameworks, replace dynamic code, or isolate legacy routes.

## 8. Phase 5 — Designing modern script-src policies

### Nonce-based policy

Example:

    Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-RANDOM_PER_RESPONSE'; object-src 'none'; base-uri 'self'

Browsers allow scripts with a nonce matching the policy. External same-origin scripts without a nonce remain governed by `script-src` rules; nonces are not a blanket permission mechanism for all resources.

Note: adding `'self'` to `script-src` also permits any same-origin scripts matching that source. If the application has same-origin endpoints capable of returning untrusted JavaScript, uploaded files served as scripts, or legacy JSONP, `'self'` can weaken the policy. Retain `'self'` only after reviewing all script paths; for suitable architectures, consider nonce/hash policies paired with `strict-dynamic` without broad host sources.

### Hash-based policy

Hashes allow scripts matching exact content hashes. Suitable for fixed inline scripts or certain static build models.

### strict-dynamic

`strict-dynamic` allows trust to propagate from a nonce/hash-authorized script to scripts it dynamically loads in CSP Level 3-supporting browsers.

Example:

    Content-Security-Policy: script-src 'nonce-RANDOM_PER_RESPONSE' 'strict-dynamic'; object-src 'none'; base-uri 'none'

When using `strict-dynamic`, understand how modern browsers handle host allowlists and how older browsers fall back. Do not add `strict-dynamic` merely to clear reports; audit script loaders, dependency chains, and data sources controlling script URLs.

### Script loaders can become trust boundaries

If a nonced script loads a script URL controlled by user data, an attacker can exploit the trusted loader to load unintended code. Validate URLs, use manifests/allowlists for dependencies, and avoid turning page data into script sources.

### Do not use CSP nonces as application secrets

A CSP nonce only proves that a script was authorized by the server in that response. It is not a login token, CSRF token, or API credential.

## 9. Styles, images, fonts, media, and workers

Do not focus on `script-src` while neglecting other directives.

### style-src

Inventory stylesheets, style attributes, CSS-in-JS, and runtime frameworks. Prefer external stylesheets, nonces, or hashes according to browser support. Avoid `unsafe-inline` unless necessary.

### img-src

Add CDNs, `data:`, or `blob:` only if the application genuinely requires them. User-supplied avatar URLs should be validated and potentially proxied/rasterized depending on the threat model.

### font-src

List actual font origins. Never add wildcards just because a font CDN varies hosts by environment; use stable domains or self-hosting.

### media-src

Check audio/video, MediaSource, and Blob URLs. If `blob:` is required, add it only to `media-src`.

### worker-src

Check Workers, SharedWorkers, and Service Workers. If the application creates a Worker from a Blob URL, the policy may need `blob:` in `worker-src`. Do not broadly open `blob:` in `script-src` just to fix Worker errors.

Service Workers require same-origin script URLs and cannot be initialized from Blob URLs or data URLs. Adding `blob:` to `worker-src` applies to eligible worker types like Dedicated Workers; do not use it expecting to construct Service Workers from Blob code.

### connect-src

Inventory:

- API origins.
- WebSocket endpoints.
- EventSource.
- Beacons/telemetry.
- GraphQL endpoints.
- Web worker fetches if applicable.

Use exact schemes and hosts. WebSockets may use `wss:`; avoid wildcard schemes unless needed.

## 10. Third-party scripts, CDNs, and tag managers

Third-party scripts executing in page context can generally read the DOM and act with the document origin's privileges. Adding a host to `script-src` is a trust decision, not just a compatibility tweak.

### Dependency inventory

For each provider, record:

- Vendor name and internal owner.
- Script URL and redirect chain.
- Features used.
- Data accessible to the script.
- Whether it uses a dynamic script loader.
- Whether SRI or appropriate integrity checks exist.
- Update and version control workflow.
- Contingency plan if the provider suffers an incident.

### Prefer self-hosting where appropriate

Self-hosting helps control versions and loading sources, but requires a dependency update and scanning process. Never copy third-party scripts locally and ignore updates or security advisories.

### Subresource Integrity

SRI can verify the bytes of static external script/style resources:

    <script src="https://cdn.example.test/library.min.js"
            integrity="sha384-BASE64_HASH"
            crossorigin="anonymous"></script>

SRI does not replace CSP. CSP restricts sources; SRI verifies resource contents against a declared hash. For frequently changing resources, maintain a hash update process.

### Tag managers

Tag managers can load additional scripts dynamically and alter dependencies without an application release. Restrict publish permissions, require reviews, separate environments, and audit changes. Never allow a tag manager to become an uncontrolled arbitrary script-loading channel.

## 11. Frames, forms, and navigation

### frame-src

Controls which iframe origins the page may embed. List specific providers for identity, payments, support, or video.

### frame-ancestors

Controls which websites are permitted to embed the current document. If embedding is not needed:

    Content-Security-Policy: frame-ancestors 'none'

If embedding from specific parents is required:

    Content-Security-Policy: frame-ancestors 'self' https://portal.example.test

`frame-ancestors` cannot be configured via a `meta` element; it must be sent via an HTTP response header.

You can include `frame-ancestors` in `Content-Security-Policy-Report-Only` to observe unexpected parents without blocking embedding yet. Once the legitimate parent list is verified, move the directive to an enforced `Content-Security-Policy` so browsers actively block embedding outside the allowlist.

### form-action

Restricts where forms can be submitted:

    Content-Security-Policy: form-action 'self'

If payment/identity providers are used, allow only the required endpoints and test redirect flows.

### base-uri

Restricts valid base URLs:

    Content-Security-Policy: base-uri 'self'

Or `'none'` if the application does not use `base` elements. This directive reduces the risk of base tag injection altering relative URLs.

## 12. Reporting API and handling report data

### Two reporting mechanisms

`report-uri` is an older CSP directive, now considered deprecated in newer CSP specifications though still supported by some browsers. `report-to` uses the Reporting API and an endpoint group declared via `Reporting-Endpoints`.

Example:

    Reporting-Endpoints: csp-endpoint="https://reports.example.test/csp"

    Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; report-to csp-endpoint; report-uri /csp-report

Actual support and payload formats vary by browser and version. Maintain a parser compatible with the report formats you need to support and test with real target browsers.

### Endpoints must resist abuse

- Enforce body size limits.
- Rate-limit appropriately by source and route.
- Parse JSON and validate content types safely.
- Never render report bodies directly into dashboard HTML.
- Never follow URLs inside reports.
- Never fetch `blocked-uri` on behalf of the sender.
- Never log unredacted raw bodies to application logs.
- Separate report-viewing permissions from application operations permissions.

### Normalization and redaction

Before storing or displaying:

1. Strip queries/fragments that may contain tokens.
2. Mask usernames/passwords if URLs contain userinfo.
3. Normalize URLs per privacy policy.
4. Enforce field length limits.
5. Escape contents when displaying in dashboards.
6. Retain build ID and directive for investigation.

### Reports can be spoofed

Public endpoints can receive requests crafted by clients or attackers. Do not treat reports as absolute proof that a real browser blocked an action. Use reports as signals to investigate alongside telemetry, builds, and reproduction.

### Preventing report storms

A single bug can emit a report on every page view. Use sampling, aggregation, deduplication, and alert thresholds. Do not drop all reports without keeping aggregate counts; you need visibility into prevalence and trends.

## 13. Phase 6 — Canary Report-Only on production

Once staging has been tested, enable Report-Only on a small scope of production.

You can roll out by:

- A low-risk route first.
- An internal user cohort.
- A small traffic percentage.
- A specific browser/version if diagnosing compatibility.
- A controlled test tenant.

### Implementation steps

1. Attach the Report-Only policy to canary group responses.
2. Tag telemetry with the release/build ID appropriately.
3. Monitor reports by route, directive, and browser.
4. Compare error rates against the baseline.
5. Triage legitimate sources and anomalies.
6. Fix code/dependencies.
7. Repeat until no unhandled legitimate violations remain.

### Criteria for exiting Report-Only

- Critical routes have been inventoried.
- Login, callback, and logout flows work properly.
- Payment, upload, download, and iframe flows have been verified.
- The report endpoint receives and redacts properly.
- No script sources remain without a known owner.
- Legitimate violations have a fix or an approved exception.
- Error rates have not increased abnormally.
- Rollback has been tested on staging.

Do not demand zero reports in every scenario. Extensions, browser tools, scanners, or unrelated resources can generate noise. Classify and understand noise sources rather than adding broad allowlists.

## 14. Phase 7 — Enforcing on staging

When the policy stabilizes, move from Report-Only to `Content-Security-Policy` on staging.

### Execution

1. Keep the report endpoint to observe violations under enforcement.
2. Enable the enforce header with the reviewed policy.
3. Run the full test suite.
4. Open routes and test manually.
5. Inspect Console, Network, and CSP reports.
6. Test supported browsers.
7. Verify fallbacks and error handling.

### Enforce and Report-Only can run concurrently

Example:

    Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-RANDOM_PER_RESPONSE'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'

    Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; connect-src 'self'; object-src 'none'; report-to csp-endpoint

The first header provides current protection. The second observes a stricter trial policy. When reading reports, identify which policy and which route/build generated each report.

### Multiple CSP policies

If a response contains multiple `Content-Security-Policy` headers or multiple declared policies, the browser enforces them simultaneously per CSP rules; an additional policy typically tightens restrictions. Do not expect a second header to override the first header.

Inspect headers on the final response after reverse proxies/CDNs. An infrastructure layer may inject an unintended header that blocks the application even when app-level config is right.

### Meta CSP limitations

CSP via a `meta` element does not support all directives and only takes effect after the browser parses the `meta` tag. Directives such as `frame-ancestors`, `report-uri`, and several features cannot substitute for HTTP response headers. Production should use response headers.

## 15. Phase 8 — Canary enforcement on production

Do not enable a new policy for all traffic at once if the application has many routes or dependencies.

### Canary plan

Illustrative rollout:

| Wave | Illustrative scope | Goal |
| --- | --- | --- |
| 1 | Internal users | Catch functional issues early |
| 2 | 1–5% traffic | Verify real-world behavior |
| 3 | 10–25% traffic | Assess stability and browser mix |
| 4 | 50% traffic | Confirm absence of systemic errors |
| 5 | 100% traffic | Complete rollout |

Actual percentages depend on architecture, routing capabilities, and risk level. You can roll out by route or tenant instead of random traffic.

### Monitor during each wave

- CSP violation rate by directive.
- JavaScript error rate.
- API failure rate.
- Login/callback success rate.
- Payment/upload/download success.
- Iframe/widget load success.
- Frontend performance.
- Support tickets and user feedback.

### Rollout stop criteria

Pause or roll back if:

- Login or callback failures rise.
- Blank pages occur due to legitimate scripts being blocked.
- Essential APIs or WebSockets are blocked.
- Payments, uploads, or downloads fail.
- Third-party identity/widgets stop working.
- Unexplained spike in CSP reports occurs.
- Error rates exceed defined operational thresholds.

Do not disable CSP system-wide because of a single isolated report. Identify the affected route, directive, and resource first.

## 16. Rollback and incident handling

Rollback must be prepared before enforcement.

### Designing rollback

- Store policy versions in source/config.
- Know whether the header is emitted at the app, gateway, or CDN.
- Be able to revert to the previously enforced policy.
- Define change owners and approvers.
- Test rollback in staging.
- Have dashboards and alerts for error rates.

### When post-rollout errors are detected

1. Identify affected cohorts/routes/builds.
2. Inspect actual response headers from the browser.
3. Check Console CSP violations.
4. Check blocked Network requests.
5. Identify the directive and resource.
6. Cross-check against the dependency inventory.
7. If impact is severe, roll back to a known-working policy.
8. Create a regression test and fix the policy/code.
9. Re-roll out through canary.

### Do not roll back by opening all sources

Never apply a quick fix like:

    script-src *

or:

    script-src 'unsafe-inline' 'unsafe-eval' *

This undermines the protection goal. If service recovery is needed, revert to a previously approved policy, then investigate and fix the root cause.

### Incident response when XSS is suspected

If CSP reports or telemetry show an unknown script:

- Preserve redacted evidence.
- Identify the source and route.
- Inspect script loaders and dependencies.
- Check tag manager/CDN changes.
- Check server responses and template injection.
- Revoke or update compromised dependencies.
- Never allowlist a source simply to silence alerts.
- Assess potentially affected data and sessions.

## 17. Operating policies across CDNs, proxies, and multiple apps

Headers can be added at multiple layers:

    Application
       |
       v
    Reverse proxy / API gateway
       |
       v
    CDN / edge
       |
       v
    Browser

If each layer adds or modifies CSP, the final policy may differ from what is configured in code.

### Establishing header ownership

Designate one authoritative source or a clear merge process. Avoid having the app and CDN independently inject uncoordinated policies.

### Cache variations

If the policy uses per-response nonces, caching must preserve the pairing between header and HTML. Never cache a header nonce that differs from the nonce in the markup. Never serve one nonced HTML document to multiple users if the architecture requires a unique nonce per response.

### Multiple apps sharing a host

If multiple apps share an origin, a document's CSP applies to that document, while gateway configuration can inadvertently affect all routes. Split policies by route/app or origin when trust boundaries differ.

### Error pages and redirects

Check CSP on:

- Successful HTML responses.
- Error pages.
- Login redirects/callbacks.
- Maintenance pages.
- Download/preview pages if rendered as documents.

Not every response needs the exact same CSP, but every document capable of rendering HTML needs a clear policy.

## 18. Browser compatibility and fallbacks

CSP support varies across browsers and versions. Newer directives or reporting formats may differ.

### Browser matrix

Record:

- Chrome/Chromium versions.
- Firefox versions.
- Safari/WebKit versions.
- Edge versions.
- Embedded webviews if supported by the product.
- Enterprise browser policies if applicable.

### Progressive policies

Design policies so modern browsers receive stronger mechanisms like nonces/hashes/`strict-dynamic`, while older browsers receive reasonable fallbacks if needed. Never let legacy fallbacks accidentally widen the policy in modern browsers.

### Differing report endpoints

One browser may send reports via the Reporting API, while another supports `report-uri` or a different format. Parsers must be tolerant without trusting payloads. Test endpoints with real browsers rather than solely sending synthetic JSON.

### Unsupported features

If a browser does not support a directive, it may ignore that directive. Define minimum browser versions and do not assume an unsupported directive provides active protection.

## 19. CSP and related defenses

CSP is one layer in defense-in-depth.

| Mechanism | Role | Does CSP replace it? |
| --- | --- | --- |
| Output encoding | Prevents data from being parsed as markup/code in the wrong context | No |
| HTML sanitization | Permits a controlled safe subset of HTML | No |
| Trusted Types | Controls DOM injection sinks | No |
| HttpOnly cookie | Prevents page JavaScript from reading cookie values | No |
| SameSite/CSRF token | Mitigates forged requests carrying cookies | No |
| SRI | Verifies integrity of supported external resources | No |
| X-Content-Type-Options | Reduces MIME sniffing in supported contexts | No |
| frame-ancestors | Prevents unauthorized document embedding | Part of CSP |

### CSP is not an HTML filter

If an application inserts untrusted data via `innerHTML`, the sink remains dangerous. CSP may block certain execution vectors, but does not guarantee every injection is harmless.

### Combining with Trusted Types

Supporting applications can use:

    Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html

Trusted Types policies must use a real sanitizer and be reviewed. Never create a default policy that returns raw input verbatim just to avoid errors.

### Combining with SRI

For static external scripts/styles from CDNs, SRI verifies bytes. CSP still restricts sources; SRI adds integrity verification. Both require a dependency update workflow.

## 20. Dashboards and operational metrics

Do not evaluate a rollout solely by raw report counts.

### Metrics to monitor

| Metric | Meaning |
| --- | --- |
| Violation count | Total reports received |
| Unique violation groups | Distinct error groups after deduplication |
| Violation rate per page view | Violation rate relative to traffic |
| Enforced blocked count | Actions actively blocked by enforced policy if measurable |
| Unknown source count | Sources without an identified owner |
| Critical route failure | Errors on login/payment/core workflows |
| JS error rate | JavaScript errors post-rollout |
| API error rate | Essential request failures |
| Browser coverage | Share of traffic observed by browser |
| Remediation age | Time taken to resolve violations |

### Alerts

Alert when:

- New violations appear from unapproved script sources.
- Blocked resource rates spike on critical routes.
- Login or payment success drops.
- A release triggers an abnormal report spike.
- The report endpoint is flooded or malformed payloads spike.

Alerts must have an owner, severity, and runbook. Never send raw reports containing queries/tokens to broad chat channels.

### Periodic reviews

Every release or operational cycle:

1. Diff CSP headers before and after.
2. Review new permissions/exceptions.
3. Identify unused hosts.
4. Check dependency updates.
5. Review violation trends.
6. Remove exceptions that are no longer needed.
7. Run regression tests.

## 21. CSP deployment runbook

### Before deployment

- [ ] Identify owners and route scope.
- [ ] Complete inventory of scripts/styles/connect/frames/workers/media.
- [ ] Identify third-party providers and owners.
- [ ] Capture baseline error rates and workflow success rates.
- [ ] Design policy versioning and report endpoint.
- [ ] Review privacy, redaction, retention, and access controls.
- [ ] Test report parser and rate limiting.
- [ ] Prepare rollback.

### During Report-Only

- [ ] Enable policy on staging.
- [ ] Run full business workflows.
- [ ] Enable canary Report-Only in production.
- [ ] Deduplicate and triage reports.
- [ ] Remediate inline code and unnecessary dependencies.
- [ ] Never automatically allowlist `blocked-uri`.
- [ ] Check browser compatibility.

### Before enforcement

- [ ] Policy reviewed by security and application owners.
- [ ] Nonces/hashes generated properly and not mis-cached.
- [ ] No ownerless exceptions remain.
- [ ] Critical workflows pass on supported browsers.
- [ ] Report endpoint and dashboards are operational.
- [ ] Rollback tested successfully.

### After enforcement

- [ ] Canary before expanding.
- [ ] Monitor JS/API/core workflow errors.
- [ ] Triage new violations.
- [ ] Halt rollout if thresholds are breached.
- [ ] Record policy version and change timestamps.
- [ ] Run regressions and periodic reviews.

## 22. Test matrix

| Test case | Configuration/action | Expected result |
| --- | --- | --- |
| Basic Report-Only | Out-of-policy resource requested | Report is sent; resource is not blocked by Report-Only |
| Basic Enforce | Out-of-policy resource requested | Browser blocks resource per directive |
| Enforce + Report-Only | Both policies on same response | Enforce policy blocks; Report-Only only observes trial policy |
| Same-origin script | `script-src 'self'` | Same-origin scripts load per policy |
| Inline script without nonce/hash | Enforce nonce/hash policy | Script is blocked |
| Inline script with nonce | Nonce matches response | Script is permitted per policy |
| Nonce reuse | Inspect multiple responses | Static nonces are never reused |
| Hash mismatch | Alter one byte of script | Non-matching script is blocked |
| unsafe-eval | Code calls `eval` under disallowing policy | Browser blocks behavior per CSP |
| strict-dynamic | Nonced script loads child script | Behaves per CSP3 and target browser |
| connect-src | Fetch/WebSocket to non-allowlisted host | Request is blocked |
| frame-src | Embed allowed/disallowed provider | Only authorized sources embed |
| frame-ancestors | Report-Only then enforce on staging; test allowed and disallowed parents | Report-Only logs violations without blocking; enforce blocks disallowed parents |
| form-action | Form submits to non-allowlisted origin | Submission is blocked |
| base-uri | Unauthorized `base` tag | Browser blocks changing base URL |
| worker-src | Worker from `blob:` when disallowed | Worker is blocked; works when permitted as supported |
| Report endpoint | Valid and malformed reports | Received, validated, and rate-limited properly |
| Report privacy | URL with synthetic test query | Sensitive query parameters are redacted |
| Report flood | Many duplicate reports | Aggregation/sampling prevents dashboard overload |
| CDN header | App and edge headers differ | Final response header and merged policy verified |
| Nonce caching | HTML cached across responses | Header nonce and markup always match; never reused outside design |
| Browser matrix | Chrome/Firefox/Safari/Edge | Directive/reporting differences recorded |
| Rollback | Revert policy version | Core workflows recover under known-working policy |
| Regression | Login, callback, upload, download, payment | No errors above defined thresholds |

## 23. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Enabling enforce immediately across all production | Blocks legitimate scripts/APIs and causes outage | Report-Only, staging, canary, and gradual rollout |
| Assuming Report-Only already protects the app | XSS can still execute | Transition to enforce once policy is verified |
| Adding every `blocked-uri` to the allowlist | Attackers can widen the policy | Require owner review and independent source verification |
| Using wildcards to silence reports | Overly broad CSP, reduced effectiveness | Allowlist exact hosts and remove dependencies |
| Keeping `unsafe-inline` long-term | Inline XSS executes more easily | Use nonces/hashes and refactor templates |
| Using a static nonce | Attackers can predict or reuse it | Generate a random nonce per response |
| Mis-caching HTML with nonces | Header and markup mismatch or nonce reuse | Design cache-aware flows and inspect responses |
| Assuming `default-src` controls all directives | Misses `frame-ancestors`, `form-action`, `base-uri` | Declare critical directives explicitly |
| Testing only one route on staging | Misses admin/payment/iframes | Inventory and test all routes thoroughly |
| Ignoring report privacy | URLs/tokens/PII leak into telemetry | Redaction, retention, and access control |
| Allowing tag managers to load arbitrary scripts | Wide open trust boundary | Governance, review, and publish auditing |
| Adding `blob:` to `script-src` for Worker errors | Unnecessarily expands script permissions | Fix `worker-src` appropriately |
| Looking only at app config | CDN/proxy injects another policy | Inspect final response headers |
| Removing CSP completely on error | Loses defense layer | Roll back to a known-working policy version |
| Not testing older browsers | Directives may be ignored | Browser/version matrix and fallbacks |
| Treating reports as absolute proof | Reports can be forged or noisy | Correlate telemetry and reproduce |

## 24. Reinforcement questions

**Question 1.** What is the difference between `Content-Security-Policy` and `Content-Security-Policy-Report-Only`?

**Answer:** The enforce header applies the policy and blocks violating behavior; Report-Only only sends reports against the policy without blocking resources due to that policy.

**Question 2.** Why is Report-Only needed before enforcing?

**Answer:** To inventory real dependencies, discover missing legitimate sources, and fix the application before the policy disrupts users.

**Question 3.** Does Report-Only prevent XSS?

**Answer:** No. It only observes and reports; enforcement is required for the browser to block violating behavior.

**Question 4.** Why should you not allowlist every `blocked-uri`?

**Answer:** Reports can be triggered by attackers. Automatically trusting `blocked-uri` turns reporting into a channel to expand permitted sources.

**Question 5.** How must a nonce be generated?

**Answer:** Using a cryptographically secure random generator, unpredictable, unique per response, and matching between the header and trusted scripts.

**Question 6.** When are hashes appropriate?

**Answer:** Static inline scripts/styles with stable contents; the hash must match the exact bytes of the content.

**Question 7.** How does `frame-src` differ from `frame-ancestors`?

**Answer:** `frame-src` restricts which iframe sources the current page may embed; `frame-ancestors` restricts which websites may embed the current page.

**Question 8.** Why does the report endpoint need redaction?

**Answer:** Violation reports can contain URLs, queries, source files, and code samples containing tokens or PII.

**Question 9.** Why must CSP be verified at the CDN/proxy?

**Answer:** Final headers can be added or modified across multiple layers; browsers only enforce the actual response received.

**Question 10.** When CSP breaks a production feature, how should you handle it?

**Answer:** Identify the blocked route, directive, and resource; if impact is severe, roll back to a known-working policy, fix the root cause, and roll out again via canary.

## 25. Summary

Deploying CSP is a multi-stage operational workflow. Start with route and dependency inventorying, measure a baseline, design a policy aligned with your threat model, and enable Report-Only to observe. Triage reports into legitimate sources, unused dependencies, noise, and suspicious behavior; never automatically add `blocked-uri` values to the allowlist.

Before enforcement, prioritize eliminating unnecessary inline code, using nonces or hashes, and scoping hosts and directives strictly to needs. Inspect third-party scripts, tag managers, iframes, forms, workers, CDNs, and nonce caching. Report endpoints must be hardened, rate-limited, URL-redacted, and governed by retention/access controls.

Enforce on staging first, then canary in production and expand by route or traffic. Monitor both CSP violations and functional metrics such as login, APIs, payments, uploads, and downloads. Prepare rollbacks to known-good policy versions; never open wildcards or disable CSP system-wide as a firefighting measure. Maintain per-release reviews, regression tests, and remove unneeded exceptions.

## References

1. [W3C — Content Security Policy Level 3](https://www.w3.org/TR/CSP3/): policy processing algorithms, directives, nonces, hashes, and reporting.
2. [MDN — Content Security Policy (CSP)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CSP): guide to deploying CSP and Report-Only.
3. [MDN — Content-Security-Policy-Report-Only](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy-Report-Only): policy observation mode.
4. [MDN — Content-Security-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy): enforcing response header.
5. [MDN — Reporting API](https://developer.mozilla.org/en-US/docs/Web/API/Reporting_API): configuring endpoints and receiving browser reports.
6. [Chrome Developers — CSP](https://developer.chrome.com/docs/privacy-security/csp): deploying and testing CSP on Chromium.
7. [OWASP — Content Security Policy Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html): CSP strategies, nonces/hashes, and operations.
8. [OWASP — CSP Evaluator](https://github.com/google/csp-evaluator): tool to assist in reviewing policy weaknesses; results require human evaluation.
9. [W3C — Subresource Integrity](https://www.w3.org/TR/SRI/): verifying integrity of external resources.
