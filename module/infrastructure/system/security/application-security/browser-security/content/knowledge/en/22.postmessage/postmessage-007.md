# Window Reference: Window References and Communication Boundaries Between Browsing Contexts

In the browser, JavaScript can hold references to the current window, a parent window, a window opened as a popup, or a document inside an iframe. These references are commonly used for navigation, checking window state, and exchanging data via `postMessage`.

However, holding a reference to a window does not equate to permission to read that window's entire document. The Same-Origin Policy (SOP) restricts which properties and operations a page can access when the target window is on a different origin. It is necessary to understand the type of reference the browser returns, its lifecycle across navigation, and how to combine it with origin checks when receiving messages.

This lesson focuses on `Window`, `WindowProxy`, the `parent`, `top`, `opener`, `frames`, and `contentWindow` properties, and the return value of `window.open()`. This forms the foundation for designing secure communication between parent pages, iframes, and popups.

## Learning Objectives

After this lesson, you can:

- Distinguish between a browsing context, a `Window` object, and a `WindowProxy`.
- Obtain references to the parent window, top window, iframes, and popups.
- Explain why cross-origin window references exist yet do not allow arbitrary DOM reading.
- Understand how a `WindowProxy` reference behaves when a document navigates.
- Use `event.source` combined with `event.origin` to verify the sender of `postMessage`.
- Prevent reverse tabnabbing with `noopener` and understand the role of COOP.
- Manage popup/iframe lifecycles, closed states, and navigation failures.
- Test same-origin, cross-origin, and opaque-origin cases.

## 1. Browsing Context, Window, and WindowProxy

### 1.1 What Is a Browsing Context?

A browsing context is a browser environment used to display a document. The main tab, a popup, and each iframe each have their own browsing context. A browsing context can navigate through multiple documents over its lifetime.

Example:

~~~text
Browser tab
  |
  +-- Application page (top-level browsing context)
        |
        +-- Document iframe (nested browsing context)
        |
        +-- Payment iframe (nested browsing context)

Popup opened from application page
  |
  +-- Report window (separate top-level browsing context)
~~~

Each browsing context has a window and a current document. When the browsing context navigates, the current document can be replaced by a new document.

### 1.2 Window Is the Page Environment Object

In JavaScript executing inside a document, `window` is the global object of that environment. It provides APIs such as `document`, `location`, `history`, `postMessage()`, and window events.

Example:

~~~js
console.log(window.document === document);
console.log(window.location.href);
~~~

`window` represents the current window environment from the perspective of the running document. However, when a page holds a reference to another window, the object it observes is typically a `WindowProxy`.

### 1.3 WindowProxy Is the Representation Layer for a Browsing Context

`WindowProxy` is the proxy object the browser uses to represent a browsing context. It forwards operations to the `Window` of the document currently displayed in that browsing context, subject to the platform's access rules.

Key points:

- A parent page can hold `iframe.contentWindow` to reference an iframe's browsing context.
- A page opening a popup can receive a `WindowProxy` reference from `window.open()` if the popup is created in a way that retains the opener relationship.
- When the document inside a browsing context navigates, the `WindowProxy` reference typically continues to represent that browsing context and points to the current document's `Window`.
- Access to the target window's properties remains subject to SOP and other isolation mechanisms.

Therefore, do not treat a `WindowProxy` reference as a fixed snapshot of a `Window` object or as direct access to the entire DOM.

## 2. Ways to Obtain a Window Reference

Browsers provide several properties and APIs to obtain references to different browsing contexts.

| API or Property | References | Common Use Case |
|---|---|---|
| `window` or `self` | Current window | Using APIs of the current environment |
| `window.parent` | Parent window of the current document | Iframe contacting the page containing it |
| `window.top` | Topmost top-level window | Detecting nested framing or requesting controlled navigation |
| `window.opener` | Window that opened the current popup | Popup communicating with the page that opened it |
| `window.frames` | Collection of child frames of the window | Iterating through child browsing contexts |
| `iframe.contentWindow` | Window of a specific iframe | Parent page communicating with an identified iframe |
| `window.open()` | Opened window if relationship is retained | Opener page launching a popup and storing its reference |

### 2.1 window, self, and globalThis

In the browser `Window` environment, `window` and `self` usually refer to the same window environment. `globalThis` is the standard JavaScript way to access the global object and also points to the page environment's global object.

~~~js
console.log(window === self);
console.log(self === globalThis);
~~~

In code shared between browsers and other environments, `globalThis` helps avoid assuming the environment is always a `Window`. However, to interact with browsing contexts, properties such as `parent`, `top`, and `opener` belong to the `Window` API.

### 2.2 window.parent and window.top

`window.parent` returns the parent window of the current document. If the document is not inside an iframe, `parent` is the current window itself.

`window.top` returns the top-level window in the browsing context tree. An iframe nested inside another iframe can still reference the top-level context via `top`, though accessing its data remains governed by SOP.

Example:

~~~js
const isEmbedded = window.self !== window.top;

if (isEmbedded) {
  console.log("Document is running inside a frame");
}
~~~

This comparison can indicate whether a document is inside a frame in normal cases. It does not authenticate the parent page's identity and is not a clickjacking defense. To prevent other websites from embedding a page, use CSP `frame-ancestors` or `X-Frame-Options` appropriately.

Do not read data from `parent.document` or `top.document` without confirming origin relationship and access permissions. When cross-origin, DOM reading is blocked by SOP.

### 2.3 window.opener

`window.opener` is a reference to the window that opened the current window via an operation such as `window.open()` or a link with an appropriate target.

Simple example:

~~~js
// Parent page
const reportWindow = window.open(
  "https://reports.example.test/view",
  "report-window"
);
~~~

Inside the popup:

~~~js
if (window.opener) {
  console.log("Popup was opened from another window");
}
~~~

`opener` can be `null` if the popup was opened with `noopener`, if the opener relationship was severed by isolation policies, or if no window opened it. Never assume a popup always has an opener.

### 2.4 iframe.contentWindow

The parent page can obtain a reference to a specific iframe's browsing context:

~~~html
<iframe
  id="help-frame"
  src="https://help.example.test/embed"
  title="Help">
</iframe>
~~~

~~~js
const frame = document.querySelector("#help-frame");
const childWindow = frame.contentWindow;
~~~

`contentWindow` returns the `WindowProxy` of the iframe's browsing context. This reference is useful when sending `postMessage` or verifying that `event.source` came from the right iframe.

It does not grant permission to read `frame.contentWindow.document`. If the iframe is cross-origin or sandboxed into an opaque origin, DOM access may be blocked by SOP.

### 2.5 window.frames and Frame Indices

`window.frames` provides the collection of child browsing contexts of a window. Frames can be accessed by index or name in some cases:

~~~js
const firstFrame = window.frames[0];
console.log(window.frames.length);
~~~

In real applications, prefer querying the iframe element by selector and taking `contentWindow` rather than relying on frame order. Order can change as the UI adds, removes, or reorders iframes.

Frame names are also not a security identity. A page can change its frame structure or navigate a browsing context; check origin and source when receiving messages.

## 3. Window Reference Does Not Mean DOM Access Permission

### 3.1 Same-Origin Policy Restricts Cross-Origin Operations

Suppose the parent page is at:

`https://app.example.test`

and the iframe is at:

`https://docs.example.test`

The two URLs have different hostnames and therefore different origins. The parent page can hold `iframe.contentWindow`, but cannot arbitrarily read it:

~~~js
const frame = document.querySelector("#docs-frame");

// Window reference can be obtained.
const childWindow = frame.contentWindow;

// Reading cross-origin DOM will be blocked by SOP.
console.log(childWindow.document.body.textContent);
~~~

The DOM read operation can throw a `SecurityError`. This is browser protection behavior, not a JavaScript syntax error.

### 3.2 Some Cross-Origin Operations Are Permitted

Browsers allow a limited set of operations between cross-origin `WindowProxy` objects. Key examples:

- Sending messages with `postMessage()`.
- Checking certain states such as `closed`.
- Calling certain window operations such as `focus()` or `blur()` within browser limits.
- Closing the window with `close()` when conditions permit.
- Navigating certain windows by assigning to `location`, subject to separate protection rules.

Do not rely on this list as an exhaustive contract for every browser and every type of browsing context. Specific access rights are defined by the web platform and can vary by sandbox, COOP, and window state.

### 3.3 location Is a Special Case

For a cross-origin window, a page may be allowed to navigate it by assigning `location` in certain contexts:

~~~js
childWindow.location = "https://app.example.test/next";
~~~

However, reading the current URL of a cross-origin window is usually blocked:

~~~js
console.log(childWindow.location.href); // May throw SecurityError
~~~

This is why SOP should not be oversimplified as "nothing can be done with a cross-origin window." The browser allows certain intentional actions while restricting data reads.

Navigating a cross-origin window can also have security implications. Do not let untrusted data dictate the navigation URL of a popup or parent page.

## 4. How WindowProxy Persists Across Navigation

A browsing context can load many documents over its lifetime. For example, an iframe initially loads page A, then navigates to page B. The `WindowProxy` reference obtained from `contentWindow` usually continues to represent that iframe's browsing context.

~~~js
const frame = document.querySelector("#child-frame");
const childWindow = frame.contentWindow;

// Later the iframe navigates to another document.
frame.src = "https://next.example.test/page";

// childWindow is still a reference to the iframe's browsing context.
~~~

This has two consequences:

1. Holding the reference does not by itself prove the current document is still the initial page.
2. A message sent after the iframe navigates can reach the new document if `targetOrigin` is not properly restricted.

When sending sensitive data, use an exact `targetOrigin`:

~~~js
childWindow.postMessage(
  { type: "SESSION_READY" },
  "https://docs.example.test"
);
~~~

If the iframe navigated to a different origin, the browser does not deliver the message to the new document because the target origin no longer matches.

Do not use `"*"` for sensitive data simply because the `WindowProxy` was obtained from an iframe the application initially trusted.

## 5. Using Window References with postMessage

`postMessage` is the standard mechanism for exchanging data between browsing contexts when SOP prevents direct DOM access.

### 5.1 Parent Page Sends a Message to an Iframe

~~~js
const frame = document.querySelector("#payment-frame");
const paymentWindow = frame.contentWindow;
const PAYMENT_ORIGIN = "https://pay.example.test";

paymentWindow.postMessage(
  {
    type: "INITIALIZE",
    version: 1,
    requestId: "checkout-42"
  },
  PAYMENT_ORIGIN
);
~~~

The `targetOrigin` parameter is an important protection layer. The browser delivers the message only if the receiving document's origin at delivery time matches this value.

### 5.2 Iframe Verifies the Parent Window

In the child document:

~~~js
const PARENT_ORIGIN = "https://app.example.test";

window.addEventListener("message", event => {
  if (event.origin !== PARENT_ORIGIN) return;
  if (event.source !== window.parent) return;

  const message = event.data;

  if (
    !message ||
    typeof message !== "object" ||
    message.type !== "INITIALIZE" ||
    message.version !== 1 ||
    typeof message.requestId !== "string"
  ) {
    return;
  }

  initializePayment(message.requestId);
});
~~~

`event.source` is a reference to the window that sent the message when the message originates from a `Window`. Comparing against `window.parent` confirms the message came from the expected parent browsing context.

`event.origin` indicates the sender's origin at the time the message was sent. Exact origin verification is required, including scheme, hostname, and port.

### 5.3 Parent Page Verifies a Specific Iframe

In the parent page:

~~~js
const frame = document.querySelector("#payment-frame");
const PAYMENT_ORIGIN = "https://pay.example.test";

window.addEventListener("message", event => {
  if (event.origin !== PAYMENT_ORIGIN) return;
  if (event.source !== frame.contentWindow) return;

  const message = event.data;

  if (
    !message ||
    typeof message !== "object" ||
    message.type !== "PAYMENT_COMPLETE" ||
    message.version !== 1 ||
    typeof message.transactionId !== "string"
  ) {
    return;
  }

  markPaymentComplete(message.transactionId);
});
~~~

Checking only origin may be insufficient if a page has multiple iframes sharing the same origin. Comparing `event.source` with a specific iframe's `contentWindow` distinguishes which browsing context sent the message.

Even so, source and origin do not replace business verification. For example, the parent page still needs to check the transaction status from the server before marking an order as paid. Do not trust a message from an iframe as the sole proof for a high-value action.

## 6. Distinguishing origin, source, and targetOrigin

These three concepts answer three different questions:

| Value | Question | Usage |
|---|---|---|
| `event.origin` | Which origin was the message sent from? | Compare with expected origin |
| `event.source` | Which browsing context sent the message? | Compare with known `WindowProxy` |
| `targetOrigin` | Which origin is allowed to receive the message? | Pass exact target origin when sending |

Example:

~~~js
const expectedOrigin = "https://widget.example.test";
const expectedWindow = frame.contentWindow;

window.addEventListener("message", event => {
  if (event.origin !== expectedOrigin) return;
  if (event.source !== expectedWindow) return;

  processWidgetMessage(event.data);
});
~~~

Do not treat `event.origin` as a string simply containing a domain name. Compare exact origins:

~~~js
// Insecure: substring matching.
if (event.origin.includes("example.test")) {
  processWidgetMessage(event.data);
}
~~~

The condition above can accept a spoofed origin with a different hostname that contains the desired string elsewhere. Use a fixed origin value or a parsed origin allowlist.

## 7. Popups and Reverse Tabnabbing

### 7.1 Popups Can Retain an opener Reference

When page A opens page B using `window.open()` without `noopener`, page B can obtain a reference to A via `window.opener`.

~~~js
// Page A
const popup = window.open(
  "https://external.example.test",
  "_blank"
);
~~~

Page B can use `window.opener` to access certain limited capabilities of the window that opened it. Even across origins, some navigation operations may still be permitted.

### 7.2 Reverse Tabnabbing

Reverse tabnabbing occurs when an opened page uses the opener relationship to navigate the original tab to a spoofed page. The opener page may not notice at all that its tab has been replaced.

Illustrative example of the risk inside the popup page:

~~~js
if (window.opener) {
  window.opener.location = "https://lookalike.example.test/login";
}
~~~

SOP may prevent the popup from reading the parent page's DOM, but do not assume it blocks all permitted navigation actions. Therefore, if an opener is not needed, sever this relationship immediately when opening the window.

### 7.3 Using rel=noopener for Links Opening New Tabs

~~~html
<a
  href="https://external.example.test"
  target="_blank"
  rel="noopener">
  Open external page
</a>
~~~

`noopener` prevents the target page from receiving an opener reference. Modern browsers also apply `noopener` behavior by default in many cases for `target="_blank"`, but declaring it explicitly expresses intent and supports older environments.

If you also want to omit the referrer, use:

~~~html
<a
  href="https://external.example.test"
  target="_blank"
  rel="noopener noreferrer">
  Open external page
</a>
~~~

`noreferrer` also omits the referrer and acts like `noopener`.

### 7.4 Using noopener with window.open

~~~js
const popup = window.open(
  "https://external.example.test",
  "_blank",
  "noopener"
);
~~~

When using the `noopener` feature, the return value of `window.open()` can be `null` even if the window opened successfully. Do not use a `null` return value to conclusively assume the popup was blocked.

If the application needs a popup reference to exchange data, evaluate the communication architecture before dropping `noopener`. Keep `opener` only when there is a clear requirement, verify origin/source, restrict messages, and assess navigation possibilities. Do not leave `opener` enabled just for the convenience of calling a function.

## 8. COOP and Severing Relationships Between Windows

Cross-Origin-Opener-Policy (COOP) is a response header that controls whether a top-level document shares a browsing context group with other windows. It can isolate a page from cross-origin windows and alter opener relationships.

Common values:

| Value | General Meaning |
|---|---|
| `unsafe-none` | Common default behavior, allowing the browsing context group to be shared per platform rules |
| `same-origin` | Isolates the top-level document from cross-origin documents in the browsing context group |
| `same-origin-allow-popups` | Allows same-origin documents to retain relationships with certain popups having `unsafe-none` policy, useful for popup flows like OAuth or payments |

Example:

~~~http
Cross-Origin-Opener-Policy: same-origin
~~~

COOP can cause opener relationships between pages to be severed when they do not satisfy same-group conditions. In some situations, the popup reference held by the opener page may behave as if closed or become inaccessible as before.

With `same-origin`, cross-origin popups are typically placed into a separate browsing context group and the opener relationship is severed. `same-origin-allow-popups` is designed to preserve certain relationships with popups not enforcing strict COOP, but still requires testing with real providers and navigation flows.

COOP is often used alongside other security headers to create a stronger isolation environment. However, federated login flows, payment popups, OAuth, and integrations needing to return to the opener window must be tested.

### 8.1 How Does COOP Differ from noopener?

- `noopener` is an option at link or window opening time to prevent an opener relationship for that specific open action.
- COOP is a top-level document response policy affecting how the browser groups browsing contexts.
- Both can remove opener accessibility, but their scope and application impact differ.

Do not use COOP as a quick fix without testing popup flows. Conversely, if the application does not need an opener relationship, use `noopener` at the window-opening point and evaluate COOP at the application level.

## 9. Window References Can Be Closed or Invalidated

A window can be closed by the user, closed by the application, or detached from its initial relationship by the browser. Before sending a message or performing an operation, state can be checked:

~~~js
if (popup && !popup.closed) {
  popup.postMessage(
    { type: "PING" },
    "https://reports.example.test"
  );
}
~~~

Notes:

- `window.open()` can return `null` if the popup is blocked or if `noopener` is used.
- `closed` indicates whether the browsing context has closed from the reference's perspective.
- Calling `close()` succeeds only under browser-permitted conditions, typically windows opened by script.
- A popup can navigate to another document in the same browsing context.
- An iframe can have its `src` changed or be removed from the DOM.
- COOP can sever relationships between browsing contexts.

Do not use the `closed` state to authenticate identity or permissions. It is only useful to avoid operating on an already-closed window.

## 10. The load Event Does Not Prove a Document Is Trustworthy

An iframe fires a `load` event when a document finishes loading or navigating as reported by the browser. However, this event does not prove the document came from the expected origin, does not prove the child application is ready to handle the protocol, and does not prove the content is safe.

Example:

~~~js
const frame = document.querySelector("#widget-frame");

frame.addEventListener("load", () => {
  console.log("Iframe just loaded or navigated");
});
~~~

If you need to know the child application has finished initializing, design a handshake with `postMessage`:

1. Child page sends `READY` after completing initialization.
2. Parent page verifies `event.origin` and `event.source`.
3. Parent page validates protocol version and required fields.
4. Only then do both sides begin exchanging business messages.

Do not treat `load` or the mere existence of an iframe as proof of authentication. If the iframe navigates multiple times, each navigation must follow the appropriate verification process.

## 11. Opaque Origins and Window References

Some documents have an opaque origin, such as sandboxed iframes without `allow-same-origin`. The origin of such documents is typically represented in `MessageEvent` by the string `"null"`.

Do not treat `event.origin === "null"` as authenticating the sender. Many different opaque-origin documents can have this origin value.

If the application needs to communicate with an opaque-origin iframe:

- Compare `event.source` against the exact created `iframe.contentWindow`.
- Use a narrow message schema, validating every field.
- Do not send secrets without additional verification mechanisms.
- Use random, unpredictable, short-lived capabilities restricted to specific actions where appropriate.
- Avoid granting the iframe permissions or data beyond its required functionality.

Whenever possible, use a dedicated, stable origin for child content. That makes origin verification clearer and source restriction via CSP easier.

## 12. Common Mistakes When Using Window References

### 12.1 Assuming Obtaining a Reference Means Reading the DOM

`iframe.contentWindow` can be obtained even when the iframe is cross-origin. That does not grant permission to read `document` or the child DOM.

### 12.2 Checking Only event.source

A browsing context can navigate after the reference is saved. Check both `event.source` and `event.origin`, and use an exact `targetOrigin` when sending data.

### 12.3 Checking Only event.origin

A page can contain multiple iframes on the same origin. Comparing `source` against a specific iframe's `contentWindow` helps confirm the exact browsing context.

### 12.4 Using Asterisk as targetOrigin

If the iframe or popup navigates before the message is delivered, data can reach another document. Use an exact target origin whenever possible.

### 12.5 Trusting window.opener from External Pages

An opened page can use `opener` to navigate the original window. Use `noopener` when an opener relationship is not needed.

### 12.6 Using Frame Name or Index as Identity

Frame names and positions in `window.frames` can change. Use references from specific iframe elements and verify origins.

### 12.7 Relying on load to Confirm the Child App Is Ready

The `load` event does not authenticate origin or protocol. Use a verified `postMessage` handshake.

### 12.8 Treating a Window Reference as a Permission Token

A window reference identifies a browsing context. It does not grant business permissions such as viewing orders, confirming payments, or modifying accounts. The server must still authenticate and check permissions for sensitive actions.

## 13. Complete Example: Communicating with an Identified Iframe

Parent page has an iframe:

~~~html
<iframe
  id="support-frame"
  src="https://support.example.test/embed"
  title="Support">
</iframe>
~~~

Parent page code:

~~~js
const frame = document.querySelector("#support-frame");
const SUPPORT_ORIGIN = "https://support.example.test";
const PROTOCOL_VERSION = 1;

function sendInit() {
  const childWindow = frame.contentWindow;

  if (!childWindow) {
    throw new Error("Iframe browsing context is unavailable");
  }

  childWindow.postMessage(
    {
      type: "INIT",
      version: PROTOCOL_VERSION
    },
    SUPPORT_ORIGIN
  );
}

window.addEventListener("message", event => {
  if (event.origin !== SUPPORT_ORIGIN) return;
  if (event.source !== frame.contentWindow) return;

  const data = event.data;

  if (
    !data ||
    typeof data !== "object" ||
    data.version !== PROTOCOL_VERSION
  ) {
    return;
  }

  if (data.type === "READY") {
    enableSupportActions();
    return;
  }

  if (
    data.type === "OPEN_TICKET" &&
    typeof data.ticketId === "string"
  ) {
    showTicketReference(data.ticketId);
  }
});

frame.addEventListener("load", () => {
  // Load only indicates that the frame just navigated/loaded.
  // Only the READY handshake confirms the application protocol is ready.
  sendInit();
});
~~~

Inside the iframe:

~~~js
const PARENT_ORIGIN = "https://app.example.test";
const PROTOCOL_VERSION = 1;

window.addEventListener("message", event => {
  if (event.origin !== PARENT_ORIGIN) return;
  if (event.source !== window.parent) return;

  const data = event.data;

  if (
    !data ||
    typeof data !== "object" ||
    data.type !== "INIT" ||
    data.version !== PROTOCOL_VERSION
  ) {
    return;
  }

  window.parent.postMessage(
    {
      type: "READY",
      version: PROTOCOL_VERSION
    },
    PARENT_ORIGIN
  );
});
~~~

This example illustrates:

- The parent page keeps a reference to the exact iframe.
- Both sides use a specific origin as `targetOrigin`.
- The receiver verifies origin and source.
- Data is checked for type and version before processing.
- The `load` event only triggers sending `INIT`; the `READY` message is the application-layer handshake.

In production systems, handle iframe reloads, timeouts, multiple `READY` events, and connection state. Sensitive actions such as confirming payments or granting permissions must be re-verified on the server.

## 14. Testing Window References in DevTools

### 14.1 Inspect Reference Types

In the Console, try:

~~~js
({
  self: window.self === window,
  parentIsSelf: window.parent === window,
  topIsSelf: window.top === window,
  openerExists: window.opener !== null,
  frameCount: window.frames.length
});
~~~

Record the results when the page runs in a main tab, an iframe, and a popup.

### 14.2 Test Cross-Origin Access

Create an iframe on a different origin. Try retrieving `contentWindow`, then try reading `contentDocument` or `document`. Observe that obtaining the reference succeeds while DOM reading is blocked.

### 14.3 Test WindowProxy After Navigation

Save `iframe.contentWindow` in a variable, change `iframe.src`, and re-test reference comparison. Observe that the reference continues to represent the browsing context while the current document has changed.

### 14.4 Test postMessage

Send a message from the expected iframe and from another iframe on the same origin. Confirm that an origin-only check cannot distinguish the two frames, whereas comparing `event.source` identifies the expected browsing context.

### 14.5 Test noopener

Open a lab link with `target="_blank"` and `rel="noopener"`. In the target page, inspect `window.opener`. The value should be `null` when the opener relationship has been severed.

Do not test reverse tabnabbing on real websites. Use only lab pages you control.

## 15. Practice Exercises

Perform with lab pages you control; do not use real credentials or real data.

### Exercise 1: Browsing Context Map

Create a parent page with two iframes and one popup. Print the values of `parent`, `top`, `opener`, `frames.length`, and `contentWindow`. Draw a browsing context diagram and note where each reference points.

### Exercise 2: Comparing Same-Origin and Cross-Origin

Place the parent page and iframe first on the same origin and then on different origins. Test obtaining references, reading the DOM, and sending `postMessage`. Record which operations are permitted and which are blocked by SOP.

### Exercise 3: Navigating While Holding a Reference

Save `iframe.contentWindow`, navigate the iframe to another lab page, and send a message with the original `targetOrigin`. Confirm the message is not delivered to the new document if the origin no longer matches.

### Exercise 4: Preventing Reverse Tabnabbing

Open a lab page using a `target="_blank"` link with and without `noopener`. Observe `window.opener` in the target page. Explain why SOP should not be considered a replacement for `noopener`.

### Exercise 5: Checking Source and Origin

Create two iframes on the same origin. Send messages from both to the parent page. Accept messages only from the designated iframe by checking both `event.origin` and `event.source`.

### Exercise 6: Testing COOP

Set up two lab pages with different COOP response headers. Open a popup from the main page and observe the opener relationship and reference status. Note the impact on application flows requiring popups.

## 16. Window Reference Review Checklist

- [ ] Identified the browsing context represented by each reference.
- [ ] Do not confuse `WindowProxy` with permission to read the entire `Window` or `Document`.
- [ ] Understood SOP limits when windows have different origins.
- [ ] Do not use frame names or frame indices as security identities.
- [ ] For `postMessage`, verified `event.origin` and `event.source`.
- [ ] When sending messages, used exact `targetOrigin` if target origin is known.
- [ ] Did not send sensitive data using asterisk as `targetOrigin`.
- [ ] Considered the possibility of the browsing context navigating after the reference was stored.
- [ ] Checked that popups may be blocked, closed, or have their opener relationship severed.
- [ ] Links opening new tabs use `noopener` when an opener is not needed.
- [ ] Evaluated COOP and its impact on popups/SSO.
- [ ] Did not use the `load` event as proof of authenticating the child document.
- [ ] Did not treat Window references as business permissions.
- [ ] Sensitive actions remain authenticated and authorized on the server.

## 17. Self-Check Questions

**1. What is a browsing context?**

It is a browser environment displaying a document, such as a main tab, popup, or iframe.

**2. What is WindowProxy used for?**

It represents a browsing context and forwards operations to the current document's `Window` according to browser access rules.

**3. Why can you retrieve iframe.contentWindow yet not read contentWindow.document?**

Because obtaining a browsing context reference is permitted, whereas reading the DOM of a cross-origin document is restricted by SOP.

**4. How do window.parent and window.top differ?**

`parent` is the immediate parent window; `top` is the top-level window at the root of the browsing context tree.

**5. How do event.source and event.origin differ?**

`source` indicates the browsing context that sent the message; `origin` indicates the origin of the sending document at send time.

**6. Why is an exact targetOrigin needed?**

So the browser delivers the message only to a document with the expected origin, even if the browsing context has navigated.

**7. What is reverse tabnabbing?**

It is a scenario where an opened page uses the opener relationship to navigate the original tab to a spoofed page.

**8. What does noopener do?**

It prevents the target page from receiving an opener reference, reducing the risk of the target page navigating the window that opened it.

**9. How can COOP affect popups?**

COOP can isolate browsing contexts into separate groups and sever opener relationships, altering communication capability between popups and openers.

**10. Does a Window reference prove the sender is authorized to perform a business action?**

No. A reference only identifies a browsing context. The server must still authenticate the user and check permissions for sensitive actions.

## Key Takeaway

A Window reference allows a page to identify another browsing context, but access to the document remains governed by SOP, sandboxing, and isolation policies. For communication between iframes or popups, combine source references with origin checks and a message protocol. When an opener relationship is unnecessary, use `noopener`; for business actions, always authenticate and authorize on the server.
