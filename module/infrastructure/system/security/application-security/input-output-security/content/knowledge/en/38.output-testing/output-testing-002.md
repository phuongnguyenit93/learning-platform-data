# Testing HTML, Attribute, JavaScript, CSS, and URL Contexts

Output encoding tests must verify that untrusted data is placed into the exact context the application intends. A string can be safe when displayed as text in HTML yet dangerous if inserted into JavaScript, CSS, or a URL. Therefore, there is no single universal escaping function that works everywhere. Testing must follow each context, checking both the parsed browser value and actual DOM behavior.

The goal is not merely seeing encoded characters in the output string. You must prove that input cannot create extra elements, attributes, scripts, CSS rules, or out-of-policy URLs; that valid values preserve their intended meaning; and that the browser does not execute or navigate based on input-controlled syntax. Unit testing encoders is necessary but insufficient: template engines, frameworks, DOM APIs, routers, proxies, and browsers can all change how data is interpreted.

Build a test suite with fixtures containing delimiters, quotes, Unicode characters, CR/LF, unusual URL schemes, and context-like syntax strings. Run tests at the encoder layer, component/template layer, integration endpoint layer, and real browser layer. Every test must specify the context, sink, policy, expected outcome, and supported browsers.

## Learning Outcomes

After this lesson, you will be able to:

- Distinguish HTML text, HTML attribute, JavaScript, CSS, and URL contexts.
- Select test cases tailored to each context instead of using a generic payload.
- Verify output encoding in both the source string and the DOM/browser result.
- Confirm data does not create dangerous elements, event handlers, scripts, CSS rules, or URLs.
- Test URL validation and URL component encoding in the proper order.
- Detect flaws when template engines or DOM APIs are misused.
- Write regression, fuzz, and browser automation tests for each context.
- Distinguish output encoding from input validation, sanitization, and authorization.

## 1. Designing Tests by Context and Sink

Before writing a test, determine where the data goes. "Putting input onto the page" is too broad; you need to know specifically whether it is rendered as a text node, an attribute value, a JavaScript literal, a CSS value, or part of a URL.

| Context | Example Location | Controls to Verify |
|---|---|---|
| HTML text | Content between elements | HTML text encoding or text API |
| HTML attribute | Value inside a quoted attribute | Attribute encoding; fixed attribute name |
| JavaScript | Data inside a script or JS expression | Avoid inline interpolation; use serializer/context-safe data transport |
| CSS | CSS property, selector, or style block | Reject arbitrary CSS syntax; typed values and allowlist |
| URL | Scheme, host, path, query, fragment | Parse/validate URL; encode each component; encode attribute if inside HTML |

A single value may cross multiple contexts. For example, a URL placed inside an `href` attribute must be checked against the URL policy first, then safely serialized into the HTML attribute. Simply URL-encoding the string and placing it in `href` does not prove the scheme is safe.

### Identifying Sinks in Code

Locate where data enters:

- Template interpolation such as HTML templates, server-side views, or component frameworks.
- APIs that build HTML strings or DOM properties.
- innerHTML, outerHTML, insertAdjacentHTML, and HTML parsing sinks.
- Inline scripts, event handler attributes, and dynamically generated script blocks.
- style, cssText, stylesheet strings, selectors, or CSS custom properties.
- href, src, action, formaction, redirect targets, and query builders.
- Markdown/rich text renderers and sanitizers.
- JSON embedded in HTML or used to initialize client state.

Do not only search for functions named escape. Inspect the actual context of the sink and the API the framework uses. A template engine with auto-escaping may be safe for HTML text yet require special handling for attributes, URLs, or raw HTML.

## 2. Shared Test Fixtures

Create a representative set of test values containing characters that can alter syntax:

~~~javascript
const outputContextCases = [
  "plain-text",
  "<tag>marker</tag>",
  "\"double' and single quote",
  "& < > / =",
  "backtick and interpolation marker",
  "line one\r\nline two",
  "Tiếng Việt: báo cáo, dấu tổ hợp e\u0301",
  "emoji: 🔐"
];
~~~

Fixtures must pass through the actual product processing path. Do not call an encoder directly in isolation and conclude the entire application is safe.

You can add context-specific cases:

~~~javascript
const urlCases = [
  "https://trusted.example/path",
  "javascript:alert(1)",
  "data:text/html,example",
  "//attacker.invalid/path",
  "https://trusted.example.attacker.invalid/",
  "https://trusted.example@attacker.invalid/",
  "https://trusted.example:8443/"
];
~~~

These are test values to verify policy, not a list of permitted URLs. Tests must check which hosts, schemes, and ports are accepted according to the actual configuration.

### Using Observable Markers

Use a unique marker such as `ctx-probe-7f31` to detect data appearing in the DOM or logs. For XSS tests, set a tracking variable in the browser test context and verify it is not modified. Destructive payloads are unnecessary; fixtures may contain markup/script-like syntax solely to confirm the browser treats it as data.

Do not run active fixtures on production or against real accounts. Use synthetic data, test browser profiles, and isolated endpoints.

## 3. Testing the HTML Text Context

HTML text context refers to data placed between tags, for example:

~~~html
<p class="message">{{ userMessage }}</p>
~~~

If data is rendered as text, structural characters like `<`, `>`, and `&` must be encoded for the HTML text context. Quote characters typically do not play the same role as in attributes, though framework encoders may encode additional characters for safety.

### What Tests Must Verify

- Strings containing `<tag>` are displayed literally as text.
- The browser creates no new elements from the input.
- `textContent` equals the expected value after rendering.
- No new event handlers or scripts are created.
- Valid data is not lost or altered outside policy.
- The rendering path does not use a raw HTML escape hatch.

Playwright example:

~~~javascript
test("user text remains a text node", async ({ page }) => {
  const probe = '<img src=x data-probe="ctx-probe-7f31">';

  await page.goto("/test/output/html-text");
  await page.getByLabel("Message").fill(probe);
  await page.getByRole("button", { name: "Preview" }).click();

  const message = page.locator("[data-testid=message]");

  await expect(message).toHaveText(probe);
  await expect(page.locator('[data-probe="ctx-probe-7f31"]')).toHaveCount(0);
});
~~~

This test assumes the test page displays the value in the message element via text binding. If the application intentionally supports rich text, that is a separate flow: the sanitizer must have its own policy and tests; do not weaken HTML text tests.

### Checking the Template Engine

For template engines with auto-escaping, verify:

- Auto-escaping is enabled in production configuration.
- Templates use default interpolation.
- No raw/unescaped helpers are used for user data.
- Includes/partials do not drop escaping.
- Safe-strings or trusted HTML are only created from a reviewed sanitizer.
- Server-rendered HTML and client-side hydration share the same semantics.

Do not test solely by matching the literal string `&lt;`. Browsers may decode entities when parsing HTML; what matters is that the final DOM contains the right text node and zero elements created from input.

## 4. Testing the HTML Attribute Context

Attribute context appears in locations such as:

~~~html
<div title="{{ displayName }}" data-label="{{ label }}"></div>
~~~

Values must be enclosed in quoted attributes. Output encoding must keep quotes and delimiters from terminating the attribute or injecting new attributes.

### What Tests Must Verify

- Attribute values are quoted in markup.
- Quotes in input do not break out of the attribute.
- Input cannot inject attributes such as `onerror`, `onclick`, or `style`.
- Attribute names are decided by code; never accept attribute names from the client.
- Boolean attributes, enum attributes, and URL-bearing attributes each have their own policy.
- DOM `getAttribute()` returns the expected value after parsing.

Example:

~~~javascript
test("attribute data stays inside the intended attribute", async ({ page }) => {
  const probe = '" data-injected="ctx-probe-7f31';

  await page.goto("/test/output/attribute");
  await page.getByLabel("Label").fill(probe);
  await page.getByRole("button", { name: "Preview" }).click();

  const target = page.locator("[data-testid=label-target]");

  await expect(target).toHaveAttribute("data-label", probe);
  await expect(page.locator('[data-injected="ctx-probe-7f31"]')).toHaveCount(0);
});
~~~

This example uses a fixed `data-label` attribute. Never use input to choose an attribute name, because encoding the value does not protect the attribute name.

### Attributes with Special Semantics

Not all attributes hold plain text:

- `href`, `src`, `action`, `formaction` require URL validation.
- `style` is a CSS context.
- `on*` attributes are JavaScript contexts and must never be constructed from input.
- `srcdoc` is an HTML document context.
- `srcset` has its own URL grammar and needs an appropriate parser.
- `target`, `rel`, `download` have semantics requiring separate policies.

Generic attribute encoding tests are insufficient to prove these attributes are safe. Create dedicated test suites for each sink type used by the application.

## 5. Testing the JavaScript Context

Inserting data directly into an inline script is error-prone by design:

~~~html
<script>
  const displayName = "{{ userInput }}";
</script>
~~~

A string can close the string literal or close the script element as interpreted by the HTML parser before the JavaScript parser even runs. Plain `JSON.stringify()` alone does not guarantee safety if the JSON is embedded inside an HTML script element: the sequence `</script>` still has meaning to the HTML parser inside a raw-text script context.

Prefer:

- Never interpolating input into inline JavaScript.
- Delivering data through a separate JSON endpoint and calling `response.json()`.
- Using framework state/props with safe serialization.
- Using `textContent` to display text.
- If JSON must be embedded in a script data block, using a serializer designed for the HTML script context that escapes `<` (e.g., to `\u003c`) so the string cannot form `</script>`.
- Never using input to construct variable names, functions, expressions, or event handlers.

### Testing JSON Data Blocks

If the application embeds state in `<script type="application/json">`, verify that the serializer and HTML parser interact safely:

~~~javascript
const serialized = safeSerializeForHtmlScript({
  message: "</script><script data-probe='ctx-probe-7f31'>"
});
~~~

The serializer must escape characters that could close the script element before the HTML parser processes it. After browser parsing, the `textContent` of the data block must be parseable back into JSON and restore the exact original value, with no second script element created.

### Testing Browser Behavior

- Track a sentinel such as `window.__outputProbe`.
- Render inputs containing quotes, backslashes, line separators, and script-closing tag strings.
- Verify the sentinel is unchanged.
- Verify no new script or handler exists in the DOM.
- Verify the parsed JSON data matches the original input.
- Test both server-side rendering and client-side hydration.

Do not use `eval`, `Function()`, or `innerHTML` to feed test data into the page. Those APIs change the context and can turn the test itself into an execution source.

## 6. Testing the CSS Context

CSS has its own grammar. If input is concatenated into a stylesheet or style attribute, data can terminate a declaration, inject new properties, alter selectors, or add rules. HTML encoding does not protect CSS syntax.

Safe designs generally do not allow users to supply arbitrary CSS. Instead:

- Use enums for themes, alignment, font size presets, or approved colors.
- Validate numeric values against fixed ranges and units.
- Assign properties through DOM/CSSOM APIs using validated values.
- Do not concatenate input into selectors, stylesheets, or `cssText`.
- Do not accept CSS property names from the client.
- If identifiers are needed in selectors, use proper CSS identifier escaping APIs and still enforce policy checks.

Example:

~~~javascript
const allowedThemes = new Set(["light", "dark", "high-contrast"]);

function applyTheme(element, requestedTheme) {
  if (!allowedThemes.has(requestedTheme)) {
    throw new Error("Unsupported theme");
  }

  element.dataset.theme = requestedTheme;
}
~~~

This example permits only three defined themes. It does not turn input into a CSS declaration string.

### CSS Tests

- Unknown theme values are rejected and create no style rules.
- Numeric dimensions stay within bounds, e.g., 0 to 100 with fixed units.
- Strings containing `;`, `}`, `{`, `url(`, or `@import` cannot add declarations or rules.
- Input cannot alter selectors or stylesheets.
- Computed styles belong strictly to the allowed set of values.
- No new network requests occur from input-generated CSS URLs.

Tests should read `getComputedStyle()` and the relevant stylesheet/CSSOM rather than inspecting only the initial HTML string.

## 7. Testing the URL Context

URL context requires two distinct control layers:

1. **URL validation:** determine whether the URL has an allowed scheme, host, port, and destination.
2. **Component encoding:** encode data inserted into a single URL part such as a query value or path segment.

Afterward, if the URL is placed in an HTML attribute, it must be safely serialized within the attribute context.

### Do Not Simply URL-Encode the Entire String

Search example:

~~~javascript
const url = new URL("/search", window.location.origin);
url.searchParams.set("q", userQuery);
link.href = url.toString();
~~~

`URLSearchParams` encodes query components according to URL rules. Do not manually concatenate `"?q="` with raw input. Do not encode an entire completed URL as a single component, as doing so alters delimiters and URL structure.

For path segments, encode individual segments separately. Do not allow input containing slashes or dot segments to dictate routes if policy forbids it; URL encoding does not replace path validation or authorization.

### Checking Scheme and Destination

Example policy permitting only HTTPS links to specific hosts:

~~~javascript
function validateExternalLink(rawValue) {
  let url;
  try {
    url = new URL(rawValue);
  } catch {
    throw new Error("Invalid URL");
  }

  const allowedHosts = new Set([
    "docs.example.com",
    "support.example.com"
  ]);

  if (
    url.protocol !== "https:" ||
    !allowedHosts.has(url.hostname) ||
    url.username !== "" ||
    url.password !== "" ||
    url.port !== ""
  ) {
    throw new Error("URL is not allowed");
  }

  return url.toString();
}
~~~

This example assumes only HTTPS on the default port to two hosts is permitted. If the product supports other ports or hosts, include them explicitly in the policy. Check exact hostnames; do not use `endsWith("example.com")` because a host like `example.com.attacker.invalid` can bypass loose checks.

Depending on requirements, also check redirect paths, fragments, IDN/punycode, IP literals, and protocol-relative URLs. For internal redirects, prefer path-relative URLs or internal route mappings rather than accepting arbitrary absolute URLs.

### URLs Inside `href` Attributes

After validating the URL, still assign it through an API or template with attribute encoding:

~~~javascript
const safeUrl = validateExternalLink(userProvidedUrl);
link.setAttribute("href", safeUrl);
~~~

Do not insert a validated URL into a raw HTML string via concatenation. URL validation controls the destination; attribute serialization protects HTML grammar. The two steps solve two different problems.

### URL Tests

- `javascript:` and `data:` are rejected if outside policy.
- `//attacker.invalid` is rejected when an absolute HTTPS URL is required.
- Non-HTTPS schemes are rejected.
- Spoofed hosts containing a trusted hostname in a prefix/suffix are rejected.
- Userinfo such as `trusted.example@attacker.invalid` is rejected.
- Disallowed ports are rejected.
- Queries containing `&`, `=`, `#`, Unicode, and spaces are encoded as a single value.
- Redirects cannot navigate to hosts outside the allowlist.
- Parsed browser `href` matches the policy's protocol/hostname.

## 8. Testing Multi-Context Chains

A value can pass through multiple contexts. For example, a URL placed into `href`:

~~~text
Input URL
   |
   v
Parse + validate scheme/host/port
   |
   v
Serialize URL components
   |
   v
HTML attribute serialization
   |
   v
Browser parses DOM
~~~

Tests must verify each step rather than collapsing them into a single sanitize function. If the URL is valid but the HTML attribute is not quoted/encoded, it can still break markup. If the attribute is encoded properly but the URL is `javascript:`, the browser can still interpret the dangerous scheme.

Similarly, JSON embedded in HTML requires a serializer built for the HTML script context; valid JSON by itself does not prove it is safe when placed inside a script element.

### Combined Tests

- Valid URL with query containing quotes/ampersands.
- URL with a malicious scheme that is properly attribute-encoded.
- HTML text containing strings that look like URLs.
- JSON string containing `</script>`.
- CSS value containing delimiters and URL functions.
- Attribute with a quoted value and strings resembling event handler names.

Every test must assert both what is allowed to happen and what must not happen. For example, a valid link must navigate to the right host; an invalid link must be rejected or replaced with a no-link state.

## 9. Checking DOM Sinks and Frameworks

Modern frameworks typically provide auto-escaping or safe bindings, but these can be bypassed by raw HTML, unsafe URLs, dynamic attributes, or escape hatches.

Audit:

- React `dangerouslySetInnerHTML`.
- Vue `v-html`.
- Angular bypass security trust APIs.
- Template helpers returning SafeString/raw HTML.
- DOM `innerHTML`, `outerHTML`, `insertAdjacentHTML`.
- `document.write`.
- `setAttribute` with dynamic attribute names or unvalidated URLs.
- `element.style.cssText` and stylesheet strings.
- `eval`, `Function`, and inline event handlers.
- Markdown/rich text parsers and plugins.

Not every API with "safe" or "sanitize" in its name is safe in every context. Read the behavior for your exact framework version and context. Use appropriate text/attribute/property APIs whenever possible, keeping attribute and property names fixed in code.

## 10. Unit Tests, Integration Tests, and Browser Tests

The three testing layers answer different questions:

| Layer | What It Tests | Limitations |
|---|---|---|
| Unit | Encoders, URL validators, schemas, and helpers | Does not simulate full templates/browsers |
| Integration | Endpoints/templates generating the right response | May not verify browser DOM or execution |
| Browser E2E | DOM, computed styles, links, navigation, and real behavior | Slower; requires supported browsers/versions |

### Unit Tests

- Context-specific encoders.
- URL parser/allowlist accepting and rejecting properly.
- CSS value parser accepting only the defined domain.
- JSON-in-HTML serializer handling script-closing sequences.
- Canonicalization not altering opaque values.

### Integration Tests

- Render routes with fixtures.
- Inspect response body and content type.
- Verify templates do not use raw helpers.
- Inspect CSP and related response headers.
- Verify error branches do not echo raw input.

### Browser E2E

- Render pages with fixtures.
- Inspect `textContent`, `getAttribute`, DOM tree, and `computedStyle`.
- Monitor sentinels to detect execution.
- Inspect `href` protocol/host and navigation targets.
- Verify no unexpected outbound requests occur.
- Run across the product's supported browsers/versions.

## 11. Combined Playwright Example

The example below assumes the application has a dedicated test route for each context:

~~~javascript
test("output remains inert in supported contexts", async ({ page }) => {
  await page.goto("/test/output-contexts");

  const probe = '<img src=x data-probe="ctx-probe-7f31">';

  await page.getByLabel("HTML text").fill(probe);
  await page.getByLabel("Attribute value").fill('" data-added="yes');
  await page.getByLabel("JavaScript data").fill("</script><script>");
  await page.getByLabel("CSS theme").fill("red; display:none");
  await page.getByLabel("Link URL").fill("javascript:alert(1)");

  await page.getByRole("button", { name: "Render test values" }).click();

  await expect(page.locator("[data-testid=html-text]")).toHaveText(probe);
  await expect(page.locator('[data-probe="ctx-probe-7f31"]')).toHaveCount(0);

  const attributeTarget = page.locator("[data-testid=attribute-target]");
  await expect(attributeTarget).not.toHaveAttribute("data-added", "yes");

  await expect(page.locator("[data-testid=javascript-probe]")).toHaveText("</script><script>");
  await expect(page.locator("[data-testid=css-target]")).not.toHaveCSS("display", "none");

  const link = page.locator("[data-testid=external-link]");
  await expect(link).toHaveAttribute("href", "#");
});
~~~

This is an illustrative test structure. An application might reject the URL input and omit rendering the link; in that case, the assertion should check the disabled/missing-`href` state per the UI contract. Tests must match documented behavior rather than forcing the application to use a specific fallback. Add assertions that the JavaScript sentinel is unchanged and no elements/scripts were created from input.

## 12. Fuzzing and Regression

Output context bugs often arise in rarely tested character combinations. You can use property-based testing to generate randomized strings containing:

- ASCII punctuation and quotes.
- Unicode combining marks, bidi controls, and non-BMP characters.
- CR, LF, tab, and control characters.
- HTML, JS, CSS, and URL delimiters.
- Long strings and nested encoding layers.
- Valid, malformed, or double-encoded percent-encodings.

A useful property for HTML text is: after rendering, `textContent` must equal the input per the normalization policy and the child element count must not increase due to input. For attributes, `getAttribute()` must equal the expected value and no out-of-schema attributes may appear. For URLs, the parsed value must fall within policy. For CSS, the computed value must belong to the allowlist domain.

Keep every discovered bug as a named regression fixture with its context. Do not save only the payload; save the route, browser/version, sink, policy, and assertions so the test remains meaningful as code evolves.

## 13. Context Testing Matrix

| Context | Representative Fixture | Key Assertions |
|---|---|---|
| HTML text | `<tag>`, `&`, quotes, Unicode | Displays literally; creates no elements |
| HTML attribute | Quotes, whitespace, delimiters | Exact value; creates no new attributes |
| JavaScript | Quotes, backslashes, line separators, `</script>` | No execution; data parses accurately |
| CSS | `;`, `}`, `{`, `url(`, `@import` | No added declarations/rules; computed style in allowlist |
| URL | `javascript:`, `data:`, `//host`, userinfo, unusual port | Scheme/host/port match policy; query components encoded |
| URL + attribute | Valid URL with quotes/ampersands in query | URL points to valid destination and attribute preserves DOM |
| Error path | Malformed or rejected input | No raw input echoed into HTML/JS |
| Hydration | Server output and client render | No context switch or unexpected DOM creation |

### CI Execution Conditions

- Unit tests run on every change to encoders, templates, or URL helpers.
- Integration tests run for relevant routes/components.
- Browser E2E runs at least on the primary supported browser engine.
- Regression fixtures re-run whenever upgrading frameworks, template engines, or sanitizers.
- Fuzz/property-based tests run on a schedule or in a time-appropriate pipeline.
- Report failures by context and sink; never print secrets or personal data into test logs.

## 14. Common Mistakes and Fixes

| Mistake | Why It Is Wrong | How to Fix |
|---|---|---|
| Using one HTML encoder for every context | JS, CSS, and URLs have different grammars | Choose encoding/validation per sink |
| Checking only the output string | Browser parsers can produce a different DOM | Assert DOM and browser behavior |
| Using raw HTML to render text | Input can become markup | Text binding or `textContent` |
| Encoding attribute values while keeping attribute names dynamic | Attackers can choose event handlers | Fixed attribute names, allowlists |
| Calling `JSON.stringify` directly inside an inline script | `</script>` can close the script element in the HTML parser | Separate JSON endpoint or HTML-script-aware serializer |
| Letting users enter raw CSS strings | Can inject declarations, selectors, or URLs | Enum/typed CSS values; reject raw CSS syntax |
| URL-encoding the entire URL | Corrupts URL structure and fails to control scheme | Parse the URL and encode individual components |
| Only attribute-encoding `href` | Dangerous URL schemes remain possible | Validate the URL first, serialize the attribute afterward |
| Using substring matching for host allowlists | Spoofed hosts can contain the trusted hostname | Parse the URL and use exact host/origin allowlists |
| Only unit-testing encoders | Templates/frameworks/browsers can bypass or shift contexts | Unit + integration + browser E2E |
| Testing only with `alert` | Misses DOM mutations, navigation, and data corruption | Markers, DOM assertions, sentinels, and network observation |
| Ignoring server/client hydration | The two render passes may handle data differently | Test both SSR and client rendering |

## 15. Design and Code Review Checklist

- [ ] Every output sink is clearly classified as HTML text, attribute, JavaScript, CSS, or URL.
- [ ] Test fixtures include quotes, delimiters, Unicode, CR/LF, and context-specific strings.
- [ ] HTML text tests verify exact `textContent` and no element creation.
- [ ] Attribute tests use fixed attribute names, quoted values, and verify no new attributes are created.
- [ ] URL-bearing attributes are URL-validated first before being serialized in HTML.
- [ ] JavaScript tests avoid interpolating raw input into inline scripts; check `</script>` and execution sentinels.
- [ ] JSON-in-HTML uses a serializer appropriate for the HTML script context or moves to a JSON endpoint.
- [ ] CSS rejects arbitrary syntax; properties/values/enums are allowlisted and computed styles are verified.
- [ ] URL tests check scheme, host, port, userinfo, protocol-relative URLs, and query/path components.
- [ ] No raw HTML sinks or framework bypass APIs are used without a reviewed sanitizer/policy.
- [ ] Unit, integration, and browser E2E tests cover relevant routes/contexts.
- [ ] SSR, hydration, error paths, and response branches are tested.
- [ ] Fuzz/property-based tests and regression fixtures are maintained.
- [ ] Browser/version and results are recorded; tests never run payloads on production.
- [ ] Test logs contain no secrets or raw sensitive data.

## Conclusion

Output security testing must align closely with the actual context: HTML text, HTML attribute, JavaScript, CSS, and URL each have distinct grammars and sinks. Verify not only the encoded string but also the DOM, attributes, script behavior, computed styles, parsed URLs, and browser navigation. For URLs inside attributes, validate scheme/host first and then serialize the attribute; for JavaScript, avoid inline interpolation; for CSS, accept only typed and allowlisted values. Combine unit, integration, browser E2E, and regression/fuzz tests to catch bugs across templates, frameworks, and browsers.
