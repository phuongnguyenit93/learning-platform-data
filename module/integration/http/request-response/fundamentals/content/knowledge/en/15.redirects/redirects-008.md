# Cross-Host Redirects, Protocol Switches, and Handling Credentials

Suppose a logged-in client sends:

~~~http
GET /account HTTP/1.1
Host: shop.example.com
Authorization: Bearer <shop-access-token>
Cookie: session=<shop-session>
~~~

The server responds:

~~~http
HTTP/1.1 302 Found
Location: https://accounts.example.net/profile
Cache-Control: no-store
Content-Length: 0
~~~

When following the redirect, the client can send a new request to **accounts.example.net**. But **may it carry along the Authorization and Cookie of shop.example.com?** What if the target URL is HTTP instead of HTTPS? What if this is a **307 Temporary Redirect** for a POST whose body contains personal data—what must change?

These are the central questions in **"Cross-Host Redirects, Protocol Switches, and Handling Credentials"**. A redirect is not merely changing a path. It can change the **scheme, hostname, port, origin, TLS connection, cookie scope, permission to use credentials, and ability to resend a body**.

This lesson belongs to the **Redirects** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module, connecting the full HTTP request-response journey from URL, method, status code, header, and body to HTTP versions and connections; at the same time, it exercises analysis of redirects, caching, content negotiation, and transport errors so clients and servers communicate semantically.

**After this lesson, you will be able to:**

- Accurately identify **host**, **authority**, and **origin**, and distinguish *same-origin*, *same-site*, and *cross-origin*.
- Resolve the target URI from **Location**, detecting redirects that change host, scheme, or port.
- Analyze the impact of **HTTP → HTTPS** and **HTTPS → HTTP**, TLS, HSTS, and downgrade risks.
- Handle **Authorization**, API keys, cookies, Basic/Bearer authentication, and proxy authentication according to trust boundaries.
- Explain **Fetch redirect, credentials mode, CORS, and SameSite** policies and how they interact.
- Choose correctly among **301, 302, 303, 307, and 308** when redirects may preserve or change the HTTP method and request body.
- Prevent **open redirects, SSRF, host-header injection, and data leaks via URLs/Referer**.
- Debug using **curl, Java HttpClient, Spring MVC, and reverse proxies**, tracing each hop and building a deployment checklist.

## 1. A Redirect to Another Host Is a New HTTP Request

~~~text
Client                                       Host A
  |                                             |
  | GET https://shop.example.com/account        |
  |-------------------------------------------->|
  |                                             |
  | 302 Location:                               |
  |     https://accounts.example.net/profile    |
  |<--------------------------------------------|
  |
  | Client:
  |   - Parse + resolve Location
  |   - Check status/method/body policy
  |   - Check scheme, host, port, credentials
  |   - Check DNS/TLS and redirect limit
  |
  | GET https://accounts.example.net/profile
  |--------------------------------------------> Host B
  |                                                |
  | 200 OK (or 401/403/3xx/4xx/5xx)                |
  |<-----------------------------------------------|
~~~

In a followed redirect:

1. **The 302 response** completes the request on host A.
2. **Location** gives the URI reference for the client to determine the new target.
3. The client **decides whether to follow** based on status, configuration, and safety policy.
4. If following, the client creates a **new request** with an appropriate method, target, headers, credentials, and body.
5. The response from host B is processed per contract; **success is not guaranteed just because the first redirect was valid**.

### 1.1. Redirects differ from proxy forwarding

**HTTP redirect**: server returns 3xx + Location, and the **client** creates the next request.

**Reverse proxy forwarding**: the proxy receives the request and forwards it internally to an upstream so the **client normally does not see a 3xx response** for that forwarding step.

~~~text
HTTP redirect:
  Browser -> public.example -> 302 -> Browser -> other.example

Reverse proxy:
  Browser -> public.example/gateway -> [internal forward] -> service
  Browser <- 200/4xx/5xx from gateway
~~~

This distinction determines where credential policies, DNS/TLS, and body replay must be enforced.

### 1.2. Not every client follows automatically

An API client can set **redirect disabled**, so the application receives the raw 301/302/307/308 response with Location. Browser navigation and JavaScript fetch also follow distinct policies.

**A redirect is not an unconditional command** to send data to whatever URI is in Location.

## 2. Host, Authority, Origin, and Site: Four Distinct Concepts

URI:

~~~text
https://user@example.com:8443/orders/42?view=full#receipt
|___|   |__| |_________| |__| |________| |_______| |_____|
scheme  user   host      port    path      query    fragment
        info
~~~

In an HTTP(S) URI:

- **Scheme** is usually **http** or **https**.
- **Host** is the domain name or literal IP address in the URI.
- **Port** is the destination port; it can be omitted when using the scheme's default.
- **Authority** can include userinfo, host, and port; **userinfo is not the host**.
- **Origin** is defined by the tuple **(scheme, host, effective port)** for HTTP(S) URLs.
- **Site** on the web platform relies on schemeful site grouping and registrable domains; it is **not synonymous with origin**.

### 2.1. Different host usually means different origin

| URL A | URL B | Same origin? | Explanation |
|---|---|---|---|
| https://api.example.com/a | https://api.example.com/b | Yes | Same scheme, host, effective port |
| https://api.example.com/a | https://api.example.com:443/b | Yes | Default HTTPS port is 443 |
| https://api.example.com/a | https://api.example.com:8443/b | No | Different port |
| https://api.example.com/a | http://api.example.com/b | No | Different scheme |
| https://api.example.com/a | https://auth.example.com/b | No | Different host |
| https://api.example.com/a | https://api.example.net/b | No | Different host |

**Same IP or same load balancer does not mean same origin.** DNS can point multiple domains to the same machine, yet cookie scope and many browser rules remain URL-based.

### 2.2. Cross-origin is not always cross-site

Two hostnames like:

~~~text
https://shop.example.com
https://auth.example.com
~~~

are **two different origins**, yet in typical cases can belong to the **same schemeful site** because they share the same registrable domain and scheme.

Conversely:

~~~text
https://shop.example.com
https://shop.example.net
~~~

are usually **cross-site**. This difference matters greatly: **CORS** evaluates origin, whereas **SameSite** cookies use the concept of site.

### 2.3. Same-origin does not mean identical path permissions

~~~text
https://example.com/admin
https://example.com/public
~~~

Same origin, yet the endpoint still needs authorization checks. **Origin is a useful security boundary, not a blanket permission to access every resource on that origin**.

### 2.4. Userinfo can fool string comparisons

~~~text
https://trusted.example@attacker.example/path
~~~

The actual host is **attacker.example**; **trusted.example** is userinfo before the **@** sign. Code using **startsWith("https://trusted.example")** to validate a redirect target can be tricked.

**Always parse the URI before determining the host**, rather than prefix-matching strings to validate origins.

## 3. The Location Field and Resolving the Target URI Across Hosts

Per HTTP Semantics, **Location** is a **URI reference**. It can be absolute or relative; clients must resolve it against the **target URI of the request that received the redirect response**.

Suppose the original request is:

~~~text
https://shop.example.com/v1/orders/42?view=full
~~~

| Location | Target URI after resolution | Scheme/host changed? |
|---|---|---|
| **/v2/orders/42** | https://shop.example.com/v2/orders/42 | No |
| **../43** | https://shop.example.com/v1/43 | No |
| **?view=summary** | https://shop.example.com/v1/orders/42?view=summary | No |
| **//orders.example.net/v2/42** | https://orders.example.net/v2/42 | Host changed |
| **http://shop.example.com/v2/42** | http://shop.example.com/v2/42 | Scheme changed |
| **https://shop.example.com:8443/v2/42** | https://shop.example.com:8443/v2/42 | Port changed |
| **https://auth.example.net/login** | https://auth.example.net/login | Host changed |

### 3.1. Two leading slashes are not an internal path

~~~http
Location: //untrusted.example.net/receive
~~~

With an HTTPS base, the URI resolves to:

~~~text
https://untrusted.example.net/receive
~~~

**//** begins a **network-path reference** with a different authority, not merely the path **/untrusted.example.net/receive**.

### 3.2. Trailing slashes change path resolution

~~~text
Base:     https://shop.example.com/orders
Location: next
Resolved: https://shop.example.com/next

Base:     https://shop.example.com/orders/
Location: next
Resolved: https://shop.example.com/orders/next
~~~

Do not concatenate base + Location manually. A different path can lead to an endpoint with different authorization or method handling.

### 3.3. A new query does not auto-merge with the old query

~~~text
Base:     https://example.com/search?q=java&page=1
Location: ?page=2
Resolved: https://example.com/search?page=2
~~~

Parameter **q=java** is not kept automatically. If a query contains tokens or personal data, **do not copy it automatically** to a new host just for navigation.

### 3.4. Each redirect hop has its own base

~~~text
GET https://shop.example.com/old
  -> 301 Location: https://auth.example.net/v1/
GET https://auth.example.net/v1/
  -> 302 Location: login
GET https://auth.example.net/v1/login
~~~

Location **login** at the second hop must be resolved against **https://auth.example.net/v1/**, not the initial shop.example.com.

### 3.5. Fragments do not enter the HTTP request target

~~~text
Navigation URL:  https://example.com/docs#install
HTTP target:     /docs
~~~

Fragments are handled on the client side. In a 3xx redirect response, if Location **contains no fragment**, the user agent must proceed as if the fragment of the URI reference used to create the request target were inherited (if any).

~~~text
https://a.example/old#secret
  -> 302 Location: https://b.example/new
https://b.example/new#secret
~~~

**Security warning:** Fragments are not sent automatically in HTTP requests, yet JavaScript at **b.example** can read the fragment after navigation. Never treat fragments as a safe place for secrets when cross-origin redirects are possible.

If Location is **https://b.example/new#** (explicit empty fragment), the old fragment is not inherited.

## 4. Switching Protocols HTTP ↔ HTTPS: Connection Security Changes

A redirect can switch **http** to **https** or vice versa. This is not just swapping scheme strings: the new request can require a **different connection, a TLS handshake, a valid certificate, and a new credentials policy**.

### 4.1. HTTP → HTTPS: upgrading to a TLS-protected connection

~~~http
GET /login HTTP/1.1
Host: shop.example.com
~~~

Response:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://shop.example.com/login
~~~

Then, if the client follows, it uses HTTPS to establish a secure connection to the specified hostname and sends the new request.

~~~text
Client --- HTTP request ---> Server/Proxy
Client <--- 308 HTTPS ------ Server/Proxy
Client === TLS handshake == HTTPS endpoint
Client === HTTPS request ==> HTTPS endpoint
~~~

**Meaning:** HTTP→HTTPS is a way to announce a safer address. However, **the initial HTTP request already traveled over a channel without TLS protection**. A redirect cannot retroactively encrypt data sent on the first hop.

### 4.2. Why do 301/308 HTTPS redirects need method consideration?

A normal GET page can use **301** or **308** to announce a permanent HTTPS URL. But with POST:

~~~http
POST /checkout HTTP/1.1
Host: shop.example.com
Content-Type: application/json

{"item":"BOOK-42"}
~~~

if the server returns 301, the user agent **may switch POST to GET** when following. With **308**, the client **must not change the method if following**, though resending the body still requires replay support.

**Do not design payment APIs by letting clients send sensitive POSTs over HTTP and then redirecting to HTTPS.** Provide HTTPS URLs upfront, use HSTS in browsers where appropriate, and reject insecure requests per policy.

### 4.3. HTTPS → HTTP: downgrade

~~~http
HTTP/1.1 302 Found
Location: http://shop.example.com/orders/42
~~~

If the client follows, the next request can drop from TLS to unprotected HTTP. Even if the URI has the same hostname, **the origin changed because the scheme changed**.

Risks include:

- Request/response bodies and headers can be exposed over unencrypted transport.
- Credentials can leak if the client sends them over HTTP.
- Received content can be tampered with in transit.
- Browsers may block or upgrade due to **HSTS, mixed-content policies, or navigation rules**; behavior is not uniform across all request types.
- Some HTTP clients refuse to follow downgrades automatically per configuration.

**Do not treat HTTPS→HTTP as a harmless redirect just because the status is 302 or the target endpoint shares the same hostname.**

### 4.4. TLS certificate verification at the target host

~~~text
https://api.example.com/start
    -> 307 Location: https://uploads.example.net/receive
~~~

The new HTTPS connection requires a certificate valid for **uploads.example.net**, not just **api.example.com**. A certificate error or hostname mismatch at the new hop can fail the redirect before the server receives the new HTTP request.

Never disable certificate verification just to "get the redirect working". Doing so removes protection against server impersonation.

### 4.5. How is HSTS involved?

**HTTP Strict Transport Security (HSTS)** is a mechanism telling browsers to use HTTPS for covered hostnames when eligible.

~~~http
HTTP/1.1 200 OK
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

An HSTS header takes effect per rules when received over a **valid HTTPS connection**. A browser with active HSTS state for a hostname can upgrade an HTTP URL before sending any request. A preloaded hostname can also have the policy applied on the very first visit.

HSTS is not synonymous with 301 or 308:

| Mechanism | Function |
|---|---|
| **301/308 HTTP→HTTPS** | Server announces the new URL in an HTTP response |
| **HSTS** | Browser enforces preferring/requiring HTTPS for eligible hosts |
| **TLS** | Protects the HTTPS connection and authenticates the endpoint by certificate |

HSTS does not replace checking **whether Location points to the right host**, cookie policies, or backend HTTP client security. A **server-to-server HTTP client** does not necessarily share a browser's HSTS state.

### 4.6. Do not confuse TLS termination with the public scheme

~~~text
Browser --> HTTPS --> Load Balancer --> HTTP --> Backend
~~~

A backend seeing an HTTP upstream connection **does not mean the user visited a public HTTP URL**. If the backend returns:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://shop.example.com/account
~~~

for every internal HTTP request, it can cause a redirect loop: the browser is using HTTPS and keeps getting told to return to the **exact same public HTTPS URL**.

Configure the public scheme or trusted proxy metadata, such as **Forwarded: proto=https**, and never trust arbitrary **X-Forwarded-Proto** values sent by external clients.

### 4.7. One redirect does not guarantee the final channel is secure

A client might receive:

~~~text
http://example.com/start
  -> 301 https://example.com/step
  -> 302 http://other.example.net/final
~~~

The second hop downgrades the scheme again. Validate **every hop**, not only the first Location pointing to HTTPS.

## 5. Authorization Header: Not Baggage Carried Across Every Redirect

Original request:

~~~http
GET /private HTTP/1.1
Host: api.example.com
Authorization: Bearer <api-access-token>
~~~

Receives redirect:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://other.example.net/private
~~~

**Never automatically copy api.example.com's Authorization token to other.example.net without an explicit authorization policy.** Bearer tokens are especially sensitive because any recipient can wield the token within its scope/privileges.

### 5.1. HTTP authentication and protection space

In HTTP authentication, a server can challenge via **401 Unauthorized** and **WWW-Authenticate**:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="private"
~~~

The client sends matching credentials in:

~~~http
Authorization: Basic <encoded-credentials>
~~~

**Basic** uses Base64 to encode credentials, **not security encryption**. HTTPS and an appropriate authentication policy are required. HTTP authentication defines a **protection space**; a matching realm name on another host **does not grant permission to reuse credentials**.

### 5.2. Bearer tokens have their own audience/scope

OAuth or token systems can bind tokens to a specific audience, issuer, scopes, tenant, or API. A token valid for **api.example.com** is not necessarily valid for or allowed to be sent to **uploads.example.net**.

Even when two hosts are run by the same organization, an **explicit trust contract** is required. Never assume sharing a domain suffix justifies forwarding credentials.

### 5.3. Distinguishing Authorization and Proxy-Authorization

| Header | Primary target |
|---|---|
| **Authorization** | Credentials for the origin/resource server per auth scheme |
| **Proxy-Authorization** | Credentials for a proxy requiring authentication |
| **WWW-Authenticate** | Origin challenge in a 401 response |
| **Proxy-Authenticate** | Proxy challenge in a 407 response |

A host-changing redirect does not authorize forwarding a **Proxy-Authorization** to an origin as a request credential. Proxy hops and origin credentials have separate policies.

### 5.4. Even same-origin must not copy headers carelessly

Suppose:

~~~text
GET https://api.example.com/v1/private
  -> 308 Location: /v2/private
~~~

The new request is same-origin, yet endpoint **/v2/private** might need a different token/scope. Clients should use contract-based auth management; do not assume from "same-origin" that every secret header is valid for every path.

### 5.5. Automatic headers and manually set headers can behave differently

An HTTP client may:

- Manage authentication via an **Authenticator**, cookie jar, or credential provider.
- Have the caller explicitly set **Authorization** or **X-API-Key** in request headers.
- Auto-follow by default or be configured manually.

Each library/version has its own rules for keeping or stripping these fields across redirects. **Do not claim globally that all clients always strip all custom credentials when changing hosts.** Verify actual behavior and, if needed, disable auto-follow to inspect each Location.

### 5.6. API keys in custom headers

~~~http
X-API-Key: <secret>
~~~

An HTTP client may not recognize this header as a credential scoped like Authorization. If an application copies all headers to the new URI, the API key can leak to an external host.

**Credential policies must cover application-defined sensitive headers too**, not only standard Authorization.

### 5.7. A 401 on the new host does not necessarily mean a bad redirect

~~~text
GET https://api.example.com/private
  -> 302 https://auth.example.net/private
GET https://auth.example.net/private
  -> 401 Unauthorized
~~~

This can be an expected outcome if the target host requires a different auth mechanism and the client lacks valid credentials. Do not "fix" it by forcing the old token through without a security contract.

## 6. Cookies Across Redirects: Domain, Path, Secure, SameSite

Browsers do not simply take the **Cookie** field from the first request and paste it onto the post-redirect request. They pick cookies for the **target URL** according to cookie jar rules and browser policies.

### 6.1. Host-only cookies

Response at **https://shop.example.com**:

~~~http
HTTP/1.1 200 OK
Set-Cookie: session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Because there is no **Domain** attribute, this is normally a **host-only cookie**, bound to the host that issued it (**shop.example.com**).

If:

~~~text
https://shop.example.com/account
  -> 302 Location: https://accounts.example.net/profile
~~~

then the browser **does not automatically send shop.example.com's host-only session cookie** to accounts.example.net.

### 6.2. Domain cookies have broader scope, still with limits

~~~http
Set-Cookie: shared=opaque; Domain=example.com; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

A cookie with a valid Domain on **example.com** can be sent to matching subdomains like **shop.example.com** or **auth.example.com**, subject to other cookie-policy conditions.

It does **not** extend to **example.net** just because the company or app names are related. Nor can a server arbitrarily set cookies for a public suffix or unauthorized host.

**Sharing cookies across subdomains expands the risk surface.** Avoid overly broad Domain attributes just to dodge post-redirect auth errors; design clean session/SSO flows.

### 6.3. Path limits where a cookie is sent

~~~http
Set-Cookie: flow=abc; Path=/checkout; Secure; HttpOnly
~~~

This cookie is not sent to **/orders/123/receipt**, because the new URL path does not match the path scope. If after POST the server redirects to the result page and flow state disappears, check Path.

**Path is not a strong security boundary** between handlers on the same origin. Sensitive data still needs server-side protection.

### 6.4. Secure relates to the scheme

~~~http
Set-Cookie: session=opaque; Secure; HttpOnly; Path=/
~~~

A **Secure** cookie is restricted to channels deemed secure under cookie policy; redirecting from HTTPS to HTTP can stop the session cookie from being sent.

Do not fix this by removing **Secure** from auth cookies if the system needs HTTPS. Fix the URL/redirect and authentication flow.

### 6.5. SameSite uses site, not origin

Common values:

| Cookie attribute | General meaning |
|---|---|
| **SameSite=Strict** | Sent only in appropriate same-site contexts |
| **SameSite=Lax** | Restricts many cross-site cases, with exceptions for suitable navigations |
| **SameSite=None** | Permits cross-site cases per browser policy; typically requires Secure |

**SameSite is not simply "different subdomain loses the cookie".** For example, **https://shop.example.com** and **https://auth.example.com** are cross-origin yet can be same-site. Conversely, changing scheme can change the schemeful site.

Browsers also enforce varying third-party cookie, partitioning, and anti-tracking policies. You cannot guarantee a cookie is sent solely by reading a SameSite attribute.

### 6.6. GET after POST and SameSite

A POST in a cross-site context might not send certain cookies. After a 303 response, the GET navigation may be subject to **different cookie rules** based on method and navigation type.

Hence, situations occur like:

~~~text
Cross-site POST -> cookie A not sent
303 Location: /result
GET navigation -> cookie A may be sent if Lax conditions hold
~~~

Do not assume credentials are identical at every hop of a redirect chain. Check the **actual Cookie header on each request**, navigation type, method, and browser policy.

### 6.7. Set-Cookie on redirect responses

A 302/303 response can send:

~~~http
HTTP/1.1 303 See Other
Location: /dashboard
Set-Cookie: session=new-value; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
~~~

The browser can process Set-Cookie before creating the next request, if the cookie is valid and not blocked by policy. Thus, **the same URL reappearing after a redirect** is not necessarily a loop if the new session changes the response.

### 6.8. Never send the raw Cookie header when following manually

A custom-coded backend client doing:

~~~text
GET hostA/private
  -> 302 hostB/private
  -> copy Cookie: hostA-session to hostB
~~~

is dangerous. Use a properly scoped cookie jar or stop sending cookies when unauthorized. Never assemble a Cookie header by string concatenation and reuse it across arbitrary URIs.

## 7. Browser Fetch, Credentials Mode, and CORS Across Origin Changes

In browser JavaScript, **fetch()** handles redirects under Fetch Standard rules, not merely the HTTP status table.

### 7.1. Fetch has redirect modes

~~~javascript
const response = await fetch("/api/orders", {
  method: "GET",
  redirect: "follow",
  credentials: "same-origin"
});
~~~

Redirect modes:

| Mode | Purpose |
|---|---|
| **follow** | Fetch handles redirects automatically if conditions permit |
| **error** | Redirects cause fetch to fail per policy instead of following |
| **manual** | Does not follow automatically in the usual way; browser may return an opaqueredirect response |

**redirect: "follow" does not mean access to every host is permitted**. CORS, credentials, body replay, scheme, and browser policies still apply.

### 7.2. Credentials mode does not clone old-origin credentials

~~~javascript
await fetch("https://api.example.com/private", {
  credentials: "include",
  redirect: "follow"
});
~~~

**credentials: "include"** does not mean "copy Cookie/Authorization from api.example.com to whatever URI Location points to".

- The browser still selects cookies for the target URL per Domain, Path, Secure, SameSite, and policy.
- Credentials managed by Fetch remain subject to origin boundaries and browser policies.
- Script-supplied Authorization may be stripped on cross-origin redirects per Fetch rules.
- CORS on the target response must permit the frontend to read data when the request is cross-origin.

Do not use credentials mode as a way to bypass origins or cookie scope.

### 7.3. Authorization can be stripped when Fetch changes origin

~~~javascript
await fetch("https://api.example.com/private", {
  headers: {
    Authorization: "Bearer <api-access-token>"
  },
  redirect: "follow"
});
~~~

If the server redirects to **https://untrusted.example.net/private**, the Fetch algorithm includes steps that strip appropriate sensitive headers when the origin changes, including **Authorization** per relevant rules.

**Do not turn this statement into a guarantee across all JavaScript runtimes**: Node HTTP clients, mobile SDKs, custom proxies, or libraries not using browser Fetch behave differently. Verify each runtime specifically.

### 7.4. CORS and redirects are two policy layers

~~~text
Frontend origin:
  https://app.example.com

fetch:
  https://api.example.net/data
      -> 302 Location: https://cdn.example.org/data
      -> final response
~~~

A valid 302 does not guarantee the frontend is permitted to read the final response. The browser can enforce **CORS checks, preflights, and Fetch redirect restrictions**.

For example, the final response needs appropriate CORS headers if the API allows the frontend origin to access it:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Do not combine **Access-Control-Allow-Origin: *** with credentials in ways disallowed by Fetch/CORS. Nor does CORS replace backend authorization.

### 7.5. Preflights differ from post-redirect requests

A cross-origin JSON POST can trigger:

~~~text
OPTIONS https://api.example.net/upload    (preflight if needed)
POST    https://api.example.net/upload    (application request)
307     Location: https://uploads.example.org/upload
POST    https://uploads.example.org/upload (if browser allows following)
~~~

Do not mistake **OPTIONS** for a method changed by the redirect. With **307/308**, the application request must still preserve the method if followed, yet the browser can block it via CORS or request body streaming.

### 7.6. Fetch does not change the page URL automatically

If JavaScript uses **fetch()** and follows a 302 to another host, **the browser address bar does not change**. Fetch returns data or an error to code, unlike browser navigation via links or forms.

~~~javascript
const response = await fetch("/api/start", {
  redirect: "follow"
});
console.log(response.url);
console.log(response.redirected);
~~~

**response.redirected** is a signal visible after the redirect has already been processed; do not use it as a safeguard to stop data exposure *before* a request to an external host is sent.

### 7.7. Manual redirects do not guarantee reading Location

~~~javascript
const response = await fetch("/api/start", {
  redirect: "manual"
});
~~~

In browsers, manual redirects usually result in an **opaqueredirect** response, so JavaScript **cannot assume it can read Location**, the exact status, or the target URL. This differs from backend Java HttpClient with **Redirect.NEVER**, where code can read the 3xx response and Location.

### 7.8. Browser navigation is not the same as script fetch

A link:

~~~html
<a href="https://shop.example.com/account">Account</a>
~~~

can trigger page navigation through a 302/303 chain. A cross-origin navigation follows different policies than a **fetch()** where script wants to read cross-origin data.

Never explain away fetch CORS errors by saying "the browser opens the URL in the address bar so the API definitely works".

## 8. Method and Request Body When Changing Hosts

A hostname-changing redirect can simultaneously change the **HTTP method**, depending on status. When a body is present, this affects both business semantics and the risk of sending data elsewhere.

| Code | Meaning | POST when client follows | Risk when target changes host |
|---|---|---|---|
| **301 Moved Permanently** | Permanent new URI | User agent **may** switch POST → GET | Body may not be sent; new host receives GET |
| **302 Found** | Temporary new URI | User agent **may** switch POST → GET | Similar to 301 on POST, though temporary URI relationship |
| **303 See Other** | See another resource | Usually retrieval GET (or suitable HEAD) | Does not forward POST body to repeat the operation |
| **307 Temporary Redirect** | Temporary URI, preserves method | **Keeps POST** if followed | Body may be resent to new host if policy permits |
| **308 Permanent Redirect** | Permanent URI, preserves method | **Keeps POST** if followed | Body may be resent; caching/remembering also has long-term impact |

### 8.1. POST through 302 can become GET

Initial request:

~~~http
POST /checkout HTTP/1.1
Host: shop.example.com
Content-Type: application/json

{"cartId":"C-42"}
~~~

Response:

~~~http
HTTP/1.1 302 Found
Location: https://receipts.example.net/orders/42
~~~

A user agent following historical behavior is allowed to construct:

~~~http
GET /orders/42 HTTP/1.1
Host: receipts.example.net
~~~

In this case:

- **POST was already processed** at the first host as implemented by the server.
- The new request is **GET**, without the POST's JSON body.
- **Host/authority** is replaced with the new URI's hostname.
- Cookies/Authorization must be re-selected per policy.

Another client may decline to follow or act under its own policy; **301/302 do not guarantee POST must become GET or must stay POST**.

### 8.2. PRG should use 303 if the goal is reading the result

~~~text
POST https://shop.example.com/checkout
  -> 303 Location: https://receipts.example.net/orders/42
GET https://receipts.example.net/orders/42
  -> 200 OK or other response
~~~

**303 See Other** clearly states the user agent should retrieve another resource for an indirect response. Do not use 307 if wanting a GET to the receipt page, because 307 preserves POST.

For cross-origin PRG, you must design SSO/session or read permissions on the new host. **303 alone does not transfer sessions between domains**.

### 8.3. POST through 307/308: preserves method, requires body replay

~~~http
POST /uploads HTTP/1.1
Host: api.example.com
Content-Type: application/octet-stream
Content-Length: 5

hello
~~~

Response:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://uploads.example.net/receive
~~~

If the client follows the redirect, it **must not automatically convert POST to GET**. However:

1. Body **hello** must be reproducible to send a matching request.
2. **uploads.example.net** must be an authorized destination to receive the content.
3. Credentials must be issued or chosen specifically for the target host.
4. The new host's TLS certificate must be valid.
5. The target endpoint must accept POST and the same media type/request contract.

**Status 307 does not permit bypassing security requirements just to preserve the body.** If the target URI is disallowed or the body is not replayable, the client may decline to follow.

### 8.4. Streaming uploads and one-shot bodies

~~~text
Client POST 2 GB -> api.example.com/upload
  -> receives 307 https://uploads.example.net/upload
  -> needs to resend 2 GB
~~~

A one-shot stream may already be consumed; the client cannot regenerate bytes. **A valid redirect does not guarantee an upload succeeds.**

Architectural alternatives include:

- Issuing the upload URL / signed destination **before** sending a large body.
- Using internal reverse proxy routing instead of returning a late redirect.
- Using resumable/multipart upload protocols.
- Returning redirects early if the system/protocol/client supports it.
- Designing a legitimately reproducible BodyPublisher or file source.

### 8.5. Never blindly copy all request headers

If the new URI has a different host, check:

| Component | Handling |
|---|---|
| **Host / :authority** | Must match target URI |
| **Authorization / X-API-Key** | Send only when the new origin is authorized |
| **Cookie** | Select per cookie scope/policy of target URL |
| **Content-Type / Content-Encoding** | Match actual content sent |
| **Content-Length** | Compute exact byte count of new request |
| **Origin / Referer** | Per client/browser rules and relevant policies |
| **Connection/Transfer-Encoding** | Per HTTP version/framing; do not copy mechanically |
| **If-Match** | Evaluate whether validator/ETag makes sense at target resource |

An HTTP client that follows by **copying the old request, swapping the URL, and keeping every header** can leak tokens, send a wrong Host, or produce inconsistent messages.

### 8.6. Both redirects and retries can create repeated requests

Especially with POST:

~~~text
POST hostA/payments -> 307 hostB/payments
POST hostB/payments -> timeout
Client retries POST hostB/payments
~~~

307 preserving the method does not mean the system processes the payment only once. You need **contractual idempotency, request IDs, transaction semantics, and retry policies**. Do not treat following a redirect as an *exactly-once* guarantee.

## 9. Caching, Permanent Redirects, and the Risk of "Remembering the Wrong Host"

A redirect response can be cached if HTTP caching conditions are met. When the target changes host, a cached redirect can keep sending clients to the new hostname even after the server fixes its configuration.

### 9.1. 301/308 carry permanent intent

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://api-v2.example.net/orders
Cache-Control: public, max-age=3600
~~~

If caching conditions hold, clients/caches can store the response. **max-age=3600** expresses 3,600 seconds of freshness, not eternity.

HTTP caching also permits heuristic freshness for 301/308 under suitable conditions. Therefore, **lacking max-age does not necessarily mean "no caching"**.

For redirects on **POST** with authentication info, carefully check cacheability conditions by method, Authorization, and cache directives; **do not assume every POST 308 is publicly cached like GET**.

### 9.2. Temporary 302/307 can still be cached

~~~http
HTTP/1.1 302 Found
Location: https://campaign.example.net/current
Cache-Control: private, max-age=60
~~~

A temporary 302 can still be cached if permitted and freshness is appropriate. Conversely, user-specific or upstream-health-based redirects usually need cautious cache policies:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://region-b.example.net/upload
Cache-Control: no-store
~~~

**no-store** is a cache control measure, not protection against SSRF or credential leaks.

### 9.3. Cached redirects can disrupt rollbacks

~~~text
Day 1:
  old.example.com -> 301 https://new.example.net

Day 2:
  origin removed the 301 rule
  client/CDN still uses old cached redirect
~~~

The server updating its rule does not guarantee every browser or HTTP client immediately switches back to the old URL. When a new host has a different security policy, fallout can also affect credentials and personal data.

Before using **cross-host 301/308** for an API, test across key clients, inspect cache headers, and prepare a migration/rollback plan.

### 9.4. Redirect response and final response are two objects

~~~text
GET https://old.example.com/a
  -> 301 https://new.example.net/a    [response A]
GET https://new.example.net/a
  -> 200 OK                           [response B]
~~~

If A is cached, that does not mean B is cached. Response B has different headers, cache key, and authorization policies.

### 9.5. Vary, locales, and session-dependent Locations

A server can pick a redirect based on **Accept-Language**, region, user, or cookies. If the response is cached, design **Vary/cache keys** and **Cache-Control** so one person's Location is not served to another.

~~~http
HTTP/1.1 302 Found
Location: /vi/docs
Vary: Accept-Language
Cache-Control: private, max-age=60
~~~

**Vary does not replace authorization controls**; for truly session-specific data, use an appropriate cache policy instead of putting personal responses into shared caches unexpectedly.

## 10. Reverse Proxies, Load Balancers, and Host/Forwarded Headers

Many applications do not receive browser requests directly, sitting behind one or more proxies instead:

~~~text
Browser
   |
   | HTTPS https://shop.example.com/checkout
   v
Load Balancer / Gateway
   |
   | HTTP http://checkout-service:8080/checkout
   v
Backend Application
~~~

If the backend uses its internal URI to construct Location:

~~~http
HTTP/1.1 302 Found
Location: http://checkout-service:8080/orders/123
~~~

then external browsers may be unable to resolve hostname **checkout-service**, or be redirected onto an insecure HTTP connection.

### 10.1. Build Location per the public URL contract

If the public URI is:

~~~text
https://shop.example.com/v1/checkout
~~~

and the valid public target is:

~~~text
https://shop.example.com/v1/orders/123
~~~

the backend/proxy should return:

~~~http
HTTP/1.1 303 See Other
Location: /v1/orders/123
~~~

or:

~~~http
Location: https://shop.example.com/v1/orders/123
~~~

**A relative Location starting with /** uses the public request URL's scheme and authority when resolved by the client. Still, the path needs the right public prefix; if the target route must move to another host, use a configured and validated hostname.

### 10.2. Forwarded and X-Forwarded-*

A reverse proxy can pass metadata:

~~~http
Forwarded: for=192.0.2.10;proto=https;host=shop.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: shop.example.com
X-Forwarded-Prefix: /v1
~~~

A framework can use those headers to build public URLs. However, they are **only trustworthy if the edge proxy strips client-supplied values and overwrites them from a valid source**.

Never enable trusting any **X-Forwarded-Host** from the Internet unchecked; an attacker can inject an arbitrary hostname into Location or sensitive links (**host-header injection**).

### 10.3. Two layers enforcing HTTPS can create a redirect loop

~~~text
Browser HTTPS /account
   -> Gateway forwards internal HTTP
   -> Backend "sees HTTP" and returns 308 HTTPS /account
   -> Browser HTTPS /account
   -> ...
~~~

The fix is not switching 308 to 302, but configuring a trustworthy public scheme and designating which layer is responsible for HTTPS redirects.

### 10.4. Switching host at the proxy vs. redirecting hosts at the client

~~~text
Browser -> https://api.example.com/orders
Gateway -> http://orders-service:8080/orders
~~~

The client sees only **api.example.com**, because proxy forwarding preserves the public API boundary. This can be better than returning **307 Location: http://orders-service:8080/orders**, which forces the client to hit an internal hostname that does not exist externally.

For large POST bodies, proxy routing can also save the client from having to replay the entire body after a redirect.

### 10.5. Host/authority in HTTP/2 and HTTP/3

HTTP/1.1 typically uses:

~~~http
GET /account HTTP/1.1
Host: accounts.example.net
~~~

HTTP/2 expresses authority and target via pseudo-headers:

~~~http
:method: GET
:scheme: https
:authority: accounts.example.net
:path: /account
~~~

HTTP/3 maintains the same HTTP semantics. **Changing the hostname in Location must result in a matching new authority**, regardless of HTTP version or connection reuse.

### 10.6. Never trust arbitrary Host headers when building absolute Locations

Wrong mindset:

~~~text
Location = "https://" + request.getHeader("Host") + "/dashboard"
~~~

If **Host** is controlled by an untrusted source, Location can point to an unintended hostname.

Better:

- Configure an approved **public base URL**.
- Or use metadata only from a verified **trusted proxy**.
- Check target hostnames against an allowlist.
- Prefer path-relative/root-relative Locations when on the same public origin and allowed by contract.

## 11. Open Redirects, SSRF, and Information Leaks Across Redirect Chains

An endpoint can emit semantically valid HTTP redirects while still creating security vulnerabilities if Location is built from uncontrolled input.

### 11.1. Open redirect via the next parameter

~~~text
https://shop.example.com/login?next=//untrusted.example.net/welcome
~~~

If the server returns:

~~~http
HTTP/1.1 302 Found
Location: //untrusted.example.net/welcome
~~~

a client using HTTPS will land on **https://untrusted.example.net/welcome**.

Attackers can abuse a trusted domain as a launchpad to lead users to phishing sites. If the client also forwards credentials, the risk is even higher.

**Prevention:** Parse/resolve the target, allow only valid origins/paths, and never take a target URL from a query parameter and put it directly into Location.

### 11.2. Hostname checks must rely on a URI parser

Strings dangerous for prefix checks:

~~~text
https://trusted.example@untrusted.example/path
https://trusted.example.untrusted.example/path
//untrusted.example/path
~~~

Never use:

~~~text
target.startsWith("https://trusted.example")
target.contains("trusted.example")
~~~

to decide valid origins. Parse the URI, handle host/port/IDN/IPv6 with a proper library, and enforce policy on the meaningful components.

### 11.3. SSRF when a backend auto-follows Location

Suppose a backend takes a URL from a user and fetches content:

~~~text
GET https://public.example.net/feed
  -> 302 Location: http://127.0.0.1:8080/admin
  -> HTTP client automatically GETs loopback
~~~

This can be **Server-Side Request Forgery (SSRF)**. Checking the initial URL is not enough; an attacker can redirect to an internal host/IP on the next hop.

An anti-SSRF design needs:

1. Restricting scheme, host, and port per use case.
2. Parsing/resolving and validating **every Location** before following.
3. Checking the **actual connected IP address** (including DNS changes/rebinding) per policy.
4. Blocking loopback, private, link-local, and metadata services unless allowlisted.
5. Capping hop counts, deadlines, and response body sizes.
6. Never automatically sending Authorization, cookies, or sensitive request payloads to unapproved origins.

**Redirect limits do not replace SSRF policy**: a single hop to an internal IP can already do damage.

### 11.4. 307/308 and SSRF can be riskier than simple GETs

~~~text
POST https://public.example.net/submit
  -> 307 Location: http://internal-service.local/admin
  -> POST with body to internal network (if client policy is wrong)
~~~

Here it is not just a GET reading data: the request can preserve **method and body**, causing side effects or leaking payloads.

A safe client should reject disallowed targets **before** building the new request, even though 307 calls for preserving the method if followed.

### 11.5. Sensitive data in URLs and Referer

~~~http
HTTP/1.1 302 Found
Location: https://other.example.net/result?token=<secret>
~~~

Data in URLs can show up in browser history, server/proxy logs, analytics, or Referer headers per policy. **Percent-encoding is not security encryption**.

In some browser contexts, **Referrer-Policy** helps limit how much source URL information is sent via Referer on the next request:

~~~http
Referrer-Policy: strict-origin-when-cross-origin
~~~

Do not assume that header makes putting access tokens into Location safe. **Avoid sensitive data in URLs by design** and apply appropriate logging/referrer policies.

### 11.6. Inherited fragments can also leak to target scripts

A URL:

~~~text
https://a.example/start#sensitive-state
~~~

redirected by:

~~~http
HTTP/1.1 302 Found
Location: https://b.example/next
~~~

can yield the final client URL **https://b.example/next#sensitive-state** via fragment inheritance. Fragments **are not sent in the HTTP target**, yet scripts at **b.example** can read them.

**Never use fragments as secret storage if a redirect chain can leave trusted origins**.

### 11.7. Bounding redirect loops and transfer costs

~~~text
https://a.example/old -> 301 https://b.example/new
https://b.example/new -> 302 https://a.example/old
~~~

Loops across multiple hosts generate extra DNS/TLS/network traffic and can make credentials/cookies behave differently at every hop. Enforce a **hop cap** and total deadline—not merely a path-based visited set.

## 12. Login, SSO, and OAuth: Redirects Do Not Transfer Sessions Automatically

Web applications frequently use cross-host redirects to send users to an identity provider:

~~~text
Browser
  |
  | GET https://shop.example.com/account
  v
shop.example.com
  |
  | 302 Location: https://identity.example.net/authorize?...
  v
identity.example.net
  |
  | User logs in / authenticates
  |
  | 302 Location: https://shop.example.com/callback?...
  v
shop.example.com
  |
  | App validates callback result, creates its own session
  v
GET /account
~~~

This is a **conceptual diagram** of login/SSO; a real OAuth/OIDC system includes crucial parameters, verification codes, and security constraints.

### 12.1. Redirects do not carry sessions across domains

A host-only session cookie on **identity.example.net** does not become a cookie on **shop.example.com**. The identity system and application need a **trusted federated login protocol**, not merely Locations pointing back and forth.

After validating the callback properly, **shop.example.com** can set its own session cookie per **Secure, HttpOnly, SameSite** policies and app permissions.

### 12.2. state and PKCE protect authorization flows

In an OAuth/OIDC flow using authorization codes:

- **redirect_uri** must be registered and validated strictly per protocol and server requirements.
- **state** helps bind request to callback and prevent CSRF/mix-up attacks by design.
- **PKCE** protects authorization code flows against certain code-interception attacks when implemented correctly.
- **An authorization code** is not a free API access token you can copy around.
- The client must validate responses and perform token exchange per contract.

**Never build an OAuth system by just concatenating URLs and 302 Locations.** Use audited, properly configured libraries or identity platforms.

### 12.3. Mistake: putting tokens in Location as cross-host sessions

Never design:

~~~http
HTTP/1.1 302 Found
Location: https://other.example.net/dashboard?access_token=<secret>
~~~

The URL can be logged, saved in history, or forwarded via referrer/telemetry streams. A token appearing in a query string can also be harvested by external systems.

If a protocol requires a sensitive parameter in a callback, follow exact protocol rules on lifetimes, one-time use, redirect URI binding, logging, and token exchange; never invent direct bearer-token-in-query passing.

### 12.4. next/returnUrl must be restricted

A login endpoint receiving:

~~~text
GET /login?next=https://untrusted.example.net/claim
~~~

that emits Location directly with that value after login creates an **open redirect**.

A safer approach is accepting only **logical destination keys** (e.g., **profile**, **orders**, **home**) and mapping them to predefined URIs, or enforcing a strict allowlist. Avoid using arbitrary user-supplied URLs as callback targets.

### 12.5. Login loops caused by cookies or SameSite

~~~text
GET /account (no session)
  -> 302 identity.example.net/login
GET identity.example.net/login
  -> 302 shop.example.com/account
GET shop.example.com/account (still no session)
  -> 302 identity.example.net/login
  -> ...
~~~

Check Set-Cookie, Cookie at each hop, host/scheme/path/SameSite, callback handler, auth state, and clock/timeouts. **Increasing max redirects does not fix a broken login protocol**.

### 12.6. When to use 303 in login?

After a **POST /login** succeeds, the server can return **303 See Other** so the browser **GETs /dashboard** or the result URI. Use 307/308 only if truly needing to keep POST and forward the request to another endpoint; do not use them for simple POST/Redirect/Get.

### 12.7. 401/403 is not an invitation to forward credentials automatically

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
~~~

A 401 response states the request needs proper authentication; it **does not mean the client should resend the old token to a new hostname**. Nor does a browser login-page redirect replace a 401/403 API contract for non-browser clients.

## 13. Java HttpClient: Inspecting Redirects Before Switching Origin

Java **java.net.http.HttpClient** supports automatic redirect modes, yet for requests carrying sensitive credentials or untrusted input URLs, **reading the first response and checking Location** usually gives better policy control.

### 13.1. Disable auto-follow: inspect 302 and target URI

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class InspectExternalRedirect {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://localhost:8080/demo/go-profile")
            )
            .timeout(Duration.ofSeconds(5))
            .GET()
            .build();

        HttpResponse<Void> response = client.send(
            request, HttpResponse.BodyHandlers.discarding()
        );

        System.out.println("Status: " + response.statusCode());
        System.out.println("Response URI: " + response.uri());

        response.headers()
            .firstValue("Location")
            .ifPresent(location -> {
                URI target = response.uri().resolve(location);
                System.out.println("Location: " + location);
                System.out.println("Resolved target: " + target);
                System.out.println("Target scheme: " +
                    target.getScheme());
                System.out.println("Target host: " +
                    target.getHost());
            });
    }
}
~~~

This program calls a **localhost test server** if run; the endpoint is illustrated using Spring in the next section. With **Redirect.NEVER**, the Java client **does not automatically send GET to another host** just because Location is present.

### 13.2. Java HttpClient modes

| Configuration | General behavior |
|---|---|
| **Redirect.NEVER** | Do not follow redirects automatically |
| **Redirect.NORMAL** | Follow redirects per Java policy, but do not follow HTTPS → HTTP |
| **Redirect.ALWAYS** | Allows a broader range of redirects, still subject to other constraints |

Example:

~~~java
HttpClient client = HttpClient.newBuilder()
    .followRedirects(HttpClient.Redirect.NORMAL)
    .build();
~~~

**ALWAYS does not mean** "skip TLS certificate verification", "resend credentials across every host", or "replay any body stream regardless of capability".

### 13.3. A target-host check function at the application-policy level

~~~java
import java.net.URI;
import java.util.Set;

public final class RedirectDestinationPolicy {
    private static final Set<String> ALLOWED_HOSTS =
        Set.of("api.example.com", "accounts.example.net");

    public static boolean isAllowed(URI uri) {
        if (uri == null || uri.getHost() == null) {
            return false;
        }

        if (!"https".equalsIgnoreCase(uri.getScheme())) {
            return false;
        }

        // Only allow the default HTTPS port (omitted or explicit 443).
        int port = uri.getPort();
        if (port != -1 && port != 443) {
            return false;
        }

        if (uri.getRawUserInfo() != null) {
            return false;
        }

        return ALLOWED_HOSTS.contains(
            uri.getHost().toLowerCase(java.util.Locale.ROOT)
        );
    }

    public static void main(String[] args) {
        URI a = URI.create(
            "https://accounts.example.net/profile"
        );
        URI b = URI.create(
            "http://accounts.example.net/profile"
        );
        URI c = URI.create(
            "https://accounts.example.net:8443/profile"
        );

        System.out.println(isAllowed(a)); // true
        System.out.println(isAllowed(b)); // false
        System.out.println(isAllowed(c)); // false
    }
}
~~~

**Scope:** This is an example of checking **scheme/host/port/userinfo** against an explicit allowlist, not a complete anti-SSRF suite. If targets come from untrusted sources, you also need DNS/connection-IP checks, URI parser edge-case handling, redirect-chain checks, and network-level policies.

### 13.4. Choose credentials by destination, do not copy headers

Wrong:

~~~java
// UNSAFE idea:
// requestNext = requestOld.withUri(location);
// requestNext.headers = requestOld.headers; // copies all credentials
~~~

Safer in principle:

~~~text
1. Receive 3xx response for current request.
2. Parse + resolve Location against current URI.
3. Validate target URI and permission to redirect.
4. Decide method/body per status.
5. Build new request; attach only credentials valid for target origin.
6. Enforce hop limit and deadline.
7. If target is cross-origin, apply extra checks rather than forwarding by default.
~~~

### 13.5. previousResponse() when auto-follow succeeds

~~~java
HttpResponse<Void> response = client.send(
    request, HttpResponse.BodyHandlers.discarding()
);

System.out.println(response.uri());
response.previousResponse().ifPresent(previous -> {
    System.out.println(previous.statusCode());
    System.out.println(previous.uri());
});
~~~

**response.uri()** can be the final post-redirect URI; **previousResponse()** lets you inspect the prior response if the client followed successfully. If the redirect was rejected by policy, timeout, or connection error, do not assume a final response exists.

### 13.6. Do not infer from Java NORMAL that all tokens are handled identically

An HTTP client **Authenticator**, a manually set **Authorization**, an application-generated **X-API-Key** header, and cookies from a **CookieHandler** can have different management mechanisms.

When you need certainty that secrets do not leak across cross-origin redirects, **do not rely on the name Redirect.NORMAL alone**. Test your exact client/version, restrict auto-follow, or use a wrapper validating the target before sending requests with credentials.

## 14. Spring MVC: Generating Controlled Cross-Host Redirects

The example below uses **Spring Boot 3 / Spring MVC** and Java 17+. Goals:

- See how a server constructs **302/303/307** responses with Location.
- Avoid taking arbitrary target hostnames from the client.
- Let Java HttpClient/curl inspect the raw initial response and evaluate the target before following.

### 14.1. Controller with fixed destinations

~~~java
import java.net.URI;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CrossHostRedirectDemoController {

    // Illustrative fixed target, not a live login server.
    private static final URI PROFILE = URI.create(
        "https://accounts.example.net/profile"
    );

    @GetMapping("/demo/go-profile")
    public ResponseEntity<Void> goProfile() {
        return ResponseEntity.status(HttpStatus.FOUND)
            .location(PROFILE)
            .cacheControl(CacheControl.noStore())
            .build();
    }

    @PostMapping("/demo/submit")
    public ResponseEntity<Void> submit() {
        // Assume data was processed per contract.
        return ResponseEntity.status(HttpStatus.SEE_OTHER)
            .location(URI.create("/demo/result"))
            .cacheControl(CacheControl.noStore())
            .build();
    }

    @GetMapping("/demo/result")
    public ResponseEntity<String> result() {
        return ResponseEntity.ok("Result page");
    }

    @PostMapping("/demo/upload-start")
    public ResponseEntity<Void> uploadStart() {
        // Illustrates 307 to another URI, not a real upload.
        return ResponseEntity.status(HttpStatus.TEMPORARY_REDIRECT)
            .location(URI.create(
                "https://uploads.example.net/receive"
            ))
            .cacheControl(CacheControl.noStore())
            .build();
    }
}
~~~

**This is only a response demo**, with no authentication, CSRF, database, transactions, idempotency, upload streaming, or live server at the example hostnames. Do not use **/demo/upload-start** with real data: if a client auto-follows 307 to another host, the request body can be sent to that destination.

### 14.2. Why hard-coding valid targets can be safer than accepting arbitrary URLs

Unsafe:

~~~java
// Do not emit Location directly from arbitrary input:
// @GetMapping("/redirect")
// public ResponseEntity<Void> redirect(@RequestParam String next) {
//     return ResponseEntity.status(302)
//         .location(URI.create(next))
//         .build();
// }
~~~

If **next=//untrusted.example.net/** or **next=https://...@untrusted.example.net/**, an open redirect can occur.

A safer approach is **mapping business keys to a fixed set of URIs**:

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class KnownDestinationsController {

    @GetMapping("/demo/go-by-key")
    public ResponseEntity<Void> go(
        @RequestParam("dest") String destination
    ) {
        URI target = switch (destination) {
            case "profile" -> URI.create(
                "https://accounts.example.net/profile"
            );
            case "docs" -> URI.create("/docs");
            default -> null;
        };

        if (target == null) {
            return ResponseEntity.badRequest().build();
        }

        return ResponseEntity.status(HttpStatus.FOUND)
            .location(target)
            .build();
    }
}
~~~

Clients can only pick **profile** or **docs**. The application still needs proper auth/authorization and public URL controls in deployment.

### 14.3. Do not use request Host to build an absolute Location

Common pitfall behind a proxy:

~~~java
// Illustrating what NOT TO DO with an untrusted Host:
// String host = request.getHeader("Host");
// URI target = URI.create("https://" + host + "/profile");
~~~

Use a trusted configured **public base URL** or gateway-controlled forwarded metadata. If the target is same-origin, an absolute-path URI like **/profile** can be easier to manage.

### 14.4. POST/Redirect/Get and target host

In **/demo/submit**, Spring returns **303** to **/demo/result**. The browser follows PRG with GET, without replaying the POST body.

If moving the result to **accounts.example.net**, GET may require its own authentication mechanism. **303 does not automatically carry session cookies from one origin to another**.

### 14.5. Never put tokens into Location

Do not do:

~~~http
HTTP/1.1 303 See Other
Location: https://accounts.example.net/profile?token=<secret>
~~~

Instead, build a protocol-compliant authorization/login flow, or return the identifier of a resource retrievable only by authorized principals.

### 14.6. When preserving POST across a new host

A 307 to another origin preserves POST when followed by the client. Yet **Spring merely creates the 307 response**; it does not prove that:

- The client followed automatically and succeeded.
- The POST body is replayable.
- The API on the new host understands the request contract.
- Authorization/API keys are allowed to be forwarded.
- TLS/DNS/CORS are configured properly.

Therefore, testing must happen **end-to-end** with real HTTP clients.

## 15. curl: Inspecting Location, Schemes, and Credentials Policy

**curl** is useful because it separates the **first request** from the **redirect chain** and reveals raw HTTP messages. Never run examples sending real credentials to hostnames outside your control.

### 15.1. Inspect only the first response from a local server

If the demo controller is running at **http://localhost:8080**:

~~~bash
curl -i -v 'http://localhost:8080/demo/go-profile'
~~~

Expected response:

~~~http
HTTP/1.1 302 Found
Location: https://accounts.example.net/profile
Cache-Control: no-store
~~~

**This is illustrative output, not an executed command.** With auto-follow off, curl lets you see raw Location without sending GET to accounts.example.net.

### 15.2. Follow redirects with a budget and scheme policy

On an endpoint **within an environment you are permitted to test**, you can use:

~~~bash
curl -L -v \
  --max-redirs 5 \
  --max-time 15 \
  --proto-redir '=https' \
  'https://shop.example.com/old'
~~~

| Option | Purpose |
|---|---|
| **-L / --location** | Follow redirects per curl policy |
| **-v / --verbose** | Show request/response and connection info |
| **--max-redirs 5** | Limit redirect count |
| **--max-time 15** | Limit transfer duration |
| **--proto-redir '=https'** | Allow only switching to HTTPS when following |

Hosts/paths in examples are placeholders; there is no claim they currently return redirects. **Test only on systems you are authorized to access** and do not use real payloads/tokens without evaluating the target hostname.

### 15.3. Compare with curl without -L

~~~bash
curl -v 'https://shop.example.com/old'
~~~

If the server returns 301/302 and you have not enabled follow, curl returns the first response to the app/shell. This is how to verify **Location** before letting a client contact a new origin.

### 15.4. Do not automatically replay Authorization across hosts

An unsafe test:

~~~bash
curl -L \
  -H 'Authorization: Bearer REAL_SECRET' \
  'https://api.example.com/private'
~~~

Do not run this against untrusted redirect chains, because you are placing a secret into an uncontrolled test. curl has rules limiting forwarding of certain credentials on cross-host redirects; **never assume every custom secret header is protected identically across all versions/invocations**.

**Do not enable --location-trusted to "fix" blocked credentials** without an explicit trust relationship; this option expands how curl forwards credentials across redirects.

### 15.5. Diagnose HTTPS errors; never use -k as a fix

If curl reports an invalid certificate at the new host, fix the hostname, certificate/chain, or trust configuration.

**Do not treat -k/--insecure as a production fix** because it disables a critical part of TLS certificate verification.

### 15.6. Counting redirects and inspecting final URL

~~~bash
curl -L -sS \
  --max-redirs 5 \
  --max-time 15 \
  -o /dev/null \
  -w 'redirects=%{num_redirects} url=%{url_effective} status=%{http_code}\n' \
  'https://shop.example.com/old'
~~~

Statistics show how many redirects were followed, the effective URL, and the HTTP status where curl stopped. **Do not treat the final HTTP status as proof of success when curl's exit code reports TLS, DNS, CORS (in browser), or redirect-limit errors**.

Verbose output and URLs can contain secrets; redact before sharing logs.

### 15.7. -I sends HEAD, not a replacement for testing POST

~~~bash
curl -I 'https://shop.example.com/old'
~~~

**-I** usually generates a HEAD request. If a POST endpoint receives 301/302/307/308, method/body behavior can differ; therefore do not use a HEAD test to judge safety when replaying a POST.

### 15.8. PowerShell

On Windows, invoke **curl.exe** when needing the actual curl CLI:

~~~powershell
curl.exe -i -v 'http://localhost:8080/demo/go-profile'
~~~

Multi-line examples using **\** are Bash-style shell syntax; PowerShell has its own line-continuation syntax.

## 16. Diagnosing Cross-Host, Scheme, and Auth Errors Across Redirects

When clients report **401 after redirect, CORS, TLS certificate mismatch, too many redirects, wrong method, or failed upload**, do not look only at the final response. Inspect the entire chain and identify **which hop changed origin**.

### 16.1. Symptom table

| Symptom | Possibilities to check |
|---|---|
| 302 to new host then 401 | Credential scope/SSO/session of the new host |
| Session lost on hostname change | Cookie Domain/Path/Secure/SameSite or third-party policy |
| Fetch hits CORS even though direct URL opens | Navigation differs from script fetch; CORS/preflight/credentials |
| New host reports TLS error | Certificate/hostname/chain of target |
| HTTPS→HTTP blocked by client | Downgrade/HSTS/mixed-content/HTTP client policy |
| POST turned into GET | Status 301/302/303 and client redirect behavior |
| POST keeps method yet body fails to resend | 307/308 + one-shot stream |
| 401 happens only in Java/curl | Client auth/redirect policy differs from browser |
| Token appears at unknown host | Custom headers/cookies copied out of scope |
| 302 to internal hostname | Backend built Location from upstream URL |
| HTTPS redirect loop | Backend failed to recognize public scheme behind TLS termination |
| Redirect loop between host A and B | Canonical hostname rules, login, or regional routing |
| Target URI missing /v1 | Path rewrite/prefix at gateway |
| 301 persists after deploy | Browser/CDN/proxy cached permanent redirect |
| Initial URL valid yet fetches private IP | SSRF via Location or DNS rebinding |
| Target page has token in query | Unsafe Location/logging/referrer design |
| Status 201 auto-followed | Client mishandled Location without checking status |
| Browser reports too many redirects but curl doesn't | Session/Cookie/User-Agent/Accept-Language/cache differs |

### 16.2. Trace 1 — Cookie lost due to host change

~~~text
Hop 1:
  GET https://shop.example.com/account
  Cookie: session=<shop-session>
  Response: 302 Location: https://accounts.example.net/profile

Hop 2:
  GET https://accounts.example.net/profile
  Cookie: (no valid cookie for accounts.example.net)
  Response: 401 Unauthorized
~~~

**Diagnosis:** The HTTP redirect is valid, yet the target origin requires authentication beyond the scope of shop.example.com's cookie. Design SSO/session/authorization between the two hosts instead of copying session cookies arbitrarily.

### 16.3. Trace 2 — Authorization absent on target request

~~~text
Hop 1:
  GET https://api.example.com/private
  Authorization: Bearer <api-token>
  307 Location: https://files.example.net/private

Hop 2:
  GET https://files.example.net/private
  Authorization: (no api.example.com token)
  401 Unauthorized
~~~

**Diagnosis:** This may be the client's security policy protecting credentials on origin change. If the file service requires authentication, issue credentials per the file service's contract. Do not "fix" it by forcing the original token out to another host.

### 16.4. Trace 3 — HTTPS downgrade not followed

~~~text
GET https://api.example.com/old
  -> 301 Location: http://api.example.com/new
Client: redirect blocked or rejected
~~~

**Diagnosis:** Location switches from HTTPS to HTTP. For many HTTP clients/browsers, policy can block this. Fix the target to proper HTTPS if possible; never disable TLS verification to mask errors.

### 16.5. Trace 4 — 307 upload across hosts fails

~~~text
POST https://api.example.com/upload
  Body: one-shot stream
  -> 307 Location: https://uploads.example.net/upload

Client: cannot replay request body
~~~

**Diagnosis:** 307 preserves the method, yet the body publisher is not replayable. Provide the upload destination early or use a reproducible body source rather than switching POST to GET.

### 16.6. Trace 5 — 302 causes GET/405

~~~text
POST https://api.example.com/v1/orders
  -> 302 Location: https://api-v2.example.net/v2/orders
GET https://api-v2.example.net/v2/orders
  -> 405 Method Not Allowed
     Allow: POST
~~~

**Diagnosis:** The client chose POST→GET per 302; the target only accepts POST. If the migration needs POST preserved, consider **307** (temporary) or **308** (permanent), and check body replay and security.

### 16.7. Trace 6 — CORS after redirect

~~~text
Frontend: https://app.example.com
fetch GET https://api.example.net/data
  -> 302 https://other.example.org/data
fetch: blocked by CORS or redirect policy
~~~

**Diagnosis:** A valid HTTP 302 status does not guarantee Fetch allows script to access the final response. Check **Origin, OPTIONS preflight if any, Access-Control-Allow-Origin, credentials mode, and the new hop's policy**.

### 16.8. Trace 7 — Public target replaced by internal hostname

~~~text
Browser GET https://shop.example.com/checkout
Proxy upstream http://checkout-service:8080/checkout
Backend 303 Location: http://checkout-service:8080/receipt
~~~

**Diagnosis:** Backend generated Location from the internal upstream URI. Use a public base URL or trusted forwarded metadata, never arbitrary socket/Host headers.

### 16.9. Trace 8 — Login loop because state is not saved

~~~text
GET shop.example.com/account
  -> 302 identity.example.net/login
GET identity.example.net/login
  -> 302 shop.example.com/account
GET shop.example.com/account
  -> 302 identity.example.net/login
~~~

**Diagnosis:** The client lacks a valid session/callback on shop.example.com. Inspect Set-Cookie/Cookie, state validation, redirect_uri, and session-creation timing. Increasing redirect limits protects the browser yet does not fix the authentication flow.

### 16.10. Diagnosis by layer

| If failure occurs at... | Primary check |
|---|---|
| **URL parsing** | Raw Location, URI resolution, userinfo, percent-encoding |
| **DNS/connection** | Target host, IP, port, network policy |
| **TLS handshake** | Certificate chain, hostname, trust store |
| **HTTP redirect** | Status, method/body, Location, hop count |
| **Authentication** | 401/407, Authorization, Cookie scope, SSO |
| **Authorization** | 403 or resource read/write policy |
| **Browser Fetch** | CORS, preflight, credentials mode, redirect mode |
| **Caching** | Stale 301/308, Cache-Control, Age, CDN/browser cache |
| **Gateway** | Public host/scheme/prefix, Forwarded metadata |
| **Business logic** | Idempotency, safe GET, body replay, outcome |

**Do not lump 401, 403, DNS errors, TLS errors, CORS errors, and redirect-limit errors into the same bug.** They arise at distinct layers and require distinct fixes.

## 17. Checklist for Designing Safe Cross-Host Redirects

### 17.1. Validate the target URI

- Parse and resolve **Location** with a standard URI/URL library.
- Determine **scheme, hostname, effective port, path, query, fragment**.
- Verify the target origin belongs to an allowlist or explicit policy.
- Block userinfo or URI forms not intentionally supported.
- Never validate hostnames with **startsWith** or **contains**.
- Never send data to URLs built from untrusted input without validation.

### 17.2. Validate connections and transport security

- Prefer HTTPS for credentials and sensitive data.
- Verify the TLS certificate of the **target host**, not only the first host.
- Do not auto-follow HTTPS→HTTP downgrades unless explicitly allowed by security policy.
- Consider HSTS/browser policies without relying on them for backend clients.
- Check target DNS/IP at **every hop** if SSRF is a risk.
- Cap redirect count, duration, response size, and retries.

### 17.3. Validate credentials

- Never copy Authorization/API keys to a new origin unconditionally.
- Enforce cookie scopes: **Domain, Path, Secure, SameSite**.
- Do not confuse same-site with same-origin.
- Use proper SSO/OAuth/OIDC protocols instead of sharing sessions via Location.
- Separate **Proxy-Authorization** from **Authorization**.
- Do not log or transmit secrets in queries/fragments outside security contracts.

### 17.4. Validate method and body

- For 301/302, remember clients **may switch POST to GET**.
- For 303, the goal is usually **GETting another resource to view a result**.
- For 307/308, **preserve method if following** and check whether the body is replayable.
- Do not arbitrarily turn POST/PUT/PATCH into GET.
- Do not keep old content-length/content-type if the new request has no body.
- Use idempotency/transaction guards for operations with side effects.

### 17.5. Validate environment and operations

- Return Location per **public scheme/host/path prefix**, not internal upstreams.
- Trust Forwarded/X-Forwarded-* only from proxies explicitly configured as trusted.
- Check CDN/browser caches and the impact of 301/308 on rollbacks.
- Inspect every hop using curl or HTTP client tests, not just the final response.
- Test multiple clients: browser navigation, Fetch, Java, mobile SDK, CLI.
- Include dedicated tests for cross-origin, cross-site, HTTPS downgrade, TLS failure, lost cookies, and redirect loops.

### 17.6. A decision check before following Location

~~~text
Does redirect response have Location?
             |
             v
  Valid parse + resolve of target?
           /        \
         No         Yes
         |           |
       Stop          v
                 Is scheme/host/port/IP
                      allowed?
                    /         \
                  No          Yes
                   |           |
                 Stop          v
                          Does TLS/security policy
                                 hold?
                             /      \
                           No       Yes
                            |        |
                          Stop       v
                               Is method/body replay
                                   appropriate?
                                  /       \
                                No        Yes
                                 |         |
                               Stop        v
                                   Are credentials valid
                                     for new origin?
                                       /       \
                                     No        Yes
                                      |         |
                               Do not send    Follow
                               old secrets    with rebuilt
                                              request
~~~

**A client can follow a redirect without credentials** if the contract permits; the last question does not demand always sending credentials, rather **sending only credentials permitted for the new target**.

## 18. Practice Exercises with Answers

The exercises below focus on **origin, scheme, authentication, body, and security policy**. Domains under example.com/example.net are illustrative examples; no live connection to those hosts is needed to answer.

### Exercise 1 — Same host, different port

A client is at **https://api.example.com/orders** and receives Location **https://api.example.com:8443/orders**. Is it same-origin?

**Answer:** **No.** Scheme and hostname match, yet the effective port differs (443 vs. 8443). Apply policies for a new origin, especially regarding credentials.

### Exercise 2 — Same hostname, different scheme

**https://shop.example.com/a** redirects to **http://shop.example.com/b**. Is it same-origin?

**Answer:** **No.** Origin consists of scheme, host, and effective port. HTTPS→HTTP is also a downgrade risking loss of TLS protection.

### Exercise 3 — Cross-origin yet potentially same-site

Compare **https://shop.example.com** and **https://auth.example.com**. Are they same-origin? Could they be same-site?

**Answer:** **Cross-origin** because the hostnames differ. Under the standard schemeful site model, they **can be same-site** because they share the same scheme and registrable domain example.com. Thus SameSite cookies and CORS do not use the same comparison.

### Exercise 4 — Actual host after @

What is the actual host of URI **https://trusted.example@untrusted.example/path**?

**Answer:** **untrusted.example**. **trusted.example** is userinfo. Never validate hostnames via string prefix checks.

### Exercise 5 — Network-path reference

Client is at **https://shop.example.com/checkout** and receives **Location: //accounts.example.net/login**. Target URL?

**Answer:** **https://accounts.example.net/login**. It inherits HTTPS while changing authority/hostname.

### Exercise 6 — Relative Location

Base **https://shop.example.com/v1/orders/42**, Location **../43**. Target URI?

**Answer:** **https://shop.example.com/v1/43**. URI resolution merges paths and removes dot segments; do not concatenate strings by intuition.

### Exercise 7 — Query-only Location

Base **https://example.com/search?q=java&page=1**, Location **?page=2**. Does the old query remain?

**Answer:** Target is **https://example.com/search?page=2**. The new query replaces the old query; **q=java** is not kept automatically.

### Exercise 8 — Does HTTP→HTTPS protect the initial request?

A client sent a POST containing a password over HTTP and received a 301 pointing to HTTPS. Can we say the entire flow was secure from the start thanks to the redirect?

**Answer:** **No.** The first HTTP hop lacked TLS protection. Use HTTPS from the outset and HSTS for browsers where appropriate.

### Exercise 9 — HTTPS downgrade

An HTTPS GET receives **302 Location: http://...**. What needs checking before following?

**Answer:** Yes, check it. This is a **downgrade** to HTTP, cross-origin, and can expose data. The client may reject or apply HSTS/mixed-content policies; never automatically send sensitive credentials onto an insecure connection.

### Exercise 10 — Does HSTS replace redirect statuses?

A server enabled HSTS. Can we conclude every Java backend HTTP client automatically upgrades HTTP to HTTPS like a browser?

**Answer:** **No.** HSTS is a web platform/browser policy when appropriate state exists; server-to-server HTTP clients do not apply browser HSTS state by default. Configure HTTPS and redirect policies on the client.

### Exercise 11 — TLS certificate when changing host

An HTTPS request to **api.example.com** receives 307 to **uploads.example.net**. Is api.example.com's certificate sufficient to verify the new host?

**Answer:** **No.** Connecting to uploads.example.net requires a TLS certificate/chain valid for that hostname. Never disable certificate verification to follow a redirect.

### Exercise 12 — Cross-origin Authorization

A GET request with a Bearer token for **api.example.com** receives 302 to **other.example.net**. Should Authorization be copied automatically to the new host?

**Answer:** **No.** Only send credentials when there is an explicit authorization grant and origin policy. Blindly copying can leak the bearer token.

### Exercise 13 — Custom API key

Why must an **X-API-Key** header be checked when writing a manual redirect handler, even if Authorization handling is already in place?

**Answer:** Because API keys in custom headers may not be recognized by an HTTP client as standard credentials. Copying all headers to a new host will still leak the key.

### Exercise 14 — Proxy-Authorization

Is it true that **Proxy-Authorization** is a token that should be forwarded to the new origin after a redirect?

**Answer:** **No.** Proxy-Authorization authenticates with a proxy; origin Authorization is a separate mechanism. Distinguish proxy-hop and origin authentication.

### Exercise 15 — Host-only cookie

**shop.example.com** sets cookie **session=...; Path=/; Secure; HttpOnly**, with no Domain. After redirecting to **accounts.example.net**, is the cookie sent automatically?

**Answer:** **No**, under standard host-only scoping. It belongs to shop.example.com and does not transfer to accounts.example.net.

### Exercise 16 — Domain cookie

A cookie is validly set with **Domain=example.com; Path=/; Secure**. Can it be sent to **auth.example.com**? What about **auth.example.net**?

**Answer:** It can go to **auth.example.com** if other cookie conditions are met; **never** to auth.example.net just because the name looks similar. Domain scope does not cross to a different registrable domain.

### Exercise 17 — Secure cookie and HTTP

A **Secure** cookie is tied to a login session. Location directs to **http://shop.example.com/account**. Why might the client withhold the cookie?

**Answer:** Secure cookies are restricted to a secure transport context. A redirect to plain HTTP fails that policy; fix the target URI to use HTTPS rather than removing Secure to bypass the error.

### Exercise 18 — SameSite and CORS differ

Two URLs can be same-site yet cross-origin. Is it accurate to say **SameSite=Lax** controls all permissions for JavaScript fetch to read cross-origin responses?

**Answer:** **No.** SameSite relates to cookie sending; CORS relates to script access to cross-origin responses. They are two separate policy layers and remain subject to other browser policies.

### Exercise 19 — Set-Cookie on a 303 response

The server returns **303 Location: /dashboard** with a valid **Set-Cookie**. Can the client use the new cookie on the subsequent GET?

**Answer:** **It can**, if the browser accepts the cookie and the GET URI matches Domain/Path/Secure/SameSite conditions. Do not assume cookies are always stored and sent.

### Exercise 20 — Fetch credentials include

A script uses **credentials: "include"** and a 302 response changes origin. Are all cookies/Authorization from the first origin forwarded verbatim to the new origin?

**Answer:** **No.** The browser selects cookies per target URL and policy; Fetch handles authentication headers per cross-origin rules. Credentials mode is not a command to clone credentials.

### Exercise 21 — CORS after redirect

The browser can open **https://other.example.net/data** directly, yet **fetch()** from app.example.com following a redirect there fails with CORS. Is that a contradiction?

**Answer:** **No.** Browser navigation differs from script fetch. Fetch must pass redirect/CORS policies for JavaScript to read the response, even when the target URL works in the address bar.

### Exercise 22 — Manual redirect in Fetch

In a browser, does **fetch(..., {redirect:"manual"})** guarantee script can read the raw Location header?

**Answer:** **No.** The browser may return an **opaqueredirect** response type, hiding Location unlike a backend HTTP client with auto-follow disabled.

### Exercise 23 — POST through 302

A client POSTs JSON to host A, receives 302 to host B, and sends GET. Did switching POST to GET necessarily violate HTTP?

**Answer:** **No.** With 301/302, user agents are permitted to convert POST to GET for historical compatibility. If POST must be preserved, the server should use 307/308 depending on permanence/temporariness.

### Exercise 24 — POST/Redirect/Get

The backend created an order and wants the client to view the receipt page on another host via GET. Does 303 or 307 express intent better?

**Answer:** **303 See Other**. It points to a resource to read the result. 307 would keep POST and could resend the body to a GET-only page.

### Exercise 25 — 307 and body streams

A POST uploading a one-shot stream gets 307 Location to a new host. Is the client guaranteed to follow the redirect by resending the exact body?

**Answer:** **No.** 307 preserves the method if followed, yet the body may not be replayable; the client may stop or error out. Design an appropriate data source/upload flow.

### Exercise 26 — 308 and caching

A 308 points permanently to another host. After the backend removes the rule, a browser keeps going to the new host. What could cause this?

**Answer:** Permanent redirects can be cached or remembered by browsers/proxies/CDNs per policy. Inspect freshness, cache directives, and the migration rollback plan.

### Exercise 27 — Public URL vs. upstream URL

Browser visits **https://shop.example.com/v1/checkout**, proxy forwards **http://checkout-service:8080/checkout**, backend returns Location **http://checkout-service:8080/receipt**. What is wrong?

**Answer:** The backend leaked an internal upstream URI incompatible with the public contract, potentially unresolvable and downgrading from HTTPS. Build Location from the public URL/prefix or trusted proxy metadata.

### Exercise 28 — Open redirect with //

Endpoint **/login?next=//untrusted.example.net/login** places `next` straight into Location. Is this guaranteed to be an internal path?

**Answer:** **No.** This is a network-path reference changing the hostname. Validate inputs/allowlists or map from logical destinations to safe URLs.

### Exercise 29 — Single-hop SSRF

A backend fetches a public URL and gets 302 to **http://127.0.0.1:8080/admin**. Is setting maxRedirects=5 enough to stop SSRF?

**Answer:** **No.** Even a single hop to a loopback IP can be dangerous. Validate Location, actual connection IP, and policy at **every hop**, not just the first URL and redirect count.

### Exercise 30 — Designing a cross-host API redirect

An upload API at **https://api.example.com/uploads** wants to temporarily send POST bodies to **https://uploads.example.net/receive**. Propose minimum steps to be both HTTP-compliant and leak-free.

**Answer:** Use **307 Temporary Redirect** only when keeping POST is genuinely required, set an allowlisted HTTPS Location, verify clients support body replay, confirm the target API accepts the same media type/contract, **never automatically send the first host's Authorization/API key to the new host**, issue separate credentials if needed, validate DNS/TLS/certificates, enforce redirect/timeout caps and idempotency. For large uploads, consider issuing the target before sending the body or using internal proxy forwarding instead of replaying data.

## 19. Summary

~~~text
         First request
    scheme + host + port + path
    method + headers + body
               |
               v
       301/302/303/
         307/308 Response
          Location: ...
               |
               v
       Resolve URI reference
               |
               v
        What is new origin?
               |
        +------+-------+
        |              |
     Same-origin    Cross-origin
        |              |
        |         Check policy:
        |           scheme/host/port
        |           DNS/IP, TLS
        |           Authorization
        |           Cookie, CORS
        |           body replay
        |              |
        +------+-------+
               |
               v
     Redirect budget remaining?
               |
               v
      Build NEW REQUEST properly:
       method / URI / body
       headers / credentials
               |
               v
       Response at target URI
       (do not assume 200)
~~~

**Seven principles to remember:**

1. **A redirect to another host is a new HTTP request**, with its own target, origin, connection, and authentication policy.
2. **Origin is based on scheme, host, and effective port**; same-site is not synonymous with same-origin.
3. **HTTP→HTTPS does not retroactively protect the initial HTTP hop**, while HTTPS→HTTP is a downgrade that must be controlled.
4. **Authorization, API keys, and cookies must not be copied unconditionally** to a new host; use authentication/sessions/SSO with explicit trust scopes.
5. **301/302 may convert POST→GET; 303 views a result; 307/308 keep method if followed**, yet body replay still depends on the client.
6. **Location must be parsed/resolved accurately and validated at every hop**, covering userinfo, network-path, origin, DNS/IP, TLS, open redirects, and SSRF.
7. **Caching, CORS, reverse proxies, and HSTS can all shape redirect behavior**; inspect the entire chain rather than looking only at the first status or final response.

A redirect with the right status yet the wrong origin or credential policy can still cause lost sessions, 401s, CORS errors, sending request bodies to unwanted hosts, or token leaks. Semantically sound HTTP design means **separating target URI selection from deciding whether method, body, and credentials are permitted to move there**.

### References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): 3xx, Location, authentication, scheme, and redirect semantics.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): Cache-Control, Vary, freshness, and caching of redirect responses.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI components, authority, userinfo, reference resolution, and fragments.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request/response syntax and Host.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): :scheme, :authority, and HTTP/2 framing.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP semantics over QUIC.
- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797): HSTS and HTTPS upgrades.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239): metadata across reverse proxies.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): security considerations for bearer tokens.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): authorization flows and redirect URIs.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636): PKCE.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): URL parsing and origin concepts in the web platform.
- [WHATWG Fetch Standard](https://fetch.spec.whatwg.org/): redirect mode, credentials mode, CORS, and method/body behavior.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265): foundational cookie Domain/Path/Secure.
- [MDN — HTTP redirections](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Redirections): comparing redirect statuses and browser behavior.
- [MDN — SameSite cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie): Set-Cookie attributes and browser cookie policies.
- [Java SE 21 — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): Redirect.NEVER/NORMAL/ALWAYS.
- [Java SE 21 — java.net.URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): URI resolution in Java.
- [Spring Framework — ResponseEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html): emitting 3xx statuses and Location.
- [curl manual](https://curl.se/docs/manpage.html): --location, --proto-redir, --location-trusted, --verbose, and redirect limits.
