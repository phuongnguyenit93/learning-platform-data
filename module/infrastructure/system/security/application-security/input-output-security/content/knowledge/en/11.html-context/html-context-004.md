# Safe DOM APIs instead of innerHTML

This lesson belongs to the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** module, in the **HTML context** chapter. It focuses on replacing HTML string insertion operations with structured DOM APIs so untrusted data remains in text or attribute-value form. The goal is to reduce DOM-based XSS as well as stored/reflected XSS risks in client-side code, while identifying cases where rich HTML is required and sinks that still need separate controls.

`innerHTML` is a DOM injection sink: the browser parses the assigned string as markup and constructs new DOM nodes. If the string contains data controlled by a user or external service, that data can alter document structure or create elements/attributes with dangerous behavior. APIs such as `textContent`, `createElement`, `createTextNode`, `append`, and `replaceChildren` build the DOM node by node, ensuring text data is never parsed as HTML.

## 1. Why replace innerHTML?

An application may obtain content from query strings, URL fragments, forms, API responses, databases, local storage, messages, or file imports. Client code frequently uses that content to update the UI. If it updates the UI by concatenating strings and assigning to `innerHTML`, the browser becomes an interpreter for content the application does not control.

Unsafe example:

~~~js
const params = new URLSearchParams(location.search);
const name = params.get("name") || "";

document.querySelector("#greeting").innerHTML =
  "Hello, " + name;
~~~

Here, the `name` value is placed into an HTML string. The browser parses the result as markup. Purposefully crafted input can create unintended elements, trigger event handlers, or inject dangerous URLs into attributes. The fact that the value came from a query string, internal API, or database does not make this sink safe.

If the goal is simply to display a greeting, use a text node:

~~~js
const params = new URLSearchParams(location.search);
const name = params.get("name") || "";

document.querySelector("#greeting").textContent =
  "Hello, " + name;
~~~

The browser renders the string as text. Characters meaningful in HTML are not parsed into tags or attributes.

Risk is not limited to `innerHTML`. Sinks that must be audited include `outerHTML`, `insertAdjacentHTML`, `document.write`, `Range.createContextualFragment`, APIs that compile templates from strings, and libraries capable of parsing HTML. Renaming a function or passing data through an intermediate variable does not remove the risk if the string still reaches an HTML parser in the end.

## 2. Distinguish data sources and DOM sinks

When reviewing client code, trace the flow from source to sink. A source is where untrusted data enters; a sink is an API or property that the browser interprets in a specific context.

| Source | Examples | Sinks to watch |
|---|---|---|
| URL | Query string, path, fragment, redirect parameter. | `innerHTML`, URL navigation, `href`, `src`. |
| Browser storage | localStorage, sessionStorage, IndexedDB. | DOM HTML sinks, template compilers, URL properties. |
| Message | `postMessage`, BroadcastChannel, WebSocket. | DOM updates, event dispatch, template rendering. |
| API response | JSON field, GraphQL result, service response. | `innerHTML`, raw HTML components, URL/style properties. |
| Stored data | Comments, display names, descriptions, CMS content. | Server-rendered HTML, widgets, admin pages, email previews. |
| File/import | CSV, Markdown, HTML export, or file metadata. | Markdown renderers, rich-text editors, DOM parsers. |

A source may pass through multiple transformations: decoding, JSON parsing, Unicode normalization, string concatenation, Markdown rendering, caching, and state hydration. Identify which step turns data into markup or executable code. Validation can confirm type and length, but does not make a string safe to parse as HTML.

Inspection model:

1. Identify who can control the data.
2. Track the data across transformation layers.
3. Classify the sink by context: text, HTML, attribute, URL, JavaScript, or CSS.
4. Select the DOM API suited to the display goal.
5. Enforce authorization and business policies separately.
6. Test the resulting DOM in a browser.

## 3. Safe DOM APIs for text

### textContent

`textContent` reads or sets the text content of a node and its descendants. When setting a value, the browser replaces child content with text without parsing the string as HTML.

~~~js
const status = document.querySelector("#status");
status.textContent = apiResult.message;
~~~

This is the default choice when displaying plain content such as names, titles, notifications, descriptions, or user text. You do not need to manually replace `<`, `>`, quotes, or `&` before assigning to `textContent`. Pre-escaping manually can cause users to see unwanted escape sequences.

`textContent` can also be used to clear existing content:

~~~js
container.textContent = "";
~~~

However, keep in mind that `textContent` is a way to set text, not a content filter for every element type. Do not place untrusted data inside the content of a `script` or `style` element and assume it is safe; those elements carry special semantics once inserted into the document. Keep script and CSS code as static content controlled by the application.

### createTextNode

`document.createTextNode` explicitly creates a text node. This API is useful when combining multiple text segments with constructed nodes:

~~~js
const message = document.querySelector("#message");
const label = document.createElement("strong");

label.textContent = "Account:";
message.replaceChildren(
  label,
  document.createTextNode(" " + profile.displayName)
);
~~~

The display name is placed inside a text node. The browser does not interpret it as markup.

### append and replaceChildren

`append` accepts nodes or strings. Strings are appended as text nodes; nodes are appended as DOM nodes. `replaceChildren` replaces existing child nodes with the supplied nodes or strings. These are suitable choices when re-rendering lists or UI sections:

~~~js
const list = document.querySelector("#results");
const fragment = document.createDocumentFragment();

for (const item of results) {
  const row = document.createElement("li");
  row.textContent = item.title;
  fragment.append(row);
}

list.replaceChildren(fragment);
~~~

Each title becomes text inside an `li` element. There is no need to build a large HTML string and re-parse it.

`append` and `replaceChildren` do not make every node inherently safe. If an application creates a node with dangerous attributes, assigns an unvalidated URL, or inserts an element with execution semantics, behavior can still be dangerous. Safety comes from choosing the right node type, fixed attributes, and handling data according to its exact context.

## 4. Build structure with createElement

When structured markup is needed, create each element with `document.createElement` using fixed tag names decided by the application:

~~~js
function renderProfile(profile, target) {
  const card = document.createElement("article");
  const heading = document.createElement("h2");
  const description = document.createElement("p");

  card.classList.add("profile-card");
  heading.textContent = profile.displayName;
  description.textContent = profile.description;

  card.append(heading, description);
  target.replaceChildren(card);
}
~~~

In this example, tag names and classes are defined in code. Profile data is placed solely into text nodes. Do not take tag names or attribute names directly from input:

~~~js
// Unsafe: input dictates element structure.
const element = document.createElement(userProvidedTag);
~~~

If the product needs to let users select a component type, map the selection to a fixed list:

~~~js
const allowedTags = {
  paragraph: "p",
  heading: "h2",
  quote: "blockquote"
};

const tagName = allowedTags[item.kind] || "p";
const node = document.createElement(tagName);
node.textContent = item.text;
~~~

Data selects an option from an allowlist; it never becomes arbitrary HTML syntax.

### DocumentFragment

`document.createDocumentFragment` creates a temporary DOM container to assemble multiple nodes before attaching them to the document. Using fragments keeps code clean and can reduce DOM reflows:

~~~js
const fragment = document.createDocumentFragment();

for (const notification of notifications) {
  const item = document.createElement("li");
  item.textContent = notification.message;
  fragment.append(item);
}

document.querySelector("#notifications").replaceChildren(fragment);
~~~

A fragment is not a sanitizer. It is simply a way to organize nodes; if child nodes contain URL attributes or dangerous elements, those attributes still require separate policies.

## 5. Populate data into static DOM templates

You can keep static HTML structure inside an application-owned `template` element, then clone nodes and populate data via DOM APIs. This works well when the UI has a complex layout while data varies.

Static HTML:

~~~html
<template id="profile-template">
  <article class="profile-card">
    <h2 data-field="name"></h2>
    <p data-field="description"></p>
  </article>
</template>
~~~

JavaScript:

~~~js
function makeProfileCard(profile) {
  const template = document.querySelector("#profile-template");
  const fragment = template.content.cloneNode(true);

  fragment.querySelector('[data-field="name"]').textContent =
    profile.displayName;

  fragment.querySelector('[data-field="description"]').textContent =
    profile.description;

  return fragment;
}

profileList.replaceChildren(
  ...profiles.map(makeProfileCard)
);
~~~

The template source must be static HTML controlled by the application. Do not replace template content with user-supplied strings, do not compile templates from input, and do not use raw HTML placeholders for ordinary fields. If a template contains URL, style, or event handler attributes, check how those values are populated separately.

When using selectors to find nodes inside a template, selectors should also be application-defined constants. Do not concatenate untrusted data into CSS selectors. If forced to build a selector from a controlled ID, use a selector-specific escaping API and verify the matched node remains within the intended template scope.

## 6. HTML attributes: setAttribute is not always safe

`element.setAttribute(name, value)` updates a DOM attribute without parsing the whole string as markup. That is helpful, but safety depends on **the attribute name and the semantics of the value**.

Ordinary text attributes such as `title`, `aria-label`, or `data-*` can usually be set via DOM APIs using fixed attribute names:

~~~js
const button = document.createElement("button");
button.setAttribute("type", "button");
button.setAttribute("aria-label", profile.displayName);
button.textContent = "Open profile";
~~~

Do not let input determine the attribute name. Avoid creating event handler attributes such as `onclick`, `onerror`, or similar executable attributes. Do not put data into `srcdoc`. Do not use `setAttribute("style", userInput)` to accept arbitrary CSS.

| Attribute type | Examples | Control |
|---|---|---|
| Text/ARIA | `title`, `aria-label` | Fixed attribute name; assign value via DOM API. |
| Data attribute | `data-id`, `data-state` | Store data only; validate type/length and never treat values as code. |
| URL | `href`, `src`, `action`, `formaction` | Parse URL, check scheme/host/destination per policy before assigning. |
| Event handler | `onclick`, `onload`, `onerror` | Do not assign code strings; use `addEventListener` with static handlers. |
| Nested HTML content | `srcdoc` | Avoid with untrusted data; this creates another HTML document. |
| CSS | `style` | Do not accept arbitrary declarations; use an allowlist of classes or validated values per property. |

For instance, `setAttribute("href", rawValue)` does not guarantee the URL is safe. A URL with a disallowed scheme can still be assigned to the attribute. The DOM API prevents the string from being parsed as a new HTML snippet, but the URL handler still interprets the value according to URL rules.

## 7. URL attributes must be parsed and validated

Attributes like `href`, `src`, and `action` are URL sinks. Use a URL parser to break down the structure, validate scheme and host against policy, and only then assign the result to the node.

Example accepting only HTTPS URLs from an approved host list:

~~~js
const allowedHosts = new Set([
  "docs.example.test",
  "support.example.test"
]);

function approvedExternalUrl(rawValue) {
  let url;

  try {
    url = new URL(rawValue);
  } catch {
    return null;
  }

  if (url.protocol !== "https:") return null;
  if (!allowedHosts.has(url.hostname)) return null;
  if (url.username || url.password) return null;

  return url;
}

function renderLink(label, rawUrl) {
  const link = document.createElement("a");
  const safeUrl = approvedExternalUrl(rawUrl);

  link.textContent = label;

  if (safeUrl) {
    link.href = safeUrl.href;
    link.rel = "noopener noreferrer";
    link.target = "_blank";
  } else {
    link.removeAttribute("href");
    link.setAttribute("aria-disabled", "true");
  }

  return link;
}
~~~

The host list in the example is illustrative; the system needs a product-approved list. If a feature only needs internal links, prefer validating the origin and internal routes. When accepting absolute URLs, consider redirects, IDN hostnames, ports, URL credentials, and hostname comparison rules.

Do not use string checks like starting with `https://` as a substitute for a URL parser. Do not allow schemes like `javascript:` or out-of-policy schemes. Also do not assume a URL safe in one context is safe in every context: URLs in links, images, form actions, and server-side fetches carry different risks. If the backend fetches user-submitted URLs, separate SSRF controls are required.

## 8. Event handling: use addEventListener

Do not assign code strings to event attributes like `onclick`. Register static callbacks using `addEventListener`:

~~~js
const button = document.createElement("button");
button.type = "button";
button.textContent = "View details";

button.addEventListener("click", () => {
  openProfile(profile.id);
});
~~~

Handlers should invoke application logic with validated data and server-enforced authorization. Do not use `eval` or `Function` to turn data into callbacks. Do not read function names from input and invoke them dynamically without an allowlist.

For large lists, event delegation can reduce the number of listeners:

~~~js
list.addEventListener("click", (event) => {
  const button = event.target.closest("button[data-action]");

  if (!button || !list.contains(button)) return;

  const action = button.dataset.action;
  const itemId = button.dataset.itemId;

  if (action === "open") {
    openItem(itemId);
  }
});
~~~

Values in `dataset` are still data. Validate actions with an allowlist, validate IDs, and check permissions on the server when executing operations. `data-action` is not an authorization mechanism.

## 9. CSS and style: use classes or constrained values

Do not concatenate input strings into the `style` attribute or generate dynamic CSS rules. If a user selects a status, color, or display style, map the selection to a fixed class:

~~~js
const stateClasses = {
  success: "status-success",
  warning: "status-warning",
  error: "status-error"
};

function setStatusClass(node, requestedState) {
  node.classList.remove(
    "status-success",
    "status-warning",
    "status-error"
  );

  const className = stateClasses[requestedState];

  if (className) node.classList.add(className);
}
~~~

If a simple style value must be assigned, pick a fixed property and parse the value within a valid domain. For example, a width can be parsed as a number and clamped within an allowed range before assigning `style.width` with a fixed unit. Do not accept raw CSS strings or URLs from users.

`CSS.escape` only escapes a value for use inside a CSS selector. It is not a CSS sanitizer, does not validate declaration values, and does not replace an allowlist.

## 10. APIs that look like safe DOM APIs but still parse markup

Not every DOM API keeps strings as text. Several APIs are designed to parse HTML:

| API | Behavior | How to handle |
|---|---|---|
| `innerHTML` | Parses string as HTML and replaces child nodes. | Use node-creation APIs; if rich HTML is required, sanitize per policy. |
| `outerHTML` | Parses string to replace the element itself and its structure. | Avoid with untrusted data. |
| `insertAdjacentHTML` | Parses string as HTML at the specified position. | Use `insertAdjacentElement` or `insertAdjacentText` where appropriate. |
| `document.write` | Writes string into the document stream for the parser to process. | Remove from dynamic data rendering flows. |
| `Range.createContextualFragment` | Parses string in HTML context into a fragment. | Do not assume the fragment is sanitized. |
| `DOMParser.parseFromString(..., "text/html")` | Parses string into an HTML document. | A parser is not a sanitizer; do not insert results into the live DOM without controls. |

Be especially cautious with utility libraries offering functions named `renderHtml`, `html`, `unsafeHTML`, or helpers marking strings as safe. API names alone do not establish behavior. Check the documentation and determine whether the library parses HTML, creates event handlers, assigns URLs, or bypasses auto-escaping.

## 11. When rendering rich HTML is mandatory

Some products require rich text: editors, formatted descriptions, CMS content, or comments allowing lists and links. In these cases, plain text nodes cannot satisfy requirements. A dedicated pipeline is needed:

1. Define the exact subset of markup the product permits.
2. Use a dedicated, up-to-date HTML parser and sanitizer library.
3. Configure tag, attribute, and URL scheme allowlists; disable raw HTML or unnecessary plugins.
4. Do not write your own sanitizer using regexes.
5. Pass sanitizer output only into a controlled rich HTML sink.
6. Do not modify the string after sanitization in ways that could reintroduce dangerous markup.
7. Test all rendering paths, including widgets, admin pages, and previews.

Illustrative example with DOMPurify:

~~~js
const cleanHtml = DOMPurify.sanitize(untrustedRichText, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href"]
});

richTextContainer.innerHTML = cleanHtml;
~~~

This is an intentional exception for a rich text feature. The allowlist must be reviewed against product requirements; links still require an appropriate URL policy. Naming a variable `cleanHtml` does not by itself prove the string is safe. Only use the value after a trusted sanitizer has actually processed it under a proper configuration.

Where possible, use APIs returning nodes or `TrustedHTML` per the library's contract and integrate Trusted Types. Trusted Types help govern data flows into injection sinks, though the policy creating `TrustedHTML` must invoke a real sanitizer. A policy that blindly wraps arbitrary strings offers no meaningful protection.

## 12. DOM clobbering, IDs, and attribute names

When untrusted markup enters the DOM, elements with special `id` or `name` attributes can alter how legacy code accesses properties on `window` or forms. This phenomenon is commonly called DOM clobbering. Using DOM APIs to create nodes with fixed structure reduces the attack surface, but you must still avoid relying on global element-name lookups.

Principles to apply:

- Retrieve nodes via `getElementById`, `querySelector` with fixed selectors, or saved references; do not rely on `window.someName` since elements can shadow those names.
- Do not use user-supplied `name` or `id` values as global identifiers.
- If storing user IDs in the DOM, use `data-*` after validation and still access them via explicit node references.
- Do not use client-supplied field names to write onto special objects or APIs prone to prototype pollution.
- For forms, reference target elements explicitly rather than relying on dynamic properties by field name.

Safe DOM APIs address how nodes are constructed; they do not replace validation, identifier controls, or authorization.

## 13. Comprehensive example: rendering a comment list

Suppose an API returns a list of comments containing author name, body, and profile URL. The goal is to render them as a list without needing rich HTML.

~~~js
function approvedProfileUrl(rawUrl) {
  try {
    const url = new URL(rawUrl, window.location.origin);

    if (url.origin !== window.location.origin) return null;
    if (url.protocol !== "https:" && url.protocol !== "http:") return null;

    return url;
  } catch {
    return null;
  }
}

function renderComments(comments, target) {
  const fragment = document.createDocumentFragment();

  for (const comment of comments) {
    const item = document.createElement("li");
    const author = document.createElement("a");
    const body = document.createElement("p");

    author.textContent = comment.authorName;

    const profileUrl = approvedProfileUrl(comment.profileUrl);
    if (profileUrl) {
      author.href = profileUrl.href;
    } else {
      author.removeAttribute("href");
      author.setAttribute("aria-disabled", "true");
    }

    body.textContent = comment.body;

    item.append(author, body);
    fragment.append(item);
  }

  target.replaceChildren(fragment);
}
~~~

Fields from the API are treated as untrusted data. Author name and comment body are assigned to text nodes. The profile URL is parsed and restricted to the same origin before being assigned to the `href` attribute. Element structure and attribute names are dictated by the application.

If comments support HTML rich text, do not replace `body.textContent` with `body.innerHTML = comment.body`. Design a separate rich-text pipeline with a sanitizer, allowlist, and testing per the rich HTML section above.

## 14. Testing and auditing DOM sinks

Testing should verify the final DOM and browser behavior, not merely inspect strings before rendering.

### Tests for text nodes

- Supply strings containing less-than/greater-than signs, quotes, ampersands, and Unicode characters.
- Verify content displays verbatim according to policy.
- Verify no unexpected elements or attributes appear.
- Verify the node's `textContent` holds the expected value.

### Tests for attributes and URLs

- Use URLs with out-of-allowlist schemes, disallowed hostnames, or embedded credentials.
- Verify `href`, `src`, and `action` attributes are only assigned after the URL passes policy.
- Verify attribute names cannot be controlled by input.
- Verify no event handler attributes are created from data.

### Tests for events and templates

- Verify handlers are registered with static callbacks.
- Verify data is not compiled into template source.
- Audit raw HTML helpers and components that allow bypassing escaping.
- Verify DOM templates are static markup owned by the application.

### Tests for rich text

- Verify tags, attributes, and schemes outside the allowlist are stripped by the sanitizer.
- Test both previously stored content and newly submitted content.
- Test every place the same content is displayed: user pages, admin consoles, previews, and widgets.
- Verify no post-sanitization transformations reintroduce dangerous markup.

### Code audit

Search for APIs and properties that can act as sinks:

- `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`.
- `Range.createContextualFragment` and `DOMParser.parseFromString`.
- `eval`, `Function`, and string-accepting template compilers.
- `dangerouslySetInnerHTML`, `v-html`, `{@html}`, or framework equivalents.
- URL attributes like `href`, `src`, `action`, and attributes with special semantics like `srcdoc`.
- Event handler attributes and dynamic style/CSS assignments.

Search results are merely a list of points to inspect. A sink can be safe if the data is a trusted constant or has passed through a verified sanitizer; conversely, a custom wrapper can conceal an HTML sink. Trace backward from each sink to its source and inspect all transformations.

## 15. Defense in depth

Safe DOM APIs are the primary control for building UI, but they should be paired with appropriate defensive layers:

- **Output encoding:** server templates must auto-escape by context; API data rendered on the client must go into text nodes or controlled attributes.
- **Content Security Policy:** use nonces/hashes for legitimate scripts, restrict inline scripts and script sources; CSP helps reduce impact when XSS bugs remain.
- **Trusted Types:** can require values entering DOM injection sinks to pass through a defined policy.
- **Up-to-date sanitizer:** use only for rich HTML genuinely needed by the product.
- **Content type and origin:** serve user-uploaded content from a separate origin or as downloads where appropriate.
- **Server-side authorization:** a safely rendered UI can still disclose data if the API returns unauthorized fields.

CSP and Trusted Types do not turn `innerHTML` into a safe default API. Minimize the number of HTML sinks, control remaining sinks, and keep policies consistent between server and client.

## 16. Implementation checklist

- [ ] Untrusted data is displayed via `textContent`, `createTextNode`, or equivalent DOM APIs.
- [ ] Element structures are built with `createElement` using application-decided tag names.
- [ ] Lists are rendered with `DocumentFragment`, `append`, or `replaceChildren` where appropriate.
- [ ] Templates are kept static; data is populated only through controlled nodes and attributes.
- [ ] No input controls tag names, attribute names, or event handlers.
- [ ] URL attributes are parsed and checked for scheme/host/destination before assignment.
- [ ] CSS classes come from an allowlist; raw CSS declarations are not accepted from users.
- [ ] Events are registered using `addEventListener` with static callbacks.
- [ ] HTML-parsing sinks are eliminated or restricted to a sanitized rich-text pipeline.
- [ ] `DOMParser` and `createContextualFragment` are not mistaken for sanitizers.
- [ ] IDs/names are not used to create global references; DOM clobbering has been considered.
- [ ] Resulting DOM tests exist for text, URLs, attributes, events, and rich HTML.
- [ ] Sinks in frameworks, widgets, and third-party libraries have been audited.
- [ ] CSP, Trusted Types, output encoding, and authorization are applied as complementary layers.

## 17. Conclusion

When the goal is to display text or build structured UI, use Safe DOM APIs instead of concatenating HTML strings and assigning to `innerHTML`. `textContent`, `createTextNode`, `createElement`, `append`, `replaceChildren`, and `DocumentFragment` keep data in text or structured node form. URL attributes, CSS, event handlers, and template sources still require separate policies. If the product must support rich HTML, use a dedicated sanitizer with an allowlist and strict sink controls. Combining these practices with source-to-sink testing, CSP, Trusted Types, and authorization reduces XSS risk across the entire client rendering flow.
