# Event handler injection: preventing data from becoming event-handling code in JavaScript and the DOM

> **Chapter:** JavaScript and DOM  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Focus:** Event handler injection — when untrusted data is placed into HTML/JavaScript event-handling syntax, leading to XSS or unintended DOM behavior. The lesson focuses on separating code from data, using event listeners, safe DOM APIs, contextual output encoding, testing, and multi-layered defenses.

## Learning Objectives

After this lesson, you can:

1. Explain browser event handlers and distinguish **inline `on*` attributes**, DOM property handlers, and `addEventListener`.
2. Identify untrusted **sources** and **sinks** that cause strings to be interpreted as JavaScript: HTML parsing, `setAttribute("onclick", ...)`, `innerHTML`, or template sources.
3. Describe why HTML attribute escaping is **not JavaScript-source escaping** when an attribute holds code, and why to avoid that two-parser design.
4. Build safe components using **`createElement`, `textContent`, `value`, `dataset`, and `addEventListener`** with fixed callbacks authored by the application.
5. Apply event delegation with an **action allowlist**, type-safe `event.target` handling, and container boundary checks.
6. Recognize stored/DOM-based XSS, framework escape hatches, rich text/SVG, and points where data gets re-parsed into markup.
7. Understand the roles and limitations of **CSP, `script-src-attr`, Trusted Types, HTML sanitizers, validation, and authorization**.
8. Write unit/integration tests ensuring input cannot create `on*` attributes, listeners cannot be replaced with code, and no privilege escalation occurs.

## 1. What is an event handler in the browser?

An **Event** is an occurrence emitted by the browser or application code, such as a user clicking a button (`click`), typing input (`input`), submitting a form (`submit`), loading a resource (`load`), or encountering a load error (`error`).

An **Event handler** is the code reacting to that event. Browsers allow attaching handlers via several mechanisms. These mechanisms look similar in final effect yet **differ enormously in security when untrusted data is present**.

### 1.1. Inline HTML event-handler attributes

```html
<button onclick="showDetails()">View details</button>
```

Here `onclick` is an **HTML attribute containing JavaScript source**, not an ordinary data string. When matching the event and browser security policies, the attribute content is processed as code.

Related attribute examples:

- `onclick` — when clicking an element.
- `oninput` — when an input field's value changes.
- `onsubmit` — when submitting a form.
- `onfocus` or `onblur` — when focus state changes.
- `onload` or `onerror` — when resources succeed/fail to load on supported elements.

The list above is **not a complete blacklist**. Browsers, HTML/SVG namespaces, and element types support many different event handler attributes. Therefore, you cannot defend by filtering only a few strings like `onclick`/`onload`.

### 1.2. DOM event handler property

```js
const button = document.getElementById("details-button");

button.onclick = () => {
  showDetails();
};
```

Here the application **assigns a function defined by trusted code** to the DOM object's `onclick` property. No input string is passed to the JavaScript parser as source.

Do not confuse this with:

```js
// UNSAFE: puts user-controlled source code into an HTML attribute.
button.setAttribute("onclick", rawHandlerCode);
```

`setAttribute("onclick", ...)` manipulates an **event-handler content attribute**, which can make the string event-handling code. Conversely, `button.onclick = callbackFunction` provides a function object and does not parse a source code string. **Do not rely on `button.onclick = rawString` to attach handlers**: DOM property handlers are designed for callbacks, and assigning strings is neither safe nor reliable for registering handlers.

### 1.3. `addEventListener` — the preferred choice

```html
<button id="details-button" type="button">
  View details
</button>
```

```js
const button = document.getElementById("details-button");

button.addEventListener("click", () => {
  showDetails();
});
```

`addEventListener` attaches a **callback function** for a chosen event type; it does not require passing a JavaScript string snippet to the browser for compilation.

Advantages:

- Easy to keep JavaScript in released/reviewed files.
- Easy to manage multiple listeners, remove listeners, and configure capture/once/passive as needed.
- Compatible with strict CSP disallowing inline event-handler attributes.
- Eliminates source-code concatenation with request data.
- Easy to unit-test that users cannot alter which function is registered.

**Note:** using `addEventListener` prevents **event handler source injection**, not broken authorization logic. A callback can still be vulnerable if internally it passes data to `innerHTML`, `eval`, dangerous URLs, or an unauthorized backend API.

## 2. At which boundaries does event handler injection happen?

Event handler injection occurs when untrusted data is turned into **code inside an event handler** or controls the creation/registration of a handler outside policy. In web applications, it is usually a branch of **cross-site scripting (XSS)**.

### Example 1: Server concatenates username into `onclick` source

```js
// UNSAFE: rawName comes from request or database.
const html =
  '<button onclick="greet(\'' + rawName + '\')">' +
  'Greet user</button>';
```

The programmer intends to call `greet(name)`, yet `rawName` is placed straight into a **JavaScript string literal inside an HTML attribute**. Quotes and control characters can affect both:

1. **HTML attribute parsing** — determining where `onclick`'s value begins/ends.
2. **JavaScript parsing** — processing attribute content as source code.

Without accurately controlling each context, data can alter the actual handler evaluated. This mechanism differs from displaying a name inside a text node.

### Example 2: Dynamic HTML containing unintended events

```js
// UNSAFE: text from a comment is parsed as HTML.
commentsContainer.innerHTML = comment.body;
```

If `comment.body` contains markup with event-handler attributes, the browser can create DOM elements with unintended handlers. The app does not need to explicitly write `setAttribute("onclick", ...)`: parsing untrusted HTML itself is a path to creating event handlers.

**Do not assume** script tags inserted via `innerHTML` always auto-run. Even where mechanisms restrict execution of certain script elements inserted via `innerHTML`, XSS risk persists via event-handler attributes, URLs, and other DOM behaviors. Testing must examine **DOM and side effects**, not just `<script>` tags.

### Example 3: API directly setting attributes

```js
// UNSAFE if value can be controlled by client.
element.setAttribute("onmouseover", userDefinedAction);
```

Here the attribute name is an event handler attribute and its value can be treated by the browser as JavaScript source. An API named `setAttribute` sounds like a data operation, yet **the semantics of the attribute name decide whether the sink is safe**.

### Boundary diagram

```mermaid
flowchart TD
  A["Request, comment, URL, DB, webhook"] --> B["Untrusted data"]
  B --> C{"How UI is built"}
  C -->|Concatenate HTML/source| D["innerHTML / template / setAttribute on*"]
  D --> E["HTML parser creates event handler attribute"]
  E --> F["JavaScript event handler runs when event fires"]
  F --> G["DOM, API, state, session info"]
  C -->|DOM text + static listener| H["createElement + textContent"]
  H --> I["addEventListener(app-defined callback)"]
  I --> J["Check permissions and handle data as data"]
```

**Point to control:** input from users or external sources **must never become a snippet of handler code**.

## 3. Why is HTML-only escaping insufficient if JavaScript remains embedded in an attribute?

Consider the attribute:

```html
<button onclick="greet('VALUE')">Greet</button>
```

Here there are **two nested languages**:

- Outside is an **HTML attribute** quoted with double quotes.
- Inside is **JavaScript source** with a string literal quoted with single quotes.

An HTML attribute encoder might turn quotes into character references. Yet when the HTML parser reads the attribute, character references can be **decoded** back into characters meaningful to JavaScript before the handler source is parsed.

Therefore, **HTML escaping does not automatically create a safe JavaScript string literal**. Conversely, escaping only for JavaScript without handling quotes and HTML attribute boundaries still lets the HTML parser end the attribute prematurely before code is parsed.

### Design conclusion

To avoid hard-to-verify two-layer encoding, **never build dynamic inline handlers**. Place callbacks in static JavaScript and supply values via variables or DOM data attributes rendered as **data**.

```html
<button id="greet-button" type="button">
  Greet
</button>
<p id="greeting-output"></p>
```

```js
// name comes from JSON API or safely rendered data.
const name = state.displayName;

document.getElementById("greet-button")
  .addEventListener("click", () => {
    document.getElementById("greeting-output")
      .textContent = "Hello " + name;
  });
```

No input appears inside `onclick` or dynamically built JavaScript source strings.

**General principle of the Injection Prevention module:** avoid letting data be re-interpreted as sink syntax — just as SQL uses bind parameters, LDAP uses filter-proper escaping, XPath uses variable binding, shell uses separated executable/argv, and templates use named render contexts.

## 4. Distinguishing source, sink, and trigger condition

A bug can exist even when the event is not triggered in unit tests. Identify both the **data source** and **interpretation point**.

| Role | Example | Verification question |
|---|---|---|
| Network source | `location.search`, `location.hash`, request body | Can an external party alter the value? |
| Stored source | Comment, profile, CMS, DB record | Did data originate from a previous user? |
| Third-party source | Webhook, partner API, CSV import | Are we mistakenly trusting another service's data? |
| HTML parsing sink | `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write` | Can input create `on*` attributes? |
| Attribute sink | `setAttribute("onclick", value)` | Does the attribute name turn value into code? |
| Template sink | Concatenating raw input into HTML/template source | Which syntax will the browser/template engine parse? |
| JavaScript execution sink | `eval`, `new Function`, string `setTimeout` | Is text being compiled into code elsewhere? |
| Safe text sink | `textContent`, `createTextNode`, `value` | Is data preserved strictly as text/data? |
| Event registration | `addEventListener("click", callback)` | Is the callback app-defined or input-controlled? |

### 4.1. DOM-based, reflected, and stored XSS

- **Reflected XSS:** request data is echoed into an HTML response in a way that can create event handler code.
- **Stored XSS:** comments/profiles/documents are saved and later displayed to others via an HTML parsing sink.
- **DOM-based XSS:** client-side JavaScript reads a source like a URL fragment or JSON response and writes to a dangerous DOM sink.

All three can involve event handler attributes; classification follows the **input path**, not attribute names alone.

### 4.2. Events are merely a "trigger condition", not a barrier

A handler can be fired by click, focus, load/error, or code-dispatched events. Browsers can automatically emit certain events based on resource or DOM state. Hence claiming "the user has to click for anything to happen" is not a security control.

Also avoid building a blacklist of events that "auto-fire". Event surfaces vary across element types, SVG, and browser APIs. Instead of blocking selected event names, **prevent untrusted HTML from creating event-handler code**.

## 5. Preferred approach: build structured DOM and treat data as text

Suppose an app displays a comment list with author names and bodies.

### 5.1. Risky pattern

```js
function appendCommentUnsafe(container, comment) {
  // UNSAFE: both author and body are parsed as HTML.
  container.innerHTML +=
    '<article onclick="openProfile(\'' + comment.userId + '\')">' +
    '<h3>' + comment.authorName + '</h3>' +
    '<p>' + comment.body + '</p>' +
    '</article>';
}
```

This pattern has several independent flaws:

- `comment.userId` is inserted into `onclick` handler source.
- `authorName` and `body` are parsed as HTML.
- `innerHTML +=` can re-parse the entire prior subtree, losing listeners/state or causing unintended side effects.
- No authorization control for viewing profiles if `openProfile` relies on a self-declared ID.

### 5.2. Safer pattern with DOM APIs

```js
function appendComment(container, comment) {
  if (!comment ||
      typeof comment.userId !== "string" ||
      typeof comment.authorName !== "string" ||
      typeof comment.body !== "string") {
    throw new TypeError("Invalid comment data");
  }

  const article = document.createElement("article");
  article.className = "comment";

  const title = document.createElement("h3");
  title.textContent = comment.authorName;

  const body = document.createElement("p");
  body.textContent = comment.body;

  const button = document.createElement("button");
  button.type = "button";
  button.textContent = "View profile";

  // Callback source is defined by app; userId is data only.
  const userId = comment.userId;
  button.addEventListener("click", () => {
    openProfileById(userId);
  });

  article.append(title, body, button);
  container.append(article);
}
```

Protective properties:

1. `createElement` creates **elements with fixed names** from code, never parsing an external HTML string.
2. `textContent` turns text into text nodes without creating tags/attributes.
3. `addEventListener` receives a pre-written function, never turning `userId` into JavaScript source.
4. `button.type = "button"` avoids inadvertently acting as a form submit button.
5. `userId` must still pass ID validation and the profile endpoint must **enforce authorization** on requests.

**Never write** `document.createElement(req.body.tagName)` or `element.setAttribute(req.body.attributeName, req.body.value)` when tag/attribute names lack an allowlist. When clients control **DOM structure**, the data–syntax boundary can still be crossed elsewhere.

## 6. Registering listeners properly with dynamic state

A common scenario: the app lets users change a message while the page is running. No need to rebuild handler source each time the value changes.

```html
<input id="message-input" type="text">
<button id="preview-button" type="button">Preview</button>
<output id="preview-output"></output>
```

```js
const input = document.getElementById("message-input");
const button = document.getElementById("preview-button");
const output = document.getElementById("preview-output");

button.addEventListener("click", () => {
  const message = input.value;

  // No JavaScript source is generated from message.
  output.textContent = message;
});
```

### 6.1. `onclick = function` can also be safe

```js
button.onclick = function handlePreview() {
  output.textContent = input.value;
};
```

Assigning a function object as above is not injection. Still, `addEventListener` is generally preferred because it does not overwrite existing property handlers and supports managing multiple listeners.

### 6.2. Do not turn data into code via `Function`/`eval`

```js
// UNSAFE: turns user content into JavaScript.
button.addEventListener(
  "click",
  new Function(userSubmittedHandler)
);
```

This line remains vulnerable to code injection despite using `addEventListener` at the end. The danger is `new Function(userSubmittedHandler)` **compiling untrusted source** prior to registration.

If the product truly needs an "action builder", model actions as **enum + parameters** and dispatch through a controlled registry, never allowing users to write arbitrary JavaScript source.

### 6.3. Handling listener lifecycle

When a component is destroyed or updated repeatedly, listeners can be attached multiple times. This is primarily a logic/resource issue, yet can also trigger sensitive actions repeatedly.

```js
function bindPreview(button, input, output, signal) {
  button.addEventListener("click", () => {
    output.textContent = input.value;
  }, { signal });
}

const controller = new AbortController();
bindPreview(button, input, output, controller.signal);

// When component is destroyed:
controller.abort();
```

Another pattern attaches listeners once for components with clear lifecycles. Never use "rebuilding HTML via `innerHTML`" as a way to register fresh listeners; it increases HTML parsing surface and can lose event state.

## 7. Event delegation: one listener for many elements without inline `onclick`

For tables with hundreds of action buttons, an application can attach **one listener on the container** and rely on event bubbling to determine which button was pressed. This is *event delegation*.

### 7.1. Anti-pattern: generating per-row handlers via HTML strings

```js
// UNSAFE: orderId is concatenated into onclick source.
row.innerHTML =
  '<button onclick="approveOrder(\'' + orderId + '\')">' +
  'Approve</button>';
```

If `orderId` is client-controlled or comes from an external source, it becomes part of JavaScript inside the attribute.

### 7.2. Using data in `dataset` and a fixed callback

HTML can be safely server-rendered:

```html
<div id="orders">
  <button
    type="button"
    data-action="view"
    data-order-id="a73f4f85-7e5d-44c9-b2ab-7d38151ab486">
    View order
  </button>
  <button
    type="button"
    data-action="approve"
    data-order-id="a73f4f85-7e5d-44c9-b2ab-7d38151ab486">
    Approve order
  </button>
</div>
```

When creating dynamically, prefer DOM APIs:

```js
function makeOrderButton(action, orderId, label) {
  if (action !== "view" && action !== "approve") {
    throw new Error("Unsupported action");
  }

  const button = document.createElement("button");
  button.type = "button";
  button.dataset.action = action;
  button.dataset.orderId = orderId;
  button.textContent = label;
  return button;
}

const container = document.getElementById("orders");

container.addEventListener("click", (event) => {
  if (!(event.target instanceof Element)) return;

  const button = event.target.closest("button[data-action]");
  if (!(button instanceof HTMLButtonElement)) return;

  // Accept only buttons within the intended component region.
  if (!container.contains(button)) return;

  const action = button.dataset.action;
  const orderId = button.dataset.orderId;
  if (typeof orderId !== "string" || !isValidUuid(orderId)) {
    return;
  }

  switch (action) {
    case "view":
      viewOrder(orderId);
      break;
    case "approve":
      requestApproval(orderId);
      break;
    default:
      // Never dispatch arbitrary function names from dataset.
      break;
  }
});
```

`isValidUuid` is an app-provided validation function; the code focuses on event delegation structure. For sensitive operations, `requestApproval` must call an endpoint enforcing **identity, role, tenant, and order-level permissions**.

**Security invariant:** `data-action` is **data selecting between two code-defined branches**, not source code. `data-order-id` is a validated identifier, not authorization; knowing an ID does not prove permission to approve.

### 7.3. Common pitfalls of event delegation

- `event.target` can be a child element inside the button; use `closest` when appropriate rather than assuming the target is the button itself.
- The listener must verify the matched button **lies inside the expected container**. Otherwise it might act on a button elsewhere on the page.
- Data in `dataset` is strings and **can be edited by users in DevTools**. Never use `data-role="admin"` to grant server privileges.
- Never write `window[button.dataset.action](...)`, `eval(button.dataset.action)`, or `new Function(...)`; that turns an action string into a dynamic capability.
- If the button container is nested inside other components, consider bubbling/capturing and whether one click triggers multiple listeners; sensitive actions need idempotency and server-side checks.
- `event.isTrusted` is not an authorization mechanism; genuine user-triggered events can still carry modified data.

### 7.4. Cleaner registry as action count grows

```ts
type Action = "view" | "approve" | "archive";

const handlers: Record<Action, (id: string) => void> = {
  view: (id) => viewOrder(id),
  approve: (id) => requestApproval(id),
  archive: (id) => requestArchive(id),
};

function dispatch(action: unknown, id: unknown) {
  if (typeof id !== "string" || !isValidUuid(id)) {
    return;
  }
  if (action !== "view" &&
      action !== "approve" &&
      action !== "archive") {
    return;
  }
  handlers[action](id);
}
```

Selecting from a fixed registry is easier to review than dynamic lookups on `window`, service objects, or prototypes. However, the registry only controls **which action is invoked on the frontend**; the backend must still verify actual action permissions.

## 8. Passing data into HTML and `data-*` attributes properly

`dataset` is a mechanism for storing **data** in the DOM, yet if the server generates HTML strings containing `data-*` attributes, the HTML parser still requires context-proper escaping.

Example developer-written template:

```html
<button
  type="button"
  data-user-id="{{ user_id }}"
  id="profile-button">
  View profile
</button>
```

Here, `user_id` must be **encoded for a quoted HTML attribute value**, per the template engine's policy. Do not write:

```html
<!-- NOT RECOMMENDED: unquoted attribute value -->
<button data-user-id={{ user_id }}>View profile</button>
```

If client code creates elements, use DOM properties/`dataset` directly:

```js
const button = document.createElement("button");
button.type = "button";
button.dataset.userId = userId;
button.textContent = "View profile";
```

No need to build an HTML string; the browser stores `userId` as an **attribute value**, not JavaScript source.

### 8.1. Ban uncontrolled dynamic attribute names

Risky pattern:

```js
// UNSAFE: caller decides the attribute name as well.
element.setAttribute(request.attrName, request.attrValue);
```

If `request.attrName` can become an `on*` attribute or a special URL/HTML attribute, the application has handed **DOM structure** to an external source.

Replace with a registry:

```js
function updateProfileDisplay(element, raw) {
  if (!raw || typeof raw !== "object") {
    throw new TypeError("Expected profile data");
  }

  if (typeof raw.userId === "string") {
    element.dataset.userId = raw.userId;
  }
  if (typeof raw.title === "string") {
    element.title = raw.title;
  }
}
```

Both attributes are chosen by code; `userId`/`title` serve solely as data. IDs still need domain-schema validation, and titles should have length limits to prevent UI abuse.

### 8.2. Never put data into attributes with code semantics

Do not use:

```html
<button onclick="{{ user_value }}">...</button>
<a href="javascript:{{ user_value }}">...</a>
```

The fix is not finding a "safer way to concatenate strings" inside `onclick` or `javascript:`. Use fixed callbacks and event listeners. If navigating to a URL is required, use a URL parser, scheme/host allowlist, or server-built internal routes from IDs.

### 8.3. URL attributes are different sinks from event attributes

```js
link.setAttribute("href", urlFromApi);
```

This line does not directly create an event handler, yet the URL can affect navigation or execution depending on browser scheme/behavior. Use `new URL(value, location.origin)` to parse per purpose, requiring `http:`/`https:` or policy-valid internal routes, then assign the checked URL.

**Never use** a URL allowlist in place of permission checks: a valid internal path can still point to another tenant's resource.

## 9. Server-side templates: data binding does not permit generating inline handlers

In backend-rendered HTML applications, a common XSS path is **string concatenation** or **placing data into contexts containing JavaScript**.

### 9.1. Dangerous pattern in server-rendered templates

```html
<!-- NOT RECOMMENDED: untrusted variable enters JavaScript source. -->
<button onclick="showUser('{{ user_name }}')">
  Show
</button>
```

Even if the template engine automatically HTML-escapes `user_name`, **JavaScript handler context** requires different rules. HTML attribute entity decoding can restore characters before the JavaScript parser processes the source.

Preferred pattern:

```html
<button
  id="show-user"
  data-user-name="{{ user_name }}"
  type="button">
  Show
</button>
<p id="user-output"></p>
```

Static JS:

```js
const button = document.getElementById("show-user");
const output = document.getElementById("user-output");

button.addEventListener("click", () => {
  output.textContent = button.dataset.userName ?? "";
});
```

In the template, `user_name` is HTML-attribute-escaped. In JS, `dataset.userName` is used as a **string**, never passed back through a code compiler.

### 9.2. Event handler source inside `<script>` should also be avoided

Some code embeds data into JavaScript to register listeners:

```html
<script>
  button.addEventListener("click", () => {
    showUser("{{ user_name }}");
  });
</script>
```

Despite using `addEventListener`, `user_name` is still placed directly by the server into a **JavaScript source string**. That is **another context encoding risk**. `addEventListener` cannot save you if part of the **callback source** is built by concatenating data.

A better approach uses external JS + JSON API or an HTML-safe JSON data island, with a fixed callback reading the parsed value.

### 9.3. Watch out for `</script>` and the HTML parser

If the server embeds JSON inside `<script>`, data containing `</script>` can cause the **HTML parser** to close the tag before the JavaScript parser treats the contents as a string. Therefore **`JSON.stringify` alone is insufficient** for HTML script embedding: use an HTML-safe serializer (e.g., encoding `<` as `\u003c` in JSON source) or trusted framework helpers.

```html
<script id="initial-state" type="application/json">
  {{ initial_state | tojson }}
</script>
<script src="/static/page.js" defer></script>
```

This example uses **Jinja2 `tojson`** in the proper template context. `type="application/json"` does not execute as JavaScript, yet the HTML parser still must be protected from `</script>`; hence a proper serializer is needed. Static JS reads `textContent` and calls `JSON.parse`, never `eval`.

**Note:** `tojson` for HTML script blocks does not mean safe if placed inside a double-quoted HTML attribute; each sink must be checked individually.

## 10. DOM-based XSS via HTML parser and rich text

An application may let customers write HTML-formatted descriptions, Markdown, or content from a rich-text editor. Unlike display names, this requirement may genuinely permit **a set of HTML tags**.

### 10.1. Do not render arbitrary rich text as raw HTML

```js
// UNSAFE if content contains unprocessed markup.
preview.innerHTML = content;
```

If the HTML source contains `on*` attributes, dangerous URL schemes, or SVG/MathML with distinct semantics, unintended behaviors can appear in the DOM.

Crucially: **do not build custom sanitizers with regexes stripping a few `on...=` attributes**. HTML parsing has many variants of quoting, entities, casing, namespaces, and syntax; regex blacklists easily miss cases.

### 10.2. If only text is needed, use `textContent`

```js
preview.textContent = content;
```

This is the simplest approach, because text is not parsed into elements/attributes.

### 10.3. If rich HTML is required, use a maintained sanitizer

A dedicated sanitization library like DOMPurify can strip disallowed tags, attributes, and URL patterns when **configured, updated, and used properly**.

Illustrative example in a browser where the library is installed by the app:

```js
// Illustrates usage direction only: real policy must be verified.
const safeHtml = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "li", "a"],
  ALLOWED_ATTR: ["href", "title"]
});

preview.innerHTML = safeHtml;
```

Points to review:

- Does the library's tag/attribute/URL scheme policy match functionality?
- Does it block `on*` attributes and scripting behaviors?
- Does it allow SVG/MathML/iframe/style or custom tags? If unneeded, keep them disabled.
- Does any post-processing **modify/concatenate HTML after sanitizing**, breaking guarantees?
- Are there parsing differences across SSR, browser, iframe, or server-side DOM libraries?
- Was it tested with the real sanitizer version, browser, and HTML fragments?

**There is no HTML sanitizer valid for all sinks.** If content later enters JavaScript source, URLs, or a template engine, apply the new sink's protections. Better yet, never recompile rich text into code.

### 10.4. SVG and MathML are not "harmless HTML"

SVG/MathML have different parser/namespace semantics and interactive capabilities from ordinary HTML text. If the product does not need to embed that markup, do not allow it. If required, use professional sanitizer libraries/policies and test on supported browsers.

### 10.5. DOM clobbering and logic flaws from dynamic markup

When user-controlled HTML enters the DOM, users can create elements with `id`/`name` colliding with names used by code. Depending on how the app accesses globals or looks up elements, this can cause **DOM clobbering** or unintended logic changes.

Mitigate by not accepting raw HTML unnecessarily; when permitting rich content, restrict tags/attributes like `id`/`name` per policy; access DOM via explicit references/selectors, checking element types and container boundaries.

Never use **`window.someName`** derived from DOM elements or user-supplied attributes as a privileged object in the program.

## 11. Frameworks: data binding differs from "raw HTML" or inline event attributes

Modern frameworks support writing callbacks in application code and rendering data as text. This reduces the need to build `on*` attributes from strings, yet **escape hatches** still require review.

| Framework / model | Normal pattern | Watch out for |
|---|---|---|
| React JSX | `onClick={handleClick}` with function | `dangerouslySetInnerHTML`, URLs, and dynamic code; never build source strings. |
| Vue | `@click="handleClick"` in **developer-compiled** template | `v-html`, dynamic component/template compilers, data entering URL attributes. |
| Angular | `(click)="handleClick()"` in trusted template | `[innerHTML]`, `DomSanitizer.bypassSecurityTrustHtml`, direct DOM APIs. |
| Svelte | Event callbacks in developer-authored component source | `{@html ...}`, DOM sinks, and user-controlled URLs. |
| Vanilla JS | `addEventListener`, `textContent` | `innerHTML`, `setAttribute("on*", ...)`, `eval`, and string `setTimeout`. |

**Distinction:** `@click="handleClick"` in a **developer-authored Vue SFC** is part of a trusted compiled/built template; it does **not** mean the backend may take a Vue template string from a request and compile it at runtime with app privileges.

### React: pass data via props, never build HTML strings

```jsx
function ProfileButton({ userId, onView }) {
  return (
    <button type="button" onClick={() => onView(userId)}>
      View profile
    </button>
  );
}
```

`userId` is passed as data via props; callback code is fixed. If `onView` calls an API to read a profile, the backend must verify permissions on `userId`.

Never use `dangerouslySetInnerHTML` with unsanitized content. The API name itself warns, yet also review **wrapper libraries** or WYSIWYG editors that directly assign HTML.

### Vue: template compilation is only for trusted source

```vue
<template>
  <button @click="showProfile">View</button>
  <p>{{ displayName }}</p>
</template>
```

This template belongs to released code; `displayName` is data rendered via normal interpolation. If the app uses `v-html="userHtml"`, that is an HTML parsing sink needing proper sanitization/allowlisting.

In systems offering a "live template editor", never compile a user-authored template string with ordinary app privileges lacking a threat model/capability isolation.

### Angular: restrict escape hatches

`(click)="..."` inside a developer-owned component template differs from a user-created raw HTML `onclick` attribute. However, calling DOM APIs directly or misusing `DomSanitizer.bypassSecurityTrustHtml` can still remove framework guardrails.

**Never call "bypass security" on user HTML just to make UI render.** Only use when source/case is truly controlled, backed by explicit policy and security tests.

## 12. CSP: reducing execution of inline event handlers

**Content Security Policy (CSP)** helps browsers restrict sources allowed to execute scripts. In a design prioritizing external JS and `addEventListener`, CSP helps block unintended source execution paths if HTML injection still occurs.

### 12.1. Illustrative directional policy

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; script-src-attr 'none'; object-src 'none'; base-uri 'self'
```

Meaning of relevant parts:

- `script-src 'self'`: allows scripts only from policy-compliant sources, restricting inline scripts in many scenarios when no specific allowance exists.
- `script-src-attr 'none'`: in browsers supporting this directive, sets policy **disallowing inline event-handler attributes**, e.g., `onclick="..."`.
- `object-src 'none'`: restricts risky object-embedding mechanisms.
- `base-uri 'self'`: limits ability to alter the document's base URL.

This is a **policy-understanding example**, not a default config for every product. Test against scripts/workers/CDNs/hydration mechanisms in use and supported browsers. When browsers lack support for a directive, inspect fallback behavior and effectiveness of remaining directives.

### 12.2. Nonces do not "authorize" inline `onclick`

An inline script with a valid nonce is a different case from an HTML event-handler attribute. **Nonces for `<script>` do not automatically validate all inline event attributes**.

```html
<!-- Under strict CSP, this inline onclick should be blocked. -->
<button onclick="showDetails()">Details</button>
```

Migrate to:

```html
<button id="details-button" type="button">Details</button>
<script src="/static/details.js" defer></script>
```

```js
document.getElementById("details-button")
  .addEventListener("click", showDetails);
```

If a product needs inline scripts, nonces must be **strong, unpredictable, rotated per response**, and granted only to trusted scripts; never let input control nonce-bearing content. For inline event handlers, the solution is **removing them**, not enabling `'unsafe-inline'` as a quick fix.

Some CSP mechanisms like `'unsafe-hashes'` can allow hashed inline handlers, yet increase policy complexity and are **not preferred** for new code. Only use when supporting legacy code under strict review with a deprecation plan.

### 12.3. CSP is supplemental defense, not an input sanitizer

CSP does not guarantee:

- No HTML injection affecting UI or DOM clobbering.
- No calls to endpoints lacking authorization.
- That a CSP-allowed script will not misuse unauthorized data.
- Uniform support across all browsers.

Therefore, even with CSP, applications must keep HTML/JS sources trusted and handle data per context.

## 13. Trusted Types: controlling certain DOM injection sinks

**Trusted Types** is a browser mechanism helping constrain APIs at risk of accepting markup or script sources, limiting passing raw strings into protected sinks.

Policy direction:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html-policy
```

In supporting browsers and when enforced, sinks like `innerHTML` can require an appropriately typed trusted value instead of arbitrary strings.

### 13.1. Never create a policy that merely returns raw input

Unsafe idea:

```js
// NOT RECOMMENDED: policy returns uncontrolled raw HTML.
const policy = trustedTypes.createPolicy("app-html-policy", {
  createHTML: (value) => value,
});
```

If code creates `TrustedHTML` for any raw input, the mechanism's goal is defeated at the logic layer. A policy can combine a trusted sanitizer with explicit rules:

```js
// Illustrates implementation direction; review DOMPurify and policy config.
const policy = trustedTypes.createPolicy("app-html-policy", {
  createHTML: (value) => DOMPurify.sanitize(value, {
    ALLOWED_TAGS: ["p", "strong", "em", "ul", "li", "a"],
    ALLOWED_ATTR: ["href", "title"]
  }),
});

// Only for regions genuinely needing rich HTML.
richContentContainer.innerHTML =
  policy.createHTML(untrustedRichHtml);
```

Note that sanitizer libraries may have modes returning `TrustedHTML` directly depending on configuration and version. When integrating with a policy as above, **verify the return-value contract** to avoid invalid nesting/casting or weakening policy enforcement.

### 13.2. Trusted Types have limitations

- Not all browsers/sinks have identical support levels.
- Does not make `onclick` or client-chosen URLs business-valid.
- Does not replace validation, authorization, or sanitizing when rich HTML is genuinely required.
- Does not clean dangerous elements already present in the DOM.
- Does not fix code where developers deliberately write under-authorized callbacks.

If the system does not need raw HTML, **`textContent` is always simpler than `TrustedHTML`**. Use Trusted Types to strengthen control over unavoidable HTML parsing points, not as an excuse to add new parsing points.

## 14. Untrusted data can sit in the DOM long before use

One cause of **stored DOM XSS** is data processed across multiple steps:

```mermaid
flowchart LR
    A["User saves comment/profile"] --> B["Database"]
    B --> C["JSON API or SSR HTML"]
    C --> D["Frontend stores state"]
    D --> E{"DOM sink"}
    E -->|innerHTML| F["HTML parser creates element + on* attribute"]
    E -->|textContent| G["Text node without handler code"]
```

Suppose a comment saved yesterday contained only text. Today a new frontend version decides to render it via `innerHTML`. A string previously harmless in a JSON response suddenly becomes **HTML source**.

This illustrates **second-order injection**: data travels through databases, queues, caches, or files before being misinterpreted at a later sink.

### 14.1. Encode/sanitize at point of use

- For text: keep data as text, pass to `textContent` or template autoescape.
- For attributes: quote and encode per HTML attribute context.
- For URLs: verify scheme, host, and purpose; encode URL components.
- For rich HTML text: sanitize per policy at the proper boundary and ensure no subsequent step introduces dangerous markup.
- For JavaScript: avoid concatenating data into source; use JSON and fixed callbacks.

Never store an "HTML-escaped value" hoping to reuse it directly in `onclick`, SQL, or JavaScript. Each sink has distinct syntax; multi-layer flows can cause **double encoding** or **decoding back into source**.

### 14.2. Hydration and component rendering

In SSR + hydration applications, pieces of data may appear in:

- Initial HTML response.
- JSON state embedded in HTML.
- DOM after framework hydration.
- Client-side re-renders after receiving API responses.

Each step can change the actual sink. A value escaped properly during SSR yet assigned to `innerHTML` by a new client component still creates risk. Do not audit server templates alone while ignoring client code consuming data after hydration.

### 14.3. Data generated by AI or other tools must still be treated as data

A system might put outputs generated by AI, crawlers, or plugins into the UI. Even if content looks like a "suggested action" or valid markup, it must never define event handler source, JavaScript callbacks, or API access rights.

If the product model needs suggested action buttons, backend/frontend should convert **schema-bound action IDs** into UI via a registry, never rendering raw HTML/JavaScript returned by models or external services.

## 15. Event handler injection and authorization are two separate problems

A syntactically safe handler can still call an API lacking permission checks.

```js
approveButton.addEventListener("click", async () => {
  // ID read from DOM can still be altered by user or point to another object.
  const orderId = approveButton.dataset.orderId;
  await fetch("/api/orders/" + encodeURIComponent(orderId) + "/approve", {
    method: "POST",
    credentials: "same-origin"
  });
});
```

This snippet **has no JavaScript source injection** thanks to the fixed callback, yet if the order approval endpoint relies solely on the ID, **IDOR/BOLA or broken action authorization** can occur.

The server must check:

1. Is the sender **authenticated**?
2. Are they permitted to approve orders in that tenant?
3. Are they authorized for the **exact requested order ID**?
4. Does the order's current state permit approval?
5. Is CSRF protection appropriate for the session/cookie model?
6. Are auditing, idempotency, or duplicate-submit prevention needed?

Hiding a button via `display: none` or blocking `click` in the frontend **neither grants nor revokes backend privileges**. Users can still send requests using other tools.

### 15.1. Do not use `event.isTrusted` as a permission check

`event.isTrusted` helps distinguish some user-agent-dispatched events from script-dispatched events. Yet it does not prove resource access permissions or sender identity. Never use it to grant permissions, skip server verification, or approve financial/sensitive operations.

### 15.2. Avoid out-of-scope data modification via action IDs

If the frontend supports `data-action="delete"`, that action must still belong to a registry, the user must hold corresponding privileges, and the server must verify the exact requested resource. An action allowlist constrains **UI control flow**, not replacing object-level authorization.

## 16. Practical scenario: product review list

A review page currently uses:

```js
function renderReview(review) {
  return `
    <article class="review">
      <h3>${review.author}</h3>
      <p>${review.text}</p>
      <button onclick="openProfile('${review.authorId}')">
        View author
      </button>
    </article>
  `;
}

reviewsContainer.innerHTML =
  reviews.map(renderReview).join("");
```

Backticks in the example are developer-written JavaScript syntax, yet **untrusted data** sits inside the concatenated HTML string built from `review` objects coming from an API/database.

### 16.1. Risk assessment

- `review.author`/`review.text` are parsed as HTML, potentially creating unexpected tags/attributes.
- `review.authorId` is inserted into inline `onclick` JavaScript source.
- `innerHTML` turns the entire render output into an HTML parsing sink.
- `authorId` can be modified client-side or belong to another account; profile viewing rights are not guaranteed by the button's presence.

### 16.2. Redesign using DOM APIs

```js
function createReviewNode(review) {
  if (!review ||
      typeof review.author !== "string" ||
      typeof review.text !== "string" ||
      typeof review.authorId !== "string") {
    throw new TypeError("Invalid review");
  }

  const article = document.createElement("article");
  article.className = "review";

  const heading = document.createElement("h3");
  heading.textContent = review.author;

  const paragraph = document.createElement("p");
  paragraph.textContent = review.text;

  const button = document.createElement("button");
  button.type = "button";
  button.textContent = "View author";

  button.addEventListener("click", () => {
    // openProfileById must call an authorization-enforcing API.
    openProfileById(review.authorId);
  });

  article.append(heading, paragraph, button);
  return article;
}

function renderReviews(reviews) {
  if (!Array.isArray(reviews)) {
    throw new TypeError("Expected list of reviews");
  }

  const fragment = document.createDocumentFragment();

  for (const review of reviews) {
    fragment.append(createReviewNode(review));
  }

  reviewsContainer.replaceChildren(fragment);
}
```

**Key difference:** HTML/JS is not constructed from raw text; all elements and listeners are defined via structural APIs. `replaceChildren` swaps child nodes with a code-built fragment without parsing an HTML string from data.

### 16.3. Why is calling `escapeHtml(review.authorId)` alone insufficient?

If `authorId` remains inside `onclick="openProfile('...')"`, an HTML text/attribute encoder does not guarantee safety for **JavaScript source inside an attribute**. The real fix is **removing inline event handlers**, not merely changing quoting.

### 16.4. When review Markdown must be supported

If reviews support Markdown, an appropriate pipeline is:

1. Parse Markdown with a maintained library.
2. Sanitize generated HTML using a policy permitting only necessary tags/attributes/URLs.
3. Disallow event handler attributes and scripting capabilities.
4. Mount output into a controlled region, considering Trusted Types.
5. Never recompile into JavaScript/template source afterward.

If the need is only multiline plain text, display via `textContent` with CSS `white-space: pre-wrap` — simpler for both security and UX.

## 17. Event handler injection testing matrix

Testing aims not just at "was the string escaped?", but that **data cannot unlawfully alter program logic or DOM structure**.

| Group | Test value/condition | Security expectation |
|---|---|---|
| Normal text | Username `Mai` | Displays properly; fixed callback works. |
| Double quotes | Name with `"` | Does not unexpectedly close HTML attributes. |
| Single quotes | `O'Neil` | Does not alter JavaScript handler source. |
| Backticks | String containing backtick chars | Does not become JavaScript template literal source. |
| HTML delimiters | Data containing `<`, `>`, `&` | Text sink creates no new elements/attributes. |
| Markup containing `on*` | HTML-like data with `onerror`/`onclick` | Remains text or stripped by sanitizer per policy. |
| Event-like text | String `onload=...` | Does not become an event attribute. |
| SVG/MathML | Strings with foreign-namespace markup | Not parsed as active content when unneeded. |
| Unusual URL | Out-of-allowlist scheme/host | Not assigned to action links. |
| DOM attribute name | Client sends name `onmouseover` | Not used as dynamic attribute. |
| DOM event code | Client sends `handler` string | Does not enter `setAttribute("on*", ...)`/`Function`/`eval`. |
| Event delegation | `data-action` outside enum | Dispatches no functions outside registry. |
| Nested event target | Clicking `span` inside button | Finds exact button via `closest`, verifies container. |
| Event outside container | Event target belongs to another area | Not handled as component click. |
| DOM changes | Re-rendering list | No duplicate listeners or unintended HTML re-parsing. |
| Stored comment | Old comment with HTML-like text | No stored XSS when displayed today. |
| SSR/hydration | State with special chars | No client re-render into unsafe HTML sink. |
| Rich HTML | Content with out-of-allowlist tags/attributes | Sanitizer rejects, creates no handler code. |
| Trusted Types | Raw string to `innerHTML` on supporting browser | Blocked or routed through reviewed safe policy. |
| CSP | Disallowed inline handler | Blocked by CSP; external JS/static listeners still run. |
| Cross-tenant | User A knows B's ID | Cannot read or modify B's data. |
| Disabled/hidden button | DOM modified in DevTools | Server still denies unauthorized actions. |
| Side effects | Repeated/racing event triggers | Quotas, idempotency, state checks enforced. |
| Downstream output | Comment used in email/PDF/SQL | New sink's protections applied. |

### 17.1. Unit test: fixed callback, text preserved

With a DOM test environment like jsdom (if the project has matching dependencies), a pure component can be tested:

```js
function renderMessage(container, message, onClick) {
  if (typeof message !== "string") {
    throw new TypeError("Expected text");
  }

  const label = document.createElement("span");
  label.textContent = message;

  const button = document.createElement("button");
  button.type = "button";
  button.textContent = "View";
  button.addEventListener("click", onClick);

  container.replaceChildren(label, button);
}

const container = document.createElement("section");
let called = 0;

renderMessage(
  container,
  '<img src="missing.png" onerror="doSomething()">',
  () => { called += 1; }
);

// No img element created from data.
console.assert(container.querySelector("img") === null);

// Text is neither lost nor executed as markup.
console.assert(
  container.querySelector("span").textContent.includes("onerror")
);

container.querySelector("button").click();
console.assert(called === 1);
```

In the test, `doSomething()` is just a dummy callback name illustrating a **handler-shaped string**, with no real function provided to run it. The goal is observing zero `img` elements or event attributes created from data.

This unit test **does not replace** tests with real HTML parsers/browsers, CSP policies, Trusted Types, backend permissions, and server rendering.

### 17.2. Testing event attributes at the DOM boundary

In UI tests, you can inspect all elements inside a component after rendering:

```js
function assertNoInlineHandlers(root) {
  for (const element of [root, ...root.querySelectorAll("*")]) {
    for (const attr of element.attributes) {
      if (/^on[a-z]+$/i.test(attr.name)) {
        throw new Error("Unexpected inline event handler");
      }
    }
  }
}
```

This is a **supplemental check**, not a detector for every XSS:

- It inspects the DOM **only after rendering**; code may already have run or side effects occurred earlier.
- Some scripting behaviors do not live in `on*` attributes.
- Handlers properly registered via `addEventListener` exist in JS, which this check does not inspect.
- Browser, namespace, and casing rules must be checked in real environments.
- If UI has permitted legacy inline handlers, maintain a removal plan and test per policy zone rather than allowing arbitrary attributes.

### 17.3. Integration testing in browsers

1. Build fixtures with comments/usernames containing quotes, tag-like text, Unicode, and strings resembling `on*` attributes.
2. Render through **real HTTP APIs, SSR templates, and client hydration**.
3. Confirm DOM contains no elements/attributes generated unintentionally from text.
4. Exercise click/focus/input/load and relevant events inside the component, watching console, network, and side effects.
5. Inspect CSP violation reports and inline handler blocking in real browsers.
6. If using Trusted Types, test that no raw strings enter protected sinks.
7. Using two accounts/tenants, alter `data-order-id` in DevTools and send direct requests to prove backend authorization checks.
8. Ensure no secrets or personal data are logged/leaked in test logs; use synthetic data and run in authorized environments.

**What to observe?** No unexpected callbacks, no unauthorized network requests, no HTML elements from untrusted text, no out-of-scope data, and all backend actions authenticated/authorized.

## 18. Practice exercises and self-assessment questions

### Exercise A — Distinguish the APIs

Given the code snippets:

```js
// A
button.addEventListener("click", () => viewUser(userId));

// B
button.setAttribute("onclick", userAction);

// C
title.textContent = userName;

// D
title.innerHTML = userName;

// E
button.onclick = function () { viewUser(userId); };
```

**Identify** which snippets pass an untrusted string into a **code/HTML parsing sink**. Explain why.

**Hint:** B is an event-handler attribute created from input; D parses raw input as HTML. A and E register **application-authored function objects**, without parsing raw strings as handler source. C is a text sink. Even though A/E are safe in this respect, `viewUser` still must verify ID/permissions at the API, and `userId` must be validated.

### Exercise B — Fix the product list

The application has:

```js
productsList.innerHTML = products.map((p) => `
  <li>
    <span>${p.name}</span>
    <button onclick="addToCart('${p.id}')">Add</button>
  </li>
`).join("");
```

Requirements:

1. No inline `onclick`.
2. Do not parse `p.name` as HTML.
3. Never let the client decide which function name runs.
4. The "Add" button calls only server/app-defined code.
5. Backend must verify permissions/price/stock when adding to cart, never trusting `p.id` or quantity from frontend.

**Solution direction:** create `li`, `span`, `button` with DOM APIs, `span.textContent = p.name`, `button.addEventListener("click", () => addToCart(p.id))`, plus schema and business-logic checks on the cart endpoint.

### Exercise C — Event delegation with `data-action`

A team wants to support `view`, `approve`, and `delete` via `data-action`. They propose:

```js
window[event.target.dataset.action](
  event.target.dataset.itemId
);
```

**Question:** what is wrong with looking up functions by name on `window`? How should it be redesigned?

**Solution direction:** `data-action` can be edited in the client/DOM. Never look up arbitrary functions on global objects; use an enum/switch or fixed handler registry, validate item ID/role/tenant, and verify every sensitive action on the backend.

### Exercise D — CSP blocks an inline event handler

A legacy page has `onclick="submitForm()"` and a new CSP blocks inline handlers. A developer proposes adding `'unsafe-inline'` as a quick fix.

**Question:** what is the better solution? Does adding a nonce to `<script>` authorize `onclick`?

**Solution direction:** move logic into external JS/static callbacks via `addEventListener`, keep strict CSP, and test functionality. A script nonce does not automatically grant permission to event-handler attributes. A migration plan may be needed for legacy libraries, yet running inline code from external data must not be opened up.

## 19. Code review checklist

- [ ] Found all places creating **inline `on*` attributes** across HTML, server templates, DOM APIs, and framework escape hatches.
- [ ] Never concatenate client/DB/webhook/AI data into `onclick`, `onerror`, `onload`, or other handler sources.
- [ ] Never use `setAttribute("on*", rawValue)` with external sources; dynamic attribute names chosen only from a safe allowlist.
- [ ] Migrated handlers to `addEventListener` or callback properties accepting **app-defined function objects**.
- [ ] Never call `eval`/`Function`/string `setTimeout` to turn input into listeners.
- [ ] When building text UI, use `createElement`, `textContent`, `createTextNode`, or `value` instead of raw `innerHTML`.
- [ ] Never use `innerHTML +=` with untrusted comments/profiles/text.
- [ ] If using event delegation, check target type, container boundary, action allowlist, and ID validation.
- [ ] Never dispatch function names via `window[action]` or reflective/method lookups from client data.
- [ ] `data-*` attributes are **string data**, quoted/escaped properly for HTML context; never treat `dataset` as server privilege.
- [ ] Server-rendered templates never inject raw input into JS source inside attributes or inline `<script>`.
- [ ] If embedding JSON state in HTML, use an **HTML-safe JSON serializer**; `JSON.stringify` alone is insufficient for `</script>`.
- [ ] URLs in `href`/`src`/`action` have scheme/host/route policies and cannot unexpectedly become script schemes.
- [ ] For rich HTML, use a maintained sanitizer, tag/attribute/URL allowlist, and disable SVG/MathML when unneeded.
- [ ] Never call framework HTML sanitization bypass APIs on raw user content.
- [ ] CSP tested with `script-src` and `script-src-attr` where supported by browsers; never enable `'unsafe-inline'` as primary approach.
- [ ] Trusted Types (if supported) pair with real sanitizing policies, never returning raw input verbatim.
- [ ] No DB/session/secret or sensitive capability objects exposed straight into view/template state outside permissions.
- [ ] Backend actions enforce authentication, tenant/object authorization, appropriate CSRF protection, and business state.
- [ ] Stored data treated as untrusted **at current render time**; never reuse old escaping for a new sink.
- [ ] Tests cover DOM structure, event attributes, URLs, script execution, CSP, network side effects, and cross-tenant permissions.
- [ ] Data used subsequently in SQL, LDAP, shell, templates, or AI prompts continues to be protected **for that sink's context**.

## Remember

**Event handler injection happens when untrusted data becomes event-handling code in HTML/JavaScript or controls a handler outside policy.** Inline `on*` attributes are JavaScript source embedded inside HTML syntax, so generic HTML escaping alone cannot make this string-concatenation pattern trustworthy.

The preferred approach is **never generating inline event-handler code from data**: use `addEventListener` with fixed callbacks, construct elements via DOM APIs, and display strings via `textContent`. For multi-action lists, use `data-action` as a **value** checked in a registry/switch rather than an arbitrary function name. If rich HTML is genuinely required, sanitize per policy; layer CSP and Trusted Types to reduce risk.

Finally, **a syntactically safe event handler does not mean the action is authorized**. The backend must always check identity, tenant, object permissions, and business state. Testing must verify DOM structure, listeners, side effects, and the data–code boundary rather than merely checking whether the UI looks right.
