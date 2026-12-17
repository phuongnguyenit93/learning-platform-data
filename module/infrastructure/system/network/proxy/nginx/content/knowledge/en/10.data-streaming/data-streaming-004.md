# Enabling or Disabling proxy_request_buffering When Uploading Data to Upstream

## 1. Why Do Uploads Through a Reverse Proxy Require a Dedicated Decision?

In the **NETWORK_PROXY_NGINX** module, Nginx is practiced as a web server and reverse proxy in front of backends, with virtual hosts, locations, upstreams, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, traffic limiting, logging, and troubleshooting. A crucial decision along the **client → Nginx → upstream** path is whether Nginx should **read and store the entire request body before forwarding it to the backend**.

Suppose a client uploads a 500 MiB file:

~~~http
POST /api/uploads HTTP/1.1
Host: upload.example.test
Content-Type: application/octet-stream
Content-Length: 524288000

... 500 MiB of binary data ...
~~~

For the same request:

- With **proxy_request_buffering on**, Nginx normally receives the complete request body from the client before starting to send that body to the upstream. Data may reside in memory and/or temporary files.
- With **proxy_request_buffering off**, Nginx attempts to forward the request body to the upstream while data continues arriving from the client, without requiring the full body before transmission.

Both approaches can return the same HTTP response, yet they differ greatly in **latency until the backend begins processing, ability to replay the request on upstream failure, temporary disk usage, connection hold duration, and the impact of slow-uploading clients**.

### Learning Objectives

After this lesson, you can:

1. Accurately describe the purpose, contexts, and default value of **proxy_request_buffering**.
2. Distinguish **request-body buffering** from **response buffering** via **proxy_buffering**.
3. Choose **on** or **off** appropriately for file uploads, JSON APIs, streaming transfers, and backends that process concurrently while receiving.
4. Explain impacts on memory, temporary files, backpressure, timeouts, and retry capability on backend errors.
5. Recognize exceptions when the client uses **Transfer-Encoding: chunked** and the HTTP version of the proxy connection.
6. Test, observe, and diagnose upload issues using curl, access/error logs, and Nginx variables.

## 2. What Is proxy_request_buffering?

A directive belonging to the HTTP proxy module, with the syntax:

~~~nginx
proxy_request_buffering on;
proxy_request_buffering off;
~~~

| Property | Meaning |
| --- | --- |
| Name | **proxy_request_buffering** |
| Function | Decides whether Nginx reads/buffers the request body before sending to an HTTP upstream or forwards incrementally as received |
| Values | **on** or **off** |
| Default | **on** |
| Context | **http**, **server**, **location** |
| Applies to | Requests forwarded by **proxy_pass** in the HTTP proxy module |
| Does not decide | Buffering the **response** from the backend, backend count, authentication method, or whether the backend itself reads request bodies as a stream |

Example declared at server level:

~~~nginx
http {
    server {
        listen 8080;
        server_name upload.example.test;

        # Locations inherit this value if not overridden.
        proxy_request_buffering on;

        location /api/uploads/ {
            # Changed specifically for the streaming upload endpoint.
            proxy_request_buffering off;
            proxy_pass http://127.0.0.1:3000;
        }

        location /api/ {
            # Inherits on.
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

The directive controls the **request side**: data flowing from the client into Nginx and onward to the backend. It does not force the backend application to process per chunk; the application or framework may still buffer the body itself after receiving it.

**Not synonymous with:**

- **client_max_body_size**: request body size limit.
- **client_body_buffer_size**: in-memory buffer size used when receiving the body.
- **proxy_buffering**: buffering the **response** from upstream back to the client.
- **proxy_pass_request_body off**: omitting the request body when sending to upstream, completely different from streaming.
- **proxy_next_upstream**: conditions to fail over to another upstream after an error, not a buffering switch.

## 3. Data Flow with on and off

~~~mermaid
flowchart TB
    subgraph ON["proxy_request_buffering on"]
        direction LR
        C1["Client<br/>sends entire body"] --> N1["Nginx<br/>receives, buffers RAM / temp file"]
        N1 --> U1["Upstream<br/>receives body after Nginx has read it all"]
    end
    subgraph OFF["proxy_request_buffering off"]
        direction LR
        C2["Client<br/>sends body in parts"] --> N2["Nginx<br/>forwards incrementally, with backpressure"]
        N2 --> U2["Upstream<br/>can receive while client is still uploading"]
    end
~~~

This is a conceptual model, not an exact depiction of every buffer size or TCP packet. Both modes still involve network and memory buffers at various layers, and downstream/upstream applications may buffer independently.

### 3.1. When on Is Enabled

~~~text
Time                     Client            Nginx               Backend
t0                       Starts POST       Reads header/body   Not receiving body yet
t1                       Sends part 1      Buffers part 1      Not receiving body yet
t2                       Sends part 2      Buffers part 2      Not receiving body yet
t3                       Sends final part  Full body received  Prepares to receive
t4                       Done sending      Sends body upstream Receives data
t5                       Awaits response   Forwards response   Returns response
~~~

Nginx can hold body data in memory or write it to temporary files when the body exceeds suitable buffers. Thus **on** generally decouples the client's upload speed from the upstream's request-body read speed: the backend only participates in body transfer once Nginx has received the full body.

When clients are very slow, the backend does not have to hold a connection waiting for every byte of the body from the client throughout the upload. In return, Nginx must accept and potentially store large amounts of concurrent data, putting pressure on the temp area.

### 3.2. When off Is Set

~~~text
Time                     Client            Nginx               Backend
t0                       Starts POST       Opens proxy path    Can begin processing
t1                       Sends part 1      Forwards part 1     Receives part 1
t2                       Sends part 2      Forwards part 2     Receives part 2
t3                       Sends final part  Forwards final part Receives final part
t4                       Awaits response   Forwards response   Returns response
~~~

In **off** mode, data can be forwarded immediately upon arrival; the backend process gets an opportunity to start reading the body before the client finishes uploading.

However, **off does not guarantee every byte immediately appears at the backend**: Nginx buffers, TCP, TLS, HTTP framing, the OS, other proxies, and the backend's HTTP library can all change how data is coalesced or when it is read. Do not equate this directive with proven end-to-end streaming.

### 3.3. What Is Backpressure?

**Backpressure** occurs when the receiving side cannot consume as fast as the sending side produces. For instance, the backend writes data to a slow disk and reads the request body slowly. With **off**, Nginx may be unable to keep sending to the upstream; buffers fill up, causing the rate at which Nginx reads from the client to drop accordingly.

This is usually natural data-flow regulation, not necessarily an error. However, it lengthens the connection hold duration on both Nginx and the backend. With **on**, Nginx can continue receiving the body from the client into its own buffers while the backend has not read yet; pressure shifts to **memory/temporary files at the proxy**.

## 4. Enabling proxy_request_buffering on

### 4.1. Typical Upload Configuration Example

~~~nginx
http {
    upstream upload_api {
        server 127.0.0.1:3000;
    }

    server {
        listen 8080;
        server_name upload.example.test;

        client_max_body_size 600m;
        client_body_buffer_size 128k;

        location /api/uploads/ {
            proxy_request_buffering on;

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;

            proxy_pass http://upload_api;
        }
    }
}
~~~

In this example:

- **client_max_body_size 600m** allows bodies up to the configured limit; the 500 MiB file from earlier can pass if no other limits block it.
- **client_body_buffer_size 128k** sets the buffer size when receiving the body. It does not mean requests are capped at 128 KiB: excess data can be written by Nginx to a temporary file.
- **proxy_request_buffering on** requires buffering the body before forwarding to the backend.
- **proxy_pass http://upload_api;** has no replacement URI, so normally the backend receives the original path **/api/uploads/**.

One point to remember: Nginx **is not a file-type validator or virus scanner simply because `on` is enabled**. It only receives and buffers the body per HTTP proxy mechanics; content inspection must be implemented by the application or dedicated components.

### 4.2. When Is on Typically Useful?

**On** is a solid choice for many standard APIs and backends that need to avoid holding slow client upload connections for too long. Benefits can include:

- Reducing direct impact on the backend from clients with slow or unstable uplinks.
- Allowing Nginx to receive the full body before sending to the upstream, which can make failing over a request to a backup backend more viable under permitted retry conditions.
- Supporting backends that mainly expect a complete request body and have no need to start processing before upload completion.
- Relatively decoupling client body reception time from backend delivery time.

The trade-off is potential **temporary file I/O** and capacity planning requirements when many large uploads occur concurrently. For large upload workloads, that is often a more critical trade-off than looking solely at CPU metrics.

### 4.3. Temporary Files and Access Permissions

Nginx can use the client request body temporary directory when buffers cannot fit entirely in memory:

~~~nginx
http {
    client_body_temp_path /var/lib/nginx/client-body-temp 1 2;

    server {
        listen 8080;
        client_body_buffer_size 128k;
        client_max_body_size 600m;

        location /api/uploads/ {
            proxy_request_buffering on;
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

The path **/var/lib/nginx/client-body-temp** is an example only and must match your installation/volume. Nginx workers need permission to use the directory; the OS, container, or sandbox may impose additional write restrictions. Sizing must account for concurrent uploads, body sizes, retention strategy, and consumption speed.

When Nginx warns that a request body is being buffered to a temporary file, that is **not automatically a 5xx error**. However, if the directory is unwritable, the disk is full, or the filesystem is too slow, uploads can fail or suffer severe performance degradation.

**client_body_temp_path** manages the client-side body, distinct from response cache storage or temporary files for upstream responses.

## 5. Disabling proxy_request_buffering off

### 5.1. Streaming Upload Endpoint Example

~~~nginx
http {
    upstream ingest_api {
        server 127.0.0.1:3000;
    }

    server {
        listen 8080;
        server_name ingest.example.test;

        client_max_body_size 2g;

        location /api/ingest/ {
            proxy_request_buffering off;

            # Explicitly choose HTTP/1.1 for the Nginx -> upstream hop.
            proxy_http_version 1.1;

            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

            proxy_pass http://ingest_api;
        }
    }
}
~~~

If the backend supports reading the request body stream as it arrives, this configuration helps the upstream **receive data sooner**, rather than waiting for Nginx to read the entire body. It fits certain ingest pipelines, streaming uploads, or processing that can proceed incrementally.

Do not set **off** across every location without measuring. If the backend allocates a connection/task/thread per upload, thousands of slow-uploading clients can tie up more backend resources than when Nginx buffers proactively.

### 5.2. Impact on Retries and Failover

An important limitation: **once Nginx starts sending the request body to an upstream, it cannot arbitrarily switch that same request to another upstream server** when request buffering is off.

Suppose there are two backends:

~~~nginx
http {
    upstream ingest_pool {
        server 127.0.0.1:3001;
        server 127.0.0.1:3002;
    }

    server {
        listen 8080;

        location /upload/ {
            proxy_request_buffering off;
            proxy_http_version 1.1;
            proxy_pass http://ingest_pool;
        }
    }
}
~~~

If backend 3001 receives the first 200 MiB of a 500 MiB request and drops the connection, Nginx **cannot assume** it has a complete copy of the body to start over on 3002. The request may fail even though another healthy backend exists in the pool.

Conversely, with **on**, Nginx may still hold the fully read body; this supports retry capability **when retry conditions allow**, though it **does not guarantee a retry always happens**. The decision also depends on response status, error type, **proxy_next_upstream**, HTTP method, and whether a write operation can be replayed without side effects.

**POST/PATCH are not inherently safe to replay:** the first backend may already have saved part or all of the data before the connection failed. Retrying the same request can create duplicate records, overwrites, or repeated transactions. For non-idempotent operations, consider **idempotency keys**, upload sessions/resumable uploads, and application-level state verification.

### 5.3. The Backend Must Truly Support Streaming

Nginx disabling buffering does not force an application framework to pass data to your handler immediately. For example, a file-upload middleware may read the entire body into memory/disk before invoking the controller. In that case, end-to-end latency may remain nearly unchanged.

A true end-to-end stream typically requires:

1. The client sends the body incrementally, without waiting for the entire file before starting the upload.
2. Nginx forwards early with **proxy_request_buffering off**, without hitting edge cases caused by HTTP framing/upstream version.
3. The backend HTTP library and middleware support incremental data processing.
4. The backend has policies for backpressure, size limits, and data cleanup if the client disconnects mid-way.

Evaluate by **when the backend receives the first chunk**, not solely by total response time.

## 6. Exception: Requests Using Transfer-Encoding: chunked

HTTP/1.1 allows request bodies to be sent with **Transfer-Encoding: chunked**, where the client sends framed parts without knowing the total body size upfront.

~~~http
POST /api/ingest HTTP/1.1
Host: ingest.example.test
Transfer-Encoding: chunked

5
hello
6
 world
0

~~~

This is a conceptual example of chunked framing; on the real wire, chunk lines and boundaries use proper CRLFs. **Chunked** does not mean gRPC, WebSocket, or a type of response streaming.

Point to note: in the HTTP proxy module, **when the original request uses chunked transfer encoding, Nginx may still buffer the body despite proxy_request_buffering off, unless a suitable HTTP version is enabled for the proxied connection, such as HTTP/1.1**.

Therefore, for endpoints that need to support chunked uploads and streaming, specify explicitly:

~~~nginx
location /api/ingest/ {
    proxy_request_buffering off;
    proxy_http_version 1.1;
    proxy_pass http://127.0.0.1:3000;
}
~~~

**proxy_http_version** controls the HTTP version on the **Nginx → upstream hop**, not the HTTP version of **client → Nginx**. A client using HTTP/2 to connect to Nginx does not automatically turn the upstream hop into HTTP/2.

Several things to distinguish:

- **Chunked transfer encoding** is an HTTP/1.1 framing mechanism. HTTP/2 uses its own framing and does not carry literal `Transfer-Encoding: chunked` headers on an HTTP/2 connection.
- When Nginx proxies a body, it may process and re-frame the data; there is no guarantee original chunk boundaries remain intact when reaching the backend.
- A proxy, CDN, or ingress in front may buffer requests itself, making disabling buffering at the downstream Nginx insufficient for end-to-end streaming.
- Regular HTTP **proxy_pass** differs from gRPC's **grpc_pass**; do not assume all HTTP proxy module directives apply to the gRPC module.

If you need to verify behavior on a specific Nginx version, test directly with a chunked-sending client and a backend that logs arrival timestamps for each part.

## 7. proxy_request_buffering vs. proxy_buffering

These two similarly named directives control **two opposite directions**:

~~~mermaid
flowchart LR
    C["Client"]
    N["Nginx"]
    U["Upstream"]
    C -->|"Request body:<br/>proxy_request_buffering"| N
    N -->|"Request forwarded"| U
    U -->|"Response:<br/>proxy_buffering"| N
    N -->|"Response delivered"| C
~~~

| Directive | Data direction | When on | When off |
| --- | --- | --- | --- |
| **proxy_request_buffering** | Client → Nginx → upstream | Receives/buffers request body before forwarding | Forwards request body incrementally to upstream |
| **proxy_buffering** | Upstream → Nginx → client | Nginx can read/buffer response from upstream before client finishes consuming | Delivers response to client earlier as received from upstream |

Configuration can adjust both directions independently:

~~~nginx
location /api/ingest/ {
    proxy_request_buffering off;
    proxy_buffering on;
    proxy_pass http://127.0.0.1:3000;
}
~~~

In the example, Nginx **streams the request body to upstream** but can **buffer the response from upstream** per HTTP proxy mechanics. An endpoint returning streaming responses, such as **Server-Sent Events (SSE)**, may need **proxy_buffering off** so responses flow continuously; that does not make request uploads stream.

**WebSocket** is a different case: after a successful HTTP Upgrade, the connection becomes a communication channel forwarded under its own mechanism. Do not use **proxy_request_buffering off** as a substitute for WebSocket Upgrade/Connection and timeout settings.

## 8. Impact on Latency, RAM, Disk, and Connection Count

There is no single optimal setting for every endpoint. Evaluate impact based on data-flow characteristics.

| Aspect | **on** | **off** |
| --- | --- | --- |
| When upstream starts receiving body | After Nginx has received the full body | Potentially while client is still uploading |
| Upload from slow client | Nginx absorbs most of the body reception delay | Backend may hold the connection for the duration of client speed |
| Nginx RAM/memory | Uses buffers to receive the body | Still uses buffers, but does not proactively hold the entire body before sending |
| Nginx temporary files | Can write large bodies to temp files | Usually reduces full-body temp storage since it proxies on arrival, though zero buffering is not guaranteed |
| Traffic to backend | Can be faster and bursty once body is complete | Arrives earlier, but affected by client speed/backpressure |
| Retry to another upstream | More viable if body is still held and policy allows | Restricted once body forwarding has begun |
| Incremental application processing | Delayed by full-body reception at the proxy | Opportunity for per-part processing if backend truly supports it |
| When backend is slow | Nginx can buffer the client-side body | Backpressure can propagate back to the client |
| Operations | Must budget temp disk | Must budget upstream connection duration and app resources |

### 8.1. Quantitative Example to Visualize

Suppose a client uploads **500 MiB** with an effective uplink of **5 MiB/s**; sending the body from the client theoretically takes about:

\[
T_{\text{client upload}} \approx \frac{500\ \text{MiB}}{5\ \text{MiB/s}} = 100\ \text{s}
\]

If the backend can receive data over the internal network at **100 MiB/s**, transferring **500 MiB** from Nginx to the backend theoretically takes about **5 seconds**, excluding processing, TLS, system load, and other overhead.

- With **on**, the backend may start receiving the body after around 100 seconds, then finish transferring the body in the next few seconds.
- With **off**, the backend can receive the start right away and the data stream lasts roughly the 100-second upload duration, provided it supports incremental processing and faces no other limits.

This is **not an actual response-time measurement**; it only shows how the buffering model changes **when the backend gets involved**. The time for the client to finish the request also depends on method, backend processing, and when the response is sent.

### 8.2. What Pressure Do Many Concurrent Uploads Cause?

With **on**, many clients uploading large files can use temporary files concurrently. Do not simply multiply the max size by every connection and treat it as guaranteed disk usage; actual usage depends on how much data is actively buffered, connection limits, and reception duration. Still, this is a capacity scenario you must design for.

With **off**, many slow-uploading clients can keep many backend connections active for long periods. If the backend allocates resources per connection/request, `off` does not cushion slow clients from the backend. Most of the trade-off is **shifting the burden from temp disk/latency on Nginx to stream handling and connection capacity on the backend**.

## 9. Retries, Load Balancing, and Upload Correctness

Nginx can define a pool:

~~~nginx
http {
    upstream uploads_pool {
        server 127.0.0.1:3001;
        server 127.0.0.1:3002;
    }

    server {
        listen 8080;

        location /api/uploads/ {
            proxy_request_buffering on;
            proxy_pass http://uploads_pool;
        }
    }
}
~~~

With **on**, the body has been fully read at Nginx before sending upstream; that gives Nginx **the ability** to replay the data over a connection to another server **if** retry conditions permit.

However, **proxy_next_upstream** only permits trying another backend under specific conditions and stages. Write requests like POST/PATCH may not be retried by default once sent to the upstream, because the first backend may already have executed side effects. When using options that retry non-idempotent requests, you must understand the risk of duplicate processing.

Example of a retry rule for connection/timeout errors (illustrative only):

~~~nginx
location /api/uploads/ {
    proxy_request_buffering on;

    proxy_next_upstream error timeout;
    proxy_next_upstream_tries 2;

    proxy_pass http://uploads_pool;
}
~~~

Do not deduce "having two servers means Nginx will safely re-upload automatically." Nginx also cannot retry normally once it has started sending a response to the client. A backend might have received and saved the entire file but lost the connection before returning a response; neither client nor gateway has proof of whether the operation committed.

High-reliability upload design should include:

1. **Upload ID / idempotency key** so the backend distinguishes a retry from a new upload.
2. **Multipart / resumable upload protocol** (if needed) to avoid re-sending huge amounts of data on error.
3. **File limits, checksums, and result verification** after upload.
4. **Cleanup of incomplete uploads**, including cases where the client aborts or the backend switches.
5. **Retry control across client, Nginx, and backend**, preventing multiple layers from auto-retrying and amplifying load spikes.

This is an application correctness problem that cannot be solved by a single buffering toggle alone.

## 10. Size Limits and Timeouts Must Still Operate

Disabling request buffering does not disable all Nginx limits.

### 10.1. client_max_body_size

~~~nginx
server {
    listen 8080;
    client_max_body_size 1g;

    location /api/uploads/ {
        proxy_request_buffering off;
        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

**client_max_body_size** caps the request body size. If **Content-Length** is known and exceeds the limit, Nginx can reject early with HTTP **413 Content Too Large**. If the total size is unknown upfront (such as chunked uploads), Nginx can still enforce the limit while reading data.

With **off**, if the limit is only discovered after forwarding part of the body, **the backend may already have received data before Nginx returns an error to the client**. This must be handled in the application, especially for endpoints with side effects.

**client_max_body_size 0** can disable this directive's limit, but should not be set carelessly in public environments. Limits at ingress/backend, user quotas, and anti-abuse protections are still needed.

### 10.2. Related Timeouts

| Directive | Controls | Do not misunderstand |
| --- | --- | --- |
| **client_body_timeout** | Wait interval between reads of the request body from the client | Not the maximum deadline for the entire upload |
| **proxy_connect_timeout** | Timeout establishing connection to upstream | Does not control how fast the client sends data |
| **proxy_send_timeout** | Wait interval between writes of the request to upstream | Not the total time to transfer the entire body |
| **proxy_read_timeout** | Wait interval between reads of the response from upstream | Not the total time the backend takes to process every request |
| **send_timeout** | Wait interval between response writes to the client | Not directly related to request body reception time |

Example configuration for a controlled slow-upload endpoint:

~~~nginx
server {
    listen 8080;

    client_max_body_size 1g;
    client_body_timeout 60s;

    location /api/uploads/ {
        proxy_request_buffering off;
        proxy_http_version 1.1;

        proxy_connect_timeout 5s;
        proxy_send_timeout 60s;
        proxy_read_timeout 120s;

        proxy_pass http://127.0.0.1:3000;
    }
}
~~~

Do not blindly raise all timeouts to several hours just for one large file. Measure reasonable speeds, client pause behavior, backend characteristics, and resource limits. When requests never finish or clients trickle extremely slowly, gap-based timeouts may still allow connections to stay open as long as data keeps trickling within the window.

### 10.3. Security Conditions When Streaming Bodies

Cases to watch out for:

- **Slow upload / slow client:** with **off**, upstream connections can be held open for long periods, creating a surface for backend resource exhaustion. With **on**, pressure can shift to Nginx buffers/temp files.
- **Incomplete uploads:** the backend must handle dropped connections, rollbacks, or deletion of partial data.
- **Content limits:** validate MIME, checksums, formats, upload permissions, and malware at appropriate layers; Nginx does not validate content merely by buffering.
- **Authenticated requests:** ensure authentication and authorization occur before the backend saves or publishes content; check handling when an upload is mid-flight.
- **Sensitive data:** do not enable logging entire request bodies, and prevent temp files and filesystem permissions from leaking data.

When Nginx serves as a reverse proxy in front of multiple virtual hosts/tenants, per-path/host limits and application quotas should be reviewed together so one group of uploads cannot exhaust storage or connections.

## 11. Lab Configuration: Two Endpoints, Same Backend, Different Buffering

To compare directly, we configure two endpoints pointing to the same HTTP application. Assume the backend runs on **127.0.0.1:3000** and exposes route **POST /upload** accepting a body; the app should log when it receives the first byte and when it finishes reading the body.

~~~nginx
events {
    worker_connections 1024;
}

http {
    log_format upload_trace
        '$remote_addr "$request" status=$status '
        'request_length=$request_length request_time=$request_time '
        'upstream=$upstream_addr '
        'upstream_connect=$upstream_connect_time '
        'upstream_response=$upstream_response_time';

    upstream upload_backend {
        server 127.0.0.1:3000;
    }

    server {
        listen 8080;
        server_name upload.lab.test;

        access_log /var/log/nginx/upload-trace.log upload_trace;

        # Shared limits and timeouts.
        client_max_body_size 600m;
        client_body_buffer_size 128k;
        client_body_timeout 60s;

        proxy_connect_timeout 5s;
        proxy_send_timeout 60s;
        proxy_read_timeout 120s;

        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

        location = /buffered {
            proxy_request_buffering on;
            proxy_http_version 1.1;

            # Both hit POST /upload on the backend.
            proxy_pass http://upload_backend/upload;
        }

        location = /streamed {
            proxy_request_buffering off;
            proxy_http_version 1.1;

            proxy_pass http://upload_backend/upload;
        }

        location = /health {
            default_type text/plain;
            return 200 "nginx-ok";
        }
    }
}
~~~

Points to understand clearly:

- Both locations **= /buffered** and **= /streamed** specify URI **/upload** in proxy_pass; that is the route the backend must support.
- **proxy_request_buffering** is the primary difference between the two branches.
- **proxy_http_version 1.1** is explicitly specified to avoid ambiguity in HTTP/1.1 chunked cases and keep the two tests comparable.
- The **proxy_set_header** directives at the server level are inherited in both proxied locations as long as no proxy_set_header is declared at the location level. If you add any proxy_set_header inside a location, verify inheritance rules so you do not accidentally drop required headers.
- The backend may still buffer the entire request body itself; to test meaningful streaming, the backend must log body reception events and support incremental reads.

**Do not use these test endpoints for public uploads without authentication, authorization, quotas, and data validation.** Log paths are only valid where the Nginx installation has permission to create/write them.

### 11.1. Minimal Backend Example of Behavior to Observe

The backend application should output details such as:

~~~text
request_id:  a3f1... (example)
route:       POST /upload
t_headers:   timestamp headers received
t_first:     timestamp first body chunk read
t_last:      timestamp body read completed
bytes:       total bytes read
result:      HTTP status
~~~

Do not rely on Nginx returning 200 from **/health** to claim streaming upload works. The health endpoint only proves the Nginx listener is ready to respond, not the latency of delivering a body to the backend.

## 12. Testing with curl

### 12.1. Preparing Test Data

Assume a file named **upload.bin** of a few MiB to a few tens of MiB is available in the lab environment; you do not need to test 500 MiB right away. If you need to generate a dummy file on Linux:

~~~bash
# Create a 32 MiB data file in the lab directory.
dd if=/dev/zero of=upload.bin bs=1M count=32
~~~

Creating the file is an illustrative step when learners practice; no file needs to be created in the current documentation workspace.

Validate the Nginx configuration before reloading:

~~~bash
sudo nginx -t
sudo nginx -T

# Once checks succeed and service changes are permitted:
sudo nginx -s reload
~~~

**nginx -T** can output sensitive configuration content; review before sharing output. For Nginx in containers, reload methods and log locations may differ.

### 12.2. Comparing Uploads of the Same File

Run two requests (assuming the backend has route **POST /upload**):

~~~bash
# Branch that receives and buffers the full body before forwarding.
curl --http1.1 -i --limit-rate 256k \
  -H 'Host: upload.lab.test' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @upload.bin \
  http://127.0.0.1:8080/buffered

# Branch that forwards the body incrementally as received.
curl --http1.1 -i --limit-rate 256k \
  -H 'Host: upload.lab.test' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @upload.bin \
  http://127.0.0.1:8080/streamed
~~~

**--limit-rate 256k** caps transfer speed to highlight the difference in when the upstream receives the first byte. The number does not represent real production speeds. Avoid running both tests in parallel if the backend shares resources/writes to the same target and skews observations.

Record:

1. When the client starts sending data.
2. When the backend receives request headers.
3. When the backend reads the first body chunk.
4. When the backend finishes reading the body and completes processing.
5. Total time until the client receives the HTTP response.
6. Signs of temp file writes and I/O usage on Nginx when **on**.

**Expected outcome:** with **on**, the backend receives the body noticeably later if client upload speed is slow; with **off**, the backend can receive the body sooner. Total duration may not drop much if the backend has to wait for the entire file before performing its final operation.

### 12.3. Testing a Chunked Client

To test an HTTP/1.1 request with chunked framing, you can use curl in a manner supported by your current curl version, such as setting the Transfer-Encoding header so curl generates appropriate framing:

~~~bash
curl --http1.1 -i \
  -H 'Host: upload.lab.test' \
  -H 'Transfer-Encoding: chunked' \
  -H 'Content-Type: application/octet-stream' \
  --data-binary @upload.bin \
  http://127.0.0.1:8080/streamed
~~~

Use **curl -v** or backend-side inspection tools to verify the request was actually sent chunked; do not infer solely from intending to pass the header. If the HTTP client also adds **Content-Length**, inspect the actual request and avoid conflicting framing.

Test both **/buffered** and **/streamed** branches, and cross-check **proxy_http_version** in the configuration. Whether chunked is re-framed on the upstream hop is an implementation detail; the primary criterion remains **whether the backend can begin receiving the body before the client finishes sending**.

### 12.4. Testing Client Disconnect Mid-Upload

In a controlled test environment, start a slow upload and stop the client before completion. Compare:

- With **on**, the upstream may never receive the request body if the client disconnects before Nginx finishes reading it.
- With **off**, the upstream may already have received and saved part of the data; it must clean up according to application logic.

Do not run mass disconnect tests against production systems. One test session is enough to verify incomplete-upload handling and inspect logs.

## 13. Practical Observation via Access Logs and Error Logs

A suitable log format to compare the two modes:

~~~nginx
http {
    log_format upload_observe
        'request_id=$request_id '
        'request="$request" status=$status '
        'length=$request_length req_time=$request_time '
        'upstream=$upstream_addr '
        'upstream_connect=$upstream_connect_time '
        'upstream_response=$upstream_response_time';

    server {
        listen 8080;
        access_log /var/log/nginx/upload-observe.log upload_observe;

        location /api/uploads/ {
            proxy_request_buffering off;
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

Meaningful variables:

| Variable | How to read |
| --- | --- |
| **$request_length** | Request bytes as recorded by Nginx, including request line, headers, and body; not a measure of file size alone. |
| **$request_time** | Time from when Nginx starts reading the request until logging/request completion per Nginx semantics. |
| **$upstream_connect_time** | Time to establish a connection to the upstream, if applicable. |
| **$upstream_response_time** | Time related to receiving the upstream response; across multiple upstream attempts it can contain multiple values. |
| **$upstream_addr** | Backend address connected to or attempted. |
| **$status** | HTTP status Nginx returned to the client. |

If **on**, **$request_time** can be significantly larger than the upstream activity time reported in the log, because client upload duration is included in the total request while the backend only receives the body afterward. If **off**, upstream activity time may include much of the time the client is still uploading. This is only an **indicative clue**; a single number cannot prove streaming—backend logs or tracing are needed.

### 13.1. Useful Messages in the Error Log

Common situations:

| Clue | Initial interpretation | What to check |
| --- | --- | --- |
| **a client request body is buffered to a temporary file** | Nginx is using a temp file for the client body; usually an operational warning rather than a request failure by default | Check body size, client_body_buffer_size, temp path, I/O, concurrent uploads |
| **413 Content Too Large** | Body exceeded limit | Check client_max_body_size in http/server/location, other gateways, and application |
| **client timed out while reading client request body** | Client did not send data in time | Check client_body_timeout, client network, upload speed/conditions |
| **upstream timed out while sending request to upstream** | Nginx could not send request to backend within the wait window | Check proxy_send_timeout, slow backend reads/backpressure |
| **connect() failed ... while connecting to upstream** | Could not open connection to backend | Check address/port, listener, firewall, socket/DNS |
| **upstream prematurely closed connection** | Backend closed connection abnormally | Check backend crashes, overload, partial upload handling, and application logs |
| **no space left on device** when writing temp body | Filesystem holding temp bodies is full | Check disk quota, volume, and concurrent upload rate |

Exact log lines depend on version, processing context, and where Nginx logs. If you see 502 or 504, distinguish whether the error occurred while **sending the request body**, while **waiting for the response**, or immediately when **connecting to the upstream**, rather than guessing timeout increases.

## 14. Deciding Between on and off in Each Scenario

| Scenario | Reasonable starting choice | Reasons and conditions |
| --- | --- | --- |
| Small JSON APIs or forms | **on** | Simple default, reduces backend dependency on client speed. |
| Normal file uploads, backend wants full body | **on**, if temp disk suffices | Backend doesn't need long connections per client uplink; budget I/O. |
| Very large uploads, high concurrency, temp disk bottleneck | **Consider off** | Can reduce full-body storage at the proxy, but verify connection/backend load. |
| Streaming ingest, backend processes incrementally | **off** | Opportunity for early processing; must verify both HTTP framing and backend streaming. |
| Backend only touches data after client finishes sending | **on** usually makes sense | Off does not necessarily improve processing, while holding upstream connections longer. |
| Need retry/failover on upstream loss | **on** usually favors this | Still requires proxy_next_upstream policy and write-operation correctness. |
| Many clients on slow/unstable links | **on** to isolate backend in many cases | Budget temp disk/timeouts; off requires limiting backend connection counts. |
| Chunked upload requiring streaming | **off + proxy_http_version 1.1** as starting point | Check client framing and Nginx version; does not guarantee app streaming. |
| WebSocket | **Not solved by this directive** | Requires Upgrade/Connection, timeouts, and backend support. |
| SSE response | **proxy_buffering** is more relevant | This is a response stream, not a request upload. |
| gRPC streaming | **Consult gRPC module and HTTP/2 separately** | Do not extrapolate HTTP proxy_pass's proxy_request_buffering to grpc_pass. |

Do not treat the table as a rigid rule. The final choice must be based on **upload speed, body type, backend streaming capability, retry needs, permissions, capacity limits, and test results under real load**.

## 15. Exercises and Review Questions

### Exercise 1 – Explaining When Upstream Receives Data

A client sends a **200 MiB** file at **2 MiB/s**; the backend can receive at **40 MiB/s**. Estimate the minimum time for the client to send the whole file and the time to send the body from the proxy to the upstream if the two phases could run separately. Compare when the upstream receives the first body data with **on** and **off**. State why this simple calculation cannot be used to conclude total production latency.

### Exercise 2 – Splitting by Location

An Nginx instance has three endpoints:

- **POST /api/json**: small body, backend does not support streaming.
- **POST /api/upload**: large file, backend processes incrementally.
- **GET /events**: Server-Sent Events returning responses incrementally.

Propose where to place **proxy_request_buffering on/off** and when **proxy_buffering off** is needed. Explain why request and response buffering configs differ.

### Exercise 3 – Testing HTTP/1.1 Chunked

Create a chunked request and have a backend log when it begins reading the body. Test **proxy_request_buffering off** with **proxy_http_version 1.1** and compare with **on**. If results are still identical, list the layers that might be buffering the request before the backend sees it.

### Exercise 4 – Failover During Upload

An upstream pool has two backends. Backend A receives 30% of a file and closes the connection; backend B is healthy. Explain why **off** cannot by default shift the remainder to B, and why **on** also does not guarantee safe retry for a POST request. Propose an idempotency key or resumable upload mechanism.

### Exercise 5 – Capacity Planning

An Nginx cluster receives many large files concurrently. For **on** mode, design metrics to measure temp directory capacity/IOPS, concurrent uploads, client body send duration, and temp file warning frequency. For **off**, design metrics for active upstream connections, backend read rates, aborted requests, and timeout rates.

### Self-Check

1. Does **proxy_request_buffering** affect requests or responses?
2. What is its default value and in which contexts can it be declared?
3. Why can **on** still use temporary files even without exceeding **client_max_body_size**?
4. When **off**, does Nginx still use TCP/memory buffers?
5. When can the backend receive data sooner and what are the application requirements?
6. Why do chunked uploads require checking **proxy_http_version** on the upstream hop?
7. When off and body forwarding has started, what limits failing over to another upstream?
8. Why is **proxy_buffering off** not the solution for streaming request uploads?
9. Is **client_body_timeout** the total maximum duration limit of an upload?
10. Why can 413 still occur when **proxy_request_buffering off**?
11. When can **$request_time** be large while **$upstream_response_time** is small?
12. Does enabling streaming automatically guarantee uploaded data is saved accurately, completely, and without duplicates?

## 16. Key Takeaways to Remember

- **proxy_request_buffering on** (default): Nginx receives and buffers the full request body before forwarding to the HTTP upstream; large bodies may use **temporary files**.
- **proxy_request_buffering off**: Nginx attempts to forward the body to the upstream while receiving data from the client; the backend can process early but must also absorb slow-upload impacts and backpressure.
- **Off does not guarantee end-to-end streaming** because clients, HTTP framing, other reverse proxies, or backend middleware may still buffer.
- With **HTTP/1.1 chunked** clients, check **proxy_http_version** for the upstream hop: turning off buffering alone may not prevent Nginx from buffering the request.
- **Buffering on** generally favors request replay capability under suitable retry conditions, yet never replaces **idempotency/resumable upload** design when requests have side effects.
- **proxy_request_buffering** controls the **client → upstream** direction; **proxy_buffering** controls the **upstream → client** direction.
- Choose modes by measuring: **latency to first byte at backend, upstream connection count, temp capacity, timeouts, retry capability, and application correctness**.
