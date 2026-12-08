# URL parsing: how browsers parse and normalize web addresses

## 1. What is URL parsing?

**URL parsing** is the process of breaking down an address string into meaningful components: scheme, username/password, host, port, path, query, and fragment. The browser uses this result to determine the resource to load, where to send requests, how to resolve relative URLs, and many security-related decisions.

A URL is not merely a string to split on slashes or colons. A URL has syntax, normalization rules, and edge cases. Two strings that look different can be normalized by the parser into the same URL; conversely, two URLs with the same hostname but different schemes or ports can belong to two different origins.

This article belongs to the **URLs and Encoding** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. Understanding URL parsing helps analyze the boundary between the browser, origin, cookies, and web applications; especially when implementing Same-Origin Policy (SOP), CORS, redirects, request origin validation, and defending against XSS, CSRF, and clickjacking using CSP, Trusted Types, and security headers.

### Learning Objectives

After this lesson, you will be able to:

- Identify URL components and understand which components participate in forming an origin.
- Use the **WHATWG URL** standard and the **URL/URLSearchParams** APIs to parse, resolve, and normalize URLs.
- Understand special schemes, hosts, default ports, paths, queries, fragments, and percent-encoding.
- Distinguish parsing a URL from validating whether the URL is permitted in a given business workflow.
- Recognize security vulnerabilities caused by string-based URL checks, parser differentials, redirects, and multiple encodings.
- Design secure URL validation for redirects, links, CORS, and server features that accept user-supplied URLs.

## 2. Structure of a URL

A typical HTTP(S) URL has the form:

```text
https://alice:secret@shop.example.com:8443/products/item?id=42&sort=asc#reviews
└─┬─┘   └──────┬─────┘ └──────────┬─────────┘ └──┬───┘ └──────┬──────┘ └──┬──┘
scheme        userinfo            host + port    path         query     fragment
```

| Component | Example | Meaning |
|---|---|---|
| **Scheme / protocol** | https: | How to interpret and access the resource |
| **Username** | alice | Userinfo inside the authority; rarely needed in modern applications |
| **Password** | secret | Userinfo; secrets should not be embedded in URLs |
| **Host** | shop.example.com | Hostname or IP address |
| **Port** | 8443 | Connection port; may be omitted if it is the default port |
| **Path** | /products/item | Server-side resource path |
| **Query** | id=42&sort=asc | Query parameters |
| **Fragment** | reviews | Client-side position or state; not sent in normal HTTP requests |

The `@` character separates userinfo and host; a colon inside the authority may separate username/password or host/port depending on position. Therefore, you cannot simply take the part before the slash and split on a colon to determine the host.

### 2.1. URLs do not always have an authority

URL syntax depends on the scheme. For example:

```text
https://example.com/a?x=1#top
mailto:help@example.com
tel:+84123456789
data:text/plain,hello
blob:https://example.com/550e8400-e29b-41d4-a716-446655440000
file:///C:/docs/readme.txt
```

HTTPS typically has an authority consisting of a host and optionally a port. Mailto and tel do not have a host in the HTTP(S) sense. Data contains data in the path part; blob contains an internal URL representing a blob resource. File has platform- and browser-specific rules.

Therefore, do not assume every URL has a hostname, pathname, or an origin of the form `scheme://host`.

### 2.2. Fragments are not sent to the server

With the URL:

```text
https://docs.example.com/guide?page=2#authentication
```

The browser sends a request to the resource `/guide?page=2`; the `#authentication` part is processed on the client side and **is not included in a normal HTTP request target**. Fragments can be used to scroll to an element, perform SPA routing, or store client-side state.

Do not put access tokens or secret data in the fragment assuming it is protected: the fragment can still be exposed via browser history, screenshots, scripts on the same page, extensions, or copying the URL.

## 3. WHATWG URL parser and the normalization process

On the modern web, browsers use the parser model described in the **WHATWG URL Standard**. JavaScript provides the corresponding interface via `URL` and `URLSearchParams`.

The parser performs multiple steps, which can include stripping certain leading/trailing control characters or spaces, identifying the scheme, parsing the authority, normalizing the host, and handling the port, path, and encoding. Details depend on the scheme type.

Conceptual diagram:

```mermaid
flowchart TD
    A["Input URL string"] --> B["Determine scheme and URL type"]
    B --> C{"Does URL have authority?"}
    C -- "Yes" --> D["Parse userinfo, host, and port"]
    C -- "No" --> E["Parse path part by scheme"]
    D --> F["Normalize host, port"]
    E --> G["Normalize path/query/fragment"]
    F --> G
    G --> H["URL record / URL properties"]
    H --> I["Serialize URL or obtain origin"]
```

**Key point:** A successful parse only indicates that the string can be interpreted as a URL. It does not mean the URL is safe, belongs to a trusted domain, points to a public IP, or is permitted for the current business workflow.

### 3.1. Use URL instead of manual string splitting

```js
const input =
  "https://alice:secret@SHOP.example.com:443/products?id=42#reviews";

const url = new URL(input);

console.log(url.protocol); // "https:"
console.log(url.username); // "alice"
console.log(url.password); // "secret"
console.log(url.hostname); // "shop.example.com"
console.log(url.port);     // ""
console.log(url.pathname); // "/products"
console.log(url.search);   // "?id=42"
console.log(url.hash);     // "#reviews"
console.log(url.origin);   // "https://shop.example.com"
console.log(url.href);     // Normalized URL
```

In this example, the host is lowercased and the default HTTPS port 443 is normalized to an empty string in the `port` property. The origin does not include username, password, path, query, or fragment.

`new URL(input)` requires an absolute URL. If the input cannot be parsed, the constructor throws a `TypeError`. For relative URLs, an explicit base URL must be provided.

### 3.2. Absolute URLs and relative URLs

Relative URLs are resolved against a **base URL**:

```js
const base = new URL("https://shop.example.com/catalog/list.html");

const inputs = [
  "/account",          // root-relative
  "item/42",           // path-relative
  "../images/logo.svg",
  "?page=2",            // query-relative
  "#reviews",           // fragment-relative
  "//cdn.example.net/app.js", // scheme-relative
];

for (const input of inputs) {
  console.log(input, "=>", new URL(input, base).href);
}
```

| Relative URL | Illustrative result | Meaning |
|---|---|---|
| /account | https://shop.example.com/account | Replaces path from root |
| item/42 | https://shop.example.com/catalog/item/42 | Appends to current directory |
| ../images/logo.svg | https://shop.example.com/images/logo.svg | Moves up one path level |
| ?page=2 | https://shop.example.com/catalog/list.html?page=2 | Replaces query |
| #reviews | https://shop.example.com/catalog/list.html#reviews | Replaces fragment |
| //cdn.example.net/app.js | https://cdn.example.net/app.js | Keeps base scheme, changes authority |

A URL starting with `//` is not a same-host path: it changes the host, and therefore can change the origin.

### 3.3. Base URL in HTML documents

In an HTML page, relative URLs are typically resolved against `document.baseURI`. The `base` element (`href`) can change the base used for relative links and resources:

```html
<base href="https://cdn.example.net/assets/">
<a href="account">Account</a>
<img src="logo.svg" alt="Logo">
```

In that case, the `account` link is resolved to `https://cdn.example.net/assets/account`. If an attacker can inject a malicious `base` element, many relative URLs on the page can be redirected to another host.

To control the base source in an application, you can use CSP:

```http
Content-Security-Policy: base-uri 'self'
```

Or `base-uri 'none'` if the application does not need a `base` tag. This directive restricts the URLs allowed in `base`; it does not replace validating every URL produced by the application.

## 4. Scheme, host, and port

### 4.1. Normalized scheme

Schemes are case-insensitive in URL syntax; the parser normalizes them to lowercase:

```js
new URL("HTTPS://EXAMPLE.COM/a").href;
// "https://example.com/a"
```

However, `http:` and `https:` are two different schemes and usually form different origins. An application requiring HTTPS should check `url.protocol === "https:"`, not just the hostname.

Special schemes in WHATWG URL include `ftp`, `file`, `http`, `https`, `ws`, and `wss`. This group of schemes has special parser rules; for example, backslashes in certain positions are treated like forward slashes. This is another reason not to parse URLs manually with regex.

### 4.2. Host: domain, IPv4, IPv6, and IDN

A host can be:

- An ASCII domain name such as `shop.example.com`.
- An Internationalized Domain Name (IDN), which can be normalized to ASCII/Punycode form.
- An IPv4 address such as `192.0.2.10`.
- An IPv6 address enclosed in square brackets such as `[2001:db8::10]`.

```js
const urls = [
  "https://SHOP.EXAMPLE.COM",
  "https://münich.example",
  "https://192.0.2.10",
  "https://[2001:db8::10]:8443",
];

for (const value of urls) {
  const u = new URL(value);
  console.log({
    input: value,
    hostname: u.hostname,
    origin: u.origin,
  });
}
```

Internationalized domain names can contain characters that look like Latin letters but belong to a different script. Punycode normalizes the host representation for protocols; it **does not completely eliminate the risk of lookalike domain spoofing (homograph attacks)**. When displaying domains to users, rely on the browser's safe display policy and do not treat raw host strings as trusted content.

The WHATWG host parser also recognizes some unfamiliar IPv4 forms, such as shorthand numbers or hex representations. Do not use a regex that only accepts four decimal octets and assume all other URLs are not loopback/private addresses. When controlling network destinations, parse with a standard library and check the IP address after DNS resolution and at connection time.

### 4.3. Default ports

Default ports are typically normalized:

| Scheme | Default port |
|---|---:|
| http: | 80 |
| https: | 443 |
| ws: | 80 |
| wss: | 443 |
| ftp: | 21 |

Example:

```js
new URL("https://example.com:443/a").href;
// "https://example.com/a"

new URL("https://example.com:8443/a").href;
// "https://example.com:8443/a"
```

`URL.port` returns an empty string if no port is explicit or the default port has been normalized. The port remains part of the origin when it differs from the default. Therefore, `https://example.com` and `https://example.com:8443` are two different origins.

### 4.4. Userinfo and host confusion bugs

A URL can contain a username/password before the `@` sign:

```text
https://trusted.example@evil.test/login
        └──────┬─────┘ └───┬────┘
             userinfo      host
```

The actual host of the URL above is `evil.test`, not `trusted.example`. String checks like `input.includes("trusted.example")` will be fooled.

Some applications have no legitimate reason to accept userinfo in URLs. Reject `url.username` or `url.password` when validating navigation/trusted destination URLs to avoid confusing users and downstream processing components.

## 5. Path: segmentation and normalization

A URL path typically consists of segments separated by `/`:

```text
https://example.com/users/42/orders/7
                     └──┬──┘└┬┘└──┬─┘└┬┘
                      users  42 orders 7
```

Paths can contain percent-encoded characters. The parser also processes single-dot (`.`) and double-dot (`..`) segments according to path normalization rules. Certain percent-encoded forms of dot segments are also recognized in special URLs, such as `%2e` and `%2e%2e` (hex digits are case-insensitive).

```js
const u = new URL(
  "https://example.com/a/b/../c/./item"
);

console.log(u.pathname); // "/a/c/item"
```

**Not equivalent to path traversal protection:** servers, reverse proxies, frameworks, and filesystems may decode or normalize paths at different stages. If one layer checks `/safe/%2e%2e/admin` before decoding while a later layer decodes it and accesses `/safe/../admin`, a parser/normalization differential can occur.

### 5.1. Percent-encoded slash and backslash

`%2F` is the percent-encoded form of `/`, and `%5C` is the form of `\`. URL parsers and servers/frameworks may handle them differently depending on scheme, configuration, and processing layer. Never assume `%2F` is always a literal character or is always decoded into a separator.

When protecting routes or files:

- Identify which layer parses the URL, which layer decodes the path, and which layer maps the path to a resource.
- Avoid decoding the entire URL before parsing.
- Do not decode a value multiple times across middlewares without a clear convention.
- Normalize and validate paths using the same rules as the final execution layer.
- Use safe filesystem APIs, enforce the root directory, and avoid arbitrary path string concatenation.

### 5.2. Do not globally decode the URL before parsing

Consider the string:

```text
https://example.com/search?q=a%26role%3Dadmin
```

If you decode the entire URL before parsing, the `q` query value can turn into `a&role=admin`, causing `&`—which was data—to become a parameter delimiter. This alters the URL structure.

Parse the URL first, then extract and decode the exact component using the appropriate API. Do not perform repeated percent-decoding if the data was already decoded at a previous layer.

## 6. Query string and URLSearchParams

The query starts with `?` and usually contains key/value pairs:

```text
/search?q=browser+security&page=2&tag=web&tag=privacy
        └───────┬────────┘ └─┬─┘       └───────┬────────┘
                 q           page          tag (repeated)
```

Use `URLSearchParams` to read and write queries instead of manually splitting by `&` and `=`:

```js
const url = new URL(
  "https://example.com/search?q=browser+security&page=2&tag=web&tag=privacy"
);

const params = url.searchParams;

console.log(params.get("q"));       // "browser security"
console.log(params.get("page"));    // "2"
console.log(params.getAll("tag"));  // ["web", "privacy"]

params.set("page", "3");
params.append("tag", "cookies");

console.log(url.href);
```

`get()` returns the first value when a key is repeated; `getAll()` returns all values. If multiple components in a system interpret duplicate keys differently (first, last, or array aggregation), **HTTP parameter pollution** can occur. For parameters affecting permissions or routing, explicitly define whether repeated keys are accepted and reject ambiguous cases.

### 6.1. Plus sign and percent-encoding in queries

`URLSearchParams` follows `application/x-www-form-urlencoded` rules: spaces are serialized as `+`, and literal `+` characters in data are encoded as `%2B`.

```js
const params = new URLSearchParams();
params.set("q", "C++ security & URL");
console.log(params.toString());
// q=C%2B%2B+security+%26+URL

const parsed = new URLSearchParams("q=C%2B%2B+security");
console.log(parsed.get("q"));
// "C++ security"
```

Do not conflate all query rules with path rules or with `encodeURIComponent`. Inside a URL, different components have different sets of characters that require percent-encoding.

### 6.2. encodeURI, encodeURIComponent, and URLSearchParams

| API | Purpose | Notes |
|---|---|---|
| encodeURI(value) | Encodes a complete URI or relative URL | Preserves many delimiters like `?`, `&`, `#`, `/`; unsuitable for encoding arbitrary data placed into a single parameter |
| encodeURIComponent(value) | Encodes a data component | Encodes delimiters such as `&`, `=`, `?`, `/` |
| URLSearchParams | Builds/reads queries per form-url-encoded rules | Handles repeated keys and `+` rules |

Example:

```js
const term = "admin&role=owner";

const unsafe = "/search?q=" + term;
// /search?q=admin&role=owner
// The data is interpreted as two parameters.

const safe = new URL("https://example.com/search");
safe.searchParams.set("q", term);

console.log(safe.href);
// https://example.com/search?q=admin%26role%3Downer
```

Do not use encoding as a validation or HTML sanitization measure. Percent-encoding only represents data in a URL; when passing data to HTML, JavaScript, CSS, or SQL, apply protections specific to the target context.

## 7. How is origin determined from a URL?

For a typical HTTP(S) URL, the origin is determined by:

```text
scheme + host + port
```

Examples:

| URL | Serialized origin |
|---|---|
| https://shop.example.com/a | https://shop.example.com |
| https://shop.example.com:443/b | https://shop.example.com |
| https://shop.example.com:8443/b | https://shop.example.com:8443 |
| http://shop.example.com/a | http://shop.example.com |
| https://api.example.com/a | https://api.example.com |

Path, query, fragment, and userinfo do not participate in the serialized origin. Therefore, when comparing origins for access control, use `url.origin` or an equivalent normalization mechanism—do not compare `href` or `hostname` alone.

### 7.1. URL.origin is not always the Document's identity

`new URL("about:blank").origin` typically serializes to `"null"` when parsing an isolated URL string. However, an `about:blank` document created by a parent page can **inherit the creator's origin**. Similarly, a sandboxed iframe can create an opaque origin even if its URL appears to share the parent page's host.

Therefore:

- `new URL(input).origin` indicates the origin computed from the parsed URL.
- `location.origin` represents the origin of the current URL per the Location API; for `about:blank`, `srcdoc`, or sandboxed frames, this string alone does not fully indicate Document access permissions.
- The actual Document origin is also affected by how the document was created, sandboxing, and inheritance rules.
- The string `"null"` is not a unique identity for an opaque origin.

When securing `postMessage`, CORS, or iframes, consider the document context and check `event.origin`/`event.source` properly rather than only inspecting the initial URL.

### 7.2. CORS and the Origin header

The browser can send an HTTP request with the header:

```http
GET /api/profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
```

`Origin` only represents the origin of the sending context, without a path. The server must compare it against an exact origin allowlist. Never take an arbitrary user-supplied URL or origin and reflect it into `Access-Control-Allow-Origin`.

Validation example:

```js
const allowedOrigins = new Set([
  "https://app.example.com",
  "https://admin.example.com",
]);

function isAllowedOriginHeader(value) {
  return typeof value === "string" && allowedOrigins.has(value);
}
```

This is a server-side check for the received header value; it does not replace authentication or authorization. CORS primarily controls whether scripts can read the response. Cross-site requests can still be sent in several situations, so CSRF requires separate tokens and origin checks.

## 8. URL parsing and common security vulnerabilities

### 8.1. Checking hostname with substring

Incorrect:

```js
if (input.includes("trusted.example")) {
  allow();
}
```

Strings like `https://trusted.example.attacker.test/` or `https://trusted.example@attacker.test/` can bypass simple substring checks.

Better: parse with a URL parser, then compare the origin against an exact allowlist.

### 8.2. Prefix or suffix checks lacking boundaries

Incorrect:

```js
url.hostname.endsWith("example.com");
```

This approach can accept `notexample.com`. If the business requirement truly needs to accept all subdomains, the minimum condition must check DNS label boundaries:

```js
const host = url.hostname.toLowerCase();
const isExampleDomain =
  host === "example.com" || host.endsWith(".example.com");
```

However, this condition still accepts **every** subdomain, including user-controlled subdomains or those subject to takeover. For sensitive flows, prefer an allowlist of specific hostnames/origins and evaluate ownership of each subdomain.

### 8.3. Confusing userinfo with host

Mistake: seeing `trusted.example` in `https://trusted.example@evil.test/` and concluding the host is trusted.

Fix: use `new URL()`, inspect `hostname`, `origin`, `username`, and `password`; reject userinfo unless there is an explicit need.

### 8.4. Accepting any scheme

A URL can use a non-HTTP(S) scheme:

```text
javascript:alert(document.domain)
data:text/html,<script>alert(1)</script>
blob:https://app.example.com/...
https://app.example.com/
```

If an application allows users to input a URL to create a navigation link or set an `href`, do not assume every URL that parses successfully is safe. Define permitted schemes, typically only `https:` (and possibly `http:` in restricted development environments). Schemes like `javascript:` can pose a code execution risk when used in an appropriate navigation context.

Example:

```js
function parseExternalLink(input) {
  const url = new URL(input);

  if (!["https:", "http:"].includes(url.protocol)) {
    throw new TypeError("Scheme not allowed");
  }

  if (url.username || url.password) {
    throw new TypeError("Userinfo is not accepted");
  }

  return url;
}
```

Allowing `http:` is only appropriate if the product genuinely requires it. For external links in production, HTTPS should generally be required.

### 8.5. Open redirect

An endpoint accepting a `returnTo` parameter can redirect users to a malicious domain if it only checks that a URL exists:

```text
/login?returnTo=https://attacker.test/phishing
```

If the feature only needs internal redirects, parse the value against a fixed base and check the origin:

```js
const APP_ORIGIN = "https://app.example.com";

function getSafeReturnUrl(value) {
  const target = new URL(value, APP_ORIGIN);

  if (target.origin !== APP_ORIGIN) {
    throw new TypeError("Only internal redirects are allowed");
  }

  if (target.username || target.password) {
    throw new TypeError("Userinfo is not accepted");
  }

  return target;
}
```

This example allows internal relative URLs and rejects URLs that switch to another origin. If the application only permits certain paths, add a route allowlist; being same-origin does not mean every endpoint is valid.

### 8.6. SSRF: valid URLs can still point to internal networks

A server that accepts a URL and fetches the resource itself can be abused to access:

- `localhost`, loopback, or internal administrative addresses.
- Private IP ranges, link-local ranges, or cloud metadata services.
- A host that is initially public but redirects to an internal address.
- A DNS host that returns different addresses between the check step and the connection step.

Using `new URL()` only parses syntax. SSRF defense also requires:

1. Permitting only necessary schemes (typically HTTPS).
2. Allowlisting hostnames when the business workflow has a defined set of targets.
3. Resolving DNS and validating all IPv4/IPv6 addresses, including loopback, private, link-local, and special ranges.
4. Connecting to the verified IP address to mitigate DNS rebinding/TOCTOU; do not let libraries re-resolve uncontrolled.
5. Disabling redirects or re-validating **every redirect hop** and the final destination.
6. Enforcing egress/network policies at the infrastructure layer as defense in depth.

Do not rely on regex or hostname comparison as the sole control to block SSRF.

### 8.7. Parser differentials between browser, proxy, and backend

A URL can pass through multiple parsers: browser, CDN, reverse proxy, framework, router, and HTTP libraries. If layers interpret encoding, slashes/backslashes, dot segments, ports, or hosts differently, an attacker can exploit the discrepancy.

Examples of areas to test:

- `/safe/%2e%2e/admin`: encoded dot segment.
- `/safe%2Fadmin`: encoded slash.
- `/safe\..\admin`: backslash in a special-scheme parser or specific server.
- Hosts with userinfo or unfamiliar IPv4 representations.
- Queries containing repeated keys or `+`/`%2B` characters.

Safe rule: **parse once according to an explicit standard, pass structured data between layers when possible, and ensure all layers use the same canonicalization rules before checking permissions**.

## 9. Allowlist URL validation pattern

When an application needs to accept an absolute URL and permit only certain origins, apply an allowlist after parsing:

```js
const ALLOWED_ORIGINS = new Set([
  "https://docs.example.com",
  "https://support.example.com",
]);

function parseAllowedDestination(input) {
  // Do not pass base: only accept absolute URLs.
  const url = new URL(input);

  if (url.protocol !== "https:") {
    throw new TypeError("Only HTTPS is accepted");
  }

  if (url.username !== "" || url.password !== "") {
    throw new TypeError("Userinfo is not accepted");
  }

  if (!ALLOWED_ORIGINS.has(url.origin)) {
    throw new TypeError("Origin is not in the allowlist");
  }

  return url;
}
```

Because `url.origin` has already been normalized by the parser, an exact comparison consistently handles host casing and default ports. For example, `https://DOCS.example.com:443/page` can be accepted as the same origin as `https://docs.example.com`, while `https://docs.example.com.attacker.test/` is rejected.

If the product allows a relative URL, use a fixed base URL and check the resulting origin. If the product also permits specific queries or paths, validate those components per business requirements.

**Do not reflect input URLs back into HTML or headers without context-appropriate encoding/validation.** A syntactically valid URL can still be malicious content in another context.

## 10. Hands-on verification with DevTools

### Exercise A — Observe the URL parser and canonicalization

Open DevTools → Console on an HTTPS page and run:

```js
const samples = [
  "HTTPS://SHOP.EXAMPLE.COM:443/a/../b?q=hello+world#top",
  "https://trusted.example@evil.test/path",
  "https://example.com:8443/path",
  "https://münich.example/",
  "https://[2001:db8::10]:8443/a",
  "data:text/plain,hello",
  "blob:https://example.com/550e8400-e29b-41d4-a716-446655440000",
];

console.table(samples.map((input) => {
  try {
    const u = new URL(input);
    return {
      input,
      href: u.href,
      origin: u.origin,
      protocol: u.protocol,
      hostname: u.hostname,
      port: u.port,
      pathname: u.pathname,
      search: u.search,
      hash: u.hash,
    };
  } catch (error) {
    return { input, error: error.name };
  }
}));
```

Explain:

- Why does port 443 not appear in the normalized `href`?
- Is the real host of the URL with userinfo `evil.test` or `trusted.example`?
- Why does `data:` have an origin serialized as `"null"`?
- How is the path `a/../b` normalized?

### Exercise B — Test relative URLs and base

Run:

```js
const base = new URL("https://app.example.com/account/settings");
const tests = [
  "/logout",
  "../admin",
  "//attacker.test/collect",
  "https://attacker.test/collect",
  "?next=%2Fhome",
  "#profile",
];

console.table(tests.map((value) => {
  const result = new URL(value, base);
  return {
    input: value,
    resolved: result.href,
    origin: result.origin,
    sameOrigin: result.origin === base.origin,
  };
}));
```

Find the inputs that change the origin. Explain why `//attacker.test/collect` changes the host even without specifying a scheme.

### Exercise C — Test query encoding

Run:

```js
const u = new URL("https://app.example.com/search");
u.searchParams.set("q", "a&role=admin + C++");

console.log(u.href);
console.log(new URL(u.href).searchParams.get("q"));
console.log(new URLSearchParams("q=a+b").get("q"));
console.log(new URLSearchParams("q=a%2Bb").get("q"));
```

Observe the difference between `+` representing a space in form-url-encoded format and `%2B` representing a literal plus sign.

### Exercise D — Test safe redirect validation

Use the `getSafeReturnUrl` function from section 8.5 and test these values:

```js
const candidates = [
  "/dashboard",
  "https://app.example.com/profile",
  "//attacker.test/phish",
  "https://app.example.com.attacker.test/",
  "https://app.example.com@attacker.test/",
  "javascript:alert(1)",
];

for (const value of candidates) {
  try {
    console.log(value, "=>", getSafeReturnUrl(value).href);
  } catch (error) {
    console.log(value, "=> REJECT:", error.message);
  }
}
```

Expected result: relative paths and same-origin URLs can be accepted; URLs switching to a different origin or invalid schemes are rejected by origin/scheme checks. The function in section 8.5 only checks origin and userinfo; to explicitly exclude `javascript:` and other schemes, add a check for `protocol === "https:"` (or permitted internal schemes).

## 11. Checklist before using user-supplied URLs

1. **Parse:** Use a standard parser (`URL` in browser/Node.js); do not split URLs with regex or substrings.
2. **Scheme:** Allow only schemes appropriate to the business logic, typically HTTPS for external URLs.
3. **Authority:** Inspect hostname, port, username, and password; do not confuse userinfo with host.
4. **Allowlist:** Compare the normalized origin/host against an exact allowlist; only allow subdomains if justified and every subdomain is controlled.
5. **Base URL:** For relative URLs, use a trusted fixed base and verify the origin after resolution.
6. **Redirect:** Validate the target URL and each redirect hop; do not let `returnTo` endpoints become open redirects.
7. **Encoding:** Parse first, decode the right component once; do not decode the whole URL or decode multiple times without convention.
8. **Path:** Ensure consistent canonicalization across proxy, framework, router, and filesystem; prevent path traversal.
9. **Query:** Handle repeated keys, plus signs, `%2B`, and permission-affecting parameters consistently.
10. **SSRF:** For server-side URL fetching, verify DNS/IP, block internal networks, and revalidate redirects; enforce egress controls.
11. **Output context:** Encode URLs when inserting into HTML/attributes and apply appropriate CSP; a validly parsed URL is not automatically safe in every sink.
12. **Testing:** Test spoofed hosts, userinfo, ports, IDN, unusual IPv4 forms, encoded dots/slashes, relative URLs, and redirects.

## 12. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| "A URL is just a string that can be split by / and :." | URLs have scheme-dependent syntax; use a standard parser. |
| "Parsing successfully means the URL is safe." | The parser only determines structure; the application must still check scheme, origin, host, and business permissions. |
| "Checking that the hostname contains a trusted domain string is enough." | Userinfo, fake suffixes, IDN, and IP representations can fool string checks. |
| "Every URL has a host." | `data:`, `mailto:`, `tel:`, and many schemes do not have an HTTP-style authority. |
| "Fragments are sent to the server." | Fragments are handled on the client and are not part of a normal HTTP request. |
| "Port 443 always appears in the URL." | Default ports can be normalized and omitted. |
| "Encoding the entire URL before parsing is safer." | It can turn data into structural delimiters and cause the parser to interpret it differently. |
| "encodeURI and encodeURIComponent are the same." | They preserve different character sets; choose the API based on the component. |
| "Same hostname means same origin." | Scheme and port also participate in the origin. |
| "Checking URLs with startsWith/endsWith is sufficient." | Compare the parsed origin against an exact allowlist. |
| "A valid URL cannot cause SSRF." | Valid URLs can still point to loopback, private IPs, or redirect to internal networks. |
| "CSP replaces URL validation." | CSP is a content execution defense layer; business-level URL validation is still required. |

## 13. Review questions

1. What components make up a URL? Which components are used to determine an HTTP(S) origin?
2. Why does `https://trusted.example@evil.test/` have the host `evil.test`?
3. What is the difference between `new URL("/account", base)` and `new URL("//evil.test/account", base)`?
4. Why is the fragment not sent in a normal HTTP request?
5. When is a port omitted in URL serialization? Does the port still affect the origin?
6. Why should you not decode an entire URL before parsing?
7. How does `URLSearchParams` interpret `+` and `%2B` differently?
8. Why can `hostname.endsWith("example.com")` be flawed?
9. Why is a successful `new URL()` call insufficient to prevent SSRF?
10. Which scenario does CSP `base-uri` help defend against?

**Answer key:** (1) Scheme, userinfo, host, port, path, query, fragment; origin uses scheme/host/port. (2) The part before `@` is userinfo, the part after is the host. (3) The first URL keeps the base origin; the second replaces the authority/host while keeping the scheme. (4) The fragment is client-side state. (5) Default ports are normalized to be implicit; non-default ports remain part of the origin. (6) Because encoded characters can turn into delimiters and alter the structure. (7) In form-urlencoded format, `+` is a space while `%2B` is a literal plus sign. (8) It could accept `notexample.com`; label boundaries or an exact allowlist are required. (9) The destination could be an internal IP, DNS rebinding, or a redirect to an internal network. (10) Restricts URLs usable in the `base` element, reducing the risk of relative URLs being diverted to an external host.

## 14. References

- [WHATWG URL Standard](https://url.spec.whatwg.org/): Parser standard, URL record, host parsing, path, query, and serialization.
- [MDN — URL](https://developer.mozilla.org/en-US/docs/Web/API/URL): URL API, constructor, properties, and URL resolution.
- [MDN — URLSearchParams](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams): Reading/writing queries and form-url-encoded rules.
- [MDN — Percent-encoding](https://developer.mozilla.org/en-US/docs/Glossary/Percent-encoding): Representing characters with `%HH`.
- [OWASP — Unvalidated Redirects and Forwards Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html): Preventing open redirects.
- [OWASP — Server Side Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): Controlling URLs and network destinations to prevent SSRF.
- [OWASP — Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal): Forms of path traversal and encoding.
- [MDN — CSP base-uri](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/base-uri): Restricting the document's base URL.
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP): Content policy and XSS defense.

**Connection to the web security model:** The URL parser determines how the browser interprets addresses and normalizes components. The origin derived from a URL participates in SOP/CORS; relative URLs and redirects affect navigation destinations; query/path encoding affects how the server routes and validates data. Security requires consistent parsing, validation after canonicalization, and applying policies appropriate to the context where the URL is used.
