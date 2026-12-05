# Cookie Not Sent Due to Secure, SameSite, Domain, or Path

> **Chapter:** Error Diagnostics  
> **Module:** `SPRING_SECURITY_HTTP_PROTECTION` — applying HTTP and browser defense layers in Spring Security, from CSRF, CORS, security headers, CSP, and HSTS to HTTP firewall and session protection. Learners configure both Servlet and Reactive stacks, test web attack scenarios, and diagnose security conflicts during deployment.

## 1. A Cookie Appeared in the Response, Yet the Next Request Is Still Anonymous

A Spring Boot application serves its UI at `https://app.example.com` and its API at `https://api.example.com`. After logging in, the user sees:

~~~http
HTTP/1.1 302 Found
Set-Cookie: JSESSIONID=SESSION_VALUE; Path=/; Secure; HttpOnly; SameSite=Lax
Location: /dashboard
~~~

Yet the next request to `/api/profile` has no `JSESSIONID`:

~~~http
GET /api/profile HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
~~~

The outcome can be HTTP 401, a 302 to login, or 403 depending on the security chain, HTTP method, and handling filter. Developers often assume Spring Security lost authentication, the CSRF token is wrong, or permissions are missing, when the bug occurred one step earlier: **the browser never sent the session cookie to that endpoint**.

To investigate accurately, separate:

1. **Did the server issue the cookie?** Does the response actually contain a `Set-Cookie` header?
2. **Did the browser accept and store the cookie?** The header can be rejected due to `Secure`, `Domain`, `SameSite=None` without `Secure`, cookie prefixes, or browser policies.
3. **Is the stored cookie eligible to be sent on that specific request?** The browser evaluates hostname, path, HTTPS, same-site context, expiration, and request type.
4. **Did the request use the right credentials mode?** Cross-origin `fetch` does not automatically send cookies the way developers might expect.
5. **Did the backend receive the right cookie and restore the session?** A cookie being sent does not guarantee the session still exists in the store or the right security chain handled it.

**Learning objectives:** read `Set-Cookie`/`Cookie` headers accurately, distinguish `Secure`, `SameSite`, `Domain`, `Path`, and `HttpOnly`, understand site vs. origin, diagnose CORS/CSRF/SSO and TLS proxy interactions, configure and test on both Spring Security **Servlet** and **Reactive/WebFlux**, and fix issues without arbitrarily loosening cookies or disabling defenses.

## 2. Three Distinct Facts: Issuing, Storing, and Sending a Cookie

Here is a simple decision model:

~~~mermaid
flowchart TD
    A[Server returns HTTP response] --> B{Set-Cookie present?}
    B -- No --> C[Check session creation, auth, handler, proxy]
    B -- Yes --> D{Does browser accept cookie?}
    D -- No --> E[Check Secure, Domain, SameSite, prefix, expiry, policy]
    D -- Yes --> F[Cookie saved in cookie jar]
    F --> G{Is next request eligible to send it?}
    G -- No --> H[Scheme, host, Path, SameSite, credentials, policy]
    G -- Yes --> I[Request carries Cookie header]
    I --> J{Does backend restore right session?}
    J -- No --> K[Session timeout, store, node, cookie name, chain]
    J -- Yes --> L[Authentication, CSRF, authorization, controller]
~~~

In DevTools, inspect **both sides**:

| Observation Point | Question to Answer | What Cannot Be Concluded Yet |
|---|---|---|
| Response Headers | What name and attributes does `Set-Cookie` have? | That the browser definitely saved it |
| Network → Cookies/Issues | Did the browser report the cookie as dropped, blocked, or restricted? | That the cookie will be sent on every request |
| Application/Storage → Cookies | Under which hostname/path is the cookie stored? | That the cookie was sent on the failing request |
| Request Headers/Cookies | Was `Cookie` actually sent? | That the server restored a valid session |
| Spring/server logs | Which session/principal and chain processed it? | That only cookie attributes need adjustment |

A `Set-Cookie` line in a response **is not equivalent** to a `Cookie` line in the next request. That is the most common mistake when debugging "random logouts".

## 3. Structure of a Set-Cookie Header and What Each Part Means

Example session cookie:

~~~http
Set-Cookie: JSESSIONID=opaque-session-id; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

| Component | Role | What to Check |
|---|---|---|
| `JSESSIONID` | Cookie name, configurable | Which cookie name is the backend looking for? |
| `opaque-session-id` | Session identifier value; treat as a secret | Never log or share the raw value |
| `Secure` | Sends cookie only over secure transport per browser policy | HTTP/HTTPS and TLS termination |
| `HttpOnly` | Prevents JavaScript from reading via APIs like `document.cookie` | Does not mean the browser stops sending it |
| `SameSite=Lax` | Restricts sending cookie by site context | Top-level navigation vs. cross-site subrequest |
| `Path=/` | Only requests matching the path receive the cookie | Reverse proxy prefixes, API paths |
| `Domain` (if set) | Specifies eligible host and subdomains | Host-only or domain cookie? |
| `Max-Age`/`Expires` (if set) | Browser lifetime | Was the cookie deleted or expired? |

A single response can carry **multiple `Set-Cookie` headers**, not one comma-joined string. When inspecting DevTools or asserting headers in tests, make sure repeated headers are not collapsed or lost.

### Host-Only Is a Useful Default

If a response from `api.example.com` omits `Domain`, the cookie is typically **host-only**, sent only to `api.example.com` and not to `app.example.com`. That is not necessarily a bug: the browser can still send the cookie **to the API host** when a cross-origin frontend calls that API with the proper credentials mode.

Do not set `Domain=example.com` just so JavaScript on `app.example.com` can read the API's session cookie. Session cookies should stay `HttpOnly` and as narrowly scoped as needed.

## 4. Secure: Plain HTTP and Public HTTPS Differ

A cookie with the `Secure` attribute is in principle sent only over HTTPS (in contexts the browser deems secure). Example:

~~~http
Set-Cookie: SESSION=...; Secure; HttpOnly; Path=/; SameSite=Lax
~~~

| Request | Is the Secure Cookie Sent? | Notes |
|---|---|---|
| `https://app.example.com/profile` | Possibly, if host/path/site and other policies also match | `Secure` is only one condition |
| `http://app.example.com/profile` | Normally no | `Secure` cookies do not travel over public HTTP |
| `https://api.example.com/profile` | Only if `Domain`/host scope matches | HTTPS does not bypass host scope |
| `http://localhost:8080` | Some browsers apply special exceptions for `localhost` | Do not treat local behavior as proof for production |

**Be careful with local environments:** browser handling of `Secure` cookies on `localhost` has implementation-specific exceptions. `localhost`, `127.0.0.1`, and custom hostnames do not necessarily share identical cookie/secure behavior; never extrapolate local HTTP lab results directly to real HTTPS domains.

### Reverse Proxy Terminating TLS

Architecture:

~~~mermaid
flowchart LR
    B[Browser HTTPS] --> P[Reverse proxy TLS termination]
    P --> S[Spring Boot HTTP upstream]
~~~

The browser must see **public HTTPS**, while Spring Boot may see upstream HTTP. If the application tries to infer the public scheme from the internal connection without proper forwarded-header/trusted-proxy configuration, it can emit wrong redirects or cookie attributes.

Fix at the right boundary:

1. Confirm the public URL and actual request scheme seen by the browser.
2. Inspect `Set-Cookie` **after the proxy**, not solely at the Spring origin.
3. Configure `Secure` cookies for production HTTPS targets.
4. If processing `Forwarded`/`X-Forwarded-Proto` is required, trust only headers supplied by **controlled reverse proxies**; the proxy must strip client-spoofed forwarded headers.
5. Verify login redirects, session cookies, and CSRF-protected POSTs end-to-end through the proxy.

**Never fix this by disabling `Secure` on session cookies in HTTPS production.** Even if internal upstream traffic uses HTTP, public traffic is HTTPS and the cookie must remain protected between browser and edge.

## 5. SameSite: "Site" Is Not "Origin"

`SameSite` helps browsers restrict cookie transmission in cross-site situations. To understand it accurately, know these terms:

- **Origin:** the tuple *scheme + host + port*. `https://app.example.com:443` is a different origin from `https://api.example.com:443`.
- **Site** (modern schemeful definition): combines *scheme* and *registrable domain* of the URL. Two subdomains on the same scheme can be **same-site yet cross-origin**.
- **Top-level navigation:** user navigating the main document.
- **Subresource/XHR/fetch/iframe:** requests made within an open page context rather than top-level navigation.

| From Document | To Request | Suggested Relationship |
|---|---|---|
| `https://app.example.com` | `https://api.example.com` | Cross-origin, usually same-site |
| `https://app.example.com` | `https://outside.example.net` | Cross-site and cross-origin |
| `http://app.example.com` | `https://app.example.com` | Cross-origin and potentially cross-site under schemeful SameSite |
| `https://app.example.com:443` | `https://app.example.com:8443` | Cross-origin due to port; usually same-site |

Essential conclusion: **a request may still require CORS because it is cross-origin even when `SameSite` permits the cookie because it is same-site**.

### Meaning of the Three Main Values

| SameSite | When Cookies Are Usually Sent | When Usually Restricted |
|---|---|---|
| `Strict` | Same-site requests | Navigation from external sites and cross-site subrequests |
| `Lax` | Same-site; top-level cross-site navigation using safe methods like GET | Cross-site fetch/XHR, iframes, most cross-site POSTs |
| `None` | May be sent in cross-site contexts if other conditions pass | Requires `Secure` in modern browsers; still subject to third-party cookie restrictions |

A cookie **without an explicit SameSite attribute** is treated by modern browsers similarly to `Lax` by default, with temporary compatibility variations for newly issued cookies in some browsers. **Do not rely on short-lived exceptions or vague defaults** when designing sensitive POST flows.

### Important: SameSite Alone Is Not Full CSRF Protection

`SameSite=Lax` blocks many cross-site cookie-bearing requests, but it does not replace CSRF tokens for applications relying on session/browser credentials. In particular, same-site subdomains may not share the same origin or trust boundary; XSS and complex login flows still demand dedicated defenses.

## 6. Lax, Strict, None: Comparing on Real Requests

Suppose the user is on `https://outside.example.net` and holds a cookie for `https://app.example.com`:

| Scenario | Strict | Lax | None + Secure |
|---|---|---|---|
| Browser navigates directly from external site via GET link to app | Usually no | Usually yes | Possibly yes |
| External site calls `fetch("https://app.example.com/api")` | No | No | Possibly, if credentials/policy allow |
| External site submits form POST to app | No | Usually no | Possibly per cookie policy |
| `https://app.example.com` calls itself (same-site) | Possibly | Possibly | Possibly |
| `https://app.example.com` calls `https://api.example.com` | Not excluded by SameSite alone if Domain/host scope matches | Similar | Possibly, still needs CORS due to cross-origin |

"Possibly" cells also depend on `Secure`, `Domain`, `Path`, expiry, partitioning, browser policy, redirect chains, and `fetch.credentials`. This is a **reasoning matrix**, not measured test output across every browser.

### Example Bug After OAuth2/SSO

An identity provider redirects back to the application:

~~~text
IdP (different site) -> application's authorization callback
~~~

If the flow uses a **top-level GET redirect**, `SameSite=Lax` usually sends the cookie when conditions are met. However, if the callback uses a **cross-site form POST** or runs inside an iframe, `Lax`/`Strict` can block the required cookie.

This can prevent restoring the session holding the OAuth2 authorization request/`state`, causing login to fail. **Do not reflexively switch all cookies to `SameSite=None`**; first inspect the callback method, site context, cookie scope, and browser policy risks, then pick the right fix for that flow.

## 7. Domain: Host-Only, Subdomains, and Disallowed Domains

A server at `api.example.com` may return:

~~~http
Set-Cookie: SESSION=A; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

No `Domain`: host-only cookie, scoped strictly to `api.example.com`.

Or:

~~~http
Set-Cookie: SESSION=B; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

A cookie with a valid `Domain=example.com` can be sent to `example.com` and subdomains like `api.example.com` or `app.example.com`, provided all other conditions match.

**However**, a domain-wide cookie widens the set of hosts receiving the cookie. If a weakly secured subdomain is compromised or operated by an untrusted team, sharing a broad session cookie introduces risk.

### Situations Where Domain Is Rejected or Mismatched by the Browser

- Server `api.example.com` tries to set `Domain=other.example.net`: domain is outside the host's allowed scope.
- Trying to set `Domain=com` or a public suffix: rejected by the browser.
- Setting `Domain` to a misspelled hostname relative to the actual request.
- A host-only cookie created at `app.example.com`, followed by the frontend calling `api.example.com` expecting the session cookie to travel along.
- An older host-only cookie sharing the same name as a newer domain-wide cookie, producing two same-named values on certain paths.

A leading dot in `Domain=.example.com` is practically treated like `Domain=example.com` by modern browsers; do not treat the dot as a security control or a way to force acceptance.

### Cookies Cannot Be Shared Across Arbitrary Domains

`app.example.com` cannot set a session cookie for `api.another-company.net`. When frontend and API live on **two different sites**, you need proper login architecture, cookie/CORS design, and token bootstrap respecting trust boundaries; no imaginary `Domain=*` can bridge them.

## 8. Path: A Single Slash Can Decide Whether a Request Carries a Cookie

Example:

~~~http
Set-Cookie: SESSION=A; Path=/app; Secure; HttpOnly; SameSite=Lax
~~~

The browser typically sends this cookie to:

~~~text
/app
/app/
/app/profile
~~~

But does not send it to:

~~~text
/api/profile
/application
/logout        (if cookie Path is only /app)
~~~

Cookie `Path` matching follows segment-boundary rules; **not every path starting with the same few characters matches**.

### Common Pitfall with Reverse Proxy Prefixes

~~~text
Browser:
  GET https://app.example.com/gateway/login
  POST https://app.example.com/gateway/api/profile

Proxy:
  /gateway/... -> /... at Spring Boot

Spring or container:
  Set-Cookie: JSESSIONID=...; Path=/internal
~~~

The browser omits the cookie on `/gateway/api/profile` because `Path` does not match, even though the rewritten backend path might match. **The browser evaluates `Path` against the public URL it requests**, not the internal upstream path created behind the proxy.

If `Path` is omitted, the browser derives a default path from the request URL according to cookie rules. Consequently, a cookie issued at a deep route may not apply to a separate login/logout endpoint. For session apps spanning multiple routes, choose an appropriate `Path` (commonly `/` or the public context path) based on security review.

**`Path` is not a strong secret-isolation boundary.** Cookie `Path` scopes request transmission; it does not replace authorization or host/app isolation.

## 9. HttpOnly, Max-Age, Expires, and Cookie Prefixes: Stored Yet Unusable

### HttpOnly Does Not Stop the Browser from Sending Cookies

With:

~~~http
Set-Cookie: JSESSIONID=...; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

JavaScript:

~~~javascript
console.log(document.cookie);
~~~

will **not display `JSESSIONID`**. That is the **intended security behavior** of `HttpOnly`, not evidence that the cookie wasn't saved or wasn't sent. Inspect **Network → Request Cookies** or backend session logs rather than using `document.cookie` to draw conclusions.

With `CookieCsrfTokenRepository.withHttpOnlyFalse()`, the CSRF cookie `XSRF-TOKEN` may need to be JS-readable per an SPA strategy, while the **session cookie** should remain `HttpOnly`.

### Expiration Can Delete a Cookie Immediately Upon Receipt

~~~http
Set-Cookie: SESSION=...; Max-Age=0; Path=/; Secure; HttpOnly
~~~

This is a **cookie deletion** directive, not issuing a new session. A login response may set a new cookie in one step, only for a subsequent redirect/logout handler to clear it via `Max-Age=0` or a past `Expires` date.

When investigating, inspect **every response** in a redirect chain and the ordering of `Set-Cookie` headers. `Max-Age` takes precedence over `Expires` when both are present per cookie rules; clock skew or timezone mistakes can also confuse systems relying solely on `Expires`.

To delete a cookie reliably, the directive must normally match its name along with the corresponding `Domain` and `Path`. If logout clears the cookie with a different `Path` than login, the old cookie survives, leading to duplicate cookies or inconsistent behavior.

### Prefixes Are Security Constraints, Not Decorative Names

Browsers supporting cookie prefixes enforce strict rules:

| Prefix | Critical Requirements |
|---|---|
| `__Secure-` | Cookie requires `Secure` and must be set from an appropriate secure origin |
| `__Host-` | Requires `Secure`, `Path=/`, and **no `Domain`** (host-only) |

Conceptually valid example:

~~~http
Set-Cookie: __Host-SESSION=...; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

If you try to add `Domain=example.com` to `__Host-SESSION`, browsers enforcing prefix rules may reject the cookie. **Do not drop a protective prefix just to work around a config error**; fix the attributes instead.

### Cookie Partitioning and Third-Party Restrictions

Some browsers restrict third-party cookies or support **partitioned cookies** keyed by top-level site. These can prevent a cookie from being saved or sent even when `SameSite=None; Secure` is present.

Do not treat `Partitioned` as a magic switch for every cross-site bug. Partition keys and browser support change session-sharing semantics; evaluate real flows, security/privacy policies, and SSO architecture.

## 10. Fetch Credentials: A Properly Scoped Cookie Can Still Be Ignored

A page at `https://app.example.com` calling `https://api.example.com` is **cross-origin**. With JavaScript:

~~~javascript
await fetch("https://api.example.com/profile");
~~~

`fetch` defaults to credentials mode `same-origin`; for **cross-origin** requests, the browser will not send credentials the way a same-origin request does, even if the cookie's host, `Path`, and `SameSite` match.

If the architecture deliberately uses cross-origin cookie-based authentication:

~~~javascript
const response = await fetch("https://api.example.com/profile", {
  method: "GET",
  credentials: "include"
});
~~~

`credentials: "include"` tells the browser to include credentials on cross-origin requests **when cookie policies permit**. It does not force the browser to bypass `Secure`, `SameSite`, `Domain`, `Path`, third-party cookie blocks, or CORS.

| Fetch Setting | Common Meaning |
|---|---|
| `credentials: "omit"` | Never send credentials, even same-origin |
| `credentials: "same-origin"` | Send credentials for same-origin requests |
| `credentials: "include"` | Allow credentials cross-origin as well if other policies allow |

**Do not switch the entire app to `include`**: use it only for trusted APIs paired with CORS allowlists, CSRF protection, and proper cookie controls.

### Browser Not Sending vs. JavaScript Not Allowed to Read Response

Two scenarios:

~~~text
Scenario A:
  Browser does not send Cookie on API request
  -> backend may treat it as anonymous

Scenario B:
  Browser sent Cookie and server processed request
  -> CORS headers are wrong, so JavaScript cannot read response
~~~

Looking only at a JavaScript `TypeError: Failed to fetch` exception will not tell you whether you are in A or B. Inspect **Network Request Cookies**, CORS response headers, and server logs.

## 11. CORS and SameSite Are Two Independent Controls

For a credentialed cross-origin API call, e.g.:

~~~http
Origin: https://app.example.com
Cookie: SESSION=...
~~~

the API may need to return:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

These values must reflect **genuinely allowed origins**, never echoed directly from untrusted `Origin` input. `Access-Control-Allow-Origin: *` is incompatible with credentialed CORS responses like this model.

### Permitting CORS Does Not Fix a Cookie Blocked by SameSite

If a frontend at `https://outside.example.net` calls `https://api.example.com`, the request is **cross-site**. A `SameSite=Lax` or `Strict` cookie will normally not be sent on that fetch, even if the API returns a valid CORS allowlist.

Conversely, if `https://app.example.com` calls `https://api.example.com` with a same-site cookie and `fetch` `include`, `SameSite` may allow the cookie, yet **CORS must still be configured** because the origins differ.

### OPTIONS Preflight Typically Carries No Cookies

A request like:

~~~http
OPTIONS /profile HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token
~~~

is a **CORS preflight**, not a business POST. Never require preflight requests to carry session cookies to succeed. The browser will not even send the real POST if preflight is rejected.

**Debugging workflow:**

1. Confirm OPTIONS carries the expected Origin/Method/Headers.
2. Confirm the API's CORS configuration permits them.
3. Only once the real POST is sent, verify the session cookie and CSRF token on POST.
4. Distinguish CORS rejection, CSRF rejection, and authorization 401/403.

Adding `requestMatchers(HttpMethod.OPTIONS, "/**").permitAll()` may let authorization pass, but **it does not generate valid CORS headers**. Configure the CORS processor properly.

## 12. CSRF: Missing Session Cookie Produces a Different Failure Than Missing CSRF Token

An application using session cookies with forms or AJAX:

~~~text
GET /profile:
  Browser sends JSESSIONID=A
  Server exposes CSRF token belonging to session A

POST /profile:
  Browser omits JSESSIONID
  Client still sends _csrf or X-CSRF-TOKEN from session A
  Server cannot restore expected token A
  -> usually 403 if CsrfFilter rejects before other steps
~~~

**This is a crucial reason to inspect both the session cookie and the CSRF token.** A token present on POST does not prove the request carried the matching session.

### CSRF Cookie vs. Session Cookie

| Cookie | Function | What Not to Do |
|---|---|---|
| `JSESSIONID` / `SESSION` | Restores authentication/session | Disabling `HttpOnly` so JavaScript can read it |
| `XSRF-TOKEN` (when using cookie repo) | Stores expected raw CSRF token per strategy | Treating automatic cookie transmission as sufficient without header/parameter |

With a raw-token cookie repository, the SPA may need to copy that value into `X-XSRF-TOKEN` matching `CsrfTokenRequestHandler`. When Spring Security uses **XOR-masked** tokens for HTML to mitigate BREACH, the raw cookie and masked form differ in representation. If POST carries both cookie and header yet still gets 403, inspect the **raw/masked handler**, rather than blaming `SameSite`.

### A 403 Alone Does Not Prove CSRF

A 403 can also originate from missing authorities, method security, the CORS processor, a reverse proxy/WAF, or a custom HTTP firewall. If cookies were omitted, GET might return 401 or a 302 login redirect while POST gets rejected early by CSRF as 403. Identify **which filter/handler actually produced the response**.

## 13. Login, Logout, and Session Fixation: Changing Set-Cookie Sequences

After login, Spring Security may rotate the session ID to mitigate **session fixation**. During a redirect sequence, the browser may see:

~~~text
GET /login       -> anonymous session cookie (if created)
POST /login      -> authentication success + session ID change
302 /dashboard   -> Set-Cookie with new session ID
GET /dashboard   -> sends new session if cookie was accepted
POST /profile    -> same new session + current CSRF token
~~~

Failure modes:

- Login response issues a new cookie with a different `Path` from the old cookie.
- New cookie carries `Secure`, while the browser's next request uses HTTP.
- New response's cookie domain does not match the host of the next request.
- Logout deletes the cookie using a Domain/Path that doesn't match login's cookie.
- SPA retains a pre-login CSRF token while a new session/cookie took effect.
- Redirecting to a different host or scheme changes `SameSite`/host scope.

**Changing the session ID does not automatically mean all session attributes are lost.** Session fixation protection and the CSRF authentication strategy can run together; the old CSRF token may be cleared after login, so verify both repository and handler.

### Never Paste Raw Session IDs into Logs

When diagnosing, record only cookie presence/absence, scope, timestamps, and correlation IDs. When verifying whether a session rotated, rely on protected internal telemetry rather than putting cookies or session IDs into tickets or public screenshots.

## 14. Session Was Sent, Yet Backend Still Fails to Restore It

Once you see the `Cookie` header in the request, do not stop investigating. Possibilities:

| Situation | Typical Outcome |
|---|---|
| Cookie expired server-side even though browser kept it | Server finds no session |
| Session invalidated after logout | Browser may still send cookie, but state is gone |
| Nodes A and B use separate local session stores | GET and POST hit different nodes; session not restored |
| Mismatched session storage TTL/serialization | Cookie matches, yet session is absent or unreadable |
| Backend looks for a different cookie name | `SESSION` vs. `JSESSIONID` mismatch |
| Two cookies with the same name and different Path/Domain | Server may read an unintended value |
| Endpoint routes to another service/security chain | One service does not recognize the other's session |

Some systems use Bearer tokens instead of session cookies. If a request does not authenticate via cookies, the absence of `JSESSIONID` may be completely normal; verify the **actual authentication model** before changing anything.

## 15. Cookies from GET /csrf May Differ from Login Cookies

In a CSRF-protected application:

- Form GET/`GET /csrf` may create a session or CSRF cookie if the token materializes.
- Authentication success may clear the old token and issue a new session ID/cookie.
- An SPA may read a raw CSRF cookie before login and later submit a stale value after the session changed.
- `CookieCsrfTokenRepository` differs from `HttpSessionCsrfTokenRepository` in where the expected token resides.

A solid verification sequence:

~~~text
1. GET /login or GET /csrf: which session/cookies were issued?
2. POST /login: which cookies were sent, set, or cleared?
3. GET /csrf after login: did a fresh token materialize?
4. POST /profile: are the right session cookie and CSRF header sent?
5. Logs: did CsrfFilter/WebFilter or authorization reject?
~~~

Never work around a missing cookie by disabling `CsrfFilter`; that hides the bug while lowering defense. Fix **cookie delivery and token lifecycle** along the auth flow.

## 16. DevTools: Inspecting Where Cookies Are Blocked

Chromium/Firefox/WebKit DevTools display details differently; tab names and warning messages evolve. A durable inspection process:

1. Open DevTools **before logging in** and enable Preserve log to keep redirect chains.
2. In **Network**, select the response that returned `Set-Cookie` and inspect response headers plus any cookie warnings/blocked reasons provided by the browser.
3. In **Application/Storage → Cookies**, inspect cookie name, Domain, Path, Expires, Secure, HttpOnly, SameSite, and Partitioned if present.
4. Select the **failing request** and check **Request Cookies** actually transmitted; do not infer from Application/Storage.
5. Check the final request URL, scheme, host, port, and redirect chain.
6. For cross-origin fetches, verify `credentials`, CORS preflight, CORS response headers, and the browser Console.
7. For POST 403s, check CSRF headers/parameters, authentication state, and server logs before modifying cookies.

### Redacted Evidence Table

| Field | Illustrative Value |
|---|---|
| Login request ID | `req-login-17` |
| Response `Set-Cookie` present | Yes |
| Cookie name | `JSESSIONID` |
| Domain scope | Host-only `app.example.com` |
| Path | `/app` |
| Secure / SameSite | `true / Lax` |
| Browser stored? | Yes |
| Failing request URL | `https://api.example.com/profile` |
| Request Cookie present? | No |
| Fetch credentials mode | `same-origin` |
| Hypothesis to test | Host-only mismatch; cross-origin fetch omits credentials by default |

This is a **reasoning template**, not real captured logs. Never paste cookie values, session IDs, JWTs, Authorization headers, or CSRF tokens into reports.

## 17. Curl Shows What the Server Emits, But Does Not Emulate Browser SameSite

An HTTP client is helpful for inspecting redirects and cookie headers:

~~~bash
# Lab owned by the team: inspect response from public HTTPS path.
curl -i https://app.example.com/login

# Follow redirect chain while using a dedicated cookie jar.
curl -i -L -c cookies.txt -b cookies.txt \
  https://app.example.com/session-lab/start
~~~

When using `-L`, be cautious with requests carrying authentication, passwords, or secrets: redirects can lead to another hostname. The example uses a lab GET; avoid blindly using `-L` with sensitive bodies or credentials.

A curl cookie jar shows cookies written and sent back by an HTTP client. **However, curl is not a browser and does not fully enforce SameSite/CORS/third-party-cookie restrictions, preflights, or CSP.** Therefore:

- Curl sending a cookie successfully does not prove a browser will send it in a cross-site fetch.
- Curl receiving `Set-Cookie` does not prove a browser will store a cookie with invalid attributes.
- Curl does not evaluate JavaScript `fetch.credentials`.
- HTTP headers returned by a proxy to curl can differ from a browser if Host, TLS, or paths differ.

If curl fails on TLS certificates, investigate the certificate chain/hostname; **never use `-k` as a deployment workaround**. In internal labs, provision matching hostnames and valid certificates for your test environment.

### Creating Two Cookie Jars to Compare

~~~bash
curl -i -c browser-A.cookies -b browser-A.cookies \
  https://app.example.com/session-lab/start

curl -i -c browser-B.cookies -b browser-B.cookies \
  https://app.example.com/session-lab/check
~~~

Jar B lacks A's session, so `/check` may report anonymous; that is a basic cookie-continuity check. Jar files contain session secrets—do not commit or share them in chat, and delete them after testing.

## 18. Spring Boot Servlet: Session Cookie Configuration

For Spring Boot running on **Servlet** (Spring MVC + servlet container), an illustrative configuration for **HTTPS-only public production**:

~~~properties
# application.properties - example Servlet session cookie policy
server.servlet.session.cookie.name=JSESSIONID
server.servlet.session.cookie.http-only=true
server.servlet.session.cookie.secure=true
server.servlet.session.cookie.same-site=lax
server.servlet.session.cookie.path=/
~~~

Verify the exact property names against your Spring Boot version, servlet container, and whether Spring Session or a custom cookie serializer is active. If any bean or proxy writes `Set-Cookie` itself, **the final header delivered to the browser** is what must be checked.

**Do not set a broad Domain by default.** Omitting `Domain` keeps the cookie host-only, which is usually safer when only one host should receive the session cookie. If sharing across subdomains is genuinely required, review trust boundaries first and configure it explicitly rather than guessing.

### Reverse Proxy Forwarding

Some deployments use:

~~~properties
# Suitable only behind a trusted reverse proxy that strips
# client-forged Forwarded/X-Forwarded-* headers.
server.forward-headers-strategy=framework
~~~

Or container/proxy native support depending on your architecture. **Do not treat this setting as "enabling HTTPS"**: it only helps interpret request metadata arriving via a proxy. Proper public TLS, trusted proxy configuration, and public-path cookie/redirect testing are still required.

### Local Development

A local HTTP setup may need a separate profile for functional testing, but disabling `Secure` in a `dev` profile **never justifies disabling `Secure` in production**. To verify `Secure` cookies properly, use an HTTPS staging environment with valid hostnames and certificates.

## 19. Servlet: Controlled Security Chain and Session Lab Fixture

Example security configuration for an MVC lab:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
public class ServletSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http.authorizeHttpRequests(auth -> auth
            // Routes existing only in a dedicated test/staging profile.
            .requestMatchers("/session-lab/**").permitAll()
            .requestMatchers("/api/**").authenticated()
            .anyRequest().authenticated()
        );

        http.formLogin(Customizer.withDefaults());
        http.csrf(Customizer.withDefaults());
        return http.build();
    }
}
~~~

**The `/session-lab/**` routes are for controlled diagnostics and should not be exposed as-is in production.** `permitAll()` in authorization does not disable `CsrfFilter` for unsafe methods; the lab uses GET purely to start/check a session without mutating business state.

Lab controller returning status only without exposing session IDs:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpSession;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class ServletSessionLabController {

    @GetMapping("/session-lab/start")
    Map<String, String> start(HttpSession session) {
        session.setAttribute("lab", "ready");
        return Map.of("session", "started");
    }

    @GetMapping("/session-lab/check")
    ResponseEntity<Map<String, String>> check(HttpServletRequest request) {
        HttpSession session = request.getSession(false);
        boolean present = session != null &&
            "ready".equals(session.getAttribute("lab"));
        return present
            ? ResponseEntity.ok(Map.of("session", "present"))
            : ResponseEntity.status(HttpStatus.UNAUTHORIZED)
                .body(Map.of("session", "absent"));
    }
}
~~~

`start` intentionally creates a test session by accessing `HttpSession` and setting an attribute. `check` only inspects an existing session (without creating a new one). These endpoints measure **session continuity**, not authentication success or authorization.

### Separating Server-Side Session from Browser Cookie

If `GET /session-lab/check` returns 401, possibilities include:

- The browser did not send the cookie.
- The cookie was sent, but the session expired or could not be restored.
- The request hit another node/service or used the wrong session cookie name.

Read server session logs, request cookies, and the actual request path before concluding.

## 20. Spring Security Servlet: CORS for Cookie-Based APIs Across Subdomains

Suppose only frontend `https://app.example.com` is permitted to call `https://api.example.com` with cookie credentials. Example CORS config:

~~~java
import java.util.List;
import org.springframework.context.annotation.Bean;
import org.springframework.http.HttpMethod;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Bean
CorsConfigurationSource corsConfigurationSource() {
    CorsConfiguration cors = new CorsConfiguration();
    cors.setAllowedOrigins(List.of("https://app.example.com"));
    cors.setAllowCredentials(true);
    cors.setAllowedMethods(List.of("GET", "POST", "OPTIONS"));
    cors.setAllowedHeaders(List.of(
        "Content-Type", "X-CSRF-TOKEN", "X-XSRF-TOKEN"
    ));

    UrlBasedCorsConfigurationSource source =
        new UrlBasedCorsConfigurationSource();
    source.registerCorsConfiguration("/api/**", cors);
    return source;
}
~~~

Inside the matching Servlet security chain:

~~~java
http.cors(Customizer.withDefaults());
~~~

This is **one** way to integrate CORS in Spring Security MVC; in projects with existing MVC CORS config, multiple security chains, or a gateway handling CORS, inspect the actual configuration source and avoid conflicting headers.

On the frontend:

~~~javascript
const result = await fetch("https://api.example.com/api/profile", {
  credentials: "include"
});
~~~

**All three conditions must hold together** for the session cookie to travel and JS to read the response: host/path/scheme/SameSite policies allow the cookie, `fetch` uses the right credentials mode, and CORS allows that specific origin. State-changing requests must also satisfy CSRF tokens and authorization separately.

Never set a wildcard CORS policy to "stop API errors" and never return `Access-Control-Allow-Credentials: true` to arbitrary websites.

## 21. Reactive/WebFlux: Session Cookies Flow Through WebSessionIdResolver

In WebFlux, sessions typically rely on `WebSession` and `WebSessionIdResolver`, not Servlet `HttpSession`. Spring Framework provides `CookieWebSessionIdResolver` to control which cookie holds the WebSession ID.

Illustrative configuration for HTTPS deployment:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.server.session.CookieWebSessionIdResolver;
import org.springframework.web.server.session.WebSessionIdResolver;

@Configuration
public class ReactiveSessionCookieConfig {

    @Bean
    WebSessionIdResolver webSessionIdResolver() {
        CookieWebSessionIdResolver resolver =
            new CookieWebSessionIdResolver();
        resolver.setCookieName("SESSION");

        resolver.addCookieInitializer(builder -> builder
            .path("/")
            .httpOnly(true)
            .secure(true)
            .sameSite("Lax")
        );
        return resolver;
    }
}
~~~

This uses Spring Framework APIs appropriate for WebFlux. When using Spring Session Reactive, a gateway, or a custom session resolver, verify which bean actually controls cookies and the **final `Set-Cookie` header**. Do not drop in Servlet cookie configuration beans expecting them to control WebFlux.

### WebFlux Security Chain

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        http.authorizeExchange(auth -> auth
            .pathMatchers("/session-lab/**").permitAll()
            .pathMatchers("/api/**").authenticated()
            .anyExchange().authenticated()
        );
        http.formLogin(Customizer.withDefaults());
        http.csrf(Customizer.withDefaults());
        return http.build();
    }
}
~~~

Corresponding WebFlux controller:

~~~java
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.WebSession;
import reactor.core.publisher.Mono;

@RestController
class ReactiveSessionLabController {

    @GetMapping("/session-lab/start")
    Mono<Map<String, String>> start(WebSession session) {
        session.getAttributes().put("lab", "ready");
        return Mono.just(Map.of("session", "started"));
    }

    @GetMapping("/session-lab/check")
    Mono<ResponseEntity<Map<String, String>>> check(WebSession session) {
        boolean present = "ready".equals(
            session.getAttribute("lab")
        );
        return Mono.just(present
            ? ResponseEntity.ok(Map.of("session", "present"))
            : ResponseEntity.status(HttpStatus.UNAUTHORIZED)
                .body(Map.of("session", "absent")));
    }
}
~~~

Do not return session IDs in lab responses. `start` adds an attribute so the session holds state; `check` only reads the attribute. When a `WebSession` has never been started, `/check` may still receive an empty `WebSession` object without a cookie having been sent; therefore test by **attribute**, not merely non-nullness.

### Differences to Remember

| Servlet | Reactive/WebFlux |
|---|---|
| `HttpSession` | `WebSession` |
| `JSESSIONID` common | `SESSION` common in default resolver; configurable |
| Servlet container/session cookie config | `WebSessionIdResolver`/Spring Session Reactive |
| `SecurityFilterChain` | `SecurityWebFilterChain` |
| `MockMvc` | `WebTestClient` |
| `CsrfFilter` | `CsrfWebFilter` |

**Do not copy Servlet cookie config directly into WebFlux.** Default cookie names, resolver mechanisms, and HTTP servers differ; verify the active stack.

## 22. MockMvc: Testing Server Sessions, Not Emulating Browser Cookie Policies

With the Servlet session lab from section 19:

~~~java
import org.springframework.mock.web.MockHttpSession;
import org.springframework.test.web.servlet.MvcResult;

import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

// Create a mock session in MockMvc.
MvcResult start = mockMvc.perform(get("/session-lab/start"))
    .andExpect(status().isOk())
    .andReturn();

MockHttpSession session =
    (MockHttpSession) start.getRequest().getSession(false);
assertNotNull(session);

// Pass that exact session: backend sees the lab attribute.
mockMvc.perform(get("/session-lab/check")
        .session(session))
    .andExpect(status().isOk());

// Omit session: negative control for server-side session state.
mockMvc.perform(get("/session-lab/check"))
    .andExpect(status().isUnauthorized());
~~~

This test requires MockMvc wired with the application context/security filters and lab controller. It proves **the server handles having the same session differently from having no session**, not that a browser stores cookies with valid `SameSite`, `Domain`, `Path`, or `Secure`.

### Why Not Assert Set-Cookie via MockMvc as a Substitute for a Browser?

MockMvc uses mock servlet requests/responses without a full browser cookie jar and may not reproduce all **servlet container session-cookie issuance** behavior of a real HTTP server. To inspect final `Set-Cookie` headers, test against a real embedded container or HTTPS staging. To verify what cookies a **browser sends**, use browser E2E tests.

### CSRF in MockMvc Remains a Separate Test

~~~java
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.user;
import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

mockMvc.perform(post("/profile")
        .with(user("alice").roles("USER")))
    .andExpect(status().isForbidden());

mockMvc.perform(post("/profile")
        .with(user("alice").roles("USER"))
        .with(csrf()))
    .andExpect(status().isNoContent());
~~~

These two assertions assume the controller returns 204 when valid and CSRF protection is enabled. `with(user(...))` and `with(csrf())` are **test helpers** that do not exercise browser session cookies. Only end-to-end auth/cookie testing reveals whether a real 403 involves cookies or tokens.

## 23. WebTestClient: Verifying Reactive Server Set-Cookie and Continuity

In WebFlux, use **WebTestClient bound to a real HTTP server** in integration tests. Assume a client pointing to the lab's proper **HTTPS base URL**:

~~~java
import java.util.List;
import org.springframework.http.ResponseCookie;
import org.springframework.test.web.reactive.server.EntityExchangeResult;

import static org.junit.jupiter.api.Assertions.*;

EntityExchangeResult<byte[]> start = webTestClient.get()
    .uri("/session-lab/start")
    .exchange()
    .expectStatus().isOk()
    .expectBody().returnResult();

List<ResponseCookie> values =
    start.getResponseCookies().get("SESSION");
assertNotNull(values);
assertFalse(values.isEmpty());

ResponseCookie sessionCookie = values.get(0);
assertTrue(sessionCookie.isSecure());
assertTrue(sessionCookie.isHttpOnly());
assertEquals("/", sessionCookie.getPath());
assertEquals("Lax", sessionCookie.getSameSite());

webTestClient.get()
    .uri("/session-lab/check")
    .cookie("SESSION", sessionCookie.getValue())
    .exchange()
    .expectStatus().isOk();

webTestClient.get()
    .uri("/session-lab/check")
    .exchange()
    .expectStatus().isUnauthorized();
~~~

This applies once the WebFlux resolver and controller from section 21 are configured and session state is saved. **Never include real session IDs in output or test reports.** Notice that this test **explicitly attaches the cookie** via the client API; it verifies the server reads the cookie, without forcing a browser to enforce `SameSite`/`Secure`/third-party-cookie rules.

If `Set-Cookie` differs from expectations, before concluding "WebFlux doesn't support that attribute", inspect Spring Session/custom resolvers, cookie initializers, active profiles, and proxies. To inspect actual headers behind a CDN, test against the **public path**.

## 24. Playwright: Does a Real Browser Store and Send the Cookie?

Assume the lab runs HTTPS on a hostname controlled by the QA team with a valid certificate, serving `/session-lab/start` and `/session-lab/check`. Example:

~~~javascript
import { test, expect } from "@playwright/test";

test("session cookie is stored and sent over HTTPS for valid host/path",
  async ({ browser }) => {
    const context = await browser.newContext();
    try {
      const page = await context.newPage();
      const origin = "https://app.example.test";

      const start = await page.goto(origin + "/session-lab/start");
      expect(start.status()).toBe(200);

      const cookies = await context.cookies(origin);
      const session = cookies.find(c => c.name === "SESSION");
      expect(session).toBeDefined();
      expect(session.secure).toBe(true);
      expect(session.httpOnly).toBe(true);
      expect(session.sameSite).toBe("Lax");
      expect(session.path).toBe("/");

      // Only meaningful when /session-lab/check returns 200
      // after restoring the "ready" session.
      const check = await page.goto(origin + "/session-lab/check");
      expect(check.status()).toBe(200);
    } finally {
      await context.close();
    }
});
~~~

**Note:** `*.example.test` hostnames are lab examples requiring DNS/hosts entries and HTTPS certificates beforehand. If your lab uses Servlet's `JSESSIONID` instead of WebFlux's `SESSION`, adjust the cookie name assertion accordingly. Do not expose these lab routes in production.

This test is stronger than checking `Set-Cookie` alone because it forces the browser to **store the cookie and send it back** so the server restores the session. Still, test cross-origin/cross-site and reverse proxies separately.

### Measuring Request Cookies Instead of Checking Only the Cookie Store

You can inspect request headers in Playwright **without printing secret values**:

~~~javascript
const requestPromise = page.waitForRequest(request =>
  request.url().endsWith("/session-lab/check")
);

const navigation = page.goto(origin + "/session-lab/check");
const request = await requestPromise;
const response = await navigation;

const headers = await request.allHeaders();
const cookieWasSent = Object.hasOwn(headers, "cookie");
expect(cookieWasSent).toBe(true);
expect(response.status()).toBe(200);
~~~

This snippet illustrates an addition inside an existing test with `page`/`origin`; it is not a standalone test. **Never print `headers.cookie`** to console, reports, or artifacts. If multiple requests target the same URL, refine the predicate/synchronization to measure the exact request.

### Seeing a Cookie in the Application Tab Is Not Enough

`context.cookies(origin)` shows what the cookie jar stores for a given URL; it does not prove the cookie will travel on a cross-site fetch or inside an iframe. Observe the actual request or server behavior on **the exact request type under investigation**.

## 25. Testing SameSite Properly: Use Two Sites, Not Just Two Ports on localhost

Common mistake:

~~~text
Frontend: http://localhost:3000
Backend:  http://localhost:8080
~~~

These are two distinct origins due to port, but not two distinct **registrable sites** on the same scheme/host. Consequently, testing from port 3000 to 8080 can uncover **CORS/`fetch.credentials`** bugs, yet fails to reproduce **cross-site SameSite** failures.

### Test Matrix to Include

| Source/Target Pair | Goal |
|---|---|
| `https://app.example.test` → `https://app.example.test` | Same-origin, cookie baseline |
| `https://app.example.test` → `https://api.example.test` | Cross-origin yet same-site |
| `https://front.other.test` → `https://api.example.test` | Cross-site fetch |
| `http://app.example.test` → `https://app.example.test` | Verify schemeful site and `Secure` effects |
| Public domain → backend via TLS proxy | Distinguish public Path/Domain from upstream |

In practice, map hostnames to the test server and provision valid certificates. Never hit arbitrary third-party endpoints.

### Example Testing Cross-Site Fetch Behavior

Assume `SESSION` is issued **host-only** by `https://api.example.test` with `SameSite=Lax` and the test backend temporarily enables CORS for `https://front.other.test`:

~~~javascript
import { test, expect } from "@playwright/test";

test("Lax session cookie is omitted on cross-site fetch", async ({ browser }) => {
  const context = await browser.newContext();
  try {
    const page = await context.newPage();
    const api = "https://api.example.test";

    // Create the API cookie via top-level navigation.
    await page.goto(api + "/session-lab/start");
    const stored = await context.cookies(api);
    expect(stored.find(c => c.name === "SESSION")?.sameSite)
      .toBe("Lax");

    // A genuinely different site, not merely a different port.
    await page.goto("https://front.other.test/test-page");

    const requestPromise = page.waitForRequest(req =>
      req.url() === api + "/session-lab/check"
    );

    await page.evaluate(async url => {
      // Response may be blocked by CORS; we only need to observe
      // the actual sent request. Never embed secrets in JavaScript.
      try {
        await fetch(url, { credentials: "include" });
      } catch (_) { /* Diagnose Network/CORS separately. */ }
    }, api + "/session-lab/check");

    const request = await requestPromise;
    const headers = await request.allHeaders();
    expect(Object.hasOwn(headers, "cookie")).toBe(false);
  } finally {
    await context.close();
  }
});
~~~

**Important limitation:** an omitted cookie can also stem from **third-party cookie restrictions**, `Domain`, `Path`, `Secure`, or browser policy. To attribute the failure specifically to `SameSite`, inspect the browser's blocked reason and run a control test differing only in the attribute under test. Never set `SameSite=None` in production just to make a test pass.

### Top-Level GET Differs from Fetch

In a separate test, click a GET link from `front.other.test` to `api.example.test`. A `SameSite=Lax` cookie may be sent on that top-level navigation even though it is **not** sent on a cross-site fetch. That difference is part of the specification, not a browser bug.

## 26. Scenario A — HTTPS Login Succeeds, Subsequent HTTP Request Loses Session

**Symptom:** in staging, form login over `https://app.example.com` succeeds and the server sets a `Secure` session cookie. Subsequent JavaScript or a redirect configuration then calls:

~~~text
http://app.example.com/api/profile
~~~

The request lacks the session cookie and receives 401/302 login.

**Evidence to look for:**

1. Did the login response include `Set-Cookie: ... Secure`?
2. Did the next request actually use scheme `http:` or `https:`?
3. Did HSTS or `upgrade-insecure-requests` upgrade the URL before sending? Check the actual URL in Network.
4. Did a proxy emit an absolute HTTP redirect URL due to misreading the public scheme?
5. Did Console report mixed content? The browser may block the request before sending.

**How to fix:** standardize public HTTPS URLs, TLS termination, trusted forwarded headers, and application redirects. Keep the cookie `Secure`; never downgrade it to a non-Secure cookie just to make an HTTP call work.

**Control check:** within the same session, `https://app.example.com/api/profile` should send the cookie if Domain/Path/SameSite are valid. If the cookie is still missing over HTTPS, investigate the remaining constraints.

## 27. Scenario B — Subdomain SPA Calls API, Yet Cookie Is Host-Only on Frontend

**Symptom:**

~~~text
User logs in at https://app.example.com
  -> Set-Cookie: SESSION=...; Path=/; Secure; HttpOnly; SameSite=Lax

SPA calls https://api.example.com/api/orders
  -> no SESSION cookie
  -> API treats caller as anonymous
~~~

Without `Domain`, the cookie is host-only for `app.example.com`. Adding `credentials: "include"` **cannot** send a host-only cookie to `api.example.com`; the browser enforces Domain scope.

**Investigation steps:**

1. Is the API session designed to be shared with the web frontend, or do the two services authenticate separately?
2. Which host actually issued the cookie? In DevTools, is Domain host-only?
3. Which endpoints receive the cookie on top-level navigation or fetch to the issuing host?
4. Is there a **same-origin** gateway capable of routing `/api/**` to the backend instead of sharing cookies across subdomains?
5. If a domain-wide cookie is truly required, are all subdomains eligible to receive the cookie fully trusted?

**How to fix** depends on architecture: use a BFF/same-origin gateway, separate API authentication, or a strictly reviewed cookie domain. Never arbitrarily set `Domain=example.com` on session cookies in an environment with untrusted subdomains.

## 28. Scenario C — API Enables Credentialed CORS, Yet SameSite Blocks the Cookie

**Symptom:** SPA at `https://front.other.test` calls `https://api.example.test` with:

~~~javascript
fetch("https://api.example.test/api/orders", {
  credentials: "include"
});
~~~

The API returns CORS headers for the right origin and `Access-Control-Allow-Credentials: true`, yet no session arrives.

**Possible reason:** the `SESSION` cookie has `SameSite=Lax`, so it is not sent on a **cross-site fetch**. This does not prove the API lacks CORS or that Spring Security failed to save the session.

**Control checks to run:**

1. Create a session cookie via top-level GET on the API site in the lab environment.
2. Verify the browser stored the cookie with valid Secure/Path/Domain.
3. From the cross-site frontend, run `fetch` with `include` and observe request cookies.
4. From a **same-site** frontend on another subdomain, try the equivalent request with a matching CORS allowlist.
5. Check browser blocked reasons; third-party cookie policies may apply simultaneously.

If the system genuinely requires cross-site cookies, review the full auth/CSRF/third-party-cookie model before considering `SameSite=None; Secure` or an alternative architecture. **Do not treat `None` as a default quick fix.**

## 29. Scenario D — Wrong Path Because Proxy Rewrites Prefix

**Symptom:** a login session is issued when visiting:

~~~http
Set-Cookie: SESSION=...; Path=/backend; Secure; HttpOnly
~~~

However, the public application routes are:

~~~text
https://app.example.com/portal/home
https://app.example.com/portal/api/profile
~~~

The browser omits the cookie for `/portal/api/profile` because the cookie only has `Path=/backend`.

**Analysis:** the reverse proxy may rewrite `/portal/*` to `/backend/*` upstream. The browser knows nothing about upstream paths; it evaluates `Path` strictly against the public request URL.

**Proper fix:** align public URLs, session cookie `Path`, and rewrite rules. Test login → redirect → API end-to-end on the public URLs. If widening `Path`, review all other apps sharing that host to avoid unintended cookie exposure.

**Avoid wrong workarounds:** never copy session cookies with JavaScript into `document.cookie` (`HttpOnly` cookies must never be exposed), and never construct your own session-ID cookies manually.

## 30. Scenario E — Logout Deletes Cookie on Wrong Path, Creating Two Session Cookies

**Symptom:** after logout, the browser keeps `SESSION` or the backend intermittently receives the wrong session value.

A sequence:

~~~http
# Initially issued cookie:
Set-Cookie: SESSION=OLD; Path=/app; Secure; HttpOnly; SameSite=Lax

# Logout deletes only Path=/:
Set-Cookie: SESSION=; Max-Age=0; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The second directive **does not necessarily delete** the `SESSION` cookie scoped to `Path=/app`. When a subsequent login sets a cookie with the same name and another Path, the browser can hold multiple `SESSION` cookies.

### Investigation Points

- In the browser cookie store, how many cookies share the same name across different Domains/Paths?
- Does every login/logout `Set-Cookie` match the exact Domain/Path of the cookie being deleted?
- Does the `Cookie` header on failing requests contain one or multiple values with the same name?
- Which cookie does the framework/server session resolver pick when names collide?
- Is the old cookie still bound to a valid session, or just stale state?

**How to fix:** align cookie names/scopes and deletion rules across all responsible components. Do not invent brittle `Cookie`-header parsing hacks; eliminate duplicate cookies at issuance and deletion time.

## 31. Scenario F — Cookie Is Sent, Yet Request Returns 403 After Login

A ticket says "the cookie isn't being sent", yet DevTools shows:

~~~text
POST /profile
  Cookie: JSESSIONID=...
  X-CSRF-TOKEN: pre-login token
  Response: 403
~~~

If the server restored authentication/session successfully, the root cause **is no longer a dropped browser cookie**. Possible causes:

- The old CSRF token was invalidated after login.
- The new session holds a different expected CSRF token than the form/SPA.
- A raw CSRF cookie was sent in a header while the CSRF handler expects a masked token.
- Authorization or method security denied access.
- The request hit a different chain or a gateway returned 403.

**Remediation direction:** look for `CsrfFilter`/`CsrfWebFilter`, `InvalidCsrfTokenException`, auth/authorization events, and the CSRF repository. Bootstrap a fresh CSRF token after auth transitions if needed. Do not change cookie `SameSite`/`Domain` blindly just because of a 403 status.

## 32. Error Classification Matrix: Which Cause Matches Which Observation?

| Symptom | First Suspect | How to Rule Out |
|---|---|---|
| Response has no `Set-Cookie` | Session not created/persisted or proxy stripped header | Use session lab and compare origin vs. public |
| Response has `Set-Cookie`, browser refuses to store | `Secure`, `SameSite=None` without `Secure`, Domain/prefix, expiry/policy | DevTools blocked reason |
| Cookie stored, HTTPS request to right host omits it | `Path`, `SameSite` context, `credentials`, expiry | Compare cookie scope and request type |
| Cookie omitted only over HTTP | `Secure` | Test via public HTTPS path |
| App host cookie does not go to API subdomain | Host-only `Domain` | Check which host issued the cookie |
| Cookie omitted on cross-site fetch | `SameSite`, third-party policies, `credentials` | Compare same-site control and DevTools reason |
| Cookie omitted on same-site cross-origin fetch | Default `fetch` credentials or host/path scope | Try `include` in lab; inspect `Cookie` header |
| Cookie omitted only on `/api/**` route | `Path` | Compare `Path` against browser-sent URL |
| `__Host-...` cookie not stored | Prefix rules violated | `Secure` + `Path=/` + no `Domain` |
| Browser shows cookie, JS cannot read it | `HttpOnly` | Check Request Cookies; do not disable `HttpOnly` arbitrarily |
| Cookie sent, yet backend sees anonymous | Session timeout/store, cookie name, node, or auth chain | Server trace and session lab |
| POST carries cookie yet returns 403 | CSRF/authorization/CORS/WAF | Rejecting layer + exception |
| OPTIONS carries no cookie | Preflight normally omits credentials | Inspect CORS config; do not force cookies |
| Login redirect loop | Missing cookie or auth/redirect config | Network redirects + auth state |
| Fails only in production behind proxy | `Secure`, host/path rewrite, forwarded headers, edge | Compare origin vs. public responses |
| Fails only on some nodes | Session store/affinity/canary | Correlate request ID and node |
| Form from bfcache uses stale token | Token/session transition | Valid token GET and POST after reload |

Never loosen cookie settings blindly based on a single table row. Both `Path` and `fetch.credentials` could be wrong simultaneously, or cookies could travel fine while the CSRF token is stale. **Prefer controlled experiments changing one variable at a time.**

## 33. Seven-Step Diagnostic Workflow, from Browser to Spring Security

~~~mermaid
flowchart TD
    A[API 401/302/403, suspected lost session cookie] --> B{Did real HTTP request occur?}
    B -- No --> C[Browser CSP, mixed content, CORS preflight, network]
    B -- Yes --> D{Did prior response have Set-Cookie?}
    D -- No --> E[Login/session creation, app, proxy, cookie writer]
    D -- Yes --> F{Did browser store the cookie?}
    F -- No --> G[Secure, SameSite=None, Domain, prefix, expiry, policy]
    F -- Yes --> H{Does failing request carry Cookie header?}
    H -- No --> I[Scheme, host, Path, SameSite, fetch credentials]
    H -- Yes --> J{Did server find the session?}
    J -- No --> K[Cookie name, session store, TTL, node, proxy]
    J -- Yes --> L[Authentication, CSRF, authorization, controller]
    G --> M[Single-variable control test, browser check]
    I --> M
    K --> M
    L --> M
    M --> N[Retest public path across target browsers]
~~~

### Step 1 — Identify the Exact Request

Record method, public URL (scheme, hostname, port, path), initiator, `Origin`, request ID, and status. In the browser, separate an `OPTIONS` preflight from real GET/POST requests. If the browser never sent a request due to CSP/mixed content, you cannot claim a cookie was missing from a request that never existed.

### Step 2 — Locate the Cookie-Issuing Response

Inspect `Set-Cookie` in the **final response through the proxy**, including redirects and logout. Compare against headers at the Spring origin if needed. Check whether any subsequent response deleted the cookie using `Max-Age=0` or past `Expires`.

### Step 3 — Confirm Cookie Storage

Inspect Application/Storage and blocked reasons. Verify `Secure`, `SameSite=None`/Secure, valid `Domain`, `Path`, prefixes, expiration, and third-party browser policies. Never infer from a response header that the browser accepted the cookie.

### Step 4 — Confirm Cookie Transmission

On the failing request, inspect **actual Request Cookies**. Compare against scheme, target hostname, `Path`, and browser site context. If JavaScript calls cross-origin, check `credentials`. Never use `document.cookie` as a yardstick for `HttpOnly` cookies.

### Step 5 — Confirm Session Restoration

If the cookie was transmitted, check the session resolver/container, cookie name, state store, login/logout events, session timeout, and load balancer. A cookie reaching the backend for an invalidated session still resolves as anonymous.

### Step 6 — Only Then Inspect Other Security Layers

If the session is intact, inspect the CSRF filter/token, authorization rules, method security, and security chain. Bad CORS headers can also block JavaScript from reading results even after the server processed POST. Do not lump those errors under "browser cookie broken".

### Step 7 — Add Regression Tests

Re-test `GET → login → redirect → GET API → POST with CSRF → logout` over the **public HTTPS path**, across target browsers, subdomains, and real cross-origin product flows. Use isolated lab test routes to avoid affecting business data.

## 34. Fixing the Right Bug While Keeping Security Boundaries Intact

| "Quick Fix" to Avoid | Risk | Appropriate Remediation |
|---|---|---|
| Removing `Secure` so cookies travel over HTTP | Session credentials risk exposure over unencrypted channels | Fix HTTPS, redirects, TLS proxy |
| Switching all cookies to `SameSite=None` | Broadens cross-site cookie transmission; still hits privacy blocks | Analyze actual SSO/iframe flows; design purposefully |
| Setting `Domain=example.com` on all session cookies | Expands subdomains receiving credentials | Prefer host-only or BFF/same-origin gateway |
| Setting `Path=/` on all cookies without review | May expose cookies outside the intended app scope | Choose `Path` matching public routes with clear trust boundaries |
| Disabling `HttpOnly` so JS can read session IDs | Increases impact of XSS | Keep `HttpOnly`; use dedicated CSRF token endpoint/cookie |
| Sending cookies via `fetch` without reviewing CORS | Risks sending credentials to untrusted APIs | Use `include` only for trusted APIs with CORS allowlists |
| Allowing all Origins with credentials in CORS | Opens unintended cross-origin access | Explicit allowlists; validate origins/methods/headers |
| Disabling CSRF so POST "stops returning 403" | Removes protection for state-changing browser requests | Fix session continuity and token flow |
| Disabling HTTP firewall because odd URLs fail | Masks URL/proxy normalization bugs | Use canonical URIs or review firewall with regression tests |
| Dropping HSTS or CSP to "stabilize cookies" | Weakens TLS and browser protections | Isolate root causes; preserve policies |
| Copying session IDs into `localStorage` | Exposes secrets to JavaScript; breaks cookie security model | Proper `HttpOnly`/`Secure` session cookies |
| Fixing cookie scope while ignoring logout | Stale cookies remain; sessions are not cleared properly | Test issuance and deletion with identical Domain/Path |
| Relying solely on curl to declare browser behavior healthy | Curl does not enforce SameSite/CORS like browsers | Browser E2E tests and DevTools |
| Printing cookie headers into tickets/CI logs | Leaks sessions, CSRF tokens, or personal data | Log only flags/attributes/request IDs |

**No single set of attributes fits every architecture.** Same-origin web UI session cookies, SSO cookies, embedded app cookies, and SPA cookies have different trust boundaries. Attribute changes must be weighed alongside authentication, CSRF, CORS, sessions, and browser privacy policies.

## 35. Comprehensive Practice Lab: Investigating Six Cookie Failures

**Context:** Create a Spring Boot lab using dummy data only, served over an HTTPS hostname controlled by the team. Implement both a Servlet version and a WebFlux version with `GET /session-lab/start`, `GET /session-lab/check`, a login form, and a CSRF-protected POST endpoint. Place a reverse proxy in front to test prefix rewriting.

### Tasks

1. **Baseline:** issue a `Secure; HttpOnly; SameSite=Lax; Path=/` cookie over HTTPS. Confirm the browser stores it and `/session-lab/check` restores the session.
2. **Secure:** request a public HTTP URL using the same browser. Observe whether the `Secure` cookie is sent, or if HSTS/mixed content blocks the request first. Base conclusions on real requests, not local HTTP.
3. **Domain:** issue a host-only cookie from `api.example.test`, then call `app.example.test`. Confirm the other host does not receive the cookie even though both hosts are same-site.
4. **Path:** set `Path=/app` and compare `/app/check` against `/api/check`; note the difference between `/app` and `/application`.
5. **SameSite:** use `front.other.test` and `api.example.test` over HTTPS, comparing cross-site `fetch` against top-level GET navigation. Inspect browser blocked reasons and matching controls.
6. **Fetch credentials:** from `app.example.test`, call `api.example.test` in the lab via a CORS allowlist; compare `same-origin` vs. `include` when cookie host/path match.
7. **CORS preflight:** send custom header `X-CSRF-TOKEN`; check whether OPTIONS is accepted and whether the browser sends the real POST.
8. **CSRF:** send POST with and without the session's matching CSRF token. Distinguish a missing session cookie from a CSRF handler rejecting a token.
9. **Logout:** issue a cookie with `Path=/app`, try deleting it with the wrong `Path`, then fix it; verify the cookie store and session state after logout.
10. **Servlet:** verify Spring Boot cookie properties and `SecurityFilterChain`, using MockMvc to test session state. Hit a real embedded servlet server to measure cookie headers.
11. **Reactive:** configure `CookieWebSessionIdResolver` and `SecurityWebFilterChain`; use WebTestClient to check response cookie attributes and continuity, then run browser tests.
12. **Proxy:** run login under public prefix `/portal` mapping to upstream `/backend`; fix cookie `Path`/rewrites so the browser sends cookies properly.
13. **Multi-node:** simulate unshared session storage. Observe that the `Cookie` header can still be sent while the server session is missing.
14. **Report:** build a table listing request URL, initiator/site context, `Set-Cookie`, stored?, sent?, session restored?, security chain, actual root cause, and minimal fix.

### Expected Results Template

| Test Case | Cookie Stored? | Can Cookie Be Sent? | Reason |
|---|---|---|---|
| HTTPS same-origin GET with matching Path | Yes | Possibly | Satisfies `Secure`, host/path, site, and policy |
| Non-local HTTP with `Secure` cookie | May remain in store | No | Scheme does not satisfy `Secure` |
| Different API hostname with host-only cookie | Yes | No | Domain scope |
| `Path=/app`, request `/api` | Yes | No | Path mismatch |
| Cross-site fetch, `Lax` cookie | Yes | Usually no | `SameSite` and/or browser third-party policy |
| Same-site cross-origin, default fetch | Yes | Usually no | `same-origin` credentials mode |
| Same-site cross-origin, `include` fetch + valid CORS | Yes | Possibly | Still subject to host/path/scheme and cookie policies |
| Cookie sent, yet server session expired | Yes | Yes | Backend cannot restore session |

"Possibly" outcomes must be verified in concrete target browsers and lab environments. Do not treat the table as a guarantee across every browser and version.

### Self-Assessment Questions

1. Why does `Set-Cookie` in a response not prove the browser saved the cookie?
2. What categories of conditions can stop a browser from sending a cookie it already stored?
3. How do `Secure` and `HttpOnly` protect two different aspects?
4. Why is `document.cookie` hiding `JSESSIONID` not necessarily a bug?
5. Why are `localhost` exceptions for `Secure` cookies insufficient for production verification?
6. How does `origin` differ from `site`? Can two subdomains be same-site yet cross-origin?
7. Under what conditions can `SameSite=Lax` send a cookie on cross-site top-level GET while omitting it on cross-site fetch?
8. Does a valid CORS allowlist automatically make the browser bypass `SameSite`?
9. Does `credentials: "include"` make a host-only cookie travel to a different hostname?
10. Why do OPTIONS preflights normally omit cookies and why should they not require authentication?
11. How does a cookie without `Domain` differ from one with an explicit `Domain`?
12. Why is `Domain=example.com` not a good default fix across multiple microservices?
13. Is a `Path=/app` cookie sent to `/application`? Why or why not?
14. When a reverse proxy rewrites `/portal` to `/backend`, which cookie `Path` does the browser evaluate?
15. What conditions does `SameSite=None` require, and what browser restrictions still apply?
16. What constraints must a `__Host-SESSION` cookie satisfy?
17. What does `Max-Age=0` mean? Why does deleting a cookie with the wrong `Path` cause bugs?
18. If a form GET has a CSRF token while POST omits `JSESSIONID`, what error occurs?
19. Can a POST 403 come from authorization rather than an omitted cookie?
20. Why do MockMvc and WebTestClient not completely replace browser SameSite testing?
21. How does the difference between Servlet `HttpSession` and Reactive `WebSession` affect cookie configuration?
22. When a cookie is sent yet node B cannot find the session, should you fix the browser or the session store?
23. Why might a cookie be accepted on top-level navigation yet blocked inside an iframe?
24. When should you change `fetch.credentials`, and when should you not?
25. Why must you never disable `Secure`, `HttpOnly`, or CSRF just to make a request succeed?

## 36. Key Takeaways

**Cookie issuance, browser storage, and browser transmission are three separate steps.** For `Secure`, inspect the public HTTPS scheme and TLS proxy; for `SameSite`, distinguish **same-origin from same-site** and compare top-level navigation, fetch, and iframes; for `Domain`, distinguish host-only cookies from domain cookies; for `Path`, check against **the browser's public URL**, not just the rewritten upstream path. `HttpOnly` blocks JavaScript from reading cookies, yet **does not stop the browser from sending them** when the request qualifies.

If the cookie was sent, proceed to check **session timeout, logout, session storage, cookie name, security chain, and authentication**. POST 403s can also come from stale CSRF tokens, CORS, authorization, or the firewall. Servlet and Reactive/WebFlux have separate session configurations: `HttpSession`/servlet container vs. `WebSession`/`CookieWebSessionIdResolver`. Use MockMvc/WebTestClient to verify server behavior, paired with DevTools and Playwright to prove browser policies on the public HTTPS path.

In `SPRING_SECURITY_HTTP_PROTECTION`, the goal is fixing the right layer while preserving **Secure/HttpOnly session cookies**, CSRF, CORS, security headers, CSP, HSTS, the HTTP firewall, and session protection mechanisms. Never relax cookies or disable defenses before determining why **that specific request** failed to carry the right session.
