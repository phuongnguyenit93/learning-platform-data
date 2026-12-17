# Test the browser parser instead of only server unit tests

Output controls are truly effective only when the browser interprets data exactly as the application intended. Server-side unit tests can verify that an encoding function returned an expected string, but they do not prove that the HTML parser, DOM APIs, URL parser, or JavaScript engine will process that string safely in a live page. Browsers can decode entities, normalize URLs, auto-correct malformed HTML, and build a different DOM than the author anticipated.

Therefore, output security testing needs both server-side unit tests and testing in real browsers. Server tests verify validation, canonicalization, sanitization, and serialization. Browser tests verify the final outcome: untrusted content appears in the intended place, creates no unexpected elements or attributes, triggers no script execution, and navigates to no dangerous destination.

## 1. The server returns strings; the browser builds structure and behavior

An HTML response is not displayed verbatim like plain text. The browser performs multiple steps: decoding bytes per charset, parsing HTML syntax, building the DOM tree, resolving URLs in attributes, applying CSS, and potentially executing JavaScript. Client-side APIs such as `innerHTML`, `insertAdjacentHTML`, `document.write`, or URL construction calls pass data into additional parsers.

Consequently, two nearly identical strings can produce different DOMs. Browsers also apply recovery rules for malformed HTML: they may auto-close elements, foster-parent nodes, or interpret content according to the current parsing mode. Checking response strings with regexes or text snapshots cannot replace observing the DOM created by the browser.

Differences that need direct testing include:

- **Entity decoding:** strings like `&lt;` can become `<` characters in DOM text. If that value is later passed to another HTML API, it can be re-parsed as markup.
- **HTML contexts:** content inside text nodes, quoted attributes, `textarea`, `title`, `script`, `style`, SVG, and MathML follows distinct parsing rules. An encoding strategy designed for text nodes is not inherently safe in every context.
- **HTML error recovery:** improperly nested markup or unclosed tags can be repaired by the browser. The resulting DOM can differ from the template or sanitized string.
- **URL attributes:** browsers parse and normalize URLs; whitespace, casing, encoding, and relative URLs can alter the final destination.
- **DOM mutation:** data may initially enter the DOM safely, only for another script to read it back and assign it to `innerHTML` or a sensitive attribute, introducing a vulnerability in a later step.
- **Engine differences:** Chromium, Firefox, and WebKit can differ in certain APIs, timing, integration behavior, or compatibility quirks. Running on a single engine does not represent every supported browser.

## 2. Verifying results in the exact output context

Before writing tests, identify where untrusted data enters and what the browser must observe as the result. Each context needs its own assertions.

| Context | What to verify in the browser | Bugs often missed by string-only checks |
|---|---|---|
| HTML text node | Content renders as text; markup characters create no new nodes. | Entities get decoded and re-parsed via another DOM API. |
| HTML attribute | Value stays within the intended attribute without creating new attributes or breaking out of quotes. | Quotes, whitespace, or markup alter node structure. |
| Sanitized rich HTML | Only tags, attributes, and protocols on the allowlist remain in the DOM. | The browser mutates markup or forms dangerous attributes after parsing. |
| URL in `href`, `src`, `action` | Final URL has an allowed scheme and origin; contains no unexpected credentials. | Relative URLs, uppercase schemes, normalized characters, or base URLs change the target. |
| JavaScript and JSON | Data stays data; it cannot close the script element or become executable code. | A serializer produces valid JSON, yet the string can still close a `script` tag inside HTML. |
| DOM updated after page load | All update paths still use safe APIs and preserve DOM invariants. | Client-side code routes decoded data into a dangerous sink. |

Do not merely assert that the response lacks a specific substring. A string may be validly encoded yet still produce unwanted elements or URLs once parsed by the browser. Inspect text contents, nodes, attributes, resolved URL properties, and observable behavior.

## 3. Using safe DOM APIs and checking invariants

For ordinary text content, prefer text-setting APIs like `textContent` or auto-escaping framework templates. Avoid assigning untrusted data to `innerHTML`, `outerHTML`, `insertAdjacentHTML`, or `document.write`. If the product needs to render rich text, use a sanitizer configured with an allowlist and verify the result in the browser.

Example of a text-rendering function:

```javascript
function showComment(container, untrustedComment) {
  container.textContent = untrustedComment;
}
```

Tests must confirm the data remains a text node:

```javascript
const comment = '<b>hello</b>';
showComment(container, comment);

console.assert(container.textContent === comment);
console.assert(container.querySelector('b') === null);
```

If business requirements permit a limited HTML subset, inspect the DOM after sanitization rather than only comparing output strings. For example, if the allowlist permits `p`, `strong`, and `a`, tests should confirm those nodes still function properly while `script`, event handlers like `onerror`, and disallowed URL schemes are absent. Never assume every sanitizer shares the same defaults or handles every context; configure it for the exact content type and how the browser will parse it.

## 4. Testing with real browsers

DOM-emulation tools are useful for testing small logic units, but they do not replace browser engines when verifying HTML parsing, navigation, events, CSP, or integration behavior. Use automation tools such as Playwright or WebDriver to open the real application page, supply test inputs, and inspect the resulting DOM after processing.

A Playwright test can confirm user content renders as text, creates no images, and triggers no event handlers:

```javascript
import { test, expect } from '@playwright/test';

test('comment is rendered as text, not active markup', async ({ page }) => {
  const input = '<img src="/missing-image" onerror="window.__xssCanary = true">';

  await page.goto('/comments/new');
  await page.getByLabel('Comment').fill(input);
  await page.getByRole('button', { name: 'Preview' }).click();

  const preview = page.getByTestId('comment-preview');
  await expect(preview).toHaveText(input);
  await expect(preview.locator('img')).toHaveCount(0);
  await expect(preview.locator('[onerror]')).toHaveCount(0);

  const canary = await page.evaluate(() => window.__xssCanary ?? false);
  expect(canary).toBe(false);
});
```

The paths, labels, and test IDs in this example are placeholders to be replaced with your actual UI. This test checks both rendered output and DOM structure. The canary is a test indicator inside the page, not a security control; the primary condition remains that the data creates no unexpected nodes or handlers.

For rich text, write tests matching the product's allowlist policy:

```javascript
test('rich text keeps only approved markup', async ({ page }) => {
  await page.goto('/messages/preview-fixture');

  const content = page.getByTestId('rich-text-content');
  await expect(content.locator('script')).toHaveCount(0);
  await expect(content.locator('[onload], [onerror], [onclick]')).toHaveCount(0);

  const links = content.locator('a');
  for (const link of await links.all()) {
    const resolvedHref = await link.evaluate(anchor => anchor.href);
    if (resolvedHref) {
      const parsed = new URL(resolvedHref);
      expect(parsed.protocol).toBe('https:');
      expect(parsed.origin).toBe('https://docs.example.test');
      expect(parsed.username).toBe('');
      expect(parsed.password).toBe('');
    }
  }
});
```

Real tests should cover additional disallowed tags and attributes specific to the allowlist, as well as the product's valid URL schemes. If the sanitizer strips the dangerous node completely, assert the node does not exist; if it keeps the node while stripping dangerous attributes, assert the attribute is gone. Avoid overly loose assertions that stay green if sanitizer configuration is accidentally altered.

## 5. Checking URLs after browser parsing

Checking a URL solely by inspecting a prefix of the raw input string is insufficient. Browsers resolve relative URLs against `document.baseURI`, decode or normalize components, and interpret schemes according to URL parser rules. Policies should define permitted schemes and destinations clearly, then inspect the parsed URL.

In application code, you can use `URL` to parse and compare scheme and origin:

```javascript
function isAllowedLink(rawValue, baseUrl) {
  try {
    const parsed = new URL(rawValue, baseUrl);
    return parsed.protocol === 'https:' &&
      parsed.origin === 'https://docs.example.test' &&
      parsed.username === '' &&
      parsed.password === '';
  } catch {
    return false;
  }
}
```

This is an example of a narrow allowlist for a fixed destination. A product may require a different list of origins or schemes, but it must be explicitly defined. Never automatically allow `javascript:`, `data:`, or arbitrary protocols merely because the URL string parses successfully. When allowing relative internal links, specify a trusted base URL and verify the resulting origin.

Browser tests should read resolved URL properties and exercise cases including:

- HTTPS URLs on an allowed origin and HTTPS URLs on a disallowed origin.
- Relative URLs, protocol-relative URLs, and URLs containing username/password.
- Mixed-case schemes, leading/trailing whitespace, and percent-encoded characters.
- URLs with redirects or navigation targets that shift after applying a base URL.
- Empty values, malformed URLs, and URLs with unexpected fragments or queries.

For links, you can assert `new URL(anchor.href).origin` and `.protocol` instead of checking only the string `href` attribute. For form actions or resource URLs, inspect the corresponding DOM property and observe actual requests in tests when loading the resource is part of the requirement.

## 6. Testing JavaScript and JSON in pages

Do not concatenate untrusted data directly into JavaScript source. A safer approach is passing data through a JSON endpoint or framework data mechanism, then inserting values into the DOM with appropriate APIs. JSON serialization protects JSON syntax, yet if JSON is embedded inside an HTML `script` element, the HTML parser still applies its own rules. For instance, a string containing `</script>` can terminate the script element during HTML parsing, even inside JSON quotes.

Prefer fetching JSON from an endpoint with the appropriate content type and parsing with `response.json()`. If the architecture must embed JSON into HTML, use a serializer built specifically for HTML script contexts, ensure characters capable of opening markup are properly encoded, and test in browsers with payloads containing `</script>`, quotes, backslashes, newlines, and Unicode. Never construct JSON via string concatenation.

Example test for data fetched from a JSON endpoint:

```javascript
test('JSON data remains data when rendered', async ({ page }) => {
  await page.route('**/api/profile', async route => {
    await route.fulfill({
      contentType: 'application/json',
      body: JSON.stringify({ displayName: '</script><b>sample</b>' }),
    });
  });

  await page.goto('/profile');

  const name = page.getByTestId('display-name');
  await expect(name).toHaveText('</script><b>sample</b>');
  await expect(name.locator('b')).toHaveCount(0);
});
```

This test verifies that the final JSON string renders as text. If the application intentionally permits rich text, write a dedicated allowlist test instead of expecting all markup to appear literally.

## 7. Testing DOM flows after page load

Many bugs appear only after hydration, user input, component re-renders, or completion of asynchronous tasks. A page may render safely during SSR while client scripts read values from attributes or APIs and pass them into dangerous sinks.

Verify critical DOM update points:

- Content loaded after initial page open or following API calls.
- Previews, search results, error messages, tooltips, filenames, and rich-text content.
- Component re-renders after user interactions or route transitions.
- Content introduced via clipboard, imports, drag-and-drop, or URL query strings.
- Server error messages and data restored from session state.

In tests, wait for the UI to reach its settled state using explicit conditions before inspecting the DOM. Avoid fixed sleeps, which create flaky tests or miss delayed events. Observe requests, navigations, dialogs, and console errors to catch unexpected behavior, without treating the absence of console errors as sole proof of safety.

## 8. Running across supported browser engines

If the product supports Chromium, Firefox, and WebKit, configure CI to run critical security tests across all three engines. Start with high-risk flows such as rich text, previews, URLs, SSR/hydration content, and components that mutate the DOM. When one engine behaves differently, determine whether it is a standard difference, implementation difference, or application bug; never relax security assertions just to make tests pass.

Do not rely on `jsdom` or simulated DOMs to draw conclusions about parsers, CSP, navigation, or script execution. Simulated environments remain useful for pure logic tests, while real browser engines validate outcomes in the environment where users actually run the application.

## 9. Combining browser tests with server tests

Each test layer answers a different question:

| Test layer | Primary question | Example |
|---|---|---|
| Server unit tests | Do validation, canonicalization, sanitization, and serialization functions obey their contracts? | Disallowed schemes are rejected; invalid fields are not stored. |
| Integration tests | Does data flowing through APIs, templates, and middleware preserve policy? | Responses carry expected content type, charset, and security headers. |
| Browser tests | What DOM, URLs, and behavior does the browser construct from responses and client actions? | Content renders as text; no stray nodes/handlers exist; resolved URLs match allowlist. |
| Cross-browser tests | Is behavior consistent across supported engines? | Identical assertions pass on Chromium, Firefox, and WebKit. |

Keep unit tests because they are fast, isolated, and pinpoint bugs in data-processing layers. Browser tests supply evidence of the final outcome. When a browser test fails, inspect the response, parsed DOM, normalized attributes and properties, and post-hydration DOM mutations to identify which layer failed.

## 10. Checklist for browser output test suites

- [ ] Inventoried every place untrusted data enters HTML, attributes, URLs, JavaScript, JSON, or DOM APIs.
- [ ] Tests verify plain text creates text nodes and no unintended markup.
- [ ] Rich text is verified against tag, attribute, and URL scheme allowlists after browser parsing.
- [ ] URLs are verified by resolved protocol and origin after canonicalization and browser parsing.
- [ ] JSON or JavaScript data cannot terminate script elements or become executable code.
- [ ] Tests cover data added after page load, hydration, API responses, and user input.
- [ ] Assertions inspect the DOM, attributes, properties, and behavior, not merely substring checks on responses.
- [ ] High-risk flows run across the browser engines supported by the product.
- [ ] Server unit tests and integration tests still verify validation, canonicalization, sanitization, and serialization at their respective layers.
- [ ] Failed tests capture enough diagnostic detail to inspect responses, DOM, and requests without logging sensitive data in CI logs.

The browser parser is where output turns into the structure and behavior users interact with. Server testing verifies that data is handled correctly by the application; testing in real browsers verifies that the result stays safe after HTML, URLs, and JavaScript are interpreted. Both layers of evidence belong together in an output security workflow.
