# Redirect test: security testing for redirect flows

## 1. What is a redirect test?

A **redirect test** tests how an application directs a browser or HTTP client from one URL to another. Redirects help complete login, return users to a previous page, switch to canonical URLs, or navigate after saving data. Uncontrolled redirects can send users to fraudulent websites, leak authorization codes, tokens, or URL data, create navigation loops, or cause backends to access unintended resources.

Web applications typically redirect via HTTP 3xx responses with a `Location` header, via JavaScript such as `window.location.assign()`, or via a client-side router. Each approach has different boundaries and behaviors. Testing must determine who chooses the destination, how that value is parsed/normalized, which credentials or referrers the browser sends in subsequent steps, and whether the server checks permissions on every request.

Example of an endpoint accepting a `next` parameter:

```text
https://app.example.test/login?next=https%3A%2F%2Fattacker.example
```

If the server places the `next` value directly into the `Location` header, users may log in on the legitimate website and then be redirected to a website controlled by an attacker. This is a form of **open redirect**. Redirect endpoints can also be abused in phishing because the initial link carries a trusted domain.

**Principle:** the application should select destinations from a server-managed route key or allowlist. If it must accept a URL, parse it with a standard URL parser, validate the exact scheme and origin, restrict path/query, and construct `Location` only from the verified value. Testing must inspect both the first response and the entire final redirect chain.

This lesson belongs to the **Advanced Testing** chapter of module **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY**. The content connects redirects with origin, URL parsing, authentication, OAuth/OIDC, cookies, Referrer-Policy, HTTP status codes, SSRF, and web application security testing.

After this lesson, you will be able to:

- Distinguish HTTP redirects from client-side navigation.
- Interpret status codes 301, 302, 303, 307, and 308.
- Identify open redirects via `next`, `returnUrl`, `continue`, `redirect`, and callbacks.
- Parse URLs with a standard parser and validate exact origins.
- Identify protocol-relative URLs, dangerous schemes, userinfo, backslashes, and CRLF.
- Design redirects using route keys or allowlists.
- Test redirect chains, loops, and method preservation.
- Protect login, logout, OAuth/OIDC callbacks, and return URLs.
- Distinguish browser redirects from redirects in server-side fetches.
- Assess impacts on cookies, referrer, and sensitive data.
- Write unit tests, integration tests, and browser tests for redirects.
- Practice redirect testing locally with Node.js.

## 2. Types of redirects in web applications

### 2.1. HTTP redirect

The server returns a 3xx response and a `Location` header:

```http
HTTP/1.1 302 Found
Location: /dashboard
Cache-Control: no-store
```

The browser receives the response and sends a new request to the target URL. `Location` can be an absolute URI or a relative URI. For relative URIs, the browser resolves them against the URL of the current response.

Examples:

- `/dashboard`: path on the same origin.
- `https://portal.example.test/dashboard`: absolute URL.
- `../account`: path relative to the current URL.
- `//other.example.test/path`: protocol-relative URL, inheriting the current scheme while switching to a different host.

Do not treat `Location` as a harmless display string. It dictates where the browser sends the next request.

### 2.2. Client-side redirect

JavaScript can navigate using:

```js
window.location.assign("/dashboard");
window.location.replace("/dashboard");
```

`assign()` adds an entry to browser history; `replace()` replaces the current entry. Both navigate the browser, but neither produces a server 3xx response for the initial call.

If the destination value comes from a query string, DOM, message, or API, client-side redirects also require validation. Do not let untrusted data become a navigation URL simply because the code runs in the browser.

### 2.3. SPA router redirect

An SPA can navigate internally via its router without loading a new document. The router might receive `returnTo` from query parameters or state after login. Even though no HTTP 3xx is emitted, redirecting to an external URL can still create an open redirect or enable phishing.

Distinguish internal routes from absolute URLs. If a router has a `navigate()` API intended only for internal routes, do not pass user-controlled URLs into APIs that open external links.

### 2.4. Redirects in server-side fetches

A backend may fetch a user-supplied URL, and its HTTP client may automatically follow redirects. This differs from browser navigation. If the server fetches a URL and follows a redirect to `127.0.0.1`, a private network, or a metadata endpoint, the risk can escalate into **SSRF**.

For example, features that import images from URLs, validate webhooks, or generate previews can inadvertently access internal addresses after a redirect. The backend must validate the destination at every hop, limit redirect counts, verify DNS/IP per policy, and block loopback/private/link-local/metadata destinations according to the threat model.

Do not use browser redirect test results to conclude that server-side fetches are safe.

## 3. HTTP status codes and method behavior

Common redirect status codes:

| Status | Meaning | Method when followed |
|---|---|---|
| 301 Moved Permanently | Resource has permanently moved | For POST, user agents may change it to GET due to historical behavior |
| 302 Found | Temporary redirect | For POST, user agents may change it to GET due to historical behavior |
| 303 See Other | See another resource | Usually followed with GET, except HEAD |
| 307 Temporary Redirect | Temporary redirect | Preserves method and body |
| 308 Permanent Redirect | Permanent redirect | Preserves method and body |

### 3.1. 301 and 308

Use permanent redirects when the old address has genuinely been replaced. Browsers, proxies, or caches may store redirect results according to caching rules. If misconfigured, changing the destination later can be hard to control because clients keep using cached redirects.

Testing should inspect `Cache-Control`, cache duration, behavior after route changes, and whether browsers continue using the old URL.

### 3.2. 302 and 307

Use temporary redirects when the destination may change or applies only to a specific session/situation. If the request method and body must be preserved, use 307 or 308 as required.

Do not choose 302 for POST out of habit. Browsers and clients may convert POST to GET when following 301/302; this can alter business semantics.

### 3.3. 303 after POST

The Post/Redirect/Get (PRG) pattern commonly uses 303 after the server processes a POST successfully:

```http
HTTP/1.1 303 See Other
Location: /orders/confirmation
Cache-Control: no-store
```

The browser continues with a GET request to the confirmation page. This prevents refreshing the result page from resubmitting the POST that created the order. Testing must confirm that the subsequent request is a GET and the write operation is not duplicated.

### 3.4. 307 and 308 preserve the body

307/308 require the client to preserve the method and body when following a redirect. This matters for POST/PUT requests carrying payloads. If the destination is another origin, the body may be sent to another server depending on the client's redirect policy; therefore, redirect only to trusted origins and ensure you understand what data will be forwarded.

Do not redirect requests carrying credentials or sensitive bodies to user-controlled hosts.

### 3.5. Do not confuse 304 with a redirect

304 Not Modified is a response for cache validation, not a normal navigation instruction. Do not write tests that lump all 3xx statuses into a single redirect category with the same meaning.

## 4. Open redirect

### 4.1. What is an open redirect?

An open redirect occurs when an application accepts a target URL from untrusted input and redirects to it without proper policy validation.

Vulnerable example:

```js
const next = new URLSearchParams(location.search).get("next");
window.location.assign(next);
```

Or on the server side:

```js
res.writeHead(302, {
  Location: req.query.next
});
res.end();
```

If an attacker sends a link containing `next=https://attacker.example`, the application becomes an intermediary that sends the user to another domain. The trusted domain in the initial link can make victims less suspicious.

### 4.2. Parameters to look for

When reviewing routes and APIs, look for commonly used names:

- `next`
- `return`
- `returnUrl`
- `return_to`
- `redirect`
- `redirect_uri`
- `continue`
- `callback`
- `target`
- `destination`
- `url`
- `goto`
- `post_logout_redirect_uri`

Do not check only query strings. Target values can come from form bodies, JSON, cookies, sessions, databases, OAuth state, or SPA router state.

### 4.3. Security impact

Open redirects can facilitate:

- Phishing via links bearing a legitimate domain at the initial step.
- Leakage of authorization codes or query data across a redirect chain.
- Bypassing weak callback checks based on intermediate domains.
- Sending users to fake pages after login or logout.
- Creating trustworthy-looking links to distribute malware or credential-harvesting pages.
- Amplifying the impact of flaws in OAuth/OIDC or password reset flows.

An open redirect does not automatically give an attacker permission to read cookies of the original origin. Cookies still obey domain/path/SameSite/Secure and browser policies. However, a redirect can cause users to submit data or credentials to a different destination in subsequent actions.

### 4.4. Post-login redirect

Common flow:

1. The user visits a page requiring authentication.
2. The application saves the return path.
3. The user logs in.
4. The server redirects to the saved path.

If step 2 stores an arbitrary URL and step 4 emits `Location` directly, the login endpoint can become an open redirect. Store a route key or validated internal path rather than storing a client-supplied full URL.

### 4.5. Post-logout redirect

Some applications accept a `returnUrl` after logout. Without an allowlist, an attacker can craft a logout link that sends users to a fake site. If logout is used in Single Logout or OIDC RP-Initiated Logout, apply a callback allowlist per provider/client configuration.

## 5. URL parsing and validation

### 5.1. Use a standard URL parser

Do not validate URLs using string comparisons such as:

```js
if (target.startsWith("https://app.example.com")) {
  // Wrong: can accept app.example.com.attacker.test
}
```

Parse using the `URL` API:

```js
const target = new URL(input, "https://app.example.com");

if (target.origin !== "https://app.example.com") {
  throw new Error("Redirect origin is not allowed");
}
```

Compare exact `origin`, which includes scheme, host, and port. `https://app.example.com` differs from `http://app.example.com`, different ports, and different subdomains.

### 5.2. Protocol-relative URLs

A value starting with `//` inherits the current scheme while switching the host:

```text
//attacker.example/path
```

If checks only verify that the string does not start with `http`, this value can still redirect cross-origin. Use a URL parser and compare the resulting origin.

### 5.3. Userinfo in URLs

A URL can contain userinfo before the hostname:

```text
https://app.example.com@attacker.example/path
```

Readers may focus on `app.example.com` and misread the actual host. In a URL parser, the hostname is `attacker.example`. When validating redirects, reject username/password unless the application has a clear use case.

### 5.4. Domain suffixes and lookalikes

Do not use suffix checks without boundaries:

```js
target.hostname.endsWith("example.com")
```

Strings like `notexample.com` or `example.com.attacker.test` can be mishandled if the code does not check boundaries properly. Ideally use an exact hostname/origin allowlist. If subdomains are permitted, validate hostnames with a dot-delimited suffix rule and maintain a clear policy on who manages subdomains.

### 5.5. Dangerous schemes

Redirects should use only schemes intentionally supported by the application, typically HTTPS for external destinations and relative paths for internal ones. Reject schemes such as `javascript:`, `data:`, `file:`, `blob:`, or custom protocols unless there is a reviewed use case.

Do not assume that `new URL()` succeeding means the URL is safe. The parser only parses syntax; the application must still validate scheme, origin, credentials, and route.

### 5.6. Backslashes and parser discrepancies

Some parsers normalize backslashes in URLs with an authority just like forward slashes. If one layer checks `\` using custom rules while the browser interprets it per WHATWG URL, different layers may interpret the same input differently.

Reject backslashes and control characters before parsing when they are not allowed in redirect inputs. Do not perform repeated manual decoding. Use the same parser/validation rule where input is received and where the header is emitted.

### 5.7. CRLF and header injection

Do not concatenate user values into the `Location` header or manually construct HTTP responses via strings. CR/LF can corrupt header structure if allowed by the framework or server.

Modern frameworks generally reject certain control characters in headers, but that is a last line of defense. Validate input before building responses and use standard header APIs.

## 6. Choosing safe destinations

### 6.1. Prefer route keys

The best design is for the client to send a predefined route key, which the server maps to a fixed path:

```js
const destinations = new Map([
  ["home", "/"],
  ["dashboard", "/dashboard"],
  ["settings", "/settings"],
  ["complete", "/orders/confirmation"]
]);

function resolveDestination(key) {
  return destinations.get(key) || "/";
}

const locationHeader = resolveDestination(request.query.destination);
res.redirect(303, locationHeader);
```

The client cannot instruct the server to redirect to an arbitrary host. If certain filters need to be preserved, accept only allowlisted query parameters and validate their types/lengths.

### 6.2. Exact origin allowlist

If the product must redirect to multiple websites, declare exact origins in server-side configuration:

```js
const allowedOrigins = new Set([
  "https://portal.example.com",
  "https://docs.example.com"
]);

function validateExternalRedirect(input) {
  let url;

  try {
    url = new URL(input);
  } catch {
    return null;
  }

  if (url.protocol !== "https:") return null;
  if (url.username || url.password) return null;
  if (!allowedOrigins.has(url.origin)) return null;

  return url.href;
}
```

The allowlist must be managed by a trusted system. Do not allow users to add origins to the allowlist via profiles or query parameters without a verification workflow.

### 6.3. Allow only internal relative paths

If a redirect only needs to return to a page within the same application, accept validated internal paths and reject absolute/protocol-relative URLs. Paths can be further restricted using a route allowlist or router name.

Do not check only `startsWith("/")`: the value `//attacker.example` also starts with a slash. Parse and check the origin, and reject `//`, backslashes, and control characters.

### 6.4. Check query and fragment

Queries/fragments can carry tokens, emails, search terms, or state. If the application does not need to preserve them, strip them from the redirect target. If needed, preserve only allowlisted keys, check types/lengths, and do not forward credentials.

Fragments are not sent in the initial HTTP request to the server, but JavaScript on the destination page can read them. Do not use fragments to pass secrets across redirects.

### 6.5. Safe fallback

When a target is invalid, redirect to a same-origin default page such as `/` or an error page. Do not echo invalid input into `Location`, HTML, or error messages. Log a sanitized security event if tracking rejection counts is needed.

## 7. Redirect chains and redirect loops

### 7.1. Redirect chain

A redirect chain has multiple hops:

```text
/login
  -> /auth/continue
      -> https://id.example.com/authorize
          -> /auth/callback
              -> /dashboard
```

Each step may be handled by a different system. Testing only the first endpoint can miss an intermediate hop that redirects to an unintended host.

Record every status, `Location`, origin, and method in the test environment. In production, use trace/request IDs to correlate steps without logging tokens or full queries.

### 7.2. Redirect loop

A loop occurs when A redirects to B and B redirects back to A, or when middleware always redirects due to an incorrect condition:

```text
/login -> /login
```

Common causes:

- Session cookie is not sent or not read.
- Reverse proxy reports the wrong HTTP/HTTPS scheme.
- HTTPS redirect middleware is unaware of TLS termination.
- Locale or canonical URL routes repeat.
- Incorrect authentication condition.
- Inconsistent trailing slash/case normalization.

Testing must enforce a hop limit and verify that the flow eventually reaches the expected page or returns a controlled error.

### 7.3. Limiting redirect count

HTTP clients and browsers enforce their own limits on redirect counts, but applications should not rely on those limits to handle loops. Server-side fetches should set an explicit max redirects limit. For browser flows, tests should inspect each response or monitor navigations to detect loops.

### 7.4. Caching and stale redirects

301/308 redirects can be cached. When destinations change, users may continue following the old redirect. Use an appropriate status and cache policy matching the route's nature. Do not use permanent redirects for targets that vary by user/session.

## 8. Authentication and OAuth/OIDC redirects

### 8.1. redirect_uri must match exactly

OAuth/OIDC authorization requests use `redirect_uri` to specify the callback. The authorization server must match the URI against registered callbacks per the profile/provider requirements. Do not use broad wildcards or loose string-based domain checks.

A redirect endpoint in the application must not allow turning a validated callback into an arbitrary URL supplied by query parameters.

### 8.2. state and PKCE

`state` binds the response to the initial request and prevents request forgery in OAuth client flows. PKCE protects the authorization code via verifier/challenge. The two mechanisms solve different goals and must be implemented according to the appropriate flow.

Do not omit `state` just because `redirect_uri` is allowlisted. Do not use `state` as an unverified target URL. If `state` contains a reference to a return route, store the mapping server-side/in session or sign and validate the payload as designed.

### 8.3. Authorization codes and tokens in redirect chains

An authorization code may appear on the callback URL briefly. Never let the callback forward the entire query string to external destinations, analytics, third-party scripts, or logs.

After validating `state` and exchanging the code according to the flow, clean the URL/history if appropriate. Subsequent redirects should point to a clean path containing no code or token.

Do not place access tokens or refresh tokens in query strings. Control `Referrer-Policy` and third-party scripts on callback pages.

### 8.4. Logout callback

OIDC logout may include `post_logout_redirect_uri`. Accept only URIs registered for the client and verify state/flow per provider. Do not use an unrestricted `returnUrl` as a post-logout callback.

## 9. Redirects and browser security context

### 9.1. Cookies per request

A redirect does not transfer cookies directly from the old origin to the new origin. The browser decides which cookies to send on each request based on domain, path, Secure, SameSite, partitioning, and navigation context.

When testing cross-site redirects, inspect the actual requests in the Network tab. Do not assume cookies of `app.example.com` will be sent to `attacker.example` merely because the application redirected there.

### 9.2. SameSite and top-level navigation

SameSite affects whether cookies are sent in cross-site contexts. Behavior also depends on method and navigation type. A redirect chain can alter the site context between requests.

Login/logout and callback testing should use a real browser or browser automation to observe cookie request headers, rather than relying solely on unit tests of a URL validator.

### 9.3. Referrer-Policy

When a browser navigates across origins, the `Referer` header may disclose the source origin or URL depending on `Referrer-Policy`. Sensitive query data in the source URL can leak if the policy permits sending the full URL.

Use an appropriate policy, typically at least `strict-origin-when-cross-origin` for general websites, and consider `no-referrer` for callbacks or pages handling secrets. Policy does not prevent JavaScript from sending `location.href` to analytics on its own.

### 9.4. HTTPS and HSTS

Do not redirect users over HTTP if HTTPS can be served directly. Use HTTPS by default, configure HSTS appropriately, and avoid introducing an intermediate HTTP step that could be intercepted. Test legacy HTTP URLs, proxy/load balancer TLS termination, and canonical hosts.

### 9.5. window.opener and external links

If opening an external destination in a new tab via a link, consider `rel="noopener"` and appropriate policies so the target page cannot manipulate the opening window. This relates to navigation/tab relationships and does not replace validating redirect targets.

## 10. Redirect test matrix

A good test suite should cover multiple input categories:

| Category | Sample input | Expected result |
|---|---|---|
| Valid relative path | `/dashboard` | Internal redirect only |
| Same-origin absolute URL | `https://app.example.test/dashboard` | Accepted if route is allowed |
| External origin | `https://attacker.example/` | Rejected if not on allowlist |
| Protocol-relative | `//attacker.example/` | Rejected |
| Userinfo | `https://app.example.test@attacker.example/` | Rejected |
| Dangerous scheme | `javascript:alert(1)` | Rejected |
| Data/file scheme | `data:text/html,...`, `file:///...` | Rejected |
| Backslash | `\\attacker.example\path` | Rejected |
| CR/LF | `%0d%0aX-Test:yes` | Rejected |
| Encoded separator | `%2f%2fattacker.example` | Parse then check origin; do not trust raw string |
| Double encoding | `%252f%252fattacker.example` | Do not decode repeatedly; reject if invalid |
| Lookalike host | `app.example.test.attacker.example` | Rejected |
| Wrong host suffix | `notapp.example.test` | Rejected |
| Different port | `https://app.example.test:8443/` | Rejected if port is not allowlisted |
| Sensitive query | `/done?token=...` | Strip or reject disallowed query |
| Fragment | `/done#access_token=...` | Do not pass secrets |
| Redirect chain | A → B → C | Every hop matches allowlist and ends as expected |
| Redirect loop | A → B → A | Loop detected, no infinite retry |
| POST + 303 | POST → /done | Next request is GET |
| POST + 307 | POST → /target | Preserves method/body |
| POST + 308 | POST → /target | Preserves method/body |
| Cached permanent redirect | Stale 301/308 | Cache behavior obeys policy |

Include valid business cases such as locale paths, allowlisted query filters, internal callbacks, and fallback routes. Do not test only a bad-payload list; ensure legitimate flows continue working.

## 11. Automated testing

### 11.1. Unit testing the URL validator

Test the validation function independently of the HTTP server:

```js
import assert from "node:assert/strict";

const BASE = "https://app.example.test";
const ALLOWED_PATHS = new Set([
  "/",
  "/dashboard",
  "/settings",
  "/done"
]);

function validateInternalRedirect(input) {
  if (
    typeof input !== "string" ||
    input.length === 0 ||
    input.length > 512 ||
    /[\u0000-\u001F\u007F\\]/.test(input)
  ) {
    return "/";
  }

  let target;

  try {
    target = new URL(input, BASE);
  } catch {
    return "/";
  }

  if (target.origin !== BASE) return "/";
  if (target.protocol !== "https:") return "/";
  if (target.username || target.password) return "/";
  if (!ALLOWED_PATHS.has(target.pathname)) return "/";
  if (target.search || target.hash) return "/";

  return target.pathname;
}

assert.equal(validateInternalRedirect("/dashboard"), "/dashboard");
assert.equal(
  validateInternalRedirect("https://app.example.test/settings"),
  "/settings"
);
assert.equal(validateInternalRedirect("//attacker.example"), "/");
assert.equal(validateInternalRedirect("https://attacker.example"), "/");
assert.equal(validateInternalRedirect("javascript:alert(1)"), "/");
assert.equal(
  validateInternalRedirect("https://app.example.test@attacker.example/"),
  "/"
);
assert.equal(validateInternalRedirect("/done?token=FAKE"), "/");
assert.equal(validateInternalRedirect("/done#secret"), "/");
assert.equal(validateInternalRedirect("/unknown"), "/");
assert.equal(validateInternalRedirect("/done\r\nX-Test: yes"), "/");

console.log("Redirect validator tests passed");
```

Unit tests prove validator logic for specific inputs. They do not verify whether the framework writes headers properly or whether the browser follows the chain as expected.

### 11.2. Integration test: do not auto-follow redirects

When testing the first response, disable automatic redirect following to observe the status and `Location`. If the client follows automatically, tests may see only the final response and miss a malicious intermediate endpoint.

Node.js example:

```js
import assert from "node:assert/strict";

const base = "http://127.0.0.1:8080";

const response = await fetch(
  base + "/safe?next=%2Fdone",
  { redirect: "manual" }
);

assert.equal(response.status, 302);
assert.equal(response.headers.get("location"), "/done");

console.log("First redirect response is valid");
```

In the browser Fetch API, manual redirects can return an opaque-redirect response and prevent reading status/Location. Use Node.js integration tests, browser automation navigation, or an appropriate HTTP test client to inspect each response.

### 11.3. Browser end-to-end test

Browser tests should verify:

- Starting URL.
- URL after each navigation.
- Final origin.
- Correct page displayed after login/logout.
- No loops.
- Method/body handled properly.
- Cookies sent only to appropriate destinations.
- Referrer contains no sensitive data.
- Back/forward history behaves as expected.

With Playwright or similar tools, you can observe navigation requests/responses and check the final URL. Do not assert only page text; a spoofed page can display identical content to the real page.

### 11.4. Testing server-side HTTP clients

If the backend fetches URLs and follows redirects, test that client separately:

- Disable auto-follow to inspect each hop.
- Limit the number of hops.
- Resolve hostnames and check IPs against policy.
- Revalidate every `Location`.
- Block loopback, private, link-local, and metadata IPs.
- Check redirects from HTTPS to HTTP.
- Do not forward Authorization/Cookie to other origins.
- Limit response size and timeout.

DNS rebinding and DNS changes between validation and connection must be considered in the SSRF threat model. Checking only the hostname string is insufficient to protect server-side fetches.

## 12. Local lab: testing open redirects

The lab creates an HTTP server bound only to `127.0.0.1`. The `/unsafe` endpoint demonstrates an open redirect; `/safe` accepts only allowlisted paths; `/by-key` uses route keys. Do not expose lab endpoints to the internet or use them with real tokens.

### 12.1. Create server.mjs

```js
import { createServer } from "node:http";

const ORIGIN = "http://127.0.0.1:8080";

const ALLOWED_PATHS = new Set([
  "/",
  "/done",
  "/settings"
]);

const DESTINATIONS = new Map([
  ["home", "/"],
  ["done", "/done"],
  ["settings", "/settings"]
]);

function validateInternalRedirect(input) {
  if (
    typeof input !== "string" ||
    input.length === 0 ||
    input.length > 512 ||
    /[\u0000-\u001F\u007F\\]/.test(input)
  ) {
    return "/";
  }

  let target;

  try {
    target = new URL(input, ORIGIN);
  } catch {
    return "/";
  }

  if (target.origin !== ORIGIN) return "/";
  if (target.protocol !== "http:") return "/";
  if (target.username || target.password) return "/";
  if (!ALLOWED_PATHS.has(target.pathname)) return "/";
  if (target.search || target.hash) return "/";

  return target.pathname;
}

function sendRedirect(res, status, location) {
  res.writeHead(status, {
    Location: location,
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer"
  });
  res.end();
}

const server = createServer((req, res) => {
  const requestUrl = new URL(req.url, ORIGIN);

  if (requestUrl.pathname === "/unsafe") {
    const next = requestUrl.searchParams.get("next") || "/";
    // Only demonstrates an open redirect vulnerability on loopback.
    sendRedirect(res, 302, next);
    return;
  }

  if (requestUrl.pathname === "/safe") {
    const next = requestUrl.searchParams.get("next");
    sendRedirect(res, 302, validateInternalRedirect(next));
    return;
  }

  if (requestUrl.pathname === "/by-key") {
    const key = requestUrl.searchParams.get("to");
    const destination = DESTINATIONS.get(key) || "/";
    sendRedirect(res, 302, destination);
    return;
  }

  if (requestUrl.pathname === "/post-303" && req.method === "POST") {
    sendRedirect(res, 303, "/done");
    return;
  }

  if (requestUrl.pathname === "/post-307" && req.method === "POST") {
    sendRedirect(res, 307, "/done");
    return;
  }

  if (requestUrl.pathname === "/post-308" && req.method === "POST") {
    sendRedirect(res, 308, "/done");
    return;
  }

  if (
    requestUrl.pathname === "/" ||
    requestUrl.pathname === "/done" ||
    requestUrl.pathname === "/settings"
  ) {
    res.writeHead(200, {
      "Content-Type": "text/plain; charset=utf-8",
      "Cache-Control": "no-store"
    });
    res.end("Local redirect test page: " + requestUrl.pathname + " method=" + req.method);
    return;
  }

  res.writeHead(404, {
    "Content-Type": "text/plain; charset=utf-8"
  });
  res.end("Not found");
});

server.listen(8080, "127.0.0.1", () => {
  console.log("Redirect lab listening at " + ORIGIN);
});
```

### 12.2. Create test-redirect.mjs

```js
import assert from "node:assert/strict";

const base = "http://127.0.0.1:8080";

async function checkRedirect(path, expectedStatus, expectedLocation, method = "GET") {
  const response = await fetch(base + path, {
    method,
    body: method === "POST" ? "sample=1" : undefined,
    redirect: "manual"
  });

  assert.equal(response.status, expectedStatus);
  assert.equal(
    response.headers.get("location"),
    expectedLocation
  );
}

await checkRedirect("/safe?next=%2Fdone", 302, "/done");
await checkRedirect("/safe?next=%2Fsettings", 302, "/settings");
await checkRedirect("/safe?next=https%3A%2F%2Fevil.example", 302, "/");
await checkRedirect("/safe?next=%2F%2Fevil.example", 302, "/");
await checkRedirect("/safe?next=javascript%3Aalert%281%29", 302, "/");
await checkRedirect("/safe?next=%2Fdone%3Ftoken%3DFAKE", 302, "/");
await checkRedirect("/safe?next=%2Fdone%0d%0aX-Test%3Ayes", 302, "/");
await checkRedirect("/safe?next=%5C%5Cevil.example", 302, "/");

await checkRedirect(
  "/by-key?to=done",
  302,
  "/done"
);
await checkRedirect(
  "/by-key?to=unknown",
  302,
  "/"
);

// The unsafe endpoint only demonstrates an open redirect in the local lab.
await checkRedirect(
  "/unsafe?next=https%3A%2F%2Fevil.example",
  302,
  "https://evil.example"
);

// Check the initial status and Location of POST redirects.
await checkRedirect("/post-303", 303, "/done", "POST");
await checkRedirect("/post-307", 307, "/done", "POST");
await checkRedirect("/post-308", 308, "/done", "POST");

async function checkFollowedPost(path, expectedMethod) {
  const response = await fetch(base + path, {
    method: "POST",
    body: "sample=1",
    redirect: "follow"
  });

  assert.equal(response.status, 200);
  assert.equal(
    await response.text(),
    "Local redirect test page: /done method=" + expectedMethod
  );
}

await checkFollowedPost("/post-303", "GET");
await checkFollowedPost("/post-307", "POST");
await checkFollowedPost("/post-308", "POST");

console.log("All redirect integration checks passed");
```

### 12.3. Run the lab

Open a first terminal in the directory containing `server.mjs`:

```bash
node server.mjs
```

Open a second terminal in the same directory:

```bash
node test-redirect.mjs
```

Open a browser and try these URLs:

```text
http://127.0.0.1:8080/safe?next=%2Fdone
http://127.0.0.1:8080/safe?next=https%3A%2F%2Fevil.example
http://127.0.0.1:8080/unsafe?next=https%3A%2F%2Fevil.example
http://127.0.0.1:8080/by-key?to=done
```

On the `/unsafe` endpoint, the browser leaves loopback and moves to the external hostname in `Location`; there is no need to open that external website to test. If the browser blocks it or has no connectivity, the header can still be verified with the integration test.

### 12.4. Observe the results

- `/safe?next=%2Fdone` returns 302 with `Location: /done`.
- `/safe?next=https...` returns `/` because the origin is not allowed.
- Protocol-relative URLs are rejected.
- `javascript:` and backslashes are rejected.
- Queries containing a fake token are rejected instead of forwarded.
- `/by-key?to=done` selects only declared routes.
- `/unsafe` demonstrates an external input passed straight into `Location`.
- POST endpoints return the expected 303/307/308 status codes to verify method semantics.

### 12.5. Lab limitations

The lab demonstrates URL validation and the first response. It does not fully simulate OAuth providers, `SameSite` cookies, CDN caches, browser history, proxy TLS termination, or SSRF. Do not use the lab code as a production redirect library without reviewing it against your application's framework, routing, and policies.

## 13. Testing redirects in real environments

When reviewing an application, list every endpoint capable of redirecting and trace the sources of data flowing into `Location` or client navigation.

### 13.1. Inspect the first response

Use DevTools Network with Preserve log or an HTTP client with auto-follow disabled. Record:

- Request method and URL.
- Response status.
- `Location`.
- `Set-Cookie` and cookies sent on the next request.
- `Cache-Control`.
- `Referrer-Policy`.
- Origin of each hop.
- Request method/body after redirect.

Do not inspect only the final page. An intermediate redirect to an unfamiliar domain is still a flaw even if the browser ultimately returns to the app.

### 13.2. Check browser history

Verify that `assign`, `replace`, HTTP redirects, and the SPA router create history entries as required. Confirm Back/Forward does not cause loops or resubmit forms. With PRG, refreshing the confirmation page must not repeat write operations.

### 13.3. Check multiple proxy layers

Reverse proxies, load balancers, and application servers may generate redirects differently. Inspect the scheme/host received by the backend, which proxies are trusted for forwarded headers, and the canonical host policy.

Do not trust `X-Forwarded-Host` or `Forwarded` directly from clients if the request did not arrive through a trusted configured proxy. Incorrect host values can cause the application to generate absolute redirects to an attacker domain.

### 13.4. Check framework-generated redirects

Frameworks may automatically redirect when:

- A trailing slash is missing or extra.
- Route casing does not match.
- HTTP is upgraded to HTTPS.
- The user is unauthenticated.
- Locale or tenant changes.
- A session expires.
- A route no longer exists.

Determine whether the redirect originates from middleware, reverse proxy, or controller. Testing only controllers can miss redirects generated by other layers.

### 13.5. Log without leaking data

You can log status, route category, categorized destination origin, and request ID. Do not log full queries, authorization codes, access tokens, or session identifiers. Use structured logging and restrict log access.

## 14. Redirect test review checklist

Before release:

1. **Inventory:** Have you searched for `next`, `returnUrl`, `redirect`, `continue`, and `callback` parameters?
2. **Ownership:** Who decides the destination: server, client, router, or third-party provider?
3. **Validation:** Are URLs parsed with a standard URL parser?
4. **Origin:** Is exact origin compared including scheme/host/port?
5. **Scheme:** Are `javascript:`, `data:`, `file:`, and unnecessary schemes rejected?
6. **Userinfo:** Are username/password components in URLs handled?
7. **Protocol-relative:** Was `//host/path` tested?
8. **Backslash/control:** Are backslashes, CR, LF, NUL, and control characters rejected?
9. **Path/query:** Are required routes and query keys allowlisted?
10. **Fallback:** Do invalid inputs fall back to a safe internal destination?
11. **OAuth:** Does `redirect_uri` match registered callbacks; are `state` and PKCE verified?
12. **Token:** Are codes/tokens prevented from being forwarded, logged, or sent to analytics?
13. **Status:** Do 301/302/303/307/308 match intended semantics?
14. **Method:** Are POST/PUT protected against unintended method changes or body forwarding?
15. **Chain:** Were all hops and redirect loops tested?
16. **Cache:** Do permanent redirects have an appropriate cache policy?
17. **Cookies:** Are cookies sent only to matching domains/paths?
18. **Referrer:** Do cross-origin destinations avoid receiving sensitive source URLs?
19. **Proxy:** Are forwarded host/scheme headers trusted only from valid proxies?
20. **SSRF:** Do server-side fetches revalidate every redirect hop and restrict private IPs?
21. **Automation:** Do integration tests disable auto-follow to inspect the first `Location`?
22. **Browser:** Do E2E tests verify final origin, history, and method?
23. **Logging:** Do logs avoid full URLs, tokens, and PII?

## 15. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| Redirects are only UI navigation. | HTTP redirects can transfer requests, methods, data, and browser context to a new target. |
| A URL starting with a trusted domain is safe. | Userinfo, suffixes, and protocol-relative URLs can make the actual host differ from expectations. |
| `startsWith()` is enough to check origin. | You must parse the URL and compare exact origin. |
| Blocking `http://` alone prevents open redirects. | `//host`, backslashes, and other schemes still need validation. |
| `Location` is always an absolute URL. | Relative URIs are also valid and are resolved against the current URL. |
| All 3xx statuses behave identically. | 301/302/303/307/308 have distinct semantics, especially regarding method/body. |
| 307 is the same as 302. | 307 preserves method/body; 302 has historical behavior that may convert POST to GET. |
| 301 affects only a single request. | Permanent redirects can be cached and affect subsequent visits. |
| Open redirects automatically leak app cookies. | Cookies do not automatically transfer to another origin; risks usually arise via phishing, tokens/URLs, or follow-up actions. |
| OAuth `redirect_uri` only needs to share the same domain. | Callback URIs must match exactly per configuration and provider policy. |
| Having `state` eliminates the need to allowlist redirects. | `state` does not replace destination/callback validation. |
| Browser tests prove backend fetches are safe. | Server-side fetches carry SSRF risk and must validate every hop/IP. |
| Checking the first URL is enough. | A redirect chain may contain a malicious hop in the middle. |
| Browsers stop loops automatically so testing isn't needed. | Applications must detect loops and enforce hop limits per policy. |
| Internal redirects cannot leak data. | Queries, fragments, referrer, logs, and third-party scripts can still expose data. |

## 16. Review questions

1. What behaviors does a redirect test verify?
2. How does an HTTP redirect differ from a client-side redirect?
3. What is an open redirect and how can it be abused?
4. Why are route keys safer than accepting arbitrary URLs?
5. How do 301, 302, 303, 307, and 308 differ?
6. When should 303 be used for Post/Redirect/Get?
7. Why do 307/308 require caution with POST bodies?
8. What form does a protocol-relative URL take?
9. How can userinfo mislead readers about the hostname?
10. Why is `startsWith()` insufficient for domain validation?
11. What does a standard URL parser handle and what does it not solve?
12. Why should backslashes and control characters be rejected before building `Location`?
13. How does a redirect chain differ from a redirect loop?
14. What caching impact do permanent redirects have?
15. What goals do OAuth `redirect_uri`, `state`, and PKCE protect?
16. Why should authorization codes or tokens not be forwarded across unnecessary redirects?
17. How are cookies and `Referer` handled when crossing origins?
18. How can a server-side fetch following redirects cause SSRF?
19. Why should integration tests disable auto-follow?
20. What must browser E2E tests verify?

**Guided answers:** (1) Status, Location, method/body, destination, chain, loop, and browser context. (2) HTTP redirect is a 3xx response; client-side redirect is controlled by JavaScript/router. (3) Server/client redirects to an attacker-chosen URL without validation. (4) Server maps keys to fixed paths. (5) 301/308 permanent, 302/307 temporary, 303 switches to GET/HEAD; 307/308 preserve method/body. (6) After a state-changing POST to redirect via GET to a confirmation page. (7) The body may be forwarded to the destination. (8) //host/path. (9) The real host follows the `@` sign. (10) Prefixes can match lookalike domains or malicious suffixes. (11) Parsers normalize syntax; applications must still check scheme/origin/path. (12) Prevent parser mismatch and header injection. (13) A chain has multiple hops; a loop returns to an already visited route. (14) Clients/proxies may cache 301/308. (15) `redirect_uri` restricts callbacks; `state` binds request/response; PKCE protects the authorization code. (16) Prevent exposure via URLs, referrer, logs, and analytics. (17) Cookies are selected by domain/path/SameSite/Secure; `Referer` obeys policy. (18) Server follows redirects to private/metadata addresses. (19) To observe the status and `Location` of the first response. (20) Final origin, every hop, history, cookies, method/body, and loops.

## 17. References

- [RFC 9110 — HTTP Semantics, Redirection 3xx](https://www.rfc-editor.org/rfc/rfc9110#section-15.4): Meaning of redirect status codes and the Location header.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): Parsing, serialization, and URL normalization in browsers.
- [MDN — Redirections in HTTP](https://developer.mozilla.org/en-US/docs/Web/HTTP/Redirections): Overview of HTTP redirects and status codes.
- [MDN — Location](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Location): Destination header for redirect responses.
- [MDN — URL API](https://developer.mozilla.org/en-US/docs/Web/API/URL): Parsing URLs and reading origin/protocol/hostname.
- [OWASP — Unvalidated Redirects and Forwards Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html): Preventing open redirects and unvalidated forwards.
- [OWASP — SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): Protecting server-side requests and redirects.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): Securing OAuth redirects, authorization codes, and client flows.
- [OpenID Connect RP-Initiated Logout](https://openid.net/specs/openid-connect-rpinitiated-1_0.html): Logout rules and `post_logout_redirect_uri`.
- [MDN — SameSite cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie#samesitesamesite-value): Cookie behavior in same-site/cross-site contexts.
- [MDN — Referrer-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Referrer-Policy): Restricting referrers during navigation.
- [Node.js — URL](https://nodejs.org/api/url.html): Standard URL parser in Node.js.
- [Node.js — HTTP](https://nodejs.org/api/http.html): Creating HTTP responses and headers for the lab.

**Connection to the web security model:** Redirects cause the browser to make a new request to a destination specified by the server or client. Therefore, testing must verify status, `Location`, origin, method/body, and every hop in the chain. Open redirects are mitigated via route keys or exact allowlists; OAuth callbacks require registered URIs along with `state`/PKCE; server-side fetches must validate redirects at every step to prevent SSRF. Cookies and referrers continue to follow browser policies, so never pass secrets via URLs and never write full destinations into logs.
