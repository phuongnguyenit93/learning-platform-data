# document.write

> **Chapter:** DOM security  
> **Lesson:** document.write — how it works, security risks, and safe alternatives  
> **Module scope:** **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** — analyzing security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy (SOP), CORS, and isolation mechanisms; practicing defense against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and real-world verification.

## Learning Objectives

After this lesson, you can:

1. Explain `document.write()`, `document.writeln()`, `document.open()`, and `document.close()`.
2. Describe the parser insertion point and why `document.write()` can alter the HTML parsing stream while loading.
3. Distinguish behavior when called while the parser is running versus after the document has finished loading.
4. Identify Stored XSS/DOM XSS risks when untrusted data enters `document.write()`.
5. Replace HTML string writing with DOM APIs, text nodes, and auto-escaping templates.
6. Use sanitizers and Trusted Types in legacy applications that must handle rich HTML.
7. Explain CSP, its limitations, and performance risks caused by scripts inserted via `document.write()`.
8. Test behavior in an isolated local page and plan the removal of legacy call sites.

## 1. What Is document.write()?

`document.write()` is a legacy DOM API that writes strings into the document's HTML stream. The browser passes that content through the HTML parser as part of the document being constructed.

Simple example:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>document.write Demo</title>
</head>
<body>
  <script>
    document.write('<p>Page-generated notice</p>');
  </script>
</body>
</html>
```

While the parser is reading the document, this call inserts a paragraph element into the HTML stream at the current parser position. It does not look up a specific element to modify; it writes into the **document stream**.

This differs from creating a node and attaching it to a container:

```js
const paragraph = document.createElement('p');
paragraph.textContent = 'Page-generated notice';
document.querySelector('#message').append(paragraph);
```

In the second example, the program creates an explicit node and attaches it to a chosen location. There is no writing back into the entire document's parser stream.

`document.write()` is generally considered a legacy API. It can alter document structure, affect page loading, and create an HTML injection sink if untrusted data is passed into it.

## 2. Related APIs

### 2.1. document.write()

`document.write(...text)` converts arguments to strings, concatenates them, and writes them into the document stream. Arguments are not automatically escaped or sanitized.

```js
document.write('<h2>');
document.write('Hello');
document.write('</h2>');
```

These calls produce markup inside the document being parsed. Splitting across multiple calls does not make content any safer.

### 2.2. document.writeln()

`document.writeln(...text)` is similar to `document.write()`, but appends a newline character after the written content.

```js
document.writeln('<p>First line</p>');
document.writeln('<p>Second line</p>');
```

A newline character in HTML source is usually just whitespace. It does not equate to a `<br>` element and does not guarantee visual spacing.

`document.writeln()` shares the same injection risks and document lifecycle issues as `document.write()`.

### 2.3. document.open()

`document.open()` opens a document stream to write new content. When called on the current document, it clears existing document content and starts a new document in the same browsing context.

```js
document.open();
document.write('<!doctype html><title>New page</title><p>New content</p>');
document.close();
```

This is a full-page operation. It is not an API for updating a UI region.

In many cases, calling `document.write()` after the document has finished loading automatically triggers behavior equivalent to `document.open()` before writing. Consequently, a late `document.write()` call can wipe out the current page.

### 2.4. document.close()

`document.close()` closes the document stream opened by `document.open()` and signals to the parser that no further content will be written to that stream.

If an application uses the `open()`, `write()`, and `close()` trio to construct a document, it must ensure the sequence completes in the right order. This remains a legacy document-creation pattern and should not be used to render user data.

## 3. Parser Insertion Point: What Makes document.write() Special

The HTML parser processes the document as a stream. When it encounters a synchronous script in HTML, the parser may pause to run the script. While that script is executing, the parser has a current insertion position — commonly called the **parser insertion point**.

If the script calls `document.write()`, the content is injected into the stream at that position. The parser proceeds to process the newly inserted content before continuing with the remaining original HTML.

```mermaid
sequenceDiagram
    participant P as HTML parser
    participant S as Synchronous script
    participant D as document.write()
    P->>P: Read HTML up to script tag
    P->>S: Pause to execute script
    S->>D: Write markup into document stream
    D-->>P: Content inserted at parser insertion point
    P->>P: Parse newly inserted content
    P->>P: Continue original HTML
```

Example:

```html
<body>
  <p>Before script</p>

  <script>
    document.write('<p>Inserted content</p>');
  </script>

  <p>After script</p>
</body>
```

While the parser is processing the synchronous script, the order in the DOM will be the paragraph before the script, the inserted paragraph, and the paragraph after the script.

This differs from calling `append()` after the entire page has loaded. `document.write()` interferes with document parsing, so it can affect both node creation order and resource loading.

### 3.1. Why Must the Parser Pause?

A synchronous script can call `document.write()` and insert additional markup that the parser must process immediately at the current position. If the parser continued reading subsequent HTML before the script finished running, the document order could be wrong.

Therefore, classic synchronous scripts typically block the parser during download and execution. If the script also loads network resources, HTML parsing may have to wait.

### 3.2. Written Content Can Contain Further Scripts

Because the string is fed through the HTML parser, the written markup can contain script elements or event handlers. Such content may be processed under the corresponding HTML/CSP rules.

This is why `document.write()` is an **HTML parsing sink**. It does not behave like `textContent`: the browser does not treat the written string as plain text.

## 4. Call-Timing-Dependent Behavior

At least two cases must be distinguished.

### 4.1. Calling While the Document Is Still Being Parsed

When the parser insertion point still exists, written content can be inserted at the current parser position. This is the historical behavior of synchronous scripts embedded in a page.

It can:

- Alter the order in which nodes are created.
- Insert HTML into the document stream.
- Cause the parser to process additional scripts or resources.
- Block parsing while resources are fetched.
- Create behavior dependent on script execution order.

### 4.2. Calling After the Document Has Finished Loading

Example:

```js
window.addEventListener('load', () => {
  document.write('<p>Loaded</p>');
});
```

This is dangerous with respect to the lifecycle. When no parser insertion point remains, the browser usually reopens the document stream; that operation can clear the current document's content before writing the new string.

In certain special situations, the browser may ignore the call rather than replacing the document. Exact behavior is influenced by execution context and browser interventions. Do not rely on this difference when designing an application.

### 4.3. Calling from async, defer, or Module Scripts

Scripts with the `async`, `defer`, or `type="module"` attributes execute on a schedule different from synchronous parser-blocking scripts. When they call `document.write()`, you cannot assume a parser insertion point still exists.

Browsers may ignore the call or handle it according to specific intervention rules. Some cases can produce unexpected results or wipe out document content.

**Practical rule:** do not use `document.write()` in async scripts, defer scripts, module scripts, timer callbacks, event handlers, or code running after page load.

### 4.4. Not All Browsers Behave Identically in Every Situation

Modern browsers may intervene to limit the performance impact of `document.write()`, especially when external scripts slow page loading or originate from a cross-origin source. Content may be blocked or not inserted under certain conditions.

Therefore, do not use “it worked on my machine” as proof that this API is stable. If legacy code must be maintained, test across target browsers and network conditions, and plan to replace it.

## 5. Why Does document.write() Create XSS Risk?

`document.write()` feeds strings into the HTML parser. If a string contains data controlled by a user or external system, the browser can interpret that data as HTML, event attributes, or scripts.

Vulnerable example:

```js
function showComment(comment) {
  document.write('<p>' + comment + '</p>');
}
```

If `comment` is untrusted data, it can alter HTML structure and create active content.

### 5.1. The source → storage → sink Chain

A Stored XSS scenario:

1. A user submits a comment.
2. The server stores the comment in the database.
3. An admin page retrieves that comment.
4. Frontend script concatenates the comment into an HTML string.
5. `document.write()` passes the string to the parser.
6. The browser processes unintended markup in the origin of the admin page.

This flow can affect users with higher privileges than the comment author. Data having been stored or having passed through the backend does not make it trustworthy.

### 5.2. DOM XSS from Storage or URL

An application might read content from the URL fragment, localStorage, postMessage, or an API and call `document.write()`.

```js
const value = new URLSearchParams(location.search).get('notice');

// Unsafe: data from URL is parsed as HTML.
document.write('<p>' + value + '</p>');
```

Even though the data is not saved in a database, it remains untrusted. If stored before rendering, the same flow can take on persistent/stored XSS characteristics.

### 5.3. The HTML Parser Does Not Know Data Origin

The parser only receives an HTML string. It does not know which part was written by the developer and which came from comments, APIs, filenames, or webhooks.

Consequently, concatenating untrusted data into markup before calling `document.write()` lets data cross the boundary from text into HTML.

## 6. document.write() and Stored XSS

A realistic example is a comment or support-ticket system that saves user data and renders it on another page.

Suppose the content stored in the database is a harmless verification HTML string:

```html
<img src=x onerror="document.body.dataset.xss='executed'">
```

If the admin page fetches that string and calls:

```js
document.write('<div class="comment">' + savedComment + '</div>');
```

The browser parses the string as HTML. If event handlers are permitted to run and the image fails to load, the verification attribute can appear on body. This is a local example for observing a parser sink; it sends no data externally and accesses no accounts.

### 6.1. Why Stored XSS Can Affect Higher-Privileged Users

A record may be created by a low-privileged user, yet displayed in:

- Support staff dashboards.
- Content moderation pages.
- User administration pages.
- Log tables and transaction histories.
- Import content preview pages.

If any of these pages uses `document.write()` with untrusted data, scripts can run under the origin and privileges of whoever views that page. Thus, review every place that renders the same data field, not only public pages.

### 6.2. Server-Validated Data Still Needs Output Handling

Server-side validation may ensure a title is not too long or a status field belongs to an allowed list. That does not guarantee the content is safe to place into HTML.

Sources that must still be treated as untrusted at render time:

- User-entered content.
- Content imported from CSV or documents.
- Webhooks and partner APIs.
- Filenames, metadata, and logs.
- Data synchronized across services.
- Content generated by automated tools or AI.

**Storage is not sanitization. Validation does not replace output encoding.**

## 7. Why Is document.write() Not a Text Output API?

If the goal is to display a string, `document.write()` is the wrong tool because it sends the string into the HTML parser.

Comparison:

| API | How the Browser Processes Data | Suitable for Displaying Text? |
|---|---|:---:|
| `document.write(value)` | Parses string as HTML in document stream | No |
| `element.innerHTML = value` | Parses string as HTML inside element | No |
| `element.textContent = value` | Creates/sets text node | Yes |
| `document.createTextNode(value)` | Creates text node | Yes |
| `element.append(textNode)` | Attaches node to DOM | Yes |

### 7.1. Replacing with textContent

Unsafe:

```js
function renderNotice(untrustedNotice) {
  document.write('<p>' + untrustedNotice + '</p>');
}
```

Safer:

```js
function renderNotice(untrustedNotice) {
  const paragraph = document.createElement('p');
  paragraph.textContent = untrustedNotice;
  document.querySelector('#notice').replaceChildren(paragraph);
}
```

Data is displayed as text. Characters such as less-than, greater-than, and quotes do not become markup.

### 7.2. Building Structure with DOM APIs

If multiple elements must be created, let the program control structure and place data into text nodes:

```js
function renderComment(comment) {
  const article = document.createElement('article');
  article.className = 'comment';

  const heading = document.createElement('h3');
  heading.textContent = comment.author;

  const body = document.createElement('p');
  body.textContent = comment.body;

  article.append(heading, body);
  document.querySelector('#comments').append(article);
}
```

This avoids HTML string concatenation and does not use the parser to interpret user data.

### 7.3. Creating Links Requires URL Validation

If the application needs to display a user-supplied URL, validate the scheme before assigning it to the property:

```js
function createSafeLink(value) {
  let url;

  try {
    url = new URL(value, window.location.origin);
  } catch {
    return null;
  }

  if (!['https:', 'http:'].includes(url.protocol)) {
    return null;
  }

  const link = document.createElement('a');
  link.href = url.href;
  link.textContent = 'Open link';
  link.rel = 'noopener noreferrer';

  return link;
}
```

The application may need to allowlist host, port, or path in addition to the scheme allowlist. Do not use `startsWith()` string checks to verify URLs; a URL parser is the proper tool for analyzing structure.

## 8. Output Encoding If HTML Must Be Generated

In a legacy system where `document.write()` cannot be removed immediately, there may be cases where data must be inserted into an HTML text context. In that situation, output encoding must match the context.

Illustrative helper for an **HTML text context**:

```js
function escapeHtmlText(value) {
  return String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#x27;');
}

document.write('<p>' + escapeHtmlText(untrustedText) + '</p>');
```

This example only illustrates encoding for a text node inside HTML. It is not a general-purpose escape function. Do not use this exact helper for:

- URL values in `href` or `src`.
- JavaScript strings or inline scripts.
- CSS or style attributes.
- Attribute names or custom HTML structures.
- Rich HTML content that needs to permit a subset of markup.

The better approach remains avoiding `document.write()` for dynamic data. Use `textContent` or a template engine with context-aware auto-escaping.

### 8.1. Do Not Write Custom Sanitizers with Regex

HTML has parser rules, entities, namespaces, attributes, nested elements, and malformed markup cases. Some forms can be normalized by the browser into a DOM different from the original string.

Regex is not an HTML parser and does not establish a reliable security boundary. If the product needs rich text, use a maintained sanitizer library, configure an allowlist, and inspect the final DOM.

## 9. Rich HTML: Sanitizers and TrustedHTML

Some products must allow users to write formatted content such as bold text, lists, and links. In these cases, displaying the raw string via `textContent` alone is insufficient.

Use a parser-based HTML sanitizer, such as DOMPurify:

```js
const cleanHtml = DOMPurify.sanitize(untrustedHtml, {
  USE_PROFILES: { html: true },
});

const container = document.querySelector('#preview');
container.innerHTML = cleanHtml;
```

Real-world configuration must restrict tags, attributes, and URL schemes to necessary functionality. Do not enable SVG, MathML, iframes, or embeds unless the product needs them.

**Do not use a sanitizer and then pass the result back to `document.write()` simply because that sink already exists.** Render sanitized output into an explicitly chosen container, or convert the structure into DOM nodes.

### 9.1. Trusted Types

Trusted Types helps control strings entering supported DOM injection sinks. When enforcement is enabled, the browser can require HTML values to be created through a Trusted Types policy.

Example CSP:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
```

Example policy integrating DOMPurify:

```js
const htmlPolicy = trustedTypes.createPolicy('app-html', {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      USE_PROFILES: { html: true },
      RETURN_TRUSTED_TYPE: false,
    });
  },
});

function renderRichText(container, untrustedHtml) {
  container.innerHTML = htmlPolicy.createHTML(untrustedHtml);
}
```

A policy is safe only when the function creating TrustedHTML actually sanitizes the input. If the policy returns the user-submitted string unchanged, Trusted Types does not turn malicious content into safe content.

`document.write()` is an HTML injection sink that must be reviewed when enabling Trusted Types. If legacy code calls this sink with a string, enforcement can surface errors or block the operation on supporting browsers. Do not create a policy just to legitimize writing arbitrary HTML; use a sanitizing policy or remove the sink.

## 10. How Does CSP Help When document.write() Is Called?

Content Security Policy (CSP) is a supplementary defense layer helping the browser restrict allowed script execution and loaded resource sources.

Starter policy example:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-RANDOM_PER_RESPONSE'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'
```

The nonce must be random, unpredictable, freshly generated per HTML response, and matched on legitimate scripts. Never use a static nonce in source code.

CSP can block unauthorized inline scripts or event handlers, but it does not turn the written string into plain text. `document.write()` can still alter the DOM, insert spoofed content, or create unwanted markup.

CSP also does not protect if the policy permits unsafe script sources, uses `unsafe-inline` too broadly, or if the application has script gadgets that can be abused. Therefore:

- Fix the sink and data flow first.
- Keep CSP in a defense-in-depth role.
- Use nonces/hashes and restrict script sources.
- Disallow inline event handlers unless necessary.
- Test legacy pages and third-party scripts before enforcement.

### 10.1. CSP Report-Only

You can deploy `Content-Security-Policy-Report-Only` to collect violations before blocking. This phase helps locate legitimate scripts relying on inline code or external sources.

Report-Only does not block XSS payloads. Once legitimate violations are addressed, switch to the enforcement header and re-test on target browsers.

## 11. document.write() and Third-Party Scripts

Some legacy ad, analytics, or widget snippets require embedding a synchronous script that uses `document.write()` to insert further markup or load other scripts.

Legacy example:

```html
<script src="https://vendor.example/legacy-widget.js"></script>
```

If a third-party script calls `document.write()` while the parser is running, it can inject content into the host page. This can:

- Block the parser while loading subsequent scripts or resources.
- Alter content order.
- Introduce dependencies on network latency and execution timing.
- Break the widget if switched to async/defer.
- Open an additional avenue bringing HTML from an external provider into the main page.

### 11.1. Do Not Arbitrarily Add async to Legacy Scripts

Adding the `async` attribute can change execution order and cause the parser insertion point to no longer exist when the script runs. If the vendor relies on `document.write()`, the widget may have its writes ignored by the browser or behave differently than before.

Verify vendor documentation and replace with a supported modern integration. Do not try to solve this by assuming an async script can still write into the parser stream like a synchronous script.

### 11.2. Alternatives

Ordered by level of control:

1. A modern vendor SDK that does not use document.write.
2. Creating a script element via DOM APIs, setting an allowlisted URL, and handling load/error events.
3. Using a sandboxed iframe for widgets that require a separate document.
4. Fetching data via an API and rendering with DOM nodes.
5. Removing the integration if permissions and content sources cannot be suitably restricted.

Example loading a controlled script:

```js
function loadVendorScript(src) {
  const url = new URL(src);

  if (url.origin !== 'https://static.vendor.example') {
    throw new Error('Disallowed script source');
  }

  const script = document.createElement('script');
  script.src = url.href;
  script.async = true;

  script.addEventListener('error', () => {
    console.error('Failed to load widget');
  });

  document.head.append(script);
}
```

Use this approach only when the vendor supports asynchronous loading and does not depend on document.write. A third-party script still runs in the host page's context if inserted directly; evaluate its privileges and consider a sandboxed iframe.

## 12. Performance and Reliability

`document.write()` can cause several issues beyond XSS:

| Issue | Cause | Consequence |
|---|---|---|
| Parser blocking | Synchronous script pauses parser; inserted scripts/resources can extend wait time | Page renders slowly |
| Network dependency | Third-party resources are loaded mid-parse | Slow network delays subsequent content |
| Unpredictable execution order | Inserted content may contain further scripts or resources | Hard to debug and test |
| Inconsistent behavior | Browsers may intervene or ignore calls in certain contexts | Browser/network-dependent bugs |
| Document replacement | Calling after parser completion can reopen and wipe the document | Loss of UI, loss of state |
| Hard to integrate modules | API is tied to the classic parser stream | Incompatible with modern async/module architectures |

Not every `document.write()` call slows down a page or wipes the document. Impact depends on timing, script type, inserted resources, and browser. However, this dependency makes the API unpredictable and hard to maintain.

### 12.1. Why Are DOM APIs More Reliable?

DOM APIs update nodes at explicit locations without interfering with the parser loading the page. The application can construct content after a fetch completes, check status, and handle network errors without rewriting the document stream.

```js
async function renderMessages() {
  const response = await fetch('/api/messages');

  if (!response.ok) {
    throw new Error('Failed to load list');
  }

  const messages = await response.json();
  const list = document.querySelector('#messages');
  const fragment = document.createDocumentFragment();

  for (const message of messages) {
    const item = document.createElement('li');
    item.textContent = message.body;
    fragment.append(item);
  }

  list.replaceChildren(fragment);
}
```

In this example, API data is placed into text nodes. The list structure is built by the program without needing HTML strings.

## 13. Process for Reviewing and Replacing document.write()

When you find `document.write()` in a codebase, do not mechanically swap it with `innerHTML`. Determine the true intent of each call.

### 13.1. Locate and Categorize

Search for these APIs:

- `document.write(`
- `document.writeln(`
- `document.open(`
- `document.close(`

Then determine:

1. Does the call run inside a parser-blocking script, callback, event handler, or module?
2. Does the written string contain dynamic data?
3. Does the data come from a user, URL, API, database, or vendor?
4. Does the content need to be text, rich HTML, or an entire document?
5. Are any scripts/resources inserted alongside the markup?
6. Which pages and roles can render that content?
7. Is CSP or Trusted Types enforcement active?

### 13.2. Choosing Replacements by Purpose

| Legacy Purpose | Suitable Replacement |
|---|---|
| Display text | `textContent` or `createTextNode()` |
| Create a few elements | `createElement()`, `append()`, `replaceChildren()` |
| Render a list | DOM nodes + `DocumentFragment` |
| Display rich HTML | Allowlist sanitizer + dedicated container |
| Load a script | `createElement('script')` with allowlisted source and load/error handling |
| Embed third-party widget | Modern SDK or sandboxed iframe |
| Generate initial HTML page | Server-side template with auto-escaping |
| Document preview | Separate document or appropriately sandboxed iframe |

### 13.3. Step-by-Step Legacy Code Remediation

1. Add tests recording current output.
2. Identify the context and data source of each call.
3. Replace text content with text nodes.
4. If rich HTML is required, design an allowlist and sanitizer before rendering.
5. Migrate script loading to an async mechanism supported by the vendor.
6. Roll out CSP/Trusted Types incrementally, testing legacy pages.
7. Remove the legacy call once the replacement is verified.
8. Re-check performance, load order, and user experience.

Do not use regex to replace all `document.write` calls across a repository. Each call site may have a different purpose and context; fixing it requires understanding the data flow and render target.

## 14. Practice A — Observing the Parser Insertion Point

Perform this in a separate local HTML file, not on a logged-in page.

### Step 1: Create the Demo File

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Parser insertion point</title>
</head>
<body>
  <p id="before">Before script</p>

  <script>
    document.write('<p id="written">Inserted by document.write</p>');
  </script>

  <p id="after">After script</p>
</body>
</html>
```

### Step 2: Open DevTools

1. Open the file in a browser.
2. Select the Elements tab.
3. Observe the order of nodes `before`, `written`, and `after`.
4. Check View Source to compare the initial source with the DOM after parser processing.
5. Note that the inserted content does not appear in the original HTML file yet is present in the DOM.

### Expected Result

The written content appears at the position the parser was processing. The experiment shows the API writes into the document stream rather than updating a selected container.

## 15. Practice B — Observing a Call After Page Load

Use a different local file to avoid affecting any running application.

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Late document.write</title>
</head>
<body>
  <h1 id="original">Initial content</h1>

  <script>
    window.addEventListener('load', () => {
      document.write('<p>Document has been overwritten</p>');
    });
  </script>
</body>
</html>
```

1. Open the file and observe the page after load.
2. Check whether the initial content still remains.
3. Inspect the Console and DOM.
4. Repeat on other target browsers if needed.
5. Note differences due to browser interventions or execution context.

Do not run this experiment on a real website; a late call can replace the current document.

## 16. Practice C — Comparing an XSS Sink with a Text Node

Use only harmless verification payloads in a local file:

```js
const probe =
  "<img src=x onerror=\"document.body.dataset.probe='ran'\">";

// HTML parser sink: unsafe with untrusted data.
const unsafeContainer = document.querySelector('#unsafe');
unsafeContainer.innerHTML = probe;

// Text node: data is only displayed.
const safeContainer = document.querySelector('#safe');
safeContainer.textContent = probe;
```

Observations:

- The unsafe container can create an image element and event handler in permissive environments.
- The safe container displays the exact string as text.
- Inspect the final DOM in Elements, not merely the initial string.
- Try applying CSP to observe execution restriction; remember CSP does not replace using a safe sink.

## 17. Practice D — Replacing Legacy Calls

In a demo page with a notice display area:

1. Find `document.write()` and `document.writeln()` calls.
2. Classify data as plain text or rich HTML.
3. Replace plain text with `textContent` and `createElement`.
4. If rich text is needed, integrate a sanitizer and test the allowlist.
5. If vendor scripts exist, verify whether the SDK supports async or a sandboxed iframe.
6. Enable Trusted Types in a supporting browser in the test environment.
7. Check CSP reports and the Console.
8. Verify content order, functionality, and performance after the changes.

## 18. Security Checklist When Reviewing document.write()

| Item | Question to Answer |
|---|---|
| Call location | Does the call occur while the parser is active or after load? |
| Data source | Does the string contain user input, URL, storage, API, or vendor data? |
| HTML parsing | Can the data create tags, attributes, or scripts? |
| Context | Is the content text, rich HTML, or a complete document? |
| Replacement | Can `textContent`/`createElement` be used? |
| Sanitizer | If rich HTML is required, is there a parser-based allowlist? |
| Trusted Types | Is the sink controlled when supported by the browser? |
| CSP | Are inline scripts/event handlers restricted? |
| Third-party | Does a vendor script depend on the parser insertion point? |
| Timing | Are there async/defer/module scripts or late callbacks? |
| Document lifecycle | Is there a risk of reopening and wiping the document? |
| Performance | Is there parser blocking or synchronous resource loading? |
| Testing | Are there tests across target browsers and network conditions? |
| Cleanup | Are legacy call paths removed after replacement? |

## 19. Self-Check Questions

**1.** Where does `document.write()` write content?  
**Answer:** It writes a string into the document stream for the HTML parser to process, rather than writing into a selected container like standard DOM APIs.

**2.** What is the parser insertion point?  
**Answer:** It is the position in the parse stream where new content can be inserted while the parser is processing a synchronous script.

**3.** Why can `document.write()` block page loading?  
**Answer:** A synchronous script can pause the parser; inserted content may require loading and executing additional resources before the parser continues.

**4.** What can calling `document.write()` after the page finishes loading cause?  
**Answer:** The browser usually reopens the document stream and wipes existing document content before writing; some contexts may cause the browser to ignore it.

**5.** Is `document.writeln()` safer than `document.write()`?  
**Answer:** No. It only appends a newline character; data is still parsed as HTML.

**6.** Why can data from a database still cause Stored XSS via `document.write()`?  
**Answer:** Stored data remains untrusted at render time; the sink feeds it into the HTML parser without automatic escaping.

**7.** How does `textContent` differ from `document.write()`?  
**Answer:** `textContent` creates a text node; `document.write()` passes a string through the HTML parser.

**8.** Can an HTML text escape function be used for URL or JavaScript contexts?  
**Answer:** No. Each context requires its own handling; URLs also require scheme/host validation.

**9.** Does a sanitizer make `document.write()` a good choice?  
**Answer:** No. A sanitizer can clean rich HTML per an allowlist, yet the output should be placed into a dedicated container and the legacy parser sink should be removed.

**10.** Does CSP turn written content into safe plain text?  
**Answer:** No. CSP restricts script execution per policy; markup can still alter the DOM or spoof the UI.

**11.** Does Trusted Types sanitize strings automatically?  
**Answer:** No. The policy must create TrustedHTML from safely processed data, such as through a sanitizer.

**12.** Why can a third-party script using `document.write()` break when `async` is added?  
**Answer:** Async scripts run when the parser insertion point may no longer exist; the browser may ignore the write or handle it differently.

## Key Takeaways

**`document.write()` is an HTML parser sink operating on the document stream.** When called while the parser is processing a synchronous script, content can be inserted at the parser insertion point; when called late, the browser usually reopens and wipes the document before writing. This behavior is both unpredictable, capable of blocking the parser, and creates Stored/DOM XSS if the string contains untrusted data.

For text content, use `textContent` or `createTextNode`; for structure, build nodes with DOM APIs; for rich HTML, use an allowlist-based sanitizer and Trusted Types where appropriate. CSP is a supplementary defense layer, not a replacement for fixing the sink. Inventory legacy calls—especially in third-party ad/widget scripts—then replace them according to actual intent and verify on target browsers.
