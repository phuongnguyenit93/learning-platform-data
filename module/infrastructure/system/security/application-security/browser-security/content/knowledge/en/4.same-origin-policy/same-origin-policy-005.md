# Cross-Origin Window: Windows Across Different Origins in the Same-Origin Policy

## 1. The problem: if you hold a reference to another window, what permissions do you have?

An application at `https://shop.example.com` opens a payment window at `https://pay.example.net`. After the user completes payment, the payment window needs to notify the store application of the result. The store application can hold a reference to the payment window, yet **must not arbitrarily read account contents, forms, or cookies** from that window.

This is the core problem of a **cross-origin window** under the **Same-Origin Policy (SOP)**: browsers permit certain interactions between related windows while restricting access to data belonging to a different origin.

In the web application security model, understanding this boundary helps you:

- Choose a secure communication approach between a parent page and an `iframe`, or between a main window and a popup.
- Distinguish permissions to **hold a reference**, **navigate**, **send messages**, and **read the DOM**.
- Avoid information leakage vulnerabilities via `postMessage`, popups, and third-party JavaScript code.
- Combine SOP with CORS, CSP, sandboxing, security headers, and defenses against XSS, CSRF, and clickjacking.

**Learning outcomes:** after this lesson, you will be able to predict the access permissions of a cross-origin window, write a `postMessage` protocol with sender verification, handle `window.opener`, and verify behavior using two localhost origins.

## 2. Window, Document, and WindowProxy

Each rendered HTML document has a `Document` object (containing the DOM) and a `Window` object (the global environment for JavaScript). When an `iframe` or popup exists, the browser creates an additional browsing context that can hold a document with a different origin.

Common references:

| Expression | Meaning | Example |
| --- | --- | --- |
| `window` | The window of the current document. | Script in the main page. |
| `window.parent` | The window of the parent document; on a top-level page, usually itself. | Script inside an `iframe` referencing the page containing it. |
| `window.top` | The top-level window in the frame tree. | A deeply nested frame referencing the main tab. |
| `iframe.contentWindow` | Reference to the iframe's window. | Parent page holding a reference to the embedded document. |
| `window.frames[index]` | Reference to a child frame by index. | Parent page enumerating direct frames. |
| `window.opener` | Reference to the window that opened the popup, if the opener relationship still exists. | Popup referring back to the application that opened it. |
| `window.open(...)` | Can open a new browsing context and return a reference. | Opening a login/payment popup. |

In the browser model, many cross-window references are represented by a **`WindowProxy`**: an object representing a window whose inner document can change due to navigation. Importantly, **holding a `WindowProxy` reference does not mean full access to `Window` or `Document`**. Read/write operations are checked by the browser against origin permissions at the time of use.

```text
Tab A: https://app.example.com             Popup B: https://pay.example.net
┌────────────────────────────┐             ┌────────────────────────────┐
│ Window A                   │ --open()--> │ Window B                   │
│ Document A + DOM A         │             │ Document B + DOM B         │
│ origin: app.example.com    │ <--opener-- │ origin: pay.example.net    │
│ reference to Window B      │             │ reference to Window A      │
└────────────────────────────┘             └────────────────────────────┘
         │                                           │
         └── SOP restricts cross-origin DOM read ────┘
                   postMessage still works
```

**Note:** `parent`, `top`, and `opener` relationships are relationships between browsing contexts, not proof that two documents share the same origin or login privileges.

## 3. Identifying cross-origin properly

For HTTP(S) URLs, an **origin** consists of three components:

```text
origin = (scheme, host, port)

https://app.example.com:443/a   -> https://app.example.com
https://app.example.com:8443/a  -> https://app.example.com:8443
http://app.example.com/a        -> http://app.example.com
```

Differing in even **one** component makes them cross-origin. Port `443` is the default for HTTPS and `80` is the default for HTTP; path, query, and fragment do not participate in determining origin.

Suppose the parent page is `https://app.example.com/dashboard`:

| Document opened/embedded | Same-origin? | Consequence |
| --- | --- | --- |
| `https://app.example.com/help` | Yes | Usually can access each other's DOM unless restricted by another policy. |
| `https://api.example.com/docs` | No | Different host, even with the same registrable domain. |
| `http://app.example.com/login` | No | Different scheme. |
| `https://app.example.com:8443/` | No | Different port. |
| `https://pay.example.net/` | No | Different host. |

In JavaScript, use the URL API to compare origins for standard URLs:

```javascript
const hostPage = new URL("https://app.example.com/dashboard");
const partner = new URL("https://pay.example.net/checkout");

console.log(hostPage.origin); // "https://app.example.com"
console.log(partner.origin);  // "https://pay.example.net"
console.log(hostPage.origin === partner.origin); // false
```

**Same-site differs from same-origin.** `https://app.example.com` and `https://api.example.com` may be considered same-site under the *schemeful same-site* model yet remain two distinct origins. The cookie `SameSite` attribute uses the site concept; SOP restricts DOM reading by origin. Cookies also have Domain, Path, Secure, and HttpOnly rules and are not separated by port the way origins are.

## 4. Which operations does SOP allow and block?

SOP restricts script access from one document to a document of another origin. This **does not mean every property of a cross-origin window is blocked**: browsers maintain a small set of operations usable through a window reference.

| Operation from Window A on cross-origin Window B | Common behavior | Why |
| --- | --- | --- |
| `otherWindow.document` | Blocked (usually throws `SecurityError`). | Prevents reading/modifying the DOM of a cross-origin document. |
| `otherWindow.localStorage` | Cannot read origin B's data. | Storage data is protected by origin and partitioning policies. |
| `otherWindow.location.href` for **reading** | Restricted. | Prevents arbitrarily revealing B's full URL. |
| `otherWindow.location = "https://..."` for **navigation** | May be allowed in certain relationships and conditions. | Navigation and reading data are two separate permissions; browsers restrict cross-context navigation. |
| `otherWindow.postMessage(data, targetOrigin)` | Allowed when holding a valid reference. | Dedicated inter-document data transmission channel. |
| `otherWindow.closed` | Readable within the allowed property set. | Supports checking whether a window has closed. |
| `otherWindow.focus()` / `otherWindow.blur()` | API may be permitted, though behavior can be subject to browser interaction limits. | Supports UI management, does not grant DOM read access. |
| `otherWindow.parent`, `top`, `frames` | Certain restricted references/operations are permitted. | Preserves browsing context structure without exposing the DOM. |

**Do not treat this table as an immutable API list**: behaviors beyond the minimal set also depend on browser standards, navigation, sandboxing, popup policies, and user intervention. Test specific APIs on target browsers.

### 4.1 Reading the DOM of a cross-origin iframe

A parent page at `http://localhost:3000` contains:

```html
<iframe id="child" src="http://localhost:4000/child.html"></iframe>
```

Once the iframe finishes loading the document on port `4000`:

```javascript
const frame = document.querySelector("#child");

console.log(frame.contentWindow);   // Has WindowProxy reference
console.log(frame.contentDocument); // null for cross-origin documents

try {
  console.log(frame.contentWindow.document.body.textContent);
} catch (error) {
  console.log(error.name); // usually "SecurityError"
}
```

Both pages run on `localhost` but on different ports, so they are cross-origin. They cannot access each other's DOM merely because of a parent/child relationship.

### 4.2 Navigation does not mean data can be read

Some cases allow window A to request navigation of window B by assigning `location`, even when A cannot read `B.document` or `B.location.href`. Navigation rights depend on window relationships and browser restrictions (especially for top-level navigation from an iframe). Therefore:

- Do not treat navigation permission as information read permission.
- Do not rely on "window B was previously on a trusted origin" to read data later.
- Always use an exact `targetOrigin` when sending messages, because a popup/iframe can navigate to another page after being opened.

## 5. Communicating properly with window.postMessage

`postMessage` is the official channel for two cross-origin documents to exchange messages through window references. Browsers allow sending messages, but applications must design their own **trust protocol**:

1. The sender chooses a **specific `targetOrigin`** so the message is delivered only if the target document has the matching origin.
2. The receiver checks the sender's **`event.origin`** and the sending window's **`event.source`**.
3. The receiver validates message structure, data types, request type, and business state.
4. For requests and responses, use a **request ID / nonce** to bind a response to a pending request.
5. Do not treat a `postMessage` message as proof that the user is logged in or authorized to perform an action; permissions must still be verified on the server.

`postMessage` transfers data via the **structured clone algorithm**, usually able to pass objects, arrays, and certain specialized data types without `JSON.stringify`. However, the application must still treat the payload as **untrusted data**.

### 5.1 Complete example with two localhost origins

Parent page: `http://localhost:3000/index.html`. Child page: `http://localhost:4000/child.html`.

**Parent page — `index.html`:**

```html
<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Parent page</title></head>
<body>
  <h1>Application on port 3000</h1>
  <p id="result">Waiting...</p>
  <iframe id="partner"
          title="Partner application"
          src="http://localhost:4000/child.html"></iframe>
  <script>
    const partner = document.querySelector("#partner");
    const result = document.querySelector("#result");
    const partnerOrigin = "http://localhost:4000";
    const requestId = crypto.randomUUID();

    partner.addEventListener("load", () => {
      // Do not read the iframe's DOM; send message to a specific origin.
      partner.contentWindow.postMessage(
        { type: "PING", requestId },
        partnerOrigin
      );
    });

    window.addEventListener("message", (event) => {
      if (event.origin !== partnerOrigin) return;
      if (event.source !== partner.contentWindow) return;

      const data = event.data;
      if (!data || typeof data !== "object") return;
      if (data.type !== "PONG" || data.requestId !== requestId) return;
      if (typeof data.message !== "string") return;

      // textContent renders plain text, without interpreting HTML.
      result.textContent = data.message;
    });
  </script>
</body>
</html>
```

**Child page — `child.html`:**

```html
<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Child page</title></head>
<body>
  <h2>Partner on port 4000</h2>
  <script>
    const allowedParentOrigin = "http://localhost:3000";

    window.addEventListener("message", (event) => {
      if (event.origin !== allowedParentOrigin) return;
      if (event.source !== window.parent) return;

      const data = event.data;
      if (!data || typeof data !== "object") return;
      if (data.type !== "PING") return;
      if (typeof data.requestId !== "string") return;

      event.source.postMessage(
        {
          type: "PONG",
          requestId: data.requestId,
          message: "Valid response from partner window"
        },
        allowedParentOrigin
      );
    });
  </script>
</body>
</html>
```

When serving on those exact two ports with static HTTP servers, the parent page cannot read the iframe's DOM yet still receives the `PONG` response after origin, source, and request ID checks pass. `crypto.randomUUID()` works on supporting browsers in secure contexts; `localhost` is generally treated as a trustworthy context for development purposes.

**Note on event ordering:** the child page registers its listener while loading, then the parent page sends `PING` when the iframe emits the `load` event. For complex integrations, you can design an additional `READY` message or handshake mechanism to avoid sending before the partner registers its listener.

### 5.2 Dangerous mistakes with postMessage

| Mistake | Risk | Fix |
| --- | --- | --- |
| Sending sensitive data with `postMessage(secret, "*")` | Another document can receive the data if the target window navigates. | Send to a fixed, exact `targetOrigin`. |
| Checking only `event.data.type` | Any origin holding a reference to the window can send spoofed payloads. | Check `event.origin`, `event.source`, and content. |
| Comparing `event.origin.includes("example.com")` | Domains like `example.com.attacker.test` can bypass the check. | Compare normalized origin strings against a specific allowlist. |
| Accepting `event.origin === "null"` as a specific partner | Many unrelated opaque origins share the `"null"` representation. | Design a dedicated protocol for opaque origins; never treat `"null"` as a trusted identity. |
| Using `innerHTML = event.data.message` | Data inside the message can trigger DOM XSS. | Use `textContent` when only text is needed; sanitize HTML if truly required. |
| Assuming `event.source` is always at `event.origin` | The sending window may have navigated after emitting the message. | Verify on every message; when replying, use an explicit `targetOrigin`. |

**Detail to remember:** `event.origin` reflects the sender's origin **at the moment the sender called `postMessage`**. If that window navigates after sending, the `event.source` reference may point to a window now displaying a different document. Therefore, re-verify on each interaction and avoid storing a "permanently trusted" state.

## 6. Popups, window.opener, and navigation manipulation risks

A popup opened via `window.open` can sometimes access `window.opener` to send messages back to the original window:

```javascript
// Example in the main window (should be called inside a user click handler).
const popup = window.open(
  "https://pay.example.net/start",
  "checkout",
  "width=520,height=680"
);

if (!popup) {
  console.log("Popup was blocked or failed to open.");
}
```

If the opener relationship exists, a cross-origin popup page can send messages to its opener; under certain conditions, it can also **navigate** the original window to a spoofed page, even without reading that window's DOM. This is the foundation of the *reverse tabnabbing* risk.

For links opening external pages that do not need two-way communication, sever the opener relationship:

```html
<a href="https://external.example.net/"
   target="_blank"
   rel="noopener noreferrer">
  Open external page
</a>
```

`noopener` prevents the new window from receiving an opener reference; `noreferrer` additionally restricts sending referrer information. Modern browsers often apply `noopener` implicitly for many `target="_blank"` links, yet declaring it explicitly keeps security intent easy to audit.

With `window.open`, you can request:

```javascript
window.open("https://external.example.net/", "_blank", "noopener");
```

In this mode, the program should not expect to retain a popup reference usable for `postMessage` like a flow with an opener. If the business logic **needs** to exchange data with the popup (e.g., login), design a strict protocol, allow only configured partner origins, and consider a backend callback or trusted intermediary channel. Popups may be blocked by browsers if not tied to direct user interaction.

## 7. iframe sandbox and special origins

An `iframe` is a separate document, yet **not every iframe is isolated from its parent page**. If an iframe uses `srcdoc` without sandboxing, the document can inherit the origin of the page containing it. Pages embedding untrusted HTML must apply appropriate sandboxing.

```html
<!-- User content is isolated; scripts cannot run. -->
<iframe
  title="Preview"
  sandbox=""
  srcdoc="<h1>Preview</h1>">
</iframe>
```

If you need to allow scripts inside embedded content while keeping origins separated:

```html
<iframe
  title="Interactive preview"
  sandbox="allow-scripts"
  src="https://widgets.example.net/preview">
</iframe>
```

Without `allow-same-origin`, a sandboxed iframe is assigned an **opaque origin**. Many opaque origins serialize to `"null"` when passed in `MessageEvent.origin`; do not add `"null"` to an allowlist as an identified partner. For sandboxed popups/iframes, strictly design message direction and do not send secrets to targets whose origin cannot be securely identified.

In particular, **do not combine `allow-scripts` and `allow-same-origin` for untrusted HTML embedded on the same origin as the parent page**: the content can regain significant privileges and defeat the intended isolation.

Other origins to watch out for:

- `about:blank` created from a document usually inherits the origin of the creating document.
- `iframe srcdoc` usually inherits the origin of the embedding document unless isolated by sandbox.
- `data:` URLs usually create a document with a distinct opaque origin.
- `blob:` is usually tied to the origin of the context that created the blob URL, not opaque by default.

## 8. Security headers affecting windows and embedded documents

SOP is the default. Applications can proactively narrow window relationships and embedding scope using headers:

| Mechanism | Role regarding cross-origin windows |
| --- | --- |
| **`Content-Security-Policy: frame-ancestors`** | Specifies which origins are allowed to embed the page in an iframe; helps prevent clickjacking. |
| **`X-Frame-Options`** | Legacy anti-embedding policy, typically `DENY` or `SAMEORIGIN` for compatibility. |
| **`Cross-Origin-Opener-Policy` (COOP)** | Controls top-level browsing context groups, capable of severing opener relationships with cross-origin windows. |
| **`Cross-Origin-Embedder-Policy` (COEP)** | Requires embedded cross-origin resources to meet appropriate mechanisms (CORS/CORP or a supported mode). |
| **`Cross-Origin-Resource-Policy` (CORP)** | Allows a resource to restrict being loaded in cross-origin no-CORS contexts. |
| **`Content-Security-Policy: sandbox`** | Can impose sandbox restrictions on a document via response policy. |

Account pages that **do not need to be embedded** can use:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

The `frame-ancestors` directive must be placed in the **HTTP response header** of the protected page; it has no effect when written inside `<meta http-equiv>`. If embedding inside a trusted portal is needed, list the allowed origins instead of `'none'`.

### 8.1 COOP and the opener relationship

Example:

```http
Cross-Origin-Opener-Policy: same-origin
```

When applicable conditions are met, COOP `same-origin` can place the page into a different **browsing context group** from cross-origin windows, thereby severing the opener relationship or causing the opener's popup reference to stop working as expected. This is an intentional defense layer against unwanted coupling between windows.

However, federated login or popup payment flows sometimes depend on the opener. Therefore, **do not apply COOP mechanically**: test the entire flow and select a policy that matches the trust model. COOP combined with an appropriate COEP can also help establish a *cross-origin isolated* state for certain browser APIs.

### 8.2 CSP and Trusted Types do not replace SOP

XSS defenses such as **CSP**, **Trusted Types**, and safe DOM manipulation help reduce the risk of malicious code running right **inside the trusted origin**. For example:

```javascript
const message = new URLSearchParams(location.search).get("message") ?? "";

// Do not use: document.querySelector("#notice").innerHTML = message;
document.querySelector("#notice").textContent = message;
```

If an attacker exploits XSS to run code inside page A, that code holds origin A's privileges, regardless of SOP protecting A from other cross-origin pages. This is why XSS defenses must be deployed independently of window boundaries.

## 9. How do SOP, CORS, and CSRF differ?

| Mechanism | Question the mechanism answers | What not to infer |
| --- | --- | --- |
| **SOP / cross-origin window** | Can scripts on page A read the DOM and certain data of page B? | Does not prevent all ways of sending requests to B. |
| **CORS** | Is a script at origin A allowed to **read the response** of a network request to origin B? | Not backend authentication or authorization. |
| **SameSite cookie** | Is the cookie sent in a specific same-site/cross-site context? | Does not determine DOM read permissions between subdomains. |
| **CSRF token / request checks** | Is a state-changing request authorized for the current user and sending context? | Cannot be replaced by "CORS blocked reading the response." |
| **CSP / Trusted Types** | Which code/resources may run and how can data enter dangerous DOM sinks? | Does not grant cross-origin DOM read access on its own. |

For example, a cross-origin document can submit a form to application B; if B's session cookie is automatically attached by the browser and B lacks CSRF protection, data modification can still occur even though page A cannot read the response. Applications should use cookies with appropriate `Secure`, `HttpOnly`, and `SameSite`, CSRF tokens or `Origin`/`Referer` checks per policy, and always enforce authorization on the backend.

Similarly, if application B returns API data with a valid `Access-Control-Allow-Origin`, that **does not** allow scripts at A to read `B.document` via `window.opener` or `iframe.contentWindow`. CORS governs reading network responses; it does not extend SOP for the DOM.

## 10. Hands-on verification in the browser

Prepare the two HTML pages from section 5.1 and serve them using two static HTTP servers on ports `3000` and `4000`. Testing should be performed on `http://localhost` rather than `file:`, because origin policies for `file:` can differ across browsers.

### Experiment A: SOP on the DOM

1. Visit `http://localhost:3000/index.html` and open DevTools in the tab containing the parent page.
2. Wait for the iframe on port `4000` to finish loading.
3. In the Console, check `document.querySelector("#partner").contentWindow`: a window reference exists.
4. Check `document.querySelector("#partner").contentDocument`: expected result is `null` because it is cross-origin.
5. Try reading `document.querySelector("#partner").contentWindow.document.body`: the browser usually throws a `SecurityError`.

**Explanation:** different ports mean different origins; holding a reference does not grant DOM read access.

### Experiment B: postMessage with origin verification

1. Observe the line “Valid response from partner window” appear inside the `#result` element of the parent page.
2. In the child page's code, change `allowedParentOrigin` to `http://localhost:9999` and reload: the `PING` request from port `3000` fails the verification check, so no `PONG` is received.
3. Restore the condition; on the parent page, change `partnerOrigin` to `http://localhost:9999`: `targetOrigin` does not match the iframe document, so the message is not delivered as expected.
4. In the console, distinguish DOM access error messages from `postMessage` receiving no response. The two mechanisms operate independently.

**Explanation:** `targetOrigin` protects the sender; `event.origin`, `event.source`, request ID, and payload validation protect the receiver.

### Experiment C: sandbox

Add `sandbox="allow-scripts"` to the parent page's iframe and reload. Scripts inside the iframe can execute, yet the iframe receives an opaque origin because it lacks `allow-same-origin`. When the iframe sends a message back to the parent page, `event.origin` may serialize to `"null"`, so the `event.origin === "http://localhost:4000"` check on the parent page rejects the response.

This is the intended isolation behavior. **Do not alter the check to accept all origins** just to make the test run. If a design truly needs data from sandboxed content with an opaque origin, design a restricted communication channel, pass no secrets, and evaluate the trust model separately.

### Experiment D: popup and opener

Open a `target="_blank" rel="noopener"` link to another page. On the new page, check `window.opener`: it is usually `null`. Compare with a popup created by `window.open` without `noopener` inside a user interaction, and check whether the opener relationship exists. Browser defaults or COOP may alter the outcome.

### Self-check questions

1. Does having `iframe.contentWindow` mean you can read `iframe.contentWindow.document`? Why or why not?
2. Why are `https://a.example.com` and `https://b.example.com` two different origins, even though they may be same-site?
3. Can `postMessage` be used to send data between a popup and its opener when the two windows are cross-origin? What checks are mandatory?
4. Why is `event.origin === "null"` insufficient to identify a specific sandboxed iframe?
5. Does permission to navigate another window differ from permission to read that window's URL/DOM?
6. How can `Cross-Origin-Opener-Policy: same-origin` affect a popup login flow?
7. Why does CORS allowing API reads still not allow scripts to read the DOM of a cross-origin document?

## 11. Summary

A **cross-origin window** is a window or frame whose document has a different origin from the document accessing it. Browsers may provide references such as `contentWindow`, `parent`, `top`, or `opener`, yet the **Same-Origin Policy restricts reading the DOM and private data of cross-origin windows**. A narrow set of operations such as sending `postMessage`, checking closed status, or navigating under permitted conditions can still be performed.

Applications must verify the source and content of every `message`, use an exact `targetOrigin`, limit popup relationships with `noopener` or COOP where appropriate, apply sandboxing for untrusted content, and use `frame-ancestors` to mitigate clickjacking. At the same time, SOP must be paired with properly scoped CORS, server-side authentication/authorization and CSRF protection, as well as CSP/Trusted Types and safe DOM APIs to prevent XSS. The core lesson is that **browser boundaries protect data, but do not replace trust design at the application level**.
