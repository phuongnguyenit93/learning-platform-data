# Trusted Functions with addEventListener

JavaScript in the browser can react to user interactions such as clicking buttons, submitting forms, typing input, or selecting files. How an event handler is attached directly affects the boundary between program code and untrusted data. If an application builds JavaScript code from user-supplied strings, data can be interpreted as executable statements and lead to DOM-based XSS or unintended behavior.

A safe design pattern is to define the callback in application code and register it using `addEventListener`. In this lesson, a **trusted function** means a handler whose implementation is controlled and reviewed by the application; it describes the trust level of the code, not a special JavaScript type. Browsers do not provide a standard `TrustedFunction` type. Trusted Types is a separate mechanism for controlling certain DOM injection sinks, not a mechanism for granting privileges to callbacks.

The key point is that the handler function may be trusted, yet the data it receives from events, the DOM, forms, URLs, storage, or APIs is still untrusted data that requires validation. `addEventListener` registers a function without compiling a string into code; it does not automatically validate data, grant authorization, or prevent all XSS.

## 1. Register Callbacks Instead of Generating Code from Strings

`addEventListener(type, listener, options)` takes an event name and either a callback function or an object with a `handleEvent` method. The browser invokes the callback when the matching event occurs. Because the function is defined in source code, it can be reviewed, tested, reused, and lifecycle-managed.

```ts
const saveButton = document.querySelector<HTMLButtonElement>('#save');

function handleSaveClick(event: MouseEvent): void {
  event.preventDefault();
  saveDraft();
}

if (saveButton) {
  saveButton.addEventListener('click', handleSaveClick);
}
```

Here, `handleSaveClick` is a reference to an already-defined function. When the button is clicked, the browser calls that function. No string is interpreted as JavaScript source.

Avoid patterns that turn data into code:

```js
// Unsafe: string is used as handler code.
button.setAttribute('onclick', userSuppliedCode);

// Unsafe: compiling a string into a function.
const handler = new Function(userSuppliedCode);

// Unsafe: string handlers are interpreted as code by some timer APIs.
setTimeout(userSuppliedCode, 1000);
```

These APIs create a path from data to executable code. If the string can be influenced by a user, its content can break out of the original intent and execute within the application's origin. Use statically defined callbacks and pass data via parameters or closures.

### 1.1. Comparing Event Attachment Approaches

| Approach | Characteristics | Recommendation |
|---|---|---|
| `addEventListener('click', handler)` | Registers a reference to a callback function | Preferred; separates handler code from markup and supports multiple listeners |
| `element.onclick = handler` | Assigns a callback function to a property | Can be safe if the value is a trusted function, but later assignments overwrite earlier handlers |
| `onclick="..."` in HTML | Attribute content is processed as inline JavaScript code | Avoid; mixes data with code and complicates CSP |
| `setAttribute('onclick', string)` | Creates an inline event handler from a string | Avoid; do not use to pass user-controlled data or code |
| `new Function(string)` or `eval(string)` | Compiles/executes a string as code | Do not use for input data |

`addEventListener` does not make a callback automatically safe. A callback can still call `eval`, concatenate data into `innerHTML`, navigate to a dangerous URL, or send unauthorized requests. Audit both the implementation and the data flowing into sinks inside the function.

## 2. A Trusted Function Does Not Make Its Data Trusted

Callbacks commonly read data from `event.target`, `value` properties, `dataset`, `FormData`, query strings, `localStorage`, or API responses. These sources can be modified, forged, or controlled by untrusted content on the page.

For example, the function below is defined in application code yet remains unsafe:

```js
function showMessage(event) {
  const message = event.target.dataset.message;
  output.innerHTML = message;
}

button.addEventListener('click', showMessage);
```

The `data-message` value may originate from user-controlled content. Defining the callback in source code does not prevent malicious HTML strings from reaching `innerHTML`.

If the goal is to display plain text, use `textContent`:

```js
function showMessage(event) {
  const button = event.currentTarget;
  if (!(button instanceof HTMLButtonElement)) return;

  const message = button.dataset.message ?? '';
  output.textContent = message;
}

button.addEventListener('click', showMessage);
```

`textContent` creates a text node rather than parsing the string as HTML. If the product intentionally permits rich HTML, apply an allowlist HTML sanitizer before passing the result into an HTML fragment sink. Do not use `innerHTML` just to update a message or text label.

## 3. Reading Events Properly

A callback receives an event object provided by the browser. Understand its key properties:

- `event.target` is the element that triggered the event; during event bubbling, it may be a child element inside the control that the listener is observing.
- `event.currentTarget` is the element on which the currently executing listener was registered.
- `event.type` indicates the event type.
- `event.defaultPrevented` indicates whether default behavior was prevented.
- `event.isTrusted` indicates whether the event was generated by the browser or dispatched by script; it does not prove the user is authorized to perform the action.

Do not assume `event.target` is always the expected button or input. Verify types and DOM relationships before reading properties. With event delegation, use `closest()` carefully and confirm the matched element actually resides inside the expected container.

```ts
const list = document.querySelector<HTMLUListElement>('#actions');

function handleListClick(event: MouseEvent): void {
  if (!(event.target instanceof Element)) return;

  const actionButton = event.target.closest<HTMLButtonElement>('button[data-action]');
  if (!actionButton || !list?.contains(actionButton)) return;

  const action = actionButton.dataset.action;
  if (action !== 'open' && action !== 'archive') return;

  runAllowedAction(action);
}

list?.addEventListener('click', handleListClick);
```

This snippet accepts only two application-defined actions. Do not use `data-action` as an arbitrary function name, a method name on a global object, or a snippet to execute. Map validated values to fixed functions:

```ts
const actions = {
  open: () => openSelectedItem(),
  archive: () => archiveSelectedItem()
} as const;

function runAllowedAction(action: keyof typeof actions): void {
  actions[action]();
}
```

For sensitive operations, the server must still authenticate identity, check authorization on the resource, and verify current state. The occurrence of a click event or presence of an action in `dataset` is not proof of authorization.

## 4. Using Closures to Pass Data Safely

When a callback needs to be bound to a value, a closure can be used. A closure retains a reference to data in lexical scope without generating new source code.

```ts
function createRemoveHandler(itemId: string): EventListener {
  return function handleRemove(event: Event): void {
    event.preventDefault();
    requestRemove(itemId);
  };
}

const removeHandler = createRemoveHandler(validatedItemId);
removeButton.addEventListener('click', removeHandler);
```

`validatedItemId` still requires format validation and access control checks. The closure simply passes the value as data; it does not turn that value into trusted input. The server must verify that the user is allowed to delete that specific item.

Avoid constructing functions via string concatenation:

```js
// Do not use this approach.
const handler = new Function('id', `deleteItem('${userInput}')`);
```

If behavior selection is required, use a fixed set of callbacks or an allowlisted action map. Do not construct function names, property paths, or expressions from user-supplied strings.

## 5. Handling Forms in Callbacks

Form input is untrusted data even when the callback is written by the application. Client-side checks for type, presence, length, and value range can improve UX, but the server must repeat validation because requests can be sent directly without using the UI.

```ts
const form = document.querySelector<HTMLFormElement>('#profile-form');
const status = document.querySelector<HTMLElement>('#status');

async function handleProfileSubmit(event: SubmitEvent): Promise<void> {
  event.preventDefault();
  if (!form || !status) return;

  const formData = new FormData(form);
  const rawName = formData.get('displayName');
  if (typeof rawName !== 'string') {
    status.textContent = 'Invalid display name.';
    return;
  }

  const displayName = rawName.trim();
  if (displayName.length === 0 || displayName.length > 80) {
    status.textContent = 'Display name must be between 1 and 80 characters.';
    return;
  }

  try {
    const response = await fetch('/api/profile', {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ displayName })
    });

    if (!response.ok) {
      status.textContent = 'Unable to update profile.';
      return;
    }

    status.textContent = 'Profile updated.';
  } catch {
    status.textContent = 'Unable to connect to the server.';
  }
}

form?.addEventListener('submit', handleProfileSubmit);
```

This example uses `FormData` to read fields, checks types and bounds, and serializes with `JSON.stringify`. Status messages are assigned via `textContent` rather than reflecting HTML from inputs or responses. The `/api/profile` API must independently authenticate, authorize, validate schemas, and enforce CSRF/session protections suited to the application's authentication architecture. Browser validation is not a server security boundary.

Do not pass verbatim error messages from the server into `innerHTML`. If server-returned content must be displayed, validate the response schema and use a text sink; if the content is genuinely rich HTML, apply a policy-compliant sanitizer.

## 6. Event Delegation and Target Element Verification

Event delegation registers a single listener on a container to handle events from multiple child elements. This is useful for dynamically created lists, but the callback must verify the originating element and ensure the action is valid.

```ts
const menu = document.querySelector<HTMLElement>('#menu');

function handleMenuClick(event: MouseEvent): void {
  if (!(event.target instanceof Element)) return;

  const item = event.target.closest<HTMLElement>('[data-command]');
  if (!item || !menu?.contains(item)) return;

  const command = item.dataset.command;
  switch (command) {
    case 'refresh':
      refreshView();
      break;
    case 'help':
      showHelp();
      break;
    default:
      // Reject commands outside the allowlist.
      return;
  }
}

menu?.addEventListener('click', handleMenuClick);
```

Do not use arbitrary selectors or command names from user data to look up and invoke internal APIs. If elements can be injected by untrusted content, relying on `data-command` alone is insufficient; constrain the DOM region, permitted actions, and server-side authorization.

For components using Shadow DOM, `event.target` may be retargeted at shadow tree boundaries. If inspecting the event path is necessary, `composedPath()` can help, but only use nodes within the expected component boundary and do not treat nodes in the path as proof of trust. Do not allow untrusted content to render controls capable of triggering privileged actions.

## 7. Listener Lifecycle and Options

Listeners must be managed to prevent duplicate registrations, retain unnecessary references, or continue firing after a component is removed from the DOM.

```ts
const controller = new AbortController();

function handleRefresh(): void {
  refreshView();
}

refreshButton.addEventListener('click', handleRefresh, {
  signal: controller.signal
});

// When the component is destroyed or the listener is no longer needed:
controller.abort();
```

`AbortSignal` lets you remove listeners without keeping and passing callback references everywhere. Alternatively, call `removeEventListener` with the same event type, the exact same function reference, and matching `capture` value. Creating a new arrow function when removing will fail to detach the old listener because the two functions are distinct objects.

Commonly used options:

- `once: true`: Automatically detaches the listener after the first invocation. Useful for one-time actions, but not a server-side duplicate-request defense.
- `passive: true`: Signals that the listener will not call `preventDefault()` for the event; often useful with scroll/touch events to improve performance.
- `capture: true`: Registers during the capture phase instead of the bubble phase. Understand propagation order and do not rely on listener ordering as an authorization boundary.
- `signal`: Detaches the listener when the `AbortSignal` is aborted.

Do not rely on `once` or button disabling as transaction protection. Users or scripts can still send additional requests; the server needs idempotency, state checks, and concurrency controls where business logic demands them.

## 8. `event.isTrusted` Is Not an Authentication Mechanism

`event.isTrusted` distinguishes user-agent-generated events from events dispatched by scripts via APIs like `dispatchEvent`. It may be used for certain UI decisions or behavioral analytics, but never as proof that a user is logged in, authorized, or performed an intentional action.

An event with `isTrusted === true` can still be triggered on a page where the user was tricked into interacting, or arise from an action that does not prove authority over a resource. Conversely, automated tests and some legitimate integrations dispatch synthetic events with `isTrusted === false`. Do not allow or deny security actions solely on this flag.

Authorization must be determined from verified sessions/tokens and server-side policies. For state-changing operations, the server must verify permissions on the specific resource, enforce CSRF protections when using cookie authentication, and apply appropriate state/transaction controls.

## 9. Relationship to Trusted Types and DOM Sinks

Trusted Types is a browser mechanism that controls passing strings into risky sinks such as `innerHTML`, `outerHTML`, `document.write`, or specific script/URL sinks depending on type. Common types include `TrustedHTML`, `TrustedScript`, and `TrustedScriptURL`. They do not create a `TrustedFunction` type for `addEventListener` callbacks.

For example, a Trusted Types policy can invoke a sanitizer to produce `TrustedHTML`, and the application then passes that value to an HTML sink. This helps govern data flows into sinks, yet callbacks registered via `addEventListener` still must be safe and data still requires validation/authorization.

```js
const htmlPolicy = trustedTypes.createPolicy('app-rich-text', {
  createHTML(input) {
    return DOMPurify.sanitize(input, richTextPolicy);
  }
});

function renderRichText(untrustedHtml) {
  const safeHtml = htmlPolicy.createHTML(untrustedHtml);
  richTextContainer.innerHTML = safeHtml;
}

renderButton.addEventListener('click', () => {
  renderRichText(loadUntrustedArticleBody());
});
```

This is a conceptual example: CSP `require-trusted-types-for 'script'` and appropriate policies must be deployed in supporting browsers; policy creation must be protected so arbitrary policy creation is disallowed, and a maintained sanitizer must be used. Trusted Types does not replace a sanitizer and does not make input data trusted across all contexts.

## 10. Common Mistakes and Testing

| Mistake | Risk | Remediation |
|---|---|---|
| Creating handlers from input strings | JavaScript injection/XSS | Use callback functions defined in application code |
| Setting `onclick` via string or inline handler | Mixes data with code, complicates CSP | Use `addEventListener` with a function reference |
| Callback writes data to `innerHTML` | DOM-based XSS | Use `textContent` or a sanitizer for rich HTML |
| Trusting `event.target` has the expected type/value | Type confusion or handling the wrong element | Check types, `currentTarget`, containment, and allowlists |
| Invoking methods by names taken from `dataset` | Triggers unintended actions | Map actions to fixed callbacks |
| Using `isTrusted` for authorization decisions | Authorization bypass or integration failures | Authenticate and authorize on the server |
| Registering listeners repeatedly without cleanup | Duplicate invocations, resource leaks | Manage lifecycle with `AbortController` or `removeEventListener` |
| Validating only on the client | Forged requests bypass checks | Validate schemas and permissions on the server |

Testing callbacks and event flows should include:

1. Listeners only invoke callbacks defined in application code; there is no path executing strings from input.
2. Values containing HTML/script characters render as plain text when using text sinks.
3. Event targets that are child elements, outside the container, `null`, or unexpected node types are handled safely.
4. Unknown, empty, or DOM-tampered `data-action` values do not trigger unauthorized actions.
5. Synthetic events and browser events do not alter authentication/authorization decisions.
6. Listeners are registered once, detached at the right time, and do not fire duplicate actions across component mount/unmount cycles.
7. Forms with missing, wrong-type, oversized, control-character payloads and direct API requests are properly handled by server validation.
8. Error responses are not reflected into HTML sinks; response data is schema-validated and rendered safely.
9. Sensitive operations are still rejected by the server if the session is missing, CSRF is invalid, or the user lacks permissions on the resource.

## 11. Implementation Checklist

- [ ] Callbacks are defined in application code and registered via function reference.
- [ ] Handlers are never created via `eval`, `new Function`, string timers, or inline event handlers from data.
- [ ] Data read from events, the DOM, forms, URLs, storage, and APIs is still treated as untrusted.
- [ ] `textContent` is used for text; HTML sinks only receive output from an appropriate sanitizer.
- [ ] `event.target`, `currentTarget`, containment, and actions are validated against an allowlist.
- [ ] `event.isTrusted` is never used for authentication or authorization.
- [ ] Closures pass data only; all IDs and actions still require validation and authorization.
- [ ] Listeners have clear lifecycles; `AbortSignal`, `once`, and `removeEventListener` are used appropriately.
- [ ] The server performs authentication, authorization, request validation, and CSRF/idempotency protections per architecture.
- [ ] Trusted Types is treated strictly as sink control; policies creating `TrustedHTML` rely on a trustworthy sanitizer.
- [ ] Tests cover XSS, synthetic events, forged actions, lifecycle cleanup, and direct API requests.

`addEventListener` with application-defined callbacks separates executable code from data and avoids building event handlers from strings. However, a trusted callback does not make the data it reads trustworthy. Verify events and data, use safe DOM sinks, restrict actions with allowlists, and let the server decide identity, access permissions, and operation validity.
