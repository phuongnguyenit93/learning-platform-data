# Testing Reflected, Stored, and DOM XSS

## Objectives

Cross-Site Scripting (XSS) occurs when untrusted data is placed into a context that the browser interprets as markup or executable code. XSS testing must determine where the data originates, what processing steps it goes through, which output context it is placed into, and how the browser actually processes it. Merely finding a payload-like string in the response is not enough to conclude XSS exists; you must distinguish between data displayed as text, markup being created, and JavaScript actually executing.

The three commonly tested categories are reflected XSS, stored XSS, and DOM-based XSS. Reflected XSS typically occurs when request data is immediately included in the response. Stored XSS occurs when data is saved and then displayed across one or more subsequent visits. DOM-based XSS occurs when client-side JavaScript reads data from an untrusted source and passes it to a dangerous sink; it can happen without the server reflecting the data in the initial HTML.

Testing must be performed in an authorized environment, using synthetic data and harmless canary payloads. Examples in this lesson only write a local marker to the DOM to confirm execution; they do not read cookies, exfiltrate data, modify accounts, or perform business actions. Do not use payloads that steal sessions or make calls to third-party systems.

After this lesson, learners can:

1. Distinguish reflected, stored, and DOM-based XSS by data flow.
2. Design safe test cases to verify data reflection, persistence, and execution.
3. Identify sources, transformations, sinks, and output contexts in the DOM.
4. Test HTML text node, attribute, JavaScript, URL, CSS, and JSON contexts appropriately.
5. Distinguish between reflection, HTML injection, and JavaScript execution.
6. Use browser DevTools and automation to collect reproducible evidence.
7. Assess impact based on viewer, origin, privileges, and data lifecycle.
8. Record findings, clean up test data, and verify remediation with regression tests.

## 1. XSS Testing Model

### 1.1. Tracing Data from Source to Sink

An XSS test should describe the chain:

~~~text
Untrusted source
      |
      v
Parsing / decoding / validation
      |
      v
Application transformation
      |
      v
Output context or DOM sink
      |
      v
Browser parser / JavaScript execution
      |
      v
Observable test result
~~~

You must answer the following questions:

- Who controls the data: user, URL, API, file upload, or external system?
- What canonicalization, validation, sanitization, or encoding does the data pass through?
- Is the value inserted into HTML text, an attribute, script, URL, CSS, or the DOM?
- Does any parser interpret the value after encoding?
- Does the browser create elements, attributes, or execute JavaScript?
- Does the result change depending on browser, viewer privileges, or authentication state?

Do not draw conclusions from field names or endpoint names alone. A field named description may be rendered in multiple places with different contexts; each place must be tested.

### 1.2. Three XSS Categories

| Category | Common Data Sources | Page Insertion Point | Characteristics |
|---|---|---|---|
| Reflected | Query, path, form field, header | Current request's response | Often requires the victim to open a URL or submit a crafted request |
| Stored | Comment, profile, ticket, filename, CMS content | Page displaying saved data | Can affect multiple viewers and persist across multiple sessions |
| DOM-based | URL fragment/search, storage, postMessage, referrer, API data | Client-side JavaScript writing to the DOM or an execution API | May not appear in the initial HTML response |

Categories can overlap. A value stored in the database and then read by JavaScript and passed into innerHTML has both stored characteristics and a DOM sink. Classification helps identify the flow and test surface; the three types are not always strictly separate.

### 1.3. Levels of Evidence

Use clear levels of evidence:

1. **Input accepted:** the application accepts the test value.
2. **Reflection or persistence:** the value appears in the response or is stored.
3. **Unsafe interpretation:** the browser creates unintended markup or attributes.
4. **Execution confirmed:** the canary JavaScript runs and creates a local marker.
5. **Impact established:** the users, origins, data, or actions that can be affected within the authorized scope are identified.

A value appearing in the HTML source that is properly encoded can be completely safe. An element being created does not mean JavaScript executed. A console error is also not enough to conclude there is no vulnerability; you must verify the exact context and browser behavior.

## 2. Preparing the Environment and Test Data

### 2.1. Test Only Within Authorized Scope

Before running tests, verify:

- The hostname, application, endpoints, and accounts are in scope.
- An appropriate test or staging environment is available.
- Test data does not belong to real users.
- Records, files, or messages created during testing can be deleted afterward.
- Payloads are not sent to email, webhooks, analytics, or external services.
- Heavy load tests or infinite loops are not executed.
- An owner is notified if tests affect shared workflows.

Do not use production to test execution payloads unless specific testing approval and impact controls are in place. For production validation, prefer non-executing canaries and configuration/read-only evidence checks.

### 2.2. Use a Unique Marker per Test

Create markers that are easy to search for and contain no personal data or secrets. For example:

~~~text
XSS-CANARY-REFLECTED-CASE-017
XSS-CANARY-STORED-CASE-024
XSS-CANARY-DOM-CASE-031
~~~

Distinct markers help distinguish this test's data from existing content. Record the test ID, test account, endpoint, timestamp, and creation steps. Do not reuse a single shared marker across all runs because results between tests could be confused.

### 2.3. Harmless Execution Canary

In an isolated environment, you can use a probe that only writes a marker to the DOM:

~~~html
<svg onload="document.documentElement.dataset.xssTest='executed'"></svg>
~~~

If the browser processes the string as HTML and runs the event handler, the html element will have a data-xss-test attribute with the value executed. The probe does not read cookies, local storage, or page content, does not send outbound requests, and does not perform business actions.

Use this probe only in a team-controlled test application. It may be blocked by CSP or browser policy; when that happens, record the exact reason and verify further with sink/context testing. Do not put the probe into production data or real user content.

You can use another probe to test an attribute context in a test fixture:

~~~text
"><svg onload="document.documentElement.dataset.xssTest='executed'"></svg>
~~~

This probe is only appropriate when the test harness has confirmed the value is placed inside a quoted HTML attribute. Do not use the same string for every context because payloads depend on the parser and output location.

### 2.4. Use a Non-Executing Canary First

Start with a plain-text marker. Check where the marker appears:

- HTML response source.
- DOM after browser parsing.
- Element text content.
- Attribute value.
- JavaScript variable.
- URL or CSS property.
- Database record or API response.

Only use a harmless execution probe once the context is identified and execution verification is needed. This approach reduces impact and helps avoid false conclusions from safely reflected strings.

## 3. Testing Reflected XSS

### 3.1. Identifying Reflected Inputs

Common sources:

- Query parameters such as search, q, filter, or return.
- Path segments and route parameters.
- Form fields in requests.
- Headers echoed onto error pages or debug pages.
- Redirect targets or post-action notification messages.
- Filenames and metadata displayed immediately after upload.
- Validation error values returned in the response.

Use a unique marker in each input. Send the request through the UI or API the way a normal user would. Record the status code, URL, response headers, and request ID.

Do not assume every query parameter is reflected. Check success responses, validation errors, login pages, search pages, empty states, and redirect landing pages.

### 3.2. Inspecting Response Source and DOM

Search for the marker in the raw response and compare it with the DOM after browser parsing. The two results may differ because:

- The server encodes data before rendering.
- The framework creates elements or text nodes.
- Client-side scripts modify the DOM after load.
- The template escapes according to context.
- The browser normalizes HTML or strips invalid markup.

Use View Source or the Network response to inspect the bytes sent by the server. Use the Elements/DOM inspector to inspect the parsed structure. Do not look only at the visual UI because an element may be hidden or produce no visual change.

### 3.3. Checking the Output Context

Determine where the marker is placed:

| Context | What to Check |
|---|---|
| HTML text node | Whether special characters are displayed as text or create elements |
| Quoted attribute | Whether quotes can break out of the attribute |
| JavaScript string | Whether the value can break script syntax or inject expressions |
| URL attribute | Whether scheme and destination are controlled |
| CSS value | Whether data can alter CSS tokens or syntax |
| JSON response | Whether JSON is valid and used in the right context after parsing |

Do not rely on a single generic escaping function. HTML entity encoding is appropriate for certain HTML contexts but does not protect JavaScript strings, CSS, URL schemes, or other DOM sinks.

### 3.4. Verifying Execution with a Controlled Probe

When a marker shows that input enters a suspicious context, run a context-appropriate canary probe in the test environment. Before running, verify:

- The test account and endpoint are correct.
- The probe makes no outbound network calls.
- The marker is observable on the current page.
- There is a way to reset the page or delete the test data.
- CSP and browser extensions do not skew the result.

Execution is confirmed when the local marker is created by the probe and can be correlated to the specific input. Capture evidence including the request, response context, DOM, and marker. You do not need to demonstrate cookie theft or acting on behalf of a user to confirm XSS.

### 3.5. Example Reflected Test Workflow

1. Open the search page in the test environment.
2. Submit a marker such as XSS-CANARY-REFLECTED-CASE-017 via the query parameter.
3. Inspect the response and DOM to determine which context the marker lands in.
4. If the marker is displayed in a text node, document the current encoding.
5. If the data enters a markup or script context, verify with an appropriate harmless probe.
6. Test both authenticated and unauthenticated states if the endpoint behaves differently.
7. Repeat with empty values, Unicode, quote characters, and context-relevant delimiters.
8. Delete search history or temporary test data if the application stores it.

### 3.6. Easily Missed Spots

- Error pages reflecting request values even though success pages encode them.
- Redirect messages using query parameters after page navigation.
- Search terms appearing in title, breadcrumb, and input value.
- Part of the response being server-encoded, while JavaScript decodes it and inserts it into the DOM.
- APIs returning safe JSON while the frontend uses innerHTML to render a field.
- Responses varying by locale, theme, or account role.
- Error tracking or debug endpoints displaying raw request metadata.

## 4. Testing Stored XSS

### 4.1. Identifying Where Data Is Stored

Common surfaces:

- Comments, reviews, and forum posts.
- Display names, biographies, and profile fields.
- Tickets, internal notes, and chat messages.
- Filenames, upload descriptions, and metadata.
- CMS content, announcements, and rich text editors.
- Product titles, addresses, or custom fields.
- CSV imports, webhook payloads, or data synced from external systems.

Map where data is created, where it is stored, and all places where it is displayed. One field may be rendered across multiple components with different contexts.

### 4.2. Testing the Storage Lifecycle

Use a test account to create a record with a unique marker. After saving:

1. Check the response of the creation operation.
2. Reopen the record from the list view.
3. Open the detail page.
4. Reload or log out and log back in.
5. Open it using another test account with viewing permissions.
6. Check admin or moderation pages if within scope.
7. Check previews, notifications, or exports if they display the same data.
8. Delete the test record after completion.

Stored XSS may appear only in a secondary view such as an admin dashboard, moderation queue, or notification preview. Do not conclude it is safe just because the creation page renders properly.

### 4.3. Testing Multiple Viewer Groups

Evaluate potential viewers, which may include:

- The content creator themselves.
- Other users in the same tenant.
- Users belonging to another tenant.
- Moderators or support staff.
- Administrators.
- Unauthenticated users via public pages.

Impact varies by privilege and origin. A stored XSS that triggers only in an admin page can have high severity because the viewer holds greater privileges. Document the exact conditions required for the payload to render; never access real accounts or escalate privileges without authorization.

### 4.4. Testing Every Place Stored Data Is Rendered

Build a source-to-view table:

| Stored Data | Views to Check |
|---|---|
| Comment | Detail, list, search result, notification |
| Display name | Profile, header, mention, audit view |
| File name | Upload list, preview, download dialog |
| Rich text | Detail, email preview, moderation |
| Imported record | Admin list, export preview, report |
| Ticket note | User portal, support console, email template |

Do not test only the main page. Stored XSS often surfaces in a secondary view that uses a different template or frontend component.

### 4.5. Distinguishing Raw Storage from Safe Rendering

Storing raw data is not automatically a vulnerability if every rendering location encodes it properly for its context. Conversely, sanitizing on database write does not guarantee all sinks are safe because the same data may be rendered in HTML, attributes, URLs, or email templates.

Document:

- How the original value is stored.
- Whether any sanitizer or transformation runs on write.
- Which views perform encoding.
- Whether an API returns the data to the frontend.
- Whether any component uses raw HTML or dangerouslySetInnerHTML.
- Whether any export or email path bypasses the sanitizer.

Prefer context-aware output encoding at the point of rendering. If the product allows rich HTML, use a sanitizer with a clear allowlist and still encode parts placed outside HTML fragments.

### 4.6. Stored Tests Must Include Cleanup

After testing:

- Delete test comments, profile values, tickets, or asset fixtures.
- Delete files in quarantine or test storage if created.
- Clear caches or preview artifacts containing markers if necessary.
- Confirm the data no longer appears in list/detail views.
- Record that cleanup is complete or who is responsible.
- Do not delete records that do not belong to the test.

For systems with retention or audit logs, do not manually delete out-of-scope logs/audits; record the test marker and coordinate with the appropriate cleanup process.

## 5. Testing DOM-Based XSS

### 5.1. Finding Client-Side Sources

DOM XSS occurs when JavaScript reads untrusted data and passes it into an API that can create markup or execute code. Sources can include:

- location.search.
- location.hash.
- location.href or pathname.
- document.referrer.
- window.name.
- postMessage event.data.
- localStorage or sessionStorage.
- Data from APIs, WebSockets, or service workers.
- Clipboard or drag-and-drop content if handled by the application.
- Client-side parsed import data or file previews.

Not every source is always untrusted in every use case, but you must determine who can control it and whether origin or format validation is applied.

### 5.2. Finding Dangerous Sinks

Sinks requiring close review:

- innerHTML and outerHTML.
- insertAdjacentHTML.
- document.write and document.writeln.
- DOMParser when the result is inserted into the active document.
- eval, Function, and string-executing APIs.
- setTimeout or setInterval when passed a string instead of a callback.
- Event handler attributes constructed from data.
- URL sinks such as href, src, location, or window.open.
- CSS/style sinks when data is interpreted as CSS syntax or URLs.
- Framework APIs that allow rendering raw HTML.

Not every sink has the same impact. For example, placing a URL into href requires checking the scheme and destination; placing a string into innerHTML requires controlling HTML parsing. Evaluate according to the actual API and context.

### 5.3. Safer Sinks

Prefer APIs that keep data as text or nodes:

~~~javascript
const output = document.querySelector("#preview");
output.textContent = untrustedValue;
~~~

Create elements and assign validated properties:

~~~javascript
const link = document.createElement("a");
link.textContent = labelFromUser;
link.href = validatedHttpUrl;
container.replaceChildren(link);
~~~

For URLs, parse using the URL API and restrict the scheme and origin according to business rules. Disallow javascript: or unnecessary schemes. For attributes, use fixed attribute names decided by the application; never accept attribute names from the user.

If rich HTML is required, use a maintained sanitizer with an allowlist policy, then use a documented rendering API. Do not use regex instead of an HTML parser and do not modify sanitized strings in ways that break their guarantees.

### 5.4. Source-to-Sink Tracing

To test DOM XSS:

1. Find sources controlled by the URL, storage, messages, or APIs.
2. Put a unique marker into the source.
3. Trace the variable through decoding, concatenation, templates, and helpers.
4. Identify the final sink.
5. Check whether text APIs, safe DOM construction, or a policy-compliant sanitizer are used.
6. If needed, use a harmless canary in the test environment.
7. Observe the DOM and execution marker.
8. Test reloads, navigations, and different browsers to determine reproduction conditions.

DevTools Sources, breakpoints, and the call stack help locate the JavaScript code passing data into a sink. Searching source code for sink APIs can assist review, but you must trace data flow rather than merely counting keywords.

### 5.5. DOM XSS Example and Fix

Unsafe pattern:

~~~javascript
const query = new URLSearchParams(location.search).get("q") || "";
document.querySelector("#result").innerHTML = query;
~~~

Safe pattern when only text display is needed:

~~~javascript
const query = new URLSearchParams(location.search).get("q") || "";
document.querySelector("#result").textContent = query;
~~~

If the business requirement genuinely demands rendering rich HTML, parse/sanitize with an appropriate library using a reviewed allowlist. Do not pass raw queries as HTML just to support formatting.

### 5.6. DOM XSS Does Not Always Appear in the Response Source

A page may load completely safe static HTML, and then after JavaScript executes, data from the hash or storage is inserted into the DOM. Therefore:

- Inspect the initial HTML response.
- Observe the DOM after load.
- Monitor network/API responses.
- Check event handlers and asynchronous rendering.
- Interact to open modals, tabs, previews, or lazy-loaded components.
- Check state after client-side navigation.

If you only search for markers in the raw response, DOM XSS can be missed.

## 6. Testing by Output Context

### 6.1. HTML Text Node

When data only needs to be displayed, characters meaningful to HTML must be encoded so the browser creates a text node rather than an element. Test markers containing angle brackets, ampersands, and tag-like strings.

Safe results typically mean:

- The marker appears as text.
- No elements are created from the input.
- No event handlers are added.
- No JavaScript marker executes.

### 6.2. HTML Attribute

Check whether data inside an attribute is properly quoted and encoded. Cases to examine:

- Double-quoted attributes.
- Single-quoted attributes.
- Attribute values concatenated into markup.
- Event handlers such as onclick.
- URL attributes such as href and src.
- Whether the attribute name is controlled by input.

Attribute encoding alone does not validate URL schemes. A properly quoted href still needs a URL policy to reject dangerous schemes and unintended destinations.

### 6.3. JavaScript Context

Do not insert untrusted data directly into JavaScript source or inline event handlers. If data must be passed from server to client, prefer JSON responses or data structures properly serialized by the framework.

Test these locations:

- String literals.
- Template literals.
- Script blocks.
- Inline event handlers.
- JSON embedded in HTML.
- JavaScript URLs or dynamic code construction.

JSON serialization does not automatically protect if the result is concatenated into script text without handling characters meaningful to the HTML parser. Prefer separating data and code.

### 6.4. URL Context

URLs require two layers of control:

1. **URL validation:** validate the overall URL or scheme/destination before navigating or loading resources.
2. **Component encoding:** encode components when placing data into query or path segments.

Check scheme, host, port, redirect target, and canonicalization. Do not allow user data to supply javascript: URLs or URLs to internal endpoints if business rules forbid them.

### 6.5. CSS Context

Do not concatenate input directly into stylesheets, style blocks, or CSS declarations. CSS has its own grammar and can reference URLs or alter layout. Prefer mapping business values to enums or bounded numbers; for example, themeColor is selected only from an approved palette.

If custom CSS is allowed, a dedicated CSS parser/sanitizer is required, restricting properties/values and controlling URLs. HTML encoding does not replace CSS validation.

### 6.6. JSON Context

A JSON serializer ensures valid JSON structure, but parsed data can still be passed by the frontend into a dangerous sink. Test all of the following:

- The API response is valid JSON.
- Content-Type is application/json.
- The client parses with JSON.parse or a framework parser.
- Text fields are rendered using text APIs.
- No step converts a JSON string into HTML or code.
- Unnecessary JSONP or script callbacks are not used.

### 6.7. Context Summary Table

| Context | Primary Risk | Control to Verify |
|---|---|---|
| HTML text | Input becomes markup | HTML text encoding |
| HTML attribute | Breaking out of attribute or event handler | Quoted attribute encoding, fixed attribute names |
| JavaScript | Breaking out of string or injecting code | Separating data from code, appropriate serializer |
| URL | Dangerous scheme/destination | Component encoding and URL allowlist |
| CSS | Altering grammar/properties or URLs | Enum/schema and CSS-aware handling |
| JSON | Parsed JSON entering another sink | JSON serializer and safe rendering after parse |
| DOM | Source entering parser/execution sink | textContent, safe DOM APIs, use-case-appropriate sanitizer |

Do not use the same payload or encoder for all contexts. Test payloads must be designed after identifying where the data is inserted.

## 7. Systematic Testing Methodology

### 7.1. Building an Input and Output Inventory

List:

- Form fields and query parameters.
- Route/path parameters.
- Search/filter/sort parameters.
- User profiles and user-generated content.
- Upload filenames and metadata.
- API responses rendered on the frontend.
- Data from messages, storage, and URLs.
- Admin, support, and moderation views.
- Error pages, notifications, and exports.

For each source, document where data is stored, transformed, and displayed. Prioritize fields viewed by multiple roles or appearing in multiple contexts.

### 7.2. Creating Data-Flow Test Cases

Each test case should include:

| Field | Content |
|---|---|
| Test ID | Unique identifier |
| Source | Query, form, stored field, hash, or message |
| Endpoint/view | Route or component |
| Output context | HTML text, attribute, JS, URL, CSS, or DOM |
| Account/role | Test account and viewer permissions |
| Marker | Unique canary |
| Expected | Text-only or no execution |
| Actual | Reflection, DOM change, execution marker |
| Evidence | Request/response, DOM, console, and screenshot |
| Cleanup | Steps to remove test data |

This keeps results reproducible and avoids vague reports such as "the page has XSS."

### 7.3. Checking Both Pre- and Post-JavaScript States

For each page:

1. Capture the raw response from Network.
2. Inspect the DOM immediately after parsing.
3. Wait for the application to finish hydration or async rendering.
4. Inspect the DOM after interactions.
5. Monitor console and CSP violations.
6. Check the execution marker.
7. Reload and re-check the state.
8. If client-side routing exists, switch routes without reloading.

An SPA may render safely on initial load yet contain an unsafe sink when switching tabs or receiving subsequent API data.

### 7.4. Testing Across Different Browsers

Use browsers and versions within the product's support matrix. At a minimum, test supported engines such as Chromium, Firefox, and WebKit when applicable.

Browser differences can affect:

- Parser recovery for malformed HTML.
- CSP enforcement.
- SVG/document behavior.
- Navigation and downloads.
- Extensions or enterprise policies in the test environment.

Do not rely on a single browser to conclude all users are protected.

## 8. Browser Automation for Regression Tests

### 8.1. Automation Principles

Automation should:

- Use dedicated test accounts and fixture data.
- Generate a unique marker per test.
- Run against localhost or an approved staging environment.
- Never send payloads to external domains.
- Wait for the app to finish rendering.
- Observe markers in the DOM rather than only checking response status.
- Clean up records/files after tests, even when a test fails.
- Save console errors and relevant request/response details.

### 8.2. Playwright Example for Reflected XSS

The following example uses a probe that only sets a local data attribute. Run in a team-controlled test environment:

~~~javascript
import { test, expect } from "@playwright/test";

test("reflected input is rendered as text", async ({ page }) => {
  const marker = "XSS-CANARY-REFLECTED-CASE-017";

  await page.goto(
    "/search?q=" + encodeURIComponent(marker)
  );

  await expect(page.locator("#search-result"))
    .toContainText(marker);

  await expect(page.locator("html"))
    .not.toHaveAttribute("data-xss-test", "executed");
});
~~~

This test verifies that the marker is displayed as expected text and no execution marker is present. If the application does not use the search-result selector, replace it with the selector from your application fixture.

### 8.3. Controlled Execution Probe Example

Use only in local/staging fixtures, never on real data:

~~~javascript
import { test, expect } from "@playwright/test";

test("unsafe HTML execution is detectable in isolated fixture", async ({ page }) => {
  const probe =
    "<svg onload=\"document.documentElement.dataset.xssTest='executed'\"></svg>";

  await page.goto(
    "/xss-test/reflected?q=" + encodeURIComponent(probe)
  );

  await expect(page.locator("html"))
    .toHaveAttribute("data-xss-test", "executed");
});
~~~

This test only verifies execution in a fixture that intentionally contains a test sink. In a real application, the expected behavior is that the marker does not execute. Do not deploy test sink endpoints to production.

### 8.4. Stored XSS Testing Example

~~~javascript
import { test, expect } from "@playwright/test";

test("stored content remains inert for another viewer", async ({ page, request }) => {
  const marker = "XSS-CANARY-STORED-CASE-024";

  const created = await request.post("/test-fixtures/comments", {
    data: { body: marker }
  });

  expect(created.ok()).toBeTruthy();

  try {
    await page.goto("/test-fixtures/comments/latest");

    await expect(page.locator("#comment-body"))
      .toContainText(marker);

    await expect(page.locator("html"))
      .not.toHaveAttribute("data-xss-test", "executed");
  } finally {
    await request.delete("/test-fixtures/comments/latest");
  }
});
~~~

Fixture endpoints exist only in the test environment. Use the ID returned by the API for accurate cleanup in real implementations; do not delete by latest if multiple tests may run in parallel.

### 8.5. DOM Source Testing Example

~~~javascript
import { test, expect } from "@playwright/test";

test("URL fragment is displayed as text", async ({ page }) => {
  const marker = "XSS-CANARY-DOM-CASE-031";

  await page.goto(
    "/preview#" + encodeURIComponent(marker)
  );

  await expect(page.locator("#preview"))
    .toContainText(marker);

  await expect(page.locator("html"))
    .not.toHaveAttribute("data-xss-test", "executed");
});
~~~

This test confirms the URL fragment is displayed as text. If the component does not use the fragment, replace the source with query, postMessage, or storage according to the actual data flow.

### 8.6. Avoiding False Positives in Automation

- The marker is in the response source but is not parsed as markup.
- The probe is blocked by CSP; record the policy violation and evaluate the sink.
- A browser extension alters the DOM or injects scripts.
- The test reads stale data from cache or the database.
- Async rendering has not finished when assertions run.
- Another test set the data attribute earlier.
- A service worker serves a stale response.
- Stored fixtures are shared across tests.

Reset the page, use unique test IDs, and isolate test data to reduce confusion.

## 9. Supporting Tools and Limitations

### 9.1. Browser DevTools

Use:

- Network: inspect requests, responses, headers, and raw bodies.
- Elements: inspect the parsed DOM and mutations.
- Sources: set breakpoints, inspect call stacks, and trace source-to-sink.
- Console: check JavaScript errors, CSP violations, and warnings.
- Application/Storage: inspect fixtures in local/session storage when authorized.
- Security: inspect origin and connection details.

DevTools helps determine behavior but does not automatically prove all data paths are safe.

### 9.2. Testing Proxies and Scanners

Proxies or DAST scanners can help find reflected inputs and some stored XSS. However, scanners may:

- Miss DOM sinks triggered after user interaction.
- Not know that data must be saved and viewed later.
- Create unintended records or side effects.
- Misidentify the output context.
- Report false positives when simply seeing a marker in the response.
- Fail to check views restricted to specific roles.

Run scanners only within authorized scope, with rate limits and cleanup configured. Manually verify every significant finding with a browser.

### 9.3. Static Analysis and Code Review

Search for sinks such as innerHTML, outerHTML, insertAdjacentHTML, document.write, eval, and Function; trace data backward from URLs, storage, messages, or APIs. Inspect encoding/sanitization helpers and how framework components render raw HTML.

Static analysis can detect dangerous patterns but does not always understand sanitizers, context, or cross-component data flow. Review must identify the exact sink and execution conditions.

### 9.4. Combining Multiple Sources of Evidence

A solid finding typically includes:

- A source controllable by an attacker or user.
- The data path from source to sink.
- The specific output context or DOM API.
- Browser parsing/execution evidence.
- Conditions required to reproduce.
- Affected roles and user scope.
- Recommended remediation and regression test.

Do not rely on a single screenshot or a reflected string alone as complete evidence.

## 10. Impact Assessment and Prioritization

### 10.1. Factors to Consider

The impact of XSS depends on:

- Who can supply the data.
- Who can view the page containing the data.
- Which origin the page runs on.
- What privileges the viewer holds.
- Whether sensitive sessions or data exist in that origin.
- Whether CSP and cookie controls are in place.
- Whether the payload requires interaction or special conditions.
- How long stored content persists and whether it propagates to multiple views.
- Whether the vulnerability can be triggered from a public link or only by internal users.

Do not claim every XSS can read every cookie. HttpOnly restricts JavaScript from reading cookies marked HttpOnly, yet XSS can still perform actions in the user's context and access data the page is authorized to read.

### 10.2. Reflected, Stored, and DOM Can Differ in Severity

Stored XSS often has broad reach when many users view the same content, but it is not always more severe than every reflected or DOM XSS. Reflected XSS can affect privileged accounts if the endpoint is easy to lure users into visiting. DOM XSS can live on an admin-only route.

Assess based on actual exploitability and impact, not solely by category label.

### 10.3. CSP Is Defense in Depth

CSP can block certain execution paths and reduce impact, but it does not replace output encoding, context-appropriate sanitizers, or safe DOM APIs. An application can still suffer from DOM injection, HTML injection, or alternative execution paths even if an inline probe is blocked by CSP.

Document CSP as a mitigating layer while fixing the unsafe source-to-sink flow.

## 11. Analyzing Results and Classifying Findings

### 11.1. Possible Outcomes

| Outcome | Interpretation | Action |
|---|---|---|
| Marker does not appear | Input was rejected, transformed, or did not reach the view | Verify the request is correct and test other in-scope flows |
| Marker appears as text | Reflection/persistence occurred, no XSS observed | Inspect context and encoding |
| Element created but no execution | HTML injection or execution blocked | Check attributes, event handlers, CSP, and context |
| Canary execution marker appears | JavaScript executed in the browser context | Log XSS finding and assess impact |
| Scanner reports but browser does not reproduce | Possible false positive or missing conditions | Verify source, sink, and browser behavior |
| Only admin view affected | Role-specific stored or DOM XSS | Assess privileges and viewer scope |

### 11.2. Documenting Findings

A report should include:

- Title and XSS category.
- Asset, endpoint, component, or view.
- Source and sink.
- Output context.
- Account/role used to reproduce.
- Minimal reproduction steps.
- Safe marker and probe used.
- Expected and actual behavior.
- Response, DOM, console, or automation evidence.
- Impact and exploitation conditions.
- Context-specific remediation.
- Suggested regression test.
- Cleanup status.

Do not include real cookies, tokens, personal data, or payloads capable of outbound impact in reports. Redact evidence before sharing.

### 11.3. Distinguishing Security Bugs from Display Bugs

A double-encoded character may cause a display defect without necessarily being XSS. An element stripped by a sanitizer may be intended behavior. A scanner finding may reflect a string in the response without execution.

Describe the evidence accurately: reflection, persistence, DOM injection, or script execution. Do not exaggerate findings.

## 12. Remediation and Regression Testing

### 12.1. Context-Aware Encoding on Render

- HTML text: use template auto-escaping or text APIs.
- Attribute: quote attributes and encode for the attribute context; keep attribute names fixed.
- JavaScript: separate data from code, use proper JSON serialization for the placement, or avoid embedding data in scripts.
- URL: encode components and validate scheme/host/destination.
- CSS: use enums/schemas or a dedicated CSS parser/sanitizer.
- DOM: prefer textContent and safe node construction.

Do not pre-encode before storage and reuse one representation everywhere. The same data can be rendered in multiple different contexts.

### 12.2. Sanitization for Rich HTML

If the product allows user-generated HTML:

- Use a maintained sanitizer library.
- Define an allowlist of elements, attributes, and URL schemes.
- Strip event handlers, scripts, active content, and unnecessary references.
- Handle SVG separately or reject it.
- Do not modify sanitized content in ways that break guarantees.
- Test the sanitizer across browsers and actual usage contexts.
- Update the library when advisories or policy changes occur.

Do not use regex to parse HTML or strip tags via simple patterns.

### 12.3. Fixing DOM Sinks

Replace innerHTML with textContent when only displaying text. Use createElement and assign safe properties when building structure. For URLs, parse and allowlist schemes. If rendering HTML is mandatory, the sanitizer must run immediately before the sink under a clear contract.

Do not let untrusted data dictate tag names, attribute names, event handlers, or script sources.

### 12.4. Regression Tests on the Exact Data Path

After fixing, keep tests covering:

- Reflected input at the discovered endpoint and context.
- Stored records across every affected view.
- DOM sources and sinks in the component.
- The reproducing account role and browser.
- Unicode content, quotes, and boundary cases.
- CSP behavior if used as defense in depth.
- API responses and client-side rendering.
- Fixture cleanup.

Tests must verify that data renders properly and the canary does not execute. Do not merely assert status codes or that the marker is present in the response.

## 13. Common Mistakes

- **Only searching for strings in the response:** reflection does not prove JavaScript execution.
- **Only checking View Source:** DOM XSS can appear after JavaScript runs.
- **Only testing the creation page:** stored XSS may appear only in another view or admin console.
- **Using one payload for every context:** HTML, attributes, JavaScript, URLs, and CSS have different parsers.
- **Using alert as the sole proof:** popups can be blocked by browsers or automation; a local DOM marker is easier to verify.
- **Using payloads that exfiltrate data:** unnecessary to confirm XSS and can cause leaks.
- **Treating CSP as the primary fix:** CSP does not replace safe output handling.
- **Treating write-time sanitization as sufficient:** the same data may be rendered in multiple contexts.
- **Using regex to filter HTML:** regex cannot replace an HTML parser and dedicated sanitizer.
- **Ignoring roles:** admin-only stored XSS can have severe impact.
- **Ignoring SPA navigation:** a sink may only execute on route change or component open.
- **Not cleaning up stored fixtures:** test data can affect other users or tests.
- **Trusting scanners blindly:** scanners can miss DOM flows or report false positives.
- **Not keeping request/response evidence:** findings become hard to reproduce and verify after remediation.
- **Using real accounts or real data:** increases risk beyond test scope.
- **Skipping post-remediation checks:** bugs may remain in other views or sinks.

## 14. Testing Checklist

Before and after running tests, verify:

- [ ] Host, endpoint, account, and environment are within authorized scope.
- [ ] Synthetic data and unique markers are used for each test.
- [ ] Canaries only create local markers, without reading secrets or sending outbound data.
- [ ] Input sources and output views have been inventoried.
- [ ] Reflected tests check both response source and parsed DOM.
- [ ] Stored tests check creation, reload, other viewers, and all critical views.
- [ ] DOM tests trace source, transformation, and sink.
- [ ] HTML text, attribute, JavaScript, URL, CSS, or JSON contexts are identified.
- [ ] Reflection, HTML injection, and execution are clearly distinguished.
- [ ] Async rendering and client-side navigation are tested.
- [ ] Relevant roles and origins are tested.
- [ ] Browser evidence and request/response correlation are captured.
- [ ] Scanner findings are verified in a browser.
- [ ] CSP is recorded as defense in depth, not a substitute for remediation.
- [ ] Findings specify source, sink, context, impact, and remediation.
- [ ] Stored fixtures, files, and markers are cleaned up.
- [ ] Regression tests confirm the canary does not execute after the fix.

## 15. Conclusion

Effective XSS testing requires tracing data from its source to the rendering point and verifying how the browser interprets it. Reflected XSS requires checking request data in the current response; stored XSS requires tracking the data lifecycle across multiple visits and viewer groups; DOM-based XSS requires tracing sources to sinks in client-side JavaScript. Identify the context before selecting test cases, use harmless markers and canaries in an authorized environment, distinguish reflection from execution, save reproducible evidence, and clean up fixtures. Remediation must handle each context properly via output encoding, safe DOM APIs, or dedicated sanitizers, followed by regression tests to prevent recurrence.
