# Safe DOM API

**Safe DOM API** is the practice of building and updating user interfaces using DOM APIs that treat untrusted data as data rather than markup or executable code. When you only need to display text, use **textContent**, **createTextNode**, **createElement**, **append**, and **replaceChildren** instead of feeding strings into the HTML parser via **innerHTML** or similar sinks.

No DOM API automatically makes all data safe in every context. For example, assigning a string to **textContent** is suitable for displaying text, whereas assigning untrusted strings to **href**, **src**, **style**, **srcdoc**, or event attributes can still create dangerous behavior. Choose APIs according to intent, validate URLs and attribute values against policy, and use an HTML sanitizer only when the product genuinely needs to display user-supplied HTML.

This lesson belongs to the **DOM security** chapter in the **Browser Security** module (SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY). It analyzes boundaries between the browser, origin, cookies, and web applications, focusing on safe DOM manipulation to prevent XSS, combined with CSP, Trusted Types, and real-world behavior verification.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish text-display DOM APIs from APIs that parse strings into HTML.
2. Use **textContent**, **createTextNode**, **createElement**, **append**, and **replaceChildren** to build DOM safely.
3. Identify dangerous HTML/DOM sinks such as **innerHTML**, **outerHTML**, **insertAdjacentHTML**, **document.write**, **srcdoc**, and event-handler attributes.
4. Understand why **setAttribute** and DOM properties are not inherently safe for every attribute.
5. Validate URLs before assigning to **href**, **src**, **formAction**, or calling **window.open**.
6. Use event listeners instead of inline event handlers and avoid DOM clobbering.
7. Use HTML sanitizers and Trusted Types when displaying rich text is required.
8. Combine Safe DOM APIs with CSP, address XSS, and test in browser DevTools.

## 2. DOM APIs and the Boundary Between Data and Code

The DOM (Document Object Model) represents an HTML document as a tree of nodes that JavaScript can read and modify. When receiving a string from a query string, API, form, or user, an application has two very different choices:

- **Treat the string as data:** create a text node or assign to a text-only property.
- **Interpret the string as markup:** pass the string through the HTML parser so the browser creates elements, attributes, and potentially triggers behavior.

For example, suppose a user enters:

~~~text
Hello <img src=x onerror=alert(1)>
~~~

If the application assigns this string to **textContent**, the browser displays the exact literal characters. If the application assigns it to **innerHTML**, the browser parses the string into an img element and an onerror attribute; when matching conditions occur, the handler can execute.

### Data Flow and DOM Sinks

~~~mermaid
flowchart TD
    A["Untrusted data<br/>URL, API, form, storage, postMessage"] --> B{"Display purpose"}
    B -->|Plain text| C["textContent / createTextNode"]
    C --> D["DOM renders literal text"]
    B -->|Structured UI| E["createElement + append"]
    E --> F["Assign text to text nodes<br/>validate URLs/attributes separately"]
    F --> G["DOM is built under control"]
    B -->|Rich HTML genuinely needed| H["Allowlist-based HTML sanitizer"]
    H --> I["Trusted Types when supported<br/>+ CSP enforcement"]
    I --> J["Sanitized HTML is inserted"]
~~~

**Safe DOM APIs do not mean “XSS is impossible.”** Safety depends on data sources, the API called, attribute types, URL schemes, how sanitizers are configured, and subsequent code processing.

## 3. APIs to Prefer When You Only Need to Display Data

### 3.1. textContent

`textContent` reads or replaces a node's text content. When assigned a string, the browser creates/sets a text node and does not interpret the string as HTML:

~~~js
const message = new URLSearchParams(location.search).get('message') ?? '';
const output = document.querySelector('#message');

output.textContent = message;
~~~

If `message` is `<img src=x onerror=alert(1)>`, the user sees that exact string; the browser does not create an img element and does not execute the handler.

Advantages:

- Appropriate when displaying plain text.
- Does not invoke the HTML parser on the input string.
- Eliminates manually escaping quotes, angle brackets, or HTML characters.
- Replaces a node's child content with a single text node.

Note: assigning `textContent` on a parent node replaces all existing child nodes. To preserve UI structure, assign only to a dedicated text element or use `append` to add nodes.

The safety scope here applies to **ordinary text-displaying nodes**. Never use `textContent` or `createTextNode` to insert untrusted data into the body of `script` or `style` elements: the contents of those elements are interpreted by the browser as JavaScript or CSS respectively when active.

### 3.2. createTextNode

When you want to create a standalone text node:

~~~js
const label = document.createTextNode(userSuppliedLabel);
document.querySelector('#labels').append(label);
~~~

`createTextNode` does not parse strings as markup. It is useful when constructing DOM incrementally or keeping text-holding nodes clearly separated from element nodes.

### 3.3. createElement and append

Create elements using fixed tag names decided by the application, then assign data into text nodes:

~~~js
function renderComment(comment, list) {
  const item = document.createElement('li');
  item.className = 'comment';

  const author = document.createElement('strong');
  author.textContent = String(comment.author ?? 'Anonymous');

  const body = document.createElement('p');
  body.textContent = String(comment.body ?? '');

  item.append(author, body);
  list.append(item);
}
~~~

In this example:

- Tag names `li`, `strong`, and `p` are constants controlled by trusted code.
- `author` and `body` data are placed into text nodes.
- No HTML is built via string concatenation.

Never take an arbitrary tag name from a user and call `document.createElement(userTag)`. Elements like `script`, `iframe`, `object`, or `style` carry distinct semantics and loading/execution capabilities. If you need to support a set of element types, use an explicit allowlist and handle each attribute type individually.

### 3.4. replaceChildren

To replace all contents of a container with constructed nodes:

~~~js
function renderMessages(container, messages) {
  const fragment = document.createDocumentFragment();

  for (const message of messages) {
    const item = document.createElement('li');
    item.textContent = String(message);
    fragment.append(item);
  }

  container.replaceChildren(fragment);
}
~~~

`DocumentFragment` helps batch nodes before attaching them to the DOM. `replaceChildren` accepts nodes or strings; when passed strings, they are converted into text nodes rather than parsed as HTML. Even so, using explicit nodes makes code easier to review and extend.

### 3.5. insertAdjacentText

If you need to insert text at a specific position:

~~~js
const log = document.querySelector('#log');
log.insertAdjacentText('beforeend', userMessage);
~~~

Use **insertAdjacentText**, not **insertAdjacentHTML**, with untrusted data. These two APIs have similar names yet completely different semantics: one inserts a text node, while the other parses HTML.

## 4. API Selection Table by Purpose

| Purpose | Preferred API | APIs to Avoid with Untrusted Data |
| --- | --- | --- |
| Display plain text | `textContent`, `createTextNode`, `insertAdjacentText` | `innerHTML`, `outerHTML` |
| Build UI structure | `createElement`, `append`, `prepend`, `replaceChildren` | Concatenating HTML strings and inserting |
| Replace container content | Build nodes then `replaceChildren` | `container.innerHTML = input` |
| Handle click/submit | `addEventListener` with trusted callback | `onclick` attribute receiving a string |
| Set link URL | Parse/validate with `URL`, then set `anchor.href` | Assigning arbitrary URLs or only HTML-escaping |
| Set image source | Allowlist URL/resource origin then set `img.src` | Allowing arbitrary data as image URLs |
| Display rich HTML | Maintained sanitizer, clear policy, Trusted Types if supported | Direct `innerHTML` with raw HTML |
| Apply CSS | Set specific CSS properties with validated values | Concatenating arbitrary data into `style.cssText` or stylesheets |

## 5. DOM Sinks That Can Parse or Execute Data

A **sink** is a point where data enters an API or property capable of producing behavior in the browser. When reviewing for XSS, trace source → transform → sink.

### 5.1. HTML Parsing Sinks

The following APIs can pass strings through the HTML parser:

| Sink | Risk |
| --- | --- |
| `element.innerHTML` | Parses string into child HTML |
| `element.outerHTML` | Replaces element with parsed HTML |
| `element.insertAdjacentHTML()` | Inserts HTML at a specified position |
| `document.write()` / `document.writeln()` | Writes strings into the document parser |
| `Range.createContextualFragment()` | Parses string into a DocumentFragment |
| `iframe.srcdoc` | Loads inline HTML content into an iframe |
| `DOMParser.parseFromString(..., 'text/html')` | Parses HTML into a document; an inert document should not be treated as sanitized |

Dangerous example:

~~~js
const comment = new URLSearchParams(location.search).get('comment') ?? '';
document.querySelector('#comments').innerHTML = comment;
~~~

Replace with:

~~~js
const comment = new URLSearchParams(location.search).get('comment') ?? '';
const paragraph = document.createElement('p');
paragraph.textContent = comment;
document.querySelector('#comments').append(paragraph);
~~~

### 5.2. Why Is DOMParser Not a Sanitizer?

Some people assume they can parse HTML inside a temporary document and extract nodes because scripts do not execute immediately inside the parsed document. This is a dangerous assumption:

- A temporary document does not mean event handlers, dangerous URLs, or unwanted nodes have been stripped.
- Once nodes are moved into an active document, certain behaviors can become active.
- Content can still contain iframes, resource-loading URLs, event attributes, or structures causing DOM clobbering.

If you need to display user-supplied HTML, use a dedicated HTML sanitizer with a tag/attribute/protocol allowlist; never write custom regex filters or rely on DOMParser alone.

### 5.3. JavaScript Execution Sinks

Avoid turning untrusted data into code:

~~~js
// Unsafe:
eval(userInput);
new Function(userInput)();
setTimeout(userInput, 1000);
setInterval(userInput, 1000);
~~~

`setTimeout` and `setInterval` should receive trusted callback functions:

~~~js
setTimeout(() => {
  refreshStatus();
}, 1000);
~~~

Do not pass user-controlled strings into `eval`, `Function`, or similar string-executing APIs. If you need expression evaluation, design a restricted parser/grammar or use structured data rather than executing arbitrary JavaScript.

## 6. setAttribute and DOM Properties Are Not Safe by Default

A common misconception is that all DOM APIs are safe because they do not concatenate HTML. In reality, the assigned attribute itself can introduce special semantics.

### 6.1. Text Attributes Are Usually Fine

Attributes such as `title`, `aria-label`, or `data-*` are generally suitable for holding text:

~~~js
button.setAttribute('aria-label', userLabel);
element.dataset.description = userDescription;
~~~

Yet data stored here must still be handled properly when read back. If subsequent code reads `dataset.description` and passes it into `innerHTML`, XSS risk emerges at that downstream sink.

### 6.2. Dangerous Attributes Requiring Dedicated Policies

Never assign untrusted strings to the following attribute groups without validation:

| Group | Examples | Reason |
| --- | --- | --- |
| Event handlers | `onclick`, `onerror`, `onload` | Can be compiled/executed as code by the browser |
| URLs | `href`, `src`, `action`, `formaction`, `xlink:href` | Can navigate, load resources, or trigger dangerous schemes |
| Inline HTML | `srcdoc` | Content is parsed as an HTML document |
| CSS | `style`, `style.cssText` | Values are interpreted as CSS syntax, which can contain URLs or alter the UI |
| Script | `script.text`, `script.src` | Can create or load executable code |
| DOM Names/IDs | `id`, `name` | Can cause DOM clobbering or shadow named properties |

Example:

~~~js
// Unsafe: browser treats the value as an event handler.
button.setAttribute('onclick', userSuppliedCode);

// Unsafe if the URL has not been validated.
link.setAttribute('href', userSuppliedUrl);

// Unsafe: content is parsed as a document inside the iframe.
frame.srcdoc = userSuppliedHtml;
~~~

For events, register a trusted callback:

~~~js
button.addEventListener('click', () => {
  submitForm();
});
~~~

For URLs, parse and allowlist per purpose before assigning. For rich HTML, sanitize before inserting.

### 6.3. Do Not Let Users Decide Attribute Names

Never derive attribute names directly from user data:

~~~js
// Unsafe by design:
element.setAttribute(userProvidedAttributeName, userProvidedValue);
~~~

Even if the value is escaped, the attribute name could be `onclick`, `srcdoc`, or `style`. If flexible configuration must be supported, define an allowlist map of attribute names and validate values per type.

## 7. Safely Handling URLs Before Assigning DOM Properties

Properties such as `anchor.href`, `image.src`, and `form.action` remain URL sinks. Assigning via property APIs avoids HTML string parsing, yet **does not automatically block javascript:, data:, or untrusted hosts**.

### 7.1. Allowing Only Same-Origin URLs

~~~js
function parseInternalUrl(input) {
  try {
    const target = new URL(input, window.location.origin);
    if (target.origin !== window.location.origin) return null;
    if (target.protocol !== window.location.protocol) return null;
    if (target.username || target.password) return null;
    return target;
  } catch {
    return null;
  }
}

function setInternalLink(anchor, input, label) {
  const target = parseInternalUrl(input);
  if (!target) {
    anchor.removeAttribute('href');
    anchor.textContent = label;
    return;
  }
  anchor.href = target.href;
  anchor.textContent = label;
}
~~~

The base URL comes from `window.location.origin`, not from user data. Comparing `origin` covers scheme, host, and port; relative URLs are resolved before checking.

### 7.2. Allowlisting Image Sources

If images may come from specific CDNs:

~~~js
const imageHosts = new Set([
  'images.example.com',
  'cdn.example.net',
]);

function parseImageUrl(input) {
  try {
    const url = new URL(input, window.location.origin);
    if (url.protocol !== 'https:') return null;
    if (!imageHosts.has(url.hostname)) return null;
    if (url.username || url.password) return null;
    if (url.port && url.port !== '443') return null;
    return url;
  } catch {
    return null;
  }
}
~~~

Then assign:

~~~js
const imageUrl = parseImageUrl(apiImageUrl);
if (imageUrl) {
  image.src = imageUrl.href;
  image.alt = 'Product image';
} else {
  image.removeAttribute('src');
  image.alt = 'No valid image';
}
~~~

Host allowlists are only appropriate when the host list is controlled and every path on those hosts suits the purpose. For user-uploaded images, prefer serving from a separate origin dedicated to untrusted content or through a file-inspection pipeline.

### 7.3. URLs Involve More Than Scheme and Host

Depending on purpose, you may need to check:

- Scheme: HTTPS only, or are mailto/tel allowed?
- Host/origin: internal domain only, or a partner allowlist?
- Port: default port only, or a specific service port?
- Userinfo: reject username/password to avoid confusion?
- Redirects: can the initial destination redirect to a host outside the allowlist?
- URL path: is access to the specific route or file permitted?

If the server fetches a client-supplied URL, you must also defend against SSRF, DNS rebinding, redirect abuse, and internal IP access. Browser validation does not replace backend URL checks.

## 8. CSS and Styles Also Need Appropriate APIs

Do not concatenate arbitrary data into CSS strings:

~~~js
// Unsafe by design:
element.style.cssText = userStyle;
~~~

If you need to change a CSS property, assign the specific property and validate the value:

~~~js
const allowedColors = new Set(['red', 'blue', 'green', 'gray']);
const color = allowedColors.has(userColor) ? userColor : 'gray';
element.style.color = color;
~~~

For dimensions, metrics, and positions, parse as numbers and apply min/max bounds rather than passing arbitrary strings into CSS. Do not let users directly control `backgroundImage` or CSS `url(...)` without a URL policy.

CSS injection does not always execute JavaScript in modern browsers, yet it can still spoof interfaces, obscure content, load external resources, or create leakage channels depending on context. Never treat styles as harmless data regions.

## 9. DOM Clobbering and Property Names

**DOM clobbering** occurs when elements with `id` or `name` are inserted into the document and alter how named properties are accessed on `window`, `document`, or forms. Application code relying on global names can accidentally reference an attacker-controlled element.

Vulnerable code example:

~~~js
// Avoid relying on named globals created by id/name.
if (window.redirectUrl) {
  location.href = window.redirectUrl;
}
~~~

If the document contains an element with a matching name, the named property can collide with the variable expected by the application.

Countermeasures:

- Use `const`/`let` and query the DOM explicitly via `querySelector` or `getElementById`.
- Do not let untrusted data decide `id` or `name` of sensitive elements.
- Use stable property names managed by the application.
- If permitting rich HTML, configure the sanitizer to handle/rename dangerous identifier attributes; DOMPurify provides the `SANITIZE_NAMED_PROPS` option.
- Never rely on `window.someName` or `document.someName` as an application variable.

DOM clobbering can combine with XSS or URL logic flaws, so inspect both user-supplied HTML and code consuming named properties.

## 10. When Rich HTML Is Genuinely Required: Sanitize Before Inserting

Some products need to display rich-text content such as formatted comments, articles, or product descriptions. In such cases, `textContent` does not meet requirements because it renders markup as plain text. Use a **maintained HTML sanitizer**, configure an explicit allowlist, and test against target browsers.

### 10.1. Example with DOMPurify

~~~js
const dirtyHtml = apiResponse.richText;
const cleanHtml = DOMPurify.sanitize(dirtyHtml, {
  USE_PROFILES: { html: true },
  FORBID_TAGS: ['style', 'iframe', 'object', 'embed'],
  FORBID_ATTR: ['style'],
});

document.querySelector('#article').innerHTML = cleanHtml;
~~~

This is an illustrative configuration; real policies must define tags, attributes, URL protocols, and product needs. If the application does not need links, images, or certain tags, remove them. Never manually re-add event handlers or dangerous attributes after sanitizing.

### 10.2. Do Not Modify Strings After Sanitization in Ways That Break Protection

An anti-pattern:

1. Sanitize HTML.
2. Concatenate untrusted strings onto the result.
3. Assign the whole string to `innerHTML`.

Modifying content after sanitization can make the output unsafe again. If extra information is needed, build DOM nodes using Safe DOM APIs and append them to the sanitized structure.

### 10.3. Sanitizers Do Not Replace Business Validation

A sanitizer decides which markup/attributes are retained. It does not verify that:

- A URL belongs to a partner website the business wants to permit.
- The user is authorized to view the linked resource.
- Content contains no sensitive information.
- Uploaded images or files are valid file types.

URL policies, authorization, and business content checks are still required.

## 11. Trusted Types: Tightening Dangerous DOM Sinks

**Trusted Types** is a browser mechanism helping applications restrict passing arbitrary strings into certain DOM XSS sinks. When enforcement is enabled, sinks requiring Trusted Types reject ordinary strings and accept only values created via a registered policy.

Example CSP:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html dompurify
~~~

The `require-trusted-types-for 'script'` directive requires supported sinks to receive trusted types. `trusted-types` restricts allowed policy names. If using a DOMPurify version with an internal policy named `dompurify`, the CSP configuration must permit that policy; check the documentation for your exact library version.

### 11.1. Creating a Policy Backed by a Sanitizer

~~~js
const htmlPolicy = trustedTypes.createPolicy('app-html', {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      USE_PROFILES: { html: true },
      RETURN_TRUSTED_TYPE: false,
    });
  },
});

const trustedHtml = htmlPolicy.createHTML(untrustedRichText);
document.querySelector('#article').innerHTML = trustedHtml;
~~~

In the `createHTML` callback, DOMPurify returns a sanitized string for the Trusted Types policy to wrap into TrustedHTML. Never create a policy like:

~~~js
// Unsafe: policy trusts every string.
trustedTypes.createPolicy('app-html', {
  createHTML: input => input,
});
~~~

A policy is a trust boundary in application code. If the policy merely returns the input, enforcement becomes meaningless.

### 11.2. Trusted Types Does Not Replace Safe DOM APIs

Trusted Types:

- Has browser-dependent support; check compatibility.
- Only protects sinks implemented within the Trusted Types mechanism.
- Does not automatically validate URLs for all properties like anchor href or all navigations.
- Does not replace authorization, CSRF, CSP, or proper data handling.
- Does not make a weak policy safe.

Prefer Safe DOM APIs for plain text and normal structure; use a sanitizer + Trusted Types when HTML is required.

## 12. How Does CSP Support DOM Protection?

CSP is a response header instructing the browser to enforce resource policies and certain document behaviors. Example:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-YWJjMTIz'; object-src 'none'; base-uri 'self'; form-action 'self'; frame-ancestors 'none'; require-trusted-types-for 'script'; trusted-types app-html dompurify
~~~

The nonce in the example only illustrates syntax; production must generate a fresh random nonce per response and attach it properly to legitimate scripts. Directives serve distinct roles:

| Directive | Effect |
| --- | --- |
| `script-src` | Restricts script sources, inline scripts, and certain forms of execution |
| `object-src 'none'` | Blocks legacy object/plugin content |
| `base-uri 'self'` | Restricts the document's base URL |
| `form-action 'self'` | Restricts form submission targets |
| `frame-ancestors 'none'` | Prevents other websites from framing the page, helping defend against clickjacking |
| `require-trusted-types-for 'script'` | Enables Trusted Types enforcement for supported sinks |
| `trusted-types ...` | Allowlists Trusted Types policy names |

CSP does not replace fixing dangerous sinks. If an application has XSS, CSP can reduce certain exploitation avenues, yet it must be strictly configured, tested, and monitored for violations. Start with `Content-Security-Policy-Report-Only` when assessing impact before blocking.

## 13. Practice: Building Safe DOM in the Browser

This lab uses a modern browser with no external libraries required. The goal is to compare rendering untrusted data with text nodes against HTML parsing, while validating URLs and event handlers via DOM APIs.

### 13.1. Create the Test Page

Create `safe-dom-demo.html` in a dedicated practice directory:

~~~html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Safe DOM API lab</title>
</head>
<body>
  <h1>Safe DOM API</h1>
  <label>
    Test content
    <textarea id="input" rows="4"><img src=x onerror=alert(1)> Hello</textarea>
  </label>
  <button id="render">Render safely</button>
  <section>
    <h2>Output</h2>
    <ul id="output"></ul>
  </section>
  <label>
    Test URL
    <input id="url" value="/account">
  </label>
  <button id="check-url">Check URL</button>
  <p id="url-result"></p>
  <script>
    const input = document.querySelector('#input');
    const output = document.querySelector('#output');
    const urlInput = document.querySelector('#url');
    const urlResult = document.querySelector('#url-result');

    document.querySelector('#render').addEventListener('click', () => {
      const item = document.createElement('li');
      const text = document.createElement('span');
      text.textContent = input.value;
      item.append(text);
      output.append(item);
    });

    function parseInternalUrl(value) {
      try {
        const target = new URL(value, location.origin);
        if (target.origin !== location.origin) return null;
        if (target.protocol !== location.protocol) return null;
        if (target.username || target.password) return null;
        return target;
      } catch {
        return null;
      }
    }

    document.querySelector('#check-url').addEventListener('click', () => {
      const target = parseInternalUrl(urlInput.value);
      urlResult.textContent = target
        ? 'Allowed: ' + target.pathname + target.search
        : 'URL rejected';
    });
  </script>
</body>
</html>
~~~

Serve the file via a local development server and open the server's HTTP URL. The textarea contents are purely a test string; never pass them to `innerHTML`.

### 13.2. Testing textContent

1. Keep the default content containing `<img ... onerror=...>`.
2. Click **Render safely**.
3. Observe that the browser displays the literal string in the list.
4. Open DevTools → Elements; the child node is text, with no img element created from the input.
5. The Console shows no alerts or executed event handlers.

### 13.3. Testing the URL Policy

Try each in turn:

| Input | Expected Result |
| --- | --- |
| `/account` | Allowed |
| `/orders?id=42` | Allowed |
| `https://app.example.com/settings` (if actual origin is app.example.com) | Allowed |
| `//attacker.example/path` | Rejected due to different origin |
| `javascript:alert(1)` | Rejected due to different protocol |
| `https://app.example.com.attacker.net/` | Rejected due to different origin |
| `https://user@app.example.com/` | Rejected due to userinfo |

On a local page opened via `file://`, the origin may be `null` and rules differ from an HTTPS website. Serve the page via a local HTTP server to test origin behavior clearly; use HTTPS in production.

### 13.4. Inspecting Event Listeners

Open Console and check:

~~~js
document.querySelector('#render').onclick
~~~

Because the handler is registered via `addEventListener`, the `onclick` property is not a code string taken from user input. Do not use `setAttribute('onclick', ...)` or interpolate data into inline event handlers.

## 14. Extended Practice: Rich HTML with a Sanitizer

If the product must display rich text, install DOMPurify from a managed dependency source and pin its version. Never load a sanitizer from a user-controlled URL. Example:

~~~js
const dirty = '<p>Hello <strong>world</strong></p><img src=x onerror=alert(1)>';
const clean = DOMPurify.sanitize(dirty, {
  USE_PROFILES: { html: true },
  FORBID_TAGS: ['style', 'iframe', 'object', 'embed'],
  FORBID_ATTR: ['style'],
});
document.querySelector('#rich-preview').innerHTML = clean;
~~~

Expected behavior retains allowed formatting markup and removes dangerous event handlers. Inspect the sanitized HTML in DevTools and test URL protocols, SVG, MathML, custom elements, and special attributes according to your actual configuration.

If the browser supports Trusted Types, enable enforcement in a test environment and integrate a policy returning only sanitized HTML. If unsupported, the sanitizer still adds value, though CSP and additional compatibility tests are needed.

## 15. Safe DOM API Review Checklist

When reviewing code that modifies the DOM:

1. **Identify sources:** URL, API, form, local storage, postMessage, server data, or user content?
2. **Identify sinks:** text node, HTML parser, URL property, event handler, CSS, script, or iframe?
3. **Plain text:** use textContent/createTextNode/insertAdjacentText.
4. **DOM structure:** use createElement with fixed tags, append/prepend/replaceChildren.
5. **Events:** use addEventListener with trusted callbacks; never build inline handlers from strings.
6. **URLs:** parse with URL API, validate scheme/host/origin/port/userinfo per purpose before assigning.
7. **Attributes:** never accept arbitrary attribute names; distinguish text, URL, event, style, srcdoc, and script.
8. **HTML:** avoid innerHTML/outerHTML/insertAdjacentHTML/document.write; if rich HTML is required, sanitize with a maintained library.
9. **CSS:** assign specific properties with validated values; do not interpolate arbitrary style strings.
10. **DOM clobbering:** do not use named globals; control id/name in untrusted content.
11. **Defense-in-depth:** CSP, Trusted Types, HttpOnly cookies, and server-side access control.
12. **Testing:** test text payloads, URL schemes, event attributes, iframe/srcdoc, and multi-step data-transformation flows.

## 16. Common Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| “Every DOM API is safer than innerHTML.” | DOM properties like href, src, style, and srcdoc can still be dangerous sinks. |
| “setAttribute is always safe.” | Depends on attribute name; onclick, srcdoc, href, style, and script-related attributes need dedicated policies. |
| “textContent can display rich HTML.” | textContent renders markup as plain text; rich HTML requires a sanitizer. |
| “DOMParser strips XSS automatically.” | Parsing in a temporary document is not sanitization; nodes can be dangerous when moved into the active DOM. |
| “addEventListener and onclick are the same.” | addEventListener accepts a callback; assigning a string to an event-handler attribute can create executable code. |
| “URL properties automatically block javascript:.” | You must parse and allowlist scheme/host before assigning. |
| “After sanitizing, arbitrary HTML can be concatenated.” | Editing output after sanitization can break protection; build separate nodes with Safe DOM APIs. |
| “Trusted Types replaces sanitizers.” | Trusted Types enforces value types entering sinks; policies must still produce safe values. |
| “HttpOnly stops all XSS impact.” | HttpOnly prevents direct cookie reading, yet XSS can still act within the session. |
| “DOM clobbering is just a naming bug.” | id/name can affect named properties and application logic flows. |

## 17. Self-Assessment Questions

**Question 1.** Why is textContent safer than innerHTML when displaying comments?

**Suggested answer:** textContent creates a text node and does not parse the string as markup; innerHTML passes the string through the HTML parser, which can create elements and event handlers.

**Question 2.** Is assigning userSuppliedUrl to anchor.href safe enough on its own?

**Suggested answer:** No. You must parse the URL and validate scheme, origin/host, port, and userinfo against policy before assigning.

**Question 3.** Why is setAttribute('onclick', userInput) dangerous?

**Suggested answer:** onclick is an event-handler attribute; the browser can interpret its value as JavaScript code.

**Question 4.** When should an HTML sanitizer be used?

**Suggested answer:** When the product genuinely needs to display rich HTML supplied by an untrusted source. Configure tag/attribute/protocol allowlists, use a maintained library, and do not alter output in ways that break protection.

**Question 5.** Does Trusted Types prevent open redirects?

**Suggested answer:** No. Open redirect prevention requires URL parsing and destination allowlisting; Trusted Types only protects selected DOM sinks.

**Question 6.** DOMParser.parseFromString creates a temporary document. Why can't its contents be considered safe?

**Suggested answer:** The parser does not strip all event handlers, URLs, or dangerous nodes. Once nodes are moved into an active document, behavior can trigger.

**Question 7.** Which attributes can cause DOM clobbering?

**Suggested answer:** id/name attributes can create named properties and collide with variables or logic expected by the application.

## References

- OWASP — [DOM based XSS Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/DOM_based_XSS_Prevention_Cheat_Sheet.html), [Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html).
- OWASP — [DOM Clobbering Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/DOM_Clobbering_Prevention_Cheat_Sheet.html).
- MDN — [Node.textContent](https://developer.mozilla.org/en-US/docs/Web/API/Node/textContent), [Document.createElement()](https://developer.mozilla.org/en-US/docs/Web/API/Document/createElement), [Element.replaceChildren()](https://developer.mozilla.org/en-US/docs/Web/API/Element/replaceChildren).
- MDN — [Element.innerHTML](https://developer.mozilla.org/en-US/docs/Web/API/Element/innerHTML), [Trusted Types API](https://developer.mozilla.org/en-US/docs/Web/API/Trusted_Types_API), [Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP).
- DOMPurify — [Project documentation](https://github.com/cure53/DOMPurify).
