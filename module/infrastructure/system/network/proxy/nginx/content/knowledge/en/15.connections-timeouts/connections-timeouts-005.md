# Role of `client_header_timeout`, `client_body_timeout`, and `send_timeout`

## 1. Three different points in a request's lifecycle

When Nginx receives an HTTP request, data does not arrive all at once. The client sends the request line and headers first, and may send a request body afterward; Nginx processes the request, contacts the backend, and finally transmits the response back to the client. If either side stops transmitting data for too long, the connection can tie up resources without making progress.

Three directives address three different phases:

- **`client_header_timeout`** limits the time Nginx waits to receive the complete request header from the client.
- **`client_body_timeout`** limits the wait interval between reads of the request body from the client.
- **`send_timeout`** limits the wait interval between writes of the response from Nginx to the client.

They are not three names for a single total request timer. Nor do they replace the timeouts on the Nginx → upstream leg such as `proxy_connect_timeout`, `proxy_send_timeout`, and `proxy_read_timeout`.

In the **NETWORK_PROXY_NGINX** module, understanding these boundaries helps configure large uploads, APIs, downloads, SSE, control slow connections, and diagnose errors in front of the backend.

**Learning objectives:** After this lesson, the learner can identify which timeout applies in each transmission direction, predict the outcome when a client sends headers/body slowly or fails to read the response, choose values by workload, distinguish timeouts from size/rate limits, and verify behavior using logs and controlled tests.

## 2. Map of phases and transmission directions

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant U as Upstream / Backend
    C->>N: Request line + headers
    Note over C,N: client_header_timeout
    C->>N: Request body (if any)
    Note over C,N: client_body_timeout
    N->>U: Forward request to backend
    Note over N,U: proxy_send_timeout / proxy_connect_timeout
    U-->>N: Response from backend
    Note over U,N: proxy_read_timeout
    N-->>C: Send response body
    Note over N,C: send_timeout
~~~

Reading the diagram by direction:

1. **Client → Nginx, header:** Nginx needs to receive enough information to parse the request and select the virtual host/location.
2. **Client → Nginx, body:** Nginx continues reading the payload if the request has a body.
3. **Nginx → backend:** Nginx establishes a connection and sends the request to the upstream.
4. **Backend → Nginx:** Nginx waits for the backend to return headers/body.
5. **Nginx → client:** Nginx writes the response to the client's socket.

A request may have no body; a response may have no body. In that case, not every phase has data to transmit. A timeout is relevant in the phase where Nginx is waiting for the corresponding operation.

## 3. `client_header_timeout`: limiting time to receive request headers

### 3.1. What is Nginx waiting for?

A client begins sending a request:

~~~http
GET /api/users HTTP/1.1
Host: app.example.test
Accept: application/json
User-Agent: ExampleClient/1.0

~~~

Before Nginx can process the request along normal routing rules, it must read the request line and headers. If the client transmits the headers too slowly and fails to complete them within the allowed time, Nginx terminates the request with **HTTP 408 Request Time-out**.

Directive:

~~~nginx
client_header_timeout 15s;
~~~

The default value of `client_header_timeout` is **60 seconds**. This directive has `http` and `server` contexts; place it at the `server` level to apply to requests entering that virtual host.

### 3.2. Why do headers need a timeout?

A client can open a connection and send request headers very slowly, holding onto sockets and worker resources without having sent enough information to process the request. This behavior can occur due to a poor network, a buggy client, or intentional connection-holding behavior (commonly mentioned under slow-header/Slowloris attacks).

`client_header_timeout` prevents Nginx from waiting indefinitely to receive headers. However, it is **not the only protective measure**:

- Limit the number of connections appropriately for server capacity.
- Use firewalls/load balancers/WAFs and anti-abuse policies at the appropriate network layer.
- Monitor open connection counts, request header timeouts, and traffic sources.
- Ensure legitimate clients on slow networks still have enough time to send headers.

### 3.3. Do not confuse header timeout with header size

`client_header_timeout` limits the **time to receive**, not the number of bytes in the header. Directives related to header capacity such as `client_header_buffer_size` and `large_client_header_buffers` address buffer sizing.

| Issue | Related directive/measure |
| --- | --- |
| Headers are not fully sent within the allowed time | `client_header_timeout` |
| A header line or the entire header exceeds buffer size | `client_header_buffer_size`, `large_client_header_buffers` |
| Too many simultaneous connections | `limit_conn`, limits on load balancer/firewall and worker resources |
| Client sends requests too frequently | `limit_req` and rate-limiting policies |

Increasing `client_header_timeout` does not fix oversized-header errors. Increasing buffers also does not solve a client that sends a few bytes and stops transmitting for too long.

### 3.4. Setting values for the environment

~~~nginx
http {
    server {
        listen 8080;
        server_name app.example.test;

        client_header_timeout 15s;

        location / {
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
~~~

This is an illustrative configuration. The value `15s` is a policy choice for the example, not a universally optimal setting. If the system serves IoT devices or high-latency satellite networks, measure legitimate client behavior before setting a short timeout.

## 4. `client_body_timeout`: limiting the wait interval when receiving a request body

### 4.1. What data is Nginx waiting for?

An upload request:

~~~http
POST /api/upload HTTP/1.1
Host: app.example.test
Content-Type: application/octet-stream
Content-Length: 10485760

[10 MiB of binary data]
~~~

After reading the headers, Nginx must receive the body from the client. Directive:

~~~nginx
client_body_timeout 30s;
~~~

The default value is **60 seconds**. If the client sends nothing within the allowed time interval, Nginx can terminate the request with **408 Request Time-out**.

A very important point in Nginx documentation: `client_body_timeout` is measured **between two successive read operations**, not as a total time limit for transmitting the entire body.

### 4.2. A long upload can still be valid

Suppose `client_body_timeout 30s`:

| Client behavior | Possible outcome |
| --- | --- |
| Sends data steadily every 2 seconds for 10 minutes | Can continue because progress is made between reads |
| Sends part of the body then goes silent for 40 seconds | May time out because the wait interval exceeds 30 seconds |
| Sends a 5 GiB body at a slow but continuous rate | Does not automatically time out just because total time is large; still depends on progress per read and other limits |
| Sends no body after declaring a request that requires a body | May time out while Nginx waits for data |

Therefore, `client_body_timeout` is not a total timer for an upload. If you need to limit the total duration of an upload task, you usually have to coordinate policies in the application, API gateway, or appropriate orchestration layer.

### 4.3. Do not confuse with body size limits

`client_max_body_size` limits the **request body size**, whereas `client_body_timeout` limits the **interval without body read progress**.

~~~nginx
server {
    listen 8080;
    server_name app.example.test;

    client_max_body_size 200m;
    client_body_timeout 60s;

    location /api/upload/ {
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

In the example:

- A body exceeding 200 MiB may be rejected with HTTP 413 Content Too Large.
- A client that stops sending the body past the timeout interval may be terminated with HTTP 408.
- A body smaller than 200 MiB can still time out if the client pauses sending for long enough.
- A body larger than the limit does not become valid simply because the client sends it quickly.

### 4.4. How does request buffering affect this?

When using HTTP proxying, Nginx enables `proxy_request_buffering` by default. In this case, Nginx typically reads the entire request body from the client before sending the body to the backend; large bodies may be written to temporary files.

~~~nginx
location /api/upload/ {
    client_body_timeout 120s;
    proxy_request_buffering on;
    proxy_pass http://127.0.0.1:9000;
}
~~~

If buffering is disabled:

~~~nginx
location /api/upload/ {
    client_body_timeout 120s;
    proxy_request_buffering off;
    proxy_http_version 1.1;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Nginx can forward the body to the upstream as it receives data from the client. However, `client_body_timeout` still applies to reading the body from **client → Nginx**; `proxy_send_timeout` applies to writing the request along **Nginx → upstream**.

When streaming the request body, the backend may have to hold the connection longer because the client's upload speed directly affects body reception progress. When buffering is enabled, Nginx can absorb the upload speed first and then send rapidly to the backend, at the cost of buffers/temporary files.

## 5. `send_timeout`: limiting the wait interval when sending a response to the client

### 5.1. What is Nginx waiting for?

After the backend returns a response, Nginx needs to write the headers and body back to the client. If the client reads too slowly or stops reading, preventing Nginx from continuing to write data, the connection can remain occupied for a long time.

Directive:

~~~nginx
send_timeout 30s;
~~~

The default value is **60 seconds**. By Nginx's definition, the timeout is set **between two successive write operations**, not as the maximum time to transmit the entire response. If the client does not receive any data within this timeout interval, Nginx closes the connection.

### 5.2. Slow client vs. non-reading client

Suppose `send_timeout 30s`:

| Client behavior | Possible outcome |
| --- | --- |
| Reads steadily at 100 KiB per second | May not time out because write progress continues |
| Pauses reading for longer than 30 seconds and the socket send buffer becomes full | Nginx may be unable to write further and closes the connection |
| Downloads a large file over 5 minutes while continuously reading | Does not automatically time out solely because total time is 5 minutes |
| Closes the tab/aborts the connection | Nginx may record that the client closed the connection, such as logging 499 in some situations |

Nginx observes the ability to **write data to the connection**; it cannot directly prove that the application on the user's device has processed or rendered every byte. TCP socket buffers and flow control can allow several writes to succeed even when the client has not finished reading data at the application layer.

### 5.3. `send_timeout` is not a backend timeout

`send_timeout` applies to the **Nginx → client** direction. If the backend takes 90 seconds to return response headers, the issue involves an upstream wait timeout such as `proxy_read_timeout`, not `send_timeout`.

~~~nginx
location /downloads/ {
    proxy_read_timeout 120s;
    send_timeout 45s;
    proxy_pass http://127.0.0.1:9000;
}
~~~

Here:

- `proxy_read_timeout 120s` allows a longer wait interval between successive Nginx reads from the backend.
- `send_timeout 45s` limits the interval without write progress when sending the response to the client.

If the backend sends data steadily but the client cannot read it, `send_timeout` may close the connection. If the client reads properly but the backend is silent for too long, `proxy_read_timeout` may trigger.

### 5.4. Why do large downloads not need a very long total timeout?

A 4 GiB file may take many minutes to download. If the client keeps receiving data steadily, `send_timeout 30s` does not mean Nginx will close after 30 seconds. It only limits the interval without write progress according to the directive's mechanism.

Do not set `send_timeout` to several hours just because files are large. Check:

- Is the client reading data regularly?
- Is the backend sending data steadily or stalling between segments?
- Is response buffering enabled or disabled?
- Is buffer and temporary file capacity sufficient?
- Are there other timeouts at the CDN/load balancer/client?

## 6. Comparing the three directives with upstream timeouts

A reverse proxy request has multiple timeouts on both sides:

| Directive | Transmission direction | What is Nginx waiting for? | Behavior when threshold is exceeded |
| --- | --- | --- | --- |
| `client_header_timeout` | Client → Nginx | Receiving complete request headers | Request usually ends with 408 |
| `client_body_timeout` | Client → Nginx | Interval between two body reads | Request usually ends with 408 |
| `proxy_connect_timeout` | Nginx → upstream | Establishing a connection to backend | Proxy fails; can often lead to 502 |
| `proxy_send_timeout` | Nginx → upstream | Interval between two request writes to backend | Proxy fails; check error log/status |
| `proxy_read_timeout` | Upstream → Nginx | Interval between two response reads from backend | Can often lead to 504 |
| `send_timeout` | Nginx → client | Interval between two response writes to client | Client connection is closed |

The three directives in this lesson are on the **client side**. The three `proxy_*_timeout` directives are on the **upstream side**.

### 6.1. Example: slow upload while the backend is fast

Suppose:

- The client takes 90 seconds to upload a file.
- Nginx has `proxy_request_buffering on`.
- The backend takes only 2 seconds to process after receiving the full body.

`client_body_timeout` determines how long a pause the client is allowed between body sends. After receiving the entire body, Nginx sends it to the backend; `proxy_send_timeout` can matter if the backend reads the request slowly. `proxy_read_timeout` applies while Nginx waits for the response from the backend.

You cannot use `proxy_read_timeout` to fix a client that pauses uploading the body for too long: that is the wrong transmission direction.

### 6.2. Example: fast backend while the client downloads very slowly

The backend returns a 1 GiB file quickly. Nginx can buffer the response and send it gradually to the client. `send_timeout` controls the interval without send progress to the client; `proxy_read_timeout` controls reading the response from the backend.

If response buffering is disabled, a slow client can create backpressure that prevents Nginx from reading from the upstream as fast as before. In that case, observe upstream timings, open connection counts, and Nginx resources together.

### 6.3. `ssl_handshake_timeout` and `keepalive_timeout` are also separate concerns

| Directive | Phase |
| --- | --- |
| `ssl_handshake_timeout` | Completing the TLS handshake when establishing a TLS connection |
| `client_header_timeout` | Receiving request headers after the connection has been established |
| `keepalive_timeout` | Time to keep an idle persistent HTTP connection open between requests |
| `client_body_timeout` | Receiving the request body |
| `send_timeout` | Sending the response to the client |

If the client has not completed the TLS handshake, processing of HTTP request headers has not even begun. Therefore, `client_header_timeout` does not replace the timeout for the TLS handshake.

## 7. Choosing timeouts by workload type

### 7.1. Typical JSON API

~~~nginx
server {
    listen 8080;
    server_name api.example.test;

    client_header_timeout 15s;
    client_body_timeout 30s;
    send_timeout 30s;

    location /api/ {
        proxy_connect_timeout 3s;
        proxy_send_timeout 15s;
        proxy_read_timeout 30s;
        proxy_pass http://api_pool;
    }
}
~~~

The values above are only a starting point for a lab. For mobile clients, high-latency networks, or large bodies, check legitimate user timeout rates before applying.

### 7.2. Large file uploads

~~~nginx
server {
    listen 8080;
    server_name upload.example.test;

    client_header_timeout 15s;
    client_body_timeout 180s;
    client_max_body_size 500m;

    location /upload/ {
        proxy_request_buffering on;
        proxy_connect_timeout 5s;
        proxy_send_timeout 120s;
        proxy_read_timeout 120s;
        proxy_pass http://upload_backend;
    }
}
~~~

Meaning:

- Headers still need to arrive quickly enough for Nginx to start processing the request.
- The body can be sent over a longer period; `client_body_timeout` allows longer pauses between reads.
- `client_max_body_size` is a size limit, independent of timeouts.
- `proxy_send_timeout` handles wait intervals while Nginx sends the received body to the backend.
- `proxy_read_timeout` handles wait intervals while the backend returns the result.

If the backend needs to receive each chunk immediately as the client uploads, you can consider `proxy_request_buffering off`; in that case, the backend is more directly affected by slow clients. Test the application's streaming capability and retry behavior before changing it.

### 7.3. Large downloads

~~~nginx
location /downloads/ {
    send_timeout 120s;
    proxy_read_timeout 60s;
    proxy_buffering on;
    proxy_pass http://file_backend;
}
~~~

`send_timeout` is set longer to tolerate write pauses that can happen with clients downloading large files or on unstable networks. The value must be based on user behavior and resource limits; it is not the maximum time a download is allowed to exist.

### 7.4. SSE and response streaming

~~~nginx
location /events/ {
    proxy_buffering off;
    proxy_cache off;
    proxy_read_timeout 90s;
    send_timeout 45s;
    proxy_pass http://event_backend;
}
~~~

The two timeouts have distinct roles:

- `proxy_read_timeout 90s`: the backend must send data/heartbeats before the upstream read wait interval exceeds the threshold.
- `send_timeout 45s`: Nginx must make progress writing data to the client; if the client does not read and the socket cannot accept more data, the connection may be closed.

SSE heartbeats help maintain read activity from the upstream if sent regularly and flushed properly. They do not guarantee the client can always read; a slow client can still hit `send_timeout`.

### 7.5. Do all routes need longer timeouts?

No. An upload route, an API route, and an SSE route behave differently. You should:

- Set reasonable general values at `server` or `http`.
- Override at `location` only when the workload has a clear need.
- Track p95/p99 and timeout errors by route.
- Avoid raising all timeouts just to silence alerts; waiting longer can increase the number of held connections and resources when the backend or client is genuinely hung.

## 8. Inheritance rules and configuration scope

Directives can be placed in different contexts:

| Directive | Supported contexts |
| --- | --- |
| `client_header_timeout` | `http`, `server` |
| `client_body_timeout` | `http`, `server`, `location` |
| `send_timeout` | `http`, `server`, `location` |

A value set in a more specific context applies to that scope; if not declared at a lower level, the setting is inherited from the parent level according to Nginx's rules.

~~~nginx
http {
    client_body_timeout 45s;
    send_timeout 30s;

    server {
        listen 8080;
        server_name app.example.test;

        client_header_timeout 15s;

        location /upload/ {
            client_body_timeout 180s;
            proxy_pass http://upload_backend;
        }

        location /api/ {
            proxy_pass http://api_backend;
        }
    }
}
~~~

In this configuration:

- The entire server uses `client_header_timeout 15s`.
- `/upload/` has `client_body_timeout 180s`.
- `/api/` inherits `client_body_timeout 45s` from `http`.
- Locations inherit `send_timeout 30s` unless they declare their own value.

Do not place `client_header_timeout` inside `location`, because that context is not supported by the directive. If you need different policies per hostname, place them in each `server`; if you need different policies per route, consider header/route design and limits that support the `location` context.

## 9. Other limits that are not timeouts

Timeouts only govern **wait intervals or progress**, and do not replace other limiting mechanisms.

| Goal | Related directive/mechanism |
| --- | --- |
| Limit request body size | `client_max_body_size` |
| Limit body buffer size in RAM | `client_body_buffer_size` |
| Temporary directory for storing bodies | `client_body_temp_path` |
| Limit header buffers | `client_header_buffer_size`, `large_client_header_buffers` |
| Limit request rate/count | `limit_req` |
| Limit concurrent connections | `limit_conn` |
| Timeout connecting to backend | `proxy_connect_timeout` |
| Timeout writing request to backend | `proxy_send_timeout` |
| Timeout reading response from backend | `proxy_read_timeout` |
| Keep idle HTTP connections open | `keepalive_timeout` |

A client sending a 1 GiB body steadily over several hours may not violate `client_body_timeout` if there is no overly long pause, yet can still violate `client_max_body_size` or business limits. Conversely, a 1 KiB body can time out if the client stops sending mid-transfer.

## 10. Diagnosing timeouts using access logs and error logs

### 10.1. Useful log variables

In the `http` context, you can declare:

~~~nginx
log_format timeout_trace
    'request="$request" status=$status '
    'request_time=$request_time request_length=$request_length '
    'bytes_sent=$bytes_sent body_bytes_sent=$body_bytes_sent '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect="$upstream_connect_time" '
    'upstream_header="$upstream_header_time" '
    'upstream_response="$upstream_response_time"';
~~~

Then inside `server`:

~~~nginx
access_log /var/log/nginx/timeout-access.log timeout_trace;
error_log /var/log/nginx/timeout-error.log warn;
~~~

| Variable | Usage |
| --- | --- |
| `$status` | Final HTTP status recorded for the request |
| `$request_time` | Time from when Nginx reads the first byte of the request until logging after processing the request |
| `$request_length` | Total length of request line, headers, and body as recorded by Nginx |
| `$bytes_sent` | Total bytes Nginx sent to the client |
| `$body_bytes_sent` | Response body bytes sent to the client |
| `$upstream_addr` | Backend address contacted |
| `$upstream_status` | HTTP status from upstream |
| `$upstream_connect_time` | Time to connect to upstream |
| `$upstream_header_time` | Time to receive upstream response headers |
| `$upstream_response_time` | Time to receive upstream response |

`$request_time` encompasses multiple phases. A large value alone does not tell whether the client uploaded slowly, the backend was slow, or the client downloaded slowly. Cross-reference upstream timings, the error log, and timestamps observed on each side.

### 10.2. Common messages

The messages below are examples of errors you may encounter:

~~~text
client timed out (110: Connection timed out) while reading client request headers
client timed out (110: Connection timed out) while reading client request body
client timed out (110: Connection timed out) while sending response to client
upstream timed out (110: Connection timed out) while reading response header from upstream
~~~

Read the `while ...` part to identify the phase:

- `reading client request headers`: check `client_header_timeout`.
- `reading client request body`: check `client_body_timeout`.
- `sending response to client`: check `send_timeout`.
- `reading response header from upstream`: check `proxy_read_timeout`.

Actual messages may vary by version, operating system, and situation. Always check against the effective directives and the corresponding request.

### 10.3. Why do clients see different results?

| Timeout | Common symptom |
| --- | --- |
| Client-side header/body | Nginx can return 408 if it is still able to send an error response |
| Client-side response sending | Connection is closed; client may see an incomplete response or connection error |
| Reading upstream | Can often lead to 504 Gateway Timeout |
| Connecting to upstream | Can often lead to 502 Bad Gateway |

Do not assign a single HTTP status to all timeouts. In particular, `send_timeout` happens while Nginx is writing the response; sending a new HTTP status may no longer be possible.

## 11. Hands-on testing of each timeout

### 11.1. Testing slow headers in a lab

Suppose a test Nginx listens on port `8088`, configured as:

~~~nginx
server {
    listen 8088;
    server_name lab.example.test;
    client_header_timeout 5s;

    location / {
        return 200 "ok\n";
    }
}
~~~

In a lab terminal, open a TCP connection and send an incomplete header:

~~~bash
nc 127.0.0.1 8088
~~~

After connecting, type it piece by piece:

~~~http
GET / HTTP/1.1
Host: lab.example.test
X-Debug:
~~~

Do not finish the header with a blank line; wait longer than 5 seconds and observe the response/error log. The expected result is that Nginx terminates the request because it did not receive complete headers. Interactive behavior of `nc` depends on the OS; this is a lab test—do not run it against a service serving users.

### 11.2. Testing body timeout

Suppose there is a lab backend at `127.0.0.1:9000` with an `/upload/` endpoint that reads the entire request body before returning a response. Nginx needs to be configured to forward requests to that backend:

~~~nginx
# upstream declared in the http context.
upstream upload_test_backend {
    server 127.0.0.1:9000;
}

server {
    listen 8088;
    server_name lab.example.test;

    location /upload/ {
        client_body_timeout 5s;
        client_max_body_size 20m;
        proxy_request_buffering on;
        proxy_pass http://upload_test_backend;
    }
}
~~~

In practice, to test a body timeout, you need a client that sends part of the body and then **pauses for longer than 5 seconds** before continuing. A slow but steady upload will not necessarily time out.

~~~bash
curl -v --limit-rate 4k \
  --data-binary @sample.bin \
  http://127.0.0.1:8088/upload/
~~~

This command is useful for observing a slow upload that still makes progress; it is **not guaranteed** to trigger `client_body_timeout` because `curl` can still send steadily. To test a pause interval, use a test client capable of sending the body in parts and sleeping between parts, or a network simulation tool in an isolated environment.

### 11.3. Testing send timeout

To observe `send_timeout`, the backend must return a sufficiently large response and the client must stop reading long enough for Nginx's write socket to stop making progress.

~~~nginx
location /large-response/ {
    send_timeout 5s;
    proxy_pass http://large_file_backend;
}
~~~

In the lab:

1. Use a backend that returns a file larger than typical buffers/socket capacity.
2. Open a client connection and send a GET request.
3. Pause reading the response for longer than 5 seconds.
4. Observe the Nginx error log and the connection being closed.

Simply limiting speed with `curl --limit-rate` may not trigger the timeout: if the client still reads steadily and Nginx can still write chunks, the timeout may not occur. You need to simulate **no write progress**, not just a low average speed.

### 11.4. Checking the running configuration

~~~bash
nginx -V 2>&1
sudo nginx -t
sudo nginx -T
~~~

- `nginx -V` shows the version and build flags.
- `nginx -t` checks syntax and certain file conditions.
- `nginx -T` prints the included configuration to verify timeouts in `http`, `server`, and `location`.

If Nginx runs in a container or uses a custom prefix/config, check the exact binary and configuration file of that process. Output from `nginx -T` may contain internal addresses and secrets; protect it before sharing. Do not reload production just to run a lab exercise.

## 12. Common configuration mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Increasing `client_header_timeout` to fix oversized headers | Does not properly address buffer/size error | Check `client_header_buffer_size` and `large_client_header_buffers` |
| Increasing `client_body_timeout` to allow larger files | May wait longer without changing the body size limit | Use an appropriate `client_max_body_size` and check capacity |
| Using `send_timeout` to fix slow backend responses | Does not affect the upstream wait interval | Check `proxy_read_timeout` and the backend |
| Using `proxy_read_timeout` to fix slow client uploads | Wrong transmission direction | Check `client_body_timeout` |
| Setting overly long timeouts for all routes | Hung connections hold resources for a long time | Configure per workload, measure, and limit concurrency |
| Setting overly short timeouts for mobile networks | Legitimate users frequently hit 408/dropped connections | Measure actual timing distributions, adjust per route/client |
| Thinking timeouts are total request limits | Steadily transferring requests can still exceed the timeout value | Distinguish idle/gap timeouts from business deadlines |
| Thinking `curl --limit-rate` will definitely trigger a timeout | Client may still make steady progress | Simulate actual read/write pauses |
| Not checking timeouts at upstream/CDN proxies in front | Connections get closed at another layer | Cross-check the entire chain client → CDN → Nginx → upstream |

## 13. Practice exercises and solutions

### Exercise 1 — Identify the right directive

A client connects to Nginx and exhibits:

1. An incomplete request header sent over 20 seconds.
2. An upload body with data chunks spaced 40 seconds apart.
3. Receiving a response file but stopping reading for a long time.

Suppose:

~~~nginx
client_header_timeout 15s;
client_body_timeout 30s;
send_timeout 20s;
~~~

**Answer:**

- (1) May be terminated because headers were not completed within 15 seconds.
- (2) May time out because the interval between body reads exceeded 30 seconds.
- (3) May have the connection closed when Nginx cannot write the response within 20 seconds.

### Exercise 2 — Does a 15-minute upload violate a 60-second timeout?

A client uploads a large file over 15 minutes. Every 3 seconds, new data is read by Nginx. `client_body_timeout` is the default 60 seconds.

**Answer:** It does not automatically violate it just because the total time is 15 minutes. The directive controls the interval between body reads; if progress stays steady within the threshold, the request can continue as long as it does not hit another limit.

### Exercise 3 — Slow backend or slow client?

Nginx returns an error after the client has finished sending the request body. The error log records `upstream timed out while reading response header from upstream`.

**Answer:** The phase being waited on is backend → Nginx, so check `proxy_read_timeout`, backend processing time, the database, and dependencies. `client_body_timeout` is not the relevant directive because the body has already been sent.

### Exercise 4 — Large file download

A 3 GiB file takes 12 minutes for the client to finish downloading, with data still transmitted steadily every second. `send_timeout` is set to 30 seconds.

**Question:** Will Nginx close the connection after 30 seconds?

**Answer:** Not simply because the total download time is 12 minutes. If writes to the client continue making progress within the timeout interval, the connection can continue. `send_timeout` is not a total download deadline.

### Exercise 5 — Distinguish two timeouts both containing "send"

~~~nginx
location /api/ {
    proxy_send_timeout 10s;
    send_timeout 30s;
    proxy_pass http://api_backend;
}
~~~

**Answer:** `proxy_send_timeout` controls the interval between request writes from Nginx to the upstream; `send_timeout` controls the interval between response writes from Nginx to the client. Both contain the word "send", but they apply to opposite ends of the connection.

### Exercise 6 — Disconnected SSE

The backend sends a heartbeat every 20 seconds; Nginx is configured as:

~~~nginx
location /events/ {
    proxy_buffering off;
    proxy_cache off;
    proxy_read_timeout 15s;
    send_timeout 45s;
    proxy_pass http://event_backend;
}
~~~

**Answer:** Heartbeats spaced 20 seconds apart can arrive later than `proxy_read_timeout 15s`, causing Nginx to close the connection because the upstream had no data in time. `send_timeout 45s` is a client-side timeout and does not fix the upstream wait interval. Adjust `proxy_read_timeout` or the heartbeat interval, and check intermediate proxies.

## 14. Operational principles

When choosing timeouts, trace **the exact side that is waiting**:

1. Nginx has not received complete request headers? Check `client_header_timeout`.
2. Client stopped sending the request body? Check `client_body_timeout`.
3. Nginx cannot write the response to the client? Check `send_timeout`.
4. Nginx cannot connect to the backend? Check `proxy_connect_timeout`.
5. Nginx is slow writing the request to the backend? Check `proxy_send_timeout`.
6. Backend is not sending the response in time? Check `proxy_read_timeout`.

Then distinguish **stalled wait intervals** from size limits, rate limits, connection counts, and business deadlines. Choose values per workload, verify the effective configuration, and observe per-route logs before making broad changes.

`client_header_timeout`, `client_body_timeout`, and `send_timeout` control three distinct segments of the HTTP path. When placed properly, they help Nginx free hung connections while still allowing legitimate clients to send large uploads or receive long responses as long as data continues progressing within the allowed interval.
