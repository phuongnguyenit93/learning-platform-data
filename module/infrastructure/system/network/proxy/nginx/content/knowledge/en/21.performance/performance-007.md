# Gzip Compression, Eligible Content Types, and CPU Cost

A web page can send hundreds of kilobytes of HTML, CSS, JavaScript, and JSON per visit. Most text-based content contains repetitive patterns, so it can be compressed before transmission over the network. Nginx supports HTTP gzip via the `ngx_http_gzip_module` module: the client advertises decompression support via `Accept-Encoding`, Nginx selects an appropriate response, and marks the compressed body with `Content-Encoding: gzip`.

Compression reduces bytes transferred, which can shorten download times when bandwidth is the bottleneck. In return, Nginx consumes CPU and memory to compress responses. Compressing JPEG images, MP4 videos, or ZIP files that are already compressed usually yields very little size reduction and can even increase size. Therefore, a good configuration selects appropriate MIME types, size thresholds, and compression levels based on content characteristics and CPU capacity.

This lesson belongs to the **Performance** chapter of the `NETWORK_PROXY_NGINX` module. The module teaches practical Nginx configuration as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; content extends to caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing issues in front of backends. The focus here is **HTTP response gzip compression, choosing which content types to compress, and balancing bandwidth savings against CPU cost**.

After learning, you will be able to:

- Describe content negotiation via `Accept-Encoding` and `Content-Encoding`.
- Enable gzip using `gzip` and select MIME types using `gzip_types`.
- Distinguish MIME types from file extensions.
- Tune `gzip_min_length`, `gzip_comp_level`, `gzip_buffers`, and `gzip_http_version`.
- Understand `gzip_proxied`, `gzip_vary`, and `gzip_disable`.
- Choose which content should be compressed and which should remain untouched.
- Evaluate CPU cost, transfer size, latency, and compression ratio.
- Serve precompressed gzip files with `gzip_static` when appropriate.
- Inspect `$gzip_ratio`, response headers, and logs to measure effectiveness.
- Test gzip with `curl` and compare compressed vs. uncompressed responses.

## 1. What Does HTTP Gzip Solve?

HTTP compression encodes the response body before sending it to the client. For text content, repeated strings, whitespace, property names, and syntax typically create high redundancy. Gzip uses the DEFLATE algorithm to represent that content in fewer bytes.

For example, a 300 KB JSON file can shrink to 35 KB after compression, depending on data structure. The client decompresses the response and uses the original JSON as normal.

### 1.1. Content Negotiation Flow

The client sends a list of encodings it supports:

```http
GET /assets/app.js HTTP/1.1
Host: www.example.test
Accept-Encoding: gzip, br
```

If Nginx chooses gzip, the response looks like:

```http
HTTP/1.1 200 OK
Content-Type: application/javascript
Content-Encoding: gzip
Vary: Accept-Encoding
```

The response body contains gzip data. The browser automatically decompresses it before executing the JavaScript.

```mermaid
sequenceDiagram
    participant C as Browser
    participant N as Nginx
    participant F as File/Backend
    C->>N: GET /assets/app.js<br/>Accept-Encoding: gzip
    N->>F: Fetch original representation
    F-->>N: JavaScript bytes
    Note over N: gzip filter compresses response
    N-->>C: Content-Encoding: gzip<br/>Vary: Accept-Encoding<br/>Compressed body
    Note over C: Browser decompresses and executes JavaScript
```

### 1.2. Accept-Encoding and Content-Encoding

| Header | Direction | Meaning |
| --- | --- | --- |
| `Accept-Encoding` | Request | Client announces which content encodings it can decompress |
| `Content-Encoding` | Response | Server announces which encoding was applied to the representation |
| `Vary` | Response | Tells caches which request headers can change the response |

For example, a client sends:

```http
Accept-Encoding: gzip, br;q=0.8, identity;q=0.5
```

The client prefers gzip over br in this example. The `q` value indicates preference weight from 0 to 1. The server may still select an uncompressed representation if appropriate and accepted by the client.

If a client does not advertise gzip, Nginx should not send a gzip body to that client. Do not force compression by manually adding `Content-Encoding: gzip` if the body is not actually compressed.

### 1.3. Content-Encoding Is Not Transfer-Encoding

`Content-Encoding` describes how the representation is encoded, such as gzip. `Transfer-Encoding` describes how the message is framed across a single HTTP/1.1 hop, such as chunked transfer.

A response can simultaneously have a gzip body and be sent using chunked encoding. The two headers address different layers.

When `Content-Encoding: gzip` is present, metadata like `Content-Length` (if included) typically describes the byte size of the compressed representation, not the original body size.

### 1.4. Gzip Only Compresses Response Bodies

`ngx_http_gzip_module` is a response filter. It compresses response bodies from static file handlers or upstreams when the response meets conditions. It does not automatically decompress request bodies uploaded by users and does not replace upload handling.

Nginx also requires no special software on clients: modern browsers support gzip and handle content encoding automatically.

## 2. The Nginx Gzip Module and How to Check It

The `ngx_http_gzip_module` module compresses responses using gzip. The module is built by default in typical Nginx builds; it can be excluded from the binary via `--without-http_gzip_module` when building from source. Zlib is required for this module.

Check the binary:

```bash
nginx -v
nginx -V
nginx -t
```

In `nginx -V` output, inspect configure arguments. If the binary was built without the gzip module, install a suitable package or build. Do not assume all custom-packaged Nginx builds are identical.

### 2.1. Enabling Gzip at the http Level

Simple configuration:

```nginx
http {
    gzip on;
    gzip_vary on;

    gzip_types
        text/plain
        text/css
        application/javascript
        application/json
        application/xml
        image/svg+xml;
}
```

- `gzip on` enables the gzip filter.
- `gzip_types` lists MIME types in addition to `text/html`.
- `gzip_vary on` adds `Vary: Accept-Encoding` so caches distinguish compressed and uncompressed responses.

`text/html` responses are always considered eligible for gzip, even when not listed in `gzip_types`.

### 2.2. gzip_types Accepts MIME Types, Not File Extensions

Correct:

```nginx
gzip_types text/css application/json image/svg+xml;
```

Incorrect:

```nginx
gzip_types css js json svg;
```

Nginx determines the MIME type from the `types` config and `default_type`. For example, a `.js` file typically has `Content-Type` set to `application/javascript` or an equivalent JavaScript MIME type depending on the MIME table; if the actual MIME type is missing from `gzip_types`, the file will not be compressed just because its name ends in `.js`.

Check response headers rather than looking only at file extensions:

```bash
curl -I https://www.example.test/assets/app.js
```

### 2.3. Configuring MIME Types

Nginx usually loads the MIME table with the `include mime.types;` directive. Example:

```nginx
http {
    include mime.types;
    default_type application/octet-stream;
}
```

If MIME types are mapped incorrectly, `gzip_types` matching can also fail. Never set every file to `text/plain` just to get it compressed; keep `Content-Type` accurate so browsers handle content safely and properly.

### 2.4. Scope of Application

Gzip directives can be placed in `http`, `server`, or `location` contexts per each directive's documentation. Settings at the `http` level apply broadly; a specific `location` can disable gzip for sensitive endpoints or routes with unique traits.

Example disabling gzip for a sensitive route:

```nginx
location /account/ {
    gzip off;
    proxy_pass http://account_backend;
}
```

This example illustrates configuration scope. Assess actual responses and security risks before deciding which routes must disable compression.

## 3. Important Gzip Directives

### 3.1. gzip

`gzip on` enables gzip compression. The default is `off`.

```nginx
http {
    gzip on;
}
```

Enabling `gzip` does not mean every response is compressed. Nginx also evaluates client capability, MIME type, response length, HTTP version, proxied request settings, and other conditions.

### 3.2. gzip_types

`gzip_types` chooses additional MIME types to compress beyond `text/html`.

```nginx
gzip_types
    text/plain
    text/css
    application/javascript
    text/javascript
    application/json
    application/xml
    text/xml
    image/svg+xml
    application/wasm;
```

The list must match the actual `Content-Type`. If an upstream returns `application/problem+json`, it does not automatically match `application/json`; add the specific MIME type if needed.

The special value `*` matches all MIME types, but should generally not be used in general production configurations because it may compress images, videos, archives, or binaries with no benefit.

### 3.3. gzip_min_length

`gzip_min_length` sets the minimum response size to compress. The default is 20 bytes. Nginx determines length from the `Content-Length` response header; therefore, responses without `Content-Length` do not satisfy this threshold check and are usually not compressed.

Example:

```nginx
gzip_min_length 1024;
```

This sets a 1 KiB threshold. Responses smaller than the threshold are generally not compressed because gzip header and CPU overhead may outweigh the bytes saved.

Do not set the threshold too high across every system. Small HTML pages may still benefit from compression under high request volumes or slow networks; measure real data.

### 3.4. gzip_comp_level

`gzip_comp_level` sets the compression level from 1 to 9. The default is 1.

```nginx
gzip_comp_level 4;
```

- Lower levels generally compress faster with less CPU.
- Higher levels try to shrink size further at the expense of more CPU.
- Size differences between levels can be small depending on the data.
- Higher levels do not guarantee better end-to-end load time if CPU becomes the bottleneck.

Level 3 or 4 is often a reasonable starting point for benchmarking dynamic text content, though there is no universal optimal value for every application. Nginx defaults to level 1 because low CPU cost is the safe baseline prior to measurement.

### 3.5. gzip_buffers

`gzip_buffers` sets the number and size of buffers used to compress a response.

```nginx
gzip_buffers 16 8k;
```

The default is typically 32 buffers of 4 KiB or 16 buffers of 8 KiB, depending on system page size. This configures buffering for the compression process, not response caching and not a limit on compressible file size.

Increasing buffers does not automatically make gzip faster. Change it only with evidence of memory pressure, large responses, throughput issues, or buffer-related constraints. Also account for concurrent requests because memory usage scales with concurrency.

### 3.6. gzip_http_version

`gzip_http_version` sets the minimum HTTP version of a request required for compressing the response. The default is 1.1.

```nginx
gzip_http_version 1.1;
```

Most modern sites can keep the default. Only lower the threshold to HTTP/1.0 if legacy clients/proxies must be supported and tested.

### 3.7. gzip_vary

`gzip_vary on` tells Nginx to add the header:

```http
Vary: Accept-Encoding
```

A single URL can have two representations: a gzip version and an identity (uncompressed) version. Shared caches need to know the response varies by `Accept-Encoding`; otherwise, a cache could serve a gzip representation to a client that does not support it or overwrite the identity copy with a gzip copy.

For sites with a CDN or reverse proxy cache, `gzip_vary on` should be considered whenever using content negotiation. Verify whether the CDN honors `Vary` and check the actual cache key.

### 3.8. gzip_proxied

`gzip_proxied` controls compressing responses for proxied requests under specific conditions. Nginx identifies a request as proxied based on the presence of the `Via` request header. The default value is `off`.

Example:

```nginx
gzip_proxied expired no-cache no-store private auth;
```

Common parameters:

| Parameter | Condition |
| --- | --- |
| `off` | Do not compress responses for proxied requests |
| `expired` | Response contains `Expires` indicating it is no longer fresh |
| `no-cache` | Response contains `Cache-Control: no-cache` |
| `no-store` | Response contains `Cache-Control: no-store` |
| `private` | Response contains `Cache-Control: private` |
| `no_last_modified` | Response lacks `Last-Modified` |
| `no_etag` | Response lacks `ETag` |
| `auth` | Request includes `Authorization` |
| `any` | Enable compression for all proxied requests |

`gzip_proxied any` is broad. Enable it only when you want to gzip all proxied responses and have verified compatibility with caches and upstreams. This directive does not mean "enable gzip whenever a location has `proxy_pass`" in all cases; the `Via` header condition is an important detail to remember.

### 3.9. gzip_disable

`gzip_disable` disables gzip for requests whose `User-Agent` matches a regular expression.

Documentation often illustrates the legacy mask `msie6` for certain legacy browsers:

```nginx
gzip_disable msie6;
```

In modern environments, this exception is rarely needed. `User-Agent` can be spoofed and is not a reliable security signal. Add exceptions only when a specific legacy client is identified and tested.

## 4. Choosing Which Content Types to Compress

General rule: compress content with high redundancy, and leave content untouched if it is already compressed by a specialized format or has high entropy.

### 4.1. Usually Beneficial

| Content Type | Example MIME Types | Recommendation | Reason |
| --- | --- | --- | --- |
| HTML | `text/html` | Compress | Tags, attributes, whitespace, and repeated strings; Nginx always treats HTML as a gzip type |
| CSS | `text/css` | Compress | Repeated selectors, punctuation, and property names |
| JavaScript | `application/javascript`, `text/javascript` | Compress | Source code with many repeated tokens and strings |
| JSON | `application/json` | Compress | Repeated keys, brackets, commas, and field names |
| XML | `application/xml`, `text/xml` | Compress | Repeated tags and structures |
| Text/CSV | `text/plain`, `text/csv` | Compress | Text and repeated delimiters |
| SVG | `image/svg+xml` | Compress | SVG is XML text |
| WebAssembly | `application/wasm` | Test/measure | Binary may compress well, but measure CPU and actual size |

### 4.2. Usually Not Beneficial

| Content Type | Example MIME Types | Recommendation | Reason |
| --- | --- | --- | --- |
| JPEG | `image/jpeg` | Do not recompress | Already uses lossy compression |
| PNG | `image/png` | Usually do not recompress | Already uses filtering and DEFLATE internally |
| WebP/AVIF | `image/webp`, `image/avif` | Do not recompress | Already optimized/compressed at the image format level |
| MP4/WebM | `video/mp4`, `video/webm` | Do not recompress | Video is already codec-compressed |
| MP3/AAC | `audio/mpeg`, `audio/aac` | Do not recompress | Audio is already compressed |
| ZIP/GZIP | `application/zip`, `application/gzip` | Do not recompress | Already an archive/compressed stream |
| WOFF2 | `font/woff2` | Do not recompress | Already a compressed font format |
| DOCX/XLSX/PPTX | OpenXML MIME types | Usually do not recompress | These formats are ZIP containers |

These are initial recommendations, not absolute laws for every file. Some PDFs or binaries may contain substantial uncompressed data; measure a representative sample before including or excluding them.

### 4.3. Why Avoid `gzip_types *`?

The setting:

```nginx
gzip_types *;
```

can cause Nginx to attempt compressing unsuitable MIME types such as JPEGs, ZIPs, or videos. The result may save no space while wasting CPU and adding overhead.

Using a MIME-type allowlist keeps configuration clear and easier to control. When the application introduces a new content type, measure and update the list deliberately.

### 4.4. Small Responses May Not Be Worth Compressing

Gzip adds headers/trailers and runs compression algorithms. For very small bodies, bytes saved may not justify CPU and framing overhead. `gzip_min_length` skips small responses, though it relies solely on `Content-Length`; streaming responses without `Content-Length` require separate evaluation.

### 4.5. MIME Types Must Reflect Actual Content

Never label an image file as `text/plain` just to pass it through gzip. MIME types affect browsers, security, caching, and content handling. If MIME mapping is wrong, fix the `types` table or upstream metadata before tuning gzip.

## 5. CPU Cost and Performance Trade-offs

Gzip trades CPU for bandwidth. Nginx must read the body, search for repeated patterns, DEFLATE-encode it, and send the new representation. When compressing dynamically, this work happens on the request path and can affect worker throughput and latency.

### 5.1. When Gzip Makes the System Faster

Gzip is usually beneficial when:

- Responses are large HTML/CSS/JS/JSON with good compression ratios.
- Bandwidth between server and client is constrained.
- Clients are distant, have high RTT, or are on variable mobile networks.
- Server CPU has spare headroom and the backend is not compression-bound.
- One response is served to many clients, yielding major aggregate byte savings.

For example, a 400 KiB JSON response shrinks to 50 KiB. The server transfers roughly one-eighth of the original body bytes; the gain can be substantial on slow links.

### 5.2. When Gzip Can Slow Down the System

Gzip may not help when:

- Worker CPU is already near saturation.
- Content is already compressed like JPEG, MP4, ZIP, or WOFF2.
- Responses are tiny.
- Content is random or high-entropy and compresses poorly.
- Responses are dynamically generated with already high CPU cost.
- Compression level is set too high, raising processing time for negligible extra byte savings.

If CPU is the bottleneck, gzip can grow queues and worsen response times even as network bytes decrease. For CPU-constrained containers, monitor CPU throttling and latency simultaneously.

### 5.3. Impact of Compression Level

Higher compression levels spend more effort finding patterns and producing tighter encodings. Size gains exhibit diminishing returns: moving from level 1 to 3 may be worthwhile, while moving from 6 to 9 may shave few bytes while sharply increasing CPU.

Directional guide, not a fixed benchmark:

| Level | Tendency | When to Consider |
| --- | --- | --- |
| 1 | Fast compression, moderate ratio | Constrained CPU, dynamic content |
| 2–3 | Balance between speed and size | Starting point for API/text responses |
| 4–5 | Deeper compression, higher CPU | Spare CPU and large payloads |
| 6–9 | Prioritizes ratio, typically higher CPU | Only when measurements show transfer savings pay off |

Nginx defaults to level 1. Benchmark on representative payloads instead of picking level 9 under the assumption that "best compression is always fastest."

### 5.4. Estimating Bytes Saved

Suppose:

- Original body: 400 KiB.
- Gzipped body: 50 KiB.
- Daily count of similar responses: 100,000.

The compression ratio expressed as original/compressed is 8:1. Each response saves roughly 350 KiB; total transferred bytes drop by roughly 33.4 GiB/day (around 35.8 GB, excluding headers and operational factors).

If the response only shrinks to 380 KiB, saving 20 KiB may not justify the compression CPU cost, especially under high request rates.

### 5.5. Account for Latency, Not Just Bytes

Ideal transmission time drops roughly in proportion to bytes if bandwidth is the main limit. Real end-to-end time also includes:

- Backend time to generate the response.
- Nginx compression time.
- Queuing/waiting due to CPU contention.
- RTT, packet loss, and TLS overhead.
- Client decompression time.

Therefore, measure at least response bytes, request latency, CPU usage, and throughput. A configuration that cuts bytes by 70% while spiking CPU may improve network transfer yet worsen p99 latency.

### 5.6. Dynamic vs. Precompression

Two common approaches exist:

1. **Dynamic compression:** Nginx compresses responses on the fly per request. Suited for dynamic content or content that cannot be prepared ahead of time.
2. **Precompression:** The build pipeline pre-generates `.gz` files; Nginx merely reads and serves the compressed file when clients support it. Suited for static assets that rarely change.

Precompression shifts CPU cost from request time to build/deploy time. For versioned assets, this typically lowers runtime CPU and allows higher compression levels in the pipeline.

## 6. Gzip with Reverse Proxies and Caches

When Nginx sits in front of a backend, decide which tier handles compression. You can let the backend send raw content for Nginx to compress, or let the backend return already compressed representations if the application pipeline is designed that way.

### 6.1. Nginx Compressing Upstream Responses

Example:

```nginx
location /api/ {
    proxy_pass http://api_backend;

    gzip on;
    gzip_min_length 1024;
    gzip_comp_level 3;
    gzip_types application/json application/xml text/plain;
    gzip_vary on;
    gzip_proxied any;
}
```

`gzip_proxied any` permits compressing proxied responses when requests satisfy the gzip module's proxied detection condition (presence of the `Via` header). If the request has no `Via` header, this directive is not a gating condition for enabling gzip; other gzip conditions are still evaluated.

### 6.2. Avoiding Double Compression

If the upstream already returns `Content-Encoding: gzip`, the body is already compressed. Do not attempt to compress it again like ordinary text; the gzip filter should not be treated as a mechanism to recompress a gzip stream a second time.

Inspect response headers from both the upstream and the final response. If the backend compresses on its own, clearly define which layer owns the representation and who manages `Vary`.

### 6.3. Vary and Reverse Proxy Caches

One URL can be stored under two representations:

- Identity version for requests that do not accept gzip.
- Gzip version for requests with `Accept-Encoding: gzip`.

`gzip_vary on` adds `Vary: Accept-Encoding` so HTTP caches recognize the distinction. If a CDN or proxy cache ignores `Vary`, there is a risk of serving the wrong representation to clients.

With Nginx proxy caching, verify the cache key, `Vary` header, and upstream cache policy. Do not strip `Vary` to artificially boost hit ratio if doing so causes clients to receive the wrong encoding.

### 6.4. Gzip and `proxy_set_header Accept-Encoding`

The Nginx proxy module forwards many request headers to the upstream by default. If you want the upstream to return uncompressed content so Nginx owns compression, consider clearing `Accept-Encoding` sent upstream:

```nginx
location /api/ {
    proxy_set_header Accept-Encoding "";
    proxy_pass http://api_backend;

    gzip on;
    gzip_types application/json text/plain;
}
```

This prevents the backend from seeing the client's `Accept-Encoding` header in proxied requests, so it typically returns an identity representation. Do this only when Nginx should control compression at the edge and you have verified the application does not depend on that header for other logic.

If the backend needs to choose encodings itself, do not clear that header. Keep clear single-tier ownership and verify actual responses.

## 7. Serving Precompressed Gzip Files with gzip_static

For static assets whose content does not vary per request, `.gz` files can be generated in the build pipeline instead of having Nginx compress dynamically on every request. The `ngx_http_gzip_static_module` module lets Nginx look for a matching `.gz` file and serve it when the client accepts gzip.

### 7.1. Configuring gzip_static

```nginx
location /assets/ {
    root /srv/www/site;

    gzip_static on;
    gzip_vary on;
}
```

If a client requests `/assets/app.js` and supports gzip, Nginx looks for `/srv/www/site/assets/app.js.gz`. When the compressed file exists and the module is enabled, Nginx can serve the `.gz` file with `Content-Encoding: gzip`.

The original file must still exist if you want to serve clients that do not support gzip, unless another mechanism provides the identity representation.

### 7.2. Building .gz Files

In a deployment pipeline, create gzip files:

```bash
gzip -k -9 app.js
```

`-k` keeps the original file; `-9` prioritizes higher compression ratio and typically uses more build CPU. Because compression happens before requests arrive, that CPU cost stays off Nginx's request path.

Generate `.gz` files from the exact artifact version being deployed. If the original file changes without regenerating the `.gz` file, clients may receive stale content.

### 7.3. gzip_static Is Not Dynamic Compression

| Mechanism | When Compressed | Best Suited For |
| --- | --- | --- |
| `gzip on` | Per response when served | Dynamic content or missing precompressed files |
| `gzip_static on` | At build/deploy; Nginx serves `.gz` | Static CSS/JS/HTML/JSON, versioned assets |

`gzip_static` does not compress app-generated JSON responses dynamically. It looks for pre-existing `.gz` files on the filesystem.

### 7.4. The gzip_static Module Is Not Built by Default

Per Nginx documentation, `ngx_http_gzip_static_module` is not built by default. When compiling from source, include:

```bash
./configure --with-http_gzip_static_module
```

Check your running binary/package before adding the directive. If Nginx reports `unknown directive "gzip_static"`, the module may not be present in the binary.

### 7.5. Be Careful with `gzip_static always`

`gzip_static always` serves `.gz` files unconditionally without checking whether the client supports gzip. Do not use this setting for general websites where clients may lack gzip support; such clients will fail to decode the body unless a suitable gunzip mechanism is in place.

Typically choose `gzip_static on` so Nginx checks client capability. Keep modification timestamps of the original file and `.gz` file synchronized as recommended by documentation.

### 7.6. Gunzip for Clients That Do Not Support Gzip

The `ngx_http_gunzip_module` module can decompress gzip responses for clients lacking gzip support, for instance when storing only compressed content on disk. This module is not built by default; verify package/build support and the `gunzip` directive.

Do not add `gunzip` merely because `gzip_static` is enabled. If original files remain available, serving identity directly to non-gzip clients is usually simpler than decompressing at runtime.

## 8. Security: Gzip, TLS, and BREACH

HTTP compression and TLS compression are separate mechanisms. `ngx_http_gzip_module` compresses the HTTP body before TLS encrypts data on the wire. Even though TLS protects the contents, ciphertext length can still leak information about compressed plaintext length.

### 8.1. What Is BREACH?

BREACH is a class of side-channel attacks that can exploit the length of compressed HTTP responses over TLS. Risk rises when a single response simultaneously contains:

- A valuable secret, such as a CSRF token or authentication data.
- Attacker-controlled or attacker-influenceable content.
- A way for an attacker to trigger multiple responses and compare compressed lengths.

If an attacker-controlled string matches part of the secret, compressed length can change. Enough repeated observations under specific conditions can allow inferring the secret.

Not every site using HTTPS and gzip is automatically exploitable. Specific conditions regarding response contents, request generation, and length observation must hold.

### 8.2. Mitigating Risk

- Disable gzip on endpoints whose responses mix secrets with attacker-controlled input when the risk conditions cannot be removed.
- Avoid reflecting untrusted input alongside secrets in the same response.
- Use strong random tokens and appropriate token/response design.
- Reduce an attacker's ability to trigger arbitrary variations of sensitive responses.
- Never rely on TLS to hide length-based side channels.

Example disabling gzip for an endpoint containing sensitive data:

```nginx
location /account/security/ {
    gzip off;
    proxy_pass http://account_backend;
}
```

This is a per-route example. In practice, identify endpoints based on response contents and your threat model; disabling gzip site-wide is not necessarily required.

### 8.3. Do Not Confuse BREACH with Legacy TLS Compression

BREACH exploits HTTP response compression combined with TLS under matching content conditions. It is not the same as legacy TLS-level compression. Disabling TLS compression does not automatically eliminate risk if the application still compresses HTTP bodies with gzip.

## 9. Observing and Measuring Gzip Effectiveness

Do not evaluate gzip solely by checking for a `Content-Encoding` header. Measure body sizes, compression ratios, CPU, latency, and request rates.

### 9.1. The `$gzip_ratio` Variable

Nginx provides `$gzip_ratio`, representing the ratio between the original response size and the gzipped response size. For example, a ratio of 4.0 roughly means the compressed body is one-fourth the original size.

If a response is not gzipped, the variable may be empty. It is a useful access log metric for identifying which content groups compress well.

### 9.2. Logging Ratio and Encoding

Example:

```nginx
log_format gzip_perf
    '$remote_addr "$request" status=$status '
    'bytes=$body_bytes_sent '
    'gzip_ratio=$gzip_ratio '
    'encoding=$sent_http_content_encoding '
    'request_time=$request_time';

access_log /var/log/nginx/gzip-access.log gzip_perf;
```

Fields to monitor:

| Field | Meaning |
| --- | --- |
| `$body_bytes_sent` | Number of body bytes Nginx sent to the client |
| `$gzip_ratio` | Ratio of original size to compressed size |
| `$sent_http_content_encoding` | Encoding sent by Nginx in the response |
| `$request_time` | Total request processing time |

When using `gzip_static`, Nginx sends a precompressed file; do not expect `$gzip_ratio` to behave the same way as dynamic gzip because Nginx does not run body compression at request time.

### 9.3. Measuring Bytes with curl

Send a request requesting gzip while saving the raw body:

```bash
curl -sS \
  -H 'Accept-Encoding: gzip' \
  -D /tmp/gzip.headers \
  -o /tmp/gzip.body \
  https://www.example.test/assets/app.js

wc -c /tmp/gzip.body
grep -iE 'Content-Encoding|Content-Length|Vary' /tmp/gzip.headers
```

Compare with identity:

```bash
curl -sS \
  -H 'Accept-Encoding: identity' \
  -D /tmp/identity.headers \
  -o /tmp/identity.body \
  https://www.example.test/assets/app.js

wc -c /tmp/identity.body
```

Omit `--compressed` when measuring raw gzipped bytes saved to disk; that flag instructs curl to decompress the response before writing output.

### 9.4. Verifying Decompressed Content Matches the Original

You can let curl decompress automatically:

```bash
curl -sS --compressed \
  -o /tmp/decoded.body \
  https://www.example.test/assets/app.js

cmp /tmp/identity.body /tmp/decoded.body
```

If `cmp` prints no differences and exits with 0, both bodies match. This is an essential check: gzip responses must preserve original content without corrupting files.

### 9.5. Measuring CPU and Latency

Use identical payloads and request counts to compare. Monitor Nginx workers with `pidstat` (`sysstat` package) or system monitoring tools:

```bash
pidstat -u -C nginx 1
```

Measure client-side latency and throughput using `curl -w`, `wrk`, or another load generator. Keep concurrency, iteration counts, cache state, and network paths equivalent across comparisons.

Do not draw conclusions from a single request. Run long enough to obtain stable data and examine p50/p95/p99, CPU utilization, bytes transmitted, and requests/second.

## 10. Lab: Comparing Gzip and Identity Responses

This lab creates an isolated Nginx instance on loopback serving the same text file across two locations: one with gzip enabled, the other disabled. The goal is to compare byte counts, verify decompressed integrity, and observe CPU under repeated requests.

The lab runs on a Linux VM/container with Nginx, `curl`, and `gzip`. Never edit a live production Nginx instance serving websites.

### 10.1. Create a Realistic Payload

Create directories:

```bash
mkdir -p gzip-lab/logs
mkdir -p gzip-lab/www/gzip
mkdir -p gzip-lab/www/plain
```

Generate a text file with repeated strings:

```bash
awk 'BEGIN {
    for (i = 1; i <= 20000; i++) {
        printf "Nginx gzip performance lab line %05d: repeated words and phrases for compression testing.\n", i
    }
}' > gzip-lab/www/gzip/sample.txt

cp gzip-lab/www/gzip/sample.txt gzip-lab/www/plain/sample.txt

wc -c gzip-lab/www/gzip/sample.txt
```

Both locations serve identical content, so body size differences come from gzip rather than file differences.

### 10.2. Configure the Lab Nginx

Create `gzip-lab/nginx.conf`:

```nginx
worker_processes 1;
pid logs/nginx.pid;
error_log logs/error.log info;

events {
    worker_connections 512;
}

http {
    default_type text/plain;

    log_format gzip_lab
        'request="$request" status=$status '
        'bytes=$body_bytes_sent '
        'gzip_ratio=$gzip_ratio '
        'encoding=$sent_http_content_encoding '
        'request_time=$request_time';

    access_log logs/access.log gzip_lab;

    server {
        listen 127.0.0.1:18082;
        server_name localhost;

        location /gzip/ {
            root www;

            gzip on;
            gzip_min_length 1024;
            gzip_comp_level 4;
            gzip_buffers 16 8k;
            gzip_http_version 1.1;
            gzip_types text/plain;
            gzip_vary on;
        }

        location /plain/ {
            root www;
            gzip off;
        }
    }
}
```

In this configuration:

- `/gzip/` serves files with gzip enabled and a 1 KiB minimum threshold.
- `/plain/` serves identical content with gzip disabled.
- Logs record body bytes, gzip ratio, `Content-Encoding`, and request time.
- The listener binds only to loopback `127.0.0.1`.

### 10.3. Validate and Start the Lab Instance

From the parent directory containing `gzip-lab`:

```bash
nginx -p "$PWD/gzip-lab/" -c nginx.conf -t
nginx -p "$PWD/gzip-lab/" -c nginx.conf
```

If Nginx requires an absolute prefix, supply the absolute path to the lab directory. Confirm the listener is active on `127.0.0.1:18082`.

### 10.4. Fetch the Identity Response

```bash
curl -sS \
  -H 'Accept-Encoding: identity' \
  -D /tmp/plain.headers \
  -o /tmp/plain.body \
  http://127.0.0.1:18082/plain/sample.txt

wc -c /tmp/plain.body
grep -iE 'Content-Encoding|Content-Length|Vary' /tmp/plain.headers
```

Expected result is a body without `Content-Encoding: gzip`, matching the original file size.

### 10.5. Fetch the Gzip Response

```bash
curl -sS \
  -H 'Accept-Encoding: gzip' \
  -D /tmp/gzip.headers \
  -o /tmp/gzip.body \
  http://127.0.0.1:18082/gzip/sample.txt

wc -c /tmp/gzip.body
grep -iE 'Content-Encoding|Content-Length|Vary' /tmp/gzip.headers
```

Expected results:

- Response includes `Content-Encoding: gzip`.
- Response includes `Vary: Accept-Encoding`.
- Size of `/tmp/gzip.body` is significantly smaller than `/tmp/plain.body` for this repetitive payload.

If `Content-Encoding: gzip` is missing, check `Content-Type`, `gzip_types`, `gzip_min_length`, request `Accept-Encoding`, location config, and error logs.

### 10.6. Verify Decompressed Body Matches Original

```bash
gzip -t /tmp/gzip.body
gzip -dc /tmp/gzip.body > /tmp/decoded.body
cmp /tmp/plain.body /tmp/decoded.body
```

`gzip -t` validates the gzip stream. `cmp` confirms decompressed contents match the identity version byte-for-byte. If `cmp` reports a mismatch, halt deployment and inspect the pipeline/response.

### 10.7. Measure Latency and Response Size

```bash
curl -sS -o /dev/null \
  -w 'plain_bytes=%{size_download} time_total=%{time_total}\n' \
  -H 'Accept-Encoding: identity' \
  http://127.0.0.1:18082/plain/sample.txt

curl -sS -o /dev/null \
  -w 'gzip_bytes=%{size_download} time_total=%{time_total}\n' \
  -H 'Accept-Encoding: gzip' \
  http://127.0.0.1:18082/gzip/sample.txt
```

Run multiple iterations and compare median/p95 with a benchmark tool. A single request is easily skewed by page cache, CPU scheduling, and connection state.

### 10.8. Observe CPU Under Load

In the first terminal, run:

```bash
pidstat -u -C nginx 1
```

In the second terminal, generate load against the gzip location:

```bash
seq 1 100 | xargs -P8 -I{} curl -sS \
  -H 'Accept-Encoding: gzip' \
  -o /dev/null \
  http://127.0.0.1:18082/gzip/sample.txt
```

Repeat with `/plain/sample.txt` and compare CPU. Simultaneously check the access log for `gzip_ratio`, bytes, and request time.

This is a small lab to observe directional effects, not a production benchmark. For reliable results, lengthen test duration, hold concurrency fixed, warm up, and avoid competing workloads on the machine.

### 10.9. Test Changing Compression Level

Temporarily change:

```nginx
gzip_comp_level 1;
```

Then validate configuration and reload the lab:

```bash
nginx -p "$PWD/gzip-lab/" -c nginx.conf -t
nginx -p "$PWD/gzip-lab/" -c nginx.conf -s reload
```

Record bytes and CPU; repeat with level 4 and level 6. Use the exact same file and request count. Compare percentage byte savings against CPU and latency rather than simply choosing the smallest output.

### 10.10. Test Precompressed Files If Supported

Create files:

```bash
mkdir -p gzip-lab/www/precompressed
cp gzip-lab/www/gzip/sample.txt gzip-lab/www/precompressed/sample.txt
gzip -k -9 gzip-lab/www/precompressed/sample.txt
```

If the binary has `ngx_http_gzip_static_module`, add a location:

```nginx
location /precompressed/ {
    root www;
    gzip_static on;
    gzip_vary on;
}
```

Validate and reload. Call:

```bash
curl -sS -H 'Accept-Encoding: gzip' -D - -o /dev/null \
  http://127.0.0.1:18082/precompressed/sample.txt
```

Nginx can serve the prebuilt `.gz` file. If it reports `unknown directive`, the module is absent in the binary; skip this test or install/compile the appropriate module.

### 10.11. Stop the Lab Instance

Stop the lab Nginx:

```bash
nginx -p "$PWD/gzip-lab/" -c nginx.conf -s quit
```

Delete the lab directory only after confirming the path is exact and no data needs to be kept.

## 11. Common Issues and How to Handle Them

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| Missing `Content-Encoding: gzip` | Client omitted `Accept-Encoding: gzip`, `gzip off`, or ineligible response | Request headers, `gzip`, MIME type, `Content-Length`, and error log |
| HTML compresses, JSON does not | `text/html` is always eligible; JSON MIME type missing from `gzip_types` | Actual `Content-Type` and add matching MIME type |
| `.js` files are not compressed | MIME type differs from values in `gzip_types` | Response `Content-Type`; may need `text/javascript` or `application/javascript` |
| `gzip_types` has `js` and fails to work | Directive requires MIME type, not file extension | Use `application/javascript` or `text/javascript` as appropriate |
| Small responses do not compress | Below `gzip_min_length` or missing `Content-Length` | Check response size and `Content-Length` |
| Images gzipped with no size drop | Image format already compressed or overly broad `gzip_types` | Exclude `image/jpeg`/`png`/`webp`/`avif` from allowlist |
| CPU spikes after enabling gzip | High compression level, large responses, or high concurrency | Measure CPU, lower level, use `gzip_static` for static assets |
| Cache returns wrong encoding | Missing `Vary` or CDN ignores `Vary` | Enable `gzip_vary` and check cache key/policy |
| Upstream response already has `Content-Encoding` | Backend already compressed it | Assign compression to one tier and check final response |
| `gzip_proxied` not working as expected | Request lacks `Via` or proxied conditions do not match | Check `Via` header and `gzip_proxied` flags |
| `gzip_static` reports `unknown directive` | Module not built or installed | Check package and `--with-http_gzip_static_module` |
| `.gz` file not served | Wrong filename/path, client didn't send gzip, or out-of-sync timestamps | Check `.gz` file, `Accept-Encoding`, `mtime`, and access log |
| Client receives gzip body without decompressing | `gzip_static always` or wrong `Content-Encoding` header | Use `gzip_static on` and check headers/body |
| Browser fails content decoding | Corrupt gzip file or altered body | Run `gzip -t`, decompress, and compare with original |
| `gzip_ratio` is empty | Response was not dynamically compressed or used `gzip_static` | Check `Content-Encoding` and how the file was served |
| Route containing secrets still enables gzip | BREACH risk not evaluated | Check if response mixes secrets and attacker-controlled input; consider `gzip off` per route |

### 11.1. Diagnostic Sequence

1. Verify the client sends `Accept-Encoding: gzip`.
2. Inspect `Content-Type` and compare against `gzip_types`.
3. Verify `gzip on`, `gzip_min_length`, HTTP version, and exclusions.
4. Check `Content-Encoding`, `Vary`, and actual body bytes.
5. If proxied, check `Via` and `gzip_proxied`.
6. If using `gzip_static`, check module presence, `.gz` file, and path.
7. Compare original/compressed bytes, CPU, and request latency.
8. For sensitive responses, evaluate BREACH risk before enabling gzip.

## 12. Production Deployment Checklist

1. **Module:** confirm the gzip module is in the binary with proper zlib dependency.
2. **MIME mapping:** inspect actual `Content-Type` before configuring `gzip_types`.
3. **Allowlist:** prioritize HTML, CSS, JavaScript, JSON, XML, text, and SVG.
4. **Already-compressed:** exclude JPEG, PNG, video, audio, ZIP, GZIP, and WOFF2 from general allowlists.
5. **Minimum size:** choose `gzip_min_length` based on payload sizes and `Content-Length` presence.
6. **Compression level:** start low and benchmark before increasing.
7. **Buffers:** keep defaults unless evidence shows changes are needed.
8. **HTTP version:** keep default `gzip_http_version` unless legacy clients require changes.
9. **Vary:** enable `gzip_vary` when caches may store multiple representations per `Accept-Encoding`.
10. **Proxy:** understand `Via` and `gzip_proxied` when Nginx handles proxied requests.
11. **Ownership:** decide whether the backend or Nginx owns compression; avoid overlapping configs.
12. **Static assets:** consider `gzip_static` to move compression CPU to build/deploy.
13. **Cache:** ensure CDNs/proxy caches respect `Vary` and representations.
14. **Security:** assess BREACH for TLS responses containing secrets and attacker-controlled input.
15. **Metrics:** log `gzip_ratio`, bytes, `Content-Encoding`, and `request_time`.
16. **Benchmark:** measure bytes, CPU, throughput, and p50/p95/p99 under identical workloads.
17. **Capacity:** monitor CPU throttling, worker saturation, and bandwidth.
18. **Validation:** verify decompressed bodies match original content.
19. **Rollout:** test in staging, canary, and monitor before wide rollout.
20. **Change management:** run `nginx -t`, save old configuration, and prepare rollback.

## 13. Applied Exercises with Answers

**Q1.** Which header does a client use to advertise gzip support?

**Answer:** `Accept-Encoding: gzip`.

**Q2.** Which header does Nginx use to indicate the body has been compressed?

**Answer:** `Content-Encoding: gzip`.

**Q3.** Does `gzip_types` accept file extensions or MIME types?

**Answer:** MIME types, such as `text/css`, `application/json`, `image/svg+xml`. `text/html` is always treated as a gzip type.

**Q4.** Why shouldn't `gzip_types *` be configured for every website?

**Answer:** It can cause Nginx to recompress already-compressed content like JPEG, MP4, or ZIP, wasting CPU without saving many bytes.

**Q5.** What information does `gzip_min_length` rely on?

**Answer:** Nginx checks length from the `Content-Length` response header; responses lacking `Content-Length` do not trigger the threshold in the usual way.

**Q6.** What values can `gzip_comp_level` take?

**Answer:** 1 through 9; default is 1. Higher levels typically use more CPU to achieve better compression ratios.

**Q7.** What header does `gzip_vary on` add?

**Answer:** `Vary: Accept-Encoding`, helping caches distinguish gzip and identity representations.

**Q8.** Based on what does `gzip_proxied` identify a request as proxied?

**Answer:** The presence of the `Via` request header; `gzip_proxied` defaults to `off`.

**Q9.** Why should JPEG responses usually not be gzipped again?

**Answer:** JPEG already uses lossy compression; gzip usually yields negligible savings and can increase body size.

**Q10.** What is the difference between dynamic gzip and `gzip_static`?

**Answer:** Dynamic gzip compresses responses at serve time; `gzip_static` sends prebuilt `.gz` files to gzip-capable clients.

**Q11.** Is the `gzip_static` module built by default?

**Answer:** No. Compiling from source requires `--with-http_gzip_static_module`.

**Q12.** Why isn't gzip level 9 always better than level 1?

**Answer:** Level 9 may save only slightly more bytes while consuming much more CPU, hurting latency or throughput.

**Q13.** What does `gzip_ratio` indicate?

**Answer:** The ratio between original response size and gzipped response size; a ratio of 4.0 means the compressed body is roughly one-fourth of the original.

**Q14.** Why measure CPU when enabling gzip?

**Answer:** Compression consumes CPU on the response path. If CPU becomes the bottleneck, processing time and p99 latency can rise even though bandwidth decreases.

**Q15.** How does BREACH relate to gzip and TLS?

**Answer:** It exploits compressed HTTP response lengths over TLS under conditions combining secrets and attacker-controlled input; TLS does not completely mask length side channels.

**Q16.** How do you verify a gzipped response did not alter the content?

**Answer:** Download the gzip body, decompress with `gzip -dc`, and compare against the identity body using `cmp`.

## 14. Operational Reminders

```text
Client sends Accept-Encoding: gzip
              |
              v
      Nginx checks response
              |
       +------+------+
       |             |
  MIME/size ok?   Not eligible
       |             |
       v             v
  gzip response   identity response
       |             |
       +------+------+
              |
              v
Content-Encoding / Vary headers
              |
              v
       Client decodes body
```

Three core points to keep clear:

- **MIME types define scope:** `gzip_types` selects compressible content; never select by file extension.
- **CPU trades for bandwidth:** higher levels may save extra bytes at the cost of higher processing overhead.
- **Measure before expanding:** compare bytes, `gzip_ratio`, CPU, and latency on real payloads; use `gzip_static` for static assets when appropriate.

**Conclusion:** `gzip` reduces transfer sizes for HTML, CSS, JavaScript, JSON, XML, text, and SVG, yet consumes CPU and can introduce side-channel risks on certain TLS responses. Effective Nginx configuration requires choosing suitable MIME types, setting size thresholds and compression levels for your workload, enabling `Vary` for caches, considering prebuilt `.gz` files, and measuring both bandwidth and CPU/latency before wide deployment.

## References

- [Nginx — ngx_http_gzip_module](https://nginx.org/en/docs/http/ngx_http_gzip_module.html)
- [Nginx — ngx_http_gzip_static_module](https://nginx.org/en/docs/http/ngx_http_gzip_static_module.html)
- [Nginx — ngx_http_gunzip_module](https://nginx.org/en/docs/http/ngx_http_gunzip_module.html)
- [Nginx — Building nginx from Sources](https://nginx.org/en/docs/configure.html)
- [MDN — Compression in HTTP](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Compression)
- [MDN — Accept-Encoding](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Accept-Encoding)
- [MDN — Content-Encoding](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Encoding)