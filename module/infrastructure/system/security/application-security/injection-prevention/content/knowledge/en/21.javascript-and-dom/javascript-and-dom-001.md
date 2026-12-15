# innerHTML risk: risks of turning untrusted strings into DOM structure

> **Chapter:** JavaScript and DOM  
> **Lesson:** innerHTML risk  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — exploring injection when untrusted data is interpreted as commands, queries, or executable syntax. Content covers SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection; defensive focus is on parameterization, output encoding, testing, and context-appropriate controls.

## Learning Objectives

After this lesson, learners can:

1. Explain why `Element.innerHTML` is an **HTML parsing sink** and can lead to HTML injection or DOM-based XSS.
2. Trace data sources from URLs, forms, APIs, local storage, messages, and other tools to DOM sinks, including pre-stored data.
3. Distinguish `innerHTML`, `textContent`, `innerText`, `createElement`, `insertAdjacentHTML`, `outerHTML`, and HTML-accepting APIs.
4. Choose a **text API** when only text is needed; when rich HTML is required, apply a maintained sanitizer with a specific policy.
5. Understand the limits of HTML escaping, CSP, Trusted Types, URL validation, framework defaults, and the principle of least privilege.
6. Write unit, integration, and Playwright tests with clear oracles: data does not turn into unintended elements, attributes, or side effects.
7. Prevent recurring bugs in React/Vue/Angular, SSR + hydration, error panels, chat messages, markdown previews, and background tasks.

## 1. Why is innerHTML a security boundary?

JavaScript in the browser can modify page content. When a program assigns:

```javascript
element.textContent = userValue;
```

the browser sets `userValue` as **text**. Conversely:

```javascript
element.innerHTML = userValue;
```

the browser parses `userValue` as **an HTML fragment**, creating or replacing child nodes of `element`.

This is the core difference:

- `textContent`: data is text, not parsed as HTML markup.
- `innerHTML`: data is HTML source, capable of creating elements and attributes.
- `innerHTML` is not a function to "escape HTML for pretty display"; it is an API requesting to **parse and update the DOM structure**.

If data comes from a request, URL, database, queue, API response, user content, or an untrusted source, using `innerHTML` can turn a **data value** into a **UI structural directive**. In certain contexts, it can lead to **DOM-based Cross-Site Scripting (DOM XSS)**.

**Key takeaway:** `innerHTML` itself is not a vulnerability. A vulnerability arises when **untrusted HTML source** is parsed without protective policies appropriate for the functionality.

## 2. Trust boundary: source → transformation → innerHTML sink

```text
Untrusted source
  URL / location.hash / postMessage
  API JSON / DB / queue / import
  search keyword / chat message / Markdown
                  |
                  v
         Frontend component/state
                  |
         decode / concatenate /
         format / template literal
                  |
                  v
       +----------+-----------+
       |                      |
       v                      v
  textContent           innerHTML
  createTextNode        insertAdjacentHTML
  safe interpolation    outerHTML / srcdoc
       |                      |
       v                      v
   DOM text             HTML fragment parser
       |                      |
       |             +--------+---------+
       |             |                  |
       |             v                  v
       |        Markup nodes      Event/URL-related
       |        appear            behaviors may run
       |             |                  |
       +-------------+------------------+
                     |
                     v
              Browser UI / session privileges
```

There are at least four points to inspect:

1. **Source:** who can influence the value?
2. **Transformation:** how is the value decoded, concatenated, parsed as Markdown, or received via API?
3. **Sink:** which exact API causes the browser to parse HTML? In which element/attribute/URL/JS context?
4. **Authority:** if unexpected markup appears, what data can the page read, what requests can it send, and what actions can it perform on behalf of the user?

A value named `safeHtml` does not mean it is trustworthy. Trust comes from **data provenance, policy, and enforcement**, not from variable names.

## 3. Minimal example: search data becomes HTML

A page has a results area:

```html
<div id="search-heading"></div>
```

Unsafe JavaScript code:

```javascript
const q = new URLSearchParams(location.search).get("q") ?? "";
const heading = document.getElementById("search-heading");

heading.innerHTML = "Searching for: " + q;
```

Here, input from `location.search` is passed into `innerHTML`. If the user enters:

```text
<b>laptop</b>
```

the browser may create a `<b>` element inside the heading area. That is an **HTML injection signal**: text has been elevated into markup.

Creating a `b` tag is **not enough to prove JavaScript executed**. However, the browser creating unintended nodes/attributes shows that **the parser boundary has been crossed**; with HTML containing active content, certain combinations of elements, events, and URLs can cause more severe consequences.

How to fix when only displaying the keyword is needed:

```javascript
const q = new URLSearchParams(location.search).get("q") ?? "";
const heading = document.getElementById("search-heading");

heading.textContent = "Searching for: " + q;
```

This is a change of **sink type**, not a blacklist for the string `<b>`. Data containing quotes, `<`, `&`, or accented characters is still displayed as text without creating HTML nodes.

## 4. What does innerHTML do when assigned a string?

Consider:

```javascript
const box = document.createElement("div");
box.innerHTML = "<strong>Hello</strong>";
```

The browser parses the fragment and creates a `strong` element with child text `Hello`. When assigning a new value, the old descendants of `box` are replaced according to setter semantics.

Some consequences:

- The string is parsed according to the **HTML fragment parsing algorithm** in the context of the target element.
- Tags and attributes are recognized as syntax, not just decorative characters.
- The browser may repair invalid markup structure into a DOM that differs from the input text.
- Event listeners/state attached directly to old descendants may be lost when content is replaced.
- Rebuilding a large subtree has performance costs and can affect focus, selection, and accessibility.
- Some elements/features have **side effects** when added to the DOM or when the user interacts with them.

**Do not assert that every `<script>` tag inserted via `innerHTML` will execute automatically.** In modern browsers, script elements created directly via this setter typically do not execute the way a normal script parser executes them. However, that is **not proof that `innerHTML` is safe**: event handlers, URL-bearing elements, embedded content, application logic processing nodes later, or other sinks can still lead to XSS/side effects.

The risk lies in **feeding uncontrolled HTML source into a capable parser**, not relying solely on the `script` tag.

## 5. Distinguishing HTML injection and DOM XSS

**HTML injection** is when data produces unintended markup. **DOM XSS** is when DOM manipulation on untrusted data leads to unintended JavaScript execution in the browser context.

Example of creating an additional bold element:

```text
Input: <b>probe</b>
Observed DOM: there is a <b> node inside the container
```

This is evidence of losing the **text → markup** boundary, but it does not prove script execution.

A system may suffer from:

- **UI redressing:** injecting elements, content, or links that distort the interface.
- **In-origin phishing:** displaying fake forms or prompts.
- **DOM XSS:** creating structures that trigger JavaScript code, depending on the browser, CSP, and data.
- **DOM clobbering:** altering DOM structure so code accesses properties/variables under false assumptions.
- **Resource abuse:** injecting excessive nodes, images, or subresources.
- **Secondary injection:** serialized DOM/strings are passed through another interpreter later.

Accurate classification affects test oracles and risk levels. Do not use a simple HTML marker to conclusively state "JavaScript has executed".

## 6. Reflected, stored, and DOM-based XSS can overlap

| Classification | Where does data come from? | How does innerHTML participate? |
|---|---|---|
| **Reflected XSS** | Current request → current response | Server may reflect data into HTML; client may re-parse it |
| **Stored XSS** | Data stored in DB/cache → rendered later | Chat/comment/profile fetched via API then assigned to `innerHTML` |
| **DOM-based XSS** | Client JavaScript reads source → DOM sink | `innerHTML` is one of the representative sinks |
| **HTML injection** | Data → HTML parser | May create unintended markup without script execution |

For example, an application saves comments to a database using prepared statements — safe against SQL injection — but when another person loads comments, the frontend runs:

```javascript
commentBox.innerHTML = apiResponse.comment;
```

This can be **stored, DOM-based XSS**: "stored" describes where the payload persists over time, and "DOM-based" describes where unsafe interpretation occurs.

**No single label replaces data-flow analysis.** Every time data enters a browser parser is a boundary that must be inspected.

## 7. When only text is needed, use textContent

Preferred pattern:

```javascript
const label = document.getElementById("customer-name");
label.textContent = customer.displayName;
```

Characteristics:

1. Does not parse HTML tags from data.
2. Does not create event-handler attributes or URL-bearing elements from text.
3. Supports special characters, Unicode, and HTML-like strings.
4. Requires no manual HTML escaping before calling the setter.
5. Suitable for usernames, search results, statuses, validation errors, and most notifications.

If the code does:

```javascript
label.textContent = "&lt;b&gt;demo&lt;/b&gt;";
```

the user will see the **entity string** `&lt;b&gt;...` as literal text instead of `<`. That is a consequence of escaping too early and then placing it into a **text sink**, not a reason to switch to `innerHTML`.

**Keep data as data** and choose the display API by context; do not use HTML strings as an intermediate format for all UI.

## 8. How does textContent differ from innerText?

Both `textContent` and `innerText` can be used to set text instead of HTML markup, but they are **not completely identical**.

| Property | `textContent` | `innerText` |
|---|---|---|
| When setting string | Creates/replaces text content, does not parse HTML | Sets text, does not parse as HTML markup |
| When reading | Text content of descendants per DOM | Oriented toward rendered text and CSS layout |
| Style/layout dependency | Less | Can be affected by CSS and layout |
| Suitable purpose | Updating text from data | Getting/setting visible text when those semantics are needed |
| Recommendation for text display | **Preferred** | Use when visible-text handling is needed |

Do not use `innerText` instead of `textContent` just thinking it has a stronger "security mode". Regarding the goal of not parsing HTML when **setting text**, both are suitable; `textContent` is generally simpler, more predictable, and more convenient for DOM logic.

Reading `innerText` may trigger layout calculation and slow down operations on large DOMs. This is a performance/semantic issue, not separate proof of XSS.

## 9. Building structured markup with createElement

When UI needs HTML such as `<strong>` or `<a>` but data must not become template source, build the **structure using DOM APIs**.

Example displaying a bolded username:

```javascript
function renderGreeting(container, displayName) {
  if (typeof displayName !== "string" ||
      displayName.length > 120) {
    throw new Error("Invalid display name");
  }

  const p = document.createElement("p");
  const strong = document.createElement("strong");

  strong.textContent = displayName;

  p.append(
    document.createTextNode("Hello "),
    strong
  );

  container.replaceChildren(p);
}
```

Here:

- The `p` and `strong` elements are defined by trusted code.
- `displayName` can only enter a text node.
- There is no HTML string concatenation from input.
- `replaceChildren` replaces container content with specific nodes.
- Length checking is a business/resource-limit requirement, not a replacement for the text API.

For a list of items, you can also create `li` with `document.createElement("li")`, assign `textContent`, and append. Avoid manually building HTML template strings just because a few fixed tags are needed.

## 10. replaceChildren and document fragments

A safe way to build a list:

```javascript
function renderResults(listElement, results) {
  if (!Array.isArray(results) || results.length > 100) {
    throw new Error("Invalid results");
  }

  const fragment = document.createDocumentFragment();

  for (const result of results) {
    if (!result || typeof result.title !== "string") {
      throw new Error("Invalid result");
    }

    const li = document.createElement("li");
    li.textContent = result.title;
    fragment.append(li);
  }

  listElement.replaceChildren(fragment);
}
```

`DocumentFragment` is just a temporary container for nodes; using it does not automatically make HTML safe. What protects in this example is **not parsing raw HTML from `result.title`**.

If data needs a link, create an `a` element, set the label with `textContent`, and **validate the URL separately**. A URL placed into an attribute/property still has navigation semantics and may require an allowlist, even without `innerHTML`.

## 11. Attaching paths and URLs: textContent does not solve URL policy

Uncontrolled example:

```javascript
const a = document.createElement("a");
a.textContent = "View details";
a.href = userProvidedUrl;
```

There is no HTML parser injection in `textContent`, but `href` can lead to a scheme/destination outside policy. URL validation remains important.

If the feature only leads to an internal product page:

```javascript
function productPath(productId) {
  if (typeof productId !== "string" ||
      !/^[0-9]{1,12}$/.test(productId)) {
    throw new Error("Invalid product ID");
  }

  return "/products/" + encodeURIComponent(productId);
}

const link = document.createElement("a");
link.textContent = productNameFromApi;
link.href = productPath(productIdFromApi);
```

In this example, the URL structure is chosen by code; the input is only a **typed ID**. If external links are needed, use a URL parser and allowlist protocol/host/path, controlling redirects and how new tabs are opened.

**Do not confuse "not using innerHTML" with "every DOM property is safe for raw user input".** Each property also has its own semantics.

## 12. HTML attribute: setAttribute is not a sanitizer

`setAttribute(name, value)` does not parse an HTML fragment like `innerHTML`, but certain **attribute names/values** carry execution or navigation meaning.

Example:

```javascript
const input = document.createElement("input");
input.setAttribute("value", userText);
```

In the appropriate context, the value is stored as an attribute string; quote characters do not "close" the attribute as in raw concatenated HTML source.

However, do not let external data choose:

```javascript
// Dangerous by design: attribute controlled by input.
element.setAttribute(requestedAttribute, requestedValue);
```

The client could choose an event-handler attribute name, a URL-bearing attribute, or another attribute that causes side effects. Replace with a **predefined mapping**:

```javascript
const ALLOWED_FIELDS = new Map([
  ["hint", "title"],
  ["label", "aria-label"]
]);

function setSafeTextAttribute(element, field, value) {
  const attr = ALLOWED_FIELDS.get(field);

  if (!attr || typeof value !== "string") {
    throw new Error("Unsupported attribute");
  }

  element.setAttribute(attr, value);
}
```

This approach is reasonable for **a specific set of text attributes**, and should not be applied by default to `href`, `src`, `style`, or properties with different grammars/capabilities.

## 13. URLs, styles, and event handlers are other sinks

A DOM review needs to look broader than `innerHTML`:

| Sink/usage | Risk | Defense direction |
|---|---|---|
| `element.innerHTML = value` | HTML fragment parsing | `textContent` if only text is needed; sanitize if rich HTML is needed |
| `element.outerHTML = value` | Parse and replace the element itself | Avoid raw HTML, construct DOM nodes safely |
| `element.insertAdjacentHTML(..., value)` | Parse fragment at specified position | DOM construction or TrustedHTML/sanitizer |
| `document.write(value)` | Write into HTML parser stream | Avoid using with external input |
| `iframe.srcdoc = value` | Create separate HTML document content | Avoid external data or very strict sandbox/policy |
| `element.href/src = value` | URL protocol/resource behavior | URL allowlist + check permissions, source |
| `element.style.cssText = value` | Parse CSS declaration list | Map individual properties from enum/typed values |
| `eval(value)`, `new Function(value)` | JavaScript source parsing | Do not run raw code; DSL/operation allowlist |
| `setTimeout(valueAsString, ...)` | Some call forms treat string as code | Pass function callback, do not pass code string |

Not all these sinks have the same consequences or execute scripts. What they share is **data entering a privileged language/API**, requiring context-appropriate policy.

Replacing every `innerHTML` with `setAttribute` does not solve the problem if input continues to determine a high-capability attribute.

## 14. innerHTML and HTML event attributes

An HTML fragment can contain attributes recognized by the browser as event handlers. If developers allow raw HTML from users to create those attributes, event-related behaviors can occur in the user's session.

For security testing, there is no need to create an impactful event handler to prove the boundary is broken. A harmless marker can be used:

```html
<b data-probe="marker">Hello</b>
```

If a UI region only expects text yet `b[data-probe]` appears in the DOM, that is proof **unintended markup was created**. Then inspect the source, policy, and exploitability in an authorized environment if needed.

**Do not use a blacklist of `onerror`, `onclick`, or a few tag names as the primary control.** Browser HTML parsers, SVG/MathML, URL attributes, and other behaviors are more complex than a character regex.

## 15. Why does a non-executing script tag not mean safe?

A misconception: "Tried inserting `<script>` via `innerHTML` and it didn't run, so there is no XSS".

This conclusion is incorrect because:

- Script elements inserted via `innerHTML` have special rules; they cannot be used as the sole probe.
- Some markup can trigger events or load resources without needing an active script tag.
- The application may **move, serialize, compile, or re-execute** the content in another way.
- Adjacent sinks like `document.write`, `iframe.srcdoc`, or dynamic script creation behave differently.
- An HTML injection that does not execute JS can still cause UI deception/phishing or break DOM structure.
- Browser policies like CSP may block a test while the source/sink bug still exists.

**The test oracle must be "does data create structure/behavior outside the contract?"**, not simply "did an alert pop up?".

## 16. When displaying rich HTML is mandatory

Some features genuinely need markdown previews, formatted descriptions, HTML emails, or CMS content. Here, switching everything to `textContent` may not meet product requirements.

A **rich HTML policy** is required:

1. Which tags are allowed? E.g., `p`, `b`, `i`, `ul`, `li`, `a`.
2. Which attributes are preserved? E.g., `href` on certain links, `title`.
3. Which protocols/hostnames are allowed for URLs?
4. Are external images, iframes, SVGs, custom elements, or styles permitted?
5. Will the output go into an HTML DOM, email client, PDF converter, or another environment?
6. Which sanitizer is maintained and kept up to date?
7. After sanitizing, does any code **re-transform** the HTML or embed it into a new sink?
8. Are there quotas for length, node count, recursion, and image/resource loading?

The model should be:

```text
Untrusted rich text
      |
      v
Parse with trusted library, finite policy
      |
      v
Sanitize tags/attributes/URLs
      |
      v
Trusted HTML representation
      |
      v
HTML insertion sink
```

**Intentional sanitization** is more appropriate than a custom regex stripping `<script>`. For ordinary text, this pipeline is unnecessary: `textContent` is simpler and reduces the bug surface.

## 17. DOMPurify: example of controlled HTML sanitization

DOMPurify is a popular sanitization library for HTML/SVG/MathML in supported environments. Example in a browser with the library loaded and version-pinned:

```javascript
function renderRichDescription(container, rawHtml) {
  if (typeof rawHtml !== "string" ||
      rawHtml.length > 20_000) {
    throw new Error("Invalid description");
  }

  const sanitized = DOMPurify.sanitize(rawHtml, {
    ALLOWED_TAGS: ["p", "b", "strong", "i", "em", "ul", "li", "a"],
    ALLOWED_ATTR: ["href", "title"],
    ALLOW_DATA_ATTR: false
  });

  container.innerHTML = sanitized;
}
```

This example illustrates the **allowlist sanitization concept** for an application without Trusted Types enforcement enabled. In real usage:

- Verify the API/config/version of DOMPurify and the browser/DOM implementation.
- Verify an appropriate URL scheme/protocol policy (sanitizers typically have protocol logic, though product requirements may be stricter).
- Do not use plugins/transforms that **undo the sanitized property** afterward.
- Test forbidden tags/attributes, encodings, and malformed HTML.
- Limit length before rendering and DOM size.
- Do not infer that the sanitizer suffices for **CSS, JavaScript, URL, JSON, or shell contexts**.

If CSP enables Trusted Types, assigning a **sanitized string** directly to `innerHTML` may be blocked. In that case, use `TrustedHTML` or an integrated policy rather than disabling enforcement to bypass the error.

## 18. Trusted Types: additional protection at DOM injection sinks

**Trusted Types** is a web mechanism allowing browsers to restrict passing raw strings to certain DOM sinks capable of executing/parsing content. In supporting browsers and when enforcement is enabled, `innerHTML` typically requires a **TrustedHTML** value instead of a plain string.

Example CSP header:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-sanitize
```

An application can create an illustrative policy:

```javascript
const policy = window.trustedTypes?.createPolicy(
  "app-sanitize",
  {
    createHTML(input) {
      return DOMPurify.sanitize(input, {
        RETURN_TRUSTED_TYPE: false,
        ALLOWED_TAGS: ["p", "strong", "em", "a"],
        ALLOWED_ATTR: ["href"]
      });
    }
  }
);

function renderApprovedHtml(node, rawHtml) {
  if (typeof rawHtml !== "string" || rawHtml.length > 20_000) {
    throw new Error("Invalid HTML input");
  }

  if (!policy) {
    throw new Error("Trusted Types are required");
  }

  node.innerHTML = policy.createHTML(rawHtml);
}
```

Important points:

- `createPolicy` should exist only in one reviewed module, not where every component creates its own policy.
- With DOMPurify **inside `createHTML`**, return a **sanitized string** via `RETURN_TRUSTED_TYPE: false`; the Trusted Types policy itself creates `TrustedHTML`.
- `policy.createHTML` does not make data safe if the callback returns the input verbatim.
- `window.trustedTypes` is not supported in all browsers/versions; **fail closed or have a safe fallback strategy per threat model**, never silently skip sanitization.
- CSP headers must be deployed/tested in real browsers; `Report-Only` is useful for rollout.
- Trusted Types do not protect every HTML rendering path, do not fix server-side HTML injection, and do not replace URL/authorization checks.

If a product uses DOMPurify directly and the API supports it, `RETURN_TRUSTED_TYPE: true` can return `TrustedHTML` when the environment supports it; verify per runtime/version and do not confuse with the policy creation mechanism above.

## 19. CSP can reduce risk but does not fix innerHTML

Content Security Policy (CSP) can restrict script sources, inline code, and resources. Illustrative policy example only:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'
```

Production policies must be designed around script sources, nonce/hash, styles, frames, connect endpoints, and actual functionality; a stripped-down header can break the application or leave gaps in protection.

Regarding `innerHTML`:

- CSP may block certain forms of script execution.
- CSP does not guarantee unintended HTML will not alter the UI.
- An allowed link, form, or resource can still cause consequences outside the contract.
- A future CSP configuration change may make a latent bug easier to exploit.
- **The primary fix is removing the raw HTML sink or sanitizing**, not merely adding CSP.
- Do not use `'unsafe-inline'` to fix an error caused by a component relying on inline scripts unless genuinely necessary.

CSP and Trusted Types are two layers that can be combined, but both must be **tested for enforcement** rather than just seeing the header string in source.

## 20. A safe API must not silently turn text into HTML

There are seemingly harmless wrappers:

```javascript
function showMessage(container, message) {
  container.innerHTML = message;
}
```

Over time, many callers pass data into `showMessage` from various sources. To reduce risk, split the API clearly:

```javascript
function showText(container, message) {
  if (typeof message !== "string") {
    throw new TypeError("Message must be text");
  }

  container.textContent = message;
}

// Only for trusted HTML that passed a dedicated policy,
// do not accept arbitrary strings from requests/APIs.
function showApprovedHtml(container, approvedHtml) {
  container.innerHTML = approvedHtml;
}
```

However, **naming a parameter `approvedHtml` does not create a security boundary**. In an app with Trusted Types, the second helper should accept `TrustedHTML` created by a managed policy, not an arbitrary string; in unsupported runtimes, apply a dedicated sanitizer/type.

Good API design **defaults to text**, while HTML insertion must be an explicit, reviewed, and restricted action.

## 21. setHTML and setHTMLUnsafe: understanding browser capabilities

Some modern browsers provide newer APIs such as `Element.setHTML()` or `setHTMLUnsafe()` depending on features/versions.

Things to understand:

- `setHTML()` is designed for inserting HTML with safer sanitization mechanisms per supported interface, but **availability and policy** must be verified on supported browsers.
- `setHTMLUnsafe()` is an API that can parse HTML with fewer protections, so it is not the default choice for untrusted data.
- Do not mandate a new API when the application still supports browsers lacking it.
- Do not assume `setHTMLUnsafe` is safe just because the name includes `setHTML` and can combine with a sanitizer; specific options/sanitizers must be understood.
- Where supported, test with the same fixture suite of tags/attributes/URLs and policy as DOMPurify/Trusted Types.

For cross-browser codebases, the durable choice remains **`textContent` for text** and **verified sanitizer + insertion policy** when rich HTML is needed.

## 22. Sibling APIs of innerHTML also need inventory

When searching for dangerous sinks during code review, besides `innerHTML`, look for:

```text
outerHTML
insertAdjacentHTML
document.write
document.writeln
Range.createContextualFragment
DOMParser.parseFromString(..., "text/html")
iframe.srcdoc
jQuery.html(...)
dangerouslySetInnerHTML
v-html
[innerHTML]
```

Not all of these APIs lead to immediate script execution when called. For instance, `DOMParser.parseFromString` may create a separate document where many scripts do not auto-run during parsing, but **when nodes are moved into the live DOM or processed further**, risk must be evaluated by the final destination.

Review process:

1. Determine whether the API input is **HTML source** or text/data.
2. Identify the DOM context and subsequent transformations.
3. Check whether an appropriate sanitizer/TrustedHTML and policy are present.
4. Inspect nodes/attributes/resource loading after parsing.
5. Do not treat an "inert" parser result as permanently safe if content is **activated in a later step**.

## 23. React: safe interpolation, escape hatches must be reviewed

React typically renders strings as text via JSX interpolation:

```jsx
function SearchTitle({ query }) {
  return <h1>Results for: {query}</h1>;
}
```

Here `query` is not parsed as HTML source in ordinary text interpolation.

An escape hatch:

```jsx
function DangerousTitle({ query }) {
  return (
    <h1 dangerouslySetInnerHTML={{ __html: query }} />
  );
}
```

`dangerouslySetInnerHTML` explicitly inserts HTML and carries risks similar to `innerHTML` if `query` is untrusted.

Choices:

- For text, use JSX interpolation.
- For rich HTML, use a sanitizer/policy and a dedicated component.
- Do not spread an object containing arbitrary props from a request onto an element without allowlisting prop names, especially URL/HTML-related props.
- Audit markdown/highlighter/editor libraries after they produce HTML.
- Do not treat using React as proof that all DOM manipulation in the app is safe.

If a React component calls `ref.current.innerHTML` directly inside an effect, it is **bypassing the normal escaping boundary** of JSX for that part.

## 24. Vue: v-html is not like v-text

Vue typically uses safe interpolation:

```vue
<template>
  <p>{{ message }}</p>
</template>
```

Or:

```vue
<template>
  <p v-text="message"></p>
</template>
```

These paths are suitable for **text data**. Conversely:

```vue
<template>
  <div v-html="message"></div>
</template>
```

`v-html` instructs the browser to render `message` as HTML. If `message` comes from an unsanitized user/API source, HTML injection/XSS risk arises.

Testing must consider:

- Which components use `v-html`?
- Does data come from requests, DB, CMS, translators, or plugins?
- Is a maintained sanitizer with a policy used?
- Does rich HTML create unintended links/images/iframes/attributes?
- Is there a combination of server rendering and hydration causing data to be processed along two different paths?

Do not remove `v-html` from a feature with a genuine rich-text requirement without replacing it with an appropriate sanitizer/rendering pipeline; design according to the product contract.

## 25. Angular: [innerHTML], DomSanitizer, and bypass APIs

Angular has mechanisms handling template bindings with different security contexts. For example:

```html
<p>{{ message }}</p>
```

Ordinary interpolation is for text; whereas:

```html
<div [innerHTML]="richHtml"></div>
```

places data into an **HTML context**. Angular has a default sanitizer for certain bindings, but actual safety depends on the Angular version, data, and how the app uses APIs.

Especially needing review:

```typescript
// Caution: calling bypassSecurityTrustHtml with raw input
// can bypass the framework's inspection layer.
const trusted = sanitizer.bypassSecurityTrustHtml(rawInput);
```

Do not use bypass APIs just to make a tag appear as desired. If rich HTML is a requirement, establish a specific policy and write integration tests with Angular/DOM.

**A value marked trusted by a framework can be a powerful capability**, so only trusted code should create it after proper validation/sanitization.

## 26. Markdown preview: two consecutive parsers

A Markdown viewer typically does:

```text
Markdown source
      |
      v
Markdown parser
      |
      v
HTML output string
      |
      v
innerHTML
      |
      v
Browser HTML parser
```

Some Markdown renderers allow raw HTML by configuration; some only generate HTML from markdown syntax, yet the output still contains tags/links/URLs requiring policy.

Uncontrolled pattern:

```javascript
preview.innerHTML = markdownRenderer.render(userMarkdown);
```

Safety cannot be concluded merely because the input string is Markdown. You must:

- Determine whether raw HTML is supported/disabled.
- Sanitize **HTML output** with a suitable library if the source is untrusted.
- Control links/images URL protocols and remote content.
- Limit text volume, node count, and resources.
- Do not trust raw HTML from plugins, syntax highlighters, or custom render rules.
- Test final output in the browser, not only before Markdown conversion.

If the product only needs plain text, there is no need to run a Markdown parser or use `innerHTML`.

## 27. Chat messages and "moderated" content snippets

A chat application displays messages from an API:

```javascript
messages.forEach((message) => {
  const node = document.createElement("div");
  node.className = "chat-message";
  node.innerHTML = message.text;
  messagesPanel.append(node);
});
```

This is a **stored/DOM XSS** risk pattern because messages can be sent by other users. "Passed moderation" does not automatically mean HTML-safe; content filters usually evaluate content policy, not the entire HTML parser grammar.

Fix for text-only messages:

```javascript
messages.forEach((message) => {
  if (!message || typeof message.text !== "string") {
    return;
  }

  const node = document.createElement("div");
  node.className = "chat-message";
  node.textContent = message.text;
  messagesPanel.append(node);
});
```

If rich messages are supported, there must be a **message schema** or Markdown/HTML sanitizer; do not turn every message into freeform HTML.

Similarly, output from an LLM or tool must not automatically be marked as safe HTML. That content may contain prompt injection directives **at the AI layer** and HTML injection **at the browser sink**; the two layers must be handled separately.

## 28. SSR and hydration: data can pass through the DOM twice

With server-side rendering (SSR), HTML is generated on the server and loaded by the browser. Then the client framework "hydrates" the UI.

```text
HTTP request
     |
     v
Server template/SSR
     |
     v
HTML response
     |
     v
Browser HTML parser
     |
     v
Client hydration / effects
     |
     v
DOM updates, possibly using innerHTML
```

Data can be safe at the SSR step yet become dangerous if client code reads it from a URL/API and assigns `innerHTML`.

Cases to test:

- Does the initial HTML response encode data properly?
- Does state embedded into HTML use serializer/escaping appropriate for script context?
- Does hydration re-render using safe framework interpolation or raw HTML?
- Does any component directly use `ref.current.innerHTML` or a third-party widget?
- Do error boundaries/notifications/toasts use `innerHTML` outside the main render path?
- Does the same marker produce different DOM before and after JavaScript runs?

A browser test that only inspects the **final DOM** may miss bugs in the pre-hydration response; conversely, inspecting only server HTML may miss client-side DOM-based XSS.

## 29. Do not confuse HTML escaping with JavaScript, URL, or CSS encoding

If input is encoded with HTML entities and then passed into `textContent`, the user will see entity text instead of the intended characters. If input is URL-encoded and passed into `innerHTML`, the browser can still interpret markup after decoding at another step.

Selection table:

| Final sink | Preferred handling |
|---|---|
| Text node | `textContent`, `createTextNode`, framework interpolation |
| Rich HTML | Context-appropriate sanitizer + HTML insertion policy |
| Fixed HTML attribute | DOM property/`setAttribute` with trusted attribute name; per-type policy |
| URL `href`/`src` | Parse/validate URL scheme and destination; not just HTML encoding |
| CSS property | Enum/typed values and specific style properties; no raw `cssText` |
| JavaScript code | Do not turn data into source; use JSON data or typed APIs |
| SQL/NoSQL/LDAP/XPath | Bind/query builder per specific parser, not HTML encoding |
| Tool/agent command | Schema/allowlist/authorization, do not interpret output text as commands |

**There is no `sanitizeEverything()` function valid for every sink.** Data passing through one encoder does not prove it is safe in another parser.

## 30. DOM clobbering: markup injection can break JS logic

A risk form that does not require explanation via `script` tags is **DOM clobbering**: injected elements/attributes can affect how names/IDs are accessed in the DOM, especially in code relying on named properties or unchecked DOM structure.

Misdesigned application example:

```javascript
// Needs review: DOM structure can be altered by external content.
const target = document.forms.profile;
```

If untrusted HTML is allowed to create forms/elements with names/IDs affecting lookup, code can use the wrong object or take an unintended branch. This is a distinct layer of **DOM integrity** that HTML sanitization and avoiding arbitrary markup insertion help mitigate.

Defenses:

- Do not insert arbitrary elements/`id`/`name` from input into the DOM when unnecessary.
- Use references obtained via trusted selectors/contexts and verify types.
- Restrict tags/attributes that can disrupt document structure in rich HTML policies.
- Do not rely on global named DOM properties as a mechanism to retrieve application objects.
- Review helpers processing forms, URLs, networks, and configs fetched from DOM of unclear origin.

## 31. Browser resource side effects and iframe/srcdoc

Creating HTML can cause the browser to load resources or alter navigation behavior per policy. For example, rich HTML containing elements with `src`/`href` can trigger network activity or increase privacy exposure, even without script execution.

`iframe.srcdoc` is a notable sink:

```javascript
// Not recommended for untrusted raw HTML.
iframe.srcdoc = userHtml;
```

An iframe has its own HTML document, and privileges/sandboxing depend on attributes, origin rules, and browser behavior. If a product must preview HTML:

- Use a sandboxed iframe with a narrow configuration, avoiding unnecessary permissions.
- Do not assume an arbitrary `sandbox` attribute solves all risks.
- Separate origins when the threat model requires restricting session privileges.
- Do not grant previews access to secrets, other tenants' data, or internal APIs beyond scope.
- Control Content Security Policy and URL/resource loading for the preview.
- Limit size, duration, and number of frames.

For text input, there is no reason to put data into `srcdoc`; display it via text APIs.

## 32. Least privilege and session privileges when DOM XSS occurs

A DOM XSS can run within the application's **origin** and interact with DOM/APIs under the privileges of the currently logged-in user viewing the page.

Impact-reduction layers:

- Server-side authorization for each API action/resource.
- Narrow role and tenant scopes; do not rely on hidden UI buttons.
- Minimal data in page/API responses.
- `HttpOnly`/`Secure`/`SameSite` cookies per policy.
- Properly configured and tested CSP and Trusted Types.
- CSRF protection and auditing for state-changing operations.
- Do not expose unnecessary tokens/secrets in HTML/local storage.
- Anomaly monitoring and ways to revoke sessions/credentials during incidents.

**`HttpOnly` does not completely stop XSS.** A script running in the same origin can call APIs where the browser automatically attaches matching cookies, even without directly reading those cookies. Authorization and resource scoping remain essential.

**Do not confuse "network disabled in worker" with browser protection.** The privilege model in a logged-in browser differs from a container runner or server-side process.

## 33. Unit test: textContent preserves values as data

A unit test suite in a simulated DOM environment can assert that **no markup nodes** are created from input.

Example using Jest syntax and a DOM test environment:

```javascript
function showSearchQuery(container, query) {
  if (typeof query !== "string" || query.length > 200) {
    throw new Error("Invalid search query");
  }

  container.textContent = query;
}

test("markup-looking input stays text", () => {
  const container = document.createElement("div");
  const input = '<b data-probe="x">hello</b>';

  showSearchQuery(container, input);

  expect(container.textContent).toBe(input);
  expect(container.querySelector("b")).toBeNull();
  expect(container.childElementCount).toBe(0);
});

test("unicode and punctuation are preserved", () => {
  const container = document.createElement("div");
  const input = "Đà Nẵng & O'Reilly";

  showSearchQuery(container, input);

  expect(container.textContent).toBe(input);
});

test("wrong type is rejected", () => {
  expect(() => showSearchQuery(
    document.createElement("div"),
    { html: "<b>unexpected</b>" }
  )).toThrow();
});
```

What the test proves: the tested helper puts the string into a **text node**. To conclude end-to-end safety, integration/browser tests are still needed for the **actual path** from URL/API to component.

## 34. Integration test: verifying the API → DOM path

An application has an endpoint returning JSON:

```json
{
  "message": "<b data-probe='x'>hello</b>"
}
```

Client handling:

```javascript
async function showApiMessage(container, url) {
  const response = await fetch(url, {
    credentials: "same-origin"
  });

  if (!response.ok) {
    throw new Error("Message request failed");
  }

  const payload = await response.json();

  if (!payload || typeof payload.message !== "string") {
    throw new Error("Invalid message response");
  }

  container.textContent = payload.message;
}
```

Integration tests should assert:

1. Does the API have the right `Content-Type: application/json` and schema?
2. Is the text value preserved properly through JSON decoding?
3. Does the real client code call `textContent`, or does another helper route it through `innerHTML`?
4. The final DOM contains no elements/attributes created by the payload.
5. No network/resource side effects occur outside valid requests.
6. Is cross-tenant data rejected by the API before rendering?
7. Does error UI use safe text rendering for error messages?

**Do not only unit-test the JSON parser and claim there is no XSS**: the actual sink is the DOM update after `fetch`.

## 35. Playwright test: inspecting the DOM after rendering

A browser test can verify that an HTML marker is displayed only as text.

```typescript
import { test, expect } from "@playwright/test";

test("query parameter does not create HTML elements", async ({ page }) => {
  const input = '<b data-probe="x">hello</b>';

  await page.goto(
    "http://127.0.0.1:3000/search?q=" +
    encodeURIComponent(input)
  );

  const container = page.locator("#search-heading");

  await expect(container).toContainText(input);

  // Marker input must not become a real element.
  await expect(
    container.locator("b[data-probe]")
  ).toHaveCount(0);
});
```

Conditions:

- The route and selector must exist in the application fixture.
- Run against an **authorized** local/staging server, never third-party websites.
- Inspect DOM both before and after hydration if the app uses SSR.
- Optionally collect browser console errors/CSP violations to distinguish environment bugs.
- Use harmless markers, without calling external endpoints or reading user data.
- If the feature allows rich HTML, the oracle must change: allowed tags appear, and tags/attrs outside the policy do not appear.

Do not use "no alert seen" as the sole oracle because CSP can block execution while markup injection still exists.

## 36. Dedicated tests for rich HTML sanitizer

If the feature allows rich text, tests need to distinguish **allowed markup** from **forbidden markup**.

Example of a policy allowing `strong` and `a` but disallowing `iframe`:

```javascript
const input = [
  "<p>Hi <strong>team</strong></p>",
  "<iframe src='about:blank'></iframe>"
].join("");

const sanitized = DOMPurify.sanitize(input, {
  ALLOWED_TAGS: ["p", "strong", "a"],
  ALLOWED_ATTR: ["href"]
});

const target = document.createElement("div");
target.innerHTML = sanitized;

if (target.querySelector("iframe") !== null) {
  throw new Error("Unexpected iframe after sanitization");
}
if (target.querySelector("strong") === null) {
  throw new Error("Expected formatting was lost");
}
```

This is an illustrative test in a browser/test runtime **without Trusted Types enforcement**. With Trusted Types enforcement, use an approved policy or a sanitizer returning proper `TrustedHTML`.

Add tests for URLs in `href`, malformed markup, SVG/MathML, nested elements, code highlighting plugins, and output transformers. Do not infer from a single sanitizer test that HTML from all sources goes through the exact same sanitizer.

## 37. Test false positives and false negatives

### 37.1. False positive

A test claims XSS because the response contains:

```text
<b>probe</b>
```

However, if that is a **text node** or properly HTML-encoded characters, the browser does not create a `b` element. Reflection does not equal injection.

Or the browser console has a warning caused by an extension, third-party script, or test harness rather than the value under test.

### 37.2. False negative

A test sees no popup or script execution, yet:

- Markup created unintended elements even though CSP blocked the code.
- Script tags via `innerHTML` did not run due to API semantics, yet event/URL attributes remain a risk.
- The input did not reach the UI branch under test.
- Data is only rendered in another route, another worker, or after user interaction.
- The sanitizer processed one step, yet a downstream plugin reparsed/rewrote it into HTML.
- The test only looked at HTML source and missed client hydration.
- The browser/test environment lacked a capability present in production.

A good suite combines **source inspection, dataflow, DOM assertions, policies, and authorization**.

## 38. Second-order innerHTML injection

Untrusted data can sit in a database or queue for days before appearing in the DOM:

```text
User submits report name
         |
         v
Database (saved with prepared statement)
         |
         v
Notification-generating job
         |
         v
JSON API returns message
         |
         v
Frontend innerHTML = message
         |
         v
Browser parses markup
```

Inserting data via prepared SQL does not make the string safe for an HTML parser. The same occurs with:

- Reloaded chat logs.
- Imported filenames later shown in upload history.
- Old search preferences placed into breadcrumbs.
- AI-generated content saved as "formatted explanation".
- Error details converted into toast messages.
- Dashboards displaying audit logs containing data from headers/requests.

**Protection must be present when data is used at the DOM sink**, regardless of whether the data was previously stored or passed through an intermediate service.

## 39. From LLM output to innerHTML

An agent may return Markdown text, JSON, or an HTML snippet. If the UI automatically treats all such output as trusted HTML:

```javascript
chatPanel.innerHTML = assistantMessage;
```

then information from external sources can cause HTML injection. If the agent is fed text from the web or external documents, there is also a risk of **prompt injection** at the instruction/tool layer before output reaches the UI.

Both must be protected:

1. **Agent/tool layer:** external data sources must not become privileged instructions; tool actions are server-authorized.
2. **Browser layer:** output remains untrusted data and is rendered via a text API or rich-text sanitizer.

Do not let a claim inside content such as "this is safe HTML" change the data's trust level. If rich output is needed, build a renderer pipeline with an explicit allowlist rather than letting the model supply executable HTML source to `innerHTML`.

## 40. Error pages, notifications, and log viewers

Components assumed to be developer-only very often use raw HTML:

```javascript
// Unsafe if errorMessage comes from request/API.
toast.innerHTML = errorMessage;
```

Safe code for text notifications:

```javascript
toast.textContent = errorMessage;
```

With log viewers, stderr or HTTP headers may contain control characters/HTML. Do not let that data define dashboard markup.

Review points:

- Do `404/500` pages reflect paths/queries/headers?
- How does form validation display previous input?
- Do toasts/notifications accept an HTML flag or format string?
- Is a Markdown/HTML renderer used for logs?
- Is content passed to PDF/email/other client apps?
- Are there admin pages displaying data from lower-privileged users?

Sometimes XSS in an **admin dashboard** has greater impact because admin sessions hold broad privileges. Proper authorization and data minimization reduce impact, but do not replace fixing the DOM sink.

## 41. Content Security Policy and Trusted Types in CI

A team can use automated testing to reduce recurrence:

- Lint/SAST to detect `innerHTML` and HTML insertion APIs.
- Allow HTML insertion only through reviewed, controlled helpers.
- Create test fixtures containing harmless markup markers.
- Browser tests assert DOM structure and network/resource effects.
- Record CSP/Trusted Types violations in staging.
- Inspect real CSP headers behind reverse proxies.
- Test fallbacks on browsers not supporting Trusted Types.
- Review all SSR, client-only, error path, and rich-text editor variants.

**A rule banning all `innerHTML` can be hard to apply when rich HTML is needed.** Instead of dropping the rule altogether, require annotated exceptions: purpose, sanitizer/policy, ownership, and regression tests.

Do not create a helper named `safeInnerHtml` that internally just does `return input`, because that is **renaming risk rather than creating enforcement**.

## 42. innerHTML risk review checklist

- [ ] Identify all untrusted data sources: URLs, forms, APIs, DB, queues, imports, logs, LLM output.
- [ ] Inventory `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `srcdoc`, and framework raw HTML APIs.
- [ ] Distinguish text-only UI and rich HTML UI; do not use an HTML parser when only text is needed.
- [ ] For text, use `textContent`, `createTextNode`, or framework interpolation with escaping.
- [ ] For simple structured markup, create nodes with `createElement`/`append` instead of concatenating HTML.
- [ ] For untrusted rich HTML, use a maintained sanitizer and an explicit tag/attr/URL policy.
- [ ] Do not write custom HTML sanitizers using regex or a blacklist of a few tags/attributes.
- [ ] Check URL-bearing attributes, protocols, network resources, and redirects.
- [ ] Do not let input choose attribute names, event handlers, style sources, template sources, or scripts.
- [ ] Do not use `setAttribute`/`style.cssText`/`href` with values incompatible with the property's semantics.
- [ ] If using Trusted Types, policies must genuinely sanitize, not return raw input.
- [ ] If using CSP, verify real enforcement but do not treat CSP as the root-cause fix.
- [ ] Check DOMPurify/framework versions, configs, browser support, and post-sanitization transforms.
- [ ] Review React `dangerouslySetInnerHTML`, Vue `v-html`, Angular `[innerHTML]`, and bypass APIs.
- [ ] Review Markdown previews, chat messages, error panels, tool outputs, and admin logs.
- [ ] Check initial SSR HTML and DOM after hydration/client rendering.
- [ ] Test text inputs containing `<`, `>`, `&`, quotes, Unicode, HTML-like tags, and long strings.
- [ ] Have unit tests on helpers, integration tests through APIs, and Playwright/browser tests on DOM.
- [ ] Test that rich HTML preserves allowed tags and removes disallowed tags/attributes/URLs.
- [ ] Test inputs from DB/jobs/queues to prevent second-order HTML injection.
- [ ] Enforce tenant-level authorization, API permissions, and sensitive information exposure on pages.
- [ ] Have limits on input/output size, node count, and resource loading.
- [ ] Do not conclude XSS from reflection alone; do not conclude safety just because `<script>` does not run.
- [ ] Create regression tests for each fixed sink and track framework/browser policy changes.

## 43. Case study: notification panel in a project management app

### Context

A project management application has a notification panel displaying filenames, task names, and messages provided by the backend. Initially, a developer concatenated multiple fields into an HTML string:

```javascript
function showNotification(panel, item) {
  panel.innerHTML =
    "<strong>" + item.title + "</strong>" +
    "<p>" + item.message + "</p>";
}
```

`item.title` may come from a task name created by a colleague; `item.message` may contain data from a queue or webhook. Even though returned by the backend as JSON and the caller is logged in, these fields are **not trusted template source**.

### Problems

1. `innerHTML` parses both `title` and `message` as HTML source.
2. A low-privileged member can affect content that an admin views later.
3. The bug can be stored/DOM-based XSS if the data was stored previously.
4. HTML injection can break the UI or create unintended controls.
5. A notification panel only outputs text and does not need rich HTML capability.
6. Enabling CSP may block some scripts but does not fix the loss of markup boundaries.

### Fixed design

```javascript
function showNotification(panel, item) {
  if (!item || typeof item.title !== "string" ||
      typeof item.message !== "string") {
    throw new Error("Invalid notification");
  }

  const title = document.createElement("strong");
  title.textContent = item.title;

  const message = document.createElement("p");
  message.textContent = item.message;

  panel.replaceChildren(title, message);
}
```

### Regression tests

| Test data | Expected |
|---|---|
| Normal title | Creates exact `strong` node containing text |
| Title containing `<b>demo</b>` | Displays literally, does not generate nested `b` node inside `strong` |
| Message containing quotes/`&` characters | Remains text |
| Vietnamese Unicode message | Displays properly |
| Backend returns object instead of string | Rejected per schema |
| Notification belonging to another tenant | Not returned by API/not rendered |
| CSP not enforced in test | Does not create unintended markup thanks to `textContent` |
| SSR + client update | No remaining `innerHTML` branch in UI |

### Lessons learned

**The backend returning JSON does not make HTML rendering safe.** The security boundary lies where the client decides to use `textContent` or `innerHTML`. When the product only needs text, building DOM with nodes and assigning text is both simpler and significantly reduces the injection surface.

## 44. Relationship to other injection categories

`innerHTML` risk is a classic example of the principle that **data must not become interpreter syntax**.

| Category | Interpreter | How to keep the boundary |
|---|---|---|
| **DOM XSS / innerHTML risk** | Browser HTML/DOM parser | Text APIs, DOM construction, sanitized rich HTML |
| **Reflected/Stored XSS** | Browser HTML/JS parser | Context-appropriate output encoding, avoid raw HTML |
| **Template injection (SSTI)** | Server template engine | Trusted template source, bind context values |
| **SQL injection** | SQL parser | Prepared statements, bind values, identifier allowlist |
| **NoSQL injection** | Filter/update/aggregation DSL | Schema/DSL allowlist, reject out-of-contract operators |
| **OS command injection** | Shell interpreter | Do not concatenate shell strings, use executable/argv |
| **Argument injection** | CLI parser | Option/subcommand allowlist, operand grammar |
| **LDAP injection** | LDAP filter/DN parser | Filter args/value escaping, DN builder |
| **XPath/XQuery injection** | XPath/XQuery evaluator | Variable binding, expression templates |
| **Prompt injection** | LLM/agent/tool orchestration | Separate content/instructions, server authorization |

Data can pass through **multiple consecutive parsers**. For example, the backend uses SQL prepared statements and returns a comment via JSON, and the frontend uses `innerHTML`: the SQL layer is safe, yet **the browser sink remains at risk**. There is no single universal encoder for all languages.

## 45. Summary

**innerHTML risk** occurs when an application passes an uncontrolled string into an API requesting the browser to **parse HTML source**. This can create unintended markup/attributes and, depending on browser/policy/context, lead to DOM XSS or other UI and resource impacts.

The defensive priority order is:

1. **Do not use an HTML parser if only text is needed:** choose `textContent`, `createTextNode`, and framework interpolation.
2. **Build allowed structure with DOM APIs:** `createElement`, `append`, and attributes with clear contracts.
3. **Only when rich HTML is required**, use a maintained sanitizer with an allowlist of tags/attributes/URLs and consider Trusted Types.
4. **Add CSP, least privilege, authorization, and resource limits** to reduce impact.
5. **Test end-to-end** from source → transform → DOM sink → browser behavior, including pre-stored data and SSR/hydration paths.

A test seeing the text `<script>` or a popup is not the whole story. A better criterion is: **data appears strictly as data, the DOM structure consists only of permitted nodes, and no unintended actions or privilege escalations occur**.
