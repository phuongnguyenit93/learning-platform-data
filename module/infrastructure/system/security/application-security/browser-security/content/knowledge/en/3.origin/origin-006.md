# Origin Serialization: Representing Origins in the Browser and HTTP

## 1. What Is Origin Serialization?

In the web security model, an **origin** is the identity used to decide whether documents and scripts may access each other. When the browser needs to expose an origin on a JavaScript property, transmit an origin in an HTTP header, or communicate between windows, it must convert the internal origin value into a string. This process is called **origin serialization**.

For a standard origin from HTTP(S), that string has the form:

```text
<scheme>://<host>[:<non-default-port>]

https://app.example.com
https://app.example.com:8443
http://localhost:3000
```

For an **opaque origin** (an origin that cannot be represented as a standard scheme/host/port tuple), the serialization result is the literal string **`"null"`**.

> **Key takeaway:** Serialization is a representation of an origin for exchange or observation. The string representation is not the complete security state of a document. In particular, `"null"` does not uniquely identify a single opaque origin and does not mean JavaScript `null`.

This lesson belongs to the **Origin** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. Understanding serialization helps accurately analyze the browser–origin–cookie–web application boundary, enabling proper CORS design, SOP protection, `postMessage` validation, and risk assessment for CSRF, XSS, clickjacking, and mechanisms like CSP, Trusted Types, and security headers.

After this lesson, you will be able to:

- Explain the difference between a **tuple origin**, an **opaque origin**, and a serialized origin string.
- Determine serialization outputs yourself for HTTP(S) URLs, default ports, `blob:` URLs, `data:` URLs, and several special contexts.
- Distinguish `URL.origin`, the actual origin of a `Document`, the HTTP `Origin` header, and `MessageEvent.origin`.
- Write safe origin allowlists for CORS/`postMessage`, and understand why `Origin: null` should not be granted access.
- Verify cases hands-on using DevTools and a local server.

## 2. An Internal Origin Is Not Necessarily a String

According to the HTML Standard, origins have two main forms:

| Origin Type | Nature | When Serialized |
|---|---|---|
| **Tuple origin** | A tuple consisting of scheme, host, port, and a domain component tied to the legacy `document.domain` mechanism | `scheme://host`, plus `:port` if port is not `null` in the tuple |
| **Opaque origin** | A special internal identity that cannot be reconstructed by parsing a URL string | Literally the string `"null"` |

### 2.1. Tuple Origin: Scheme + Host + Port

For standard HTTP(S) URLs, the three origin-identifying components are:

- **Scheme:** `http` and `https` are two distinct values.
- **Host:** domain name or IP address normalized by the URL parser; different subdomains typically produce different origins.
- **Port:** connection port; when the port matches the scheme's default, the URL parser typically represents it as `null` in the normalized URL state.

Example:

```text
URL:       https://user:pass@SHOP.example.com:443/orders?id=5#top
Origin:    https://shop.example.com

Excluded:
- username/password
- path: /orders
- query: ?id=5
- fragment: #top
- trailing / after hostname
```

Components omitted from the serialized origin do not contribute to origin differences. Still, they play their own roles in routing, logging, resource access, and application security.

### 2.2. Opaque Origin: An Identity Not Reconstructed from a String

Some documents have an **opaque origin**, commonly seen with `data:` documents or iframes sandboxed without `allow-same-origin`. The browser manages opaque origin identities internally. When serialized:

```text
Opaque origin A ──serialize──> "null"
Opaque origin B ──serialize──> "null"
```

A and B can be **two completely different opaque origins**, even though the resulting string is `"null"` for both. Comparing serialized strings is therefore insufficient to conclude they are same-origin. Nor is an opaque origin inherently "same-origin" with any tuple origin.

Distinguish these three values carefully:

```js
const serialized = new URL("data:text/plain,hello").origin;

console.log(serialized);            // "null"
console.log(typeof serialized);     // "string"
console.log(serialized === "null"); // true
console.log(serialized === null);   // false
```

`"null"` is **a four-character string**, completely different from `null` (JavaScript's absent/missing value).

## 3. Serialization Algorithm per HTML Standard

Conceptually, the algorithm can be described as follows:

1. If the input is an opaque origin, return **`"null"`**.
2. If the input is a tuple origin, start with **scheme**.
3. Append **`"://"`**.
4. Append the **serialized host**.
5. If **port is not `null`** in the tuple, append **`":"`** and the port number.
6. Return the result.

```mermaid
flowchart TD
    A["Internal origin"] --> B{"Opaque origin?"}
    B -- Yes --> N["String 'null'"]
    B -- No --> T["Tuple origin"]
    T --> H["scheme + '://' + serialized host"]
    H --> P{"port != null?"}
    P -- Yes --> C["Append ':' + port"]
    P -- No --> R["Return string"]
    C --> R
```

**Subtlety:** The rule of *omitting default ports* largely comes from the **URL parsing/normalization** step before the origin is formed. The serialization step itself only checks whether port in the tuple is `null`. The `domain` component of a tuple origin (related to the deprecated `document.domain` API) **is not inserted into the serialization string**.

### 3.1. Components Typically Normalized

When calling `new URL(...)`, the web platform parses and normalizes the URL before you read `.origin`:

- Scheme and DNS hostnames are typically lowercased.
- Default ports are stripped from the normalized URL form: `http:80` and `https:443`.
- Internationalized domain names may be represented in ASCII/Punycode.
- IPv6 addresses retain square brackets when appearing in the host.
- Path, query, fragment, and userinfo do not appear in the serialized origin.

Do not construct origin strings manually by concatenating `protocol + "//" + hostname` arbitrarily, as it is easy to miss ports, host normalization, and special schemes.

## 4. Example Table: URLs and Serialized Origins

The table below illustrates `new URL(input).origin` values in modern browsers for common cases.

| Input URL | `URL.origin` | Explanation |
|---|---|---|
| `https://shop.example.com/orders?id=1#top` | `https://shop.example.com` | Drops path, query, fragment |
| `https://SHOP.example.com:443/a` | `https://shop.example.com` | Normalizes host; HTTPS uses default port |
| `http://shop.example.com:80/a` | `http://shop.example.com` | HTTP uses default port 80 |
| `https://shop.example.com:8443/a` | `https://shop.example.com:8443` | Preserves non-default port |
| `http://shop.example.com/a` | `http://shop.example.com` | Scheme differs from HTTPS, so different origin |
| `https://user:pass@shop.example.com/private` | `https://shop.example.com` | Excludes userinfo from origin |
| `https://api.example.com` | `https://api.example.com` | Different subdomain produces different host |
| `https://[2001:db8::1]:8443/a` | `https://[2001:db8::1]:8443` | IPv6 preserves square brackets |
| `data:text/html,Hello` | `null` | Opaque origin, result is **string** `"null"` |
| `blob:https://shop.example.com/1234` | `https://shop.example.com` | `blob:` can derive origin from its inner URL |

**Exceptions to remember:**

- `file:` has browser/implementation-dependent origin rules; many browsers use an opaque origin. Do not treat a value observed on one machine as a universal guarantee across all browsers.
- `blob:` is not opaque by default: a blob URL created from an HTTP(S) document typically binds to the origin of the environment that created it. A blob URL from an opaque context can serialize to `"null"`.
- `about:blank` or `about:srcdoc` requires distinguishing the **origin of a standalone URL** from the **actual origin of a document** created within a parent/creator context.

### 4.1. Run Directly in DevTools

Open any page over HTTP(S), go to DevTools → **Console**, and run:

```js
const cases = [
  "https://SHOP.example.com:443/orders?id=1#top",
  "https://shop.example.com:8443/orders",
  "http://shop.example.com:80/a",
  "https://user:pass@shop.example.com/private",
  "https://api.example.com/a",
  "https://[2001:db8::1]:8443/a",
  "data:text/html,Hello",
  "blob:https://shop.example.com/1234",
  "about:blank",
];

console.table(cases.map((input) => ({
  input,
  serializedOrigin: new URL(input).origin,
})));
```

Observe `about:blank` in the table: when you construct a standalone `URL` object from that string, `.origin` is typically `"null"`. However, an **`about:blank` iframe document** created by a normal parent page can **inherit the parent's origin**. Therefore, reading the origin of a `URL` is not enough to deduce the exact security origin of every `Document`.

## 5. Distinguishing Four Common Places Serialized Origins Appear

A value looking like `https://app.example.com` can appear in several contexts, but its meaning and the party responsible for verifying it differ.

| Where Observed | What the Value Represents | Characteristics |
|---|---|---|
| `new URL(text).origin` | Origin computed from the **parsed URL** | Does not necessarily reflect the actual origin of a specially created Document |
| `location.origin` | Origin value represented by the `Location` interface in the current context | For special documents, you must understand inherited origins and sandboxing, not just look at the address |
| HTTP request `Origin` header | Initiating origin/context of the request per Fetch rules and privacy protections | May be absent or `null`; not sent on every request |
| `MessageEvent.origin` | Serialized origin of the `postMessage` sender at the time of sending | May be `"null"`; must also check `source` and message content |

### 5.1. URL Origin Differs from Document Origin in Inherited Contexts

For example, a page at `https://app.example.com` creates an iframe without its own navigated URL yet:

```html
<iframe id="child"></iframe>
<script>
  const child = document.getElementById("child");

  // The initial about:blank document typically inherits the parent's origin.
  child.contentWindow.document.body.textContent =
    "The parent page can edit this iframe's DOM";

  // This is only the origin computed from the about:blank URL string.
  console.log(new URL("about:blank").origin); // "null"
</script>
```

The DOM read/write succeeds in this example because of **origin inheritance from context**, not because two URL strings share the same host. If the iframe has a sandbox that disallows same-origin, the outcome will differ.

Do not conclude "an about:blank document always has origin null" or "a URL with host A guarantees the document has origin A." When controlling access, you must account for document creation rules, sandboxing, redirects, and the current context.

### 5.2. HTTP `Origin` Header

A request from `https://shop.example.com/cart` to an API may carry the header:

```http
GET /account HTTP/1.1
Host: api.example.com
Origin: https://shop.example.com
```

`Origin` excludes `/cart`, query, and fragment because it indicates the **origin of the sending environment**, not the path of the page the user is on. The browser sets this header according to Fetch rules; frontend scripts cannot freely set `Origin` using `fetch`.

Some scenarios can produce the header value:

```http
Origin: null
```

This can result from an opaque initiating source (such as a `data:` document or sandbox) or privacy/request-context rules. **Do not assume all requests with `Origin: null` come from the same place or hold the same privileges.**

`Origin` is not necessarily present on every request: method, mode (`cors`/`no-cors`), policies, and special cases affect whether the header is sent. Absence of the header must be handled as a separate state; it is different from the string `"null"`.

### 5.3. `MessageEvent.origin` When Receiving `postMessage`

`postMessage` passes data between windows/frames under web platform rules. The receiver sees:

```js
window.addEventListener("message", (event) => {
  console.log("Serialized sender origin:", event.origin);
  console.log("Sender window:", event.source);
  console.log("Payload:", event.data);
});
```

If the sender is a normal tuple origin, `event.origin` might be `"https://pay.example.com"`. If the sender has an opaque origin, `event.origin` might be `"null"`.

**Do not grant permissions to an iframe based solely on `event.origin === "null"`.** Many untrusted sources can create opaque documents and produce that same string. Even when `event.origin` is a specific permitted string, you still need to check `event.source`, `event.data` structure, and business permissions.

## 6. Why Serialized `"null"` Has Special Security Significance

### 6.1. Multiple Different Sources Share the `"null"` Representation

For example:

```text
data:text/html,...                ─┐
iframe sandbox="allow-scripts"  ──┼──serialize──> "null"
some file: contexts               ─┘
```

Matching representations **are not proof of being same-origin**.

A sandboxed iframe with `allow-scripts` but **without `allow-same-origin`** can execute scripts in an opaque origin. Those scripts can still fire `postMessage` or attempt network requests within applicable restrictions. If an API allows all `Origin: null`, a malicious page can try to exploit this behavior.

### 6.2. Dangerous CORS Configuration with `Access-Control-Allow-Origin: null`

Example response:

```http
Access-Control-Allow-Origin: null
Access-Control-Allow-Credentials: true
```

This configuration can allow JavaScript from contexts with serialized origin `"null"` to read responses if the related CORS/credential conditions are met. For sensitive data, this is a **major risk**: an attacker can easily spin up an opaque document.

**Do not include `"null"` in a CORS allowlist for private data.** If a system must support apps running from `file:` or sandboxes, design dedicated authentication and distribution flows, generally preferring to serve the app from a specific HTTPS origin rather than widening CORS permissions to all opaque origins.

### 6.3. `"null"` Is Neither a Wildcard Nor a Domain

These three responses have different meanings:

| Header | Meaning |
|---|---|
| `Access-Control-Allow-Origin: https://app.example.com` | Allows JavaScript from a specific serialized origin to read the response per CORS rules |
| `Access-Control-Allow-Origin: *` | Allows origins in general to read the response in **non-credentialed** cases per CORS |
| `Access-Control-Allow-Origin: null` | Allows sources with serialized origin `"null"`; **should not be used for sensitive data** |

Do not add quotation marks inside HTTP header values, such as `Access-Control-Allow-Origin: "null"` or `Access-Control-Allow-Origin: "https://app.example.com"`; CORS syntax uses unquoted token/origin values, not quoted JSON strings.

## 7. CORS: Matching Serialized Origins Properly

CORS is a policy that lets scripts from other origins read HTTP responses when the server actively grants permission. When using an allowlist, the server can compare the **serialized `Origin` value sent by the browser** against a set of valid origins.

### 7.1. Server-Side Allowlist Example

The following snippet uses the Node.js HTTP module with no framework dependencies:

```js
import http from "node:http";

const allowedOrigins = new Set([
  "https://app.example.com",
  "https://admin.example.com:8443",
]);

http.createServer((req, res) => {
  const requestOrigin = req.headers.origin;

  // CORS response varies by Origin => signal caches appropriately.
  res.setHeader("Vary", "Origin");

  if (
    typeof requestOrigin === "string" &&
    allowedOrigins.has(requestOrigin)
  ) {
    res.setHeader("Access-Control-Allow-Origin", requestOrigin);
    // Only enable the line below if the API genuinely needs credentialed requests:
    // res.setHeader("Access-Control-Allow-Credentials", "true");
  }

  res.setHeader("Content-Type", "application/json; charset=utf-8");
  res.end(JSON.stringify({ message: "CORS example" }));
}).listen(8001, "127.0.0.1");
```

Explanation:

- The allowlist contains **full origins** (scheme/host/port), not URLs with paths.
- Exact matching will not accidentally accept `https://app.example.com.attacker.test`.
- `"null"` is not granted access; requests missing an `Origin` header also receive no CORS grant.
- `Vary: Origin` helps caches understand that responses depend on the request origin.
- `Access-Control-Allow-Credentials: true` is only needed if supporting credentialed response reads; when enabled, a specific allowed origin must be used, never `*`. How cookies are sent also depends on `SameSite`, `Secure`, request configuration, and browser policy.

This is a minimal example for **simple GET response reading**. Real APIs may need to handle `OPTIONS` preflight, `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`, caching, errors, authentication, and authorization. CORS **is not an authentication mechanism**; non-browser clients can craft arbitrary HTTP headers, so the server must still check permissions separately.

### 7.2. Unsafe Checks

```js
// WRONG: accepts attacker.example.com or hosts with prepended prefixes.
origin.endsWith("example.com");

// WRONG: "https://app.example.com.attacker.test" shares the same prefix.
origin.startsWith("https://app.example.com");

// WRONG: opaque origins do not identify a trusted source.
origin === "null";

// WRONG: reflecting any Origin alongside credentials.
response.setHeader("Access-Control-Allow-Origin", origin);
response.setHeader("Access-Control-Allow-Credentials", "true");
```

If you genuinely need to permit multiple subdomains, you must have dedicated subdomain registration/control policies, parse URLs carefully, assess takeover risks, and grant permissions only to the necessary subdomains. For a small set, the easiest approach to audit is an **exact origin allowlist**.

### 7.3. Why Cannot CORS Replace CSRF Tokens?

Suppose a browser is logged into `https://bank.example.com` and a malicious page causes it to send a money-transfer request. CORS can stop the malicious page's script from **reading the response**, yet certain cross-origin requests can still **be sent**. Therefore:

- For state-changing operations: use a **server-validated CSRF token**, check `Origin`/`Referer` per policy, and configure appropriate `SameSite` cookies.
- Do not treat `Origin` as user authentication: the header can be absent on some requests and spoofed by non-browser clients.
- Do not grant access just for `Origin: null`; this is not a trusted identity.
- You can add Fetch Metadata checks such as `Sec-Fetch-Site` to strengthen defense.

## 8. `postMessage`: Using Origin Serialization to Verify the Sender

Consider `https://shop.example.com` embedding a payment iframe from `https://pay.example.net`.

**The iframe side** sends a message to the parent's specific origin:

```js
window.parent.postMessage(
  { type: "PAYMENT_READY", version: 1 },
  "https://shop.example.com"
);
```

**The parent page** verifies before processing:

```js
const paymentFrame = document.getElementById("payment-frame");

window.addEventListener("message", (event) => {
  if (event.origin !== "https://pay.example.net") return;
  if (event.source !== paymentFrame.contentWindow) return;

  const message = event.data;
  if (
    !message ||
    message.type !== "PAYMENT_READY" ||
    message.version !== 1
  ) {
    return;
  }

  console.log("Payment frame is ready");
});
```

**Rule:** the sender specifies an exact `targetOrigin`; the receiver checks `event.origin` and `event.source`, validates data structure, and enforces business controls. Do not use `*` for confidential messages when the exact destination origin is known.

If a frame has an opaque origin, a unique source cannot be identified using serialized `"null"`. When communication is unavoidable, verify the window object, use a pre-designed exchange protocol, nonces/capabilities, and limit shared data; avoid sending secrets via a wildcard `targetOrigin`.

**Navigation note:** `event.origin` reflects the sender's origin at the time of sending. A window can navigate afterward, so do not use a single message check to blindly trust all future messages or state.

## 9. Origin Serialization Differs from Cookie Scope and Same-Site

The following two URLs are **cross-origin** due to port:

```text
http://app.example.com:3000
http://app.example.com:4000
```

However, cookies do not use port as a scope boundary like SOP does: matching cookies for the same hostname/path/scheme can be sent on both ports depending on cookie attributes and browser policies. Therefore, **different serialized origins do not mean cookies are isolated by port**.

Similarly:

```text
https://shop.example.com
https://api.example.com
```

These two URLs are **cross-origin**, yet can be **same schemeful site** because both use HTTPS and have the registrable domain `example.com`. A cookie with `Domain=example.com` (if valid) can apply across multiple subdomains; a host-only cookie binds only to the host that set it. Cookie rules, `SameSite`, `Secure`, `HttpOnly`, `Path`, Partitioned cookies, and browser-specific restrictions all require separate evaluation.

| Question | Concept/Mechanism Needed |
|---|---|
| Can a script read another document's DOM or response? | Origin, SOP, CORS |
| Are two URLs considered same-site in cookie policies? | Schemeful site and eTLD+1 |
| Will a cookie be sent in a request? | Domain/host-only, Path, Secure, SameSite, partitioning, browser policies |
| May an iframe embed a sensitive page? | CSP `frame-ancestors` and/or `X-Frame-Options` |
| Can untrusted data cause XSS? | Output encoding, sanitization, CSP, Trusted Types |
| Do two documents share a renderer process? | Browser process-allocation policy and Site Isolation |

Origin serialization frequently appears in checks for these policies, yet it **does not replace** separate rules for authentication, cookies, sandboxing, authorization, and data validation.

## 10. Hands-On Verification in the Browser

### Exercise A — Observing Normalization and Serialized `"null"`

In DevTools → Console, run the snippet from Section 4.1. Answer:

1. Why do URLs with `:443` and without `:443` produce the same HTTPS origin string?
2. Why does `https://shop.example.com` differ from `http://shop.example.com`?
3. Does `new URL("data:text/html,Hello").origin` return type `string` or JavaScript `null`?
4. Must `blob:https://shop.example.com/1234` necessarily return `"null"`?

**Expected results:** Both HTTPS URLs are equivalent after default-port normalization; HTTP/HTTPS differ in scheme; opaque origins serialize to the string `"null"`; a blob URL bound to an HTTP(S) tuple origin can serialize to the corresponding tuple origin.

### Exercise B — Opaque Origin in a Sandboxed Iframe

Create `sandbox-origin.html` with the following contents:

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Observe opaque origin</title>
</head>
<body>
  <h1>Parent document</h1>
  <iframe id="demo" sandbox="allow-scripts"></iframe>

  <script>
    const frame = document.getElementById("demo");

    window.addEventListener("message", (event) => {
      if (event.source !== frame.contentWindow) return;
      if (event.data?.type !== "OPAQUE_ORIGIN_PROBE") return;

      console.log("event.origin:", event.origin); // "null"
      console.log("typeof:", typeof event.origin); // "string"
    });

    frame.srcdoc =
      "<script>parent.postMessage({type:'OPAQUE_ORIGIN_PROBE'}, '*')<\/script>";
  </script>
</body>
</html>
```

Run an HTTP server in the directory containing the file:

```bash
python -m http.server 8000 --bind 127.0.0.1
```

Open `http://127.0.0.1:8000/sandbox-origin.html` and DevTools → Console. The message from the iframe is expected to have `event.origin === "null"` even though the parent page's URL is HTTP.

**Explanation:** Because the iframe has `sandbox="allow-scripts"`, scripts are permitted to execute; without `allow-same-origin`, the document inside the iframe is placed in an opaque origin. Adding `allow-same-origin` to the sandbox changes that behavior; avoid combining `allow-scripts` and `allow-same-origin` arbitrarily with same-origin embedded content, as it can weaken sandbox effectiveness.

This observation only verifies **serialization of an opaque origin**. It does not prove whether the iframe shares or does not share an OS process with the parent page.

### Exercise C — CORS Allowlist with Two Ports

Create `cors-server.mjs`:

```js
import http from "node:http";

const allowedOrigins = new Set(["http://127.0.0.1:8000"]);

http.createServer((req, res) => {
  const origin = req.headers.origin;

  res.setHeader("Content-Type", "application/json; charset=utf-8");
  res.setHeader("Vary", "Origin");

  if (typeof origin === "string" && allowedOrigins.has(origin)) {
    res.setHeader("Access-Control-Allow-Origin", origin);
  }

  res.end(JSON.stringify({
    receivedOrigin: origin ?? null,
    message: "API from port 8001",
  }));
}).listen(8001, "127.0.0.1", () => {
  console.log("API: http://127.0.0.1:8001");
});
```

In a second terminal, run:

```bash
node cors-server.mjs
```

In the Console of `http://127.0.0.1:8000/sandbox-origin.html` (selecting the **parent page context**, not the iframe), run:

```js
fetch("http://127.0.0.1:8001/api")
  .then((response) => response.json())
  .then(console.log)
  .catch(console.error);
```

Expected results:

- The request carries `Origin: http://127.0.0.1:8000` (the parent page); the server receives that exact string.
- The server returns `Access-Control-Allow-Origin: http://127.0.0.1:8000`, so the script can read the response.
- Change `allowedOrigins` to an empty set, restart the server, and run `fetch` again: the network request can complete, yet **JavaScript is blocked from reading the response** by CORS.
- If you try the request from the **opaque iframe context**, `Origin` may be `null`. The server does not grant CORS to `null`. Note that the Console tool lets you choose the active frame; verify which context your script is running in.

Stop both servers when finished. This example demonstrates origin checking when reading responses; expanding to credentialed or non-simple requests requires corresponding handling.

## 11. Common Mistakes to Avoid

| Misconception / Misconfiguration | Accurate Understanding and Fix |
|---|---|
| "The origin is the full URL." | Origin is typically just scheme + host + port; path/query/fragment are not serialized. |
| "`https://example.com/` is the same allowlist value as `https://example.com`." | Serialized origins have no trailing slash; configure the exact origin format. |
| "Port does not matter because the hostname is the same." | SOP checks port; only **default** ports are normalized away from display. |
| "`null` means no origin and is therefore trustworthy." | `"null"` is a serialized representation of an opaque origin or certain privacy cases; do not use it to grant access. |
| "Two serialized origins both equal to `null` are same-origin." | Distinct opaque origins can serialize identically yet do not share an identity. |
| "You can use `new URL("about:blank").origin` to know the origin of every about:blank iframe." | Document origin can be inherited from creator/parent; also affected by sandboxing. |
| "`Origin` is always present on every HTTP request." | The header appears only per specific request rules and policies; a missing header differs from `Origin: null`. |
| "CORS stops all CSRF." | CORS primarily governs response read access; CSRF requires server-side protection. |
| "You can trust `event.origin === "null"`." | You must validate the source window, protocol, and payload; never trust solely on this string. |
| "Cookies, SOP, and Site Isolation use the same origin boundary." | Cookies have their own scope; SOP uses origin; Site Isolation uses browser implementation policies. |

## 12. Security Checklist When Using Serialized Origins

1. **Identify the exact input:** Are you comparing an internal origin, `URL.origin`, the HTTP `Origin`, or `event.origin`? Each context has its own rules.
2. **Use exact origins:** Allowlists include scheme + host + port where needed; do not include paths, unchecked host wildcards, trailing slashes, or untrusted prefixes.
3. **Handle `"null"` cautiously:** Do not treat it as a unique identity; avoid permitting `Access-Control-Allow-Origin: null` for sensitive data.
4. **Distinguish missing headers:** Do not equate a missing `Origin` with the string `"null"`, and do not rely solely on `Origin` as authentication.
5. **Apply CORS properly:** Match against an allowlist, set `Vary: Origin` when responses vary by origin; handle credentials and preflight separately when needed.
6. **Protect messages:** Specify an exact `targetOrigin` whenever possible; validate `event.origin`, `event.source`, schema, and business permissions.
7. **Do not omit other defenses:** CSRF tokens and SameSite cookies for CSRF, DOM injection controls/CSP/Trusted Types for XSS, and `frame-ancestors` for clickjacking.
8. **Verify empirically:** Inspect Network → Request Headers/Response Headers, Console, and the selected frame context; test default-port URLs, custom ports, sandboxes, `data:`, and iframes.

## 13. Review Questions

1. What problem does origin serialization solve? Why cannot the resulting string reconstruct an opaque origin?
2. What does `new URL("https://APP.example.com:443/cart?q=1").origin` return? Why?
3. Compare `https://app.example.com` and `https://app.example.com:8443`: are they same-origin?
4. Two different sandboxed iframes both emit `event.origin === "null"`; does this prove they are same-origin?
5. What is the difference between `new URL("about:blank").origin` and the actual origin of an about:blank iframe created from a parent page?
6. Why can `Access-Control-Allow-Origin: null` be dangerous for an API containing personal data?
7. Why cannot a valid `Origin` header replace authentication, authorization, and CSRF tokens?
8. Are cookies for the same hostname on different ports necessarily isolated like SOP?

**Guided answers:** (1) Converts an internal origin into a string; an opaque origin cannot be reconstructed from `"null"`. (2) `https://app.example.com` due to lowercase normalization, default port normalization, and omitting path/query. (3) No, different ports. (4) No. (5) A document's origin can be inherited; standalone URL text lacks that context. (6) An attacker can create an opaque-origin context and try reading responses granted by CORS to `null`. (7) The header is a browser context signal, not proof of client identity or user authorization. (8) No; cookie matching does not use port the way SOP does.

## 14. References

- [WHATWG HTML Standard — Origins](https://html.spec.whatwg.org/multipage/browsers.html#origin): Definitions of tuple/opaque origins, origin comparison, and the serialization algorithm.
- [MDN — URL: origin property](https://developer.mozilla.org/en-US/docs/Web/API/URL/origin): Examples of URL normalization, blob URLs, and `file:` cases.
- [MDN — Origin HTTP header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Origin): `Origin` syntax and cases with `null` or missing headers.
- [MDN — Access-Control-Allow-Origin](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Access-Control-Allow-Origin): How to allowlist origins, warnings about `null`, and `Vary: Origin`.
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): SOP, inherited origins, and cross-document interactions.
- [MDN — Window.postMessage](https://developer.mozilla.org/en-US/docs/Web/API/Window/postMessage): Validating `targetOrigin`, `event.origin`, and message sources.
- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html) and [CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): Application-side defenses alongside browser policies.

**Conclusion:** Origin serialization provides a standard representation of origin identity in JavaScript, HTTP, and frame messaging. For tuple origins, the representation uses normalized scheme/host/port; for opaque origins, the `"null"` result carries no identity sufficient to authenticate a source. Applying these principles properly is essential for configuring CORS safely, validating `postMessage`, and avoiding confusion among origin, site, cookie, and browser process boundaries.
