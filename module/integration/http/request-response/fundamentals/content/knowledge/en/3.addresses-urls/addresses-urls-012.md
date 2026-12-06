# Distinguishing External-Facing URLs from Internal Server Addresses

A user opens a browser and visits:

~~~text
https://api.example.com/v1/orders/42
~~~

Yet in your Java application logs, you see the request handled at:

~~~text
http://orders-service:8080/orders/42
~~~

Do these two addresses contradict each other? **Not necessarily.** The user sends a request to a **public/external URL**; a reverse proxy or API gateway can forward the request to an **internal upstream address**, while also changing scheme, port, hostname, or path. External HTTP clients do not need to know internal service names, internal ports, or backend deployment topology.

Conversely, if the application itself generates a redirect:

~~~http
HTTP/1.1 302 Found
Location: http://orders-service:8080/login
~~~

that is usually a bug: external browsers may not resolve or reach **orders-service**, and internal addresses accidentally leak outside. This is why distinguishing the **address users see** from the **address the application actually receives connections on** is foundational knowledge when deploying HTTP.

This lesson sits in the **Addresses and URLs** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module: understanding the request-response journey through URL, method, status, headers, body, protocols, and connections, and applying it when analyzing redirects, caches, content negotiation, routing, and transport errors.

**After this lesson, you will be able to:**

- Distinguish **external URL**, **public origin**, **upstream address**, **service discovery name**, IP address, and internal server port.
- Trace a request from DNS, TCP/TLS, load balancer, reverse proxy/API gateway to a Java application and back.
- Explain the roles of **Host**, **:authority**, **Forwarded**, **X-Forwarded-Proto**, **X-Forwarded-Host**, **X-Forwarded-Port**, and **X-Forwarded-Prefix**.
- Understand why TLS can terminate at a proxy and the backend receive plain HTTP even though the browser uses HTTPS.
- Analyze bugs where internal URLs leak in **Location**, absolute links, cookies, and path-prefix routing.
- Configure Java/Spring properly and verify trust boundaries for forwarded headers.
- Diagnose **404** errors, redirect loops, mixed content, CORS, cookies, caching, and wrong scheme/port/hostname issues.

## 1. Two addresses, two different roles

Consider an ordering system with a public domain and a backend running inside a service network:

| Concept | Example | Who normally uses it? |
|---|---|---|
| **External/public URL** | **https://api.example.com/v1/orders/42** | Browsers, mobile apps, API integrators |
| **External origin** | **(https, api.example.com, 443)** | Browsers enforcing same-origin/CORS; HTTP clients opening connections |
| **Reverse proxy/gateway public listener** | **api.example.com:443** | Incoming connections from the Internet |
| **Internal upstream URL** | **http://orders-service:8080/orders/42** | Reverse proxy/gateway calling the backend |
| **Internal service name** | **orders-service** | DNS/service discovery in private network |
| **Backend socket** | **10.20.4.17:8080** | Network connection after name resolution or load balancing |

Examples **orders-service**, **10.20.4.17**, and addresses under **example.com** are illustrative only. Actual backend addresses depend on Docker, Kubernetes, VM, or bare-metal infrastructure.

The **external URL** is the interface an API publishes to users or clients. It can remain stable long-term even when the backend changes servers, changes IPs, scales across replicas, upgrades versions, or migrates data centers.

The **internal upstream address** is where the proxy connects to obtain a response. It may use an internal-only DNS name, private IP, port 8080, or a path not identical to the public path.

### Do not confuse terms

- **URL** includes scheme, authority, path, and other URI components; it is not just an IP and port.
- **Hostname** is a name like **api.example.com** or **orders-service**; not the IP address itself.
- **DNS resolution** translates a name into needed addressing info; it knows nothing about **/v1/orders/42**.
- **Origin** of an HTTP(S) URL is based on scheme, host, and effective port; **path and query are not in the origin**.
- **Server address** can refer to an actual connection socket or a configured service discovery address. Clarify which layer is being discussed.

**A URL with an internal hostname is not always a wrong URL.** It is valid for server-to-server communication inside a network where that name resolves and is reachable. The problem is **using it in the wrong scope**, such as sending internal links to Internet clients.

## 2. Diagram of a request through a reverse proxy

Suppose the architecture is:

~~~text
Browser / Mobile client
    |
    | 1. https://api.example.com/v1/orders/42
    |    (DNS -> public address of gateway)
    |    TCP 443 + TLS
    v
Public load balancer / API gateway
    |
    | 2. Route: /v1/orders/* -> orders-service
    |    May strip /v1 prefix before forwarding
    |    http://orders-service:8080/orders/42
    v
Reverse proxy / internal service discovery
    |
    | 3. Connects to backend container/pod, e.g., 10.20.4.17:8080
    v
Java Orders API
    |
    | 4. HTTP response: status, headers, body
    v
Gateway -> TLS -> Browser / Mobile client
~~~

In this architecture there are **at least two connection hops**:

1. **Client → gateway:** public URL uses HTTPS, name **api.example.com**, effective port 443.
2. **Gateway → backend:** internal connection to **orders-service:8080**, using HTTP in the example.

The backend may expose no port directly to the Internet. It only needs to return a response to the proxy; the proxy relays the response back to the client on the external connection.

### What can change at the proxy

| Component | Public side | Illustrative upstream side |
|---|---|---|
| Scheme | **https** | **http** |
| Connection host | **api.example.com** | **orders-service** |
| Port | **443** | **8080** |
| Request path | **/v1/orders/42** | **/orders/42** |
| Host header | **api.example.com** | May be preserved or rewritten |
| TLS | Yes | Possibly none, or separate TLS |
| HTTP version | May be HTTP/2 or HTTP/3 | May be HTTP/1.1 |

**Not every proxy must change all components.** One proxy preserves path and Host; another rewrites paths or changes Host for backend virtual hosting. Translating external HTTP/2 to internal HTTP/1.1 does not change the request's method or meaning on its own.

## 3. Actual sequence: DNS, connection, HTTP request, and response

To analyze accurately, trace each step.

### Step 1 — Client parses the public URL

~~~text
https://api.example.com/v1/orders/42?include=items#summary
~~~

The client extracts:

~~~text
Scheme:       https
Host:         api.example.com
Port:         443 (when port is omitted)
Path:         /v1/orders/42
Query:        include=items
Fragment:     summary
~~~

Fragment **#summary** is handled by the client and **is not placed in the HTTP request target**. Path and query remain essential because they specify the target URI the client requests.

### Step 2 — DNS points to the public entry point

The client resolves **api.example.com** to connect to the load balancer/gateway endpoint. DNS may return IP addresses or an alias chain depending on configuration.

**DNS knows only the hostname, not HTTP routes.** DNS does not decide whether **/v1/orders/42** goes to the orders service or another service. Path classification is usually performed by the gateway or HTTP handler after receiving the request.

### Step 3 — Establishing connection and TLS

For HTTPS, the client sets up an appropriate connection and performs the TLS handshake. In deployments using a reverse proxy, TLS may be **terminated** at the gateway: the gateway presents a matching certificate for the public hostname, decrypts the outer HTTP leg, and creates a new request or forwards the request over the internal leg.

If the backend receives only HTTP from the gateway, that **does not mean the browser used HTTP**. It means the hops have different schemes and TLS states.

**Security note:** An internal HTTP hop is not encrypted by the outer connection's TLS. When threat models or infrastructure policies require it, use HTTPS/mTLS for **gateway → backend** and isolate private networks.

### Step 4 — Gateway processes the HTTP request

On the outside, an illustrative HTTP/1.1 request:

~~~http
GET /v1/orders/42?include=items HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

The gateway may route and rewrite the path to:

~~~http
GET /orders/42?include=items HTTP/1.1
Host: orders-service:8080
Accept: application/json
~~~

This is an **upstream request** under one configuration option. The Host value does **not necessarily** get rewritten like this; a proxy can keep **Host: api.example.com**. In addition, the proxy can attach metadata about the original request so the backend knows which URL the user actually visited.

### Step 5 — Backend processes and returns response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30

{"id":42,"status":"paid"}
~~~

The gateway returns the response to the client over the public HTTPS connection. The client sees the **status, headers, and body** of the HTTP response without needing to know **orders-service** or the backend IP.

This is why a request-response exchange can **look like a single API call on the client**, even when the infrastructure uses multiple connections and intermediaries.

## 4. HTTP Host, HTTP/2 :authority, and connection addresses

Separate two concepts:

- **Network connection target:** where a TCP/QUIC component connects, such as a public gateway or a backend private IP:port.
- **HTTP target authority:** hostname/port of the target URI addressed by the HTTP request.

In HTTP/1.1, an origin-form request usually has:

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example.com
~~~

In HTTP/2, the corresponding information sits in pseudo-headers:

~~~http
:method: GET
:scheme: https
:authority: api.example.com
:path: /v1/orders/42
accept: application/json
~~~

HTTP/3 uses pseudo-headers with the same HTTP semantics on hops supporting that protocol. When a proxy translates HTTP/2 to HTTP/1.1, it must convey target information and required headers according to proper translation rules, not simply copy raw pseudo-header strings.

### Host does not have to match the upstream connection hostname

A gateway can connect to **10.20.4.17:8080** while sending:

~~~http
GET /orders/42 HTTP/1.1
Host: api.example.com
~~~

This is valid if the backend is designed to accept the public authority. Conversely, a proxy may write Host as **orders-service:8080**. Thus, seeing **Host** alone in logs does not tell you which **socket IP/port the gateway connected to**.

**Do not equate the Host header with unconditionally trusted data.** Both Host and forwarded headers can be spoofed by clients if the infrastructure does not filter or validate them properly.

## 5. Forwarded headers: preserving external URL context

When an application receives internal HTTP at **orders-service:8080**, it may need to know that the client's original request used **https://api.example.com** in order to generate redirects, absolute links, email URLs, or security policies.

Proxies usually pass this information via the standard **Forwarded** header (RFC 7239) or common de facto headers prefixed with **X-Forwarded-**.

### 5.1. The Forwarded header under RFC 7239

Illustrative example:

~~~http
Forwarded: for=203.0.113.25;proto=https;host=api.example.com
~~~

Common parameters:

| Parameter | Example | Meaning |
|---|---|---|
| **for** | **203.0.113.25** | Information about the preceding hop's client per proxy |
| **proto** | **https** | Upstream-facing scheme observed by the proxy |
| **host** | **api.example.com** | Host observed by the proxy from the incoming request |
| **by** | A proxy identifier | Information about the proxy, if supplied |

The **Forwarded** header has its own syntax rules, including IPv6 address formatting, quoted strings, and multiple elements for multiple proxies. **Do not split on semicolons or commas ad-hoc** in production code; use a standards-compliant parser or infrastructure component.

### 5.2. Common X-Forwarded-* headers

~~~http
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
X-Forwarded-Port: 443
X-Forwarded-For: 203.0.113.25
X-Forwarded-Prefix: /v1
~~~

| Header | Typical effect | What to verify |
|---|---|---|
| **X-Forwarded-Proto** | Records scheme client used on the external leg | Was it actually set by a trusted proxy |
| **X-Forwarded-Host** | Records external request hostname/authority | Could it be spoofed by the client |
| **X-Forwarded-Port** | Records external port | Is it consistent with proto/host |
| **X-Forwarded-For** | Records client IP info across hops | Multi-IP lists, trusted hops policy |
| **X-Forwarded-Prefix** | Records public prefix possibly stripped by proxy | Does the framework support it and handle rewrites properly |

**X-Forwarded-*** is not a single uniform header suite implemented identically by every reverse proxy and framework. Actual behavior must be verified against **the proxy in use** and **the running application**.

### 5.3. Not every request carries these headers

If a Java application is accessed directly without going through a proxy, forwarded headers may be absent. If it sits behind multiple proxies, there may be multiple values or differing overwrite/append conventions. The backend needs a clear strategy when metadata is **absent**, **conflicting**, or **from an untrusted source**.

## 6. Trust boundaries: do not trust client-supplied Forwarded headers

The biggest risk is not missing headers, but **trusting data from a source that can be spoofed**.

For example, an external client sends:

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example.com
X-Forwarded-Proto: http
X-Forwarded-Host: attacker.example
~~~

If a gateway **forwards these headers unmodified** and the backend trusts them by default, the application might generate:

~~~http
HTTP/1.1 302 Found
Location: http://attacker.example/login
~~~

or create account-recovery links, email URLs, and security decisions using a forged hostname. This is a form of **Host header injection / forwarded header spoofing**.

### Safe configuration principles

1. **Only trust forwarded metadata from managed, explicitly identified proxies** in your topology.
2. At the public edge, **strip or overwrite** arbitrary client-sent forwarded headers, then regenerate verified metadata.
3. Define policy for **multiple proxies**: which hops are trusted, which element represents the original leg, and how duplicate/conflicting values are handled.
4. Backends should restrict direct access bypassing the gateway when authorization and logic depend on the proxy.
5. When generating sensitive URLs such as login links, password resets, or callbacks, prefer an **explicitly configured/allowlisted public base URL** over trusting arbitrary Host/X-Forwarded-Host values.
6. Validate scheme, hostname, port, and prefix after resolving trusted metadata; do not rely on raw string matching for security decisions.

**There is no universal rule that “the first IP in X-Forwarded-For is always the real client.”** It depends on the proxy chain and where trust ends; mishandling IPs can break rate limiting, auditing, or access control.

## 7. Path rewriting: public URLs and internal routes can differ

Example where a gateway exposes an endpoint:

~~~text
Public:   https://api.example.com/v1/orders/42
Upstream: http://orders-service:8080/orders/42
~~~

Here the gateway **stripped the /v1 prefix**. If the backend declares only route **/orders/{id}**, the internal request matches. Yet if the gateway forgets to strip the prefix or the backend also sets context path **/v1**, **404** or a duplicated path can occur:

~~~text
/v1/orders/42              (gateway did not strip prefix)
/v1/v1/orders/42           (prefix added twice)
/orders/42                 (gateway stripped prefix per contract)
~~~

### 7.1. Distinguishing context path and path rewrite

| Layer | Concept | Example |
|---|---|---|
| Public API contract | URL published to clients | **/v1/orders/42** |
| Reverse proxy | Routing and rewriting | Strips **/v1** and forwards to service |
| Web container | Context path (if used) | **/** or **/orders-api** |
| Framework router | Application endpoint pattern | **/orders/{orderId}** |
| Business handler | ID and business logic | **orderId = 42** |

You cannot deduce the exact public URL solely from a controller name. The public URL is the **result of the entire gateway + container + router chain**.

### 7.2. X-Forwarded-Prefix does not rewrite requests automatically

A proxy may send:

~~~http
GET /orders/42 HTTP/1.1
Host: orders-service:8080
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
X-Forwarded-Prefix: /v1
~~~

The **X-Forwarded-Prefix: /v1** header is merely metadata for components that support it. **It does not automatically turn request target /orders/42 into /v1/orders/42 in every framework**. Its concrete effect on reconstructed URLs, redirects, and links depends on application configuration.

### 7.3. One backend can have multiple public URLs

An internal service is sometimes exposed via:

~~~text
https://api.example.com/v1/orders
https://partner.example.com/orders
https://staging.example.net/api/orders
~~~

These hostnames/prefixes may point to the same backend or different environments. Thus, **there is no universal mapping from an internal URL to a single public URL** without routing context or public base URL configuration.

When designing absolute links or callback URLs, distinguish fixed public links defined by the product from links derived from the current request.

## 8. Why can redirects leak internal URLs?

After receiving a POST, an endpoint might redirect the client to another resource. If the application builds the address from its **internal socket** without knowing the public URL, it can emit:

~~~http
HTTP/1.1 303 See Other
Location: http://orders-service:8080/orders/42
~~~

Browsers on the Internet generally cannot reach **orders-service:8080**. The result can be DNS failure, connection timeout, or an insecure-URL warning.

Meanwhile, the URL the user should receive is normally:

~~~http
HTTP/1.1 303 See Other
Location: https://api.example.com/v1/orders/42
~~~

### 8.1. Location can be an absolute URI or a relative reference

HTTP allows **Location** to be a URI reference. For example:

~~~http
HTTP/1.1 303 See Other
Location: /v1/orders/42
~~~

For a public request at **https://api.example.com/v1/orders**, the client resolves **/v1/orders/42** onto the same public scheme and authority as the request.

**Relative Location can reduce host hardcoding**, yet it does not solve everything automatically:

- If the backend knows only **/orders/42** and returns **Location: /orders/42**, the browser navigates to **https://api.example.com/orders/42** — possibly missing the **/v1** prefix.
- If the backend returns **../42**, the result depends on the current base URI.
- If the application needs to redirect to another host, an absolute URI may be intentional; apply appropriate host/scheme policies.

### 8.2. Redirect loops caused by misunderstanding HTTPS

Suppose the browser already called HTTPS, yet the gateway terminates TLS and forwards plain HTTP internally. The backend has logic:

~~~text
If request.scheme != "https":
    redirect to https://...
~~~

If the backend always sees **http** and does not use trusted metadata, it may keep redirecting **even when the browser is already on HTTPS**:

~~~text
Browser: https://api.example.com/account
    -> gateway uses HTTP to backend
Backend sees HTTP -> Location: https://api.example.com/account
Browser calls HTTPS again -> gateway still uses HTTP -> ...
~~~

This is a frequent cause of **too many redirects**. Align which layer is responsible for HTTP-to-HTTPS redirection and how the backend recognizes the public scheme. **Do not fix it by blindly trusting X-Forwarded-Proto from all clients**.

### 8.3. Redirect status codes still have their own semantics

| Status | Relevant behavior |
|---|---|
| **301 Moved Permanently** | Permanent redirect; some clients historically switch POST to GET |
| **302 Found** | Temporary redirect; also has historical method-switching behavior |
| **303 See Other** | Usually directs to a result resource using GET when appropriate |
| **307 Temporary Redirect** | Temporary redirect, preserves method |
| **308 Permanent Redirect** | Permanent redirect, preserves method |

Fixing the public URL in **Location** does not make these statuses interchangeable. When debugging, inspect the **method of the follow-up request** along with related headers and body.

### 8.4. Redirecting to HTTP can cause mixed content or downgrades

If an app under HTTPS returns **Location: http://...**, clients may run into security policies or switch to an unencrypted connection on the external leg depending on context. Likewise, HTML generating links like **http://orders-service:8080/static/app.js** can be blocked by browsers because the address is unreachable or violates mixed-content policy.

What needs fixing is **public URL awareness where redirects/links are generated**, not switching clients to internal URLs.

## 9. Absolute links, pagination, and URLs inside responses

The issue does not occur only in redirects. APIs often return related links:

~~~json
{
  "id": 42,
  "links": {
    "self": "https://api.example.com/v1/orders/42",
    "items": "https://api.example.com/v1/orders/42/items"
  }
}
~~~

If code reads scheme/host/port directly from the internal request, it can generate:

~~~json
{
  "id": 42,
  "links": {
    "self": "http://orders-service:8080/orders/42"
  }
}
~~~

The JSON may still arrive with **200 OK**, yet the links inside the body have the wrong usage scope.

### Other places needing external URLs

- **Location** header when creating a new resource or redirecting.
- Hypermedia links in JSON/XML.
- **next**, **previous**, **self** links in paginated APIs.
- Download, image, CSS/JavaScript links in HTML.
- OAuth redirect URIs / callback URLs registered with identity providers.
- URLs inside account-verification or password-reset emails.
- URLs displayed in OpenAPI/Swagger or API documentation.
- Absolute links generated for webhook events.

**Not every link needs an absolute URL.** Where supported and permitted by the contract, relative references avoid hardcoding scheme/host. Still, public prefixes and base URIs must be accurate.

### Public base URL in tasks without an incoming request

A background job sending emails has no incoming HTTP request from which to read **Host** or forwarded headers. In that case, an **explicitly configured public base URL** is needed, e.g.:

~~~text
PUBLIC_API_BASE_URL=https://api.example.com/v1/
~~~

This value should be managed per environment and validated. Do not use the backend address **http://orders-service:8080/** simply because the job runs alongside that service.

### When clients send queries, pagination links must preserve data

Public request:

~~~text
https://api.example.com/v1/orders?status=paid&page=1
~~~

The next-page link might be:

~~~text
https://api.example.com/v1/orders?status=paid&page=2
~~~

Preserve hostname, scheme, prefix, filters, and encoding rules. **Do not simply swap page on the internal upstream URL** and return it directly in the response.

## 10. Cookies, Secure, Domain, and Path behind a proxy

Cookies are sent by the server via **Set-Cookie** and handled by the browser based on the **public URL**, cookie attributes, and browser rules. Internal upstream hostnames cannot be used as cookie domains for Internet browsers.

Example of an app under HTTPS:

~~~http
HTTP/1.1 200 OK
Set-Cookie: session=abc123; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: text/plain

Welcome
~~~

Meaning:

- **Secure:** the browser sends the cookie only over connections considered secure per cookie/browser rules.
- **HttpOnly:** restricts JavaScript access to the cookie via standard APIs.
- **SameSite:** controls cookie sending in certain cross-site contexts.
- **Path=/**: cookie path scope in the URL used by the browser; not a filesystem path or upstream route.
- When **Domain** is omitted, the cookie is normally **host-only**, bound to the responding public hostname.

### Wrong cookie domain

Wrong in a context where the browser uses **api.example.com**:

~~~http
Set-Cookie: session=abc123; Domain=orders-service; Path=/; Secure
~~~

The browser may reject or not apply the cookie as intended because **orders-service** is not a valid domain for the public page.

### Cookie path and prefix rewriting

If the upstream app sets cookie **Path=/orders** while the public API lives under **/v1/orders**, the browser evaluates cookie scope against the public URL. Cookie path configuration may need to account for the public prefix; some reverse proxies support rewriting cookie attributes per configured policy.

### Secure flag and TLS termination

A backend seeing internal **http** may mistakenly infer the public request is insecure and omit the **Secure** flag, or strict login logic may reject the request. Configure a trusted source of truth for the **public scheme** from a trusted proxy, or use an explicit cookie policy.

Do not use cookie behavior as proof that the gateway→backend hop is encrypted; **Secure** governs how the browser handles the cookie on the external URL per browser rules.

## 11. CORS and origin: the backend can evaluate the public origin

A browser might run a frontend at:

~~~text
https://app.example.com
~~~

and call the API:

~~~text
https://api.example.com/v1/orders
~~~

These are two different origins because the hostnames differ, even though both use HTTPS and port 443. The browser may send:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example.com
Origin: https://app.example.com
Accept: application/json
~~~

The gateway forwards this to the internal backend. **CORS is not configured by comparing the browser's Origin against http://orders-service:8080**. The backend or gateway must evaluate the **public Origin** and intended resource-sharing policy.

### Preflight and routing

For cross-origin requests needing preflight, the browser may send OPTIONS with **Origin** and **Access-Control-Request-Method/Headers**. The gateway must forward or handle the request per the right CORS policy. A bad prefix rewrite can cause preflight to return **404** or miss CORS headers even when the actual GET has a route.

### Distinguishing Origin from Host and upstream address

| Value | Example | Source/semantics |
|---|---|---|
| Request public authority | **api.example.com** | Client-facing HTTP target |
| Origin request header | **https://app.example.com** | Origin where the browser initiated the request |
| Upstream connection | **orders-service:8080** | Gateway→backend connection |
| CORS response header | **Access-Control-Allow-Origin: https://app.example.com** | Server's sharing decision per policy |

These are four distinct concepts. CORS responses can work properly even when the backend communicates over internal HTTP, provided policies and per-hop security settings are appropriate.

## 12. Caching, CDN, and differences between public URL and upstream URL

A CDN or reverse proxy cache may receive:

~~~text
https://api.example.com/v1/orders?status=paid
~~~

and query upstream:

~~~text
http://orders-service:8080/orders?status=paid
~~~

The cache must track which **public request** corresponds to which response. If the cache key uses only the upstream path and omits public hostname, scheme, query, or variant headers, non-equivalent resources can be conflated.

### Differences that can matter

| Public request | What can be affected |
|---|---|
| **api.example.com/v1/orders** | Public authority and route |
| **partner.example.com/orders** | Different hostname, possibly different data/permissions |
| **?status=paid** vs. **?status=new** | Different query, possibly different results |
| **Accept-Language: vi** vs. **en** | Response may select a different representation and need **Vary** |
| **Authorization** or session cookie | Privacy, cacheability policy, and permissions |

HTTP caches obey semantics around method, target URI, freshness, Cache-Control, and response selection. A reverse proxy can customize cache keys, yet **that configuration must never leak data across tenants or users**.

### Caching a bad redirect

If the gateway or backend returns:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: http://orders-service:8080/orders/
~~~

and the redirect is cached per applicable rules, clients may keep seeing the bad Location even after part of the config is fixed. When debugging, inspect **3xx** responses, cache headers, and caches at intermediary layers.

### Content negotiation is not replaced by internal hostnames

The gateway must forward or handle headers like **Accept** and **Accept-Language** per contract. Using **orders-service:8080** upstream does not change the client's preference for JSON or response language. When the backend returns the wrong representation, check header forwarding, **Vary**, media types, and server logic—not just the upstream URL.

## 13. Java Servlet: the request the app sees differs from the original URL

A Servlet application behind a proxy can inspect request details:

~~~java
import jakarta.servlet.http.HttpServletRequest;

public class RequestInfoExample {
    public void inspect(HttpServletRequest request) {
        System.out.println("scheme=" + request.getScheme());
        System.out.println("serverName=" + request.getServerName());
        System.out.println("serverPort=" + request.getServerPort());
        System.out.println("requestURI=" + request.getRequestURI());
        System.out.println("query=" + request.getQueryString());
        System.out.println("requestURL=" + request.getRequestURL());
        System.out.println("remoteAddr=" + request.getRemoteAddr());
    }
}
~~~

These are attributes that the **Servlet container/framework presents to the application**, not a guaranteed copy of the original public URL.

### Values can depend on configuration

With public URL:

~~~text
https://api.example.com/v1/orders/42?include=items
~~~

and rewritten upstream request:

~~~text
http://orders-service:8080/orders/42?include=items
~~~

the application **may** observe values like:

| Attribute | Without public URL reconstruction | When framework uses trusted forwarded metadata |
|---|---|---|
| Scheme | **http** | **https** |
| Server name | **orders-service** or host forwarded by proxy | **api.example.com** |
| Server port | **8080** or port inferred from Host | **443** |
| Request URI | **/orders/42** | Depends on prefix/rewrite support; does not revert to **/v1/orders/42** by default |
| Query string | **include=items** | Usually still **include=items** |
| Remote address | IP of proxy closest to app | Depends on config: may still be proxy or verified client IP |

Note: **getServerName()** may be affected by the **Host** forwarded by the proxy, even without X-Forwarded-Host processing enabled. The table illustrates common scenarios, **not fixed output** for every Servlet container.

### getRequestURL() does not include the query

In the Servlet API, **getRequestURL()** reconstructs the URL up through the path; the **query string** is returned separately by **getQueryString()**. To reconstruct a full URL for permitted purposes, include the query as well.

Even when combining both, the result is not guaranteed to be the **original public URL** if scheme/host/prefix are not understood by the app or the request was rewritten by a proxy.

### Do not expose debug endpoints containing deployment details

Code that inspects request attributes should be used in development or properly protected logs. Never expose a public endpoint returning internal IPs, full headers, cookies, Authorization, service names, or topology details.

## 14. Spring Boot / Spring MVC behind a reverse proxy

Spring Boot can recognize forwarded metadata via configuration or container integration. In modern Spring Boot versions, a common configuration option is:

~~~properties
# Example when the application only receives requests from a trusted reverse proxy
server.forward-headers-strategy=framework
~~~

The **framework** setting uses the framework's mechanism to handle forwarded headers. Another option is **native**, letting the web server/container handle them when supported; **none** disables that strategy. Details vary by Spring Boot version, container, and deployment setup.

**Important:** Enabling **framework** does not automatically make all forwarded headers trustworthy. Configure the **reverse proxy at the network edge** to strip/overwrite client-sent headers, and ensure the application cannot be accessed directly via an unprotected path.

### 14.1. Spring ForwardedHeaderFilter

Spring Framework includes **ForwardedHeaderFilter** to help process **Forwarded** and **X-Forwarded-*** info when the app calls corresponding request APIs.

Spring Boot configuration can register this mechanism automatically when the appropriate strategy is chosen. **Do not manually add another filter on top of an already-enabled filter/server strategy**, because ordering or double-processing can cause discrepancies.

For deployments that should not use forwarded headers, ensure they are stripped at the right boundary; a strategy that only removes headers without applying them may also be needed in specific architectures.

### 14.2. Illustrative Java controller inspecting the request

~~~java
import jakarta.servlet.http.HttpServletRequest;
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class OrderDebugController {

    @GetMapping("/orders/{id}")
    public Map<String, Object> inspect(
        @PathVariable("id") long id,
        HttpServletRequest request
    ) {
        Map<String, Object> result = new LinkedHashMap<>();
        result.put("id", id);
        result.put("scheme", request.getScheme());
        result.put("host", request.getServerName());
        result.put("port", request.getServerPort());
        result.put("path", request.getRequestURI());
        return result;
    }
}
~~~

If the gateway strips the **/v1** prefix, the Spring route can simply be **/orders/{id}**. The controller does not need to know the client called **/v1/orders/42**, unless it must generate public links or has prefix-dependent logic.

This code is for illustration; **do not expose this debug endpoint to the Internet** unnecessarily.

### 14.3. Fixed public base URL for sensitive links

For email or callback links that must use a registered domain, you can configure:

~~~properties
app.public-base-url=https://api.example.com/v1/
~~~

The application can use **URI.resolve()** to build a link from the validated base:

~~~java
import java.net.URI;

public class PublicLinkDemo {
    public static void main(String[] args) {
        URI publicBase = URI.create(
            "https://api.example.com/v1/"
        );
        URI orderLink = publicBase.resolve("orders/42");

        System.out.println(orderLink);
        // https://api.example.com/v1/orders/42
    }
}
~~~

**The trailing / on the base is critical:** if the base is **https://api.example.com/v1**, resolving **orders/42** per URI rules produces **https://api.example.com/orders/42**.

### 14.4. Do not trust arbitrary Host/X-Forwarded-Host to build emails

If you build a password-reset URL via:

~~~text
"https://" + request.getHeader("X-Forwarded-Host") + "/reset?token=..."
~~~

a spoofed header value can point the link to an unintended domain. For sensitive URLs, prefer a **validated configured base URL** or a **trusted hostname allowlist**. If using request metadata, obtain it only from a mechanism verified over a trusted proxy chain.

## 15. Proxy configuration: conceptual example, not a complete production config

Nginx example when Nginx itself is the public HTTPS entry point and the backend exposes **/orders/** (without **/v1/** prefix):

~~~nginx
server {
    listen 443 ssl;
    server_name api.example.com;

    # Valid TLS certificate and private key for the actual deployment.
    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    location /v1/ {
        proxy_pass http://orders-service:8080/;

        proxy_set_header Host              $host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host  $host;
        proxy_set_header X-Forwarded-Port  443;
        proxy_set_header X-Forwarded-Prefix /v1;
    }
}
~~~

With **location /v1/** and **proxy_pass http://orders-service:8080/** having a trailing slash, Nginx replaces the **/v1/** prefix with **/** when building the upstream URI per **proxy_pass** rules. Therefore:

~~~text
Public request path:   /v1/orders/42
Upstream request path: /orders/42
~~~

**Warning:** This example illustrates basic path rewriting and metadata only. Production deployments must also manage **Forwarded/X-Forwarded-For** and spoofable headers, host allowlisting, upstream authentication, timeouts, TLS, multi-proxy chains, logging, and path edge cases. Do not copy this snippet verbatim as a complete security configuration.

### If another load balancer sits in front of Nginx

Suppose the client connects via HTTPS to a cloud load balancer, which forwards plain **HTTP** to Nginx. Then inside Nginx, the scheme variable for the **leg received at Nginx** may be **http**, even though the browser used HTTPS.

Do not always assume **$scheme** or a header from the immediate previous hop is the initial client's scheme. Identify the **TLS termination point**, the trusted proxy chain, and the metadata preserve/overwrite policy at each hop.

### Docker/Kubernetes can use internal service names

Example inside a container network:

~~~text
http://orders-service:8080
~~~

In a Kubernetes cluster, the address may carry an internal DNS service name under a cluster namespace/domain. Yet you should not hardcode a specific internal DNS path and treat it as a public URL.

**Internal names may exist only within a private network** and may route across many backend instances. External API consumers must connect through the published public hostname, not internal service DNS.

## 16. Common errors and how to identify them

| Symptom on client | Cause worth checking | Helpful evidence |
|---|---|---|
| Browser fails to open redirect | **Location** contains **orders-service:8080** or private IP | Raw **Location** response header |
| HTTPS redirect loop | TLS terminates at proxy, backend still sees HTTP | Scheme at each hop, trusted X-Forwarded-Proto |
| Public GET returns 404 | Prefix **/v1** rewritten wrongly or added twice | Public path, upstream path, Spring route |
| Pagination links have wrong host | Backend builds URLs from upstream address | JSON **next/self** and public-base config |
| Cookies not stored or sent | Domain or Path mismatches public URL; Secure/SameSite | **Set-Cookie** header, browser cookie diagnostics |
| CORS preflight fails | OPTIONS not routed or Origin checked wrongly | OPTIONS, Origin, and CORS response headers |
| Wrong cache results across hosts/tenants | Cache key ignores public host/query | Cache config, Vary, Cache-Control |
| Client sees mixed content | HTML/links/redirects use **http://** on an HTTPS page | Network/console URLs and responses |
| Rate limiter uses wrong IP | Treats proxy IP as client or trusts forged X-Forwarded-For | Trusted proxy chain and protected IP logs |
| Password-reset URL points to strange host | Spoofed Host/X-Forwarded-Host | Public base URL source and allowlist validation |
| Backend can reach service, browser cannot | Hostname exists only in internal DNS | DNS resolution from each environment |
| HTTP 502/504 from gateway | Upstream unavailable or timed out | Gateway error log, health, internal connectivity |

**Do not infer root cause from status code alone.** An HTTP **404** can be returned by the proxy, gateway, or backend; HTTP **502 Bad Gateway** and **504 Gateway Timeout** usually indicate the gateway had trouble with upstream per HTTP semantics. Client-to-gateway DNS/TCP/TLS failures can occur **before any HTTP response is received**.

## 17. Inspection workflow from public URL to upstream

A systematic workflow prevents fixing a proxy bug while breaking the backend.

### 17.1. Record the client-side URL and HTTP target

Input example:

~~~text
https://api.example.com/v1/orders/42?include=items
~~~

Record:

~~~text
Public scheme = https
Public host   = api.example.com
Public port   = 443
Public path   = /v1/orders/42
Public query  = include=items
~~~

If redirects occur, trace **each Location and resolved URL**, not just the final URL. Also log method, status code, relevant headers, and timestamp.

### 17.2. Test the public endpoint from the client environment

Examples using curl:

~~~bash
curl -v 'https://api.example.com/v1/orders/42?include=items'
curl -I 'https://api.example.com/v1/orders/42'
~~~

These commands are illustrative; run them only against services you are authorized to test. **-v** shows connection, request, and response details; **-I** usually sends HEAD rather than GET, so the body or server handling may differ. Do not share output containing cookies, tokens, or personal data.

For a public DNS name you administer, curl can be told to resolve a hostname to a specified IP to test a path. That still **does not change the HTTP/TLS hostname the client validates** when done properly keeping the URL's hostname; do not replace the URL with an IP and assume the two tests are equivalent.

### 17.3. Distinguish public DNS/TLS errors from upstream errors

| Error | Where to look first |
|---|---|
| **Cannot resolve api.example.com** | Public DNS and client resolver |
| **TLS certificate mismatch** | Public hostname, TLS endpoint, certificate |
| **Connection refused on port 443** | Load balancer/public listener/firewall |
| **HTTP 502 Bad Gateway** | Gateway connecting to upstream, invalid response, or upstream error |
| **HTTP 504 Gateway Timeout** | Gateway timeout waiting on upstream |
| **HTTP 404 Not Found** | Public route, prefix rewrite, backend route, or missing data |
| **Unexpected HTTP 301/302/307/308** | Location, canonical URL, scheme logic, cookies/auth |

Receiving **502** indicates the client connected to an HTTP gateway, yet the gateway failed to get a valid response from upstream. That is completely different from the client failing to resolve the public domain name.

### 17.4. Test internal connectivity only from authorized places

Inside a service network or authorized development environment:

~~~bash
curl -v 'http://orders-service:8080/orders/42?include=items'
~~~

This command **may succeed from an internal container or pod while failing from a laptop on the Internet**. That is not necessarily an outage; network policy may intentionally restrict upstream access.

Do not use a passing internal command to conclude that public hostname, TLS, CORS, or redirect URLs are already right. Both hops must be verified separately.

### 17.5. Compare path and headers on both sides of the proxy

A helpful trace table (with secrets removed):

| Field | Received by gateway | Received by backend |
|---|---|---|
| Scheme | **https** | **http** |
| Authority/Host | **api.example.com** | **orders-service:8080** or public Host depending on config |
| Path | **/v1/orders/42** | **/orders/42** |
| Query | **include=items** | **include=items** |
| Accept | **application/json** | Usually preserved |
| Forwarded metadata | Generated at edge | May include public proto/host/prefix |
| TLS | Direct between client and gateway | Yes or no depending on config |

If requests traverse multiple proxies, log **each managed hop**; do not compare only client and backend and guess which layer rewrote what.

### 17.6. Inspect both upstream and client-facing responses

Compare these elements:

- Was the HTTP status code altered by the gateway?
- Is the **Location** header a public or internal URL?
- Were **Set-Cookie Domain/Path** rewritten, and does the browser accept the cookie?
- Are **Content-Type**, **Content-Encoding**, and **Vary** correct?
- Does the body contain internal absolute URLs?
- Is **Cache-Control** appropriate for the data and access permissions?
- Is **Access-Control-Allow-Origin** set properly per policy?

HTTP bodies may be compressed, decompressed, filtered, or transformed by a proxy depending on config. Do not assume every byte of the upstream response reaches the client unchanged.

### 17.7. Use a correlation ID to trace a request

Multi-proxy systems should carry a trustworthy request/correlation ID to match logs at each hop. Generation, overwriting, and forwarding rules for this ID must be designed so clients cannot spoof it or pollute logs.

A trace table with **request ID, timestamp, hop, public target, upstream target, status, latency** usually finds bugs much faster than reading a backend log in isolation.

## 18. Practice exercises and answers

### Exercise 1 — Identifying external and internal URLs

A client accesses **https://api.example.com/v1/books/42**, and the gateway sends it to **http://books-service:8080/books/42**. Which URL is external?

**Answer:** **https://api.example.com/v1/books/42** is the external/public URL. **http://books-service:8080/books/42** is the internal upstream used by the gateway to communicate with the backend.

### Exercise 2 — Does DNS know HTTP routes?

DNS for **api.example.com** points to a load balancer. Does DNS distinguish **/v1/books** from **/v1/orders** to choose a service?

**Answer:** **No.** DNS resolves hostnames to addressing info; routing by HTTP path is normally decided by the gateway/router.

### Exercise 3 — Does internal HTTP mean the browser did not use HTTPS?

A browser connects to **https://api.example.com**, the proxy terminates TLS, and then calls **http://orders-service:8080**. Can you conclude the browser sent unencrypted HTTP?

**Answer:** **No.** The browser→proxy leg used HTTPS; the proxy→backend leg in the example used HTTP. Security on each leg must be evaluated separately.

### Exercise 4 — External port vs. internal port

The external URL uses default port **443**; the backend listens on **8080**. Which port belongs to the origin seen by the browser?

**Answer:** **443**, because the browser-side origin is based on scheme HTTPS, public hostname, and effective port 443. **8080** belongs to the internal upstream connection.

### Exercise 5 — Path rewrite

The gateway is configured to strip the **/v1** prefix. The client calls **/v1/orders/42**. The backend declares route **/orders/{id}**. What must the upstream path be?

**Answer:** **/orders/42**, per the described rewrite contract. Sending **/v1/orders/42** would fail to match this route.

### Exercise 6 — Host header

The gateway connects to internal IP **10.20.4.17:8080** while sending **Host: api.example.com**. Is this necessarily a bug?

**Answer:** **No.** The HTTP request's Host/authority can differ from the upstream connection address; a proxy may intentionally keep the public Host so the backend handles virtual hosts or builds URLs. Behavior must match configuration and trust policies.

### Exercise 7 — Which header hints at the external scheme?

A backend receives HTTP and sees **X-Forwarded-Proto: https**. Can this be read as a sign that the client used HTTPS in front?

**Answer:** **Yes, possibly**, if the value was generated by a trusted proxy per topology. **Never blindly trust** headers sent directly by an external client.

### Exercise 8 — Forwarded and X-Forwarded-Host

What information does **Forwarded: proto=https;host=api.example.com** provide?

**Answer:** It records metadata reported by a proxy about the scheme and host on an upstream-facing leg. The backend should use it only when trusting the proxy that generated/forwarded it and parsing the syntax accurately.

### Exercise 9 — X-Forwarded-Prefix

Public path **/v1/orders/42** is rewritten to **/orders/42**. Does **X-Forwarded-Prefix: /v1** automatically change the request target on every backend?

**Answer:** **No.** It is non-standardized metadata without uniform behavior; the application/framework must support it and be configured properly to reconstruct public URLs.

### Exercise 10 — Location with wrong hostname

A backend returns **Location: http://orders-service:8080/login** to an Internet browser. What is the problem?

**Answer:** The link points to an internal hostname/port that may not resolve or be reachable from the browser and may leak topology. Generate redirects using the public URL or a relative Location with the right prefix.

### Exercise 11 — Relative Location can also be wrong

A client just called **https://api.example.com/v1/orders/42**. The backend returns **Location: /orders/43**. What URL does the browser construct after the redirect, and what potential bug exists?

**Answer:** **https://api.example.com/orders/43**; it may be missing the public **/v1** prefix if the gateway only exposes routes under that prefix.

### Exercise 12 — Redirect loop

Why can a backend always seeing the **http** scheme cause a redirect loop when the client already used HTTPS at the gateway?

**Answer:** The backend keeps demanding HTTPS for every plain-HTTP upstream request even though the browser is already on HTTPS. Decide where HTTPS enforcement happens and pass the public scheme from a trusted proxy or configure appropriately.

### Exercise 13 — Cookie domain

A browser receives a response from **https://api.example.com** containing **Set-Cookie: sid=abc; Domain=orders-service; Path=/**. Can you assume the cookie works for api.example.com?

**Answer:** **No.** Cookie Domain must match the public domain per browser rules; an internal service name is not a valid domain.

### Exercise 14 — Cookie Secure

The backend uses internal HTTP, while the browser uses public HTTPS. Should you drop the cookie **Secure** flag just because the backend sees scheme http?

**Answer:** **No.** The Secure flag depends on browser-side cookie scope and public URL security policy, not an internal HTTP upstream hop.

### Exercise 15 — CORS

A frontend at **https://app.example.com** calls API **https://api.example.com/v1/orders**. Does CORS evaluate the frontend's origin against **http://orders-service:8080** or against the API's public origin?

**Answer:** The browser enforces CORS between the frontend's origin and the **https://api.example.com** origin it called. Backend/gateway configure CORS in the public context rather than using the upstream hostname as the browser's origin.

### Exercise 16 — Distinguishing 502 from DNS failure

A client receives HTTP **502 Bad Gateway** from the gateway. Can you say the client failed to resolve public DNS?

**Answer:** **No.** The client already received an HTTP response from a gateway. 502 usually indicates the gateway failed to receive a valid response from upstream; check logs and internal connectivity.

### Exercise 17 — Links in JSON

An API returns **200 OK**, yet **links.self** is **http://orders-service:8080/orders/42**. Why is this response still an integration bug?

**Answer:** Status 200 only indicates successful handling per response semantics; absolute links in the body may be unusable externally and expose internal hostnames. Generate links per the public URL contract.

### Exercise 18 — Background job

A task without an HTTP request needs to send an email containing an order link. Where should it get the hostname?

**Answer:** Use a configured, validated, environment-managed public base URL. Do not use the container's hostname or upstream socket as an external URL.

### Exercise 19 — Multi-host

The same backend is accessed through both **api.example.com** and **partner.example.com**. Can you derive both external URLs from **orders-service** alone?

**Answer:** **No.** You need routing/domain and request context or appropriate base URL policy. One internal service can have multiple public URLs.

### Exercise 20 — Spoofed header

A client sends **X-Forwarded-Host: attacker.example**. Why must the backend not immediately build a password-reset link from this value?

**Answer:** External headers can be spoofed. Trust only forwarded metadata produced by a trusted proxy after stripping/overwriting client data; sensitive links should use an allowlisted or configured public host.

### Exercise 21 — Public and upstream queries

A client calls **/v1/orders?status=paid&page=2**, and the gateway strips the **/v1** prefix. How should the upstream query be handled?

**Answer:** If the rewrite contract alters only the path prefix, upstream usually receives **/orders?status=paid&page=2**. The query remains target URI data whose semantics must be preserved; do not strip it just because the route changed.

### Exercise 22 — Caching across multiple hosts

A proxy serves both **api.example.com** and **partner.example.com**, yet the cache key uses only path **/orders/42**. Is there a risk?

**Answer:** **Yes.** If data or permission scopes differ by public host or other factors, the cache may conflate non-equivalent responses. Cache keys and policies must reflect the public target and variants.

### Exercise 23 — Request URI via Java Servlet

A gateway receives **/v1/orders/42** and forwards **/orders/42**. In Servlet, does **getRequestURI()** always return the public path **/v1/orders/42**?

**Answer:** **No.** It reflects the request as presented by the container/framework; a rewritten path may be **/orders/42**. Reconstructing the public prefix requires supporting mechanisms/config and must not be assumed automatic.

### Exercise 24 — Host and remote address

The backend sees **Host: api.example.com** and **remoteAddr=10.20.1.5**. Can you conclude the real user's IP is **10.20.1.5**?

**Answer:** **No.** Remote address may be the proxy directly connecting to the backend. Determining client IP requires a trusted-proxy verification policy, not merely reading one header or the first value.

### Exercise 25 — Why does an internal URL work from a pod yet fail from a laptop?

A pod can resolve **orders-service**, whereas an external laptop cannot. Does that necessarily mean the backend is broken?

**Answer:** **No.** The service name may only be registered in the cluster's internal DNS. Public access must go through the published public hostname/gateway.

## 19. Summary

~~~text
WHAT THE CLIENT SEES
https://api.example.com/v1/orders/42
          |
          v
Public DNS -> Load balancer / HTTPS gateway :443
          |
          | Route /v1/orders/*, possibly rewrite path
          | Forwarded metadata set by trusted proxy
          v
BACKEND RECEIVES INTERNAL CONNECTION
http://orders-service:8080/orders/42
          |
          v
HTTP status + headers + body
          |
          v
Proxy returns response over public URL/connection
~~~

**External URL** answers “which address should the user/client call?”. **Internal upstream address** answers “where does the proxy/backend connect inside the deployment network?”. They can differ in scheme, host, port, path, and HTTP protocol across hops while still belonging to the same logical request-response chain.

Three principles to remember:

1. **Keep the public contract separate from internal topology.** Never let private IPs, service names, port 8080, or rewritten paths appear out of place in Location, absolute links, cookies, or callbacks.
2. **Use forwarded metadata only within explicitly configured trust boundaries.** The public edge must strip/overwrite spoofed headers; backend and gateway must align on scheme/host/port/prefix.
3. **Debug per hop and per layer:** DNS, TCP/TLS, HTTP Host/authority, path/query, forwarded headers, routing, response, redirects, caches, cookies, CORS, and logs. One public request can span multiple internal connections.

In Java/Spring, use a configured public base URL for links that need stability, or use request info reconstructed from a trusted proxy when a context-specific URL is truly needed. That approach keeps client-server semantics accurate without accidentally exposing infrastructure details.

### References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): target URI, authority, method, response, Location, and intermediaries.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request target, Host, and HTTP/1.1 message handling.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers such as **:scheme**, **:authority**, and **:path**.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239): **Forwarded** header and proxy metadata.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cache keys, Cache-Control, and response selection.
- [RFC 6454 — The Web Origin Concept](https://www.rfc-editor.org/rfc/rfc6454): web origin principles.
- [Spring Boot Reference — Running Behind a Front-end Proxy Server](https://docs.spring.io/spring-boot/reference/how-to/webserver.html#howto.webserver.use-behind-a-proxy-server): configuring forwarded headers.
- [Spring Framework — ForwardedHeaderFilter](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/filter/ForwardedHeaderFilter.html): handling forwarded info in web applications.
- [Jakarta Servlet — HttpServletRequest](https://jakarta.ee/specifications/servlet/): request URL, request URI, scheme, server name, and query.
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): **proxy_pass** and **proxy_set_header**.
- [Java SE API — java.net.URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): parsing, resolving, and handling URI references.
