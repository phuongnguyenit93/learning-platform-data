# Logging Request ID, Virtual Host, Method, URI, and Status Code

## 1. Why Does the Access Log Need Sufficient Context?

When a request arrives at Nginx and is forwarded to a backend, the access log provides evidence to answer fundamental operational questions:

- Which request reached the system and which Nginx instance processed it?
- Which virtual host did the request belong to?
- Which HTTP method and URI did the client call?
- Which status code did Nginx return?
- Was the request forwarded to an upstream, which backend handled it, and how long did it take?

If logs only record timestamp, IP, and status, engineers struggle to trace an error from the browser through the reverse proxy to the backend. If logs indiscriminately record the entire request, they may capture tokens, session IDs, or personal data inside query strings.

In the **NETWORK_PROXY_NGINX** module, configuring structured access logs helps track virtual hosts, investigate HTTP errors, correlate requests with upstreams, and link logs across multiple services. This lesson focuses on request ID, virtual host, method, URI, and status code, while extending to error logs, JSON formatting, log rotation, and data protection.

**Learning objectives:** after this lesson, learners can generate request IDs, log required fields with `log_format`, distinguish `$host` from `$server_name` and `$http_host`, distinguish `$request_uri` from `$uri`, pass request IDs to backends, filter logs by status, and trace a request across layers.

## 2. Access Log and Error Log

Nginx has two primary log types:

| Log type | What does it record? | When to use? |
| --- | --- | --- |
| Access log | One record per request, containing client, request line, status, bytes, and timing depending on format | Counting requests, filtering statuses, analyzing latency, correlating backends |
| Error log | Error events, warnings, and Nginx diagnostic info | Investigating config, upstream, TLS, permission, timeout, and resource errors |

The two log types complement each other. The access log shows how the request ended; the error log usually explains why Nginx could not process or forward the request as expected.

### 2.1. Basic Log Configuration

~~~nginx
http {
    access_log /var/log/nginx/access.log;
    error_log  /var/log/nginx/error.log warn;
}
~~~

`access_log` can be declared in `http`, `server`, `location`, and certain other contexts per Nginx documentation. `error_log` can also be placed in supported contexts to change the destination or log level.

If no custom `log_format` is declared, the access log uses Nginx's default `combined` format. In practice, define an explicit format so log collection systems can parse reliably.

### 2.2. Error Log Levels

Common levels, from verbose to severe:

| Level | General meaning |
| --- | --- |
| `debug` | Very detailed info for investigation; requires a build with debug support |
| `info` | Informational operational messages |
| `notice` | Notable events |
| `warn` | Warnings |
| `error` | Errors needing investigation |
| `crit` | Critical conditions |
| `alert` | Immediate action required |
| `emerg` | System may be unusable |

Example:

~~~nginx
error_log /var/log/nginx/error.log warn;
~~~

The `warn` level logs warnings and above. Lowering the level to `debug` in production can generate massive logs and affect performance; enable it only for specific investigations with a plan to turn it off.

## 3. Request ID in Nginx

### 3.1. The `$request_id` Variable

Nginx provides the `$request_id` variable, generating a request identifier from 16 random bytes represented in hexadecimal. This identifier helps locate the same request in Nginx access logs and backend logs.

Example configuration:

~~~nginx
http {
    log_format request_id_log
        '$time_iso8601 request_id=$request_id '
        'method=$request_method uri="$request_uri" status=$status';

    access_log /var/log/nginx/access.log request_id_log;
}
~~~

Each processed request receives its own request ID. When Nginx forwards the same request to an upstream, send that ID in a header:

~~~nginx
location / {
    proxy_set_header X-Request-ID $request_id;
    proxy_pass http://app_backend;
}
~~~

The backend can record `X-Request-ID` in application logs so engineers can find the corresponding request on both sides.

### 3.2. Do Not Confuse Request ID with Trace ID

A request ID typically identifies one request within a single hop or service. Distributed tracing tracks an operation across multiple services, where a trace contains multiple spans and each span has its own ID.

If the system already uses W3C Trace Context, continue propagating and logging `traceparent`/trace ID according to the tracing system's standard. Do not invent a custom trace ID format and call it a W3C trace ID.

Nginx's `$request_id` can serve as an internal correlation ID. If you need to preserve trace context from a client or gateway, define which proxies are trusted and let the tracing layer handle validating/propagating context.

### 3.3. Can Clients Send a Request ID?

An `X-Request-ID` header from a client is client-controlled data. If Nginx directly adopts that value as a trusted ID, clients can send duplicate values, overly long strings, or characters that pollute logs.

A safe default for labs is having Nginx generate `$request_id`, log it, and overwrite the header sent to the upstream with that generated ID. If preserving an ID issued by a trusted gateway is required, restrict sources via trusted proxy configuration and validate the format before use.

### 3.4. Returning Request ID to the Client

You can return the ID in a response header so users can include it when reporting errors:

~~~nginx
server {
    add_header X-Request-ID $request_id always;
}
~~~

The `always` parameter allows the header to appear on error responses such as 4xx/5xx as well. A request ID is not a secret and must not be used as a login token or proof of access rights.

Inheritance note: `add_header` in a parent context is only inherited when the child context does not declare its own `add_header`. If a location defines its own headers, check actual responses to ensure `X-Request-ID` is still returned.

## 4. Virtual Host: Distinguishing `$host`, `$server_name`, and `$http_host`

These three variables have distinct meanings:

| Variable | Meaning |
| --- | --- |
| `$host` | Host determined from the request line, `Host` header, or matching `server_name` in Nginx's precedence order |
| `$server_name` | Server name from the virtual host configuration handling the request |
| `$http_host` | Value of the `Host` header received from the client, which may include the port and reflects the original header data |

For example, a server block:

~~~nginx
server {
    listen 80;
    server_name app.example.test www.app.example.test;

    location / {
        return 200 "ok\n";
    }
}
~~~

If a client sends `Host: www.app.example.test:8080`, `$http_host` can retain the port, `$host` is the hostname chosen by Nginx, and `$server_name` reflects the configured server name selected.

### 4.1. Logging Host Fields

~~~nginx
log_format vhost_log
    'host=$host server_name=$server_name http_host="$http_host" '
    'request_id=$request_id status=$status';
~~~

Logging all three fields helps distinguish:

- Which hostname the client requested.
- Which virtual host Nginx chose to handle it.
- What the actual `Host` header sent by the client contained.

This is useful when investigating requests falling into the wrong default server, hostname aliases, unexpected ports, or anomalous `Host` headers.

### 4.2. Do Not Use the Host Header as an Authenticated Identity

The `Host` header is request input. It can be arbitrarily supplied by a client. Using `$host` for virtual host classification and routing is normal, but never use it as a substitute for user identity, access rights, or proof that a client is authenticated.

If a server block has multiple `server_name` entries, `$server_name` does not necessarily tell you the exact alias the client typed. Use `$host` or `$http_host` to record the host requested by the client.

## 5. HTTP Method and URI

### 5.1. The `$request_method` Variable

`$request_method` records the HTTP method such as `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, or `OPTIONS`.

Logging the method helps analyze request mix, detect routes receiving more write requests than expected, and isolate errors that occur only on one operation type.

### 5.2. `$request_uri` and `$uri`

| Variable | Meaning |
| --- | --- |
| `$request_uri` | Original URI sent by the client, including query string; does not change during request processing |
| `$uri` | Current normalized URI; can change during `rewrite` or internal redirect |
| `$args` | Current query string, which can change during processing |

Example client call:

~~~text
GET /products/42?lang=vi&utm_source=mail HTTP/1.1
~~~

Initial values may be:

- `$request_method`: `GET`
- `$request_uri`: `/products/42?lang=vi&utm_source=mail`
- `$uri`: `/products/42`
- `$args`: `lang=vi&utm_source=mail`

If a rewrite changes the URI to `/index.php`, `$uri` reflects the current URI after the rewrite while `$request_uri` keeps the original URI.

### 5.3. Which URI Should Be Logged?

- Use `$request_uri` when you need the exact path and query string sent by the client.
- Use `$uri` when you need the normalized/processed URI at the time of logging.
- Consider omitting query strings or filtering sensitive parameters if URIs contain tokens, emails, password reset codes, or personal data.

Do not unconditionally log `$request` or `$request_uri` if the application places secrets in query strings. Logs are typically retained longer and accessed by more people/systems than business data.

## 6. Logging Request ID, Virtual Host, Method, URI, and Status in One Format

### 6.1. Key-Value Format

A key-value format is easy to read directly and easy to search with `grep`:

~~~nginx
http {
    log_format request_context
        'time=$time_iso8601 '
        'request_id=$request_id '
        'remote=$remote_addr '
        'host=$host server_name=$server_name '
        'method=$request_method '
        'uri="$uri" request_uri="$request_uri" '
        'status=$status bytes=$body_bytes_sent '
        'request_time=$request_time';

    access_log /var/log/nginx/access-context.log request_context;
}
~~~

Each line answers which host the request belongs to, which method was used, which URI, and which status was returned. `$request_uri` is additionally logged to compare against the normalized URI.

### 6.2. JSON Format for Log Collectors

When shipping logs to Fluent Bit, Vector, Logstash, or observability platforms, JSON enables reliable per-field parsing:

~~~nginx
http {
    log_format access_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"remote_addr":"$remote_addr",'
          '"host":"$host",'
          '"server_name":"$server_name",'
          '"http_host":"$http_host",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"request_uri":"$request_uri",'
          '"status":$status,'
          '"body_bytes_sent":$body_bytes_sent,'
          '"request_time":$request_time,'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_response_time":"$upstream_response_time"'
        '}';

    access_log /var/log/nginx/access.json access_json;
}
~~~

`escape=json` instructs Nginx to escape special characters inside variables interpolated into JSON strings, such as double quotes, backslashes, and control characters. This feature is available since Nginx 1.11.8.

In the example, `status`, `body_bytes_sent`, and `request_time` are logged as numbers; fields that can contain `-` or multiple values such as upstream fields are placed in strings. This keeps JSON valid when a request does not hit an upstream.

### 6.3. Validating JSON Output

Take a log line and validate it with a JSON parser:

~~~bash
tail -n 1 /var/log/nginx/access.json | jq .
~~~

If `jq` reports an error, check commas, quotes, and variable escaping. Do not manually construct JSON from request data while omitting `escape=json`.

### 6.4. Note on Query Strings

The JSON example above logs `$request_uri`, which includes the query string. If queries contain access tokens, reset tokens, emails, or personal info, remove this field or log only `$uri` and allowlisted parameters. Do not rely on JSON-escaped logs to assume sensitive data is protected.

## 7. Forwarding Request ID Through a Reverse Proxy

### 7.1. Sending the ID to Upstream

A more complete configuration:

~~~nginx
upstream app_backend {
    server 10.0.0.11:8080;
    server 10.0.0.12:8080;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        proxy_pass http://app_backend;
    }
}
~~~

Nginx generates the ID at the edge, records it in the access log, and sends the same value to the backend. The backend application should log that ID in all logs related to processing the request.

### 7.2. Logging Upstream Alongside Request ID

Add upstream variables to the access log:

~~~nginx
log_format proxy_trace
    'request_id=$request_id '
    'host=$host method=$request_method uri="$uri" status=$status '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_connect_time="$upstream_connect_time" '
    'upstream_header_time="$upstream_header_time" '
    'upstream_response_time="$upstream_response_time"';
~~~

Declare this `log_format` inside the `http` context, then reference the format name in `access_log`.

Upstream variables can contain multiple values if Nginx tries multiple peers or performs multiple forwards. Keep them as strings when logging so parsers do not break.

`$request_time` measures the time from when Nginx reads the first byte of the request until it writes the access log after sending the response. `$upstream_response_time` measures the time to receive the response from upstream. Comparing the two helps identify whether a request is slow during client transfer, proxy, or backend; keep in mind their measurement scopes differ.

### 7.3. When Multiple Proxy Layers Exist

In a CDN → load balancer → Nginx → service architecture, designate a single place to generate the correlation ID and a consistent propagation policy. If every hop overwrites the ID, tracing a single request end-to-end becomes harder.

One option is having the trusted gateway generate the ID and Nginx only accept IDs from that trusted proxy network after format validation. Another option is having Nginx generate the ID at the edge and pass it to all upstreams. Never accept an arbitrary header from the Internet as an authoritative ID.

If distributed tracing is present, preserve `traceparent` per W3C Trace Context alongside the request ID. The two fields serve related but distinct purposes.

## 8. Reading HTTP Status Codes

The `$status` variable records the final status Nginx returns to the client. It can differ from `$upstream_status` if Nginx generates an error response, processes an internal redirect, or forwards responses across multiple upstream attempts.

| Status group | Examples | Investigation direction |
| --- | --- | --- |
| 2xx | 200, 201, 204 | Request succeeded; check latency and payload if needed |
| 3xx | 301, 302, 304 | Redirect, cache validation, or canonical URL |
| 4xx | 400, 401, 403, 404, 429 | Request/client, auth, access policy, route, or rate limit |
| 5xx | 500, 502, 503, 504 | Application, upstream, capacity, timeout, or gateway |

### 8.1. `$status` and `$upstream_status` Variables

- `$status` is the final response code the client receives from Nginx.
- `$upstream_status` is the status code received from the upstream server; there may be multiple codes if Nginx tried multiple upstreams.

Examples:

~~~text
request_id=ab12... status=502 upstream_status="502"
request_id=cd34... status=504 upstream_status="-"
request_id=ef56... status=200 upstream_status="200"
~~~

An `$upstream_status` of `-` can indicate the request did not receive a status from upstream, for instance Nginx generated an error before proxying or no upstream was called. Cross-reference the error log and upstream timing fields to conclude.

### 8.2. Status Alone Is Not Enough to Find the Root Cause

A 502 status can stem from connection refused, upstream closing the connection, an invalid response, or another gateway error. A 504 status usually involves a timeout, but you must determine whether the timeout occurred during connect, request send, or response read.

Locate the request ID in the access log, then look up the error log and backend logs using the same ID. Status is the starting point of investigation, not a complete diagnosis.

## 9. Conditional Logging and Multiple Destinations

### 9.1. Skipping Unnecessary Health Checks

Health checks can generate large volumes of access logs with little investigative value. You can use `map` and the `if` parameter of `access_log` to exclude a route from the access log:

~~~nginx
http {
    map $uri $log_access {
        default 1;
        /healthz 0;
    }

    log_format request_context
        'request_id=$request_id host=$host '
        'method=$request_method uri="$uri" status=$status';

    server {
        location / {
            access_log /var/log/nginx/access.log request_context if=$log_access;
        }
    }
}
~~~

The `if=` condition evaluates to false when the variable is empty or `0`. In this example, requests to `/healthz` are not written to this access log; other URIs are still logged.

Do not skip all 2xx requests just to reduce logs if you need to audit successful actions or investigate user behavior. Decide based on operational value and storage requirements.

### 9.2. Writing Multiple Access Logs

One request can be written to multiple destinations:

~~~nginx
server {
    access_log /var/log/nginx/access.json access_json;
    access_log syslog:server=127.0.0.1:514,tag=nginx_access,severity=info access_json;
}
~~~

The example above writes to a local file while also sending to a syslog receiver. When using syslog, confirm the receiver listens on the right protocol/address, has sufficient capacity, and has an appropriate retention policy.

### 9.3. access_log Inheritance

Parent `access_log` directives are inherited if the current context does not declare its own `access_log`. If a location declares a different access log, `server`/`http` access logs are not automatically appended.

When splitting logs by virtual host or location, check inheritance to avoid accidentally losing request logs in a branch.

## 10. Buffering and Logging Performance

### 10.1. Buffered Access Logs

Nginx can batch logs in a buffer before writing to file:

~~~nginx
access_log /var/log/nginx/access.json access_json buffer=32k flush=5s;
~~~

- `buffer=32k` sets the buffer size.
- `flush=5s` triggers flushing the buffer once the condition is met or the flush interval elapses.

Buffering reduces small file writes and improves I/O efficiency. However, logs still sitting in memory may not be written to disk if the process or host crashes unexpectedly.

Do not use buffering if audit requirements demand that every record be durably written immediately without evaluating storage mechanisms. Also monitor write rates and filesystem capacity.

### 10.2. Avoid Unnecessary Duplicate Logging

If multiple access logs are declared in the same context, each request is written to all those destinations. This is intentional when sending to both a file and syslog, but can increase I/O and storage if configured redundantly.

Periodically review log formats and destinations to ensure every record serves a clear purpose.

## 11. Log Rotation and File Permissions

Access logs grow continuously. Without rotation, the filesystem can fill up and affect Nginx and other services.

### 11.1. Safe Rotation Procedure

For log files opened by Nginx, the standard procedure is:

1. Rename the current log file to a name with a timestamp or version number.
2. Create a new log file with appropriate owner/group and permissions.
3. Instruct Nginx to reopen files via the `USR1` signal or `nginx -s reopen`.
4. Verify Nginx writes to the new file and the old file is no longer held open.
5. Compress/delete old files according to the retention policy.

Example manual steps on Linux:

~~~bash
sudo mv /var/log/nginx/access.log /var/log/nginx/access.log.1
sudo install -o www-data -g adm -m 0640 /dev/null /var/log/nginx/access.log
sudo nginx -s reopen
~~~

Owner/group must match the Nginx user of your distribution. Some systems use `nginx`, `root`, or another group; verify before applying.

### 11.2. Using logrotate

Example `logrotate` configuration:

~~~text
/var/log/nginx/*.log {
    daily
    rotate 14
    missingok
    notifempty
    compress
    delaycompress
    create 0640 www-data adm
    sharedscripts
    postrotate
        [ -s /run/nginx.pid ] && kill -USR1 $(cat /run/nginx.pid)
    endscript
}
~~~

PID path and user/group must be adjusted to the system. If using `nginx -s reopen`, ensure the command reads the PID file of the running instance.

Prefer rename followed by asking Nginx to reopen. `copytruncate` can lose or duplicate some logs during copy/truncate and is not a good choice when the reopen signal can be sent.

### 11.3. File Permissions and Disk Space

- Only necessary users/groups may read logs.
- Do not grant broad write permissions such as `0777`.
- Set retention per operational, security, and legal requirements.
- Monitor the filesystem and alert before logs consume all space.
- If logs are shipped to a centralized system, protection and retention policies are still needed at the collector.

## 12. Protecting Data in Logs

Access logs can contain IP addresses, hostnames, URIs, query strings, user agents, and request IDs. Some applications also place tokens or personal info in URLs.

Practical principles:

1. Do not log `Authorization` headers, cookies, session secrets, or request bodies in the default access log.
2. Do not log query strings if they may contain tokens, reset codes, or personal data; prefer `$uri` without query.
3. If certain parameters are needed, log only an audited allowlist.
4. Use `escape=json` for JSON formats to prevent request data from breaking records.
5. Restrict read access, retention, and log exports.
6. Do not put request IDs in URLs or use them as authentication secrets; a request ID is a lookup identifier, not a credential.

Escaping keeps logs structurally valid, but does not hide sensitive data. Redaction and access control remain separate responsibilities.

## 13. Searching Requests in Logs

### 13.1. Search by Request ID

With key-value format:

~~~bash
grep 'request_id=8f3a...' /var/log/nginx/access-context.log
~~~

With JSON:

~~~bash
jq --arg id '8f3a...' 'select(.request_id == $id)' \
    /var/log/nginx/access.json
~~~

After retrieving the request ID, search for the same ID in backend logs. If the backend does not log request ID, you may have to correlate using timestamp, method, URI, upstream address, and other clues; this is less accurate under high traffic.

### 13.2. Filter 5xx Error Requests

~~~bash
jq 'select(.status >= 500) |
    {time, request_id, host, method, uri, status,
     upstream_addr, upstream_status, request_time,
     upstream_response_time}' \
    /var/log/nginx/access.json
~~~

You can group further by virtual host or status in a centralized log system to detect a backend or route generating errors.

### 13.3. Filter by Virtual Host and Method

~~~bash
jq 'select(.host == "app.example.test" and .method == "POST") |
    {time, request_id, uri, status, request_time}' \
    /var/log/nginx/access.json
~~~

Logging host, method, URI, and status as separate fields allows querying without re-parsing a request line string.

## 14. Combining Access Log with Error Log

Access logs and error logs play different roles in investigations.

Example access log entry:

~~~text
request_id=9a7c... host=app.example.test method=GET uri="/api/orders" status=502 upstream_status="502" upstream_addr="10.0.0.11:8080"
~~~

The error log may record a corresponding upstream event such as `connection refused` or `upstream prematurely closed connection`. Search by timestamp, client, server, URI, and upstream to correlate.

### 14.1. Error Log Does Not Use `log_format`

The `log_format` directive formats only the access log. The error log has a format generated by Nginx and cannot directly insert `$request_id` via a custom `log_format`.

Therefore, use the access log as the pivot: obtain request ID, host, method, URI, status, upstream address, and timing; then correlate the error log at the same timestamp and backend logs via the `X-Request-ID` header.

### 14.2. Workflow for Investigating a Request

1. Get the request ID from the client response header or access log.
2. Locate the access log record and verify host, method, URI, status.
3. Inspect upstream address/status/timing to determine whether the request reached the backend.
4. Search for the same request ID in backend logs.
5. If the backend has no record, check the Nginx error log for connection, TLS, timeout, or configuration errors.
6. Compare timestamps across machines and ensure clock synchronization (NTP/chrony).
7. Document conclusions and reproduction conditions, not just the status code.

### 14.3. Distinguishing Several Cases

| Access log | Error log / backend log | Investigation direction |
| --- | --- | --- |
| 404, no upstream | No upstream error | Route/location or resource does not exist at Nginx |
| 502, upstream status `-` | Connection refused | Backend not listening, wrong port, or firewall reject |
| 502, upstream status `502` | Backend returned 502 | Error from downstream backend/gateway |
| 504, upstream address populated | Upstream timed out | Check connect/read/send timeouts and backend latency |
| 200 but high `request_time` | Backend slow or response slow to transmit | Compare upstream response time, header time, and backend load |

These are common investigation directions, not absolute rules. Read actual error log content and real upstream state.

## 15. Common Logging Configuration Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Placing `log_format` outside `http` context | Nginx reports configuration error | Move `log_format` into `http` |
| Using `$request_uri` without reviewing queries | Log leaks tokens or personal data | Log only `$uri` or controlled redaction |
| Logging `$http_host` as a verified hostname | May log client-spoofed Host data | Cross-check `$host` and `$server_name`; do not use Host as identity |
| Not passing request ID to upstream | Hard to locate request in backend logs | `proxy_set_header X-Request-ID $request_id` |
| Every proxy overwrites request ID | Breaks correlation across hops | Establish one ID-generation source and trust policy |
| Using JSON without escaping | Quotes/control chars break records | Use `escape=json` and verify with parser |
| Changing `access_log` in location forgetting inheritance | Some requests stop appearing in server-level log | Review `access_log` in every context |
| Not rotating logs | Filesystem fills up | Configure `logrotate` and `reopen` |
| Using `copytruncate` when `reopen` is possible | May lose or duplicate records during rotation | Rename file and send `USR1` |
| Leaving `debug` on too long | Huge logs, high I/O | Enable only during investigation then restore |

## 16. Validating Configuration and Compatibility

Before reloading configuration:

~~~bash
nginx -v
nginx -V
nginx -t
~~~

- `$request_id` exists since Nginx 1.11.0.
- The `escape=json` option in `log_format` exists since Nginx 1.11.8.
- The Real IP module must be present in the build if trusting addresses from intermediate proxies.

Only reload per the environment's operational procedure after syntax validation succeeds:

~~~bash
sudo nginx -s reload
~~~

After reload, send a test request and verify the new record includes request ID, host, method, URI, status, and necessary upstream fields. Read the actual log rather than relying solely on the reload command returning success.

## 17. Lab Practice: Tracing a Request

### 17.1. Nginx Configuration

In a separate lab instance, create an HTTP configuration:

~~~nginx
http {
    log_format lab_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"host":"$host",'
          '"server_name":"$server_name",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"request_uri":"$request_uri",'
          '"status":$status'
        '}';

    server {
        listen 8080;
        server_name logs.lab.test;

        access_log /var/log/nginx/lab-access.json lab_json;
        add_header X-Request-ID $request_id always;

        location / {
            return 200 "request logged\n";
        }

        location = /missing {
            return 404 "not found\n";
        }
    }
}
~~~

`log_format` sits in the `http` context; `server` declares the virtual host and access log; the response header returns the ID to the client for matching.

### 17.2. Send Requests with Specific Host, Method, and URI

~~~bash
curl -i -X POST \
  -H 'Host: logs.lab.test' \
  http://127.0.0.1:8080/orders/42?source=training
~~~

Observe:

- The response contains the `X-Request-ID` header.
- The access log has `host=logs.lab.test` and `server_name=logs.lab.test`.
- Method is logged as `POST`.
- `uri` is the normalized path; `request_uri` includes the query string `source=training`.
- Status is 200.

Send another request to a missing path:

~~~bash
curl -i -H 'Host: logs.lab.test' http://127.0.0.1:8080/missing
~~~

Verify the response header still contains the request ID and the status in the access log is 404.

### 17.3. Parse JSON Log

~~~bash
tail -n 2 /var/log/nginx/lab-access.json | jq .
~~~

Each line must parse as a valid JSON object. Compare the request ID in the response against the `request_id` field in the access log.

### 17.4. Trace Through to Backend

If adding `proxy_pass` to a lab backend, configure:

~~~nginx
location /api/ {
    proxy_set_header X-Request-ID $request_id;
    proxy_pass http://app_backend;
}
~~~

Have the backend log the `X-Request-ID` header in its application log. Send a request through Nginx and locate the same ID in both Nginx access log and backend log.

## 18. Production Logging Checklist

- [ ] Access logs configured for virtual hosts and routes requiring observation.
- [ ] Error log configured at an appropriate level; `debug` not left on long-term.
- [ ] Request ID generated at a trusted hop and forwarded consistently to upstream.
- [ ] Request ID present in both access log and backend application log.
- [ ] Clearly logs host, `server_name`, method, URI, and status.
- [ ] Distinguished `$request_uri` from `$uri` before choosing log fields.
- [ ] No query strings containing tokens or sensitive data are logged.
- [ ] Uses `escape=json` when log format is JSON.
- [ ] Includes upstream address/status/timings when reverse proxy troubleshooting is needed.
- [ ] Verified `access_log` inheritance across `http`/`server`/`location`.
- [ ] Configured log rotation, retention, permissions, and disk space alerts.
- [ ] Validated JSON parser and log queries before feeding into collectors.
- [ ] Clocks synchronized across Nginx, backends, and log collectors.
- [ ] Request ID or `Host` header is never used as a credential/authentication identity.

## 19. Scenario Exercises and Solutions

### Exercise 1 — Host and server_name Differ

A client sends `Host: shop.example.test`, but the request lands in a server block declared `default_server`; this block uses `server_name _` as a placeholder name.

**Answer:** `$host` reflects the host requested by the client; `$server_name` reflects the name of the server block handling the request. `default_server` on the `listen` directive decides which server block receives unmatched hostnames; `server_name _` by itself does not create a default server. Log both to detect requests falling into the default server.

### Exercise 2 — URI Changes After Rewrite

A client calls `/products/42?lang=vi`, and Nginx rewrites it to `/index.php`.

**Answer:** `$request_uri` still preserves the original URI with query; `$uri` can reflect the current URI after the rewrite. Choose fields based on your investigative question and consider sensitive data in queries.

### Exercise 3 — Status 502 but upstream_status Is a Hyphen

**Answer:** Nginx may have generated the response itself before receiving a status from upstream. Check the error log, upstream address, and timings to determine whether the request was forwarded.

### Exercise 4 — Request ID Not Found in Backend

The Nginx access log has the ID, but the backend log does not.

**Answer:** Check `proxy_set_header X-Request-ID`, whether the path actually routes through that upstream, whether the backend logs the header, and whether the request was rejected before proxying.

### Exercise 5 — JSON Log Fails to Parse

A request contains quote characters in the Host header or URI, making the JSON invalid.

**Answer:** Use `log_format ... escape=json`, enclose string values in double quotes, and verify output with a JSON parser.

### Exercise 6 — Client Sends a Fake Request ID

A client sends `X-Request-ID: admin-login-123` and expects the backend to use that ID.

**Answer:** Do not trust arbitrary headers from the Internet. Nginx can generate a fresh `$request_id`, log it, and overwrite the header sent to the backend. Only preserve IDs from a gateway if that source is trusted and the format has been validated.

### Exercise 7 — Error Log Has No Request ID

**Answer:** `log_format` does not control the error log. Use the access log as the pivot and correlate the error log by timestamp, client, server, URI, and upstream; backend logs use `X-Request-ID`.

### Exercise 8 — Logs Grow Rapidly and Fill the Filesystem

**Answer:** Configure `logrotate`, rename files, and send `USR1`/`reopen` so Nginx opens the new file; set retention, compression, and disk alerts. Do not merely delete a file currently held open by Nginx.

## 20. Conclusion

A useful access log must record enough context to find and understand requests: request ID, virtual host, method, URI, and status. `$request_id` links the access log with the backend when Nginx passes the ID via `X-Request-ID`. `$host`, `$server_name`, and `$http_host` describe different aspects of the virtual host; `$request_uri` preserves the original URI whereas `$uri` can change during rewrites.

For reverse proxies, also log upstream address/status/timings to distinguish Nginx issues from backend issues. JSON logs require `escape=json`, logs require rotation and proper permissions, and query strings must be reviewed before logging to avoid exposing secrets. When investigating, start from the request ID, verify host/method/URI/status, then cross-reference upstream, error logs, and backend logs.

## 21. References

- [Nginx — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): `log_format`, `access_log`, escaping, buffering, and conditional logging.
- [Nginx — Embedded Variables](https://nginx.org/en/docs/http/ngx_http_core_module.html#variables): `$request_id`, `$host`, `$server_name`, `$request_method`, `$request_uri`, `$uri`, and `$status`.
- [Nginx — Proxy module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_set_header` and passing request IDs to upstream.
- [Nginx — Core functionality](https://nginx.org/en/docs/ngx_core_module.html#error_log): error log configuration and log levels.
- [Nginx — Controlling Nginx](https://nginx.org/en/docs/control.html): `USR1` signal to reopen log files and reload configuration.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): standard for propagating trace context between services.
