# Choosing Response Codes When Exceeding Limits and Logging Events

Traffic rate limiting helps Nginx protect backends from request bursts, bots, misbehaving clients, or traffic exceeding serving capacity. When requests exceed thresholds, Nginx can delay or reject them. The HTTP status code returned and accompanying logs determine how clients react, how operations detect incidents, and how teams distinguish intentional rate limiting from backend errors.

Nginx typically returns `503 Service Unavailable` when rejecting requests due to limits. For APIs applying per-client quotas or rate limits, `429 Too Many Requests` usually expresses the reason more accurately. The two directives `limit_req_status` and `limit_conn_status` let you choose the response code for request rate limits and concurrent connection limits, respectively. Log-level directives along with status variables record delayed, rejected, and dry-run-only observed requests.

This lesson belongs to the **Rate Limiting** chapter of the `NETWORK_PROXY_NGINX` module. The module practices configuring Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; content extends to caching, WebSockets, gRPC, access control, rate limiting, logging, and pre-backend diagnostics. The focus here is **choosing appropriate status codes when exceeding limits and logging enough information to explain events**.

After learning, you can:

- Distinguish 429, 503, and application error codes when requests are limited.
- Configure `limit_req_status` and `limit_conn_status`.
- Distinguish processed, delayed, and rejected requests.
- Tune `limit_req_log_level` and `limit_conn_log_level`.
- Log `$limit_req_status` and `$limit_conn_status` into access logs.
- Separate limit event logs from regular access logs.
- Use dry run to observe before turning on enforcement.
- Handle `Retry-After`, log rotation, sensitive data, and log volume.
- Test status codes and logs with Nginx, `curl`, and request bursts.

## 1. Why Must Status Codes and Logs Go Together?

Rate limiting has two sides:

1. **Client feedback:** indicates whether the request was processed or should be retried later.
2. **Operational signal:** reveals which limit triggered, whether requests were delayed or rejected, and how the backend was affected.

If you only enable limits without choosing status codes, Nginx uses defaults. If you look only at status codes without event logs, operators struggle to tell whether 503 came from upstreams, the application, or a limit module.

### 1.1. Request Rate and Concurrent Connections Are Two Different Limits

Nginx provides two commonly used modules:

- `ngx_http_limit_req_module`: limits request rate by key and rate using the leaky bucket algorithm.
- `ngx_http_limit_conn_module`: limits concurrently processed request connections by key.

For example:

- A client sends 100 requests in one second: request rate may exceed the `limit_req` threshold.
- A client opens many concurrent requests and holds them long: it may exceed `limit_conn`, even if the request sending rate is not high.

Each limit type has its own status and log-level directives. Configuring both requires observing both status variables so root causes are not conflated.

### 1.2. States of a Request Passing Through limit_req

A request exceeding rate can be handled in one of these states:

- **PASSED:** request fell within the allowed rate.
- **DELAYED:** request exceeded instantaneous rate yet remained within burst; Nginx delayed it to smooth traffic.
- **REJECTED:** request exceeded burst capacity as well and was rejected.
- **DELAYED_DRY_RUN:** while enforcement is in dry run, the request would have been delayed yet was still forwarded.
- **REJECTED_DRY_RUN:** in dry run, the request would have been rejected yet was still forwarded.

With `limit_conn`, outcomes are typically `PASSED` or `REJECTED`; in dry run, `REJECTED_DRY_RUN` also exists.

`limit_req_status` applies only to requests rejected by `limit_req`. A `DELAYED` request can still ultimately receive status 200 from the application. Therefore, never use HTTP status alone to count every request impacted by the rate limiter.

### 1.3. Why Log Both Access Log and Error Log?

The access log answers:

- Which endpoint did the client call?
- Which HTTP status did the request end with?
- How many bytes were sent?
- How long did processing take?
- Did the limit module record `PASSED`, `DELAYED`, or `REJECTED`?

The error log answers:

- Which module delayed or rejected the request?
- Which zone was triggered?
- What was the excess or over-limit connection count?
- At what log level was the event recorded?

The two logs serve different goals. Access logs support per-request aggregation and request ID correlation; error logs explain Nginx's internal decisions.

## 2. Choosing HTTP Status Codes When Exceeding Limits

Nginx defaults to `503 Service Unavailable` for requests rejected by `limit_req` or `limit_conn`. You can change this code to match your API contract and client handling.

### 2.1. 429 Too Many Requests

`429 Too Many Requests` is defined to tell the client it sent too many requests in a given amount of time. This is usually the right choice when:

- The limit is tied to a client, API key, user, or tenant.
- The backend remains healthy, yet the client exceeded its allotted quota/rate.
- The client can slow down, wait, and retry.
- The system wants to distinguish throttling from outages or service-wide overload.

Example:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json

{"error":"rate_limited","message":"Too many requests"}
```

Nginx can configure status code 429 directly:

```nginx
limit_req_status 429;
limit_conn_status 429;
```

This only selects the status code for requests rejected by the limit modules. It does not automatically generate a JSON body matching your application contract and does not calculate when the client may retry.

### 2.2. 503 Service Unavailable

`503 Service Unavailable` expresses that the server is temporarily unable to handle the request, for example:

- The service is overloaded at the system level.
- The backend or a dependency is temporarily unavailable.
- A service-wide concurrency limit acts as circuit protection.
- The system wants clients to interpret this as temporary serving capacity pressure, not necessarily an individual quota.

Nginx returns 503 by default when requests are rejected by `limit_req` or `limit_conn` if status directives are unchanged. Keeping the default can make sense for overall capacity protection; choose 429 when the contract should explicitly tell clients they exceeded rate.

### 2.3. Decision Table

| Scenario | Typically Appropriate Status | Reason |
| --- | --- | --- |
| User/API key exceeds quota | 429 | Specific client needs to slow down |
| IP sends too many requests | 429 | Throttling by client/network identity |
| Tenant exceeds request limit | 429 | Quota policy tied to tenant |
| Concurrent requests exceed per-client limit | 429 or 503 | 429 for client quota; 503 if used to protect service capacity |
| Entire service temporarily overloaded | 503 | Service cannot accept additional load yet |
| Backend unresponsive or unavailable | 502/503/504 depending on proxy error | Upstream failure, not necessarily rate limiting |
| User lacks access permission | 401/403 | Authentication/authorization, not throttling |

Do not mechanically convert every 503 to 429. Decide based on the limit's meaning, client contract, and dashboards/alerts in use.

### 2.4. 429 Does Not Replace 401, 403, or 503

- 401: client needs authentication or credentials are invalid.
- 403: client is identified yet forbidden from performing the action.
- 429: client sent too many requests within the limited time interval.
- 503: service is temporarily unable to serve the request.

If a request both lacks authorization and exceeds rate limit, processing order inside the gateway decides which response is observed. Design the sequence of authentication, authorization, and throttling per threat model; never use 429 to mask security errors.

### 2.5. Retry-After

RFC allows 429 responses to include a `Retry-After` header hinting when the client may try again. Example:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
```

The value can express seconds or an HTTP-date. However, `limit_req_status 429` does not automatically compute and insert `Retry-After`. Leaky buckets hold per-key state and request bursts; a fixed number does not necessarily reflect each client's exact wait time.

Send `Retry-After` only when the server has a sound basis for a reasonable wait duration. If retry timing cannot be calculated, clients should use exponential backoff with jitter and respect 429. Avoid configuring a fixed number of seconds that causes clients to retry in unison and create a fresh burst.

### 2.6. Status Code and Response Body

`limit_req_status`/`limit_conn_status` picks the response code. The default body may be Nginx's generic error page or handled via `error_page`. For APIs, if a JSON error contract is required, design `error_page` or let the application/gateway emit compatible bodies and test to ensure no internal redirect loops occur.

Do not merely change status to 429 while forgetting `Content-Type`, body, and retry guidance if frontends depend on them.

## 3. Configuring Status Codes for limit_req and limit_conn

The two status directives are independent. Place them in the appropriate context to apply to an API group or specific route.

### 3.1. limit_req_status

`limit_req_status` selects the HTTP status code for requests rejected due to exceeding the rate limit. Default is 503.

```nginx
http {
    limit_req_zone $binary_remote_addr
        zone=per_ip:10m
        rate=5r/s;

    server {
        location /api/ {
            limit_req zone=per_ip burst=10;
            limit_req_status 429;

            proxy_pass http://api_backend;
        }
    }
}
```

When requests exceed rate and burst, Nginx returns 429 instead of the default 503. Delayed requests can still reach the backend and receive normal response statuses.

### 3.2. limit_conn_status

`limit_conn_status` selects the status code for requests rejected due to exceeding the concurrent connection limit. Default is 503.

```nginx
http {
    limit_conn_zone $binary_remote_addr
        zone=per_ip_conn:10m;

    server {
        location /download/ {
            limit_conn per_ip_conn 5;
            limit_conn_status 429;

            proxy_pass http://download_backend;
        }
    }
}
```

This example caps each client at five request connections in progress. When exceeded, new requests are rejected with 429.

The `limit_conn` directive does not simply count open TCP sockets. Nginx counts a connection only after request headers have been read completely and the request is actively being processed; in HTTP/2 and HTTP/3, each concurrent request is counted separately.

### 3.3. Different Statuses Can Be Used for the Two Limit Types

Example:

```nginx
http {
    limit_req_status 429;
    limit_conn_status 503;
}
```

This can fit when request rate limit acts as a per-client quota while concurrent connection limit protects overall service capacity. However, keep statuses consistent with API contracts and client documentation.

Do not force both directives to use the same code if their limit semantics differ. Dashboards and alerts should read both status codes and status variables to identify causes.

### 3.4. Directive Scope

`limit_req_status` and `limit_conn_status` can be placed in `http`, `server`, or `location` context according to their respective modules. Place at `http` when the whole system shares one policy; place at `server` or `location` when APIs have distinct contracts.

Zone directives such as `limit_req_zone` and `limit_conn_zone` are declared in the `http` context. Enforcement directives such as `limit_req` and `limit_conn` are placed in request-processing contexts.

### 3.5. Combining Multiple Locations

One server can enforce different policies:

```nginx
server {
    limit_req_status 429;

    location /api/ {
        limit_req zone=api_per_ip burst=20;
        proxy_pass http://api_backend;
    }

    location /login/ {
        limit_req zone=login_per_ip burst=5 nodelay;
        proxy_pass http://auth_backend;
    }

    location /internal/ {
        limit_req zone=internal_per_ip burst=50;
        limit_req_status 503;
        proxy_pass http://internal_backend;
    }
}
```

In this example, API and login return 429, whereas the internal route returns 503 when rejected by `limit_req` in that location. Rates and bursts must be defined in the corresponding zones in the `http` context.

Check inheritance and the merged config with `nginx -T`; a location-level status can override parent-level status.

### 3.6. Never Confuse Limiter Status with Upstream-Returned Status

If upstream returns 429 due to an application-specific quota, that status does not necessarily mean the request was rejected by an Nginx limit module. Likewise, upstream may return 503 due to maintenance.

Use `$limit_req_status` and `$limit_conn_status` to distinguish them. `$status` reports the final status sent to the client; the limit status variables report how the limit modules handled the request.

## 4. Adjusting Log Levels of Limit Modules

Nginx writes limit events to the error log. You can tune log levels to match request volume and required visibility.

### 4.1. limit_req_log_level

`limit_req_log_level` picks the log level for requests delayed or rejected by `limit_req`. Default is `error`.

Available values:

- `info`
- `notice`
- `warn`
- `error`

Delayed requests are logged one level lower than the configured value. For instance, if configured as `error`, rejected requests are logged at `error`, and delayed requests are logged at `warn`.

```nginx
http {
    limit_req_log_level error;
}
```

The default `error` setting is usually suitable when only rejections need to stand out. To see delayed requests in the error log as well, set the `error_log` threshold low enough to capture the corresponding `warn` level.

### 4.2. limit_conn_log_level

`limit_conn_log_level` picks the log level when Nginx rejects a request for exceeding the connection limit. Default is `error`.

```nginx
http {
    limit_conn_log_level error;
}
```

Unlike `limit_req`, `limit_conn` has no burst-delay state; the primary events are request accepted or rejected. Choose a log level so over-limit alerts remain visible without creating excessive noise.

### 4.3. error_log Threshold Determines Which Events Are Saved

Example:

```nginx
error_log /var/log/nginx/error.log warn;
limit_req_log_level error;
limit_conn_log_level error;
```

With `limit_req_log_level error`, rejections are logged at `error` and delays at `warn`. `error_log ... warn` records both `warn` and `error` levels.

If `error_log` is set to `error`, delayed events at `warn` will not appear in that file. This is why many operators think Nginx does not log delayed requests even though `limit_req_log_level` is configured.

Log levels from least to most severe are `debug`, `info`, `notice`, `warn`, `error`, `crit`, `alert`, and `emerg`. The log threshold captures only the chosen level and more severe levels.

### 4.4. Reading Error Log Messages

When `limit_req` rejects a request, the error log typically contains a message like:

```text
limiting requests, excess: 3.200 by zone "per_ip",
client: 192.0.2.10, server: api.example.com,
request: "GET /api/items HTTP/1.1", host: "api.example.com"
```

When `limit_conn` rejects:

```text
limiting connections by zone "per_ip_conn",
client: 192.0.2.10, server: api.example.com,
request: "GET /download/file HTTP/1.1", host: "api.example.com"
```

Actual wording can vary by version and context. Useful fields include zone, client address, server, request, and excess/connections if present.

### 4.5. Avoid Setting Overly Verbose Log Levels in Production

Setting `limit_req_log_level info` can inflate log volume when many requests are delayed. Under heavy traffic, logs can grow fast, increasing I/O and storage costs.

Start with `error` or `warn` per operational needs, then rely on structured access logs for analysis. Enable `info` only during controlled investigations with proper retention.

## 5. Logging Limit Status into the Access Log

The error log describes module events. The access log correlates that status with the request, status code, latency, and correlation fields.

### 5.1. The $limit_req_status Variable

`$limit_req_status` holds the `limit_req` module outcome:

| Value | Meaning |
| --- | --- |
| `PASSED` | Request accepted within rate |
| `DELAYED` | Request delayed per burst |
| `REJECTED` | Request rejected |
| `DELAYED_DRY_RUN` | Would have been delayed, forwarded due to dry run |
| `REJECTED_DRY_RUN` | Would have been rejected, forwarded due to dry run |

This variable is more informative than counting status 429 alone, because `DELAYED` requests can finish with 200 or another upstream status.

### 5.2. The $limit_conn_status Variable

`$limit_conn_status` holds the `limit_conn` module outcome:

| Value | Meaning |
| --- | --- |
| `PASSED` | Request accepted |
| `REJECTED` | Request rejected |
| `REJECTED_DRY_RUN` | Would have been rejected, forwarded in dry run |

If a request does not pass through the corresponding module or the module yields no result, the value may be empty. Do not treat an empty value as a rejection event.

### 5.3. Nginx Versions

The `$limit_req_status` and `$limit_conn_status` variables were added in Nginx 1.17.6. `limit_req_dry_run` was added in 1.17.1; `limit_conn_dry_run` in 1.17.6. Check your binary version before putting these directives/variables into configurations.

On older Nginx releases, the variables can trigger unknown-variable errors. In that case you can still use `$status`, request URI, request time, and error logs for tracking, though you lose explicit module status labels.

### 5.4. Structured Log Format

Define `log_format` in the `http` context:

```nginx
http {
    log_format rate_limit
        '$time_iso8601 '
        'request_id=$request_id '
        'client=$remote_addr '
        'method=$request_method uri="$uri" '
        'status=$status bytes=$body_bytes_sent '
        'req_limit=$limit_req_status '
        'conn_limit=$limit_conn_status '
        'request_time=$request_time '
        'upstream_status=$upstream_status '
        'upstream_time=$upstream_response_time';

    access_log /var/log/nginx/access.log rate_limit;
}
```

Key fields:

| Field | Meaning |
| --- | --- |
| `$time_iso8601` | Timestamp in ISO 8601 |
| `$request_id` | ID to correlate requests between proxy and application if forwarded |
| `$remote_addr` | Client address seen by Nginx |
| `$request_method` | HTTP method |
| `$uri` | Current URI without query string |
| `$status` | Final status sent to client |
| `$body_bytes_sent` | Body bytes sent |
| `$limit_req_status` | Request rate limiter outcome |
| `$limit_conn_status` | Connection limiter outcome |
| `$request_time` | Request processing time at Nginx |
| `$upstream_status` | Status from upstream if applicable |
| `$upstream_response_time` | Upstream response time |

Use `$uri` instead of `$request` when query strings may contain tokens or personal data. If query analysis is needed, filter/redact sensitive parameters before logging.

### 5.5. Separating a Dedicated Log for Limit Events

You can use `map` and the `if=` condition on `access_log` to write an extra file containing only requests with noteworthy limit statuses.

```nginx
http {
    map $limit_req_status $req_limit_event {
        default 0;
        DELAYED 1;
        REJECTED 1;
        DELAYED_DRY_RUN 1;
        REJECTED_DRY_RUN 1;
    }

    map $limit_conn_status $conn_limit_event {
        default 0;
        REJECTED 1;
        REJECTED_DRY_RUN 1;
    }

    map "$req_limit_event:$conn_limit_event" $is_limit_event {
        default 0;
        ~1 1;
    }

    log_format rate_limit
        '$time_iso8601 request_id=$request_id '
        'client=$remote_addr uri="$uri" status=$status '
        'req_limit=$limit_req_status conn_limit=$limit_conn_status '
        'request_time=$request_time';

    server {
        access_log /var/log/nginx/access.log rate_limit;
        access_log /var/log/nginx/rate-limit-events.log rate_limit if=$is_limit_event;
    }
}
```

Nginx still writes all requests to `access.log`; the second file receives only requests whose limit status variables match. If a `location` declares its own `access_log`, redeclare both log lines in that location because child `access_log` directives affect inheritance.

### 5.6. Why Not Filter Limit Logs Only by Status 429?

A 429 response may be returned by the application or upstream under a business quota. Conversely, a `DELAYED` request may finish with 200 and thus never appear in logs filtered by status 429.

`$limit_req_status` and `$limit_conn_status` distinguish outcomes produced by Nginx modules. Logging status alongside status variables lets dashboards separate:

- Requests rejected by Nginx.
- Requests delayed yet successful.
- Requests returning 429 from upstream.
- Requests returning 503 from upstream.
- Requests forwarded during dry run.

### 5.7. Logs and Reverse Proxies in Front of Nginx

If Nginx sits behind a load balancer/CDN, `$remote_addr` may be the intermediate proxy's address. When the rate-limit key uses `$binary_remote_addr`, all clients can collapse into one bucket unless Real IP is configured properly.

Trust client IP headers only from proxies/load balancers specified via `set_real_ip_from`; never trust `X-Forwarded-For` sent directly from the Internet. Configure Real IP accurately before choosing keys and interpreting logs. Otherwise, dashboards may report a single proxy IP being limited when many users behind it are actually sharing one bucket.

### 5.8. Request ID and Log Correlation

If Nginx generates `$request_id`, you can forward it upstream:

```nginx
proxy_set_header X-Request-ID $request_id;
```

The application logs the same request ID to trace from gateway to backend. Never use request ID as a rate-limit key: every request has a unique ID, preventing the limiter from grouping requests from the same client.

Request ID aids event correlation; it is not proof of authentication and should not be treated as a secret.

## 6. Dry Run Before Enabling Enforcement

Turning on rate limits directly in production can reject legitimate traffic if rate/burst values are not yet tuned. Dry run lets you observe how many requests would be delayed/rejected while still forwarding them to measure impact.

### 6.1. limit_req_dry_run

`limit_req_dry_run on` (since Nginx 1.17.1) lets Nginx record over-rate requests without actually limiting them. In this mode, requests are neither delayed nor rejected; they still proceed upstream.

```nginx
http {
    limit_req_zone $binary_remote_addr
        zone=api_per_ip:10m
        rate=10r/s;

    server {
        location /api/ {
            limit_req zone=api_per_ip burst=20;
            limit_req_dry_run on;
            limit_req_status 429;
            proxy_pass http://api_backend;
        }
    }
}
```

In dry run, requests that would be rejected do not receive 429 from `limit_req`; requests that would be delayed do not wait for the rate either. Both are forwarded and final status depends on upstream. Access logs can record `REJECTED_DRY_RUN` or `DELAYED_DRY_RUN` for identification.

### 6.2. limit_conn_dry_run

`limit_conn_dry_run on` (since Nginx 1.17.6) lets you observe requests exceeding connection limits without rejecting them. This evaluates actual concurrent requests before enforcing caps.

```nginx
location /download/ {
    limit_conn per_ip_conn 5;
    limit_conn_dry_run on;
    limit_conn_status 429;
    proxy_pass http://download_backend;
}
```

Check your Nginx version before using dry run directives; on older binaries, `nginx -t` may report an unknown directive.

### 6.3. Rollout Procedure

1. Gather baseline traffic covering off-peak and peak hours.
2. Define key, rate, burst, and connection ceiling by client/tenant/route.
3. Enable dry run and log status variables to access logs.
4. Analyze `DELAYED_DRY_RUN`/`REJECTED_DRY_RUN` rates by route, normalized IP, tenant, and time.
5. Check which legitimate clients might be affected—especially batch jobs, mobile app retries, and webhooks.
6. Tune rate/burst or split policies for routes with distinct patterns.
7. Enable enforcement for a small group/canary.
8. Monitor 429/503s, error logs, upstream load, p95/p99 latency, and client retries.
9. Expand gradually if stable; maintain rapid rollback capability.

### 6.4. Dry Run Does Not Reduce Backend Load

Because requests are still forwarded, dry run does not protect the backend from bursts. It only measures expected impact. Never use dry run as a load-shedding measure while the system is under attack or real overload.

### 6.5. Reading Dry Run Results

Log example:

```text
status=200 req_limit=REJECTED_DRY_RUN conn_limit=PASSED
status=200 req_limit=DELAYED_DRY_RUN conn_limit=PASSED
status=429 req_limit=REJECTED conn_limit=PASSED
```

The first two lines show the limiter detected violations without blocking. The final line is real enforcement where the request was rejected by Nginx with status 429.

Do not compare dry-run status 200 directly against enforcement status 429 while ignoring status variables; the two modes behave differently.

## 7. Operating Limit Event Logs

Logs are valuable when they carry enough information for analysis while remaining secure and storage-bounded.

### 7.1. Distinguishing Request Logs from Event Logs

Access logs typically write one line per request. With limits active, each line should contain the final status and each limiter's status.

Error logs record internal messages when a module delays or rejects a request. They explain which zone fired and which client generated over-threshold traffic.

Do not rely solely on error logs as your primary statistics source. Error log levels can vary across environments, and a `DELAYED` request may not be logged at the level permitted by the current threshold. Access logs with status variables provide more consistent accounting.

### 7.2. Building Dashboards and Alerts

Metrics to aggregate from access logs:

- Total requests by route and status.
- Counts of `REJECTED`, `DELAYED`, and dry-run requests.
- Ratio of rejected requests to total requests.
- Ratio of requests reaching upstream vs. requests sent by clients.
- p50/p95/p99 request time.
- Upstream status and upstream response time.
- Limited requests by zone or policy name if the log format includes matching fields.

Alerts should examine ratios and trends rather than absolute counts alone. A high-volume API may see normal baseline 429s; a low-volume endpoint seeing a few unusual rejections also merits investigation.

Never put IPs or user IDs into high-cardinality metric labels. Keep those details inside access-controlled logs; metrics should group by route, status, service, and policy.

### 7.3. Separating Event Logs from Application Logs

You can ship `rate-limit-events.log` to a centralized log system separately or build a dedicated throttling dashboard. Record timezone, service/environment, instance, and request ID to compare across Nginx nodes.

When collecting logs across multiple nodes, remember each node can have its own shared memory zone. If the same client is distributed across multiple independent nodes, allowed requests can exceed a single node's configured limit. Logs should include instance/node name to explain that distribution.

### 7.4. Log Rotation and Retention

Access logs and error logs grow with traffic. You need to:

- Use `logrotate` or your platform's rotation mechanism.
- Send Nginx the reopen-logs signal after rotating; never delete an open file held by workers expecting Nginx to switch to a new file on its own.
- Compress old log files and set retention per operational/compliance needs.
- Monitor filesystem capacity and log growth rate.
- Ensure proper file permissions and read access.
- Verify log collection pipelines do not lose files after rotation.

For example, after `logrotate` renames the file, signal Nginx to reopen logs:

```bash
nginx -s reopen
```

Use the running instance's exact config/pid file. In containers or orchestrators, it is usually best to log to stdout/stderr so the runtime collects and manages rotation.

### 7.5. Protecting Data in Logs

Do not log tokens, cookies, `Authorization` headers, or query strings holding sensitive data. Logging `$uri` instead of `$request` reduces query-string exposure, though URI paths can also hold emails, personal IDs, or sensitive data if the application designs URLs that way.

Restrict log read permissions, encrypt storage where required, and set sensible retention windows. Logging request ID enables investigation without recording credentials.

### 7.6. Avoiding Log Storms

When bots or broken clients send thousands of requests/second, overly verbose error logging can add I/O pressure and congest logging pipelines.

Mitigations:

- Use structured access logs and split event logs via status variables.
- Pick a log level just detailed enough for needed events.
- Monitor log bytes/events per second.
- Maintain rotation and disk alerts.
- Use deliberate sampling for `PASSED` requests under extreme traffic; never drop `REJECTED` event logs needed for investigation.
- Do not leave debug logging enabled long-term in production.

### 7.7. Observing Events Does Not Mean Blocking

If the variable records `REJECTED_DRY_RUN`, the limiter detected a threshold breach without rejecting. If it records `REJECTED`, enforcement rejected it. If it records `DELAYED`, the request was delayed and could still reach the backend.

Dashboards must separate these states so reports do not falsely claim every flagged request was blocked.

## 8. Consolidated Production Configuration

Example combining status codes, log levels, access logs, and event logs:

```nginx
http {
    limit_req_zone $binary_remote_addr
        zone=api_per_ip:10m
        rate=10r/s;

    limit_conn_zone $binary_remote_addr
        zone=api_conn_per_ip:10m;

    map $limit_req_status $req_limit_event {
        default 0;
        DELAYED 1;
        REJECTED 1;
        DELAYED_DRY_RUN 1;
        REJECTED_DRY_RUN 1;
    }

    map $limit_conn_status $conn_limit_event {
        default 0;
        REJECTED 1;
        REJECTED_DRY_RUN 1;
    }

    map "$req_limit_event:$conn_limit_event" $is_limit_event {
        default 0;
        ~1 1;
    }

    log_format rate_limit
        '$time_iso8601 request_id=$request_id '
        'client=$remote_addr method=$request_method uri="$uri" '
        'status=$status req_limit=$limit_req_status '
        'conn_limit=$limit_conn_status '
        'request_time=$request_time upstream_status=$upstream_status '
        'upstream_time=$upstream_response_time';

    error_log /var/log/nginx/error.log warn;

    server {
        listen 443 ssl;
        server_name api.example.com;

        access_log /var/log/nginx/access.log rate_limit;
        access_log /var/log/nginx/rate-limit-events.log rate_limit if=$is_limit_event;

        location /api/ {
            limit_req zone=api_per_ip burst=20;
            limit_conn api_conn_per_ip 30;

            limit_req_status 429;
            limit_conn_status 429;

            limit_req_log_level error;
            limit_conn_log_level error;

            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://api_backend;
        }
    }
}
```

TLS certificate paths and upstreams must be replaced with your service's actual settings. This example focuses on limits/status/logging; it is not a complete standalone `nginx.conf`.

### 8.1. Configuration Walkthrough

- Two zones are declared in the `http` context using `$binary_remote_addr` as key.
- Request rate is limited to 10 requests/second with burst 20; without `nodelay`, over-rate requests may be delayed.
- Concurrent requests are capped at 30 per key.
- Both rejection types return 429.
- Log level `error` applies to rejected requests; for `limit_req`, delayed requests are logged at `warn`.
- Error log threshold `warn` retains both `warn` and `error` logs.
- Regular access log records all requests; event log records only selected limit statuses.
- Request ID is forwarded upstream so the application can log the same ID.

### 8.2. Tuning Status and Policy per Endpoint

Login, search, upload, download, and standard APIs exhibit different patterns. You can assign distinct rate/burst values and connection ceilings per route; avoid enforcing one identical limit across the whole app when request processing times differ dramatically.

For long uploads/downloads, concurrency limits may matter more than request rate. For login, small bursts and low rates help curb brute force, yet you still need authentication policies, account lockout/risk detection, and application-layer defenses. Rate limiting in Nginx is one defensive layer, not the sole anti-abuse mechanism.

## 9. Lab: Observing 429, Delay, and Log Events

The lab creates an isolated Nginx instance on loopback, a slow-responding Python backend, and three endpoints for testing:

- `/burst`: rate limit with `nodelay`; requests exceeding burst get 429 immediately.
- `/delay`: rate limit with burst and without `nodelay`; some requests are delayed.
- `/hold/`: concurrent connection limit rejects requests while two prior requests remain in progress.

The lab runs on a Linux VM/container with Nginx, Python 3, `curl`, and `xargs`. Do not modify production instances.

### 9.1. Create Slow-Responding Backend

Create `slow_origin.py`:

```python
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        time.sleep(3)
        body = b"backend completed\n"

        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


server = ThreadingHTTPServer(("127.0.0.1", 18086), Handler)
print("Slow origin listening on 127.0.0.1:18086", flush=True)
server.serve_forever()
```

Run the backend in the first terminal:

```bash
python3 slow_origin.py
```

The backend sleeps three seconds so requests stay open concurrently long enough to test connection limits. This is sample lab code only, not production code.

### 9.2. Create Lab Nginx Configuration

Create directory:

```bash
mkdir -p rate-limit-lab/logs
```

Create `rate-limit-lab/nginx.conf`:

```nginx
worker_processes 1;
pid logs/nginx.pid;
error_log logs/error.log warn;

events {
    worker_connections 256;
}

http {
    limit_req_zone $binary_remote_addr
        zone=burst_per_ip:10m
        rate=1r/s;

    limit_req_zone $binary_remote_addr
        zone=delay_per_ip:10m
        rate=1r/s;

    limit_conn_zone $binary_remote_addr
        zone=conn_per_ip:10m;

    map $limit_req_status $req_limit_event {
        default 0;
        DELAYED 1;
        REJECTED 1;
        DELAYED_DRY_RUN 1;
        REJECTED_DRY_RUN 1;
    }

    map $limit_conn_status $conn_limit_event {
        default 0;
        REJECTED 1;
        REJECTED_DRY_RUN 1;
    }

    map "$req_limit_event:$conn_limit_event" $is_limit_event {
        default 0;
        ~1 1;
    }

    log_format rate_limit
        '$time_iso8601 request_id=$request_id '
        'client=$remote_addr uri="$uri" status=$status '
        'req_limit=$limit_req_status conn_limit=$limit_conn_status '
        'request_time=$request_time upstream_status=$upstream_status';

    upstream slow_backend {
        server 127.0.0.1:18086;
    }

    server {
        listen 127.0.0.1:18085;
        server_name localhost;

        access_log logs/access.log rate_limit;
        access_log logs/rate-limit-events.log rate_limit if=$is_limit_event;

        limit_req_log_level error;
        limit_conn_log_level error;

        location = /burst {
            limit_req zone=burst_per_ip burst=2 nodelay;
            limit_req_status 429;

            add_header X-Limit-Req-Status $limit_req_status always;
            return 200 "burst route\n";
        }

        location = /delay {
            limit_req zone=delay_per_ip burst=3;
            limit_req_status 429;

            add_header X-Limit-Req-Status $limit_req_status always;
            return 200 "delay route\n";
        }

        location /hold/ {
            limit_conn conn_per_ip 2;
            limit_conn_status 429;

            add_header X-Limit-Conn-Status $limit_conn_status always;
            proxy_pass http://slow_backend;
        }
    }
}
```

Both listeners bind only to loopback: Nginx on `127.0.0.1:18085`, backend on `127.0.0.1:18086`. Three separate zones prevent one test from affecting another test's bucket.

### 9.3. Validate and Start Lab Nginx

From the parent directory containing `rate-limit-lab`:

```bash
nginx -p "$PWD/rate-limit-lab/" -c nginx.conf -t
nginx -p "$PWD/rate-limit-lab/" -c nginx.conf
```

If Nginx requires an absolute prefix, use the absolute path to the lab directory. Proceed only when `nginx -t` reports `syntax is ok` and `test is successful`.

### 9.4. Test Burst and Status 429

Send eight concurrent requests:

```bash
seq 1 8 | xargs -P8 -I{} sh -c \
  'curl -sS -o /dev/null -w "%{http_code} %{time_total}\n" http://127.0.0.1:18085/burst'
```

Rate is 1 request/second and burst is 2. With `nodelay`, Nginx forwards requests within burst immediately; requests exceeding burst capacity are rejected with 429.

The exact count of successful requests can vary depending on first-request timing and bucket state. Observe the status code and `X-Limit-Req-Status` header rather than relying on output line order.

### 9.5. Test Delayed Requests

Send five concurrent requests:

```bash
seq 1 5 | xargs -P5 -I{} sh -c \
  'curl -sS -o /dev/null -w "%{http_code} %{time_total}\n" http://127.0.0.1:18085/delay'
```

This location has burst 3 and `nodelay` off. Over-rate requests within burst are delayed; requests beyond burst are rejected. `DELAYED` requests can still return 200 once processed.

Compare response times and the `X-Limit-Req-Status` header. Access log lines show `DELAYED` even when final HTTP status is 200.

### 9.6. Test Concurrent Connection Limit

Send five simultaneous requests to the three-second backend:

```bash
seq 1 5 | xargs -P5 -I{} sh -c \
  'curl -sS -o /dev/null -w "%{http_code} %{time_total}\n" http://127.0.0.1:18085/hold/file'
```

The limit is two requests processed concurrently per client key. While the first two requests wait on the backend, excess requests can immediately receive 429.

Retry with `limit_conn_status 503;` to observe the status change. Modify the directive only in the lab, validate with `nginx -t`, and reload.

### 9.7. Read Access Log and Error Log

View the main access log:

```bash
cat rate-limit-lab/logs/access.log
```

View the limit event log:

```bash
cat rate-limit-lab/logs/rate-limit-events.log
```

View internal messages:

```bash
grep -E 'limiting requests|limiting connections' rate-limit-lab/logs/error.log
```

Cross-check:

- `status=429` with `req_limit=REJECTED`: rejected by Nginx request rate limiter.
- `status=200` with `req_limit=DELAYED`: delayed yet completed.
- `status=429` with `conn_limit=REJECTED`: rejected by Nginx connection limiter.
- `upstream_status=-` on pre-proxy rejections: request was never forwarded to backend.
- High `request_time` on `DELAYED`: duration can include the wait time Nginx imposed per rate.

### 9.8. Test Dry Run

In location `/burst`, add:

```nginx
limit_req_dry_run on;
```

Validate and reload. Re-run the burst test. Requests that would be rejected are still forwarded; the status variable can record `REJECTED_DRY_RUN`, while HTTP status depends on the location/upstream response.

Remove the dry run directive when enabling real enforcement. Never leave dry run on and assume the backend is protected.

### 9.9. Stop Lab

Stop lab Nginx:

```bash
nginx -p "$PWD/rate-limit-lab/" -c nginx.conf -s quit
```

Stop the Python backend with `Ctrl+C`. Delete the lab directory only after verifying the exact path and confirming no needed logs remain.

## 10. Common Errors and Remediation

| Symptom | Possible Cause | Investigation Direction |
| --- | --- | --- |
| Requests limited yet return 503 | `limit_req_status` or `limit_conn_status` unconfigured | Inspect directive at `http`/`server`/`location` and actual status |
| Configured 429 yet still seeing 503 | Request rejected by another limiter, upstream, or app | Compare `$limit_req_status`, `$limit_conn_status`, `$upstream_status` |
| Delayed request logs missing | `error_log` threshold higher than delay log level | With `limit_req_log_level error`, delays log at `warn`; set `error_log warn` or lower |
| Access log shows 429 yet limit variables are empty | 429 returned by upstream/app or request skipped limiter | Check `$upstream_status` and zone/location config |
| Request delayed yet status is 200 | Normal behavior for burst without `nodelay` | Check `$limit_req_status=DELAYED` and `request_time` |
| Event log missing `DELAYED` requests | Map filters only `REJECTED` or status 429 | Add `DELAYED` and dry-run states to map |
| Event log records unrelated requests | Map filters by status code or overly broad regex | Filter by limit module status variables |
| Limit status variable reports unknown variable | Older Nginx binary or missing module | Check `nginx -V` and version; use status/error logs temporarily |
| Dry run still returns 429 | Dry run not enabled in right location or 429 comes from upstream/app | Check merged config and `$limit_req_status` |
| Dry run does not reduce backend load | Dry run only observes and still forwards requests | Use dry run only for tuning; enable enforcement when ready |
| Multiple users limited together | Key is proxy/NAT IP or Real IP unconfigured | Check `$remote_addr`, trusted proxies, and rate-limit key |
| One client exceeds quota across multiple nodes | Each node has its own shared memory zone | Check load balancing, sticky routing, or shared rate-limit service |
| Log volume spikes suddenly | Log level too verbose or traffic under abuse | Check rate, log events/s, rotation, and `error_log` threshold |
| Log file fills or stops updating | Misconfigured rotation, full disk, or worker holds old file | Check filesystem, reopen logs, and log collector |
| Clients retry simultaneously causing new burst | Fixed `Retry-After` or retries without jitter | Use exponential backoff with jitter and guide clients |
| CORS/browser cannot read 429 | 429 response missing CORS headers | Check CORS policy on error responses |
| 429 mistaken for backend error | Dashboards inspect only status without limiter variables | Log limit status and upstream status together |

### 10.1. Diagnostic Sequence

1. Identify whether requests pass through `limit_req`, `limit_conn`, or both.
2. Verify final status code and status directives in the exact location.
3. Read `$limit_req_status` and `$limit_conn_status`.
4. Compare `$upstream_status` to check whether upstream received the request.
5. Check `error_log` threshold and limit module log level.
6. Verify whether the event log map captures `DELAYED`, `REJECTED`, and dry-run states.
7. Check client IP/key, Real IP, and multi-node Nginx topology.
8. Check log rotation, retention, disk space, and collection pipelines.
9. Evaluate client retry behavior and status contract.

## 11. Production Deployment Checklist

1. **Semantics:** choose 429 for per-client/quota throttling; keep 503 when limits reflect temporary service capacity.
2. **Directives:** configure `limit_req_status` and `limit_conn_status` individually per policy.
3. **Client contract:** document retry behavior clearly and do not assume status 429 includes `Retry-After` automatically.
4. **Response body:** ensure appropriate body/`Content-Type` if APIs require JSON error formats.
5. **Burst:** determine which requests are delayed and which are rejected.
6. **Connection:** understand `limit_conn` counts requests being processed, not merely TCP sockets.
7. **Log level:** choose `limit_req_log_level`/`limit_conn_log_level` according to required granularity.
8. **Error threshold:** remember `DELAYED` requests are logged one level lower than `limit_req_log_level`.
9. **Access log:** log status, request time, request ID, and limit status variables.
10. **Event log:** separate `REJECTED`/`DELAYED`/dry-run events if dedicated dashboards are needed.
11. **Version:** confirm `$limit_req_status`, `$limit_conn_status`, and dry-run directives exist in the binary.
12. **Dry run:** observe real traffic before enabling enforcement; dry run does not protect the backend.
13. **Identity key:** pick keys targeting user/API key/IP/tenant properly; avoid collapsing all users behind one proxy.
14. **Real IP:** trust forwarded IPs only from configured trusted proxies.
15. **Topology:** account for per-node local zones and request distribution across instances.
16. **Privacy:** never log `Authorization`, cookies, tokens, or sensitive query strings.
17. **Retention:** configure log rotation, compression, retention, permissions, and disk alerts.
18. **Observability:** monitor status codes, limiter states, upstream status, latency, and rejection rates.
19. **Retry:** recommend exponential backoff with jitter to clients; send `Retry-After` only with a sound duration.
20. **Rollout:** `nginx -t`, staging, canary, monitor 429/503s, error logs, and upstream load; prepare rollback.

## 12. Practice Exercises with Answers

**Question 1.** What status does Nginx return by default when `limit_req` rejects a request?

**Answer:** `503 Service Unavailable`, if `limit_req_status` is not configured.

**Question 2.** When is 429 generally more appropriate than 503?

**Answer:** When a specific client exceeds a rate or quota and can slow down before retrying.

**Question 3.** Which directive selects the status for requests rejected by `limit_req`?

**Answer:** `limit_req_status`.

**Question 4.** Which directive selects the status for requests rejected by `limit_conn`?

**Answer:** `limit_conn_status`.

**Question 5.** Must a `DELAYED` request always return 429?

**Answer:** No. Nginx delays the request within burst; it can reach upstream and receive a success status like 200.

**Question 6.** At what level does `limit_req_log_level error` log `DELAYED` requests?

**Answer:** `warn`, one level lower than `error`.

**Question 7.** Why might `error_log ... error` miss `DELAYED` events?

**Answer:** Because delay events are logged at `warn`, whereas threshold `error` saves only `error` and more severe levels.

**Question 8.** Which variable reports the request rate limiter's status?

**Answer:** `$limit_req_status`.

**Question 9.** Which variable reports the connection limiter's status?

**Answer:** `$limit_conn_status`.

**Question 10.** Why is filtering access logs solely by status 429 insufficient?

**Answer:** Upstream can also return 429, while `DELAYED` requests can finish with 200. You must log limiter status variables.

**Question 11.** Is `Retry-After` added automatically when configuring `limit_req_status 429`?

**Answer:** No. Nginx does not calculate retry timing per key; add the header only when a reasonable value is known.

**Question 12.** Does dry run reject requests exceeding limits?

**Answer:** No. Dry run records the would-be delay/reject status while still forwarding requests.

**Question 13.** Why log both `$upstream_status` and `$limit_req_status`?

**Answer:** To distinguish requests rejected by the Nginx limiter prior to upstream from 429/503 responses returned by the application or backend.

**Question 14.** If Nginx sits behind a load balancer and `$remote_addr` is always the load balancer IP, what can happen?

**Answer:** Multiple clients can share one rate-limit key. Configure Real IP to trust only explicitly identified proxies/load balancers.

**Question 15.** Why can each Nginx node allow a higher total request count than the configured rate?

**Answer:** Shared memory zones are local per instance; requests distributed across independent nodes use separate buckets.

**Question 16.** Which fields should a dedicated event log include?

**Answer:** Timestamp, request ID, normalized client key, URI, status, `$limit_req_status`, `$limit_conn_status`, request time, and upstream status aligned with security requirements.

## 13. Operational Takeaways

```text
                    Incoming request
                           |
                           v
                 Nginx limit modules
                           |
               +-----------+-----------+
               |                       |
           Within limit            Over limit
               |                       |
               v                 +-----+------+
             PASSED               |            |
               |                Burst        Beyond burst/
               |                remains      connection cap
               |                  |            |
               |                  v            v
               |               DELAYED      REJECTED
               |                  |            |
               |                  v            v
               |             Forward later   429 or 503
               |                  |            |
               +------------------+------------+
                                  |
                                  v
                       Access log + error log
                                  |
                                  v
                    Metrics, alert and investigation
```

Three principles to keep clear:

- **Status codes describe the response:** 429 typically indicates a client exceeded rate; 503 indicates the service temporarily cannot serve requests.
- **Status variables describe the cause:** `$limit_req_status` and `$limit_conn_status` distinguish `PASSED`, `DELAYED`, `REJECTED`, and dry-run outcomes.
- **Logs need context:** combine access logs, error logs, request ID, upstream status, and retention/privacy controls to investigate events properly.

**Conclusion:** Configuring appropriate status codes helps clients understand why requests were limited; structured logs let operations distinguish delayed, rejected, and dry-run-observed requests. `limit_req_status` and `limit_conn_status` control response codes, log levels control error log granularity, and limit status variables allow far more accurate analysis than HTTP status alone. Measure with dry run, roll out enforcement in stages, and include client retries, log rotation, and sensitive-data policies in your operational plan.

## References

- [Nginx — ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html)
- [Nginx — ngx_http_limit_conn_module](https://nginx.org/en/docs/http/ngx_http_limit_conn_module.html)
- [Nginx — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html)
- [Nginx — Core functionality: error_log](https://nginx.org/en/docs/ngx_core_module.html#error_log)
- [RFC 6585 — Additional HTTP Status Codes: 429 Too Many Requests](https://www.rfc-editor.org/rfc/rfc6585.html#section-4)
- [RFC 9110 — HTTP Semantics: 503 Service Unavailable](https://www.rfc-editor.org/rfc/rfc9110.html#name-503-service-unavailable)
