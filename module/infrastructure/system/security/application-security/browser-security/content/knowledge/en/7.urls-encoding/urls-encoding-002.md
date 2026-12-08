# URL normalization: parsing and normalizing URLs safely

## 1. Why does URL normalization matter for browser security?

URLs are inputs that appear in many places across a web application: the address bar, links, forms, post-login redirects, query parameters, API configurations, iframes, images, and JavaScript-generated requests. A URL can be written in many ways, yet after the browser parses it, it points to the same address. Conversely, two strings that look nearly identical can point to two completely different hosts or paths.

For example, the following URLs are written differently:

```text
HTTPS://Example.COM:443/a/../profile
https://example.com/profile
```

The browser's URL parser normalizes the scheme, hostname, default port, and path components according to URL rules. The result can be the exact same serialized URL. If an application checks the input string before parsing, but later lets the browser or server interpret it differently, an attacker can exploit that discrepancy.

In the `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` module, URL normalization relates directly to **origin** boundaries, access policies, navigation, cookies, and anti-XSS/CSRF mechanisms. A URL validation flaw can lead to:

- **Open redirect:** the application redirects users to an attacker-controlled host.
- **URL injection / XSS:** untrusted data is placed into URL attributes or positions that can trigger dangerous protocols.
- **Origin/host check discrepancy:** an allowlist checks a raw string while the browser interprets a different hostname.
- **Path traversal or route control bypass:** proxy, server, and application layers normalize dots or percent-encoding inconsistently.
- **Cache/signature mismatch:** two components use different normalization rules when generating a cache key or verifying a URL signature.

### Learning Outcomes

After this lesson, learners will be able to:

1. Analyze URL structure and explain how browsers parse, resolve, and serialize URLs.
2. Distinguish URL parsing, normalization, percent-encoding, and application-level canonicalization.
3. Use `URL` and `URLSearchParams` to handle URLs component by component.
4. Build allowlists for origins, protocols, and redirects without relying on unsafe string matching.
5. Identify double decoding, encoded separators, dot segments, Unicode hostnames, and parser differentials across browser/proxy/server.
6. Write tests demonstrating that valid URLs are accepted and invalid URLs are rejected.

## 2. URL structure: know which part you are checking

An HTTP(S) URL can be broken down into components:

```text
https://alice:secret@app.example.com:8443/reports/2026?format=pdf&lang=vi#summary
└─┬─┘   └──────┬─────┘ └──────┬──────┘ └─┬─┘ └──────┬──────┘ └──────┬───────┘ └──┬──┘
scheme       credentials       hostname    port       path             query      fragment
```

| Component | Meaning | Security question |
| --- | --- | --- |
| Scheme | Protocol such as `https:`, `http:`, `mailto:`, `javascript:` | Are only the protocols needed by the feature allowed? |
| Username/password | Credentials embedded in the authority | Should URLs containing credentials be rejected to avoid confusion? |
| Hostname | Hostname or IP address | Does it match the allowlist exactly? |
| Port | Connection port | Is it an allowed port? |
| Path | Resource path | Is it subject to dot segments, encoded separators, or traversal? |
| Query | Parameters after `?` | Are duplicate parameters, ordering, and decoding handled consistently? |
| Fragment | Part after `#` | Is it used for client-side routing or inadvertently holding sensitive data? |

**The fragment is not sent in an HTTP request to the server.** However, client-side JavaScript can read `location.hash` and use it for navigation or rendering content. Therefore, the fragment must still be treated as untrusted data when inserted into the DOM.

The origin of an HTTP(S) URL is determined solely by **scheme + host + port**. Path, query, and fragment do not belong to the origin. Two URLs with different paths can still share the same origin; two URLs with the same hostname but different schemes or ports have different origins.

## 3. How do parsing, normalization, and canonicalization differ?

These three concepts are related but not synonymous.

| Concept | What it does | Example |
| --- | --- | --- |
| **Parsing** | Reads a string and splits it into URL components according to a set of rules | Identifies scheme, host, port, path, query |
| **Normalization** | Converts a URL representation into its serialized form per parser rules | Lowercases scheme/host, removes default port, resolves dot segments |
| **Canonicalization** | Chooses a canonical representation according to a specific application's semantics for comparison, signing, or storage | Defines how to handle duplicate queries, parameter ordering, trailing slashes |

Browsers use the **WHATWG URL Standard** to parse and serialize URLs in modern web APIs. Servers, reverse proxies, CDNs, framework routers, and other libraries may use different parsers or custom rules. Therefore, you should not assume that a string serialized by a browser will be interpreted identically by every backend layer.

**Normalization is not validation.** A URL that parses successfully can still point to an untrusted host, use a dangerous protocol, contain credentials, or point to a disallowed route.

### 3.1. Common normalizations for HTTP(S) URLs

| Component | Typical behavior when parsed/serialized by browser |
| --- | --- |
| Scheme | Normalized to lowercase, e.g., `HTTPS:` becomes `https:` |
| Hostname | Normalized according to host rules, including lowercasing and IDNA processing |
| Default port | The scheme's default port is usually removed from serialization, e.g., `:443` for HTTPS |
| Path dot segments | `.` and `..` segments are processed to resolve the path; some percent-encoded forms of dot segments are also recognized |
| Spaces and characters needing encoding | Percent-encoded according to each component's rules |
| Backslash in special schemes | For special schemes like HTTP/HTTPS, `\` may be treated like `/` in certain parsing positions |
| Query and fragment | Kept as separate components; the browser does not assume two differently ordered queries always have the same meaning |

Example in JavaScript:

```js
const url = new URL("HTTPS://Example.COM:443/a/../profile?view=full#top");

console.log(url.href);
// "https://example.com/profile?view=full#top"

console.log(url.origin);
// "https://example.com"

console.log(url.pathname);
// "/profile"
```

The output illustrates serialization by the browser's URL parser. If an application signs URLs, verifies signatures, or generates cache keys, it must specify exactly which components participate in the algorithm and apply the same rules on all sides.

### 3.2. Relative URLs require a base URL

Strings like `/account`, `../images/logo.svg`, or `//cdn.example.com/app.js` are not always absolute URLs. The browser needs a **base URL** to resolve them:

```js
const base = "https://app.example.com/users/42/";

console.log(new URL("settings", base).href);
// https://app.example.com/users/42/settings

console.log(new URL("../help", base).href);
// https://app.example.com/users/help

console.log(new URL("/login", base).href);
// https://app.example.com/login

console.log(new URL("//cdn.example.net/app.js", base).href);
// https://cdn.example.net/app.js
```

In particular, **a URL starting with `//` can change the host**. If an application allows users to provide a relative redirect path, it must validate the URL after resolution, not just inspect the raw input string.

## 4. Percent-encoding: encode the right component

Percent-encoding represents a byte using `%` followed by two hexadecimal digits. For example:

| Character | Common representation |
| --- | --- |
| Space | `%20` or `+` in form-urlencoded context |
| `/` | `%2F` when needed inside a component |
| `?` | `%3F` when inside a value, rather than starting the query |
| `#` | `%23` when inside a value, rather than starting the fragment |
| `&` | `%26` in a query value so it is not treated as a parameter delimiter |
| `%` | `%25` when the percent sign itself is data |

Not every character needs encoding in every component. A character with delimiter meaning in URL structure can be ordinary data inside an encoded value.

### 4.1. Use the right API per component

**`encodeURIComponent()`** is suitable when encoding a component value, such as a path segment or a value inserted into a query. **`encodeURI()`** preserves many structural URL delimiters and is therefore unsuitable for encoding an arbitrary value.

```js
const fileName = "báo cáo tháng 11.pdf";
const segment = encodeURIComponent(fileName);

const url = new URL("https://files.example.com/download");
url.pathname += "/" + segment;

console.log(url.href);
```

For query strings, prefer `URLSearchParams`:

```js
const params = new URLSearchParams();
params.set("q", "browser security & URL");
params.set("page", "2");

const url = new URL("https://search.example.com/");
url.search = params.toString();

console.log(url.href);
// Query is encoded according to application/x-www-form-urlencoded rules.
```

Do not build query strings by concatenating unencoded data:

```js
// Unsafe: the value can alter the query structure.
const unsafe = "/search?q=" + userInput;

// Safer: the API handles values and delimiters separately.
const safe = new URL("/search", location.origin);
safe.searchParams.set("q", userInput);
```

### 4.2. A plus sign in a query is not always a literal plus

`URLSearchParams` uses form-urlencoded rules: when parsing a query, `+` is interpreted as a space. If the data actually contains a literal plus sign, it must be encoded as `%2B`.

```js
const a = new URLSearchParams("q=C++");
console.log(a.get("q")); // "C  "

const b = new URLSearchParams("q=C%2B%2B");
console.log(b.get("q")); // "C++"

const c = new URLSearchParams();
c.set("q", "C++");
console.log(c.toString()); // q=C%2B%2B
```

When processing query data, align parsing behavior between the browser and the backend. A framework may handle `+`, `%20`, duplicate parameters, or delimiters differently from client-side libraries.

### 4.3. Do not decode the entire URL

A URL has structural delimiters such as `/`, `?`, `&`, `=`, and `#`. If you call `decodeURIComponent()` on the whole URL, characters originally encoded as data can turn into delimiters, altering the structure the application intended to inspect.

```js
const input = "https://app.example.com/search?q=a%26role%3Dadmin";

// Do not do this on the entire URL:
// decodeURIComponent(input)

// Parse first, then read the exact component to process:
const parsed = new URL(input);
const query = parsed.searchParams.get("q");

console.log(query); // "a&role=admin" is a single q value
```

Only decode at the **exact data boundary**, the exact number of times specified by the application's protocol. Decoding twice can turn `%252e%252e` into `%2e%2e`, and then into `..`, creating an opportunity for path traversal if processing layers are inconsistent.

## 5. Normalizations requiring special attention

### 5.1. Scheme, hostname, and port

Browsers typically normalize scheme and hostname to lowercase. Default ports for the scheme are also omitted from serialization:

```js
const a = new URL("HTTPS://EXAMPLE.COM:443/a");
const b = new URL("https://example.com/b");

console.log(a.origin); // https://example.com
console.log(b.origin); // https://example.com
console.log(a.origin === b.origin); // true
```

Therefore, when comparing origins, use the `URL.origin` property after parsing. Do not write custom regex expressions to compare raw URL strings.

Note: `origin` does not contain username/password. A URL such as `https://trusted.example@attacker.test/` has an actual hostname of `attacker.test`; `trusted.example` is only the username. This is one reason to inspect `url.hostname`, `url.origin`, and reject credentials when unnecessary.

### 5.2. Dot segments and path traversal

Paths can contain `.` and `..`:

```js
const url = new URL("https://app.example.com/public/../admin");
console.log(url.pathname); // /admin
```

The browser's URL parser also recognizes certain percent-encoded forms of dot segments. However, **you must not rely on a client-side browser parse to protect server-side filesystems or routers**. Reverse proxies, web servers, and frameworks may decode or normalize at different times.

Some representations to include in your test suite:

| Path input | Issue to test |
| --- | --- |
| `/public/../admin` | Standard dot segment |
| `/public/%2e%2e/admin` | Percent-encoded dot segment |
| `/public/%252e%252e/admin` | Can become a dot segment after two decodes |
| `/public/%2Fadmin` | Encoded slash may stay as data or be decoded by a backend layer into a separator |
| `/public/%5Cadmin` | Encoded backslash; handling depends on parser and OS/router |
| `/public//admin` | Multiple slashes; some components collapse them, others preserve them |

**Defense principles:**

1. Parse URLs with a standard parser; do not validate raw strings and then re-parse with a different rule set.
2. Define exactly which components are allowed and decode data exactly once at the chosen boundary.
3. Align canonicalization across CDN, reverse proxy, web server, and application router.
4. If a route or resource forbids encoded slashes/backslashes, reject them under an explicit policy at the authoritative layer.
5. Check access permissions on the actual resource after the router resolves the destination; do not use prefix string checks in place of authorization.

### 5.3. Encoded separators and differences across layers

Suppose a CDN checks the path before decoding, while the application server decodes `%2F` into `/`. A URL seen by the CDN as:

```text
/users/alice%2F..%2Fadmin
```

may be interpreted by the application as:

```text
/users/alice/../admin
```

If the two layers disagree, access control rules can be bypassed. This is a **parser differential**: the same string is interpreted differently by different components.

There is no universal rule that every server keeps or decodes `%2F`. Verify with the exact proxy, server, and framework in production. For sensitive data, prefer well-structured routes, validated identifier parameters, and backend authorization checks.

### 5.4. Unicode hostnames and IDN homographs

Internationalized Domain Names (IDNs) allow hostnames to contain Unicode characters. Browsers process hostnames according to IDNA rules and can convert them to the corresponding ASCII form called **Punycode**.

Some Unicode characters look nearly identical to Latin letters but are different characters. Attackers can craft hostnames that mimic legitimate brands to deceive users. Therefore:

- Do not verify a host by visually inspecting the string displayed in the UI.
- When checking permissions, use the hostname normalized by the URL parser and compare it strictly against an allowlist.
- When displaying external links in UI, consider displaying the hostname clearly and warning on confusing internationalized domains.
- Do not use string matching like `includes("example.com")` or `endsWith("example.com")` without checking domain boundaries.

Incorrect validation example:

```js
// Wrong: attacker-example.com or example.com.attacker.test
// can cause this string check to yield unintended results.
if (input.includes("example.com")) {
  // Allow?
}
```

Instead:

```js
const url = new URL(input);
const allowedHosts = new Set([
  "app.example.com",
  "docs.example.com"
]);

if (!allowedHosts.has(url.hostname)) {
  throw new Error("Host not allowed");
}
```

If subdomains must be allowed, enforce DNS label boundaries, e.g., host equals `example.com` or ends with `.example.com`; you still need to clearly define which subdomains are trusted. Do not assume all same-site subdomains are trustworthy.

## 6. Safe URL validation in applications

A safe workflow typically consists of these steps:

1. **Choose an explicit base URL** if relative URLs are accepted.
2. **Parse with `new URL()`** and handle parse errors.
3. **Check the protocol** per feature requirements.
4. **Reject credentials** unless there is a valid use case.
5. **Compare origin/hostname/port** against an allowlist after parsing.
6. **Validate path, query, and fragment** according to specific business rules.
7. Use the validated URL for navigation or making requests; never revert to using the raw input string.

### 6.1. Allowlist validation function for HTTPS URLs

```js
const ALLOWED_ORIGINS = new Set([
  "https://app.example.com",
  "https://docs.example.com"
]);

function parseAllowedHttpsUrl(input, base = "https://app.example.com/") {
  let url;

  try {
    url = new URL(input, base);
  } catch {
    return null;
  }

  if (url.protocol !== "https:") return null;
  if (url.username !== "" || url.password !== "") return null;
  if (!ALLOWED_ORIGINS.has(url.origin)) return null;

  return url;
}

const accepted = parseAllowedHttpsUrl("/account");
const rejected = parseAllowedHttpsUrl("https://attacker.test/");

console.log(accepted?.href); // https://app.example.com/account
console.log(rejected);       // null
```

This function validates the URL after the browser parser resolves and normalizes it. The allowlist consists of **absolute origins**; do not use wildcards or prefix comparisons. If the application needs HTTP in local environments, use separate environment configuration and restrict it to development.

### 6.2. Safe redirects

Open redirects often occur when an application accepts a parameter like `?returnUrl=...` and redirects to that value without validation. A relative URL can also use the `//attacker.test/path` form to switch hosts.

If the feature only allows same-origin redirects:

```js
function safeReturnPath(input) {
  const trustedOrigin = "https://app.example.com";
  let target;

  try {
    target = new URL(input, trustedOrigin);
  } catch {
    return "/home";
  }

  if (target.protocol !== "https:") return "/home";
  if (target.origin !== trustedOrigin) return "/home";
  if (target.username || target.password) return "/home";

  return target.pathname + target.search + target.hash;
}
```

If the business logic requires redirecting to multiple hosts, use an explicit origin allowlist and check each origin after parsing. Do not permit arbitrary hosts just because the URL uses HTTPS.

### 6.3. Segment-based path validation

Raw prefix checks are error-prone:

```js
// Wrong: /reports-evil also starts with /reports
if (url.pathname.startsWith("/reports")) {
  allow();
}
```

If only the reports route and its sub-routes are permitted:

```js
function isReportsRoute(pathname) {
  return pathname === "/reports" || pathname.startsWith("/reports/");
}
```

This is only client-side routing validation. **Permission to view reports must be verified on the server** after the route is resolved; never use the URL path as proof that the user has access rights.

For routes with dynamic parameters, prefer routers that explicitly define segments and validate each parameter. If the backend decodes separators or normalizes paths differently from the browser, verify with integration tests rather than assuming a JavaScript function covers everything.

## 7. URLs in the DOM: avoiding URL injection and XSS

A URL is not only a navigation address. When inserted into the DOM, it can become a **navigation sink** or a resource-loading sink. A value like `javascript:...` can be dangerous if placed in a URL attribute capable of executing code.

Do not inject untrusted data into HTML via string concatenation:

```js
// Unsafe: both builds HTML from untrusted data
// and fails to control the href protocol.
container.innerHTML = '<a href="' + userUrl + '">' + userLabel + '</a>';
```

Parse and validate the URL first, then create nodes using DOM APIs:

```js
function appendExternalLink(container, rawUrl, label) {
  let url;
  try {
    url = new URL(rawUrl);
  } catch {
    return false;
  }

  if (!["https:", "http:"].includes(url.protocol)) return false;
  if (url.username || url.password) return false;

  const link = document.createElement("a");
  link.href = url.href;
  link.textContent = label;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  container.append(link);
  return true;
}
```

Only allow HTTP if the feature truly requires HTTP links; for sensitive applications, require HTTPS. `textContent` sets the label as plain text, preventing it from being interpreted as HTML. `noopener` prevents the newly opened page from controlling `window.opener`; `noreferrer` also limits sending the referrer per its behavior.

**Protocol validation must happen after parsing.** Do not just look for `https` at the start of the input, as the input could be a relative URL, a URL with credentials, a protocol-relative URL, or contain characters/encodings that alter interpretation.

## 8. Query parameters: duplicate values and ordering

A query string does not always have a single unique representation. Two URLs:

```text
https://app.example.com/search?a=1&b=2
https://app.example.com/search?b=2&a=1
```

may mean the same thing to an application, but are not necessarily equivalent to every signing system, cache, or backend. Similarly, duplicate parameters can be interpreted in multiple ways:

```text
?role=user&role=admin
```

One library might take the first value, another the last value, and another might return a list. If the access control layer and the business logic layer pick different values, parameter pollution can occur.

With `URLSearchParams`:

```js
const url = new URL(
  "https://app.example.com/action?role=user&role=admin"
);

console.log(url.searchParams.get("role"));    // First value
console.log(url.searchParams.getAll("role")); // ["user", "admin"]
```

**Choose an explicit policy:**

- For critical single-value parameters such as `redirect`, `role`, or `accountId`, reject the request if they appear multiple times.
- For intentionally multi-valued parameters, process them as a list and validate every value.
- The backend must use one consistent rule across validation, authorization, and business logic.
- If URLs are signed, query canonicalization rules (ordering, encoding, duplicates, empty values) must match between signer and verifier.

Example rejecting duplicate redirect parameters:

```js
const url = new URL(location.href);
const redirects = url.searchParams.getAll("returnUrl");

if (redirects.length !== 1) {
  throw new Error("returnUrl must appear exactly once");
}

const target = parseAllowedHttpsUrl(redirects[0]);
if (!target) throw new Error("Invalid redirect URL");
```

## 9. URL normalization and related security boundaries

| Boundary/mechanism | How URL normalization affects it | What to verify |
| --- | --- | --- |
| Origin and SOP | Parsed scheme, host, and port determine the origin | Compare `URL.origin`, not raw strings |
| CORS | The `Origin` request header is the document's origin, while target URL decides where the request is sent | Do not use target URL in place of an allowed-origin allowlist |
| Cookie | Target URL and request context affect cookie domain/path/SameSite/Secure | Determine the actual URL after redirects and scheme |
| CSRF | Navigation/action URLs can point to state-changing endpoints | Verify origin, CSRF token, and server-side authorization |
| CSP | `connect-src`, `img-src`, `frame-src` can restrict load/connect targets | Check final URL after resolution/redirects |
| XSS | URLs placed in DOM attributes can trigger dangerous protocols or navigation | Parse, allowlist scheme/host, and use DOM APIs |
| Redirect | Relative, protocol-relative URLs, and credentials can change destinations | Resolve against trusted base, verify origin |
| Cache/signature | Encoding, query ordering, and paths can produce different keys | Use a consistent canonicalization algorithm |

URL normalization does not replace the mechanisms above. It is the step that helps all components understand **the actual address the application is handling** before enforcing the corresponding policy.

## 10. Hands-on: observe how browsers parse and normalize URLs

Open DevTools → Console on any page and run this snippet:

```js
const samples = [
  "HTTPS://Example.COM:443/a/../profile",
  "https://example.com/%2e%2e/admin",
  "https://example.com/a%2Fb",
  "https://user:pass@example.com/account",
  "https://example.com.attacker.test/",
  "//cdn.example.net/app.js",
  "/login?next=%2Fadmin#form"
];

for (const input of samples) {
  try {
    const url = new URL(input, "https://app.example.com/current/page");
    console.log({
      input,
      href: url.href,
      origin: url.origin,
      hostname: url.hostname,
      username: url.username,
      pathname: url.pathname,
      search: url.search,
      hash: url.hash
    });
  } catch (error) {
    console.log({ input, error: error.message });
  }
}
```

### Prediction Table

| Input | What to confirm |
| --- | --- |
| `HTTPS://Example.COM:443/a/../profile` | Scheme/host are normalized; default port and dot segments are resolved |
| `https://example.com/%2e%2e/admin` | Browser recognizes encoded dot segments per the URL parser |
| `https://example.com/a%2Fb` | Observe the encoded slash in `pathname`; do not assume every server preserves it |
| `https://user:pass@example.com/account` | Host is `example.com`; username/password are separate components |
| `https://example.com.attacker.test/` | Host is not `example.com` |
| `//cdn.example.net/app.js` | Base URL determines scheme, but host switches to `cdn.example.net` |
| `/login?next=%2Fadmin#form` | Relative path is resolved against base; query and fragment are separate components |

**Questions after running:**

1. Why can the first two URLs serialize to the same path?
2. Why does `url.origin` not show username/password?
3. Why is `//cdn.example.net/app.js` not a same-host path with the base URL?
4. Why does `pathname` preserving percent-encoding not mean the backend will handle it like the browser?
5. Once a URL parses successfully, what additional conditions must be checked before navigating?

## 11. Security test suite for URL normalization

For features accepting user-supplied URLs, create test cases for each component instead of testing only ordinary strings.

| Category | Example input | Desired policy outcome |
| --- | --- | --- |
| Disallowed scheme | `javascript:alert(1)`, `data:text/html,...` | Reject if the feature only allows HTTP(S) |
| Spoofed host | `https://example.com.attacker.test/` | Does not match allowlist |
| Credentials | `https://trusted.example@attacker.test/` | Reject credentials; identify true hostname as `attacker.test` |
| Protocol-relative | `//attacker.test/path` | Resolve then check origin; reject if host is disallowed |
| Default port | `https://example.com:443/` | Compare normalized origin against HTTPS default |
| Non-allowlisted port | `https://example.com:8443/` | Reject if port is not part of an allowed origin |
| Dot segment | `/public/../admin` | Route is evaluated by canonical path and permission-checked |
| Encoded dot segment | `/public/%2e%2e/admin` | Result must not bypass route controls |
| Double encoding | `/public/%252e%252e/admin` | Do not decode repeatedly beyond specification |
| Encoded separator | `/users/a%2Fadmin` | Proxy/server/router handle consistently; enforce explicit policy |
| Duplicate query | `?role=user&role=admin` | Reject or handle multi-values consistently |
| Query with plus sign | `?q=C%2B%2B` and `?q=C++` | Verify decode rules and actual values |
| Unicode hostname | Domain with Latin-lookalike characters | Parse IDNA and compare normalized hostname; prevent visual confusion |
| Relative URL | `../account`, `/login` | Resolve with specified base and validate destination |

### How to evaluate results

For each test, record:

1. The original raw input string.
2. The URL value after browser parsing/serialization.
3. `origin`, `hostname`, `port`, `pathname`, `searchParams`, and fragment.
4. The URL actually used by the request in Network, including redirects if any.
5. How the reverse proxy and backend route/decode the value.
6. The allow/deny decision and rationale.

Do not conclude a test is safe merely because the browser refused to navigate. Verify **whether a request was sent**, **which path the server received**, and **whether the server performed any sensitive action**.

## 12. Synthesis scenario: post-login redirect

**Context:** the application `https://app.example.com` accepts a `returnUrl` parameter to send users back to their original page after logging in. Legacy code:

```js
const target = new URLSearchParams(location.search).get("returnUrl");
location.href = target || "/home";
```

This code allows many types of relative and absolute URLs, including external hosts or unwanted schemes. Harden it per these requirements:

- Redirect only within the `https://app.example.com` origin.
- Reject `returnUrl` if it appears multiple times.
- Reject credentials and non-HTTPS protocols.
- Use the parsed URL, not the raw input again.
- If invalid, fall back to `/home`.

One implementation:

```js
function resolveLoginReturnUrl(search) {
  const params = new URLSearchParams(search);
  const values = params.getAll("returnUrl");
  if (values.length > 1) return "/home";
  if (values.length === 0 || values[0] === "") return "/home";

  let target;
  try {
    target = new URL(values[0], "https://app.example.com/");
  } catch {
    return "/home";
  }

  if (target.protocol !== "https:") return "/home";
  if (target.origin !== "https://app.example.com") return "/home";
  if (target.username || target.password) return "/home";

  return target.pathname + target.search + target.hash;
}

location.assign(resolveLoginReturnUrl(location.search));
```

**Note:** frontend validation helps avoid incorrect UI navigation, but the server must still validate redirects if the login endpoint performs redirects via HTTP `Location`. If the URL is stored in session or passed across multiple components, each trust boundary must enforce the same policy. Never let frontend validation become an excuse to skip server checks.

### Completion Criteria

The exercise is complete when:

- Valid URLs within the allowed origin still redirect properly.
- Off-host URLs, different schemes, different ports, outbound protocol-relative URLs, or URLs with credentials are all rejected.
- Duplicate query parameters are handled per the stated policy.
- Browser parse results and server redirect results do not conflict.
- Test evidence exists from Console, Network, and server logs.

## 13. Checklist for handling URLs in web applications

- [ ] Parse using standard URL APIs instead of custom regex string splitting.
- [ ] Resolve relative URLs with a trusted base URL.
- [ ] Check protocol, hostname, port, and origin after parsing.
- [ ] Reject username/password if the feature does not require URL credentials.
- [ ] Use exact allowlists; do not use `includes()` or hostname prefixes.
- [ ] Encode per component; use `URLSearchParams` for queries.
- [ ] Do not decode the entire URL and do not decode repeatedly.
- [ ] Explicitly define handling for dot segments, encoded slashes/backslashes, and duplicate queries.
- [ ] Align normalization across browser, CDN, reverse proxy, and backend.
- [ ] Check permissions on the final resource on the server.
- [ ] When inserting URLs into the DOM, parse/validate first and use safe DOM APIs.
- [ ] Test redirects, fragments, Unicode URLs, and parser differential cases.

### Takeaway

**URL normalization determines the address the browser actually understands, but does not by itself prove that the address is trustworthy.** Parse first, inspect each component after parsing, encode/decode in the right context, and keep interpretation consistent between browser and backend. In particular, origins must be compared from parsed URLs; redirects and URL sinks require protocol/host allowlists; paths, queries, and percent-encoding must be checked against exact router rules. All access permissions and sensitive actions must still be verified on the server.
