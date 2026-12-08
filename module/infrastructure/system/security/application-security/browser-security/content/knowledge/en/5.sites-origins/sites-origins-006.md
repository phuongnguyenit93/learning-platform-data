# Schemeful Same-Site: When Are Two URLs Considered the Same Site?

## 1. The Problem: “Same Domain” Is Not Enough to Conclude Same Site

Suppose a web application has its UI at `https://app.example.com` and its API at `https://api.example.com`. These two URLs are **cross-origin**, yet normally **same-site**. By contrast, `http://app.example.com` and `https://app.example.com` share the exact same hostname yet are **cross-site** under the *schemeful same-site* model.

This difference determines how the browser enforces several critical boundaries—especially **`SameSite` cookies**—and affects how signals like `Sec-Fetch-Site` are interpreted. Confusing *site* with *origin* leads developers into two common mistakes:

- Assuming that because two subdomains are same-site, JavaScript can read cross-origin responses without CORS.
- Assuming that `SameSite=Lax` or `SameSite=Strict` still treats transitions from HTTP to HTTPS on the same hostname as same-site.

This lesson belongs to the **Sites and Origins** chapter of the `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` module. The module's goal is to understand boundaries between the browser, origins, cookies, and applications, and from there design defenses against XSS, CSRF, and clickjacking using appropriate mechanisms such as CORS, CSP, Trusted Types, and security headers. Within this lesson, the focus is on **how schemeful site is determined and its security consequences**, especially when applications use login cookies.

### After This Lesson, You Should Be Able To

1. Distinguish `origin`, `registrable domain`, and `schemeful site`.
2. Classify pairs of URLs on your own as **same-origin**, **cross-origin yet same-site**, or **cross-site**.
3. Explain why changing `http` to `https` can alter `SameSite` cookie-sending conditions.
4. Predict cookie behavior across `fetch`, top-level navigations, forms, and iframes.
5. Use DevTools to verify `Origin`, `Sec-Fetch-Site`, `Cookie`, `Set-Cookie`, and CORS headers without conflating mechanisms.

## 2. From URL to Origin and Schemeful Site

### 2.1. Origin: Scheme + Host + Port

For HTTP(S) URLs, **origin** is defined by the tuple:

```text
origin = (scheme, host, port)
```

Example:

```text
https://app.example.com/profile
        │             └── path is not part of origin
        └── host = app.example.com
scheme = https
port   = 443 (implicit)
```

`https://app.example.com` and `https://api.example.com` have different hosts and therefore different origins. `https://app.example.com:8443` and `https://app.example.com` have different ports and therefore also different origins. The Same-Origin Policy (SOP) uses the origin boundary to restrict direct access via the DOM, JavaScript, and many browser APIs.

### 2.2. Registrable Domain Is Not “The Last Two Hostname Labels”

A **registrable domain** (commonly called *eTLD+1*) is the domain portion consisting of a **public suffix** plus one label immediately preceding it. Determining it requires consulting the **Public Suffix List (PSL)** rather than splitting hostname strings on dots.

| Hostname | Relevant public suffix | Registrable domain |
| --- | --- | --- |
| `app.example.com` | `com` | `example.com` |
| `api.example.com` | `com` | `example.com` |
| `shop.example.co.uk` | `co.uk` | `example.co.uk` |
| `blog.example.co.uk` | `co.uk` | `example.co.uk` |

For shared hosting platforms, the PSL may also contain **private suffixes** so that two customers on one service are not automatically treated as the same site. Actual browser policy and PSL version can affect outcomes. Never write your own function taking the last two hostname parts to test whether URLs are same-site.

### 2.3. Schemeful Site: Scheme + Registrable Domain

For hostnames with a registrable domain under the common model:

```text
schemeful site = (scheme, registrable domain)

https://app.example.com:8443/cart
  │               │
  │               └── registrable domain = example.com
  └── scheme = https

schemeful site → (https, example.com)
```

**Port, path, query, and fragment do not determine the site.** Hosts may be different subdomains as long as they share the same registrable domain and scheme.

The key point of the word **schemeful** is that the scheme **is included** in the comparison. Before this model, *schemeless same-site* classification did not distinguish `http` from `https` when the corresponding domain part matched; under *schemeful same-site*, they are treated as **cross-site**.

For IP addresses, `localhost`, hosts without a registrable domain, and URLs with opaque origins, the corresponding browser rules must be applied instead of forcing them into the eTLD+1 formula. In common local development setups, two ports on the same `http://localhost` can be **same-site yet cross-origin**; `localhost` and `127.0.0.1` should not be treated as the same site.

## 3. URL Classification: Reference Table

Taking `https://app.example.com:443/dashboard` as the **baseline URL**:

| Compared URL | Same-origin? | Schemeful same-site? | Reason |
| --- | :---: | :---: | --- |
| `https://app.example.com/settings` | Yes | Yes | Only the path differs |
| `https://app.example.com:443/api` | Yes | Yes | Default HTTPS port is still 443 |
| `https://app.example.com:8443/api` | No | Yes | Different port changes origin, does not change site |
| `https://api.example.com/data` | No | Yes | Different subdomain, same `https` and `example.com` |
| `https://example.com/` | No | Yes | Different host, same registrable domain |
| `http://app.example.com/` | No | **No** | HTTP scheme differs from HTTPS |
| `http://api.example.com/` | No | **No** | Even with same domain, scheme differs |
| `https://app.other-example.com/` | No | No | Different registrable domain |
| `https://app.example.com.attacker.test/` | No | No | Actual host sits under `attacker.test`, despite containing `example.com` |

Local development cases:

| Two URLs | Origin relationship | Site relationship in typical cases |
| --- | --- | --- |
| `http://localhost:3000` and `http://localhost:4000` | Cross-origin | Same-site |
| `http://localhost:3000` and `https://localhost:3000` | Cross-origin | Cross-site due to scheme |
| `http://localhost:3000` and `http://127.0.0.1:3000` | Cross-origin | Cross-site |
| `https://shop.example.co.uk` and `https://api.example.co.uk` | Cross-origin | Same-site because registrable domain is `example.co.uk` |

When analyzing a real request, **do not look only at the destination URL**: you must also determine which document initiated it, whether that document sits inside an iframe, and which policy the browser is applying. The term *site for cookies* has additional rules explained below.

## 4. Why Was Scheme Added to the Definition of Same-Site?

HTTP and HTTPS offer different levels of transport protection. If they were treated as the same site based solely on hostname, a less-trusted HTTP page could be treated like an HTTPS page when the browser evaluates cookie-sending context.

Example:

```text
Initiating page: http://app.example.com
Target API:      https://api.example.com

Under schemeless site: (example.com) == (example.com)
Under schemeful site:  (http, example.com) != (https, example.com)
Result: cross-site
```

Classifying this as cross-site prevents mechanisms like `SameSite` from inadvertently treating a request originating over HTTP as equivalent to one from HTTPS merely because they share a registrable domain. **Schemeful same-site does not upgrade HTTP to HTTPS, does not encrypt data on its own, and does not replace authentication.** It changes how site relationships are evaluated so that site-based policies can make stricter decisions.

```mermaid
flowchart TD
    A["Initiating page URL"] --> AS["Determine scheme + site"]
    B["Target resource URL"] --> BS["Determine scheme + site"]
    AS --> C{"Are the two schemeful sites<br/>equivalent?"}
    BS --> C
    C -->|Yes| S["Same-site<br/>continue checking cookie scope<br/>and other conditions"]
    C -->|No| X["Cross-site<br/>apply cross-site rules<br/>such as cookie SameSite"]
```

The diagram above illustrates the basic comparison. With **iframes and complex navigation chains**, the site used to decide cookie transmission also depends on ancestor context, so a URL that “looks same-site” can still face cross-site restrictions.

## 5. Direct Impact: `SameSite` Cookies

Session cookies are typically set by the server using `Set-Cookie`; the browser decides whether a cookie is stored/sent on subsequent requests. The **`SameSite`** attribute uses the site relationship to restrict cookie sending in cross-site contexts.

Example of a session cookie over HTTPS:

```http
Set-Cookie: __Host-session=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

In this example:

- `Secure`: only send the cookie over a secure connection context per browser rules.
- `HttpOnly`: JavaScript cannot read the cookie via `document.cookie`.
- `SameSite=Lax`: restricts sending the cookie in certain cross-site contexts.
- `__Host-` prefix: requires the cookie to have `Secure`, `Path=/`, and **no `Domain`**. The cookie is thus bound to the setting host, though the *same-site* condition remains a separate check.

**SameSite does not replace cookie scope.** Before a cookie can be sent, the browser must also verify matching host/domain, path, expiration, Secure, storage/third-party cookie policies, request context, and other restrictions. Being same-site does **not** mean every cookie from subdomain A will automatically be sent to subdomain B.

### 5.1. How Do `Strict`, `Lax`, and `None` Differ?

| Attribute | Primary behavior |
| --- | --- |
| `SameSite=Strict` | Cookie is only sent in contexts considered same-site under the corresponding rules |
| `SameSite=Lax` | Sent in same-site contexts; also typically sent in cross-site **top-level navigations** using **safe** methods (e.g., GET), if other conditions permit |
| `SameSite=None; Secure` | Does not restrict the cookie solely due to site relationship, but still must pass other checks and may be blocked by browser third-party cookie policies |

Some browsers default to `Lax` when a cookie omits `SameSite`, sometimes with a brief exception for certain top-level `POST` requests right after the cookie is set. **Do not rely on this exception or default for CSRF protection**; explicitly declare `SameSite` and enforce server-side checks.

### 5.2. Request and Cookie Matrix

Assume the cookie is valid for the **target host `api.example.com`**, unexpired, and all non-`SameSite` conditions are satisfied. The columns below show **only the effect of `SameSite`**, not a guarantee the cookie will always be sent.

| Initiating page/context → destination | Site relationship | `Strict` | `Lax` | `None; Secure` |
| --- | --- | :---: | :---: | :---: |
| `https://app.example.com` calls `fetch` → `https://api.example.com` | Same-site | Allowed | Allowed | Allowed |
| `http://app.example.com` calls `fetch` → `https://api.example.com` | **Cross-site** due to scheme | Blocked | Blocked | May be allowed |
| `https://external.test` calls `fetch` → `https://api.example.com` | Cross-site | Blocked | Blocked | May be allowed |
| User clicks link from `https://external.test` to `https://api.example.com/page` via top-level GET | Cross-site | Blocked | Usually allowed | May be allowed |
| `https://external.test` submits top-level form `POST` → `https://api.example.com` | Cross-site | Blocked | Typically blocked | May be allowed |
| `https://external.test` embeds `https://api.example.com` in an iframe | Cross-site | Blocked | Blocked | May be allowed |

In the `None; Secure` column, “may be allowed” means **SameSite does not block due to site relationship**; actual cookie delivery still depends on third-party cookie blocking, cookie partitioning, privacy settings, sandboxing, browser policies, and cookie scope. This table does not list browser-specific exceptions.

Notable point: **cross-origin yet same-site** still qualifies under `SameSite=Strict` or `Lax` when the cookie matches the target host. However, **cross-site due to different scheme** can prevent a `Lax` cookie from being sent with `fetch`, even when the registrable domain is identical.

### 5.3. “Site for Cookies” Also Depends on Iframes and Ancestors

When making cookie decisions, browsers do not always compare only the URL of the executing document with the target request URL. The browser also determines **site for cookies** based on the document's context, including its relationship to the top-level document and iframe ancestors.

Example:

```text
https://partner.test                   (top-level page)
└── iframe https://app.example.com     (cross-site to top-level)
    └── fetch https://api.example.com  (same schemeful site as iframe)
```

Looking only at the last two URLs, `app.example.com` and `api.example.com` share the same schemeful site. Yet **the iframe sits inside a cross-site embedding context**; the browser may treat the embedded document's site for cookies as opaque/cross-site, causing `Lax` or `Strict` cookies not to be sent on requests you assumed were “internal.” Cookie partitioning and third-party cookie blocking can introduce further differences.

When debugging cookie issues inside iframes, record the **entire top-level → iframe → request chain**, not just the two directly involved hostnames.

## 6. Same-Site Does Not Grant Response Read Permission: The Separate Role of SOP and CORS

This is a very common misconception:

```text
Page: https://app.example.com
API:  https://api.example.com

Site comparison:   SAME-SITE
Origin comparison: CROSS-ORIGIN (different host)
```

JavaScript from the app page wanting to **read** the API via `fetch` must still comply with SOP/CORS. You cannot skip CORS just because the two services are same-site.

Client-side example:

```js
const response = await fetch("https://api.example.com/profile", {
  credentials: "include"
});

if (!response.ok) throw new Error("Failed to fetch profile");
const profile = await response.json();
```

For cross-origin `fetch`, the default credentials mode is `same-origin`. Therefore, if the browser needs to send cookies to a cross-origin API, you must deliberately specify `credentials: "include"`. Whether cookies are sent is still determined by `SameSite`, cookie scope, and browser policies.

The API must return appropriate CORS headers when permitting the frontend to read credentialed responses:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

Do not use `Access-Control-Allow-Origin: *` for JavaScript to read credentialed CORS responses; browsers reject the combination of wildcard and credentials.

Clearly distinguish three questions:

| Question | Relevant mechanism |
| --- | --- |
| Do two URLs share the same origin? | Compare scheme + host + port |
| Is the request accompanied by login cookies? | Cookie scope, `SameSite`, credentials mode, Secure, browser policy |
| Can JavaScript read the cross-origin response? | SOP and CORS policy enforced by the browser |

Even when CORS permits reading responses, the server must still **authenticate and authorize**. CORS is not a login system.

## 7. Schemeful Same-Site and CSRF: Boundaries That Cannot Be Ignored

**Cross-Site Request Forgery (CSRF)** occurs when another party causes an authenticated user's browser to send a state-changing request to an application, using credentials automatically attached by the browser while the server fails to verify legitimate intent.

Schemeful same-site helps restrict some cookies from attaching to cross-site requests; however, it is **not a complete CSRF defense**:

1. **Same-site does not mean equal trust.** A subdomain managed by a partner or compromised via takeover can be *same-site yet cross-origin* with the main app. For example, `https://promo.example.com` and `https://bank.example.com` are normally same-site, so `SameSite=Strict` does not automatically block requests initiated by `promo` to `bank` if cookies match the destination.
2. **`SameSite=Lax` has safe top-level navigation exceptions.** Thus, servers must not use `GET` for state-changing actions.
3. **`SameSite=None` cookies and browser-specific cases** give rise to different cross-site flows.
4. **Non-browser clients** and code executed via XSS inside the application's origin are not blocked by `SameSite` cookies the way a cross-site page is restricted.

For sensitive endpoints such as changing an email, creating a transaction, or changing a password, the server should combine:

- Unpredictable CSRF tokens validated server-side, or a strictly designed equivalent mechanism.
- `Origin` validation against an explicit list of allowed origins; `Referer` can be used appropriately as a fallback signal.
- Analyzing Fetch Metadata (`Sec-Fetch-Site`, `Sec-Fetch-Mode`, `Sec-Fetch-Dest`) when supplied by browsers, with compatible handling for clients that do not send those headers.
- Minimally scoped cookies with appropriate `SameSite`; authentication and authorization on every action.

**Do not equate “same-site” with “trusted.”** If an application has subdomains without uniform governance, automatically allowing every `Sec-Fetch-Site: same-site` request can let attacks from untrusted subdomains slip through.

### What Can Fetch Metadata Observe?

On many requests from modern browsers, the server may receive one of these values:

```http
Sec-Fetch-Site: same-origin
Sec-Fetch-Site: same-site
Sec-Fetch-Site: cross-site
Sec-Fetch-Site: none
```

`same-origin` indicates a same-origin relationship; `same-site` indicates same-site yet cross-origin in the relevant context; `cross-site` indicates a cross-site request context; `none` typically appears on direct user-initiated navigations. This is **browser-generated metadata** for the server to evaluate context, not proof of identity authentication. The rules producing these values can depend on redirect chains, iframes, and request types.

Not every client or browser version sends these headers. Do not treat requests missing Fetch Metadata as having the same trust level as verified legitimate requests.

## 8. Deployment Scenario: Migrating a System from HTTP to HTTPS

Suppose an application is upgrading incrementally:

```text
Transition phase:
  Frontend: http://app.example.com
  API:      https://api.example.com

Completed phase:
  Frontend: https://app.example.com
  API:      https://api.example.com
```

During the transition phase, the frontend and API are **cross-site under schemeful same-site**, even though they share a registrable domain. A `SameSite=Lax` cookie for the API may not be sent in `fetch` calls from the HTTP frontend page. Once both move to HTTPS, the URL pair becomes **same-site**, while remaining **cross-origin**, so CORS requirements continue to apply.

| Observed issue | When HTTP frontend calls HTTPS API | After both frontend and API are HTTPS |
| --- | --- | --- |
| Schemeful site relationship | Cross-site | Same-site |
| Origin relationship | Cross-origin | Cross-origin |
| `SameSite=Lax` cookie on `fetch` | Restricted by SameSite | May be sent if other cookie/credentials conditions match |
| Permission to read API response | Still needs CORS | Still needs CORS |
| Eavesdropping protection for frontend page | HTTP lacks TLS protection | HTTPS protects the connection |

**Reasonable rollout approach:** migrate the frontend and sensitive resources to HTTPS consistently; define redirects, `Secure` cookies, CORS allowlists, and login paths using actual URLs; test iframe/popup flows if applicable; consider HSTS once all required hosts/subdomains are ready. Do not set `SameSite=None` merely as a “quick fix” for cookie issues during migration without understanding why the system has cross-site requests.

Note: HTTP → HTTPS improves transport security, yet **having an HTTP page as the initiator** still creates a different schemeful site boundary than an HTTPS page. Browsers may auto-upgrade certain requests via HSTS; in that case, inspect the **actual upgraded URL** in DevTools.

## 9. Hands-On A: Cross-Origin Yet Same-Site on Localhost

This exercise verifies that **different ports change the origin without changing the site**. Use an installed Node.js runtime. In a dedicated test directory, create `site-lab.js` with:

```js
const http = require("node:http");

const appOrigin = "http://localhost:3000";
const apiOrigin = "http://localhost:4000";

const page = `<!doctype html>
<html lang="en">
<meta charset="utf-8">
<title>Schemeful site demo</title>
<h1>Page http://localhost:3000</h1>
<p>Two ports on localhost are cross-origin yet same-site.</p>
<button id="session">Create demo cookie</button>
<button id="inspect">Read result from API</button>
<pre id="output"></pre>
<script>
  const output = document.querySelector("#output");

  async function callApi(path, method = "GET") {
    try {
      const result = await fetch("http://localhost:4000" + path, {
        method,
        credentials: "include"
      });
      const data = await result.json();
      output.textContent += JSON.stringify(data, null, 2) + "\\n";
    } catch (error) {
      output.textContent += "Request error: " + error.message + "\\n";
    }
  }

  document.querySelector("#session").onclick =
    () => callApi("/session", "POST");
  document.querySelector("#inspect").onclick =
    () => callApi("/inspect");
</script>
</html>`;

http.createServer((req, res) => {
  res.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
  res.end(page);
}).listen(3000, "localhost", () => {
  console.log("App: " + appOrigin);
});

http.createServer((req, res) => {
  res.setHeader("Access-Control-Allow-Origin", appOrigin);
  res.setHeader("Access-Control-Allow-Credentials", "true");
  res.setHeader("Vary", "Origin");

  if (req.url === "/session" && req.method === "POST") {
    // Local HTTP localhost lab only: no real data/sessions.
    res.setHeader(
      "Set-Cookie",
      "lab_session=demo; Path=/; HttpOnly; SameSite=Lax"
    );
  }

  res.setHeader("Content-Type", "application/json; charset=utf-8");
  const cookie = req.headers.cookie || "";
  res.end(JSON.stringify({
    route: req.url,
    origin: req.headers.origin || null,
    secFetchSite: req.headers["sec-fetch-site"] || null,
    cookieReceived: cookie.split(";").some(
      part => part.trim() === "lab_session=demo"
    )
  }));
}).listen(4000, "localhost", () => {
  console.log("API: " + apiOrigin);
});
```

Run in the directory containing the file:

```bash
node site-lab.js
```

Open `http://localhost:3000`, open **DevTools → Network** and **Application/Storage → Cookies**, click **Create demo cookie**, and then click **Read result from API**.

**What to observe:**

1. Requests to `localhost:4000` are **cross-origin** because the port differs. On browsers supporting Fetch Metadata, `Sec-Fetch-Site` is typically `same-site`.
2. The API response returns CORS headers for `http://localhost:3000`; if you remove `Access-Control-Allow-Origin`, JavaScript will not be able to read the response even though the request may have reached the API.
3. After setting the `SameSite=Lax` cookie, `GET /inspect` can send `lab_session` because the two URLs share the same schemeful site and the call uses `credentials: "include"`.
4. The non-`Secure` HTTP cookie in this exercise is **dummy data for a local environment**. When deploying real login sessions, you need HTTPS, `Secure`, `HttpOnly`, and server-side CSRF checks.
5. **Cookies are not isolated by port.** A host-only cookie for `localhost` can apply across other ports on the same host, unlike JavaScript origins. Never use two ports as two independent cookie security domains.

Change `credentials: "include"` back to the default (`same-origin`) and retry: JavaScript may still complete the API call from a CORS standpoint if allowed by the server, but cookies for this cross-origin request will no longer be sent under the default credentials mode. Use a separate window or clear the lab cookie before retesting if state already exists.

### Hands-On B: Different Schemes on the Same Hostname

The next test requires **an HTTPS server with a valid certificate trusted by the browser** (you can use a trusted development certificate generated by an internal tool). Use:

```text
Initiating page: http://localhost:3000
Target API:      https://localhost:4443
```

On the HTTPS API, set an appropriate `Secure; HttpOnly; SameSite=Lax` cookie and create an endpoint returning only a boolean indicating whether the browser sent the cookie. Try `fetch(..., { credentials: "include" })` from the HTTP page, then switch the initiating page to HTTPS on another port and try again. Verify the appropriate CORS allowlist in each run.

| Test | Expected schemeful site relationship | Observed `Lax` cookie behavior over `fetch` |
| --- | --- | --- |
| `http://localhost:3000` → `https://localhost:4443` | Cross-site | Normally restricted by SameSite |
| `https://localhost:3000` → `https://localhost:4443` | Same-site | May be sent if cookie scope, credentials, and other rules permit |

This is an **optional extension experiment**; do not modify the lab file to fake HTTPS over HTTP, and do not bypass TLS certificate warnings to treat it as a valid production result. Some browsers have special-case exceptions for `localhost`, so perform similar verification on development hostnames with trusted HTTPS if you need conclusions for production environments.

## 10. Common Mistakes and How to Spot Them

| Common misconception | Correct understanding |
| --- | --- |
| “Sharing `example.com` means same-origin.” | Different subdomains are still cross-origin; being same-site does not exempt SOP. |
| “Different port means different site.” | Port belongs to origin, and normally **not** to schemeful site. |
| “HTTP and HTTPS on the same host are same-site.” | Different schemes are **cross-site** under schemeful same-site. |
| “To find the site, just take the last two hostname labels.” | Registrable domain requires the Public Suffix List; e.g., `example.co.uk`. |
| “`SameSite=Strict` only allows same-origin requests.” | `Strict` checks site; cross-origin yet same-site requests can still send eligible cookies. |
| “CORS allows cookies to be sent.” | CORS controls response read access; cookies are also governed by credentials mode, SameSite, scope, and browser policy. |
| “SameSite=Lax blocks all CSRF.” | `Lax` has safe top-level navigation exceptions; the same site may also contain untrusted subdomains. |
| “If two URLs are same-site, their cookies will be identical.” | Cookies also have domain/host/path and flags; site is an additional condition. |
| “An iframe from `app.example.com` calling `api.example.com` is always treated as same-site for cookies.” | Cross-site top-level/ancestor context and partitioning can change cookie handling. |
| “`Sec-Fetch-Site: same-site` means the request is safe.” | It is a context signal, not authentication; same-site subdomains can still be controlled by untrusted parties. |

## 11. Scenario Exercise: Designing Cookies for a Multi-Subdomain App

**Context:** A company operates `https://shop.example.com` (UI), `https://api.example.com` (API), `https://promo.example.com` (campaign page developed by a third party), and `https://help.example.net` (help site). The API uses session cookies and has an endpoint to change a shipping address.

Work through these steps:

1. Build a **same-origin/same-site/cross-site** matrix across the four URLs; point out which page is same-site yet **should not be implicitly trusted**.
2. Design a host-only session cookie for the API, such as `__Host-session` over HTTPS, and explain why `Domain=.example.com` expands cookie scope unnecessarily.
3. Write a CORS configuration allowing `shop.example.com` to read credentialed API responses while denying JavaScript on `promo.example.com` from reading sensitive data when unauthorized.
4. Design CSRF protection for the address-change endpoint: server-verified tokens, `Origin` checks, and authorization checks. Explain why `promo.example.com` is a case that must be accounted for even though it is same-site.
5. Analyze two deployment stages: `http://shop.example.com` calling `https://api.example.com`, followed by `https://shop.example.com` calling the same API. Predict the impact of schemeful same-site on `Lax` cookies.
6. Try embedding the app in an iframe on `help.example.net` and record the cookie status; if integration is genuinely required, evaluate proper communication and framing design instead of unconditionally relaxing `SameSite`.

**Sample report table:**

| Test flow | Origin/site | Expected cookie | Does browser let JS read response? | Does server allow action? | Evidence |
| --- | --- | --- | --- | --- | --- |
| Shop HTTPS → API HTTPS | Cross-origin, same-site | Depends on scope, credentials, SameSite | Depends on CORS | Depends on auth/authorization | Network + headers |
| Shop HTTP → API HTTPS | Cross-origin, cross-site | `Lax` restricted on `fetch` | Depends on CORS | Depends on auth/authorization | Network + Cookies |
| Promo HTTPS → API HTTPS | Cross-origin, same-site | May be sent | No if CORS denies reading | Must reject invalid sensitive requests | Network + server logs |
| Help → iframe Shop → API | Has cross-site embedding chain | Must test per site for cookies/third-party policy | Depends on CORS | Depends on auth/authorization | Frame tree + Network |

**Passing criteria** are achieved when you can explain each outcome at the exact right layer: site comparison, cookie scope and SameSite, CORS read access, or server rejection from security checks. Returning HTTP 200, Console reporting a CORS error, or a cookie being absent are distinct phenomena that must be recorded with separate evidence.

## 12. Self-Check Questions

**Question 1.** Do `https://app.example.com:8443` and `https://api.example.com` share the same origin and the same site?  
**Answer:** Cross-origin (different hosts and potentially ports), yet same schemeful site `(https, example.com)`.

**Question 2.** How do `http://app.example.com` and `https://app.example.com` differ when evaluating `SameSite` cookies?  
**Answer:** They have different schemeful sites and are thus treated as cross-site in corresponding checks; `Lax` and `Strict` may restrict cookies on `fetch` calls between these two URLs.

**Question 3.** Why are `https://shop.example.co.uk` and `https://api.example.co.uk` normally same-site?  
**Answer:** The public suffix is `co.uk`; the shared registrable domain is `example.co.uk`; both schemes are `https`.

**Question 4.** Does a `fetch` from `https://app.example.com` to `https://api.example.com` include cookies by default because they are same-site?  
**Answer:** No. The two URLs are cross-origin; `fetch` defaults to credentials mode `same-origin`. You must choose `credentials: "include"` if appropriate, and the cookie must pass all applicable checks.

**Question 5.** Does `SameSite=Strict` protect an email-change endpoint from a compromised same-site subdomain?  
**Answer:** Not completely. A subdomain with the same scheme/site can initiate requests treated as same-site; the endpoint needs CSRF tokens, origin checks, and server-side authorization.

**Question 6.** Why might an iframe at `https://app.example.com` inside `https://partner.test` fail to send a `Lax` cookie to `https://api.example.com`?  
**Answer:** The iframe's site for cookies is affected by the cross-site top-level/ancestor context, and browsers may also block or partition third-party cookies.

**Question 7.** If Network shows `Sec-Fetch-Site: same-site` while Console reports a CORS error, is that a contradiction?  
**Answer:** No. Same-site and same-origin are two separate comparisons; CORS applies to cross-origin response read permission.

### Key Takeaways

**Schemeful same-site = same scheme and same site under registrable domain rules (with special host cases handled separately).** Ports normally do not change the site; **HTTP differs from HTTPS** even on the same hostname. Same-site results affect policies such as `SameSite` cookies, yet do not grant cross-origin DOM/response read permission and do not guarantee a request is safe. When designing real applications, always verify separately: **origin → site for cookies → cookie scope → CORS → server-side authentication, authorization, and CSRF**.
