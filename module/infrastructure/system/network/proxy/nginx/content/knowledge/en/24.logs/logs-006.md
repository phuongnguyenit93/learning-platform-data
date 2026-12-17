# Logging Upstream Address, Upstream Status, and Retry Attempts

## 1. Why Should We Log the Journey Through Upstreams?

When Nginx acts as a reverse proxy, a client request may be forwarded to one or more backends. The first backend might be unreachable, time out, or return a status for which policy permits retries. Nginx can forward the request to another server in the same upstream group before returning the final response to the client.

If the access log only records `$status`, operators only see the final result such as 200, 502, or 504. That data fails to answer:

- Which backend did Nginx select?
- How many backends did the request try?
- Which backend returned 503 before a subsequent attempt succeeded?
- Was time spent connecting, receiving response headers, or transferring the full response?
- Did the client receive 200 after a retry, or did the first backend succeed?
- Was there an internal redirect to a different upstream group during processing?

Nginx provides `$upstream_*` variables to record the address, status, timing, and data volume of each upstream interaction. Placed alongside `$status`, `$request_time`, request ID, and route info, the access log becomes evidence for distinguishing backend errors, connection errors, and retry behavior.

This lesson belongs to the **Logs** chapter of the `NETWORK_PROXY_NGINX` module. The module practices configuring Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS, while extending to caching, WebSockets, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of backends.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish client response `$status` from backend `$upstream_status`.
2. Log `$upstream_addr`, `$upstream_status`, and upstream timing variables.
3. Read delimiters between multiple attempts in the same upstream group and across groups.
4. Configure `proxy_next_upstream`, retry attempt limits, and retry timeout limits.
5. Understand when requests are retried and when Nginx cannot retry.
6. Recognize the risks of retrying non-idempotent requests.
7. Design structured `log_format` configurations to query and correlate attempts.
8. Diagnose 502, 503, 504, and upstream latency from access logs and error logs.

## 2. Upstream Variables to Log

The variables below belong to the HTTP upstream module. They can be used in `log_format` to record processing state after the request completes.

| Variable | Content | Usage |
|---|---|---|
| `$upstream_addr` | IP:port or Unix socket of the contacted upstream | Identify which backend received the attempt |
| `$upstream_status` | HTTP status received from upstream for each interaction | Detect backends returning 5xx or failed attempts |
| `$upstream_connect_time` | Time to establish a connection to upstream; with TLS includes handshake | Detect slow connects or connection errors |
| `$upstream_header_time` | Time to receive response headers from upstream | Assess how quickly the backend begins responding |
| `$upstream_response_time` | Time to receive the response from upstream | Assess upstream processing and response transfer |
| `$upstream_bytes_sent` | Bytes Nginx sent to upstream | Analyze request body/headers sent |
| `$upstream_bytes_received` | Bytes Nginx received from upstream | Analyze data volume returned by backend |
| `$upstream_response_length` | Length of response received from upstream | Cross-check backend response size |
| `$upstream_queue_time` | Time request waited in upstream queue if queueing is used | Investigate waiting for upstream connection slots |
| `$upstream_cache_status` | Proxy cache access status | Distinguish cache HIT/MISS/BYPASS from backend calls |

Not all variables exist in every Nginx version. Check documentation for your running version before adding new variables to log formats. Variables such as `$upstream_queue_time` are only useful when your architecture and version support the corresponding queue mechanism.

### 2.1. Distinguishing Client Status and Upstream Status

`$status` is the final status Nginx returns to the client. `$upstream_status` records statuses from upstream interactions. The two values can differ.

For example, Nginx tries backend A, receives 503, then tries backend B and receives 200:

```text
$status          = 200
$upstream_status = "503, 200"
$upstream_addr   = "10.0.0.11:8080, 10.0.0.12:8080"
```

The client receives 200, yet the log reveals the first backend failed. If only `$status` were logged, backend A's outage would be masked by the successful retry.

Another example is when Nginx cannot pick a server or receives no valid response from upstream. `$status` may be 502; `$upstream_status` may also record 502 when no server could be chosen. When reading statuses, always cross-reference `$upstream_addr`, upstream timings, and the error log.

### 2.2. Reading Timing Variables

- `$upstream_connect_time`: time to establish the connection to upstream. If the upstream uses TLS, this includes the TLS handshake time.
- `$upstream_header_time`: time until Nginx receives response headers.
- `$upstream_response_time`: time until Nginx finishes receiving the response from upstream.
- `$request_time`: total request processing time from when Nginx receives the first byte from the client until writing the access log after finishing sending the response to the client.

Upstream timing variables can contain multiple values if there were multiple attempts. Do not sum or average values mechanically before understanding attempt order and delimiters. `$request_time` also includes client communication and other processing steps, so it does not necessarily equal the sum of `$upstream_response_time`.

Example:

```text
request_time           = 0.084
upstream_connect_time  = "0.001, 0.002"
upstream_header_time   = "0.006, 0.011"
upstream_response_time = "0.006, 0.027"
```

We can see the request had two upstream interactions. The second took longer; the difference between `$request_time` and upstream variables may come from Nginx processing, a slow client, buffering, or other steps. This is investigative data, not an exact standalone measurement for each component.

### 2.3. Empty Values, Hyphens, and Failing to Select a Server

When a variable has no value for a request, the access log may show `-`. For instance, a request rejected before reaching a proxy location may lack an upstream address or upstream time.

If no server can be selected, `$upstream_addr` holds the upstream group name and `$upstream_status` holds status 502. This differs from a specific server receiving the request and returning HTTP 502.

Do not conclude that every 502 in `$upstream_status` was returned by the backend application. Cross-reference the address, error log, and timing variables to identify the source.

## 3. Delimiters When Multiple Attempts Occur

One request can communicate with multiple upstream servers. Nginx represents attempts inside upstream variables as delimited strings.

### 3.1. Commas: Multiple Attempts Within the Same Upstream Group

Example:

```text
$upstream_addr   = "10.0.0.11:8080, 10.0.0.12:8080"
$upstream_status = "503, 200"
```

Commas separate interactions with servers within the same upstream group. Values at matching positions across variables correspond to the same attempt:

| Attempt | `$upstream_addr` | `$upstream_status` |
|---|---|---|
| 1 | `10.0.0.11:8080` | `503` |
| 2 | `10.0.0.12:8080` | `200` |

Upstream timing and byte variables use the same separation scheme. Keep the entire string intact when exporting logs; do not take only the last value if you want to investigate retries.

### 3.2. Colons: Switching to Another Upstream Group

If processing involves an internal redirect to a location using a different upstream group, Nginx separates groups with a colon. Internal redirects can be triggered by `error_page` or an `X-Accel-Redirect` response header.

Illustrative example:

```text
$upstream_addr =
"10.0.0.11:8080, 10.0.0.12:8080 : 10.0.1.21:9000"

$upstream_status =
"503, 200 : 200"
```

The first two addresses belong to one upstream group; the address after `:` belongs to another group. Commas and colons have different meanings:

- Comma: multiple interactions within the same group.
- Colon: different upstream groups within a single request that underwent internal redirect.

Do not split strings solely on commas and assume every value belongs to the same group. For automated analysis, log parsers must preserve group boundaries and attempt order.

### 3.3. Aligning Variables Positionally

Example log record:

```text
upstream_addr="10.0.0.11:8080, 10.0.0.12:8080"
upstream_status="502, 200"
upstream_connect_time="0.001, 0.002"
upstream_header_time="-, 0.014"
upstream_response_time="0.001, 0.026"
```

Can be read by columns:

| Attempt | Server | Status | Connect | Header | Response |
|---|---|---:|---:|---:|---:|
| 1 | `10.0.0.11:8080` | 502 | 1 ms | No value | 1 ms |
| 2 | `10.0.0.12:8080` | 200 | 2 ms | 14 ms | 26 ms |

This illustrates how to read the strings. A `-` indicates no corresponding measurement for that attempt; do not infer a timing value of 0.

## 4. Structured Upstream Logging

`log_format` is declared in the `http` context. `access_log` can be placed in `http`, `server`, or `location`.

### 4.1. Key-Value Format for Quick Reading

A readable format when tailing logs:

```nginx
http {
    log_format upstream_diag
        '$time_iso8601 '
        'request_id=$request_id '
        'client=$remote_addr '
        'method=$request_method uri=$uri '
        'status=$status request_time=$request_time '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'upstream_connect_time="$upstream_connect_time" '
        'upstream_header_time="$upstream_header_time" '
        'upstream_response_time="$upstream_response_time"';

    access_log /var/log/nginx/upstream-access.log upstream_diag;
}
```

This format lets you quickly see the final request status, attempted servers, and per-attempt timings. Wrap upstream variables in quotes because a variable may contain multiple values with delimiters.

### 4.2. JSON Format for Log Collectors

When shipping logs to a centralized analytics system, JSON is usually easier to parse:

```nginx
http {
    log_format upstream_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"client":"$remote_addr",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":"$status",'
          '"request_time":"$request_time",'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_connect_time":"$upstream_connect_time",'
          '"upstream_header_time":"$upstream_header_time",'
          '"upstream_response_time":"$upstream_response_time",'
          '"upstream_bytes_sent":"$upstream_bytes_sent",'
          '"upstream_bytes_received":"$upstream_bytes_received"'
        '}';

    access_log /var/log/nginx/upstream.json upstream_json;
}
```

`escape=json` escapes necessary characters inside variable values so records do not break JSON syntax. Upstream variables with multiple attempts remain strings containing commas or colons; JSON does not automatically convert them into arrays. If each attempt must be analyzed individually, the downstream parser must split strings per Nginx rules while preserving groups.

Do not use `escape=none` for data that may contain double quotes, backslashes, or control characters. An invalid JSON line can cause collectors to drop records or misparse fields.

### 4.3. Logging Cache Status and Bytes

You can extend the format to tell whether a request actually reached a backend or was served from cache:

```nginx
log_format upstream_full
    '$time_iso8601 status=$status '
    'cache=$upstream_cache_status '
    'addr="$upstream_addr" status_up="$upstream_status" '
    'connect="$upstream_connect_time" '
    'header="$upstream_header_time" '
    'response="$upstream_response_time" '
    'sent="$upstream_bytes_sent" received="$upstream_bytes_received" '
    'response_length="$upstream_response_length"';

access_log /var/log/nginx/upstream-full.log upstream_full;
```

When cache returns `HIT`, the request may not communicate with an upstream during that handling. Therefore, `$upstream_cache_status` must be read alongside upstream variables; do not assume every request has a backend address.

### 4.4. Request ID for Log Correlation

If Nginx generates or receives a trusted request ID, log that ID at the edge and forward it to the backend:

```nginx
map $http_x_request_id $edge_request_id {
    ""      $request_id;
    default $http_x_request_id;
}

server {
    location / {
        proxy_set_header X-Request-ID $edge_request_id;
        proxy_pass http://app_backend;
    }
}
```

This example uses `map` to keep a request ID sent by a trusted upstream if present, or fall back to `$request_id` generated by Nginx. In public-facing systems, do not automatically trust an arbitrary client-sent ID; always generate an ID at the edge or only accept the header after an upstream proxy validates and overwrites it.

Logging the same ID in Nginx access logs and application logs lets you trace the same request across tiers. Ensure the backend does not alter the ID across retries if the goal is tracking one logical request.

## 5. How Does Retry Work?

Nginx can forward a request to the next server in an upstream group when the current interaction hits an allowed condition. The main directive for HTTP proxies is `proxy_next_upstream`.

Default:

```nginx
proxy_next_upstream error timeout;
```

Common conditions:

- `error`: error establishing connection, passing request to server, or reading response header.
- `timeout`: timeout establishing connection, passing request, or reading response header.
- `invalid_header`: upstream returned an empty or invalid response header.
- `http_500`, `http_502`, `http_503`, `http_504`, `http_429`: retry these statuses only when explicitly listed in the directive.
- `off`: disables passing requests to the next upstream.

HTTP 403 and 404 are not considered failed interactions for marking a server unhealthy. Do not add statuses to the retry list if those errors represent normal business outcomes.

Example retrying when the backend returns 502, 503, or 504:

```nginx
location /api/ {
    proxy_pass http://api_backend;

    proxy_next_upstream error timeout
                        http_502 http_503 http_504;
    proxy_next_upstream_tries 2;
    proxy_next_upstream_timeout 5s;
}
```

`proxy_next_upstream_tries` limits the number of possible attempts to pass a request to another upstream; `0` disables this limit. `proxy_next_upstream_timeout` limits the time allowed for retries; `0` disables this time limit. Set finite limits so requests do not hold resources indefinitely.

### 5.1. Retries Only Occur Before Response Data Is Sent to the Client

Nginx can only pass a request to another server if nothing has been sent to the client yet. Once the upstream starts sending a response body and Nginx has already forwarded part of the body to the client, a mid-stream failure cannot be fixed by retrying the entire request against another backend.

Therefore, retry logs typically describe failures during connect, request send, or reading response headers. Once response transmission to the client begins, behavior differs from pre-header failures.

### 5.2. Do Not Automatically Retry Every POST Request

Non-idempotent methods such as `POST`, `LOCK`, and `PATCH` are normally not retried after the request has been sent to an upstream. This avoids executing a write operation multiple times when Nginx cannot know how far the backend processed it.

The `non_idempotent` parameter allows retrying such requests:

```nginx
proxy_next_upstream error timeout http_502 http_503 non_idempotent;
```

Only enable it when the application has proper idempotency mechanisms, such as an idempotency key stored and checked at the backend. If the backend already created an order or charged a payment before the connection dropped prior to Nginx receiving the response, a retry could perform the same action a second time.

Retry is a connection-recovery mechanism, not an exactly-once execution guarantee. Business logic must handle the possibility of duplicate request delivery.

### 5.3. proxy_next_upstream and max_fails/fail_timeout

These two configuration groups play related but distinct roles:

- `proxy_next_upstream` determines under which conditions the current request may try the next server.
- `max_fails` and `fail_timeout` on an upstream `server` declaration mark a peer temporarily unavailable after a number of failed interactions within a time window.

Example:

```nginx
upstream api_backend {
    server 10.0.0.11:8080 max_fails=2 fail_timeout=10s;
    server 10.0.0.12:8080 max_fails=2 fail_timeout=10s;
}
```

`max_fails=2 fail_timeout=10s` does not mean each request is retried twice. It tracks peer failures over a window; per-request retry count is controlled by `proxy_next_upstream_tries` and available servers in the group. If an upstream group has only a single server, `max_fails` and `fail_timeout` do not mark that server unavailable in the way a multi-server group does.

## 6. Reading Logs to Distinguish Scenarios

### 6.1. First Backend Fails, Retry Succeeds

Example:

```text
status=200
upstream_addr="10.0.0.11:8080, 10.0.0.12:8080"
upstream_status="503, 200"
upstream_response_time="0.003, 0.024"
```

The client receives 200. The first backend returned 503, and the second backend returned 200. Check logs and metrics of `10.0.0.11:8080`; if this repeats, Nginx may be masking a peer failure via retries.

### 6.2. Connect Timeout

Example:

```text
status=504
upstream_addr="10.0.0.11:8080, 10.0.0.12:8080"
upstream_status="504, 504"
upstream_connect_time="1.000, 1.000"
upstream_header_time="-, -"
upstream_response_time="1.000, 1.000"
```

Multiple attempts failed to complete connection or timed out early. Check `proxy_connect_timeout`, network routes, firewalls, listen sockets, and backend health. `-` in header time shows no response header was received for either attempt.

### 6.3. Fast Connect but Slow Backend Response

Example:

```text
upstream_connect_time="0.001"
upstream_header_time="2.500"
upstream_response_time="2.540"
request_time=2.545
```

Connection established rapidly, yet waiting for response headers took long. Investigate application queues, CPU, databases, and backend dependencies. Do not immediately raise `proxy_read_timeout` if the actual cause is slow or bottlenecked backend processing.

### 6.4. Fast Headers but Slow Response Body

Example:

```text
upstream_connect_time="0.001"
upstream_header_time="0.010"
upstream_response_time="8.000"
request_time=8.120
```

The backend returned headers quickly, yet response transfer dragged on. Check response size, body generation speed, buffering, Nginx read speed, and client speed. For streaming responses, total response time may be long by design.

### 6.5. Nginx Cannot Select an Upstream

If `$upstream_addr` contains the upstream group name instead of IP:port, and `$upstream_status` is 502, Nginx could not find an available peer. Check the upstream group, peer states, DNS/resolver, `server ... down` settings, peer count, and error log.

### 6.6. Final Status Differs from Backend Status

Some responses may be handled by Nginx via `error_page`, internal redirects, or edge logic. Thus, final `$status` does not necessarily match the last upstream interaction's status. Read `$status`, `$upstream_status`, `$upstream_addr`, and colons in the strings to detect group transitions.

## 7. Error Log Supplements the Access Log

The access log shows values recorded at the end of a request; the error log usually contains more specific causes at the moment an error occurs.

Example configuration:

```nginx
http {
    error_log /var/log/nginx/error.log warn;

    log_format upstream_diag
        '$time_iso8601 request_id=$request_id '
        'status=$status request_time=$request_time '
        'upstream_addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'connect="$upstream_connect_time" '
        'header="$upstream_header_time" '
        'response="$upstream_response_time"';

    access_log /var/log/nginx/access.log upstream_diag;
}
```

Common error log messages include:

- `connect() failed (111: Connection refused) while connecting to upstream`: an address was chosen, but the port is not accepting connections.
- `upstream timed out (110: Connection timed out) while connecting to upstream`: connection not established within timeout.
- `upstream timed out ... while reading response header from upstream`: connected, but response header did not arrive in time.
- `upstream prematurely closed connection`: backend closed the connection before Nginx received the full response.
- `no live upstreams`: no available peer to handle the request.

Message text and OS error codes vary by platform. Use `error_log` to identify the failure phase, then match it with the corresponding attempt in the access log.

Do not leave debug logging running continuously just to observe retries. Debug generates huge log volumes; enable it only temporarily within needed scope if the binary supports debugging.

## 8. Protecting Log Quality and Data

Upstream logs typically contain internal addresses, peer names, and topology info. This is sensitive operational data.

- Grant log read access only to teams investigating incidents.
- Enforce retention and rotation per policy.
- Do not log `Authorization`, cookies, access tokens, or request bodies in access logs.
- Never expose access logs to clients.
- Use `escape=json` when emitting JSON logs.
- Keep request IDs to link access logs with application logs.
- Consider address masking or shipping logs through centralized systems if required by security policies.

When logs record many retries, a single line can grow noticeably longer. Estimate storage from actual traffic, average attempts, and format size. Do not strip `$upstream_addr` or `$upstream_status` just to shorten lines if the goal is diagnosing upstream failures.

## 9. Complete Reference Configuration

The example below logs upstream attempts in JSON and retries connection errors, timeouts, and HTTP 502/503/504:

```nginx
http {
    upstream app_backend {
        server 10.0.0.11:8080 max_fails=2 fail_timeout=10s;
        server 10.0.0.12:8080 max_fails=2 fail_timeout=10s;
    }

    log_format upstream_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"client":"$remote_addr",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":"$status",'
          '"request_time":"$request_time",'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_connect_time":"$upstream_connect_time",'
          '"upstream_header_time":"$upstream_header_time",'
          '"upstream_response_time":"$upstream_response_time",'
          '"upstream_bytes_sent":"$upstream_bytes_sent",'
          '"upstream_bytes_received":"$upstream_bytes_received"'
        '}';

    access_log /var/log/nginx/upstream.json upstream_json;
    error_log /var/log/nginx/error.log warn;

    server {
        listen 80;
        server_name app.example.test;

        location / {
            proxy_pass http://app_backend;

            proxy_next_upstream error timeout
                                http_502 http_503 http_504;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 5s;

            proxy_connect_timeout 1s;
            proxy_send_timeout 10s;
            proxy_read_timeout 10s;

            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
        }
    }
}
```

Timeouts in the example are illustrative. Choose them based on normal latency, maximum backend processing time, and client requirements. Two attempts can increase total wait time; do not set timeouts longer than the deadline the client application can tolerate.

`proxy_next_upstream_tries 2` caps total attempts. Once a request has sent part of the response to the client, Nginx cannot retry to replace that response. Do not add `non_idempotent` unless the backend supports idempotency.

## 10. Lab: Observing a Retried Request

This lab creates two Node.js backends: backend A always returns 503; backend B returns 200. Nginx retries on 503 and logs both interactions in the access log. The commands below are practice instructions; they were not executed in a live environment while authoring the lesson.

### 10.1. Run Two Backends

Run Node.js backends on loopback:

```bash
node -e '
const http = require("http");

http.createServer((req, res) => {
  console.log("backend A received", req.url);
  res.writeHead(503, { "Content-Type": "text/plain" });
  res.end("backend A unavailable\n");
}).listen(19001, "127.0.0.1", () => {
  console.log("backend A on 127.0.0.1:19001");
});

http.createServer((req, res) => {
  console.log("backend B received", req.url);
  res.writeHead(200, { "Content-Type": "text/plain" });
  res.end("backend B ok\n");
}).listen(19002, "127.0.0.1", () => {
  console.log("backend B on 127.0.0.1:19002");
});
'
```

The backends return statuses and print each received request to the terminal. This lets you distinguish requests Nginx rejected from requests forwarded to the application.

### 10.2. Configure Nginx

Inside the `http` context, declare:

```nginx
http {
    upstream retry_lab {
        server 127.0.0.1:19001;
        server 127.0.0.1:19002;
    }

    log_format retry_lab
        '$time_iso8601 status=$status '
        'addr="$upstream_addr" '
        'upstream_status="$upstream_status" '
        'connect="$upstream_connect_time" '
        'header="$upstream_header_time" '
        'response="$upstream_response_time" '
        'request_time=$request_time';

    access_log /var/log/nginx/retry-lab.log retry_lab;

    server {
        listen 127.0.0.1:18080;
        server_name retry-lab.test;

        location / {
            proxy_pass http://retry_lab;
            proxy_next_upstream http_503;
            proxy_next_upstream_tries 2;
            proxy_next_upstream_timeout 3s;
        }
    }
}
```

If Nginx already has an `http` block, place these directives inside that block rather than nesting another `http` block. Ensure the worker user has write permission to the log file.

### 10.3. Validate and Send Requests

Validate configuration then reload:

```bash
sudo nginx -t
sudo nginx -s reload
```

Send a few requests:

```bash
for n in 1 2 3 4 5; do
    curl -i http://127.0.0.1:18080/retry-$n
done
```

Round-robin may select backend B directly for a request. When backend A is selected, Nginx receives 503 and tries the next server in the group per configured policy. Repeat requests to observe both direct-to-B and A-then-retry-B cases.

### 10.4. Read the Access Log

```bash
tail -n 20 /var/log/nginx/retry-lab.log
```

Look for a record like:

```text
status=200
addr="127.0.0.1:19001, 127.0.0.1:19002"
upstream_status="503, 200"
```

This shows Nginx received 503 from backend A, switched to backend B, and received 200. Check the Node.js terminal to confirm both backends received the request.

If you do not see two addresses on one line, that request may have been routed directly to backend B or the retry config was not loaded. Check `nginx -T`, the error log, and request ordering.

### 10.5. Try Disabling Retries

Temporarily change to:

```nginx
proxy_next_upstream off;
```

Validate, reload, and resend requests. When a request hits backend A, the client receives 503 and the log records only one upstream interaction for that request. Restore the retry policy after finishing the test.

### 10.6. Clean Up the Lab

Stop Node.js with `Ctrl+C`. Remove only the lab upstream group, server block, log format, and access log you added; run `nginx -t` and reload a valid configuration. Delete only the lab log you created once no configuration references it. Never delete production logs or configurations.

## 11. Self-Check Exercises

1. **Final status vs. upstream status:** What does `$status=200`, `$upstream_status="503, 200"` indicate?  
   **Answer:** The first backend returned 503, the next attempt returned 200, and the client ultimately received 200.

2. **Addresses:** What does `$upstream_addr` recording `"10.0.0.11:8080, 10.0.0.12:8080"` mean?  
   **Answer:** Nginx communicated with both addresses in the same upstream group in that order.

3. **Delimiters:** How do commas and colons in upstream variables differ?  
   **Answer:** Commas separate attempts within the same group; colons separate different upstream groups after an internal redirect.

4. **Connect time:** What can high `$upstream_connect_time` accompanied by high header time suggest?  
   **Answer:** Check connection establishment, TLS handshake, and the backend's ability to begin responding; inspect the error log to isolate the stage.

5. **Fast header, slow body:** What does low `$upstream_header_time` yet high `$upstream_response_time` indicate?  
   **Answer:** The backend returned headers early, yet transferring the full response took long.

6. **Retries:** Which conditions does `proxy_next_upstream` handle by default?  
   **Answer:** `error` and `timeout`.

7. **Status 503:** Does Nginx automatically retry HTTP 503 by default?  
   **Answer:** No. `http_503` must be added to `proxy_next_upstream`.

8. **POST:** Why should `non_idempotent` not be enabled casually?  
   **Answer:** The request may already have been executed by the backend before the connection failed; retrying can repeat a write operation.

9. **Mid-response retry:** Can Nginx retry if it has already sent part of the response body to the client?  
   **Answer:** No. Once response data has been sent to the client, Nginx cannot replace the response with another attempt.

10. **Request time:** Why does `$request_time` not necessarily equal `$upstream_response_time`?  
    **Answer:** `request_time` includes client time, Nginx processing, and other steps; `upstream_response_time` measures only receiving the response from upstream.

11. **No peers:** What does `$upstream_addr` containing a group name and `$upstream_status=502` suggest?  
    **Answer:** Nginx likely could not select an available peer; check the upstream group and error log.

12. **Cache:** Why should `$upstream_cache_status` be logged alongside upstream variables?  
    **Answer:** To know whether the request was served from cache or had to contact a backend.

## 12. Checklist and References

Before deploying upstream logging, check:

- [ ] `log_format` is declared in the `http` context.
- [ ] Access log records both `$status` and `$upstream_status`.
- [ ] `$upstream_addr` is present to identify tried backends.
- [ ] `$upstream_connect_time`, `$upstream_header_time`, and `$upstream_response_time` are present.
- [ ] Upstream strings preserve commas and colons intact.
- [ ] A request ID is present to link access logs with application logs.
- [ ] JSON logs use `escape=json` when JSON formatting is needed.
- [ ] No logging of tokens, cookies, `Authorization`, or sensitive request bodies.
- [ ] Default retries and statuses added to `proxy_next_upstream` are clearly understood.
- [ ] `proxy_next_upstream_tries` and `proxy_next_upstream_timeout` have sensible limits.
- [ ] `non_idempotent` is not enabled unless the backend guards against duplicate operations.
- [ ] Understood that retries cannot recover after response data starts sending to the client.
- [ ] Distinguished per-request retries from peer `max_fails`/`fail_timeout`.
- [ ] Error log has an appropriate verbosity level to pinpoint failure phases.
- [ ] Verified log file permissions, rotation, and retention.
- [ ] `nginx -t` succeeded before reload.
- [ ] Tested backend failure, successful retry, and all-backends-failing scenarios.

Official references:

- [Nginx — ngx_http_upstream_module](https://nginx.org/en/docs/http/ngx_http_upstream_module.html): `$upstream_addr`, `$upstream_status`, timing, byte, and cache variables.
- [Nginx — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_next_upstream`, `proxy_next_upstream_tries`, `proxy_next_upstream_timeout`, and proxy timeouts.
- [Nginx — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): `log_format`, `escape=json`, `access_log`, buffering, and conditional logging.
- [Nginx — Request processing](https://nginx.org/en/docs/http/request_processing.html): server and location selection process.
- [NGINX — Capturing 5xx Errors with a Debug Server](https://blog.nginx.org/blog/capturing-5xx-errors-debug-server): how to observe 5xx errors and failover behavior to the next upstream.

**Remember:** `$status` shows what the client received; `$upstream_status` and `$upstream_addr` show which backends Nginx contacted and each outcome. Commas separate attempts in the same group; colons separate groups after internal redirects. Combine timing variables, retry policy, and the error log to find the exact failing backend, while capping retries to avoid prolonging requests or duplicating business operations.
