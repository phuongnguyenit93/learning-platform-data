# Analyzing Redirect Loops and Wrong Post-Redirect Targets

## 1. Real-World Problem and Learning Objectives

A user opens `https://app.example.com/dashboard`, and the browser displays “Too many redirects.” Another user accesses the same app and gets redirected to `http://backend.internal:8080/login`, which is unreachable. Meanwhile, `ping` to the server looks fine, DNS resolves properly, and `curl` without following redirects returns a `302 Found` response very quickly.

These symptoms are not necessarily DNS, TCP, or TLS bugs. The server already returned a **valid HTTP response** instructing the client to issue **a new request to a different URL**. The fault typically lies in how multiple components—browser, reverse proxy, load balancer, application, authentication system, or API gateway—**generate and execute the redirect chain**.

This lesson belongs to the **HTTP and gRPC** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is to build an evidence-driven diagnostic workflow from symptoms and impact scope down to DNS, IP, routing, TCP, TLS, and HTTP; using headers, logs, packets/traces, and control probes to isolate the issue **without changing configurations by guesswork**.

After completing this lesson, you can:

- Correctly interpret HTTP status codes `301`, `302`, `303`, `307`, `308` and the `Location` header; understand the differences between changing URL, changing method, and resending body.
- Represent a redirect chain as discrete steps showing **prior URL, status, Location, next URL, timestamps, and responding component**.
- Distinguish **A → B → A loops**, self-redirect loops back to A, overly long redirect chains, and **redirects to wrong hostname/scheme/port/path**.
- Run controlled inspections using `curl`, DevTools, reverse proxy/ingress logs, application logs, and identity providers without exposing tokens, cookies, or bypassing TLS policies.
- Recognize classic faults caused by HTTPS termination, `Forwarded`/`X-Forwarded-Proto`, canonical URLs, cookies, OAuth/OIDC, load balancing, and cached redirects.
- Understand why native gRPC, gRPC-Web, and HTTP/3 do not necessarily handle redirects the same way ordinary HTTP browsers do.
- Write conclusions identifying **the first wrong redirect hop**, the mechanism producing it, verified facts, and the next test step.

> **Core rule:** A single `302` is not an error. Determine **who requested the redirect**, **where it points**, **whether the client executed that step**, and **what happened at the next URL**. “Too many redirects” describes the consequence, not the root cause.

The names `app.example.com`, `auth.example.com`, `api.example.com`, `backend.internal` and IPs `192.0.2.20`, `198.51.100.20`, `203.0.113.20` in this lesson are illustrative examples only. Do not assume they are active endpoints. Test only on authorized systems/URLs and with side-effect-free operations.

## 2. How Redirects Work

In HTTP, a server can return a 3xx status code and a `Location` header instructing the client to visit another resource. The client **may** issue a new request according to its policy, yet each redirect is a separate step with consequences such as changing hostnames, network paths, cookies, and authorization scope.

~~~text
Client                           app.example.com                  auth.example.com
   |                                   |                                  |
   | GET /dashboard                    |                                  |
   |---------------------------------->|                                  |
   | 302 Location: /login              |                                  |
   |<----------------------------------|                                  |
   | GET /login                         |                                  |
   |---------------------------------->|                                  |
   | 302 Location: https://auth.example.com/start                     |
   |<----------------------------------|                                  |
   | GET /start ------------------------------------------------------->|
   |                                                                     |
   | 200 OK: login page <-----------------------------------------------|
~~~

This chain has **two redirects followed by a final 200 response**—it is not a loop. Failures occur only if:

- The next URL is unreachable, points to the wrong environment, or is blocked by policy.
- Components bounce back and forth without converging, e.g., `/dashboard → /login → /dashboard → /login`.
- The client cannot satisfy a server precondition (session cookie, auth, CSRF state, HTTPS, permissions), causing repeated redirects.
- The browser or HTTP library does not follow redirects as designed, or unexpectedly alters method/body.

### Concepts to Record Separately

| Concept | Diagnostic definition | Example |
| --- | --- | --- |
| **Original URL** | The URL the client actually requested | `https://app.example.com/dashboard` |
| **Status** | HTTP code of a specific response | `302 Found` |
| **Location** | Target value advertised by the server | `/login` or `https://auth.example.com/start` |
| **Resolved URL** | Absolute URL the client resolves from a relative Location | `https://app.example.com/login` |
| **Final URL** | The last URL the client reached (if any) | `https://auth.example.com/start` |
| **Redirect hop** | One cycle of receiving a redirect and issuing a new request | Hop 1, hop 2, ... |
| **Origin** | Combination of scheme + host + port | `https://app.example.com:443` |
| **Failing hop** | First step with an anomalous target or policy | `Location: http://backend.internal:8080/login` |

**Do not keep only the final URL.** The final URL may be an error page or a valid login screen. To find the root cause, save **the entire chain**, especially the first Location that goes wrong.

## 3. HTTP 3xx Codes to Interpret Accurately

| Code | Common meaning | Impact on method/body when client auto-follows |
| --- | --- | --- |
| `301 Moved Permanently` | Resource moved permanently to another URI | For POST, some user agents rewrite to GET due to legacy compatibility; never assume body is preserved |
| `302 Found` | Temporarily moved to another URI | Many clients/browsers rewrite POST to GET when auto-following |
| `303 See Other` | View another resource, typically after POST to move to a results page | For non-HEAD requests, clients normally follow using GET; avoids resending POST body |
| `307 Temporary Redirect` | Temporary move, **preserving method and body** when followed | POST stays POST; evaluate risk of repeating non-idempotent actions |
| `308 Permanent Redirect` | Permanent move, **preserving method and body** when followed | Same method/body behavior as 307, with permanent semantics |
| `300 Multiple Choices` | Multiple representations/targets available | Do not assume clients auto-select one like 302 |
| `304 Not Modified` | Conditional cache response | **Not** an instruction to navigate to a new URL |

Outside 3xx, `Location` can appear with `201 Created` to indicate a newly created resource, which **does not mean redirect**. A `200 OK` containing JavaScript `window.location=...` or a `meta refresh` tag can trigger browser navigation, yet that is **client-side navigation**, not an HTTP 3xx redirect.

### 3.1. Example: Method Change Causing an Incident

~~~text
POST https://app.example.com/login
→ 302 Location: /dashboard
→ Browser normally sends GET https://app.example.com/dashboard

POST https://api.example.com/upload
→ 307 Location: https://storage.example.com/upload
→ Compliant client resends POST body to storage.example.com
~~~

The second case requires evaluating **safety of forwarding body/Authorization to a new origin** and the risk of repeating side effects. Never use `curl -L` on a POST that executes payments, mutates data, or uploads large files just to inspect redirects without confirming safe behavior. Prefer GET/HEAD endpoints designed for diagnostics.

### 3.2. Browsers and API Clients Do Not Always Behave Identically

Browsers handle redirects alongside URL rules, caching, cookies, mixed content checks, and browser security policies. An API client, mobile SDK, or HTTP library may:

- Not follow redirects by default or enforce a strict max hop limit.
- Rewrite POST to GET differently, especially on 301/302.
- Refuse to forward Authorization headers to a different host.
- Block redirects from HTTPS to HTTP or to unapproved origins.
- Require application code to handle `Location`; native gRPC is a distinct case.

Record the exact **user agent/library/version** of the failing client. Just because a browser follows `302` does not mean a gRPC client or backend job will.

## 4. Classify the Failure Before Running Tools

### 4.1. Self-Redirect Loop Back to the Same URL

~~~text
GET https://app.example.com/dashboard
  302 Location: https://app.example.com/dashboard
GET https://app.example.com/dashboard
  302 Location: https://app.example.com/dashboard
...
~~~

This is a cycle of length 1 at the URL level. Causes include overly broad redirect rules, an app thinking requests did not arrive over HTTPS, or auth middleware redirecting without a termination condition.

### 4.2. Two- or Multi-URL Loop

~~~text
https://app.example.com/
  → 301 https://www.app.example.com/
  → 302 https://app.example.com/
  → 301 https://www.app.example.com/
  → ...
~~~

Loops can also traverse **a login flow**:

~~~text
/dashboard → /login → /sso/start → /callback → /dashboard → /login
~~~

Auth loops require examining cookie/session state, state/nonce, redirect URIs, and identity provider policies—not just host/scheme.

### 4.3. Wrong Destination After Redirect

~~~text
GET https://app.example.com/dashboard
→ 302 Location: http://backend.internal:8080/login
~~~

Destination URLs can be wrong in several ways:

| Wrong destination part | Symptoms | Configurations worth checking |
| --- | --- | --- |
| **Scheme** `http` instead of `https` | Browser blocks mixed content, HSTS intervenes, login drops Secure cookies | TLS termination, `X-Forwarded-Proto`, URL generation |
| **Host** internal or wrong tenant host | Client DNS fails, cert mismatch, wrong tenant | Canonical base URL, `Host`/`X-Forwarded-Host`, virtual hosts |
| **Port** `:8080`/`:8443` | Client hits port closed externally | Reverse proxy, internal/external port mapping |
| **Path** wrong prefix | Redirects to `/login` instead of `/portal/login`, yielding 404 | Ingress rewrites, app context path, `X-Forwarded-Prefix` |
| **Query string** loses `state`/`returnUrl` | Login returns to wrong page, CSRF state error | URL encoding, callback handler, proxy rewrites |
| **Out-of-allowlist origin** | Sends user to unexpected site, open redirect risk | Validation of `next`/`return_url`, Host header trust |
| **Anomalous IP/edge** | One LB IP emits a different Location, intermittent errors | Inconsistent rollout, per-node proxy config |

**A wrong destination is not the same as a redirect loop.** A single 302 to an internal address followed by a DNS timeout should be classified as **wrong redirect target**, not “too many redirects.” Accurate terminology helps route to the right team.

## 5. URL Normalization and Identifying a True Loop

Servers can return `Location` as an **absolute URI**, absolute path, or relative reference:

~~~text
Current URL: https://app.example.com/products/item?id=7

Location: /login
→ https://app.example.com/login

Location: ../login
→ https://app.example.com/login

Location: ?lang=vi
→ https://app.example.com/products/item?lang=vi

Location: //auth.example.com/start
→ https://auth.example.com/start

Location: https://auth.example.com/start
→ https://auth.example.com/start
~~~

A reference starting with `//` is a **network-path reference**: it inherits the scheme of the current URL. If the prior step was HTTP, the next step can also be HTTP. Never see `//auth.example.com` and assume HTTPS.

### 5.1. Do Not Compare URLs by Raw Strings Alone

When checking whether a URL loops, keep in mind:

- Scheme and hostname are typically case-insensitive; path and query may be case-sensitive.
- Default ports `:443` for HTTPS and `:80` for HTTP may collapse to the same origin after normalization.
- Paths like `/a/../login` or `/login?next=%2Fdashboard` may be normalized by URL parsers, while proxy and app decoding/rewriting can diverge.
- Fragments `#section` are not sent as part of ordinary HTTP request targets; browsers may preserve fragments across redirects, yet servers do not build responses from them.
- Cookies/sessions represent hidden state: **visiting the same URL again** can be valid in a login flow if session state changed. Call it a loop error only when repeated steps **make no progress** and lack a stopping condition.

Tabulate measurements as:

| Hop | Request URL | HTTP status | Raw Location | Resolved next URL |
| ---: | --- | ---: | --- | --- |
| 0 | `https://app.example.com/dashboard` | 302 | `/login` | `https://app.example.com/login` |
| 1 | `https://app.example.com/login` | 302 | `/dashboard` | `https://app.example.com/dashboard` |
| 2 | `https://app.example.com/dashboard` | 302 | `/login` | `https://app.example.com/login` |

**Evidence-backed conclusion:** The data shows URLs A ↔ B looping under the current request conditions. **You cannot yet claim** whether the root cause is a dropped cookie, bad middleware, or auth backend error without inspecting logs and session state at each hop.

## 6. Preflight: Locate the Right Client, Service, and Blocking Point

Before probing, record:

| Question | Example |
| --- | --- |
| Which URL and method did the user invoke? | `GET https://app.example.com/dashboard` |
| Which HTTP version and transport? | HTTP/1.1 or HTTP/2 over TCP/TLS; HTTP/3 over QUIC |
| Are there proxies, VPN, CDN, Ingress, or service mesh? | Client → CDN → Ingress → app |
| Which IP did DNS return and which IP did the client pick? | `192.0.2.20:443` |
| Where does TLS terminate? | CDN, load balancer, or backend |
| Logged in or unauthenticated session? | Valid or expired cookie/session |
| Single browser or all clients? | Browser A, mobile SDK, curl, gRPC client |
| Started after which change? | Rewrite rule, TLS offload, deploy, IdP callback, cookie policy |
| Are request IDs / trace IDs available? | Used to correlate logs across hops |

**Do not test by immediately changing names, switching HTTP to HTTPS, or pinning IPs.** Doing so alters too many variables at once. First capture the **original request** and the actual response chain experienced by the failing client.

## 7. curl: Inspect the First Redirect Step First

### 7.1. Without Automatically Following Redirects

By default, `curl` **does not auto-follow HTTP redirects** unless `-L`/`--location` is passed. Use this to capture the first 3xx response:

~~~bash
# Safe GET to an authorized endpoint; do not auto-follow Location.
# -D - prints response headers to stdout; -o /dev/null discards body.
curl -sS -D - -o /dev/null \
  --connect-timeout 4 --max-time 15 \
  https://app.example.com/dashboard
~~~

Illustrative simulated output:

~~~http
HTTP/2 302
date: Tue, 08 Dec 2026 03:00:00 GMT
location: /login
cache-control: no-store
set-cookie: session=REDACTED; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

**Never include real `Set-Cookie` values in reports.** When documenting, keep only the cookie name and relevant attributes (`Path`, `Domain`, `Secure`, `SameSite`, `Max-Age`) with the value completely redacted.

A given URL may return 301/302/307/308 or even 200 depending on authentication state. Compare against the response the **failing browser/app** actually received, not solely a cookieless shell probe.

### 7.2. Following Redirects with Bounds Once Safety Is Verified

~~~bash
# ONLY for safe GET/HEAD endpoints and known valid targets.
# -L follows redirects, --max-redirs bounds hop count.
curl -sS -L --max-redirs 5 \
  --connect-timeout 4 --max-time 20 \
  -o /dev/null \
  -w 'final_status=%{http_code} hops=%{num_redirects} final_url=%{url_effective}\n' \
  https://app.example.com/dashboard
~~~

This command can return an error if the redirect limit is exceeded; record **exit code and stderr**, not only `final_status`. `num_redirects` counts redirects curl followed in that run; `url_effective` is curl’s final URL, which does not automatically mean it is **business-correct**.

Never use unbounded `-L` on URLs containing query tokens or redirecting to unverified hosts. Never pass `--location-trusted` to forward credentials across redirected hosts; leaking `Authorization` or cookies cross-origin has security consequences. For 307/308, avoid replaying side-effecting POST/PUTs in production.

### 7.3. Record Every Hop, Not Just the Final URL

~~~bash
# -v prints request/response headers and redirect progression;
# may expose cookies, Authorization, or internal URLs, so capture only when authorized.
curl -v -L --max-redirs 4 \
  --connect-timeout 4 --max-time 20 \
  -o /dev/null \
  https://app.example.com/dashboard
~~~

Read in order:

1. `> GET /dashboard` and `> Host: app.example.com`: **where the request is going**.
2. `< HTTP/... 302`: **status from which component**.
3. `< location: ...`: **where the server asks to go**.
4. “Issue another request to this URL” / next request: **how curl resolved `Location`**.
5. `remote IP`/TLS SNI/proxy: did the next step hit a different edge?
6. When returning to a previously seen URL, check whether cookies/method/host changed or the exact same conditions repeated.

When sharing logs, strip `Authorization`, `Cookie`, `Set-Cookie`, URL tokens, and PII. `curl -v` can print query strings and sensitive metadata. Avoid `--trace-ascii` or raw traces unless data scope is verified, as they record far more than needed.

### 7.4. HEAD Is Not Always Equivalent to GET

~~~bash
# HEAD: use only when you know the application serves HEAD per policy.
curl -I --connect-timeout 4 --max-time 12 \
  https://app.example.com/dashboard
~~~

`-I` sends HEAD instead of GET. Middleware, endpoints, WAFs, or auth flows may handle HEAD differently from GET; HEAD might return 200 while GET redirects. Thus **never use HEAD as substitute proof for GET** if user symptoms happen on GET. Similarly, sending OPTIONS to check CORS preflight is a separate case, not a regular GET redirect.

### 7.5. Pinning an IP While Preserving Hostname, SNI, and HTTP Host

When suspecting one edge behind a load balancer returns a different Location:

~~~bash
# Pin the connection IP in a direct curl probe,
# preserving URL hostname for SNI, cert verification, and Host.
curl -sS -D - -o /dev/null \
  --resolve 'app.example.com:443:192.0.2.20' \
  --connect-timeout 4 --max-time 12 \
  https://app.example.com/dashboard
~~~

Never replace the URL with `https://192.0.2.20/dashboard` and treat the probe as equivalent: SNI, SAN certificate, and HTTP Host may change, causing the server to emit redirects from a default virtual host. If curl routes via a proxy, the proxy opens the target connection, so client-side `--resolve` may not force the IP the proxy uses. Document proxy path and real peer IP.

## 8. Browsers: Network Redirects Differ from Client-Initiated Redirects

Browsers have multiple navigation mechanisms: HTTP 3xx, HSTS upgrades, JavaScript, HTML meta refresh, service workers, and security policies. These must be separated.

### DevTools Workflow

1. Open the **Network** tab and enable **Preserve log** before reproducing so requests are not lost across page transitions.
2. Record timestamp, action, and initial **document navigation**; for SPAs, also watch related fetch/XHR calls.
3. Inspect **Status**, **Request URL**, **Response Headers → Location**, **Request Headers → Host/Origin/Referer**, and **Initiator** for each entry.
4. If the failure occurs only when logged in, inspect **cookie attributes and save/send outcomes** via the browser’s security/application tools without exporting cookie/token values.
5. Separate **server responses** from internal browser steps (such as HSTS) or JavaScript navigation; do not blame every jump on a backend 302.
6. Export a **sanitized** hop table, then trace request IDs into ingress/app logs.

### 8.1. HSTS and “307 Internal Redirect”

Browsers can auto-upgrade `http://app.example.com` to `https://app.example.com` via **HTTP Strict Transport Security (HSTS)** or HSTS preloading. DevTools may display “307 Internal Redirect,” which can be a **browser-internal decision**, not a 307 response sent by the server over the network.

This matters when an engineer:

- Sees 307 in the browser while `curl` shows no corresponding response.
- Tests a fresh browser/device and observes different behavior due to HSTS/cache/state.
- Confuses an HTTP↔HTTPS proxy loop with an HSTS upgrade designed for security.

Separate **actual wire response headers** from **user-agent-generated navigation**. Never disable HSTS or wipe security policies broadly just to make a test pass. Use a clean test environment for controls and document HSTS/cache state.

### 8.2. Cached 301/308 Redirects Can Mask Fixed Server Configs

301 and 308 denote permanent redirects; browsers and intermediary caches may store them per HTTP caching rules. After an operator fixes a rule, some clients continue using the cached redirect. In such cases:

- Check browser cache, CDN/reverse proxy cache, and relevant `Cache-Control` headers.
- Compare the failing client against a cache-free/cookieless probe **in an authorized environment**.
- Capture cache hit evidence, response `Age`, and before/after hops; “no request hits at the server” may simply mean the client applied a cached redirect.
- Do not switch 301→302 system-wide or purge the entire CDN cache before assessing scope, TTL, and impact.

A browser that has never visited the URL may show a different chain than one holding an old cached redirect. That is a **vital clue**, not automatic proof the CDN is broken.

## 9. HTTPS Termination and HTTP ↔ HTTPS Loops

One of the most common causes is an application behind a reverse proxy **receiving plain HTTP internally** while external clients connect over HTTPS.

~~~text
Client
  GET https://app.example.com/dashboard
        |
        v
Ingress / Load Balancer (TLS termination)
  receives HTTPS from client
  forwards HTTP to backend:8080
        |
        v
Backend app sees HTTP scheme if unaware of proxy
  301 Location: https://app.example.com/dashboard
        |
        v
Client requests HTTPS again
  → Ingress forwards HTTP to backend again
  → Backend emits 301 HTTPS again
  → self-redirect loop on same URL
~~~

**Strong indicator:** On every hop the client requests `https://app.example.com/dashboard`, yet backend logs record request scheme `http` and emit an HTTPS-enforcing redirect. Identify where the app derives scheme and whether it **properly trusts headers from the authorized reverse proxy**.

### 9.1. Common Headers in a Proxy Chain

| Header/field | Intended purpose | Failure if misconfigured |
| --- | --- | --- |
| `Host` | Host targeted by HTTP request | Backend picks wrong virtual host, generates wrong absolute URLs |
| `Forwarded` | Standardized client/proxy info, e.g., `proto`, `host` | Parser/trust chain discrepancies, client spoofing |
| `X-Forwarded-Proto` | Original scheme `http`/`https` reported by proxy | Backend always thinks request is HTTP or trusts spoofed headers |
| `X-Forwarded-Host` | Client-facing host if passed by proxy | Redirects to internal host or non-allowlisted host |
| `X-Forwarded-Port` | External port accessed by client | Emits `Location` containing internal port 8080 |
| `X-Forwarded-Prefix` | External prefix mapped/rewritten by proxy | Redirect omits `/portal` or duplicates the prefix |

**Security warning:** Clients **can inject** these headers if the edge does not strip/overwrite them and the app trusts them blindly. Trust `Forwarded`/`X-Forwarded-*` strictly from proxies in an **explicitly configured trust chain**. Never “quick-fix” by trusting all proxy headers from the Internet; that enables open redirects, Host header poisoning, corrupted password-reset links, and security bypasses.

### 9.2. How to Verify Before Fixing

1. At the client, read the first `Location` and note scheme/host/path.
2. Locate the request ID in ingress and backend logs at the same timestamp.
3. At ingress, record **external scheme/host**, backend upstream target, and the normalized forwarding headers the proxy **actually emits**.
4. At backend, record the **scheme/host trusted by the framework** to construct URLs, without logging token/cookie contents.
5. Audit trusted proxy config, TLS termination, redirect policies, and app base URL.
6. Test in an authorized environment with requests **that do not weaken security**; after fixing, re-measure from the same client.

With multi-tier CDN→LB→Ingress→app paths, trace which tier overwrote headers. Do not claim “backend generated a bad redirect” if the CDN issued the 301 before reaching the backend.

## 10. Canonical Host, Ports, and Path Rewrites

### 10.1. Two Canonicalization Policies Fighting Each Other

~~~text
CDN rule:         app.example.com → www.app.example.com
Application rule: www.app.example.com → app.example.com
~~~

Each rule looks sensible to its own team, yet together they form a **two-hostname loop**. Use hop tables and `Location` logs to identify the two components creating opposing arrows. A sound design requires **one consistent canonical hostname** across CDN, proxies, app, auth, and SEO rules.

### 10.2. Trailing Slashes, Path Prefixes, and URL Encoding

~~~text
Proxy:  /portal  → /portal/
App:    /portal/ → /portal

External proxy: https://app.example.com/portal/login
Backend:        http://app:8080/login
Wrong Location: /login                 (missing /portal)

Other Location: /portal/portal/login   (prefix added twice)
~~~

Never edit rewrite regexes before checking **the request URI reaching the backend**, the raw `Location` returned by the backend, and the `Location` after any proxy rewrite. Trailing slashes, percent-encoding, query strings, and path normalization can misapply rules or create security impact.

### 10.3. Redirecting to an Internal Port

Backend runs on `http://10.x.x.x:8080` while users must access `https://app.example.com`. If the app builds absolute URLs from its local socket, it may return:

~~~http
HTTP/1.1 302 Found
Location: http://backend.internal:8080/login
~~~

External clients cannot resolve internal backend names or reach that port. Check canonical external base URL, proxy forwarded host/port, and framework settings. **Never expose internal ports to the Internet** just so clients can follow a broken redirect.

## 11. Login, Sessions, and Auth Loops

A login loop can look like:

~~~text
GET /dashboard
  → 302 /login
GET /login
  → 302 https://auth.example.com/authorize?...&state=...
IdP authenticates successfully
  → 302 https://app.example.com/callback?code=...&state=...
GET /callback
  → 302 /dashboard
GET /dashboard
  → 302 /login      (still fails to recognize session)
~~~

This is not merely a routing error. Login state is **lost or rejected** at some step: cookie not stored/sent, session store out of sync, broken callback, invalid CSRF state/nonce, or failed code/token exchange.

### 11.1. Facts to Cross-Check

| Observation | Discriminating question | Where to look |
| --- | --- | --- |
| Login succeeds at IdP, app still redirects to `/login` | Did the app create a session after callback? | Auth callback logs, session store, trace ID |
| `Set-Cookie` present, yet next request lacks cookie | Are cookie Domain/Path/Secure/SameSite compatible with browser policy? | DevTools cookie diagnostics, sanitized response/request metadata |
| Fails only on Browser A | Cache, cookie jar, tracking protection, HSTS, extensions? | Browser logs and clean control session |
| Fails only after `app` ↔ `www` hostname switch | Does session cookie scope match the new host? | Set-Cookie Domain/Path, canonical host policy |
| Fails on only one pod behind LB | Session store, signing/encryption keys, clock skew, stickiness? | Pod/config hash, session backend, LB logs |
| Callback redirects back to `http://...` | Are external base URL and proxy scheme/trust set? | Auth client config, trusted proxies |
| Callback `state` invalid | Were state/nonce/correlation cookies preserved and matched? | Sanitized IdP/app logs, browser cookie metadata |

`SameSite` and `Secure` are especially critical in multi-origin SSO flows. `SameSite=Strict` cookies may be withheld on certain cross-site navigations; `SameSite=None` requires `Secure` in modern browsers. Still, **never blindly change all cookies to `None`**: align with SSO design, cross-site boundaries, and required security posture. Browsers and policies differ.

### 11.2. OAuth/OIDC Redirect URI Is Not Arbitrary

Identity providers validate `redirect_uri` against a registered allowlist. If a reverse proxy/app constructs `http://backend.internal/callback` instead of `https://app.example.com/callback`, the IdP may reject it or redirect to an unreachable endpoint. This is a **URL generation/configuration** bug—never fix it by enabling uncontrolled wildcard callbacks.

Preserve `state`, `nonce`, PKCE verifier, and callback correlation per standard; **never attach real codes, states, or tokens to tickets**. Only authorized hashes/IDs and per-step valid/invalid results are needed.

### 11.3. Inspecting a Login Attempt via Event Timeline

~~~text
09:11:00  /dashboard 302 → /login
09:11:01  /login 302 → IdP /authorize
09:11:08  IdP 302 → /callback
09:11:09  /callback 302 → /dashboard; Set-Cookie session present
09:11:10  /dashboard 302 → /login; request lacks valid session cookie
~~~

**Better hypothesis than “auth is broken”:** session persistence fails on **the transition from callback to dashboard**. Next check why the cookie was not sent or accepted (Domain/Path/SameSite/Secure/session signing) rather than editing DNS or opening firewalls when HTTP hops already reach the backend.

## 12. Redirect Caching, CDNs, and Load Balancing

Issues can appear intermittently by IP/edge or cache state:

- **CDN generates 301** before reaching origin, while the origin app has a different rule.
- One proxy instance retains an old canonical config after a rolling deploy.
- One region or CDN POP caches a different 301/308 than others.
- Browsers hold old permanent redirects even after origin is fixed.
- A/B deployments or service mesh routes direct the same host to backends with different base URLs.
- Sessions are unshared across replicas, landing post-redirect requests on a node unaware of the login.

### 12.1. Comparing Edges While Preserving SNI and Hostname

If multiple authorized IPs exist, test each IP with `curl --resolve` using **identical hostname, path, method, and cookie state**. Record:

| Edge/IP | Initial status | Location | Next hop outcome | Deploy/config version |
| --- | ---: | --- | --- | --- |
| `192.0.2.20` | 302 | `/login` | Valid | Revision A |
| `192.0.2.21` | 301 | `http://backend.internal/login` | Wrong target | Revision B |

This simulated result **suggests per-edge config drift**, yet does not prove Revision B is the sole cause until logs verify whether the CDN or backend created the response.

### 12.2. Cache Headers and Redirect Age

Record `Cache-Control`, `Age`, `Via`, `Server`, and CDN cache headers **if provided and properly understood**. Absence of `Age` does not prove caching wasn’t involved. A 301/308 can be cached by browsers or intermediaries per HTTP caching rules; deploy timestamps vs. cache age provide strong evidence.

Purge caches only within authorized scope; never wipe the entire CDN cache to hide an uninvestigated loop.

## 13. Redirects and Security Boundaries

Redirects can cross origins, making them **more than just a UX concern**.

### 13.1. Open Redirects

An endpoint such as:

~~~text
GET /redirect?next=https://somewhere.example/
→ 302 Location: https://somewhere.example/
~~~

can become an **open redirect** if the app accepts arbitrary user-supplied URLs without validation. This creates phishing risks, credential theft, or broken auth flows.

Safe verification:

- Identify where `next`/`returnUrl` comes from and how the app validates target URLs against an **allowlist/same-origin policy**.
- Never send real users to unverified domains or attach real tokens/cookies to test URLs.
- Check how the app handles invalid values: it should reject or fall back to a safe default per design.
- Never bypass validation just to force a desired redirect during debugging.

### 13.2. Header Spoofing and Host Poisoning

If an app trusts arbitrary client-supplied `X-Forwarded-Host` or `Host` headers to construct absolute URLs, attackers can trick the server into emitting `Location` pointing to a spoofed domain. Check:

1. Does the edge **normalize/overwrite** forwarded headers before passing to the backend?
2. Does the backend trust only **known proxies**?
3. Is a canonical external hostname configured/allowlisted?
4. Do redirect logs show anomalous target hosts correlated with client sources or request headers?

Never test host/redirect spoofing against out-of-scope domains, and never run policy-breaking tests in production.

### 13.3. Credentials and HTTP → HTTPS → HTTP

Redirecting from HTTPS to HTTP can leak URL/query contents, drop Secure cookies, or downgrade connection security. Modern browsers and API clients often reject downgrades. Never enable flags allowing `Authorization` to cross arbitrary hosts. Never use `curl -k`, disable HSTS, or turn off TLS checks to treat reaching a bad target as success.

## 14. How Do HTTP Redirects Differ from Native gRPC Failures?

**Native gRPC** typically uses HTTP/2 with gRPC framing. An RPC is not simply “browser GET then follow 302.” gRPC binds tightly to HTTP/2 `:method`, `:path`, `content-type`, and **gRPC status in trailers**. A gateway returning HTTP 301/302/307/308 does not mean a gRPC client will **auto-follow `Location`** like a browser.

### 14.1. Separating Three Contexts

| Context | Typical behavior | Failures to observe |
| --- | --- | --- |
| **REST/browser HTTP** | User agent may auto-follow 3xx and Location | Redirect loops, wrong host, method change, cache/cookies |
| **Native gRPC over HTTP/2** | Client handles RPC status and HTTP/2/gRPC semantics; does not auto-follow 3xx like a browser | Non-gRPC HTTP response, missing `grpc-status`, status mapping, or protocol errors |
| **gRPC-Web via browser/proxy** | Traffic flows through gRPC-Web and browser fetch/CORS, usually with a translating proxy | Cross-origin redirects, CORS preflight, cookies, proxy routing, wrong content-type/status |

In native gRPC, an HTTP redirect from a proxy typically yields an RPC error or an HTTP status **mapped to a gRPC status** depending on the client implementation, rather than visible browser-like redirect chains. Therefore, if someone reports “the gRPC service is redirecting to login”:

- Determine whether the client uses native gRPC or gRPC-Web.
- Record **actual HTTP status**, response headers, and gRPC status/trailers (if any).
- Check whether proxy/ingress is applying browser-oriented HTTP auth/login rules to a gRPC endpoint.
- Check ALPN `h2`/HTTP/2 transport, TLS/SNI, and the gRPC listener/port.
- Never assume a gRPC client can complete a 302-based login flow.

### 14.2. Example: SSO Middleware Returning 302 to gRPC

~~~text
gRPC client
  POST /orders.OrderService/GetOrder (HTTP/2)
       |
       v
Ingress applies middleware requiring browser session
  HTTP/2 302
  Location: /login
       |
       v
gRPC client receives no valid gRPC response
  → RPC fails, even though initial TLS/TCP/HTTP2 worked
~~~

**Accurate conclusion:** Gateway/middleware emitted an HTTP redirect inappropriate for the RPC protocol. Verify the intended gRPC auth policy (metadata tokens or mTLS per design) instead of configuring clients to “follow all 302s” as a generic workaround.

### 14.3. gRPC Tooling Must Match the Protocol

`grpcurl` is helpful when authorized and when the server supports service reflection or you have the matching proto descriptor:

~~~bash
# Example gRPC endpoint with TLS; "list" requires server reflection enabled.
grpcurl -vv api.example.com:443 list

# Run RPC probes only with side-effect-free methods,
# authorized data and permissions; syntax per actual proto.
# grpcurl -vv -d '{}' api.example.com:443 package.Service/Health
~~~

If `grpcurl list` reports reflection unavailable, **that does not prove the gRPC server is broken**: many production servers intentionally disable reflection. Use provided proto/descriptors or a supported health RPC. `grpcurl -plaintext` is strictly for endpoints **designed for h2c/insecure in test environments**, never to strip TLS in production.

For redirect-related gRPC errors, compare:

| Source | What to record |
| --- | --- |
| gRPC client logs | RPC method, target authority, deadline, status, and secret-redacted metadata |
| Ingress/proxy access logs | HTTP/2 status, request `:path`, `:authority`, upstream, response Location |
| Backend gRPC logs | Did RPC reach backend, what status/trailers were emitted |
| TLS/ALPN | Did client and proxy negotiate HTTP/2 with proper SNI/cert |
| Auth middleware | Is a browser login flow being enforced on API/RPC routes |

### 14.4. gRPC-Web and CORS Preflight

gRPC-Web often uses browser fetch/XHR; browsers enforce **CORS** and send `OPTIONS` preflight requests. A cross-origin redirect on preflight or an endpoint returning 302 to a login page can be blocked/surfaced by the browser as a CORS error instead of rendering a login screen.

When DevTools reports a “CORS error”:

1. Check whether **OPTIONS preflight** ran and what status/Location it received.
2. Check origin and `Access-Control-Allow-Origin`/methods/headers per policy; never open `*` indiscriminately with credentials.
3. Verify the gRPC-Web proxy forwards requests properly to the backend.
4. Separate browser CORS/redirect failures from backend-emitted `grpc-status` errors.

Never disable CORS or bypass authentication to make a request pass and call it fixed.

## 15. HTTP/2, HTTP/3, and Redirects

HTTP 3xx codes and `Location` semantics remain consistent across HTTP versions, yet **transport paths and observation tools differ**:

- HTTP/1.1 typically runs over TCP; response headers are straightforward to inspect via curl/ingress logs.
- HTTP/2 typically runs over TLS/TCP (`h2`) using `:scheme`, `:authority`, `:path` pseudo-headers; listeners/gateways may enforce version-specific policies.
- HTTP/3 runs over QUIC/UDP, and UDP/QUIC path issues can cause clients to fall back to HTTP/2 before encountering the redirect.

If HTTP/2 returns the right Location while HTTP/3 returns the wrong one, prioritize inspecting **TLS/QUIC terminators, edge rules/revisions, forwarding metadata, and the HTTP/3 path**. Never use `nc -vz host 443` (TCP 443) as proof for HTTP/3.

If supported by `curl`:

~~~bash
# HTTP/2 over TLS/TCP, depending on curl build.
curl -v --http2 --connect-timeout 4 --max-time 12 \
  https://app.example.com/dashboard

# HTTP/3 over QUIC/UDP, only when curl is built with HTTP/3 and endpoint supports it.
curl -v --http3-only --connect-timeout 4 --max-time 12 \
  https://app.example.com/dashboard
~~~

An “option unsupported” error indicates a missing tool feature, not lack of server support. `--http3` differs from `--http3-only` in build-dependent fallback behavior; always log **the actual negotiated protocol** when comparing.

## 16. Logs and Tracing: Finding the “First Wrong Hop” at the Right Component

Full access logs can be long, yet diagnosing redirects requires at minimum:

| Field | Why it matters |
| --- | --- |
| Timestamp with timezone, request/trace ID | Correlate the same request across CDN, ingress, app, IdP |
| Source/client type, network path | Failures specific to a site, browser, container, or VPN |
| External scheme/host/port | The URL the user actually requested |
| Incoming `Host`, `:authority`, normalized `X-Forwarded-*` | How the backend perceives request origin |
| Request method/path and sanitized query | Which rule applied and whether method changed after 302 |
| Response status + Location | Who issued the redirect and where it pointed |
| Upstream address + upstream status | Whether redirect came from CDN/ingress or backend |
| Sanitized auth/session outcome | Whether authentication was lost across callback/login |
| Config/revision/edge/node ID | Rule drift across replicas |

Example **simulated** logs:

~~~text
09:42:01Z edge      req=R1 scheme=https host=app.example.com
                  GET /dashboard → upstream=http://app:8080 → 301
                  Location=https://app.example.com/dashboard

09:42:02Z backend   req=R1 received_scheme=http trusted_proxy=false
                  enforce_https=true → 301 same external URL

09:42:02Z edge      req=R2 scheme=https host=app.example.com
                  GET /dashboard → upstream=http://app:8080 → 301
                  Location=https://app.example.com/dashboard
~~~

**Sufficient basis to prioritize suspecting:** the backend issues HTTPS redirects from its internal HTTP scheme and is not configured to trust the TLS-terminating proxy. **Insufficient basis to blindly trust all forwarded headers.** Verify which proxies are trusted and how the framework is configured.

### Correlating Request IDs Across Redirects

Each redirect triggers a **new** request, so request IDs may change across hops. You may need to correlate via timestamps, anonymized client sessions, URLs, propagated trace context where supported, and per-service logs. Do not assume every hop shares one ID; never log cookies/tokens just to correlate manually.

## 17. Practical Diagnostic Workflow

~~~text
User reports redirect loop / wrong destination
                  |
                  v
       Collect URL, client, timestamp, proxy
                  |
                  v
     Capture FIRST HTTP hop WITHOUT auto-follow
                  |
                  v
      Is status 3xx with a Location header?
         | No → HSTS/JS/meta refresh/service worker,
         |       or DNS/TCP/TLS/other HTTP status
         | Yes
         v
      Resolve Location to an absolute URL
         |
         +-- Host/scheme/port/path immediately wrong?
         |       → URL generation, canonical base URL,
         |         forwarded headers, proxy rewrites
         |
         +-- Target reasonable yet loops back to old URL?
         |       → canonical host loop, HTTPS enforcement,
         |         auth/cookie/session, multi-proxy rules
         |
         +-- Target reasonable yet next request fails?
         |       → DNS/route/TLS, client redirect policy,
         |         method/body, CORS, target endpoint
         |
         +-- Native gRPC / gRPC-Web?
                 → HTTP/2 status, grpc-status, CORS/preflight,
                   gateway/middleware; avoid assuming auto-follow
~~~

### Eight Evidence-Based Operational Steps

1. **Lock down the symptom:** full URL (redact tokens/sensitive query), method, client, verbatim error, timestamp, frequency, and scope.
2. **Verify lower layers sufficiently:** which IP DNS returned, route/proxy/TLS, and the first HTTP response. If the request never reached HTTP, do not blame 3xx.
3. **Separate server vs. client redirects:** DevTools Preserve log, `curl` without `-L`, and server logs; distinguish HSTS/JavaScript from HTTP `Location`.
4. **Diagram the hop chain:** status, raw Location, resolved URL, post-redirect method, host/scheme/port, sanitized cookie state.
5. **Mark the first failing hop:** A→A, A→B→A, or redirect to an invalid host/port/path.
6. **Identify the response emitter:** CDN, Ingress, proxy, app, auth provider, gRPC-Web gateway; use request IDs, config revisions, and logs from both sides.
7. **Pick a single-variable discriminating test:** same hostname/SNI across two edge IPs, same URL with/without cache, same app with different session, comparing forwarded schemes, or protocol-matched native/Web gRPC. Never weaken security policy to force a “pass.”
8. **Report and verify after approved remediation:** re-measure the chain from the exact affected client; confirm it terminates at the business-correct URL/HTTP/gRPC response, not merely “no more too many redirects.”

## 18. Six Scenarios with Solutions

### Scenario A — HTTPS Termination Causing Self-Redirect Loop

**Simulated context:** `https://app.example.com/dashboard` repeatedly returns `301 Location: https://app.example.com/dashboard`.

| Data | Observation |
| --- | --- |
| Browser and curl | HTTP 301 looping to the exact same HTTPS URL |
| Edge/TLS terminator | Client uses HTTPS; edge sends HTTP to backend |
| Backend app logs | Sees internal scheme HTTP; triggers enforce-HTTPS middleware |
| Forwarded headers | Backend does not trust proxy or proxy omits scheme |
| External DNS/TCP/TLS | Works on every hop |

**Assessment:** The loop matches the backend enforcing HTTPS redirects unaware that the external scheme is already HTTPS. Inspect trust chain/proxy headers and enforce HTTPS at a single sensible layer; never disable TLS or trust arbitrary Internet headers.

### Scenario B — Canonical Hostname Conflict Between CDN and App

**Simulated context:** CDN returns `301 app.example.com → www.app.example.com`; app returns `308 www.app.example.com → app.example.com`.

**Assessment:** Two opposing canonicalization rules create a two-hostname cycle. Unify on **one canonical host**, enforce the rule at a controlled layer, verify cookies/SEO/HSTS, and purge cache strictly within scope if needed. Do not tweak DNS randomly when HTTP responses clearly show opposing arrows.

### Scenario C — Redirect to Internal URL After Ingress Upgrade

**Simulated context:** After a new ingress deployment, users receive `Location: http://app-svc.cluster.local:8080/login`.

**Evidence:** The app constructs absolute URLs from internal upstream host/scheme/port; external base URL or trusted proxy metadata is wrong. External clients cannot resolve `app-svc.cluster.local`.

**Assessment:** Wrong target due to **URL generation/proxy context**, never a reason to publish internal DNS to the Internet or expose backend ports. Check `Host`, `Forwarded`/`X-Forwarded-*`, canonical base URL, and Ingress config, then re-measure `Location`.

### Scenario D — OIDC Login Succeeds Yet Loops

**Simulated context:** Browser navigates `/dashboard → /login → IdP → /callback → /dashboard → /login`.

**Evidence:** Callback returns 302 with `Set-Cookie`, yet the subsequent GET to dashboard lacks a valid session cookie. Cookie Domain targets a different hostname after a canonical shift, or SameSite/Secure mismatches the login flow.

**Assessment:** Auth loop caused by **session not being retained/accepted** between callback and dashboard. Inspect cookie attributes and session validation; never drop CSRF state checks or open IdP wildcard `redirect_uri`.

### Scenario E — Native gRPC Receives HTTP 302 to Login Page

**Simulated context:** A gRPC client over HTTP/2 calls `/orders.OrderService/GetOrder`, and the proxy returns `302 Location: /login`. Browser/REST on the same domain logs in normally.

**Evidence:** Proxy access logs show HTTP 302; the gRPC backend never receives the RPC; client fails without a valid gRPC response and does not auto-follow redirects.

**Assessment:** Browser auth middleware is mistakenly applied to a **gRPC route**. Verify intended gRPC auth policy (metadata/tokens/mTLS), HTTP/2 upstream routing, and handlers; do not build a default 302-to-login follower for RPCs.

### Scenario F — One CDN Edge Still Serves Stale 301

**Simulated context:** One group of users is consistently redirected from `https://app.example.com` to `https://old.example.com`, while others reach the new site. Origin rules are already fixed.

**Evidence:** One edge/IP or browser cache still returns the old 301; another edge returns 200 or redirects to the right destination. Test with identical hostname/SNI/URL and compare cache status and config revision in the same time window.

**Assessment:** Suspected **cache/edge redirect rule drift**. Check rule/TTL/Age, CDN logs, and browser state before purging; never conclude DNS is broken merely because two users land on different final URLs.

## 19. Incident Documentation and Handoff Template

~~~text
Business symptom and client/runtime: ...
Timestamp (timezone), user/site scope: ...
Original URL (tokens redacted), method, HTTP version, proxy/VPN: ...
Actual DNS/IP, SNI, TLS termination point: ...
Browser HSTS/cache/service-worker state if relevant: ...
Hop 0: request URL, status, raw Location, resolved URL: ...
Hop 1: request URL, status, raw Location, resolved URL: ...
Hop 2: ... until termination or loop
Did method/body change? Any cross-origin redirects?: ...
Cookie/session: record attributes only, never values: ...
Who generated status/Location: CDN/Ingress/proxy/app/IdP: ...
How are Forwarded/Host/scheme/port trusted?: ...
Native gRPC/gRPC-Web involved? HTTP status/grpc-status/CORS?: ...
Control test: same URL across client/edge/cache/session, changed variable: ...
Logs/request ID/config revision for the first failing hop: ...
Evidence-backed assessment, unverified gaps: ...
Next discriminating test and owning team: ...
Post-fix outcome: business-correct URL/HTTP or RPC: ...
~~~

**Data protection:** `Location` headers can carry OAuth `code`/`state`, signed URLs, or query tokens. `Set-Cookie`, `Cookie`, `Authorization`, `redirect_uri` URLs, and DevTools traces can expose credentials. Redact all sensitive values before logging tickets; never share raw “Copy as cURL” snippets or live cookie jars. Test only within authorized scope and avoid replaying side-effecting POST/307/308 requests.

## 20. Self-Check Questions

**Question 1.** Client receives `302 Location: /login` from `https://app.example.com/dashboard`. Is this an error?

**Answer:** Not yet. It may be a valid redirect when unauthenticated. Inspect `/login`, subsequent hops, session state, and the final destination.

**Question 2.** Browser reports “Too many redirects,” while `curl` without `-L` returns a single 301. Do these results contradict?

**Answer:** No. Curl does not follow redirects by default, so it measures only the first hop. The browser auto-follows multiple hops and applies HSTS/cache/cookies. Record each `Location` or run bounded `-L --max-redirs`.

**Question 3.** How does `307` differ from `302` when the original request is POST?

**Answer:** `307` requires preserving method and body when following; `302` has historical client behavior allowing many clients to rewrite POST to GET. During diagnostics, never replay data-mutating operations arbitrarily with `-L`.

**Question 4.** Browser DevTools shows “307 Internal Redirect,” yet server logs show no 307. Why?

**Answer:** The browser may be upgrading HTTP to HTTPS internally due to HSTS. Separate internal navigation from network-transmitted 307 responses.

**Question 5.** An app behind an HTTPS LB keeps returning `Location: https://app.example.com/dashboard` for that exact URL. What should be suspected first?

**Answer:** The app likely sees plain HTTP from the LB and enforces HTTPS because it misses external scheme/trusted proxy info. Check ingress→backend scheme and normalized `Forwarded`/`X-Forwarded-Proto`, never trusting arbitrary client headers.

**Question 6.** Two rules: CDN enforces `www`, app strips `www`. Diagnosis?

**Answer:** Two-hostname cycle from conflicting canonical policies. Identify which component emits each `Location` and standardize on one canonical host.

**Question 7.** A redirect returns `http://backend.internal:8080/login` to external users. Should you open port 8080 to the Internet?

**Answer:** No. That indicates the redirect URL is built from internal upstream context. Check external base URL, Host/scheme/port forwarding, and path rewrites.

**Question 8.** OIDC callback returns 302 to dashboard, yet dashboard returns 302 back to login. Which step needs checking?

**Answer:** Session/cookie handling between callback and dashboard, including Domain/Path/Secure/SameSite, whether the cookie is sent/accepted, session store state, and state/nonce.

**Question 9.** Why is `curl -I` not strictly equivalent to a user’s GET request?

**Answer:** `-I` sends HEAD; apps, middleware, proxies, or WAFs can handle HEAD differently from GET. Record method and test along the actual request path.

**Question 10.** To compare two edge IPs without altering SNI/certificate hostname, which method should you use?

**Answer:** In direct curl probes, `--resolve 'app.example.com:443:IP'` keeps the hostname in the URL while forcing the connection IP. Record actual IP and note that proxies may resolve IPs independently.

**Question 11.** Native gRPC receives HTTP 302 to `/login`. Does it auto-follow like a browser by default?

**Answer:** No. Native gRPC uses RPC semantics over HTTP/2 with gRPC status/trailers; a 302 response is not a valid gRPC response. Check proxy/auth routing and dedicated gRPC policy.

**Question 12.** Browser gRPC-Web reports a CORS error after a redirect. What should be examined?

**Answer:** `OPTIONS` preflight requests, response status/Location, origin and CORS allowlists, the gRPC-Web gateway, and backend routing. Never disable CORS just to make the symptom vanish.

**Question 13.** After fixing redirects on the server, only a few browsers still jump to the old URL. Suspect?

**Answer:** Cached 301/308, HSTS, or CDN/browser cache per TTL and policy. Compare edge/cache headers, browser state, and origin logs rather than assuming the config failed to deploy.

**Question 14.** An HTTP response returns 201 with a `Location` header. Must the browser auto-follow it like a 302?

**Answer:** No. `201 Created` provides the URI of the newly created resource without the automatic redirection semantics of applicable 3xx responses.

**Question 15.** An HTTPS browser completes TLS yet after a redirect receives HTTP 503. Can you conclude TLS failed?

**Answer:** No. An HTTP response was received at that step. Identify the final URL, upstream, route, HTTP status, and backend logs while recording differences across hops.

**Capstone exercise:** In an isolated lab or authorized test app, prepare three flows: (A) valid one-step redirect to a login page, (B) loop `/a → /b → /a`, (C) redirect to wrong hostname/port from proxy rewrite. For each flow, record **original URL, method, status, raw Location, resolved URL, next request, response emitter, and timestamps**. Use `curl` without `-L` for the first step, then `-L --max-redirs` strictly on safe GET endpoints. Map the hop chain, mark **the first failing step**, state **two competing hypotheses**, and pick one discriminating test that neither exposes cookies/tokens nor weakens security policy. If the environment includes gRPC/gRPC-Web, explain why browser redirect probes do not represent real RPCs. The exercise succeeds when conclusions distinguish **valid redirect**, **loop**, **wrong target**, and **post-redirect failure**, accompanied by evidence limits and next remediation steps.
