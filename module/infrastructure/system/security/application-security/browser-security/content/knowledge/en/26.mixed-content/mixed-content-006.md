# HTTP API call: handling mixed content when calling APIs from HTTPS pages

## 1. What is an HTTP API call in an HTTPS page?

A web page loaded over HTTPS can call APIs using the Fetch API or XMLHttpRequest. If the page uses HTTPS yet the API endpoint uses HTTP, the browser can treat this as **mixed content** and block the request.

Example application page:

~~~text
https://app.example.test
~~~

calls an API:

~~~js
fetch("http://api.example.test/v1/profile");
~~~

The page is protected by TLS, whereas the API request goes over unencrypted HTTP. Users may see an HTTPS UI while API data is at risk of eavesdropping or tampering if the request were allowed across the network. Because Fetch/XHR requests can return active data to scripts, browsers classify them as blockable mixed content and block them in modern browsers.

The proper fix is to serve the API endpoint over HTTPS:

~~~js
fetch("https://api.example.test/v1/profile");
~~~

Or use a same-origin path if the application uses a reverse proxy:

~~~js
fetch("/api/v1/profile");
~~~

An HTTP API call from an HTTPS page is not just a URL configuration bug. It can expose login credentials, personal data, transaction details, and responses processed by JavaScript. Additionally, blocked requests can break login, dashboards, forms, payments, or real-time features.

This lesson belongs to the **Mixed content** chapter of module **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY**. The module analyzes security boundaries between the browser, origin, cookies, and web applications, covering Same-Origin Policy, CORS, XSS, CSRF, CSP, Trusted Types, clickjacking, and security headers. This lesson focuses on browser-initiated API requests, detecting mixed content, distinguishing it from CORS, and deploying HTTPS end-to-end.

### Learning objectives

After this lesson, learners can:

1. Explain why Fetch API and XMLHttpRequest calls over HTTP from an HTTPS page are blocked.
2. Distinguish mixed content from Same-Origin Policy and CORS.
3. Identify HTTP URLs hardcoded in frontend code, environment configurations, or redirects.
4. Understand the roles of CSP `connect-src`, `upgrade-insecure-requests`, and HSTS.
5. Migrate APIs to HTTPS and configure reverse proxies appropriately.
6. Handle CORS properly after the API uses HTTPS.
7. Distinguish browser requests from server-to-server requests.
8. Debug mixed content using Console, Network, and initiator.
9. Build a verification process to avoid shipping bundles or configurations with remaining HTTP endpoints.

## 2. Mixed content and secure contexts

A document loaded over HTTPS is typically treated as a secure context. When that document references or calls resources over HTTP, the browser evaluates whether the request weakens the page's protections.

Mixed content is divided into groups with different handling. Some resource types can be auto-upgraded from HTTP to HTTPS under browser rules; types capable of execution or exchanging sensitive data are blocked.

For HTTP API calls, remember:

- `fetch("http://...")` from an HTTPS page is a mixed content request.
- `XMLHttpRequest` to an HTTP endpoint is also mixed content.
- API requests are typically treated as blockable mixed content.
- Modern browsers block this kind of request; applications should not rely on browsers auto-upgrading API calls.
- Use HTTPS for API endpoints and for every redirect in the request chain.

### 2.1. Why are API calls high risk?

APIs typically carry higher-value data than decorative images:

- Session-related data or user information.
- Profiles, addresses, phone numbers, and personal data.
- Balances, orders, payments, and transaction states.
- Access tokens or authorization data.
- Administrative content and internal data.
- State-changing requests such as updating email, placing orders, or deleting resources.

If an API request travels over HTTP, an on-path network intermediary can observe or alter the contents under corresponding network conditions. TLS protects both request and response in transit; encrypting only the HTML page while leaving APIs on HTTP fails to provide end-to-end protection.

### 2.2. Browsers block on the client side

When a browser blocks mixed content, the request may never reach the API server. The backend may see no access log entry for that request. Therefore, checking server logs alone is insufficient to find the root cause; open browser DevTools and inspect Console/Network.

A request blocked by the browser does not mean the server returned 403 or a CORS error. It can be a security policy failure occurring before an API response ever exists.

## 3. Flow of an API request from an HTTPS page

Suppose a page:

~~~text
https://app.example.test
~~~

executes:

~~~js
const response = await fetch("http://api.example.test/v1/orders");
~~~

The browser processes the request through multiple security and network steps. At a high level:

~~~mermaid
flowchart TD
    A["HTTPS page calls Fetch/XHR"] --> B["Browser parses request URL"]
    B --> C{"Does HSTS or upgrade-insecure-requests apply?"}
    C -->| "Yes" | D["Upgrade URL to HTTPS"]
    C -->| "No" | E["Keep initial URL"]
    D --> F{"Is effective URL still HTTP?"}
    E --> F
    F -->| "Yes" | G["Mixed content block"]
    F -->| "No" | H["Check CSP connect-src"]
    H --> I{"Policy allows?"}
    I -->| "No" | J["Blocked by CSP"]
    I -->| "Yes" | K["Fetch/network/TLS"]
    K --> L{"Cross-origin?"}
    L -->| "Yes" | M["Apply CORS when needed"]
    L -->| "No" | N["Continue processing response"]
    M --> O["CORS response check"]
    O --> N
~~~

This diagram is a conceptual model to locate the control layers. Exact ordering and messages may vary by request type, browser, and redirects. Keep in mind that CORS does not grant permission to bypass mixed content: an HTTP endpoint does not become secure simply because the server sends `Access-Control-Allow-Origin`.

### 3.1. HTTPS page calling an HTTP API

~~~js
fetch("http://api.example.test/v1/profile");
~~~

Modern browsers block this request as blockable mixed content. Do not expect the API server to receive the request or return CORS headers to resolve it.

### 3.2. HTTPS page calling a cross-origin HTTPS API

~~~js
fetch("https://api.example.test/v1/profile");
~~~

This is not mixed content because the request also uses HTTPS. If the app and API have different origins, the browser may apply CORS. The API server must return CORS headers matching the app's origin and request type.

### 3.3. HTTPS page calling a same-origin HTTPS API

~~~js
fetch("/api/v1/profile");
~~~

Relative URLs are resolved against the page's origin. If the page is at `https://app.example.test`, the request goes to `https://app.example.test/api/v1/profile`. This is often the simplest approach if a reverse proxy routes `/api` to an internal backend.

## 4. How does mixed content differ from CORS?

Both mechanisms can prevent JavaScript from reading data from an API, yet they solve different problems.

| Mechanism | Question | Example |
| --- | --- | --- |
| Mixed content | Is an HTTPS page requesting a resource over insecure HTTP? | HTTPS app calls HTTP API. |
| CORS | Is JavaScript from this origin permitted to read a cross-origin response? | HTTPS app calls a cross-origin HTTPS API. |
| Same-Origin Policy | Is a script allowed to access cross-origin data by default? | `app.example.test` reading `api.example.test` response. |
| CSP `connect-src` | Which endpoints is the page allowed to connect to? | Policy allows only approved API hosts. |
| TLS certificate validation | Does the HTTPS connection verify the server's identity? | SAN mismatch or untrusted chain. |

### 4.1. CORS cannot permit HTTP mixed content

An HTTP server might return:

~~~http
Access-Control-Allow-Origin: https://app.example.test
~~~

However, this header does not turn an HTTP connection into HTTPS. The browser still applies mixed content policy and can block the request before JavaScript receives a response.

Similarly, adding:

~~~js
fetch("http://api.example.test/data", {
  mode: "cors"
});
~~~

does not change the scheme and does not bypass mixed content protection.

### 4.2. mode: no-cors is not a fix

Do not use:

~~~js
fetch("http://api.example.test/data", {
  mode: "no-cors"
});
~~~

to evade the error. `no-cors` does not turn the request into HTTPS and does not bypass mixed content blocking. Moreover, in cases where a request is permitted, the response can be an opaque response whose contents JavaScript cannot read.

### 4.3. JSONP is not a solution either

JSONP used script loading to exchange data in legacy applications. It is not a safe substitute for modern HTTPS/CORS APIs, especially because responses are executed as JavaScript. Do not convert sensitive APIs to JSONP to avoid mixed content errors.

## 5. HTTP and HTTPS are two different origins

An origin is defined by scheme, host, and port. Therefore:

~~~text
http://api.example.test
https://api.example.test
~~~

are two distinct origins because their schemes differ, even though the hostname is identical.

This has two consequences:

1. Requests from HTTPS to HTTP are mixed content.
2. When calling from HTTP to HTTPS or between different HTTPS hostnames, Same-Origin Policy/CORS may still apply depending on origin.

Do not assume that matching hostnames means same-origin requests. Scheme and port are both components of an origin.

### 5.1. Different ports also create different origins

~~~text
https://app.example.test
https://app.example.test:8443
~~~

are two different origins. Both use HTTPS so it is not mixed content solely due to different ports, yet the browser may apply CORS when JavaScript calls between them.

### 5.2. Relative URLs and absolute URLs

Relative URLs:

~~~js
fetch("/api/v1/orders");
~~~

are resolved against the document's base URL. On an HTTPS page, relative URLs normally continue using the page's HTTPS scheme.

Hardcoded HTTP absolute URLs:

~~~js
fetch("http://api.example.test/v1/orders");
~~~

retain the HTTP scheme and may be blocked.

A common mistake is the backend rendering a wrong API base URL from an environment variable or a frontend bundle containing an old HTTP URL. Inspect the actual URLs in the browser, not only source code or config files.

## 6. Why shouldn't an API downgrade to HTTP?

Some applications handle HTTPS failures by retrying over HTTP:

~~~js
try {
  return await fetch("https://api.example.test/data");
} catch {
  return await fetch("http://api.example.test/data");
}
~~~

This is a dangerous downgrade. If HTTPS fails due to certificate mismatch, TLS interception, or server misconfiguration, an HTTP fallback can mask a security failure and send data over an unencrypted connection.

Principles:

- Do not automatically fall back from HTTPS to HTTP.
- Do not let users "continue insecurely" to call sensitive APIs.
- Fix certificates, DNS, proxies, or HTTPS endpoints.
- Keep errors clearly visible and log telemetry without secrets.
- If the HTTPS endpoint is temporarily unavailable, treat it as a connection failure and retry over HTTPS with backoff.

Mixed content blocking is a protective mechanism. Do not disable or circumvent it just to keep the application running at all costs.

## 7. CSP connect-src controls API endpoints

The Content Security Policy directive **connect-src** restricts the sources a document can connect to using APIs such as `fetch`, `XMLHttpRequest`, WebSocket, `EventSource`, and Beacon.

Example:

~~~http
Content-Security-Policy: default-src 'self'; connect-src 'self' https://api.example.test; object-src 'none'; base-uri 'none'
~~~

The policy allows same-origin connections and the stated API host. Endpoints not in the source list can be blocked by the browser under CSP.

### 7.1. connect-src does not encrypt requests

`connect-src` is only a connection destination allowlist. It does not upgrade HTTP to HTTPS, verify certificates on behalf of TLS, or grant CORS permissions.

For example, a broad policy:

~~~http
Content-Security-Policy: connect-src *
~~~

is not a secure fix for an HTTP API. Use HTTPS endpoints and specific source allowlists.

### 7.2. Declare API hosts with the proper scheme

~~~http
Content-Security-Policy: connect-src 'self' https://api.example.test
~~~

If the application also calls secure WebSockets, declare the corresponding WSS endpoint as needed:

~~~http
Content-Security-Policy: connect-src 'self' https://api.example.test wss://realtime.example.test
~~~

Do not add `ws:` or `http:` just to make a legacy connection work. Migrate the real-time endpoint to WSS and verify the redirect/handshake appropriately.

### 7.3. connect-src 'self' does not always include same-host WebSockets

Depending on how browsers process CSP, `'self'` in `connect-src` may not cover the WebSocket scheme as developers expect. If using WebSockets, declare the appropriate `wss:` host explicitly and test on target browsers.

## 8. upgrade-insecure-requests

The CSP directive **upgrade-insecure-requests** instructs the browser to upgrade insecure URLs referenced in the document to the corresponding secure scheme before loading.

Response header example:

~~~http
Content-Security-Policy: upgrade-insecure-requests
~~~

A URL:

~~~js
fetch("http://api.example.test/v1/profile");
~~~

can be upgraded by the browser to the corresponding HTTPS URL in cases where the directive applies.

### 8.1. This is a migration aid, not a replacement for code fixes

`upgrade-insecure-requests` is helpful when a website still has legacy HTTP URLs in HTML, CSS, or JavaScript. However, the application should still fix source URLs to HTTPS or relative URLs.

Reasons:

- If the host does not serve HTTPS, the upgraded request will fail.
- URLs in code remain confusing during reviews and debugging.
- Not every request/protocol type is treated identically.
- Redirect behavior and older browsers may differ.
- It does not replace configuring endpoints, certificates, and CSP allowlists.

### 8.2. No fallback to HTTP

When the browser upgrades an HTTP request to HTTPS per the directive, if the HTTPS endpoint does not work, the request fails. The browser must not revert to HTTP just to complete the request.

This is the intended behavior: never silently downgrade transport protection.

### 8.3. Do not confuse with HSTS

| Mechanism | Scope |
| --- | --- |
| `upgrade-insecure-requests` | Upgrades insecure URLs referenced in the current document per CSP policy. |
| HSTS | Remembers that a host must be accessed over HTTPS for the policy duration. |
| HTTPS URLs in code | Explicitly specifies secure endpoints at the application layer. |

HSTS applies by hostname and stored policy; `upgrade-insecure-requests` applies by document. The two mechanisms can complement each other, but do not replace one another.

## 9. HSTS and HTTP APIs

HTTP Strict Transport Security (HSTS) tells the browser to access a host only over HTTPS for the policy duration.

Example:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

If `api.example.test` itself sends HSTS over valid HTTPS, the browser can remember the policy for that host. With `includeSubDomains`, the scope can cover subdomains under HSTS rules.

### 9.1. HSTS only works after the browser knows the policy

Before the first HSTS receipt, or when the host is not on the preload list, a first-visit gap may exist. Do not rely on HSTS to replace HTTP URLs in code. API endpoints should still be explicitly configured with HTTPS.

### 9.2. HSTS does not fix certificates or endpoints

If an HTTPS API has an expired certificate, wrong hostname, or untrusted chain, HSTS will not make requests succeed. Fix the TLS certificate and chain on the server.

### 9.3. Be cautious with includeSubDomains

Only enable `includeSubDomains` when every subdomain within scope can serve valid HTTPS. If `api.example.test` needs HTTPS while `legacy.example.test` lacks support yet, a policy on `example.test` with `includeSubDomains` can affect the legacy endpoint.

HSTS should be rolled out using a hostname inventory and deployment plan.

## 10. Redirects from HTTPS APIs to HTTP

A hard-to-spot case occurs when code calls an HTTPS endpoint, yet the server/proxy redirects to HTTP:

~~~text
https://api.example.test/v1/profile
    -> 302 Location: http://legacy-api.example.test/v1/profile
~~~

The browser inspects URLs during fetch and can block redirects to HTTP as mixed content. An initial request using HTTPS does not guarantee the entire redirect chain is safe.

You should:

1. Inspect the redirect chain in Network.
2. Fix the `Location` header so the final destination uses HTTPS.
3. Update base URL or gateway configurations.
4. Remove HTTP redirects in the backend/proxy.
5. Check `301`, `302`, `303`, `307`, and `308` across application flows.

Do not use `redirect: "manual"` or `no-cors` as workarounds for mixed content; they do not make HTTP endpoints secure.

### 10.1. Redirects after authentication

An API may redirect to a login or SSO page when a session expires. If any step in the redirect chain uses HTTP, the browser can block it. Ensure login endpoints, callbacks, and API gateways all use HTTPS, and design API responses appropriately (such as 401 JSON) instead of unexpectedly redirecting to an HTTP page.

## 11. HTTPS frontend and internal HTTP backend

Not every hop in infrastructure needs direct browser connections. A common architecture:

~~~text
Browser
  -- HTTPS -->
Reverse proxy / API gateway
  -- private network -->
Internal service
~~~

The browser only sees the public HTTPS endpoint. The reverse proxy forwards requests to internal backends over HTTP inside a controlled private network, or uses TLS/mTLS between services as required by the threat model.

For example, the frontend calls:

~~~js
fetch("/api/v1/orders");
~~~

The reverse proxy routes:

~~~text
/api/v1/orders -> http://orders-service.internal:8080/v1/orders
~~~

The browser does not directly call the internal HTTP backend, so no mixed content occurs in page requests. However, internal HTTP still carries risks if the network is untrusted or could be compromised; use TLS/mTLS between services when internal hops require protection.

### 11.1. Forwarded headers and scheme detection

Reverse proxies commonly pass original scheme information via headers such as `Forwarded` or `X-Forwarded-Proto`. The backend must trust forwarded headers only from trusted proxies; never trust values sent directly by arbitrary clients.

If the backend thinks the original request was HTTP, it may generate absolute URLs or redirects using HTTP even though the browser called HTTPS. Configure proxy trust and public base URLs accurately to prevent downgrades in `Location`/API links.

### 11.2. Do not expose internal hostnames in frontend bundles

Do not have the frontend call:

~~~js
fetch("http://orders-service.internal:8080/v1/orders");
~~~

Internal hostnames should not appear in browser code, and HTTP requests from an HTTPS page will trigger mixed content blocking. Use a public API gateway or reverse proxy over HTTPS.

## 12. CORS after migrating APIs to HTTPS

Once an API uses HTTPS yet has a different origin from the frontend, CORS may still be required.

Example:

- Frontend: `https://app.example.test`
- API: `https://api.example.test`

The API server can return:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Vary: Origin
~~~

If cookie credentials are needed:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Client:

~~~js
const response = await fetch("https://api.example.test/v1/profile", {
  credentials: "include"
});
~~~

When credentials are used, `Access-Control-Allow-Origin` must not be the wildcard `*`. Cookies are also subject to `Domain`, `Path`, `Secure`, `SameSite`, and browser third-party cookie policies.

### 12.1. Preflight and HTTPS

CORS requests may require an `OPTIONS` preflight if non-simple methods/headers are used. Preflights must also go to the HTTPS endpoint and be handled properly by the server.

Do not confuse preflight errors with mixed content:

- Mixed content: the request URL is HTTP from a secure page or redirects to HTTP.
- CORS/preflight: the HTTPS cross-origin request fails because the response does not satisfy CORS policy.

### 12.2. CORS is not authorization

CORS controls whether browser JavaScript can read cross-origin responses. It does not replace authentication/authorization in the API. Non-browser clients can call endpoints directly; the server must authenticate users and verify permissions on every request.

## 13. Fetch API: safe HTTPS calling pattern

A helper can validate the API base URL right at initialization:

~~~js
function createApiClient(baseUrl) {
  const base = new URL(baseUrl);

  if (base.protocol !== "https:") {
    throw new TypeError("API must use HTTPS");
  }

  return async function apiFetch(path, options = {}) {
    const url = new URL(path, base);

    if (url.protocol !== "https:" || url.origin !== base.origin) {
      throw new TypeError("API URL must use HTTPS and match the configured origin");
    }

    const response = await fetch(url, {
      ...options,
      redirect: "error"
    });

    if (!response.ok) {
      throw new Error("API request failed: " + response.status);
    }

    return response;
  };
}

const apiFetch = createApiClient("https://api.example.test/");
~~~

This example enforces HTTPS and locks requests to the configured API origin. `redirect: "error"` helps the application detect unexpected API endpoint redirects rather than silently following them to another destination. If business logic requires redirects, validate redirects at the gateway/server and test the destination. For local development, prefer local HTTPS with a controlled, trusted dev certificate rather than adding HTTP exceptions to production helpers.

### 13.1. Do not let user input choose arbitrary API origins

If the API base URL is taken from a query string, `localStorage`, or cross-origin messages, a user could cause the application to send data to an unintended endpoint. Permit API origins only from controlled build/server config or a fixed allowlist.

### 13.2. Do not send credentials unnecessarily

Choose the appropriate credentials mode:

- `same-origin` is the default for the Fetch API.
- `include` sends credentials per cookie/CORS rules and browser policy.
- `omit` sends no credentials.

Do not add `credentials: "include"` to every API call just to "fix CORS." Session cookies need `Secure`, `HttpOnly` where appropriate, `SameSite`, and server-side CSRF defenses.

## 14. XMLHttpRequest and legacy HTTP libraries

Some legacy applications use `XMLHttpRequest`:

~~~js
const xhr = new XMLHttpRequest();
xhr.open("GET", "http://api.example.test/v1/profile");
xhr.onload = () => {
  console.log(xhr.responseText);
};
xhr.send();
~~~

From an HTTPS page, this is still a mixed content request and modern browsers block it. Switch the URL to HTTPS:

~~~js
xhr.open("GET", "https://api.example.test/v1/profile");
~~~

Libraries such as Axios or internal wrappers ultimately use browser network APIs. Using a library does not avoid mixed content. Search for URLs in configs, interceptors, generated clients, and runtime environments.

## 15. WebSocket and real-time APIs

An HTTPS page connecting to a WebSocket using `ws:` creates an unencrypted channel. Use WSS:

~~~js
const socket = new WebSocket("wss://realtime.example.test/events");
~~~

CSP `connect-src` must allow the corresponding WSS endpoint. The server needs a valid TLS certificate and must verify `Origin`/authorization according to the WebSocket threat model.

Do not use `ws:` from an HTTPS page or fall back to `ws:` when `wss:` fails. Check redirect/upgrade handshakes and reverse proxy policies.

## 16. Local development and localhost

In development environments, an HTTPS frontend may sometimes call an HTTP API on `localhost`. Browsers have special rules for loopback/localhost and secure contexts; exact behavior depends on the URL and browser. Do not treat the localhost exception as a rule for private LAN hostnames or production.

Recommendations:

- Use local HTTPS for frontend and API when simulating production is needed.
- Use controlled trusted dev certificates, such as a dev tool's local CA.
- Do not disable certificate validation browser-wide.
- Do not include internal HTTP endpoints in production bundles.
- Separate development/staging/production configs and inspect build artifacts.
- Check both IPv4/IPv6 loopback if the environment uses `localhost`/`127.0.0.1`/`::1`.

### 16.1. Private LAN is not synonymous with localhost

Addresses like `192.168.x.x` or machine hostnames on a LAN do not automatically receive the same exceptions as loopback. An HTTPS page calling an HTTP API on a LAN device can still be blocked by mixed content. Use HTTPS and appropriate certificates for LAN endpoints if browsers must access them directly.

## 17. Mixed content and cookies/sessions

If the browser blocks an HTTP API request, the application cannot rely on cookies or CORS to make the request succeed. In addition, cookies with the `Secure` attribute are only sent over secure transport per cookie rules; session cookies must be configured properly over HTTPS.

Relevant attributes:

- `Secure`: cookie is only sent over secure channels per browser rules.
- `HttpOnly`: JavaScript cannot read the cookie directly via `document.cookie`.
- `SameSite`: controls certain cases of cookies being sent in cross-site contexts.
- `Domain`/`Path`: defines cookie scope.

These attributes do not replace HTTPS for APIs. Also do not assume `SameSite` replaces CSRF tokens in all applications; CSRF defenses should be based on authentication architecture and state-changing request design.

## 18. Distinguishing browser API calls from server-to-server requests

Mixed content is a browser policy applied when a secure document requests an insecure resource. It does not apply in the same way to a backend server calling another HTTP service.

Example:

~~~text
Browser HTTPS -> HTTP API
~~~

can be blocked by the browser as mixed content.

Whereas:

~~~text
Backend service -> HTTP internal service
~~~

is not browser mixed content. However, server-to-server requests may still require TLS/mTLS to protect the network, authenticate services, and prevent eavesdropping/tampering.

Do not use successful backend HTTP calls to conclude that browsers are also permitted to call HTTP.

## 19. Auditing API URLs and redirects in a project

Sources of unintended HTTP API calls:

- Hardcoded API base URLs in source code.
- Build environment variables set to `http://`.
- Runtime config fetched from legacy endpoints.
- Generated OpenAPI/GraphQL clients.
- Axios `baseURL` or interceptors.
- URLs built from `window.location` that drop the scheme.
- Redirect responses from HTTPS endpoints to HTTP.
- `ws://` WebSocket URLs.
- Stale service worker caches or configs.
- CDNs still serving old JavaScript bundles.

Audit procedure:

1. Search for `http://` and `ws://` strings in source/configs.
2. Separate URLs used solely in tests/docs from URLs executed in the browser.
3. Inspect build output for leftover endpoints.
4. Open Network and check actual requests, initiators, and redirect chains.
5. Confirm HTTPS endpoints have valid certificates.
6. Verify CSP `connect-src` allows the exact endpoints.
7. If cross-origin, check CORS responses/preflights once mixed content is resolved.
8. Check service workers/caches and CDNs if the browser still uses old URLs.

Do not blindly bulk-replace every HTTP string in the repository; URLs may exist in fixtures, docs, negative tests, or backend-only configs. Fix the browser-facing configuration accurately.

## 20. Debugging with DevTools

When an API fails from an HTTPS page:

1. Open DevTools → Console and look for Mixed Content messages.
2. Open Network and filter by Fetch/XHR.
3. Check whether the Request URL uses `http://`.
4. Inspect the Status column and blocked reason if shown by the browser.
5. Inspect Initiator to locate the file/script that created the request.
6. Inspect the redirect chain if the request began with HTTPS.
7. Open the Security panel to inspect the HTTPS endpoint's TLS certificate.
8. If the request is already HTTPS and cross-origin, inspect CORS headers/preflights.
9. Check CSP violations to see if `connect-src` blocked the endpoint.
10. Fix the API base URL or redirect and reload with appropriate cache settings.

### 20.1. Error messages can vary

Browsers may show messages such as "Mixed Content", "blocked:mixed-content", "blocked by Content Security Policy", or CORS/network errors depending on the scenario. Do not conclude purely from the JavaScript error "Failed to fetch"; inspect Console and Network to find which policy layer actually blocked it.

### 20.2. Why doesn't curl reproduce mixed content?

`curl` is a standalone HTTP client; it does not run inside an HTTPS document and does not enforce browser mixed content policy in the same way. `curl` can call an HTTP API successfully while the browser blocks that exact request.

Use `curl` to inspect TLS, redirects, and server responses; use real browsers to verify mixed content, CORS, CSP, and cookie behavior.

## 21. Practice A — Reproducing mixed content in a lab

Create a test page served over HTTPS and a test API served only over HTTP in a local/staging environment you control.

In the Console of the HTTPS page:

~~~js
fetch("http://api-lab.example.test/data")
  .then((response) => response.text())
  .then(console.log)
  .catch(console.error);
~~~

Observe Console and Network. Modern browsers can block the request as mixed content before the API returns a response.

Do not use third-party domains or APIs for testing. Do not send real data.

## 22. Practice B — Migrating the API to HTTPS

Configure the lab API with a valid certificate for the API hostname. Then call:

~~~js
fetch("https://api-lab.example.test/data")
  .then((response) => response.text())
  .then(console.log)
  .catch(console.error);
~~~

If the frontend and API have different origins, test CORS. If same-origin or routed through a reverse proxy, test a relative URL:

~~~js
fetch("/api/data");
~~~

Verify in Network that the request uses HTTPS and the certificate is trusted by the browser.

## 23. Practice C — Testing CSP connect-src

On the test page response, set:

~~~http
Content-Security-Policy: default-src 'self'; connect-src 'self' https://api-lab.example.test
~~~

Try calling an allowlisted HTTPS API host and another unpermitted host. Observe the Console.

Then try adding the proper endpoint to `connect-src` in the lab environment and confirm the request is only allowed when the URL matches the policy. Do not use `connect-src *` as a quick fix.

## 24. Practice D — Detecting redirect downgrades

Configure a test HTTPS endpoint to return a redirect to an HTTP URL you control:

~~~http
HTTP/1.1 302 Found
Location: http://api-lab.example.test/final
~~~

From the HTTPS page, call the first endpoint:

~~~js
fetch("https://api-lab.example.test/redirect");
~~~

Observe the Network redirect chain and Console. The browser can block the step going to HTTP as mixed content. Fix `Location` to HTTPS, check the certificate, and re-run.

## 25. HTTP API call review checklist

- [ ] Every API endpoint called by the browser from an HTTPS page uses HTTPS or a relative URL resolving to HTTPS.
- [ ] No `fetch`/`XHR` to `http://` exists in production bundles.
- [ ] No automatic fallback from HTTPS down to HTTP exists.
- [ ] Redirect chains do not route requests to HTTP.
- [ ] API base URLs come from controlled build/runtime configurations.
- [ ] Frontend does not call internal service hostnames.
- [ ] When using a reverse proxy, the browser calls only the public HTTPS endpoint.
- [ ] Backend trusts forwarded scheme headers only from trusted proxies.
- [ ] CSP `connect-src` allowlists the exact API hosts and WSS endpoints.
- [ ] Not using `connect-src *` to bypass policy.
- [ ] Not using `mode: no-cors` or JSONP to evade mixed content/CORS.
- [ ] CORS is configured separately after endpoints use HTTPS.
- [ ] `Access-Control-Allow-Origin` matches the frontend origin; credentials do not use wildcard.
- [ ] API certificates have accurate SANs, trusted chains, and valid dates.
- [ ] WebSockets use `wss:` and do not fall back to `ws:`.
- [ ] Localhost exceptions are not misapplied to private LANs or production.
- [ ] Session cookies have appropriate `Secure`, `HttpOnly`, and `SameSite`.
- [ ] API servers still enforce authentication, authorization, and CSRF protection for state-changing operations.
- [ ] Checked bundles, generated clients, service workers, and CDN caches.
- [ ] Used browser DevTools to verify actual requests, not relying solely on `curl`.
- [ ] Monitored Mixed Content errors and leftover HTTP endpoints after release.

## 26. Common misconceptions

| Claim | Assessment | Explanation |
| --- | --- | --- |
| "An HTTPS page can call an HTTP API if the API has CORS." | **False** | CORS does not bypass mixed content blocking. |
| "`mode: no-cors` allows HTTP APIs." | **False** | It does not bypass mixed content; opaque responses cannot be read either. |
| "Same hostname means HTTP and HTTPS are same-origin." | **False** | Scheme is part of the origin. |
| "Browsers auto-upgrade all HTTP Fetch/XHR to HTTPS." | **False** | Do not rely on other resource types' auto-upgrade behavior for API calls. |
| "`upgrade-insecure-requests` fixes servers without HTTPS." | **False** | Upgraded requests fail if the HTTPS endpoint cannot serve them. |
| "HSTS issues certificates for APIs." | **False** | HSTS enforces HTTPS; certificates must still be valid. |
| "An initial HTTPS endpoint guarantees a safe redirect chain." | **False** | A final redirect to HTTP can still be blocked. |
| "`connect-src` replaces mixed content." | **False** | `connect-src` allowlists endpoints; it does not convert HTTP to TLS. |
| "CORS and mixed content are the same error." | **False** | One blocks loading insecure resources; the other controls reading cross-origin responses. |
| "If `curl` can call the API, the browser can too." | **False** | `curl` does not enforce browser mixed content policies. |
| "If backend internal HTTP calls work, browsers can use HTTP too." | **False** | Server-to-server is not browser mixed content. |
| "The `localhost` exception applies to all private IPs." | **False** | Loopback/localhost has special rules; private LANs are not automatically equivalent. |
| "`Secure` cookies replace HTTPS for APIs." | **False** | `Secure` cookies do not encrypt entire requests/responses or replace TLS endpoints. |
| "Adding a wildcard to `connect-src` is a safe fix." | **False** | It broadens connection scope and does not fix the HTTP scheme. |
| "If JavaScript only throws `Failed to fetch`, it must be CORS." | **False** | Mixed content, CSP, TLS, DNS, and network failures can all produce this error. |

## 27. Summary

An HTTP API call from an HTTPS page is a critical mixed content case because Fetch/XHR can carry sensitive data and mutate application state. Modern browsers block these HTTP requests. CORS, `no-cors`, or cookie settings cannot turn an HTTP endpoint into a secure connection.

Three principles to remember:

1. **End-to-end HTTPS on the browser side:** the frontend calls HTTPS APIs or relative URLs through a same-origin reverse proxy; do not downgrade and do not let redirect chains revert to HTTP.
2. **Keep policy layers distinct:** mixed content controls insecure loading, CSP `connect-src` restricts connection targets, CORS controls reading cross-origin responses, and TLS authenticates and encrypts connections.
3. **Verify actual requests:** audit build configs, bundles, redirects, certificates, proxies, and service workers; use DevTools to determine which layer blocked a request.

When an API stops working from an HTTPS page, ask: **Does the actual Request URL use HTTP, is there a redirect downgrade, does CSP `connect-src` allow the endpoint, is the HTTPS certificate valid, and if cross-origin, is CORS configured properly?** Answering these in sequence helps fix the exact root cause while preserving transport protection for application data.
