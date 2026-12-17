# Limiting Request Body Size with client_max_body_size

## 1. Why Does Nginx Need to Limit Request Body Size?

When Nginx serves a web application or sits in front of a backend as a **reverse proxy**, clients can send data in the **request body**: order-creation JSON, forms, profile avatars, PDF files, backups, or API upload payloads. Without a clear size policy, an oversized request can consume bandwidth, data read time, temporary storage space, network capacity, or backend processing resources.

Nginx provides the **`client_max_body_size`** directive to set the maximum allowed size of an HTTP request body. When the body exceeds the allowed limit, Nginx can reject the request with **HTTP 413 Content Too Large**, often seen under historical phrasing as **413 Request Entity Too Large** or **413 Payload Too Large**.

This lesson belongs to the **Data Streaming** chapter of the `NETWORK_PROXY_NGINX` module. This directive is especially important when deploying Nginx as a web server/reverse proxy with `server`, `location`, `upstream`, load balancing, TLS/HTTPS, and features such as caching, WebSocket, gRPC, traffic limiting, logging, and troubleshooting errors in front of the backend.

Some practical scenarios:

- An e-commerce application only accepts small JSON payloads, so the body can be capped at a few hundred KiB or a couple of MiB.
- An avatar endpoint allows small files, while a documents endpoint requires a higher limit.
- An upload service behind Nginx returns 413 before the application receives the full request.
- A client uploads a file "exactly 1 MiB" via `multipart/form-data` and gets 413 because the body also contains form metadata.
- Raising the upload limit inside the application while forgetting the limit at Nginx, CDN, or a load balancer in front.

**Learning objectives**

After this lesson, you can:

1. Understand that `client_max_body_size` limits the **request body**, not the response body, URL length, or headers.
2. Write and place the directive in the proper `http`, `server`, or `location` context.
3. Explain the default value, the `k`/`m`/`g` unit suffixes, and the value `0`.
4. Distinguish checking bodies with `Content-Length` from bodies transferred incrementally.
5. Build a test backend receiving POSTs, send requests with `curl`, and confirm the 413 code.
6. Distinguish `client_max_body_size` from buffers, timeouts, rate limits, and backend-side limits.
7. Diagnose 413 in a multi-layer proxy chain based on logs and concrete measurements.

## 2. What Is a Request Body and How Does It Differ from Headers and URLs?

An HTTP request can consist of a **request line**, **headers**, and a **body**:

```http
POST /api/upload HTTP/1.1
Host: upload.example.test
Content-Type: application/json
Content-Length: 26

{"name":"nginx","ok":true}
```

In this example, `POST /api/upload HTTP/1.1` and the headers are not the body. The JSON portion after the blank line is the **request body**. The `Content-Length` header indicates the number of bytes in the body when used and valid. The number in the example is illustrative; to check actual length, measure the exact bytes sent.

### Common Body Types

| Case | What the body contains | Notes when limiting |
|---|---|---|
| `POST` JSON | JSON payload | Limited by HTTP body bytes, not JSON property count |
| `POST` form | Form-encoded data | Body can be longer than the raw string the user typed |
| `multipart/form-data` | One or more files plus part boundaries and per-part headers | **Body is larger than the file size alone** |
| `PUT` / `PATCH` | File or update payload | Still subject to `client_max_body_size` if the body passes through Nginx |
| HTTP request without body | No body data or empty body | Typically does not hit the body size limit |

**Key takeaway:** `client_max_body_size` measures the size of the **body received and processed by Nginx**, not the total bytes sent by the client including URL, headers, and TCP/TLS framing.

URL and request header length limits are governed by other mechanisms, such as the buffers that read the request line/headers in the HTTP core module. You cannot raise `client_max_body_size` to fix errors related to oversized request headers.

### Multipart Form Size Has Overhead

A 1 MiB file sent with:

```bash
curl -F 'file=@photo.bin' http://127.0.0.1:18080/upload/
```

does not produce a body of exactly 1 MiB. A multipart body also contains boundaries, `Content-Disposition` headers, field names, filenames, line separators, and other bytes. Therefore, if `client_max_body_size 1m;`, **a 1 MiB file may be rejected** because the total request body exceeds 1 MiB.

You need to define policies based on the **total request body** and leave reasonable headroom for overhead. The application may still need a separate limit on **file size** or **number of files**.

## 3. Syntax, Units, and Default Value

Syntax:

```nginx
client_max_body_size size;
```

Examples:

```nginx
client_max_body_size 256k;
client_max_body_size 1m;
client_max_body_size 10m;
client_max_body_size 2g;
```

Nginx supports common size suffixes:

| Value | Limit in bytes |
|---|---:|
| `512` | 512 bytes |
| `256k` | 262,144 bytes (256 KiB) |
| `1m` | 1,048,576 bytes (1 MiB) |
| `10m` | 10,485,760 bytes (10 MiB) |
| `2g` | 2,147,483,648 bytes (2 GiB) |

The `k`, `m`, and `g` suffixes in Nginx size notation use powers of 1024, not decimal MB in powers of 1000. Avoid writing `10MB` or `10MiB` as a directive value if the config parser does not support it; use `10m`.

**The default value of `client_max_body_size` is `1m`.** Therefore, a freshly installed Nginx instance can reject request bodies larger than 1 MiB even if the backend application allows larger uploads.

### The `0` Value: Disabling This Directive's Limit Check

```nginx
client_max_body_size 0;
```

`0` **disables the body size limit check of this specific directive**. It does **not** mean the system allows infinite uploads in practice:

- Upstream/fronting proxies or CDNs may have their own limits.
- The backend, framework, or API gateway may cap sizes.
- Temporary disk, RAM, timeouts, network speed, and system quotas still have limits.
- Excessively large traffic can create denial-of-service risks and resource costs.

Do not set `0` globally just to solve one special upload endpoint. Prefer setting a reasonable limit per URL group.

## 4. Where to Place the Directive: http, server, and location

`client_max_body_size` can be used in the following contexts:

- `http` — common default for servers inside the HTTP context.
- `server` — level applied to a virtual host.
- `location` — level applied to a specific URI group or endpoint.

Multi-level example:

```nginx
http {
    # Shared value when not overridden at a lower level.
    client_max_body_size 2m;

    server {
        listen 80;
        server_name app.example.test;

        # Override the shared level for this virtual host.
        client_max_body_size 4m;

        location /api/ {
            proxy_pass http://127.0.0.1:9000;
            # Not declared separately: inherits 4m from server.
        }

        location /avatar/ {
            client_max_body_size 1m;
            proxy_pass http://127.0.0.1:9000;
        }

        location /documents/ {
            client_max_body_size 20m;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

When Nginx selects `location /avatar/`, the effective limit in the example is **1 MiB**. For `/documents/` it is **20 MiB**. For `/api/` it is **4 MiB**, inherited from `server`.

**Important rule:** a value declared in a more specific context **overrides** the inherited value; it does not add to it. If you place `client_max_body_size 20m;` in the location that the request actually traverses, the 4 MiB limit at `server` will not be added to make 24 MiB.

In common installations, `/etc/nginx/nginx.conf` contains `http { ... }` and includes `/etc/nginx/conf.d/*.conf` files inside it. If a file is already included inside `http`, **do not create a second `http` block** in that file; only declare appropriate `server`/`location` directives.

### Pay Attention to Location Matching

Nginx selects `location` blocks according to exact, prefix, and regex rules; therefore, place the limit in the **location that actually handles the request**.

Example:

```nginx
location /uploads/ {
    client_max_body_size 20m;
    proxy_pass http://127.0.0.1:9000;
}

location ~* \.php$ {
    client_max_body_size 1m;
    proxy_pass http://127.0.0.1:9000;
}
```

If the request `/uploads/submit.php` matches the regex and the regex location is chosen instead of the normal prefix, the limit may be **1 MiB**, not 20 MiB. When a prefix needs priority over sibling regexes, consider `location ^~ /uploads/` and test specific URIs.

Do not rush to raise the global limit when only one endpoint fails; first verify which `server`/`location` the request actually enters.

## 5. When Does Nginx Detect an Oversized Body?

A request body may be sent with a known size upfront or transferred incrementally. Nginx can detect a limit violation at different times.

### 5.1. With Content-Length

With an HTTP/1.1 request carrying a valid header:

```http
POST /upload/ HTTP/1.1
Host: upload.example.test
Content-Length: 1572864
Content-Type: application/octet-stream

...1572864 bytes...
```

If the limit is `client_max_body_size 1m;`, the size 1,572,864 bytes (1.5 MiB) is **greater than** 1,048,576 bytes. Once Nginx has enough information to apply the limit and inspect the request body, it can reject with 413 **before reading or forwarding the entire body**.

Returning 413 early is useful behavior to avoid wasting resources. However, do not claim Nginx **always** completes the entire handshake, reads the whole body, or forwards all bytes to the upstream before rejecting.

Some clients use `Expect: 100-continue` to wait for server permission before sending a large body. When the decision can be made from headers, the server/proxy can return an error immediately instead of letting the client transmit the body. How the test tool displays this also depends on version, protocol, and the proxy chain.

### 5.2. Without a Known Content-Length

With HTTP/1.1 `Transfer-Encoding: chunked`, the overall body length may not be available in the initial headers. Nginx reads the data parts and tracks the volume; when the body exceeds the limit during processing, it can return 413.

```text
Client                    Nginx                    Backend
  │                         │                          │
  ├── Header -------------->│                          │
  ├── Chunk 1 ------------->│                          │
  ├── Chunk 2 ------------->│                          │
  ├── ... ----------------->│                          │
  │                         ├─ Exceeds threshold?      │
  │<── HTTP 413 ------------┤                          │
  │                         │                          │
```

If the configuration enables **streaming the request body** to the upstream while data is still arriving, the backend **may already have received part of the body** before Nginx detects the overflow. Therefore, do not treat 413 as guaranteed proof that the backend **received zero bytes**.

HTTP/2 has its own stream/data frame mechanism; it does not use HTTP/1.1-style `Transfer-Encoding: chunked`. Body size policies are still required for requests carrying payloads.

### 5.3. Greater Than vs. Equal to the Limit

In principle, `client_max_body_size` checks **whether the body exceeds the configured level**. A body exactly equal to the limit is not a "greater than" case, but in practice remember:

- Measured data must count **actual body bytes**.
- `multipart/form-data` adds overhead beyond file data.
- Other proxies in the chain may enforce lower limits.
- The application itself may reject even if Nginx accepts the request.

To test boundaries, use requests with bodies generated at deterministic sizes and record the exact byte count sent.

## 6. What Does HTTP 413 Mean?

In HTTP, status code **413** indicates that the server is unwilling or unable to process the request because the payload is too large for its policy. Some pages or tools still show the historical phrases *Request Entity Too Large*/*Payload Too Large*, while the modern name is *Content Too Large*.

Example response:

```http
HTTP/1.1 413 Content Too Large
Content-Type: text/html
Connection: close

<html><body>413 Content Too Large</body></html>
```

This is an illustrative response. Actual headers, HTML body, and reason phrase depend on the version, configuration, and proxy layer that generated the response.

### 413 Is Not 502 or 504

| HTTP code | Common meaning | Investigation direction |
|---|---|---|
| `413` | Request body exceeds allowed limit | `client_max_body_size`, CDN/WAF, backend upload limit |
| `400` | Request invalid per a component's parsing | Framing/body/header, syntax, proxy/app |
| `404` | Route/resource does not exist | `server`/`location`, rewrite, backend |
| `408` | Server timed out waiting for request | Request send rate, network timeouts |
| `502` | Proxy encountered communication failure or invalid upstream response | Backend, port, protocol, connection |
| `504` | Proxy timed out waiting for upstream | Backend latency, connection, timeouts |

413 can originate **directly at Nginx**, from a CDN/WAF in front of Nginx, or from the backend behind it. Looking at the status code alone is insufficient to know which layer enforced the limit.

### Does the Backend Always See a 413 Request?

No. When Nginx enforces `client_max_body_size` itself and rejects the request before proxying, the backend may not record any corresponding request. If the backend enforces its own limit, Nginx may connect to the backend and receive a 413 response from the upstream.

When investigating, inspect **Nginx access/error logs**, **upstream status**, and **application logs** together rather than blindly raising a single limit.

## 7. client_max_body_size Is Not Request Buffering

Nginx has multiple directives related to request bodies, but they solve different problems.

| Directive | Effect | Does it replace `client_max_body_size`? |
|---|---|---|
| `client_max_body_size` | Limits total body size by policy | This is the directive that sets the limit |
| `client_body_buffer_size` | Buffer size when reading the body | No; larger bodies can be written to temp files |
| `client_body_temp_path` | Where to store temp files for request bodies if used | No; only changes the temporary storage location |
| `client_body_timeout` | Timeout between reads of the body from the client | No; limits wait duration, not capacity |
| `proxy_request_buffering` | Decides whether Nginx buffers the whole request body before sending upstream or forwards incrementally when feasible | No; streaming does not mean removing size limits |
| `proxy_buffering` | Buffers **responses from upstream** | Not directly related to request body limits |
| `proxy_read_timeout` | Timeout between reads from upstream | Does not limit request body size |
| `limit_req` | Limits request rate per key | Does not limit body bytes per request |
| `limit_conn` | Limits connection count / concurrent connections per key | Does not determine body size |

### 7.1. client_body_buffer_size Does Not Raise the Upload Limit

Example:

```nginx
location /upload/ {
    client_max_body_size 10m;
    client_body_buffer_size 128k;
    proxy_pass http://127.0.0.1:9000;
}
```

Nginx allows bodies up to 10 MiB per the size directive, even though the body buffer is only 128 KiB. When a request body exceeds the buffer, Nginx can use temporary files on disk per its mechanism. That consumes disk I/O and temporary storage, but it does not mean the body is rejected just because the buffer is small.

Similarly, increasing `client_body_buffer_size` to 10 MiB **does not change** a `client_max_body_size` set to 1 MiB.

### 7.2. proxy_request_buffering on/off

Example:

```nginx
location /upload/ {
    client_max_body_size 20m;
    proxy_request_buffering on;
    proxy_pass http://127.0.0.1:9000;
}
```

When buffering is **on**, Nginx usually reads the full request body before forwarding to the upstream, potentially keeping part in RAM and the rest in a temporary file. A common benefit is decoupling the client's upload speed from how the backend receives the body, though it may consume more disk and add latency before the backend is invoked.

When buffering is **off**:

```nginx
location /upload/ {
    client_max_body_size 20m;
    proxy_request_buffering off;
    proxy_http_version 1.1;
    proxy_pass http://127.0.0.1:9000;
}
```

Nginx can forward the body incrementally to the backend as it arrives from the client, yet **`client_max_body_size` still applies**. If the client sends chunked data and you want to avoid unnecessary buffering, the upstream proxy HTTP version/protocol affects whether Nginx can stream the body; setting `proxy_http_version 1.1` helps satisfy the condition commonly noted in the proxy module docs.

**Trade-off when streaming:** once Nginx begins sending the body to the upstream, retrying to another backend becomes more restricted; if an oversized body is detected after partial streaming, the backend may receive incomplete data. The application must handle aborted uploads safely.

Thus, `proxy_request_buffering off` is not a way to "bypass" limits; it is a data-flow architectural choice.

## 8. Lab: Nginx + POST Backend to Verify 413

To meaningfully verify `client_max_body_size`, you need an endpoint that **actually reads the request body**. Do not use `location /upload/ { return 200 "ok"; }` as the primary test, because a `return` handler can terminate processing without reading the body; that result does not prove the system accepts real uploads.

This lab example uses Nginx as a reverse proxy in front of a simple Node.js backend. The backend only **counts received bytes** and returns JSON; it does not save files. If Node.js is not installed on your machine, you can substitute any test backend that actually accepts POST/PUT and reports the number of bytes read.

### 8.1. Running the Test Backend

In a terminal on the test machine with Node.js, run:

```bash
node -e '
const http = require("http");
http.createServer((req, res) => {
  let bytes = 0;
  req.on("data", chunk => { bytes += chunk.length; });
  req.on("end", () => {
    res.writeHead(200, { "Content-Type": "application/json" });
    res.end(JSON.stringify({ method: req.method, path: req.url, bytes }));
  });
}).listen(19000, "127.0.0.1", () => console.log("backend on 19000"));
'
```

Keep this terminal running during testing. The backend listens **only on loopback** at port 19000 and returns the exact number of body bytes received. When finished, press `Ctrl+C` in the backend terminal.

Note: this is lab code, not a production upload server. It does not authenticate clients, rate-limit, or safely handle all error conditions. Since it only counts bytes, it writes no files to disk.

### 8.2. Configuring Nginx by Server and Location

Place the `server` block below inside the `http` context of your test config. If using `/etc/nginx/conf.d/*.conf` included from `http`, **do not nest another `http` block** in that file.

```nginx
server {
    listen 127.0.0.1:18080;
    server_name upload.test;

    # General limit for the virtual host.
    client_max_body_size 2m;

    location /upload/ {
        # Override: allow bodies not exceeding 1 MiB.
        client_max_body_size 1m;

        proxy_pass http://127.0.0.1:19000;
        proxy_set_header Host $host;
        proxy_request_buffering on;
    }

    location /large-upload/ {
        # Endpoint with a higher dedicated limit.
        client_max_body_size 4m;

        proxy_pass http://127.0.0.1:19000;
        proxy_set_header Host $host;
    }

    location = /healthz {
        default_type text/plain;
        return 200 "nginx-ok\n";
    }
}
```

Here:

- `/upload/` has a **1 MiB** limit.
- `/large-upload/` has a **4 MiB** limit.
- `/healthz` is a process/route check, **not a body upload test**.
- `proxy_pass` has **no URI after the address**, so the backend receives paths like `/upload/` or `/large-upload/` when there is no rewrite.
- The Node.js backend must be running; otherwise, a size-permitted request will still fail with 502.

Verify Nginx:

```bash
sudo nginx -t
sudo nginx -s reload
sudo ss -ltnp | grep -E ':18080|:19000'
```

Reload only when `nginx -t` succeeds. If the port is already in use, pick another test port and update the backend, Nginx, and `curl` commands consistently.

### 8.3. Creating Two Bodies of Known Sizes

On Linux, create two harmless test files with `dd`:

```bash
dd if=/dev/zero of=/tmp/nginx-body-512k.bin bs=1024 count=512
dd if=/dev/zero of=/tmp/nginx-body-1536k.bin bs=1024 count=1536

wc -c /tmp/nginx-body-512k.bin /tmp/nginx-body-1536k.bin
```

Expected byte counts:

```text
 524288 /tmp/nginx-body-512k.bin
1572864 /tmp/nginx-body-1536k.bin
```

Use `--data-binary @file` to send a **binary body** without adding multipart structure; `curl` uses the file contents as the request body. If using `-F`, remember multipart overhead makes the body larger than the file.

### 8.4. Testing a Body Smaller Than the Limit

```bash
curl -i -H 'Host: upload.test' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @/tmp/nginx-body-512k.bin \
  http://127.0.0.1:18080/upload/data
```

When Nginx/backend work properly, the backend returns HTTP 200 and JSON similar to:

```json
{"method":"POST","path":"/upload/data","bytes":524288}
```

This verifies **the body was read by the backend**. Merely seeing the Nginx listener running or `/healthz` returning 200 is not sufficient to conclude body uploads succeed.

### 8.5. Testing a Body Exceeding 1 MiB

```bash
curl -i -H 'Host: upload.test' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @/tmp/nginx-body-1536k.bin \
  http://127.0.0.1:18080/upload/data
```

With `client_max_body_size 1m;` on `/upload/`, the expected result is HTTP **413** from Nginx. The backend typically does not return success JSON for a request blocked by Nginx at this step.

Depending on when the client sends the body, you may see `curl` print extra connection info or stop sending data; read the **HTTP status**, `nginx error_log`, and `curl -v` output if needed to explain accurately.

### 8.6. Same Body, Different Location

```bash
curl -i -H 'Host: upload.test' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @/tmp/nginx-body-1536k.bin \
  http://127.0.0.1:18080/large-upload/data
```

A 1.5 MiB body **does not exceed** the 4 MiB limit at `/large-upload/`, so the backend is expected to return HTTP 200 and JSON `"bytes":1572864`.

**Lesson from the experiment:** a more specific `location` config can set a different limit from `server`. When debugging, determine which location the request actually enters, rather than just finding an arbitrary `client_max_body_size` line in the file.

### 8.7. Cleaning Up Test Data

```bash
rm -f /tmp/nginx-body-512k.bin /tmp/nginx-body-1536k.bin
```

Delete only the files created in the lab. If multiple Nginx instances/users share the host on port 18080, stop or remove only the test config in a controlled manner.

## 9. Testing with multipart/form-data

To see file form overhead:

```bash
curl -i -H 'Host: upload.test' \
  -F 'file=@/tmp/nginx-body-512k.bin' \
  -F 'description=demo' \
  http://127.0.0.1:18080/upload/form
```

This command must run **before cleaning up the files in step 8.7** or after recreating them. The Node.js backend only counts the total body without parsing multipart. The printed byte count will exceed **524,288 bytes** because of boundaries, part headers, and delimiter characters.

If you want to upload a file "up to 10 MiB" via multipart, do not set exactly `client_max_body_size 10m;` and expect every 10 MiB file to pass. You can set the Nginx limit slightly higher by a suitable margin to accommodate overhead, while enforcing exact file size and file type checks in the application.

### HTTP Body vs. Content-Length Header

`Content-Length` reflects the total body bytes when used and set properly. Do not manually set a `Content-Length` header differing from the actual body sent using `curl -H` to "bypass" `client_max_body_size`; an inconsistent request may be rejected or cause framing errors. Use `--data-binary` with a real file so the HTTP tool generates a consistent message.

## 10. When Should Limits Be Set Per Endpoint?

There is no single right number for every application. You should evaluate data types and business logic.

| Endpoint group | Illustrative limit example | Reason |
|---|---|---|
| Regular JSON APIs | `256k` to `2m` | Bodies are usually small; set per actual schema |
| Avatar uploads | `2m` to `8m` | Includes file and form overhead |
| Document uploads | `20m` or specified level | Depends on product requirements |
| Bulk data imports | `50m` or dedicated level | Needs additional rate, CPU, and disk controls |
| Endpoints needing no body | Appropriately small level | Limits unintended bodies, though it does not replace app validation |

**These are design examples only, not universal standards or production recommendations.** Numbers must come from business needs, infrastructure, DoS risk, upstream limits, and testing.

Example:

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    client_max_body_size 1m;

    location /api/ {
        client_max_body_size 512k;
        proxy_pass http://127.0.0.1:9000;
    }

    location /upload/avatar/ {
        client_max_body_size 6m;
        proxy_pass http://127.0.0.1:9000;
    }

    location /upload/documents/ {
        client_max_body_size 24m;
        proxy_pass http://127.0.0.1:9000;
    }
}
```

The certificate paths are illustrative; real files and an appropriate TLS policy are required. If `/upload/avatar/` also matches a higher-priority regex location, that regex location's limit may apply instead; check the `location` matching algorithm of the real configuration.

Clients connecting over HTTPS **do not change the nature of the body limit**. TLS affects security and CPU, while `client_max_body_size` still limits the HTTP request body after Nginx handles the protocol.

## 11. Multiple Proxy Layers: Which Limit Decides?

In practice, a request may traverse several layers:

```text
Client
  │  8 MiB body
  ▼
CDN / WAF      5 MiB limit   ───> returns 413 at CDN/WAF
  │
  ▼
Load balancer  10 MiB limit
  │
  ▼
Nginx         client_max_body_size 20m
  │
  ▼
Backend       15 MiB limit
```

If an upstream/fronting layer only allows 5 MiB, increasing Nginx from 1 MiB to 20 MiB **will not help** an 8 MiB request get past the CDN/WAF. Conversely, if Nginx allows 20 MiB while the backend only allows 15 MiB, the backend may return 413 or another application-specific error code.

**The right approach:** list the limits at each layer, identify which layer returns the error, and adjust the policy consistently. Do not open limits across all layers to unlimited just because one customer reported an upload failure.

If Nginx distributes requests to multiple backends via `upstream`, those backends might have different limits. Users may then see uploads succeed or fail depending on which backend is chosen; synchronize backend policies and log `$upstream_addr` to investigate.

### Locating 413 in the Chain

- **413 from CDN/WAF in front of Nginx:** there may be **no corresponding access log entry** on Nginx.
- **413 generated by Nginx itself:** the error log may report request entity/body too large, and the request may not be forwarded upstream.
- **413 from backend:** Nginx may log `$upstream_status=413`, showing a response came from the upstream.
- **Application uses a different code:** some backends handle upload errors with 400/422 or other codes; check the actual response body and logs.

## 12. Logging and Observability for Diagnostics

In the `http` context, you can define an access log for inspecting body sizes:

```nginx
log_format upload_diag
    '$remote_addr "$request" status=$status '
    'content_length="$http_content_length" '
    'request_length=$request_length '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'request_time=$request_time';
```

In `server`:

```nginx
access_log /var/log/nginx/upload_diag.log upload_diag;
```

Variables to understand accurately:

| Variable | Meaning |
|---|---|
| `$http_content_length` | Value of the `Content-Length` header sent by the client, if any; not always present |
| `$request_length` | Total request length recorded by Nginx, including request line, headers, and received body; **not body alone** |
| `$status` | HTTP status Nginx returns to the client |
| `$upstream_addr` | Upstream address contacted, if any |
| `$upstream_status` | Upstream-related status code, if any |
| `$request_time` | Request processing time as recorded by Nginx |

**Do not treat `$request_length` as the exact byte count of the uploaded file.** It includes the request line/headers and only reflects data Nginx read during the request lifecycle. For early-rejected uploads, Nginx may not have received the entire body.

To see the cause of a 413, check the error log at the path configured by your installation, for example:

```bash
sudo tail -n 50 /var/log/nginx/error.log
```

A message like "client intended to send too large body" usually suggests `Content-Length` exceeded `client_max_body_size`. Exact wording varies by version and situation; cross-check against the actual config.

### Verifying the Configuration Loaded by Nginx

```bash
sudo nginx -t
sudo nginx -T
```

`nginx -t` validates syntax; `nginx -T` prints the merged config after includes. View its output only in authorized environments, as config files can contain sensitive deployment details.

When multiple locations exist, evaluate the **effective limit on the request's execution path**, not just the first `client_max_body_size` line found.

## 13. Step-by-Step 413 Troubleshooting Workflow

**Step 1 — Capture the specific request.** Identify URL, HTTP method, `Content-Type`, file/form, actual body size, and response status. You can use:

```bash
curl -v -H 'Content-Type: application/octet-stream' \
  --data-binary @/tmp/nginx-body-1536k.bin \
  http://127.0.0.1:18080/upload/data
```

**Step 2 — Identify which layer returned 413.** Correlate request timestamps with Nginx access/error logs, CDN/WAF if present, and backend logs. If the request never reached Nginx, check layers in front; if `$upstream_status` is 413, check the backend.

**Step 3 — Identify the virtual host and location.** Check `Host`, `server_name`, `location`, regex priority, rewrites, and internal redirects. The same path can receive a different limit if routed to another location.

**Step 4 — Check actual bytes.** Do not rely solely on the file size shown in a UI; multipart bodies have overhead. `Content-Length` can help when valid and present, while for streaming bodies examine how the client transfers and how the proxy reads.

**Step 5 — Check related directives with different purposes.** `client_body_buffer_size`, `client_body_temp_path`, `proxy_request_buffering`, and timeouts can affect upload performance/path, but **do not replace** `client_max_body_size`.

**Step 6 — Choose an appropriate limit and test boundaries.** Edit the right scope, run `nginx -t`, reload, and test bodies smaller than, equal to, and larger than the limit, plus multipart cases.

**Step 7 — Monitor resources.** After raising the limit, monitor RAM, temp disk, CPU/backend, and traffic. A policy permitting large bodies does not guarantee the application can process them efficiently.

### Common Troubleshooting Table

| Symptom | Possible interpretation | What to check |
|---|---|---|
| Fresh Nginx install, 2 MiB POST gets 413 | Default `1m` has not been overridden | `http`/`server`/`location` scope, `nginx -T` |
| 1 MiB multipart upload gets 413 | Total body exceeds 1 MiB due to overhead | Test with binary body, measure Content-Length |
| Raised limit at `server` but still 413 | Specific/regex location has a lower limit | Identify actual selected location |
| Raised Nginx limit with no effect | CDN/WAF or backend has its own limit | Logs at each layer, upstream status |
| Small body still fails | Backend/route/protocol issue, not necessarily size limit | Status, error log, backend, and `proxy_pass` |
| Large upload is slow, fills disk | Buffering body to temp file or low bandwidth | `client_body_buffer_size`, temp path, disk quota |
| Using streaming and backend gets partial body | Limit exceeded or client aborted after sending initial part | Backend partial upload handling, buffering policy |
| Always 502 when testing upload | Backend not running or timeout/wrong port | `upstream_addr`, error log, backend check |
| HTTP 413 shows default HTML | Nginx or another proxy generated the error response | Source of 413, customize error page/API if needed |
| Unexplained WebSocket/gRPC failure | Not every protocol error is due to body size | Check handshake/protocol and dedicated logs |

## 14. Security and Operational Design

`client_max_body_size` is a **resource protection layer**, not a complete solution for upload security.

Complementary measures:

1. **Business-level limits:** the application validates file type, content structure, file count, file size, and uploader permissions.
2. **Reasonable limits per route:** JSON APIs differ from video/backup endpoints. Avoid setting `client_max_body_size 0;` globally unless necessary.
3. **Rate and concurrency controls:** use appropriate rate/connection limiting mechanisms and network/CDN-layer protections.
4. **Temporary storage protection:** monitor disk quotas, permissions, and resources of directories holding temporary request bodies.
5. **Reasonable timeouts:** `client_body_timeout` can help handle clients sending too slowly between reads; it does not replace all slow-upload defenses.
6. **Synchronize limits across layers:** CDN, Nginx, backend, and application need compatible policies.
7. **Monitor HTTP 413 and latency:** sudden spikes in rejections may indicate client bugs, workload shifts, or unwanted activity.
8. **Keep sensitive data out of logs:** do not log full upload bodies, credentials, or tokens in query strings.

When using **caching**, remember `client_max_body_size` handles incoming requests, while response caching follows a different mechanism. When using **WebSocket**, the initial upgrade request is an HTTP request, but data after the tunnel is established cannot simply be treated as multiple ordinary HTTP request bodies. When using **gRPC**, traffic runs over HTTP/2 with separate message size rules in gRPC/backend; do not rely on `client_max_body_size` as the sole control for individual gRPC message sizes on a stream.

### Should One Global Limit Be Set System-Wide?

Only if the workload is truly uniform. If the entire API system receives small JSON payloads, a global level can be useful. If large file uploads exist, define **explicit exceptions** for the exact endpoints while checking regex locations or rewrites that could route requests elsewhere. A small default policy with larger allowances scoped by permissions/paths is easier to operate safely than a very high limit for all requests.

## 15. Self-Check Exercises

### Exercise 1 — Capacity and Default Value

`client_max_body_size` is not declared at any level. What is Nginx's typical default limit?

**Answer:** `1m`, equivalent to 1,048,576 request body bytes. Individual deployments may still have external or application-imposed limits.

### Exercise 2 — Location Inheritance

Given:

```nginx
server {
    client_max_body_size 4m;

    location /api/ {
        proxy_pass http://127.0.0.1:9000;
    }

    location /upload/ {
        client_max_body_size 12m;
        proxy_pass http://127.0.0.1:9000;
    }
}
```

**Question:** what are the limits at `/api/orders` and `/upload/file`?

**Answer:** 4 MiB and 12 MiB respectively, assuming requests actually match those two locations in the configuration.

### Exercise 3 — 1 MiB Multipart

A 1 MiB file sent via `multipart/form-data` is rejected even though Nginx sets `client_max_body_size 1m;`. Why?

**Answer:** the multipart body adds boundaries, part headers, and delimiter characters, so the total body exceeds 1 MiB. Nginx's limit applies to the complete body, not just the file payload.

### Exercise 4 — Using Buffering to Raise the Limit?

Someone sets `client_body_buffer_size 8m;` while `client_max_body_size 1m;`. Will a 4 MiB body be accepted?

**Answer:** no, merely increasing the buffer does not alter the `client_max_body_size` limit. Nginx can still return 413.

### Exercise 5 — Does Streaming Bypass the Limit?

Does `proxy_request_buffering off;` invalidate `client_max_body_size`?

**Answer:** no. They are two independent directives. Nginx still enforces the limit while receiving the body; under certain streaming conditions, the backend may already have received part of the data before Nginx detects the threshold breach.

### Exercise 6 — Nginx Allows 20m, Still 413

Nginx sets `client_max_body_size 20m;` yet a client sending 8 MiB still gets 413. A CDN in front has a 5 MiB limit. Where should the increase happen?

**Answer:** first confirm the CDN is the layer returning 413. If policy permits 8 MiB, the limit must be adjusted at the CDN or an alternate suitable upload path must be designed; raising Nginx will not get the request past an earlier blocking layer.

### Exercise 7 — Is request_length Equal to Body Size?

In the access log, `$request_length=1049000`. Can you conclude the body is exactly 1,049,000 bytes?

**Answer:** no. `$request_length` includes the request line, headers, and body recorded by Nginx. Use a test with a file body of known length or byte counts at the backend to measure accurately.

### Exercise 8 — Limit 0

Is `client_max_body_size 0;` "truly infinite upload"?

**Answer:** no. It only disables this directive's body size check; limits at upstreams, CDNs, filesystems, memory, backends, and timeouts still exist.

## 16. Key Takeaways and Official Documentation

- `client_max_body_size size;` controls **HTTP request body size**. Default is `1m`; `0` disables this specific check.
- Can be configured in `http`, `server`, or `location`; a more specific value overrides the inherited value when the request is processed in that scope.
- Exceeding the limit can generate **HTTP 413**. `Content-Length` allows early detection when valid; streamed bodies may be caught mid-read.
- **Multipart has overhead**; a file right at the limit can push the total body over the limit.
- `client_body_buffer_size`, `proxy_request_buffering`, `client_body_timeout`, and `proxy_buffering` serve different purposes and do not automatically raise/remove the body cap.
- In systems with CDN/WAF, Nginx, and backend, **the lowest limit along the request path** can determine the outcome. Identify the exact layer returning 413.
- To verify upload acceptance, send a POST to an endpoint that **actually reads the body**, then observe backend byte counts, status, and Nginx logs.

Official references:

- [Nginx — client_max_body_size](https://nginx.org/en/docs/http/ngx_http_core_module.html#client_max_body_size): context, default, code 413, and value 0.
- [Nginx — client_body_buffer_size](https://nginx.org/en/docs/http/ngx_http_core_module.html#client_body_buffer_size): buffer for reading the request body.
- [Nginx — client_body_timeout](https://nginx.org/en/docs/http/ngx_http_core_module.html#client_body_timeout): timeout when receiving the body from the client.
- [Nginx — proxy_request_buffering](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_request_buffering): buffering/streaming the request body to upstream.
- [HTTP Semantics — 413 Content Too Large](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.14): meaning of status 413.

A good configuration is not just "raising the `m` number" so uploads succeed. You must **set per-endpoint limits, understand actual body bytes, know how Nginx handles bodies, and check limits across the entire proxy chain**. Then you can resolve 413 errors accurately while maintaining resource control and application reliability.
