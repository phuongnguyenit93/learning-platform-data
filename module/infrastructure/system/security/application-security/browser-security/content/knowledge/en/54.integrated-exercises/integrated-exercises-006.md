# Configuring CSP

Content Security Policy (CSP) is a mechanism that allows an application to declare which content sources and behaviors the browser is permitted to load or execute. CSP helps reduce XSS risk, restricts loading unexpected scripts, controls where a page can be embedded, and generates monitoring signals when the browser detects policy violations.

This exercise builds a CSP for an account management application featuring HTML, JavaScript, CSS, APIs, images, workers, and embedded content. You will identify required resources, deploy the policy in Report-Only mode, analyze violation reports, transition to enforcement using nonces, test Trusted Types, and verify behavior in the browser.

CSP is a defense-in-depth layer. It does not replace output encoding, sanitizers, server-side access controls, or fixing injection flaws. An overly broad policy, a leaked nonce, or a trusted script source containing a vulnerability can still allow malicious code to execute.

## Objectives

After this exercise, you will be able to:

- Identify an application's sources for scripts, styles, images, fonts, APIs, frames, and workers.
- Design a CSP following the principle of allowing only what is genuinely required.
- Use `Content-Security-Policy-Report-Only` to observe behavior before enforcing.
- Generate random per-response nonces and apply them properly to permitted scripts/styles.
- Distinguish nonces, hashes, host allowlists, and directives controlling inline code.
- Configure violation reporting and interpret `blocked-uri`, directives, and related documents.
- Combine CSP with Trusted Types and other security headers.
- Test, roll out in stages, and handle regressions after enabling the policy.

## Lab Context

The sample application runs at `https://app.example.test`. The account page loads same-origin JavaScript and CSS, calls an API at `https://api.example.test`, displays user images, uses a Web Worker, and has a preview page embedded in an iframe. Some legacy pages still contain inline scripts or HTML event handlers.

The goal is to transition the application to a policy with explicit sources, eliminate inline handlers, restrict frames and objects, and collect reports to detect blocked resources. Use mock data and a QA environment. Never enable a new policy in production before testing login, payment, upload, analytics, and third-party integration flows.

| Resource | Expected Source | Directives to Consider |
|---|---|---|
| Main JavaScript | `app.example.test` | `script-src`, `script-src-elem`, `script-src-attr` |
| Inline bootstrap | Script with per-response nonce | `script-src` |
| CSS | `app.example.test` | `style-src`, `style-src-elem`, `style-src-attr` |
| API | `api.example.test` | `connect-src` |
| Images | Same origin and data URLs only if genuinely needed | `img-src` |
| Fonts | Same origin | `font-src` |
| Worker | Same origin | `worker-src` |
| Iframe | Disallow embedding or allow only a designated origin | `frame-ancestors`, `frame-src` |
| Forms | Submit only to the application origin | `form-action` |
| Plugins/objects | Unused | `object-src 'none'` |

The list above represents initial assumptions. Observe the actual application to add required sources and remove unused ones. Never add a host to the policy merely because it appears in the Console; verify the function and owner of that host.

## How Does CSP Work?

The server sends CSP in an HTTP response header. The browser parses the policy and enforces it while processing the document and related resources. A response can carry multiple policies; enforced policies are applied simultaneously, so adding a second policy generally tightens restrictions rather than relaxing the first policy.

Basic header:

```http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

Directives are separated by semicolons. Source expressions can be keywords such as `'self'`, `'none'`, nonces/hashes, schemes, or host sources. Special keywords require single quotes; host and scheme sources do not use quotes.

### Enforce and Report-Only

Two commonly used modes:

- `Content-Security-Policy`: the browser enforces the policy; violating resources or behaviors are blocked per directive.
- `Content-Security-Policy-Report-Only`: the browser observes and sends violation reports without blocking content solely because of that policy.

You can send one enforced policy and one Report-Only policy simultaneously. The enforced policy provides current protection; the Report-Only policy helps test a stricter policy before replacing it. Never use Report-Only as proof that the application is protected: it only logs violations.

Example of running a new policy in observation mode:

```http
Content-Security-Policy-Report-Only: default-src 'self'; object-src 'none'; base-uri 'self'; script-src 'self' 'nonce-{RANDOM_NONCE}'; connect-src 'self' https://api.example.test; report-to csp; report-uri /csp-reports
```

This header does not block violating content. Generate a fresh nonce per response even during the Report-Only phase so test data reflects the intended policy accurately. `Content-Security-Policy-Report-Only` must also be sent as an HTTP response header; it cannot be deployed via `<meta http-equiv>`.

### Directives and Scope of Application

| Directive | Controls | Notes |
|---|---|---|
| `default-src` | Default source for many resource types | Fallback for undeclared directives; does not replace all directives |
| `script-src` | Script sources and certain inline/eval behaviors | Critical directive for mitigating XSS |
| `script-src-elem` | Script elements such as `<script>` | If present, overrides `script-src` for script elements |
| `script-src-attr` | Attribute event handlers such as `onclick` | Can be set to `'none'` to disallow inline handlers |
| `style-src` | Stylesheet sources and inline styles | Consider nonces/hashes for style elements |
| `style-src-elem` | `<style>` elements and stylesheets | Can override `style-src` fallback |
| `style-src-attr` | `style` attributes | Can be set to `'none'` after removing style attributes |
| `img-src` | Images | `data:` should be allowed only when needed |
| `font-src` | Fonts | Restrict font hosts |
| `connect-src` | Fetch, XHR, WebSocket, EventSource, and certain script connections | List required API and telemetry endpoints |
| `worker-src` | Worker, SharedWorker, and Service Worker | Follows CSP fallback rules if undeclared |
| `frame-src` | Iframe sources the current page may load | Distinct from `frame-ancestors` |
| `frame-ancestors` | Sites permitted to embed the current page | Cannot be set via meta elements; requires response header |
| `form-action` | Form submission targets | Does not fall back to `default-src` |
| `base-uri` | URLs permitted in `<base>` | Reduces risk of altering base URLs to hijack relative paths |
| `object-src` | Plugins/objects such as `<object>` and `<embed>` | Usually set to `'none'` |
| `manifest-src` | Web app manifest | Declare if the app uses a manifest |
| `media-src` | Audio/video | Permit only necessary sources |
| `upgrade-insecure-requests` | Upgrades HTTP resource requests to HTTPS | Useful during HTTPS migration; does not replace fixing URLs and HSTS |
| `block-all-mixed-content` | Blocks mixed content | Deprecated in modern browsers; do not rely on this directive |

Not every directive falls back to `default-src`. For example, `frame-ancestors`, `form-action`, and `base-uri` must be declared explicitly when control is needed. Check the CSP reference for target browsers when using newer directives.

## Designing the Initial Policy

Under the lab's assumptions, a starting policy can be:

```http
Content-Security-Policy: default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; script-src 'self' 'nonce-{RANDOM_NONCE}'; script-src-attr 'none'; style-src 'self' 'nonce-{RANDOM_NONCE}'; style-src-attr 'none'; img-src 'self' data:; font-src 'self'; connect-src 'self' https://api.example.test; worker-src 'self'; manifest-src 'self'; upgrade-insecure-requests
```

This is an illustrative policy, not a string to copy verbatim into production. `{RANDOM_NONCE}` must be replaced with a fresh random nonce for every response. Keep `data:` in `img-src` only if the application genuinely renders data URL images. If the page must be embedded by a portal, replace `frame-ancestors 'none'` with an exact allowlist and test the full ancestor chain.

This policy intentionally disallows `unsafe-inline` and `unsafe-eval`. If the application currently uses inline event handlers, `eval`, `new Function`, or inline styles, refactor or design appropriate nonces/hashes rather than loosening the policy immediately.

### Avoiding Overly Broad Host Allowlists

A policy like `script-src https:` permits loading scripts from a vast number of HTTPS hosts. That diminishes CSP's effectiveness. Host allowlists also require evaluating content quality: a trusted host might contain JSONP endpoints, user-uploaded content, or vulnerable libraries.

Prefer:

- Controlled same-origin scripts.
- Nonces or hashes for necessary inline scripts.
- Specific third-party hosts with clear owners and purposes.
- SRI for static scripts/styles loaded from CDNs where appropriate.
- Removing unused hosts and avoiding wildcard subdomains.

Never use `*`, `data:`, or `blob:` in `script-src` unless there is an explicitly evaluated requirement. Avoid `unsafe-inline` and `unsafe-eval` in production policies.

## Implementing Per-Response Nonces

A nonce is a random value generated for a single HTML response. The server puts the nonce in the CSP header and attaches the same value to permitted script/style elements. The browser executes only elements whose nonce matches the policy.

Nonces must:

- Be generated with a cryptographic random number generator.
- Have sufficient length and be unpredictable.
- Change on every HTML response.
- Never be statically reused in templates, repositories, or across responses.
- Be sent in both the header and HTML of the same response.
- Never be written to logs, analytics, or URLs.

Node.js/Express example:

```js
import crypto from "node:crypto";

app.get("/account", (req, res) => {
  const nonce = crypto.randomBytes(16).toString("base64");

  const csp = [
    "default-src 'self'",
    "base-uri 'self'",
    "object-src 'none'",
    "frame-ancestors 'none'",
    "form-action 'self'",
    `script-src 'self' 'nonce-${nonce}'`,
    "script-src-attr 'none'",
    `style-src 'self' 'nonce-${nonce}'`,
    "style-src-attr 'none'",
    "img-src 'self'",
    "font-src 'self'",
    "connect-src 'self' https://api.example.test",
    "worker-src 'self'",
    "upgrade-insecure-requests"
  ].join("; ");

  res.setHeader("Content-Security-Policy", csp);
  res.setHeader("Cache-Control", "no-store");
  res.render("account", { cspNonce: nonce });
});
```

In templates, attach the nonce only to static scripts/styles controlled by the application:

```html
<script nonce="<%= cspNonce %>">
  window.accountPageReady = true;
</script>
<script nonce="<%= cspNonce %>" src="/assets/account.js"></script>
```

This example assumes the template engine properly escapes HTML attributes. The nonce is server-generated data, yet safe rendering mechanisms are still necessary. Never place a nonce in user-controlled attributes or reflectable content.

### Nonces and Caching

Do not cache HTML containing nonces in a way that causes multiple users to receive the same nonce. If a CDN or reverse proxy caches HTML responses, ensure nonces are generated and bound cleanly per response, or do not cache nonce-bearing HTML. Versioned/hashed static assets can still be cached.

Never hardcode a static nonce in static HTML files or long-lived environment variables. If a static page cannot generate per-response nonces, consider hashes for static inline scripts or moving logic to same-origin JavaScript files.

## Using Hashes for Static Inline Scripts/Styles

Hashes allow a specific inline code block to execute without a dynamic nonce. CSP supports hashes such as `'sha256-...'`, `'sha384-...'`, or `'sha512-...'` computed over the exact script/style content.

Example policy:

```http
Content-Security-Policy: script-src 'self' 'sha256-BASE64_HASH_OF_EXACT_SCRIPT'; object-src 'none'; base-uri 'self'
```

The hash must be calculated over the exact bytes/content the browser verifies. Changing whitespace, line endings, or code changes the hash. For scripts with `src`, SRI is the integrity mechanism for external resources; CSP hashes for inline scripts follow their own rules. If using external scripts with CSP hashes, comply with the applicable CSP and SRI requirements, including `integrity`/`crossorigin` where applicable.

Hashes suit small, stable bootstrap snippets. If content changes per request or user, nonces are usually easier to manage. Never hash a code snippet containing user data or secrets.

## Removing Inline Handlers and eval

Event handlers such as `onclick`, `onerror`, and `onload` are inline script attributes. With `script-src-attr 'none'`, they are blocked. Refactor them to register event listeners in JavaScript files:

```html
<!-- Before: inline handler -->
<button onclick="saveProfile()">Save</button>

<!-- After: data/id attributes only -->
<button id="save-profile" type="button">Save</button>
```

```js
document.querySelector("#save-profile")?.addEventListener("click", saveProfile);
```

Similarly, replace `eval()` or `new Function()` with parsers or explicit logic. If a legacy library depends on eval, evaluate upgrading or replacing it. Never enable `'unsafe-eval'` just to make CSP errors disappear without assessing the impact.

Inline styles such as `style="display:none"` can also be blocked by `style-src-attr 'none'`. Migrate to CSS classes and toggle classes using DOM APIs:

```js
statusPanel.classList.toggle("is-hidden", shouldHide);
```

If the application requires static inline `<style>` blocks, attach a nonce or hash per design. Avoid nonces on individual `style` attributes; prefer same-origin stylesheets and classes.

## Combining Trusted Types

Trusted Types help control passing strings into sensitive DOM sinks. In supporting browsers, CSP can require Trusted Types for script sinks:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
```

`require-trusted-types-for 'script'` requires typed values for protected sinks. `trusted-types app-html` restricts the policy names permitted to be created. Trusted Types does not sanitize HTML by itself; the policy must invoke a vetted sanitizer.

Illustrative policy using a managed sanitizer:

```js
const htmlPolicy = trustedTypes.createPolicy("app-html", {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      USE_PROFILES: { html: true }
    });
  }
});

preview.innerHTML = htmlPolicy.createHTML(untrustedMarkup);
```

This example assumes DOMPurify is properly installed, configured, and kept up to date. Never create a pass-through policy returning raw `input` or a default policy accepting arbitrary strings. If rich HTML is unnecessary, use `textContent` instead of creating TrustedHTML.

Before enforcing Trusted Types, inventory DOM sinks in the application and its dependencies. A framework or library may use sinks internally; check for Trusted Types-compatible versions or safe policy integration. Never create an overly broad policy solely for legacy library compatibility.

## Collecting CSP Violation Reports

Reports help identify blocked resources or policy-violating behaviors. You can configure reporting endpoints via `report-to` and `Reporting-Endpoints`; `report-uri` remains useful as a fallback for some browsers.

Example response headers:

```http
Reporting-Endpoints: csp="https://app.example.test/csp-reports"
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; script-src 'self'; report-to csp; report-uri /csp-reports
```

`report-to csp` references the `csp` group in `Reporting-Endpoints`. `report-uri` is an older mechanism that can still serve as a fallback; browser support and report formats vary. Verify target browsers and do not assume one endpoint will receive every format.

### Data in Reports

A CSP report may include:

- `document-uri`: the document where the violation occurred.
- `blocked-uri`: the blocked source; browsers may strip URLs for privacy.
- `effective-directive`: the effective directive applied.
- `violated-directive`: the violated directive.
- `source-file`, `line-number`, `column-number`: relevant location if provided by the browser.
- `disposition`: whether the policy is enforcing or report-only.
- `original-policy`: the applied policy string.
- `status-code`: status code of the related document.

Not all browsers send every field. Newer reports use the Reporting API format, while `report-uri` may use the legacy CSP report format. The endpoint must accept expected formats properly and never assume any field is always present.

### Protecting the Report Endpoint

Reports are client-sent data and can be spoofed or sent in high volume. The receiving endpoint must:

- Limit body size, request counts, and rates from appropriate sources.
- Validate content type and schema; handle missing fields or unexpected data types.
- Never render reports using `innerHTML` or inject them raw into dashboards.
- Strip query strings, fragments, and sensitive details from URLs when unnecessary.
- Never trust `document-uri`, `blocked-uri`, or `source-file` as authenticated evidence.
- Enforce retention and access controls; reports may contain internal hostnames or URL data.
- Group duplicate reports by directive, host, and policy version to reduce noise.

Never block users or conclude an exploit occurred based on a single CSP report alone. Correlate with releases, request logs, and browser behavior.

## Transitioning from Report-Only to Enforce

Recommended rollout process:

1. **Inventory:** collect all script, style, image, font, API, worker, frame, and form sources.
2. **Baseline:** determine legitimate sources per route and feature; separate production sources from dev/test.
3. **Report-Only:** deploy the target policy in reporting mode in QA or for a limited user group.
4. **Analyze reports:** verify each host/directive, fix the app, or remove unneeded sources.
5. **Refactor:** remove inline handlers, eval, style attributes, and unsafe sinks.
6. **Enforce canary:** enable enforcement for a slice of traffic or controlled routes.
7. **Regression:** test login, forms, uploads, APIs, iframes, workers, payments, analytics, and support flows.
8. **Expand:** expand in stages while monitoring CSP reports and frontend errors.
9. **Review:** remove exceptions, update documentation, and assign owners to every source.

Do not switch to enforce solely because report volume drops. Verify legitimate functionality is not blocked and anomalous reports are addressed. Report-Only does not protect users from violating content during the observation phase.

## Testing with Chrome DevTools

### Inspecting Response Headers

1. Open the lab app and log in with a mock account.
2. Open DevTools → Network and select the main document request.
3. Verify Response Headers contain `Content-Security-Policy` or `Content-Security-Policy-Report-Only` appropriate for the environment.
4. Verify the nonce in the header matches the nonce on allowed scripts.
5. Inspect other HTML responses such as error pages, login pages, and SPA fallback routes.

Do not check only one asset request. The main document's CSP controls many resources loaded by that document; each document/iframe can carry its own policy.

### Generating Controlled Violations

On the lab page, attempt to load a script from a disallowed origin:

```js
const script = document.createElement("script");
script.src = "https://untrusted.test/probe.js";
document.head.append(script);
```

Under an enforced policy disallowing that host, the script must be blocked and the Console displays a CSP violation. Under Report-Only, the script may still load/run while the browser generates a report. Use only test URLs under your control and never introduce malicious code into the lab.

Test an inline handler on the lab page:

```html
<button onclick="console.log('inline handler')">Test inline handler</button>
```

If `script-src-attr 'none'` is enforced, the handler must not execute. Switch to `addEventListener` to confirm the compliant implementation works.

### Testing Directives by Function

- `connect-src`: call an allowed API and test an endpoint outside the policy.
- `img-src`: load a same-origin image and an image from a disallowed host.
- `frame-src`: test embedding an allowed iframe and a disallowed iframe.
- `frame-ancestors`: try embedding the application page from valid/invalid origins; inspect response headers on the embedded page.
- `form-action`: submit a form to an allowed origin and a disallowed lab host.
- `worker-src`: instantiate a worker from an allowed source and a disallowed source.
- `base-uri`: attempt inserting a `<base>` tag pointing to another host in the lab page.
- `object-src`: confirm plugins/objects do not load when set to `'none'`.

`frame-ancestors` controls who can embed the current page; `frame-src` controls where the current page can load iframes from. The two directives do not substitute for one another. `frame-ancestors` has no effect when declared via `<meta http-equiv>`; it must be sent in an HTTP response header.

If older browsers that do not enforce `frame-ancestors` must be supported, consider `X-Frame-Options: DENY` or `SAMEORIGIN` as a compatibility layer. `X-Frame-Options` cannot express multi-origin allowlists like `frame-ancestors`; avoid configuring conflicting headers.

## Testing with Playwright

Browser automation can verify headers, Console errors, and DOM behavior. The example below is a Playwright skeleton for the lab application:

```js
import { test, expect } from "@playwright/test";

test("CSP blocks script from disallowed origin", async ({ page }) => {
  const violations = [];
  page.on("console", (message) => {
    if (message.type() === "error" && /Content Security Policy/i.test(message.text())) {
      violations.push(message.text());
    }
  });

  const response = await page.goto("https://app.example.test/account");
  expect(response.headers()["content-security-policy"]).toContain("object-src 'none'");

  await page.evaluate(() => {
    const script = document.createElement("script");
    script.src = "https://untrusted.test/probe.js";
    document.head.append(script);
  });

  await expect.poll(() => violations.length).toBeGreaterThan(0);
});
```

Adapt this example to how the application records reports and handles browser engines. Do not rely solely on Console message text, as wording changes across browser versions. You can also assert that a marker created by the disallowed script does not appear while legitimate scripts still function.

Run tests for both enforce and Report-Only policies. In Report-Only mode, the test script's marker may appear because the browser does not block it; the test should confirm a report is generated with the proper disposition. In enforce mode, the marker must not appear.

## CSP Test Matrix

| ID | Scenario | Expected Result |
|---|---|---|
| CSP-01 | Permitted same-origin script | Loads and executes successfully |
| CSP-02 | Script from disallowed host | Blocked when enforced; reported under Report-Only |
| CSP-03 | Inline script without nonce/hash | Blocked when policy disallows inline |
| CSP-04 | Inline script with valid nonce | Executes |
| CSP-05 | Invalid or stale nonce | Blocked |
| CSP-06 | Nonce changes across two HTML responses | Each response uses a unique nonce |
| CSP-07 | Inline event handler | Blocked with `script-src-attr 'none'` |
| CSP-08 | `eval()` or `new Function()` | Blocked when `unsafe-eval` is absent |
| CSP-09 | Disallowed CSS/inline style | Blocked per style directives |
| CSP-10 | API in `connect-src` | Connection succeeds |
| CSP-11 | API outside `connect-src` | Connection is blocked |
| CSP-12 | Disallowed iframe | Blocked by `frame-src` or `frame-ancestors` per check direction |
| CSP-13 | Form submit to disallowed host | Blocked by `form-action` |
| CSP-14 | Object/embed | Blocked with `object-src 'none'` |
| CSP-15 | DOM sink without Trusted Types | Rejected when Trusted Types is enforced in supporting browsers |
| CSP-16 | Violation sent to report endpoint | Endpoint accepts valid schema, enforces size limits, and does not render HTML |
| CSP-17 | Error page or SPA fallback | Policy header remains present without breaking legitimate flows |
| CSP-18 | Service worker/worker | Loads from valid source per `worker-src` and related policies |

For each case, record route, browser/version, policy version, directive, disposition, load/execution result, and report ID if applicable. Redact URLs containing personal data or tokens from evidence.

## Common Misconfigurations

| Mistake | Consequence | Fix |
|---|---|---|
| `default-src *` or `script-src https:` | Permits overly broad script sources | Use exact allowlists, nonces/hashes, and host reviews |
| `unsafe-inline` in script-src | Reduces CSP's ability to stop inline XSS | Remove inline handlers, use nonces/hashes |
| `unsafe-eval` | Permits eval and string execution sinks | Upgrade/replace eval-dependent libraries |
| Static nonce | Attacker can reuse nonce if discovered | Generate fresh cryptographic per-response nonces |
| Cached or leaked nonce | Multiple clients share a nonce or nonce leaks | Control caching, logging, and templates |
| Declaring only `default-src` | Misses non-fallback directives | Explicitly declare `base-uri`, `form-action`, `frame-ancestors`, and required directives |
| Using `frame-src` to prevent clickjacking | Does not restrict who embeds the current page | Use `frame-ancestors` |
| Putting `frame-ancestors` in meta tag | Browsers ignore this directive in meta policies | Send via HTTP response header |
| Allowing broad CDN hosts | Scripts on trusted hosts may be abused | Pin versions, SRI, and narrow sources |
| Unbounded report endpoint | Vulnerable to spam or overload | Rate limit, cap body size, validate schema |
| Enforcing too early | Legitimate features break | Use Report-Only, analyze, and roll out in stages |
| Checking only the homepage | Other routes or error pages lack policy | Check all document responses and redirects |

## Pre-Release Checklist

- [ ] Inventoried script, style, image, font, API, frame, form, and worker sources.
- [ ] Policy reflects real requirements without broad wildcards.
- [ ] No inline handlers or `eval` remain outside reviewed exceptions.
- [ ] Nonces are generated randomly per response and never cached/leaked.
- [ ] Hashes are calculated over exact content and updated when code changes.
- [ ] `object-src`, `base-uri`, `frame-ancestors`, and `form-action` are properly declared.
- [ ] `connect-src`, `worker-src`, and resource directives reflect the architecture.
- [ ] Report-Only was observed and false positives were triaged.
- [ ] Report endpoint limits size, rate, schema, and access permissions.
- [ ] Trusted Types policy is narrow and uses a vetted sanitizer if applicable.
- [ ] Headers are present on routes, error responses, and required SPA fallbacks.
- [ ] Tested login, upload, payment, iframe, worker, and third-party integrations.
- [ ] Canary, monitoring, rollback, and owners are in place.

## Integrated Exercise

Deploy CSP for `https://app.example.test` meeting these requirements:

1. Primary JavaScript and CSS load only from the same origin.
2. Inline bootstrap scripts are permitted via random per-response nonces.
3. Disallow inline event handlers and `eval`.
4. API connections are permitted only to `https://api.example.test` (and same origin).
5. Disallow plugins/objects; allow form submissions only to the same origin.
6. The page cannot be embedded in iframes on other origins.
7. Workers load only from the same origin.
8. Enable CSP reporting and test the new policy in Report-Only before enforcing.

Follow this sequence:

1. Inventory resources using Network and the lab application's source code.
2. Create a Report-Only policy matching the requirements above.
3. Exercise login, profile read, profile update, upload, and preview flows.
4. Classify each report; fix code or add legitimate owned sources.
5. Eliminate inline handlers, inline styles, and eval via refactoring.
6. Implement per-response nonces, verifying header/HTML nonces match and rotate across responses.
7. Run safe XSS test payloads and confirm disallowed scripts are blocked.
8. Enable Trusted Types in supporting environments, handling sinks with a narrow policy or safe DOM APIs.
9. Switch policy to enforce in QA/canary; run the 18-case test matrix.
10. Monitor reports, frontend errors, and legitimate functions; keep rollback ready for regressions.

Deliverables include the resource inventory, Report-Only and enforced CSP policies, nonce generation implementation, report results, test matrix, redacted DevTools evidence, and rollout/rollback plan.

## Key Takeaways

- CSP is a server-sent policy restricting content sources and behaviors in the browser.
- Report-Only only observes; only enforced policies block violating content.
- Nonces must be random, per-response, and never cached or leaked.
- Hashes suit static inline code; any content change requires recalculating the hash.
- Remove inline handlers and `eval`; prefer same-origin script files, nonces/hashes, and safe DOM APIs.
- `frame-ancestors` restricts who may embed the page and must be sent via HTTP headers.
- Trusted Types requires narrow policies and sanitizers; it does not sanitize data automatically.
- CSP reports are untrusted data; rate-limit, validate, and protect the endpoint.
- Roll out in stages, test legitimate flows, and prepare a rollback path.
