# Origin of a sandboxed frame: understanding opaque origins and iframe trust boundaries

## 1. How does a sandboxed frame change the origin?

The **sandbox** attribute of the **iframe** element applies a set of restrictions to the embedded document. Without granting the **allow-same-origin** token, the document inside the frame is forced to use an **opaque origin** (an unidentifiable origin without a normal scheme/host/port identifier), even when the frame's URL matches the parent page's URL.

Example:

```html
<iframe src="https://app.example.com/widget"></iframe>
```

The frame above operates under the URL's normal origin and remains subject to other policies. However:

```html
<iframe
  src="https://app.example.com/widget"
  sandbox="allow-scripts">
</iframe>
```

The frame is allowed to run scripts, but because **allow-same-origin** is missing, the document inside has an opaque origin. It is no longer same-origin with the parent page, even though both URLs share the same scheme, host, and port.

An opaque origin is serialized to the string **"null"** in certain APIs and headers, such as MessageEvent.origin or the request Origin. The string **"null"** is not a specific origin and should not be treated as a trusted identity.

**Principle:** sandbox without allow-same-origin creates a separate origin boundary for embedded content. Add this token only when the content genuinely needs normal origin behavior and after evaluating its interaction with other tokens, especially allow-scripts.

This article belongs to the **Iframe** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. It connects sandbox origins with the Same-Origin Policy (SOP), CORS, cookies, storage, postMessage, CSP, XSS, and isolating embedded content.

After this lesson, you can:

- Explain how an opaque origin is created when sandbox lacks allow-same-origin.
- Distinguish a normal origin, an opaque origin, and the `"null"` serialization string.
- Understand how sandbox tokens affect scripts, origin, forms, popups, and top-level navigation.
- Analyze impacts on SOP, DOM access, storage, cookies, and CORS.
- Design safer message exchanges between parent and sandboxed frames.
- Identify the dangerous configuration combining allow-scripts and allow-same-origin on same-origin content.
- Verify behavior using a local lab and DevTools.

## 2. Normal origin and opaque origin

### 2.1. Normal origin

For an HTTP(S) URL, a normal origin is defined by three components:

- **Scheme:** e.g., https.
- **Host:** e.g., app.example.com.
- **Port:** effective port, e.g., 443 or 8443.

For example, these two URLs are same-origin:

```text
https://app.example.com/profile
https://app.example.com/settings
```

Path is not part of the origin. Two URLs with different ports or different schemes are cross-origin:

```text
https://app.example.com
https://app.example.com:8443
http://app.example.com
```

The Same-Origin Policy uses origin to restrict a document or script from accessing another document's data.

### 2.2. Opaque origin

An opaque origin is a unique origin not represented by a normal scheme/host/port tuple. It is used in certain isolated contexts, including documents sandboxed without allow-same-origin.

Key characteristics:

- An opaque origin is not same-origin with the parent page's origin, even if the frame URL shares the same hostname.
- Nor is it same-origin with another opaque origin.
- When serialized via certain APIs, it is represented by the string "null".
- You cannot infer that two documents are same-origin simply because both return the string "null".

For example, two independent sandboxed iframes may both report event.origin as "null", yet each frame has its own opaque origin. Identical serialization strings do not mean they share the same security boundary.

### 2.3. Comparing cases

Suppose the parent page is at https://app.example.com:

| Frame configuration | Document origin inside frame | Same-origin with parent? |
|---|---|---:|
| No sandbox, same-origin URL | Normal origin of app.example.com | Yes |
| sandbox="", same-origin URL | Opaque origin | No |
| sandbox="allow-scripts", same-origin URL | Opaque origin | No |
| sandbox="allow-same-origin", same-origin URL | Normal origin of app.example.com | Yes |
| sandbox="allow-same-origin", URL at widgets.example.net | Normal origin of widgets.example.net | No |
| sandbox="allow-scripts allow-same-origin", same-origin URL | Normal origin of app.example.com | Yes; requires special caution |

allow-same-origin means not forcing the document into an opaque origin; the document keeps the origin its URL inherently has. This token **does not turn a cross-origin website into same-origin with the parent**.

### 2.4. Origin boundary diagram

```mermaid
flowchart TB
    P["Parent: https://app.example.com"]
    F1["iframe sandbox='allow-scripts'<br/>Same-host URL"]
    F2["iframe sandbox='allow-same-origin'<br/>Same-host URL"]
    F3["iframe sandbox='allow-same-origin'<br/>URL widgets.example.net"]

    P --> F1
    P --> F2
    P --> F3

    F1 -. "Opaque origin; SOP blocks DOM access" .-> X["Not same-origin"]
    F2 --> Y["Origin app.example.com<br/>Same-origin"]
    F3 --> Z["Origin widgets.example.net<br/>Cross-origin"]
```

The diagram assumes the stated URLs and no other mechanisms altering document creation. Sandbox flags can still restrict scripts, forms, popups, or navigation even when the normal origin is preserved.

## 3. Which sandbox tokens affect origin and capabilities?

No tokens granted means the browser applies default sandbox restrictions. Each token removes a specific group of restrictions; grant only the permissions the content genuinely needs.

| Token | General effect | Origin-related? |
|---|---|---|
| allow-scripts | Allows scripts to run in the document | Does not remove opaque origin on its own |
| allow-same-origin | Preserves the URL's normal origin instead of forcing an opaque origin | Yes, directly |
| allow-forms | Allows form submission | Not directly |
| allow-popups | Allows opening a popup/window | Not directly |
| allow-popups-to-escape-sandbox | Opened popups may not inherit the opening frame's sandbox flags | Affects popup sandbox scope |
| allow-top-navigation | Allows navigating the top-level browsing context | Not directly |
| allow-top-navigation-by-user-activation | Allows top-level navigation when user activation is present | Not directly |
| allow-downloads | Allows downloads from the frame | Not directly |
| allow-modals | Allows certain modal dialogs such as alert/confirm/prompt | Not directly |
| allow-pointer-lock | Allows pointer lock | Not directly |
| allow-presentation | Allows presentation sessions | Not directly |
| allow-orientation-lock | Allows locking orientation where supported | Not directly |
| allow-storage-access-by-user-activation | Allows requesting the Storage Access API after user activation where supported | Related to cookie/storage access permissions |

Token support may vary by browser and version. Check compatibility and test on the browsers your product supports.

### 3.1. allow-scripts does not imply allow-same-origin

Configuration:

```html
<iframe src="/untrusted-widget" sandbox="allow-scripts"></iframe>
```

allows JavaScript to run in the frame, yet the document still has an opaque origin. Scripts do not inherently have permission to access the DOM of a parent sharing the same URL as a normal same-origin document would.

This is a commonly used configuration when interactive content is needed while keeping the origin boundary created by sandbox. However, the frame can still perform behaviors allowed by sandbox or other policies; sandbox should not be treated as a replacement for all permission controls.

### 3.2. allow-same-origin does not grant script execution

Configuration:

```html
<iframe src="/untrusted-widget" sandbox="allow-same-origin"></iframe>
```

keeps the document's normal origin without lifting script restrictions. Without allow-scripts, scripts remain blocked by sandbox.

For cross-origin URLs, allow-same-origin only preserves that URL's own origin; SOP still prevents the frame from accessing the parent's DOM.

### 3.3. Combining allow-scripts and allow-same-origin

This configuration requires careful evaluation:

```html
<iframe
  src="/untrusted-widget"
  sandbox="allow-scripts allow-same-origin">
</iframe>
```

If the frame content is same-origin with the parent, scripts inside the frame can receive same-origin privileges and access the parent's DOM. In certain same-origin configurations, that content can access its containing iframe element, remove the sandbox attribute, and navigate/reload to escape sandbox restrictions.

Therefore, HTML documentation warns against combining these two tokens for same-origin content when isolation is the goal. If an application needs to run third-party scripts or untrusted content, serve the content on a separate origin and grant only minimal permissions.

## 4. Sandbox origin and the Same-Origin Policy

### 4.1. Parent cannot read the DOM of an opaque-origin frame

Suppose parent and iframe share the same URL:

```html
<iframe id="child" src="/child.html" sandbox="allow-scripts"></iframe>
```

Because sandbox creates an opaque origin, the parent cannot access the internal DOM as it would with a normal same-origin iframe:

```js
const frame = document.getElementById("child");

// Accessing the frame's document will be blocked by SOP.
console.log(frame.contentWindow.document.body);
```

The browser will throw a security error when code attempts to read a cross-origin document. The parent can still hold a contentWindow reference and exchange messages via postMessage.

### 4.2. Child cannot read the parent DOM either

Scripts in a sandboxed frame with an opaque origin cannot access the parent's DOM merely because the two initial URLs match:

```js
// Running inside a sandboxed frame without allow-same-origin:
console.log(parent.document.body);
```

SOP applies based on the document's effective origin after sandboxing. Matching URLs do not remove an opaque origin.

### 4.3. about:blank and srcdoc

Certain special URLs have inherited origin behavior under normal conditions:

- about:blank typically inherits the origin of its creator/opener.
- srcdoc typically uses the origin of the embedding document that created it.

When these documents are inside a sandboxed iframe lacking allow-same-origin, sandbox can still force them into an opaque origin. Do not infer origin solely from the displayed URL string; evaluate sandbox flags and document creation context.

### 4.4. document.domain is not a fix

document.domain was previously used to relax SOP between certain subdomains, but it has been deprecated and is not a solution for opaque origins. An opaque document cannot use document.domain to turn itself into a normal origin or become same-origin with its parent.

Modern design should use explicit origins, postMessage with proper validation, or narrowly scoped communication APIs instead of relaxing boundaries with document.domain.

## 5. "null" serialization and web APIs

### 5.1. "null" is a representation, not an identity

An opaque origin typically serializes to the string "null". For example, a script inside a sandboxed frame can inspect:

```js
console.log(location.origin); // "null" in an opaque document
```

This string contains no hostname, port, or scheme. Many other types of documents can also have opaque origins and serialize identically, depending on context and browser.

Do not use the following condition as a trust allowlist:

```js
if (event.origin === "null") {
  // Wrong: does not prove the sender is the expected frame.
}
```

If an application accepts messages from any sender whose serialized origin is "null", it can mistakenly trust unrelated opaque documents.

### 5.2. Request Origin can be null

A request originating from an opaque-origin document may send the header:

```http
Origin: null
```

A server may observe this value in certain CORS requests or requests carrying an Origin header. null does not identify which website initiated the request.

Do not configure a server to reflect arbitrary Origins into Access-Control-Allow-Origin. In particular, do not treat Origin: null as a trusted client and do not enable credentialed CORS for it simply to make an embedded app work.

### 5.3. Opaque origin and storage

An opaque document lacks a stable origin tuple to serve as a storage key like a normal HTTP(S) website. APIs like localStorage may throw a SecurityError when accessed from an opaque origin; behavior and limits of each storage API may differ by browser.

Do not rely on localStorage/sessionStorage to persist state for a sandboxed opaque-origin document. If the frame needs data, pass the minimal required data over a clearly designed message channel or use a backend/API with restricted permissions.

### 5.4. Cookies are not governed solely by the origin string

An opaque origin does not mean the browser has no cookie jar or that every request is guaranteed to carry no cookies. Whether cookies are sent also depends on the target URL, credentials mode, SameSite context, Secure, third-party cookie controls, and browser privacy policies.

For fetch from a sandboxed document:

- credentials: "same-origin" does not automatically send credentials to URLs that are cross-origin with the opaque environment origin.
- credentials: "include" requests sending credentials under include mode, yet remains subject to cookie rules, SameSite, CORS, and third-party cookie controls.
- Navigations or form submissions follow different cookie-sending rules than the Fetch API.

Do not use sandbox origin as the sole mechanism to protect session cookies. Secure cookie configuration and server-side permission/CSRF checks remain necessary.

## 6. Sandbox, CORS, and requests from frames

### 6.1. CORS controls reading responses

CORS decides whether cross-origin JavaScript may read a response. It is not a mechanism that prevents every cross-origin request from being sent.

A sandboxed frame may have its origin restricted while still being able to send certain requests via forms, navigation, images, or fetch depending on permissions and policies. If the response lacks appropriate CORS headers, scripts might not be able to read the response, yet the request may still have reached the server.

### 6.2. Do not broadly allowlist Origin: null

Dangerous configuration example:

```http
Access-Control-Allow-Origin: null
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Content-Type
```

If a server allows null with credentials, many types of opaque-origin documents can fall into the permitted group. An attacker could create another opaque context and attempt to call the endpoint; whether it is exploitable still depends on cookies, request mode, SameSite, third-party cookie policy, and other controls.

Use explicit origin allowlists whenever possible. If sandboxed content must be supported, consider a separate origin with an explicit domain name instead of relying on the null string.

### 6.3. Form requests and CSRF still need protection

Even when CORS stops scripts from reading responses, the browser can send state-changing requests via forms or navigation if the endpoint accepts them. Therefore:

- Do not change state via GET.
- Use CSRF tokens for cookie-authenticated requests as appropriate.
- Check Origin/Referer against an exact allowlist when possible.
- Consider Fetch Metadata as an additional layer.
- Enforce server-side authentication and authorization for every operation.
- Do not rely on CORS as CSRF protection.

Sandbox is a layer for reducing a document's privileges; it does not prove that every request from a frame is harmless.

## 7. postMessage with sandboxed opaque-origin frames

postMessage is a common mechanism for parent and iframe to exchange data when SOP prevents direct DOM access. With opaque origins, attention is required on both the sending and receiving sides.

### 7.1. event.origin can be "null"

In the parent:

```js
window.addEventListener("message", (event) => {
  console.log(event.origin);
});
```

Messages from an opaque-origin frame may have event.origin === "null". That value cannot be used to authenticate the frame's identity, because many different opaque origins share the same serialization.

### 7.2. Checking source and schema

The parent can verify whether event.source is the expected iframe's WindowProxy, then strictly validate the message schema:

```js
const frame = document.getElementById("preview-frame");

window.addEventListener("message", (event) => {
  if (event.source !== frame.contentWindow) {
    return;
  }

  // event.origin may be "null" for an opaque origin.
  // Do not treat this string as a trusted identity.
  const message = event.data;

  if (
    message === null ||
    typeof message !== "object" ||
    Array.isArray(message) ||
    message.type !== "PREVIEW_READY"
  ) {
    return;
  }

  // Only process low-privilege messages with an explicit schema.
});
```

event.source helps distinguish the intended browsing context from other windows, though a WindowProxy can persist across navigations. Thus, source and schema checks are input-limiting measures, not cryptographic proof that the document inside is still the expected version.

If strong origin identity verification is needed, use a frame on a dedicated, stable origin so exact event.origin checking is possible.

### 7.3. Sending messages to an opaque origin

With a normal origin, the sender should specify an exact target origin:

```js
frame.contentWindow.postMessage(
  { type: "SET_THEME", theme: "dark" },
  "https://widget.example.net"
);
```

With an opaque origin, there is no concrete origin tuple for the sender to use as targetOrigin. In this case, the value "*" must be used:

```js
frame.contentWindow.postMessage(
  { type: "SET_THEME", theme: "dark" },
  "*"
);
```

Wildcards reduce guarantees about the recipient at the moment of message delivery: the frame may have navigated to another document while still using that WindowProxy. Therefore:

- Send only non-sensitive, low-privilege data.
- Do not send access tokens, session secrets, or private data using a wildcard.
- Design messages with a narrow schema, not allowing the child to request arbitrary actions.
- If sensitive data must be sent, use a stable separate origin and exact target origin, or redesign the authentication flow.

### 7.4. Do not use "null" instead of a handshake

A handshake where the parent only checks event.origin === "null" does not authenticate the frame. If an opaque frame contains untrusted content, the parent should treat every message as untrusted input, check source, schema, size, state, and limit permitted actions.

Do not grant strong capabilities merely because a message has a type name like READY or AUTHENTICATED. Any script inside the frame can send those strings.

## 8. Secure embedding architecture

### 8.1. Serving untrusted content from a separate origin

A generally stronger design places embedded content on a separate hostname, for example:

```text
Main application: https://app.example.com
Preview content:  https://preview.example.net
```

Then embed with sandbox and grant only necessary permissions:

```html
<iframe
  src="https://preview.example.net/render/123"
  sandbox="allow-scripts"
  referrerpolicy="no-referrer"
  title="Content preview">
</iframe>
```

The frame has an opaque origin because allow-same-origin is missing. A separate origin also helps separate cookies, storage, and other policies at the hostname level. However, DNS, cookie domains, CORS, CSP, resources, and access permissions for the separate origin must still be configured properly.

If content only needs static rendering, omit allow-scripts. If forms, popups, or downloads are required, evaluate each token and grant only the needed permissions.

### 8.2. Using CSP to restrict embedded documents

The parent can restrict iframe sources using:

```http
Content-Security-Policy: frame-src https://preview.example.net
```

This is a directive on the parent controlling which documents can be loaded into frames. On the embedded content side, frame-ancestors controls which websites are allowed to embed it:

```http
Content-Security-Policy: frame-ancestors https://app.example.com
```

The two directives have different control directions:

- parent's frame-src: where the parent can load frames from.
- child's frame-ancestors: who is allowed to embed the child.

The iframe's sandbox attribute and CSP are layers that can work together. The CSP sandbox response directive can also apply sandbox flags to a document; inspect actual response headers if the system uses it.

### 8.3. Granting permissions based on minimum need

Do not copy a broad token list across all iframes. For example:

- Display-only widget: do not grant scripts, forms, popups, or top navigation.
- Interactive preview: may need allow-scripts, while keeping an opaque origin.
- Dedicated form: consider allow-forms only with appropriate CSRF/authentication.
- Content needing its own origin: prefer a separate hostname and review allow-same-origin carefully.
- Third-party content: avoid sharing the same origin as an application holding sensitive sessions and data.

Document the reason for each token. Unnecessary permissions reduce isolation effectiveness.

## 9. Local lab: observing opaque origin

This lab illustrates how an iframe sharing the same URL host as its parent still has an opaque origin when allow-same-origin is missing. Run over local HTTP to have a stable origin; avoid relying on differing behavior under file://.

### 9.1. Create two files in the same directory

Create parent.html:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Sandbox origin lab</title>
</head>
<body>
  <h1>Parent document</h1>
  <pre id="parent-result"></pre>

  <iframe
    id="child"
    src="/child.html"
    sandbox="allow-scripts"
    title="Opaque-origin child">
  </iframe>

  <script>
    const output = document.getElementById("parent-result");
    const frame = document.getElementById("child");

    output.textContent =
      "Parent origin: " + location.origin;

    window.addEventListener("message", (event) => {
      if (event.source !== frame.contentWindow) return;

      output.textContent +=
        "\nMessage origin: " + event.origin +
        "\nMessage data: " + JSON.stringify(event.data);
    });
  </script>
</body>
</html>
```

Create child.html:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Sandboxed child</title>
</head>
<body>
  <p>Child document</p>
  <script>
    parent.postMessage({
      type: "CHILD_READY",
      childOrigin: location.origin
    }, "*");

    try {
      parent.document.body;
      document.body.dataset.parentReadable = "yes";
    } catch (error) {
      document.body.dataset.parentReadable = "no";
      console.log("Parent DOM blocked:", error.name);
    }
  </script>
</body>
</html>
```

### 9.2. Run a local server

In the directory containing both files, run any local static server, for example Node:

```js
const http = require("node:http");
const fs = require("node:fs");
const path = require("node:path");

const root = process.cwd();

http.createServer((req, res) => {
  const pathname = new URL(req.url, "http://127.0.0.1:8080").pathname;
  const name = pathname === "/" ? "parent.html" : pathname.slice(1);
  const file = path.join(root, name);

  if (!["parent.html", "child.html"].includes(name)) {
    res.writeHead(404).end();
    return;
  }

  fs.readFile(file, (error, content) => {
    if (error) {
      res.writeHead(404).end();
      return;
    }

    res.writeHead(200, {
      "Content-Type": "text/html; charset=utf-8",
      "Cache-Control": "no-store"
    });
    res.end(content);
  });
}).listen(8080, "127.0.0.1");
```

Open http://127.0.0.1:8080/. Parent and child share the same normal URL origin before considering sandbox, but child is forced into an opaque origin because sandbox lacks allow-same-origin.

### 9.3. Observe the results

In DevTools:

1. Open the Console for the parent and the frame.
2. Check location.origin of parent and child.
3. Child may report "null"; parent reports http://127.0.0.1:8080.
4. Parent receives a message with event.origin equal to "null" and event.source equal to the iframe's WindowProxy.
5. Child cannot read parent.document due to SOP.
6. Remove the sandbox token or add allow-same-origin and reload to compare.
7. Try adding allow-scripts allow-same-origin on the same origin in the lab environment and observe warnings/risks; do not use that configuration for untrusted content.

Exact results of certain storage or cookie APIs may vary across browsers. Use origin, SOP, and message events as the primary evidence of the experiment.

## 10. Common configuration mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming same-host URL means a sandboxed frame is always same-origin | Ignores opaque origin imposed by sandbox | Inspect sandbox flags before concluding origin |
| Thinking allow-scripts automatically allows parent DOM access | Confuses script execution permission with same-origin permission | Only allow-same-origin preserves normal origin |
| Granting allow-scripts allow-same-origin to untrusted same-origin content | Frame may gain same-origin privileges and escape sandbox in some configurations | Use a separate origin or remove one of the two permissions |
| Trusting event.origin === "null" | Many opaque origins serialize to null | Check source, schema, and limit permissions; do not treat null as identity |
| Sending tokens with targetOrigin "*" | Messages can reach another document after navigation | Do not send secrets; use a stable origin and explicit target origin |
| Allowing CORS Origin: null with credentials | Opens access to many opaque-origin contexts | Allowlist explicit origins; avoid broadly allowing null |
| Thinking CORS stops requests from being sent | Form/navigation requests can still reach the server | Implement CSRF protection and server-side validation |
| Thinking opaque origin means requests cannot be sent | Frame can still issue requests per sandbox/policy | Check individual APIs and request modes |
| Using storage as if the frame had a normal origin | APIs may throw SecurityError or behave unexpectedly | Do not depend on storage in an opaque-origin frame |
| Granting all sandbox tokens for convenience | Opens forms, popups, downloads, or navigation | Grant minimal permissions by feature |

## 11. Checklist for reviewing iframe sandbox

Before embedding content, check:

1. **Content source:** Who controls the frame's HTML, scripts, URLs, and resources?
2. **Origin:** What is the frame's effective origin after applying sandbox flags?
3. **Opaque origin:** Should an opaque origin be kept by omitting allow-same-origin?
4. **Scripts:** Does the frame genuinely need JavaScript?
5. **Same-origin pair:** Are allow-scripts and allow-same-origin being combined for same-origin content?
6. **Navigation:** Does the frame need popups, top navigation, or downloads?
7. **Forms:** Does the frame submit forms, and can requests alter state?
8. **Storage:** Does the frame rely on localStorage, IndexedDB, or cookies?
9. **CORS:** Does the server have an exact allowlist and avoid trusting Origin: null?
10. **postMessage:** Are event.source, origin when verifiable, schema, size, and message permissions checked?
11. **Target origin:** Are explicit target origins used for normal-origin frames, and are secrets avoided when targeting opaque origins via *?
12. **CSP:** Does the parent have an appropriate frame-src; does the child have an appropriate frame-ancestors?
13. **Cookie/session:** Do cookies have appropriate Secure, HttpOnly, SameSite; do endpoints have CSRF and authorization?
14. **Testing:** Have navigation, storage, messages, and real requests been tested on target browsers?

## 12. Review questions

1. What is an opaque origin and when does a sandboxed iframe create one?
2. Why can an iframe with the same URL as its parent still be cross-origin after sandboxing?
3. What is the difference between allow-scripts and allow-same-origin?
4. Does allow-same-origin make an iframe on a different hostname same-origin with its parent?
5. Why does event.origin === "null" not authenticate a sender?
6. Which string can two different opaque origins both serialize to?
7. Why must the parent use targetOrigin "*" when sending a message to an opaque-origin frame?
8. What risk does a wildcard target origin create if the frame navigates before receiving the message?
9. Why is allow-scripts allow-same-origin dangerous for untrusted same-origin frames?
10. Is CORS Access-Control-Allow-Origin: null a safe allowlist?
11. Why does CORS not replace CSRF protection?
12. Does a sandbox opaque origin guarantee no request carries cookies?
13. Which two directions do frame-src and frame-ancestors control?
14. When should a separate origin be used for embedded content?

**Guided answers:** (1) A unique origin without a scheme/host/port tuple; sandbox lacking allow-same-origin can create it. (2) Sandbox changes the document's origin to opaque. (3) allow-scripts enables script execution; allow-same-origin keeps the normal origin. (4) No, it only preserves the frame URL's origin. (5) Different opaque origins serialize to null. (6) "null". (7) There is no concrete origin tuple to specify as an exact target origin. (8) The message could be delivered to another document that replaced the frame. (9) Scripts with same-origin permissions can access the parent/iframe element and in some configurations remove the sandbox and reload. (10) No. (11) CORS mainly controls reading responses, not blocking outgoing requests. (12) No; cookies also depend on target URL, credentials, SameSite, and browser policies. (13) frame-src restricts frame sources loaded by the parent; frame-ancestors restricts who can embed the child. (14) When untrusted content needs scripts or needs cookies/storage and origin separated from the main application.

## 13. References

- [WHATWG HTML — The iframe element](https://html.spec.whatwg.org/multipage/iframe-embed-object.html#the-iframe-element): Sandbox attribute and restriction tokens.
- [WHATWG HTML — Origin](https://html.spec.whatwg.org/multipage/browsers.html#origin): Browsing context origin and opaque origin.
- [MDN — iframe: sandbox](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/iframe#sandbox): Sandbox tokens and warnings regarding allow-scripts with allow-same-origin.
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): Access rules between origins.
- [MDN — Window.postMessage()](https://developer.mozilla.org/en-US/docs/Web/API/Window/postMessage): Sending messages across browsing contexts and verifying sources.
- [MDN — MessageEvent.origin](https://developer.mozilla.org/en-US/docs/Web/API/MessageEvent/origin): Origin serialization of a message sender.
- [MDN — CORS](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): Cross-origin response sharing mechanism.
- [W3C — Content Security Policy Level 3](https://www.w3.org/TR/CSP3/): frame-src, frame-ancestors, and CSP sandbox.
- [OWASP — HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html): Client-side storage and web security considerations.

**Connection to the web security model:** Sandbox can turn an iframe document into an opaque origin, causing SOP to treat it as a separate principal even when the initial URL matches the parent. "null" serialization is not an identity; CORS, cookies, and postMessage must be designed around that limitation. Keep sandbox permissions minimal, avoid combining allow-scripts with allow-same-origin for untrusted same-origin content, and use a separate stable origin when authenticated data exchange is required.
