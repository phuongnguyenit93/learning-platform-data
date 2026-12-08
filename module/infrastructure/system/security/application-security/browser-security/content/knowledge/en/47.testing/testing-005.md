# XSS test: testing Cross-Site Scripting in web applications

## Learning objectives

After this lesson, learners can:

1. Distinguish reflected XSS, stored XSS, and DOM-based XSS.
2. Identify data sources, transformation steps, and insertion sinks.
3. Design test cases by HTML, attribute, URL, JavaScript, CSS, and DOM context.
4. Use benign test payloads to confirm HTML injection and JavaScript execution.
5. Test XSS in forms, URLs, search results, stored content, iframes, and messages.
6. Use DevTools to trace requests, DOM mutations, call stacks, and CSP errors.
7. Distinguish output encoding, sanitization, CSP, and Trusted Types.
8. Assess the impact of XSS on cookies, Web Storage, sessions, and user actions.
9. Build regression tests and report reproducible findings.
10. Verify fixes by testing both attack payloads and valid data.

> **Context:** The Browser Security module analyzes security boundaries between the browser, origins, cookies, and web applications to understand Same-Origin Policy, CORS, and isolation mechanisms; it also practices defending against XSS, CSRF, and clickjacking using CSP, Trusted Types, and security headers. XSS occurs when untrusted data enters an execution or markup context without proper handling. Testing must trace data from source to sink, confirm executability, and evaluate origin/session boundaries.

## 1. What is an XSS test?

Cross-Site Scripting (XSS) is a class of flaws allowing attacker-controlled data to become markup or script processed by the browser inside an application's page. When XSS executes within the application's origin, the code can interact with the DOM, read data JavaScript is permitted to read, and send requests with the browser's current privileges.

XSS testing is a controlled verification process to determine:

- Whether untrusted data enters the page.
- Whether the application encodes or sanitizes appropriately for the context.
- Whether the browser creates unintended markup.
- Whether event handlers or JavaScript execute.
- Whether CSP or Trusted Types detect/block unsafe sinks.
- Across which reloads, other accounts, other tabs, or business flows the flaw is reproducible.

Do not conclude XSS exists merely because a script tag string appears on the page. Determine whether the browser parsed it into markup and can execute scripts or event handlers, or merely rendered the string as text.

### HTML injection differs from JavaScript execution

If a payload creates an HTML element without running JavaScript, it may be HTML injection. This is still an issue to evaluate, though its severity and impact differ from XSS with script execution.

Conversely, a `<script>` tag payload may not execute in certain sinks such as `innerHTML`, whereas event handlers or dangerous URLs can execute. Therefore, tests must fit the sink and execution context.

## 2. Classifying XSS

### Reflected XSS

Data from a request is reflected into the current response without context-appropriate encoding.

Example flow:

    Browser request:
      GET /search?q=TEST_MARKER

    Server response:
      <p>Results for: TEST_MARKER</p>

If the application inserts the query unsafely into HTML, the payload may be parsed and executed by the browser when a victim opens the URL.

Common sources:

- Query parameters.
- Path parameters.
- Form fields.
- Headers reflected by the application.
- Error messages or debug pages.

### Stored XSS

Malicious data is stored in a database, CMS, comment, profile, ticket, or other system and later displayed to users in a subsequent request.

Example:

1. User A saves content inside a comment.
2. The server stores the comment.
3. User B opens the comment listing page.
4. The content is rendered unsafely and may execute in User B's browser.

Stored XSS can affect multiple users or groups with higher privileges than the user who entered the data.

### DOM-based XSS

DOM-based XSS occurs when client-side JavaScript reads untrusted data and passes it into a dangerous sink.

Common sources:

- `location.search`, `location.hash`, and `location.href`.
- `document.referrer`.
- `window.name`.
- `postMessage` `event.data`.
- `localStorage`, `sessionStorage`, and IndexedDB.
- Data from APIs or user-controlled DOM.

Common sinks:

- `innerHTML`, `outerHTML`, and `insertAdjacentHTML`.
- `document.write()`.
- `eval()` or `new Function()`.
- `setTimeout()`/`setInterval()` with code strings.
- Event handler attributes or dangerous URLs.

DOM XSS may not require the server to reflect payloads in HTML. Inspecting HTML responses alone can miss this flaw.

### Server-side and client-side XSS can coexist

A value may be stored on the server, returned via JSON, and then unsafely inserted into the DOM by the frontend. When classifying findings, record both the data source and the final sink; do not rely solely on where the payload was entered.

## 3. Source → transform → sink

A practical working model:

    Untrusted source
          |
          v
      Transform
   (validate/encode/
    sanitize/parse)
          |
          v
       DOM sink
          |
          v
    Browser parsing
          |
          v
    Markup or script

### Source

A source is data that can be influenced by users, external websites, or other systems:

- Search terms.
- Comments/profiles/messages.
- Query or fragment in a URL.
- API responses.
- Content from a CMS.
- `postMessage` from an iframe.
- Data stored in browser storage.

### Transform

Transform is the processing applied before data enters a sink:

- Validate against schema and length limits.
- Encode according to the output context.
- Sanitize HTML using an appropriate library if the product permits rich text.
- Parse URLs and allowlist schemes/hosts.
- Strip disallowed fields or structures.

Input validation does not replace output encoding. A schema-valid string can still contain special characters when placed into HTML.

### Sink

A sink is an API or location where the browser interprets data as markup, script, URL, or style. A value safe in a text node may be unsafe when placed inside an attribute or JavaScript string.

When auditing code, locate sinks first, then trace data back to sources and identify which transforms were applied.

## 4. Preparing a safe test environment

Test only applications, accounts, tenants, and systems you are authorized to assess. Prefer local or staging environments with synthetic data.

### Preparation

1. Choose a test application where flaws can be reproduced.
2. Create a low-privilege test account and a content-viewing account.
3. Use synthetic data; never use production cookies, tokens, or PII.
4. Record browser/version, URL, build, and test timestamp.
5. Open DevTools before performing actions.
6. Define how to clean up test data after completion.

### Scope to agree upon

- Authorized endpoints and routes.
- Forms or fields permitted for payload entry.
- Whether stored content may be created.
- Whether testing with a second account is permitted.
- Whether request rate limits apply.
- How to report immediately if real users could be affected.

Do not test payloads that steal cookies, tokens, capture screenshots, or exfiltrate data to external domains. Labs need only local markers to confirm whether the browser executed code.

## 5. Benign payloads to confirm results

Payloads must be chosen by context. Start with a text marker, then check markup, and finally confirm execution via a local, non-destructive action.

### Text marker

    XSS_TEST_2026_01

Markers help locate data across responses, DOM, Network, and storage. They do not by themselves prove XSS.

### Testing HTML injection

In staging:

    <b data-xss-test="1">XSS_MARKER</b>

If the page displays bold text and Elements shows a `b` element was created, data was parsed as HTML. This is evidence of HTML injection; check further for script execution to classify XSS.

### Testing event handlers with a local marker

In a lab page under your control, you can use the following payload to set a harmless DOM attribute:

    <img src="/__xss_test_missing_image__"
         onerror="document.documentElement.dataset.xssTest='executed'">

After the browser processes the event, inspect in Console:

    document.documentElement.dataset.xssTest

The value `executed` indicates the handler ran. The failing image request only triggers the error event inside the lab environment; do not use an image URL pointing to an external server.

The payload may be blocked by CSP due to inline event handlers. In that case, inspect Console and CSP reports to see whether code was blocked or never parsed into the DOM. Never disable CSP in production to force payloads to run.

### Why not use only `<script>` tags?

Example:

    <script>document.documentElement.dataset.xssTest='executed'</script>

Scripts inserted via `innerHTML` often do not execute as many expect. If a test uses only `<script>` tags and sees no marker, that is insufficient to conclude a sink is safe. Choose payloads matching the sink type and parser behavior.

### Testing attribute context

If data is inserted into an HTML attribute, test whether quotes escape the attribute. Use benign markers and inspect Elements structure; run event handler tests only in controlled lab pages.

Do not copy payloads from one context to another without adjustment. A payload valid for HTML text may not apply to quoted attributes, URLs, or JavaScript strings.

## 6. Testing reflected XSS

### Step 1 — Locate data entry points

Check:

- Search boxes.
- Filter and sort parameters.
- Error messages.
- URL paths/queries.
- Form validation messages.
- Pages displaying filenames or usernames.

Enter a text marker and identify where the value appears.

### Step 2 — Trace requests

1. Open DevTools → Network.
2. Enable **Preserve log** if the request navigates the page.
3. Submit or open the test URL.
4. Select the relevant request.
5. Inspect Query String Parameters, Form Data, or Request Payload.
6. Check whether the response reflects the marker.

Do not export HAR files containing cookies or `Authorization` headers without redaction.

### Step 3 — Compare response and DOM

Compare:

- Response body in Network.
- DOM after JavaScript runs in Elements.
- Values displayed in the UI.

If the response was encoded yet the DOM later creates markup, a DOM-based sink may exist during client-side rendering.

### Step 4 — Check context

Identify whether the marker lands inside:

- An HTML text node.
- A quoted attribute.
- A URL attribute.
- An inline script.
- CSS.
- A template or JSON embedded in HTML.

Use the corresponding payload to test parser boundaries. Do not merely check whether the string appears.

### Step 5 — Confirm and document

Record:

- Tested URL/parameter, with sensitive data removed.
- Relevant request and response.
- DOM node or sink.
- Whether HTML injection occurred.
- Whether JavaScript execution occurred.
- Whether CSP blocked it.
- Affected accounts and roles.

## 7. Testing stored XSS

Stored XSS requires testing entry, storage, and every display location.

### Step 1 — Choose a persisted field

Examples:

- Comment.
- Profile display name.
- Ticket description.
- Product review.
- CMS content.
- User-supplied filename or metadata.

Use only authorized test features and benign marker content.

### Step 2 — Store the marker

1. Log in as test user A.
2. Enter a text marker or HTML marker into the test field.
3. Save the content.
4. Record the record ID and timestamp.
5. Never use payloads capable of sending data externally.

### Step 3 — Open in another context

1. Open the listing page as test user B if permitted.
2. Open detail pages, admin pages, or previews displaying the same data.
3. Inspect Elements and Console.
4. Check whether each view handles the data identically.

A field encoded on the detail page yet unencoded on an admin page can still create stored XSS in another context.

### Step 4 — Check data lifecycle

- Reload the page.
- Open a new tab.
- Log out and log back in.
- Open search or listing pages referencing the same record.
- Check email notifications or exports only when within authorized scope.

Do not leave test payloads stored longer than necessary. Delete saved records using approved procedures and verify copies have been cleaned up.

### Impact assessment

Stored XSS can affect other viewers. Clearly document who can view the record, which roles are affected, and which routes render the payload.

## 8. Testing DOM-based XSS

DOM XSS typically requires tracking JavaScript runtime rather than solely inspecting HTML responses.

### Step 1 — Identify sources

Inspect code and runtime for:

    location.search
    location.hash
    location.href
    document.referrer
    window.name
    event.data
    localStorage
    sessionStorage

These are examples of potentially untrusted sources. Reading a source does not by itself create XSS; there must be a data path to a dangerous sink.

### Step 2 — Locate sinks

Search source code for:

    innerHTML
    outerHTML
    insertAdjacentHTML
    document.write
    eval
    new Function
    setTimeout(string)
    setInterval(string)

Also check:

- `setAttribute` with data-controlled attribute names.
- `href`/`src`/`action`/`formAction` and URL schemes.
- Template engines or framework escape modes.
- APIs creating script/style/link elements.

### Step 3 — Trace the call stack

1. Open Sources.
2. Use global search to find suspect sinks.
3. Set breakpoints before sinks or DOM mutation breakpoints on relevant nodes.
4. Reproduce entering the marker.
5. Inspect the call stack and values right before DOM insertion.
6. Verify whether transforms properly encode/sanitize for the context.

Do not log entire objects containing tokens to the Console. Inspect only needed variables or properties.

### Step 4 — Test URL sources

Test markers in the query or fragment of a lab page. Queries are sent to the server in requests; fragments are normally not sent in standard HTTP requests yet JavaScript can read `location.hash`.

If a marker from the fragment reaches `innerHTML` and creates markup, that is a DOM injection path requiring evaluation.

### Step 5 — Test postMessage

If the application receives messages from iframes or other windows:

- Verify `event.origin`.
- Verify `event.source` when needed.
- Validate schema and data types.
- Never pass `event.data` directly into `innerHTML`.
- Accept only allowlisted message types.

Example of safe text handling:

    window.addEventListener("message", (event) => {
      if (event.origin !== "https://widget.example.test") {
        return;
      }

      if (
        !event.data ||
        event.data.type !== "STATUS_TEXT" ||
        typeof event.data.text !== "string"
      ) {
        return;
      }

      statusElement.textContent = event.data.text;
    });

Origin allowlists must match the exact trusted origin; never use substring checks such as `includes("example.test")`.

## 9. Testing by output context

Encoding must match where data is inserted. No single escape function is safe for every context.

| Context | Preferred handling | What to verify |
| --- | --- | --- |
| HTML text | HTML entity encoding or `textContent` | Markup characters render as text |
| Quoted HTML attribute | Attribute encoding and fixed quotes | Data cannot break out of the attribute |
| URL attribute | Parse URL, allowlist scheme/host, encode components | `javascript:` or off-policy schemes rejected |
| JavaScript string | Avoid inline JS; if required, use a context-appropriate serializer/encoder | Data cannot break out of the string or create statements |
| CSS value | Avoid placing input in CSS; use property and value allowlists | Cannot inject unintended rules or URLs |
| Rich HTML | Tested allowlist sanitizer | Strips scripts, event handlers, and disallowed structures |
| DOM node | `textContent`/`createElement` | Input is not parsed as HTML |
| JSON response | JSON serializer and proper `Content-Type` | JSON is not manually concatenated into HTML scripts |

### HTML text

Unsafe:

    output.innerHTML = userInput;

Safe when only plain text is needed:

    output.textContent = userInput;

### Attributes

Prefer creating elements and assigning fixed attributes:

    const image = document.createElement("img");
    image.alt = userProvidedAlt;
    image.src = validatedImageUrl;

Never use user data to determine attribute names, especially attributes starting with `on`.

### URLs

Parse and allowlist:

    function safeLink(value) {
      const url = new URL(value, location.origin);
      const allowedOrigins = new Set([
        location.origin,
        "https://docs.example.test"
      ]);

      if (!allowedOrigins.has(url.origin)) {
        throw new Error("URL scheme is not allowed");
      }

      return url.href;
    }

The example above illustrates restricting schemes via origin; production applications should define explicit scheme and host allowlists and prevent arbitrary URLs from navigating to untrusted destinations.

### JavaScript context

Do not concatenate user data into inline scripts:

    const script = "const name = '" + userInput + "';";

Prefer passing data via JSON responses, properly encoded data attributes, or object properties; avoid generating source code from strings.

### CSS context

Do not concatenate user data into style text or CSS rules. Use class allowlists or assign validated properties:

    element.style.color = allowedColors.has(color)
      ? color
      : "inherit";

## 10. Output encoding and sanitization

### Output encoding

Encoding converts special characters into forms not interpreted as syntax by the target context's parser.

HTML text example:

    < becomes &lt;
    > becomes &gt;
    & becomes &amp;
    " becomes &quot;
    ' becomes &#x27;

This is for HTML context. Do not reuse the same encoder for JavaScript, CSS, or URL contexts.

### Encode at output

Data should be encoded when rendered into the target context rather than encoded once on input and reused across multiple contexts. The same value may appear in text, attributes, or URLs; each place has its own rules.

### Sanitization for rich text

If the product must allow HTML such as bold, links, or lists, use a maintained sanitizer configured with a clear allowlist:

- Allowed elements.
- Allowed attributes.
- Allowed URL schemes.
- No event handlers.
- No `script`, `object`, `embed`, or unnecessary structures.
- Check SVG/MathML if the product does not need them.

Sanitizers must stay updated and properly configured. Never write custom regexes to strip `<script>` tags and assume HTML is clean.

### Avoid arbitrary double sanitization

Repeated sanitizing/encoding can corrupt content or create false confidence that data is safe in all contexts. Store data in a business-appropriate form and process it at output according to context.

## 11. Checking CSP in XSS tests

Content Security Policy is a supplemental defense layer restricting script sources and certain execution behaviors. CSP does not replace output encoding or sanitization.

### Checking response headers

In Network, select the document response and inspect:

    Content-Security-Policy

Example policy with nonce:

    Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-RANDOM_PER_RESPONSE'; object-src 'none'; base-uri 'self'

Nonces must be randomly generated per response and attached consistently to legitimate scripts. Never reuse a static nonce.

### Report-Only

During observation phases:

    Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self'; object-src 'none'

Report-Only logs violations per reporting config without blocking content. Use it to discover dependencies before enforcing; never treat Report-Only as XSS prevention.

### Checking Console

1. Open Console.
2. Reproduce the test case.
3. Look for CSP violation messages.
4. Identify the violated directive.
5. Distinguish code blocked by CSP from code never parsed by the browser.

Never add `unsafe-inline` or `unsafe-eval` to production policies just to make test payloads run.

### CSP does not fix sinks

If data reaches `innerHTML`, the application still has a dangerous sink even if current CSP blocks a specific payload. Policy changes or different browser contexts can change behavior. Fix the root cause along the source-to-sink path.

## 12. Trusted Types in XSS tests

Trusted Types help control assignments to certain DOM injection sinks. Browsers can require `TrustedHTML`, `TrustedScript`, or `TrustedScriptURL` values instead of plain strings.

Illustrative header:

    Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html

When enforcement is supported and enabled, assigning a raw string directly to a protected sink can throw a `TypeError` without a valid policy.

### Testing enforcement

1. Confirm the response includes `require-trusted-types-for 'script'`.
2. In staging, run test code assigning a string to a protected sink.
3. Observe Console and exceptions.
4. Confirm the application no longer relies on sinks accepting arbitrary strings.
5. Verify policies are created only for specific purposes.

### Trusted Types do not sanitize automatically

A policy can produce `TrustedHTML` from an unsafe string if the policy code is flawed:

    const policy = trustedTypes.createPolicy("app-html", {
      createHTML(input) {
        return input;
      }
    });

This example is unsafe because it stamps values as trusted without cleaning them. In real applications, policies must call a configured and tested sanitizer.

### Testing policies

- Does the policy enforce an element/attribute allowlist?
- Are URL schemes checked?
- Is there an overly broad `default` policy?
- Are unnecessary `TrustedScript`/`TrustedScriptURL` values created?
- Are there bypasses or paths returning input unchanged?
- Are sanitizer updates covered by regression tests?

## 13. Cookies, storage, and XSS impact

XSS running inside an origin can have varying consequences depending on stored data and browser permissions.

### Cookies

- JavaScript cannot read `HttpOnly` cookies via `document.cookie`.
- Non-`HttpOnly` cookies can be read by same-origin scripts if scope matches.
- `HttpOnly` does not stop scripts from making same-origin requests with cookies attached automatically.
- `Secure` protects cookie transport over insecure connections per cookie rules, not against XSS.

### Web Storage and IndexedDB

Same-origin scripts can read `localStorage`, `sessionStorage`, and IndexedDB accessible to the application. Tokens or PII stored there can be exposed when XSS occurs.

### Sessions and actions on behalf of users

Even without stealing session cookies, an XSS script can still:

- Read page contents and displayed API data.
- Send same-origin requests using the current session's privileges.
- Modify data the user is permitted to modify.
- Display fake forms or alter UI content.
- Exfiltrate data the script can read to external endpoints if CSP/network policies allow.

Therefore, impact assessment must not ask only "can it steal cookies?". Check what data and actions the script can access within the session.

### Distinguishing XSS from CSRF

CSRF causes the browser to send unwanted requests using automatically attached credentials. XSS runs scripts inside the target origin and typically can perform actions directly in that context. CSRF tokens do not fix XSS; CSP/encoding also do not replace CSRF defenses.

## 14. Testing commonly overlooked surfaces

Do not test only the search box. Build an inventory of all data ingestion and display points.

| Surface | Common sources | Where to check |
| --- | --- | --- |
| Search/filter | Query, form fields | Results, breadcrumbs, title |
| Comment/review | User content | Lists, detail views, admin previews |
| Profile | Name, bio, avatar URL | Header, tooltips, menus |
| File upload | Filename, metadata | File lists, previews, error messages |
| Import/export | CSV, JSON, document metadata | Previews, reports, download pages |
| Error pages | Path, exceptions, parameters | Error messages and stack traces |
| Markdown/rich text | Markup content | Renderers, email previews, notifications |
| `postMessage` | `event.data` | Message handlers and DOM sinks |
| Browser storage | `localStorage`/IndexedDB | Hydration and client-side rendering |
| API responses | JSON from backend/third parties | Templates and DOM updates |
| URL redirects | `next`/`returnUrl` | Links, `location.assign`, and navigation |
| SVG/HTML previews | Untrusted files | `img`, `object`, `iframe`, top-level navigation |

### Testing emails and notifications

If the application renders user data into HTML emails or notifications, that is a separate output context. Testing must identify the renderer and where content is opened. Do not assume encoding on web pages automatically protects email templates.

### Testing admin views

Admin panels often view data entered by many users. Stored XSS in an admin view can have major impact. Ensure the same data is handled safely across user UIs, dashboards, moderation queues, and export previews.

## 15. Inspecting with Chrome DevTools

### Elements

- Locate the marker in the DOM.
- Check whether the created node is a text node or an element.
- View actual attributes after browser parsing.
- Determine whether data broke out of an attribute or created unexpected nodes.

Elements shows the DOM after parsing and JavaScript execution; it may differ from the initial HTML response.

### Network

- Inspect requests containing payloads.
- Inspect responses to see whether markers are reflected.
- Inspect redirect chains.
- Inspect `Content-Type` and CSP headers.
- Inspect API responses containing data later rendered by the frontend.

### Sources

- Globally search sinks such as `innerHTML`, `document.write`, and `eval`.
- Set breakpoints at DOM assignment locations.
- Trace call stacks from event handlers to sinks.
- Inspect sources and transforms.

### Console

- Inspect exceptions and CSP violations.
- Inspect local markers after test payloads.
- Never log tokens, cookies, or full session objects.
- Clear snippets and test data after finishing.

### Application

- Check whether markers are stored in `localStorage`, `sessionStorage`, or IndexedDB.
- Delete test records after testing stored XSS.
- Never dump production data.

### Security panel and response headers

Cross-check CSP, HTTPS, and related security headers. Header presence alone does not prove the absence of XSS; trace actual data paths.

## 16. Automated testing and regression tests

Automated tests are valuable for ensuring untrusted data always renders as text or passes through defined sanitizers.

### Testing HTML text rendering

Pseudo-test example:

    const input = "<b>XSS_TEST</b>";
    renderComment(input);

    expect(
      screen.getByText("<b>XSS_TEST</b>")
    ).toBeVisible();

    expect(
      container.querySelector("b")
    ).toBeNull();

The goal is confirming markup renders as text without creating a `b` element.

### Testing rich text sanitizers

If the product allows rich text, test all of:

- Valid elements are preserved.
- Disallowed elements are stripped.
- Event handlers are stripped.
- Dangerous URL schemes are stripped.
- Non-allowlisted attributes are stripped.
- Unicode and encoding edge cases are handled properly.

### Browser integration tests

In browser automation, you can monitor a local marker:

    await page.goto(testUrl);
    await page.locator("#search").fill(testMarker);
    await page.locator("#submit").click();

    const marker = await page.locator("html")
      .getAttribute("data-xss-test");

    expect(marker).toBeNull();

This is a test skeleton example. Execution payload tests should run in an isolated lab origin and confirm the marker changes only inside the test page; never use exfiltration payloads.

### Regression per context

One test for HTML text does not cover attributes, URLs, JavaScript, CSS, SVG, or rich HTML. Each context needs its own fixture and expected behavior.

### Do not rely solely on scanners

DAST scanners can miss DOM XSS requiring complex interactions, authentication, or specific state. Scanners can also report false positives when detecting reflection without confirming execution. Combine source review, manual browser testing, and automated regressions.

## 17. False positives and false negatives

### Common false positives

- Payload appears in the response yet is encoded as text.
- A `<script>` tag sits inside `innerHTML` yet the browser does not execute it.
- CSP blocks an event handler and the scanner fails to distinguish policy behavior.
- Payload causes only HTML injection yet the report calls it script execution.
- DOM displays the marker because the framework renders a text node.

### Common false negatives

- Checking only HTML responses and ignoring DOM mutations.
- Testing only `<script>` tags and missing event handlers or URL sinks.
- Not logging in and missing stored content or admin views.
- Not opening a second page to trigger stored XSS.
- Testing only one browser or one route.
- Payload is encoded in one view yet another view leaves it unencoded.
- CSP blocks the current payload while the sink still exists and could be exploited via another context.

### Verification steps

1. Reproduce with a unique marker.
2. Identify created nodes/attributes.
3. Prove execution with a local marker where appropriate.
4. Record affecting CSP or browser policies.
5. Repeat on a clean build.
6. Identify affected roles and prerequisites.

## 18. Remediation by root cause

| Root cause | Preferred fix |
| --- | --- |
| Data inserted into HTML text via `innerHTML` | Use `textContent` or context-appropriate HTML encoding |
| Uncontrolled rich HTML | Maintained allowlist sanitizer |
| Data breaking out of attributes | Fixed quotes and attribute encoding |
| Unchecked URL schemes | Parse URL and allowlist scheme/host |
| Concatenating data into inline JavaScript | Remove inline JS; pass data via JSON/properties |
| DOM sinks accepting arbitrary strings | Use safe DOM APIs and Trusted Types enforcement |
| Uncontrolled inline scripts | CSP nonce/hash, reduce `unsafe-inline` |
| Unnecessary third-party scripts | Remove or restrict dependencies and privileges |
| Stored content rendered inconsistently across views | Use shared renderers and regression tests across all views |
| Unvalidated `postMessage` | Check origin, source, schema, and command allowlist |

### Fix at the sink and architecture

Prefer safe DOM creation APIs. If HTML is required, sanitize before passing to sinks. Never rely on blocklists of a few strings like `<script>` or `onerror`; parsers have many ways to represent markup and contexts.

### CSP as defense in depth

Deploy an appropriate CSP, preferring nonces/hashes and restricting script sources. Never use CSP as an excuse to keep dangerous sinks.

### Trusted Types

Enable Trusted Types for supported sinks and build small, tested policies. Policies must actually sanitize; never return input unchanged.

## 19. XSS report template

A useful report needs enough detail for developers to reproduce and fix.

**Title:** Stored XSS in ticket description

**Environment:** Staging, browser/version, build ID.

**Preconditions:** User A can create tickets; User B has permission to view tickets.

**Reproduction steps:**

1. Log in as User A.
2. Open the ticket creation page.
3. Enter the agreed test marker into the description field.
4. Save the ticket.
5. Log in as User B and open the ticket.
6. Observe the DOM and marker execution in the lab page.

**Actual result:** Specify whether data became text, HTML injection, or JavaScript execution.

**Expected result:** Untrusted content renders as text or passes through an allowlist sanitizer.

**Evidence:**

- Redacted request/response.
- Relevant DOM node or call stack.
- CSP violation if present.
- Screenshots with PII and credentials masked.

**Impact:** Note affected user groups, routes, and permissions. Do not exaggerate to session theft unless proven.

**Recommendation:** Specify the sink and concrete fix.

**Cleanup:** Delete test records/payloads and confirm none remain across related views.

## 20. Comprehensive test matrix

| Category | Test case | Expected result |
| --- | --- | --- |
| Reflected | Query marker displayed in results | Renders as text; creates no unintended markup |
| Reflected | Payload in error message | Not parsed as HTML/script |
| Stored | Comment displayed on detail page | Encoded/sanitized for context |
| Stored | Same comment displayed in admin | No execution in admin view |
| Stored | Reload and another tab | Remains safe after re-render |
| DOM | `location.hash` to sink | Marker creates no markup/script |
| DOM | `postMessage` from untrusted origin | Message rejected |
| DOM | `localStorage` to `innerHTML` | No unsafe data path |
| HTML text | String with angle brackets | Displayed as text |
| Attribute | String containing quotes | Does not break out of attribute |
| URL | `javascript:` or off-allowlist scheme | Rejected/stripped |
| JavaScript | Input containing quotes and delimiters | Does not create new source code |
| CSS | Input as style value | Accepts allowlisted values only |
| Rich text | Disallowed element/attribute | Stripped by sanitizer |
| CSP | Inline handler in lab | Blocked when policy disallows |
| CSP | Report-Only | Logs violations without enforcing |
| Trusted Types | String assigned to protected sink | Rejected when enforcement is enabled |
| Trusted Types | Sanitizer policy | Creates `TrustedHTML` only after sanitization |
| Cookie | `HttpOnly` session cookie | JS cannot read value; XSS can still send in-session requests |
| Storage | Token in `localStorage` | Treated as readable if same-origin XSS runs |
| Regression | Valid data and Unicode | Does not break functionality and creates no execution |
| Cleanup | Stored test payloads | Deleted from records and related views |

## 21. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Looking only for `<script>` strings | Misses event handlers and DOM XSS | Test by source, sink, and context |
| Concluding XSS simply because marker appears in response | False positive | Check DOM parsing and execution |
| Concluding safe because `<script>` did not run | Misses other sinks | Use sink-appropriate payloads |
| Testing only one page | Misses stored XSS in admin/previews | Test every view rendering the data |
| Using one encoder for every context | Wrong context encoding | Contextual output encoding |
| Using regex to strip `<script>` | Parser and alternative-structure bypasses | Allowlist sanitizer |
| Thinking CSP fixes `innerHTML` | Dangerous sink still exists | Fix source-to-sink and use CSP supplementally |
| Thinking Trusted Types auto-sanitize | Policy may return input unchanged | Review policies and sanitizers |
| Thinking `HttpOnly` stops all XSS impact | Scripts can still make in-session requests | Prevent XSS and minimize privileges/data |
| Thinking CSRF tokens fix XSS | Same-origin scripts can read/drive flows | Fix XSS separately |
| Dumping cookies/tokens to prove impact | Causes extra credential leakage | Use markers and redacted metadata |
| Not deleting stored payloads | Affects users after testing | Clean up and verify |
| Relying solely on DAST scanners | Misses state/DOM flows or yields false positives | Combine manual, code review, and regression |
| Testing uncontrolled on production | Affects real data/users | Use local/staging and authorized scope |

## 22. Reinforcement questions

**Question 1.** How does reflected XSS differ from stored XSS?

**Answer:** Reflected XSS reflects data from a request into the current response; stored XSS saves data and renders it later in a subsequent request or view.

**Question 2.** Which components are needed for DOM-based XSS?

**Answer:** An untrusted source, a processing path, and a sink causing the browser to interpret data unsafely as markup or code.

**Question 3.** Is HTML injection always JavaScript execution?

**Answer:** No. Markup can be created without executing scripts. Browser behavior and context must be confirmed.

**Question 4.** Why not test solely with `<script>` tags?

**Answer:** Some sinks do not execute dynamically inserted `<script>` tags, whereas event handlers or URL sinks may still be dangerous.

**Question 5.** When should `textContent` be used?

**Answer:** When data only needs to be displayed as text. `textContent` avoids parsing strings as HTML.

**Question 6.** How does sanitization differ from output encoding?

**Answer:** Encoding converts characters into safe forms for a specific output context; sanitization filters markup against an allowlist when an application must allow a subset of HTML.

**Question 7.** Does CSP replace output encoding?

**Answer:** No. CSP is defense in depth and neither fixes source-to-sink paths nor makes data safe.

**Question 8.** Do Trusted Types automatically clean strings?

**Answer:** No. Policies must invoke a sanitizer or appropriate check; a policy returning input unchanged remains unsafe.

**Question 9.** Does `HttpOnly` prevent XSS from sending requests on behalf of users?

**Answer:** No. `HttpOnly` stops JavaScript from reading the cookie value, yet the browser can still attach cookies automatically to in-session requests.

**Question 10.** What is the minimum evidence to report XSS?

**Answer:** Reproducibility, identified source/sink/context, demonstrated HTML or script behavior, documented preconditions, and redacted evidence.

## 23. Summary

XSS testing must trace data from source through transforms to sink and evaluate how the browser parses data in the actual context. Distinguishing reflected, stored, and DOM-based XSS helps select the right test flows. Seeing a marker in a response does not suffice to prove XSS; confirm whether markup was created and JavaScript executed.

Conduct testing on authorized systems, preferring staging and benign payloads that change only local markers. Use DevTools Network, Elements, Sources, Console, and Application to inspect requests, DOM mutations, call stacks, and stored data. Test multiple views, user roles, reloads, and storage flows so stored XSS is not missed.

Fixes must match the context: `textContent` or output encoding for text, attribute/URL validation for attributes and URLs, allowlist sanitizers for rich HTML, plus CSP and Trusted Types as supplemental defense layers. `HttpOnly` reduces cookie-reading exposure yet does not stop XSS scripts from issuing in-session requests. Every finding needs reproduction steps, accurate impact, redacted evidence, remediation recommendations, and test payload cleanup.

## References

1. [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): output encoding, sanitization, and context-based XSS prevention.
2. [OWASP — DOM based XSS Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/DOM_based_XSS_Prevention_Cheat_Sheet.html): sources, sinks, and DOM XSS.
3. [OWASP — Web Security Testing Guide: Testing for Reflected XSS](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/11-Client-side_Testing/01-Testing_for_Reflected_Cross_Site_Scripting): reflected XSS testing procedure.
4. [OWASP — Web Security Testing Guide: Testing for Stored XSS](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/11-Client-side_Testing/02-Testing_for_Stored_Cross_Site_Scripting): stored XSS testing procedure.
5. [OWASP — Web Security Testing Guide: Testing for DOM-based XSS](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/11-Client-side_Testing/03-Testing_for_DOM-based_Cross_Site_Scripting): checking client-side sources and sinks.
6. [MDN — Cross-site scripting (XSS)](https://developer.mozilla.org/en-US/docs/Web/Security/Attacks/XSS): XSS overview and defenses.
7. [W3C — Content Security Policy Level 3](https://www.w3.org/TR/CSP3/): CSP directives, nonces, hashes, and enforcement.
8. [W3C — Trusted Types](https://www.w3.org/TR/trusted-types/): controlling DOM injection sinks.
9. [Chrome Developers — Trusted Types](https://developer.chrome.com/docs/lighthouse/best-practices/trusted-types): implementing and testing Trusted Types.
