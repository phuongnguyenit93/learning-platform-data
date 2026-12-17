# Embedding the Search or Trace Page Using Embedded Mode

## Objectives and Context

During operations, users often start an investigation from another system: an order management console, customer support screen, SLO dashboard, alert, or request detail page. Having to open Jaeger separately, pick the right environment, and search again for the service or trace ID disrupts the workflow and makes it easy to pick the wrong data.

Jaeger UI can be embedded into another application using an `iframe`. Embedded mode renders Jaeger content more suitably inside a compact UI region. You can embed the search page with pre-filled filters or open the detail page of a specific trace directly when the application already has the trace ID.

In Jaeger UI, embedded mode is enabled via the `uiEmbed=v0` query parameter. For example, append this parameter to a search or trace page URL to use the embedded layout. This is a UI embedding mechanism, not a new data API. For machine-to-machine integration, structured data queries, or automation, continue using Jaeger v2's documented Query API.

This lesson belongs to the **Customization and Integrations** chapter of the `OBSERVABILITY_TRACING_TOOLING_JAEGER` module. The goal is to construct deep links to search or trace pages, embed them via `iframe`, pass filters safely, handle authentication and browser policies, and ensure users only see data belonging to environments they are permitted to access.

## How Does Embedded Mode Work?

The host application renders an `iframe` pointing to a Jaeger UI URL. Jaeger Query serves the UI and queries trace storage just as when a user opens Jaeger in a standalone tab. The `uiEmbed=v0` parameter instructs the UI to run in a mode suited for embedded panels, reducing unnecessary navigation chrome.

```mermaid
flowchart LR
    HOST[Host application / portal] -->|Build iframe URL| FRAME[iframe: Jaeger UI uiEmbed=v0]
    FRAME -->|HTTP(S)| PROXY[Ingress / reverse proxy / auth gateway]
    PROXY --> UI[Jaeger Query and UI]
    UI --> API[UI internal Query API]
    API --> STORE[(Trace storage)]
```

This flow has several characteristics:

- The browser loads Jaeger UI inside the iframe's own browsing context.
- Jaeger UI still calls its own query endpoints to fetch data.
- The host application controls the initial URL and iframe dimensions.
- If the two applications have different origins, the same-origin policy prevents the host from directly reading the DOM of the Jaeger iframe.
- Permission to view traces is still governed by authentication, authorization, and data scoping at the gateway/backend.

`uiEmbed=v0` does not turn Jaeger into a widget with a public JavaScript API for the host to control every action. Treat the iframe as an independent UI page. If structured data exchange is needed between the two applications, use a supported API or build a dedicated integration layer; do not rely on reading the DOM inside a cross-origin iframe.

## Embedding the Search Page

The search page is suitable when users need to continue exploring traces by service, operation, or time range. The search URL can carry initial filters so Jaeger opens with pre-populated context.

Example opening the search page for `checkout-service` over the last hour:

```text
https://jaeger.example.com/search?service=checkout-service&lookback=1h&uiEmbed=v0
```

Embed that URL in the host application:

```html
<iframe
  src="https://jaeger.example.com/search?service=checkout-service&amp;lookback=1h&amp;uiEmbed=v0"
  title="Trace search for checkout service"
  loading="lazy"
  referrerpolicy="no-referrer"
  style="width: 100%; height: 720px; border: 0;"
></iframe>
```

In HTML, `&` inside attributes can be written as `&amp;`. The browser sends the proper query string when loading the URL. Provide a descriptive `title` for accessibility; ensure enough height for users to interact with filters and the result list.

Commonly used query parameters on the search page include:

| Query parameter | Purpose | Notes |
|---|---|---|
| `service` | Select service to search | Value must match the service name recorded in traces. |
| `operation` | Restrict operation | Operation depends on instrumentation and may change across app versions. |
| `lookback` | Time range looking back from now | Choose a window matching incident time and retention. |
| `minDuration` | Find traces with minimum duration | Use the duration format supported by your deployed UI version. |
| `maxDuration` | Limit maximum duration | Can be combined with min duration to narrow scope. |
| `limit` | Cap number of results | Keep reasonable to avoid overly broad queries. |
| `uiEmbed` | Enable embedded mode | Use `v0` as supported by Jaeger UI. |

Query parameters and parsing behavior may vary across Jaeger UI versions. Verify on your deployed version before shipping URLs in production applications. Do not pass unsupported parameters and never treat query parameters as an authorization mechanism.

## Embedding a Specific Trace Detail Page

If the host application already knows the trace ID, it can open the trace page directly instead of asking users to search again.

Example:

```text
https://jaeger.example.com/trace/4bf92f3577b34da6a3ce929d0e0e4736?uiEmbed=v0
```

Corresponding iframe:

```html
<iframe
  src="https://jaeger.example.com/trace/4bf92f3577b34da6a3ce929d0e0e4736?uiEmbed=v0"
  title="Distributed trace details"
  loading="lazy"
  referrerpolicy="no-referrer"
  style="width: 100%; height: 800px; border: 0;"
></iframe>
```

Trace IDs must come from a trusted application source, such as a log correlation field or backend-generated response header. With standard OpenTelemetry trace context, Trace IDs are 128-bit (32 hexadecimal characters). Verify the format supported by your running Jaeger version; do not synthesize a trace ID from a business request ID.

If a trace does not exist or has passed retention, the iframe shows a not-found state or query error. The host application should display a fallback message and a link to open Jaeger in a separate tab for further investigation.

## Building Dynamic URLs Safely from the Host Application

Never concatenate URLs directly from untrusted data. Validate the trace ID, use a pre-configured Jaeger base URL, and use `URL`/`URLSearchParams` to encode query parameters.

JavaScript example:

```javascript
const JAEGER_BASE_URL = new URL("https://jaeger.example.com/");

function buildTraceUrl(traceId) {
  if (!/^[0-9a-fA-F]{32}$/.test(traceId)) {
    throw new Error("Invalid Trace ID");
  }

  const url = new URL(`trace/${traceId.toLowerCase()}`, JAEGER_BASE_URL);
  url.searchParams.set("uiEmbed", "v0");
  return url.toString();
}

function buildSearchUrl(serviceName, lookback = "1h") {
  const url = new URL("search", JAEGER_BASE_URL);
  url.searchParams.set("service", serviceName);
  url.searchParams.set("lookback", lookback);
  url.searchParams.set("uiEmbed", "v0");
  return url.toString();
}

const frame = document.querySelector("#jaeger-frame");
frame.src = buildTraceUrl("4bf92f3577b34da6a3ce929d0e0e4736");
```

HTML:

```html
<iframe
  id="jaeger-frame"
  title="Jaeger trace details"
  loading="lazy"
  referrerpolicy="no-referrer"
  style="width: 100%; min-height: 720px; border: 0;"
></iframe>
```

If Jaeger is published under a path prefix, such as `https://observability.example.com/jaeger/`, set `JAEGER_BASE_URL` with that exact path and ensure the reverse proxy forwards the prefix consistently. Do not put internal DNS names like `jaeger-query.observability.svc.cluster.local` in HTML loaded by user browsers if users' machines cannot resolve and reach them.

### Switching Between Search and Trace

An application can display the search iframe by default and switch to the trace iframe when a user selects an item from a business system. Update `src` only after validating the trace ID and confirming the user has permission to view the target environment.

Never take the hostname or scheme from user-supplied query strings. If users can control `src` arbitrarily, the iframe becomes a vector for embedding malicious pages or probing internal networks.

## Responsive Layout and User Experience

Jaeger UI is designed as a full web page with its own viewport sizing. When embedding, allocate enough height for timelines, span lists, and filters.

CSS example:

```css
.jaeger-embed {
  width: 100%;
  min-height: 720px;
  border: 0;
  display: block;
}

@media (max-width: 768px) {
  .jaeger-embed {
    min-height: 620px;
  }
}
```

UX considerations:

- Clearly label and describe which environment the iframe displays.
- Show service, trace ID, or search window in the host UI if extra context helps.
- Provide an option to open the same URL in a standalone tab when full screen is needed.
- Avoid placing the iframe in an overly short fixed-height container that causes awkward nested scrolling.
- Use `loading="lazy"` if the iframe sits below the fold and does not need immediate loading.
- Avoid auto-reloading the iframe at short intervals; reloading generates query traffic and wipes users' current view state.
- Provide host-level loading/error states if needed, keeping in mind the host cannot inspect internal error contents of a cross-origin iframe.

## Authentication When Jaeger Is Embedded

Embedding in an iframe does not bypass authentication. The browser must still authenticate with Jaeger Query or the gateway in front of it.

Common patterns:

1. **Same origin:** the host app and Jaeger are published under the same origin via a reverse proxy. The browser can reuse the current session per cookie/gateway config.
2. **Same site, different subdomain:** e.g., portal and Jaeger under the same site. Requires proper cookie domain, `Secure`, `SameSite`, and gateway configuration.
3. **Cross-site:** session cookies may be blocked as third-party cookies; OIDC login redirects inside an iframe may fail or be blocked by the browser.
4. **Identity-aware proxy:** the gateway authenticates users and forwards identity to Jaeger; server-side query authorization must remain enforced.

Never embed bearer tokens in URL query strings or fragments. URLs can appear in browser history, proxy logs, analytics, or referrers. If tokens are required, use approved secure session/cookie mechanisms or server-side gateways.

With cross-site iframes, users may need to open the login page or Jaeger in a standalone tab to complete SSO, then return to the portal. Never disable authentication or open up production query permissions just to make an iframe render.

## CSP, Frame Policies, and Reverse Proxies

For browsers to allow embedding, check policies on both the host page and Jaeger.

### Host Application Policy

The host's Content Security Policy must allow the Jaeger origin in `frame-src`, for example:

```http
Content-Security-Policy: default-src 'self'; frame-src 'self' https://jaeger.example.com;
```

Add only the specific Jaeger origin. Avoid `frame-src *`, which widens iframe scope to all hosts.

### Jaeger / Reverse Proxy Policy

Jaeger responses must allow the host application's origin in `frame-ancestors`, for example:

```http
Content-Security-Policy: frame-ancestors 'self' https://portal.example.com;
```

If a reverse proxy sends `X-Frame-Options: DENY` or `SAMEORIGIN`, browsers will block the iframe when the host has a different origin. Do not strip the header indiscriminately; configure the policy for the exact permitted origin and ensure `X-Frame-Options` does not conflict with CSP `frame-ancestors`.

CORS is not the mechanism that permits one page to display another in an iframe. CORS governs cross-origin resource reads; embedding policy is governed by CSP `frame-src`, CSP `frame-ancestors`, `X-Frame-Options`, and authentication/cookies. Do not enable `Access-Control-Allow-Origin: *` to fix iframe issues.

### Reverse Proxy and Path Prefix

When Jaeger runs behind an ingress or reverse proxy:

- Use a public URL reachable by browsers.
- Forward scheme, host, and path prefix accurately.
- Ensure `/search`, `/trace/...`, and UI static assets are all proxied.
- Do not proxy only the HTML page while omitting API calls the UI depends on.
- Keep web security headers consistent and avoid logging bearer tokens in access logs.
- If authentication is enabled at the proxy, verify both iframe page requests and API calls inside the iframe are authenticated.

If Jaeger is mounted under `/observability/jaeger/`, verify base path settings in your running Jaeger version's configuration/proxy. A URL that works in a standalone tab is not guaranteed to embed cleanly if static assets or API routes are rewritten improperly.

## Same-Origin Policy and Host–Iframe Communication

If the host and Jaeger have different origins, host JavaScript cannot read the DOM, current URL, or trace content inside the iframe. This is a default browser security boundary.

If coordination between the two applications is needed:

- Prefer driving the iframe from the host by updating its URL.
- Use documented APIs to fetch data displayed in the host UI.
- Only use `window.postMessage` when both sides implement an explicit custom contract.
- When receiving messages, strictly validate `event.origin`, `event.source`, and payload schema.
- When sending messages, specify an exact `targetOrigin`; never use `*` for sensitive data.

Jaeger UI does not provide a generic `postMessage` contract for arbitrary operations by default. Do not assume you can send messages to select spans or read trace state unless your deployed version explicitly documents such functionality.

## Protecting Data and Access Permissions

Traces can contain URLs, user IDs, exceptions, SQL, topic names, business metadata, and sensitive attributes. Embedding traces into a portal exposes that data within a different user context.

- Enforce query authorization at Jaeger/gateway by user, tenant, and environment.
- Do not rely on hiding the iframe or omitting links to protect traces.
- Do not embed production traces on pages accessible to out-of-scope users.
- Control reverse proxy logs to avoid recording query strings or sensitive tokens.
- Do not send trace IDs or full URLs to public analytics.
- Use `referrerpolicy="no-referrer"` or an appropriate policy to prevent leaking URLs containing trace IDs to other origins.
- Redact sensitive span attributes in instrumentation/pipelines before data reaches storage if long-term protection is needed.
- Review retention and access controls for both the portal and Jaeger backend.

A Trace ID is not an authentication secret, yet it lets an authenticated user retrieve a trace if they have query rights. Avoid leaking production trace IDs into unprotected systems.

## Opening Traces in a Separate Tab as a Fallback

Some environments disallow iframes due to CSP, cookie policies, or SSO rules. Providing a direct link to open Jaeger is a sensible fallback:

```html
<a
  href="https://jaeger.example.com/trace/4bf92f3577b34da6a3ce929d0e0e4736"
  target="_blank"
  rel="noopener noreferrer"
>
  Open trace in Jaeger
</a>
```

If generating the URL with JavaScript, continue using an allowlisted base URL and validating the trace ID. When opening a new tab, `noopener noreferrer` prevents the target page from accessing `window.opener` and limits referrer leakage. Never open arbitrary host URLs taken from alert or ticket payloads.

## Troubleshooting When the Iframe Fails to Render

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Browser reports refused to connect | Blocked by CSP `frame-ancestors` or `X-Frame-Options` | Inspect Jaeger response headers and reverse proxy config. |
| Console reports `frame-src` violation | Host CSP does not permit Jaeger origin | Add the exact Jaeger origin to `frame-src`. |
| Blank iframe or 404 on static assets | Reverse proxy mis-rewrote path/base path | Check HTML, JS, CSS, and API requests in Network tab. |
| Standalone tab works but iframe loops on login | Third-party/SameSite cookie or OIDC incompatible with iframe | Use same-site proxy/session or fall back to separate tab. |
| HTTP 401 | Session/token missing or expired | Check cookie domain, `Secure`, `SameSite`, and gateway auth. |
| HTTP 403 | User lacks permission for environment/tenant | Check authorization at proxy and Jaeger query layer. |
| Search returns no results | Wrong service/time range filters or trace past retention | Try unfiltered search URL; verify service name and lookback. |
| Trace route reports not found | Invalid Trace ID, wrong environment, or trace expired | Verify ID, environment, and query permissions. |
| Iframe too short or double scrollbars | Container height/layout unsuitable | Adjust `min-height` and host layout. |
| Query parameters truncated | Unescaped `&` in HTML attribute or URL builder | Use `URLSearchParams` and proper HTML escaping. |
| UI opens but filter not applied | Query parameter unsupported by UI version | Verify parameter name/format for current Jaeger version. |

### Layered Verification Workflow

1. Copy the iframe `src` URL and open it in a separate tab to confirm the URL is valid.
2. Check HTTP status codes and redirect chains.
3. Inspect the browser Console for CSP, frame policy, or JavaScript errors.
4. Inspect the Network tab for static assets and Query API calls.
5. Inspect cookies/auth on the initial request and API calls inside the iframe.
6. Verify host CSP (`frame-src`) and Jaeger response headers (`frame-ancestors`).
7. Verify reverse proxy paths, `Host` header, and forwarded scheme.
8. Test the search URL without filters, then add parameters one by one.
9. Confirm the user has access to the service/trace in the target environment.
10. If iframes remain incompatible with browser/SSO policies, fall back to opening a standalone tab.

## Distinguishing Embedded UI from Query API

| Need | Suitable Approach | Reason |
|---|---|---|
| Display Jaeger search page inside a portal | `iframe` + `uiEmbed=v0` | Reuses Jaeger's UI and interactive experience. |
| Display trace detail page by trace ID | `iframe` route `/trace/{trace-id}` + `uiEmbed=v0` | Opens the exact trace without manual re-entry. |
| Fetch spans, attributes, and timestamps for custom reports | Query API v3 | Structured data suited for machine-to-machine integration. |
| Build custom latency/error dashboards | Metrics backend or supported API | Do not scrape or parse UI HTML for metrics. |
| Control state inside the iframe | Only when an explicit integration contract exists | Same-origin policy blocks cross-origin DOM access. |

Embedded mode is meant for displaying UI. It is not a substitute for an API and must not be used as an inter-application data exchange protocol.

## Implementation Checklist

- [ ] Confirmed the Jaeger UI version supports `uiEmbed=v0`.
- [ ] Tested search and trace URLs directly in a separate tab before embedding.
- [ ] Used a public URL/proxy path reachable by browsers.
- [ ] URLs are constructed from a trusted base URL; trace IDs and query parameters are validated/encoded.
- [ ] Iframe includes `title`, adequate dimensions, and a standalone-tab fallback link.
- [ ] Host CSP allows the exact Jaeger origin via `frame-src`.
- [ ] Jaeger/reverse proxy allows the exact host via `frame-ancestors`.
- [ ] `X-Frame-Options` does not conflict with the intended embedding policy.
- [ ] Authentication works inside the iframe; no tokens embedded in URLs.
- [ ] Cookie `Secure`/`SameSite` settings and SSO flows tested in target browsers.
- [ ] Authorization still scopes services, tenants, and environments.
- [ ] Reverse proxy forwards all UI assets and API paths completely.
- [ ] No assumption that CORS allows iframes or cross-origin DOM access.
- [ ] No reliance on internal Jaeger UI DOM structure or internal UI endpoints.
- [ ] Trace IDs and sensitive URLs are not leaked via referrers, analytics, or out-of-scope logs.

## Key Takeaways

To embed Jaeger's search or trace page, build the UI URL with the proper route, append `uiEmbed=v0`, and place the URL in an `iframe`. The Search page works well for opening with pre-selected service/lookback; the `/trace/{trace-id}` route works when the application already has a trace ID. Use `URL` and `URLSearchParams`, validate trace IDs, and allowlist Jaeger hosts from trusted configuration.

Embedded mode is purely a UI presentation mode. It does not bypass authentication, grant new permissions, or expose a stable JavaScript API to the host. Verify `frame-src`, `frame-ancestors`, `X-Frame-Options`, cookies/`SameSite`, SSO, and reverse proxy behavior. If browser or authentication policies forbid iframes, offer a link to open Jaeger in a separate tab. When structured data is needed, use the Query API instead of scraping the DOM or relying on internal UI endpoints.

## References

- [Jaeger v2.23 – UI Features](https://www.jaegertracing.io/docs/2.23/features/): UI features and usage of the Jaeger interface.
- [Jaeger v2.23 – APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/): Query API v3 for machine-to-machine integration.
- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): configuring Jaeger Query and deploying behind a proxy.
- [MDN – iframe element](https://developer.mozilla.org/en-US/docs/Web/HTML/Element/iframe): `iframe` attributes, `loading`, `title`, and `sandbox`.
- [MDN – Content Security Policy: frame-src](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-src): controlling iframe sources on the host page.
- [MDN – Content Security Policy: frame-ancestors](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors): controlling which origins may embed a page.
- [MDN – Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): access restrictions between host and cross-origin iframes.
- [MDN – URLSearchParams](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams): safely building query strings.
