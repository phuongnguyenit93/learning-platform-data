# CSP test

Testing Content Security Policy (CSP) is the process of verifying that the browser actually enforces the policy an application intends to deploy. A CSP header that looks strict on paper is not enough to conclude an application is safe. You must inspect the policy on real responses, confirm legitimate resources still work, test behaviors that must be blocked, and evaluate paths that could weaken CSP effectiveness.

Within browser security, CSP is an important defense layer against Cross-Site Scripting (XSS), unintended resource loading, unauthorized page framing, and certain navigation or form-submission behaviors. CSP operates alongside Same-Origin Policy, CORS, cookies, Trusted Types, and other isolation mechanisms. It does not replace output encoding, input handling, access control, or CSRF protection.

The goal of CSP testing is to answer four questions: which policy is active, which resources are permitted, which behaviors are blocked, and whether an attacker could abuse a permitted source to execute code.

## Where is CSP applied?

Browsers receive CSP primarily via the `Content-Security-Policy` response header. Applications can send this header from a web server, reverse proxy, CDN, or framework. CSP can also be declared with an HTML `<meta>` tag, though that approach has limitations and cannot replace response headers in a complete security deployment.

Basic policy example:

~~~http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; form-action 'self'
~~~

This policy restricts multiple resource types to the same origin, disables plugin objects, limits `<base>` sources, prevents the page from being embedded in frames, and allows forms to submit only to the same origin. This is a starting example for testing; production policies must reflect the resources the application actually requires.

### Key points when reading a policy

- Directives such as `script-src`, `style-src`, `img-src`, `connect-src`, `font-src`, `media-src`, `object-src`, and several other fetch directives fall back to `default-src` when not declared explicitly.
- `base-uri`, `form-action`, and `frame-ancestors` do not fall back to `default-src`. If you need to restrict these behaviors, declare them explicitly.
- `frame-src` controls which frames the current page loads; `frame-ancestors` controls which websites may embed the current page. These two directives govern opposite directions.
- `Content-Security-Policy` enforces the policy. `Content-Security-Policy-Report-Only` only reports violations of that policy without blocking under the Report-Only policy.
- Multiple CSP headers or multiple policies apply simultaneously. The browser enforces all policies; additional policies can tighten restrictions, and later headers cannot loosen earlier ones.

When multiple infrastructure layers add headers, a valid application policy may be tightened further by a proxy or CDN policy. Conversely, an HTML page might receive different headers than an error page or redirect response. CSP tests must inspect the actual responses browsers receive across every critical flow.

## Defining test scope

Before testing, list application page types and flows: login pages, dashboards, user-generated content pages, payment pages, embedded iframe pages, worker pages, file download pages, and third-party integrations. Each type may need a different policy.

Document legitimate resources the application needs to load:

- First-party scripts and styles, plus inline scripts with nonces or hashes.
- Images, fonts, media, and resources from CDNs.
- `fetch`, XHR, WebSocket, and EventSource connections.
- Iframes, workers, manifests, and objects if still used.
- Form destinations and pages allowed to embed the application.

Record the environments to test: development, staging, production-like, target browsers, and browser versions. Avoid testing payloads or changing policies directly on production without authorization and a test plan. Use synthetic data, test accounts, and team-managed origins.

## Inspecting CSP on actual responses

Open DevTools, select the **Network** tab, and reload the page. Select the **Document** request and inspect **Response Headers**. Verify:

1. The response carries `Content-Security-Policy` or `Content-Security-Policy-Report-Only` as designed.
2. Key directives are present and not overwritten by reverse proxy or CDN configuration.
3. No unexpected second CSP header is present.
4. Error pages, login pages, redirect pages, and special routes also carry appropriate policies.
5. The header is sent on real HTML responses; configuring it in source files or on a different route does not prove the browser received it.

You can quickly inspect responses with `curl`:

~~~bash
curl -sS -D - -o /dev/null https://app.example.test/
~~~

This command prints response headers of a `GET` request and discards the body. Verify the exact hostname, path, and login state of the flow being assessed; `HEAD` responses, unauthenticated requests, or other routes may return different headers.

If the application declares CSP via `<meta http-equiv="Content-Security-Policy">`, check the tag's position in HTML and the limitations of meta policies. Several directives, including `frame-ancestors`, have no effect via meta tags; `Content-Security-Policy-Report-Only` cannot be enabled via meta either. For critical security policies, configure via HTTP response headers.

## Testing permitted and blocked behaviors

A solid CSP test includes both positive and negative tests. Positive tests prove legitimate functionality still works; negative tests prove the browser blocks out-of-policy behavior.

| Test group | Legitimate behavior that must run | Behavior that must be blocked |
|---|---|---|
| Scripts | Same-origin scripts or scripts with valid nonce/hash | Inline scripts without granted nonce/hash, `eval` when disallowed, scripts from unlisted hosts |
| Styles | Legitimate stylesheets and permitted styles | Inline styles or stylesheets from disallowed sources |
| Images and media | Approved images, fonts, and media | Resources from disallowed hosts or unexpected schemes |
| Connections | Declared APIs, WebSockets, and EventSource | `fetch` or connections to origins outside `connect-src` |
| Frames | Frames loaded from allowed sources if needed | Disallowed websites embedding the page when `frame-ancestors` restricts it |
| Forms | Forms submitting to valid endpoints | Form submissions to disallowed origins |
| Base URL | Legitimate `<base>` tag if needed | `<base>` tag injected by untrusted content |
| Workers and objects | Legitimate workers per design | Workers or objects from out-of-policy sources |

Do not merely observe Console violation messages. Verify actual behavior: blocked scripts do not execute, restricted requests do not complete, disallowed frames cannot embed, and forms do not submit to out-of-policy destinations. Console logs are useful evidence yet must be combined with page state, Network, and test assertions.

## Testing scripts, nonces, and hashes

Scripts are central to CSP for XSS prevention. A policy built on nonces or hashes is generally stronger than a broad host allowlist or `'unsafe-inline'`.

### Testing nonces

A nonce is a random value generated by the server for a single HTML response. The same nonce must appear in the CSP header and on inline script tags permitted to run. Nonces must be sufficiently random, unpredictable, and regenerated for each newly generated HTML response.

Example generating a nonce in Node.js:

~~~javascript
import { randomBytes } from 'node:crypto';

function renderPage(req, res) {
  const nonce = randomBytes(16).toString('base64');

  res.setHeader(
    'Content-Security-Policy',
    `default-src 'self'; script-src 'self' 'nonce-${nonce}'; object-src 'none'; base-uri 'self'`
  );
  res.setHeader('Cache-Control', 'no-store');

  res.render('page', { nonce });
}
~~~

Legitimate script tags in the template can use the passed nonce:

~~~html
<script nonce="{{nonce}}">
  window.appBootstrapped = true;
</script>
<script>
  window.untrustedInlineCodeRan = true;
</script>
~~~

In a real template engine, use safe escaping syntax and inject the nonce from the same response into both header and markup. The first script is permitted to run; the second lacks a nonce and must be blocked unless another source permits it.

Checks to perform:

- The nonce in the header matches the nonce attribute on legitimate scripts in the HTML response.
- Inline scripts without valid nonces or hashes are blocked.
- Nonces are not hardcoded static strings or reused across freshly generated HTML responses.
- Caching does not serve stale HTML with an old nonce while headers or content changed. If caching is used, design consistent per-response nonce generation and distribution.
- Never grant nonces to scripts whose content or source is user-controlled.

A nonce is not a secret that protects the application once arbitrary JavaScript is already running. Its purpose is enabling the browser to distinguish server-authorized scripts from unauthorized inline scripts during document parsing.

### Testing hashes

A hash source permits a specific inline script block to run when its content matches the policy's hash. Even a single whitespace or character difference in script contents breaks the hash match. Verify hashes are computed from the exact final bytes sent by the server.

Directive format example:

~~~http
Content-Security-Policy: script-src 'self' 'sha256-BASE64_HASH_OF_SCRIPT'; object-src 'none'; base-uri 'self'
~~~

Do not use this placeholder string in production. The build pipeline must compute hashes from exact script content and update the policy accordingly. If the app uses external scripts with Subresource Integrity, verify both `integrity` and CSP hash sources per target browser rules.

### Testing policy-weakening keywords

Inspect and evaluate these values carefully:

- `'unsafe-inline'` can permit inline scripts or styles unprotected by nonces/hashes. When `script-src` includes a nonce-source or hash-source, modern browsers normally ignore `'unsafe-inline'`; keeping it can still weaken fallback behavior on older browsers and cause confusion when policies change.
- `'unsafe-eval'` enables string execution mechanisms such as `eval()` or `new Function()` in affected contexts.
- Host wildcards, broad schemes like `https:`, or CDNs hosting third-party-controlled content can widen the script surface.
- `data:` in `script-src` can introduce unwanted execution paths; never add it just to make one feature work.

Do not remove a keyword blindly just because an analyzer flagged it. Identify which library or feature depends on it, replace it with a safer implementation, and re-test.

## Testing script loaders and strict-dynamic

Modern applications may use a script loader to load modules or child scripts. When a policy combines nonces/hashes with `'strict-dynamic'`, CSP3-supporting browsers propagate trust from a nonce/hash-approved script to scripts it loads dynamically. In browsers supporting `'strict-dynamic'`, host allowlists and scheme sources within the same `script-src` may be ignored for script-loading decisions under this mechanism.

Therefore, testing should focus on the script loader:

1. Is the nonce/hash-approved script loader trusted and reviewed code?
2. Can URLs passed to the loader be controlled by user input or the DOM?
3. Does the loader enforce a clear allowlist of module names or script paths?
4. Could the loader be abused to load scripts from attacker-controlled hosts?
5. Does behavior across `'strict-dynamic'`-supporting and non-supporting browsers match the intended fallback?

A typical risk is a nonced loader reading a script URL directly from a query string and creating a `<script>` tag. CSP may trust the loader and the child script it inserts. Thus, a nonce does not automatically make all dynamically loaded scripts safe; the loader's URL selection logic must be tested as part of the trust boundary.

## Checking critical directives

### `object-src` and `base-uri`

For modern applications, `object-src 'none'` is typically recommended to block unnecessary plugin/object content. `base-uri 'self'` or `base-uri 'none'` restricts where `<base>` tags may point, reducing the risk of injected `<base>` tags altering relative URL resolution.

Test using a fixture page containing an `<object>` or `<embed>` from an external source and a `<base>` tag pointing to a test origin. Confirm the browser blocks the behavior or prevents URL resolution changes per policy. No dangerous plugins need to be installed; verify enforcement through events and DOM behavior.

### `frame-ancestors` and clickjacking protection

`frame-ancestors` defines which origins may embed the current document. Example:

~~~http
Content-Security-Policy: frame-ancestors 'none'
~~~

Test from a cross-origin test page creating an iframe pointing to the application. With `'none'`, the browser must block embedding. With `'self'`, only same-origin pages may act as ancestors per policy. If the application must be embedded by a partner portal, specify that exact origin and test nested multi-level frames as well.

`frame-ancestors` must be sent via HTTP response headers; declaring it in meta tags has no effect. Check compatibility with legacy `X-Frame-Options` if the system still sends it. CSP `frame-ancestors` is the modern mechanism for ancestor control; do not assume legacy headers cover every scenario.

### `form-action` and `connect-src`

`form-action` restricts where forms may submit. Try submitting a form to an unlisted origin and verify the browser blocks it. This directive helps mitigate unintended data submission yet does not replace CSRF tokens, `SameSite` cookies, or server-side authorization checks.

`connect-src` restricts API communications such as `fetch`, XHR, WebSocket, EventSource, and Beacon per CSP rules. Test every required endpoint, especially when the app uses multiple APIs, analytics, telemetry, or real-time services. A blocked endpoint can break functionality even if scripts still run.

### `frame-src`, `worker-src`, and other resource sources

Check iframes loaded by the page via `frame-src`, workers via `worker-src`, images via `img-src`, fonts via `font-src`, media via `media-src`, and stylesheets via `style-src`. Do not assume `default-src` covers every directive; verify specific fallbacks and declare security-sensitive directives explicitly.

## Testing Report-Only and violation reporting

`Content-Security-Policy-Report-Only` is useful when trialing a new policy without breaking functionality yet. Verify:

- The Report-Only header appears on the tested responses.
- Violating actions generate events or reports as supported by the browser.
- Resources are not blocked solely by the Report-Only policy.
- Switching to `Content-Security-Policy` blocks the exact same violations in the browser.
- The reporting endpoint handles malformed payloads, large batches, duplicate reports, and spoofed reports safely.
- Reports minimize sensitive data and do not generate excessive alert noise.

Example configuration using the newer Reporting API while retaining `report-uri` for older browsers during transition:

~~~http
Reporting-Endpoints: csp="https://reports.example.test/csp"
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; report-to csp; report-uri https://reports.example.test/csp
~~~

Do not treat the absence of reports as proof that no violations exist. Browsers may not support a report type, reports may be delayed or dropped when devices go offline, and the endpoint may reject requests. Use DevTools and direct behavioral tests to confirm the policy.

## Automating CSP tests with Playwright

Response headers and browser behavior can be verified in pipelines. The example below assumes the app provides a fixture route `/__test/csp-inline` returning a page with one validly nonced script and one unnonced inline script. Fixture routes should exist only in test environments.

~~~javascript
import { test, expect } from '@playwright/test';

test('serves the expected CSP header', async ({ request }) => {
  const response = await request.get('/__test/csp-inline');
  expect(response.ok()).toBeTruthy();

  const csp = response.headers()['content-security-policy'];
  expect(csp).toContain("object-src 'none'");
  expect(csp).toContain("base-uri 'self'");
  expect(csp).toContain('script-src');
  expect(csp).not.toContain("'unsafe-eval'");
});

test('allows a nonce script and blocks an unapproved inline script', async ({ page }) => {
  await page.addInitScript(() => {
    window.__cspEvents = [];
    document.addEventListener('securitypolicyviolation', (event) => {
      window.__cspEvents.push({
        directive: event.effectiveDirective,
        blockedURI: event.blockedURI,
        disposition: event.disposition
      });
    });
  });

  await page.goto('/__test/csp-inline');

  await expect.poll(async () => page.evaluate(() => window.allowedScriptRan === true))
    .toBe(true);

  const result = await page.evaluate(() => ({
    blockedScriptRan: window.blockedScriptRan === true,
    violations: window.__cspEvents
  }));

  expect(result.blockedScriptRan).toBe(false);
  expect(result.violations.some((item) =>
    item.directive === 'script-src' || item.directive === 'script-src-elem'
  )).toBe(true);
});
~~~

This is a skeleton example; add TypeScript global types and matching fixtures in your application. If the browser does not emit events within the expected timeframe, check Console, headers, and actual HTML before concluding. Never use `page.evaluate()` to prove whether an inline script in the document is blocked or allowed by CSP: automation evaluate calls run through a privileged control interface and do not accurately simulate how the parser handles script tags.

Add additional tests for nonce rotation, `frame-ancestors`, `form-action`, `connect-src`, `worker-src`, and CSP on login and error routes. Checking header strings alone does not prove full browser behavior.

## Common testing mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Checking headers without loading pages | Unknown whether scripts or resources are actually blocked | Verify both response and runtime in the browser |
| Adding `'unsafe-inline'` as a quick fix | Weakens protection against inline XSS | Move to nonces/hashes and refactor inline scripts |
| Allowing an entire CDN or `https:` | May trust untrusted scripts on permitted hosts | Narrow sources, use nonces/hashes, audit script loaders and SRI |
| Forgetting `base-uri` | Injected `<base>` tags can alter relative URLs | Declare `base-uri 'self'` or `'none'` |
| Forgetting `object-src` | Plugin/object content may load on supporting browsers | Declare `object-src 'none'` when unneeded |
| Confusing `frame-src` and `frame-ancestors` | Controls the wrong framing direction | Test both frames loaded by the page and ancestors framing the page |
| Promoting Report-Only to enforce too early | Legitimate features may break | Triage reports, refine policy, and roll out in stages |
| Believing CSP replaces output encoding | XSS can still occur via permitted contexts or sources | Combine proper encoding, sanitization, and data controls |
| Testing only one browser | Misses directive support and reporting differences | Test across target browser matrix |

## Pre-release CSP testing workflow

1. Inventory legitimate application resources and flows, identifying third-party origins genuinely needed.
2. Inspect current policies, duplicate headers, and where headers are added across app, proxy, or CDN.
3. Deploy the new policy in Report-Only on staging or a pilot user group.
4. Analyze reports, cross-referencing Network and source code; add sources only with clear functional justification.
5. Test nonces/hashes, script loaders, `strict-dynamic` if used, frame/form/connect directives, and required resources.
6. Run negative tests with benign fixture payloads to confirm blocked behavior.
7. Roll out enforcement in stages, monitoring functional errors with a rollback plan ready.
8. Archive the released policy, test results, browsers/versions, routes, and approved exceptions for comparison on future updates.

## CSP test checklist

- [ ] Inspected CSP on actual HTML responses of critical routes.
- [ ] Checked policies from app, proxy, CDN, and duplicate CSP headers.
- [ ] Verified critical directives and `default-src` fallbacks.
- [ ] Tested that legitimate resources continue working.
- [ ] Inline scripts without granted nonces/hashes are blocked.
- [ ] Nonces are randomly generated, match header/markup, and are not improperly cached.
- [ ] Hashes are computed from exact script content and updated when content changes.
- [ ] Reviewed `'unsafe-inline'`, `'unsafe-eval'`, wildcards, and broad host allowlists.
- [ ] Tested script loaders and `strict-dynamic` if used by the policy.
- [ ] Tested `object-src`, `base-uri`, `frame-ancestors`, `form-action`, `connect-src`, and workers if used.
- [ ] Report-Only tested prior to enforcement and reporting endpoint handles input safely.
- [ ] Tested across target browsers and special routes.
- [ ] Test results include runtime evidence, not just header strings.

## Self-check questions

1. Why are `frame-src` and `frame-ancestors` not interchangeable?
2. When is `default-src` used as a fallback, and which directives must be declared explicitly?
3. How must nonces be generated and attached to responses for CSP to work properly?
4. Why can a nonced script loader still pose risks if it accepts URLs from untrusted data?
5. How does CSP Report-Only differ from an enforcing policy in browser behavior?
6. Why do CSP tests require both positive and negative testing plus verification in real browsers?

A CSP only has value when browsers enforce the intended policy across the pages and flows users actually rely on. Inspect response headers, script sources, runtime behavior, dynamic loading paths, and functional impact. After release, continue monitoring reports and re-run key tests whenever templates, dependencies, CDNs, or frontend architecture change.
