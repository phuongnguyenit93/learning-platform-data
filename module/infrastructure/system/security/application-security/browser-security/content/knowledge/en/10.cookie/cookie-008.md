# The Cookie SameSite Attribute

> **Chapter:** Cookie  
> **Topic:** SameSite attribute  
> **Module:** `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` — analyzing security boundaries between the browser, origin, cookie, and web application to understand Same-Origin Policy, CORS, and isolation mechanisms; practicing XSS, CSRF, and clickjacking defenses using CSP, Trusted Types, security headers, and verifying real-world behavior.

## Learning objectives

After this lesson, you will be able to:

1. Explain how the `SameSite` attribute controls cookie sending in same-site and cross-site contexts.
2. Distinguish `Strict`, `Lax`, and `None`, including default behavior when the attribute is omitted.
3. Determine sites according to schemeful site rules and understand why same-site is not equivalent to same-origin.
4. Analyze the effect of `SameSite` on POST forms, top-level navigations, iframes, subresources, and `fetch`.
5. Recognize the limitations of SameSite in preventing CSRF, especially with same-site sibling subdomains.
6. Choose appropriate cookie configurations and verify behavior using DevTools and a localhost lab.

## 1. What problem does SameSite solve?

Cookies are usually attached automatically by the browser to requests matching cookie scope. This is convenient for login sessions: users do not have to re-submit passwords on every request. Yet this automatic behavior creates conditions for **Cross-Site Request Forgery (CSRF)**.

For example, a user is logged into `https://bank.example.test`. Another site can construct a form that sends a request to the bank. If the browser automatically attaches the session cookie and the server checks only for a valid cookie, the request can alter data even though the user did not intentionally perform that action.

The **SameSite** attribute lets the server instruct the browser when cookies should be sent based on the **site of the initiating context** versus the destination site:

- `Strict`: restricts cookies to same-site contexts.
- `Lax`: allows same-site and certain safe cross-site top-level navigations.
- `None`: applies no SameSite restriction to cross-site contexts; modern browsers require pairing with `Secure`.

SameSite is a CSRF risk-mitigation layer, not an authentication or authorization mechanism. Nor does it replace CSRF tokens, `Origin` checks, Fetch Metadata, or server-side validation.

## 2. Cookies are sent based on multiple conditions

Example server setting a session cookie:

```http
Set-Cookie: __Host-session=<random-value>; Path=/; Secure; HttpOnly; SameSite=Lax
```

The browser sends the cookie only when the request simultaneously satisfies all relevant conditions:

1. **Host/Domain:** the request host matches a host-only cookie or falls within the `Domain` scope.
2. **Path:** the request path matches `Path`.
3. **Secure:** if the cookie has `Secure`, the request must use a channel the browser considers secure.
4. **Lifetime:** the cookie has not expired or been deleted.
5. **SameSite:** the request context is permitted under `Strict`, `Lax`, or `None`.
6. **Browser policy:** the browser may block or partition third-party cookies according to privacy settings.

`SameSite` does not replace `Domain` or `Path`. A host-only cookie of `shop.example.test` is not automatically sent to `api.example.test` merely because the two URLs are same-site. Conversely, `localhost` cookies are not isolated by port; a cookie matching host/path can be sent to both `localhost:3000` and `localhost:4000`.

### 2.1. Where is the SameSite attribute set?

The server sets SameSite in the `Set-Cookie` header:

```http
Set-Cookie: session_id=abc123; Path=/; HttpOnly; Secure; SameSite=Strict
```

JavaScript cannot read `HttpOnly` attributes and cannot inspect full cookie attributes via `document.cookie`. Session cookies should be issued by the server with appropriate attributes; `document.cookie` cannot set `HttpOnly`.

### 2.2. A session configuration usable in production

```http
Set-Cookie: __Host-session=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Meaning:

- `__Host-` requires the cookie to have `Secure`, `Path=/`, and no `Domain`; thus the cookie stays bound to the issuing host.
- `Secure` restricts cookie transmission to secure channels.
- `HttpOnly` prevents JavaScript from directly reading the cookie value.
- `SameSite=Lax` reduces cookie sending in many cross-site contexts while still permitting certain safe top-level navigations.

This is a generally reasonable starting point for traditional web sessions. Applications need to evaluate login, payment, SSO, and iframe flows to pick Strict, Lax, or None appropriately.

## 3. Three values: Strict, Lax, and None

### 3.1. Behavior comparison

| Request context | `SameSite=Strict` | `SameSite=Lax` | `SameSite=None; Secure` |
|---|---:|---:|---:|
| Normal same-site request | Sent if cookie scope matches | Sent if cookie scope matches | Sent if cookie scope matches |
| Cross-site top-level navigation via GET | Not sent | Usually sent | May be sent |
| Cross-site POST form | Not sent | Not sent | May be sent |
| Cross-site `fetch`/XHR | Not sent | Not sent | May be sent |
| Cross-site image, script, or subresource | Not sent | Not sent | May be sent |
| Cross-site iframe | Not sent | Not sent | May be sent |

"May be sent" always assumes other conditions hold: host/domain, path, Secure, credentials mode, and third-party cookie policy. `SameSite=None` does not guarantee browsers will allow third-party cookies in every configuration.

### 3.2. Strict: strictly in same-site contexts

`SameSite=Strict` has the strongest restriction. Cookies are not sent on cross-site requests, even when the user clicks a GET link from another website to visit the application.

For example, a user has an active session cookie for `https://account.example.test` and clicks a link from `https://news.other.test`:

- The browser navigates to the account page.
- The navigation request has a cross-site initiating origin.
- The `Strict` cookie is not sent on that request.
- Once the account page loads and the user continues interacting same-site, the cookie can be sent on subsequent requests.

This can make login flows or inbound external links appear as if the user is logged out on the initial page load. Strict suits applications prioritizing minimal cross-site cookie transmission that can accept that UX impact.

### 3.3. Lax: allows safe top-level navigations

`SameSite=Lax` still restricts cookies in cross-site requests such as POST forms, iframes, images, or `fetch`, but allows cookies in **cross-site top-level navigations using safe methods**, most commonly GET.

For example, a user clicks a link from another website to an order history page:

```html
<a href="https://shop.example.test/orders">View orders</a>
```

The browser can send the Lax cookie on a top-level GET navigation. However, GET endpoints must not be designed to change state. Reading data or rendering pages is appropriate; canceling orders, transferring funds, or changing email addresses must use appropriately protected operations.

Lax does not mean every cross-site GET request receives cookies. `fetch` GET, image GET, and iframe GET are resource/subresource requests, not top-level navigations.

### 3.4. None: allows cookies in cross-site contexts

When a product genuinely requires cookies in cross-site iframes or requests, you can use:

```http
Set-Cookie: embed_session=<opaque-id>; Path=/; Secure; HttpOnly; SameSite=None
```

Modern browsers require `SameSite=None` to be paired with `Secure`; without Secure, the cookie may be rejected. Even when configured properly, third-party cookie blocking, partitioned storage, or privacy settings can still prevent the cookie from being sent.

Choose None only when product flows need cross-site cookies and risks have been assessed. Consider short-lived tokens, federated login mechanisms, or partitioned cookies if the embedding model fits; do not default all session cookies to None.

## 4. Same-site and same-origin are two distinct boundaries

For HTTP(S) URLs, an **origin** is defined by scheme, hostname, and port. A **schemeful site** is typically defined by scheme and registrable domain (eTLD+1) based on the Public Suffix List.

| URL A | URL B | Relationship |
|---|---|---|
| `https://app.example.test` | `https://api.example.test` | Same-site, cross-origin |
| `https://app.example.test:443` | `https://app.example.test:8443` | Same-site, cross-origin |
| `https://app.example.test` | `http://app.example.test` | Cross-site, cross-origin due to differing scheme |
| `https://app.example.test` | `https://evil.test` | Cross-site, cross-origin |
| `http://localhost:3000` | `http://localhost:4000` | Same-site, cross-origin |
| `http://localhost:3000` | `http://127.0.0.1:4000` | Cross-site, cross-origin |

This explains an important scenario: `https://marketing.example.test` can submit a form to `https://account.example.test`. The two origins differ, yet they remain same-site. Strict/Lax cookies can be sent because SameSite evaluates site, whereas SOP still forbids marketing scripts from reading the account DOM.

**Do not use SameSite to replace origin boundaries.** A compromised subdomain, untrusted content hosting, or a legacy app with vulnerabilities can still issue same-site requests to another application.

## 5. How does request context affect SameSite?

The browser does not compare only the source URL against the destination URL. It also evaluates the **site for cookies** of the browsing context, including the top-level document and ancestors in the frame tree.

### 5.1. Top-level navigation and subresources

| Action | Request type | Cross-site Lax |
|---|---|---|
| User clicks a GET link to another site | Top-level navigation | Usually sent |
| Another site submits a POST form to another site | Top-level navigation via POST | Not sent |
| Another site loads an image from another site | Subresource | Not sent |
| Another site calls `fetch` to another site | Fetch/XHR | Not sent |
| Another site embeds an iframe from another site | Nested browsing context | Not sent |
| Same-site page calls a same-site endpoint | Same-site request | Sent if cookie scope matches |

With nested iframes, a cross-site ancestor can cause the context to be treated as cross-site, even if the current frame requests a resource whose hostname is same-site with the frame itself. Thus, when investigating why cookies are not sent in an embedded widget or payment flow, examine the entire frame tree and top-level site.

### 5.2. Redirects and methods

Navigations can pass through multiple redirects. Evaluating cookies requires checking the navigation context, method, and sites in the chain—do not infer solely from the final URL. For example, a login callback using POST from an identity provider may not receive Lax cookies the way a top-level GET callback does.

When designing SSO or payment callbacks, test actual flows on target browsers. Protect callbacks with state/nonce, PKCE, or appropriate protocol validation; do not downgrade all cookies to None just to mask a flow bug.

### 5.3. Fetch credentials are an independent condition

Even when two URLs are same-site, `fetch` defaults to `credentials` mode `same-origin`. If a page calls a **different origin** and wants the browser to consider sending cookies, it must specify:

```js
const response = await fetch('https://api.example.test/profile', {
  credentials: 'include',
});
```

Cookies are sent only if host/domain, path, Secure, SameSite, and browser policies all permit. If JavaScript wants to read the cross-origin response, the API must also configure CORS properly:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

`SameSite` does not grant CORS permissions; CORS likewise does not let cookies bypass SameSite or third-party cookie blocking.

## 6. SameSite reduces CSRF but does not eliminate CSRF

### 6.1. Cross-site POSTs typically do not carry Strict/Lax cookies

Suppose a user is logged in at `https://bank.example.test`. An attacker controls `https://evil.test` and creates a form:

```html
<form action="https://bank.example.test/change-email" method="POST">
  <input type="hidden" name="email" value="attacker@example.test">
  <button type="submit">Continue</button>
</form>
```

When the user submits the form, the request is a cross-site POST. Strict and Lax cookies are normally not attached. This is why SameSite mitigates one layer of CSRF.

### 6.2. Same-site sibling subdomains can still cause CSRF

Suppose:

- Account application: `https://account.example.test`.
- Content subdomain: `https://blog.example.test`.
- Both hosts share the schemeful site `https://example.test` yet are cross-origin.

If `blog` is taken over or allows untrusted content, that page can submit a POST form to `account`. Strict/Lax cookies of `account` can be sent because the request is **same-site**. SOP stops `blog` from reading `account`'s DOM, yet does not stop all form requests from being sent.

Therefore, the backend needs:

1. A session-bound CSRF token or an equivalent properly designed anti-CSRF mechanism.
2. `Origin` checks (and `Referer` where appropriate) for sensitive operations.
3. Fetch Metadata such as `Sec-Fetch-Site` to supplement rejecting cross-site requests; consider rejecting untrusted `same-site` on sensitive endpoints.
4. Independent authentication and authorization on every endpoint; do not treat a valid cookie as proof of user intent.
5. Never using GET to change state.

### 6.3. XSS can still use the active login session

SameSite does not stop an XSS script running inside a valid origin from sending same-site requests. `HttpOnly` prevents JavaScript from reading session cookies directly, yet malicious scripts can still call APIs using the browser and existing session. Combine output encoding, sanitizers when HTML is needed, CSP, Trusted Types, and server checks.

### 6.4. Non-browser clients are not forced to obey SameSite

SameSite is a policy enforced by user agents/browsers when sending cookies. A custom HTTP client can send arbitrary Cookie headers. Therefore, the server must not treat SameSite as an authorization mechanism or proof that a request came from a legitimate browser.

## 7. Default value when SameSite is omitted

In modern browsers, cookies omitting `SameSite` are generally treated similarly to `Lax` by default. However, there is an important compatibility detail to know:

- Some browsers apply a **Lax-allowing-unsafe** mode to cookies where the application **omitted SameSite** and the browser assigned the default state.
- This mode can allow certain cross-site top-level navigations using unsafe methods (such as POST) within a short window after the cookie is created; common implementations use a window of around two minutes.
- This exception does not apply as a general allowance for cookies explicitly declared `SameSite=Lax`.

Do not rely on default behavior or compatibility windows to protect endpoints. Declare SameSite explicitly and implement independent CSRF protection.

## 8. Choosing SameSite for different application types

| Scenario | Starting choice | What to verify |
|---|---|---|
| Traditional web app, first-party session | `Lax` | Links from external sites, POST forms, OAuth callbacks |
| Internal app prioritizing cross-site restriction without relying on inbound navigation | `Strict` | Opening links from email, SSO, and login UX |
| Embedded widget/app requiring cookies in cross-site iframes | `None; Secure` when genuinely required | Third-party cookie blocking, partitioning, CSRF, and tokens |
| API called from cross-origin yet same-site frontend | Often a Lax cookie suffices | `credentials: 'include'`, CORS, and cookie host/domain scope |
| Service embedded by many external websites | Avoid shared session cookies if possible | Partitioned cookies, short-lived tokens, or alternative auth designs |

Key principles:

- Declare `SameSite` explicitly rather than relying on defaults.
- Use `Secure` for sensitive cookies in production and serve over HTTPS.
- Use `HttpOnly` for session cookies to restrict direct JavaScript access.
- Avoid broad `Domain`; consider the `__Host-` prefix to bind session cookies to the host.
- Use `Strict` when UX and navigation flows permit; `Lax` is usually the balance point for first-party apps.
- Use `None` only when cross-site cookies are needed and browser privacy policies have been tested.
- Protect against CSRF on the server even when Strict is used.

## 9. Practice: verifying SameSite in the browser

This lab uses Node.js with no external libraries. We create:

- A test app on port `3000`.
- A cookie-receiving server on `localhost:4000`.
- `http://localhost:3000` and `http://localhost:4000` are **same-site yet cross-origin** because their ports differ.
- `http://127.0.0.1:3000` and `http://localhost:4000` are **cross-site and cross-origin**.

The server sets two host-only cookies, `Strict` and `Lax`. Then we compare same-site/cross-origin POST forms, cross-site POST forms, and cross-site top-level GET navigations.

> The lab uses loopback HTTP and intentionally omits `Secure` to observe Strict/Lax locally. This is an educational setup; production session cookies must use HTTPS and `Secure`. The lab does not simulate `SameSite=None` because that attribute requires Secure and is subject to browser-specific third-party cookie policies.

### Step 1 — Create `samesite-lab.cjs`

```js
const http = require('node:http');

const homePage = `<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>SameSite lab</title></head>
<body>
  <h1>SameSite attribute lab</h1>
  <p>First open the setup page on localhost to create Strict and Lax cookies.</p>
  <p><a href="http://localhost:4000/setup">Open cookie setup</a></p>
  <p>Then try the two initiator pages:</p>
  <ul>
    <li><a href="http://localhost:3000/attack">localhost:3000 (same-site with victim)</a></li>
    <li><a href="http://127.0.0.1:3000/attack">127.0.0.1:3000 (cross-site with victim)</a></li>
  </ul>
</body>
</html>`;

const attackPage = `<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>SameSite request test</title></head>
<body>
  <h1>Send requests to localhost:4000</h1>
  <p id="source"></p>
  <p>
    The current page and victim can be same-site or cross-site.
    Inspect cookie results at the destination page and server logs.
  </p>
  <form action="http://localhost:4000/action-post" method="POST">
    <input type="hidden" name="action" value="demo">
    <button type="submit">Submit POST form to victim</button>
  </form>
  <p>
    <a href="http://localhost:4000/action-get">
      Top-level GET navigation to victim
    </a>
  </p>
  <script>
    document.querySelector('#source').textContent =
      'Source origin: ' + location.origin;
  </script>
</body>
</html>`;

function sendHtml(res, body, extraHeaders = {}) {
  res.writeHead(200, {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'no-store',
    ...extraHeaders,
  });
  res.end(body);
}

http.createServer((req, res) => {
  if (req.url === '/') return sendHtml(res, homePage);
  if (req.url === '/attack') return sendHtml(res, attackPage);
  res.writeHead(404);
  res.end('Not found');
}).listen(3000, '0.0.0.0', () => {
  console.log('App: http://localhost:3000');
  console.log('App: http://127.0.0.1:3000');
});

function cookieReport(req) {
  const cookieNames = new Set(
    (req.headers.cookie || '').split(';').map((part) => part.trim())
  );
  return {
    strictCookieSent: cookieNames.has('strict_demo=1'),
    laxCookieSent: cookieNames.has('lax_demo=1'),
    secFetchSite: req.headers['sec-fetch-site'] || '(not sent by browser)',
    origin: req.headers.origin || '(no Origin header)',
  };
}

function sendReport(res, report) {
  res.writeHead(200, {
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store',
  });
  res.end(JSON.stringify(report, null, 2));
}

http.createServer((req, res) => {
  if (req.method === 'GET' && req.url === '/setup') {
    return sendHtml(res, `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Cookie setup</title></head>
<body>
  <h1>Test cookies created</h1>
  <p>strict_demo and lax_demo are host-only cookies on localhost.</p>
  <p><a href="http://localhost:3000/attack">Test same-site from localhost</a></p>
  <p><a href="http://127.0.0.1:3000/attack">Test cross-site from 127.0.0.1</a></p>
</body></html>`, {
      'Set-Cookie': [
        'strict_demo=1; Path=/; HttpOnly; SameSite=Strict',
        'lax_demo=1; Path=/; HttpOnly; SameSite=Lax',
      ],
    });
  }

  if (req.method === 'GET' && req.url === '/action-get') {
    const report = cookieReport(req);
    console.log('GET /action-get', report);
    return sendReport(res, report);
  }

  if (req.method === 'POST' && req.url === '/action-post') {
    let body = '';
    req.setEncoding('utf8');
    req.on('data', (chunk) => { body += chunk; });
    req.on('end', () => {
      const report = { ...cookieReport(req), body };
      console.log('POST /action-post', report);
      return sendReport(res, report);
    });
    return;
  }

  res.writeHead(404);
  res.end('Not found');
}).listen(4000, '0.0.0.0', () => {
  console.log('Victim: http://localhost:4000/setup');
});
```

Run:

```sh
node samesite-lab.cjs
```

Open `http://localhost:4000/setup` first so the browser stores both cookies. The cookies are created in the first-party top-level context of the `localhost` host.

### Step 2 — Test same-site yet cross-origin

1. Open `http://localhost:3000/attack`.
2. This page and the victim `http://localhost:4000` have different ports so they are **cross-origin**, yet share the same scheme and hostname so they are **same-site**.
3. Click **Submit POST form to victim**.
4. Observe the response page and terminal: the browser typically sends both `strict_demo` and `lax_demo`. The `Sec-Fetch-Site` header is typically `same-site`.

This is a critical point: SameSite does not block requests from a different origin if that origin is same-site. In practice, sibling subdomains can create a similar risk.

### Step 3 — Test cross-site POST

1. Open `http://127.0.0.1:3000/attack`.
2. The source hostname is `127.0.0.1`, and the destination is `localhost`. This is cross-site.
3. Click **Submit POST form to victim**.
4. Observe the response and logs: in browsers supporting Fetch Metadata, `Sec-Fetch-Site` is typically `cross-site`; Strict and Lax cookies are not sent in cross-site POSTs.

### Step 4 — Test top-level GET navigation

Still on `http://127.0.0.1:3000/attack`, click the link **Top-level GET navigation to victim**. The browser navigates the tab to `localhost:4000/action-get`:

- The Strict cookie is not sent.
- The Lax cookie is typically sent because this is a cross-site top-level navigation using GET.

Compare with the POST in the previous step to see that Lax permits one safe navigation case, not every cross-site request.

### Step 5 — Inspect cookies in DevTools

Open **Application/Storage → Cookies → http://localhost** and inspect the SameSite, HttpOnly, Path, and Domain columns. In **Network**, select requests to `localhost:4000` and check Request Headers/Cookies or the Cookies tab to see which cookies were sent and the reason a cookie was blocked if the browser provides that info.

Cookies with `HttpOnly` do not appear in `document.cookie`; this does not stop the browser from automatically attaching them to requests. Try deleting the cookies or changing the SameSite values in the server and re-running setup to repeat the experiment.

## 10. Troubleshooting SameSite issues

When cookies are not sent in login flows, iframes, or API requests:

1. **Identify source and destination sites:** are their schemeful sites identical? Do scheme, subdomain, or public suffix differ?
2. **Check top-level site and ancestors:** was the request triggered from the main page, nested iframes, or redirects? Is there a cross-site ancestor?
3. **Identify request type:** top-level GET navigation, POST, form, image, iframe, or `fetch`? Lax has an exception only for certain safe top-level navigations.
4. **Check cookie attributes:** is SameSite explicitly declared? Does None have Secure? Is the cookie unexpired and matching Domain/Path/Secure?
5. **Check credentials mode:** does a `fetch` to a different origin set `credentials: 'include'`?
6. **Check privacy policies:** is the browser blocking third-party cookies or partitioning storage?
7. **Inspect DevTools and server logs:** was the cookie blocked by the browser? Did the request actually reach the server? What is the value of `Sec-Fetch-Site`?
8. **Evaluate server-side CSRF:** are tokens, Origin/Referer, Fetch Metadata, authentication, and authorization verified?

| Symptom | Possible cause | How to check |
|---|---|---|
| User clicks an external link yet page does not recognize session | Strict cookie skipped on cross-site navigation | Try Lax and verify callback UX |
| POST form from another site lacks cookies | SameSite Strict/Lax is working | Check cookie block reason and source site |
| Lax cookie present in GET navigation but absent in fetch GET | Fetch is not a top-level navigation | Compare request types in Network |
| Strict cookie still present in request from subdomain | Both hosts are same-site | Check schemeful site and `Sec-Fetch-Site` |
| None cookie missing inside iframe | Missing Secure or third-party cookies blocked | Check Set-Cookie, HTTPS, and privacy settings |
| Cross-origin fetch does not send cookie even though same-site | Default credentials mode is same-origin | Use `credentials: 'include'` if needed and configure CORS |
| Cookie present in request yet unauthorized action still occurs | Backend lacks CSRF protection/authorization | Check tokens, Origin, Fetch Metadata, and permissions |

## 11. Self-check questions

**1.** Is a `SameSite=Strict` cookie sent when a user clicks a link from `https://news.other.test` to `https://account.example.test`?  
**Answer:** Not on the initial cross-site navigation request; Strict cookies are sent only in same-site contexts.

**2.** Is a `SameSite=Lax` cookie sent in a cross-site POST form?  
**Answer:** Normally no. Lax allows certain cross-site top-level navigations using safe methods such as GET.

**3.** Which attribute must accompany `SameSite=None` in modern browsers?  
**Answer:** `Secure`; the cookie can still be subject to third-party cookie blocking or partitioning.

**4.** `https://app.example.test` and `https://api.example.test` are cross-origin yet same-site. Can a Strict cookie be sent in a matching request?  
**Answer:** Yes, if cookie scope matches and the browser considers the request context same-site. When using cross-origin fetch, credentials mode must still permit sending cookies.

**5.** Why does SameSite Strict not prevent all CSRF from sibling subdomains?  
**Answer:** Sibling subdomains share the same schemeful site, so requests can be same-site even though cross-origin; the server still needs CSRF tokens and source checks.

**6.** Does `HttpOnly` stop XSS from sending requests with the session cookie?  
**Answer:** No. It prevents scripts from directly reading the cookie value, yet the browser can still automatically attach the cookie to requests generated by the script.

**7.** How does a cookie omitting SameSite behave in modern browsers?  
**Answer:** Typically close to a Lax default. Some browsers have a short-lived Lax-allowing-unsafe compatibility mode for cookies omitting the attribute; do not rely on this exception.

**8.** Why must the server check `Sec-Fetch-Site` and CSRF tokens even when cookies have SameSite?  
**Answer:** SameSite is only one browser-enforced layer and does not block all same-site requests, XSS, or non-browser clients. Tokens and server checks validate requests in the business context.

## Summary

`SameSite` guides browsers in sending cookies based on the relationship between the initiating context's site and the destination site: `Strict` imposes the tightest restriction, `Lax` additionally allows certain safe top-level navigations, and `None; Secure` allows cookies in cross-site contexts when browser policies permit. Same-site differs from same-origin, so sibling subdomains can still issue same-site requests and cause CSRF. Declare attributes explicitly, combine Secure/HttpOnly and appropriate cookie scope, test actual iframe/redirect/fetch flows, and always enforce **CSRF protection, authentication, and authorization on the server**.
