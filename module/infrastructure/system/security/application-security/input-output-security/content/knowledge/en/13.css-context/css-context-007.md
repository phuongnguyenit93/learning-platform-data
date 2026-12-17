# Testing Escaping and Parser Differences Across Browsers

CSS is often viewed as a presentation layer, yet untrusted data entering CSS can still alter declaration structures, selectors, load external resources, or create misleading interfaces. When CSS is embedded in HTML, the application also has multiple parser layers: the HTML parser processes the document or attributes first, and then the CSS parser interprets the CSS content. Escaping properly for one layer is not automatically safe for the other layer.

Browser engines can also differ in feature-support versions, how syntax errors are recovered, CSSOM serialization, and compatibility behaviors. A string tested on one browser may be interpreted differently when run on another engine or version.

**Testing escaping and parser differences across browsers** means verifying that data is parsed correctly according to CSS and HTML contexts, handled consistently across supported browsers, and does not produce out-of-policy declarations, selectors, or resource loads. A durable defense is avoiding CSS string concatenation from arbitrary input, using DOM/CSSOM APIs, allowlisting values per property, and testing on real engines.

## 1. CSS has multiple syntax layers to distinguish

CSS can appear in many places within an application:

| Location | Involved parser/grammar | Risk when concatenating data |
|---|---|---|
| HTML `style` attribute | HTML attribute parser, then CSS declaration parser | Quotes can break the attribute; `;` or `}` can terminate a declaration or extend the CSS |
| `<style>` element content | HTML raw-text parsing, then CSS stylesheet parser | An HTML end tag can close the style element before the CSS parser processes the string; CSS escaping does not replace HTML raw-text protection |
| CSS file or dynamic stylesheet | CSS tokenizer/parser | Data can alter selectors, declarations, at-rules, or URLs |
| Selector built in JavaScript | CSS selector parser | IDs/classes with special characters can break the selector or alter its meaning |
| CSSOM (`element.style`, `setProperty`) | CSS property API and corresponding value parser | API avoids some syntax-concatenation bugs, but values are still parsed and require per-property validation |
| URLs in `url()` or `@import` | CSS URL parsing and URL/resource loading | Can trigger unintended requests or access disallowed resources |

When CSS sits inside HTML, parser order must be considered. For example, `style="..."` is first an HTML attribute; after the HTML parser determines the attribute value, the browser parses that content as a CSS declaration list. For a `<style>` element, the HTML parser in raw-text mode recognizes the closing `</style>` tag before the CSS parser interprets the stylesheet. Therefore, escaping according to CSS syntax does not protect every HTML boundary.

## 2. CSS escaping is not a single operation for all values

CSS has many token types: identifiers, strings, numbers, dimensions, functions, URLs, and delimiters. How to escape depends on where the data is inserted. There is no single "CSS escape" function that makes arbitrary input safe in every selector, property, string, or stylesheet.

### 2.1. Identifier escaping

Identifiers appear in class names, ID selectors, property names, custom property names, and certain other positions. Special characters in an identifier may need escaping so the parser reads the intended name properly.

In JavaScript, `CSS.escape()` is designed to escape a string used as part of an identifier in a CSS selector. For example:

```ts
const rawId = userSuppliedElementId;
const element = document.querySelector(`#${CSS.escape(rawId)}`);
```

`CSS.escape()` is useful when constructing a selector from a non-fixed ID or class name. It does not escape CSS values like `color`, `background-image`, or `url()`, does not encode HTML attributes, does not escape JavaScript strings, and does not sanitize a full stylesheet. Do not use it as a CSS sanitizer.

### 2.2. CSS string escaping and hex escapes

CSS strings have their own escaping rules. Quotes, backslashes, and newlines can affect how strings terminate or continue. A hex escape can consist of up to six hex digits; a trailing whitespace character can be consumed to terminate the escape and is no longer part of the identifier/string content. Therefore, manually appending a whitespace character or generating escapes with regex can produce unintended results.

For example, in CSS, an escape like `\26 ` represents the ampersand character; the space after the hex digits terminates the escape. If the space is omitted or another hex digit follows, the parser may interpret a different code point. This is one reason not to write custom CSS escapers for arbitrary data.

### 2.3. CSS URLs and URL encoding are two different things

A `url(...)` value has its own CSS syntax, while inside it lies a URL with its own parsing rules. `encodeURIComponent()` is not a CSS string escaper, and CSS escaping does not verify a URL's scheme or host.

If the application permits loading images or fonts from a source, parse the URL with a URL parser, validate scheme/host against an allowlist, and control redirects or proxies according to the threat model. If user-chosen URLs are not needed, use registered asset IDs that the server maps to fixed URLs.

## 3. Common points that produce CSS injection

### 3.1. Concatenating strings into `style` attributes

The following code puts input into a CSS declaration list via string concatenation:

```ts
// Unsafe: input can alter declaration boundaries.
element.setAttribute('style', `color: ${userColor}`);
```

Even when the HTML attribute is properly quoted or encoded, CSS delimiters can still cause the parser to interpret additional declarations. HTML attribute encoding only protects HTML syntax; it does not validate values against CSS grammar.

Prefer assigning via CSSOM with values validated per property:

```ts
const allowedColors = new Map<string, string>([
  ['blue', '#2457c5'],
  ['green', '#16794a'],
  ['gray', '#5b6472']
]);

function applyAccentColor(element: HTMLElement, requested: string): void {
  const color = allowedColors.get(requested);
  if (!color) {
    throw new Error('unsupported accent color');
  }
  element.style.setProperty('--accent-color', color);
}
```

Here input only selects a key in the allowlist; the actual CSS value is defined by the application. `setProperty()` avoids manually assembling a declaration list, but it does not automatically make every string safe. If arbitrary input is passed to `setProperty('color', raw)`, the browser still parses that CSS value and the application must still enforce policy.

### 3.2. Concatenating data into `<style>` blocks

Do not interpolate input into the content of a `<style>` element:

```ts
// Unsafe if this markup is parsed as HTML, e.g., via innerHTML.
const markup = `<style>.user-rule { color: ${untrustedValue}; }</style>`;
container.innerHTML = markup;
```

When a markup string is parsed as HTML, the HTML parser detects the closing `</style>` tag in raw-text mode before the CSS parser interprets the stylesheet. Therefore, CSS string escaping does not protect this HTML boundary. If you create a `style` element via DOM APIs and set `textContent`, HTML end-tag parsing does not happen on that string; however, the CSS parser still processes the content and data can still alter declarations if unvalidated. When dynamic styles are needed, use CSSOM, predefined classes, or static stylesheets with custom properties accepting only allowlisted values.

### 3.3. Dynamic selectors

Selectors built from user-supplied IDs, classes, or attribute names can suffer syntax errors or select unintended elements if the token type is not properly escaped. When querying an element by ID, prefer `getElementById()` because no selector needs to be constructed. If a selector must be built, escape the identifier with `CSS.escape()` and do not concatenate input into other parts of the selector.

```ts
const target = document.getElementById(rawId);

// If a selector is genuinely needed:
const selected = document.querySelector(`#${CSS.escape(rawId)}`);
```

Do not use `CSS.escape()` to insert data into selector logic such as `:has(...)`, attribute selectors, or complete pseudo-classes. Keep the selector structure fixed in code and insert the escaped identifier only into the exact position.

### 3.4. URLs, `@import`, and external resources

CSS can reference resources via `url()` or import stylesheets. A successfully parsed CSS value can still load images, fonts, or stylesheets from an unexpected host. This can disclose IP addresses, generate tracking requests, load unwanted content, or access resources disallowed by application policy.

Do not let user input directly determine `background-image`, `list-style-image`, `cursor`, `@import`, `@font-face`, or other properties capable of referencing resources. If avatars or background images are needed, use asset IDs or server-controlled URLs. CSP directives such as `img-src`, `font-src`, and `style-src` help restrict loading sources, but do not replace validation or allowlists.

### 3.5. Custom properties and `var()`

CSS custom properties (`--name`) store CSS tokens and can be used in multiple properties via `var()`. Custom properties should not be treated as harmless string containers. When a value is substituted into a consuming property, it is checked in that property's context and can invalidate declarations or trigger resource-loading capabilities depending on the property.

Keep custom property names fixed in code. Validate values against a specific type before assigning, restrict consuming properties, and do not allow users to supply entire stylesheets or arbitrary property names.

## 4. Parser differences across browsers and error handling

Modern browsers aim to comply with CSS Specifications, yet differences remain due to engines, versions, new features, prefixes, quirks mode, webviews, and syntax error recovery.

### 4.1. Parsers can ignore invalid parts

CSS typically uses error recovery: an invalid declaration or rule can be dropped while the rest of the stylesheet still applies. Therefore, seeing no JavaScript error or exception does not prove CSS was processed as intended.

A value may:

- Be dropped completely in one browser because the syntax is unsupported.
- Be accepted in another browser due to version differences in feature or syntax support.
- Be parsed yet overridden in the cascade by another rule.
- Be serialized by CSSOM into a normalized form differing from the original string.
- Trigger a resource request even if the final visual appearance shows no obvious change.

Testing must observe whether input is rejected, whether CSSOM contains unexpected properties, whether computed styles are accurate, and whether the browser emits requests.

### 4.2. Quirks mode and embedded documents

Missing a doctype can put an HTML document into quirks mode, where certain layout and compatibility rules differ from standards mode. Content rendered inside iframes, webviews, or embedded apps can be affected by document mode, CSP, origin, and different browser engines.

Ensure test pages use a standard doctype and record the document mode. If the product supports iframes or webviews, test in those exact environments; results in a standard browser tab do not cover all embedding contexts.

### 4.3. CSSOM serialization is not the source string

`element.style` and `getComputedStyle()` return representations managed by the browser. Browsers may normalize colors, units, whitespace, or value ordering. One should not compare serialization strings across engines as the sole proof that content is identical.

Check the semantics that must hold: which properties are applied, whether values are within the allowed set, which elements receive the style, and whether unexpected requests occur. When serialization differs yet the computed result is equivalent, tests should reflect the UI contract rather than forcing every browser to return the exact same string.

### 4.4. `CSS.supports()` is not a sanitizer

`CSS.supports(property, value)` or `CSS.supports(conditionText)` indicates whether the current browser supports the queried syntax or feature. It does not prove a value is safe under application policy, does not verify hosts in URLs, and does not guarantee other browsers produce the same result.

`CSS.supports()` can be used for feature detection or compatibility checks after validation. Do not use it as the sole allowlist for user data.

## 5. Strategy for testing escaping and parsers

An effective strategy tests CSS-generating functions, browser parsers, and actual impacts on the DOM and network.

### 5.1. Unit tests for input policies

Test validators/mappers with these input groups:

- Valid values belonging to the allowlist, including uppercase/lowercase variants if specified by policy.
- Single/double quotes, backslashes, semicolons, colons, curly braces, parentheses, and comment delimiters.
- Spaces, tabs, CR, LF, control characters, and unusual Unicode.
- Overly long strings, empty strings, unknown values, and unsupported property names.
- Values shaped like URLs or CSS functions when the property does not permit resources.
- Identifiers containing hyphens, leading digits, Unicode characters, or characters needing CSS escaping.

Verify that out-of-policy input is rejected or mapped to a fixed value per design. Do not check only that the function returns a string that looks escaped.

### 5.2. Browser tests across multiple engines

Run the same test suite on the browser engines supported by the product:

| Engine | Representative browser | Things to note |
|---|---|---|
| Blink | Chromium and Chromium-based browsers | Covers the prevalent engine on desktop/Android; browser version still needs recording |
| Gecko | Firefox | Verifies parser and CSSOM independently from Blink |
| WebKit | Safari and WebKit-based browsers | Use WebKit automation for early checks; for important releases still test real Safari and supported OS versions |

Playwright can run Chromium, Firefox, and WebKit projects to test the same flow across multiple engines. However, WebKit in automation is not a guarantee that every Safari version on real devices behaves identically. Supplement with testing on real browsers/devices per the product's support matrix, especially iOS Safari, Android WebView, or embedded browsers if applicable.

### 5.3. Multi-layer observation in browser tests

For each test case, verify:

1. Input is validated or rejected before generating CSS.
2. No out-of-allowlist selectors or declarations exist.
3. `element.style` contains only properties permitted by the application.
4. `getComputedStyle()` yields expected semantic results.
5. No unexpected DOM mutations or mismatched elements occur.
6. No image, font, stylesheet, or URL requests outside the allowlist are emitted.
7. No critical console errors or parse errors cause the UI to fall back to an unsafe state.
8. Behavior is consistent across engines and versions in the support matrix.

Do not use screenshots or computed styles alone as sufficient proof. A CSS rule can load external resources even when colors or layout do not change; therefore monitor network requests and CSSOM as well.

### 5.4. Example test with Playwright

The following example assumes the test page has a form accepting an accent color, allowing only `blue`, `green`, and `gray`. When an out-of-allowlist value is submitted, the application must reject it and retain the default color.

```ts
import { test, expect } from '@playwright/test';

test('rejects CSS declaration injection and keeps the default style', async ({ page }) => {
  await page.goto('/css-security-fixture');

  await page.getByLabel('Accent color').fill('blue; background-image: url(https://invalid.example/x)');
  await page.getByRole('button', { name: 'Apply' }).click();

  await expect(page.getByRole('alert')).toContainText('unsupported accent color');
  await expect(page.locator('#preview')).toHaveCSS('background-image', 'none');
  await expect(page.locator('#preview')).toHaveCSS('color', 'rgb(36, 87, 197)');
});
```

In the Playwright config, declare Chromium, Firefox, and WebKit projects so the same test runs on each engine. You can add a `page.on('request', ...)` listener to record and fail requests outside the expected resource list. Use test domains without real data and verify no unintended requests occur.

## 6. Essential test case suite

| Group | Input or condition | Expected outcome |
|---|---|---|
| Identifier | IDs with spaces, hyphens, leading digits, or Unicode characters | `getElementById()` or `CSS.escape()` matches the exact element; does not expand selector |
| CSS delimiter | Values with `;`, `}`, `{`, `:`, or comment delimiters | Validator rejects or maps to fixed value; creates no new declarations/rules |
| Quote/backslash | Quotes, backslashes, and hex escapes | Does not break CSS strings or alter tokens unexpectedly |
| Newline/control | CR, LF, tab, NUL, or control characters | Rejected per field policy; creates no new syntax or log/header entries |
| CSS function | `url()`, `var()`, `image-set()`, or non-allowlisted functions | Accepts only required functions per policy; emits no unauthorized resource loads |
| At-rule | Input attempting to create import, font-face, or new rules | Cannot add out-of-policy at-rules or stylesheets |
| HTML/CSS boundary | Values placed in style attributes or style blocks | Does not break HTML attribute/raw-text boundaries; design prefers CSSOM or fixed classes |
| Parser recovery | Unclosed brackets, quotes, or comments | Input is rejected; does not rely on browser syntax error recovery |
| Feature support | New CSS features or vendor prefixes | Explicit fallback; does not alter security policy |
| Resource loading | Out-of-allowlist image/font/stylesheet URLs | No unexpected requests; CSP and allowlists work |
| Browser matrix | Chromium, Firefox, WebKit, and supported real browsers | No differences that expand privileges or create side effects |

## 7. Implementation principles

- Prefer fixed CSS classes and mappings from business choices to classes rather than generating dynamic CSS.
- If choosing a single attribute, use a fixed property and allowlist values for that exact property.
- Use `classList`, `getElementById()`, and CSSOM; avoid concatenating input into selectors or stylesheets.
- Use `CSS.escape()` only for identifiers inside selectors, not for CSS values or HTML contexts.
- Do not interpolate input into `<style>` blocks or `style` attributes. If user-written CSS must be supported, use a dedicated CSS parser/sanitizer with rule, property, function, and URL allowlists; do not use regex.
- Do not let data decide property names, at-rules, `url()`, or stylesheet sources without a clear control model.
- Use CSP `style-src`, `img-src`, `font-src`, and appropriate directives to restrict resource sources; CSP is an additional layer.
- Record browser engine, version, document mode, and test configuration so differences can be reproduced.
- Update browser automation, sanitizers/parsers, and run the regression suite when upgrading versions.

## 8. Testing checklist

- [ ] Identified the exact CSS context: selector, identifier, string, declaration, URL, style attribute, or style block.
- [ ] Not using a single generic escape function for all CSS contexts.
- [ ] Not confusing `CSS.escape()` with a CSS sanitizer or HTML attribute encoding.
- [ ] User data is not concatenated directly into stylesheets, `style` attributes, or `style` blocks.
- [ ] Properties and values are selected from appropriate allowlists; URLs/resources are checked separately.
- [ ] Tested delimiters, quotes, backslashes, comments, whitespace, newlines, Unicode, and malformed CSS.
- [ ] Verified both HTML parser boundaries and CSS parser behavior.
- [ ] Browser tests run on Chromium, Firefox, WebKit, and real browsers/devices within support scope.
- [ ] Tests observe CSSOM, computed styles, DOM mutations, console, and network requests.
- [ ] Not comparing CSSOM serialization as absolute strings if browsers normalize differently.
- [ ] CSP and resource-loading restrictions are verified as defense-in-depth layers.
- [ ] Regression tests are run when updating browser engines, runtimes, or CSS parsers.

Testing escaping in CSS must start by identifying the actual parser and context. CSS identifiers, strings, URLs, declarations, and stylesheets follow different rules; when embedded in HTML, there is also an HTML parser ahead of them. Using classes and CSSOM with allowlisted values substantially reduces the injection surface. Testing across multiple browser engines while observing CSSOM, computed styles, and network requests catches parser discrepancies that can be missed if testing on only one browser or inspecting visuals alone.
