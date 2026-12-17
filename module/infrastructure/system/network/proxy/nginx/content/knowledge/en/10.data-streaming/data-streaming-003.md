# Request Header Buffers, Request Body Buffers, and Temporary Files

An HTTP request passing through Nginx typically consists of a **request line**, **headers**, and, depending on the method/business logic, a **request body**. For a page fetch, the body may be empty; for a JSON POST, multipart upload, or large file upload API, the body can span megabytes or gigabytes. Nginx must read this data from the client, enforce limits, potentially buffer it in memory or write it to **temporary files** before forwarding it to the backend application.

Therefore, three easily confused configuration groups must be distinguished:

- **Request header buffers** determine how large a request line and header fields Nginx can read.
- **Request body buffers and limits** determine how large a body is accepted, what portion is temporarily held in RAM, and when the filesystem is needed.
- **Upstream body forwarding policy** determines whether Nginx waits to receive the full body before proxying or forwards incrementally while the client is still sending.

This lesson belongs to the **Data Streaming** chapter of the **NETWORK_PROXY_NGINX** module. The goal is to configure and diagnose Nginx as a web server/reverse proxy for virtual hosts, locations, upstreams, and load balancing; while also understanding impacts on TLS/HTTPS, caching, WebSocket, gRPC, traffic limits, logging, and backend stability. The focus here is **request data flowing from the client into Nginx**, not to be confused with **response buffering from the backend back to the client**.

## 1. Through Which Stages Does Nginx Receive a Request?

A simplified flow:

~~~mermaid
flowchart TD
    C["Client<br/>POST /api/upload"] --> H["Nginx reads request line and headers"]
    H --> V{"Request line/headers valid,<br/>within limits?"}
    V -->|"No"| X["Reject request<br/>400 / 414 or related error"]
    V -->|"Yes"| B["Read request body,<br/>check size limit"]
    B --> S{"proxy_request_buffering?"}
    S -->|"on"| M["Buffer body<br/>RAM and possibly temp file"]
    M --> U["Forward body to upstream"]
    S -->|"off"| T["Forward body incrementally<br/>while receiving from client"]
    T --> U
    U --> A["Application reads/processes body"]
    A --> R["Response via Nginx to client"]
~~~

This is a general model for typical HTTP reverse proxying: in some cases Nginx can reject early based on headers (for example **Content-Length** exceeding the limit), while for incrementally transferred uploads the limit can only be determined as data continues arriving. HTTP/2 uses a different frame transport mechanism than HTTP/1.1, yet administrators still need to account for total volume, wait times, and how Nginx passes the body to the upstream.

Not every request needs the entire body read: a location using **return** to respond immediately may not consume the body the way a proxied request or a real upload application does. Therefore, when testing buffering, you need an endpoint that actually receives and reads the body; configuring **return 200** in Nginx alone is insufficient to verify temporary file writes.

## 2. Distinguishing Headers, Bodies, and Response Buffering

Suppose the client sends:

~~~http
POST /api/files HTTP/1.1
Host: upload.example.test
Content-Type: application/octet-stream
Content-Length: 131072
Authorization: Bearer <token-redacted>

<131072 bytes of file data>
~~~

In this example:

- **Request line** is `POST /api/files HTTP/1.1`.
- **Request headers** include Host, Content-Type, Content-Length, and Authorization; these are metadata, not file contents.
- **Request body** is the 131,072 bytes of content following the blank line separating headers from body.
- **Response headers/body** appear only when Nginx or the upstream returns a result.

Three buffer groups in Nginx serve different purposes:

| Group | Typical directives | Data flow |
| --- | --- | --- |
| **Client request headers** | client_header_buffer_size, large_client_header_buffers | Client → Nginx, before body processing |
| **Client request body** | client_max_body_size, client_body_buffer_size, client_body_temp_path, client_body_timeout, proxy_request_buffering | Client → Nginx → upstream |
| **Upstream response headers/body** | proxy_buffer_size, proxy_buffers, proxy_buffering, proxy_temp_path | Upstream → Nginx → client |

**proxy_buffering** and **proxy_request_buffering** are not two spellings of the same option. The former controls Nginx receiving and buffering the **response from upstream**; the latter controls Nginx buffering the **request body before sending upstream**. Changing proxy_buffering to fix large request uploads is usually the wrong direction.

## 3. Request Headers: client_header_buffer_size

The **client_header_buffer_size** directive sets the initial buffer size Nginx uses to read the header portion of a request. Example:

~~~nginx
http {
    client_header_buffer_size 1k;
    # Other server blocks go here.
}
~~~

If the request line or a header field does not fit in the small buffer, Nginx can use **larger buffers** configured by large_client_header_buffers. Thus **client_header_buffer_size is not the absolute total limit of all headers in a request**.

Larger-than-normal request headers can come from:

- Long **Cookies** holding extensive application state.
- **Authorization** headers carrying large tokens.
- Custom headers from API gateways or tracing systems.
- URLs with overly long query strings in the request line.

However, raising buffer sizes is not the best fix for every case. Bloated cookies or oversized tokens may point to suboptimal application design; many large headers also increase the memory footprint that can be occupied under high concurrency.

### 3.1. large_client_header_buffers and Per-Field Limits

Example:

~~~nginx
http {
    client_header_buffer_size 1k;
    large_client_header_buffers 4 16k;
}
~~~

This is an illustrative configuration: Nginx can use up to **four large buffers, 16 KiB each**, when needed to handle large request lines/headers. What matters especially is:

- The **request line** must not exceed the size of **one** large header buffer; exceeding it usually results in **414 Request-URI Too Large**.
- An **individual header field** must also fit within **one** large header buffer; exceeding it usually results in **400 Bad Request** per Nginx's mechanism.
- Do not interpret **4 × 16 KiB = allowing a single 64 KiB header field**. Buffer count and buffer size have distinct meanings.
- Buffers are not necessarily allocated in full for every connection upfront; Nginx allocates on demand and manages memory lifecycle.

Nginx may use an internal code to signal an oversized header and then map it to HTTP 400 for the client. Do not assume every version/infrastructure returns 431 just because another framework uses 431 Request Header Fields Too Large. Check the **actual status Nginx returns** and the error log.

### 3.2. Header Buffers Do Not Solve Large Request Bodies

If a client uploads a 50 MiB file with headers totaling only a few hundred bytes, increasing large_client_header_buffers will **not** help the upload pass **client_max_body_size**. Conversely, increasing client_body_buffer_size will not fix a Cookie exceeding the header threshold.

**Diagnostic principle:** if a request is rejected before the body is read and the log reports **oversized request line/header**, inspect the header group; if the log reports **oversized request body**, inspect the body group.

## 4. Limiting Body Size with client_max_body_size

**client_max_body_size** sets the maximum allowed size of the **request body** accepted by Nginx. Example:

~~~nginx
server {
    listen 443 ssl;
    server_name upload.example.test;

    # Example allowing bodies up to 20 MiB.
    client_max_body_size 20m;

    # TLS directives and locations must be declared in a real environment.
}
~~~

If the body exceeds the limit, Nginx typically returns **413 Request Entity Too Large** (modern name: **Content Too Large**). From the client's perspective, this is an oversized request error, not an upstream 502 error.

Key points to understand:

1. This is a **body** limit, not a request header limit, a single JSON field size, or the file size shown to the user in the UI.
2. **multipart/form-data** uploads add boundaries and per-part metadata; total bytes sent over HTTP can exceed the file size alone.
3. If the client sends a sufficiently large **Content-Length**, Nginx can reject immediately without reading the whole body; for incrementally sent data, Nginx can detect the breach during reception.
4. It can be configured at **http**, **server**, or **location** scope; verify which location is actually matched.
5. The value **0** disables this directive's size check; it **should not** be used as a default on public APIs.

Example differentiating limits:

~~~nginx
server {
    listen 80;
    server_name api.example.test;

    # General limit for the server.
    client_max_body_size 1m;

    location /api/upload/ {
        # Only the upload path is permitted larger bodies.
        client_max_body_size 100m;
        proxy_pass http://upload_backend;
    }

    location /api/ {
        proxy_pass http://api_backend;
    }
}
~~~

A **POST /api/upload/image** request can be allowed up to 100 MiB in this model; a **POST /api/orders** request remains under the general 1 MiB limit. The examples do not declare the upload_backend/api_backend upstreams and are therefore snippets to integrate into a configuration with valid upstreams.

**Do not overlook limits at other layers:** CDNs, load balancers, gateways, frameworks, backend web servers, and applications may enforce their own limits. Nginx allowing 100 MiB does not guarantee the backend accepts 100 MiB.

## 5. client_body_buffer_size: In-Memory Body Buffer

**client_body_buffer_size** determines the buffer size Nginx uses to read the body from the client. Example:

~~~nginx
location /api/upload/ {
    client_max_body_size 100m;
    client_body_buffer_size 128k;
    proxy_pass http://upload_backend;
}
~~~

With request buffering enabled as appropriate, when a body does not fit in memory buffers, Nginx can **write the body or part of it to a temporary file on disk**. This does not mean Nginx only permits uploads up to 128 KiB:

- **client_max_body_size 100m** controls the accepted body size limit.
- **client_body_buffer_size 128k** relates to buffer capacity in RAM.
- **client_body_temp_path** relates to where Nginx writes temporary files if needed.
- **proxy_request_buffering** relates to whether Nginx buffers the entire body before proxying or forwards incrementally to the upstream.

For example, with a 12 MiB body, client_max_body_size 100 MiB, and client_body_buffer_size 128 KiB: the request is **not rejected merely because 12 MiB exceeds 128 KiB**. Nginx can use a temporary file to receive the data before passing it along to the backend.

Do not interpret **client_body_buffer_size** as a fixed number of RAM bytes allocated for every request. Actual allocation depends on protocol, body size, buffering mode, and implementation details; nevertheless, raising buffers across very high concurrent connections can still drive RAM usage high.

## 6. client_body_temp_path: How Does a Body Spill to the Filesystem?

When a temporary file is needed for a **request body**, Nginx stores it in the directory configured by **client_body_temp_path**. Example:

~~~nginx
http {
    client_body_temp_path /var/cache/nginx/client_temp 1 2;
}
~~~

Meaning:

- **/var/cache/nginx/client_temp** is the root directory for temporary request bodies. The exact path in an actual installation may differ.
- The parameters **1 2** describe the subdirectory hierarchy based on filename hashing, preventing too many files from piling into a single directory.
- Nginx needs permission to create, write, read, and delete the corresponding files/directories under the worker user and system security policies (e.g., SELinux/AppArmor if present).

Do not copy the path above assuming any environment creates it automatically: **verify that the directory exists, permissions, free storage space, and security policies** before use. Nginx may have a default path depending on build/package options.

~~~text
Client sends large body
       |
       v
Nginx receives data chunks
       |
       +----> Uses memory buffers for read data
       |
       +----> When needed: writes request body to client_body_temp_path
                     |
                     v
               /var/cache/nginx/client_temp/...
                     |
                     v
               Nginx reads data to send to backend
~~~

Typical log message:

~~~text
a client request body is buffered to a temporary file
~~~

Such a message is **not an error by default**. It indicates Nginx is using a temporary file, usually logged at warning level. If the request completes and the backend receives all data, this may be normal behavior for the configuration. Only when it spikes, causes delays, fills the disk, or triggers write errors should it be investigated as a performance/operational issue.

### 6.1. Temporary File Lifecycle

In normal operation, temporary files for requests have a lifecycle tied to request processing and are cleaned up by Nginx. **Do not treat this directory as long-term storage for uploaded files.** If the application needs to keep files, the backend or object storage must persist the data safely after validation/inspection.

Conversely, the **client_body_in_file_only** directive can alter how files are stored and cleaned up:

~~~nginx
# Primarily for integration or controlled diagnostics.
client_body_in_file_only clean;
~~~

- **on** requires the body to be saved to a file, and the file is **not automatically deleted after request processing** under the directive's normal behavior; this risks accumulating sensitive data.
- **clean** also writes the body to a file, but configures Nginx to **remove the file after processing**.
- **off** is the normal default behavior, not forcing every body into a file solely due to the directive.

Do not enable **client_body_in_file_only on** system-wide as a trick to fix upload errors. If an application is required to read the file via the **$request_body_file** variable, you must understand permissions, file lifecycle, and how the backend is configured to receive the data. Do not put raw temporary file paths or body contents into public logs.

### 6.2. The Limit of "Adding RAM to Avoid Disk Writes"

Suppose a server receives 1,000 concurrent upload requests. If each request actually consumes an extra 1 MiB of buffer memory, that part alone could require roughly **1 GiB of RAM**, excluding connections, headers, workers, TLS, upstream responses, and OS memory.

This is a **maximum-pressure estimate under a specific assumption**, not a fixed Nginx allocation formula. Raising client_body_buffer_size to avoid temporary files for all requests can trade a **disk I/O** problem for a **RAM pressure** problem. Measure memory, disk, concurrency, and upload size distributions before tuning.

## 7. proxy_request_buffering: Buffer Everything or Forward Incrementally to Upstream?

This is the most important directive when deciding **when the backend starts receiving the request body**.

### 7.1. Default Mode: proxy_request_buffering on

~~~nginx
location /api/upload/ {
    client_max_body_size 100m;
    client_body_buffer_size 128k;
    proxy_request_buffering on;
    proxy_pass http://upload_backend;
}
~~~

When **on**, Nginx normally **reads the entire request body from the client before starting to send the body/request to the upstream**. If the body exceeds RAM buffers, Nginx can use temporary files.

Advantages:

- The backend does not need to hold a connection waiting for a slow client upload throughout data transfer to Nginx.
- Nginx can verify it received the full body before forwarding to the application.
- Easier to fail over the request to another upstream in suitable cases **before starting to send the body**.

Trade-offs:

- The client may finish uploading to Nginx before the backend receives any data; total latency until the backend starts processing increases.
- Large bodies and many concurrent requests increase RAM, disk, and temporary I/O demand.
- Nginx needs sufficient temporary space and time to receive the data.

### 7.2. Incremental Forwarding: proxy_request_buffering off

~~~nginx
location /api/upload/ {
    client_max_body_size 100m;
    proxy_request_buffering off;
    proxy_http_version 1.1;
    proxy_pass http://upload_backend;
}
~~~

When **off**, Nginx can **forward the body to the upstream while continuing to receive the body from the client**, instead of waiting for the entire upload to land in a temporary file first.

Advantages:

- The backend can start reading/processing data earlier.
- Can reduce Nginx's temporary request-body storage needs for streaming upload flows.
- Useful when the upstream is designed to consume bodies as streams.

Trade-offs:

- The upstream may have to hold connections open as long as slow client uploads take.
- Once Nginx has begun forwarding the body to an upstream, it typically **cannot safely replay the request to another upstream** using normal retry mechanisms.
- The backend must handle chunked bodies, disconnects, partial uploads, and request cancellations.

**Protocol warning:** for requests using **HTTP/1.1 chunked transfer encoding**, Nginx may still buffer the body despite proxy_request_buffering off, **unless HTTP/1.1 is enabled for proxying to the upstream**. That is why the `off` example sets **proxy_http_version 1.1**; however, actual behavior still depends on client type, how the body is sent, middleware, and Nginx version/configuration.

**proxy_request_buffering off is not a promise of "never any buffer or temp file."** Nginx still requires buffers for I/O handling, and other modules may require reading the body; do not infer behavior from a single directive line alone.

### 7.3. Comparing the Two Modes on the Same Request

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant A as Backend
    Note over C,A: proxy_request_buffering on
    C->>N: Send body incrementally
    C->>N: Finish sending body
    Note over N: May buffer in RAM/temp file
    N->>A: Start sending body after receiving full body
    A-->>N: Response
    N-->>C: Response
    Note over C,A: proxy_request_buffering off
    C->>N: Send first part of body
    N->>A: Forward first part
    C->>N: Send next part
    N->>A: Forward next part
    A-->>N: Response after app finishes processing
    N-->>C: Response
~~~

The diagram is a conceptual model, not a guarantee of per-byte ordering on the wire; Nginx and the OS may coalesce data across different read/write operations.

## 8. Related Timeouts: Do Not Confuse with Buffer Capacity

| Directive | Target | Effect |
| --- | --- | --- |
| **client_header_timeout** | Reading request headers | Time limit to receive headers; timeout can return 408 |
| **client_body_timeout** | Operations reading request body from client | Wait time between data reads, not total time allowed for the entire upload |
| **client_max_body_size** | Request body size | Body limit, can return 413 |
| **client_body_buffer_size** | Body buffer | Buffer capacity for reading the body in RAM |
| **proxy_connect_timeout** | Connection from Nginx to upstream | Wait limit to establish upstream connection |
| **proxy_send_timeout** | Sending request to upstream | Timeout between write operations to upstream, not total request processing time |
| **proxy_read_timeout** | Reading response from upstream | Timeout between response read operations, not total response duration |

Configuration snippet example:

~~~nginx
server {
    listen 80;
    server_name upload.example.test;

    client_header_timeout 15s;
    client_body_timeout 30s;
    client_max_body_size 100m;

    location /api/upload/ {
        proxy_connect_timeout 3s;
        proxy_send_timeout 60s;
        proxy_read_timeout 120s;
        proxy_pass http://upload_backend;
    }
}
~~~

Do not fix every upload timeout by raising proxy_read_timeout: if the client does not send the body fast enough, the issue may lie in **client_body_timeout**. If the backend takes long to process after receiving the body, investigate **proxy_read_timeout**, the application, and network layers. All illustrative durations must be tuned to SLAs and infrastructure limits.

## 9. Practical Configuration Example for JSON API and Upload

Assume:

- **/api/** mainly receives small JSON and needs fast responses.
- **/api/upload/** allows multipart or binary uploads up to 50 MiB.
- API backend is at **10.0.1.11:8080** and upload backend is at **10.0.1.12:9090**.
- Nginx receives plain HTTP in a test environment; if using real HTTPS, add `listen ssl` and valid certificates.

Example placed in the **http** context:

~~~nginx
upstream api_backend {
    server 10.0.1.11:8080;
}

upstream upload_backend {
    server 10.0.1.12:9090;
}

# Only use the temp path after verifying it is writable.
client_body_temp_path /var/cache/nginx/client_temp 1 2;

server {
    listen 8080;
    server_name upload.example.test;

    client_header_buffer_size 2k;
    large_client_header_buffers 4 16k;
    client_header_timeout 15s;
    client_body_timeout 30s;
    client_max_body_size 1m;

    location /api/upload/ {
        client_max_body_size 50m;
        client_body_buffer_size 128k;
        proxy_request_buffering on;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;
        proxy_connect_timeout 3s;
        proxy_read_timeout 120s;
        proxy_pass http://upload_backend;
    }

    location /api/ {
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;
        proxy_pass http://api_backend;
    }
}
~~~

**Scope explanation:**

- Directives in **http** apply as defaults inherited by server/location blocks when not overridden, per contexts allowed by Nginx.
- Location **/api/upload/** is a longer prefix than **/api/**, so with only these two prefixes configured, upload requests enter the file-handling branch.
- Upload bodies are capped at **50m**; JSON on other URIs generally remains under **1m**.
- **proxy_request_buffering on** lets Nginx receive the body first and use temporary files when needed.
- Both proxy_pass directives have **no URI part**, so they generally preserve the `/api/...` path sent by the client; the backends must have matching routers.

**Important matching note:** if the server has a regex location that can match **/api/upload/file.json**, the regex can still override a regular prefix. If the goal is to protect the upload branch from static-file regexes, consider **location ^~ /api/upload/** when it is the longest prefix, and re-verify the entire location matching algorithm.

Do not copy the example verbatim to production: check temporary directory permissions, ports, network configuration, TLS, auth policies, rate limits, WAF, and backend file-handling capacity. The `10.0.1.x` addresses and `.example.test` domain are illustrative data only.

## 10. Choosing a Buffering Mode by Application Type

| Traffic type | Common requirement | Reference configuration direction |
| --- | --- | --- |
| Small JSON APIs | Tight body limit, short duration, stable | Small client_max_body_size and default buffering |
| Multipart file uploads | Accept larger bodies; control disk and timeouts | Per-location limits, temp storage sizing, measure I/O |
| Large stream uploads needing early processing | Backend consumes streams, don't want Nginx waiting for full body | Consider proxy_request_buffering off after checking backend |
| API with multiple upstreams/failover | Prefer ability to switch requests before sending body | Often favors request buffering on |
| Very slow mobile clients | Avoid holding too many upstream connections during upload | Buffering on can help isolate backend from slow clients |
| SSE / streaming response | Backend continuously sends partial responses | Check **proxy_buffering** and proxy_read_timeout; this is the **response** direction |
| WebSocket | Upgrade from HTTP to bidirectional connection | Configure Upgrade/Connection and timeouts; do not confuse with request-body buffering |
| gRPC | HTTP/2, distinct streaming/protocol model | Use grpc_pass and corresponding directives; do not blindly apply HTTP proxy's proxy_request_buffering |

No single configuration fits every system. Turning off request buffering can reduce temp files but exposes the backend to slow clients; enabling buffering isolates the backend but increases storage pressure. Choose based on **request volume, body sizes, client speeds, backend processing capacity, and retry/failover plans**.

### 10.1. Why Caching Is Not a Fix for Slow Uploads

**proxy_cache** generally applies to eligible responses, not as a mechanism for holding request bodies in place of client_body_temp_path. For upload APIs with side effects, enabling cache should not be viewed as a way for Nginx to handle large files more efficiently. Focus on body limits, buffering, timeouts, disk, and upload design.

## 11. Lab: Observing Large Request Bodies and Buffers in a Reverse Proxy

The lab goal is to **see the real path** of an upload, not merely prove Nginx returns 200. You need a test backend that **actually reads the entire body and returns a status**, such as an echo/upload test service controlled by the operations team running on **127.0.0.1:19001**. The backend should log method, Content-Length (if present), total bytes read, and request ID; do not log sensitive payload contents.

Nginx example for a practice environment:

~~~nginx
server {
    listen 127.0.0.1:18090;
    server_name _;

    client_max_body_size 2m;
    client_body_buffer_size 32k;
    client_body_timeout 30s;

    location /upload/ {
        proxy_request_buffering on;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;
        proxy_pass http://127.0.0.1:19001;
    }
}
~~~

This is a standalone snippet for a server block in the **http** context. Do not run the lab without a test backend that receives bodies. If a suitable backend is not yet available, you can check syntax, 413 limits, and logs, but **do not conclude end-to-end buffering has been tested**.

### 11.1. Preparing Test Data and Sending Uploads

On a Linux lab environment, you can generate two non-sensitive files:

~~~bash
# Sample data smaller than client_body_buffer_size.
dd if=/dev/zero of=/tmp/nginx-lab-16k.bin bs=1024 count=16

# Sample data larger than the buffer but smaller than client_max_body_size.
dd if=/dev/zero of=/tmp/nginx-lab-512k.bin bs=1024 count=512
~~~

After placing the config in a file included by Nginx, test and reload:

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

Send two requests for the backend to receive the data:

~~~bash
curl -v --data-binary @/tmp/nginx-lab-16k.bin \
  -H 'Content-Type: application/octet-stream' \
  http://127.0.0.1:18090/upload/test

curl -v --data-binary @/tmp/nginx-lab-512k.bin \
  -H 'Content-Type: application/octet-stream' \
  http://127.0.0.1:18090/upload/test
~~~

If the configuration and backend are correct, both requests fall under the 2 MiB limit; the backend should confirm receiving exactly **16,384 bytes** and **524,288 bytes**. On the second request, Nginx is likely to use a temporary file because the body is larger than the configured buffer. However, exact behavior depends on operational details; verify via logs and I/O rather than asserting a specific file must appear.

### 11.2. Testing the 413 Limit

Create a body larger than 2 MiB:

~~~bash
dd if=/dev/zero of=/tmp/nginx-lab-3m.bin bs=1024 count=3072

curl -i --data-binary @/tmp/nginx-lab-3m.bin \
  -H 'Content-Type: application/octet-stream' \
  http://127.0.0.1:18090/upload/test
~~~

Nginx typically returns **413** before the backend processes all the data. A client using **Expect: 100-continue** or other HTTP framing may change when the body is actually sent; do not equate the bytes transmitted by the client with Nginx's acceptance limit.

### 11.3. Comparing Buffering on and off

Change only:

~~~nginx
proxy_request_buffering off;
~~~

Then run `nginx -t`/reload and repeat the 512 KiB upload with a backend capable of logging timestamps of the first and last bytes read. With **on**, the backend usually starts receiving after Nginx reads the full body; with **off**, the backend can start receiving before the client finishes sending. To make the difference obvious, use a rate-limited client upload in the lab environment while watching backend logs.

**Do not draw conclusions from the total duration of a single curl run**: network latency, kernel buffer sizes, disk speed, scheduler, and backend behavior all matter. If the backend reads the body very quickly and the body is small, both modes may show similar total times.

### 11.4. Observing Temporary Files Safely

In the lab environment, locate Nginx's actual client_body_temp_path and watch for warnings in the error log during large uploads. To inspect the count/rate of temporary file writes, use I/O or filesystem monitoring tools with appropriate permissions.

Temporary files can be cleaned up by Nginx as soon as a request ends, so not seeing one after curl finishes **does not prove buffering is off**. Do not enable permanent file retention or dump secret request bodies to disk just to gather evidence; if deep observation is needed, do it on dummy data in a test environment.

## 12. Logs, Metrics, and Diagnosing Buffering Conditions

Useful Nginx variables:

| Variable | Data |
| --- | --- |
| **$request_length** | Request size received by Nginx, including request line, headers, and body |
| **$http_content_length** | Value of the Content-Length header sent by the client; may be empty or not reflect the real body under other framing |
| **$request_time** | Request processing time from when Nginx reads the first byte until log writing completes per context |
| **$upstream_response_time** | Time related to upstream response, useful when comparing against total request time |
| **$upstream_addr** | Upstream connected to, if any |
| **$status** | Status code Nginx returns to the client |
| **$request_id** | ID to correlate proxy and backend logs when forwarded |

Example in the **http** context:

~~~nginx
log_format upload_trace
    'request_id="$request_id" request="$request" '
    'status=$status request_length=$request_length '
    'content_length="$http_content_length" '
    'request_time=$request_time '
    'upstream_time="$upstream_response_time" '
    'upstream="$upstream_addr"';

access_log /var/log/nginx/upload-trace.log upload_trace;
~~~

Combine access logs with the **error log** and backend logs to distinguish:

- **Nginx rejected before calling the backend:** 413 from client_max_body_size or header errors; upstream_addr may be empty.
- **Nginx received the body and wrote a temp file:** log may note buffering to a temporary file; not necessarily an error.
- **Nginx failed to connect upstream:** 502 or 504 errors can come from network/backend, not from client_body_buffer_size.
- **Client gave up during upload:** internal/log status **499** may appear in Nginx; this is not an official HTTP code sent to the client.

In operations, monitor **RAM usage, disk I/O, free space, inodes, request latency, open connection counts, ingress/egress bandwidth, and per-location errors**. A rising response time chart may occur because Nginx is waiting for clients to finish sending bodies, not necessarily because the application is processing slowly.

## 13. Troubleshooting Table for Headers, Bodies, and Temporary Files

| Symptom | Likely cause | Check/solution |
| --- | --- | --- |
| **400 Bad Request** when Cookie/Authorization is long | A header field exceeded large_client_header_buffers, or invalid header | Check error log and per-field lengths; raise limit reasonably if needed |
| **414 URI Too Large** | Request line too long, usually URL/query | Shorten URL, move large data to body; consider header buffer limits |
| **413 Content Too Large** | client_max_body_size smaller than requested body | Check http/server/location scope and LB/backend limits |
| **408 Request Timeout** | Client did not complete headers/body within read timeout | Check client_header_timeout, client_body_timeout, and client speed |
| **499** in access log | Client closed connection before Nginx returned a response | Check slow uploads, client timeouts, network, and cancellations |
| **502 Bad Gateway** | Cannot connect to upstream or upstream returned invalid data | Check error log, network, process, and backend protocol |
| **504 Gateway Timeout** | Timeout connecting to/waiting on upstream per config | Check proxy_connect_timeout/proxy_read_timeout, app latency |
| **a client request body is buffered to a temporary file** | Body needed temporary storage on disk | May be normal; measure disk I/O and capacity |
| **Permission denied** writing temp | Worker user, directory permissions, or MAC policy mismatch | Check owner/permissions and SELinux/AppArmor |
| **No space left on device** writing body | Full filesystem or exhausted inodes | Limit uploads/concurrency, clean data safely, expand/quota storage |
| Backend receives very slowly with **off** | Upstream holds connections to slow clients | Measure upload duration, upstream connections, and streaming pipeline |
| Incomplete body reaches backend | Client abort, timeout, size limit, or backend stopped reading | Compare backend byte count, status, request ID, network logs |

**Important:** oversized header errors and oversized request body errors are **two separate groups**. Do not randomly raise every buffer/timeout without reading the error log first.

## 14. Resource Planning and Security for Temporary Files

Buffering large bodies on disk introduces operational and security risks:

1. **Full disk and inodes:** many concurrent uploads can consume large amounts of temporary space. Dedicated filesystems, quotas, body limits, and monitoring alerts may be needed.
2. **I/O contention:** if temp bodies sit on the same volume as a database or critical logs, upload activity can cause latency for other services.
3. **Sensitive data on disk:** bodies may contain private documents, tokens, or personal information; access permissions, disk encryption where appropriate, and retention policies must be managed.
4. **File permissions:** only Nginx workers and genuinely necessary components should have access; never expose the temp dir as an HTTP-browsable web root.
5. **Untrusted clients:** enforce per-endpoint body limits, authenticate uploads, apply rate/concurrency limiting, and defend against very slow clients.
6. **Cleanup:** let Nginx manage its normal temporary files; do not run scripts that blindly delete files from an active directory while uploads are running, which breaks in-flight requests.

### 14.1. Buffering Is Not a File Validation Mechanism

Nginx can cap size and control data transfer, but **does not inherently prove an uploaded file is safe**. The backend must still:

- Verify uploader permissions and destination.
- Enforce business limits on file count, file type, and size.
- Inspect actual file formats rather than trusting client-supplied filenames or Content-Type headers.
- Scan or quarantine files if security requirements apply.
- Handle partial uploads, retries, and idempotency for operations with side effects.

Even when Nginx rejects oversized files with 413, the application must still protect endpoints called directly or via other infrastructure.

### 14.2. Sizing Buffers Based on Metrics

Practical workflow:

1. Measure request body distributions: median, p95, p99, and largest valid request.
2. Separate small JSON endpoints from large upload endpoints if policies differ.
3. Choose **client_max_body_size** based on business requirements and CDN/LB/backend limits.
4. Choose **client_body_buffer_size** large enough for typical traffic, without defaulting it to equal the maximum upload size.
5. Size temp storage roughly by **concurrent uploads × size needing temporary buffering**, with headroom; re-measure rather than treating this as an exact formula.
6. Test on/off with a real backend, including retries, upload cancellations, and slow-network clients.
7. Set alerts for disk usage, inodes, timeouts, and error statuses; monitor after every configuration change.

## 15. Common Misconceptions

### 15.1. "client_body_buffer_size 32k means uploads are capped at 32 KiB"

**False.** That is the buffer size for reading the body; the request body acceptance limit is **client_max_body_size**. Bodies larger than the buffer can go through temporary files.

### 15.2. "Seeing a warning about temp files means the upload failed"

**False.** It may merely indicate Nginx had to buffer the body to a file. Check the final status, file write errors, disk, and backend byte count.

### 15.3. "proxy_buffering off stops Nginx from saving the request body"

**False.** proxy_buffering mainly controls **response buffering**. To control bodies sent by clients, use **proxy_request_buffering** and client_body_* directives.

### 15.4. "proxy_request_buffering off always eliminates all temporary files"

**Inaccurate.** It changes how the body is sent to the upstream; other protocols, modules, and body-handling paths may still need buffers or temporary files. Pay special attention to chunked bodies in HTTP/1.1 and the HTTP version configured for proxying.

### 15.5. "Raising large_client_header_buffers fixes 413"

**False.** 413 typically relates to body limits. Oversized headers are the reason to revisit client_header_buffer_size and large_client_header_buffers.

### 15.6. "The temp directory is where the app should store uploaded files long-term"

**False.** Body temp files managed by Nginx have no durability guarantees like persistent storage. The backend must save files into storage designed for the business logic.

### 15.7. "Just setting all timeouts to several hours will stabilize uploads"

**Unadvisable.** Timeouts exist to catch slow or unresponsive clients/backends. Setting them overly wide lets hung connections occupy resources longer. Measure where the delay lies, then adjust the right directive.

## 16. Practice Exercises

### Scenario A — 8 MiB Body, 64 KiB Buffer

Nginx has:

~~~nginx
client_max_body_size 20m;
client_body_buffer_size 64k;
proxy_request_buffering on;
~~~

A client sends a POST with an 8 MiB body to a normal proxied endpoint.

**Questions:** Must Nginx return 413? Could a temporary file be used? When does the backend start receiving the body in the default model? **Hint:** 8 MiB is under the 20 MiB limit, and a 64 KiB buffer is not a body size ceiling; with buffering on, Nginx normally receives the full body before sending upstream.

### Scenario B — Oversized Cookie

A GET request with no body has an unusually long Cookie causing Nginx to return 400. An operator proposes raising client_max_body_size from 1m to 100m.

**Questions:** explain why this change will not fix the error, distinguish the size of **one header field** from the **total size of multiple buffers**, and describe how to inspect request headers/cookies.

### Scenario C — API Returns 413 Even Though Backend Allows 100 MiB

The backend API permits 100 MiB uploads, while Nginx has client_max_body_size 1m at `server` and has not overridden it in `location /upload/`.

**Questions:** explain why the backend may never receive the request, rewrite the location with a suitable limit, and check limits at the LB/CDN and backend. Is raising Nginx alone sufficient?

### Scenario D — Slow Uploads and Multiple Upstreams

The system has three upload backends. Mobile-network clients send 200 MiB over several minutes; the operator is considering proxy_request_buffering off.

**Questions:** compare the effects of on/off on backend connection duration, temp storage, and ability to fail over to another upstream on error. When off, how must the backend handle mid-flight aborted uploads?

### Scenario E — Temp Files Filling the Filesystem

During peak hours, logs record many lines of **a client request body is buffered to a temporary file**, disk write rates climb, and finally **No space left on device** appears.

**Questions:** list the metrics to collect, how to isolate temp storage from critical data, options for limiting body/concurrency, and a risk-reduction procedure. Why should you not randomly delete temp files actively used by Nginx?

### Scenario F — Streaming Response Does Not Update Immediately

An SSE endpoint emits a small event every second, yet the browser receives many events all at once after a wait. Someone plans to change client_body_buffer_size and proxy_request_buffering.

**Questions:** explain why those two directives are not the first place to look for a **response streaming** issue, and name proxy_buffering and the timeouts in the upstream → client direction that need checking.

### Self-Check Questions

1. What is the difference between **client_header_buffer_size** and **large_client_header_buffers**?
2. Why might a 40 KiB header field fail with **large_client_header_buffers 4 16k** configured?
3. What does **client_max_body_size** control and which status code does it typically generate when exceeded?
4. Why can a multipart upload have a Content-Length larger than the attached file's size?
5. How does **client_body_buffer_size** affect RAM and temporary files?
6. Is **client_body_temp_path** for requests or responses?
7. Why does a warning that a body was buffered to a temp file not automatically mean the upload failed?
8. How do **proxy_request_buffering on** and **off** differ regarding when the backend starts receiving the body?
9. Why is it hard for Nginx to retry to another upstream once the request body has started being forwarded upstream?
10. Are there situations where proxy_request_buffering off still results in buffering, such as with HTTP/1.1 chunked?
11. Why is **client_body_timeout** not the maximum total duration of an upload?
12. In which data direction does **proxy_buffering** differ from **proxy_request_buffering**?
13. When Nginx logs 499 and the client reports an aborted upload, is the fault definitely in the backend?
14. Why can raising buffers to avoid disk I/O also cause RAM issues under high concurrent requests?
15. What must be ensured regarding permissions, capacity, logging, and lifecycle of the temporary file directory?

**Conclusion:** to configure Nginx to receive data safely, clearly separate **header buffers** (reading request line/headers), **body limits** (how large a body is allowed), **body buffers/temp files** (whether data sits in RAM or on the filesystem), and **request buffering** (waiting for the full body or forwarding incrementally to the upstream). For a web server/reverse proxy, start from backend requirements and actual upload distributions, configure limits per location, control the temp directory, test on/off against a backend that truly reads bodies, and cross-check logs and resources before rolling out broadly.
