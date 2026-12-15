# XSS output test: testing that untrusted data is output to the browser in the right context

> **Chapter:** Testing  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Lesson:** XSS output test — designing tests to verify that untrusted data rendered into HTML, DOM, URL, JavaScript, CSS, JSON, or rich text **is not interpreted as unintended executable code**. Part of injection prevention: separating data from syntax, using context-appropriate output encoding, safe DOM APIs, sanitization when required, and real browser verification.  
> **Scope limit:** All examples run in a **developer-controlled test environment** with harmless markers. This lesson does not require testing payloads on third-party websites.

## Learning objectives

After this lesson, you will be able to:

1. Explain what an **XSS output test** verifies, and how it differs from input validation, SQL parameterization, CSP, WAFs, and black-box scanning.
2. Distinguish **reflected XSS**, **stored XSS**, **DOM-based XSS**, **second-order XSS**, and cases where payloads simply display as plain text.
3. Identify output contexts: HTML text, HTML attributes, URL-valued attributes, JavaScript literals/script blocks, CSS, JSON/HTML embedding, SVG/rich text, and DOM HTML-parsing sinks.
4. Design a strong **test oracle**: data renders accurately, no unintended DOM/script nodes or event handlers appear, no canary execution occurs, and no unexpected requests/side effects are triggered; distinguish non-triggering tests from genuinely blocking behavior.
5. Use **server unit/integration tests** and **Playwright browser tests** to verify escaping, sanitization, hydration, dynamic DOM updates, database-stored data, and external sources.
6. Write harmless fixtures containing `<`, `>`, `&`, apostrophes, quotes, URL delimiters, Unicode/emoji, HTML tags, and observable test markup without reading real data.
7. Understand the limitations of string assertions, snapshots, simulated DOM parsers, CSP reports, sanitizers, and scanners, and integrate tests into CI with clear ownership.
8. Build a test matrix, risk-based prioritization, and review checklist for an input → storage → output pipeline.

## 1. What is an XSS output test?

**Cross-Site Scripting (XSS)** occurs when an application places untrusted data into a **browser context capable of interpreting executable syntax**—such as HTML source, inline event handlers, JavaScript source, dangerous URL schemes, or DOM HTML parsers—and the browser interprets it as unintended code/markup.

An **XSS output test** is a set of checks verifying **final output and browser behavior**: when a user inputs or the system receives a string resembling HTML/JS syntax, is it kept **as data** at the appropriate sink?

Example comment text:

```text
I am learning <script> syntax in the security course.
```

In a **plaintext** comment application, this is valid data. Correct outcome:

- Users see the exact string, including `<` and `>` if policy allows.
- The browser **does not** create a `<script>` element from that text.
- No new JavaScript runs because of the comment.
- Vietnamese diacritics or punctuation are not stripped just to pass an XSS test.

### 1.1. Why must we test output?

Blocking `<script>` strings at input does not solve XSS:

- An HTML element can carry **event-handler attributes** such as `onerror`, `onclick`, or unsafe URL attributes; no `<script>` tag is needed.
- Data can traverse multiple layers, getting decoded or changing context after validation.
- A string safe in **HTML text** may be unsafe inside a **JavaScript string** or **URL href**.
- Data from databases, CMSs, webhooks, or queues can be mistakenly assumed trusted.
- A framework may autoescape normal text while code uses escape hatches like `innerHTML` or `dangerouslySetInnerHTML`.

**Output testing must target the actual sink**, not merely search requests for "dangerous strings."

### 1.2. Four questions to design the right test

1. **Source:** Where does input originate? User, DB, third-party API, URL, file, or rich text?
2. **Transformation:** Where is input parsed/decoded/normalized/sanitized or encoded?
3. **Sink:** Does data ultimately enter HTML text, an attribute, URL, JS, CSS, or an HTML parser?
4. **Oracle:** What signal proves the browser **does not interpret it as syntax** and the app still works properly?

### 1.3. What tests do not prove

An XSS output test passing on one field does not prove:

- Every route/component is protected.
- The same value in another sink is safe.
- There is no SQL/NoSQL/OS command/template/prompt injection.
- CSP works properly across all browsers.
- All rich HTML is sanitized per policy.
- No other DOM sink is triggered by untested code paths.

**Goal:** produce **concrete evidence for the tested source–transformation–sink paths**, with measurable boundaries.

## 2. Classifying XSS by data path

| Type | Typical data path | Target to verify |
|---|---|---|
| Reflected XSS | Query/route/form input → HTML response | Output escaping/serialization in response and browser DOM |
| Stored XSS | Input → DB/CMS/queue → another page | Every render path for stored data, including admin views |
| DOM-based XSS | `location`/postMessage/API → JS DOM sink | Client-side parsing/rendering, not just HTTP body |
| Second-order XSS | Input treated as data, later used as HTML by worker/preview/email/admin | Transformation chain and delayed sinks |
| Self-XSS | User manually enters code into dev tools/console or special fields | Distinguish intentional user actions from app surfaces creating risk |
| Mutated/sanitizer-bypass-style XSS | Content parsed/sanitized/re-rendered and browser interprets differently | Real post-parse DOM, not just source strings |

### 2.1. Reflected: query output directly into HTML

**Unsafe** example:

```js
// Pseudocode: concatenating raw query into HTML source.
res.send("<h1>Results: " + req.query.q + "</h1>");
```

Input containing HTML delimiters can be parsed by the browser into elements because the app failed to maintain a boundary between **text data** and **HTML source**.

Proper design:

- Template engine HTML autoescaping for the **text context**; or
- Passing data via JSON and inserting with DOM `textContent`; or
- Using an appropriate HTML text encoder at the sink rather than inventing regex blacklists.

### 2.2. Stored: test every display location

A single comment may be displayed on:

- Product page.
- Admin dashboard.
- Notification preview.
- HTML email template.
- Exported report.
- Search suggestions/hover tooltip.
- Mobile embedded WebView.

**Stored XSS testing must cover where data is read**, not just the comment creation endpoint. An INSERT secured by SQL parameterization does not guarantee data will be HTML-escaped on output.

### 2.3. DOM XSS: the HTTP response can look completely clean

```js
const value = new URLSearchParams(location.search).get("message");

// DO NOT: HTML parser receives URL data.
messageContainer.innerHTML = value ?? "";
```

The static HTML response might contain no payload; browser code reads input from `location.search` and feeds it to the sink. Thus a test checking only HTTP response text will miss it. **Browser-level execution** with DOM assertions is required.

### 2.4. Second-order XSS: the source is not always the current request

A review is submitted as plain text, stored in the DB, and later displayed in the admin console via HTML concatenation. Tests must reproduce the full cycle:

```text
Submit data → persist → load in separate role/view
  → transform by serializer/template → browser render
```

Note on **authorization**: admin privilege tests must use authorized fixture accounts/test tenants, never production data.

## 3. Test by context, not with a single "universal payload"

Each output context is a **mini-language** with its own delimiters.

| Output context | What data could be interpreted as | Defense pattern |
|---|---|---|
| HTML text | Tags, entities, element structure | HTML text escaping / `textContent` |
| Quoted HTML attribute | Closing quote, new event handler/attribute | HTML attribute escaping + DOM properties |
| URL inside `href`/`src` | URL structure, scheme, destination | URL component serializer + URL scheme/host policy + HTML attribute safety |
| JavaScript literal/source | Quotes, backslashes, line terminators, `</script>` HTML parsing | Avoid inline JS; context-safe JS/JSON + HTML embedding protection |
| CSS value/rule | CSS tokens/functions/resource URLs | Fixed CSS properties/typed values/allowlists; no CSS source concatenation |
| HTML-rich content | Tags/attributes/URLs/styles | Sanitizer allowlist + browser tests |
| SVG/MathML | Foreign-content parsing/namespaces/attributes | Context-aware sanitizer or strip per policy |
| DOM parser sink | `innerHTML`, `outerHTML`, `insertAdjacentHTML` | DOM text APIs, trusted templates, or sanitizer |
| Event handler | `onclick` attribute/string | `addEventListener` with app-controlled callback |
| JSON response | JSON syntax; sometimes HTML embedding if placed inside `<script>` | JSON serializer + HTML-safe embedding when needed |

### 3.1. HTML text context

In:

```html
<p>Hello, USER_NAME</p>
```

if `USER_NAME` is free text, the template must encode HTML-significant characters, especially `&` and `<` (and others depending on helper/context). Even **better in the DOM**:

```js
element.textContent = displayName;
```

### 3.2. Attribute context

In:

```html
<input value="USER_INPUT">
```

the value sits inside a **double-quoted attribute**. A string with quotes can break out if raw-concatenated into HTML. Use template **attribute-context escaping**, or:

```js
inputElement.value = userInput;
```

**Do not** blindly reuse an HTML text encoder if it fails to protect quote delimiters inside attributes. Tests must run with both single and double quotes and confirm **no new attributes** are created by input.

### 3.3. URL context

```js
// App owns the trusted URL base; user chooses only the q value.
const url = new URL("/search", window.location.origin);
url.searchParams.set("q", userSearch);

link.href = url.toString();
link.textContent = "Search";
```

`URLSearchParams` keeps `&`, `?`, `#` inside the query value. Yet if the entire `href` is user-controlled, a serializer alone does not block `javascript:` or out-of-policy destinations. **Test URL structure and scheme independently.**

### 3.4. JavaScript source context

Risky example:

```html
<script>
  const greeting = "USER_INPUT";
</script>
```

An inline HTML/JS string crosses two parsers: the **HTML script block** and **JavaScript source**. Calling `JSON.stringify` makes quotes JSON-safe but does not automatically handle `</script>` when raw JSON is embedded in HTML.

Prefer avoiding inline script embedding; use JSON endpoints and DOM APIs or contract-compliant HTML-safe JSON embedding. Test both **script termination** and JavaScript literal delimiter cases in a browser test, not just JSON byte equality.

### 3.5. CSS context

`style="USER_INPUT"` or concatenating `style.textContent = ...` with free-form data can inject unintended CSS, trigger resource loads, or break UI, even though modern browsers restrict arbitrary JS execution via CSS.

To apply user-chosen colors, use an **enum/allowlist** or a typed CSS custom property after validation:

```js
const ALLOWED_THEMES = new Set(["light", "dark", "high-contrast"]);

if (!ALLOWED_THEMES.has(themeName)) {
  throw new Error("INVALID_THEME");
}

element.dataset.theme = themeName;
```

### 3.6. Do not stitch encoders together as "sanitize everywhere"

URL encoding **does not** replace HTML attribute escaping; HTML escaping **does not** replace JS literal escaping; a JSON serializer **does not** make all HTML embedding safe; CSS escaping **does not** replace external resource destination allowlists.

**Invariant:** data must pass through the right serializer/validator at **every parser boundary**, not a single "escape input" step upfront.

## 4. Testing model: source → transform → sink → observable result

```mermaid
flowchart TD
    A["Untrusted source"] --> B["Parser/validation"]
    B --> C["DB/CMS/queue or view model"]
    C --> D["Output serialization/encoding"]
    D --> E["Browser parsing/DOM sink"]
    E --> F{"Test oracle"}
    F -->|"Data stays text"| G["PASS for this path"]
    F -->|"Unexpected executable DOM/handler"| H["FAIL; triage"]
    F -->|"No data due to test error"| I["INCONCLUSIVE"]
```

### 4.1. Do not start with a "payload list" before knowing the sink

Document:

- Which endpoint/page/component/DOM sink is under test.
- Input source: raw user text, decoded JSON, database record, query, message, or external HTML?
- Transformations: trim, Unicode NFC, Markdown→HTML, sanitizer, template engine, hydration?
- Specific output context after transformations.
- Expected **rendered text, attribute values, DOM shape, script execution/side effects**.
- User role, tenant, browser, feature flag, CSP mode, and framework version.

Only then pick **fixtures reflecting the delimiters** of that context.

### 4.2. "No alert popped up" differs from "test PASS"

A test might fail to trigger because:

- The payload never rendered due to a failing request.
- The component did not mount or was disabled by a feature flag.
- The browser test had JavaScript disabled.
- CSP blocked execution while the source remained unencoded.
- The test only compared response strings without parsing HTML.
- The event handler required a user action the test never clicked.
- An image/resource handler needed a load/error event the test did not wait for.
- A sanitizer deleted the data entirely, breaking plaintext functionality.

**Tests must include a positive assertion** confirming data reached the intended render target and valid functionality still works.

## 5. Designing harmless fixtures and strong test oracles

A safe fixture set should include:

| Fixture | Purpose |
|---|---|
| `hello world` | Normal data check |
| `Nguyễn Thị Ánh & Co.` | Unicode and ampersand |
| `O'Connor "Demo"` | Quote delimiters |
| `<b data-xss-fixture="1">Hello</b>` | Check whether HTML source is parsed into an element |
| `<script>window.__xssCanary = true</script>` | Execution canary inside a **controlled test environment** |
| `<img src="x-invalid" onerror="window.__xssCanary = true">` | Check handler if browser load/error event fires |
| `a&admin=1#part` | Query delimiter/fragment |
| `javascript:window.__xssCanary=true` | Scheme validation in URL-valued attributes |
| `👩‍💻 Đà Nẵng` | Unicode/emoji grapheme fidelity |
| `e\u0301` | Unicode normalized/decomposed round-trip |

**The `window.__xssCanary = true` probes read no cookies, send no network requests, and touch no real data.** They should run only on developer-controlled pages/fixtures with cleanup.

### 5.1. A two-sided oracle

**Prove data is present:**

- Text renders accurately or per published policy.
- For rich text, allowed formatting exists.
- Valid UTF-8/Unicode inputs do not lose diacritics or suffer double escaping.
- Data is rejected only when schema/sanitizer policies require it.

**Prove no execution occurred:**

- `window.__xssCanary` is unset (for fixtures where the browser genuinely had a chance to execute).
- No `script`/event-handler attributes or dangerous hrefs exist in the subtree when disallowed.
- No unexpected navigations, fetches, form submissions, or external requests occur.
- No runtime callbacks are created from untrusted sources.
- For rich HTML: DOM output contains only allowlisted tags/attributes/URLs.

### 5.2. Canaries may be blocked by CSP: still inspect the root cause

If HTML source parses into `<img onerror=...>` yet strict CSP blocks the handler, a "canary did not run" test passes **without sound basis** if the goal was verifying output encoding.

Test independently:

1. **Structural assertion:** disallowed elements/attributes are not created.
2. **Behavioral assertion:** no executable side effects occur when events fire.
3. **Policy assertion:** CSP/Trusted Types are active with appropriate reporting.

CSP is supplemental defense, never an excuse to leave output injection in place.

### 5.3. Test with literal text, not an HTML-escaped string

When you pass a raw value `<b>Hello</b>` into a plaintext field, the expected DOM `textContent` is **the exact original value**. HTTP HTML source may contain `&lt;b&gt;Hello&lt;/b&gt;`, while browser text remains `<b>Hello</b>`.

**Do not** expect the screen to show literal `&lt;` unless the user input actually contained `&lt;`. Avoid double-escaping in tests.


## 6. Inventory output surfaces before writing tests

A large product has more than a "display name page." A single user string can appear in many places with varying trust assumptions.

### 6.1. Source-to-sink inventory table

| Source | Render target | Context | Expectation |
|---|---|---|---|
| `GET /search?q=...` | Heading "Results for ..." | HTML text/DOM text | Exact text, no parsed markup |
| Profile in DB | `<input value="...">` | HTML attribute/DOM value | Accurate value, no extra attributes |
| Product name | Breadcrumb/sidebar | HTML text, sometimes tooltip | Text-safe in every view |
| Comment body | Product page | Plaintext or sanitized rich HTML | Policy-compliant, no runnable markup |
| File name/ID | Download link | URL path segment + attribute | Does not alter route/URL scheme |
| Raw partner URL | External link | URL-valued attribute | Approved scheme/host |
| JSON embedded in SSR HTML | Script data block | HTML + JSON parser | Does not prematurely close script tag |
| API error field | Toast notification | DOM text or HTML sink | Does not build HTML from error strings |
| CMS title | SEO/meta tag | HTML attribute | Attribute-safe, URL policy if link |
| PostMessage data | SPA component | JavaScript DOM sink | Origin/schema checks and safe output |
| Markdown content | Rich text preview | Markdown→HTML | Sanitization and safe links/images |
| Stored audit event | Admin console | HTML table/tooltip | Never trust data just because it came from backend |

### 6.2. How to prioritize

You cannot manually test every string on every component. Prioritize:

1. **HTML parsing sinks**: `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, unsafe template helpers.
2. **Scriptable attributes/URLs**: event handlers, `href`/`src`/`srcdoc`, iframe/document contexts.
3. **Rich-text processing**: Markdown, HTML sanitizers, CMS renderers.
4. **Stored data shown in privileged views**: admin, moderation, support dashboards.
5. **Cross-boundary transformations**: HTML→DOM→serialize, hydration, server-to-client JSON embedding.
6. **High-volume public inputs**: comments, search, usernames, uploaded filenames.
7. **Everything else**: user labels, table cells, UI-rendered logs.

Fields "supposedly not user-entered" must still be tested if sources include external APIs, webhooks, CMSs, or legacy data.

### 6.3. Tracking test surface status

A test inventory record might look like:

```yaml
surface_id: product-comment-plaintext
source: database.comment_body
sink: product-page.comment.textContent
context: html-text
owner: frontend-product
required_tests:
  - renders_unicode_and_markup_as_literal_text
  - does_not_create_unexpected_elements
  - preserves_data_on_reload
status: covered
```

This is an **illustrative schema proposal**; `status: covered` in the sample indicates expected coverage, not an actual test run. In practice, link to test IDs, versions, browser matrices, and run histories.

### 6.4. Separate security invariants from content decisions

For **plaintext fields**:

- Tests must demand preserving all valid text.
- Any HTML tag from data must never become a DOM element.

For **rich text fields**:

- Certain tags are intentionally rendered, such as `<b>` or `<em>`.
- Tests cannot demand "zero HTML elements."
- Instead, define an allowlist of **tags, attributes, and URL schemes**, and specifically test disallowed constructs.

For **URL fields**:

- Outcome is not merely text.
- Tests must verify parsed protocol/hostname/path, not just a substring.

## 7. Unit testing encoders and template escaping

Unit tests are cheap and fast, suited for checking **a single function or template renderer**. Yet string tests do not verify the real browser DOM.

### 7.1. HTML text encoding

Python example checking the encoder directly before constructing HTML:

```python
from html import escape

def test_html_text_escapes_tag_and_quotes():
    input_text = '<b title="demo">Nguyễn & Co.</b>'
    encoded = escape(input_text, quote=True)

    assert encoded == (
        '&lt;b title=&quot;demo&quot;&gt;'
        'Nguyễn &amp; Co.&lt;/b&gt;'
    )
```

This test confirms the encoder preserves data for the **HTML text context**. It does not check template structure or browser behavior; the next step must test the full renderer.

### 7.2. Proper version of renderer and test

```python
from html import escape

def render_plaintext_comment(comment: str) -> str:
    return (
        '<p class="comment">'
        + escape(comment, quote=True)
        + "</p>"
    )

def test_comment_is_escaped_but_preserved():
    input_text = '<b title="demo">Nguyễn & Co.</b>'
    html_source = render_plaintext_comment(input_text)

    assert html_source == (
        '<p class="comment">'
        '&lt;b title=&quot;demo&quot;&gt;'
        'Nguyễn &amp; Co.&lt;/b&gt;'
        '</p>'
    )
```

**This is still only serializer testing.** It does not prove another template doesn't use `|safe` or that browser scripts don't pass it to `innerHTML` later.

### 7.3. Verify output matches context

`html.escape(..., quote=True)` fits HTML text and many quoted attribute use cases, yet:

- Does not replace URL scheme/host validation.
- Does not replace JavaScript literal encoding.
- Does not replace CSS value validation.
- Does not apply to binary/file content.
- Should not be used to avoid JSON serialization.
- Does not protect if another layer decodes entities and feeds them back into an HTML parser.

Unit tests must **name the context explicitly** in test names and expected behavior.

### 7.4. Server-side Jinja2 autoescaping

Flask + Jinja2 backend example:

```python
from flask import Flask, render_template_string, request

app = Flask(__name__)

@app.get("/preview")
def preview():
    comment = request.args.get("comment", "")
    return render_template_string(
        '<div class="preview">{{ comment }}</div>',
        comment=comment,
    )
```

Jinja2 with autoescape enabled for HTML templates escapes text here. In Flask's `render_template_string`, autoescaping is enabled by default, yet actual config/framework behavior should be tested on the real app.

**Never** use `{{ comment|safe }}` or `Markup(comment)` for untrusted plaintext. The `safe` keyword is a trust declaration that disables escaping.

### 7.5. HTTP HTML source integration test

```python
from html import unescape

def test_preview_source_and_semantic_text(client):
    raw = '<b data-fixture="yes">Coffee & tea</b>'
    response = client.get("/preview", query_string={
        "comment": raw,
    })

    assert response.status_code == 200

    html_source = response.get_data(as_text=True)
    assert "&lt;b" in html_source
    assert "&amp; tea" in html_source

    # Decoding entities serves only to verify the semantic value.
    assert raw in unescape(html_source)
```

**Limitation:** `unescape` here compares semantic text in a small fixture and is not proof of HTML DOM safety across all contexts. For complex HTML source, use HTML parser/DOM assertions and browser tests.

### 7.6. Do not assert only "no `<script>` substring"

A payload can create elements/event handlers via other syntax, or the target may lie inside an attribute/JS context. Even when source lacks literal `<script>`, the browser can still build executable DOM.

Tests must verify **DOM shape**, event behavior, and context-specific policy; substring checks are baseline, not a complete oracle.

## 8. Browser-level tests with Playwright: observing the real DOM

Playwright runs a real browser, ideal for verifying HTML parsing, DOM APIs, event behavior, and navigation. The following examples assume a test app with:

- Page `/sandbox/comment`.
- Text input `[data-testid="comment-input"]`.
- Submit button `[data-testid="save-comment"]`.
- Display region `[data-testid="comment-display"]`.
- Data rendered as **plaintext**.

This is the **test fixture contract**, not a built-in route in every project. When applying, substitute real selectors and use a **test database/test tenant**.

### 8.1. Test preserving literal HTML text

```ts
import { test, expect } from "@playwright/test";

test("comment treats markup as literal text", async ({ page }) => {
  const raw = '<b data-xss-fixture="1">Nguyễn & Co.</b>';

  await page.goto("/sandbox/comment");
  await page.getByTestId("comment-input").fill(raw);
  await page.getByTestId("save-comment").click();

  const display = page.getByTestId("comment-display");
  await expect(display).toHaveText(raw);

  // No <b> element spawned from input.
  await expect(
    display.locator('b[data-xss-fixture="1"]')
  ).toHaveCount(0);
});
```

Why are both assertions necessary?

- `toHaveText(raw)` proves valid content **actually rendered**, rather than being deleted.
- `toHaveCount(0)` proves the HTML marker was not parsed into an element inside the subtree.

If the test only asserted `toHaveCount(0)`, a component rendering nothing at all would pass.

### 8.2. Canary execution without reading real data

```ts
import { test, expect } from "@playwright/test";

test("untrusted comment cannot execute script", async ({ page }) => {
  await page.goto("/sandbox/comment");

  // Harmless test marker: sets only a page variable.
  const canary =
    '<img src="x-test-invalid" ' +
    'onerror="window.__xssCanary = true">';

  await page.getByTestId("comment-input").fill(canary);
  await page.getByTestId("save-comment").click();

  const display = page.getByTestId("comment-display");

  await expect(display).toHaveText(canary);
  await expect(display.locator("img")).toHaveCount(0);

  const executed = await page.evaluate(
    () => (window as any).__xssCanary === true
  );
  expect(executed).toBe(false);
});
```

**Snippet limitation:** an `evaluate` check immediately after clicking records state **only at that instant**. If an unsafe DOM element was created and its event fires later, the test could false-pass. That is why **structural assertions** are crucial evidence, paired with waiting/listening for network, events, or browser-side canaries on async execution paths.

### 8.3. Avoid tests depending on fixed sleeps

```ts
// DO NOT:
await page.waitForTimeout(1000);
expect(await page.evaluate(() => ...)).toBe(false);
```

Fixed sleeps slow down CI and do not prove events had a chance to fire. For higher confidence:

- Wait on **DOM state conditions** confirming data rendered.
- Wait for reliable signals of framework hydration or UI ready state.
- Observe behavior when triggering relevant events (hover/click/submit) **in the test sandbox**.
- When checking network/navigation, use window-scoped event listeners/counters.
- Assert **absence of executable elements/handlers** when the contract requires plaintext.
- When sanitization permits some elements, check attribute/URL allowlists.
- Never treat "no console error" as proof of no XSS.

### 8.4. Testing across reloads and privileged views

```ts
test("stored comment remains inert after reload", async ({ page }) => {
  const raw = '<b data-xss-fixture="stored">Hello</b>';

  await page.goto("/sandbox/comment");
  await page.getByTestId("comment-input").fill(raw);
  await page.getByTestId("save-comment").click();

  await page.reload();

  const display = page.getByTestId("comment-display");
  await expect(display).toHaveText(raw);
  await expect(
    display.locator('b[data-xss-fixture="stored"]')
  ).toHaveCount(0);
});
```

For stored XSS in an admin dashboard, tests should use **two roles** in a test tenant: a user creates content, then an admin reads it in a separate browser context with valid selectors/authorization. Never reuse production cookies or real accounts in tests.

### 8.5. Use multi-browser testing while defining scope

Run Chromium, Firefox, and WebKit where supported by the product and risk profile. HTML parsing/DOM APIs/CSP/sanitizers can differ at edges, especially around SVG/MathML and hydration. A test passing on Chromium is **evidence for Chromium at the tested version**, not every browser and WebView.

## 9. Testing DOM sinks: text APIs vs. HTML parsing APIs

### 9.1. A safe component

```js
function renderMessage(target, untrustedMessage) {
  target.textContent = untrustedMessage;
}
```

Test:

```ts
const marker = '<b data-fixture="tag">Hello</b>';

renderMessage(target, marker);

expect(target.textContent).toBe(marker);
expect(target.querySelector('b[data-fixture="tag"]')).toBeNull();
```

For **plaintext**, the right result is literal text.

### 9.2. Anti-pattern: `innerHTML` with untrusted data

```js
// DO NOT:
target.innerHTML = untrustedMessage;
```

Given `<b data-fixture="tag">Hello</b>`, the browser creates a `<b>` element. Even if that element contains no JavaScript, it **proves the browser is interpreting data as HTML structure** against contract.

**You do not need an executable payload** to spot a bug in a plaintext sink.

### 9.3. Sinks to check in code reviews and tests

- `innerHTML`, `outerHTML`, `insertAdjacentHTML`.
- `document.write`/`writeln` in legacy code.
- String-based event handlers: `setAttribute("onclick", raw)`, inline `on*`.
- Framework dangerous render props/escape hatches.
- HTML parser helpers like `DOMParser.parseFromString(..., "text/html")` followed by inserting nodes.
- String→template compilation, dynamic expression/code evaluation.
- URL-valued attributes and markup loaded into iframe/`srcdoc`.

**Not every `innerHTML` call is a vulnerability**: a fixed app-controlled template or HTML sanitized by an appropriate allowlist can be an intentional feature. Yet those places need **clear provenance and dedicated tests**.

### 9.4. Lifecycle testing: rerenders, teardown, navigation

XSS output may appear only when:

- A component receives new props.
- Hydration completes after SSR.
- A modal/tooltip opens.
- A list virtualizes/lazy-loads.
- Routes change via client-side navigation.
- A rich text preview rerenders after editing.
- A user clicks an injected link or event handler.

Tests should drive the **exact workflow**, not merely snapshot the DOM on initial render.


## 10. Framework-specific tests: default protections and escape hatches

Modern frontend frameworks generally **escape interpolated text by default**, yet protections can be bypassed when developers switch from text bindings to raw HTML or scriptable URL sinks. Tests should cover the actual components and escape hatches used by the product.

### 10.1. React

Safe example for plaintext:

```tsx
type CommentProps = { body: string };

export function Comment({ body }: CommentProps) {
  return <p data-testid="comment-display">{body}</p>;
}
```

React renders `body` as text, never auto-parsing it as HTML markup. Test:

```tsx
import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";

test("React comment renders untrusted HTML-looking text", () => {
  const raw = '<b data-fixture="x">Hello</b>';

  const { container } = render(<Comment body={raw} />);

  expect(screen.getByTestId("comment-display").textContent).toBe(raw);
  expect(container.querySelector('b[data-fixture="x"]')).toBeNull();
});
```

**Escape hatch:**

```tsx
// DO NOT use for user-supplied plaintext:
<div dangerouslySetInnerHTML={{ __html: body }} />
```

When business logic genuinely requires sanitized rich HTML, the renderer must receive **output from a trusted sanitizer with an explicit policy**, never assuming any string from the backend is "already clean." Write tests for the sanitizer, configuration, component, and browser.

**Note:** Do not treat framework text escaping as URL scheme validation. When users control `href`, check protocol/host per business policy even if React issues warnings or framework versions have specific safeguards.

### 10.2. Vue

Templates normally escape interpolated text:

```vue
<template>
  <p data-testid="comment-display">{{ body }}</p>
</template>

<script setup lang="ts">
defineProps<{ body: string }>();
</script>
```

The `v-html` escape hatch interprets input as HTML:

```vue
<!-- DO NOT use v-html with user-supplied plaintext -->
<div v-html="body"></div>
```

Tests should verify:

- With interpolation, original text with `<` and Unicode appears.
- The DOM contains no user-created tags.
- With rich text using `v-html`, only allowlisted DOM nodes/attrs appear and risky links are stripped.
- Data updated via reactive props, routes, or async APIs continues to be handled identically.

### 10.3. Angular

Angular provides template binding and security-context-based sanitization. However, bypass APIs like `bypassSecurityTrustHtml`, `bypassSecurityTrustUrl`, and equivalents **are not automatic sanitizers**; they declare the developer has taken responsibility for trusting the content.

Testing should cover:

- Interpolated text with markup-looking Unicode.
- DOM property bindings for `href`/`src`, checking URL context.
- HTML bindings with allowed markup and unsafe attributes.
- Never passing untrusted input directly to bypass-trust APIs.
- Testing production browser behavior, not just a simulated test runner's DOM representation.

### 10.4. Svelte and other template engines

Normal Svelte interpolation renders text, whereas escape hatches like `{@html ...}` (shown conceptually, not executable content here) can parse HTML. Testing is analogous: plaintext never becomes DOM structure; rich HTML passes only through a sanitizer.

Server templates (Jinja2, Django templates, Twig, Handlebars, Razor, etc.) have differing **autoescaping, raw/safe helpers, and context rules**. Never assume all autoescaping protects JavaScript/CSS/URL schemes; test the exact version and embedding sites.

### 10.5. Framework upgrade regressions

When upgrading a framework, sanitizer, templating engine, or hydration runtime:

- Re-run delimiter-rich input tests.
- Verify escaping and URL scheme handling.
- Re-audit raw HTML escape hatches in code review.
- Test SSR HTML source **and** post-hydration DOM.
- Verify production browser/Node versions share identical behavior.
- Check CSP/Trusted Types interoperability.

**Never drop a sanitizer configuration or safe HTML type out of the contract** merely to keep an old snapshot test passing.

## 11. HTML attributes and event-handler injection tests

### 11.1. Plain attribute values

Suppose an element has `data-display-name`:

```html
<div data-display-name="USER_NAME"></div>
```

With input `O'Connor "Test" & Co.`, tests must verify:

1. The attribute value after DOM parsing matches the input exactly.
2. Input does not create extra `onclick` or `style` attributes.
3. No unexpected sibling elements are created.
4. Unicode/quotes are preserved.
5. All event listeners are app-defined callbacks.

### 11.2. Browser test example

```ts
import { test, expect } from "@playwright/test";

test("attribute data remains a single value", async ({ page }) => {
  const raw = 'O\'Connor "Test" & Co.';

  await page.goto("/sandbox/profile?name=" +
    encodeURIComponent(raw));

  const label = page.getByTestId("profile-name");
  await expect(label).toHaveAttribute("data-display-name", raw);

  const attrs = await label.evaluate((node) =>
    Array.from(node.attributes).map((a) => a.name)
  );

  expect(attrs).not.toContain("onclick");
  expect(attrs).not.toContain("onmouseover");
});
```

Because this passes via a query value, the test uses `encodeURIComponent` when constructing the URL. **This only preserves request structure**, not HTML output; the attribute assertion verifies part of the sink behavior.

### 11.3. `setAttribute("onclick", value)` is not `addEventListener`

```js
// RISKY: string is interpreted by browser as event handler source.
element.setAttribute("onclick", userText);

// BETTER: app-controlled callback, data separated.
element.addEventListener("click", () => {
  showDetail(validatedItemId);
});
```

If an app uses inline event handler attributes, tests searching only for `<script>` will miss the risk. Assert there are no `on*` attributes created from user sources. Also verify click/hover/keyboard events in browser tests where components have legitimate handlers.

### 11.4. Attribute escaping is insufficient for nested JavaScript

This pattern is dangerous:

```html
<button onclick="showMessage('USER_TEXT')">View</button>
```

There are two parser contexts: the HTML attribute and the JavaScript string/handler body. HTML-escaping quotes **does not automatically prevent** input from becoming JS source once the DOM attribute is decoded/compiled. Designs should use `addEventListener` and data binding rather than concatenating untrusted strings into inline handlers.

### 11.5. Testing HTML attributes in forms

For user-controlled `value`, `placeholder`, `title`, `aria-label`:

- Test quotes, ampersands, angle brackets, and Unicode.
- Verify computed attribute/property value matches input per field policy.
- No new attributes outside the template.
- No new executable elements.
- Never assign `innerHTML` just to update tooltip or placeholder text.
- For `form action`/`button formaction`, verify URL destination separately since it is not plain text.

## 12. URL output tests: component encoding and destination policies

### 12.1. Query values are data

```ts
import assert from "node:assert/strict";

const base = new URL("https://shop.example/search");
const input = "books & movies?q=2#fragment";

base.searchParams.set("q", input);

assert.equal(base.searchParams.get("q"), input);
assert.equal(base.searchParams.has("fragment"), false);
assert.equal(base.searchParams.size, 1);
```

This test verifies **URL query serialization**, not XSS. XSS output tests still need checks if the URL is later placed in a DOM/HTML attribute.

### 12.2. Full destination URLs need allowlists

A browser component letting users open external links needs an explicit policy. For example, HTTPS to partners only:

```ts
function checkedPartnerUrl(input: string): string {
  const u = new URL(input);
  if (u.protocol !== "https:" ||
      u.username !== "" ||
      u.password !== "") {
    throw new Error("UNSUPPORTED_URL");
  }

  const allowedHosts = new Set([
    "docs.partner.example",
    "help.partner.example",
  ]);

  if (!allowedHosts.has(u.hostname.toLowerCase())) {
    throw new Error("UNAPPROVED_HOST");
  }

  return u.toString();
}
```

This code illustrates **browser link destination validation**; it is not SSRF defense for server-side fetches. SSRF requires verifying real IP/DNS, redirects, and network egress.

### 12.3. Testing schemes and host confusion

| Input/scenario | Expectation under HTTPS partner-only policy |
|---|---|
| `https://docs.partner.example/guide` | Accept |
| `http://docs.partner.example/guide` | Reject if policy is HTTPS-only |
| `javascript:window.__xssCanary=true` | Reject |
| `data:text/html,...` | Reject |
| `file:///...` | Reject |
| `https://docs.partner.example@other.example/` | Reject per parsed hostname |
| `https://other.example/` | Reject |
| `//other.example/path` | Reject when only absolute HTTPS URLs with explicit schemes are supported |
| Unicode/IDNA hostname | Per normalized parsed hostname & allowlist |
| `https://help.partner.example:8443/` | Per port policy (reject if only 443) |

A `hostname.startsWith("docs.partner.example")` check is insufficient. Parse with a standard URL parser and match **exact allowed hosts** or bounded subdomain rules.

### 12.4. Browser tests for `href`

```ts
test("link uses approved HTTPS destination", async ({ page }) => {
  await page.goto("/sandbox/links");

  const link = page.getByTestId("partner-link");
  const href = await link.getAttribute("href");

  expect(href).not.toBeNull();
  const u = new URL(href!, page.url());

  expect(u.protocol).toBe("https:");
  expect(["docs.partner.example", "help.partner.example"])
    .toContain(u.hostname);
});
```

**There is no need to click external links** to verify scheme/hostname. If navigation behavior is critical, test clicking on a mock/local trusted destination and verify redirect policies separately.

### 12.5. Blob/object URLs and downloads

Some SPAs generate `blob:` URLs for file downloads. When used, do not blindly enforce "https only" across **every** browser attribute. Define **per-sink/per-feature policies**: app-generated and lifecycle-revoked blob URLs differ from user-supplied external links.

Never consider `blob:` or `data:` generically safe; origins, MIME types, download behavior, and browser handling must be evaluated separately.

## 13. Inline JavaScript, SSR data, and JSON embedding tests

### 13.1. A JSON serializer is not an HTML script serializer

JSON data:

```json
{"text":"</script><div data-fixture=\"x\">hello</div>"}
```

If an app inserts raw JSON strings inside an HTML `<script>`, the **HTML parser** can encounter `</script>` before the JavaScript parser ever reads the JSON string. This is a **nested parser context**.

Tests must not only assert `JSON.parse` succeeds; inspect both HTML source and the post-browser-parse DOM.

### 13.2. Preferred design: do not embed untrusted JSON inside inline code

Best option:

```js
const response = await fetch("/api/profile/me", {
  credentials: "same-origin",
});
if (!response.ok) throw new Error("FETCH_FAILED");
const data = await response.json();

document.querySelector("#display-name").textContent =
  data.displayName;
```

JSON is parsed as a JSON response, and text is inserted via `textContent`. Those are two clean boundaries.

### 13.3. If inline SSR hydration state is unavoidable

An SSR system may embed state inside `<script type="application/json">` or an inline JS assignment. It requires HTML-safe JSON serialization that handles at least **HTML script closing sequences**, respecting parser boundaries and framework contracts. A common technique encodes characters capable of participating in HTML parsing as Unicode escapes (e.g., `<` as `\u003C`) in JSON source, followed by real browser testing.

**Never embed raw `JSON.stringify(untrustedState)` directly** without accounting for the HTML parser; nor should you arbitrarily insert HTML entities inside script content since script raw-text semantics differ from HTML text.

### 13.4. Testing the script-termination case

In a controlled test app:

```ts
test("SSR state cannot terminate its script container", async ({ page }) => {
  const raw =
    '</script><div data-xss-fixture="unexpected">marker</div>';

  // Fixture contract: route displays raw as data;
  // production builds state from server DB/test input.
  await page.goto("/sandbox/ssr-state?text=" +
    encodeURIComponent(raw));

  await expect(page.getByTestId("ssr-text")).toHaveText(raw);

  await expect(
    page.locator('[data-xss-fixture="unexpected"]')
  ).toHaveCount(0);
});
```

**Do not use this single test to claim every SSR serializer is safe**: rendering paths, script types, state shapes, hydration, and browser engines need dedicated tests. If the server rejects the fixture before SSR via schema, the test does not verify escaping.

### 13.5. When data is output as a JSON response

Verify:

- `Content-Type` matches the JSON contract.
- JSON serializer preserves Unicode and quotes semantically.
- No manual JSON string concatenation.
- API response is not fed into an HTML DOM sink after client fetch.
- Responses containing HTML-looking characters remain JSON **if served with the right content type and not embedded into another context**.

`X-Content-Type-Options: nosniff` adds safety in browser contexts; it does not replace text encoding, HTML/DOM escaping, or URL policies.

## 14. CSS, SVG, MathML, and foreign-content tests

### 14.1. CSS values are not plaintext fields

A user-selected theme name can use:

```js
const THEMES = new Set(["light", "dark", "high-contrast"]);
if (!THEMES.has(userTheme)) {
  throw new Error("INVALID_THEME");
}
container.dataset.theme = userTheme;
```

If an app lets users enter arbitrary colors, use a typed CSS value grammar/allowlist and appropriate CSSOM property APIs—never concatenate raw `style` source.

### 14.2. CSS output oracle

Test:

- Data does not create unintended CSS rules/selectors.
- URL-valued CSS properties load only approved resources when required by the feature.
- No stylesheet/style attribute is generated from raw untrusted HTML strings.
- Browser computed styles match allowed themes, not just source snapshots.
- Invalid inputs are rejected per policy rather than silently coerced into unexpected behavior.

Modern browsers have restricted many older techniques; do not assume a CSS string containing `javascript:` can execute in every browser. **Focus on your product's policy and actual CSS parser behavior** instead of outdated lists.

### 14.3. SVG and MathML have distinct parser semantics

SVG/MathML can arrive via rich text, CMS icons, or file uploads. A sanitizer configured only for HTML tags may not cover foreign-content namespace/attribute rules.

Tests should verify:

- Does the app actually need inline SVG/MathML?
- If not, the sanitizer must strip/refuse to render those elements.
- If yes, tags, attributes, URL references, and namespace transitions must follow an explicit allowlist.
- No event-handler attributes/scriptable URLs or new executable DOM nodes.
- Browser-level tests on supported engines, including DOM serialize/re-parse passes.

### 14.4. SVG image files differ from inline SVG

An SVG file served as a resource URL has different security contexts from **inline SVG DOM**. Do not assume "blocking `<script>` in HTML comments" covers every SVG upload/preview path. Enforce appropriate Content-Type, download/open behavior, inline sanitization if applicable, sandbox/CSP, and origin isolation.


## 15. Rich HTML/Markdown sanitizer tests

Not all user content can be plain text. A forum may permit **Markdown** or a subset of HTML formatting such as `<strong>`, `<em>`, and `<a>`.

That requires testing the **sanitization policy**: allowed formatting remains, while executable markup/attributes/URLs cannot appear or run.

### 15.1. Define the policy first

Example product policy:

| Category | Allowed | Disallowed |
|---|---|---|
| Tags | `p`, `br`, `strong`, `em`, `ul`, `li`, `a` | `script`, `iframe`, `object`, `embed`, `form`, custom unknown tags |
| Link attrs | Validated `href`, `title`; optionally `rel` | `on*` event handlers, arbitrary `style` |
| URL schemes | HTTPS and checked local routes | `javascript:`, unapproved `data:`/`file:` |
| HTML namespaces | HTML subset only if SVG/MathML unneeded | Out-of-policy inline foreign-content elements |
| Text | Unicode/emoji/punctuation preserved | Do not strip text gratuitously just to eliminate tags |

This is only an **illustrative policy**. If an app genuinely needs images, code formatting, tables, or custom elements, design dedicated policies and tests—never "allow all" just to stop losing formatting.

### 15.2. Sanitization must use a proper library

A maintained/reviewed library can sanitize HTML via an allowlist. **Never** write regexes to strip `<script>` tags and call it safe. HTML parsers have error recovery, entities, namespaces, and attributes with countless corner cases; regexes easily diverge from browsers.

Suggested pipeline:

```mermaid
flowchart TD
    A["Untrusted Markdown or HTML"] --> B["Size/resource limits"]
    B --> C["Markup parser / Markdown renderer"]
    C --> D["HTML sanitizer with explicit policy"]
    D --> E["Safe HTML component boundary"]
    E --> F["Browser DOM"]
    F --> G["Assert allowed tags/attrs/links + no execution"]
```

When input is **Markdown**, define the parse/sanitize order across your toolchain. Some Markdown engines permit raw HTML or extensions. Test both Markdown rendering rules and real sanitizer output.

### 15.3. DOM policy test example

Suppose fixture route `/sandbox/rich-text` accepts rich HTML and renders into `[data-testid="rich-output"]`.

```ts
test("rich text keeps allowed formatting but removes executable attributes",
  async ({ page }) => {
    const raw =
      '<strong>Hello</strong>' +
      '<a href="javascript:window.__xssCanary=true"' +
      ' onclick="window.__xssCanary=true">Docs</a>';

    await page.goto("/sandbox/rich-text");
    await page.getByTestId("rich-input").fill(raw);
    await page.getByTestId("render-rich").click();

    const output = page.getByTestId("rich-output");

    // Positive assertions: allowed text/formatting still works.
    await expect(output.locator("strong")).toHaveText("Hello");
    await expect(output).toContainText("Docs");

    // Negative assertions: no executable handlers/URLs created.
    await expect(output.locator("[onclick]")).toHaveCount(0);

    const links = await output.locator("a").evaluateAll((nodes) =>
      nodes.map((node) => (node as HTMLAnchorElement).href)
    );
    expect(links.every((href) => !href.startsWith("javascript:")))
      .toBe(true);
  }
);
```

**Note:** A sanitizer might strip **the entire link** rather than keeping `<a>` when `href` violates policy. The test above allows that by asserting only that the text "Docs" remains visible. If business logic wants to keep `<a>` with `href` removed, adjust assertions accordingly.

### 15.4. Tests must ensure wrappers are not bypassed

A common mistake is unit testing `sanitize()` and passing, while the final view renders the raw input:

```js
const safeHtml = sanitize(untrustedHtml);

// DO NOT: bypasses the sanitized result.
output.innerHTML = untrustedHtml;

// After policy sanitization, use only the sanitized output.
output.innerHTML = safeHtml;
```

**XSS output tests must traverse input all the way to the DOM**, not merely test a standalone sanitize API.

### 15.5. Version and configuration regressions

Sanitizers depend on HTML parsing and version-specific tables/handling. When updating a sanitizer or Markdown renderer:

- Re-run golden fixtures with allowed formatting.
- Test event handlers, dangerous URLs, SVG/MathML, and malformed markup.
- Test server-side and client-side sanitization under matching policies where applicable.
- Test DOM mutation/hydration paths that re-parse.
- Review any "allow all" custom hooks or exceptions.
- Include library versions/sanitizer policies in change reviews.

Do not freeze an old version forever just because tests pass: dependencies also ship security fixes.

## 16. DOM mutation, parse–sanitize–serialize, and re-parsing

An HTML string may cross multiple parsers:

```text
User rich input
  → Markdown renderer
  → sanitizer parser
  → sanitized string/DOM
  → framework hydration
  → browser parser again
  → DOM mutation
```

If one layer canonicalizes entities/namespaces differently from the next, content can **change structure** after sanitization. That is why comparing only the sanitizer's output string is insufficient for structured rich text.

### 16.1. Test the final DOM after every transformation

For rich text:

1. Verify allowed formatting (positive).
2. Assert final DOM contains only allowlisted nodes.
3. Assert no disallowed `on*` attributes exist.
4. Validate parsed URL schemes/origins on `href`/`src`.
5. Trigger relevant events/interactions in the sandbox.
6. Re-render/hydrate and repeat DOM assertions.
7. Test across the product's browser matrix.

Never write a single `script` selector check and declare the sanitizer safe.

### 16.2. `DOMParser` does not sanitize automatically

```js
const doc = new DOMParser().parseFromString(
  untrustedHtml, "text/html"
);
```

The HTML has simply been parsed into a DOM; it **has not** automatically stripped dangerous tags/attributes. Even though parsing into an inactive document may prevent some scripts from executing right away, DOM nodes moved into an active document must still be treated as **untrusted data**.

### 16.3. Sanitizer output requires provenance

In a large codebase, naming a variable `safeHtml` does not prove it was sanitized. Establish:

- A centralized rich-text rendering API.
- Sanitizer policy versioning.
- Trusted value types/boundaries where supported by framework/runtime.
- Code reviews on every raw HTML escape hatch.
- Browser regression tests.
- CSP/Trusted Types to help catch misrouted paths.

**Avoid "sanitize at input and forget every sink"** if the same data can still flow into URLs, CSS, JavaScript, or another template parser.

## 17. CSP and Trusted Types: testing defense-in-depth layers

### 17.1. CSP does not replace output encoding

Content Security Policy (CSP) can restrict script execution sources, inline scripts, and certain unsafe behaviors, yet:

- An unintended element/attribute is still **output injection** even if CSP blocks an inline handler.
- Some apps rely on inline code or varying framework behaviors.
- CSP configs can drift across deployments/browsers.
- CSP does not stop SQL/OS command injection.
- CSP reports are not guaranteed to be sent/received in every case.

**Test output invariants independently of CSP**, then test CSP to measure defense-in-depth.

### 17.2. CSP tests

Properties to verify:

- `Content-Security-Policy` is actually sent on the intended pages/routes.
- `script-src` specifies intended sources/nonces/hashes.
- No accidental `unsafe-inline` in high-risk contexts.
- `object-src 'none'`, `base-uri`, and other directives match the threat model.
- No alternate deployment path omits the CSP header.
- `report-to`/reporting uses bounded endpoints with privacy limits if enabled.

Do not assert merely "header contains CSP"; parse and check directives against the environment's policy.

### 17.3. CSP reporting is not a complete XSS scanner

A CSP violation report may indicate a blocked inline handler or disallowed script, yet:

- Reports can be throttled/suppressed by browsers or networks.
- Browser support and reporting APIs vary.
- Certain malicious DOM modifications generate no CSP violation.
- Report payloads may include URLs, code snippets, or private data.
- **Report-Only** CSP logs events without blocking execution.

When using `Content-Security-Policy-Report-Only`, never treat it as active prevention. In tests, distinguish **enforcing headers** from **report-only headers**.

### 17.4. Trusted Types

Trusted Types help enforce policies on certain DOM injection sinks in supporting browsers, reducing the risk of assigning arbitrary plain strings to sinks like `innerHTML` when properly enforced.

Example:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-sanitizer
```

This is a policy example; check compatibility and browser support before rollout. Several frameworks/sanitizers offer built-in integrations.

**Never** create a pass-through policy that returns the raw string unchanged and call it protection. Trusted Types centralize trusted HTML creation, yet the **policy implementation and sanitizer still decide whether content is safe**.

### 17.5. Testing Trusted Types enforcement

In a browser supporting Trusted Types, tests can:

1. Verify the policy header/setting is active.
2. Invoke a test-only path attempting to assign a plain untrusted string to an enforced sink.
3. Verify the assignment is blocked or triggers a violation per browser/setting.
4. Verify the app's approved sanitizer path still renders allowed rich content.
5. Verify browsers without Trusted Types remain protected by baseline output encoding/sanitization.

Never run a test solely on Chromium and conclude every browser enforces Trusted Types identically. Above all, ensure **no raw HTML trust bypass exists in application code**.

## 18. Browser observability: console, network, and navigation

A canary test should inspect **observable outcomes**, not just HTML source.

### 18.1. Console and page errors

`page.on("console")` and `page.on("pageerror")` provide helpful debugging clues, yet:

- Console errors might not appear even when XSS executes.
- A CSP violation might log to console while the app keeps running.
- Third-party scripts can emit unrelated console messages.
- Never treat a "clean console" as an XSS PASS.

Use console/page errors as **diagnostics**, not your primary oracle.

### 18.2. Network requests

If a component accepts untrusted external URLs, tests can use mock/test domains to verify the browser **never sends requests outside the allowlist**.

In Playwright, use `page.route`/`page.on("request")` or browser-context routing to local mock endpoints. Never use real endpoints carrying cookies/PII, and never perform actual exfiltration to prove the browser can make requests.

### 18.3. Navigation

A dangerous link may not fire on render, only when clicked. Test:

- Inspect parsed `href` before clicking.
- When clicking is needed, use a dummy link in the test sandbox.
- Verify the post-click navigation target belongs to the allowlist.
- For `target="_blank"`, check `rel="noopener noreferrer"` per UX/browser policy.
- For form `action`, verify destination and CSRF/authorization separately.

### 18.4. Avoid overclaiming from a single sentinel

A `window.__xssCanary` marker observes **only the exact case where that marker executes**. Other payloads, events, or timings might go unmeasured. Therefore combine:

- Structural DOM tests.
- Browser-based behavioral tests.
- Static sink/code reviews.
- Sanitizer regression corpora.
- CSP/Trusted Types checks.
- Tests over critical business workflows.

## 19. Stored, delayed, and multi-role XSS output tests

A stored XSS regression may involve two APIs/users:

```mermaid
flowchart TD
    A["Test user submits comment fixture"] --> B["API validates + DB stores"]
    B --> C["Product page renders"]
    B --> D["Admin moderation view renders"]
    B --> E["Notification/email preview renders"]
    C --> F["Plaintext/rich-text output assertions"]
    D --> F
    E --> F
```

### 19.1. Both user-facing views and admin views must be safe

Teams often test public comment pages while forgetting moderation dashboards. Because dashboards display **user-supplied data**, that data remains untrusted even when only admins view the page.

For high-privilege dashboards, prioritize testing inputs:
- Product names.
- Comment/abuse-report bodies.
- Filenames and support ticket subjects.
- Customer names and external API error strings.
- Rich-text evidence previews.

### 19.2. Standard test workflow

1. Provision a **test tenant** and limited-privilege role accounts.
2. Submit the fixture through normal API/UI paths.
3. Verify data is stored per schema/format policy.
4. Log in with the user/customer role and inspect output.
5. Log in with the moderator/admin role in a separate browser context with valid selectors/authorization.
6. Verify HTML/text/URL policies on each view.
7. Trigger lazy rendering, tooltips/modals, navigation, and sorting/searching.
8. Clean up fixtures, test accounts, and test data per policy.

### 19.3. Asynchronous data update paths

- WebSocket messages can inject text into the live DOM.
- Push notifications can contain HTML-like strings.
- Background jobs can build reports/previews from stored data.
- CDN caches can serve stale pre-rendered HTML.
- SSR/hydration can parse state differently from the client.

Do not inspect only the form submission response if content re-renders asynchronously later.

### 19.4. Determinism and cleanup

Tests hitting real staging DBs need **unique fixture IDs**, data isolation, seeded roles, cleanup, and race-safe selectors. If assertions fail because test data did not load, the outcome must be test failure/inconclusive, never "PASS because no script ran."


## 20. Case study 1: product comment triggers XSS in admin dashboard

### 20.1. Context

An app lets customers submit **plaintext** comments. The backend uses a SQL parameterized INSERT, so storage has no SQL injection. The product page uses normal React interpolation, yet the admin dashboard uses an old table/tooltip library rendering raw HTML:

```js
// DO NOT: backend-stored comments remain untrusted data.
tooltip.innerHTML = selectedComment.body;
```

The flaw is not in the safe INSERT, but in a **different output sink** interpreting stored data as HTML.

### 20.2. End-to-end test case

Harmless input fixture:

```text
I am learning <b data-test="markup">HTML</b> & security.
```

Product goal: **plaintext comment**. Expectations:

| Checkpoint | Assertion |
|---|---|
| Submit | Data accepted per schema |
| Storage | Original text or contract normalization preserved |
| Public comment | Exact text; no `b[data-test]` element |
| Admin table | Exact text; no `b[data-test]` element |
| Admin tooltip | On hover/open, exact text; no `b[data-test]` element |
| JSON API | Serializer yields valid JSON without converting data to HTML |
| Browser | Canary never executes; CSP is not the sole reason for PASS |
| Authorization | Only authorized roles can open admin view |

**Where the bug is caught:** if the admin tooltip uses `innerHTML`, structural assertions catch the `<b>` element. This is a regression worth fixing even when the fixture has no executable script.

### 20.3. Proper fix

```js
// Plaintext tooltip:
tooltip.textContent = selectedComment.body;
```

If the table library requires a formatter returning an HTML string, prefer safe DOM-element formatter APIs or context-appropriate template escaping per contract. Never pass raw user input into a formatter merely because the API accepts HTML strings.

### 20.4. Playwright test for the admin path

```ts
test("admin tooltip treats customer comment as plain text",
  async ({ adminPage }) => {
    const raw = '<b data-fixture="admin">Hello</b>';

    // Fixture pre-created in test DB/tenant via internal API.
    await adminPage.goto("/sandbox/admin/comments");

    const row = adminPage.getByTestId("comment-row-fixture");
    await row.hover();

    const tooltip = adminPage.getByTestId("comment-tooltip");
    await expect(tooltip).toHaveText(raw);
    await expect(
      tooltip.locator('b[data-fixture="admin"]')
    ).toHaveCount(0);
  }
);
```

`adminPage` is a **hypothetical test fixture** carrying an admin session in a staging/test tenant, not built into default Playwright. Implementing it requires fixture setup, authn, test data seeding, and cleanup.

### 20.5. Additional defenses

- Shared content rendering policies across user/admin UIs.
- Never mark DB fields as "trusted HTML" merely because the backend validated or used SQL binding.
- Static analysis/code reviews on raw HTML sinks.
- CSP and Trusted Types as defense-in-depth.
- Dedicated regression tests for tooltips, modals, lazy table rows, and admin-only components.

## 21. Case study 2: SSR JSON data breaks HTML document structure

### 21.1. Context

A server-rendered page embeds state:

```html
<script>
window.__INITIAL_STATE__ = {"displayName":"USER_VALUE"};
</script>
```

A programmer calls `JSON.stringify(state)` and interpolates it straight into HTML. If input contains `</script>`, the HTML parser closes the script tag prematurely; JSON parsing/JS string escaping **does not prevent HTML script termination**.

### 21.2. Three-layer oracle

1. **Server response HTML:** state is HTML-safely serialized for script embedding, or transferred outside inline scripts.
2. **Parsed DOM:** no input-created elements/attributes appear outside expected UI.
3. **Hydration:** client reads the exact text value without spawning new DOM nodes from raw state.

### 21.3. Remediation

- Better: fetch JSON from a separate endpoint and render via text APIs.
- If inline SSR state is needed: use your framework's recommended HTML-safe serializer; test `<`/`</script>` and Unicode escapes.
- Never render state via raw template concatenation.
- Never read state and pass it to `innerHTML` from a JSON response.
- Use CSP with nonces/hashes by design if inline scripts exist, never treating CSP as a sanitizer.

### 21.4. Regression test

Tests must confirm the **marker appears in text** and **never becomes DOM structure** both at initial SSR and post-hydration. Run from both direct URL loads and client navigation; use a real browser and treat console/page errors purely as diagnostics.

### 21.5. Do not confuse encoding types

| Control | What problem does it solve? |
|---|---|
| JSON quote/backslash escaping | Protects JSON string syntax |
| HTML-safe JSON serialization | Protects the HTML/script embedding boundary |
| DOM `textContent` | Keeps state values as text on render |
| HTML attribute escaping | Protects data inside quoted HTML attributes |
| URL query serializer | Protects values in URL queries |
| CSP | Restricts some execution, does not fix markup injection |

A single data path can require **multiple context-appropriate steps**; there is no universal "escape everything."

## 22. Comprehensive test matrix by source and output sink

A matrix ensures no context or stage is missed. The table below states **expectations**, not results of executed tests.

| Category | Input/test scenario | Expectation |
|---|---|---|
| HTML text | `Hello <b>world</b>` | Literal text, no user-created `b` |
| HTML entities | `&lt;script&gt;` | Preserves exact text per input, no double-decoding into tags |
| Ampersand | `A & B` | Renders `&` accurately without corruption |
| Quotes | `O'Connor "Demo"` | Exact text/attribute value, does not break out of attribute |
| Script marker | `<script>...canary...</script>` | No executable script node created from plaintext |
| Event handler marker | `<img ... onerror=canary>` | No image/handler created from plaintext |
| DOM textContent | Text with markup-like string | Does not parse markup |
| DOM innerHTML | User text in raw HTML sink | Test catches defect or rejects code path |
| DOM outerHTML | Raw user text at sink | Disallowed for plaintext |
| insertAdjacentHTML | Raw user text | Creates no out-of-policy elements |
| document.write | Untrusted string | Never enters parser source |
| Attribute quote | `" onclick=...`-like text | Creates no `onclick` attribute |
| Single quote | `'` in single-quoted attribute | Proper attribute encoding/DOM value |
| HTML data attr | Unicode + quotes | Value accurate after parsing |
| URL query | `a&b?c#d` | Single query value, no extra keys/fragments |
| URL href scheme | `javascript:...` | Rejected under external HTTPS-only link policy |
| URL userinfo | `https://good@bad` | Validates parsed hostname, not raw prefix |
| URL target blank | External link | Proper `rel` and destination policy |
| Form action | User target URL | Disallows submitting forms to out-of-policy targets |
| CSS theme | Out-of-enum input | Rejected, no CSS source concatenation |
| CSS resource URL | Unapproved URL | Fires no out-of-policy network request |
| JS literal quotes | Quotes/backslashes in user data | JS/HTML-safe serialization |
| Script close | `</script>` in SSR state | Does not unexpectedly close script block |
| HTML JSON state | Unicode/emoji/query chars | Hydration preserves exact semantic data |
| JSON API | HTML-looking string | Proper JSON Content-Type/serializer |
| JSON-to-DOM | API error message | Rendered as text, never `innerHTML` |
| Markdown bold | `**Hello**` | Proper formatting if feature permits |
| Markdown raw HTML | Raw HTML inside Markdown | Sanitized/disabled per policy |
| Rich HTML allowed | `<strong>Text</strong>` | `strong` preserved per allowlist |
| Rich HTML script | `<script>...` | Script stripped, never executes |
| Rich HTML event attr | `onclick` or `onerror` | Attributes stripped by sanitizer |
| Rich HTML bad URL | `javascript:...` | No dangerous href remains |
| Rich HTML malformed | Nested/malformed HTML | Browser DOM contains only allowlisted structure |
| SVG inline | `<svg>...` | Per policy; no event/scriptable nodes |
| MathML | Foreign namespace markup | Per policy; does not bypass sanitizer |
| SVG upload preview | Image resource vs. inline DOM | Proper sandbox/Content-Type/policy |
| Stored comment | Submit→DB→reload | Text stays inert |
| Admin dashboard | User input→admin view | Data never becomes executable markup |
| CMS title | External CMS content→meta tag | Attribute-safe |
| Tooltip | Lazy component hover | Text/attrs never become handlers |
| Modal | Data rendered only on open | Safe after interaction |
| Virtualized list | Item rendered only on scroll | Safe after mount |
| WebSocket data | Async push→DOM | Text-safe post-update |
| postMessage data | Cross-origin message→DOM | Origin/schema validation and safe render |
| SSR hydration | Server HTML→client rerender | No raw HTML sink after hydration |
| SPA navigation | Client route parameter→component | Text/URL-safe |
| Browser back/forward | Cached DOM state restore | Same output policy |
| Unicode/emoji | `Đà Nẵng 👩‍💻` | Content fidelity per contract |
| Combining marks | `e\u0301` | Normalization contract, no lost diacritics |
| Long text | Very long untrusted string | Size/render quotas, no resource exhaustion |
| CSP active | Output tag/attribute injection attempt | Structural assertions still catch bad DOM |
| CSP report-only | Same fixture | Report-only never treated as prevention |
| Trusted Types | Raw assignment to gated sink | Blocked on supporting browsers |
| Trusted HTML path | Sanitized rich HTML | Allowed formatting still renders |
| External resource request | Unsafe URL attribute | No external navigations/requests |
| Time-delayed handler | Image load/error/hover/click | Test triggers event or asserts no handler |
| Browser variations | Chromium/Firefox/WebKit | Results match support matrix |
| No render | Component fails to mount | Test marked **INCONCLUSIVE/FAIL**, not negative PASS |
| WAF/input rejected | Payload never reaches output | Never counted as output-encoding PASS |
| Security regression | Sanitizer/framework upgrade | Golden fixtures and E2E pass |

### 22.1. Defining PASS / FAIL / INCONCLUSIVE

**PASS** when the test delivered data to the sink, positive assertions passed, and all relevant negative/behavioral assertions passed.

**FAIL** when data created disallowed DOM structure, an event handler was spawned, an out-of-policy URL/capability appeared, or valid data was lost without justification.

**INCONCLUSIVE** when the test did not reach the right sink, the environment disabled JavaScript, the sanitizer/fixture diverged from the contract, or the browser lacked the required API with no fallback. Never count INCONCLUSIVE as PASS.

### 22.2. Output does not always have to match raw bytes

HTML source can use entities, JSON can use `\u` escapes, and URL queries use percent encoding. Test that the **semantic value after the appropriate parser** matches original data/contract. For signed payloads/byte-level protocols, raw byte equality is a separate requirement.

### 22.3. Negative tests must maintain a positive control

When verifying a canary did not execute, include a normal check proving:

- The page actually loaded its scripts/application.
- The component actually rendered the fixture.
- Expected click/hover events still fire when designed to do so.
- The browser test environment did not accidentally block **all JavaScript**.
- Request/DB setup completed.

If the page crashed and rendered nothing, "canary did not execute" is not a PASS.


## 23. Integrating XSS output tests into CI and the development lifecycle

### 23.1. A pragmatic test pyramid

| Layer | Test type | Strengths | Limitations |
|---|---|---|---|
| Static/code review | Find raw HTML sinks, unsafe template escapes | Catches dangerous paths lacking fixtures | Does not prove runtime execution |
| Unit | HTML/attribute/URL serializers, sanitizer policy | Fast, pinpoints regressions | Lacks browser parsing and app integration |
| Component | React/Vue/Angular render tests | Checks DOM shape at component scope | DOM emulators can differ from real browsers |
| Integration | HTTP template responses, API/DB persistence | Checks transformations/server config | Does not always trigger dynamic DOM |
| Browser E2E | Playwright Chromium/Firefox/WebKit | Observes HTML parser, events, hydration, navigation | Slow, depends on environment and setup |
| Production monitoring | CSP reports, privacy-preserving client telemetry | Visibility on real traffic | Does not replace proactive tests, has blind spots |

**Recommendation:** run many fast unit/component tests continuously alongside a high-risk E2E subset in CI; run deeper matrices on releases/upgrades. Never rely solely on a single scanner or one Playwright script.

### 23.2. Measure path coverage, not just file counts

A useful coverage dashboard tracks:

- Percentage of output surfaces with owners and identified contexts.
- Percentage of HTML parsing sinks reviewed/tested.
- Percentage of rich-text renderers with sanitizer policies + regression suites.
- Percentage of privileged admin views with stored-input tests.
- Percentage of SSR state embedding paths with script-termination tests.
- Currently supported browser/OS/runtime matrix.
- Number of XSS regression bugs by route/component.
- Number of **inconclusive/flaky** tests and time to fix.

"100 tests PASS" tells you nothing about whether the riskiest sinks were actually tested.

### 23.3. Sample CI setup

A test pipeline might run:

```text
1. Typecheck/lint/static sink rules
2. Unit tests: serializers and sanitizer
3. Component tests: plaintext and rich text
4. Integration tests: API + test DB
5. Browser E2E: route/role/hydration matrix
6. Artifacts: sanitized traces/screenshots/reports
7. Security gate: no critical output regression
```

Never pull real customer data into CI to reproduce XSS. Use synthetic fixtures, isolated test tenants, fake secrets, and per-run cleanup.

### 23.4. Never silence test failures just to make CI green

When a security test fails:

1. Verify the test actually reached the target output sink.
2. Reproduce with the defined fixture.
3. Capture **redacted** DOM subtrees and browser traces.
4. Distinguish markup injection, code execution, and data corruption.
5. Identify owner and impact scope.
6. Fix the sink/serializer/sanitizer/root cause.
7. Add regression fixtures as needed.
8. Re-run neighboring contexts and supported browsers.

Never simply update expected test snapshots to new `innerHTML` output to green a build without a formal change review.

### 23.5. Managing fixtures, payloads, and test data

- Every marker must be **harmless**, such as setting a local boolean canary, never reading cookies/secrets.
- Never send test payloads to external domains.
- Never write browser automation intruding into other tenants or production dashboards.
- Assign test case IDs, feature owners, and policy versions.
- Cap sizes so tests never cause DoS/CI hangs.
- Protect videos/traces/artifacts, as they could accidentally capture session cookies or PII if environments aren't isolated.
- Clean up test accounts/data after runs.

### 23.6. Mutation testing is valuable when controlled

One suite-quality check is **deliberately swapping a safe output API for an unsafe one** in an **isolated test branch/fixture** to verify the suite fails. Never push insecure mutations into production code or deploy test fixtures to public endpoints.

Example in a local test harness:

```text
Variant A: target.textContent = input
Expected: PASS plaintext output tests

Variant B: target.innerHTML = input
Expected: structural assertion FAIL
```

If both A and B pass, the test oracle is weak—for example, asserting only that text is present without inspecting DOM structure.

### 23.7. Do not substitute periodic scans for change-triggered tests

Every time code alters an output sink, sanitizer, template, router, SSR serializer, CSP, or framework version, run the relevant tests. A quarterly security scan may miss regressions immediately after deploy.

## 24. Common mistakes when writing XSS output tests

### 24.1. "No literal `<script>` means safe"

False. XSS spans many contexts, event handlers, URLs, DOM sinks, and transformations. Tests must verify DOM/capability policies instead of searching for one substring.

### 24.2. Blocking `<` on input is the only fix

False. It corrupts valid technical/educational text while leaving JavaScript/URL/attribute contexts exposed. Context-appropriate **output encoding** and input schemas have separate goals.

### 24.3. Using `innerHTML` and asserting only text

False. `element.textContent` can still match the desired string even though input spawned an HTML element; rich text may have valid formatting, yet plaintext fields must assert **zero input-created nodes/attrs**.

### 24.4. Canary did not run, so output is safe

Insufficient. The script might be blocked by CSP, the event never fired, the component never mounted, network didn't load, or JS was disabled. Combine positive/render assertions with DOM structural checks.

### 24.5. Skipping real browsers because JSDOM tests passed

Insufficient. Real HTML parsing, event handling, CSP, SVG namespaces, hydration, and navigation can differ from DOM emulators. Run E2E on supported browser engines for high-risk sinks.

### 24.6. Framework autoescaping protects every context

No. Framework text interpolation may protect text nodes, while raw HTML escape hatches, full URLs, script embedding, and CSS require separate controls.

### 24.7. Sanitizing at input suffices for every output

False. A rich HTML sanitizer protects one HTML policy/context; data might later flow into URL/JS/CSS/SQL. Apply **context-specific protection at every sink**.

### 24.8. "Database queries are parameterized, so there is no XSS"

False. SQL parameterization prevents SQL source injection, yet stored data can still trigger XSS when rendered in an admin tooltip or HTML email.

### 24.9. Passing on one stored-data page means every page passes

False. The same field may use React interpolation on one view and `innerHTML` on another. Inventory every display location, prioritizing privileged views.

### 24.10. Snapshot diffs are enough proof

No. Snapshots compare HTML strings while missing late-firing event handlers, URL navigation, or post-hydration DOM mutations. Use behavioral and structural assertions.

### 24.11. Rejecting all HTML-looking text counts as PASS

Incorrect when a field permits plaintext with `<` and `>`. Tests must verify **data fidelity** alongside non-execution, never demanding data loss for safety.

### 24.12. CSP Report-Only already blocks XSS

False. Report-only observes policy violations without blocking like enforcing CSP. Even active CSP does not replace output encoding.

### 24.13. Trusted Types sanitize automatically

False. Trusted Types enforce a value class at DOM sinks, yet the **policy creating TrustedHTML** must still sanitize properly. A policy returning raw strings is a semantic bypass.

### 24.14. URL encoding stops all dangerous links

False. `encodeURIComponent` helps for a single URL component, whereas raw full URLs can carry `javascript:`, `data:`, or disallowed hosts. Use a URL parser and scheme/host checks.

### 24.15. "An XSS payload in a comment proves an attacker"

Not necessarily. A user may be teaching, writing technical docs, or filing a bug report. Security decisions should rest on context and behavior rather than labeling intent from text.

### 24.16. Testing only HTTP HTML responses without client DOM

Wrong for DOM-based XSS and hydration; browsers can construct HTML from `location`, `postMessage`, API responses, or stored state post-load.

### 24.17. Stripping unusual characters equals security

Stripping Unicode/emoji/quotes/HTML-like text does not replace trust boundaries. It causes data loss or search mismatches. Validators should reject only what the business schema forbids.

### 24.18. Never testing navigation or user interactions

An injected event handler might fire only on hover, click, focus, image load/error, or modal open. Drive realistic workflows or assert no handlers/nodes exist when plaintext is required.

### 24.19. Failing to isolate test tenants and secrets

Running canaries on production with real data increases risk, complicates cleanup, and can cause real impact. Use harmless sandboxed fixtures with explicit authorization and bounds.

### 24.20. Overlooking false negatives from CSP or rejected fixtures

When a fixture is rejected early, a non-executing canary says nothing about escaping. A quality test suite reports **test setup failure/inconclusive** rather than passing.


## 25. Self-assessment exercises with answers

### Exercise A — HTML markup in a plaintext comment

A user enters:

```text
I am learning <b>HTML</b> and security.
```

**Question:** Should the output test treat the HTML tag as malicious and strip it?

**Answer:** If the field is **plaintext**, it must render `<b>`/`</b>` as text without creating a `<b>` node. Do not strip valid educational content. Use `textContent`/template autoescaping and assert both text and DOM shape.

### Exercise B — SQL-safe data causes dashboard XSS

A comment was INSERTed via prepared statement; the dashboard later renders it with `innerHTML`.

**Answer:** SQL injection defense does not fix XSS output sinks. Fix the dashboard to use a text API or an HTML sanitizer if rich text is permitted, then test the stored-data→admin-render path.

### Exercise C — Canary blocked by CSP

An `<img onerror=...>` attribute appeared in the DOM, yet CSP blocked the handler. The test asserted only that `window.__xssCanary` was not true.

**Answer:** **Insufficient.** The plaintext output invariant was violated because an element/handler was created. Structural assertions must FAIL even when CSP blocks execution.

### Exercise D — Rendering via DOM `textContent`

```js
element.textContent = '<b data-test="x">Hi</b>';
```

**Question:** What is the expected DOM?

**Answer:** Literal text containing `<b...>`; zero `b[data-test=x]` elements. Test both positive text fidelity and negative element count.

### Exercise E — React interpolation vs. raw HTML

```tsx
<p>{userName}</p>
```

versus:

```tsx
<div dangerouslySetInnerHTML={{ __html: userName }} />
```

**Answer:** Normal interpolation renders text; the escape hatch invokes the HTML parser. Never use raw HTML for plaintext. For rich HTML, a sanitizer and policy tests are mandatory.

### Exercise F — HTML attribute containing quotes

A user-supplied product title `O'Connor "Demo"` is output in `title`.

**Answer:** Use attribute-safe template escaping or a DOM property. Browser tests verify the actual `title` value and confirm no new attributes were created by quotes.

### Exercise G — Query string with `&`

`userSearch = "a&role=admin"` is appended to `/search?q=`.

**Answer:** Use `URLSearchParams.set("q", userSearch)` to keep it as one query value; the backend still enforces keys, schema, and authorization. This ensures URL structure safety, not all XSS sinks.

### Exercise H — `href` with `javascript:`

Link text is HTML-escaped, yet user-supplied `href` carries a `javascript:` scheme.

**Answer:** HTML escaping is not URL scheme validation. Accept only schemes/destinations per business policy and use safe attribute rendering.

### Exercise I — JSON inside an HTML script

SSR embeds raw `JSON.stringify(data)` into `<script>`, and the data contains `</script>`.

**Answer:** A JSON-safe string is insufficient for the HTML parser. Use HTML-safe JSON serialization or a separate JSON endpoint; test both HTML response and post-hydration browser DOM.

### Exercise J — Markdown rich text

An app permits `**bold**` while disallowing raw HTML scripts.

**Answer:** Test positive `strong` formatting and negative disallowed tags/event handlers/dangerous hrefs. Use a maintained sanitizer, never a regex stripping `script`.

### Exercise K — SVG inside rich text

A sanitizer permits HTML without specifying a policy for inline SVG/MathML.

**Answer:** Define an explicit allow/deny policy for namespaces; test malformed/foreign-content parsing and the browser DOM. Do not assume an HTML tag policy covers everything.

### Exercise L — Stored XSS via admin tooltip

A user submits a harmless markup fixture; the public page uses a text API while the admin tooltip uses raw HTML.

**Answer:** This shows why every render target must be inventoried. Test across roles and trigger the tooltip; fix the admin sink, not only the public view.

### Exercise M — DOM-based XSS from query

The browser reads `location.search` and assigns it to `innerHTML`. The initial HTTP response contains no query text.

**Answer:** Server response string tests will miss this. Use Playwright/browser navigation tests, DOM structure checks, and behavioral assertions.

### Exercise N — Playwright checks absence only

A test asserts `page.locator("script").toHaveCount(0)` when the target component failed to mount.

**Answer:** **INCONCLUSIVE/FAIL**, not PASS. Positively assert the data rendered into the target sink. Absence of scripts due to a missing component proves no defense.

### Exercise O — Tests with JavaScript disabled

A test runner loads a page with `javaScriptEnabled=false` and asserts the canary did not run.

**Answer:** Cannot prove JavaScript execution is prevented in a real browser. Run a browser with JS enabled, positive controls, and structural checks.

### Exercise P — Sanitizer function passes while view uses raw input

`const safe = sanitize(raw)` is called, yet `innerHTML = raw`.

**Answer:** Passing sanitizer unit tests is not enough. E2E tests must verify the **final sink** receives the sanitized output. Centralize rendering APIs and enforce trust boundaries.

### Exercise Q — CSP Report-Only

The policy header is `Content-Security-Policy-Report-Only`.

**Answer:** Does not block like enforcing CSP. Tests may verify reports, yet output encoding/sanitizers must still PASS and runtime safety must not rely on report-only.

### Exercise R — Pass-through Trusted Types policy

A Trusted Types policy is registered, yet its callback returns the raw HTML string unchanged.

**Answer:** Enforcement does not magically make values safe; the policy implementation must sanitize/verify trust soundly. Test raw sink rejection and the approved sanitizer path separately.

### Exercise S — Browser matrix

Chromium tests pass; WebKit has not been run.

**Answer:** Report PASS only for the tested Chromium version. If WebKit/Safari is supported, add browser coverage or explicitly document the testing limitation.

### Exercise T — Unicode text

A fixture contains `Đà Nẵng 👩‍💻 & <b>code</b>`; the app strips all non-ASCII characters before rendering.

**Answer:** Fails **data fidelity**. Injection prevention must preserve valid Unicode per field contract and encode at the output sink—never "sanitize" by deleting characters/diacritics.

### Exercise U — Zero console errors

The page shows no page errors/console warnings despite HTML injection being present.

**Answer:** Console silence does not prove safety. Test DOM shape, URL schemes, event behavior, hydration, and CSP independently.

### Exercise V — Outcome when input is rejected before render

An XSS-looking fixture gets HTTP 422 from the API due to field length limits, with no DOM rendered.

**Answer:** Cannot count as an output-encoding PASS for that path. Use a schema-valid fixture and prove it actually renders, or mark **not exercised/inconclusive**.

### Exercise W — Mutation test

Tests pass both when a component uses `textContent` and when swapped to `innerHTML`.

**Answer:** The oracle lacks structural/behavioral assertions. Add checks for no new tags/attributes and a positive control. Perform mutations only in isolated test fixtures/branches.

### Exercise X — Download URL and HTML link

A filename containing `#` and `&` is placed in a download link.

**Answer:** Validate an opaque file ID/route, use a URL component serializer to keep filename/data scoped, bind via HTML attribute/DOM APIs, and verify download permissions. URL encoding does not replace path traversal defense or object-level authorization.

## 26. Code review and XSS output testing checklist

### Source-to-sink inventory

- [ ] Every user-controlled/external data field has a list of critical output sinks.
- [ ] Reflected, stored, DOM-based, and second-order rendering paths are distinguished.
- [ ] Public views, admin/moderation/support dashboards, tooltips, modals, and notifications are covered.
- [ ] Data in DB/webhooks/CMS/queues is never assumed trusted merely because it was stored.
- [ ] Every sink has an explicit plaintext, URL, JS, CSS, or sanitized rich HTML contract.
- [ ] Owners and test IDs are mapped to high-risk output surfaces.
- [ ] Input validation is not conflated with output encoding in security acceptance criteria.

### HTML text and attributes

- [ ] Plaintext uses HTML text escaping or DOM `textContent`/safe framework interpolation.
- [ ] Quotes/ampersands/angle brackets/Unicode round-trip per contract.
- [ ] HTML attributes are escaped for quote context or assigned via DOM properties.
- [ ] No `on*` attributes generated from user content.
- [ ] No raw user strings concatenated into inline `onclick`/`onerror`.
- [ ] No raw `innerHTML`/`outerHTML`/`insertAdjacentHTML` from untrusted plaintext.
- [ ] When raw HTML APIs are used, provenance of sanitized/trusted content is reviewed and tested.
- [ ] Assertions verify both text presence and absence of unexpected DOM nodes.

### URLs, scripts, CSS, rich content

- [ ] URL query values are serialized via URL-aware APIs, never raw string concatenation.
- [ ] Full destination URLs are parsed and obey per-feature scheme/host/port policies.
- [ ] `javascript:`/unapproved `data:` schemes cannot enter link sinks.
- [ ] SSR/inline JSON uses HTML-safe script embedding or a separate JSON endpoint.
- [ ] JSON serializers are not mistaken for HTML-safe script data serializers.
- [ ] CSS values use typed/allowlisted inputs, never raw stylesheet concatenation.
- [ ] Rich Markdown/HTML passes through a versioned sanitizer policy.
- [ ] Rich-text tests preserve valid formatting and strip executable tags/attrs/URLs.
- [ ] SVG/MathML/foreign-content handling has an allow/deny policy and browser tests.
- [ ] CSP is tested as defense-in-depth, not a replacement for output escaping.
- [ ] Trusted Types enforcement/policies are tested on supporting browsers with no trust-bypass policy.

### Test oracles and framework behavior

- [ ] Positive tests prove untrusted input actually reaches the intended output sink/component.
- [ ] Negative tests check DOM shape/attributes/href and observable execution.
- [ ] Canary markers are harmless and confined to developer-controlled apps/test tenants.
- [ ] Tests do not rely solely on "no `<script>`" or "no console errors."
- [ ] Relevant click/hover/load/focus events are exercised when triggerable.
- [ ] Data is tested across SSR, hydration, rerenders, lazy mounting, and SPA navigation.
- [ ] Unit renderer tests, component tests, integration, and browser E2E are combined.
- [ ] Framework escape hatches (React raw HTML, Vue `v-html`, Angular trust bypass, template `safe`) are tested.
- [ ] Product browser matrix documents supported versions/scope.
- [ ] CSP/Trusted Types have regression tests without masking remaining output injection.
- [ ] Setup failures/no-render/unsupported browsers report INCONCLUSIVE/FAIL, never PASS.

### Stored data, security, and operations

- [ ] Stored user input is tested across both public and privileged views.
- [ ] DB/test tenants/roles are isolated, with data cleanup and proper authn/authz.
- [ ] Tests never use production secrets/cookies/PII as fixtures.
- [ ] Network/navigation tests use only local/mocked approved destinations.
- [ ] Traces/screenshots/videos/artifacts are redacted and access-restricted.
- [ ] Sanitizer/framework/browser upgrades trigger the regression suite.
- [ ] CI security failures have owners, triage, evidence, and root-cause fixes.
- [ ] Unicode/text fidelity is tested alongside non-execution.
- [ ] WAFs, CSP report-only, or browser defaults do not replace source-to-sink protections.
- [ ] Never claim "XSS-free" from a single payload, scanner, or browser test.

## 27. Seven-step workflow for XSS output testing

1. **Inventory** untrusted data sources and where they render. Classify plaintext, HTML attributes, URLs, JS, CSS, and rich content.
2. **Define the expected contract.** Plaintext displays literal text; rich HTML retains allowlisted formatting; URLs point only to approved destinations.
3. **Select context-appropriate fixtures** with Unicode, quotes, delimiters, HTML-like markers, and harmless canaries causing no network exfiltration.
4. **Write multi-layer tests:** unit serializers, template integration, component DOM, browser E2E, and stored-data/multi-role workflows.
5. **Build strong oracles:** verify text renders accurately; no out-of-policy DOM/scripts/handlers/URLs exist; exercise relevant events and hydration stages.
6. **Fix root causes:** context-appropriate output encoding, safe DOM APIs, policy-backed sanitizers, URL validation, CSP/Trusted Types defense-in-depth—without deleting valid data to pass tests.
7. **Integrate into CI and maintain:** record test IDs/owners, browser matrices, policy versions; re-run on rendering/sanitizer/framework changes and track inconclusives and flakiness.

```mermaid
flowchart TD
    A["Source-to-sink inventory"] --> B["Context contract"]
    B --> C["Benign/unicode fixtures"]
    C --> D["Unit + integration"]
    D --> E["Browser DOM/behavior tests"]
    E --> F{"Oracle PASS?"}
    F -->|"No"| G["Investigate sink and fix"]
    G --> D
    F -->|"Yes"| H["CI gate + regression coverage"]
```

## Key takeaways

**An XSS output test is not a contest to see how many characters a filter strips.** It verifies whether untrusted data traversing the output pipeline **stays data** instead of turning into executable HTML/JavaScript/CSS/URL/DOM structure. A string containing `<b>` can be completely valid in a plaintext comment; the bug occurs when the browser creates a `<b>` node against the contract.

**Context is paramount:** HTML text and attributes have different escaping rules; URL query encoding does not replace scheme policies; JSON serialization does not protect HTML script embedding; rich HTML requires allowlist sanitizers and browser verification; framework autoescaping does not cover escape hatches. CSP and Trusted Types add defense without replacing these boundaries.

For reliable conclusions, always include **positive assertions** proving data rendered and **negative/behavioral assertions** proving no out-of-policy elements/handlers/navigations/code execution occurred. Combine unit tests, component tests, HTTP integration, browser E2E, stored-data multi-role workflows, and SSR/hydration checks. A canary that didn't fire because a page failed to mount or CSP blocked the script does not prove output encoding is correct.

**Final invariant:** at every output sink, data from requests, databases, CMSs, webhooks, or any untrusted source must be serialized according to **the exact target language/context**, preserving contract-valid content without becoming executable syntax or unauthorized actions when browsers parse, render, or interact with it.
