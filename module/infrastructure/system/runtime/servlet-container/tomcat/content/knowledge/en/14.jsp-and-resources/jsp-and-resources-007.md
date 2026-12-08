# Cache Headers, Conditional Requests, and Static Resources

When a browser loads a web application on Apache Tomcat, it sends requests not only to Servlets or JSPs, but also for many static resources: HTML, CSS, JavaScript, images, fonts, and downloadable files. Resending all unchanged files over the network on every page load adds bandwidth usage, latency, and load on Tomcat. HTTP caching allows clients, reverse proxies, or CDNs to reuse stored copies, and **conditional requests** verify whether a stored copy is still valid.

Conversely, caching for too long or setting the wrong policy can cause users to see stale UI after deploying a new WAR, load JS incompatible with the HTML, or—more seriously—inadvertently store personal data. Therefore, operators must simultaneously understand **Cache-Control, Expires, ETag, Last-Modified, If-None-Match, If-Modified-Since, 304 Not Modified**, and how Tomcat serves static resources through **DefaultServlet**.

This lesson belongs to the **JSP and Resources** chapter of the **RUNTIME_SERVLET_CONTAINER_TOMCAT** module. It focuses on the boundary between static content and dynamic JSP/Servlet content, choosing appropriate caching policies, inspecting HTTP traffic, and verifying behavior when running Tomcat directly or behind a proxy/CDN.

## 1. Distinguishing Three Cache Layers

When discussing Tomcat caching, separate three concepts:

| Layer | What It Stores | Who Controls It | Reflected in HTTP? |
|---|---|---|---|
| **Tomcat WebResource cache** | Contents and metadata of web resources read by Tomcat from WARs, app directories, or JARs | Context `WebResourceRoot`/`Resources` settings | Does not directly control whether browsers store responses |
| **HTTP response cache** | Responses/bodies, metadata, and validators storable by browsers or proxies | `Cache-Control`, `Expires`, `ETag`, `Last-Modified`, `Vary`, cache policy | Yes, via HTTP headers and protocol semantics |
| **Application cache** | Query results, objects, templates, or fragments retained by the app | Frameworks, Servlets/JSPs, cache providers | Reflected in HTTP only if the application explicitly sets response headers |

A CSS file may already sit in Tomcat's `WebResource` cache to reduce disk I/O while the browser still re-downloads the entire file if the response is not reusable by HTTP caches. Conversely, if the browser holds a fresh cached copy, it may **send no request to Tomcat at all**. Thus, watching request counts in access logs is insufficient to tell whether users are actively viewing a page.

Distinguish **server-side cache hits** from **browser/CDN cache hits**. Settings like `cacheMaxSize` or `cacheTtl` on `WebResourceRoot` are not equivalent to HTTP `Cache-Control: max-age`; raising Tomcat's `cacheTtl` does not set browser cache lifetimes for users.

## 2. Path of a Static Resource on Tomcat

A GET request for a static resource can travel through:

~~~mermaid
flowchart LR
    B["Browser"] --> P["CDN / reverse proxy"]
    P --> C["Tomcat Connector"]
    C --> E["Engine / Host / Context"]
    E --> D["DefaultServlet"]
    D --> R["WebResourceRoot"]
    R --> S["WAR / webapp directory / JAR"]
    D --> H["Response headers + body"]
    H --> P
    P --> B
~~~

In a typical web application setup:

- **DefaultServlet** serves static resources when no more specific Servlet mapping accepts the request. It also participates in handling `HEAD`, cache conditions, and byte ranges depending on Tomcat capabilities/version.
- **Jasper JSP Servlet** compiles and executes JSPs as Servlets; a JSP is not simply a static HTML file returned by `DefaultServlet`.
- **WebResourceRoot** and `WebResourceSet` instances let Tomcat resolve resources from `docBase`, WARs, external folders, or supported standard locations.
- **WEB-INF** and **META-INF** have dedicated protection/mapping rules. Relying on plain URL paths must not allow direct access to private files inside `WEB-INF`.

Example with Context path `/shop`:

~~~text
src/main/webapp/
  index.jsp
  assets/
    app.9d7c2f4a.css
    app.e83ad611.js
    logo.svg
  WEB-INF/
    web.xml
    classes/
    lib/
~~~

`GET /shop/assets/app.9d7c2f4a.css` is normally served by `DefaultServlet` unless altered by special mappings or Filters. `GET /shop/index.jsp` routes through Jasper/JSP Servlet under default JSP mappings. A Filter, security constraint, or controller can intercept requests or add headers; inspect effective mappings during investigation.

**Do not treat the filename extension as absolute proof that a response is static.** A controller can dynamically generate CSS, JSON, or images; a reverse proxy can serve a file before Tomcat ever receives the request. Observing actual responses and routes is the real evidence.

## 3. Cache-Control: Directives for Caches

HTTP responses use `Cache-Control` to specify rules for storing and reusing responses. Common directives:

| Directive | Practical Meaning | Suitable Scenario |
|---|---|---|
| `public` | Allows shared caches to store the response, absent other restrictions | Public images, CSS, JS |
| `private` | Response is intended only for private caches such as the user's browser; shared caches must not store it | User-specific content safe to cache locally |
| `no-cache` | Caches may store it yet **must revalidate** with the origin before each reuse | HTML needing quick pickup of new releases |
| `no-store` | Instructs caches not to store the response (nor the associated request per directive rules) | Sensitive data, account pages, APIs carrying personal info |
| `max-age=N` | Duration in seconds the response is considered fresh per HTTP rules | Public resources that change infrequently |
| `s-maxage=N` | Freshness lifetime for shared caches, taking precedence over `max-age`/`Expires` where applicable | CDN/reverse proxy policies |
| `must-revalidate` | Once stale, caches must not reuse the response without successful origin revalidation per HTTP semantics | Strict control over stale responses |
| `immutable` | Hints to caches that the representation will not change while fresh; client support varies | Assets with content-hashed filenames |

Example resource with a content-hashed filename whose content at that URL will never change:

~~~http
HTTP/1.1 200 OK
Content-Type: text/css;charset=UTF-8
Cache-Control: public, max-age=31536000, immutable
ETag: "css-9d7c2f4a"

/* CSS content */
~~~

Example HTML entrypoint needing version validation before every reuse:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html;charset=UTF-8
Cache-Control: no-cache
ETag: "html-build-4281"

<!doctype html>
~~~

Example API returning account information:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"account":"example"}
~~~

In these three examples, ETags and TTLs are illustrative values. Do not apply the same `Cache-Control` used for public images across all JSP or API responses. In particular, `public` on responses carrying cookies/sessions or personal data risks leaking data through shared caches if misconfigured.

### Critical Misconceptions

**no-cache is not no-store.** `no-cache` still allows storing a representation, while requiring revalidation before reuse. `no-store` is the directive that forbids storing the response.

**max-age is not how long Tomcat keeps a file on disk.** It is the freshness lifetime for HTTP caches. While fresh, browsers may not contact Tomcat at all.

**public does not guarantee every response will be cached.** Status codes, `Authorization`, `Cookie`, `Vary`, invalid responses, proxy rules, and other headers still affect cacheability.

**Expires** is an HTTP/1.0 header still useful for compatibility, though `Cache-Control: max-age` takes precedence per HTTP semantics when both appear. Avoid emitting conflicting `Expires` and `max-age` values that complicate operations.

## 4. Validators: ETag and Last-Modified

To save bandwidth while confirming freshness, servers can return **validators** alongside responses:

- **ETag**: identifier for a specific representation; can be a strong or weak validator.
- **Last-Modified**: timestamp when the resource was last updated, at HTTP-date precision (usually seconds).

Example:

~~~http
HTTP/1.1 200 OK
Content-Type: image/svg+xml
Cache-Control: public, max-age=300
ETag: "logo-2026a"
Last-Modified: Sat, 28 Nov 2026 05:00:00 GMT

<svg>...</svg>
~~~

An `ETag` **does not have to** be a cryptographic checksum or SHA-256 of the file; it may be derived from size, modification time, or framework/servlet conventions. When the origin changes implementation, identical contents can yield different ETags. Do not treat `ETag` as sole proof of a WAR release or Git commit.

### Strong and Weak ETags

~~~http
ETag: "abc-123"
ETag: W/"abc-123"
~~~

Strong ETags support strict byte-for-byte comparison; weak ETags indicate semantically equivalent representations whose bytes may differ. Conditional GET with `If-None-Match` uses weak comparison, whereas `If-Match` requires strong comparison. This affects `Range`/`If-Range`, since byte ranges need exact representation identity.

`Last-Modified` is simple and cheap, yet cannot distinguish two edits within the same second, and can shift when files are copied or timestamps change. `ETag` is usually the better validator for identifying a specific representation, though you still need to understand how the application generates ETags.

### The Vary Header

If a response differs depending on a request header, the origin may need `Vary` so caches do not serve the wrong representation:

~~~http
Vary: Accept-Encoding
~~~

For example, gzipped and uncompressed payloads are two distinct representations. Besides `Accept-Encoding`, responses can vary by `Accept-Language` or `Origin`. If an API sets `Access-Control-Allow-Origin` based on the request `Origin`, `Vary: Origin` is usually required so shared caches do not mix responses across origins.

`Vary` does not replace authorization. When responses contain user-specific data, determine whether shared caches are even permitted to store them; simply adding `Vary: Cookie` is not a safe default.

## 5. Conditional GET and HEAD: 200 or 304?

When a cache holds a representation that needs revalidation, it sends a conditional request carrying the previously received validator.

### If-None-Match

First request:

~~~http
GET /shop/assets/logo.svg HTTP/1.1
Host: app.example.com
~~~

Origin responds:

~~~http
HTTP/1.1 200 OK
ETag: "logo-v2"
Cache-Control: public, max-age=300
Content-Type: image/svg+xml

<svg>...</svg>
~~~

Once stale or needing revalidation, the client sends:

~~~http
GET /shop/assets/logo.svg HTTP/1.1
Host: app.example.com
If-None-Match: "logo-v2"
~~~

If the representation has not changed, the origin normally responds:

~~~http
HTTP/1.1 304 Not Modified
ETag: "logo-v2"
Cache-Control: public, max-age=300
~~~

**304 carries no response body.** The cache reuses its stored body and updates associated metadata. If the representation changed, the origin sends `200` with the new body and validator. If the cache is still fresh and policy allows, the client uses the stored copy without even issuing a conditional request.

### If-Modified-Since

If the server sent `Last-Modified`, the client can try:

~~~http
GET /shop/assets/logo.svg HTTP/1.1
Host: app.example.com
If-Modified-Since: Sat, 28 Nov 2026 05:00:00 GMT
~~~

If unmodified after that timestamp, the origin can return `304`. If modified later, it returns `200` and the new representation. When a request includes **both `If-None-Match` and `If-Modified-Since`**, `If-None-Match` takes precedence for conditional GET under HTTP rules; do not treat both as independent checks.

### HEAD

`HEAD` requests metadata corresponding to `GET` **without returning a response body**:

~~~http
HEAD /shop/assets/logo.svg HTTP/1.1
Host: app.example.com
~~~

With `HEAD`, the server can still return `Content-Type`, `Content-Length`, `ETag`, `Last-Modified`, and `Cache-Control`. A normal `HEAD` can return `200`; with matching conditions, it can also return `304`. Using `HEAD` helps inspect metadata without downloading large bodies, yet does not replace `GET` tests for verifying actual application payloads.

## 6. Other HTTP Conditions: 412, Range, and If-Range

Conditional requests go beyond `304`. HTTP also supports **preconditions** to guard state-changing operations and **Range** for partial representation transfers.

| Request Header | Evaluated Condition | Typical Outcome |
|---|---|---|
| `If-None-Match` | Does current representation match supplied ETag? | GET/HEAD match: `304`; other methods may yield `412` |
| `If-Modified-Since` | Was resource modified after supplied timestamp? | GET/HEAD unchanged: `304`; changed: returns representation |
| `If-Match` | Does ETag match under strong comparison? | Mismatch: `412 Precondition Failed` |
| `If-Unmodified-Since` | Has resource remained unchanged since supplied timestamp? | Modified: `412 Precondition Failed` |
| `Range` | Client requests one or more byte ranges of representation | Supported & valid: `206 Partial Content`; out of bounds: `416` |
| `If-Range` | Return byte range only if strong validator still matches | Match: `206` possible; mismatch: usually `200` with full body |

**Note on precondition precedence:** `If-Match`/`If-None-Match` and date headers follow HTTP-defined evaluation precedence rather than an arbitrary list of checks to evaluate in any order. Do not hand-roll `304` logic using only `If-Modified-Since` when `If-None-Match` is present; let compliant libraries/servlets/containers enforce exact HTTP semantics.

Example request fetching the first 100 bytes of a video:

~~~http
GET /shop/media/demo.mp4 HTTP/1.1
Host: app.example.com
Range: bytes=0-99
~~~

When the server honors `Range`, illustrative response:

~~~http
HTTP/1.1 206 Partial Content
Content-Type: video/mp4
Accept-Ranges: bytes
Content-Range: bytes 0-99/500000
Content-Length: 100

[100 bytes of data]
~~~

If the client sends `If-Range` with a stale ETag, the server must not splice bytes from the old and new resources; for valid requests, it normally returns the full representation with `200`. Weak ETags cannot satisfy `If-Range`'s strong condition.

`Range` applies to the actual transferred representation, so `Content-Encoding` such as `gzip` alters what the selected byte offsets refer to. Do not assume `Range` always maps to offsets in the uncompressed source file if the server delivers an encoded representation.

### Why Does 304 Differ from 412?

`304` tells a GET/HEAD cache its stored copy can be reused after revalidation. `412` indicates a precondition required by the client before proceeding failed—such as attempting to overwrite a resource modified by someone else.

Applications can use `If-Match` and `412` for optimistic concurrency on updates. However, that belongs to API business logic, not something `DefaultServlet` turns into a data-mutation engine.

## 7. Role of DefaultServlet and Related Tomcat Settings

`DefaultServlet` is Tomcat's standard mechanism for serving static web application resources. Upon receiving `GET`/`HEAD`, it coordinates with `WebResourceRoot` to locate resources, verify access permissions, read metadata, evaluate request conditions, and write the body. Static responses generally emit `ETag`/`Last-Modified` and handle HTTP conditions and `Range` per implementation.

Tomcat's default configuration is normally defined in shared `web.xml` (under `CATALINA_BASE/conf` or equivalent installation config) and can be customized per web application. Some versions support the `cacheControl` `init-param` to set `Cache-Control` on `DefaultServlet` responses. Check `DefaultServlet` docs for your exact Tomcat version before using it; do not assume JSP/Servlet responses automatically inherit that header.

### Example DefaultServlet Configuration

Illustrative `web.xml` snippet for an application dedicated to serving public resources:

~~~xml
<servlet>
    <servlet-name>default</servlet-name>
    <servlet-class>org.apache.catalina.servlets.DefaultServlet</servlet-class>
    <init-param>
        <param-name>cacheControl</param-name>
        <param-value>public, max-age=300</param-value>
    </init-param>
    <load-on-startup>1</load-on-startup>
</servlet>

<servlet-mapping>
    <servlet-name>default</servlet-name>
    <url-pattern>/</url-pattern>
</servlet-mapping>
~~~

**Do not copy this example verbatim to replace an existing `web.xml`.** When redefining the default servlet, cross-check all `init-param` values, servlet mappings, defaults, and security constraints of your Tomcat version. Setting `cacheControl` on `DefaultServlet` can apply more broadly than intended, including HTML and non-hashed resources. If different paths require different TTLs, consider path-based Filters, application-set headers, or controlled proxy/CDN policies instead of one blanket policy.

In many production setups, operators let `DefaultServlet` serve files and validators while letting a CDN or reverse proxy apply path-specific cache policies—taking care that the proxy does not produce duplicate or conflicting `Cache-Control` headers with the origin.

### WebResourceRoot Internal Resource Cache

Tomcat can cache web resource lookups in `WebResourceRoot`. Attributes on supporting implementations:

| Attribute | Role | Must Not Be Mistaken For |
|---|---|---|
| `cachingAllowed` | Enables/disables container resource caching | Allowing browsers to cache responses |
| `cacheMaxSize` | Total size limit of internal resource cache (in units defined by version docs) | HTTP `max-age` |
| `cacheObjectMaxSize` | Size limit per single object in internal cache | HTTP `Content-Length` limit |
| `cacheTtl` | TTL for revalidating internal cache entries | How long browsers/CDNs keep responses |

Internal resource caching reduces repeated disk/JAR reads, yet can delay Tomcat noticing directly edited files. Defaults, metrics, and units must be verified in the docs for your Tomcat version. Never raise `cacheTtl` expecting longer browser caching; that is strictly governed by HTTP headers.

### Related Static Resource Options

`DefaultServlet` also includes options for directory listings, read-only behavior, and large-file delivery. Never enable directory listings merely to inspect deployments; never disable `WEB-INF`/`META-INF` protections. Publicly exposed static files must be treated as public resources, even when packaged inside a WAR containing application code.

## 8. JSPs and Dynamic Servlets: Do Not Copy Static Cache Policies

JSPs are translated by Jasper into Servlets. Responses are generated dynamically per request, session, business data, time, or configuration. Even if a URL ends in `.jsp`, the response is **not automatically a static resource** and must not share the cache policy of content-hashed CSS.

Example JSP displaying account info:

~~~jsp
<%@ page contentType="text/html; charset=UTF-8" %>
<%
    response.setHeader("Cache-Control", "no-store");
%>
<!doctype html>
<html lang="vi">
<head><title>Account</title></head>
<body>
    <h1>Account Information</h1>
    <p>This page must not be stored in HTTP caches.</p>
</body>
</html>
~~~

This example illustrates header placement. In real applications, set cache policies in a Servlet Filter, controller, or centralized security layer rather than repeating scriptlets across JSPs. Never render sensitive data without verifying access permissions first.

### Response Categories and Suggested Starting Policies

| Response Category | Starting Reference Policy | Rationale |
|---|---|---|
| CSS/JS with content-hashed filenames, immutable at that URL | `public, max-age=31536000, immutable` | Safe to cache long-term; new releases change URLs |
| Public logos/images changing rarely at fixed URLs | `public`, appropriate `max-age` or `no-cache` + validator | Balances speed and freshness |
| HTML entrypoints or public JSPs updated frequently | `no-cache`, with `ETag`/`Last-Modified` if supported accurately | Allows storage while checking for new versions |
| Personalized JSPs, account pages, sensitive responses | `no-store` (plus authentication/authorization) | Prevents caches from retaining sensitive data |
| Stable public JSON APIs | `public`, controlled `s-maxage`/`max-age`, proper `Vary` | Leverages shared caches when non-user-specific |
| Session/user-dependent JSON APIs | `private` or `no-store` depending on sensitivity | Prevents cross-user data leakage |

These are **design starting points**, not universal rules for every organization. Consider personal data, authentication, CDNs, freshness requirements, existing headers, and framework behavior. Avoid marking responses `public` solely because a test request lacked a Cookie: output might still vary by `Authorization`, session, locale, or feature flags.

### When Dynamic Content Can Be Cached

Not every Servlet/JSP requires `no-store`. Public product pages can use `ETag` and a short `max-age` if representations are stable, contain no personal content, and invalidation is reliable. The application must guarantee validators reflect true state and variants; if backend data changes while `ETag` stays static, caches will serve stale content.

For responses carrying `Set-Cookie` or requiring `Authorization`, carefully evaluate HTTP shared-cache semantics and proxy/CDN rules; never apply a public caching baseline to login or shopping cart pages.

## 9. Asset Versioning for Long Caching Without Stale UI

An effective way to cache CSS/JS long-term while upgrading safely is **content-hashed filenames**:

~~~text
assets/
  app.9d7c2f4a.css
  app.e83ad611.js
  logo.f21a83bf.svg
~~~

When code changes:

~~~text
Release A: index.html -> app.e83ad611.js
Release B: index.html -> app.c54de929.js
~~~

Release B references a new URL, so browsers do not reuse old JS for B's URL while Release A clients can still use cached old assets. Reference headers:

~~~http
HTTP/1.1 200 OK
Content-Type: text/javascript
Cache-Control: public, max-age=31536000, immutable
~~~

Meanwhile, the HTML entrypoint referencing those assets must check for updates frequently:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html;charset=UTF-8
Cache-Control: no-cache
~~~

Key principles during WAR deployment:

1. Asset names must actually change whenever byte contents change; never mutate bytes at a URL advertised as `immutable`.
2. Avoid publishing HTML referencing assets not yet deployed or already deleted.
3. If multiple WAR versions serve live traffic concurrently, ensure every version can serve the assets referenced by its HTML.
4. For CDNs, verify origin mapping, cache keys, TTLs, and purge workflows for emergency hotfixes.
5. For non-hashed URLs, never set a one-year `max-age` if you intend to overwrite files at the same URL.

During rolling updates or parallel deployments, HTML returned by Release B may direct browsers to fetch a new hashed asset whose request is routed by the load balancer to a Release A node lacking that file, producing `404`. Sustainable remedies include distributing versioned assets to a shared static origin/CDN before shifting traffic, or keeping required assets available across all backends during transition windows.

## 10. Reverse Proxies, CDNs, and Multi-Layer Cache Differences

When Tomcat sits behind Nginx, Apache HTTP Server, an ingress controller, or a CDN, the final response seen by users may not come directly from Tomcat. Proxies can:

- Return `200` from cache without contacting the backend.
- Receive conditional requests and return `304` themselves when their cached representation matches.
- Forward `If-None-Match` or `If-Modified-Since` to Tomcat and use origin `304` responses to refresh their own cache.
- Modify or ignore `Cache-Control`, `Expires`, `ETag`, and `Vary` per system policy.
- Compress responses, changing representations and adjusting ETags accordingly.

Example:

~~~text
Browser -- conditional GET --> CDN
CDN -- cached ETag revalidation --> Tomcat
Tomcat -- 304 Not Modified --> CDN
CDN -- 304 or 200 per client need --> Browser
~~~

**Do not conclude Tomcat returned 304 simply because DevTools shows 304.** Intermediate caches can answer it themselves. Cross-check `Age`/`Via`/`X-Cache` headers (if present), CDN/proxy access logs, and Tomcat access logs by Request-ID.

### Ensuring Consistent Vary and Cache-Control

If the origin varies responses by `Accept-Encoding`, `Accept-Language`, or `Origin`, proxy cache keys or `Vary` handling must preserve those distinctions. A proxy dropping `Vary` can send the wrong variant, such as gzip-encoded bytes to a non-supporting client or CORS headers meant for another origin.

Some proxies enforce fixed TTLs ignoring origin `Cache-Control`, or aggressively cache `404`/`301` responses. When investigating stale UI, inspect the **live running config** of every layer rather than only checking headers emitted by Tomcat.

If a proxy injects `Cache-Control` while Tomcat already emits `Cache-Control`, responses can carry conflicting values. Clearly assign ownership of cache policies per route and inspect actual headers with `curl`.

### Cache Signals in Browser DevTools

In the browser, open Developer Tools → Network and select a static request:

- Status `200` can represent either a network fetch or a cached response depending on browser display.
- Status `304` indicates revalidation occurred; inspect Request/Response headers and response source.
- Annotations like `memory cache`, `disk cache`, or `service worker` show bytes may not have been fetched from Tomcat.
- Size/Transferred and Timing columns show actual wire transfer, though presentation varies by browser.
- Response headers let you inspect `Cache-Control`, `ETag`, `Last-Modified`, and `Vary`.

DevTools' `Disable cache` toggle only applies under specific browser conditions; it does not bypass CDNs or replace comprehensive cache testing.

## 11. Hands-On Verification with curl

Illustrative endpoint:

~~~text
https://app.example.com/shop/assets/app.9d7c2f4a.css
~~~

For meaningful results, test both the public path and, where permitted, direct connections to Tomcat. Never run commands containing real cookies or tokens where logs are publicly visible.

### Step 1: Read Headers and Fetch the Resource Initially

~~~bash
curl --silent --show-error --head \
  https://app.example.com/shop/assets/app.9d7c2f4a.css
~~~

On `HEAD` responses, inspect `Content-Type`, `ETag`, `Last-Modified`, `Cache-Control`, `Content-Encoding`, `Vary`, `Age`, and `Via` (if present). When applications implement `HEAD` improperly or `HEAD`/`GET` divergence is suspected, run an actual `GET` and capture headers:

~~~bash
curl --silent --show-error --dump-header headers.txt \
  --output asset.css \
  https://app.example.com/shop/assets/app.9d7c2f4a.css
~~~

`headers.txt` and `asset.css` are created in the current working directory; in real environments, use an appropriate temporary folder and never write test outputs into live deployment trees.

### Step 2: Send If-None-Match Using the Observed ETag

Assuming Step 1 returned ETag `"css-9d7c2f4a"`:

~~~bash
curl --include --silent --show-error \
  -H 'If-None-Match: "css-9d7c2f4a"' \
  https://app.example.com/shop/assets/app.9d7c2f4a.css
~~~

If the ETag matches and the method is `GET`, expect `304` without a body, **provided the request reaches an origin/cache holding that representation and evaluating that condition**. Receiving `200` may mean the ETag changed, a proxy stripped the header, a cache key differed, or the resource was updated.

Always use the **actual ETag returned in the response**, rather than assuming it equals the filename hash. After making a controlled content edit in a test environment, verify that the ETag changes and responses revert to `200`.

### Step 3: Send If-Modified-Since

~~~bash
curl --include --silent --show-error \
  -H 'If-Modified-Since: Sat, 28 Nov 2026 05:00:00 GMT' \
  https://app.example.com/shop/assets/logo.svg
~~~

The Date header must be valid and taken from an observed `Last-Modified` value in testing. Arbitrary dates can yield `200` or `304` unrelated to an actual cached copy.

### Step 4: Test Byte Ranges

~~~bash
curl --include --silent --show-error \
  -H 'Range: bytes=0-99' \
  https://app.example.com/shop/media/demo.mp4 \
  --output sample.bin
~~~

To view response headers while saving binary bodies to a file, use `--dump-header` instead of `--include` to avoid printing binary bytes to the terminal. Verify `206`, `Content-Range`, and body length; servers/proxies may send the full representation if Range is unsupported or other conditions apply.

### Step 5: Compare Origin vs. Public Path

Assuming management networks allow direct HTTP access to Tomcat:

~~~bash
curl --include --silent --show-error \
  -H 'Host: app.example.com' \
  http://10.0.1.11:8080/shop/assets/app.9d7c2f4a.css
~~~

The `Host` header must match the virtual host selected by the Engine. If the origin uses HTTPS, supply matching hostname/SNI rather than disabling certificate verification to bypass errors. Compare `ETag`, `Cache-Control`, `Last-Modified`, `Content-Encoding`, `Vary`, and body between origin and public endpoints. Hosts and addresses above are illustrative, not live endpoints.

## 12. Diagnosing When Static Resources Fail to Update

| Symptom | Possibility | Verification Method |
|---|---|---|
| Browser uses old JS even after new WAR deploy | Fresh HTTP cache, service worker, or HTML pointing to old asset | DevTools Network, response headers, HTML source, asset URLs |
| DevTools shows 304 after deploy yet content is wrong | Validator unchanged despite byte/representation change; intermediary cache answering | Compare body/ETag across layers, inspect file timestamps and builds |
| Tomcat access logs show no static requests | Browser/CDN/proxy served from cache or proxy served files directly | Inspect network waterfall and outer cache logs |
| `Cache-Control` does not match app config | Proxy/CDN overwrote it, unexpected Servlet handled it, or Filter skipped | Compare origin/public headers, servlet mappings, filter mappings |
| Some nodes serve old CSS/JS while others serve new | Rolling update, skewed WAR/exploded `docBase`, inconsistent routing | Query each backend directly, verify checksums and deploy logs |
| HTML is new yet new hashed JS returns 404 | Asset missing on some nodes, bad path rewrite, or deleted too early | Check URLs, routing, CDN origin, and actual WAR per node |
| Matching `If-None-Match` always gets 200 | ETag varies by compression/variant, proxy strips header, or unstable ETag generation | Inspect `Vary`, `Content-Encoding`, and origin ETags |
| Video cannot seek or Range returns 200 | Server/proxy lacks Range support for that resource or representation transformed | Check `Accept-Ranges`, `Content-Range`, and proxy settings |
| Browser accidentally caches account pages | `Cache-Control: public` applied or shared cache misconfigured | Test responses across users/sessions, inspect CDN policy and audit logs |
| Tomcat reads resources slowly despite good browser cache | Internal `WebResource` cache or disk/JAR I/O bottleneck | Monitor `WebResourceRoot`, file descriptors, I/O, and JVM metrics |

### Ordered Isolation Procedure

1. Record the failing resource's URL, Host, Context path, timestamp, and Request-ID.
2. Inspect body and headers in the browser; distinguish network vs. memory/disk cache vs. service worker.
3. Fetch the public URL with `curl`, noting status, `ETag`, `Cache-Control`, `Last-Modified`, `Age`, and `Via`.
4. Query the specific Tomcat backend directly with the matching `Host` header to see if output differs from public.
5. Check which WAR/`docBase` the Context actually runs from; do not infer from an unused WAR file.
6. Read servlet/filter mappings to confirm whether `DefaultServlet`, JSP Servlet, or a controller handles the resource.
7. If the issue centers on `304`, inspect validators, `Content-Encoding`, and `Vary`.
8. If the issue occurs post-rollout, check all nodes simultaneously, CDN cache keys/invalidation, and asset hashes.
9. Apply the smallest targeted fix and re-verify across both the network path and browsers.

### Sensitive Scenario: Shared Cache Storing Private Data

If a CDN may have cached a response containing user data, immediately lock down access to limit exposure, disable the faulty cache policy, purge via safe procedures, and audit logs. Then enforce `no-store` and test across at least two distinct sessions. Never merely rotate an ETag or shorten TTL while ignoring the possibility that private data was already served to other clients.

## 13. Case Study: New WAR Deployed Yet UI Remains Old

Suppose operations deploys `shop 3.4.0`. CI reports success and new API endpoints work, yet many users still see the `shop 3.3.9` UI.

**Initial evidence:**

- HTML at `/shop/` carries `Cache-Control: public, max-age=86400`.
- HTML `3.3.9` references `app.oldhash.js`.
- Release `3.4.0` ships `app.newhash.js`, yet browsers do not reload the HTML URL because it is still fresh in cache.
- Existing browsers never send an HTML request to Tomcat when reopening the page.

**Root cause:** The HTML entrypoint was cached far too long while its content at the same URL changes per release. This is not a Jasper or Servlet classloader bug. **Proper fix:** switch HTML policy to `no-cache` or a short TTL with reliable validators, keep long TTLs on hashed assets, and keep older assets available during transition windows.

In a variant of this incident, a CDN cached HTML `3.3.9` even though backend `3.4.0` emitted proper headers. That requires fixing the CDN policy, verifying edge responses, and executing controlled invalidation. Restarting Tomcat alone will not change what the CDN serves.

A third scenario: one cluster node lacked `app.newhash.js`, producing intermittent `404`s when browsers requested the new release's assets. The fix is synchronizing artifacts/routing, keeping versioned assets available on all backends, or serving from a unified static origin—not merely tweaking `Cache-Control`.

## 14. Safe Caching Implementation Checklist

1. Classify responses into immutable static resources, mutable fixed-URL static resources, HTML entrypoints, dynamic JSPs, public APIs, and private content.
2. Verify the actual handling route: `DefaultServlet`, Jasper JSP Servlet, controller, or proxy/CDN.
3. For content-hashed static assets, guarantee filenames change whenever bytes change before applying long `max-age` and `immutable`.
4. For HTML that changes per release, use a policy with proper refresh/revalidation and avoid uncontrolled long caching.
5. For sensitive data, use `no-store` combined with authentication/authorization; prevent shared caches from storing session-scoped responses.
6. Verify `ETag` and `Last-Modified` update when representations genuinely change, even across file copies and cluster nodes.
7. Ensure `If-None-Match`, `If-Modified-Since`, and `304` work properly, with no body sent on `304`.
8. For large files, test `Range`/`If-Range` and `206`/`416` responses if partial downloads are needed.
9. Evaluate `Vary` for content negotiation, compression, CORS, and any request headers that alter representations.
10. Inspect `Cache-Control`/`Expires`/`Vary` on the **final response** after CDN or reverse proxy traversal to prevent duplicate/conflicting headers.
11. During rolling/parallel deployments, ensure assets for every version receiving traffic remain accessible.
12. Use `curl` and DevTools to verify cache hits/misses, wire transfer sizes, backend load, and actual user-received versions.

## 15. Reference Documentation

- Apache Tomcat Default Servlet: https://tomcat.apache.org/tomcat-10.1-doc/default-servlet.html
- Apache Tomcat Resources Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/resources.html
- Apache Tomcat Context Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- HTTP Semantics, RFC 9110: https://www.rfc-editor.org/rfc/rfc9110
- HTTP Caching, RFC 9111: https://www.rfc-editor.org/rfc/rfc9111

`DefaultServlet` attribute names, `WebResourceRoot`, precondition handling, and mapping details can vary between Tomcat 9, 10.1, and 11. When configuring or troubleshooting production, consult documentation for **the exact Tomcat branch and patch level** running, and verify real behavior via HTTP requests and access logs.

## Conclusion

Cache headers and conditional requests help Tomcat serve static resources efficiently without resending unchanged bytes: **Cache-Control** governs storage and freshness; **ETag/Last-Modified** enable revalidation; **If-None-Match/If-Modified-Since** allow **304 Not Modified** responses; and **Range/If-Range** support partial transfers. Tomcat's `DefaultServlet` and `WebResourceRoot` handle serving and looking up resources, yet the container's internal cache is **not** the browser HTTP cache. Sustainable design caches content-hashed assets long-term, revalidates mutable HTML, and never caches sensitive data. When CDNs, proxies, or multiple nodes are involved, verify real responses at every layer instead of relying on a single header or WAR inspection.
