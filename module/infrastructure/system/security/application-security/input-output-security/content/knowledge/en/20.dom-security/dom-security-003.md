# Safer textContent, setAttribute, and createElement

DOM APIs enable applications to create and update interfaces without concatenating HTML strings and forcing the browser to re-parse them. When used properly, `textContent`, `setAttribute`, and `createElement` maintain the boundary between data and syntax, reducing the risk of DOM-based XSS. However, these APIs do not automatically make every value safe: a URL attribute can still point to a dangerous scheme, an event-handler attribute can still contain JavaScript, and a dynamically created element can still load resources or trigger unintended behavior.

In application security, you must select APIs based on the data type and the semantics of the DOM position. Use `textContent` to display text, `createElement` with application-controlled element names to build structure, and `setAttribute` with fixed attribute names alongside validated values. For URLs, CSS, or rich HTML, additional context-specific controls are required.

## 1. Why structured DOM APIs are safer than HTML concatenation

When an application interpolates input into a string and assigns it to `innerHTML`, the browser must parse that string as HTML. Characters in the input can alter tag boundaries, attributes, or create new elements. This is a form of DOM injection that can lead to XSS.

```ts
// Unsafe: the browser parses input as part of the HTML.
container.innerHTML = `<p>${untrustedName}</p>`;
```

If `untrustedName` contains markup or event handlers, the content can be interpreted as active DOM elements. Use structured DOM APIs to create elements and assign data as text:

```ts
const paragraph = document.createElement('p');
paragraph.textContent = untrustedName;
container.append(paragraph);
```

In the second example, `createElement('p')` creates an element with a fixed tag name, while `textContent` populates text content. HTML-like strings are displayed as text rather than parsed into tags. There is no need to manually HTML-entity-encode before assigning `textContent`; doing so may cause users to see literal `&lt;` instead of the intended `<` character.

## 2. `textContent`: inserting data into the DOM as text

`textContent` reads or replaces the text content of a node and its descendants. When assigned a string, the browser creates text content instead of parsing the string as HTML markup. This is the appropriate choice for names, headings, plain comments, notices, labels, and API data meant for display.

### 2.1. Example: rendering a comment

```ts
function renderComment(rawComment: string, target: HTMLElement): void {
  const paragraph = document.createElement('p');
  paragraph.className = 'comment';
  paragraph.textContent = rawComment;
  target.append(paragraph);
}
```

If `rawComment` contains `<img src=x onerror=...>`, the browser displays that string as plain text content. No image element or event handler is created from the string.

### 2.2. Comparing `textContent`, `innerText`, and `innerHTML`

| API | Behavior | When to use |
|---|---|---|
| `textContent` | Gets/sets node text content; does not parse strings as HTML | Displaying or replacing plain text |
| `innerText` | Reflects rendered text considering layout/style; reading may trigger layout calculation | When text content as visually perceived by the user is needed |
| `innerHTML` | Gets/sets markup; when assigning a string, browser parses HTML | Only use with HTML processed according to an appropriate policy |
| `insertAdjacentHTML` | Parses and inserts an HTML fragment | Avoid with untrusted strings; only use sanitized fragments |

For displaying plain text, prefer `textContent`. `innerText` is not a sanitizer and should not be treated as a general-purpose defense. `innerHTML` and `insertAdjacentHTML` are HTML parser sinks and are unsuitable for raw input.

### 2.3. Notes on special elements

`textContent` is a safe sink for ordinary text content, but it should not be used to inject untrusted data into elements whose content is interpreted as code or styles, such as `script` and `style`. Content inside these elements has distinct semantics and can be processed by the browser as JavaScript or CSS when the document is active.

Do not create `<script>` or `<style>` elements to hold user data and assign `textContent`. For data supplied to the application, use JSON endpoints and JSON parsing APIs. For dynamic styling, use fixed classes or CSSOM with allowlisted properties and values.

## 3. `createElement`: building DOM structure with fixed element names

`document.createElement()` creates an HTML element by tag name. The application can set classes, attributes, and content using separate APIs, then append the element to the DOM. This avoids concatenating data into markup strings.

```ts
function renderUser(user: { name: string; email: string }, list: HTMLElement): void {
  const item = document.createElement('li');
  const name = document.createElement('strong');
  const email = document.createElement('span');

  name.textContent = user.name;
  email.textContent = user.email;

  item.append(name, document.createTextNode(' '), email);
  list.append(item);
}
```

The element names `li`, `strong`, and `span` are constants defined by the application. Values from `user` are placed strictly into text nodes.

### 3.1. Do not let input choose the tag name

Do not pass a user-supplied tag name directly into `createElement()`:

```ts
// Unsafe by design: input determines the type of element created.
const element = document.createElement(userSuppliedTagName);
```

Dynamic tag names can create elements with special behavior such as `script`, `iframe`, `style`, `object`, or `form`. Even if the browser does not execute certain elements under every creation path, letting input choose the DOM structure expands the attack surface and introduces hard-to-control attributes and semantics.

If the UI requires multiple element types, use an allowlist mapping:

```ts
const allowedTags = {
  paragraph: 'p',
  emphasis: 'em',
  strong: 'strong',
  listItem: 'li'
} as const;

type ContentKind = keyof typeof allowedTags;

function createTextElement(kind: ContentKind, value: string): HTMLElement {
  const element = document.createElement(allowedTags[kind]);
  element.textContent = value;
  return element;
}
```

The client cannot inject an arbitrary tag name into the DOM; it can only select one type from an application-defined set. If data must represent arbitrary rich HTML, use an HTML-parser-based sanitizer with an allowlist rather than turning a JSON schema into permission to create arbitrary node types.

### 3.2. Do not confuse `createElement` with a sanitizer

`createElement('a')` creates an anchor; it does not validate the URL assigned to `href`. `createElement('img')` creates an image; it does not validate the loading source. `createElement('form')` creates a form; its `action`, `method`, and controls still require policy enforcement.

Node creation APIs only handle structural creation. Every attribute and behavior of the node still requires separate validation. Only use elements needed by the UI, keep tag names fixed, and populate data via appropriate APIs.

## 4. `setAttribute`: fixed attribute names, context-aware values

`setAttribute(name, value)` assigns a value to an element's attribute. This API prevents the application from manually concatenating quotes, spaces, or `>` into HTML markup. However, the browser still interprets the value according to that attribute's semantics.

For example, `aria-label`, `title`, and `data-*` typically carry text data; `href` and `src` carry URLs; `style` carries CSS; `onclick` carries event handler code. Therefore, HTML syntactic safety does not equal behavioral safety.

### 4.1. Use application-controlled attribute names

```ts
const badge = document.createElement('span');
badge.setAttribute('aria-label', untrustedLabel);
badge.setAttribute('data-record-id', validatedRecordId);
badge.textContent = untrustedLabel;
```

Attribute names are literals in code. The `untrustedLabel` value is stored as an attribute value and text; the browser does not parse it into a new HTML element. `validatedRecordId` must be checked against the ID format specified by the application.

Do not use input-supplied attribute names:

```ts
// Unsafe: the sender decides the attribute type and its semantics.
element.setAttribute(userSuppliedAttributeName, userSuppliedValue);
```

If an attribute must be selected from data, use an allowlist per component type and define how values are validated for each attribute. Never allow names starting with `on` or attributes capable of creating executable content.

### 4.2. Event handler attributes are not the place for callbacks

Do not assign JavaScript to attributes like `onclick`, `onerror`, or `onload`:

```ts
// Unsafe: the value is interpreted as event-handler code.
button.setAttribute('onclick', untrustedCode);
```

Register callbacks using `addEventListener()`:

```ts
button.addEventListener('click', () => {
  submitRecord(validatedRecordId);
});
```

`addEventListener()` accepts a function object and does not parse a string into code. The callback should invoke an application-defined function using validated data; never construct code via `eval`, `Function`, or string concatenation.

### 4.3. URL attributes require separate validation

`setAttribute('href', rawUrl)` does not guarantee the URL is safe. A syntactically valid URL can still use an executable scheme or an unexpected host. Parse the URL, restrict scheme and host, and only then assign it:

```ts
function setAllowedHref(anchor: HTMLAnchorElement, rawUrl: string): void {
  const url = new URL(rawUrl, window.location.origin);
  const allowedOrigins = new Set([
    window.location.origin,
    'https://docs.example.test'
  ]);

  if (url.protocol !== 'https:' && url.protocol !== 'http:') {
    throw new Error('unsupported URL scheme');
  }
  if (url.username !== '' || url.password !== '') {
    throw new Error('URL credentials are not allowed');
  }
  if (!allowedOrigins.has(url.origin)) {
    throw new Error('URL origin is not allowed');
  }

  anchor.href = url.href;
}
```

The origin allowlist checks scheme, hostname, and port together. Replace `example.test` with the actual approved origin. If only same-origin URLs are allowed, retain only `window.location.origin`. If `mailto:` or other schemes are needed, handle them separately per contract instead of adding them generically to the HTTP allowlist. For URLs used in `img.src`, `iframe.src`, `form.action`, or other resources, separately define allowed schemes/hosts and resource-loading impact.

### 4.4. `style`, `srcdoc`, and special attributes

Do not pass raw CSS into `style`:

```ts
// Unsafe: value can alter CSS declarations.
element.setAttribute('style', untrustedCss);
```

For dynamic styles, use application-controlled classes or `style.setProperty()` with fixed property names and allowlisted values. Do not pass raw HTML into `srcdoc`; it creates a nested HTML document inside an iframe and requires its own isolation/sanitization model if genuinely supported. Exercise caution with `formaction`, `src`, `srcset`, `xlink:href`, and attributes capable of navigating or loading resources.

## 5. Combining the three APIs to build UI safely

The following example builds a list of document links. Tag names and attribute names are controlled by the application; titles are rendered via `textContent`; URLs are parsed and restricted before assignment; click behavior is registered via a function.

```ts
type DocumentItem = {
  id: string;
  title: string;
  href: string;
};

function buildDocumentList(
  documents: DocumentItem[],
  target: HTMLElement
): void {
  const list = document.createElement('ul');

  for (const documentItem of documents) {
    const item = document.createElement('li');
    const link = document.createElement('a');

    link.textContent = documentItem.title;
    setAllowedHref(link, documentItem.href);
    link.setAttribute('data-document-id', documentItem.id);
    link.addEventListener('click', () => {
      recordDocumentOpen(documentItem.id);
    });

    item.append(link);
    list.append(item);
  }

  target.replaceChildren(list);
}
```

In this example, `documentItem.id` must still be validated against a schema, and access rights must be checked on the server when opening the document. `data-document-id` is solely UI metadata, not authorization evidence. Creating a link in the DOM does not replace permission checks on the target endpoint.

If data can change between render time and click time, the backend must verify the principal and permissions at the moment the action is executed. Never rely on a link merely appearing in the UI to protect resources.

## 6. Cases where DOM APIs can still introduce risk

Structured DOM APIs reduce the risk of breaking HTML syntax, but certain cases still require controls:

| Case | Risk | Control |
|---|---|---|
| `setAttribute('onclick', value)` | Value becomes event-handler code | Use `addEventListener()` with a fixed function |
| `setAttribute('href', value)` | Disallowed scheme or host | URL parser and allowlist |
| `setAttribute('src', value)` | Unintended resource or content loading | Source allowlist and appropriate CSP |
| `setAttribute('style', value)` | CSS injection or loading URLs via CSS | Fixed classes/CSSOM and property/value allowlist |
| `setAttribute('srcdoc', value)` | Nested HTML document may contain active content | Do not use with raw input; design dedicated sandbox and sanitizer if needed |
| `createElement(tagFromUser)` | Creates elements with unwanted behavior | Element name mapping via allowlist |
| `createElement('script')` then setting `src`/text | Loads or executes dynamic code | Never let user data determine scripts; use fixed bundles and CSP |
| Arbitrary `id`/`name` assignment | Can cause DOM clobbering or reference confusion | Use stable internal IDs, validate, and access via explicit references |
| `innerHTML` after creating nodes | Falls back to an HTML parser sink | Continue using structured DOM APIs or a sanitizer for rich HTML |

### 6.1. DOM clobbering and identifiers

Elements with `id` or `name` can affect certain ways of accessing DOM objects by name. If the application uses global named properties or assumes a global variable always points to a specific object, user-generated content can cause name collisions or make code reference the wrong element.

Prefer keeping direct references from `createElement`, `getElementById()`, or querying within a scoped container. Do not use `window.someName` or `document.someName` as a mechanism to retrieve critical data. User-supplied IDs must be restricted and must never serve as a source of authentication or authorization.

### 6.2. HTML namespaces and SVG

`document.createElement()` creates HTML elements. SVG and MathML have distinct namespaces, attributes, and semantics; if the application needs to create them, it must use the appropriate namespace APIs and a strict allowlist. Do not accept arbitrary tag names, namespace URIs, or attribute names from users to construct SVG/MathML trees. If the product needs rich SVG, use a namespace-aware sanitizer and test in real browsers.

## 7. Comparing DOM APIs with frameworks and sanitizers

| Need | Preferred approach | Why |
|---|---|---|
| Displaying text | `textContent` or framework text binding | Browser does not parse data into HTML |
| Building UI structure | `createElement` with tag allowlist and `append` | Structure is built from explicitly typed nodes |
| Setting metadata/labels | `setAttribute` with fixed names and validated values | Avoids manual HTML attribute concatenation |
| Registering behavior | `addEventListener` with functions | Does not interpret strings as JavaScript |
| Assigning URLs | URL parser, allowlist, then property assignment | Enforces scheme/host and navigation semantics |
| Rendering rich HTML | Parser- and allowlist-based HTML sanitizer | Preserves an intentional subset of markup |
| Rendering framework components | Use default text binding/autoescaping | Framework manages node creation and context-aware escaping |

A sanitizer is only needed when the product must preserve HTML supplied by untrusted sources. For plain content, `textContent` is simpler. If a framework manages the DOM, avoid arbitrarily mutating the DOM outside the framework, as this can create inconsistent state or bypass the framework's lifecycle and security mechanisms.

## 8. Testing safe sinks

Tests should verify which nodes and attributes the browser actually creates, rather than merely scanning for suspicious strings in HTML serialization.

### 8.1. Testing `textContent`

Provide a string containing `<`, `>`, `&`, quotes, Unicode, and tag-like sequences. Verify:

- The node's `textContent` equals the exact input value.
- No unexpected child elements are created from the string.
- No event handlers or resource requests are triggered.
- Characters are displayed as text without double-encoding.

### 8.2. Testing `setAttribute`

Verify:

- Attribute names are constants/allowlisted, never taken directly from input.
- URL values are rejected if scheme/host are not permitted.
- Event handlers, `srcdoc`, raw CSS, and navigation attributes cannot be arbitrarily assigned.
- Metadata values such as `aria-label` and `data-*` do not alter DOM structure.
- `id`/`name` values do not cause collisions or affect object lookup behavior.

### 8.3. Testing `createElement` and event listeners

Verify:

- Only allowlisted tag names are created.
- Text content is assigned via `textContent` or text nodes.
- No unintended `script`, `iframe`, `object`, or `embed` elements exist.
- Event listeners are defined functions; no string handlers or `eval` are used.
- Backend actions still independently enforce authentication and authorization.

### 8.4. Browser integration testing

Run tests across the browser engines and versions supported by the product. Observe the DOM tree, attributes, computed behavior, console output, and network requests. Use browser automation to verify both valid cases and rejected inputs. If the application runs in a WebView or iframe, test within that exact embedding context.

Example with Playwright:

```ts
import { test, expect } from '@playwright/test';

test('renders untrusted text without creating markup', async ({ page }) => {
  await page.goto('/dom-security-fixture');
  const payload = '<img src="/unexpected" onerror="alert(1)">';

  await page.getByLabel('Comment').fill(payload);
  await page.getByRole('button', { name: 'Add comment' }).click();

  const comment = page.locator('[data-testid="comment"]').last();
  await expect(comment).toHaveText(payload);
  await expect(comment.locator('img')).toHaveCount(0);
});
```

This test assumes the fixture uses `textContent` to render comments. A request listener can be added to confirm no request is made to `/unexpected`, and the test can be run across Chromium, Firefox, and WebKit projects.

## 9. Additional defense-in-depth layers

- **Framework escaping:** keep default autoescaping or text binding enabled for dynamic data.
- **HTML sanitizer:** use only when preserving rich HTML is required; use a parser and allowlist, not regex tag filtering.
- **Content Security Policy (CSP):** restrict script, style, image, frame, and other resource sources. CSP reduces defect impact but does not make unsafe DOM sinks safe.
- **Trusted Types:** on supported browsers, require trusted types at sinks like `innerHTML`; policies creating trusted values must rely on a reliable sanitizer.
- **Input validation:** check type, format, length, scheme, and value range before use. Validation does not replace output encoding.
- **Server-side authorization:** verify principal and resource permissions when executing actions; never trust IDs or metadata in the DOM.

Do not rely on CSP or framework autoescaping to skip validating URLs, attributes, or access rights. Each layer addresses a different aspect of the risk.

## 10. Implementation checklist

- [ ] Use `textContent` or text bindings for data meant to display as plain text.
- [ ] Do not concatenate input into `innerHTML`, `outerHTML`, `insertAdjacentHTML`, or `document.write`.
- [ ] Use `createElement` with fixed element names or an allowlist mapping.
- [ ] Do not let input decide tag names, namespaces, or arbitrary DOM structure.
- [ ] Use `setAttribute` with fixed attribute names and validate values per attribute semantics.
- [ ] Do not assign event handlers via attributes; use `addEventListener` with functions.
- [ ] Parse and allowlist URL schemes/origins before assigning `href`, `src`, or `action`.
- [ ] Do not assign raw CSS to `style`; use classes or CSSOM with an allowlist.
- [ ] Do not pass input into `script`, `style`, `srcdoc`, SVG, or MathML without a dedicated control model.
- [ ] Do not use DOM `id`/`name` as authentication or authorization sources; prevent DOM clobbering.
- [ ] Keep autoescaping enabled; use an HTML sanitizer only when rich HTML is genuinely required.
- [ ] Test DOM trees, attributes, network requests, and supported browser engines.
- [ ] Backend still verifies principal and authorization for every resource operation.

`textContent`, `setAttribute`, and `createElement` are safer when used according to their intended semantics: text is placed as text, structure is built using application-controlled element names, and attributes are fixed with validated values. These APIs reduce the need to parse HTML strings, but they do not replace validation for URLs/CSS, sanitizers when rich HTML is needed, or server-side authorization. Inspecting nodes, attributes, and resource-loading behavior confirms that untrusted data does not turn into unintended syntax or actions.
