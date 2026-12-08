# Site and Origin Trade-Offs

When designing a web application, choosing **whether to place the frontend, API, user content, and authentication service on the same origin, on different origins within the same site, or on separate sites** directly determines isolation capabilities, cookie delivery, data sharing, and operational complexity. No single domain layout fits every system: stricter boundaries can shrink the blast radius of malicious code, yet often require additional CORS, cross-origin messaging, cookie configuration, and integration testing.

This lesson belongs to the **Sites and Origins** chapter of the **Browser Security** module (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`). It analyzes boundaries between the browser, origins, cookies, and web applications to clarify the **Same-Origin Policy (SOP)**, **CORS**, isolation mechanisms, and their relationship to defending against **XSS, CSRF, and clickjacking** using **CSP, Trusted Types, and security headers** alongside practical verification.

## 1. Learning Objectives

After studying this lesson, you will be able to:

1. Classify two URLs as **same-origin**, **cross-origin yet same-site**, or **cross-site**, and explain why the classification matters.
2. Evaluate security benefits and costs of sharing an origin versus separating subdomains/sites for frontends, APIs, SSO, user content, and third parties.
3. Distinguish **SOP/CORS/DOM/storage** boundaries from **SameSite/cookie/CSRF** boundaries.
4. Design login and API flows using minimally scoped cookies, CORS allowlists, and server-side authentication/authorization.
5. Identify risks from **untrusted subdomains**, Domain cookies, iframes, `postMessage`, and isolation mechanisms.
6. Use DevTools to inspect a **same-site yet cross-origin** URL pair and verify that cookie transmission operates independently of response-reading permissions.

## 2. Site and Origin: Similar Names, Different Purposes

### 2.1. Origin Is the Boundary for Many JavaScript Permissions

In standard HTTP(S) contexts, **origin = scheme + host + port**. Browsers compare these three components strictly; path, query, and fragment do not count toward origin.

```text
https://app.example.com:443/account?id=42
  │      │              │
  │      │              └── port 443 (HTTPS default)
  │      └───────────────── host app.example.com
  └──────────────────────── scheme https

Normalized origin: https://app.example.com
```

Two documents sharing an origin can generally interact with each other's DOM through permitted APIs, share certain origin-scoped storage, and send same-origin `fetch()` requests without CORS. **SOP** imposes stronger limits when web code attempts to read data from a different origin. Origin also governs the scope of `localStorage`, `IndexedDB`, Service Workers, and other Web APIs; browsers may apply additional storage partitioning in third-party contexts.

### 2.2. Site Is an Important Boundary for Cookies

Under modern *schemeful same-site* rules, a **site** typically consists of **scheme + registrable domain**. Registrable domains are determined using the **Public Suffix List (PSL)**, so you cannot always take the last two labels of a hostname.

For example, `shop.example.co.uk` and `api.example.co.uk` share the registrable domain `example.co.uk`. In the HTTP(S) example below, `https://app.example.com` and `https://api.example.com` are **same-site** yet **cross-origin**. Conversely, `http://app.example.com` and `https://app.example.com` differ in both origin and *schemeful site* because their schemes differ.

Site rules have special cases for hosts such as IPs, `localhost`, and special schemes; when designing cookies on real systems, verify the behavior of target browsers.

### 2.3. Two-URL Classification Matrix

Suppose the current document is `https://app.example.com/dashboard`:

| Target URL | Same-origin? | Same-site? | Key takeaway |
| --- | :---: | :---: | --- |
| `https://app.example.com/api/me` | Yes | Yes | JavaScript calls the same origin; no cross-origin CORS issue |
| `https://api.example.com/me` | No | Yes | JavaScript must consider CORS to read responses; `SameSite` cookies still treat it as same-site |
| `https://app.example.com:8443/me` | No | Yes | Port separates origin but not site; cookies do not treat port as a boundary |
| `http://app.example.com/me` | No | No | Different scheme; also security issues downgrading from HTTPS to HTTP |
| `https://login.example.net/authorize` | No | No | Cross-site; cookies and login flows are subject to different rules |
| `https://evil.example.com/page` | No | Yes | If it is a low-trust subdomain, **same-site does not mean equal trust** |

**Three concepts to keep separate:**

- **Same-origin**: script, DOM, and many API/storage interaction rights are largely decided by origin.
- **Same-site**: policies such as `SameSite` cookies and `Sec-Fetch-Site` request metadata classify relationships at the site level.
- **Same-application/same-owner**: business relationship defined by the organization; the browser **does not** automatically know whether two subdomains belong to the same team or are equally secure.

## 3. Which Permissions Actually Change When Separating Origin or Site?

| Resource / mechanism | Primarily partitioned by | Design consequence |
| --- | --- | --- |
| Reading DOM of iframe/window | Origin, along with sandbox restrictions and browser policies | Separating origins limits direct DOM reads; strictly validated `postMessage` can be used |
| `fetch()` / XHR response reading | Origin and CORS, plus additional policies | Cross-origin APIs need valid CORS responses if browser code wants to read them |
| `localStorage`, `IndexedDB` | Origin; sometimes further partitioned by top-level site/context | Separating origins splits storage stores; do not assume third-party embedded storage always acts like first-party |
| Cookie `Domain`, host-only, `Path` | Host/domain and path of request URL; not by port | Different ports can still receive the same cookie; `Path` does not establish a trust boundary equivalent to origin |
| Cookie `SameSite` | Request site relative to site context | Splitting subdomains while remaining same-site does not automatically stop CSRF from a compromised subdomain |
| CSP `script-src`, `connect-src` | Document policy and allowed source list | Splitting origins can increase the number of CSP declarations and tests needed |
| Framing (`frame-ancestors`) | Response policy of the embedded page | Can prevent clickjacking, independent of simply being same-site |
| Service Worker | Origin and registered path scope | One normal Service Worker cannot arbitrarily control every subdomain |
| Server-side HTTP clients | Network, authentication, and server policies | Not governed by browser SOP/CORS; must enforce access controls and prevent SSRF |

Do not infer one boundary from another. For example, **a browser attaching cookies** to a request does not mean **JavaScript can read the response**; **an API permitting CORS** does not mean the caller is authorized for the account.

## 4. Trade-Off One: Sharing a Single Origin

Suppose an organization uses a reverse proxy to expose both the UI and API under one host:

```text
https://app.example.com/         -> frontend
https://app.example.com/api/...  -> backend API
https://app.example.com/admin/   -> admin console
```

```mermaid
flowchart LR
    U[Browser] --> P["app.example.com:443<br/>Reverse proxy"]
    P --> FE[Frontend]
    P --> API[API]
    P --> AD[Admin UI]
```

**Advantages:**

- Frontend calls `/api/orders` via relative paths; the browser does not need cross-origin CORS checks for those requests.
- Host-only cookies work across valid paths on the same host, reducing cross-origin `credentials` configuration.
- HTTPS, redirects, observability, and DNS management can be centralized through a single entry point.
- Some login and UI state-sharing flows are simpler.

**Security costs and limitations:**

- Applications sharing an origin share the SOP boundary. If a low-trust page suffers XSS, code running on that origin may access more DOM APIs, storage, and same-origin endpoints than intended.
- Separating `/admin` and `/blog` paths **does not** create origin isolation. Cookie `Path` or proxy routes are not a reliable authorization boundary.
- A Service Worker with a broad scope installed from the same origin can intercept many requests within its scope; deployment rights and scopes must be tightly managed.
- CSP, executable-content controls, and server-side authorization are required to limit blast radius.

**When appropriate:** the UI and API share the same trust boundary, are controlled by the same team, and no lower-trust sub-application is permitted to serve JavaScript under that origin. Do not host arbitrary user-uploaded HTML/JavaScript on the same origin as an application with sensitive sessions.

## 5. Trade-Off Two: Cross-Origin Yet Same-Site

This is a common architecture for SPAs, APIs, admin portals, and internal services:

```text
https://app.example.com    -> UI
https://api.example.com    -> API
https://admin.example.com  -> admin
```

The hosts have **separate origins** yet **share the schemeful site** `https://example.com`.

### 5.1. Benefits of Separating Origins

A page at `app.example.com` cannot rely on SOP to directly read the DOM of `admin.example.com`. Each origin can have its own `localStorage`, `IndexedDB`, Service Worker, CSP, and deployment pipeline. This helps contain certain client-side vulnerabilities and prevents accidental JavaScript state sharing.

Separating origins also lets each application have its own release lifecycle, asset policies, and CDN configuration. However, **SOP is not backend authorization**: the API must always authenticate and check permissions on every critical operation.

### 5.2. Costs of Separating Origins: CORS and Cookies

For example, JavaScript on `https://app.example.com` calls:

```js
const response = await fetch('https://api.example.com/profile', {
  credentials: 'include',
});
if (!response.ok) throw new Error(`HTTP ${response.status}`);
const profile = await response.json();
```

The API server can return these headers **once the origin is permitted**:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
Content-Type: application/json
```

- `Access-Control-Allow-Origin` tells the browser which origin may read the response; with credentials, never use `*`.
- `Access-Control-Allow-Credentials: true` is required for the browser to let scripts read credentialed CORS responses.
- `credentials: 'include'` permits the browser to send eligible credentials with cross-origin requests; cookies remain subject to `Domain`, `Path`, `Secure`, `SameSite`, and browser policies.
- For certain methods/headers, the browser also sends an `OPTIONS` preflight. The API must allow valid preflights; authentication/authorization checks still run on the actual request.

**Being same-site does not remove the CORS requirement when cross-origin.** Conversely, if a `SameSite=Lax` cookie applies and the request is same-site, that attribute can **allow** the cookie to be sent to the API despite differing origins, provided `fetch()` selects the appropriate credentials mode.

### 5.3. Host-Only Cookies Are Usually Better Than Domain-Wide Cookies

The API sets its own session:

```http
Set-Cookie: __Host-session=<opaque-value>; Path=/; Secure; HttpOnly; SameSite=Lax
```

In browsers supporting the `__Host-` prefix, the cookie requires `Secure`, `Path=/`, and **no `Domain`**; when received from `api.example.com`, the cookie is scoped to the host `api.example.com`. The browser does not send this cookie to `app.example.com` merely because the two hosts are same-site. Scripts on `app.example.com` can still call the API with credentials, and the browser sends the host-only cookie to the API when conditions are met.

By contrast, the cookie:

```http
Set-Cookie: session=<opaque-value>; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
```

has a broader domain scope and is normally sent to `app.example.com`, `api.example.com`, and matching subdomains. This is convenient when a cookie is **genuinely needed** across multiple subdomains, yet expands the set of hosts receiving the cookie, increases configuration mistakes, and increases exposure to weak or compromised subdomains. A leading dot in `Domain=.example.com` does not change the scope semantics under modern cookie rules.

`HttpOnly` prevents JavaScript from reading the cookie directly, but does not prevent requests from carrying the cookie. `Path` also only limits where cookies are sent, and is not a secure isolation boundary between apps on the same origin.

### 5.4. Crucial Risk: An Untrusted Subdomain

Suppose `https://preview.example.com` lets external users upload arbitrary HTML/JavaScript, while `https://billing.example.com` holds billing sessions. The two origins are isolated by SOP, **yet remain same-site**.

If CSRF protection relies solely on `SameSite=Lax` or `SameSite=Strict`, requests from `preview.example.com` to `billing.example.com` can still be classified as **same-site**. Eligible session cookies may be sent to billing, even when the preview page cannot read the response due to SOP/CORS. If the server performs state changes without verifying intent, this can become a CSRF attack path.

Therefore:

1. Do not assume all subdomains under a registrable domain are equally trustworthy.
2. Protect state-changing actions with CSRF tokens or an appropriate equivalent mechanism; validate `Origin` and Fetch Metadata policies where applicable.
3. Enforce authentication, authorization, and resource ownership on the server, even when CORS limits which origins can read responses.
4. Narrow cookie scope; avoid shared `Domain` cookies unless truly required.
5. Control DNS, CNAME records, and service lifecycles to prevent **subdomain takeover**.

**CORS is not a barrier against CSRF**: a request can arrive and be processed by the server even when the browser refuses to let cross-origin JavaScript read the response.

## 6. Trade-Off Three: Separating Sites Entirely

Sometimes stronger isolation is needed between the main application and a lower-trust area or an independent partner:

```text
https://app.example.com       -> main application
https://files.example.net     -> user-uploaded content
https://identity.example.org  -> identity provider / SSO
```

These illustrative URLs live on **different registrable domains** and are **cross-site** to one another.

### 6.1. Isolation Strengths

Separating sites establishes an extra boundary for `SameSite` cookie policies. Host-only cookies of the main application are also never sent to the other content site's hostname. This is a major advantage when serving HTML, SVG, or user content that could contain scripts, compared to hosting on the same host or a same-site subdomain as the main app.

However, a separate site does not mean other controls can be skipped. Served resources can still be abused by user applications if they embed active code, establish overly broad `postMessage` handlers, or allow dangerous resource loads. Set an accurate `Content-Type`, `X-Content-Type-Options: nosniff`, `Content-Disposition: attachment` for download-only files, and appropriate CSP and framing policies for the content.

### 6.2. Increased Integration Costs

If the application calls an API on another site from JavaScript, CORS is still required as in any **cross-origin** case. If authentication flows rely on cookies in cross-site contexts, `SameSite=Lax` or `Strict` may prevent sending in many embedded/`fetch()` requests; `SameSite=None; Secure` is the cookie condition normally needed for corresponding cross-site contexts, yet **does not guarantee** cookie usage because browsers may block or partition third-party cookies.

For SSO login, prefer a protocol and flow designed for browsers, such as **OpenID Connect Authorization Code Flow with PKCE**, using top-level navigations and establishing the app's own session after thoroughly validating codes and anti-forgery parameters. Avoid rolling your own password-exchange flows or putting sensitive tokens in leak-prone URLs.

Legitimate scenarios needing cross-site embedded cookies can consider **`Partitioned` cookies (CHIPS)** where supported; it partitions state by top-level site context and does not replace identity or permission checks. Browser support and tracking policies evolve across browsers, so test on the real browser matrix.

### 6.3. Don't Force Everything to Be Cross-Site

Separating sites increases costs in DNS/TLS, session management, redirects, logout protection, cross-origin messaging, CSP/CORS configuration, and operational support. For a frontend and API at the exact same trust level, separating sites merely to “be safer” can add system complexity without mitigating business-logic flaws like IDOR/BOLA or authorization bugs.

Proper boundaries must follow from the **threat model**: who controls code or content, what should they be permitted to read, if one zone is compromised what else remains protected, and whether third-party integration is required.

## 7. Comparing Architectural Options

| Option | Key benefits | Trade-offs to manage | Best suited when |
| --- | --- | --- | --- |
| **A. Shared origin**: `app.example.com` serves UI + `/api` | Minimal CORS config, simpler cookies and routing | Components on the same origin share script/DOM/storage boundaries; one XSS can widen impact | One app and API share the same trust level and owning team |
| **B. Cross-origin, same-site**: `app.example.com` + `api.example.com` | Isolates many Web APIs by origin, independent deploys | CORS, host-only cookies, CSRF from same-site subdomains, allowlist management | UI/API or microfrontends need independent deployment and DOM isolation |
| **C. Cross-site**: `app.example.com` + `files.example.net` | Adds site/cookie boundary; decouples lower-trust content | Cross-site integration and login, privacy restrictions, DNS/TLS | User content, third parties, low-trust zones |
| **D. Backend-for-Frontend (BFF)**: browser calls same-origin BFF; BFF calls cross-origin APIs | Keeps sensitive credentials/API tokens server-side, avoids CORS between browser → BFF | Operating an extra server, CSRF/session defense, SSRF prevention, API access control | Browser apps with a trusted backend needing server-side token control |

```mermaid
flowchart TD
    Q{"Do components share the<br/>same trust level?"}
    Q -->|Yes| S{"Need to separate DOM/storage<br/>or deployments?"}
    S -->|No| A["Same origin<br/>+ server authorization"]
    S -->|Yes| B["Cross-origin, same-site<br/>+ CORS allowlist + CSRF"]
    Q -->|No| R{"Untrusted content<br/>or third parties?"}
    R -->|Yes| C["Consider separate site<br/>+ framing/cookie controls"]
    R -->|No| D["Separate origin<br/>+ specific threat model"]
```

This diagram is an **architectural questioning tool**, not a rigid rule. A real system may combine all options: a BFF on the primary origin, APIs on separate infrastructure, and an upload domain on another site.

## 8. XSS, CSRF, and Clickjacking Defenses Across Options

### 8.1. XSS: Origin Is the Code Execution Boundary

An XSS vulnerability on `app.example.com` runs malicious script **inside the app's origin**. That script can call APIs the app is permitted to call and read accessible DOM data, even if session cookies are `HttpOnly`. Moving `admin.example.com` to another origin can block direct DOM/storage reads of admin, yet APIs and CSRF protections for critical operations remain essential.

```js
// Unsafe: user data is passed into the HTML parser.
output.innerHTML = new URLSearchParams(location.search).get('message') ?? '';

// Use when only plain text display is needed.
output.textContent = new URLSearchParams(location.search).get('message') ?? '';
```

Prefer safe DOM APIs, context-aware output encoding, and HTML sanitization if the product permits user-authored HTML. The server can attach a document-scoped CSP:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'
```

The example policy above may block legitimate inline scripts used by the app; production configurations must account for nonces/hashes, frameworks, third-party assets, and testing with `Content-Security-Policy-Report-Only`. **Trusted Types** can curb passing arbitrary strings into dangerous DOM sinks (where supported and properly configured), though it does not sanitize on its own and does not replace fixing XSS bugs.

### 8.2. CSRF: Site Is Often Broader Than the Trusted App Boundary

`SameSite` cookies are enforced by the browser per **site**; the browser does not know whether `preview.example.com` has been taken over by outsiders. Therefore:

- Use CSRF tokens or an appropriate equivalent mechanism for state-changing requests when authentication relies on cookies.
- Verify `Origin`/Fetch Metadata per backend policy; `Sec-Fetch-Site: same-site` does **not** mean the request originated from a trusted origin.
- Never use GET to mutate data, and always authenticate/authorize on the server.
- If using **double-submit cookies**, design it properly to prevent cookie injection from subdomains; signed session-bound tokens are a common approach.

CORS only decides whether the browser allows **scripts to read responses across origins**. An eligible form or request can still affect the server before response reading is blocked.

### 8.3. Clickjacking and Iframe Communication

Being cross-origin stops the parent page from **reading the iframe's DOM**, but does not automatically stop users from being tricked into **clicking** inside the iframe. Sensitive pages that do not need to be framed should return:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

`frame-ancestors` must be sent via an **HTTP response header**. When framing is legitimately needed, use an origin allowlist and test in the target deployment environment. If two cross-origin frames need to exchange data, use `postMessage` with a specific `targetOrigin` and validate `event.origin`/payload schema on the receiving side; never trust messages simply because they are same-site.

### 8.4. Security Headers That Reinforce Boundaries

| Header / mechanism | Purpose | Trade-offs or caveats |
| --- | --- | --- |
| `Content-Security-Policy` | Restricts scripts, connections, framing, and certain sinks | Requires per-document/origin policy and integration testing |
| `X-Content-Type-Options: nosniff` | Reduces MIME-sniffing mismatches in certain contexts | Must set accurate `Content-Type` headers |
| `Strict-Transport-Security` | Encourages enforcing HTTPS for the host after browser records policy | Consider `includeSubDomains` carefully if not all subdomains support HTTPS |
| `Cross-Origin-Resource-Policy` (CORP) | Restricts certain cross-site/cross-origin resource embedding in applicable load modes | Does not replace CORS for JavaScript response reading |
| `Cross-Origin-Opener-Policy` (COOP) | Isolates relationships between top-level windows | Can affect popups/OAuth redirects |
| `Cross-Origin-Embedder-Policy` (COEP) | Tightens requirements on embedded resources | Must audit CDN/partner assets |
| `Permissions-Policy` | Restricts certain browser features | Can affect camera, microphone, geolocation |

**Cross-origin isolation** typically requires combining COOP and COEP along with other supporting conditions. It is an advanced option for specific applications, not a substitute for authentication, CSRF, or XSS defense.

## 9. Hands-On: Same-Site, Cross-Origin, Cookies, and CORS Working Independently

This experiment uses **Node.js 18+** and two `localhost` ports:

```text
http://localhost:3000  -> UI in browser
http://localhost:3001  -> API with demo session cookie
```

The two URLs are **cross-origin** because their ports differ, yet in typical HTTP `localhost` usage they are **same-site**. The example avoids real accounts, real secrets, and requires no database.

### 9.1. Write the API

Create `api.mjs` in a **dedicated practice directory**:

```js
import { createServer } from 'node:http';

const appOrigin = 'http://localhost:3000';
const allowCors = true; // Later try changing this to false.

createServer((req, res) => {
  const origin = req.headers.origin ?? '(none)';
  const hasDemoCookie = /(?:^|;\s*)demo_sid=local-demo(?:;|$)/.test(
    req.headers.cookie ?? '',
  );
  console.log('[API]', req.method, req.url, { origin, hasDemoCookie });

  res.setHeader('Cache-Control', 'no-store');

  if (req.url === '/login') {
    // Demo only on local HTTP localhost; NOT a production cookie.
    res.setHeader('Set-Cookie', 'demo_sid=local-demo; Path=/; HttpOnly; SameSite=Lax');
    res.setHeader('Content-Type', 'text/plain; charset=utf-8');
    res.end('Demo cookie has been set. Return to the port 3000 page.');
    return;
  }

  if (req.url === '/whoami') {
    if (allowCors && req.headers.origin === appOrigin) {
      res.setHeader('Access-Control-Allow-Origin', appOrigin);
      res.setHeader('Access-Control-Allow-Credentials', 'true');
      res.setHeader('Vary', 'Origin');
    }
    res.setHeader('Content-Type', 'application/json; charset=utf-8');
    res.end(JSON.stringify({ hasDemoCookie, origin }));
    return;
  }

  res.writeHead(404).end('Not found');
}).listen(3001, () => console.log('API: http://localhost:3001'));
```

The API only **checks for the presence of the demo cookie** to illustrate cookie transmission; it has no real authentication system. A production application must use unpredictable session values, server-side authentication, CSRF defenses, and appropriate secure cookies (typically `Secure; HttpOnly; SameSite=...` over HTTPS).

### 9.2. Write the UI Page

Create `app.mjs` in the same directory:

```js
import { createServer } from 'node:http';

const html = `<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Same-site vs same-origin</title></head>
<body>
  <h1>Same-site, cross-origin</h1>
  <p>Open http://localhost:3001/login in another tab to set the demo cookie.</p>
  <button id="default">Default fetch</button>
  <button id="include">Fetch credentials: include</button>
  <pre id="output"></pre>
  <script>
    const api = 'http://localhost:3001/whoami';
    async function call(label, credentials) {
      const output = document.querySelector('#output');
      try {
        const response = await fetch(api, { credentials });
        output.textContent += label + ': ' + await response.text() + '\\n';
      } catch (error) {
        output.textContent += label + ': ' + error.message + '\\n';
      }
    }
    document.querySelector('#default').onclick = () =>
      call('same-origin (default)', 'same-origin');
    document.querySelector('#include').onclick = () =>
      call('include', 'include');
  </script>
</body>
</html>`;

createServer((_req, res) => {
  res.setHeader('Content-Type', 'text/html; charset=utf-8');
  res.setHeader('Cache-Control', 'no-store');
  res.end(html);
}).listen(3000, () => console.log('App: http://localhost:3000'));
```

Run each command in a **separate terminal**:

```bash
node api.mjs
```

```bash
node app.mjs
```

### 9.3. Observing with DevTools

1. Open `http://localhost:3001/login` so the browser receives the host-only cookie `demo_sid`. Return to `http://localhost:3000`.
2. Open **DevTools → Network**. Click **Default fetch**. In the API terminal, `hasDemoCookie` will be `false` on this request because `fetch()` defaults to `credentials: 'same-origin'` and the API URL is **cross-origin**.
3. Click **Fetch credentials: include**. The request sent to `localhost:3001` is allowed to attach eligible cookies. Because both ports are same-site and the cookie is `SameSite=Lax`, `hasDemoCookie` is expected to be `true`. The browser reads the JSON because the API sends valid CORS headers for origin `3000` and allows credentials.
4. Stop the API, change `allowCors = false`, restart it, and reload page `3000`. Click **Fetch credentials: include**: the server may still log `hasDemoCookie: true`, yet the browser **refuses to let JavaScript read the JSON**, and `fetch()` is typically rejected due to CORS.
5. Navigate directly to `http://localhost:3001/whoami` in a tab. The browser can display the JSON when navigating the page to the API. That is **navigation** behavior, and does not prove JavaScript at `localhost:3000` can read the response.

| Scenario | Cookie sent to API? | Does JS at `3000` read JSON? |
| --- | :---: | :---: |
| `credentials: 'same-origin'`, CORS allowed | No in this cross-origin `fetch` request | Yes, but `hasDemoCookie: false` |
| `credentials: 'include'`, CORS allowed | Yes, if cookie is valid and browser permits | Yes, `hasDemoCookie: true` |
| `credentials: 'include'`, CORS disabled | Still possible | No, because response fails CORS |
| Direct navigation to `3001/whoami` | Per target URL's cookie policy | User sees new page; not cross-origin script read access |

**One easily missed detail:** normal cookies are **not partitioned by port**. A host-only cookie set by `localhost:3001` can also be sent on other requests to the `localhost` host on different ports if attributes and policies permit. Therefore, this test does **not** represent two different-host subdomains in terms of host-only cookie scope. In production, separate hostnames such as `app.example.com` and `api.example.com` should be used, and the API's host-only cookie will not be sent to the app host simply for being same-site.

Browsers may phrase CORS errors differently; cross-check **Network request headers**, **response headers**, server logs, and code results instead of looking only at Console messages.

### 9.4. Post-Experiment Questions

- Why do `localhost:3000` and `localhost:3001` require CORS even though a `SameSite=Lax` cookie can be sent?
- If the API lacks CORS headers yet server logs still show the cookie, at which boundary was the request blocked?
- Why is a host-only cookie at `api.example.com` not automatically sent to `app.example.com`, whereas a `Domain=example.com` cookie can be?
- If the API were replaced with a password-change or money-transfer endpoint, what server-side checks would be mandatory in addition to CORS?

**Core answer:** CORS checks **origin** and limits JavaScript's response-reading access; `SameSite` and cookie scope control **when the browser sends cookies**; authentication, authorization, and CSRF defenses must be enforced separately on the **server**.

## 10. Process for Choosing Boundaries in Real Systems

When preparing to add a microfrontend, API, preview page, or SSO provider, answer in order:

1. **Who controls the code?** Are components released by the same team, or do they include user/partner code? If untrusted code is present, consider a separate origin or separate site.
2. **What types of data need to be shared?** DOM, storage, cookies, sessions, or only JSON APIs? Avoid sharing permissions more broadly than necessary.
3. **What is the XSS blast radius?** Separating origins can block direct DOM/storage reads of other zones; API endpoints must still be checked.
4. **Which subdomains can be hijacked or customized?** Audit DNS, tenant custom domains, HTML uploads, preview deployments, CNAMEs, and the risks of wide-domain cookies.
5. **Is cross-site login or embedding needed?** Choose redirect/OIDC, BFF, or an appropriate trusted protocol; test browser cookie privacy restrictions.
6. **What controls actual data access?** CORS and SOP are not substitutes for authentication, authorization, CSRF tokens, validation, or monitoring.
7. **Was it verified on target browsers?** Use Network, Application/Cookies, Console, and Security panels to inspect `Origin`, `Sec-Fetch-Site`, `Access-Control-Allow-*`, `Set-Cookie`, CSP violations, and iframe behavior.

### Common Mistakes

| False conclusion | Correct understanding |
| --- | --- |
| “Different subdomain means different site.” | Usually **cross-origin**, yet may still be **same-site** if scheme and registrable domain match. |
| “If it's same-site, `fetch()` doesn't need CORS.” | Cross-origin still requires CORS for JavaScript to read cross-origin responses. |
| “Setting `SameSite=Strict` protects against all requests from subdomains.” | Same-site subdomains can still send same-site requests; CSRF defenses and clear trust boundaries are needed. |
| “Moving the API to a subdomain makes cookies follow automatically.” | Cookies still depend on host/Domain, Path, Secure, SameSite, credentials, and browser policies. |
| “`Domain=example.com` cookies are just as safe as host-only cookies.” | Broader scope lets more subdomains receive the cookie or interfere with cookie management. |
| “Without CORS, the API is protected.” | CORS mainly protects browser response reading; other clients and certain web requests can still send requests. |
| “Splitting paths is enough to isolate JavaScript.” | `/admin` and `/public` on the same origin have no separate SOP boundary. |
| “Splitting sites is always better.” | Splitting sites adds isolation in some respects yet increases identity, cookie, browser privacy, and operational complexity. |

## 11. Self-Assessment

**Question 1.** `https://shop.example.com` calls `https://api.example.com`. What is the relationship between the two URLs? Can JavaScript read the response if the API does not configure CORS?

**Hint:** They are cross-origin due to different hosts, yet share the same schemeful site. JavaScript is restricted by SOP/CORS from reading responses without CORS permission.

**Question 2.** Why is hosting HTML uploads on `uploads.example.com` unlikely to provide the right isolation level for a transaction app on `bank.example.com`?

**Hint:** The two subdomains are cross-origin yet may be same-site. Untrusted scripts on uploads can affect flows relying on same-site cookies or expose CSRF/domain-cookie design flaws. Consider a separate site for untrusted content.

**Question 3.** The browser may send `api.example.com`'s cookie when the frontend calls `fetch()` with `credentials: 'include'`. Does this allow the frontend to read the response?

**Hint:** Not automatically. The API needs valid CORS, including an explicit `Access-Control-Allow-Origin` and `Access-Control-Allow-Credentials: true` when using credentials; the server must enforce data authorization.

**Question 4.** When is a reverse proxy serving both frontend and API on the same origin a reasonable choice?

**Hint:** When both components share the same trust level, have minimal need for DOM/storage isolation, and benefit from simpler same-origin flows; XSS, CSRF, and server-side permission checks are still required.

**Question 5.** Why are `http://app.example.com` and `https://app.example.com` not considered the same schemeful site despite having the same registrable domain?

**Hint:** Scheme is part of the *schemeful same-site* definition; HTTP and HTTPS have different schemes.

**Question 6.** In the localhost experiment, the API logs the cookie yet the browser reports a CORS error. Which conclusion is correct?

**Hint:** The request may have reached the server with the cookie, while the browser refused to let JavaScript read the response. Do not use a CORS error to assume the server action never executed.

## References

- MDN — [Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy), [Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS).
- MDN — [Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies), [Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie), [Using the Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API/Using_Fetch).
- MDN — [Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP), [Trusted Types API](https://developer.mozilla.org/en-US/docs/Web/API/Trusted_Types_API), [Window.postMessage()](https://developer.mozilla.org/en-US/docs/Web/API/Window/postMessage).
- web.dev — [SameSite cookies explained](https://web.dev/articles/samesite-cookies-explained) and [Schemeful Same-Site](https://web.dev/articles/schemeful-samesite).
- OWASP Cheat Sheet Series — [Cross-Site Request Forgery Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html), [Cross Site Scripting Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html), [Clickjacking Defense](https://cheatsheetseries.owasp.org/cheatsheets/Clickjacking_Defense_Cheat_Sheet.html).
