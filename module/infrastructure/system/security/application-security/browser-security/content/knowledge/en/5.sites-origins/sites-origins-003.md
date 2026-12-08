# Cross-Site: Boundaries Between Sites in Browser Security

## 1. What Is Cross-Site and Why Does It Matter?

In web security, two URLs are called **cross-site** when they belong to **two different sites** according to the calculation used by the browser and relevant policy. For modern HTTP(S), the common comparison is **schemeful same-site**: a site is identified by its **scheme** and **registrable domain** (commonly denoted eTLD+1). When no registrable domain exists, such as certain IP addresses or `localhost`, the determination uses specific host-based rules.

Examples:

- `https://shop.example.com` and `https://news.example.org`: **cross-site**, because their registrable domains differ.
- `https://shop.example.com` and `https://api.example.com`: **same-site**, yet **cross-origin**, because their hosts differ.
- `http://shop.example.com` and `https://shop.example.com`: **cross-site** under **schemeful** same-site, even though the hostname is identical.
- `https://shop.example.com:443` and `https://shop.example.com:8443`: **same-site**, yet **cross-origin** due to different ports.

Cross-site classification affects many security decisions: whether the browser sends **SameSite cookies**, whether the server should block sensitive requests based on **Fetch Metadata**, which policies govern embedded resources, and how an application might become vulnerable to **CSRF** or **clickjacking**.

This lesson belongs to the **Sites and Origins** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. To analyze security boundaries across the browser, origins, cookies, and web applications, we will connect the cross-site concept to the **Same-Origin Policy (SOP)**, **CORS**, **Site Isolation**, and practical defenses against **XSS, CSRF, and clickjacking** using CSP, Trusted Types, and security headers.

### Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **same-origin**, **cross-origin**, **same-site**, and **cross-site** across URL pairs.
2. Explain **schemeful site**, registrable domain, the role of the **Public Suffix List**, ports, and localhost/IP cases.
3. Predict the effects of **SameSite=Strict/Lax/None** on cross-site requests, including forms, iframes, fetch, and navigations.
4. Understand why SameSite cookies and CORS do not replace CSRF checks, as well as why same-site does not mean trustworthy.
5. Use `Sec-Fetch-Site`, `Origin`, `Referer`, and security headers in the proper context.
6. Observe actual behavior in DevTools through a local experiment.

## 2. Boundaries That Must Be Distinguished

### 2.1. Origin: Scheme + Host + Port

For standard HTTP(S) URLs, **origin** is based on the tuple:

```text
scheme + host + port

https://shop.example.com:443
  │          │           │
scheme      host       default port
```

Two origins match only when scheme, host, and port match after URL normalization. Default ports are typically omitted from the serialized form, so `https://shop.example.com` and `https://shop.example.com:443` are the same origin.

The **Same-Origin Policy** controls script access to the DOM, data, and many resource types across origins. Consequently, differing only by subdomain or port can still be **cross-origin**.

### 2.2. Site: Scheme + Registrable Domain

A **registrable domain** is typically one label immediately before a public suffix, determined with the help of the **Public Suffix List (PSL)**:

```text
https://checkout.shop.example.co.uk:8443/complete
  │               └─────┬───────┘
scheme          registrable domain:
                example.co.uk

Schemeful site: https + example.co.uk
Ignores subdomain "checkout.shop", port 8443, or path.
```

**You cannot obtain eTLD+1 by always slicing the last two labels**. For `example.co.uk`, `co.uk` is a public suffix, so the registrable domain is `example.co.uk`. Some multi-tenant hosting platforms use entries in the PSL, such as `github.io`; in that case, separate tenants can be treated as different sites even though both end in `github.io`.

For schemeful same-site, **the scheme is also part of the site**. Thus HTTP and HTTPS are different sites. **Port is not part of the site comparison key**, even though it is part of the origin.

> **Terminology caution:** Older documentation may use a schemeless same-site concept. When reading cookie policies or modern references, verify whether the mechanism uses **schemeful site**; do not assume every component of every browser uses the exact same algorithm.

### 2.3. Origin and Site Are Not Process Boundaries

Site Isolation in some browsers may split renderer processes by site, but **a site is not synonymous with an OS process**. Two documents being cross-site does not guarantee every browser version puts each document in its own process; two documents being same-site does not make them same-origin either.

```mermaid
flowchart TD
    U["Two HTTP(S) URLs"] --> S{"Is the schemeful site the same?"}
    S -- "Yes" --> SS["Same-site"]
    S -- "No" --> CS["Cross-site"]
    SS --> O{"Are scheme, host, and port the same?"}
    O -- "Yes" --> SO["Same-origin"]
    O -- "No" --> CO["Cross-origin yet same-site"]
    CS --> CC["Always cross-origin for standard HTTP(S)"]
```

**Key relationship:** For normal HTTP(S) URLs, **same-origin implies same-site**, whereas **same-site does not imply same-origin**.

## 3. Classifying Cross-Site by Example

Taking `https://app.example.com:443` as the reference URL:

| Compared URL | Same-origin? | Same-site? | Explanation |
|---|---|---|---|
| `https://app.example.com/dashboard` | Yes | Yes | Only the path differs |
| `https://APP.example.com:443` | Yes | Yes | Host is normalized to lowercase; default HTTPS port |
| `https://app.example.com:8443` | No | Yes | Different port |
| `https://api.example.com` | No | Yes | Different subdomain, same registrable domain and scheme |
| `http://app.example.com` | No | No | Different scheme under schemeful same-site |
| `https://app.example.org` | No | No | Different registrable domain |
| `https://example.com` | No | Yes | Same site `https + example.com` |
| `https://evil-example.com` | No | No | Similar string does not mean matching registrable domain |
| `https://example.com.attacker.test` | No | No | Actual host belongs to a different domain |

Other pairs worth noting:

| URL pair | Notable classification |
|---|---|
| `https://a.example.co.uk` / `https://b.example.co.uk` | Same-site, cross-origin, if `example.co.uk` is the registrable domain |
| `https://alice.github.io` / `https://bob.github.io` | Cross-site when the PSL treats `github.io` as a public suffix |
| `http://localhost:3000` / `http://localhost:4000` | Same-site yet cross-origin due to different ports |
| `http://localhost:3000` / `http://127.0.0.1:3000` | Different site and origin because the hosts differ |
| `https://127.0.0.1` / `http://127.0.0.1` | Cross-site under schemeful same-site |
| `https://a.example.com` / `https://b.example.com:9443` | Same-site yet cross-origin |
| `https://example.com` / `https://example.net` | Cross-site |

For IP hosts, localhost, internal URLs, `file:`, `data:`, or opaque origins, avoid blindly applying the eTLD+1 formula by guesswork. Those environments have dedicated rules that may vary by the policy under evaluation.

### 3.1. Same-Site Does Not Mean Trustworthy

`https://users.example.com` and `https://bank.example.com` may be same-site. However, if `users.example.com` allows individuals to upload their own HTML or JS, a malicious user can control a **same-site origin**.

Consequences:

- SOP still isolates the DOM between the two origins.
- **SameSite cookies** may still be sent when a document on one subdomain requests resources from another subdomain, depending on cookie host/domain and request conditions.
- A `Sec-Fetch-Site: same-site` check **does not guarantee** the sender is trustworthy, especially when subdomain takeover, multi-tenant hosting, or low-trust applications exist.

**Recommendation:** When sub-applications do not share the same trust boundary, authorize per origin, use host-only cookies appropriately, and enforce CSRF tokens and server-side checks. Do not implicitly grant high privileges to every subdomain in an organization.

## 4. What Is a Cross-Site Request?

A **cross-site** request occurs when the site relationship between the initiating context and the request target is classified as cross-site by the relevant policy. For example, a user is on `https://blog.other.test` and that page initiates a request to `https://bank.example`.

Actions that can generate cross-site requests include:

- Top-level navigations via links or `window.location`.
- Submitting HTML forms (`GET` or `POST`).
- Loading images, scripts, CSS, iframes, or other embedded resources.
- Sending `fetch`/XHR requests to an API on another site.
- Following redirects across different domains.

A request being sent does **not** mean the initiating source's JavaScript can read the response. Those are two separate questions: **can the request be sent / carry cookies**, and **can the response be read by scripts**.

### 4.1. Diagram of a Cross-Site Request

```mermaid
sequenceDiagram
    participant U as User
    participant A as blog.other.test
    participant B as bank.example
    U->>A: Opens page
    A->>B: Form POST /transfer (cross-site)
    Note over B: Which cookies are sent?<br/>SameSite + cookie policy
    Note over B: Is the request valid?<br/>Auth + CSRF token + Origin/Fetch Metadata
    B-->>A: HTTP response
    Note over A: Response read permission<br/>SOP/CORS
```

If the `bank.example` server relies solely on the presence of a cookie to accept a funds transfer, the cross-site page can become a vector for **CSRF**. CORS is not the primary defense here because a form can send a request even when JavaScript cannot read the response.

### 4.2. Site for Cookies Depends on Embedding Context

For cookies, the same-site calculation is not always a simple comparison of two bare URLs. A document's **site for cookies** can depend on the top-level site and the chain of ancestor iframes.

Example:

```text
Top-level: https://shop.example
└── iframe: https://ads.other.test
    └── iframe/request: https://shop.example
```

Although the final target request has the same site URL as the top-level page, an intermediate script/frame from another site can cause the SameSite cookie evaluation context to be treated as **cross-site**. Redirects and certain request types also have special rules. Therefore, when verifying cookies, observe the **navigation sequence, initiating frame, and actual request** rather than just looking at a pair of hostnames.

## 5. SameSite Cookies and Cross-Site Behavior

The cookie `SameSite` attribute helps browsers restrict cookie attachment when requests occur in a cross-site context. It is an important CSRF mitigation layer, but not a complete defense.

### 5.1. Three Common Modes

| Cookie | Same-site request | Cross-site iframe / subresource / fetch | Cross-site top-level navigation |
|---|---|---|---|
| `SameSite=Strict` | May be sent if other cookie attributes match | Usually not sent | Not sent in normal cross-site navigations |
| `SameSite=Lax` | May be sent | Usually not sent | Sent for top-level navigations using **safe methods**, typically GET |
| `SameSite=None; Secure` | May be sent | May be sent if browser cookie policy allows | May be sent if other conditions are met |

Table notes:

- **SameSite is only one condition**: the cookie must also match host/Domain, Path, Secure, expiration, storage partitioning, and browser restrictions.
- `SameSite=None` in modern browsers must be paired with `Secure`; `Secure` cookies are normally sent only over HTTPS, with local-development exceptions that may vary by browser.
- `SameSite=Lax` allows cookies on certain **cross-site top-level navigations** using safe methods like GET. Hence, using GET endpoints to modify state is a risky design.
- When `SameSite` is **omitted**, many browsers apply Lax-like default behavior. Some have a short-lived exception for newly created cookies that may allow certain top-level POST requests. Do not rely on defaults or timing rules in place of CSRF protection.
- Third-party cookie blocking and cookie partitioning mechanisms can still prevent `SameSite=None` cookies from being sent in cross-site contexts.

### 5.2. Set-Cookie Examples

Session cookie prioritizing same-site defense:

```http
Set-Cookie: __Host-session=abc123; Path=/; Secure; HttpOnly; SameSite=Lax
```

Here `__Host-` is a prefix requiring constraints such as `Secure`, `Path=/`, and **no** `Domain` in supporting browsers; this binds the cookie to the setting host and reduces the risk of a sibling subdomain overwriting it. `HttpOnly` prevents JavaScript from reading the cookie directly, but does not stop legitimate requests from automatically attaching the cookie.

Where stricter protection on cross-site navigations is desired, consider:

```http
Set-Cookie: __Host-session=abc123; Path=/; Secure; HttpOnly; SameSite=Strict
```

A legitimate cross-site embedded service sometimes requires:

```http
Set-Cookie: partner_session=abc123; Path=/; Secure; HttpOnly; SameSite=None
```

Configuring `None` makes the cookie more likely to appear in third-party contexts if the browser permits it, so CSRF protection and access controls must be especially clear. No single configuration fits every application; you must test login, SSO, payment, iframe, and inbound external navigation flows.

### 5.3. Host-Only Cookies, Domain, and Port

Suppose a cookie is set by `https://app.example.com`:

- Without `Domain`: **host-only**, normally applies only to `app.example.com`, not automatically sent to `api.example.com`.
- With `Domain=example.com`: the cookie may apply to subdomains under `example.com` when conditions are met and not rejected by the browser.
- **Port is not a cookie scope boundary** like it is for origins. A cookie eligible for `http://localhost:8000` can be sent to `http://localhost:8001`.
- `SameSite` classifies the **cross-site context**, and does not directly determine which hosts own the cookie.

This explains why two pages that are **cross-origin due to different ports** can still share host-only cookies and remain **same-site**.

### 5.4. Cross-Site, Third-Party Cookies, and CHIPS

When a top-level page (`top-level site`) embeds a service from another site, the service's cookies are commonly called **third-party cookies**. Browsers may block or restrict third-party cookies under their own policies, even when the cookie specifies `SameSite=None; Secure`.

A cookie with the `Partitioned` attribute (CHIPS, in supporting browsers) can be stored under a partition key bound to the top-level site; an embedded service on two different top-level sites does not necessarily share the same cookie partition. `Partitioned` requires `Secure` in supporting implementations.

Do not equate **SameSite cookies** with **cookie partitioning**: one governs sending cookies based on site context; the other affects storage scope/access keying for the cookie.

## 6. Cross-Site and CORS: Two Different Policies

**CORS (Cross-Origin Resource Sharing)** is based on **origin** relationships, not purely on **site** relationships. This distinction is critical when an API at `https://api.example.com` is called from a frontend at `https://app.example.com`:

- The two URLs are **same-site**.
- The two URLs are **cross-origin**, because their hostnames differ.
- The browser still enforces **CORS** rules for `fetch` in CORS mode.
- Whether cookies are sent depends on scope, SameSite, the `credentials` option, and cookie policies, completely independent of whether the server grants response-reading access via CORS.

### 6.1. A Cross-Site Request and CORS Response

A script at `https://web.other.test` executes:

```js
fetch("https://api.example.com/me", {
  method: "GET",
  credentials: "include"
})
  .then((response) => response.json())
  .then(console.log)
  .catch(console.error);
```

The browser may send the request to the API; whether credentials are included depends on cookies and privacy policies. To allow JavaScript to **read the response** of a credentialed request, the server must respond with headers such as:

```http
Access-Control-Allow-Origin: https://web.other.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

For credentialed CORS requests, `Access-Control-Allow-Origin: *` is **invalid** for granting response read permission. The server must restrict allowed origins using an allowlist; do not blindly reflect arbitrary `Origin` headers.

**CORS does not automatically prevent CSRF.** A cross-site form can submit a POST with a supported content type without needing the API to grant CORS response read permission. Server-side state protection remains mandatory.

### 6.2. Separating the Layers When Evaluating a Request

| Question | Primary mechanism |
|---|---|
| Can a script read the DOM of another origin? | SOP |
| Can JavaScript read a cross-origin HTTP response? | CORS, Fetch, and related mechanisms |
| Are cookies attached to a cross-site request? | SameSite, Domain/Path/Secure, credential mode, cookie policies |
| Should the server accept an action that mutates data? | Authentication, authorization, CSRF tokens, origin verification, business checks |
| Are embedded resources restricted? | CSP, CORP, COEP, CORS, resource type |
| Can the page be framed by another site? | CSP `frame-ancestors`, X-Frame-Options |
| Can script injection execute inside a trusted origin? | Encoding, sanitization, CSP, Trusted Types |

### 6.3. Same-Site Does Not Unlock SOP

Two frames:

```text
Parent: https://app.example.com
Child:  https://reports.example.com
```

Even though they are same-site, scripts from the parent still **cannot directly read the DOM** of the child iframe if they are cross-origin. If both sides need to exchange data, use `postMessage` with a specific `targetOrigin` and validate `event.origin`, `event.source`, and the data schema.

```js
const reportFrame = document.getElementById("report-frame");

window.addEventListener("message", (event) => {
  if (event.origin !== "https://reports.example.com") return;
  if (event.source !== reportFrame.contentWindow) return;
  if (event.data?.type !== "REPORT_READY") return;

  // Only process verified data.
  console.log("Report ready");
});
```

`event.origin` is a specific **serialized origin**. Do not match only the suffix `example.com` to accept all sibling subdomains.

## 7. Cross-Site and Web Application Attacks

### 7.1. CSRF: Actions Sent from Another Site

An attacker controlling `https://attacker.test` can embed a form:

```html
<form
  action="https://bank.example/transfer"
  method="POST"
>
  <input type="hidden" name="to" value="attacker-account">
  <input type="hidden" name="amount" value="500">
</form>
```

This example only models a form to analyze the CSRF mechanism. If the transfer API relies solely on session cookies and accepts the request, CSRF can occur even though the attacker's script cannot read the response.

Defenses:

1. Unpredictable **CSRF tokens** validated server-side for state-changing operations; designed appropriately for sessions or protected stateless schemes.
2. `SameSite=Lax`/`Strict` cookies when compatible with product requirements.
3. Validate `Origin`, fallback to `Referer` per policy, and Fetch Metadata when present.
4. Do not perform state-changing operations via GET; validate allowed HTTP methods and content types.
5. Verify business permissions, session validity, and action-specific conditions before executing the operation.

**Note:** An attacker on a **same-site yet cross-origin** sibling subdomain may not be blocked by SameSite cookies. Therefore, CSRF tokens and origin checks remain essential.

### 7.2. XSS: Cross-Site Is Not the Only Issue

XSS occurs when untrusted data causes a script to execute within the victim application's origin. Once XSS occurs on `https://bank.example`, the malicious script operates **with the privileges of that origin**; SameSite cookies, CORS, and Site Isolation do not inherently distinguish benign scripts from malicious scripts within the same origin.

Defense layers include context-aware output encoding, avoiding dangerous DOM injection sinks, sanitization when HTML is required, proper CSP, and **Trusted Types** in supporting environments. `HttpOnly` cookies reduce the risk of scripts reading cookies directly, but do not eliminate the risk of scripts performing actions within the application.

### 7.3. Clickjacking: Iframes from Another Site

A malicious page can embed a sensitive application and use layout tricks to deceive users into clicking unintended buttons. Being cross-site does not automatically forbid framing; the application must declare:

```http
Content-Security-Policy: frame-ancestors 'none'
```

Or allow only specific trusted embedders:

```http
Content-Security-Policy: frame-ancestors 'self' https://portal.example.com
```

`frame-ancestors` controls the **origins of allowed ancestor pages**, and does not permit all same-site sources by default. `X-Frame-Options: DENY` or `SAMEORIGIN` can support older browsers, but does not replace CSP's explicit origin list.

### 7.4. Site Isolation: Reducing Risk at the Process Layer

In Chromium, **Site Isolation** aims to separate data belonging to different sites into distinct renderer processes, reducing the impact of certain renderer bugs and side-channel attacks. This is a browser-architecture defense layer, not a substitute for SOP/CORS, CSRF tokens, or input validation.

For a cross-site iframe, Chromium may use an **Out-of-Process Iframe (OOPIF)**, though one should not assume every URL always gets its own dedicated process. Exact rules depend on browser version, platform, and configuration.

## 8. Fetch Metadata: Observing the Request Source Site

Supporting browsers automatically attach **Fetch Metadata** headers, helping servers distinguish whether a request came from the same origin, same site, or a different site. Notably:

| `Sec-Fetch-Site` value | Typical meaning |
|---|---|
| `same-origin` | Initiator shares the same origin as the target |
| `same-site` | Cross-origin yet same-site per the browser's algorithm |
| `cross-site` | Initiator is on a different site |
| `none` | Request is not tied to an initiating site in the usual way, e.g., user typed a URL directly in the address bar |

Additional headers such as `Sec-Fetch-Mode`, `Sec-Fetch-Dest`, and `Sec-Fetch-User` describe navigation/request mode, resource destination, and user activation where applicable.

Example request from a cross-site page:

```http
POST /api/profile HTTP/1.1
Host: app.example.com
Origin: https://other.test
Sec-Fetch-Site: cross-site
Sec-Fetch-Mode: cors
Sec-Fetch-Dest: empty
```

**Note:** This is an illustration; actual headers depend on the request. `Sec-Fetch-Site` can be affected by redirect chains and ancestor contexts. Browser scripts cannot arbitrarily set `Sec-Fetch-*` headers; however, non-browser HTTP clients can spoof HTTP headers, so they are **not authentication**.

### 8.1. Example Middleware Blocking Cross-Site State-Changing Requests

The Express example below applies to internal endpoints **not intended to receive cross-site POSTs**:

```js
function blockUnexpectedCrossSiteWrites(req, res, next) {
  const changesState = !["GET", "HEAD", "OPTIONS"].includes(req.method);
  const fetchSite = req.get("Sec-Fetch-Site");

  if (changesState && fetchSite === "cross-site") {
    return res.status(403).json({
      error: "Cross-site write is not allowed"
    });
  }

  return next();
}

// Mount middleware before internal state-changing routes.
// app.use("/api/account", blockUnexpectedCrossSiteWrites);
// app.post("/api/account/email", csrfProtection, requireLogin, handler);
```

This middleware is only a **supplementary layer**: CSRF tokens, authentication/authorization, `Origin` validation, and other controls are still required. Applications with OAuth callbacks, webhooks, payment redirects, or legitimate cross-site forms must define per-endpoint exceptions and dedicated verification mechanisms. Requests lacking `Sec-Fetch-Site` need an explicit fallback policy and must not be trusted by default.

### 8.2. Validating Origin and Referer

For sensitive requests, the server can enforce an origin allowlist:

```text
Allow:
  Origin: https://app.example.com

Reject or handle per policy:
  Origin: https://evil.example.net
  Origin: null
  Missing Origin
```

Do not validate using `startsWith("https://app.example.com")` because `https://app.example.com.attacker.test` shares that prefix yet is a different origin. Use **exact normalized origin** matching and explicit rules for requests missing the header.

`Referer` may be absent due to Referrer-Policy, navigations, or privacy controls. When present, parse and compare its origin rather than doing prefix string comparisons. **Origin/Referer are browser defense signals**, not user authentication mechanisms.

## 9. Related Security Headers

An application defending against cross-site threats typically combines multiple headers:

| Header | Effect | Important notes |
|---|---|---|
| `Content-Security-Policy: frame-ancestors ...` | Restricts which parties may embed the page | Clickjacking defense, based on ancestor origins |
| `Content-Security-Policy: script-src ...` | Controls script sources and inline scripts | Reduces XSS surface; prefer nonces/hashes and strict policies |
| `Content-Security-Policy: require-trusted-types-for 'script'` | Enforces Trusted Types at certain DOM injection sinks | Browser support varies; does not replace encoding/sanitization |
| `Cross-Origin-Resource-Policy` (CORP) | Specifies whether a resource can be loaded in certain cross-origin no-cors contexts | Values: `same-origin`, `same-site`, `cross-origin` |
| `Cross-Origin-Embedder-Policy` (COEP) | Sets requirements for embedded cross-origin resources | Used with related policies for cross-origin isolation |
| `Cross-Origin-Opener-Policy` (COOP) | Controls browsing context group relationships with windows/popups | Can alter popup behavior and login flows |
| `Referrer-Policy` | Limits URL data sent in `Referer` | Not a complete CSRF defense |
| `Set-Cookie` with `SameSite` | Limits cookies sent on cross-site requests | Also depends on host/domain/path/secure and browser policies |

### 9.1. CORP `same-site` Is Not Equivalent to CORS

Example:

```http
Cross-Origin-Resource-Policy: same-site
```

A CORP policy on a response can allow **certain no-cors resource loads** from same-site sources while blocking loads from cross-site origins where applicable. It does **not** make two same-site origins same-origin and does **not** grant scripts permission to read responses via CORS.

A response with `Cross-Origin-Resource-Policy: same-origin` is stricter at the origin boundary; `cross-origin` permits cross-origin loading under CORP contexts. Review public assets, CDNs, iframes, images, and existing scripts before changing this header.

### 9.2. COOP/COEP and Cross-Origin Isolation

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

This header pair is a common configuration when an application needs **cross-origin isolation**, along with additional secure-context and resource requirements. COOP governs browsing context relationships; COEP requires embedded resources to opt in via appropriate mechanisms. These headers can break SSO, popups, iframes, or resource loading if applied improperly.

Cross-origin isolation, Site Isolation, and SameSite cookies are **not the same feature**, even though all use terminology around "site/origin/isolation".

## 10. Hands-On: Verifying Same-Site and Cross-Site on Localhost

This experiment creates three local HTTP origins. They help demonstrate that **port is part of origin but not site**, and that **`SameSite=Lax` cookies** are not sent inside typical cross-site iframes.

### 10.1. Setup

You need modern Node.js, a desktop browser, and DevTools. Create a file named `cross-site-lab.mjs`:

```js
import http from "node:http";

const ports = [8000, 8001, 8002];

function respond(req, res, port) {
  const url = new URL(req.url, "http://lab.invalid");
  res.setHeader("Cache-Control", "no-store");

  if (url.pathname === "/set-cookie") {
    res.setHeader("Set-Cookie", "lab=lax; Path=/; SameSite=Lax; HttpOnly");
    res.setHeader("Content-Type", "text/plain; charset=utf-8");
    res.end("Set cookie lab=lax on current host. Return to the parent page.");
    return;
  }

  if (url.pathname === "/echo") {
    res.setHeader("Content-Type", "text/plain; charset=utf-8");
    res.end([
      "port: " + port,
      "Host: " + (req.headers.host || "(missing)"),
      "Sec-Fetch-Site: " + (req.headers["sec-fetch-site"] || "(missing)"),
      "Cookie: " + (req.headers.cookie || "(none)")
    ].join("\n"));
    return;
  }

  if (port === 8000 && url.pathname === "/") {
    res.setHeader("Content-Type", "text/html; charset=utf-8");
    res.end(
      "<!doctype html><meta charset='utf-8'>" +
      "<title>Same-site and cross-site</title>" +
      "<h1>Top-level: http://localhost:8000</h1>" +
      "<p>Frame A: same-site, cross-origin (other port)</p>" +
      "<iframe src='http://localhost:8001/echo' width='600' height='110'></iframe>" +
      "<p>Frame B: cross-site, cross-origin (other host)</p>" +
      "<iframe src='http://127.0.0.1:8002/echo' width='600' height='110'></iframe>"
    );
    return;
  }

  res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
  res.end("Not found");
}

for (const port of ports) {
  http.createServer((req, res) => respond(req, res, port))
    .listen(port, "127.0.0.1", () => console.log("Listening on port " + port));
}
```

Run:

```bash
node cross-site-lab.mjs
```

Use these servers solely for local study on your personal machine; shut the program down when finished and never deploy demonstration code to production.

### 10.2. Observation Steps

1. Open `http://localhost:8000/set-cookie` to set the host-only cookie `lab=lax` for `localhost`.
2. Open `http://127.0.0.1:8002/set-cookie` to set a cookie of the same name for the host `127.0.0.1`. These are **two separate cookies**, because the hosts differ.
3. Open `http://localhost:8000/` to view both iframes. Open DevTools → **Network**, select the `/echo` request for each iframe, and examine Request Headers.
4. Observe iframe A (`localhost:8001`): its initiator is `localhost:8000`, so it typically carries `Sec-Fetch-Site: same-site`. The `lab=lax` cookie for `localhost` can be sent because cookies do not distinguish ports and the request is in a same-site context.
5. Observe iframe B (`127.0.0.1:8002`): its initiator is `localhost:8000`, so it typically carries `Sec-Fetch-Site: cross-site`. The `SameSite=Lax` cookie for `127.0.0.1` is not sent inside a standard cross-site iframe.
6. Navigate directly to `http://127.0.0.1:8002/echo` in the address bar. That host's cookie can appear on a top-level navigation, illustrating the difference between **direct navigation** and a **cross-site iframe**.

**If results differ from expectations:** Check whether the cookies were actually saved, third-party cookie blocking settings, browser profile, loopback/localhost policies, and the **Request Cookies/Blocked Reason** column in DevTools. Some browsers may report `Sec-Fetch-Site` differently depending on context or omit Fetch Metadata headers. Test on your target browser and record the exact version when reporting.

**Lab security note:** These origins use loopback HTTP for convenience; never use this demo cookie as a production session model. `Secure` should be used for real sessions over HTTPS.

### 10.3. Additional Comparison Using the URL API

In the Console of any HTTP(S) page, run:

```js
const examples = [
  "https://shop.example.com",
  "https://api.example.com",
  "http://shop.example.com",
  "https://shop.example.com:8443"
];

console.table(examples.map((value) => {
  const u = new URL(value);
  return {
    url: value,
    origin: u.origin,
    protocol: u.protocol,
    hostname: u.hostname,
    port: u.port || "(default)"
  };
}));
```

`URL.origin` helps observe **origin**. Standard JavaScript does not provide a universal built-in API to accurately extract eTLD+1 / schemeful site for every host; do not split strings with `split(".").slice(-2)` and treat it as a security algorithm. For server-side logic requiring registrable domains, use a maintained and updated PSL library.

### 10.4. Scenario Exercise from the Experiment

Suppose `http://localhost:8001` is an untrusted application controlled by a third party, yet shares the `localhost` host with the app on port 8000. Answer:

- Does `SameSite=Lax` automatically stop the app on port 8001 from sending a POST to port 8000?
- Does SOP stop scripts on port 8001 from directly reading the DOM of port 8000?
- If the app on port 8000 mutates data relying solely on cookies without a CSRF token, what risk remains?
- If the app on port 8000 uses `Sec-Fetch-Site: same-site` as a sufficient condition to grant admin privileges, what is wrong with that?

**Guidance:** Different ports make the two origins distinct, so SOP blocks direct DOM access; however, the site is the same and cookies for the same host can appear on requests. `SameSite` does not replace CSRF tokens; `Sec-Fetch-Site: same-site` does not authenticate a trusted source or user permissions.

## 11. Common Misconceptions

| Misconception | Accurate explanation |
|---|---|
| "Different origin always means cross-site." | Different subdomains or ports can be cross-origin yet still same-site. |
| "Same eTLD+1 is always same-site." | Schemeful site also checks the scheme; HTTP and HTTPS are different sites. |
| "Site is always the last two hostname labels." | The Public Suffix List must be consulted, including multi-label suffixes and special hosting entries. |
| "Cross-site requests will be completely blocked by the browser." | Many form, navigation, and subresource requests are still sent; restrictions depend on request type/policy. |
| "CORS protects every endpoint from CSRF." | CORS primarily controls script ability to read responses; server actions require CSRF mechanisms. |
| "SameSite=Lax prevents all cross-site requests." | Cookies can still be sent on safe-method top-level navigations; other requests can reach the server even without cookies. |
| "SameSite=None always ensures third-party cookies are sent." | Third-party cookie blocking, partitioning, and other attributes also govern sending. |
| "Same-site means trusted." | Subdomains may suffer takeover, host user-controlled content, or sit across a different trust boundary. |
| "The Sec-Fetch-Site header itself authenticates the user." | It is only a browser context signal; auth, authorization, and CSRF checks are still required. |
| "Site Isolation replaces SOP and CORS." | Site Isolation mitigates risk at the process layer; SOP/CORS are data boundaries at the web layer. |

## 12. Security Design and Review Checklist

When analyzing a request in a web application, check in order:

1. **URL:** Identify scheme, host, port, and registrable domain via PSL; distinguish origin from schemeful site.
2. **Context:** Is the request a navigation, iframe, form POST, subresource, or fetch? Are there redirects or cross-site ancestor frames?
3. **Cookies:** Are `Domain`/host-only, `Path`, `Secure`, `HttpOnly`, `SameSite`, and `Partitioned` attributes appropriate for the requirements?
4. **Read permission:** Do SOP/CORS permit scripts to read the response? Does the response reflect `Origin` without validation?
5. **Write permission:** Does the server enforce authentication, authorization, CSRF tokens, Origin/Referer/Fetch Metadata validation, and avoid state-changing GETs?
6. **Embedding sources:** Does CSP `frame-ancestors` prevent clickjacking? Are CORP/COEP/COOP policies applied where appropriate?
7. **Untrusted content:** Do encoding, sanitization, CSP, and Trusted Types mitigate XSS vulnerabilities?
8. **Internal boundaries:** Are same-site subdomains truly managed at the same trust level, or are there tenants, user content, and takeover risks?
9. **Verification:** Have you used DevTools to inspect Cookie/Blocked Reason, Request Headers, Network, Console, and target browser behavior?

## 13. Review Questions

1. `https://app.example.com` and `https://api.example.com`: same-site or cross-site? Same-origin or cross-origin?
2. `http://app.example.com` and `https://app.example.com`: why are they considered cross-site under schemeful same-site?
3. Why can `https://alice.github.io` and `https://bob.github.io` be different sites?
4. If a cookie has `SameSite=Lax`, when can the cookie still travel on a cross-site top-level navigation?
5. A cross-site form POST has its response blocked from reading by CORS. Is the server already safe from CSRF?
6. Why can a compromised sibling subdomain pose a threat even when an app uses SameSite cookies?
7. Does `Sec-Fetch-Site: none` mean the server can skip session and authorization checks?
8. Can two `localhost` pages on different ports share host-only cookies? Why?
9. When is `frame-ancestors` more useful than merely configuring CORS?
10. Why does Site Isolation not automatically protect an application from XSS within its own origin?

**Answer guide:** (1) Same-site, cross-origin. (2) Different scheme. (3) The PSL contains an entry for `github.io`, allowing each tenant to have its own registrable domain. (4) Top-level navigation with a safe method such as GET, provided other cookie conditions are also met. (5) Not yet; server-side CSRF tokens/origin checks/authorization are required. (6) SameSite can allow cookies on requests from same-site yet untrusted sources. (7) No; it is a request-context signal, not authentication. (8) Yes, because cookies are not separated by port the way origins are. (9) When you need to restrict which sites/origins are allowed to frame a page to prevent clickjacking. (10) XSS executes within the allowed origin and can perform whatever legitimate scripts in that origin are permitted to do.

## 14. References

- [MDN — Same-site and cross-site](https://developer.mozilla.org/en-US/docs/Glossary/Site): Explains site, schemeful same-site, and differences from origin.
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): Access permissions across origins.
- [MDN — Set-Cookie / SameSite](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): Cookie-sending conditions and security attributes.
- [MDN — Sec-Fetch-Site](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Sec-Fetch-Site): Request classification by source.
- [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): CSRF token strategies, SameSite, and origin checks.
- [OWASP — Fetch Metadata Request Headers](https://cheatsheetseries.owasp.org/cheatsheets/Fetch_Metadata_Request_Headers_Cheat_Sheet.html): Defense-in-depth with `Sec-Fetch-*`.
- [Public Suffix List](https://publicsuffix.org/): Reference data for identifying public suffixes and registrable domains.
- [web.dev — SameSite cookies explained](https://web.dev/articles/samesite-cookies-explained): Same-site and cross-site cookie-sending scenarios.
- [Chromium — Site Isolation](https://www.chromium.org/Home/chromium-security/site-isolation/): Site isolation at the browser layer.

**Connecting the concepts:** Cross-site describes a **site** boundary with strong influence over cookies and request context. SOP/CORS use **origin**; CSRF protection and authorization are enforced by the application; CSP, Trusted Types, CORP/COEP/COOP, and Site Isolation form other defense layers. Identifying the exact boundary of each mechanism prevents mistakenly treating a request as "safe" simply because it is same-site or because CORS blocked reading the response.
