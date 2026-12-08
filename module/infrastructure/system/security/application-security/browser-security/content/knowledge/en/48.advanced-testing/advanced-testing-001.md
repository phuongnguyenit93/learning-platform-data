# Origin boundary test

Origin is a critical boundary in the browser security model. It determines when two documents or web applications are considered the same source for enforcing the Same-Origin Policy (SOP), controlling data read permissions, DOM access, storage, and cross-window communication. A flaw in determining or checking an origin can expose data across applications, allow an untrusted page to send forged messages, or expand access beyond intended limits.

An origin boundary test is the process of testing these boundaries using same-origin, cross-origin, same-site but cross-origin, and special-origin cases. The goal is to verify that the browser enforces SOP properly, that the application grants cross-origin access only to authorized sources, and that cross-window messaging code validates the sender accurately.

This lesson falls within the scope of web application security: analyzing boundaries between the browser, origin, cookies, and applications to understand SOP, CORS, and isolation mechanisms. The tests use mock websites and mock accounts under your control. Do not test or access data from external websites without authorization.

## Objectives

After this lesson, you will be able to:

- Determine an origin from scheme, host, and port; distinguish origin from site, hostname, and URL.
- Test SOP for the DOM, storage, JavaScript APIs, and cross-origin responses.
- Evaluate CORS allowlists, preflight, credentials, and behavior during redirects.
- Test `postMessage`, sandboxed iframes, and documents with an opaque origin.
- Distinguish origin boundaries from cookie scope, `SameSite`, and server-side access control.
- Build a positive and negative test matrix and record reproducible evidence.

## How is an origin determined?

For a typical web URL, an origin is a tuple consisting of:

1. **Scheme:** the protocol, for example `https` or `http`.
2. **Host:** the normalized hostname or host address.
3. **Port:** the effective port of the connection.

Two URLs share the same origin when all three components match. Path, query string, and fragment do not participate in origin comparison.

| URL A | URL B | Origin relationship | Reason |
|---|---|---|---|
| `https://shop.example.test/a` | `https://shop.example.test/b` | Same origin | Different path, but scheme, host, and port are identical |
| `https://shop.example.test` | `http://shop.example.test` | Cross-origin | Different scheme |
| `https://shop.example.test` | `https://admin.example.test` | Cross-origin | Different host/subdomain |
| `https://shop.example.test` | `https://shop.example.test:8443` | Cross-origin | Different port |
| `https://shop.example.test` | `https://shop.example.test:443` | Same origin | Port 443 is the default port for HTTPS |
| `http://shop.example.test` | `http://shop.example.test:80` | Same origin | Port 80 is the default port for HTTP |

When comparing, browsers normalize URLs according to the URL Standard rules. Do not split URL strings with simple expressions or use substring comparisons to decide access control. Parse URLs using a standard API and then compare the required components.

```js
const target = new URL("https://shop.example.test:443/account?id=7");

console.log(target.origin); // https://shop.example.test
console.log(target.protocol); // https:
console.log(target.hostname); // shop.example.test
console.log(target.port); // empty string because the default port is used
```

Certain schemes and contexts produce an opaque origin or exhibit distinct behavior. `data:` documents and sandboxed iframes without `allow-same-origin` typically have an opaque origin; when serialized, the origin may appear as the string `null`. Never treat the string `null` as a trusted website. The origin of `file:` differs across browsers and should not be used as a basis for security conclusions about production web applications.

## Distinguishing origin, site, and cookie scope

Origin and site serve different purposes. Origin is used for SOP and CORS. Site is used by browsers in certain policies such as `SameSite` cookies and Fetch Metadata; the schemeful site concept currently considers the scheme together with the registrable domain according to the Public Suffix List. Therefore, two HTTPS subdomains can be cross-origin yet same-site.

For example:

- `https://app.example.test` and `https://evil.example.test` are cross-origin.
- These two addresses are generally the same schemeful site because they share the registrable domain `example.test`.
- `https://app.example.test` and `http://app.example.test` are cross-origin and cross-schemeful-site.
- `https://example.test` and `https://example.test.attacker.invalid` have different hosts and different sites.

Cookies also have their own scope. A host-only cookie is sent only to the host that set it; a cookie with the `Domain=example.test` attribute can be sent to matching subdomains. `Path`, `Secure`, `HttpOnly`, expiration, and `SameSite` further restrict behavior. Cookies are not bound by port like origins are. Therefore, two applications running on two different ports of the same host can have different origins yet still share cookies that match the host/path.

| Mechanism | Primary boundary | What to remember when testing |
|---|---|---|
| SOP/CORS | Origin: scheme, host, port | Different subdomains and ports are different origins |
| SameSite | Site according to browser rules | Subdomains may be same-site even when cross-origin |
| Cookie Domain | Host/domain and path | Domain cookies may be sent to multiple subdomains; cookies are not isolated by port |
| `localStorage` | Origin | Different scheme, host, or port creates a separate storage area |
| `sessionStorage` | Origin and browsing context/top-level context | Do not infer scope solely from the domain |

Do not use the phrase “same domain” interchangeably with “same origin.” When writing tests, record the full scheme, host, and port of each page to avoid confusion.

## What is the Same-Origin Policy meant to protect?

SOP is a set of browser rules that restrict how a document or script from one origin interacts with resources from another origin. For web documents, SOP prevents a page on another origin from arbitrarily reading the DOM, stored data, and many results from the target application.

SOP does not mean the browser blocks every cross-origin request. A page can send certain requests or embed cross-origin resources, but reading the response or interacting with the content is usually restricted. This is why three behaviors must be distinguished:

- **Sending requests:** the browser can send cross-origin requests in certain contexts such as forms, images, or navigation.
- **Reading responses:** JavaScript can read a response only when an appropriate policy, such as CORS, permits it.
- **Accessing DOM or storage:** scripts from another origin cannot arbitrarily read the DOM, `localStorage`, or `sessionStorage` of the target page. Cookies have their own scoping mechanism based on host/domain, path, and cookie attributes; cookies are not isolated by port like origins are.

SOP also has exceptions and intentionally designed communication APIs. For example, `postMessage` allows windows to send messages to one another; CORS allows a server to expose certain responses to selected origins; embedding and sandboxing mechanisms establish separate boundaries. An origin boundary test must verify both prohibited paths and permitted paths.

## Preparing the test environment

### Building test origins

Create mock applications or hosts in a local/QA environment:

| Role | Example origin | Purpose |
|---|---|---|
| Main application | `https://app.example.test` | Contains test pages, APIs, and data |
| Trusted application granted CORS | `https://portal.example.test` | Verify legitimate cross-origin read permissions |
| Same-site but cross-origin | `https://untrusted.example.test` | Test boundaries between subdomains |
| Completely cross-site origin | `https://attacker.test` | Test cross-site requests and access |
| Different-port origin | `https://app.example.test:8443` | Test isolation by port |

Hosts should be configured to point to the test environment and use HTTPS when testing `Secure` cookies or production-like behavior. Browser-trusted local certificates can be used. Do not modify DNS, certificates, or cookie configurations of real systems for this exercise.

Create mock data such as a user profile and a secret value used solely to confirm that reads are blocked. Do not put real personal information, tokens, or secrets into test pages.

### Observation tools

- **DevTools Console:** check SOP, CORS, `postMessage` errors, and exceptions.
- **Network:** inspect requests, responses, redirects, preflight, request initiator, and headers.
- **Application/Storage:** inspect cookies and storage areas per origin.
- **Sources:** set breakpoints where messages are sent/received or APIs are called.
- **Browser automation:** repeatedly run the same matrix across supported browser engines.

Record the browser version, full URLs, mock login state, cookie configuration, and CORS configuration. Results may vary across browser engines, privacy modes, or third-party cookie blocking policies.

## Testing the Same-Origin Policy

### Checking DOM access between two origins

Create a page on `app.example.test` with mock content:

```html
<p id="private-marker">APP-ONLY-TEST-DATA</p>
```

From a page on `attacker.test`, load the application in an iframe and attempt to read the DOM:

```html
<iframe id="target" src="https://app.example.test/profile"></iframe>
<script>
  const frame = document.querySelector("#target");

  frame.addEventListener("load", () => {
    try {
      const marker = frame.contentWindow.document.querySelector("#private-marker");
      console.log("Marker:", marker?.textContent);
    } catch (error) {
      console.log("DOM access blocked:", error.name);
    }
  });
</script>
```

Expected result: scripts on `attacker.test` cannot read the DOM of the `app.example.test` document. Browsers typically throw a `SecurityError` when accessing properties or methods prohibited by SOP. The fact that an iframe loads a page does not mean the parent page has permission to read the iframe's content.

Repeat with a same-origin page to confirm the positive case. If a test only demonstrates that cross-origin access is blocked without verifying that same-origin access works, the fixture or selector might be broken.

### Testing localStorage and sessionStorage

On the application origin, store a mock value:

```js
localStorage.setItem("origin-boundary-marker", "APP-ONLY-TEST-DATA");
sessionStorage.setItem("session-marker", "CURRENT-TAB-TEST");
```

From another origin, attempt to read the same key:

```js
try {
  console.log(localStorage.getItem("origin-boundary-marker"));
} catch (error) {
  console.log("Storage access blocked:", error.name);
}
```

It is not possible to directly access another origin's storage via the current page's `localStorage` object. When reading the same key from a different origin, the result is typically `null` because that origin has its own storage area; an exception is not necessarily thrown. Each origin has a separate storage area according to browser rules. Test variants that change scheme, host, and port. After testing, clear the marker to avoid affecting subsequent test cases.

### Testing window and location access

A window can hold a reference to another window's `window` object, but SOP restricts which properties can be read or modified. Certain navigation properties such as `location` have special rules; do not infer that being able to access one property means the entire document can be read.

Check the following cases:

- Parent page reading `contentWindow.document` of a cross-origin iframe: must be blocked.
- Cross-origin page reading `window.location.href` of the target window: must not be arbitrarily readable.
- Cross-origin page navigating the window according to browser-allowed rules: may behave differently from reading the URL.
- Same-origin window accessing DOM: permitted subject to document and sandbox conditions.

When logging errors, record the exception name and the operation that triggered it. Do not capture or share private document contents to prove that SOP is working.

## Testing CORS and response read permissions

CORS is a mechanism a server uses to allow another origin to read responses through the browser. It is a controlled permission layer alongside SOP. CORS does not replace authentication, authorization, or CSRF protection.

### Simple requests and preflight

Certain cross-origin requests can be sent without preflight, such as traditional HTML forms or requests meeting the simple request criteria. Requests using methods, headers, or content types outside the allowed set can trigger an `OPTIONS` preflight.

Test a data-reading API from `portal.example.test`:

```js
const response = await fetch("https://app.example.test/api/public-info", {
  mode: "cors",
  credentials: "omit"
});

console.log("status:", response.status);
console.log("body:", await response.json());
```

If the server allows the origin, the response can be read by JavaScript. From `attacker.test`, the same request must be blocked from being read by the browser when that origin is not in the allowlist. Observe the Network panel to distinguish a request that was sent but whose response was not exposed from a request stopped at preflight.

### Testing preflight

A request using a custom header can trigger preflight:

```js
await fetch("https://app.example.test/api/profile", {
  method: "PATCH",
  mode: "cors",
  headers: {
    "Content-Type": "application/json",
    "X-Test-Client": "origin-boundary-lab"
  },
  body: JSON.stringify({ displayName: "Test User" })
});
```

In the Network panel, locate the `OPTIONS` request and verify:

- Whether `Access-Control-Allow-Origin` matches the exact test origin.
- Whether `Access-Control-Allow-Methods` includes the required method.
- Whether `Access-Control-Allow-Headers` allows only the required headers.
- Whether the server handles preflight consistently and performs no side effects during `OPTIONS`.
- When the origin is not allowed, the browser does not send the main request if preflight fails.

Preflight is not an authentication mechanism. A non-browser client can craft requests directly; the server must still enforce authentication and authorization. Furthermore, simple requests that do not require preflight can reach the server even if JavaScript on the sending origin cannot read the response.

### Testing credentials

If an API requires cookies or HTTP authentication, the client can use `credentials: "include"` in `fetch()`. The server must return `Access-Control-Allow-Credentials: true` and a specific `Access-Control-Allow-Origin`; the wildcard `*` is invalid for credentialed responses.

Test the following cases:

1. Allowed origin, credentials enabled, and matching cookie is sent.
2. Disallowed origin, response is not exposed to script.
3. Server returns `Access-Control-Allow-Origin: *` with credentials: the browser rejects this configuration.
4. Server reflects any `Origin` value: this configuration must be treated as a bug if there is no allowlist and exact validation.
5. Cookies blocked due to `SameSite` or third-party cookie policies: distinguish cookie issues from CORS errors.

When responses vary by `Origin`, the server should return `Vary: Origin` so caches do not mistakenly serve one origin's response to another origin. Check CDN or reverse proxy caching if CORS responses can be cached.

### Testing the origin allowlist

An allowlist must compare the full origin rather than using substring checks:

```js
const allowedOrigins = new Set([
  "https://portal.example.test",
  "https://admin.example.test"
]);

function isAllowedOrigin(value) {
  if (typeof value !== "string") return false;

  try {
    const parsed = new URL(value);
    return parsed.origin === value && allowedOrigins.has(parsed.origin);
  } catch {
    return false;
  }
}
```

This is an illustrative example for an origin parsed into canonical form; when handling the `Origin` header, also account for `null` values, missing headers, and server/framework normalization rules. Do not allow origins by checking `includes("example.test")`, `endsWith("example.test")`, or regexes without host boundary anchors. Strings such as `https://example.test.attacker.invalid` or `https://example.test@attacker.invalid` must not be treated as trusted origins.

Do not build allowlists from the request's `Host`, `X-Forwarded-Host`, or `Origin` without trusted proxy configuration and a governed list. Origin is a signal of the request source, not user identity and not proof of authentication.

## Testing cross-origin isolation headers

Several additional response headers control how windows open other pages, embed cross-origin resources, and create a cross-origin isolated environment. They complement SOP/CORS, though each header serves a distinct purpose.

| Header | Purpose | What to test |
|---|---|---|
| `Cross-Origin-Opener-Policy` (COOP) | Controls whether a document shares a browsing context group and opener relationship with cross-origin windows | Whether cross-origin popups still retain a `window.opener` relationship according to policy |
| `Cross-Origin-Embedder-Policy` (COEP) | Restricts embedded cross-origin resources if they are not appropriately granted permission via CORS/CORP | Whether scripts, workers, images, and dependent resources satisfy the policy |
| `Cross-Origin-Resource-Policy` (CORP) | Allows resource owners to restrict where responses can be embedded in `no-cors` contexts | Whether `same-origin`, `same-site`, or `cross-origin` resources load according to policy |

COOP is commonly configured as `same-origin` to isolate the browsing context from cross-origin pages. Other values such as `same-origin-allow-popups` behave differently and should be chosen based on integration requirements. COEP has modes such as `require-corp` and `credentialless`; cross-origin resources must be loaded via CORS or satisfy the corresponding CORP policy. CORP has common values `same-origin`, `same-site`, and `cross-origin`.

When features requiring cross-origin isolation are needed, verify both COOP and COEP along with secure context requirements and browser support. You can inspect `window.crossOriginIsolated` in the Console:

```js
console.log("crossOriginIsolated:", window.crossOriginIsolated);
```

A result of `true` indicates the document is in a cross-origin isolated environment per browser conditions; it does not prove every endpoint, cookie, or API is properly protected. A result of `false` should be investigated through the response headers of the main document, workers, and embedded resources.

The test matrix should include:

- Same-origin and cross-origin popups when COOP changes; verify opener relationships and navigation per policy.
- Loading cross-origin scripts, workers, fonts, and images when COEP is enabled; verify valid resources still load and non-compliant resources are blocked.
- Embedding resources with CORP `same-origin`, `same-site`, and `cross-origin` from each respective source.
- Confirming response headers are present on all required routes and redirects, not just the home page.
- Checking Console/Network logs to distinguish CORS errors from COEP/CORP errors.

Do not enable COOP/COEP mechanically if the application depends on payment popups, federated logins, iframes, or third-party resources. Test integration flows in a QA environment and choose policies compatible with the architecture.

## Testing postMessage

`window.postMessage()` is an API designed for exchanging data between cross-origin windows, such as a parent page and an iframe. Because SOP restricts direct DOM reads, `postMessage` creates an intentional communication channel. Both sender and receiver must verify the target, source, and message structure.

### Checking the sender side

Use a specific `targetOrigin` instead of `*` when the receiving window's origin is known:

```js
const frame = document.querySelector("#trusted-frame");

frame.contentWindow.postMessage(
  { type: "REQUEST_STATUS", requestId: "test-001" },
  "https://portal.example.test"
);
```

`targetOrigin` instructs the browser to deliver the message only if the target window matches that origin at delivery time. Using `*` can cause data to be delivered to a window that has been navigated to a different origin. For sensitive data, always use a specific target origin and manage window lifecycles.

### Checking the receiver side

The listener must verify `event.origin`, `event.source`, and the schema of `event.data`:

```js
const trustedOrigin = "https://app.example.test";
const expectedWindow = window.parent;

window.addEventListener("message", (event) => {
  if (event.origin !== trustedOrigin) return;
  if (event.source !== expectedWindow) return;

  const data = event.data;
  if (!data || typeof data !== "object" || Array.isArray(data)) return;
  if (data.type !== "SET_THEME") return;
  if (data.theme !== "light" && data.theme !== "dark") return;

  applyTheme(data.theme);
});
```

Do not check only `event.origin` while ignoring `event.source` if the application needs to communicate with a specific iframe or window. Do not trust `event.data` merely because the origin matches; validate data types, sizes, allowed fields, and business state. Never use messages to grant privileges that bypass server-side checks.

### Message test matrix

- Message from a trusted origin and expected window: processed if the schema is valid.
- Message from another origin: ignored or rejected.
- Message from another window on the same origin: rejected if it is not the expected source.
- Message with an unknown `type`, missing fields, wrong types, or oversized payload: rejected.
- Message containing HTML/script strings: treated as data; not inserted into the DOM as raw HTML.
- Target window navigated before delivery: sensitive data must not be delivered to the new origin.

If communication with an opaque origin is required, `event.origin` may be `"null"`. Do not use this string alone as an allowlist because many different opaque-origin documents serialize to `null`. Design an alternative protocol suited to the sandbox, verify `event.source`, restrict data, and use a capability channel with a clear lifecycle. Avoid sending secrets to an opaque origin solely based on `targetOrigin: "*"`.

## Testing sandboxed iframes and opaque origins

An iframe can use the `sandbox` attribute to restrict scripts, forms, navigation, and other capabilities. If the sandbox omits `allow-same-origin`, the document inside is typically assigned an opaque origin, even if its URL shares the same host as the parent page.

For example:

```html
<iframe
  id="isolated-preview"
  sandbox="allow-scripts"
  src="https://app.example.test/preview">
</iframe>
```

Test the following points:

- Scripts inside the iframe cannot read the parent page's DOM or storage.
- The parent page cannot arbitrarily read the DOM of the opaque-origin sandboxed document.
- Forms, popups, navigation, and downloads obey the granted sandbox permissions.
- Removing and adding `allow-same-origin` produces an observable origin difference that should be recorded.
- Do not combine `allow-scripts` and `allow-same-origin` for untrusted same-origin content if that model allows the content to break out of the sandbox in unintended ways.

`allow-same-origin` does not make an iframe same-origin with the parent page if its actual URL is cross-origin; it only preserves the document's real origin instead of turning it into an opaque origin. Both the iframe URL and the set of sandbox tokens must be checked.

For user-uploaded content or HTML previews, prefer a separate origin and strict sandboxing. Do not rely on a preview page that shares the same origin as the main application and expect sandboxing alone to protect all data.

## Special origins and edge cases

An origin boundary matrix should include cases that are not standard HTTPS URLs:

| Case | Behavior to observe | Risk when poorly designed |
|---|---|---|
| `data:` document | Usually has an opaque origin | Treating `null` as a trusted source |
| Sandboxed iframe without `allow-same-origin` | Has an opaque origin | Sending sensitive data to the frame without verifying the channel |
| `blob:` URL | Origin generally inherits from the environment that created the blob per browser rules | Assuming all blob URLs share the same permissions or all blobs are opaque |
| `file:` URL | Origin behavior can differ across browsers | Using local files to draw conclusions instead of HTTP(S) deployments |
| Cross-origin redirect | Target URL and request behavior change along the redirect chain | Checking only the initial origin and ignoring the final destination |
| IDN/punycode | Host is normalized per URL rules | Inconsistent Unicode/ASCII hostname comparisons |
| Default port | May be normalized and stripped | Creating false positives from raw URL string comparisons |

For redirects, inspect every step in the Network panel and determine whether the final response is exposed. Do not assume a redirect strips all source information or automatically grants permissions to the destination origin. Do not rely on `document.domain` to relax boundaries between subdomains; this API is deprecated and interacts in complex ways with modern isolation mechanisms. Prefer intentional communication such as `postMessage` with strict source verification. For special cases, use the browser's URL API and test across the browser engines your product supports.

## Testing cookies and storage across origin boundaries

Origin boundary tests should confirm that data areas are properly isolated and cookies are sent only according to their configured scope.

1. Set a marker in `localStorage` on `app.example.test` and attempt to read it from `portal.example.test`, `evil.example.test`, and a different port.
2. Create a host-only cookie on `app.example.test`, then check requests to subdomains.
3. Create a cookie with `Domain=example.test` in the lab and verify which subdomains receive the cookie.
4. Compare `SameSite` cookies during cross-site navigation and same-site requests from a cross-origin subdomain.
5. Verify session cookies have `Secure`, `HttpOnly`, and `SameSite` as required.
6. Clear test data after each case and verify the profile retains no markers.

Do not include session cookies in test scripts or logs. DevTools can display cookies to anyone with access to the profile; mask values when capturing evidence. Remember that `HttpOnly` cookies cannot be read via `document.cookie`, yet they can still be sent by the browser in matching requests.

## Origin boundary test matrix

The matrix below serves as a framework for an application with pages, APIs, iframes, and cross-window messaging:

| ID | Scenario | Expected result |
|---|---|---|
| ORIGIN-01 | Same scheme, host, port; different path | SOP allows access within the origin |
| ORIGIN-02 | Different scheme | SOP blocks direct DOM/storage access |
| ORIGIN-03 | Different subdomain | SOP blocks direct access; CORS opens responses only per allowlist |
| ORIGIN-04 | Different port | SOP treats it as a different origin |
| ORIGIN-05 | Default port and URL without explicit port | URLs normalize to the same origin when applicable |
| ORIGIN-06 | Origin not in CORS allowlist | Script cannot read the cross-origin response |
| ORIGIN-07 | Allowlisted origin and valid request | Only authorized responses are exposed |
| ORIGIN-08 | CORS credentials with wildcard origin | Browser refuses to expose the response per CORS rules |
| ORIGIN-09 | `postMessage` from an unknown origin | Listener ignores or rejects |
| ORIGIN-10 | `postMessage` with valid origin but wrong `source` or schema | Listener rejects |
| ORIGIN-11 | Opaque-origin sandboxed iframe | No direct DOM access; do not trust `event.origin === "null"` |
| ORIGIN-12 | Domain cookie, SameSite, and host-only | Cookies are sent only within configured scope and context |
| ORIGIN-13 | Redirect to another origin | Final read permissions and behavior obey SOP/CORS of the redirect chain |
| ORIGIN-14 | `data:`, `blob:`, or `file:` | Special behavior documented per browser |
| ORIGIN-15 | COOP/COEP/CORP | Opener relationship and embedded resources obey response policies |

For each case, record the source and target URLs, expected origin, related requests/responses, exceptions or read outcomes, whether cookies were sent, and data state. Clearly tag each case as SOP, CORS, `postMessage`, sandbox, cookie, or storage so root causes are not misattributed.

## Automating tests with Playwright

Browser automation makes it possible to repeat test cases across multiple origins and browser engines. The following example illustrates testing cross-origin and same-origin DOM access; adapt hosts, routes, and markers to your lab:

```js
import { test, expect } from "@playwright/test";

test("cross-origin page cannot read application DOM", async ({ page }) => {
  await page.goto("https://attacker.test/iframe-check");

  const result = await page.evaluate(async () => {
    const frame = document.createElement("iframe");
    frame.src = "https://app.example.test/profile";
    document.body.append(frame);

    await new Promise((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error("iframe load timeout")), 5000);
      frame.addEventListener("load", () => {
        clearTimeout(timer);
        resolve();
      }, { once: true });
    });

    try {
      return frame.contentWindow.document.querySelector("#private-marker")?.textContent ?? "missing";
    } catch (error) {
      return error.name;
    }
  });

  expect(result).toBe("SecurityError");
});
```

When writing an actual suite, use `page.on("console")` and `page.on("pageerror")` to collect relevant errors, and verify that the same-origin case can read the marker. Wait for iframe load with a timeout so tests do not hang if a test host fails to respond. If browser engines represent exceptions differently, confirm the security condition via the blocked behavior and add assertions appropriate for that engine.

For CORS, check the `OPTIONS` request, the main request, and whether JavaScript can read the body. For `postMessage`, test messages from both trusted and forged origins. For cookies, use isolated browser contexts and observe actual requests rather than only inspecting the cookie jar.

## Interpreting results and reporting findings

A finding is meaningful when it proves that data or privileges cross an intended boundary. For example:

- A page on another origin can read a private marker in the DOM or storage.
- CORS allows an origin outside the allowlist to read responses containing session-scoped data.
- CORS reflects arbitrary origins and allows credentials.
- A `message` listener accepts untrusted origins or windows, leading to sensitive actions.
- A sandboxed iframe is granted excessive permissions or untrusted content runs on the main origin.
- Cookies are shared with untrusted subdomains due to an overly broad `Domain` configuration.

When reporting, state:

1. Source and target origins, including scheme, host, and port.
2. Authentication state and mock data used.
3. Steps to reproduce along with relevant requests, redirects, or messages.
4. Expected SOP/CORS/cookie/sandbox rule and actual observed behavior.
5. Data that can be read, actions that can be performed, or privileges bypassed.
6. Evidence with tokens, cookies, and sensitive data redacted.

Do not report findings based solely on a single Console line or isolated header. Conclusions must demonstrate practical impact, reproducibility, and required preconditions. If the browser blocks a step, identify the exact blocked stage: request not sent, response not exposed, or DOM/storage access denied.

## Practice

Set up three origins in a test environment: `https://app.example.test`, `https://portal.example.test`, and `https://evil.example.test`. Place a marker in the main application's DOM and storage. Configure CORS to allow only `portal.example.test` to read a mock data endpoint.

Complete the following tasks:

1. Verify that `portal.example.test` cannot directly read the DOM of `app.example.test` even though CORS allows it to read the API.
2. Verify that `portal.example.test` can read the allowlisted API endpoint.
3. Verify that `evil.example.test` cannot read that endpoint even though it is same-site with the main application.
4. Try changing the port and scheme; test SOP and storage areas.
5. Send `postMessage` from a valid origin, an unknown origin, and the wrong window; confirm the listener processes only valid messages.
6. Embed a sandboxed iframe without `allow-same-origin`; observe the opaque origin and test access permissions.
7. Compare host-only cookies, Domain cookies, and `SameSite` across different contexts.

Complete a results table containing source origin, target origin, action, expected, actual, and evidence. Clear markers, test cookies, and data from the browser context after finishing.

## Key takeaways

- An origin consists of scheme, host, and port; path does not participate in comparison.
- Same-site does not mean same-origin. Subdomains can be cross-origin yet same-site.
- SOP restricts reading data and accessing the DOM; it does not block all cross-origin requests.
- CORS allows certain scripts to read responses per server policy; it does not replace authentication, authorization, or CSRF protection.
- `postMessage` must verify `event.origin`, `event.source`, and the data schema.
- An opaque origin can serialize to `null`; do not trust this string as an allowlisted origin.
- Cookies have their own domain/path scope and attributes; cookies are not isolated by port like origins are.
- Test both blocked paths and permitted paths using evidence of actual behavior and mock data.
