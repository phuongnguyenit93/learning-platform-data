# URLs in Analytics: Identifying and Preventing Data Leaks

## 1. What Are URLs in Analytics?

Analytics typically records which pages users view, navigation sources, and actions occurring on a page. A page-view event may include event name, route, current URL, referrer, title, campaign parameters, and other attributes. If the raw URL is sent to analytics, the query string or path can expose data the application never intended to send to measurement systems.

For example, a password reset page has the URL:

```text
https://app.example.com/account/reset?email=demo@example.test&token=FAKE-RESET-123
```

This URL contains an email and a simulated token. If an analytics SDK automatically records `location.href` or the application sends the entire URL, that data can be transmitted to the analytics vendor, logging systems, or monitoring tools. If the page also loads third-party scripts, those scripts can generally read the current URL in the page context and exfiltrate the data.

URL leaks do not happen only through query strings. Paths can contain account IDs, emails, or order numbers; fragments can hold client-side state or tokens; referrers can reveal the previous page; and redirects and link decoration can carry identifiers to subsequent websites.

**Principle:** URLs are input data that may contain sensitive information. Analytics should receive route names and allowlisted attributes—never full URLs, query strings, fragments, or raw referrers by default.

This article belongs to the **Referrer and URL Leaks** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. It connects URL analytics to origins, Referrer-Policy, request metadata, third-party scripts, logging, redirects, browser history, and data protection in web applications.

After this lesson, you will be able to:

- Identify sensitive data in paths, queries, and fragments.
- Distinguish which URL data is visible to the server, browser, and JavaScript.
- Explain how URLs enter analytics via automatic page views, SPA routes, beacons, and automated SDKs.
- Understand Referrer-Policy and the limitations of the Referer header.
- Identify leaks via server logs, CDNs, APMs, error reporting, and redirects.
- Design analytics payloads using route allowlists and data minimization.
- Handle callback URLs containing authorization codes or reset tokens.
- Use replaceState to strip sensitive parameters after proper processing.
- Combine CSP, consent, and third-party script governance.
- Practice comparing raw URLs with filtered events using a local lab.

## 2. What Components Make Up a URL?

A URL can consist of scheme, authority, path, query, and fragment:

```text
https://app.example.com/orders/4821?email=demo%40example.test&tab=history#invoice
```

| Component | Example | Can Reveal |
|---|---|---|
| Scheme | `https` | Protocol in use |
| Host | `app.example.com` | Website/service being accessed |
| Port | `:8443` | Endpoint configuration |
| Path | `/orders/4821` | Account ID, order ID, page type, or identifying data |
| Query | `?email=...&tab=history` | Email, search term, token, campaign ID, filter |
| Fragment | `#invoice` | Client-side navigation state, tab, or application data |

### 2.1. Paths Can Also Contain Sensitive Data

Query strings are not the only part that requires filtering. Routes such as these can leak identifiers:

```text
https://app.example.com/users/alice@example.test
https://app.example.com/reset/FAKE-RESET-TOKEN
https://app.example.com/invoices/customer-93821/4821
```

The path is sent in the request line to the server and usually appears in access logs, proxy logs, or APM. Thus, putting user IDs into the path can still expose data even without a query string.

Use route templates or predefined page names in analytics, such as `user-profile` or `invoice-detail`, instead of sending actual paths.

### 2.2. Query Strings Are Often Recorded at Multiple Layers

Query strings are sent with the HTTP request to the server. They can appear in:

- Browser developer tools and network logs.
- Web server access logs.
- Reverse proxy, CDN, load balancer, and WAF logs.
- APM, tracing, and error monitoring.
- Analytics SDKs or tag managers.
- Copied links sent via chat or saved in bookmarks.
- Browser history and cross-device history sync.

Even over HTTPS, a URL can still be logged at endpoints, proxies, or browsers. HTTPS protects data in transit between endpoints; it does not automatically strip queries from logs or analytics payloads.

### 2.3. Fragments Behave Differently from Queries

The part after `#` is called the fragment. Browsers do not send fragments in HTTP requests to the server and do not include fragments in the Referer header under standard URL/referrer rules.

However, page JavaScript can read the fragment via `location.hash` or the entire URL via `location.href`. Therefore, if an analytics SDK sends the raw URL from JavaScript, the fragment can still be collected.

Example:

```js
console.log(location.pathname); // /callback
console.log(location.search);   // ?code=...
console.log(location.hash);     // #state=...
console.log(location.href);     // Contains both query and fragment
```

Do not infer that a fragment is safe just because the server does not receive it. It can still appear in browser history, screenshots, clipboards, client-side logs, or analytics events.

### 2.4. Userinfo and Other URL Parts

A URL can contain userinfo before the host, though embedding username/password into URLs should be avoided. These components can appear in history, copy/paste, or URL-processing tools and create unintended risks.

When parsing URLs, use the `URL` and `URLSearchParams` APIs instead of splitting strings manually with regex. Yet syntactically correct parsing does not make data safe; the application still needs to decide which fields are allowed to be sent.

## 3. How Do URLs Enter Analytics?

### 3.1. Automatic Page Views

Many analytics SDKs automatically collect page views or attach attributes such as page location, page title, and referrer. Field names and defaults depend on the product, version, and configuration.

If the current URL has a token or personal data, auto page-view features can send those values before the application has a chance to filter them. Inspect SDK configuration and actual payloads in the Network tab rather than relying on labels like "anonymous" or "basic analytics".

### 3.2. Applications Explicitly Sending location.href

A pattern prone to leaks:

```js
analytics.track("page_view", {
  url: location.href,
  referrer: document.referrer
});
```

Both fields can contain unnecessary data. `location.href` may contain paths, queries, and fragments; `document.referrer` may contain the previous page's URL depending on Referrer-Policy and navigation source.

If the vendor needs to know which page was viewed, send a page name or route template rather than the raw URL.

### 3.3. Single-Page Applications (SPAs)

In an SPA, navigation typically updates via the History API without loading a new document. Analytics may be invoked in router hooks or `popstate` listeners.

Common mistakes:

- Sending the full URL after every `pushState`.
- Sending search terms or filters in queries.
- Sending routes containing user IDs or order IDs.
- Sending both the old URL and new URL during transitions.
- Sending page views before consent or privacy preferences are applied.
- Firing duplicate page views when components mount/remount.

Build a single analytics event factory that accepts a classified route and emits only permitted fields.

### 3.4. Beacons and Page-Exit Events

`navigator.sendBeacon()` is commonly used to send analytics without blocking navigation. If the payload includes `location.href`, queries and fragments can be sent to the collector.

```js
const payload = {
  event: "page_exit",
  page_url: location.href
};

navigator.sendBeacon(
  "/analytics/collect",
  new Blob([JSON.stringify(payload)], {
    type: "text/plain"
  })
);
```

sendBeacon is not an automatic data-hiding mechanism. It is merely a method for sending requests; the payload contents remain up to the application. Do not send raw URLs just because the request is dispatched in a pagehide or navigation event.

### 3.5. Referrer and Analytics

An analytics SDK may read `document.referrer` directly, or the browser may send a `Referer` header when loading resources. These two mechanisms are related but not identical:

- `document.referrer` is a document property reflecting the referrer the browser provided for the current navigation.
- The `Referer` header is a request header sent by the browser to the destination server per Referrer Policy.
- The analytics payload is data actively sent by JavaScript; Referer policies do not automatically filter that payload.

Therefore, setting Referrer-Policy is insufficient if analytics code still sends `location.href` or `document.referrer`.

## 4. Data That Should Not Be Placed in URLs

URLs can traverse more systems and recipients than expected. Avoid placing directly:

- Passwords, PINs, or OTPs.
- Access tokens, refresh tokens, or session secrets.
- Password-reset tokens or actionable invite tokens.
- Personal emails, phone numbers, or addresses when not required.
- Search terms that could contain private information.
- Health, financial, or form submission data.
- Session IDs, stable account IDs, or identifiers capable of correlating users.
- Internal information about customers, contracts, or protected resources.

Even when parameters are URL-encoded, the data remains the original data once decoded. Encoding is not encryption and does not make query strings a safe place to store secrets.

### 4.1. Tokens in URLs

A password reset URL such as:

```text
https://app.example.com/reset?token=ONE_TIME_SECRET
```

can cause the token to appear in access logs, analytics, history, and referrers. If the page loads third-party scripts before processing the token, scripts in the same page context can read the URL.

If the architecture requires tokens in email links:

1. Use random, single-use, short-lived tokens.
2. Send tokens only over HTTPS.
3. Do not load analytics, ads, or third-party scripts on callback/reset pages.
4. Set a strict Referrer-Policy, typically `no-referrer` for sensitive pages.
5. Exchange the token for a server-side processing session, verify, and consume the token immediately.
6. Remove the token from the URL/history after processing using an appropriate method.
7. Redact queries in access logs, proxies, APM, and error monitoring.
8. Do not write tokens to application logs or telemetry.

`history.replaceState()` only cleans the URL displayed in current history after the page has loaded. It does not remove the initial request from server logs, CDN logs, or systems that received the URL prior to cleanup.

### 4.2. OAuth/OIDC Callbacks

Some OAuth/OIDC flows return an authorization code and state in the callback URL query. An authorization code is a short-lived, single-use credential that must be exchanged by the proper client/redirect URI; it must still be protected until the exchange completes.

Recommendations:

- Use Authorization Code Flow with PKCE for public clients per current guidance.
- Validate state and protocol parameters before completing the callback.
- Do not send intact callback URLs to analytics or third-party scripts.
- Restrict query logging at the edge/server.
- Exchange the code for tokens via the back channel per the flow.
- After processing, use replaceState to remove code/state from the URL if no longer needed.
- Never place access tokens in the query string.

Do not remove state before the application has verified it. Do not include codes or tokens in events, exception messages, or support logs.

## 5. Referrers and Referrer-Policy

### 5.1. The Referer Header

When the browser navigates or loads resources, it can send the `Referer` header to inform the server of the navigation source. The header name is historically spelled "Referer".

The value can include the origin, path, and query of the source URL, depending on Referrer Policy. Fragments and userinfo are not sent in normal Referer headers.

A server receiving Referer may record it in access logs, analytics, or fraud monitoring. Thus, a sensitive source URL can leak to another endpoint if the policy allows it.

### 5.2. Referrer-Policy

Referrer Policy determines how much referrer information the browser sends:

| Policy | General Behavior |
|---|---|
| `no-referrer` | Do not send Referer |
| `same-origin` | Send Referer only for same-origin requests |
| `origin` | Send origin only |
| `strict-origin` | Send origin only; do not send on HTTPS-to-HTTP downgrade |
| `origin-when-cross-origin` | Full URL same-origin, origin only cross-origin |
| `strict-origin-when-cross-origin` | Full URL same-origin; origin only cross-origin; drop referrer on downgrade |
| `no-referrer-when-downgrade` | Send full URL except on downgrade |
| `unsafe-url` | Send full URL in many cases, including cross-origin; avoid for sensitive data |

Modern browsers typically default to `strict-origin-when-cross-origin` if a page sets no other policy. Do not rely on defaults because headers, meta tags, or element attributes can change the outcome.

### 5.3. Setting Policy via Response Headers

Example:

```http
Referrer-Policy: strict-origin-when-cross-origin
```

For pages containing tokens or sensitive information, a stricter policy can be used:

```http
Referrer-Policy: no-referrer
```

Response headers apply to the document and its spawned requests according to browser rules. Verify headers on actual responses, including callback pages, error pages, and server-fallback SPA routes.

### 5.4. Meta Tags and Element Attributes

Can be declared in HTML:

```html
<meta name="referrer" content="no-referrer">
```

Or restricted on a specific link:

```html
<a href="https://external.example.net/" rel="noreferrer">
  Open external website
</a>
```

The `referrerpolicy` attribute can also apply to certain resource-loading elements. Still, policies in response headers are generally easier to manage centrally.

### 5.5. Referrer-Policy Does Not Filter Analytics Payloads

If JavaScript running in the page sends:

```js
analytics.track("page_view", {
  url: location.href
});
```

the browser will not automatically strip queries/fragments under Referrer-Policy. The policy controls referrer metadata, not arbitrary data that scripts actively send.

Furthermore, third-party classic scripts usually run in the page's realm and can read `location.href`. Setting `no-referrer` does not stop those scripts from reading the current URL.

## 6. Common URL Leakage Paths

### 6.1. Browser History and Sync

Full URLs can be saved in history, bookmarks, session restore, and browser cross-device sync mechanisms. Users can copy links or share screens; the application does not control all of these places.

Do not assume a URL query is safe just because it is not displayed in the page content.

### 6.2. Server and Infrastructure Logs

The HTTP request target normally includes path and query. Systems that may record it include:

- CDN/reverse proxy access logs.
- Web server access logs.
- WAF/security events.
- Load balancer logs.
- APM trace/span URLs.
- Error reporting and exception context.
- Backend audit logs.

Configure logging by route template, redact sensitive parameters, and restrict access/retention. If the backend needs a query to process a request, it can still use the query without having to write the raw value to logs.

### 6.3. Third-Party Resource Requests

Pages with sensitive URLs may load images, fonts, scripts, iframes, or beacons from third parties. Referer is sent according to policy. Additionally, third-party scripts running in the page can read the URL directly.

In particular, an analytics script allowed to execute in the document can access JavaScript properties the page itself can read. Referrer-Policy reduces only one metadata channel; it does not sandbox scripts.

### 6.4. Redirects and Link Decoration

A redirector may receive a URL containing a click ID or query and forward it to another site. If the application forwards the entire query string unchecked, secrets or identifiers can travel across multiple domains.

Forward only allowlisted parameters. Do not append the entire query to the destination redirect URL. Check for open redirects and do not allow attackers to arbitrarily choose the destination host.

### 6.5. Error Monitoring

Some SDKs record the current URL when an exception occurs or send navigation breadcrumbs. If the query contains tokens or personal data, exception events can carry that data even when analytics page views are filtered.

Configure redaction in error monitoring, do not attach raw URLs by default, and avoid putting secrets in exception messages.

### 6.6. Screenshots, Support Tickets, and Clipboard

URLs can be copied into support tickets, chats, emails, or screenshots. If a token is in the URL, accidentally sharing the link can grant the recipient permission to use the token.

Use clean URLs before asking users to copy/share them. Instruct support not to ask for URLs containing tokens; for investigation, use request IDs or correlation IDs that grant no data access.

## 7. Designing Safe Analytics

### 7.1. Prefer Route Names Over URLs

Instead of sending:

```js
analytics.track("page_view", {
  page_location: location.href,
  page_referrer: document.referrer
});
```

send an application-controlled page name:

```js
const pageNames = new Map([
  ["/", "home"],
  ["/products", "product-list"],
  ["/checkout", "checkout"],
  ["/account/reset", "password-reset"]
]);

function getAnalyticsPageName(pathname) {
  return pageNames.get(pathname) || "other";
}

function trackPageView() {
  analytics.track("page_view", {
    page_name: getAnalyticsPageName(location.pathname)
  });
}
```

If a route has a dynamic ID, do not send the raw path. Use a route matcher to classify it as `product-detail` or `order-detail` without attaching the ID.

### 7.2. Allowlist Only Truly Necessary Parameters

If campaign measurement is needed, allow only formatted values that contain no personal identifiers:

```js
function getAllowedCampaign(url) {
  const value = url.searchParams.get("campaign");

  if (!value || !/^[a-z0-9_-]{1,32}$/i.test(value)) {
    return undefined;
  }

  return value;
}

const currentUrl = new URL(location.href);

analytics.track("page_view", {
  page_name: getAnalyticsPageName(currentUrl.pathname),
  campaign: getAllowedCampaign(currentUrl)
});
```

Allowlists must map to a specific purpose. Never permit the entire query just because the application "doesn't use tokens yet." A seemingly harmless parameter can be repurposed for an email, account ID, or search term in the future.

### 7.3. Referrer Category Instead of Referrer URL

If analytics needs to measure navigation sources, you can send just the source category:

```js
function getReferrerCategory(referrerValue) {
  if (!referrerValue) return "direct";

  try {
    const referrer = new URL(referrerValue);

    if (referrer.origin === location.origin) {
      return "internal";
    }

    return "external";
  } catch {
    return "unknown";
  }
}

analytics.track("page_view", {
  page_name: getAnalyticsPageName(location.pathname),
  referrer_type: getReferrerCategory(document.referrer)
});
```

If campaign/referral analysis is required, use an explicit taxonomy and avoid sending full paths/queries. Sending origin/domain can still reveal traffic sources; retain it only when metrics genuinely require it.

### 7.4. Disable Auto Page Views and Send Events After Filtering

For SDKs supporting automatic page views, check how to disable or reconfigure them. Then have the application send page views manually after routes are classified and consent is applied.

Configuration option names vary by vendor. Do not copy a specific option without checking the documentation for the SDK in use. Verify via Network payloads that the SDK no longer sends raw page_location/page_referrer.

### 7.5. SPA Route Tracking

Create a shared helper for the router:

```js
function onRouteChanged(route) {
  const pageName = route.analyticsName || "other";

  analytics.track("page_view", {
    page_name: pageName
  });
}

// The router calls this function after each successful navigation.
```

Do not automatically send `location.href` inside `popstate` listeners or route hooks. Ensure page views are not sent multiple times and consent status is checked before each event.

### 7.6. Data Minimization and Retention

Collect only fields needed for metrics. Set retention periods, restrict access, and identify vendors/subprocessors receiving data. Pseudonymous IDs can still correlate behavior and do not automatically become anonymous data.

Do not collect full URLs simply because an analytics SDK includes that field by default. Define the metric first, then choose the minimum data needed to compute it.

## 8. Cleaning Sensitive URLs

### 8.1. Use replaceState After Processing

When an application must receive a token or code in the URL, you can remove the parameter from the address bar/history once verification and processing complete:

```js
function removeSensitiveParameters() {
  const url = new URL(location.href);

  for (const name of [
    "token",
    "access_token",
    "id_token",
    "code"
  ]) {
    url.searchParams.delete(name);
  }

  // The fragment may contain client-side state; delete only after processing.
  url.hash = "";

  history.replaceState(
    history.state,
    "",
    url.pathname + url.search
  );
}
```

Do not run cleanup before completing required verification and exchanges. For OAuth callbacks, server-side callbacks and code exchanges are usually a better choice to minimize how long the code sits in the page context.

### 8.2. Cleanup Does Not Delete Logs Already Emitted

When the browser requests the page, the server/CDN has already received the path and query before JavaScript runs. `replaceState` cannot recall data from:

- Already-written request logs.
- Proxy/CDN/WAF logs.
- Already-sent analytics events.
- Referrers already sent to other requests.
- Screenshots, clipboards, or already-synced history.

Thus, cleanup is a follow-up exposure-reduction layer. The primary control remains not putting secrets in URLs or redacting at the request-receiving layer.

### 8.3. Avoid Third-Party Code Before Cleanup

Callback or reset-token pages should be minimal pages:

- Do not load analytics/ads/tag managers.
- Do not embed external widgets.
- Set an appropriate Referrer-Policy, typically no-referrer.
- Do not log URLs to the console or error monitoring.
- Process tokens/codes immediately and remove them from the URL.
- Navigate to a clean page upon completion.

If a third-party script runs before cleanup, it can read the sensitive URL via location.

### 8.4. Caching and Sensitive Responses

For pages handling tokens or personal information, consider:

```http
Cache-Control: no-store
Referrer-Policy: no-referrer
```

`no-store` restricts storing the response in HTTP caches per caching rules. It does not erase browser history, server logs, or analytics payloads. URLs, scripts, and logs still need separate handling.

## 9. Controlling Server-Side Logging

### 9.1. Log Route Templates Instead of Full URLs

An access log might record:

```text
GET /orders/4821?email=demo@example.test 200
```

Instead of storing the raw request target, log the route template and a request ID:

```text
GET /orders/:orderId 200 request_id=7f3a...
```

If queries are needed for investigation, log only allowlisted parameter names or presence/absence flags, not sensitive values.

### 9.2. Redact at Every Layer

Redaction in the analytics SDK alone is not enough. Check:

- CDN and edge logs.
- Reverse proxies and ingress controllers.
- Web server access logs.
- Application logs.
- APM/tracing.
- Error monitoring.
- Security/WAF events.
- Analytics collectors.
- Data warehouses and exports.

A system may already have received the URL before the application filters payloads. Apply redaction rules as close to the ingestion point as possible and restrict log access permissions.

### 9.3. Correlation IDs Instead of URLs with Secrets

For debugging, generate a random request ID carrying no access rights and correlate logs via that ID. Support or developers can look up traces by request ID under granted permissions rather than asking users to send URLs containing tokens.

Do not use emails, access tokens, or session IDs as correlation IDs.

### 9.4. Retention and Access Control

Logs can still contain personal data even after some parameters are redacted. Require:

- Retention periods appropriate to the purpose.
- Role-based access permissions.
- Audit logging for log searches/exports.
- Encryption of log storage and backups.
- Deletion or data-request handling procedures.
- Reviews of which vendors receive exported log data.

## 10. CSP and Related Defense Layers

### 10.1. CSP Restricts Where Scripts Send Data

`connect-src` limits certain destinations for fetch, XHR, WebSocket, EventSource, and beacons. `img-src` restricts images/pixels; `script-src` restricts scripts; `frame-src` restricts iframes.

Illustrative policy example:

```http
Content-Security-Policy:
  default-src 'self';
  script-src 'self' 'nonce-random-value';
  connect-src 'self' https://analytics.example.net;
  img-src 'self' data:;
  frame-src 'self';
  object-src 'none';
  base-uri 'self'
```

Policies must fit the application and be tested. If an analytics endpoint is allowed in connect-src, scripts can still send data to that endpoint. CSP does not automatically filter queries or payloads.

### 10.2. CSP Does Not Replace Data Minimization

An allowlisted endpoint can still receive excessive data. Combine:

- Route allowlists.
- Field allowlists.
- Consent gating.
- Script inventories.
- Vendor reviews.
- Server-side redaction.
- Actual payload inspection.

### 10.3. SRI and Third-Party Scripts

Subresource Integrity helps browsers verify that static script/style contents match expected hashes. It reduces the risk of unexpected resource tampering, yet a verified script can still read the URL if executed in the page realm.

SRI is an integrity control, not a privacy filter. Minimize third-party scripts and supply only necessary data.

### 10.4. Consent and Preferences

If analytics requires consent under applicable requirements, non-essential tags must wait for the appropriate choice. When users decline or withdraw consent, prevent new events and apply policies to stored state.

A consent banner does not clean URLs, erase logs, or stop already-running scripts from reading location. Apply consent before initializing analytics or tag managers.

## 11. Local Lab: Comparing Raw URLs and Filtered Analytics Events

The lab uses two loopback servers on two ports:

- Application: `http://127.0.0.1:8080`.
- Simulated analytics collector: `http://127.0.0.1:8081`.

The demo page is opened using a URL with completely synthetic data. The application server can see the query in the request; the fragment is not sent to the server. When buttons are clicked, the browser sends an analytics payload to the collector to compare sending the raw URL versus a filtered route name.

Use synthetic data only in the lab. Never enter real tokens, emails, or account URLs.

### 11.1. Create index.html

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="referrer" content="strict-origin-when-cross-origin">
  <title>URL analytics privacy lab</title>
</head>
<body>
  <h1>URL analytics privacy lab</h1>
  <p id="current-route"></p>
  <p id="status" aria-live="polite">No event sent yet.</p>

  <button id="send-raw">Send raw URL (risk demo)</button>
  <button id="send-safe">Send filtered event</button>

  <h2>Payload to be sent</h2>
  <pre id="preview"></pre>

  <script>
    const collector = "http://127.0.0.1:8081/collect";
    const status = document.getElementById("status");
    const preview = document.getElementById("preview");

    const routeNames = new Map([
      ["/", "home"],
      ["/account/reset", "password-reset"],
      ["/products", "product-list"]
    ]);

    function getPageName(pathname) {
      return routeNames.get(pathname) || "other";
    }

    function sendPayload(payload) {
      const body = new Blob(
        [JSON.stringify(payload)],
        { type: "text/plain" }
      );

      const queued = navigator.sendBeacon(collector, body);
      status.textContent = queued
        ? "Browser queued the request. Check the collector terminal to confirm."
        : "Browser failed to queue the request; retry.";
      preview.textContent = JSON.stringify(payload, null, 2);
    }

    document.getElementById("current-route").textContent =
      "Current route: " + getPageName(location.pathname);

    document.getElementById("send-raw").addEventListener("click", () => {
      // Use synthetic URLs only in the lab to see that queries and fragments can be sent.
      sendPayload({
        event: "page_view",
        page_url: location.href,
        page_referrer: document.referrer
      });
    });

    document.getElementById("send-safe").addEventListener("click", () => {
      // Production payloads should include only route names and allowlisted fields.
      sendPayload({
        event: "page_view",
        page_name: getPageName(location.pathname)
      });
    });
  </script>
</body>
</html>
```

### 11.2. Create server.mjs

```js
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";

const html = await readFile(
  new URL("./index.html", import.meta.url)
);

const appServer = createServer((req, res) => {
  const url = new URL(req.url, "http://127.0.0.1:8080");

  if (url.pathname === "/favicon.ico") {
    res.writeHead(204).end();
    return;
  }

  // The lab intentionally logs synthetic queries to prove the server receives queries,
  // whereas fragments are absent from the HTTP request.
  console.log("APP REQUEST:", {
    path: url.pathname,
    query: url.search
  });

  res.writeHead(200, {
    "Content-Type": "text/html; charset=utf-8",
    "Cache-Control": "no-store",
    "Referrer-Policy": "strict-origin-when-cross-origin"
  });
  res.end(html);
});

const analyticsServer = createServer(async (req, res) => {
  const origin = req.headers.origin || "";

  res.setHeader("Access-Control-Allow-Origin", "http://127.0.0.1:8080");
  res.setHeader("Vary", "Origin");
  res.setHeader("Access-Control-Allow-Methods", "POST, OPTIONS");

  if (req.method === "OPTIONS") {
    res.writeHead(204).end();
    return;
  }

  if (req.method !== "POST" || req.url !== "/collect") {
    res.writeHead(404).end("Not found");
    return;
  }

  const chunks = [];
  for await (const chunk of req) {
    chunks.push(chunk);
  }

  const rawBody = Buffer.concat(chunks).toString("utf8");

  console.log("ANALYTICS REQUEST:", {
    origin,
    referer: req.headers.referer || "(no Referer)",
    payload: rawBody
  });

  res.writeHead(204, {
    "Cache-Control": "no-store"
  });
  res.end();
});

appServer.listen(8080, "127.0.0.1", () => {
  console.log("App:       http://127.0.0.1:8080");
});

analyticsServer.listen(8081, "127.0.0.1", () => {
  console.log("Collector: http://127.0.0.1:8081");
});
```

### 11.3. Run the Lab

In the directory containing both files, run:

```bash
node server.mjs
```

Open the following synthetic URL in the browser:

```text
http://127.0.0.1:8080/account/reset?email=demo%40example.test&token=FAKE-RESET-123#access_token=FAKE-FRAGMENT-456
```

The values above are strictly synthetic strings. Do not replace them with real tokens or emails.

### 11.4. Observe the Results

1. Check the app server terminal: the request includes the path and query; there is no fragment.
2. The page displays the route name `password-reset`.
3. Open DevTools → Network and enable Preserve log.
4. Click **Send raw URL**.
5. Check the collector terminal: the payload contains both the query and fragment because JavaScript sent `location.href`.
6. Check the Referer header on the collector request: with strict-origin-when-cross-origin and two different ports, the browser typically sends only the origin, not the full path/query.
7. Click **Send filtered event**.
8. Check the collector terminal: the payload contains only the event and page name.
9. Compare the two payloads; the filtered request carries no synthetic email/token.
10. Remove the query and fragment from the URL, reload, and try again.

`sendBeacon()` returns a boolean indicating whether the browser accepted queuing the request; it does not prove the collector processed it successfully. The collector terminal confirms the request arrived in the lab.

### 11.5. Test Referrer-Policy

Try changing the response header in the lab to `no-referrer` and reload. When clicking send event, verify the Referer header on the collector is no longer sent.

Then try `origin` to observe that only the origin is sent. Do not test `unsafe-url` on real data; this policy can send full URLs across many contexts and increases leakage.

Results can vary by browser and context. Inspect actual request headers rather than inferring from configuration.

### 11.6. Lab Limitations

The lab demonstrates the difference between request URLs, fragments, Referer, and analytics payloads. It does not simulate full analytics SDKs, CDNs, APMs, or consent platforms. In production, inspect network payloads, browser logs, server logs, and vendor configurations.

## 12. Analytics URL Review Checklist

Before releasing analytics or pages with callback URLs:

1. **URL inventory:** Can paths/queries/fragments contain IDs, tokens, emails, or search terms?
2. **Page views:** Does the SDK auto-collect page_location/page_referrer?
3. **SPA:** Does the router send raw URLs after pushState/popstate?
4. **Beacons:** Do pagehide payloads include location.href?
5. **Referrer:** Do responses carry an appropriate Referrer-Policy?
6. **Third-party scripts:** Can external scripts read the URL before cleanup?
7. **OAuth/reset:** Are codes/tokens short-lived, single-use, and processed via proper flows?
8. **Cleanup:** Is the URL cleaned after verification/exchange completes?
9. **Server logs:** Do CDNs, proxies, web servers, WAFs, and APMs redact sensitive queries?
10. **Error monitoring:** Does the SDK log current URLs or breadcrumbs containing queries?
11. **Allowlist:** Does analytics receive only route names and approved fields?
12. **Consent:** Does analytics run only after appropriate choices?
13. **CSP:** Are connect-src/img-src/script-src restricted to necessary vendors?
14. **Retention:** Do payloads and logs have explicit retention/access controls?
15. **Verification:** Have actual Network payloads and collector logs been verified?

## 13. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "HTTPS makes query strings secret." | HTTPS protects data in transit; endpoints and logs can still see queries. |
| "Fragments are not sent to the server, so they are always safe." | JavaScript can read fragments and send them in analytics payloads. |
| "Referrer-Policy no-referrer filters all analytics URLs." | The policy controls referrer metadata only; scripts can still send location.href. |
| "Without CORS headers, analytics won't receive events." | CORS governs response reading permissions; do not rely on it to filter outbound data. |
| "Only query strings are sensitive." | Paths, fragments, referrers, and redirect parameters can also contain sensitive data. |
| "Hash tokens cannot leak." | Hashes are omitted from initial requests but can be collected by JavaScript, history, or analytics. |
| "replaceState removes tokens everywhere." | It updates only the current URL/history; server/CDN logs and already-sent events remain. |
| "Analytics vendors receive only fields I pass manually." | SDKs may auto-collect page URLs, titles, referrers, or navigation events depending on configuration. |
| "Hiding queries in the UI is enough." | Network requests, logs, SDKs, and scripts can still see the URL. |
| "Hashing an email makes it anonymous." | Hashes can be matched and correlated; they are usually only pseudonymous identifiers. |
| "CSP automatically strips sensitive parameters." | CSP restricts request/script origins; it does not sanitize payloads. |
| "SRI stops analytics from reading URLs." | SRI verifies file integrity; running scripts still have the permissions of the page realm. |
| "Server-side analytics cannot leak URLs." | Backends can still transmit URLs or identifiers if payloads are not filtered. |
| "Consent banners purge already-collected data." | Consent governs processing per choice; it does not recall previously sent logs/events. |

## 14. Review Questions

1. What components can a URL have and which ones normally appear in HTTP requests?
2. Why can paths expose personal information even without a query?
3. How do fragments differ from query strings?
4. Why can JavaScript analytics collect fragments?
5. Which page attributes can analytics SDKs collect automatically?
6. Through which hooks/navigation events can an SPA cause URL leaks?
7. Does sendBeacon automatically filter URLs?
8. What information does Referrer-Policy control?
9. How does strict-origin-when-cross-origin handle same-origin and cross-origin referrers?
10. Why does no-referrer not stop scripts from reading location.href?
11. Which systems can log query strings?
12. Why should password reset tokens not linger in URLs?
13. How should OAuth authorization codes be protected?
14. What are the limitations of replaceState when cleaning URLs?
15. Why is a route allowlist better than sending full URLs?
16. Why must analytics be controlled at both the client SDK and server collector?
17. Which risks do CSP and SRI mitigate, and which do they not solve?
18. What steps should be checked in the lab to prove a URL has been filtered?

**Guided answers:** (1) Scheme, host, port, path, query, and fragment; fragments are not sent in normal HTTP requests. (2) Paths are sent to the server and commonly appear in logs. (3) Queries are sent to the server; fragments stay client-side but JavaScript can read them. (4) Because location.href/location.hash are accessible inside the page. (5) Page location, title, referrer, and navigation events depending on SDK. (6) pushState, replaceState, popstate, and router hooks. (7) No; payloads are built by the application. (8) The Referer header sent to destination requests. (9) Full URL same-origin, origin only cross-origin, and dropped on downgrade. (10) It does not restrict JavaScript inside the page. (11) CDNs, proxies, servers, WAFs, APMs, error monitoring, and analytics. (12) URLs can enter history, logs, referrers, and third-party scripts. (13) Use short-lived, single-use codes, PKCE, state verification, and proper flow exchange. (14) It does not delete requests/logs/events emitted prior to cleanup. (15) Route names avoid sending unnecessary IDs, queries, and fragments. (16) Clients can send data directly; servers/infrastructure already received URLs before client filtering. (17) CSP restricts sources; SRI checks integrity; neither redacts data automatically. (18) Compare raw requests and safe payloads, and inspect collector logs, Referer, and app request queries.

## 15. References

- [RFC 9110 — HTTP Semantics, Referer](https://www.rfc-editor.org/rfc/rfc9110#section-10.1.3): Meaning and rules of the Referer header.
- [MDN — Referrer-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Referrer-Policy): Policies and configuration methods.
- [MDN — Referer header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Referer): Referrer information in HTTP requests.
- [MDN — URL API](https://developer.mozilla.org/en-US/docs/Web/API/URL): Safe URL parsing and manipulation.
- [MDN — URLSearchParams](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams): Reading and modifying query parameters.
- [MDN — History.replaceState()](https://developer.mozilla.org/en-US/docs/Web/API/History/replaceState): Updating URL/history without reloading the document.
- [MDN — Navigator.sendBeacon()](https://developer.mozilla.org/en-US/docs/Web/API/Navigator/sendBeacon): Sending small payloads on navigation/page lifecycle changes.
- [OWASP — Information Exposure Through Query Strings in URL](https://owasp.org/www-community/vulnerabilities/Information_exposure_through_query_strings_in_url): Risks of sensitive data in query strings.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): Log management, sensitive data, and retention.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): Recommendations for protecting OAuth flows and authorization codes.
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP): Restricting script and connection sources.
- [MDN — Subresource Integrity](https://developer.mozilla.org/en-US/docs/Web/Security/Subresource_Integrity): Verifying integrity of external scripts/styles.

**Connection to the web security model:** URLs can enter analytics via automatic page views, SPA navigation, beacons, referrers, and multi-layer logs. Queries and paths are sent to the server; fragments are omitted from standard HTTP requests but JavaScript can still read and forward them. Referrer-Policy restricts only the Referer header, while CSP restricts only resource sources. Prioritize route/field allowlists, keep secrets out of URLs, redact logs at edge and backend layers, audit actual SDK behavior, and clean callback URLs after processing them via proper flows.
