# Cross-Origin-Resource-Policy — Controlling How Other Websites Load Resources

> **Chapter:** Security headers  
> **Objective:** Understand Cross-Origin-Resource-Policy (CORP), how browsers enforce this header for cross-origin resource requests in `no-cors` mode; distinguish `same-origin`, `same-site`, and `cross-origin`; choose among `same-origin`, `same-site`, and `cross-origin`; coordinate CORP with CORS and COEP; deploy per resource type and verify with DevTools.

## 1. What problem does CORP solve?

A website can load resources from another website without JavaScript being allowed to read the response contents. For instance, a page can display images from a CDN, include a classic script, or load certain assets in `no-cors` mode. Browsers generally permit these requests while keeping the response unreadable directly by cross-origin scripts.

Even so, this can pose a risk. An external website may attempt to embed or load resources from your application in a cross-origin context. Whether the resource succeeds in loading or being used can sometimes leak signals about login state, private content, or data existence. Inference techniques based on resource loading behavior are commonly grouped under cross-site leaks (XS-Leaks).

**Cross-Origin-Resource-Policy (CORP)** is a response header allowing a server to state explicitly which sites/origins are permitted to use the resource in `no-cors` requests subject to CORP checks.

Example:

```http
Cross-Origin-Resource-Policy: same-origin
```

With this policy, the browser blocks another origin from using the response in a `no-cors` context that does not satisfy the `same-origin` condition. This is a browser-enforced protection layer driven by a directive from the server owning the resource.

CORP is not a server-side authentication or authorization mechanism. Nor does it replace CORS, CSP, frame protection, CSRF protection, or resource access control checks.

## 2. CORP is a response header on the resource

CORP is sent in the response containing the resource to be protected:

```http
HTTP/1.1 200 OK
Content-Type: image/png
Cross-Origin-Resource-Policy: same-origin
```

Examples of resources where it may apply:

- Private images or avatars intended only for use inside the application.
- Scripts, stylesheets, or static data meant strictly for the application's site.
- Certain JSON responses or internal resources loaded via `no-cors`.
- Resources used in pages requiring cross-origin isolation.

CORP is a policy on the **resource response**, not an allowlist placed on the embedding page. The server returning the resource decides whether it may be used by cross-origin requests under CORP values.

The header does not mean every cross-origin request is blocked. You must consider the request mode and how the browser consumes the response. CORP is primarily checked on `no-cors` requests; CORS-mode requests rely on CORS checks.

## 3. The three CORP values

CORP has three primary values:

| Value | Meaning |
| --- | --- |
| `same-origin` | Allows the resource to be used only in same-origin contexts |
| `same-site` | Allows same-site, even across different origins; blocks different sites |
| `cross-origin` | Allows the resource to be used in cross-origin contexts |

Examples:

```http
Cross-Origin-Resource-Policy: same-origin
```

```http
Cross-Origin-Resource-Policy: same-site
```

```http
Cross-Origin-Resource-Policy: cross-origin
```

If a response lacks a CORP header, the browser has no explicit CORP directive restricting the resource. Behavior still depends on other mechanisms such as CORS, CSP, COEP, MIME checking, and browser policies.

There is no CORP value accepting an arbitrary hostname list. If you need to allow JavaScript from specific origins to read a response, use CORS with an appropriate allowlist. If you need to allow a specific set of partners to embed a resource via `no-cors`, CORP cannot express that allowlist; you must redesign how it is loaded, use CORS, or distribute the resource via an appropriate origin.

## 4. Same-origin, same-site, and cross-origin

To choose CORP properly, distinguish an origin from a site.

The **Origin** of an HTTP(S) URL consists of scheme, host, and port:

```text
https://app.example.com:443
scheme = https
host   = app.example.com
port   = 443 (default port)
```

A **Site** in cookie and modern browser mechanisms typically refers to a schemeful site: scheme plus registrable domain (usually determined via the Public Suffix List). Port is not part of a site.

Examples:

| URL A | URL B | Same origin? | Same schemeful site? |
| --- | --- | --- | --- |
| `https://app.example.com` | `https://app.example.com:443` | Yes | Yes |
| `https://app.example.com` | `https://static.example.com` | No | Yes |
| `https://app.example.com` | `http://static.example.com` | No | No |
| `https://app.example.com` | `https://example.net` | No | No |
| `https://app.example.com:8443` | `https://app.example.com` | No | Yes |

Therefore, CORP `same-site` is broader than `same-origin`. It can allow a different-origin subdomain within the same site to load the resource via `no-cors`.

Do not equate "same-site" with "same trust level." A sibling subdomain might be managed by another team, another tenant, or a user-upload system. If subdomains do not share a trust boundary, `same-site` may be broader than security requirements allow.

## 5. CORP applies to no-cors request mode

Browsers have multiple ways to fetch resources. In `no-cors` request mode, a page can request cross-origin resources, but JavaScript is normally prevented from reading the response body like a standard CORS response.

Examples:

- Images loaded via `<img src>` default to `no-cors` mode.
- Classic scripts without a `crossorigin` attribute are typically loaded via `no-cors`.
- Some stylesheets and other embedded assets may use `no-cors` depending on the request type.
- `fetch` with `mode: "no-cors"` returns an opaque response with restricted methods/headers.

CORP lets the server proactively restrict which responses can be consumed via these `no-cors` requests.

Example of an image restricted to the same origin:

```http
HTTP/1.1 200 OK
Content-Type: image/png
Cross-Origin-Resource-Policy: same-origin
```

If a cross-origin page attempts to load the image in a `no-cors` context, the browser can block the response per CORP. The network request itself may still have been sent to the server; CORP is not a firewall and does not guarantee requests never reach the endpoint.

### CORP is not a rule for all navigation types

CORP primarily governs using responses in `no-cors` requests within its scope. It is not a header to block embedding documents in iframes and does not replace navigation or framing policies. For clickjacking, use CSP `frame-ancestors`; for allowing cross-origin JavaScript to read responses, use CORS.

## 6. Distinguishing CORP from CORS

The two names look similar, yet they solve different problems:

| Mechanism | Primary question | How it works |
| --- | --- | --- |
| **CORS** | May JavaScript from another origin read the response? | Server returns `Access-Control-Allow-Origin` and matching CORS headers; browser performs CORS check |
| **CORP** | May the resource be used in a cross-origin `no-cors` request? | Server declares `same-origin`, `same-site`, or `cross-origin`; browser enforces CORP check |

Example CORS response for a specific application:

```http
Access-Control-Allow-Origin: https://dashboard.partner.example
Vary: Origin
```

Example CORP response:

```http
Cross-Origin-Resource-Policy: same-site
```

A request using CORS mode must satisfy the CORS policy. CORP does not grant JavaScript permission to read responses and does not replace `Access-Control-Allow-Origin`.

Conversely, CORS is not a blanket directive for all `no-cors` embedding. An image loaded via `no-cors` does not become readable by JavaScript simply because the server sets CORP `cross-origin`.

### Example with fetch

`fetch` uses CORS mode by default:

```js
const response = await fetch("https://api.example.net/data");
const data = await response.json();
```

For JavaScript to read a cross-origin response, the server must allow the origin via CORS. Adding CORP `cross-origin` alone is not sufficient.

Conversely:

```js
const response = await fetch("https://cdn.example.net/image.png", {
  mode: "no-cors",
});

console.log(response.type); // "opaque" when no-cors succeeds
```

An opaque response does not allow JavaScript to read its body, status, or headers normally. CORP can determine whether that `no-cors` response is allowed to be used or is blocked by the resource's policy.

## 7. CORP and COEP: creating a cross-origin isolated environment

Cross-Origin-Embedder-Policy (COEP) is placed on a document wanting to restrict how cross-origin resources are embedded. A common configuration:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

With COEP `require-corp`, cross-origin resources need appropriate opt-in:

- Resources loaded in CORS mode must pass CORS checks.
- Resources loaded in `no-cors` mode need a CORP header permitting them in that context.

For example, a CDN asset that JavaScript does not need to read directly but must be embeddable via `no-cors` can return:

```http
Cross-Origin-Resource-Policy: cross-origin
```

This lets the resource opt in to cross-origin `no-cors` use where appropriate. If the resource is intended only for the same site, pick `same-site`; if only for the same origin, pick `same-origin`.

COEP `credentialless` is another mode: the browser can load certain `no-cors` cross-origin resources without sending credentials, per supported browser rules, without requiring the same CORP opt-in as `require-corp`. Check browser support and impacts on cookies/HTTP authentication before choosing it.

### Checking cross-origin isolation

After configuring COOP/COEP and fixing dependent resources, check in Console:

```js
console.log(window.crossOriginIsolated);
```

A value of `true` indicates the document is cross-origin isolated according to the browser. CORP is only one piece of the picture; COOP, COEP, and all related conditions are required.

## 8. Choosing CORP by resource type

Do not set the same CORP value for every response when resources have different sharing requirements.

| Resource | Policy to consider | Rationale |
| --- | --- | --- |
| API responses with private data, used only in-app | `same-origin` | Prevents embedding responses via `no-cors` from other sites |
| Internal images used only across same-site subdomains | `same-site` | Allows sibling apps/CDNs on the same site to consume them |
| Public fonts or images embedded by many websites | `cross-origin` or CORS depending on load mode | Enables public distribution as needed |
| CDN scripts loaded `no-cors` by many sites | `cross-origin` if genuinely public | Explicit opt-in for cross-origin embedding |
| Assets meant strictly for the same origin | `same-origin` | Restricts cross-origin `no-cors` requests |
| Partner widgets needing JS data access | Appropriate CORS, not just CORP | JavaScript needs to read responses in CORS mode |

Values in this table are starting points. Inspect actual request modes, `crossorigin` attributes, embedding document COEP, and product requirements.

## 9. Example: protecting API responses and internal assets

Suppose an application returns an internal response:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: private, no-store
Cross-Origin-Resource-Policy: same-origin
X-Content-Type-Options: nosniff
```

CORP `same-origin` makes the browser reject attempts by cross-origin pages to use the response in `no-cors` requests subject to checks. `Cache-Control` reduces unintended caching of sensitive responses; `nosniff` helps prevent MIME sniffing in applicable contexts.

However, the API must still:

- Authenticate sessions/tokens.
- Enforce per-resource authorization checks.
- Never return private data to unauthorized callers.
- Use CSRF protection for cookie-authenticated state-changing operations.
- Configure CORS accurately if legitimate cross-origin clients exist.

CORP does not make an endpoint private. Non-browser clients can still send HTTP requests directly; the server itself must protect data.

## 10. Example: public assets from a CDN

A public image meant to be embedded by many sites can return:

```http
HTTP/1.1 200 OK
Content-Type: image/avif
Cache-Control: public, max-age=86400
Cross-Origin-Resource-Policy: cross-origin
```

`cross-origin` indicates the server allows the resource to be used in cross-origin `no-cors` contexts. It does not make the response readable by cross-origin JavaScript; if a client needs to read bytes via Fetch/CORS, the CDN must configure appropriate CORS headers.

Do not set `cross-origin` on every resource out of habit. Public assets and private data have different threat models. Choose headers based on who needs to embed the asset, whether responses must be readable, and whether responses contain session-scoped data.

## 11. Example: same-site-only resources

An application has:

- `https://app.example.com`: main UI.
- `https://static.example.com`: static assets.
- `https://uploads.example.com`: user-uploaded content.

If images on `static` are only used by same-site subdomains, consider:

```http
Cross-Origin-Resource-Policy: same-site
```

However, same-site does not mean the same trust boundary. If `uploads` holds user-controlled content and a same-site app can embed those resources, evaluate that risk separately. You may need separate origins, `same-origin` policies, restrictive CORS, or alternative content delivery approaches.

Do not use `same-site` as a substitute for verifying trust relationships between subdomains. CORP only looks at the site/origin observed by the browser; it does not know which team owns a subdomain.

## 12. CORP is not frame protection

A common misconception is setting:

```http
Cross-Origin-Resource-Policy: same-origin
```

on an HTML document and assuming other websites cannot embed that page in an iframe. CORP is not an anti-framing mechanism for document navigation.

To control who may embed a page:

```http
Content-Security-Policy: frame-ancestors 'none'
```

Or use `X-Frame-Options` for legacy compatibility where appropriate:

```http
X-Frame-Options: DENY
```

Distinguish them:

| Mechanism | Protects |
| --- | --- |
| CORP | Using a resource in cross-origin `no-cors` requests |
| CORS | Cross-origin JavaScript reading responses |
| CSP `frame-ancestors` | Who is allowed to embed the current document |
| CSP `frame-src` | Where the current document may load frames from |
| `X-Frame-Options` | Legacy framing control layer |

Choose the right mechanism for the request type and protection goal.

## 13. CORP does not stop requests from reaching the server

CORP is checked by the browser when a response is used in the relevant context. It is not a network firewall and does not guarantee requests are never sent.

Consequences:

- The server can still receive requests and log them.
- Endpoints still need authorization and rate limiting.
- CORP does not stop requests from altering server state if an endpoint is poorly designed.
- CORP does not replace CSRF tokens, `SameSite` cookies, or `Origin` checks.
- Non-browser clients are not bound by browser CORP enforcement.

Never rely on CORP as the sole measure to keep response data secret. For sensitive data, the server must return it only to authenticated and authorized callers.

## 14. CORP, XS-Leaks, and protection limits

Some XS-Leak attacks do not directly read cross-origin responses, instead inferring information via side channels, such as:

- Whether a resource loads successfully or is blocked.
- Whether size or load time varies with login state.
- Cache or error behavior varying with content.
- An element having different dimensions depending on the response.

CORP helps restrict certain ways external websites consume responses in `no-cors` contexts. However, it does not eliminate all side channels:

- Requests may still be sent.
- Timing, cache, navigation, and other browser behaviors can still yield signals.
- CORS-enabled resources have their own controls.
- A same-site but cross-origin host can still be permitted if the policy is `same-site`.
- Data already public or embedded under a broad policy can still be observed through other means.

Combine CORP with cache policies, uniform unauthorized responses, authorization, COEP, and sound endpoint design.

## 15. CORP and user-uploaded resources

User-uploaded content generally carries lower trust than application code. Serving images, HTML, or files from the same origin as the app can allow resources to be embedded in unexpected contexts.

Design practices:

- Store uploaded content on a dedicated origin without application cookies.
- Serve accurate `Content-Type` headers and consider `Content-Disposition`.
- Use `X-Content-Type-Options: nosniff`.
- Choose CORP `same-origin` or `same-site` based on actual embedding needs.
- Never allow uploaded content to execute scripts inside the application origin.
- Use appropriate CSP and `sandbox` if user-generated HTML must be rendered.

CORP does not replace origin isolation. If uploaded files can contain HTML/SVG or active content, origin separation is usually the more critical control.

## 16. Configuring CORP on the server

### Node.js/Express

Example of an internal asset route:

```js
app.get("/private-assets/:name", requireUser, (req, res) => {
  // Check resource access permissions before sending the file.
  const asset = findAuthorizedAsset(req.user, req.params.name);
  if (!asset) {
    return res.sendStatus(404);
  }

  res.setHeader("Cross-Origin-Resource-Policy", "same-origin");
  res.setHeader("X-Content-Type-Options", "nosniff");
  res.setHeader("Cache-Control", "private, no-store");
  res.type(asset.contentType);
  res.send(asset.bytes);
});
```

This is a structural example; authorization and storage must be implemented properly for your app. Never use raw request filenames as direct filesystem paths.

### Nginx

Example applying CORP to a location:

```nginx
location /private-assets/ {
    add_header Cross-Origin-Resource-Policy "same-origin" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header Cache-Control "private, no-store" always;
}
```

Check `add_header` inheritance rules and upstream configurations. Ensure the header appears on actual responses, including error responses if required by policy.

### CDN/object storage

If resources are served directly from a CDN or object storage, the header must be configured in object metadata, response header policies, or edge rules. Changes at the origin app have no effect if browsers receive responses directly from a CDN lacking CORP.

Remember cache invalidation when changing policies; CDNs may continue serving stale responses until TTL expires or caches are purged.

## 17. Combining CORP with the crossorigin attribute

The `crossorigin` attribute on HTML elements affects request mode and credentials mode for certain resource types.

Example:

```html
<!-- Default is typically no-CORS for images. -->
<img src="https://cdn.example.net/photo.png" alt="Photo">

<!-- Requests CORS mode. -->
<img
  src="https://cdn.example.net/photo.png"
  crossorigin="anonymous"
  alt="CORS Photo"
>
```

For CORS requests, the resource server must return appropriate CORS headers. CORP does not replace CORS checks.

Points to remember:

- Classic scripts can load in `no-cors` mode without a `crossorigin` attribute; module scripts use CORS mode.
- Cross-origin fonts typically require CORS.
- `no-cors` images can render, yet taint `<canvas>`; proper CORS allows canvas usage under conditions.
- Adding `crossorigin="anonymous"` does not grant access by itself; the server must still return matching ACAO headers.

When an asset suddenly breaks after enabling COEP/CORP, inspect the request mode and `crossorigin` attribute before broadly relaxing headers.

## 18. Rolling out CORP without breaking the application

Applying CORP `same-origin` to every resource can break legitimate integrations like CDNs, shared images, fonts, scripts, or widgets.

Rollout path:

1. **Inventory resources:** identify which assets load cross-origin, their request modes, embedding origins/sites, and whether JavaScript needs to read responses.
2. **Classify data:** public, internal same-site, private same-origin, or user uploads.
3. **Select policies:** use `same-origin` for internal assets; `same-site` only when sibling subdomains share a trust boundary; `cross-origin` only when resources must be public.
4. **Check CORS:** for CORS-mode requests, configure ACAO and credentials properly instead of relying on CORP.
5. **Check COEP:** if documents use `require-corp`, verify every cross-origin resource opts in with CORP or CORS.
6. **Staging/canary:** test core workflows, target browsers, and CDN assets.
7. **Observe:** inspect Console, Network, script/font/image load errors, and `crossOriginIsolated` status.
8. **Enforce:** release policies per response type and monitor caches/CDNs after deployment.

Never set CORP `cross-origin` on private resources merely to fix a COEP error. Verify whether the resource genuinely needs cross-origin sharing.

## 19. Testing CORP with DevTools

Practice across two lab origins you control, such as `https://app.example.test` and `https://cdn.example.test`. Do not use private data or third-party endpoints.

### Step 1 — Create a test resource

Serve a public image or small text file from the CDN origin. Start without CORP to observe default behavior.

### Step 2 — Add same-origin

Return response:

```http
Cross-Origin-Resource-Policy: same-origin
```

Load the resource via `no-cors` from a cross-origin page. Observe the browser blocking usage of the response and record the related Console error.

### Step 3 — Test same-site

Use two HTTPS subdomains sharing a registrable domain in the lab. Set CORP `same-site`, confirm the resource works in a same-site cross-origin `no-cors` context; test from another site to verify it is blocked.

### Step 4 — Test cross-origin

Switch to CORP `cross-origin`. Verify the resource works in cross-origin `no-cors` contexts. Then test `fetch` in CORS mode to confirm JavaScript still needs CORS headers to read the response.

### Step 5 — Combine with COEP

Enable COEP `require-corp` on the lab document. Check which cross-origin assets are blocked due to missing CORP/CORS. Add proper opt-in per resource and observe the change.

### Step 6 — Inspect live requests

In Network, inspect:

- Request mode and initiator if displayed by DevTools.
- CORP response header.
- CORS response headers if request mode is CORS.
- Console message explaining why the resource was blocked.
- COEP header on the embedding document.

Do not draw conclusions solely from an image failing to render; check the request, response, and policies on both sides.

## 20. Troubleshooting common issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Cross-origin image fails to render | CORP `same-origin`/`same-site` disallows embedding site | Choose policy matching real sharing requirements |
| CDN script blocked after enabling COEP | `no-cors` script lacks proper CORP opt-in | Add CORP if genuinely public or switch to proper CORS |
| CORS-mode fetch still fails despite CORP `cross-origin` | Missing or incorrect `Access-Control-Allow-Origin` | Configure CORS allowlist on the resource server |
| Same-site resource still blocked | Different schemeful sites or cross-site request | Verify scheme, registrable domain, and response policy |
| Same-site resource loads despite different origin | CORP `same-site` permits by site | Use `same-origin` if stricter boundary is needed |
| Resource loads but JS cannot read body | `no-cors` request returns opaque response | Use CORS mode and ACAO if reading is required |
| Iframe can still embed page | CORP is not a framing policy | Use CSP `frame-ancestors`/`X-Frame-Options` |
| Server still receives requests despite browser block | CORP governs response usage, not firewalling | Protect endpoint with authentication, authorization, and rate limiting |
| Old header persists after deploy | CDN/browser caches response | Purge or wait for TTL; check final response |
| COEP breaks third-party fonts/images | Missing CORS/CORP opt-in or unexpected request mode | Audit each resource and how it is loaded |

## 21. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "CORP lets cross-origin JavaScript read responses." | That is CORS's job; CORP does not grant response read access. |
| "CORP `same-site` means same origin." | Same-site can encompass multiple subdomains and different ports. |
| "CORP blocks all cross-origin requests before they are sent." | Requests can still reach the server; CORP controls how browsers use responses in relevant contexts. |
| "CORP stops iframes from embedding pages." | Use CSP `frame-ancestors` or `X-Frame-Options` for framing. |
| "`cross-origin` means responses can be read with `fetch`." | `no-cors` still returns opaque responses; reading requires CORS. |
| "Setting `same-origin` on everything is safe." | It can break CDNs, fonts, images, and legitimate integrations; policies must fit resource types. |
| "`same-site` is always trustworthy." | Sibling subdomains may belong to separate trust boundaries or tenants. |
| "COEP `require-corp` only needs enabling on the document." | Cross-origin resources must opt in via appropriate CORP or CORS. |
| "CORP replaces authentication." | Non-browser clients are not bound by CORP; servers must still verify permissions. |

## 22. CORP deployment checklist

- Identify which resources load via `no-cors` and which sites/origins must consume them.
- Choose `same-origin` for same-origin-only resources; `same-site` only when sibling subdomains share a trust boundary; `cross-origin` for assets needing public embedding.
- Never treat CORP as an arbitrary origin allowlist; use CORS when JavaScript from specific origins must read responses.
- Inspect request modes, `crossorigin` attributes, and resource types.
- When enabling COEP `require-corp`, verify `no-cors` resources have matching CORP and CORS resources have proper ACAO.
- Never use CORP in place of `frame-ancestors`, XFO, CSRF, or authorization.
- Protect endpoints independently with authentication, authorization, cache policies, and rate limiting.
- Carefully evaluate sibling subdomains, user uploads, and multi-tenant resources before selecting `same-site`.
- Verify CDNs/object storage/reverse proxies so the header is present on final responses.
- Test target browsers, Console, Network, cache hits, and `crossOriginIsolated`.
- Monitor resource errors post-rollout; do not over-broaden policies just to silence errors.

## 23. Self-check questions

1. Which side sends the CORP response header: the embedding page or the loaded resource?
2. Which request mode is primarily checked by CORP?
3. How do `same-origin`, `same-site`, and `cross-origin` differ?
4. Why can two HTTPS subdomains be same-site yet cross-origin?
5. Why does CORP `cross-origin` not let JavaScript read a response?
6. When is CORS needed instead of CORP?
7. What does COEP `require-corp` require from cross-origin resources?
8. Why does CORP not prevent iframe navigation or clickjacking?
9. Why does CORP not replace authentication and authorization?
10. When a resource is blocked, which headers and request details should be inspected in DevTools?

**Key takeaway:** CORP allows a resource's server to restrict browser usage of responses in cross-origin `no-cors` requests. Choose `same-origin` for tight boundaries, `same-site` when subdomains genuinely share a trust level, and `cross-origin` for assets requiring public sharing. CORP does not grant CORS read rights, does not block all network requests, does not replace frame protection, and does not replace authorization. When using COEP `require-corp`, inspect every cross-origin asset, request mode, and response header in real browsers.
