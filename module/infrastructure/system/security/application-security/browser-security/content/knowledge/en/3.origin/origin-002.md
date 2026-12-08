# Scheme, Host, Port: The Three Components Defining a Web Page's Origin

## 1. Why Must We Distinguish Scheme, Host, and Port?

When opening a web page, the browser must answer a fundamental question: **whose resources is JavaScript on this page allowed to read and interact with?** For standard HTTP(S) URLs, the concept of **origin** is one of the primary bases for making that decision.

An origin consists of exactly three components:

> **Origin = (scheme, host, port)**

For example, the URL `https://shop.example.test:8443/products?id=10` has the origin:

- **Scheme:** `https`
- **Host:** `shop.example.test`
- **Port:** `8443`

The path `/products`, query `?id=10`, and fragment (if any) do not participate in identifying the origin.

This lesson belongs to the **Origin** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. The goal is to grasp accurately how the browser parses, normalizes, and compares these three components, thereby understanding the Same-Origin Policy (SOP), CORS, and boundaries related to cookies, iframes, JavaScript, and APIs. This is foundational knowledge for defending against XSS, CSRF, and clickjacking, as well as configuring CSP, Trusted Types, and security headers: every mechanism must be applied to the right boundary.

After studying this lesson, you should be able to:

1. Parse a URL and identify its scheme, host, port, path, query, and fragment.
2. Determine whether two URLs are **same-origin** or **cross-origin**, including cases with default ports or normalized hosts.
3. Distinguish origin from site, domain, cookie scope, and server-side access permissions.
4. Explain why differing origins affect DOM and response read permissions without necessarily preventing requests from being sent.
5. Verify results yourself using `URL.origin`, DevTools, and two servers running on different ports.

## 2. URL Structure and Where Origin Sits

Consider the URL:

~~~text
https://alice:secret@portal.example.test:8443/admin/report?year=2026#summary
|---| |------------| |-----------------| |--| |-----------| |-------| |-----|
scheme    userinfo          host          port     path          query   fragment
~~~

Clear breakdown:

| Component | Example Value | Part of Origin? | Meaning |
| --- | --- | --- | --- |
| Scheme | `https` | **Yes** | Protocol or URL scheme being used. |
| Username/password in URL | `alice:secret` | **No** | Userinfo data per URL syntax; secrets should not be placed in URLs. |
| Host | `portal.example.test` | **Yes** | Target hostname or IP address. |
| Port | `8443` | **Yes** | Port the URL references. |
| Path | `/admin/report` | No | Resource location within the origin. |
| Query | `year=2026` | No | URL parameters. |
| Fragment | `summary` | No | Identifier for a section within a document, not sent as part of a standard HTTP request. |

Example from JavaScript:

~~~js
const u = new URL(
  "https://portal.example.test:8443/admin/report?year=2026#summary"
);

console.log(u.protocol); // "https:"
console.log(u.hostname); // "portal.example.test"
console.log(u.port);     // "8443"
console.log(u.host);     // "portal.example.test:8443"
console.log(u.origin);   // "https://portal.example.test:8443"
console.log(u.pathname); // "/admin/report"
console.log(u.search);   // "?year=2026"
console.log(u.hash);     // "#summary"
~~~

**Naming notes in the URL API:**

- `hostname` represents the host **without the port**.
- `host` on a `URL` object contains the host and **non-default port if present**.
- `origin` is the normalized origin representation, typically formatted as `scheme://host[:port]`.
- `protocol` is returned with a trailing colon, such as `"https:"`. When referring to the scheme in prose, we usually write `https`.

Do not parse URLs for security by manually calling `split("://")` or slicing strings at `:`. URLs can also include userinfo, IPv6, trailing dots, Unicode characters, and normalization rules; use a standard URL parser.

### 2.1. Origin Is Not the Full URL

The following two URLs are **same-origin** even though they lead to different resources:

~~~text
https://portal.example.test/users/1?tab=profile#contact
https://portal.example.test/admin/settings?mode=advanced
~~~

The paths `/users/1` and `/admin/settings` **do not** create separate security boundaries in the browser. When same-origin, JavaScript can generally interact with same-origin resources under applicable policies; the server must still check who may view profiles and who may edit administrative settings.

Paths and frontend configuration do not replace **authorization**. A cookie with `Path=/admin` also does not create a separate origin or an isolated JavaScript environment.

## 3. Scheme: The First Part of the Boundary

The **scheme** precedes the `:` in a URL, such as `http:` and `https:`. When comparing origins of standard web URLs, **a different scheme means a different origin**, even if the host and port look related.

| URL A | URL B | Result |
| --- | --- | --- |
| `http://shop.example.test` | `https://shop.example.test` | **Cross-origin** due to different scheme. |
| `https://shop.example.test/items` | `https://shop.example.test/login` | **Same-origin** because scheme, host, and port are equivalent. |
| `https://shop.example.test:443` | `http://shop.example.test:443` | **Cross-origin** despite sharing port number `443`. |

`http` and `https` are two distinct schemes; `https` provides transport protection via TLS, whereas plain `http` does not. Migrating to HTTPS changes the URL's origin boundary if the application previously ran on HTTP. Certain sensitive behaviors also require a **secure context**, evaluated under separate rules; do not assume that being "same-origin" is enough for permission to use the camera or microphone.

The browser may **block mixed content** when an HTTPS page requests certain HTTP resources. This is an additional policy, not an origin-definition rule. Even when a request is blocked as mixed content, the two URLs still have distinct origins via their schemes.

### 3.1. Scheme Case Sensitivity

The URL parser normalizes the scheme of web URLs to lowercase:

~~~js
new URL("HTTPS://shop.example.test/cart").origin
// "https://shop.example.test"
~~~

Thus `HTTPS://shop.example.test` and `https://shop.example.test` have the same origin after standard parsing. Do not compare origins using raw URL strings before normalization.

### 3.2. Schemes Outside HTTP(S)

The tuple rule is typically taught for **HTTP(S)**. Do not mechanically apply the three-part split to every URL type:

- `data:` typically has an **opaque origin**, not an origin determined by a host.
- `blob:` created inside an HTTP(S) origin typically carries the origin of the environment that created the blob URL.
- `about:blank` may inherit an origin from the context that created it; you cannot determine it fully just by looking at the string `about:blank`.
- `file:` has browser- and context-dependent origin handling; do not use it as a standard model for testing web security permissions.

These cases are analyzed specifically in Section 7.

## 4. Host: The Target Name Identity, Not the Physical Machine Address

A **host** in a web URL can be:

- A domain name, such as `app.example.test`.
- An IPv4 address, such as `127.0.0.1`.
- An IPv6 address enclosed in square brackets per URL syntax, such as `[::1]`.

The host is the origin-identifying component after the URL is parsed. **Two hostnames pointing to the same server or the same IP address are not automatically same-origin.**

Examples:

| URL | Relationship to `https://app.example.test` | Reason |
| --- | --- | --- |
| `https://app.example.test/v1` | Same-origin | Only path changes. |
| `https://api.example.test` | Cross-origin | Different hostname. |
| `https://example.test` | Cross-origin | Dropping a subdomain also produces a different host. |
| `https://APP.EXAMPLE.TEST` | Same-origin | DNS hosts are normalized to lowercase. |
| `https://app.example.test.` | Cross-origin in the standard URL model | The trailing dot may be preserved in the host representation; do not use identical DNS resolution as the basis for origin comparison. |

### 4.1. Subdomains Do Not Inherit Origin Privileges

`https://store.example.test` and `https://admin.example.test` are **two different origins**, even if owned by the same organization. JavaScript on the `store` page does not have permission to read the DOM of the `admin` document just because both hosts share the `example.test` suffix.

Conversely, a legacy app at `https://app.example.test/legacy` and a new page at `https://app.example.test/secure` are still same-origin: **path is not an isolation boundary for JavaScript**. If content with different trust levels must run independently, consider separate origins along with appropriate data-exchange and authentication mechanisms.

### 4.2. Normalized Hosts

The URL parser normalizes several forms of host representation:

- DNS hostnames are converted to lowercase.
- Internationalized domain names may be converted to their corresponding ASCII form (IDNA/Punycode).
- IP addresses have their own parsing and normalization rules.
- A scheme's default port is omitted from the canonical URL representation, even though the port remains a logical component of the origin.

Example:

~~~js
const a = new URL("https://APP.EXAMPLE.TEST:443/catalog");
console.log(a.hostname); // "app.example.test"
console.log(a.port);     // "" because 443 is the default port for HTTPS
console.log(a.origin);   // "https://app.example.test"
~~~

Do not treat two domains resolving to the same IP address as an origin equality check. If you grant permissions based on DNS or string suffixes, an application may mistakenly accept an attacker's host such as `app.example.test.attacker.test`.

### 4.3. Localhost and Loopback Addresses

The following URLs are **not automatically same-origin**:

~~~text
http://localhost:3000
http://127.0.0.1:3000
http://[::1]:3000
~~~

They have different hosts even though in many environments all point to the local machine. This is a common testing pitfall when an app is opened via `localhost` while the API or cookies are configured for `127.0.0.1`. CORS, cookies, and read permissions may behave differently than expected.

## 5. Port: The Frequently Overlooked Component

The **port** is the port number after the host in a URL, such as `:3000`, `:8080`, or `:8443`. Two URLs with the **same scheme, same host, and different ports** are **cross-origin**.

~~~text
http://localhost:3000     → origin A
http://localhost:4000     → origin B
~~~

Even though both run on the same machine, a page on port 3000 does not automatically get permission to read the DOM or API responses from port 4000.

### 5.1. Default Ports and Explicit Ports

For common web schemes:

| Scheme | Default Port |
| --- | ---: |
| `http` | `80` |
| `https` | `443` |

Therefore, these pairs are same-origin:

~~~text
http://app.example.test        == http://app.example.test:80
https://app.example.test       == https://app.example.test:443
~~~

However, these pairs are **cross-origin**:

~~~text
https://app.example.test       != https://app.example.test:8443
http://app.example.test:443    != https://app.example.test:443
~~~

In JavaScript, the `URL.port` property returns an empty string when the port is omitted **or** when the port explicitly matches the default and has been normalized:

~~~js
console.log(new URL("https://app.example.test").port);     // ""
console.log(new URL("https://app.example.test:443").port); // ""
console.log(new URL("https://app.example.test:8443").port); // "8443"
~~~

An empty value for `URL.port` **does not** mean "no port exists"; the origin still has effective port `443` for HTTPS and `80` for HTTP.

### 5.2. Port in Origin vs. Port in Cookies

Cookies are not restricted by port the way SOP is. A cookie matching a host may be sent to services on different ports of the **same host**, depending on cookie attributes, scheme, context, and browser policies. For example, running two apps on `localhost` on different ports **does not** isolate cookies by port.

This often causes confusion: **origin-scoped storage and DOM** generally separate port 3000 and port 4000; **cookies** evaluate host/domain/path and related attributes rather than using port as an independent boundary.

## 6. Exact Rules for Determining Same-Origin

For two HTTP(S) URLs parsed according to the URL Standard:

> **Same-origin if and only if scheme is equivalent, host is equivalent, and effective port is equivalent.**

This can be expressed as:

~~~text
origin(A) == origin(B)
    ⇔ scheme(A) == scheme(B)
      AND host(A) == host(B)
      AND effectivePort(A) == effectivePort(B)
~~~

Effective port means the explicit port, or the scheme's default port when the URL omits an explicit port.

Taking `https://shop.example.test` as the base URL:

| URL Compared | Same-origin? | Deciding Component |
| --- | --- | --- |
| `https://shop.example.test` | **Yes** | Identical tuple. |
| `https://shop.example.test/products/7` | **Yes** | Path does not count. |
| `https://shop.example.test/?q=a#top` | **Yes** | Query and fragment do not count. |
| `HTTPS://SHOP.EXAMPLE.TEST` | **Yes** | Scheme and host are normalized to lowercase. |
| `https://shop.example.test:443` | **Yes** | Port 443 is the default port for HTTPS. |
| `https://shop.example.test:444` | No | Different port. |
| `http://shop.example.test` | No | Different scheme. |
| `http://shop.example.test:443` | No | Different scheme, despite the same port number 443. |
| `https://api.example.test` | No | Different host/subdomain. |
| `https://example.test` | No | Different host. |
| `https://shop.example.test.evil.test` | No | Different host; a long name prefix/suffix does not imply trust. |
| `https://shop.example.test.` | No | Canonical URL host with a trailing dot differs from a host without a trailing dot. |

### Three-Question Flowchart

~~~mermaid
flowchart TD
    A["Two parsed HTTP(S) URLs"] --> B{"Same scheme?"}
    B -- "No" --> X["Cross-origin"]
    B -- "Yes" --> C{"Same normalized host?"}
    C -- "No" --> X
    C -- "Yes" --> D{"Same effective port?"}
    D -- "No" --> X
    D -- "Yes" --> E["Same-origin"]
~~~

This is a **URL origin comparison**, not yet a conclusion about whether a request is authenticated, authorized, receives cookies, or is allowed to be embedded.

### 6.1. Why Not Use Hand-Rolled String Comparisons?

The following checks are all error-prone:

~~~js
// Wrong: substring check can accept app.example.test.attacker.test.
candidateHost.includes("example.test");

// Wrong: comparing full URLs causes different paths/queries to be treated as different origins.
urlA === urlB;

// Wrong: ignoring port causes localhost:3000 and localhost:4000 to be treated as same-origin.
new URL(urlA).hostname === new URL(urlB).hostname;
~~~

When you need to determine the **origin relationship of two standard HTTP(S) URLs** in a JavaScript environment, use the URL parser:

~~~js
function sameHttpOrigin(left, right) {
  const a = new URL(left);
  const b = new URL(right);

  if (!["http:", "https:"].includes(a.protocol)) return false;
  if (!["http:", "https:"].includes(b.protocol)) return false;
  return a.origin === b.origin;
}

console.log(
  sameHttpOrigin(
    "https://SHOP.example.test:443/a",
    "https://shop.example.test/b"
  )
); // true

console.log(
  sameHttpOrigin(
    "http://localhost:3000",
    "http://localhost:4000"
  )
); // false
~~~

**Limitation:** This illustrative function is intended only for standard HTTP(S) URLs. It does not fully model cases where an origin can be an **opaque origin** with its own internal identity, or document creation contexts like `about:blank` and `sandbox`. When validating cross-origin messages, use `event.origin` and the `event.source` object in context rather than substituting an arbitrary URL-string comparison function.

## 7. When an Origin Is Not a Standard Tuple

The concept of an **opaque origin** is very important: some documents have a special origin that is not equivalent to any standard web `(scheme, host, port)` tuple.

| Document Source | Typical Origin Behavior | Caveat |
| --- | --- | --- |
| Standard HTTP(S) page | Tuple origin from scheme, host, port | Can be compared via normalized tuple. |
| `data:text/html,...` | Typically an opaque origin | Does not automatically inherit permissions of the page that embedded it. |
| `iframe sandbox` without `allow-same-origin` | Typically placed in an opaque origin | Even if the URL looks like a same-host URL, the document can still be isolated. |
| `about:blank` created by a page | May inherit the origin of the context that created it | Must consider how the document was created and its context. |
| `blob:` created from an HTTP(S) context | Typically tied to the origin of the context that created the blob URL | Do not treat `blob:` simply as a new host. |
| `file:` | Has browser-dependent rules | Do not rely on it to design production web policies. |

When an opaque origin needs to be **serialized** into a string for display in certain APIs, the result can be `"null"`. That **does not** mean all documents displaying `"null"` share an origin or share privileges. Distinct opaque origins can still be cross-origin with each other.

For example, a sandboxed iframe:

~~~html
<iframe
  src="https://widget.example.test/preview"
  sandbox="allow-scripts"
  title="Preview"
></iframe>
~~~

Because `allow-same-origin` is absent, the iframe document's origin is restricted by the sandboxing mechanism. If the iframe needs to communicate with the parent page, use `postMessage` and strictly verify the message source; do not blindly accept all messages with `event.origin === "null"`.

**Do not try to "relax" origins using `document.domain`.** This mechanism is deprecated, has security side effects, and does not work as a general solution for modern APIs or isolation models. New designs should use explicit origins and cross-context messaging protocols.

## 8. How Does the Origin Tuple Affect the Same-Origin Policy?

The **Same-Origin Policy (SOP)** is the set of browser rules that restrict interactions between origins. It is particularly important for **data read access** and **DOM access**, but it does not mean "cross-origin cannot send any requests at all."

Suppose we have:

~~~text
Page A: https://app.example.test/
Page B: https://api.example.test/data
Page C: https://app.example.test:8443/
~~~

Both B and C are cross-origin relative to A: B has a different host; C has a different port.

| JavaScript/Browser Action from A | Same-origin | Cross-origin |
| --- | --- | --- |
| Read an iframe's DOM | Usually allowed unless restricted by additional policies | Typically blocked by SOP. |
| Access `localStorage` | Scoped to the document's origin, within current policy limits | Not shared by default. |
| Send request via `fetch` | Normal; still subject to CSP, network, auth | Can be sent; **reading the response** is usually governed by CORS. |
| Submit an HTML form to another URL | Allowed | Also generally allowed; CSRF is a separate concern. |
| Load images, stylesheets, or scripts from another URL | Usually allowed | Usually allowed under corresponding loading/embedding rules. |
| Read JSON response with JavaScript | Possible if endpoint allows and request succeeds | Requires CORS for read permission in standard cases. |

A same-origin URL only addresses the **document origin relationship**. Permission to view customer data, update products, or perform admin actions must be **verified by the server** through authentication and authorization.

### 8.1. Why Does Loading External Scripts Require Extra Care?

~~~html
<script src="https://cdn.vendor.test/widget.js"></script>
~~~

Even though `cdn.vendor.test` is a different origin, JavaScript loaded via a standard `<script src>` **runs with the privileges of the embedding page**, rather than automatically inside a CDN sandbox origin. Therefore, third-party scripts can introduce XSS or supply-chain risks inside the application's trusted origin.

Appropriate mitigations depending on context: allow only necessary script sources via CSP `script-src`, consider SRI for static assets, and move less-trusted content into a cross-origin/sandboxed iframe. Trusted Types help govern dangerous DOM sinks, but they do not turn a third-party script into an isolated application.

### 8.2. Why Do Different Paths Not Create New Boundaries?

~~~text
https://app.example.test/user
https://app.example.test/admin
~~~

The two pages are same-origin. Do not rely on the idea that "code at `/user` cannot touch `/admin`." Hiding admin buttons, adding path prefixes, or scoping cookies with `Path` are not substitutes for server-side authorization checks.

## 9. Origin in CORS and API Communication

CORS (**Cross-Origin Resource Sharing**) lets the server specify which origins the browser should allow JavaScript to **read cross-origin responses** from.

For example, a frontend app at `https://app.example.test` reads an API at `https://api.example.test`:

~~~http
GET /v1/profile HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
~~~

The `Origin` header carries the **origin of the request initiator** in applicable contexts, without path, query, or fragment. A valid HTTP(S) Origin value looks like `https://app.example.test` or `https://app.example.test:8443` when using a non-default port.

The API server can allow a specific origin:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
~~~

If cookies or required credentials are used in a CORS request, the server typically needs the appropriate headers:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

When JavaScript sends credentials cross-origin, the code can use:

~~~js
fetch("https://api.example.test/v1/profile", {
  credentials: "include"
});
~~~

Several important rules:

1. If allowing CORS with credentials, do not use `Access-Control-Allow-Origin: *` for that response. Specify the allowed origin and set `Access-Control-Allow-Credentials: true` accordingly.
2. With a dynamic allowlist, compare the **full, normalized origin**, including scheme/host/port. Avoid string-suffix comparisons or automatically reflecting every `Origin` value.
3. `Vary: Origin` is a useful signal for caches when response content or headers vary by the allowed origin.
4. Some requests must be **preflighted** with `OPTIONS`; simple requests or ordinary HTML forms can be sent without a preflight.
5. The `Origin` header may be absent or have the value `null` in certain contexts. The server should not trust `null` as a reliable origin identity.
6. `curl` and non-browser clients are not subject to SOP/CORS the way web page JavaScript is. Do not treat CORS as server-side authentication or data access control.

**Bottom line:** A CORS error in the Console usually means JavaScript was denied permission to **read** the response; the request may already have been sent and processed. State-changing functionality needs CSRF protection, authentication, and authorization directly on the backend.

### 9.1. CORS Differs from CSP `connect-src`

- **CORS:** The API responds to tell the browser which origins have permission to read the response under the CORS protocol.
- **CSP `connect-src`:** The application page restricts which connection targets its JavaScript is allowed to initiate using certain APIs, such as `fetch`/XHR/WebSocket.

Example of a frontend policy allowing connections only to its own API:

~~~http
Content-Security-Policy: default-src 'self'; connect-src 'self' https://api.example.test
~~~

This header is set by the **frontend application** to restrict connections; the API side still needs valid CORS and authorization checks. The two policies complement each other on opposite sides of the boundary.

## 10. Origin, Site, and Cookie: Three Concepts Not to Mix Up

**Origin** evaluates scheme + host + port. **Site** in the *schemeful same-site* model primarily evaluates scheme and registrable domain (per the Public Suffix List). Subdomains can be **cross-origin yet same-site**.

| Two URLs | Origin Relationship | Site Relationship |
| --- | --- | --- |
| `https://app.example.test` and `https://api.example.test` | Cross-origin | Same-site |
| `https://app.example.test` and `https://app.example.test:8443` | Cross-origin | Same-site |
| `https://app.example.test` and `http://app.example.test` | Cross-origin | Cross-site under schemeful model |
| `https://app.example.test` and `https://other.test` | Cross-origin | Cross-site |

This directly affects cookie security:

- **`SameSite`** governs cookie transmission based on same-site/cross-site context and certain navigation/request rules; it is **not** an origin comparison that includes port.
- **`Domain`** determines which hosts can receive a cookie; a host-only cookie does not automatically extend to all subdomains.
- **`Path`** limits the request path for sending a cookie, but is not a strong JavaScript privilege boundary.
- **`Secure`** requires a secure transport condition per browser rules; **`HttpOnly`** prevents JavaScript from reading the cookie via `document.cookie`.
- Cookies are not isolated by port; certain storage mechanisms like `localStorage` are isolated by origin, alongside modern partitioning rules.

Example of a session cookie with a narrow host scope:

~~~http
Set-Cookie: __Host-session=opaque-value; Secure; HttpOnly; Path=/; SameSite=Lax
~~~

The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` attribute in supporting browsers, helping reduce the risk of cookie scope leaking to other subdomains. However, this cookie is **not** a standalone anti-CSRF solution; the server must still perform the necessary checks.

### 10.1. Common Subdomain Mistake

Suppose the main app runs at `https://app.example.test` and an older, less-controlled app runs at `https://legacy.example.test`. The two pages are **cross-origin** yet **same-site**. If `legacy` suffers XSS or is compromised, setting `SameSite=Lax` or `SameSite=Strict` alone may not block certain same-site requests to the target system.

Anti-CSRF defenses must properly account for flows, tokens, request origin, server authorization, and cookie scope; **cross-origin** does not automatically mean **cross-site**, and same-site does not mean "trusted."

## 11. Practice A: Determining Origin with JavaScript

Open DevTools → **Console** on a web page and run:

~~~js
const examples = [
  "https://shop.example.test",
  "https://shop.example.test:443/cart",
  "https://shop.example.test:8443/cart",
  "HTTPS://SHOP.EXAMPLE.TEST/path",
  "http://shop.example.test:80",
  "http://shop.example.test:443",
  "https://api.example.test",
  "http://localhost:3000",
  "http://localhost:4000",
  "http://127.0.0.1:3000"
];

console.table(
  examples.map((input) => {
    const u = new URL(input);
    return {
      input,
      scheme: u.protocol,
      hostname: u.hostname,
      port: u.port || "(default)",
      origin: u.origin
    };
  })
);
~~~

Conclusions you should observe firsthand:

- `https://shop.example.test` and the URL with `:443` produce the **same** `origin`.
- The HTTPS URL with `:8443` produces a **different origin**.
- Uppercase hosts or schemes are normalized.
- `http://shop.example.test:80` has a **different** origin from HTTPS on the same host.
- `localhost:3000` and `localhost:4000` have different origins, despite having the same hostname.
- `localhost` and `127.0.0.1` have different origins, even though both usually refer to the local machine.

Using `new URL()` also shows exactly which ports get normalized. Do not infer the effective port solely from `u.port === ""`.

## 12. Practice B: Observing Two Origins on the Same Machine

The experiment below uses **two test servers you control**:

- **Frontend:** `http://localhost:3000`
- **API:** `http://localhost:4000`

You can use existing web development tools to run each server. Configure the API with a `GET /hello` endpoint that returns JSON and **initially returns no CORS headers**. To make observation easier, the API should log incoming requests.

### Step 1 — See the Exact Tuple

In the frontend page's Console, run:

~~~js
console.log(location.origin); // "http://localhost:3000"
console.log(new URL("http://localhost:4000/hello").origin);
// "http://localhost:4000"
~~~

The two origins differ **solely because of the port**.

### Step 2 — Send a Cross-Origin Request

~~~js
fetch("http://localhost:4000/hello")
  .then((r) => r.json())
  .then(console.log)
  .catch((err) => console.error("Fetch failed:", err));
~~~

Observe in **Network** and **Console**:

- Without valid CORS headers from the API, JavaScript typically hits a CORS-related error and cannot read the response body.
- The Network tab or API logs may show that the request **was sent and processed**.
- Blocking response reads does not mean the browser necessarily stops all requests from being sent.

### Step 3 — Allow the Exact Origin

On the API endpoint, add response headers:

~~~http
Access-Control-Allow-Origin: http://localhost:3000
Vary: Origin
~~~

Reload the frontend and call `fetch`. With the response and other policies unchanged, JavaScript can read the JSON. If you switch the frontend to `http://localhost:3001` while the API only permits `:3000`, reading the response from the new origin is denied.

**Do not misinterpret:** This experiment uses a simple GET request with no cookies required. If you try adding methods/headers that trigger preflight or credentials, the browser may send an `OPTIONS` request and require additional CORS headers. Inspect every request in Network to determine what occurred.

### Step 4 — Distinguish Read Permission from Business Authorization

Suppose the API has an endpoint to update an address. Configuring CORS to allow origin `:3000` **does not** grant every user from that frontend permission to edit addresses. The backend must still authenticate the session, check record ownership, apply anti-CSRF protection when using appropriate cookie mechanisms, and validate business data. These controls operate independently of origin comparison.

## 13. Practice C: Iframes and the DOM Read Boundary

Suppose you control two HTML pages at `http://localhost:3000` and `http://localhost:4000`. The page on port 3000 embeds an iframe on port 4000:

~~~html
<iframe
  id="external"
  src="http://localhost:4000/"
  title="Cross-origin test page"
></iframe>
~~~

In the parent page's Console, after the iframe finishes loading:

~~~js
const frame = document.querySelector("#external");

try {
  console.log(frame.contentWindow.document.title);
} catch (err) {
  console.log("Cannot read cross-origin DOM:", err.name);
}
~~~

The browser is expected to deny direct access because the iframe and parent page differ in **port**, making them cross-origin. Exact behavior depends on the browser and additional policies.

For controlled communication, use `postMessage`:

~~~js
frame.contentWindow.postMessage(
  { type: "ping" },
  "http://localhost:4000"
);
~~~

The iframe side must validate `event.origin`, `event.source`, and the payload before processing; the parent page must do the same when receiving a reply. **Providing a messaging channel does not mean granting cross-origin DOM read access.**

An iframe may also be subject to `sandbox` restrictions, CSP `frame-ancestors`, and isolation-related headers. For instance, an embedded page can block framing from all origins with:

~~~http
Content-Security-Policy: frame-ancestors 'none'
~~~

This is a defense against **clickjacking**, distinct from SOP's origin tuple comparison. It controls **which pages may embed the document**, whereas SOP governs many forms of **cross-document access**.

## 14. Origin Review Checklist for Security Audits

Use the checklist below whenever there is a new frontend, new API, new subdomain, or new development port:

- [ ] Identify the scheme, host, and **effective port** of every URL.
- [ ] Normalize URLs with a standard parser; do not compare using domain string suffixes.
- [ ] Separate path/query/fragment from the origin tuple; enforce business authorization on the server.
- [ ] Determine **same-origin** vs. **cross-origin** relationships first, then separately evaluate **same-site/cross-site**.
- [ ] For cross-origin APIs, configure CORS on a full-origin allowlist; verify credentialed and preflight cases.
- [ ] Check cookies by host/domain/path, `Secure`, `HttpOnly`, and `SameSite`; do not treat port as a cookie boundary.
- [ ] When using iframes, verify SOP, `sandbox`, `postMessage`, CSP `frame-ancestors`, and embedding permissions.
- [ ] For external scripts, remember `<script src>` scripts generally inherit the embedding page's privileges; consider CSP/SRI and origin separation by trust level.
- [ ] When encountering `data:`, `blob:`, `about:blank`, `file:`, or sandboxed documents, inspect the **origin context** instead of trying to split a tuple.
- [ ] In DevTools, cross-check the page address, `Origin` request header, CORS response headers, and whether the actual request reached the server.

### Pitfalls to Avoid

| Statement | True or False? | Explanation |
| --- | --- | --- |
| "Different `/admin` path means different origin." | **False** | Path is not part of the tuple. |
| "`https://example.test` has a different origin from `https://example.test:443`." | **False** | `443` is the default port for HTTPS. |
| "`localhost:3000` and `localhost:4000` are on the same machine, so they are same-origin." | **False** | Different ports. |
| "`http` and `https` on the same host are always same-origin." | **False** | Different schemes. |
| "Two subdomains on the same site are always same-origin." | **False** | Different hosts, even if same-site. |
| "Cookies and localStorage always isolate identically." | **False** | Cookies do not separate by port like origin-based storage. |
| "CORS blocks all cross-origin requests." | **False** | CORS primarily governs JavaScript's permission to read responses. |
| "A same-origin API does not need authorization checks." | **False** | Business authorization belongs on the server. |
| "All origins serialized to `null` are the same origin." | **False** | Opaque origins can be distinct despite having the same string representation. |

## 15. Connecting to Web Application Security

A concise way to evaluate each flow in an application:

~~~mermaid
flowchart LR
    A["URL of page / script / iframe"] --> B["Parse scheme + host + port"]
    B --> C["Determine same-origin / cross-origin"]
    C --> D["SOP: DOM, storage, response reading"]
    C --> E["CORS: Does API let JS read response?"]
    B --> F["Compare site + cookie policy"]
    D --> G["Server: authentication, authorization, CSRF"]
    E --> G
    F --> G
    G --> H["Secure outcome of the operation"]
~~~

**Scheme, host, and port define an origin; origin is the basis for many browser isolation rules, but does not grant business authorization by itself.** Knowing these three components accurately helps prevent CORS misconfigurations, incorrect cookie scoping, local port confusion, and flawed isolation designs for subdomains or iframes.

In the upcoming topics on XSS, CSRF, and clickjacking, always ask first: **which origin is the data or code running in, what can it read, what can it send, and is the final check enforced in the browser or on the server?**
