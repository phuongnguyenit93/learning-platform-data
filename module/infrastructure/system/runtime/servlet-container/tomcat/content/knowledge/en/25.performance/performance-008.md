# Compression, Static Resources, and CPU Cost

A Java web application running on Apache Tomcat can respond quickly on localhost yet feel sluggish for users on mobile networks, while CPU spikes sharply under high traffic. Two sets of decisions frequently evaluated in isolation are **HTTP content compression** and **serving static resources** such as CSS, JavaScript, images, fonts, or downloads. Both simultaneously affect bandwidth, transfer duration, I/O, CPU usage, caching, and Tomcat's serving capacity.

For instance, enabling gzip on large JSON responses can cut network bytes substantially, yet Tomcat burns CPU encoding payloads. Enabling gzip on JPEG or ZIP files that are already compressed only wastes CPU without shrinking size. An immutable, properly cached CSS file can be served straight from the browser or CDN cache so Tomcat **never handles the request at all**—often saving far more CPU than squeezing a few percent out of server-side processing. Conversely, caching dynamic HTML containing personal data as public content creates a security incident.

This lesson belongs to the **Performance** chapter of module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, set in operating Apache Tomcat as a Java web servlet container from Connectors and Servlets through reverse proxies, TLS, logging, and production troubleshooting. The focus is picking the right compression layer, organizing static assets, understanding **sendfile and caching**, and measuring real workloads. Config values are examples only; check your Tomcat/JDK/proxy versions, data sensitivity, and security rules before applying them.

## 1. Map of an HTTP Resource's Path

~~~mermaid
flowchart LR
    U["Browser / API client"] <--> E["CDN / edge cache"]
    E <--> P["Reverse proxy / TLS"]
    P <--> T["Tomcat HTTP Connector"]
    T --> D["DefaultServlet / static resources"]
    T --> A["Filter / Servlet / Framework"]
    D --> C["Internal WebResource cache"]
    C --> F["WAR / exploded directory / resource JAR"]
    A --> S["Service / database"]
    D --> R["HTTP response: headers + body"]
    A --> R
    R -->|"Compressed at Tomcat or proxy, if enabled"| P
~~~

Several distinct decisions exist:

1. **How is the resource produced?** Static files inside the WAR/web resources, or dynamic bodies built by a Servlet/framework?
2. **Which layer encodes the body?** Tomcat Connector, proxy/CDN, or application logic?
3. **Where can the resource be cached?** Tomcat's internal resource cache, browser, proxy/CDN, or application cache?
4. **Can copying through user space be avoided?** Sendfile for eligible static files.
5. **Is this file permitted to be served?** Access control, sensitive data, paths, MIME types, range requests, and HTTP policies.

Never treat **cache** as one monolithic property. Tomcat's internal resource cache trims server-side resource lookup overhead; browser/CDN HTTP caches eliminate requests reaching Tomcat altogether; Redis/app caches cut business computation without replacing HTTP caches. Each has its own lifecycle and trust boundary.

## 2. Performance Targets: Never Optimize a Single Metric

| Metric | What it measures | Relevance to compression/caching |
|---|---|---|
| Bytes transmitted | Bytes sent from server/edge to client | Compression shrinks payload when appropriate |
| Transfer duration | Time sending payload over the network | Crucial for large files and low bandwidth |
| TTFB | Time to first response byte | Can rise if buffering/compression delays flushing |
| p50/p95/p99 latency | Latency percentiles | Reflects CPU, network, and tail impact |
| Requests/s and concurrency | Traffic rate and parallel work | Compression costs more CPU as traffic scales |
| Process CPU cores | CPU actually consumed by Tomcat JVM | Spots compression overhead or other bottlenecks |
| GC/allocation and heap/RSS | Memory and garbage collection pressure | Buffers/caches/compression can grow footprint |
| Cache hit/miss/revalidation | Requests/bytes kept off the origin | Measures real cache effectiveness beyond headers |
| 2xx/304/4xx/5xx | Responses and errors | Confirms caching does not break logic or authz |
| Response correctness | Body, content type, encoding, access control | Mandatory prerequisite before optimizing |

**Higher compression is not always better.** Option A shrinking payloads 60% while raising CPU 80% can raise p99 or cap throughput once Tomcat turns CPU-bound. Option B shrinking payloads 45% with minimal CPU overhead may outperform under real traffic. Pick based on **CPU budget, bandwidth, latency, and scaling capacity**.

### A Simple Quantitative Example

Suppose an uncompressed JSON response is 200 KiB and gzip shrinks it to 50 KiB:

~~~text
Bytes saved      = 200 KiB - 50 KiB = 150 KiB
Reduction ratio  = 150 / 200 = 75%
Remaining ratio  = 50 / 200 = 25%
~~~

Yet that covers only the **payload** of one response. Wire bytes also include headers and TLS/protocol overhead, and a request might hit a 304 or local cache and skip downloading the body entirely. Compression and decompression CPU are also absent from that arithmetic. Always measure real traffic before concluding.

## 3. Content Compression in HTTP

For HTTP responses, clients advertise supported content codings via **Accept-Encoding**; servers can pick a supported encoding and declare it with **Content-Encoding**.

Client example:

~~~http
GET /orders/api/catalog HTTP/1.1
Host: app.example.com
Accept-Encoding: gzip, br
~~~

Server choosing gzip:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Vary: Accept-Encoding
Cache-Control: private, no-store

[gzip-compressed response representation]
~~~

`Accept-Encoding` declares capability; **servers are not required to pick the strongest coding**. If a proxy or Connector supports only gzip, it can return gzip even when the client also lists `br`. If compression criteria are unmet, the response uses identity (uncompressed). Always distinguish **Content-Encoding** (encoding the representation body) from **Transfer-Encoding** (HTTP/1.1 wire framing); they are not substitutes.

### Key HTTP Headers

| Header / status | Role | Pitfall |
|---|---|---|
| `Accept-Encoding` | Client advertises accepted content codings | Not a command forcing the server to gzip |
| `Content-Encoding` | Coding applied to the sent representation | Not synonymous with `Content-Type` |
| `Vary: Accept-Encoding` | Tells caches responses vary by request encoding | Wrong cache keys can serve gzip to unsupported clients |
| `Content-Type` | Media type, e.g., `text/css` or `application/json` | Used to decide whether to compress |
| `Content-Length` | Payload byte length per HTTP framing rules | Changes after compression or omitted when streaming |
| `ETag`, `Last-Modified` | Validators for cache revalidation | `ETag` must align with each encoded representation |
| `Cache-Control` | Governs whether HTTP caches store/reuse responses | Not the same as Tomcat's internal resource cache |
| `304 Not Modified` | Lets caches reuse a stored representation | Carries no body like `200` |
| `206 Partial Content` | Returns a byte range per HTTP rules | Never assume range responses will be gzipped |

**`Vary: Accept-Encoding`** is essential whenever servers/proxies serve both gzip and uncompressed variants, ensuring shared caches key variants properly. If content differs by `Authorization` or `Cookie`, apply proper caching policies too; varying on encoding alone **never protects private user data**.

### Byte Compression vs. Header Compression

In HTTP/2, HPACK (and in HTTP/3, QPACK) compresses **headers** at the protocol layer. It **does not replace `Content-Encoding` gzip/br** for HTML/CSS/JSON bodies. Enabling HTTP/2 on a Connector or proxy does not mean bodies are gzipped. Inspect actual response headers and wire bytes at each hop.

## 4. Content Types That Should and Should Not Be Compressed

| Content | Typical compressibility | Practical decision |
|---|---|---|
| Public HTML | Structured text, compresses well | Consider compressing at proxy or Connector |
| CSS/JavaScript | Text, compresses well | Compress + cache by versioned asset filename |
| JSON/XML | Text, compresses well if large enough | Compress above threshold; weigh CPU and sensitivity |
| Non-sensitive SVG | Text/XML, compresses well | Consider gzip/br with proper MIME type |
| Plain text | Compresses well if large enough | Compress when benefit > overhead |
| JPEG/PNG/WebP/AVIF | Already-compressed image formats | Usually skip additional HTTP compression |
| MP4/MP3/ZIP/GZIP/PDF | Typically already compressed or incompressible | Measure first; do not bulk-compress |
| Video streaming / large binaries | Needs stable ranges/streaming | Prefer CDN/delivery/proper byte ranges |
| Real-time SSE / streaming | Needs immediate flushing per event | Avoid buffering/compression that adds latency |
| HTML/JSON reflecting secrets | Compression side-channel risk over TLS | Evaluate security; consider disabling compression |

Do not decide purely from file extensions. Actual `Content-Type`, repetition, response latency, proxy behavior, and client support all matter. A tiny 300-byte JSON payload may not justify compression CPU even though JSON compresses well in general.

## 5. Compression at the Tomcat Connector

Tomcat's HTTP Connector supports response compression attributes, typically:

- **`compression`:** turns conditional compression off/on; verify modes supported by your version.
- **`compressionMinSize`:** minimum content size considered for compression when enabled.
- **`compressibleMimeType`:** list of media types eligible for compression.
- **`noCompressionUserAgents`:** compatibility exclusions by User-Agent.
- **`useSendfile`:** enables OS-level static file transfer optimization; interacts significantly with compression.

Example `server.xml` **snippet** for Tomcat behind an internal reverse proxy:

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           address="127.0.0.1"
           compression="on"
           compressionMinSize="2048"
           compressibleMimeType="text/html,text/plain,text/css,text/xml,text/javascript,application/javascript,application/json,application/xml"
           useSendfile="true" />
~~~

This is not a complete production Connector config; you still need timeouts, connection limits, TLS termination/trusted proxy rules, logging, thread pools, and network policies. `address="127.0.0.1"` fits only when the proxy shares the same network namespace/host; otherwise bind a proper private interface.

### Reading the Configuration

1. **`compression=on`**: Tomcat evaluates compressing responses meeting Connector, client, and content-type rules.
2. **`compressionMinSize=2048`**: illustrative 2,048-byte threshold; does not guarantee every response above 2,048 bytes gets gzipped.
3. **`compressibleMimeType=...`**: allowlist of media types worth compressing; must match the exact MIME sent.
4. **`useSendfile=true`**: Tomcat can serve eligible files via sendfile, and **responses served via sendfile typically bypass standard Connector compression**.

Do not confuse `compressionMinSize` with request body limits, multipart uploads, or `maxPostSize`. It governs **response compression**, unrelated to incoming request sizes.

### Common Misconceptions

- Enabling compression on the Connector **never forces clients to accept gzip** if `Accept-Encoding` omits it.
- If an app/Filter or proxy already applied `Content-Encoding`, another layer must not compress on top arbitrarily.
- If the reverse proxy compresses, also enabling compression on Tomcat can waste duplicate CPU or complicate cache variants.
- A `Content-Type` missing from the allowlist skips compression even for highly compressible JSON.
- Tomcat may skip compression on small, streaming, pre-compressed, special, or sendfile-served responses; verify with real requests.
- Editing `server.xml` generally requires restarting that Tomcat instance; redeploying a WAR will not update Connector settings.

When a specific response needs compression, **understand end-to-end behavior** instead of using forced compression globally. Forced modes (where supported) cannot fix clients that do not advertise decoding support.

## 6. Compress at the Reverse Proxy or in Tomcat?

Suppose a request travels:

~~~text
Browser -- TLS --> CDN --> Nginx -- internal HTTP --> Tomcat Connector --> Servlet
~~~

At least three places can apply HTTP response compression:

| Compression layer | Pros | Costs / risks |
|---|---|---|
| **Tomcat Connector** | Simple single-instance setup; covers Servlets and eligible static assets | Uses JVM/origin CPU, interacts with sendfile, depends on Connector/MIME |
| **Nginx/Ingress** | Offloads compression CPU from JVM, unifies edge caching/MIME rules | Proxy can bottleneck; must understand upstream `Content-Encoding`, buffering, caching |
| **CDN/edge** | Compresses near users, pairs with edge cache hits and global delivery | Needs cache-key policies, purging, private-data rules, coding compatibility |

There is no universal rule to "always compress at Nginx" or "always compress at Tomcat". Decide based on:

1. CDN and proxy cache hit ratios.
2. Which tier has spare vs. constrained CPU.
3. Where TLS termination and HTTP protocol upgrades actually occur.
4. Content types, payload sizes, network RTT, and client profiles.
5. Support for gzip/br variants and `Vary`/`ETag` handling.
6. Protection rules for responses carrying secrets, cookies, or auth-gated data.

### Nginx Proxy Gzip Example

~~~nginx
http {
    gzip on;
    gzip_min_length 2048;
    gzip_types text/plain text/css application/json
               application/javascript application/xml image/svg+xml;
    gzip_vary on;

    upstream tomcat_orders {
        server 127.0.0.1:8080;
    }

    server {
        listen 443 ssl;
        server_name app.example.com;

        # Require TLS/certificates, security, and other locations.
        location /orders/ {
            proxy_pass http://tomcat_orders;
            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
        }
    }
}
~~~

This is an illustrative snippet, not a full Nginx production config. Nginx applies its own rules for HTTP version, body size, caching, proxied responses, and existing `Content-Encoding`. **`gzip_types` alone does not control every type** (`text/html` is handled specially). Check your version's docs and test with real requests.

When **the proxy owns compression**, turn off compression on Tomcat's backend Connector so the proxy receives uncompressed bodies and picks the optimal coding. Never assume proxies decompress Tomcat's gzip just to re-compress to `br`. If a CDN already compresses and caches at the outermost edge, evaluate whether proxy compression adds value.

### Never Compress Twice

An already-gzipped body must never be gzipped a second time while claiming only one encoding layer. Even though HTTP permits stacked codings in headers if ordered properly, ordinary web apps rarely need double compression and it breaks decoders easily.

Operational rule: **one layer owns final content coding**, while other layers respect `Content-Encoding`, `Accept-Encoding`, `Vary`, and security policies. Inspect both direct backend and public edge responses before changing settings.

## 7. Tomcat Static Resources: `DefaultServlet` and `WebResourceRoot`

Tomcat typically uses **`DefaultServlet`** to serve static web app files: static HTML, CSS, JavaScript, images, fonts, and permitted downloads. It does not handle every Spring MVC/Jakarta Servlet response; URLs mapped to framework/controller servlets take their own code paths.

Example WAR:

~~~text
orders.war
  index.html
  assets/
    app.8c2d7f.js
    styles.71aa02.css
    icon.4d5a1e.svg
  WEB-INF/
    web.xml
    classes/
    lib/
~~~

Public resource URLs might be:

~~~text
/orders/index.html
/orders/assets/app.8c2d7f.js
/orders/assets/styles.71aa02.css
~~~

**`WEB-INF` and `META-INF` inside a web application are never served as public static files** per Servlet container rules. Conversely, anything inside public asset folders must be treated as downloadable over HTTP; never place secrets, internal config files, sensitive source maps, or keys there.

### `WebResourceRoot` and Resource Lookup

Tomcat uses **Web Resources** to abstract files inside exploded WARs, packaged WARs/JARs, and configured overlays. `DefaultServlet` reads files through this layer; the container can cache resource metadata/contents internally to avoid repeated filesystem checks and disk reads.

This is **Tomcat's internal cache**, distinct from browser/CDN caches:

- Tomcat's resource cache still requires requests to hit the JVM.
- Browser/CDN cache hits avoid sending requests to Tomcat altogether.
- Servlets still apply HTTP headers, conditional GETs, auth checks, and other logic.
- When redeploying, resources change; invalidation follows Context lifecycle and cache settings.

Never confuse "cached inside Tomcat" with "clients will not re-download the file". Those belong to completely different layers.

### Context Resource Cache Example

~~~xml
<Context>
    <Resources className="org.apache.catalina.webresources.StandardRoot"
               cachingAllowed="true"
               cacheMaxSize="10240"
               cacheObjectMaxSize="512"
               cacheTtl="5000" />
</Context>
~~~

This is an example `Context` `Resources` block, not a complete config for every WAR. Illustrative values follow Tomcat `WebResourceRoot` conventions (e.g., KiB for size caps and milliseconds for TTL); **verify units, valid ranges, and version support**. Never put this inside `<Connector>`, and never mistake it for HTTP `Cache-Control`.

Too small a cache lowers hit rates; too large a cache eats RAM and competes with Java heap/native buffers or other workloads. For large static assets, consider offloading them to a CDN/object storage rather than caching everything in Tomcat's resource cache.

## 8. Optimizing File Delivery with `sendfile`

**Sendfile** is an OS/Connector mechanism for transferring file contents to sockets efficiently in eligible cases, cutting copies through Java user space and saving CPU. It is particularly useful for **sufficiently large directly served static files**.

~~~mermaid
flowchart TD
    REQ["GET static asset"] --> S{"Eligible for sendfile?"}
    S -->|Yes| K["Connector / OS file-to-socket path"]
    S -->|No| J["Read resource via Java/Servlet path"]
    K --> O["HTTP response"]
    J --> G{"Compression policy applies?"}
    G -->|Yes| Z["Content-Encoding: gzip"]
    G -->|No| I["Uncompressed body"]
    Z --> O
    I --> O
~~~

In supported configs, Tomcat `DefaultServlet` and Connectors collaborate to use sendfile on eligible files. However, **sendfile and compression usually do not run together on the same file path**: when sendfile handles a response, the Connector normally skips dynamic gzip compression.

### When Sendfile Makes Sense

- Serving images, binaries, or large static files that gain little from gzip.
- Reducing CPU spent copying file bytes through the JVM.
- Files sit on an eligible filesystem and the Connector/protocol supports sendfile.
- Network/OS capacity is healthy and static download throughput needs a boost.

### When Sendfile Is Unsuitable or Bypassed

- Content is dynamically generated by the app rather than an eligible static resource.
- Responses require Java-path transforms or on-the-fly compression.
- The active Connector, TLS implementation, or filesystem does not support that optimization.
- Files fall below the size threshold where `DefaultServlet`/Connector triggers sendfile.
- Special range/response cases fall outside the optimized sendfile path.

Never assume **`useSendfile=true` means every file uses zero-copy**. Actual behavior depends on protocol handler, TLS termination, OS, resource storage path, and Tomcat version.

### Testing the Sendfile vs. Gzip Trade-Off

Suppose Tomcat serves a 200 KiB JavaScript bundle:

1. Via sendfile, Tomcat can send it **uncompressed**, using minimal transfer CPU but more bandwidth.
2. Via compression, it shrinks to ~60 KiB, cutting load time on slow networks while adding origin CPU and buffering.
3. If a CDN caches and compresses it near users, Tomcat CPU disappears on cache hits either way.

Measure file size, CPU, latency, and throughput under each mode and inspect response headers. Never turn off `useSendfile` globally across services just because one CSS file wasn't gzipped.

## 9. Precompressed Assets and Representation Variants

When static files are built ahead of time, you can emit **precompressed files** (such as `.gz` or `.br`) to avoid compressing repeatedly per request. Supporting versions of Tomcat `DefaultServlet` can serve precompressed resources when configured; reverse proxies/CDNs commonly support this too.

Example build artifacts:

~~~text
assets/app.8c2d7f.js       # Identity representation
assets/app.8c2d7f.js.gz    # Gzip-compressed representation
assets/app.8c2d7f.js.br    # Brotli-compressed representation
~~~

When a client accepts gzip and the server picks the `.gz` file, the client URL stays `/assets/app.8c2d7f.js`, while the response carries:

~~~http
Content-Type: application/javascript
Content-Encoding: gzip
Vary: Accept-Encoding
~~~

Rules:

- Identity and compressed files **must match the exact same content/version**.
- Serve the original resource's MIME type and `Content-Encoding`, never treating `.gz` as the media type of JavaScript.
- Respect `Accept-Encoding`, `Vary`, cache keys, and per-variant validators.
- Whenever deploying a new asset, regenerate all variants; never leave stale `.gz`/`.br` files beside a new identity file.
- Verify **your exact Tomcat `DefaultServlet` version's** support, config syntax, and preference order across `br`/gzip/identity.

Precompression does not mean Tomcat Connector gains a built-in Brotli encoder for dynamic responses. You can **serve precompressed Brotli files** while Connector dynamic responses still use gzip. Those are two separate capabilities.

### Example `DefaultServlet` Config in `web.xml`

In Tomcat versions supporting this init-param, `DefaultServlet` can serve precompressed static assets:

~~~xml
<servlet>
    <servlet-name>default</servlet-name>
    <servlet-class>org.apache.catalina.servlets.DefaultServlet</servlet-class>
    <init-param>
        <param-name>precompressed</param-name>
        <param-value>true</param-value>
    </init-param>
    <load-on-startup>1</load-on-startup>
</servlet>
~~~

This is an **illustrative snippet**, not a complete `web.xml`: `DefaultServlet` definitions and mappings depend on Context and Tomcat's global `conf/web.xml`. Never add duplicate servlet declarations carelessly if inheriting defaults or if a framework already maps static paths. Verify `precompressed` init-param support and formats on your exact Tomcat version, testing both compressed-capable and identity-only requests.

## 10. HTTP Caching for Static Resources

HTTP caching uses response headers so clients, browsers, or CDNs decide whether to **store responses, reuse them, or revalidate versions**. For popular assets, the fastest path is a **client/edge cache hit**, because the request never traverses Proxy → Tomcat → `DefaultServlet`.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant E as CDN / reverse proxy
    participant T as Tomcat
    B->>E: GET /assets/app.8c2d7f.js
    E->>T: Cache miss -> GET asset
    T-->>E: 200 + Cache-Control + body
    E-->>B: 200 + body, cache response
    Note over B,E: Next request within freshness window
    B->>E: GET asset (if browser lacks a fresh local copy)
    E-->>B: Cache hit 200, no call to Tomcat
~~~

If the browser already holds a **fresh local copy**, it may skip the network request entirely. If cached content is stale yet has validators, it sends a conditional request and receives **304 Not Modified**. These cases save different amounts of CPU and bandwidth.

### Key `Cache-Control` Directives

| Directive | Practical meaning | Notes |
|---|---|---|
| `public` | Response may be stored in shared caches per HTTP rules | Never use for sensitive private data |
| `private` | Only private caches (e.g., browser) may store, not shared caches | Does not mean zero local storage on the device |
| `no-cache` | Caches may store, but must revalidate before reuse | **Does not mean "do not store"** |
| `no-store` | Caches must not store the response per HTTP policy | Use for sensitive data when appropriate |
| `max-age=3600` | Freshness lifetime of 3,600 seconds | Does not guarantee the file stays cached a full hour |
| `s-maxage=3600` | Freshness for shared caches per HTTP semantics | Never replaces authorization checks |
| `immutable` | Hints representation never changes within freshness lifetime | Suits content-fingerprinted assets |
| `must-revalidate` | Once stale, must revalidate strictly per spec rules | Not the same as `no-store` |

A versioned, immutable static URL might return:

~~~http
HTTP/1.1 200 OK
Content-Type: text/css
Cache-Control: public, max-age=31536000, immutable
ETag: "styles-71aa02"
Vary: Accept-Encoding
~~~

If files **lack fingerprints/versions in their URL** yet change across deploys, long caching + `immutable` leaves users stuck on stale bundles. Cache policies must therefore pair with **filename versioning**, not just `.css` or `.js` extensions.

### HTML Entrypoints Should Differ from Static Assets

An SPA's `index.html` references `app.8c2d7f.js`. Caching `index.html` too long without revalidation prevents browsers from discovering new bundles; conversely, updating HTML immediately while deleting old assets too soon causes 404s when open tabs load lazy chunks.

Reference design:

~~~text
/orders/index.html
  Cache-Control: no-cache

/orders/assets/app.8c2d7f.js
  Cache-Control: public, max-age=31536000, immutable

/orders/api/account
  Cache-Control: private, no-store
~~~

- **`index.html`:** stored by caches, yet must revalidate to pick up new releases.
- **Hashed assets:** get a new URL whenever bytes change, allowing long caching while retaining old assets long enough for active tabs.
- **Account APIs:** excluded from shared caches; e.g., `no-store` for sensitive personal data.

These headers represent **policy**, not defaults Tomcat generates automatically. Enforce them via Servlets/Filters, `ExpiresFilter`, reverse proxies/CDNs, or framework settings.

## 11. `ETag`, `Last-Modified`, and HTTP 304

Two common validator headers:

- **`ETag`**: identifies a representation version using a server-defined mechanism. Comes in **strong** and **weak** forms.
- **`Last-Modified`**: timestamp of last resource change; limited time resolution and not equivalent to a content hash.

First request:

~~~http
HTTP/1.1 200 OK
Content-Type: text/css
ETag: "css-71aa02"
Last-Modified: Sat, 28 Nov 2026 08:00:00 GMT
Cache-Control: no-cache

body { font-family: sans-serif; }
~~~

Subsequent client revalidation:

~~~http
GET /orders/assets/styles.css HTTP/1.1
Host: app.example.com
If-None-Match: "css-71aa02"
~~~

If the representation still matches the validator, the server returns:

~~~http
HTTP/1.1 304 Not Modified
ETag: "css-71aa02"
Cache-Control: no-cache
~~~

**304 is not a zero-CPU cache hit**: requests can still hit Tomcat to check metadata/`ETag`, merely skipping sending the large body. A browser fresh-cache hit avoiding network calls entirely saves much more. CDNs also handle origin revalidation per their own rules.

### `ETag` and Content-Encoded Variants

Gzip and identity representations have **different bytes**. Validators, `Content-Encoding`, and `Vary` must stay consistent with HTTP semantics. In particular, **strong `ETag`s** must not treat two byte-different representations as byte-for-byte identical. Tomcat/proxies or frameworks may generate distinct `ETag`s or handle weak/strong validators per specification.

If a cache serves the wrong variant (e.g., an identity-only client receives gzipped bytes), inspect **`Content-Encoding`, `Vary`, `ETag`, cache keys, and which layer produced the response** rather than looking only at Java code.

### Conditional Requests and Updated Resources

After deploying new code or updated assets, the server should return 200 with the new body and validator instead of 304. If clients keep receiving 304 for changed content, validators failed to update, cache metadata is stale, or traffic hits nodes running mixed versions. Compare build hashes/`ETag`s per node.

## 12. Using `ExpiresFilter` for Static Content Cache Headers

Tomcat includes **`ExpiresFilter`** to emit expiration/cache headers based on content type and config rules. This helps manage caching inside the web app before offloading everything to a proxy/CDN.

Example fragment in an application's `web.xml`:

~~~xml
<filter>
    <filter-name>ExpiresFilter</filter-name>
    <filter-class>org.apache.catalina.filters.ExpiresFilter</filter-class>
    <init-param>
        <param-name>ExpiresByType text/css</param-name>
        <param-value>access plus 1 month</param-value>
    </init-param>
    <init-param>
        <param-name>ExpiresByType application/javascript</param-name>
        <param-value>access plus 1 month</param-value>
    </init-param>
</filter>

<filter-mapping>
    <filter-name>ExpiresFilter</filter-name>
    <url-pattern>/assets/*</url-pattern>
</filter-mapping>
~~~

This snippet illustrates a public assets route. **`ExpiresFilter` does not add filename fingerprints** and does not automatically set `immutable`, so it is not a complete cache-busting solution by itself. One month is just a syntax example; versioned assets can take longer TTLs, whereas unversioned resources need stricter revalidation.

### Items to Verify

1. Does the actual MIME returned by `DefaultServlet` or the framework match `ExpiresByType`?
2. Does `/assets/*` match Context-relative paths and mappings properly?
3. Does another Filter, framework, or proxy overwrite `Cache-Control`/`Expires`?
4. Could private files accidentally sit under `/assets/*` and receive public cache headers?
5. Are `Content-Encoding` and `Vary` properly set on compressed variants?
6. When deploying updates, do asset URLs change via fingerprints rather than reusing old URLs?

On many stacks, rules in Nginx/CDN or the app framework are simpler; choose **one clear owner** for HTTP caching policy.

## 13. Separating Tomcat's Cache from Proxy/CDN Caches

| Cache | Cached unit | Benefit | When inconsistencies arise |
|---|---|---|---|
| Tomcat `WebResource` cache | Resource metadata/content inside one Context | Cuts lookup and resource I/O | Redeploys/file updates, TTL, cache memory pressure |
| Application data cache | Objects or business computation results | Cuts DB/downstream work | Invalidation, freshness, tenant isolation |
| Reverse proxy cache | HTTP response representation by cache key | Cuts requests hitting Tomcat | `Cookie`/`Authorization`, `Vary`, routes and keys |
| CDN/edge cache | HTTP response near clients | Cuts origin load and RTT | Purging, stale variants, regional differences |
| Browser HTTP cache | Representation stored at client | Eliminates network roundtrips | Cache policy and unversioned URLs |

For example, a CSS file cached by the browser for one year triggers zero requests to Tomcat during its freshness window—regardless of whether Tomcat's `WebResource` cache is 5 seconds or 5 minutes. Conversely, when browsers send conditional requests, Tomcat's internal cache speeds up metadata checks while still processing HTTP requests.

Never lump all layers under one unlabeled metric named `cache_hit`. A CDN cache hit impacts origin request rate completely differently from Tomcat's internal resource cache hit.

### Shared Caches and Personal Data

HTML/JSON tied to a user, session, role, or tenant needs appropriate policies. **Never** assume a file is publicly cacheable just because `DefaultServlet` served it: a static file could be generated per user or hold secrets.

When responses involve `Authorization` or `Set-Cookie`, shared caches must follow HTTP caching rules and organizational security policy. Never force `public` just to "boost cache hits" on authorized routes. Always test with two distinct users/tenants to prove zero cross-user leakage.

## 14. Static Asset Naming and Deployment Strategy

A standard pattern for modern web apps is **content-hashed filenames**:

~~~text
Build v1:
  index.html -> /assets/app.8c2d7f.js
  app.8c2d7f.js

Build v2:
  index.html -> /assets/app.a91c33.js
  app.a91c33.js
~~~

When asset bytes change, the filename changes too. Browsers keep old cached files without colliding with new versions, giving:

- Long `Cache-Control` `max-age` without blocking frontend updates.
- Fewer origin requests and fewer 304s.
- Clear identification of which build produced which file during debugging.
- Easy offloading of assets to CDNs or object storage independent of Tomcat restarts.

### Safe Rollout Sequence

1. Build HTML and hashed asset bundles from the same version.
2. Upload/deploy **new assets first**, keeping old assets reachable for a transition window.
3. Verify every node/CDN routes to the required asset versions.
4. Then publish the new HTML referencing the new hashed filenames.
5. Verify browser reloads, long-lived tabs, lazy-loaded chunks, and rollback behavior.
6. Remove old assets only according to retention/cache TTL policies and real client needs.

**Never keep one unchanging URL for updated content while tagging it `immutable` for a year.** Nor should you rely on "purging the whole CDN" every release when versioned URLs avoid that risk.

### Source Maps and Internal Files

`.map` files aid frontend debugging yet expose source code, directory structure, and internal strings. Never publish production source maps in public webroots unless security policy allows it; upload them privately to protected error-tracking systems instead. Also ensure `.env`, backup WARs, credential files, and sensitive metadata are never served as static assets.

## 15. HTTP Ranges, Large Downloads, and Media Streaming

Downloading large binaries or videos often relies on **Range requests**, letting clients fetch byte slices and resume after disconnects. HTTP servers reply **`206 Partial Content`** with `Content-Range` and related headers when ranges are accepted.

Illustrative example:

~~~http
GET /orders/files/manual.pdf HTTP/1.1
Host: app.example.com
Range: bytes=0-1023
~~~

Partial response:

~~~http
HTTP/1.1 206 Partial Content
Content-Range: bytes 0-1023/8192
Content-Length: 1024
Accept-Ranges: bytes
Content-Type: application/pdf

[1024 bytes of the selected representation]
~~~

**Combining Range requests with compression requires extreme care**: byte ranges index the selected representation's bytes, while compression alters byte layout and length. Never slap gzip onto every 206 expecting clients to resume cleanly. Tomcat/`DefaultServlet` and proxies handle ranges specifically; always test resume/download behavior and `Content-Range`.

For large compressed archives or media, use a delivery layer designed for ranges, caching, and streaming rather than forcing dynamic gzip in Tomcat. When files require authentication/authorization, enforce **authorization on every download request**, including subsequent range requests.

## 16. Security in Compression and Caching

HTTP optimizations must never weaken data boundaries, especially in Tomcat apps using `HttpSession`, cookies, or user-scoped JSON.

### Compression Side Channels

Compression makes ciphertext lengths vary with repetition between attacker-controlled input and secrets inside the same response. Under certain conditions, measuring compressed HTTPS response lengths creates a **compression side channel** (such as techniques associated with BREACH).

This does not mean "HTTPS + gzip is always unsafe" or "disable compression everywhere". Evaluate:

1. Does the response reflect secrets/tokens/CSRF values alongside attacker-controlled input?
2. Can an attacker trigger many similar responses and observe ciphertext lengths?
3. Does the secret rotate frequently enough, or can it be kept out of the representation?
4. Can mitigations separate secrets from attacker-controlled content, avoid token reflection, apply proper randomization, and limit request rates?

Where risk applies, consider **disabling HTTP compression on those sensitive responses** or redesigning payloads not to mix secrets with attacker-controlled input. Turning compression off app-wide without analysis wastes bandwidth without fixing other side channels.

### Cache Poisoning and Cross-User Data Leaks

A proxy/CDN can accidentally cache user A's response and serve it to user B if cache keys and caching rules are misconfigured. Check:

- Does the response depend on `Cookie`, `Authorization`, role, language, tenant, or `Host`?
- Does the cache key include every input **that actually alters the representation**?
- Is shared caching permitted by HTTP caching semantics and organizational policy?
- Does a broad rule force public caching on `/orders/*` and inadvertently catch `/orders/api/account`?
- Is `Vary` applied properly for `Accept-Encoding` and other relevant headers?
- Could an attacker manipulate headers/URLs to poison a cached response?

Never assume a response is public just because it lacks `Set-Cookie`. JSON responses can carry private user data without setting new cookies.

### Static Resource Paths and Access Control

`DefaultServlet` should serve only intended public resources. Verify:

- No secret files or restricted source maps sit in public static folders.
- Directory listings are disabled in production unless explicitly required.
- User-uploaded storage is never mapped directly into public webroots without authorization checks.
- File extensions alone are never trusted for content validation or `Content-Type`.
- `Content-Disposition` and MIME policies protect browsers from executing untrusted uploaded content.
- Proxy rewrite rules cannot expose paths outside intended routes.

Caching and sendfile are **optimizations applied after authorization**, never shortcuts bypassing access checks.

## 17. Cost Model: Trading Bandwidth for CPU

Evaluate performance against **load and response-size distributions**, not a single file.

Suppose an average JSON endpoint shows:

~~~text
Response identity:       180 KiB
Response gzip:            45 KiB
Savings:                 135 KiB / response
Origin load:             300 responses/second
Extra compression CPU:   0.6 ms CPU / response
~~~

Network savings before protocol overhead:

~~~text
135 KiB x 300/s = 40,500 KiB/s
               ~= 39.55 MiB/s
~~~

CPU cost:

~~~text
0.6 ms CPU x 300/s = 180 ms CPU / s
                   = 0.18 CPU cores average
~~~

That trade-off looks favorable: saving ~39.6 MiB/s for 0.18 CPU cores. Yet this is strictly arithmetic. **CPU per response is not constant**: it depends on payload content, compression library, JDK, compression level, buffer sizes, concurrency, GC load, and delivery path.

Crucially, with a 95% CDN cache hit ratio, only 5% of requests hit origin, completely changing Tomcat's CPU/bandwidth math. Always use **actual origin request rates**, not pre-CDN page views or client hits.

### What to Measure When Enabling Gzip

- Distribution of **`Content-Type` and response sizes** per route.
- Gzip/identity ratio distribution across sizes, not a single sample.
- Process CPU time/second, throttling, GC, and heap/allocations.
- TTFB, p95/p99 response latency, and throughput at identical RPS.
- Egress bytes at Tomcat, proxy, and CDN (which differ due to cache hits).
- Cache hit ratio, 304 ratio, and revalidation overhead.
- Share of clients without gzip/br support or issuing range/streaming requests.

If CPU is already saturated, origin compression can reduce sustainable RPS; offloading compression to proxies/CDNs or using precompressed assets may work better. If bandwidth is scarce and CPU has headroom, origin gzip can be worthwhile.

## 18. Fair Benchmarking Methodology

To compare two configurations, hold other factors steady:

| Factor | Why hold it steady? |
|---|---|
| Requests/s or concurrency | Never compare CPU at 100 rps against CPU at 1,000 rps and blame gzip |
| Payloads and media types | Compressible vs. incompressible payloads behave vastly differently |
| Cache state | Browser/CDN hits can skip Tomcat entirely |
| JDK/Tomcat/proxy versions | Changing implementations alters many things besides compression |
| TLS/HTTP versions | HTTP/1.1 vs. HTTP/2 and TLS termination carry different costs |
| CPU quota, memory limits, placement | Cgroup throttling or noisy neighbors skew comparisons |
| Keep-alive and connection pools | Extra TCP/TLS handshakes add CPU unrelated to gzip |
| OS page cache and disk I/O | Cold vs. warm files skew sendfile/static tests |
| Logging/debug verbosity | `DEBUG` logging can burn huge CPU/disk |
| Warm-up/JIT/GC | Java throughput shifts once warmed up |

Practical workflow:

1. Pick representative routes: HTML, hashed CSS/JS, large/small JSON, images, downloads, and sensitive APIs.
2. Measure a baseline at steady load with current compression; record process CPU, egress bytes, p95/p99, and cache hits.
3. Change **one variable**: enable gzip at the Connector, move gzip to the proxy, or adjust sendfile/caching policy.
4. Warm up the application and caches consistently.
5. Repeat runs, capturing metrics in aligned windows and checking variance.
6. Separate **cache-miss** tests from **cache-hit** tests rather than blending them into one murky score.
7. Verify correctness: decoded bodies, headers, MIME types, `Vary`, `ETag`, auth, ranges, and cache invalidation.
8. If beneficial and safe, canary roll out and watch production telemetry.

Never rely on sequential localhost benchmarks to prove peak-concurrency or real-network behavior. Benchmark only in authorized environments with quotas, stop conditions, and non-sensitive data.

### Where to Measure CPU

Metric sources might include:

~~~text
OS:       process CPU time, cgroup throttling, RSS, network bytes
JVM:      GC pauses, heap/allocations, threads
Tomcat:   request count, processing time, busy/current threads, connections
Proxy:    upstream response time, bytes sent, gzip/cache status if exposed
CDN:      cache hit/miss, egress, origin fetches
Client:   TTFB, transfer size, complete response time
~~~

Never convert a tool's `%CPU` into cores without checking its denominator; multi-core process CPU often exceeds 100% when 100% equals one core.

## 19. Inspecting HTTP Headers and Payloads with `curl`

To verify gzip actually runs, compare **two real GETs** rather than `HEAD`: endpoints can handle `HEAD` differently or omit compression/headers due to middleware.

### Identity Request (Uncompressed)

~~~bash
curl --silent --show-error \
  -H 'Accept-Encoding: identity' \
  -D headers-identity.txt \
  -o response-identity.bin \
  https://staging.example.com/orders/assets/app.8c2d7f.js
~~~

### Gzip Request (Saving Wire Representation)

~~~bash
curl --silent --show-error \
  -H 'Accept-Encoding: gzip' \
  -D headers-gzip.txt \
  -o response-gzip.bin \
  https://staging.example.com/orders/assets/app.8c2d7f.js
~~~

In the second command, sending `Accept-Encoding` **without `--compressed`** saves the encoded wire body as received, letting you compare byte sizes:

~~~bash
wc -c response-identity.bin response-gzip.bin
~~~

Read `headers-identity.txt` and `headers-gzip.txt` to check **HTTP status, `Content-Encoding`, `Vary`, `Cache-Control`, `ETag`, `Content-Type`**, and redirects. A gzip request may still receive identity if the server chose not to compress; never assume `response-gzip.bin` is compressed solely from its filename.

### Viewing Gzip as a Decoding Client

~~~bash
curl --silent --show-error --compressed \
  --dump-header - \
  --output /dev/null \
  --write-out 'http=%{http_code} total=%{time_total}s ttfb=%{time_starttransfer}s\n' \
  https://staging.example.com/orders/assets/app.8c2d7f.js
~~~

`--compressed` advertises supported codings and **automatically decompresses** matching responses. Thus never treat `--compressed` output size as wire bytes. To verify decoded payload integrity, run checksums on known test fixtures.

### Testing Conditional GET

Given a previously observed `ETag`:

~~~bash
curl --silent --show-error \
  -H 'If-None-Match: "etag-value-from-response"' \
  -D - -o /dev/null \
  https://staging.example.com/orders/assets/app.8c2d7f.js
~~~

Replace the placeholder with the **real `ETag`** including proper quotes, and pass matching representation headers if validators depend on encoding. `304` returns only when validators match and content is unchanged. For hashed assets with long `max-age`, browsers skip conditional requests until representations go stale.

### Comparing Public Edge vs. Backend Direct

Where infrastructure allows, send the same request to the internal backend and the public URL. Differences in `Content-Encoding` or `Cache-Control` expose proxy/CDN rewrites. Since direct backend tests can alter `Host`, scheme, client IP, and routing, match conditions closely and **test only within authorized networks**—never expose the backend publicly bypassing WAF/auth.

## 20. Common Misconfigurations and Isolation Table

| Symptom | Hypothesis | Evidence to collect |
|---|---|---|
| Gzip enabled yet no `Content-Encoding` returned | Client lacked gzip support, MIME/size ineligible, sendfile, proxy, or already compressed | `Accept-Encoding`, `Content-Type`, status/size, Connector config, per-hop headers |
| Large JS not gzipped while JSON is | JS served via sendfile; JS MIME missing from allowlist; different proxy rule | URL route, static servlet, sendfile eligibility, `compressibleMimeType` |
| Gzip shrinks bytes yet p99 rises | CPU/GC/buffering/compression overhead or lower cache hit rate | Process CPU cores, GC, TTFB, cache hits at constant RPS |
| Browser gets garbage or decode errors | Wrong `Content-Encoding`, cache serving wrong variant, double compression | `Vary`, raw bytes, `Content-Encoding`, proxy/CDN cache keys |
| CSS/JS re-downloaded every load | Short cache TTL, changing URLs, `Cache-Control: no-store`, cache bypass | Browser Network/size, `Cache-Control`, `ETag`, CDN hits |
| Many 304s yet origin CPU stays high | Browsers revalidate every load, cache misses, or origin validator checks | Conditional GET rate, origin request count, revalidation time |
| Users still see old UI after release | Unversioned HTML/JS with long TTL, unsynced CDN purge/rollout | `Cache-Control`, asset hashes, CDN age, `ETag`, HTML build ID |
| Some clients get 404 on lazy JS chunks | Old assets deleted while open tabs still reference them | HTML version, chunk URLs, retention of prior assets |
| Large downloads fail to resume | `Range`/`If-Range`/`Content-Encoding` mismatch or proxy lacks support | 206, `Content-Range`, `ETag`, encoded vs. identity variant |
| Private files served publicly despite login | Static path or CDN cache bypassing authorization | Route mapping, ACLs, cache policy, two-user test |
| Large files load fast yet CPU didn't drop as expected | Sendfile not actually active or bottleneck is TLS/proxy/disk | Connector/protocol handler, OS/filesystem, CPU profile |
| Gzip disabled on Tomcat yet clients still get gzip | Compressed at Nginx/CDN or served precompressed | Backend/public headers, proxy config, cache status |

**Never diagnose purely from browser DevTools.** A small "transferred" size in DevTools can reflect browser caching, HTTP compression, HTTP/2 header compression, or browser accounting. Inspect network status, cache source, and actual response headers.

## 21. Scenario A: Global Gzip Drives CPU Too High

**Context:** An orders system on Tomcat serves JSON APIs and static assets. After enabling Connector compression, egress drops 30%, yet peak p99 latency jumps from 250 ms to 620 ms.

Hypothetical observations:

~~~text
Origin requests/s:        900 -> 900 (unchanged)
Origin egress:            down 30%
Tomcat process CPU:       2.8 -> 3.8 cores
Pod CPU limit:            4 cores
CPU throttling:           rose significantly
GC pauses:                rose slightly
p99 latency:              250 -> 620 ms
~~~

**Assessment:** Gzip may be consuming most remaining CPU headroom, pushing the process to its quota and causing queueing/throttling—while verifying that workload, downstream latency, deployments, and cache behavior did not shift concurrently.

**Remediation:**

1. Compare identical routes, response sizes, and cache-hit ratios before/after.
2. Profile per-thread CPU in an authorized environment to confirm compression dominates CPU.
3. Raise `compressionMinSize`, restrict to high-value MIMEs, or disable compression on sensitive/already-compressed payloads.
4. If proxies/CDNs have spare CPU, offload gzip to the proxy or use precompressed static assets.
5. Re-test at peak RPS, weighing p99 alongside egress and CPU cost.
6. Canary before full rollout with quick Connector/proxy rollback.

**Never raise `maxThreads` indefinitely** for CPU quota saturation: extra workers worsen CPU/heap contention. If app code is already CPU-bound, optimize code and capacity before deciding where to compress.

## 22. Scenario B: JS Not Compressed Despite Large Size

**Context:** `/orders/assets/app.js` has `Content-Type: application/javascript`, size 300 KiB, client sends `Accept-Encoding: gzip`, and Connector sets `compression=on`. JSON APIs gzip cleanly, yet JS returns identity.

Primary hypotheses:

- `DefaultServlet`/Connector uses **sendfile** for large JS, bypassing the compression path.
- Actual MIME is `text/javascript` while `compressibleMimeType` lists only `application/javascript`, or vice versa.
- JS is served by a different proxy/CDN rule.
- Upstream/app already set `Content-Encoding`/representation.
- Response falls under another version-specific Tomcat compression exclusion.

Workflow:

1. Capture full **GET** response headers with `Accept-Encoding: gzip` and `identity`.
2. Inspect actual `Content-Type`, response size, status, and backend origin.
3. Confirm whether the file goes through `DefaultServlet` or a controller/resource handler.
4. Check sendfile path and version-specific `useSendfile` settings on Connector/`DefaultServlet`.
5. Test two controlled options: proxy compression or precompressed assets; if needed, test adjusting the sendfile threshold in staging.
6. Measure CPU, egress, and throughput under identical load.

Never disable sendfile Tomcat-wide in production just because one JS file bypassed gzip. Serve HTML/CSS/JS via CDN or precompression while keeping sendfile for large downloads.

## 23. Scenario C: One-Year CSS Cache Blocks Release Updates

**Context:** Operators set `Cache-Control: public, max-age=31536000, immutable` on all `.css`/`.js` files while the frontend still uses unhashed `/assets/app.js` and `/assets/styles.css`. After deploying, users keep loading stale bundles.

**Cause:** Browsers/CDNs are explicitly entitled to reuse cached copies throughout the freshness window because the server declared the content immutable. Deploying new bytes at the same URL will not force client caches to reload.

**Sustainable fix:**

1. Build assets with **content hashes in filenames** and update HTML references.
2. Cache versioned assets long-term; revalidate HTML entrypoints frequently or per policy.
3. Keep old assets available across transition windows so open tabs can still fetch lazy chunks.
4. Verify CDN cache policies, `Vary`, and release ordering.
5. Test deploys and rollbacks across two versions in staging, never relying on browser hard-refresh.

Purging old URLs may mitigate temporarily if supported, yet purging never replaces versioned URLs and risks origin traffic spikes.

## 24. Scenario D: Public Cache Leaks Personal Responses

**Context:** A CDN rule covers `/orders/*` to raise cache hits. It accidentally matches `/orders/api/me`, which returns JSON with names and order history keyed by cookie/session. User B receives User A's representation.

This is a **critical security incident**, not merely a performance bug. Actions:

1. Isolate and disable shared caching on all routes carrying user/tenant-scoped data.
2. Invalidate or purge affected cached representations per incident procedures.
3. Inspect logs/cache keys to scope improper disclosures per privacy policy.
4. Enforce `Cache-Control` such as `private`/`no-store` on sensitive responses, ensuring origin and edge honor it.
5. Add regression tests using two separate accounts/tenants and distinct sessions.
6. Switch cache rules to explicit route allowlists instead of broad wildcards covering APIs.

Never treat `Vary: Accept-Encoding` as a fix: it separates codings, **not user identities**. Fixes must address authorization and shared-cache policy directly.

## 25. Scenario E: Large File Downloads and Failing Range Requests

**Context:** Users download a 500 MiB PDF; after network drops, clients attempt to resume yet receive 200 from byte 0 or 206 with mismatched bytes. After enabling proxy compression, some clients fail to reassemble files.

Investigation questions:

- Did the client send `Range` and `If-Range` accurately?
- Which representation do the server/proxy's 206, `Content-Range`, and `Content-Length` describe?
- Was `Content-Encoding` gzip/br applied to the partial response?
- Did file bytes, `ETag`, or `Last-Modified` shift between resume attempts?
- Are redirects hitting object storage/CDNs, or do nodes hold mismatched file versions?

For large binaries, ensure clean Range support, version-stable validators, and prefer precompressed/identity representations over on-the-fly gzip for PDFs/ZIPs/videos. For private downloads, enforce auth on both initial and subsequent range requests.

## 26. Production Runbook: Optimizing and Troubleshooting Compression/Caching

### Step 1: Identify Symptoms and Responding Layer

Record request ID, `Host`, path, method, content type, status, `Content-Encoding`, `Vary`, `Cache-Control`, `ETag`, and body size. Determine whether the response came from **browser cache, CDN, proxy, or Tomcat**. Inspect upstream/cache status headers across hops.

### Step 2: Correlate with Performance

Collect over the same time window:

- HTTP request rates at client/CDN and origin.
- p95/p99 latency, TTFB, and 5xx errors.
- Tomcat process CPU cores, cgroup CPU throttling, GC/heap.
- Origin/proxy/CDN egress bytes and cache hit/miss/304 rates.
- `Content-Type`, response-size distributions, and build/asset hashes.

### Step 3: Pick One Hypothesis

| Signal | First hypothesis |
|---|---|
| Gzip disappears only on large static files | Sendfile or precompressed/MIME config |
| Gzip works yet origin CPU climbs with RPS | Compression CPU cost in Tomcat |
| Clients re-download immutable hashed files | Missing cache headers, `no-cache` requests, or CDN/browser bypass |
| Browsers get stale JS after deploy | Unversioned URLs with overly long TTLs |
| Excessive 304s | Frequent cache revalidation increasing origin requests |
| Inconsistent Range downloads | `Content-Encoding`/`ETag`/206 or multi-node asset version mismatch |
| Cache serves wrong user | Shared-cache policy and authorization boundary bug |

### Step 4: Test Changes Safely

1. Apply changes in staging or one canary instance.
2. Compare under identical load, payloads, cache state, TLS, and HTTP protocols.
3. Use real GET requests to confirm `Content-Encoding`/`Vary`/`Cache-Control`/`ETag`.
4. Verify decoded bodies match expected content and MIME types.
5. Test identity/gzip/br variants matching real client `Accept-Encoding` headers.
6. Test auth, logout, user/tenant isolation, browser reloads, and frontend rollbacks.
7. Test Range/resume on supported download endpoints.
8. Monitor CPU, p99, bandwidth, cache hits, and error rates post-rollout.

### Step 5: Avoid Scattershot Firefighting

Never toggle compression, `useSendfile`, proxy buffering, cache TTLs, CPU quotas, and `maxThreads` **simultaneously** and claim to know what helped. Apply one measurable change at a time, keep rollback ready, and verify correctness/security alongside performance.

## 27. Checklist for Compression, Static Assets, and CPU on Tomcat

1. Identify which responses come from `DefaultServlet` vs. dynamic frameworks/Servlets.
2. Inventory `Content-Type`s, response sizes, and request shares by route.
3. Pick clear compression ownership (Tomcat Connector, proxy, or CDN); avoid double compression.
4. Inspect `Accept-Encoding`/`Content-Encoding`/`Vary` using real GETs, not `HEAD` alone.
5. Set `compressionMinSize` and `compressibleMimeType` from real payload distributions.
6. Do not blindly compress JPEGs, PNGs, ZIPs, or videos.
7. Evaluate compression side-channel risks on sensitive responses.
8. Evaluate `useSendfile` for static downloads and understand its trade-off with gzip.
9. Where beneficial, emit precompressed assets at build time and test all coding variants.
10. Distinguish Tomcat's `WebResource` cache from browser/CDN HTTP caches.
11. Set short/revalidating policies on mutable HTML entrypoints.
12. Use content-hashed filenames with long caching for truly immutable static assets.
13. Retain prior asset versions long enough for open tabs and lazy chunks after deploy.
14. Never mark user/tenant-scoped APIs `public`; test across two separate accounts.
15. Verify `ETag`/`Last-Modified`/304 and integrity across encoded variants.
16. Verify accurate `Content-Type` headers for JS, CSS, SVG, fonts, and other assets.
17. Test Range, 206, and resume for large downloads.
18. Never expose secrets, restricted source maps, or backup files in public webroots.
19. Measure process CPU cores, throttling, GC, egress bytes, and p95/p99 at constant RPS.
20. Separate cache-miss, CDN-hit, browser-cache-hit, and revalidation benchmarks.
21. Monitor static 404s, content-decoding errors, and post-deploy cache hit ratios.
22. Align purge/rollback/CDN invalidation procedures with release workflows.
23. Re-verify active policies when upgrading Tomcat, JDK, or proxies.
24. Declare an optimization successful only when latency/CPU/bandwidth **and security/correctness** all pass.

## 28. References and Version Scope

- Apache Tomcat 10.1 — HTTP Connector Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1 — Default Servlet: https://tomcat.apache.org/tomcat-10.1-doc/default-servlet.html
- Apache Tomcat 10.1 — Resources Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/resources.html
- Apache Tomcat 10.1 — Expires Filter: https://tomcat.apache.org/tomcat-10.1-doc/config/filter.html
- Apache Tomcat 10.1 — Context Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Nginx — `ngx_http_gzip_module`: https://nginx.org/en/docs/http/ngx_http_gzip_module.html
- Nginx — `ngx_http_proxy_module`: https://nginx.org/en/docs/http/ngx_http_proxy_module.html
- HTTP Semantics — RFC 9110: https://www.rfc-editor.org/rfc/rfc9110
- HTTP Caching — RFC 9111: https://www.rfc-editor.org/rfc/rfc9111
- HTTP Immutable Responses — RFC 8246: https://www.rfc-editor.org/rfc/rfc8246
- MDN — HTTP caching: https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Caching
- MDN — Content-Encoding: https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Encoding

These URLs are **reference documentation**, not confirmation of any specific server's settings. Property names, defaults, sendfile/precompressed support, MIME types, and compression capabilities vary across Tomcat 9, 10.1, 11, protocol handlers, OSes, JDKs, and reverse proxies. Before deploying, check documentation and startup logs **for your exact running version** alongside real responses at every hop.

## Conclusion

**HTTP compression, static asset serving, and CPU form a cross-layer cost trade-off.** Gzip trims bandwidth for HTML/CSS/JS/JSON at the price of CPU; sendfile trims copy overhead for eligible files while bypassing Connector gzip; Tomcat's internal cache speeds up resource lookups while browser/CDN cache hits keep requests off the origin altogether. A sound policy pairs **MIME classification, compression thresholds, clear compression ownership, hashed static assets, accurate `Cache-Control`/`ETag`/`Vary`, and proper download/range handling**.

Saving bytes is not a win if CPU quotas throttle and p99 worsens, nor if cache hits rise by leaking one user's data to another. Benchmark under representative workloads, separate host/proxy/Connector/client layers, verify encoded variants, and keep authorization/correctness non-negotiable. Done right, Tomcat serves Java applications reliably with **lower network and CPU costs where savings actually matter**, rather than blindly flipping gzip on and declaring victory.
