# Keeping Attribute Names and Handlers Fixed

DOM APIs allow applications to create elements, set attributes, and register event handlers after a page has loaded. Untrusted data can be used as display values or business choices, but it should never dictate attribute names, event types, or handler code. An attribute name determines how the browser interprets a value: a value can be text, a URL, CSS, nested document content, or event code. If the name is client-controlled, data can be redirected into a sink with capabilities different from the application's intent.

Keeping attribute names and handlers fixed means application code determines DOM structure and behavior; input only supplies validated data for specific slots. Use `textContent`, typed DOM properties, `classList`, URL parsers, and `addEventListener` with static callbacks. When users are allowed to choose an action, map that choice through an allowlist to predefined functions; never interpret user-sent strings as attribute names or JavaScript code.

## Learning outcomes

After this lesson, you will be able to:

- Explain why attribute names and event handlers are part of DOM structure and behavior.
- Identify the risks of generating attribute names from input or assigning handlers as strings.
- Distinguish attributes containing text, URLs, CSS, nested HTML, and event handlers.
- Use DOM APIs with fixed attribute names and validate values according to the target sink.
- Register events with `addEventListener` and map actions through an allowlist.
- Prevent DOM clobbering via `id`/`name` and avoid mass assignment from untrusted metadata.
- Test to confirm input cannot create new attributes, replace handlers, or expand element behavior.

## 1. Attribute names determine how the browser interprets values

An HTML element can have multiple attributes:

~~~html
<a href="/help" title="Help" class="link">Open help</a>
~~~

Attribute names are not mere labels. They define the semantics of the value:

| Attribute category | Examples | How the browser uses it |
|---|---|---|
| Text/informational | `title`, `alt`, `aria-label` | Provides content or accessibility information |
| URL/resource | `href`, `src`, `action`, `formaction` | Navigates, loads resources, or submits forms |
| CSS | `style`, `class` | Applies CSS declarations or selects CSS rules |
| Event handler | `onclick`, `onerror`, `onload` | Registers inline event-handling code |
| Nested HTML content | `srcdoc` | Creates an HTML document inside an iframe |
| Identifier/association | `id`, `name`, `for` | Links elements, form controls, and DOM APIs |

The exact same string value can have vastly different impacts depending on the attribute name. For example, a string used as `title` is primarily presented as informational text; if placed into `href`, it becomes a navigation target; if placed into `style`, it is interpreted by the CSS parser; if placed into an `on...` attribute, it can become handler code.

Therefore, never let input decide the attribute name:

~~~javascript
// Unsafe: both attribute name and value are controlled by data
element.setAttribute(request.attributeName, request.attributeValue);
~~~

A value allowlist alone is insufficient if the attribute name can still be chosen by the client. A sender could select an attribute with semantics entirely different from the original feature.

## 2. Keep attribute names fixed in code

If a feature needs to display a user label, create the element and assign content using an API with text semantics:

~~~javascript
const label = document.createElement("span");
label.setAttribute("class", "profile-label");
label.textContent = profile.displayName;
container.appendChild(label);
~~~

In this example:

- The `span` element is chosen by the application.
- The `class` attribute name is a constant in code.
- The class value is an application-controlled token.
- `displayName` is assigned as text, not parsed as HTML.

Do not build templates by concatenating attribute names:

~~~javascript
// Unsafe: input can select an attribute with different semantics
const markup =
  '<div ' + request.attributeName + '="' + request.value + '"></div>';
container.innerHTML = markup;
~~~

Even if a template engine auto-escapes attribute values, escaping attribute names is not always supported or governed by the same rules. Attribute names should be hardcoded in templates or source code; only values should be passed through appropriate APIs.

### When multiple display types are needed

Do not let the client send attribute names. Accept a business selection such as `description`, `statusLabel`, or `externalLink`, then map it to an application-defined structure:

~~~javascript
const renderers = new Map([
  ["description", renderDescription],
  ["statusLabel", renderStatusLabel],
  ["externalLink", renderExternalLink]
]);

const renderer = renderers.get(request.displayMode);

if (!renderer) {
  throw new Error("Unsupported display mode");
}

renderer(container, validatedData);
~~~

Each renderer determines the specific elements, attributes, and sinks. `displayMode` only selects one of the published renderers; it cannot introduce new attribute names or code.

## 3. Event handlers must be fixed callbacks

HTML has event handler attributes like `onclick`, `onchange`, `onerror`, and `onload`. The values of these attributes are processed as inline JavaScript code. Never place user-controlled data into handler names or bodies.

Avoid patterns like the following:

~~~javascript
// Unsafe: event name and handler are constructed from input
element.setAttribute(request.eventName, request.handlerSource);

// Unsafe: concatenating on* property name from input
element["on" + request.eventName] = new Function(request.handlerSource);
~~~

These patterns turn data into part of the execution mechanism. Never use `eval`, `Function`, `setTimeout`, or `setInterval` with input strings as a substitute for callbacks.

### Use addEventListener with defined functions

Register event types and callbacks in application code:

~~~javascript
const saveButton = document.querySelector("#save-profile");

saveButton.addEventListener("click", handleSaveClick);

function handleSaveClick(event) {
  const button = event.currentTarget;
  submitProfileUpdate(button.dataset.profileId);
}
~~~

`click` and `handleSaveClick` are defined by the application. `profileId` is merely a parameter; the handler must validate its format, and the server must verify permissions on the profile before updating.

Do not place handler strings in attributes and do not load handler code from client-modifiable responses. `addEventListener` separates callbacks from data, enabling code reviews to clearly identify which behaviors are registered.

### Event delegation still requires fixed handlers

For lists with many dynamically generated buttons, a single listener can be registered on a parent element. `data-action` data only selects an action from a fixed map:

~~~javascript
const actionHandlers = new Map([
  ["open-details", handleOpenDetails],
  ["dismiss", handleDismiss]
]);

list.addEventListener("click", (event) => {
  if (!(event.target instanceof Element)) {
    return;
  }

  const button = event.target.closest("button[data-action]");

  if (!button || !list.contains(button)) {
    return;
  }

  const handler = actionHandlers.get(button.dataset.action);

  if (!handler) {
    return;
  }

  handler(button);
});
~~~

Here the event type is `click`; the callback listener is hardcoded; `data-action` is looked up only in a `Map`. A value absent from the map will not execute. Do not replace the `Map` with arbitrary lookups on object prototypes or by calling functions by string name.

If the handler performs an action that modifies data, the server-side API must still authenticate the actor, check authorization, validate resource state, and restrict modifiable fields. A valid `data-action` on the UI is not proof that the user is authorized to perform that action.

## 4. Values must still be validated per attribute

Fixed attribute names prevent input from choosing a different sink, but they do not automatically make every value safe. Values must be validated, canonicalized, or encoded according to the attribute's semantics.

| Attribute / sink | Handling approach |
|---|---|
| Text content | Prefer `textContent` or `createTextNode` |
| `title`, `alt`, `aria-label` | Assign via DOM API; check length and strip control characters if required by contract |
| `href`, `src`, `action`, `formaction` | Parse URL, verify scheme/host/origin and resource policy before assigning |
| `class` | Use `classList.add`/`remove`/`toggle` with allowlisted tokens |
| `style` | Prefer classes/design tokens; if dynamic values are needed, validate property and value grammar separately |
| `id`, `name` | Use application-generated names or validate against schema; avoid collisions and DOM clobbering |
| `srcdoc` | Do not assign untrusted HTML; if document content is required, enforce dedicated sandboxing and sanitization |
| `on...` | Never generate from input; use `addEventListener` with fixed callbacks |

### URL attributes

A URL value can be syntactically valid yet disallowed by policy. Before assigning `href` or `src`, parse with the `URL` API and verify scheme and destination:

~~~javascript
function setHelpLink(anchor, inputUrl) {
  const target = new URL(inputUrl, window.location.origin);

  if (
    target.protocol !== "https:" ||
    target.origin !== window.location.origin ||
    target.username !== "" ||
    target.password !== ""
  ) {
    throw new Error("URL is not allowed");
  }

  anchor.setAttribute("href", target.href);
}
~~~

This example allows only same-origin HTTPS. If the feature requires external hosts, use an explicit origin allowlist. For `src`, consider resource types, CSP, and loading policies. Never allow clients to choose `href` or `src` simply by supplying an attribute name.

### Classes and CSS

Use fixed class tokens:

~~~javascript
const statusClasses = new Map([
  ["pending", "status-pending"],
  ["approved", "status-approved"],
  ["rejected", "status-rejected"]
]);

const className = statusClasses.get(validatedStatus);

if (!className) {
  throw new Error("Unsupported status");
}

statusElement.classList.add(className);
~~~

Do not concatenate arbitrary class strings or use input as CSS declarations. If CSS custom properties must be set, property names should be fixed and values must pass through a parser/allowlist tailored to the exact value type.

### Boolean attributes

Boolean attributes such as `disabled`, `checked`, `selected`, `required`, and `multiple` are typically governed by the presence of the attribute rather than the string `"true"` or `"false"`.

Example:

~~~javascript
input.setAttribute("disabled", "false");
~~~

The element remains disabled because the attribute is present. Use boolean DOM properties or `toggleAttribute` with a validated boolean:

~~~javascript
input.disabled = isDisabled === true;
submitButton.toggleAttribute("disabled", !canSubmit);
~~~

Do not convert the string `"false"` to `true` simply because it is non-empty. Schemas should require actual booleans or convert according to an explicit contract.

## 5. Do not let data control arbitrary `id` and `name`

`id` and `name` attributes can affect element lookups, form control binding, and certain name-based element access mechanisms. DOM clobbering happens when an attacker-controlled element has a `name` or `id` colliding with a property/variable expected by application code, altering lookup results or references.

For example, code using global name access or relying on named properties can inadvertently receive a DOM element instead of the object the author intended. How to prevent this:

- Generate `id` values according to application-managed rules, avoiding sensitive names or collisions with internal APIs/variables.
- Do not use `window.someName` or `document` named properties to retrieve elements.
- Use `getElementById`, `querySelector` with fixed selectors, or keep direct DOM references.
- If IDs are derived from data, check uniqueness and use `CSS.escape` when placing them into CSS identifier positions.
- Do not let client data decide control `name` values if those names affect server-side binding or mass assignment.

Even when `id` and `name` are syntactically validated, the server must still validate form fields and never automatically map an entire request into a model.

## 6. Attribute names in templates and configuration

Some systems build interfaces from metadata, JSON form schemas, or CMS configurations. If metadata contains `attribute`, `event`, `handler`, or `property` fields, never render them directly into attribute names or handler code.

### Unsafe configuration pattern

~~~json
{
  "attributeName": "USER_CONTROLLED_NAME",
  "attributeValue": "USER_CONTROLLED_VALUE",
  "handler": "USER_CONTROLLED_CODE"
}
~~~

Do not use this object to create HTML attributes or compile handlers. Data originating from a database, CMS, or config service is not automatically trustworthy; it may have been entered by users or low-privilege accounts.

### Use constrained UI schemas

A safer schema describes only business intent:

~~~json
{
  "component": "statusLabel",
  "status": "approved",
  "label": "Approved"
}
~~~

The application has a fixed `statusLabel` component, maps `approved` to a predefined class, and renders `label` via a text node. The schema contains no attribute names, handler code, arbitrary selectors, or raw HTML.

If multiple components must be supported, use a static registry:

~~~javascript
const componentRegistry = new Map([
  ["statusLabel", renderStatusLabel],
  ["helpLink", renderHelpLink],
  ["actionButton", renderActionButton]
]);
~~~

The registry must be constructed from reviewed code. Do not load modules or functions by request-supplied names. When configurations are stored on the server, validate the schema on write and re-validate on read to handle stale or tampered data.

## 7. Use DOM APIs instead of HTML string concatenation

Create elements with `createElement`, assign values via appropriate properties or methods, and insert into the DOM with `append`/`appendChild`:

~~~javascript
const button = document.createElement("button");
button.type = "button";
button.classList.add("action-button");
button.textContent = "View details";
button.addEventListener("click", handleOpenDetails);

container.append(button);
~~~

This pattern keeps attribute names and event handlers inside application code. Displayed content is text. There is no need to concatenate HTML strings or use `innerHTML`.

When many elements are needed, static templates in the document can be cloned and populated field-by-field using DOM APIs. Templates must still have fixed structures; never interpolate attribute names or handlers from input into template strings.

### Do not use innerHTML for text data

`innerHTML` forces the browser to parse a string into markup. If user data is concatenated into that string, it can create new elements and attributes, including sinks with special behavior. Use `textContent` for text content. If the product needs rich HTML, use a maintained allowlist sanitizer and control all attributes, URL schemes, namespaces, and usage points.

An HTML sanitizer is not an excuse to let clients dictate handlers or attribute names in application code. Separate allowed structure from data and constrain output to the exact feature requirements.

## 8. Distinguish event names from event data

Event types like `click`, `change`, or `submit` are part of the application's structure. Do not take event types from requests and register them arbitrarily. If the UI needs multiple event types, register each required event with fixed code or use event delegation with a fixed listener.

Data accompanying an event can come from `dataset`, form values, or APIs. That data requires validation:

~~~javascript
function handleActionClick(event) {
  const button = event.target.closest("button[data-action]");

  if (!button) {
    return;
  }

  const action = button.dataset.action;

  if (action === "open-details") {
    openDetailsForValidatedId(button.dataset.recordId);
    return;
  }

  if (action === "dismiss") {
    dismissNotice(button.dataset.noticeId);
    return;
  }
}
~~~

In production code, use a `Map` or `switch` over a validated enum to keep the action set explicit. `recordId` and `noticeId` must still be parsed; the server enforces authorization. Never invoke `window[action]`, `object[action]`, or `eval(action)` to execute functions by data-supplied names.

### Handlers are not an authorization mechanism

A button shown only to admins or having `data-action="delete"` does not prove the actor is an admin or permitted to delete. Clients can edit the DOM and send requests directly. Endpoints must authenticate the session, check roles/policies, and verify permissions on the specific resource. For destructive or financial operations, re-authentication or step-up authentication may be required.

## 9. Attributes requiring special review

| Attribute | Why sensitive | Handling approach |
|---|---|---|
| `on*` | Can be an inline event handler | Never generate dynamically; use fixed callbacks |
| `href`, `src`, `action`, `formaction` | Navigates, loads resources, or submits data | Parse URL, check scheme/origin/host and policy |
| `srcdoc` | Interprets value as a nested HTML document | Avoid untrusted data; separate sandbox and sanitize if mandatory |
| `style` | Value interpreted by CSS parser | Use classes/tokens or property/value allowlists |
| `srcset` | Contains multiple URLs and descriptors with special grammar | Use appropriate API/serializer; avoid arbitrary string concatenation |
| `id`, `name` | Can affect DOM lookup, form binding, and clobbering | Application-managed names, uniqueness, and explicit DOM access |
| `form`, `formaction`, `target` | Can alter target form or navigation destination | Fixed values or allowlist enums |
| `data-*` | Usually data, but other code might use it as action/config | Fixed names; validate values before use |

This list is not exhaustive. When introducing new attributes, consult HTML/SVG specifications for their semantics and determine the sink the browser or framework will use. Never assume every attribute is harmless text.

## 10. CSP, Trusted Types, and sanitizers

Content Security Policy can block or restrict inline scripts and script sources. This reduces some execution paths when code accidentally creates inline handlers, but CSP should not be used to justify letting input dictate attribute names. The goal remains never creating `on*` attributes and never injecting code into the DOM.

Trusted Types on supported browsers can restrict certain sinks receiving HTML/scripts by requiring values to pass through a policy. Trusted Types do not validate attribute names or business actions; they add enforcement at sinks such as HTML injection.

An HTML sanitizer is appropriate when the product requires rich text, but it must be configured with tag/attribute allowlists and URL scheme checks. Never retain event handler attributes in allowed content. Whenever the sanitizer changes or is upgraded, re-run test suites and review sinks.

These measures serve as defense in depth. Attribute names and callbacks must remain fixed in code, and values must still be validated/encoded according to context.

## 11. Common mistakes and fixes

| Mistake | Why unsafe | Fix |
|---|---|---|
| `setAttribute(input.name, input.value)` | Input can select URL, CSS, event handler, or other attributes | Fixed attribute names; map through allowlist |
| Concatenating `on` with event name from input | Can create unintended handlers | Fixed event types and `addEventListener` |
| Assigning a string to `onclick` | Browser can interpret value as inline code | Static callbacks, no code strings |
| Using `new Function` or `eval` for handlers | Turns data into executable code | Map choices to predefined functions |
| Trusting `data-action` as permission to execute | Users can modify DOM and call APIs directly | Server authorization by actor/action/resource |
| HTML-escaping and allowing arbitrary attribute names | Attribute names are structure, not text values | Hardcode names in templates/source code |
| Using `innerHTML` for labels | Text strings become markup | `textContent` or rich-text sanitizer |
| Assigning `"false"` string to boolean attribute | Attribute remains present and can enable feature | Use boolean DOM property or `toggleAttribute` |
| Letting input control `id`/`name` | Can cause DOM clobbering or form binding confusion | Generate controlled names and access DOM explicitly |
| Letting CMS metadata dictate handlers | Stored data can still be untrusted | Static component registry and constrained schema |

## 12. Design and code review checklist

- [ ] Attribute names are hardcoded in templates or source code.
- [ ] Input is never used to call `setAttribute` with arbitrary names.
- [ ] `on*` names are never constructed from data or handlers assigned as strings.
- [ ] Event types and callbacks are explicitly registered via `addEventListener`.
- [ ] Action choices only map through a `Map`/enum allowlist to predefined functions.
- [ ] `data-*` attributes only carry values; field names are fixed and values are validated before use.
- [ ] Text content uses `textContent`/text nodes.
- [ ] URL attributes are parsed and checked for scheme and host/origin against policy.
- [ ] CSS uses classes/design tokens or property/value allowlists.
- [ ] Boolean attributes are controlled with actual booleans, not `"true"`/`"false"` strings.
- [ ] `srcdoc`, `innerHTML`, `style`, `srcset`, and sensitive sinks are reviewed separately.
- [ ] `id`/`name` are managed to prevent collisions and DOM clobbering.
- [ ] `eval`, `Function`, or function lookups by input-supplied name are not used.
- [ ] Server still checks authentication, authorization, tenant, and allowed fields.
- [ ] Tests verify input cannot create new attributes, inline handlers, or out-of-policy navigation behavior.

## Conclusion

Keeping attribute names and handlers fixed allows applications to control DOM structure and the behaviors the browser is permitted to execute. Attribute names, event types, and callbacks must originate from reviewed templates or source code; input should only supply values for the chosen sink and must be validated according to that sink's semantics. Use DOM APIs, `textContent`, `classList`, URL parsers, and `addEventListener`; map user choices through an allowlist; enforce authorization on the server. Never let data turn into attribute names, handlers, or executable code.
