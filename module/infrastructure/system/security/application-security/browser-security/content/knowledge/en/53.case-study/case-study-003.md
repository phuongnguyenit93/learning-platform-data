# Case study: DOM-based XSS

A customer support single-page application (SPA) lets users open search links shared via email. After a UI update, an attacker crafts a URL containing HTML in the fragment. When a victim opens the link, browser-side JavaScript reads the fragment and inserts the string into `innerHTML`. The browser parses the string as DOM nodes, allowing attacker-injected event handler code to run within the application's origin.

This is a **DOM-based Cross-Site Scripting (DOM XSS)** scenario. The vulnerability lives in the client-side data flow: untrusted data travels from a user-controlled source to a sink capable of interpreting HTML or JavaScript. The server may return only a completely valid HTML page and JavaScript file; the payload is injected into the DOM after the page loads.

This lesson analyzes how to detect, reproduce, assess impact, and remediate a DOM XSS incident in a same-origin web application. It focuses on the boundary between data and executable code in the browser while applying defense in depth using safe DOM APIs, Content Security Policy (CSP), and Trusted Types.

## 1. System context

The hypothetical application is hosted at `https://help.example.test`. The `/support` page runs an SPA providing a help-article search feature. So users can share search states without reloading the page, the app stores the search keyword in the URL fragment using the format `#q=...`.

Relevant components:

| Component | Responsibility | Notable considerations |
|---|---|---|
| URL fragment | Stores shareable search keywords | Users can craft arbitrary fragments; fragments are not sent in normal HTTP requests. |
| SPA JavaScript | Reads URL, updates search state, and renders results | Client code can turn data into HTML if unsafe APIs are used. |
| DOM | Displays keywords and results to the user | `innerHTML` instructs the browser to parse strings as markup. |
| Origin `https://help.example.test` | Security boundary of the page | Scripts executing in this origin can interact with same-origin resources under the page's privileges. |
| Search API | Returns matching articles | In this scenario the API does not reflect the payload; the bug triggers before an API call is needed. |

The intended normal flow is designed as follows:

```mermaid
flowchart LR
    A[URL fragment #q] --> B[JavaScript reads keyword]
    B --> C[Search state]
    C --> D[DOM displays results]
    D --> E[User reads content]
```

The bug occurs at the final step: the application intends to display a plain text string but uses an API that interprets that string as HTML.

## 2. Incident timeline

| Timestamp | Event | Investigation data |
|---|---|---|
| 09:00 | New SPA release deployed, adding keyword restoration from the URL fragment. | Commit, build artifact, and deployment timestamp. |
| 10:20 | User reports the support page renders unusual content after opening a search link. | Full URL, browser, screenshot, and occurrence timestamp. |
| 10:35 | Support team reproduces the behavior on a test profile. | Console, DOM snapshot, and Network log. |
| 11:00 | Security team discovers data from `location.hash` concatenated directly into `innerHTML`. | Call stack, source location, and sink location in code. |
| 11:30 | Search rendering is patched to use `textContent`; fix is deployed. | Diff, build hash, and post-deployment checks. |
| 13:00 | Regression testing completed; related sessions and telemetry reviewed. | Test results, logs, and incident closure decision. |

These milestones illustrate an investigation workflow. During a real incident, record timestamps in a unified timezone and distinguish when a user reported the issue from when the payload may first have been exploited.

## 3. Reproduction and tracing the data flow

### 3.1. Vulnerable code

The simplified snippet below simulates the flaw in the search results component:

```js
const params = new URLSearchParams(location.hash.slice(1));
const query = params.get('q') || '';

const results = document.querySelector('#search-results');
results.innerHTML = `<p>Search results for: ${query}</p>`;
```

`URLSearchParams` parses parameters and URL-decodes values. It does not make values safe for HTML insertion. When `query` contains markup characters, interpolation produces a complete HTML string. Assigning that string to `innerHTML` causes the browser to parse the markup and create corresponding DOM nodes.

### 3.2. Test URL

In a controlled test environment, the following URL confirms HTML injection behavior:

```text
https://help.example.test/support#q=%3Cimg%20src%3Dx%20onerror%3Dalert(document.domain)%3E
```

After decoding, `q` equals:

```html
<img src=x onerror=alert(document.domain)>
```

If the application renders the value via `innerHTML` and the CSP allows inline event handlers, the browser can create the image element, trigger an image load error, and run the handler. An `alert` dialog serves only as harmless execution proof in a test environment; never use test payloads to collect or exfiltrate data.

Whether the payload executes also depends on CSP, browser behavior, and rendering context. If CSP blocks inline handlers, the illustrative payload may not execute, yet passing untrusted data into an HTML sink remains a bug that must be fixed. Never treat a blocked test payload under CSP as proof that a sink is safe.

Fragments after `#` are not transmitted in standard HTTP requests. Consequently, server access logs may only show a request to `/support` without the payload string. That is why DOM XSS investigations must examine client code, user-opened URLs, the DOM, and client-side telemetry rather than only searching server logs for malicious strings.

### 3.3. Identifying source and sink

| Type | In this scenario | Why it matters |
|---|---|---|
| Source | `location.hash`, specifically parameter `q` | Attackers can craft links with arbitrary values. |
| Intermediate variable | `query` after `URLSearchParams` parsing | URL decoding is not HTML sanitization. |
| Sink | `results.innerHTML` | The browser interprets the string as markup. |
| Context | HTML content inside the results element | Data can create nodes and event attributes. |
| Exploitation conditions | Victim opens the URL on the affected origin and browser policy permits the injected behavior | Code running in the page context can exercise permissions held by the page. |

Data flow diagram:

```mermaid
flowchart TD
    A[Attacker-crafted link] --> B[location.hash]
    B --> C[URLSearchParams.get q]
    C --> D[Untrusted query string]
    D --> E[innerHTML]
    E --> F[Browser parses markup]
    F --> G[Unintended node or handler]
    G --> H[Code runs in application origin]
```

The deciding factor is not whether data arrives from a URL, form, or API. The bug occurs because untrusted data reaches a sink that interprets it as executable code or active structure. Other sources to audit include `location.search`, `location.pathname`, `document.referrer`, `postMessage`, `window.name`, Web Storage data, IndexedDB, and API responses. Data already persisted in the browser can still be untrusted if users or compromised content could previously write to it.

### 3.4. Distinguishing from reflected and stored XSS

| XSS type | Where payload is stored or transmitted | Typical execution point |
|---|---|---|
| Reflected XSS | Request is sent to server and reflected in the response | Server builds a response containing data not encoded for its context. |
| Stored XSS | Payload is persisted in a database or content system | A page later reads stored data and renders it unsafely. |
| DOM-based XSS | Data flow is processed client-side, e.g., from URL fragment to DOM | JavaScript reads a source and passes data into a dangerous sink. |

An application can contain multiple types of XSS simultaneously. DOM XSS describes where the dangerous data flow completes and triggers the flaw; do not classify solely by whether the payload appears in the URL. If server-supplied data also flows through JavaScript into a dangerous sink, evaluate both the data source and that rendering path.

## 4. Impact assessment

When a payload runs in `help.example.test`, code executes in the application's origin context. Specific impact depends on data displayed on the page, APIs the user is authorized to call, cookie configurations, and other protections.

Capabilities to evaluate:

- Reading DOM content visible to the current user, including displayed profile info or customer support data.
- Reading tokens or sensitive data stored in JavaScript variables, Web Storage, or other script-accessible locations.
- Sending same-origin requests on the user's behalf and performing actions permitted for that account.
- Modifying the UI to show fake forms, redirect users to phishing content, or falsify information.
- Reading same-origin request responses accessible to the page and exfiltrating data if network policies allow.

Cookies with the `HttpOnly` attribute cannot be read directly by JavaScript via `document.cookie`. Even so, XSS code running on the page can still issue same-origin requests; the browser can attach eligible cookies according to cookie and request rules. Thus, `HttpOnly` reduces cookie-value theft but does not prevent unauthorized actions taken over an existing authenticated session.

Do not assume XSS enables reading data from every other origin. Same-Origin Policy, CORS, sandboxing, and browser restrictions still apply. Determine precisely which data and APIs the affected application allows page scripts to access.

## 5. Investigation and evidence preservation

Before deploying fixes or clearing test data, record the details needed to establish scope:

1. Full URL opened by the user, including fragment; timestamp, timezone, browser, and app version.
2. Commit, build artifact, source maps (if available), release timestamp, and recent changes to the search component.
3. DOM snapshot or screenshot showing unexpected content; location of created nodes and related attributes.
4. Console logs, call stack, breakpoints, and source-to-sink location in JavaScript.
5. CSP response headers, CSP violation reports, Trusted Types configuration, and other security headers.
6. Client telemetry, API requests, account actions, and user reports within the exposure window.
7. Hash of the deployed bundle and artifact copies needed for analysis.

In DevTools, reproduce on a test profile and set a DOM breakpoint on the results container or a breakpoint at the `innerHTML` assignment line. Search across the codebase for sinks such as `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `srcdoc`, and script-creation APIs. Trace data backward to its source to see who controls the value and what transformations occur along the way.

If the application uses a framework, check escape-hatch APIs that bypass auto-escaping, such as `dangerouslySetInnerHTML` in React, `v-html` in Vue, or framework sanitizer bypass APIs. Automatic escaping of text interpolation in one place does not prove all other rendering paths are safe.

Store URLs, HAR files, DOM snapshots, and logs in an access-controlled evidence repository. They may contain identifiers, account details, customer data, or tokens. Never publicly share URLs containing personal data or unredacted HAR captures.

## 6. Root cause

The direct cause is code using `innerHTML` to display a value intended strictly as text. `URLSearchParams` parses URL parameters but is not an HTML filter. The data residing in the fragment does not make it trustworthy; users can edit fragments before loading a page or share crafted links.

Contributing factors increasing exploitability in this scenario include:

- Code review focused on restoring search state without reviewing source-to-sink flows.
- Testing used only ordinary keywords without special characters or markup strings.
- Missing, overly broad, or inline-event-permitting CSP.
- Absence of Trusted Types enforcement to catch arbitrary string assignments to HTML sinks in supporting browsers.
- Lack of consistent conventions on safe DOM APIs for plain text versus rich text.

Checking or stripping a handful of characters on input does not fix the root cause. The same data can traverse multiple distinct contexts; encoding must match the context, and for plain text content the best approach is an API that never interprets HTML.

## 7. Remediation

### 7.1. Fix the sink to display plain text

To display the search keyword, use `textContent`:

```js
const params = new URLSearchParams(location.hash.slice(1));
const query = params.get('q') || '';

const results = document.querySelector('#search-results');
const message = document.createElement('p');
message.textContent = `Search results for: ${query}`;

results.replaceChildren(message);
```

`textContent` inserts plain text and never parses the value as HTML. Characters like `<`, `>`, quotes, and tag-like strings render literally as text. `createElement()` builds an element with a code-controlled tag name; `textContent` assigns untrusted data strictly as text content.

If updating the text of an existing node, it can be written even more concisely:

```js
const message = document.querySelector('#search-message');
message.textContent = `Search results for: ${query}`;
```

Avoid replacing `innerHTML` with `outerHTML`, `insertAdjacentHTML`, or `document.write`, as those APIs still parse strings as markup. Likewise, do not write custom regexes to strip `<script>`: XSS can arise from event attributes, dangerous URLs, SVG, MathML, or other HTML constructs.

### 7.2. If the application genuinely needs rich text

Some applications must render rich text supplied by users or a CMS. In those cases, use a maintained sanitizer library, configure an allowlist matching product requirements, and update the dependency regularly. Allow only necessary elements, attributes, and URL schemes. Avoid permitting event handlers like `onerror` or `onclick`, unnecessary embedded tags, or `javascript:` URLs.

Example using DOMPurify bundled and managed as an application dependency:

```js
const safeHtml = DOMPurify.sanitize(untrustedMarkup, {
  ALLOWED_TAGS: ['p', 'strong', 'em', 'ul', 'ol', 'li', 'a'],
  ALLOWED_ATTR: ['href', 'title'],
});

richTextContainer.innerHTML = safeHtml;
```

This is only a minimal configuration example. Applications must test allowlists against real content, ensure link URLs use safe schemes only, and never mutate sanitized strings via subsequent concatenation or replacement. Sanitization must run at the boundary right before data enters an HTML sink.

When HTML is not needed, always prefer `textContent`. Sanitizers do not make every string safe for all contexts: HTML body, HTML attributes, URLs, CSS, and JavaScript follow different rules.

When a browser enforces `require-trusted-types-for 'script'`, directly assigning the `safeHtml` string to `innerHTML` in the example above will be blocked in browsers supporting enforcement. In that case, pass the sanitizer output through an approved Trusted Types policy as shown next.

### 7.3. Add Trusted Types for sink control

Trusted Types helps supporting browsers distinguish plain strings from values produced via a trusted policy when entering sensitive DOM sinks. When enforcement is enabled, direct string assignments to protected sinks can be blocked.

Example creating a policy strictly for sanitized rich text:

```js
const richTextPolicy = trustedTypes.createPolicy('app-rich-text', {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      ALLOWED_TAGS: ['p', 'strong', 'em', 'ul', 'ol', 'li', 'a'],
      ALLOWED_ATTR: ['href', 'title'],
      RETURN_TRUSTED_TYPE: false,
    });
  },
});

richTextContainer.innerHTML = richTextPolicy.createHTML(untrustedMarkup);
```

The policy returns sanitized data and the browser produces a `TrustedHTML` value from it. Policy names must match the CSP allowlist. Never create a pass-through "trust everything" policy like `createHTML: (input) => input`; doing so blesses unsafe data and negates Trusted Types protection.

Trusted Types does not sanitize on its own and does not replace secure coding. Manage policies centrally, review every policy call site, limit policy count, and test compatibility. Enforcement is currently best supported in Chromium; other browsers may lack support or differ, so safe DOM APIs must remain the foundation.

### 7.4. Strengthen CSP

CSP adds a defense layer to reduce the likelihood of injected script execution. Example starter policy for an app needing no inline scripts:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-{random-per-response}'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; require-trusted-types-for 'script'; trusted-types app-rich-text
```

The nonce value must be randomly generated per response and attached only to valid script tags requiring it. Never use a static nonce or place a nonce where an attacker can control it. If the app does not use Trusted Types or target browsers do not support it, deploy a policy aligned with your product's compatibility strategy; `require-trusted-types-for` and `trusted-types` directives are not uniformly supported across all browsers.

Do not add `'unsafe-inline'` just to keep legacy code running if inline scripts and event handlers can be removed. CSP does not replace fixing `innerHTML`: weak policies, misconfigurations, or future changes can allow payloads to run. Consider rolling out `Content-Security-Policy-Report-Only` first to gather violations and resolve valid dependencies before switching to enforcement.

### 7.5. Audit all similar flows

After patching the search component, audit other screens accepting data from URLs, `postMessage`, Web Storage, IndexedDB, or APIs and inserting it into the DOM. Establish a code review rule: use `textContent` for text; construct nodes with DOM APIs; pass dynamic HTML only through an approved sanitizer and explicit policy. Inspect shared components as well as branches displaying errors, alerts, filenames, or preview content.

## 8. Regression testing and post-deployment verification

Tests must prove that untrusted data stays as plain text and creates no unintended nodes or behaviors.

| Case | Test input | Expected result |
|---|---|---|
| Normal keyword | `how to reset password` | Displays exact keyword and search results. |
| HTML characters | `<b>test</b>` | Renders literally as text; no `b` element created. |
| Image tag with handler | `<img src=x onerror=alert(1)>` | No `img` element created from keyword; no handler executes. |
| Quotes and delimiters | `" ' < > &` | Does not break DOM structure or attributes. |
| URL-encoded string | Percent-encoded payload in fragment | After parsing, string still renders strictly as text. |
| Empty fragment or missing `q` | `#`, `#q=` | App handles empty state gracefully. |
| Malformed fragment | Invalid encoding or duplicate params | Does not crash page; selection precedence is well-defined. |
| Valid rich text | Paragraph with `strong`, `em`, `a` | Only allowlisted tags and attributes are preserved. |

Manual verification example on staging:

1. Open DevTools and clear prior test state.
2. Open the URL fragment with encoded `<b>test</b>`.
3. Verify the UI renders the literal string and the DOM has no `b` node created from the keyword.
4. Test an image string with an event handler in the test environment; confirm no image element is inserted and no unintended JavaScript runs.
5. Inspect Console, CSP reports, and Network for errors caused by the new policy or incompatible dependencies.
6. Retest across supported browsers and on a clean profile after deployment.

Automated tests can be added using Playwright or an equivalent browser test tool. Assertions should verify both visible text and DOM structure rather than merely checking that no `alert` dialog appears. Example assertion idea:

```js
// Pseudocode: adjust URL and selectors for the test application.
const probe = '<img src=x onerror="window.__xssProbe = true">';
await page.goto(`/support#q=${encodeURIComponent(probe)}`);

await expect(page.locator('#search-results')).toContainText(probe);
await expect(page.locator('#search-results img')).toHaveCount(0);
await expect.poll(() => page.evaluate(() => window.__xssProbe === true))
  .toBe(false);
```

This snippet is illustrative pseudocode; initialize `window.__xssProbe` in the fixture and adapt routes, selectors, and types to the application. Never introduce test payloads into real user environments.

After deployment, verify that the new bundle is served from both origin and CDN, hashes match build artifacts, no legacy code paths still feed `q` into dangerous sinks, and normal search workflows continue working. If the application uses a service worker or client-side caching, verify users do not continue receiving stale unpatched bundles.

## 9. Lessons learned

**Browser-supplied data must always be treated as untrusted.** URL fragments never traverse the server yet can drive client-side JavaScript flows. Their absence from server access logs does not reduce the need for investigation.

**Choose sinks based on rendering intent.** When plain text is needed, `textContent` is the right choice. Only use dynamic HTML when the product genuinely requires markup and a managed sanitizer is in place.

**Trace source-to-sink paths during review and testing.** Identify data sources, every transformation step, the final sink, and the context. Parsing or decoding functions are not XSS filters.

**CSP and Trusted Types strengthen defenses.** CSP restricts what scripts the browser may execute; Trusted Types governs data entering sensitive sinks on supporting browsers. Both require proper configuration, testing, and monitoring.

**Evaluate sessions and post-exploitation actions.** If malicious code may have executed within a user session, audit API requests and business activity. Revoke at-risk sessions or tokens based on evidence and coordinate with identity teams.

## 10. Incident closure checklist

- [ ] Recorded relevant URLs, fragments, timestamps, browsers, and application versions.
- [ ] Accurately identified source, sink, context, and execution conditions.
- [ ] Preserved artifacts, DOM snapshots, call stacks, CSP headers, and required telemetry.
- [ ] Replaced text sinks with `textContent` or safe DOM APIs.
- [ ] Applied a maintained sanitizer with allowlists and URL scheme checks if rich text is needed.
- [ ] Evaluated CSP and Trusted Types aligned with target browsers.
- [ ] Audited similar source-to-sink flows across the app and framework.
- [ ] Tested HTML strings, event handlers, encoded URLs, and edge cases.
- [ ] Verified clean bundles are served from origin/CDN and client caches do not hold vulnerable versions.
- [ ] Reviewed potentially affected sessions, requests, and business actions.
- [ ] Updated code review guidelines, regression tests, and CSP monitoring.

Close the incident only once search inputs are handled strictly as text, no execution paths remain through the identified sink, the clean release reaches users, and activity during the exposure window has been assessed.
