# Large File Downloads, Range Requests, and Partial Responses

## 1. Why Download Files by Byte Ranges?

In the **Data Streaming** chapter of the **NETWORK_PROXY_NGINX** module, Nginx can both serve static content as a web server and sit in front of backends as a reverse proxy. Knowledge of virtual hosts, `location`, `upstream`, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, traffic limiting, and logging all connects to how data flows through Nginx. For **large files**, a key difference is that clients may download over long durations, lose connectivity, or wish to resume from where they stopped.

For instance, a user downloading a 2 GiB release archive receives 1.5 GiB before the network drops. Re-sending the whole file wastes time and bandwidth for both user and server. HTTP **byte-range requests** let the client request the remaining portion of **the same file representation**, provided the server supports it and content has not changed in a way that invalidates splicing parts together.

After this lesson, you can:

1. Explain the syntax of `Range`, `Accept-Ranges`, `Content-Range`, and `200`, `206`, `416` responses.
2. Distinguish byte offsets from transmitted byte counts and calculate inclusive ranges accurately.
3. Use `ETag`, `Last-Modified`, and `If-Range` to know when to resume versus restart from scratch.
4. Configure Nginx to serve static files with byte-range support and proxy downloads through HTTP upstreams.
5. Select `sendfile`, `proxy_buffering`, timeouts, rate limits, and caching based on real requirements.
6. Test with `curl`, interpret logs, and diagnose failed, corrupted, or non-resumable downloads.

> Domains `download.example.test`, address `127.0.0.1`, port `8080`, and file `/srv/www/downloads/large.bin` in this lesson are for lab environments only. Do not assume a production system already has these resources.

## 2. HTTP Range: Requesting Part of a Selected Representation

HTTP byte-range requests are used primarily with **GET**. The `bytes` unit is zero-indexed starting at offset **0**. If a file is `N` bytes long, the first byte is at position `0` and the last byte is at position `N-1`.

Suppose a file is 8 MiB:

```text
8 MiB = 8 × 1024 × 1024 = 8,388,608 bytes
First offset: 0
Last offset:  8,388,607
```

Representations:

| Header sent by client | Meaning when file is long enough |
| --- | --- |
| `Range: bytes=0-1023` | First 1,024 bytes |
| `Range: bytes=1024-2047` | Next 1,024 bytes |
| `Range: bytes=1048576-` | From offset 1,048,576 to the end |
| `Range: bytes=-512` | Last 512 bytes |
| `Range: bytes=0-0` | Exactly the first single byte |
| `Range: bytes=0-99,200-299` | Two disjoint byte ranges |

The formula for the byte count of a range from `start` to `end` is:

```text
size = end - start + 1
```

For example, `bytes=0-1023` has 1,024 bytes, **not 1,023 bytes**. Ranges whose start or end lies outside the file are handled by the server per HTTP rules and practical capability.

**Range is a request, not a command.** A server is allowed to ignore the header and send the entire response with `200 OK`. A resuming client **must inspect status and Content-Range**, rather than trusting only the request it sent.

Range applies to the **bytes of the selected HTTP representation**. When a response has `Content-Encoding: gzip`, offsets of the compressed version differ from offsets of the uncompressed version. If the client changes `Accept-Encoding` or proxies compress/decompress differently across requests, byte chunks cannot be spliced arbitrarily.

### 2.1. Do Not Confuse Range with API Pagination

`Range: bytes=0-1023` selects a byte span of a resource representation. `GET /items?page=1` requests a business-level page of results. Nginx does not automatically turn a paginated API into a byte-range API; dynamic JSON backends may not support Range. Conversely, static files can support Range without pagination API code.

## 3. Distinguishing 200, 206, and 416 Responses

### 3.1. 200 OK: Sending the Full Representation

Client sends a normal GET:

```http
GET /downloads/large.bin HTTP/1.1
Host: download.example.test
```

A typical response for an 8 MiB file:

```http
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 8388608
Accept-Ranges: bytes
ETag: "example-validator"

[8,388,608 bytes of data]
```

`Accept-Ranges: bytes` advertises byte-range support; its presence is useful, though not the sole condition proving a server supports Range. `Content-Length` here is the full body size; some dynamic responses/protocols may omit `Content-Length`.

If the client sent `Range` yet received `200`, the response is still the **entire representation**. The client must not append this body to a partial file.

### 3.2. 206 Partial Content: Sending One Range

Request:

```http
GET /downloads/large.bin HTTP/1.1
Host: download.example.test
Range: bytes=0-1023
```

Typical response:

```http
HTTP/1.1 206 Partial Content
Content-Type: application/octet-stream
Content-Range: bytes 0-1023/8388608
Content-Length: 1024

[1,024 bytes from offset 0 through 1,023]
```

How to read `Content-Range: bytes 0-1023/8388608`:

- `bytes` is the unit.
- `0-1023` is the **actual range** returned, inclusive of both ends.
- `8388608` is the size of the complete representation.

The client must verify `Content-Range` matches the expected offset before appending. A request asking past the final byte **that still overlaps the file** can still receive `206` containing the valid portion.

### 3.3. 416 Range Not Satisfiable: No Overlap Possible

For an 8,388,608-byte file, offset `999999999` is outside the file:

```http
GET /downloads/large.bin HTTP/1.1
Host: download.example.test
Range: bytes=999999999-
```

Common response:

```http
HTTP/1.1 416 Range Not Satisfiable
Content-Range: bytes */8388608
```

`bytes */8388608` reports the **current length** of the representation. It helps the client understand why the offset saved in its partial file no longer fits. Some syntactically malformed Range requests may be ignored or handled differently by servers; do not assume every abnormal string returns 416.

### 3.4. Multiple Ranges in One Request

Example:

```http
Range: bytes=0-99,200-299
```

If the server accepts both, it can return `206` with `Content-Type: multipart/byteranges; boundary=...`. Each part carries its own `Content-Range`, for instance:

```http
HTTP/1.1 206 Partial Content
Content-Type: multipart/byteranges; boundary=lab-boundary

--lab-boundary
Content-Type: application/octet-stream
Content-Range: bytes 0-99/8388608

[100 bytes]
--lab-boundary
Content-Type: application/octet-stream
Content-Range: bytes 200-299/8388608

[100 bytes]
--lab-boundary--
```

This is a **structural diagram**, not a literal raw Nginx response. Not every server handles multi-range; for basic resumable downloaders, one contiguous range per request is simpler and easier to verify.

## 4. Resuming Must Target the Same File Version

If the file at an unchanged URL gets updated, taking the first half of version A and the second half of version B corrupts the final file. Validators identify the version:

| Validator | Meaning | Notes |
| --- | --- | --- |
| Strong `ETag`, e.g., `"v42"` | Identifies the state of a representation per the server | Can be used in `If-Range` |
| Weak ETag, e.g., `W/"v42"` | Semantically equivalent representations, not guaranteed byte-for-byte identical | **Do not use** weak ETags as `If-Range` values |
| `Last-Modified` | Timestamp the server reports as last modification | Time resolution may not distinguish all rapid edits |

Do not assume an ETag is automatically a cryptographic checksum. ETags can rely on metadata, revisions, or server-specific logic. For critical releases, also verify a **full-file SHA-256 checksum** after downloading.

### 4.1. How Does If-Range Work?

The client downloaded the first 1 MiB and recorded strong ETag `"v42"`. When requesting the remainder:

```http
GET /downloads/large.bin HTTP/1.1
Host: download.example.test
Range: bytes=1048576-
If-Range: "v42"
```

If the validator matches the current representation, the server can return `206` starting at byte 1,048,576. If the validator does not match, the server **ignores Range and returns full 200**, signaling the client to replace the partial file instead of splicing mismatched parts.

```mermaid
flowchart TD
    A["Partial file and validator on hand"] --> B["GET Range + If-Range"]
    B --> C{"Actual status"}
    C -->|206| D["Verify Content-Range and append at exact offset"]
    C -->|200| E["Save entire new version; do not append"]
    C -->|416| F["Check file size and validator"]
    C -->|Other error| G["Stop splicing, handle error"]
```

`If-Range` differs from `If-None-Match`. `If-None-Match` is normally used for conditional GETs and can receive `304 Not Modified`; `If-Range` chooses between **part of a known version** and **the entire representation**.

### 4.2. Client-Side Rules to Keep

- Record downloaded size, versioned URL, and appropriate validator.
- Upon receiving `206`, verify `Content-Range` against the current offset and file size if provided.
- Upon receiving `200`, never append to the partial file.
- Upon receiving `416`, check whether the local file is already complete or if the offset exceeds a changed file.
- Once all parts are assembled, verify total size and checksum if a trusted hash exists.

If an endpoint lacks reliable validators, publish files under **immutable versioned URLs** instead of relying on implicit stability of a mutable URL.

## 5. Serving Large Static Files Directly with Nginx

If the file already exists on a disk readable by Nginx, the server does not need to ask a backend for every byte. This model fits archives, installers, or completed export files.

Example file:

```text
/srv/www/downloads/large.bin
```

Standalone lab configuration:

```nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    # Request optimized file sending where supported.
    sendfile on;

    server {
        listen 8080;
        server_name download.example.test;

        location /downloads/ {
            # /downloads/large.bin -> /srv/www/downloads/large.bin
            root /srv/www;
            autoindex off;

            # Process at most one byte range per request.
            max_ranges 1;

            add_header X-Content-Type-Options nosniff always;
        }
    }
}
```

Notes:

1. `root /srv/www;` appends the URI to root to locate the file. `alias` rules differ from `root`; never swap the two directives without verifying the resulting path.
2. `sendfile on;` can cut extra copies when supported by the OS/config; it does not guarantee every HTTPS or I/O transfer is zero-copy.
3. `max_ranges 1;` caps how many byte ranges Nginx processes. If the range count exceeds the limit, Nginx can treat the request as a normal GET. `max_ranges 0;` disables byte-range handling in that context.
4. `autoindex off;` prevents automatic directory listing. It does **not** replace read permissions and access control policies.
5. `add_header ... always` is an example response header hardening client MIME handling; it does not decide whether the server supports Range.

If Nginx already has `http { ... }`, **do not paste another full `http` block inside it**. Place `server` in the existing HTTP context and consider `sendfile` where appropriate.

### 5.1. Preparing an 8 MiB Test File

In a Linux lab:

```bash
sudo install -d -m 0755 /srv/www/downloads

# Create an 8 MiB sparse file; sufficient for testing offsets and size.
sudo truncate -s 8388608 /srv/www/downloads/large.bin

# Verify the file has the expected byte count.
stat -c '%s %n' /srv/www/downloads/large.bin
```

Files created with `truncate` contain logical holes, useful for testing protocol and length, yet **do not reflect real disk read performance**. Grant Nginx read permission on the file; ensure port 8080 does not clash with another server.

## 6. Testing Range with curl

Before applying changes, run:

```bash
sudo nginx -t
sudo nginx -s reload
```

Reload only when configuration validation passes; use the command suited to your service manager or container.

### 6.1. Full GET

```bash
curl -sS -D - -o /dev/null \
  -H 'Host: download.example.test' \
  http://127.0.0.1:8080/downloads/large.bin
```

Expect `200 OK`, `Content-Length: 8388608`, and likely `ETag`, `Last-Modified`, `Accept-Ranges: bytes`. If 403/404, check `root` path, read permissions, and virtual host first.

### 6.2. GET First 1,024 Bytes

```bash
curl -sS -D - -o /dev/null \
  -H 'Host: download.example.test' \
  -H 'Range: bytes=0-1023' \
  http://127.0.0.1:8080/downloads/large.bin
```

Expected response:

```text
HTTP/1.1 206 Partial Content
Content-Range: bytes 0-1023/8388608
Content-Length: 1024
```

To save the body:

```bash
curl -sS \
  -H 'Host: download.example.test' \
  -H 'Range: bytes=0-1023' \
  -o /tmp/range-first.bin \
  http://127.0.0.1:8080/downloads/large.bin

wc -c /tmp/range-first.bin
```

Expected `wc -c` result is `1024` **assuming actual status is 206 and range matches**. A proper downloader must verify status and `Content-Range`, not solely the output file size.

### 6.3. Fetching a Middle Slice and the Last 512 Bytes

```bash
curl -sS -D - -o /dev/null \
  -H 'Host: download.example.test' \
  -H 'Range: bytes=1024-3071' \
  http://127.0.0.1:8080/downloads/large.bin

curl -sS -D - -o /dev/null \
  -H 'Host: download.example.test' \
  -H 'Range: bytes=-512' \
  http://127.0.0.1:8080/downloads/large.bin
```

A 512-byte suffix on the test file covers `8388096-8388607`. On an intact file, the server normally returns `206` and the matching `Content-Range`.

### 6.4. Unsatisfiable Range

```bash
curl -sS -D - -o /dev/null \
  -H 'Host: download.example.test' \
  -H 'Range: bytes=999999999-' \
  http://127.0.0.1:8080/downloads/large.bin
```

Expect `416` and `Content-Range: bytes */8388608`.

### 6.5. Multi-Range with max_ranges 1

```bash
curl -sS -D - -o /dev/null \
  -H 'Host: download.example.test' \
  -H 'Range: bytes=0-99,200-299' \
  http://127.0.0.1:8080/downloads/large.bin
```

Since the config allows at most one range, Nginx can treat it as a normal GET and return `200`. Limiting range counts helps control the processing cost of abnormal requests.

**Note:** `curl -I` uses the HEAD method. To inspect headers of a **GET with Range**, prefer `curl -D - -o /dev/null`; HEAD is not a complete substitute test.

## 7. Testing If-Range and Resuming

### 7.1. Fetching the Current Version's Validator

```bash
curl -sS -D - -o /dev/null \
  -H 'Host: download.example.test' \
  http://127.0.0.1:8080/downloads/large.bin
```

Record the real strong ETag, illustrated here as `"v42"`. The ETag Nginx returns for the lab file may differ from the illustrative string, so **substitute the real value** to test the matching branch.

### 7.2. When Validator Matches

```bash
# Replace "v42" with the actual strong ETag recorded.
curl -sS -D - -o /dev/null \
  -H 'Host: download.example.test' \
  -H 'Range: bytes=1048576-' \
  -H 'If-Range: "v42"' \
  http://127.0.0.1:8080/downloads/large.bin
```

If the ETag matches, you typically get `206` with `Content-Range: bytes 1048576-8388607/8388608`. If it does not match, you typically get a full `200`.

### 7.3. Intentionally Sending an Outdated Validator

```bash
curl -sS -D - -o /dev/null \
  -H 'Host: download.example.test' \
  -H 'Range: bytes=1048576-' \
  -H 'If-Range: "old-version-never-matches"' \
  http://127.0.0.1:8080/downloads/large.bin
```

Expect the server to return a full `200 OK`. The takeaway is why **partial files must be discarded** once the version is no longer compatible.

### 7.4. Using a Resume-Capable Downloader

`curl` has an option to derive the offset from an existing local file's size:

```bash
# /tmp/large-copy.bin already holds the initial portion of the same file.
curl -C - -o /tmp/large-copy.bin \
  http://download.example.test:8080/downloads/large.bin
```

`-C -` does not itself prove the existing piece matches the right file version. Verify responses, errors, validators, and the complete file checksum. Never append using a dynamic URL whose content changes arbitrarily.

## 8. Downloads Through Reverse Proxy and Upstream

When files live on a backend or object storage, Nginx acts as an HTTP reverse proxy:

```mermaid
flowchart LR
    C["Client: Range, If-Range"] --> N["Nginx proxy"]
    N --> B["Backend or HTTP storage"]
    B --> N
    N --> C
```

Example Nginx sitting in front of backend `127.0.0.1:9000`:

```nginx
# Both blocks sit inside http { ... }.
upstream download_backend {
    server 127.0.0.1:9000;
    keepalive 16;
}

server {
    listen 8080;
    server_name download.example.test;

    location /downloads/ {
        # Preserve /downloads/... path when there is no rewrite.
        proxy_pass http://download_backend;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;
        proxy_set_header X-Forwarded-Proto $scheme;
        # Avoid sending Connection: close when reusing upstream connections.
        proxy_set_header Connection "";

        proxy_connect_timeout 3s;
        proxy_read_timeout 60s;

        # Stream more directly, without proxy cache in this example.
        proxy_buffering off;
    }
}
```

With `proxy_pass http://download_backend;` (no URI part), the original request path is usually preserved when no rewrite happened earlier. Using `proxy_pass http://download_backend/;` replaces the `/downloads/` prefix with `/`; the backend sees a different path. Verify real routes instead of randomly altering slashes.

### 8.1. How Are Range and If-Range Forwarded?

Nginx HTTP proxy normally forwards client request headers unless altered by a directive or module. Still, do not claim the backend received `Range` solely because the client sent it. Inspect headers in backend echo/logs.

If you need to pass both headers explicitly in a `location` without special Range/cache strategies, you can use:

```nginx
proxy_set_header Range $http_range;
proxy_set_header If-Range $http_if_range;
```

An empty value prevents Nginx from emitting that header. **Do not force forwarding the original Range** when using `slice` or a module that builds new ranges, as that can break caching logic or sub-responses.

### 8.2. When Upstream Does Not Support Range

The backend may ignore `Range` and return `200` with the whole file. Nginx can forward that response to the client; under certain configurations, it also has proxy-layer byte-range handling. Yet it **does not** fabricate a fixed `Content-Range` header or flip status to `206` if the body does not match the byte span.

The `proxy_force_ranges on;` directive enables byte-range handling for proxied responses even when the upstream does not advertise `Accept-Ranges`. Using it requires thoroughly testing content representations, length, validators, buffering, and the real backend. If the product requires efficient resumable downloads, it is best for the backend/storage to honor Range contracts directly.

### 8.3. Checking Responses at Each Hop

Run the exact same request:

```bash
# Directly to backend (adjust actual route).
curl -sS -D - -o /dev/null \
  -H 'Range: bytes=0-1023' \
  http://127.0.0.1:9000/downloads/large.bin

# Through Nginx.
curl -sS -D - -o /dev/null \
  -H 'Host: download.example.test' \
  -H 'Range: bytes=0-1023' \
  http://127.0.0.1:8080/downloads/large.bin
```

If the backend returns 206 while Nginx returns 200, check for `proxy_cache`, `proxy_set_header Range`, rewrites, modules, or cache states changing behavior. If both return 200, confirm whether the origin supports byte-ranges at all.

## 9. Buffering, Streaming, and Timeouts

### 9.1. proxy_buffering on/off

`proxy_buffering` controls how Nginx buffers **responses from upstream**:

| Configuration | Common behavior | Trade-off |
| --- | --- | --- |
| `proxy_buffering on;` | Nginx receives and holds part of the response in RAM buffers, possibly using temp files on disk | Helps upstream release connections earlier when clients are slow, yet raises I/O/buffer demand |
| `proxy_buffering off;` | Nginx forwards data incrementally as received from backend | Can reduce buffering and initial latency, yet backend may hold connections longer for slow clients |

**Enabling buffering does not mean multi-GiB files sit completely in RAM.** Nginx uses bounded buffers and temp files. **Disabling buffering does not eliminate all buffers**, because sockets, TLS, CDNs, and apps still maintain their own buffers.

Directives such as `proxy_buffers`, `proxy_buffer_size`, `proxy_max_temp_file_size`, and `proxy_temp_file_write_size` govern how Nginx uses buffers and temporary files. Specifically, `proxy_max_temp_file_size 0;` does not cap the file size clients are permitted to download; it affects temp-file writing during proxy buffering.

`proxy_request_buffering`, by contrast, controls the **request body sent from client to upstream** (usually tied to uploads), not directly streaming **download responses**.

### 9.2. Timeouts Are Usually Not Whole-File Deadlines

Example:

```nginx
proxy_connect_timeout 3s;
proxy_read_timeout 60s;
send_timeout 60s;
```

- `proxy_connect_timeout` limits establishing the connection to upstream.
- `proxy_read_timeout` generally limits the time **between reads** of data from upstream, not "the file must finish downloading in 60 seconds."
- `send_timeout` relates to the wait interval sending data to the client, not the total duration of the download.

A download taking many minutes can be completely valid as long as data keeps moving. Account for timeouts at CDNs, load balancers, backends, browsers, and proxies; raising a single Nginx timeout may not solve an issue elsewhere.

### 9.3. Byte Rate Limits Differ from Request Rate Limits

`limit_rate` can cap response transmission speed:

```nginx
location /downloads/ {
    root /srv/www;
    limit_rate 1m;
}
```

`limit_rate` applies to the transmission speed of **each request**; it does not automatically cap total bandwidth across all concurrent connections from one user. `limit_req` limits **request rate**, not directly capping total bytes. If a client opens parallel range downloads, also evaluate `limit_conn` and other operational caps.

## 10. Combining Range with Cache: Consistency of Version and Representation

Repeated large downloads can benefit from `proxy_cache` or a CDN, yet caching raises new questions:

- Is the cache storing full `200` or partial `206`?
- Does the cache key distinguish URL, query, version, and factors affecting representation?
- Do byte slices served from cache share the **same ETag/version**?
- Does the file contain per-user data, session state, or signed URLs?
- Does `Content-Encoding` vary by `Accept-Encoding` or proxy layer?
- When a file updates, how does invalidation/purging handle every slice?

Do not store a `206` body under a shared key for the whole file and replay it as full content. Nginx has specific caching and Range-handling mechanisms; test cache hits/misses, 206/200/416, validators, and version updates.

### 10.1. The slice Module (Advanced)

`ngx_http_slice_module` splits large representations into **slices** to fetch and cache in segments. Not every Nginx build includes this module; verify your build and version documentation.

Reference configuration skeleton, **not a complete deployable file**:

```nginx
# Assumes http already has proxy_cache_path creating zone download_cache
# and Nginx is built with ngx_http_slice_module.
location /downloads/ {
    slice 1m;

    proxy_cache download_cache;
    proxy_cache_key "$scheme$proxy_host$request_uri$slice_range";
    proxy_cache_valid 200 206 1h;

    proxy_set_header Range $slice_range;
    proxy_pass http://download_backend;
}
```

`$slice_range` represents the current slice's byte range and must be part of the cache key so slices do not collide. When using `slice`, **do not overwrite `Range` with `$http_range`**, as that breaks slice requests. Also design upstream byte-range support, cache zones, security, TTLs, ETags, invalidation, and slice limits with background cache features if used.

### 10.2. Private Files with X-Accel-Redirect

If the backend must check permissions before downloading, let Nginx handle file transfer once the backend authorizes it. The backend returns `X-Accel-Redirect` to an `internal` location:

```nginx
server {
    listen 8080;
    server_name download.example.test;

    # Backend verifies access permission for the report ID.
    location /api/downloads/ {
        proxy_pass http://auth_backend;
        proxy_set_header Host $host;
    }

    # Not directly reachable via public URI.
    location /protected-files/ {
        internal;
        alias /srv/private-downloads/;
        max_ranges 1;
    }
}
```

Once the user is authorized, the backend returns:

```http
X-Accel-Redirect: /protected-files/report-123.bin
```

Nginx performs an internal redirect and serves the file if the mapped path is valid. This can combine with static Range serving, yet **must be tested end-to-end through `/api/downloads/`**, not just by calling the internal location.

`internal` blocks external clients from requesting that location directly; it **does not replace** backend authentication/authorization or file path/symlink checks. The backend must never concatenate unsanitized client input into `X-Accel-Redirect`.

## 11. Protecting Integrity, Access Rights, and Resources

### 11.1. Every Range Request Still Needs Authorization

A request asking for `bytes=1048576-` is still a resource download request. If the file requires authentication, the application must enforce checks on every request per policy. Do not allow remaining segments to be fetched using an expired URL/credential if the security contract forbids it.

Caching must isolate per-user data; misconfiguring `Cache-Control`, `Vary`, or cache keys can leak private data. Signed URLs, cookies, bearer tokens, and object-level permissions must be enforced at the proper layers.

### 11.2. Immutable URLs Prevent Bad Splices

Instead of overwriting a release file at the same URL while clients are downloading:

1. Create the complete new file version.
2. Verify size, checksum, and file permissions.
3. Publish under a versioned or hash-based URL/filename.
4. Update manifests or reference links.
5. Retain the old version for a reasonable download/resume window.

In export systems, create temporary files tied to an export ID and TTL. If a file changes mid-read, `If-Range`/ETag cannot save every inconsistent storage race; stable content publishing is essential.

### 11.3. Range Is Not the Only Overload Defense

Clients can send multi-range requests or open many parallel connections to download concurrently. `max_ranges` caps ranges per request where Nginx handles Range, yet does not replace `limit_req`, `limit_conn`, auth, quotas, timeouts, and resource caps. Pick limits matching the real app: for simple resumable downloaders, one range per request is usually enough.

### 11.4. Do Not Mix Bytes Across Content-Encodings

Byte ranges on a `Content-Encoding: gzip` response differ from ranges on an uncompressed response. For downloads of ZIPs, videos, or already-compressed archives, extra HTTP compression is usually unnecessary. If encoded variants exist, validators and caches must distinguish each representation so clients never splice mismatched bytes.

## 12. Logging and Diagnosing Range Issues

Log the Range requested by the client, status returned, and actual bytes sent. Example in `http`:

```nginx
log_format download_range
    '$remote_addr "$request" '
    'status=$status range="$http_range" '
    'sent_range="$sent_http_content_range" '
    'body_bytes_sent=$body_bytes_sent '
    'upstream_status="$upstream_status" '
    'upstream_time="$upstream_response_time" '
    'request_time=$request_time';

server {
    listen 8080;
    server_name download.example.test;

    access_log /var/log/nginx/download-range.log download_range;

    location /downloads/ {
        root /srv/www;
        max_ranges 1;
    }
}
```

| Variable | Meaning |
| --- | --- |
| `$http_range` | `Range` header on the client request, may be absent |
| `$status` | Final HTTP status Nginx sent to the client |
| `$sent_http_content_range` | `Content-Range` Nginx actually sent, if any |
| `$body_bytes_sent` | **Body** bytes sent to the client |
| `$upstream_status` | Backend status, if applicable |
| `$upstream_response_time` | Upstream response time as measured by Nginx |
| `$request_time` | Request processing time at Nginx |

For static files, upstream fields are normally empty or `-`. With reverse proxying, add backend-side evidence to check whether the origin genuinely returned 206 or Nginx altered behavior. If the client disconnects, bytes sent may be less than the expected `Content-Length`.

**Safety note:** download URLs or query strings can carry signed tokens or private identifiers; do not log and share logs containing full sensitive details carelessly. Choose appropriate retention and access permissions.

### 12.1. Symptom Table

| Symptom | Possibilities | How to verify |
| --- | --- | --- |
| Sending Range always returns 200 | Server ignores Range; `max_ranges`; `If-Range` mismatch; proxy/cache alters request | Check status, `Content-Range`, and validators |
| Receiving 206 yet spliced file is corrupt | Appended at wrong offset; mixed versions; mismatched compression; missing checksum | Verify each slice's `Content-Range` and final hash |
| Receiving 416 | Offset past file end, truncated file, stale resume metadata | Check `Content-Range: bytes */N` |
| Direct backend returns 206, via Nginx returns 200 | Proxy/cache/headers/rewrites differ | Send identical request through each hop |
| Large downloads cause high disk I/O | Proxy buffering using temp files, large cache | Measure temp files, disk usage, buffered responses |
| Slow backend, 504 | Long wait on upstream, hung backend, network drop | Error log, `proxy_read_timeout`, backend logs |
| Slow clients pin upstream connections | Proxy buffering off or many concurrent clients | Measure connection count and per-request duration |
| Private files downloaded outside auth flow | Public static root, missing `internal`, backend bypass | Test direct URL, check permissions and routing |
| Slices from cache have wrong version | Inconsistent cache key, ETag, invalidation | Test hits/misses and versions |
| Failures happen only behind CDN | CDN alters encoding/caching/Range | Compare origin, Nginx, and CDN |

### 12.2. Short Debugging Workflow

1. Confirm file existence, length, version, and read permissions.
2. Check full GET (200), ETag, Last-Modified, Content-Encoding.
3. Test `Range: bytes=0-0` and `Range: bytes=0-1023`.
4. Test an out-of-bounds offset to verify `416` responses.
5. Test `If-Range` with both matching and non-matching validators.
6. Compare responses from backend, Nginx, and CDN.
7. Verify received byte counts, assembly order, and final file checksum.

## 13. Practice Exercises

### Exercise A: Computing Content-Range

A file is 10,000 bytes long; the client sends:

```http
Range: bytes=2500-4999
```

**Requirement:** calculate start byte, end byte, body length, and `Content-Range` header value.

**Answer:** bytes 2500 through 4999, totaling `4999 - 2500 + 1 = 2500` bytes. Header is `Content-Range: bytes 2500-4999/10000`.

### Exercise B: Predicting Status Codes

Assume a stable 8 MiB file and Nginx supports Range:

| Request | Typical result |
| --- | --- |
| No Range | `200 OK`, full file |
| `Range: bytes=0-0` | `206`, 1 byte |
| `Range: bytes=-512` | `206`, last 512 bytes |
| `Range: bytes=8388608-` | `416`, no bytes remain at this offset |
| `Range: bytes=0-99999999` | `206`, valid overlap clamped to end |
| `Range: bytes=0-99,200-299` when `max_ranges 1` | May be treated as a full GET and return 200 |

### Exercise C: Fixing a Broken Resumable Downloader

A client downloaded bytes `0-1048575` of version A. It sends Range for the remainder yet receives `200 OK` of version B, and appends it onto version A.

**Requirement:** describe how to fix this.

**Hint:** store the validator when downloading the first chunk, send `If-Range` with Range, append only upon receiving `206` at the right offset, discard partial data if receiving a full `200`, check `416`, and verify the complete file hash.

### Exercise D: Choosing Buffering

A backend must serve a 3 GiB file to hundreds of slow clients. Someone proposes `proxy_buffering off;` system-wide to avoid temp files.

**Requirement:** evaluate both sides of the decision.

**Suggested answer:** it can reduce response buffering/temp disk writes in some cases, yet extends how long the backend holds connections for slow clients. Measure RAM, temp disk, upstream connections, throughput, and latency. Consider static file serving or dedicated caching/object storage when content is already complete.

### Exercise E: Private Files with Range Support

An API generates per-user reports. Propose how the backend can verify permissions without streaming entire large files itself.

**Suggested answer:** the backend authenticates the report ID and permissions, picks a safe file path, and returns `X-Accel-Redirect` to an `internal` location. Nginx serves the file and Range per policy; test both the authenticated path and that clients cannot call the internal URI directly.

### Exercise F: CDN Corrupting Checksums

Files download cleanly directly through Nginx, yet through the CDN resuming produces wrong hashes.

**Suggested checks:** `Content-Encoding`/`Vary`, `ETag`/`If-Range`, `206`/`Content-Range` status across each hop, cache keys, invalidation, CDN representation transforms, and how the client splices parts.

## 14. Pre-Deployment Checklist

- [ ] File URL/version remains stable long enough for downloads/resumes.
- [ ] Full GET and `Content-Type`, `Content-Length`/`ETag`/`Last-Modified` headers verified.
- [ ] Start, middle, suffix, past-end, and multi-range requests tested per policy.
- [ ] Client verifies `206` response and `Content-Range` before appending.
- [ ] Client never appends a full `200` response onto a partial file.
- [ ] Static root/alias, file permissions, `sendfile`, and `max_ranges` verified.
- [ ] For reverse proxying, `Range`/`If-Range` forwarding and upstream status verified.
- [ ] Buffering, timeouts, cache, and bandwidth limits measured under workload.
- [ ] Private resources authenticate every request, avoiding shared-cache cross-user leaks.
- [ ] `Content-Encoding`, `ETag`, and checksums consistent across downloads.
- [ ] Logs capture status, Range, Content-Range, bytes sent, and 502/504 errors.
- [ ] `nginx -t` passes; controlled reload and smoke test run on the live path.

---

### Remember

HTTP byte-ranges let clients request a slice of a file using `Range` and receive `206 Partial Content` with `Content-Range`. When a range is invalid, `416` may be returned; when Range is ignored or `If-Range` mismatches, clients may receive a full `200`. Thus **safe resumption always checks status, offset, and content version**.

Nginx can serve static files directly or proxy downloads from backends. Combine Range with `sendfile`, buffering, timeouts, caching, resource limits, authorization, and observability. A complete test must verify actual bytes, length, validators, and the end-to-end checksum of the assembled file.
