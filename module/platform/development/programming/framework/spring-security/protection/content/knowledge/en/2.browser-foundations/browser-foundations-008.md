# Browser-Managed Headers and Client-Suppliable Data

## Lesson Objectives

In an HTTP request, there are headers **constructed and controlled by the browser itself**, headers that JavaScript code **can actively set**, and headers added by **proxies or intermediary servers**. This distinction matters when designing **CORS**, **CSRF**, cookie/session protection, HTTPS handling, and decisions about trusting request-source information.

This lesson belongs to the **Browser Foundations** chapter of the **SPRING_SECURITY_HTTP_PROTECTION** module. Its scope is Spring Security's HTTP and browser defense layers—from CSRF, CORS, security headers, CSP, and HSTS to the HTTP firewall and session protection—on both **Servlet** and **Reactive (WebFlux)**.

After this lesson, you can:

1. Distinguish browser-managed request headers, request headers JavaScript can supply, and server-controlled response headers.
2. Explain why normal JavaScript cannot directly set **Cookie**, **Host**, **Origin**, **Content-Length**, or **Sec-Fetch-*** via the Fetch API, yet can set **Authorization**, **Content-Type**, and custom headers under conditions.
3. Correctly interpret the roles of **Referer**, **Origin**, **Sec-Fetch-Site/Mode/Dest/User**, **Access-Control-Request-***, and CORS response headers.
4. Understand the trust boundary: **browser-managed headers are not authentication proof**, because non-browser clients or untrusted proxies can forge similar headers.
5. Design sensible CSRF/CORS, session, HTTPS, and reverse-proxy handling in Spring Security Servlet/WebFlux.
6. Use DevTools, the Fetch API, and curl to verify actual requests, preflights, cookies, and ignored headers.

## 1. How Do Headers Appear in a Request?

When a page at **https://app.example.com** executes:

~~~javascript
const response = await fetch("https://api.example.com/api/me", {
  credentials: "include",
  headers: {
    "Accept": "application/json",
    "X-Client-Request-Id": "req-demo-42"
  }
});
~~~

The browser may construct an HTTP request similar to:

~~~http
GET /api/me HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Accept: application/json
X-Client-Request-Id: req-demo-42
Cookie: __Host-session=opaque-value
Sec-Fetch-Site: same-site
Sec-Fetch-Mode: cors
Sec-Fetch-Dest: empty
~~~

This is an **illustrative example**, not a guarantee that every browser, HTTP version, and request carries those exact headers. Cookie appears only when it already exists and is eligible to be sent; a request with a custom header may also trigger an **OPTIONS preflight** before the actual GET.

In the example:

- **Accept** and **X-Client-Request-Id** are declared by application code in the headers object.
- **Host** (or **:authority** in HTTP/2/HTTP/3), **Origin**, and **Sec-Fetch-*** are constructed by the browser or transport layer based on context.
- **Cookie** is managed by the browser's cookie mechanism according to URL, cookie policy, and credentials mode.
- The server receives the resulting request yet must never assume all headers were produced by an honest browser.

### 1.1. Three Data Groups to Separate

| Group | Examples | Who typically decides? | Key security point |
| --- | --- | --- | --- |
| **Browser / protocol managed** | Host, Cookie, Origin, Sec-Fetch-Site, Content-Length, Connection | Browser and protocol layer during normal web page usage | JavaScript cannot arbitrarily assign them via Fetch; the server still must not treat them as authenticated identity. |
| **Suppliable by application JavaScript** | Accept, Content-Type, Authorization, X-CSRF-TOKEN, X-Client-Request-Id | Page script or fetch/XHR library, subject to API/CORS rules | Values are client-supplied data and must be validated for their exact purpose. |
| **Added by server / proxy** | X-Forwarded-For, Forwarded, X-Forwarded-Proto; response CSP/HSTS/CORS | Trusted proxy or server, if configured properly | Only trust forwarded headers sanitized and set by a trusted proxy; never trust client-sent strings by default. |

A header name does not prove provenance. For example, a command-line client can construct **Origin** or **Sec-Fetch-Site** with values of its own choosing. That is why servers must separate **signals aiding defense within the browser model** from **actual authentication proof**.

### 1.2. Request Headers Differ from Response Headers

- **Request headers** travel from client to server, e.g. **Cookie**, **Authorization**, **Content-Type**, **Origin**.
- **Response headers** are returned by the server/proxy, e.g. **Set-Cookie**, **Access-Control-Allow-Origin**, **Content-Security-Policy**, **Strict-Transport-Security**.

Example:

~~~http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Content-Security-Policy: default-src 'self'
Strict-Transport-Security: max-age=31536000
Vary: Origin
~~~

**Access-Control-Allow-Origin is a response header**; JavaScript cannot grant itself CORS permission by adding that header to a request. Likewise, **Set-Cookie** takes effect when returned in a valid response; it is not a way for frontend code to set cookies via a request header.

## 2. Forbidden Request Headers: Which Names May JavaScript Not Set Directly?

In the Fetch API, browsers forbid page code from modifying certain request headers because they directly affect **connections, cookies, routing, or security context**. These are commonly called **forbidden request-header names**.

Important examples:

| Header or group | Can browser JavaScript set it directly via fetch/XHR? | Why must the browser manage it? |
| --- | --- | --- |
| **Cookie** | No | Browser selects cookies by domain/path, Secure, SameSite, expiration, and credentials. |
| **Host** | No | Host/authority must match the URL and connection protocol. |
| **Origin** | No | Browser computes the source origin from the request context. |
| **Content-Length** | No | HTTP layer computes proper body size/framing. |
| **Accept-Encoding** | No | Network layer determines decodable encodings. |
| **Connection**, **Transfer-Encoding**, **Upgrade** | No | Belongs to connection/protocol management; semantics also depend on HTTP version. |
| **Access-Control-Request-Method / Headers** | No | Generated by browser when sending CORS preflight. |
| **Referer** | Cannot be assigned as an arbitrary request header | Computed by browser per referrer policy; Fetch provides constrained control options. |
| **Sec-*** | No | Reserved prefix for platform-controlled headers, e.g. Sec-Fetch-*. |
| **Proxy-*** | No | Protected prefix to keep page scripts from controlling proxy mechanisms. |

The full list is defined by Fetch rules and may evolve across standards and implementations. These are **prominent examples**, not an exhaustive copy of the specification.

Some headers have nuanced browser handling—for example, **User-Agent**: normally generated by the browser, though one should not rely on a simplistic claim that it is forbidden identically in every Fetch version. Browsers may ignore script-assigned values; in all cases **User-Agent is never proof of a trusted caller**.

### 2.1. Cannot Manually Assign the Cookie Header in fetch

Example code not to use:

~~~javascript
await fetch("/api/me", {
  headers: {
    Cookie: "session=some-value"
  }
});
~~~

The browser may ignore or reject attempts to set a forbidden header, depending on API and context. Do not expect the request above to carry a cookie chosen by JavaScript.

To have requests use cookies stored by the browser, rely on **credentials mode**:

~~~javascript
// Same-origin request: default credentials "same-origin".
await fetch("/api/me");

// Cross-origin API: allow browser to consider credentials.
await fetch("https://api.example.com/api/me", {
  credentials: "include"
});
~~~

Using include **does not force the browser to send every cookie**. Cookies must still meet Domain, Path, Secure, SameSite, expiration, and third-party cookie policies.

### 2.2. Cannot Manually Declare Origin or Sec-Fetch-Site

Example attempting to spoof origin policy:

~~~javascript
await fetch("https://api.example.com/api/me", {
  headers: {
    Origin: "https://trusted.example.com",
    "Sec-Fetch-Site": "same-origin"
  }
});
~~~

Normal page code **cannot use these properties to forge an origin context**. The browser computes the proper headers from context and can ignore spoofed values in headers.

However, a server receiving requests directly from curl, backend scripts, or an untrusted proxy **has no equivalent guarantee**. If the server merely checks Sec-Fetch-Site: same-origin to grant access to confidential data, any arbitrary HTTP client can send that string. Browser-context defense headers **do not replace authentication**.

### 2.3. Content-Length, Host, and Protocol

The browser controls request body framing and routing to the URL:

~~~text
URL in fetch:
  https://api.example.com/orders

HTTP/1.1:
  Host: api.example.com

HTTP/2 or HTTP/3:
  :authority: api.example.com
~~~

The sender cannot arbitrarily alter Host or Content-Length from script to steer requests to a different address than the URL or make the browser emit a wrong body length.

**Do not blindly trust Host on the server**: a direct HTTP client can supply an arbitrary Host. Configure trusted hosts, proxies, redirect targets, and absolute URLs properly—especially for apps generating email links, callbacks, or security URLs.

## 3. Headers JavaScript Is Allowed to Add Are Not Automatically Trusted by the Server

JavaScript can set many application headers:

~~~javascript
const response = await fetch("https://api.example.com/api/orders", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "Accept": "application/json",
    "X-Client-Request-Id": "req-42",
    "X-CSRF-TOKEN": csrfToken
  },
  body: JSON.stringify({ productId: 42 })
});
~~~

In this example **csrfToken must be validly issued by the application**; it is not a browser-generated variable. All request header values provided by client code must be treated by the server as untrusted input.

### 3.1. Distinguishing Three Groups of Headers JavaScript Can Send

| Header | Valid purpose | Risk if server trusts blindly |
| --- | --- | --- |
| **Accept** | Requests response format. | Client may request unwanted formats; server must restrict supported media types. |
| **Content-Type** | Declares request body type. | Client may misdeclare it; server needs strict parser and media type validation. |
| **Authorization** | Sends application-attached credentials. | A Bearer string is not valid by itself; must verify token, validity, subject, and permissions. |
| **X-CSRF-TOKEN** | Supplies server-issued anti-CSRF token. | Never check only header existence; must verify the **token value**. |
| **X-Client-Request-Id** | Correlates logs and traces. | ID can hold spoofed values or log-injection payloads if unbounded/unescaped. |
| **X-Tenant-Id** | Hints client-selected tenant, if contract allows. | Never use this header alone to decide tenant access permissions. |
| **X-Requested-With** | Hints request came from an AJAX library. | Client can set it itself; not a valid credential of browser or user. |

**Authorization is a request header JavaScript can actively add**, unlike Cookie and Origin. For cross-origin APIs, Authorization usually causes the request to **require a CORS preflight**, yet preflight does not verify the token.

### 3.2. Access Permissions Must Never Be Decided by a Custom Header Alone

Suppose an API supports:

~~~http
GET /api/tenant/orders HTTP/1.1
Host: api.example.com
X-Tenant-Id: tenant-b
~~~

The X-Tenant-Id value is **client-supplied data**. The server may use it to identify which tenant the user wishes to work with, yet must verify **whether the authenticated user belongs to or is permitted to access tenant-b**.

Do not write logic equivalent to:

~~~java
// Security flaw: header value grants tenant access on its own.
String tenant = request.getHeader("X-Tenant-Id");
return orderRepository.findAllByTenantId(tenant);
~~~

Instead, bind the requested tenant to the authenticated identity, current permissions, and permitted data scope. This is an authorization rule, not a CORS concern.

### 3.3. X-CSRF-TOKEN Differs from Mere Presence of a Custom Header

A common anti-CSRF pattern is for the server to issue a token and the frontend to send it back in a header:

~~~http
POST /api/orders HTTP/1.1
Content-Type: application/json
X-CSRF-TOKEN: token-issued-by-server
~~~

Spring Security must **match the token** against the configured CSRF repository and request handler. If the server only checks "X-CSRF-TOKEN is present" without verifying the token, the defense may be meaningless.

In practice, adding a custom X-CSRF-TOKEN header to a cross-origin fetch typically triggers a preflight. However, **preflight is not proof of a valid CSRF token**.

### 3.4. Custom Headers Affect CORS Preflight

Example:

~~~http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token,x-client-request-id
~~~

The values in Access-Control-Request-Headers are **request header names**, not the values of X-CSRF-TOKEN or X-Client-Request-Id. The server can advertise allowed headers:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Content-Type, X-CSRF-TOKEN, X-Client-Request-Id
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

**Allowing a header via CORS does not mean the server trusts the header's value.** The CORS, authentication, authorization, and CSRF layers answer separate questions.

## 4. Origin, Referer, and Fetch Metadata: Browser Context Signals

Servers can use certain browser-managed headers to help identify request source/context. In an attack model from an external website running in a browser, these headers carry defensive value because **external page JavaScript cannot arbitrarily assign them**.

However, keep two limitations in mind:

1. Headers may be **absent**, have value **null**, or be affected by privacy policies, request types, redirects, or browsers.
2. Any non-browser client can craft HTTP requests and **set identical header strings itself**. They are not identity credentials.

### 4.1. Origin: Exact Comparison of Scheme, Host, and Port

The Origin header in CORS and certain other requests may be:

~~~http
Origin: https://app.example.com
~~~

Origin contains **scheme, host, port** per origin rules; it does not contain path, query, or fragment.

Do not use substring logic:

~~~text
If Origin contains "example.com" → allow
~~~

Because **https://example.com.attacker.test** also contains the string example.com. Instead, when checking trusted origins, compare the **exact origin value** against an allowlist such as:

~~~text
https://app.example.com
https://admin.example.com
~~~

If multiple environments are needed, list exact origins via configuration. Avoid reflecting any Origin indiscriminately and returning **Access-Control-Allow-Credentials: true**.

Some requests may have **Origin: null** due to opaque origins, such as sandboxed documents or special contexts; never treat null as an "internal origin" or a trusted domain. Some legitimate requests also lack Origin; policies must handle each endpoint/method appropriately.

### 4.2. Referer: May Contain Source URL, Yet Not Guaranteed Present

The **Referer** header (historically spelled Referer in HTTP) can indicate the source URL:

~~~http
Referer: https://app.example.com/dashboard
~~~

Unlike Origin, Referer can include a path depending on browser referrer policy and context. Browsers may strip it down to origin or omit Referer altogether, e.g., due to privacy policies, noreferrer links, downgrades from secure to insecure connections, or other cases.

In JavaScript, you cannot arbitrarily set the Referer request header via the headers object. Fetch provides **referrer** and **referrerPolicy** options within constraints, yet that does not mean a page can spoof an arbitrary cross-origin URL.

If using Referer as a supplementary anti-CSRF signal, handle **missing headers**, normalize values, and never rely on substring matching.

### 4.3. Sec-Fetch-Site

Modern browsers typically send **Sec-Fetch-Site** with values:

| Value | Typical meaning |
| --- | --- |
| **same-origin** | Request initiated from a context with the same origin as the target. |
| **same-site** | Different origin, yet same site as the target (as determined by browser). |
| **cross-site** | Source and target belong to different sites. |
| **none** | No regular initiating site, such as certain user-initiated direct navigations. |

Example frontend **https://app.example.com** calling API **https://api.example.com**:

~~~http
GET /api/me HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Sec-Fetch-Site: same-site
Sec-Fetch-Mode: cors
Sec-Fetch-Dest: empty
~~~

This is a **same-site yet cross-origin** request, because app and api have different hosts. **Sec-Fetch-Site: same-site does not prove a request is trustworthy**, since a same-site subdomain may be compromised or operated by an untrusted party.

### 4.4. Sec-Fetch-Mode, Dest, and User

| Header | Examples | Supporting purpose |
| --- | --- | --- |
| **Sec-Fetch-Mode** | cors, no-cors, navigate, same-origin | Indicates how the browser initiated the request. |
| **Sec-Fetch-Dest** | empty, document, image, script, iframe | States the resource type targeted by the request. |
| **Sec-Fetch-User** | ?1 | Appears in some user-activated navigations, not every request. |

A document navigation request differs from an API fetch request:

~~~http
GET /account HTTP/1.1
Host: app.example.com
Sec-Fetch-Mode: navigate
Sec-Fetch-Dest: document
Sec-Fetch-Site: none
Sec-Fetch-User: ?1
~~~

This is a **plausible example**, not a guarantee that every browser sends all headers identically. Sec-Fetch-User is not proof that a user consented to a transaction; it merely helps describe one kind of request initiation context.

### 4.5. Using Fetch Metadata as a Supplementary Layer

An application can apply a **Fetch Metadata resource isolation policy** to reject certain unsupported **cross-site** requests, such as write requests from external websites. However, keep in mind:

- Do not blindly reject all cross-site requests: navigations from emails, payments, federated login, or public resources may be valid.
- Do not let all same-site requests pass as unconditionally trusted: a same-site subdomain may be untrusted.
- Headers may be absent on some clients/browsers, and can be forged by non-browser clients.
- **Authentication, authorization, and CSRF tokens** remain mandatory under the session/credential model.

A sound policy clearly defines which endpoints need protection, legitimate exceptions, and fallback handling when Fetch Metadata headers are absent.

## 5. Cookie, Set-Cookie, and What JavaScript Can See

Cookies are the most important example of **browser-managed information**. An API may send:

~~~http
HTTP/1.1 200 OK
Set-Cookie: __Host-session=opaque-session-id; Secure; HttpOnly; Path=/; SameSite=Lax
~~~

The browser decides whether to store the cookie per policy and automatically selects eligible cookies for subsequent requests:

~~~http
GET /api/me HTTP/1.1
Host: api.example.com
Cookie: __Host-session=opaque-session-id
~~~

JavaScript does not need to read or insert the session ID for the browser to send cookies. In fact, using **HttpOnly** is specifically how normal scripts are blocked from reading the session ID directly via document.cookie.

### 5.1. Cookie and Set-Cookie Have Two Different Directions

| Header / API | Direction of use | What can JavaScript see or manipulate? |
| --- | --- | --- |
| **Set-Cookie** response header | Server instructs browser to store/update cookie | Filtered out of response headers JavaScript reads via fetch Response.headers; browser can still process it per policy. |
| **Cookie** request header | Browser sends matching cookie name=value pairs to server | JavaScript cannot assign the Cookie header via the Fetch API. |
| **document.cookie** | JavaScript API managing a subset of origin/document cookies | Can read/write non-HttpOnly cookies within policy scope; cannot see HttpOnly cookies. |
| **HttpOnly** | Server Set-Cookie attribute | JavaScript cannot bypass HttpOnly to read session cookies. |
| **credentials: include** | Fetch API option | Lets browser consider sending cross-origin credentials; does not bypass cookie policies. |

Example:

~~~javascript
const response = await fetch("https://api.example.com/api/login", {
  method: "POST",
  credentials: "include",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ username: "demo", password: "example-only" })
});

// Do not use response.headers.get("set-cookie") to extract the session ID.
console.log(response.headers.get("set-cookie")); // Usually null
~~~

This snippet illustrates the header-reading API, **not a complete login flow**: in session-based systems, a login POST may require a CSRF token depending on configuration, and cross-origin responses need appropriate CORS for JavaScript to read them. Session IDs should be protected with HttpOnly cookies rather than returned unnecessarily to frontend scripts.

### 5.2. Cookie Eligibility Depends on Multiple Factors

Key attributes and conditions:

- **Domain or host-only:** determines which hosts may receive the cookie.
- **Path:** determines path scope.
- **Secure:** requires a channel the browser considers secure under cookie rules, typically HTTPS.
- **SameSite:** restricts sending cookies in cross-site contexts; Strict, Lax, and None carry different semantics.
- **Max-Age/Expires:** determines cookie lifetime.
- **Cookie partitioning and third-party policy:** can further restrict cookies in embedded resources.
- **Fetch/XHR credentials mode:** determines whether requests from JavaScript APIs may use cross-origin credentials.

**HttpOnly does not prevent the browser from sending cookies.** HttpOnly cookies still participate in matching requests and can still be abused in CSRF if the server lacks proper defenses.

A cookie belonging to **api.example.com** can be sent to the API when a frontend at **app.example.com** makes a request with credentials: include, because cookies are selected by **target host** and context. That does not grant JavaScript at app.example.com permission to read api.example.com's HttpOnly cookie.

### 5.3. JavaScript Can Write Some Cookies, Yet Does Not Replace Browser Management

On a matching origin, JavaScript can create a non-HttpOnly cookie:

~~~javascript
document.cookie = "theme=dark; Path=/; Secure; SameSite=Lax";
~~~

The browser still checks cookie scope, Secure, SameSite, and other constraints. JavaScript cannot create **HttpOnly** cookies via document.cookie. Browsers do not allow scripts from one origin to arbitrarily set cookies for unrelated domains.

Never use a JavaScript-set cookie as proof of identity. Client-side cookie values are input that must be verified, not browser-granted authority.

### 5.4. Credentialed CORS Rejects Wildcard Allow-Origin

For cross-origin fetch with cookies:

~~~javascript
await fetch("https://api.example.com/api/me", {
  credentials: "include"
});
~~~

The API typically must return:

~~~http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

Do not use:

~~~http
Access-Control-Allow-Origin: *
Access-Control-Allow-Credentials: true
~~~

in a CORS response intended to be read with credentials. Browsers reject wildcard Allow-Origin in that context. Conversely, **CORS does not force cookies to be sent**; it governs response read permission and preflight, while cookie policies govern credentials.

### 5.5. Exposed Response Headers Also Have Limits

With cross-origin APIs, JavaScript cannot necessarily read every response header even when the response is allowed by CORS. The server can use **Access-Control-Expose-Headers** for application response headers it wants to expose, e.g. X-Request-Id:

~~~http
HTTP/1.1 200 OK
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Expose-Headers: X-Request-Id
X-Request-Id: backend-trace-42
~~~

Frontend can read X-Request-Id when CORS and expose policies align:

~~~javascript
const response = await fetch("https://api.example.com/api/me");
console.log(response.headers.get("x-request-id"));
~~~

**Set-Cookie is a forbidden response-header name for frontend exposure**; never use Access-Control-Expose-Headers expecting scripts to read Set-Cookie values. Do not confuse **request headers forbidden for JavaScript to set** with **response headers forbidden for JavaScript to read**.

## 6. Preflight: JavaScript-Supplied Headers Are Queried Before Sending

A cross-origin request may need an **OPTIONS preflight** if it has a method or header outside the CORS safelist. Example:

~~~javascript
await fetch("https://api.example.com/api/orders", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-TOKEN": csrfToken,
    "X-Client-Request-Id": "req-42"
  },
  body: JSON.stringify({ productId: 42 })
});
~~~

Here csrfToken must be validly issued by the application. **Content-Type application/json** and custom headers cause a normal CORS request to require a preflight.

The browser constructs:

~~~http
OPTIONS /api/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-csrf-token,x-client-request-id
~~~

Note: the browser sends the **names** of intended headers, **not the CSRF token value**, not the POST JSON body, and normally **no session cookies** on preflight.

The API may return:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Methods: GET, POST
Access-Control-Allow-Headers: Content-Type, X-CSRF-TOKEN, X-Client-Request-Id
Access-Control-Allow-Credentials: true
Access-Control-Max-Age: 600
Vary: Origin
~~~

Only after a valid preflight does the browser send the actual POST. **The POST must still be checked by Spring Security for CSRF token, authentication, and authorization**. The actual POST response also needs valid CORS headers for JavaScript to read the result.

### 6.1. Safelisted Request Headers

Common CORS-safelisted request headers are **Accept**, **Accept-Language**, **Content-Language**, **Content-Type** with restricted MIME type essences, and **Range** with valid syntax. A safelisted name alone is not enough: **values and additional conditions** must also comply.

CORS-safelisted methods generally include **GET, HEAD, and POST**. POST with request Content-Type **application/json** typically preflights, whereas POST carrying forms as **application/x-www-form-urlencoded**, **multipart/form-data**, or **text/plain** may skip preflight if no other factor triggers it.

**Not needing a preflight does not mean safe against CSRF.** A form POST can reach the server without the external website needing to read the response. CSRF defense must never depend on whether the browser sends OPTIONS.

### 6.2. Do Not Put Access-Control-Allow-Origin in Requests to "Fix CORS"

Wrong frontend example:

~~~javascript
await fetch("https://api.example.com/api/me", {
  headers: {
    "Access-Control-Allow-Origin": "*"
  }
});
~~~

**Access-Control-Allow-Origin takes effect in the server's response**, not as a self-declared client permission. Adding that header in JavaScript can even trigger an unnecessary preflight; it will not make the browser bypass CORS.

The right approach: an authorized server or proxy configures CORS responses and restricts origins, methods, and headers per the API contract.

### 6.3. Authorization and Token Sending

JavaScript can actively attach Bearer:

~~~javascript
await fetch("https://api.example.com/api/me", {
  headers: {
    Authorization: "Bearer " + accessToken
  }
});
~~~

The Authorization header **is not on the CORS safelist**, so a cross-origin GET may still require a preflight:

~~~http
OPTIONS /api/me HTTP/1.1
Origin: https://app.example.com
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization
~~~

The server permitting the Authorization header via CORS **does not validate the token**. The token must be validated on the actual request, checking expiration, signature where applicable, scope, and access permissions.

## 7. Reverse Proxy Trust Boundaries and Forwarded Headers

In production systems, Spring Boot may run behind a CDN, reverse proxy, load balancer, or API gateway:

~~~text
Browser → HTTPS reverse proxy → Internal HTTP → Spring Boot
           (public host)          (backend)
~~~

Headers such as:

~~~http
Forwarded: for=198.51.100.10;proto=https;host=app.example.com
X-Forwarded-For: 198.51.100.10
X-Forwarded-Proto: https
X-Forwarded-Host: app.example.com
~~~

can be added by a trusted proxy layer so the backend knows the external host, scheme, and client IP. However, if a proxy simply **passes through** client-sent X-Forwarded-* headers without sanitizing them, the backend can receive spoofed values.

**Never trust Forwarded/X-Forwarded-* by default merely because the header name says Forwarded.**

### 7.1. Trust Boundaries Must Be Configured in Infrastructure

Principles:

1. Clearly define **which proxies are trusted** and which connections can reach the backend directly.
2. Configure the proxy to **strip/overwrite** forwarded headers supplied by untrusted external clients, then set accurate information.
3. Enable forwarded header handling in Spring Boot only when a **proper proxy chain and trust policy** exist.
4. Restrict valid public hosts to prevent Host header poisoning, open/wrong-host redirects, or malicious callback URL generation.
5. Verify redirect responses, Secure cookies, and absolute URLs when terminating HTTPS at a proxy.

A related Spring Boot setting is:

~~~yaml
server:
  forward-headers-strategy: framework
~~~

**This is not a "trust all proxies safely" toggle.** It must be used alongside backend network isolation and infrastructure header sanitization. Specific configuration details depend on servlet container, WebFlux, proxy, and environment.

### 7.2. Do Not Read Client IP Arbitrarily from X-Forwarded-For

Do not write logic like:

~~~java
// Unsafe when the header can be supplied by any client.
String userIp = request.getHeader("X-Forwarded-For");
if ("trusted-ip".equals(userIp)) {
    // Grant sensitive privileges.
}
~~~

X-Forwarded-For can be sent by an external client or contain multiple addresses across proxies. Any IP check must rely on a trusted proxy chain, proper address parsing, and supplementary policy; **never replace authentication/authorization with a self-declared request header**.

Likewise, headers like X-User-Id or X-Authenticated-User should be treated as identity proof only when part of an **explicitly protected gateway authentication architecture** that strips spoofed client headers, authenticates the proxy-to-backend connection, and blocks direct backend access. Otherwise, they are just client data.

## 8. Spring Security Servlet: CORS, CSRF, and Untrusted Headers

Example servlet API using cookies/sessions and accessed cross-origin by a frontend at **https://app.example.com**. The configuration below targets Spring Security 6.x.

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.CorsConfigurationSource;
import org.springframework.web.cors.UrlBasedCorsConfigurationSource;

@Configuration
class ServletSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .cors(Customizer.withDefaults())
                .authorizeHttpRequests(auth ->
                        auth.anyRequest().authenticated())
                // Keep default CSRF protection for session-based apps.
                .build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST"));
        cors.setAllowedHeaders(List.of(
                "Content-Type", "Authorization",
                "X-CSRF-TOKEN", "X-Client-Request-Id"));
        cors.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

This configuration:

- Restricts CORS to the exact origin; does not blindly trust any subdomain containing example.com.
- Permits application headers matching the API; allowing a header does not mean the server trusts its value.
- Lets CORS run before unauthenticated preflights are rejected by authentication checks.
- Keeps default CSRF protection for state-changing methods within scope.
- Never grants resource permissions based solely on Origin, User-Agent, X-Client-Request-Id, or Sec-Fetch-Site.

This is a CORS policy example; it does not include full login mechanisms, per-business authorization, or a CSRF token endpoint. For cookie/session SPAs, design a real flow to issue and send CSRF tokens.

### 8.1. Reading Headers in Servlet Is Just Receiving Data

An illustrative controller observing request headers:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
class RequestContextController {

    record RequestInfo(String origin, String fetchSite, String clientId) {}

    @GetMapping("/api/diagnostics/request")
    RequestInfo inspect(HttpServletRequest request) {
        return new RequestInfo(
                request.getHeader("Origin"),
                request.getHeader("Sec-Fetch-Site"),
                request.getHeader("X-Client-Request-Id"));
    }
}
~~~

Use an endpoint like this **only in protected and properly authorized diagnostic environments**, never exposed publicly in production to leak unnecessary request details. Even if getHeader returns Sec-Fetch-Site: same-origin, it is merely an HTTP string on the server, not an authenticated principal.

To identify the user, obtain the **Authentication/Principal verified by Spring Security**, then check authorization. Never use request.getHeader("X-User-Id") in place of real identity.

### 8.2. Do Not Disable CSRF Just Because the Frontend Uses a Custom Header

An SPA may send X-CSRF-TOKEN on POST and cause the browser to preflight. Still, Spring Security must verify the token via an appropriate CSRF repository/handler.

CORS preflight may pass while POST still gets 403 due to a wrong token. That is the intended result, not proof that CORS is broken. Never fix it by disabling CSRF across all of /api/** when the API still relies on cookies/sessions.

## 9. Spring Security Reactive/WebFlux: Same Trust Boundaries

In WebFlux, use **ServerHttpSecurity** and the CORS classes in the **org.springframework.web.cors.reactive** package.

~~~java
import java.util.List;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.web.cors.CorsConfiguration;
import org.springframework.web.cors.reactive.CorsConfigurationSource;
import org.springframework.web.cors.reactive.UrlBasedCorsConfigurationSource;

@Configuration
@EnableWebFluxSecurity
class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        return http
                .cors(cors -> cors.configurationSource(corsConfigurationSource()))
                .authorizeExchange(auth ->
                        auth.anyExchange().authenticated())
                // Keep default CSRF for WebSession/cookies.
                .build();
    }

    @Bean
    CorsConfigurationSource corsConfigurationSource() {
        CorsConfiguration cors = new CorsConfiguration();
        cors.setAllowedOrigins(List.of("https://app.example.com"));
        cors.setAllowedMethods(List.of("GET", "POST"));
        cors.setAllowedHeaders(List.of(
                "Content-Type", "Authorization",
                "X-CSRF-TOKEN", "X-Client-Request-Id"));
        cors.setAllowCredentials(true);

        UrlBasedCorsConfigurationSource source =
                new UrlBasedCorsConfigurationSource();
        source.registerCorsConfiguration("/api/**", cors);
        return source;
    }
}
~~~

On the WebFlux side, request headers can be read via **ServerWebExchange**:

~~~java
import org.springframework.web.server.ServerWebExchange;

String origin = exchange.getRequest()
        .getHeaders().getFirst("Origin");
String fetchSite = exchange.getRequest()
        .getHeaders().getFirst("Sec-Fetch-Site");
String clientId = exchange.getRequest()
        .getHeaders().getFirst("X-Client-Request-Id");
~~~

The second snippet only illustrates reading inside a handler/filter where **exchange** is already in scope; it is not a complete method. The values above **do not grant permissions**. In reactive code, identity and permissions must come from **ReactiveSecurityContext/Principal** properly authenticated by Spring Security.

**Do not mix** Servlet and WebFlux CorsConfigurationSource classes. The two configurations belong to **two separate stacks**; pick the one matching your actual application.

## 10. Testing: What Does the Browser Set vs. What Can JavaScript Set?

### 10.1. Inspecting Browser Behavior with DevTools

With a test page at **https://app.example.com** and API at **https://api.example.com**, open **DevTools → Network** and run:

~~~javascript
const response = await fetch("https://api.example.com/api/me", {
  credentials: "include",
  headers: {
    Accept: "application/json",
    "X-Client-Request-Id": "browser-probe-42"
  }
});

console.log(response.status);
~~~

Observe:

1. Does the browser automatically add **Origin** and **Sec-Fetch-Site/Mode/Dest**?
2. Is there an OPTIONS preflight because **X-Client-Request-Id** is a non-safelisted custom header?
3. Does OPTIONS carry **Access-Control-Request-Headers: x-client-request-id**?
4. Does the actual GET carry Cookie? If not, inspect credentials and cookie policy.
5. Does the actual response have matching Allow-Origin/Allow-Credentials?
6. Does X-Client-Request-Id appear properly, and does the server enforce **length/character limits** when logging it?

Example **not to rely on**:

~~~javascript
await fetch("https://api.example.com/api/me", {
  headers: {
    Cookie: "session=fake",
    Origin: "https://app.example.com",
    "Sec-Fetch-Site": "same-origin"
  }
});
~~~

In a browser, those headers cannot be arbitrarily set by script. Never use the client Console as the sole source of truth: **actual Network requests** reveal what the browser really sent.

### 10.2. Testing with curl to See the Server Trust Boundary

In a **test environment you control**, a non-browser client can manually set:

~~~bash
curl -i "https://api.example.com/api/diagnostics/request" \
  -H "Origin: https://app.example.com" \
  -H "Sec-Fetch-Site: same-origin" \
  -H "X-Client-Request-Id: fake-client-id"
~~~

This proves header strings **are not unforgeable evidence on the server**. APIs must still enforce authentication/authorization even when Origin or Sec-Fetch-Site looks legitimate.

If the endpoint is protected, curl without credentials can receive 401/403 without needing to disable security to observe it. Use a dedicated test endpoint or properly access-controlled logs. Never test against third-party systems without authorization.

### 10.3. Checking OPTIONS Preflight

~~~bash
curl -i -X OPTIONS "https://api.example.com/api/orders" \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: content-type,x-csrf-token"
~~~

Verify in the output:

- HTTP status of OPTIONS.
- Whether Access-Control-Allow-Origin matches the **exact specific origin**.
- Whether Allow-Methods includes POST.
- Whether Allow-Headers permits Content-Type and X-CSRF-TOKEN.
- Whether the response permits credentials if the API actually uses cookies/sessions.

Also test with a **disallowed Origin** in your test environment to verify the API does not reflect arbitrary origins. **curl does not enforce SOP or CORS like a browser**, so follow up with DevTools testing.

### 10.4. Testing Absent or Null Origin

Not every request has Origin; some may carry **Origin: null**. Design tests for:

~~~text
Origin: https://app.example.com  → allowed origin for valid integration
Origin: https://evil.test        → disallowed origin
Origin: null                     → opaque/null source, do not trust by default
No Origin                        → apply endpoint-specific fallback policy
~~~

If the server validates Origin for CSRF defense, clearly specify when missing headers are acceptable and what extra checks are required. Never assume a request without Origin "must be from a safe browser", nor assume every valid client sends Origin.

## 11. Diagnostic Matrix

| Symptom | Possible cause | Investigation approach |
| --- | --- | --- |
| JavaScript tries to add Cookie, yet Network lacks that value. | Cookie is a forbidden request header. | Use cookie jar/credentials; check Domain/Path/SameSite/Secure. |
| JavaScript sets fake Sec-Fetch-Site, yet browser sends another value. | Sec- prefix is browser-managed. | Inspect real request context; do not try to override. |
| Cross-origin GET with X-Client-Request-Id triggers OPTIONS. | Custom header is not on the CORS safelist. | Permit header via CORS if needed and handle preflight. |
| OPTIONS returns 401/403. | CORS not handled before auth, or Origin/method/header rejected. | Check security filter chain, gateway, and CORS policy. |
| OPTIONS passes, POST returns 403. | Invalid CSRF token or authorization. | Inspect actual POST, token, and permissions, not just CORS. |
| POST ran on server, yet frontend reports CORS. | Actual response missing Allow-Origin/Allow-Credentials. | Inspect actual response; avoid retries that duplicate side effects. |
| Response has Set-Cookie, yet response.headers.get sees nothing. | Set-Cookie is filtered from response-header reading APIs. | Inspect cookies in DevTools Storage/Network rather than reading header from JS. |
| Fetch credentials: include, yet cookie not sent. | Cookie ineligible or blocked by browser. | Check host, Domain/Path/Secure/SameSite, site context, and browser policy. |
| Backend sees fake X-Forwarded-Proto causing wrong redirects. | Proxy failed to strip headers, or backend trusts untrusted source. | Check trusted proxies, forwarded-header strategy, and direct access. |
| Using X-Tenant-Id to access another user's resources. | Server treats client-declared header as authorization. | Authenticate principal and authorize tenant/resource access. |
| User-Agent looks like a trusted browser, yet API called from backend script. | User-Agent is trivial to spoof from HTTP clients. | Never authorize based on User-Agent; enforce auth and endpoint protection. |
| Browser errors before request due to CSP connect-src. | CSP blocks destination before/at fetch stage. | Inspect CSP and Console; do not tweak CORS when CSP is the cause. |

## 12. Scenario Exercises

### Scenario A — Adding Cookie via fetch

An SPA tries to pass Cookie: session=abc in fetch headers. Can you rely on this to send session cookies?

**Answer:** No. Cookie is a forbidden request header for JavaScript in browsers. The browser decides which stored cookies to send based on URL, credentials mode, and cookie policies.

### Scenario B — Spoofing Origin

Code at **https://attacker.test** tries to pass Origin: https://app.example.com in a fetch request. Does that change the Origin computed by the browser?

**Answer:** Not via direct header assignment in the browser's Fetch API. However, non-browser clients can set the Origin header themselves, so the server must still authenticate users independently.

### Scenario C — Sec-Fetch-Site Is same-site

An API sees Sec-Fetch-Site: same-site coming from an untrusted subdomain. Can CSRF token validation be skipped?

**Answer:** No. Same-site differs from same-origin and does not prove a subdomain is trustworthy. With session cookies and state-changing actions, proper CSRF protection is still required.

### Scenario D — GET with Authorization

An SPA calls a cross-origin GET API and explicitly adds Authorization: Bearer token. Can the browser send OPTIONS even though the method is GET?

**Answer:** Yes. Authorization is not on the CORS safelist; preflight asks the server whether that header is permitted. The server must still validate the token on the actual GET request.

### Scenario E — X-Tenant-Id Sent by Frontend

A client manually sets X-Tenant-Id: tenant-admin. The backend relies solely on that header to fetch that tenant's data. Is this safe?

**Answer:** No. Headers are client-supplied data. The backend must verify the requested tenant against the authenticated identity and the user's permissions.

### Scenario F — Empty Referer

A valid request lacks Referer due to referrer policy or browser context. Can missing Referer be treated as proof of authentication failure?

**Answer:** You cannot conclude that from Referer alone. The policy must define clear endpoint-specific fallback handling, optionally combining Origin and CSRF tokens; authentication remains independent.

### Scenario G — Null Origin

A request carries Origin: null from an opaque-origin document. Should the server automatically treat this as a trusted internal origin?

**Answer:** No. null does not represent an authenticated internal domain. Unless the application has an assessed special requirement, never put null in a credentialed allowlist.

### Scenario H — Set-Cookie Unreadable in JavaScript

The browser stores a cookie from the response, yet response.headers.get("set-cookie") returns null. Did the server fail to send Set-Cookie?

**Answer:** Not necessarily. Set-Cookie is a forbidden response-header name for browser response-header reading APIs. Inspect Network and Storage; whether the cookie is saved also depends on browser policy.

### Scenario I — Spoofed X-Forwarded-For

An API reads the IP from X-Forwarded-For on every direct request and grants admin access if the IP is in an allowlist. What is the problem?

**Answer:** Clients can set X-Forwarded-For themselves. Trust forwarded data only from verified/restricted proxies that sanitize headers, and never replace admin authorization with client-supplied headers.

### Scenario J — Preflight Passes, Yet CSRF Token Is Wrong

OPTIONS returns 204 with valid Allow-Origin and Allow-Headers; POST includes X-CSRF-TOKEN with a wrong value. Should POST be allowed to run to "comply with CORS"?

**Answer:** No. CORS only permits a category of cross-origin request. The CSRF token must be validated on the actual POST; invalid values must be rejected.

### Scenario K — Allow-Origin in Request

A frontend adds Access-Control-Allow-Origin: * to its own request to fix a CORS error. Does that work?

**Answer:** No. The browser evaluates read permission from **Access-Control-Allow-Origin in the server's response**. Attaching that header to a request will not alter policy.

### Scenario L — Log-Injecting Header

A client sets X-Client-Request-Id to a long value containing control characters or fake log lines. What happens if the backend logs that value verbatim?

**Answer:** It can cause noise or log injection depending on the logging system. Enforce length and character validation and use escaping/structured logging; never trust custom headers merely because they came from a CORS-allowed frontend.

## 13. Takeaways

- **Browsers manage certain request headers** such as Cookie, Host, Origin, Content-Length, and Sec-Fetch-*. Page JavaScript cannot arbitrarily overwrite them via fetch/XHR.
- **JavaScript can set many other request headers** such as Accept, Content-Type, Authorization, X-CSRF-TOKEN, and custom X-*; these values remain untrusted input on the server.
- **Browser-managed headers are not proof of authentication on the server**: non-browser HTTP clients or untrusted proxies can forge Origin, User-Agent, Sec-Fetch-Site, and X-Forwarded-* strings.
- **Referer can be missing or truncated**; **Origin can be absent or null**; **Sec-Fetch-*** describes request context in supporting browsers, not authorization to act.
- **Cookies can be sent automatically by the browser**, even when HttpOnly blocks JavaScript from reading them. CORS does not replace SameSite or CSRF tokens.
- **Set-Cookie is a response header the browser can process yet JavaScript cannot read directly via Fetch Response.headers**; Access-Control-Expose-Headers does not make Set-Cookie readable.
- **CORS preflight** requests permission for methods/headers before the actual request; preflight success does not mean the token is valid, the user is authorized, or the frontend will definitely be allowed to read the actual response.
- In **Spring Security Servlet and Reactive**, configure CORS accurately, keep CSRF when using sessions/cookies, obtain identity from SecurityContext/Principal, and enforce server-side authorization.
- **Trust Forwarded/X-Forwarded-* only** after establishing a trusted proxy chain and sanitizing client headers, especially for HTTPS, redirects, Host, and client IP.
