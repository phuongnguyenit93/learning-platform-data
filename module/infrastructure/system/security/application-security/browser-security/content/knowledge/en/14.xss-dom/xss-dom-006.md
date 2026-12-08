# Attribute context: defending against XSS when placing data into HTML attributes

Web applications frequently place user data into HTML attributes to display titles, set links, pick images, populate form values, or configure UI components. For example, a document name might sit in a **title** attribute, a URL in **href**, and a profile picture in **src**. If untrusted data is concatenated into HTML improperly, an attacker can break out of the attribute, create new attributes, or trigger a JavaScript execution context.

**Attribute context** is the context where data is placed into the value or name of an HTML element's attribute. Safe handling depends on the attribute type and surrounding syntax. HTML attribute encoding prevents data from breaking the structure of a quoted attribute, but **does not automatically make URLs, CSS, or JavaScript safe**.

This lesson belongs to the **XSS and DOM** chapter within **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY**: analyze security boundaries between the browser, origins, cookies, and web applications; understand Same-Origin Policy, CORS, and isolation mechanisms; and practice defending against XSS, CSRF, and clickjacking with CSP, Trusted Types, security headers, and empirical verification.

## 1. Learning objectives

After this lesson, learners can:

1. Identify data placed inside quoted attributes, unquoted attributes, and attribute names.
2. Explain why HTML attribute encoding differs from URL validation, JavaScript escaping, and CSS handling.
3. Classify HTML attributes by semantics: text, URL, event, CSS, srcdoc, and special attributes.
4. Use safe DOM APIs and avoid concatenating untrusted data into HTML.
5. Control URLs using standard parsers and appropriate scheme/origin allowlists.
6. Use template auto-escaping, CSP, and Trusted Types as supplemental defense layers.
7. Test attribute injection and inspect the DOM after browser parsing.

## 2. Attribute context in the HTML parser

HTML is parsed by the browser according to grammar rules. An element has attribute names, equal signs, and quoted or unquoted attribute values:

```html
<a class="document-link"
   title="Instruction guide"
   href="https://docs.example.com/guide">
  Open guide
</a>
```

In this example, `class`, `title`, and `href` are attribute names; the content after `=` is the attribute value. Both `title` and `href` use double quotes. The text "Open guide" sits in the text context, not the attribute context.

When untrusted data is placed into an attribute value, the browser still parses the string under HTML rules. If characters in the data close the quote, add attributes, or terminate the tag, the DOM structure can change unexpectedly.

### String concatenation flaw example

```js
const title = userInput;
const html = '<input value="' + title + '">';
container.innerHTML = html;
```

If `userInput` is "Document A", the resulting HTML looks right. However, the input:

```text
" autofocus onfocus="alert(1)
```

can close the `value` string, create an `onfocus` attribute, and cause code to execute when the element receives focus. This is **attribute injection leading to XSS** because data controls HTML structure.

Another test payload:

```text
" ><img src=x onerror=alert(1)>
```

In a lab environment, this payload demonstrates how data breaks out of the attribute and creates a new element. Never test payloads on systems you are not authorized to test.

## 3. Quoted attributes vs. unquoted attributes

### Quoted attribute

Attribute values should always be enclosed in quotes:

```html
<input value="Content">
<input value='Content'>
```

When using double quotes, double-quote characters inside the data must be encoded so they cannot terminate the value. An appropriate HTML attribute encoder typically encodes at least:

| Character | HTML entity representation |
| --- | --- |
| & | `&amp;` |
| " | `&quot;` |
| ' | `&#x27;` |
| < | `&lt;` |
| > | `&gt;` |

Encoding both quote types is a safe and consistent choice for quoted attributes. For example, the input `Minh "An" & Lan` can be represented as:

```html
value="Minh &quot;An&quot; &amp; Lan"
```

The browser parses the attribute value back to the original string while keeping the HTML structure intact. Entities are decoded into characters within the **attribute value**; they are not re-parsed as syntactic delimiters of the open attribute.

### Unquoted attribute

HTML also allows unquoted values in some cases:

```html
<input value=hello>
```

However, unquoted attributes have a broader set of delimiter characters: spaces, tabs, newlines, equals signs, quotes, backticks, and several other syntax characters can end or alter the value. This makes manual encoding error-prone.

**Practical rule: always quote attribute values.** Do not build HTML via string concatenation and do not try to build custom encoders for unquoted attributes. When using a template engine, write quoted attribute syntax and enable context-aware auto-escaping.

## 4. What does HTML attribute encoding protect?

HTML attribute encoding protects the **syntactic structure of an attribute value** when data is placed inside a regular quoted attribute. It prevents data containing quotes or angle brackets from breaking out of markup.

```js
const element = document.createElement('input');
element.setAttribute('value', untrustedText);
```

Here there is no HTML string for the parser to re-parse, so `untrustedText` is assigned as the value of the `value` attribute; characters in the string cannot create new HTML attributes. However, this approach is structurally safe only when **the attribute name is fixed and the attribute has appropriate semantics**.

### Encoding does not replace semantic validation

```html
<a href="javascript:alert(1)">Open link</a>
```

Even if a URL is properly HTML-encoded so it cannot break out of quotes, a `javascript:` value can still carry execution semantics when the user activates the link. HTML encoding protects markup delimiters; it does not verify the URL scheme or destination.

Similarly:

- Encoding quotes does not turn `onclick` into a harmless attribute.
- Encoding HTML characters does not validate CSS inside `style`.
- Encoding a URL does not prove the target host is trustworthy.
- Encoding a string does not turn `srcdoc` into plain text.

Classify the **semantics of the attribute** before choosing how to handle the data.

## 5. Classifying attribute contexts by semantics

| Attribute category | Examples | Primary handling |
| --- | --- | --- |
| Text/data values | `title`, `alt`, `value`, `placeholder`, `aria-label`, `data-*` | Use appropriate DOM properties/APIs or HTML attribute encoding inside a quoted attribute. |
| URL | `href`, `src`, `action`, `formaction`, `poster`, `cite`, SVG `href` | Parse and validate the URL, allowlist scheme/origin per feature; then assign via DOM API or encode for the HTML context. |
| Event handler | `onclick`, `onerror`, `onload`, `onfocus` | Do not pass data into them; use `addEventListener()` with fixed handlers. |
| CSS | `style`, CSS custom properties | Do not concatenate untrusted CSS; use CSSOM and validate values per property. |
| Embedded HTML | `srcdoc` | Treat as a separate HTML document; avoid untrusted data or sanitize with a dedicated library and sandbox. |
| Attribute name | Dynamically generated attribute names | Do not derive from untrusted data; use an allowlist of fixed attribute names. |
| Navigation/loading controls | `target`, `download`, `rel`, `sandbox`, `referrerpolicy` | Permit only application-defined values; do not treat HTML encoding as validation. |

## 6. Text attributes: prefer DOM APIs

For attributes used only to display text or simple data, create the element and assign values via APIs:

```js
const input = document.createElement('input');
input.type = 'text';
input.value = userSuppliedName;
input.setAttribute('aria-label', userSuppliedLabel);
container.append(input);
```

Or for displayed text content:

```js
const heading = document.createElement('h2');
heading.textContent = userSuppliedTitle;
container.append(heading);
```

`value`, `setAttribute()` with fixed attribute names, and `textContent` do not require constructing HTML strings. They avoid having data re-parsed as markup.

However, not all attributes are plain text. `href`, `src`, `style`, `srcdoc`, and `onclick` have special semantics. Using `setAttribute()` does not automatically make those values safe.

### `data-*` does not execute on its own, yet can still become a dangerous source

```js
const card = document.createElement('div');
card.dataset.description = untrustedDescription;
```

`data-description` holds custom data; assigning it does not execute HTML by itself. However, if other code later reads the data and feeds it into `innerHTML`, `eval`, URLs, or CSS sinks, XSS risk appears at **the downstream usage point**.

Trace data flows from sources (URL, API, storage, `postMessage`, `data-*`) to sinks. A safe data-holding attribute does not make that data trustworthy for every context.

## 7. URL attributes: validate URLs before assigning

Attributes such as `href`, `src`, `action`, `formaction`, `poster`, and `cite` can instruct the browser to navigate, submit forms, or load resources. For these, **URL semantic validation** is required, not just HTML encoding.

### Unsafe example

```js
link.setAttribute('href', userProvidedUrl);
```

If a user supplies `javascript:...`, the URL still carries a dangerous scheme even though the DOM API assigned the value cleanly.

### Parse with URL and verify scheme/origin

Example where the application only allows HTTPS links to specific documentation hosts:

```js
const allowedHosts = new Set([
  'docs.example.com',
  'support.example.com'
]);

function validateDocumentUrl(rawValue) {
  const url = new URL(rawValue, window.location.origin);

  if (url.protocol !== 'https:') {
    throw new Error('Only HTTPS is accepted');
  }
  if (!allowedHosts.has(url.hostname)) {
    throw new Error('Host not allowed');
  }
  if (url.username || url.password) {
    throw new Error('Userinfo is not accepted in URL');
  }
  return url;
}

const link = document.createElement('a');
link.textContent = 'Open guide';
link.href = validateDocumentUrl(userProvidedUrl).href;
link.rel = 'noopener noreferrer';
container.append(link);
```

`new URL()` normalizes and parses the URL, allowing inspection of protocol, hostname, port, and components. Allowlists must match exactly as required; do not use `includes("example.com")`, `startsWith("https://trusted.example")`, or naive string checks because they can accept spoofed hosts like `docs.example.com.attacker.net`.

### Allowlists must fit each URL type

There is no single scheme list right for every attribute:

- Navigation links might allow only `https:` and relative paths.
- Images might need `https:` or same-origin resources; carefully consider whether to permit `data:`.
- Form `action` should point to endpoints controlled by the application.
- Media `src` may have different requirements than document links.
- Disallow `javascript:` in executable URL attributes.
- `data:` can contain active content depending on media type; do not permit broadly just for embedding convenience.

If a URL is sent to the server or used for redirects, the server must also validate it. Frontend checks are not a trusted security boundary since users can modify JavaScript or send requests directly.

### Easily overlooked URL attributes

| Attribute | Effect | Security note |
| --- | --- | --- |
| `href` | Link navigation | Validate scheme/host; consider `noopener` for new tabs. |
| `src` | Resource loading | Can trigger external requests and leak metadata/referrer. |
| `action` | Form submission target | Allow only intended endpoints; consider CSRF and form data leakage. |
| `formaction` | Overrides form target on submit button | Do not let untrusted data pick the endpoint. |
| `poster` | Loads video poster image | Validate URL and resource loading policy. |
| `srcset` | List of image URLs by resolution | Requires proper parser/logic; do not handle like a single URL. |
| SVG `href`/`xlink:href` | Resource reference or navigation in SVG | Avoid untrusted SVG markup; control URLs and SVG content. |
| `base href` | Changes base URL used to resolve relative URLs | Do not allow user control; consider CSP `base-uri`. |

## 8. Event handler attributes: do not interpolate JavaScript into HTML

Attributes starting with `on` such as `onclick`, `onerror`, `onload`, and `onfocus` are event handler attributes. Their values are processed as JavaScript code under event handler syntax, not as ordinary text strings.

Examples to avoid:

```js
button.setAttribute('onclick', userProvidedCode);
```

Or:

```html
<button onclick="doSomething('USER_INPUT')">Run</button>
```

HTML attribute encoding is not JavaScript string encoding. When parsers are nested (HTML parser then JavaScript parser), an encoder for the HTML layer alone cannot protect the JavaScript layer.

### Use addEventListener

```js
const button = document.createElement('button');
button.textContent = 'View details';
button.addEventListener('click', () => {
  openDetailsForRecord(recordId);
});
container.append(button);
```

The handler is written in application code, while data enters only as validated parameters. Never turn user data into JavaScript code.

### CSP helps eliminate inline handlers

A Content Security Policy with a strict `script-src` typically blocks inline event handlers. For example:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-RANDOM_PER_RESPONSE'; object-src 'none'; base-uri 'none'
```

Do not add `unsafe-inline` merely to keep legacy `onclick` attributes working. Migrate handlers to `addEventListener()` and use nonces/hashes per CSP design. CSP is a supplemental defense layer; it does not replace avoiding creating event handlers from untrusted data.

## 9. CSS attributes and style

`style` contains CSS syntax, not ordinary HTML text:

```html
<div style="color: red; margin: 8px">Info</div>
```

If untrusted data is concatenated into `style`, the data can break CSS syntax or inject unwanted CSS values. HTML attribute encoding does not check CSS validity.

Avoid:

```js
element.setAttribute('style', userProvidedCss);
```

Prefer updating specific CSS properties and validating values against an allowlist:

```js
const allowedColors = new Set(['red', 'green', 'blue', 'black']);

function setLabelColor(element, candidate) {
  if (!allowedColors.has(candidate)) {
    throw new Error('Color not allowed');
  }
  element.style.color = candidate;
}
```

For dimensions, accept only numbers within an allowed range and append an application-controlled unit:

```js
function setCardWidth(element, candidate) {
  const width = Number(candidate);
  if (!Number.isFinite(width) || width < 120 || width > 800) {
    throw new Error('Invalid width');
  }
  element.style.width = width + 'px';
}
```

Exercise special caution with `background`, `backgroundImage`, `listStyleImage`, and properties accepting URLs or CSS functions. If URLs are needed in CSS, validate URLs against the resource policy first; do not allow users to supply arbitrary CSS snippets.

## 10. srcdoc: an attribute holding another HTML document

`iframe.srcdoc` accepts an HTML string to create the document inside the iframe:

```js
frame.srcdoc = userProvidedHtml;
```

This is not an ordinary quoted attribute. The string content is parsed as an **HTML document** inside the iframe's browsing context. Outer HTML attribute encoding does not make the inner content safe.

Prefer not using `srcdoc` with untrusted HTML. If the product must display user-generated content:

- Use a maintained HTML sanitizer library configured for your requirements.
- Allow only a necessary subset of elements and attributes.
- Strip event handlers, scripts, dangerous URL schemes, and unnecessary active elements.
- Apply an `iframe` `sandbox` with minimal permissions; consider an opaque origin by omitting `allow-same-origin`.
- Validate `postMessage` if the frame needs to communicate with the parent page.
- Do not feed sanitized data into another sink without re-evaluating the context.

Illustrative example of static application-controlled content:

```html
<iframe
  sandbox
  title="Content preview"
  srcdoc="<p>Static preview content</p>">
</iframe>
```

Do not concatenate user-submitted HTML directly into `srcdoc`. If rich HTML must be processed, use a configured, tested sanitizer; never write a custom regex filter.

## 11. Attribute names and dynamically generated attributes

Risk does not lie solely in values. If the attribute name is user-controlled, an attacker can select an attribute with execution or resource-loading semantics:

```js
element.setAttribute(userProvidedAttributeName, userProvidedValue);
```

For example, the attribute name could be `onerror`, `onclick`, `src`, `href`, or `style`. Encoding the value does nothing to protect the attribute name.

Use an allowlist of fixed attribute names:

```js
const allowedTextAttributes = new Set([
  'title',
  'aria-label',
  'data-description'
]);

function setSafeTextAttribute(element, name, value) {
  if (!allowedTextAttributes.has(name)) {
    throw new Error('Attribute not allowed');
  }
  element.setAttribute(name, value);
}
```

This allowlist illustrates only text attributes. Do not place `href`, `src`, `style`, event handlers, or `srcdoc` into the same group; they require dedicated controls.

In most UIs, it is far better to choose a fixed component and attribute set in code rather than letting API data define arbitrary HTML structure.

## 12. Template engines and frameworks

Modern template engines typically enable auto-escaping when interpolating data into HTML text or quoted attributes:

```html
<input value="{{ userDisplayName }}">
```

In many engines' syntax, expressions are escaped automatically; however, exact rules depend on the framework, template language, and configuration mode. Verify that:

- Auto-escaping is enabled.
- Values are placed inside quoted attributes.
- Helpers such as `raw`, `safe`, `dangerouslySetInnerHTML`, or escaping overrides are not used for untrusted data.
- Data is not interpolated into event handlers, CSS, dangerous URLs, or attribute names.
- URLs are still validated by scheme/origin after escaping.

React example:

```jsx
function ProfileLink({ displayName, profileUrl }) {
  const url = validateProfileUrl(profileUrl);
  return (
    <a href={url.href} title={displayName}>
      {displayName}
    </a>
  );
}
```

JSX automatically escapes standard text and attribute values per React's mechanism, yet the application must still validate `profileUrl`. Never use `dangerouslySetInnerHTML` for untrusted data.

Server-side template example:

```html
<input type="text" value="{{ escapedDisplayName }}">
```

The name `escapedDisplayName` in the example simply denotes a value auto-escaped by the template engine for the HTML attribute context; do not pre-encode at the business layer and then encode again if the framework already does it. Use the engine's standard syntax and avoid double encoding.

### Encode exactly once, at the right sink

Do not encode data immediately upon receiving it from an API and store the encoded version in the database. The same data may need to be displayed in HTML text, attributes, JSON, or URLs; each context has different rules.

Appropriate workflow:

1. Keep data in its business-validated raw form.
2. Identify the usage site and sink type.
3. Encode/escape for the exact context right before rendering if using an HTML template.
4. For URLs/CSS/event handlers, perform semantic validation or replace with safe APIs.
5. Avoid repeated encoding that breaks display or causes parser layers to interpret data differently.

## 13. Trusted Types and CSP: supplemental defense layers

Trusted Types helps control data entering certain DOM injection sinks such as `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, and similar APIs. When enforcement is enabled, the application must provide an appropriate Trusted Type value instead of arbitrarily passing strings into sinks.

CSP example:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
```

This policy requires Trusted Types on supported sinks and allows only the policy named `app-html`. The policy must be constructed in a controlled manner and should invoke a proven sanitizer. Never create a "trust any string" policy just to silence application errors.

Trusted Types does not automatically validate:

- URLs assigned to `href` or `src`.
- `javascript:` schemes or untrusted hosts.
- CSS values inside `style`.
- Dynamic attribute names.
- Business data or authorization checks.

CSP `script-src` can restrict scripts and inline event handlers; `base-uri` can prevent base URL tampering; `object-src 'none'` reduces legacy plugin surface. These policies help mitigate error impact but do not replace output encoding and semantic validation.

## 14. Process for analyzing an attribute sink

When reviewing code that accepts data and sets it on an attribute, proceed in order:

1. **Locate the data source:** form, query string, fragment, API response, `postMessage`, storage, CMS, or third-party content.
2. **Identify the sink:** template attribute, `setAttribute`, property assignment, `innerHTML`, `srcdoc`, CSSOM, or event handler.
3. **Classify semantics:** text, URL, CSS, JavaScript, HTML document, or attribute name.
4. **Check structure:** is the attribute quoted, is the attribute name fixed, are there nested parsers?
5. **Choose the mitigation:** safe DOM API, auto-escaping, HTML attribute encoding, URL allowlist, CSS value validation, sanitizer, or removing the sink.
6. **Check CSP/Trusted Types:** is this a supplemental layer and is it truly enforced or only report-only?
7. **Test the final DOM:** check Elements/Console/Network and confirm data does not create unintended attributes or nodes.

### Quick decision table

| If data enters... | Recommended action |
| --- | --- |
| `title`, `alt`, `value`, `aria-label` | Assign via property/DOM API or use an auto-escaped quoted attribute. |
| `href`, `src`, `action` | Parse URL, allowlist-validate protocol/host/port, then assign. |
| `onclick`, `onerror`, `onload` | Never assign data; use `addEventListener()` with a fixed handler. |
| `style` | Do not accept arbitrary CSS; update specific properties after validation. |
| `srcdoc` | Treat as an HTML document; avoid or sanitize and sandbox. |
| Attribute name | Never accept from user; pick fixed names via allowlist. |
| `innerHTML` | Avoid; if mandatory, use a proven sanitizer and Trusted Types/CSP. |

## 15. Lab: testing attribute injection in DevTools

Practice on a local lab page controlled by the learner. Use dummy data; never test on someone else's website.

### 15.1. Create an intentionally unsafe example

On the lab page, create containers:

```html
<div id="unsafe-output"></div>
<div id="safe-output"></div>
```

Run in Console:

```js
const input = '" autofocus onfocus="alert(1)';
document.querySelector('#unsafe-output').innerHTML =
  '<input value="' + input + '">';
```

In the Elements tab, expand `#unsafe-output` and inspect the `input` element. The data created a new attribute because the quote closed the `value` attribute. If the input receives focus, the demo handler can execute in the lab environment.

### 15.2. Fix with DOM APIs

```js
const safeInput = document.createElement('input');
safeInput.type = 'text';
safeInput.value = input;
safeInput.setAttribute('aria-label', 'Test value');
document.querySelector('#safe-output').replaceChildren(safeInput);
```

Inspect Elements: the input string is preserved as the `input`'s value; no new `onfocus` appears. `value` may display in properties or attributes depending on how the browser serializes the DOM, but the structure cannot be broken by the data.

### 15.3. Test URL attribute

Try:

```js
const link = document.createElement('a');
link.textContent = 'Test link';
link.href = 'javascript:alert(1)';
document.querySelector('#safe-output').append(link);
```

The DOM API assigned the value, yet the URL still carries the `javascript:` scheme. This demonstrates that `setAttribute` or property assignment does not validate URLs automatically. Replace with a scheme/origin validation function and verify the URL before creating the link.

### 15.4. Test event handler

Try in the lab:

```js
const button = document.createElement('button');
button.setAttribute('onclick', 'alert(1)');
button.textContent = 'Inline handler';
document.querySelector('#safe-output').append(button);
```

Then create another button with `addEventListener()`. Compare the attributes in Elements and behavior under a CSP blocking inline scripts. The goal is to confirm that event handler attributes are a specialized JavaScript context.

### 15.5. Test CSP and Trusted Types

If the lab can configure response headers:

1. Enable a CSP `script-src` without `unsafe-inline`.
2. Observe inline event handlers getting blocked and errors logged in the Console.
3. Enable `require-trusted-types-for 'script'` on a compatible test page.
4. Try passing a raw string directly to `innerHTML`; observe the enforcement error.
5. Create a policy using a vetted sanitizer if the app genuinely requires HTML.

Never ship a "trust any string" policy to production. CSP/Trusted Types must be rolled out alongside functional testing and violation reporting.

### 15.6. Evidence to retain

| Evidence | What to confirm |
| --- | --- |
| DOM before/after injection | Data creates no unexpected attributes or elements in the fixed version. |
| URL property | Scheme/host are validated before assignment. |
| Event listener | Event-handling code lives in fixed JavaScript, not in input strings. |
| Console under CSP | Inline handlers or violating sinks are blocked by policy as expected. |
| Trusted Types | HTML sinks require trusted values and policies do not trust arbitrary strings. |

## 16. Attribute context defense checklist

| Item | Review question | Expected outcome |
| --- | --- | --- |
| Quoting | Are attribute values always quoted? | Use quotes; never build unquoted attributes from data. |
| Attribute name | Is the attribute name fixed? | Never take attribute names from user input; allowlist if configurable. |
| Text attribute | Is data placed into text attributes safely? | Appropriate DOM API or auto-escaping. |
| URL attribute | Is the URL parsed and validated for scheme/origin? | Clear allowlist; do not rely on HTML encoding or naive string checks. |
| Event handler | Is data interpolated into `on*`? | Never use inline handlers; use `addEventListener()`. |
| CSS | Is data concatenated into `style`? | Use CSSOM and validate values per property. |
| `srcdoc` | Is untrusted HTML passed into an iframe? | Avoid; if needed, sanitize and sandbox with minimal privileges. |
| Template | Is auto-escaping enabled and context-matched? | Do not use raw/safe bypasses for untrusted data. |
| DOM sink | Is `innerHTML` or another HTML sink used? | Prefer `textContent`/DOM APIs; sanitizer and Trusted Types if mandatory. |
| CSP | Are inline handlers and script sources controlled? | Policy is enforced without arbitrarily adding `unsafe-inline`. |
| Logging/testing | Are payloads tested and the final DOM inspected? | Evidence in Elements/Console and regression tests. |

## 17. Self-check questions

1. Why are quoted attributes safer than unquoted attributes when handling untrusted data?
2. What does HTML attribute encoding protect against, and what does it not protect against?
3. Why is `href="javascript:..."` still dangerous even when quotes and HTML characters are properly encoded?
4. Why is `setAttribute('onclick', value)` not a safe way to attach an event handler?
5. When is URL validation needed instead of just HTML attribute encoding?
6. Why must `style` and `srcdoc` be treated as distinct contexts?
7. What risk do dynamic attribute names create? Where must an allowlist be applied?
8. Does framework auto-escaping replace validating URL schemes?
9. Which DOM sinks does Trusted Types protect, and which attribute semantic validations does it not replace?
10. How can you prove that input data does not create dangerous event handlers or URLs in the final DOM?

**Completion criteria:** learners can accurately identify attribute contexts, choose mitigations matching each attribute's semantics, avoid interpolating data into event handlers/CSS/HTML documents, validate URLs before assignment, and demonstrate with DevTools that untrusted data does not alter DOM structure or introduce unintended execution paths.
