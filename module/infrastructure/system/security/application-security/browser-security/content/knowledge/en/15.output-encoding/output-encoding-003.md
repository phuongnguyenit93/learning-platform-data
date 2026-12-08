# Attribute encoding — encoding data for the HTML attribute context

> **Chapter:** Output encoding  
> **Goal:** Understand why dynamic data in HTML attributes must be encoded for the exact context; distinguish text, URL, boolean, event handler, and style attributes; know how to use template engines or safe DOM APIs combined with validation for values with special semantics, and verify results in the browser.

## 1. What problem does attribute encoding solve?

Web applications frequently place user data or API data into HTML attributes, for example:

- Display names in `title` or `alt`.
- Form values in `value` or `placeholder`.
- Link targets in `href`.
- Image paths in `src`.
- CSS class names in `class`.

If concatenated directly into HTML, data can alter attribute structure or create unintended additional attributes.

Example:

```html
<!-- Unsafe: data is inserted directly into HTML source. -->
<input value="USER_VALUE">
```

Suppose `USER_VALUE` contains a double quote character. The quote can close the `value` attribute prematurely and cause the rest to be parsed as markup or new attributes. This is **attribute injection**; depending on the position and injected attribute, it can lead to DOM XSS or alter UI behavior.

**Attribute encoding** converts characters with syntactic meaning into HTML character references appropriate for the attribute context, so that the data remains interpreted as the attribute's value rather than HTML structure.

Core point: encode at **output**, right where data is placed into an HTML attribute, and use the right encoder for that context type. There is no single universal encoding safe for HTML text, attributes, JavaScript, CSS, and URLs.

## 2. How does the HTML parser interpret attributes?

In HTML:

```html
<input title="Display name">
<input title='Display name'>
```

Attribute values can be wrapped in double quotes or single quotes. HTML syntax also allows unquoted values in some cases, but **the unquoted form should not be used for dynamic data**.

When the parser reads a double-quoted attribute:

1. A double quote terminates the attribute value.
2. `&` begins a character reference.
3. `<` and certain other characters can affect how the parser processes markup.
4. Remaining characters are stored as the attribute value according to HTML rules.

Therefore, for a double-quoted attribute, the encoder must at least handle characters that can break syntax such as `&`, `"`, `<`, and `>`. A complete attribute encoder typically also encodes single quotes so it can be used consistently across supported contexts.

Example value:

```text
O"Reilly & Co. <Support>
```

When rendered inside a double-quoted attribute, it can be represented as:

```html
<input title="O&quot;Reilly &amp; Co. &lt;Support&gt;">
```

The browser decodes character references when building the DOM; the final attribute value remains the original text. Seeing `&quot;` in HTML source is normal, while reading `element.title` yields the actual double quote.

## 3. Crucial rule: always quote attributes

Always wrap attribute values in quotes, even when the current value contains only letters and digits:

```html
<!-- Recommended -->
<input value="customer-123">

<!-- Avoid with dynamic data -->
<input value=customer-123>
```

Unquoted attributes have a narrower set of valid characters and are easily broken by whitespace, quotes, equals signs, or certain syntax characters. An encoder for double-quoted attributes does not automatically protect an unquoted context.

Choose a consistent quote style in templates and let the template engine perform context-appropriate attribute escaping. If you must encode manually, the encoder must match the exact quote type surrounding the value.

## 4. HTML attribute encoding differs from URL encoding

The two mechanisms are often confused:

| Mechanism | Purpose | Example |
| --- | --- | --- |
| **HTML attribute encoding** | Keep data inside an HTML attribute value | `"` becomes `&quot;`, `&` becomes `&amp;` |
| **URL percent-encoding** | Represent bytes/characters inside a URL component | space can become `%20` |

Example:

```html
<a href="https://shop.example/search?q=red%20shoes" title="Search">
  View results
</a>
```

If a URL is inserted into `href` in HTML source, the application needs **two steps with distinct purposes**:

1. Parse and validate the URL against application policy: scheme, host/origin, port, and permitted components.
2. Encode the accepted URL value for the HTML attribute context when rendering as markup.

URL percent-encoding does not replace HTML attribute encoding. Conversely, HTML attribute encoding does not turn a dangerous URL into a safe URL.

For example, a string with a disallowed scheme can still sit completely validly inside HTML quotes. The HTML parser is not responsible for determining whether that link is trustworthy.

## 5. Classify attributes before inserting data

Not all HTML attributes are plain text. Before rendering dynamic data, classify the attribute:

| Group | Examples | Handling |
| --- | --- | --- |
| **Plain text** | `title`, `alt`, `placeholder`, `value`, `aria-label` | Use auto-escaping for the attribute context, or DOM properties/`setAttribute` with a fixed attribute name |
| **URL** | `href`, `src`, `action`, `formaction`, `poster` | Parse URL, allowlist scheme/origin per business rules, then encode/render |
| **Event handler** | `onclick`, `onerror`, `onload` | Do not insert data; register events with `addEventListener` using functions in code |
| **Style/CSS** | `style` | Avoid concatenating arbitrary CSS; use CSSOM properties and value allowlists |
| **HTML document** | `srcdoc` | This is HTML content, not a URL; avoid untrusted data or use proper sanitization/iframe isolation |
| **Boolean** | `disabled`, `checked`, `autofocus`, `multiple` | Control via boolean/property; do not treat the string `"false"` as false |
| **DOM names/identifiers** | `id`, `name` | Use controlled values to avoid name collisions and DOM clobbering |
| **Finite value set** | `target`, `rel`, `type`, `autocomplete` | Select from an enum allowlist matching the functionality |

**HTML attribute encoding only addresses HTML attribute syntax.** It does not validate the semantics of the value, does not strip dangerous schemes, does not make JavaScript in event handlers safe, and does not sanitize CSS.

## 6. Text attributes: the proper use case for attribute encoding

Attributes such as `title`, `alt`, `placeholder`, `aria-label`, or `value` are normally used to carry text. If rendering via an HTML template, use a template engine with auto-escaping for the HTML attribute context.

Illustrative example:

```html
<!-- Template with context-aware auto-escaping -->
<input
  type="text"
  name="displayName"
  value="{{ user.displayName }}"
  aria-label="{{ labels.displayName }}"
>
```

The `{{ ... }}` syntax here is merely illustrative template notation; auto-escaping behavior depends on the engine and configuration mode. You must check the framework documentation and verify the actual HTML output.

If a template engine provides raw output such as `|safe`, `raw`, `unescaped`, or similar APIs, do not use it for uncontrolled data. Raw output bypasses the escaping layer and can reopen injection bugs.

### DOM API example

When updating the DOM client-side, the following APIs set data as attribute values without re-parsing the string as HTML:

```js
const input = document.querySelector("#display-name");
input.value = userProvidedName;
input.setAttribute("aria-label", userProvidedName);
```

Here the attribute name is fixed in code and is a regular text attribute. This is preferable to concatenating HTML strings and assigning to `innerHTML`.

However, values in `data-*` or `aria-*` can still be read back by other JavaScript and passed into a dangerous sink. Safely setting data at one step does not make every subsequent use automatically safe.

## 7. URL-valued attributes: must validate before encoding

Attributes such as `href`, `src`, `action`, `formaction`, and `poster` carry URLs. HTML attribute encoding alone is not enough.

Example:

```js
function setSafeHref(anchor, input) {
  const url = new URL(input, window.location.origin);

  if (url.protocol !== "https:" && url.origin !== window.location.origin) {
    throw new Error("Only HTTPS or internal links are allowed");
  }

  anchor.href = url.href;
  anchor.rel = "noopener noreferrer";
}
```

The condition in this example is an illustrative policy: it allows HTTPS or same-origin URLs. Real applications need to decide whether to permit internal HTTP, specific ports, relative URLs, or partner domains. If only specific websites are permitted, use a specific origin allowlist.

Do not validate URLs by:

```js
// Wrong: the string could appear in userinfo, path, or a spoofed hostname.
if (input.includes("trusted.example")) {
  anchor.href = input;
}
```

Parse with `new URL()`, checking `protocol`, `origin`, and required components. Note:

- `javascript:` and schemes incompatible with business rules must not be accepted merely because the string sits inside an encoded attribute.
- `data:`, `blob:`, and special schemes should be allowed only when specifically required and separately evaluated.
- URLs containing a username/password should not be accepted as ordinary link targets.
- Relative URLs must be resolved against a defined base URL before comparing origins.
- Redirects on the target server can send users to another host; if redirect protection is required, the entire redirect flow must be checked.

### `srcset` is a special case

`srcset` has syntax comprising multiple URLs and descriptors, such as image variants by density or size. Do not process the entire string with a single encoding pass or naive string split. If accepting a list of URLs from users, parse according to the proper syntax, validate each URL individually, and only then construct the `srcset` value.

## 8. Event handler attributes are not text attributes

Attributes starting with `on` such as `onclick`, `onerror`, or `onload` can be interpreted by the browser as JavaScript code. HTML attribute encoding does not turn a JavaScript string into harmless data in this context.

Do not do the following:

```js
// Do not assign untrusted data to an event-handler attribute.
element.setAttribute("onclick", userInput);
```

Register events using functions defined in code:

```js
button.addEventListener("click", () => {
  submitForm();
});
```

If data needs to be passed into a handler, keep it in variables or properly handled text attributes and validate its type/value before use. Do not compile data into code.

## 9. Style attributes and CSS context

The `style` attribute contains CSS, not plain text. HTML attribute encoding only protects the outer HTML syntax layer; it does not control how the CSS parser interprets the value.

Avoid:

```js
// Do not concatenate arbitrary CSS from input.
element.setAttribute("style", userProvidedCss);
```

If you only need to let users pick a color, use an allowlist:

```js
const allowedColors = new Set(["navy", "teal", "maroon"]);

function setThemeColor(element, input) {
  if (!allowedColors.has(input)) {
    throw new Error("Unsupported color");
  }
  element.style.color = input;
}
```

CSSOM properties update a specific CSS property instead of parsing an arbitrary style string. For complex values such as URLs, dimensions, or expressions, grammar and business validation are still required.

## 10. Boolean attributes and attributes with finite value sets

Boolean attributes are determined primarily by the **presence** of the attribute, not the text string inside:

```html
<input disabled="false">
```

In HTML, the input above is still disabled because the `disabled` attribute is present. If the data is false, omit the attribute or update the property:

```js
input.disabled = Boolean(isDisabled);
```

For attributes with a finite set of values, use an allowlist:

```js
const allowedTargets = new Set(["_self", "_blank"]);

function setTarget(anchor, target) {
  if (!allowedTargets.has(target)) {
    throw new Error("Invalid target");
  }
  anchor.target = target;
  if (target === "_blank") {
    anchor.rel = "noopener noreferrer";
  }
}
```

Do not use encoding to replace enum validation. The string `"administrator"` can be completely validly encoded and still not be a value the application wants to accept.

## 11. Attribute names must be fixed

Encoding the attribute value does not protect you when the **attribute name** is controlled by the user. Example:

```js
// Dangerous: data controls both attribute name and value.
element.setAttribute(userSuppliedName, userSuppliedValue);
```

If the name becomes an event handler or an attribute with special semantics, encoding the value will not prevent that behavior.

You should:

- Hardcode attribute names in source code.
- Use an allowlist if the application genuinely needs to pick an attribute from data.
- Never allow data to control event handler names or attribute names capable of loading/executing resources.
- Avoid putting arbitrary `id` and `name` values into the global DOM; these names can cause DOM clobbering or collisions with other code.

## 12. Attribute encoding in server-side templates

In server-side rendering, the safe approach is to use a template engine with context-aware auto-escaping. Conceptual example:

```html
<a
  title="{{ product.name }}"
  href="{{ validatedProductUrl }}"
>
  {{ product.name }}
</a>
```

Here:

- `product.name` is encoded for HTML text or attribute context depending on position.
- `validatedProductUrl` must be parsed and checked for scheme/origin before rendering.
- The engine must escape both the attribute value and the text node for their respective contexts.
- Do not use raw/unescaped output for untrusted data.

Some template engines only auto-escape HTML text or have auto-escape modes depending on the file/template. Confirm that the engine supports context-aware escaping for attributes, rather than assuming all template syntaxes behave identically.

If building an encoder within a system, prefer vetted libraries/frameworks. The example function below only illustrates the replacement order for a simple double-quoted attribute value:

```js
function escapeDoubleQuotedAttribute(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll('"', "&quot;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll("'", "&#x27;");
}
```

`&` must be encoded first so newly generated ampersands are not re-encoded. However, this illustrative function **is not an HTML sanitizer, URL validator, or encoder for every context**; do not substitute it for vetted output encoding libraries in production.

## 13. Avoid double encoding and encoding at the wrong time

Output encoding should be performed **once at the final sink**:

1. Store data in its original form validated against business rules.
2. When rendering into an HTML attribute, use the appropriate attribute encoder or auto-escaping.
3. Do not decode entities after encoding to "restore" a value before passing it to the browser.
4. If data moves to another context, apply handling appropriate to the new context.

Double encoding can cause users to see strings like `&amp;quot;` instead of the intended quote. More dangerously, if a layer decodes data after encoding, syntactic characters can reappear before reaching the sink.

Do not store HTML-encoded data as if it were clean data. A value encoded for an HTML attribute may be inappropriate when output to JSON, email, CSV, or URLs.

## 14. Attribute encoding in frameworks and DOM APIs

Frameworks typically have default escaping mechanisms, but you must know the boundaries:

| Platform/usage | Behavior to verify |
| --- | --- |
| Standard JSX/React attributes | Values are typically escaped at render; `dangerouslySetInnerHTML` bypasses this |
| Vue interpolation and binding | Standard text/attribute bindings are handled; `v-html` inserts raw HTML into the DOM |
| Angular template binding | Has context-aware sanitization; security-trust bypass APIs must be audited |
| Server-side template engines | Check the auto-escape mode and raw output helpers of the specific engine |
| Vanilla DOM | `setAttribute` with a fixed name and text attribute typically does not parse strings as HTML; URL/style/event still require separate policy |

Do not rely on a framework's name to conclude an application is safe. Audit:

- Raw HTML escape hatches.
- URL, style, or resource URL bindings.
- Dynamically generated attribute names.
- Directives/plugins calling `innerHTML` directly.
- Components receiving HTML/URLs from a CMS or API.
- Data in `data-*` read back and passed into another sink.

## 15. Testing attribute encoding in the browser

Practice on a lab application you control. Use benign test data to observe the parser; there is no need for payloads that execute JavaScript.

### Step 1 — Create an attribute display field

Create an input with a dynamic value from a query or test data:

```html
<input id="preview" title="Display name">
```

Test data containing:

```text
O"Reilly & Co. <Support>
```

Observe the HTML response in Network/View Source and the DOM in Elements. The attribute value must remain a single attribute; quotes in the data must not create additional attributes.

### Step 2 — Inspect DOM values

In the Console:

```js
const input = document.querySelector("#preview");
console.log(input.getAttribute("title"));
console.log(input.title);
```

Both values may show text decoded by the parser from character references. Verify that they match the original data without creating new nodes/attributes.

### Step 3 — Test URL attributes separately

Test an allowed HTTPS URL and a URL with a scheme rejected by policy. Verify that server/client checks the URL before assigning `href`; HTML escaping must not be treated as proof of a valid URL.

### Step 4 — Test boolean and event handler attributes

Test a false value for `disabled` via the property and verify the control is actually enabled. Search code for `on*` assignments or dynamic attribute names; switch to `addEventListener` with a fixed handler.

### Step 5 — Check framework raw output

Search for `dangerouslySetInnerHTML`, `v-html`, raw template helpers, or similar APIs. For each case, identify the data source, context, and sanitizer/Trusted Types policy if present.

## 16. Common error diagnostics

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Quotes cut off the rest of the attribute | Missing attribute encoding or unquoted value | Use context-aware auto-escaping and always quote |
| Browser creates unexpected extra attributes | Attribute injection | Encode value, fix attribute name, avoid raw HTML |
| `javascript:` string still appears in `href` after encoding | HTML encoding does not check URL schemes | Parse URL and allowlist scheme/origin |
| `onclick` still exhibits behavior even though value is escaped | Event handler is a JavaScript context | Do not assign data to event attributes; use `addEventListener` |
| Style behaves unexpectedly | CSS context treated like a text attribute | Use CSSOM and value allowlists |
| `&amp;quot;` displayed in the UI | Double encoding or encoding at the wrong layer | Identify the output sink and encode only once |
| Framework auto-escapes but bug still appears | Raw HTML binding, URL binding, or another sink exists | Trace source-to-sink and escape hatches |
| `disabled="false"` still locks input | Boolean attribute relies on presence | Use boolean property or add/remove attribute |

## 17. Attribute encoding implementation checklist

- Always quote HTML attribute values.
- Use auto-escaping or the right encoder for the HTML attribute context.
- Encode syntactic characters such as ampersands, quotes, and angle brackets per the chosen encoder.
- Keep attribute names fixed; do not let data control names or event handlers.
- Classify URLs, styles, events, booleans, and `srcdoc`; do not treat all as text attributes.
- Validate URL scheme/origin before rendering into `href`, `src`, `action`, or `formaction`.
- Use allowlists for attributes with finite value sets.
- Use DOM properties or `setAttribute` with fixed names for text attributes; avoid HTML concatenation and `innerHTML` assignment.
- Use CSSOM and controlled CSS values instead of arbitrary style strings.
- Audit raw output helpers, framework escape hatches, and data reused in other sinks.
- Encode exactly once at the output sink; do not store HTML-encoded data as original data.
- Test HTML source and parsed DOM in the browser, including values with quotes, ampersands, and Unicode.

## 18. Self-check questions

1. Why must data in HTML attributes be contextually encoded?
2. Why should attributes always be quoted, even when values are purely alphanumeric?
3. How does HTML attribute encoding differ from URL percent-encoding?
4. Why can a properly HTML-encoded URL still use an unsafe scheme?
5. Why can `onclick` not be handled like `title`?
6. Why does `style` require control according to the CSS context?
7. Why can `disabled="false"` still leave an input disabled?
8. Why must attribute names be fixed or drawn from an allowlist?
9. How do trusted template auto-escaping and raw HTML helpers differ?
10. Why should HTML-encoded data not be stored and reused in JSON or URLs?

**Takeaway:** Attribute encoding keeps data inside the HTML attribute value instead of breaking markup structure. Always quote attributes, use context-aware auto-escaping or encoders, fix attribute names, and classify values before rendering. URLs require separate validation; event handlers, styles, and `srcdoc` require dedicated policies; boolean attributes require boolean properties. Encode once at the output sink while using safe DOM APIs and verifying both HTML source and actual DOM in the browser.
