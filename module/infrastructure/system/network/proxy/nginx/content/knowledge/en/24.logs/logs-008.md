# Conditional Logging with map and Suppressing Unnecessary Requests

## 1. Why Do We Need Conditional Logging?

In the **NETWORK_PROXY_NGINX** module, Nginx is practiced as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, TLS/HTTPS, caching, WebSockets, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of backends. The access log helps monitor requests, HTTP statuses, processing times, and upstream responses. However, not every request needs to be recorded as a log line at the same level of detail.

A system may receive thousands of health checks per minute from load balancers, CDNs, and monitoring systems. Static assets such as images, CSS, and JavaScript can also make up the majority of access logs even though those requests normally return success. Logging everything at the same verbosity causes logs to grow rapidly, increases I/O, consumes storage, and makes investigative events harder to find.

Nginx supports **conditional logging** via the **if=** parameter on the **access_log** directive. It can be combined with the **map** directive to produce a variable deciding which requests are logged. For instance, you can skip successful health checks and static assets returning 2xx/304, while still logging failed health checks, 404 assets, and 5xx responses.

The key point is to omit only requests with low diagnostic value when alternative observability exists. Dropping all health checks can blind you to an unhealthy backend. Dropping all 2xx responses can strip away user activity and SLO data. Policies should be based on URI, status, method, and operational purpose.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish Nginx access logs from error logs.
2. Explain how `map` computes a log-decision variable.
3. Use `access_log` with `if=$variable` for conditional logging.
4. Suppress successful health checks while still logging errors.
5. Reduce logs for successful static assets and 304 responses.
6. Retain logs for 4xx, 5xx, redirects, and requests needing investigation.
7. Understand `access_log` inheritance rules across `http`, `server`, and `location`.
8. Build safe JSON access logs with `escape=json`.
9. Avoid logging tokens, cookies, sensitive query strings, and request bodies.
10. Distinguish access log conditions from `error_log` configuration.
11. Properly use buffering, flushing, and log rotation.
12. Test logging policies using `curl`, log files, and error scenarios.

## 2. How Do Access Log and Error Log Differ?

Nginx has two commonly used log types:

| Log type | Records | Examples |
| --- | --- | --- |
| Access log | Each HTTP request per configured format | Method, URI, status, client IP, request time, upstream status. |
| Error log | Events and errors during Nginx processing | Upstream connection failure, timeouts, config errors, file read/write errors. |

### 2.1. Access Log

The **access_log** directive specifies the file, format, and write options:

~~~nginx
http {
    log_format main
        '$remote_addr - $remote_user [$time_local] '
        '"$request" $status $body_bytes_sent '
        '"$http_referer" "$http_user_agent"';

    access_log /var/log/nginx/access.log main;
}
~~~

Example log line:

~~~text
203.0.113.10 - - [06/Dec/2026:10:15:30 +0700] "GET /api/items HTTP/1.1" 200 512 "-" "curl/8.0"
~~~

Access logs are typically used to count requests, analyze traffic, track status codes, measure request times and upstream response times, spot over-called endpoints, and investigate anomalous requests.

### 2.2. Error Log

The **error_log** directive configures the file and severity level:

~~~nginx
error_log /var/log/nginx/error.log warn;
~~~

Common levels, from most severe to more verbose:

- `emerg`
- `alert`
- `crit`
- `error`
- `warn`
- `notice`
- `info`
- `debug`

The chosen level logs messages at that severity and higher. For example, `warn` retains `warn`, `error`, `crit`, `alert`, and `emerg`.

`debug` requires the binary to be built with **--with-debug**; never leave `debug` enabled globally for long on high-traffic systems because log volume can become huge.

### 2.3. access_log if Does Not Control error_log

The **if=** parameter is an option of `access_log`. It is not a conditional filter for `error_log`.

~~~nginx
access_log /var/log/nginx/access.log main if=$write_access_log;
error_log /var/log/nginx/error.log warn;
~~~

An access log line may be skipped based on `write_access_log`, while the error log still operates at the `warn` level.

A request omitted from the access log can still generate an error log entry if Nginx encounters an error. Conversely, a legitimate HTTP 404 does not necessarily create an error log entry, yet can still be recorded in the access log.

## 3. How Does the map Directive Work?

The **map** directive creates a new variable based on the value of one or more source variables. It is declared in the **http** context.

Syntax:

~~~nginx
map string $variable {
    default value;
    key value;
}
~~~

Example:

~~~nginx
http {
    map $status $is_error_status {
        default 0;
        ~^[45] 1;
    }
}
~~~

- `$status` is the source variable.
- `$is_error_status` is the resulting variable.
- Statuses starting with 4 or 5 return 1.
- All other statuses return 0.

`map` does not write or skip logs directly. It only computes the variable value; `access_log if=` uses that variable to decide whether to write the log line.

### 3.1. Mapping by URI

Example identifying monitoring endpoints:

~~~nginx
map $uri $is_health_uri {
    default 0;
    /healthz 1;
    /readyz  1;
}
~~~

| URI | `is_health_uri` |
| --- | ---: |
| `/healthz` | 1 |
| `/readyz` | 1 |
| `/api/users` | 0 |
| `/healthz/details` | 0 |

Use **$uri** when you want to match the normalized URI without considering the query string. For instance, `/healthz?probe=1` still has `$uri` equal to `/healthz`.

Note that `$uri` can change after internal redirects, such as when `try_files` switches the request to another URI. If policy must rely on the original request target, consider `$request_uri`, while handling query strings carefully.

If you need to distinguish the initial request target, you can use **$request_uri**, though this variable includes the query string. Avoid putting raw query strings into logs if URLs may carry tokens or personal data.

### 3.2. Mapping by Prefix and Regex

`map` supports exact matches, prefix masks, suffix masks, and regular expressions.

~~~nginx
map $uri $is_static_uri {
    default 0;
    ~^/assets/ 1;
    ~^/images/ 1;
    ~^/fonts/  1;
}
~~~

URIs starting with `/assets/`, `/images/`, or `/fonts/` receive value `1`.

When `map` contains multiple key types, Nginx applies matching precedence: exact string, longest prefix mask, longest suffix mask, regular expressions in declaration order, then `default`. Place more specific regexes before general regexes if both could match.

### 3.3. Mapping Across Multiple Variables

The source of `map` can be a string combining multiple variables:

~~~nginx
map "$is_health_uri:$status" $write_access_log {
    default 1;
    ~^1:2[0-9][0-9]$ 0;
}
~~~

`is_health_uri` and `status` are concatenated into one value for matching. If the URI is a health endpoint and status is 2xx, `map` returns `0`; all other cases return `1`.

This combines conditions without creating multiple `if` branches inside `location`.

### 3.4. map Is Evaluated on Demand

Nginx does not necessarily evaluate every `map` for every request upon receipt. A `map` variable is typically evaluated when configuration references that variable. Thus, you can declare shared maps without building separate processing branches for every location.

`map` can only be declared in the `http` context, never directly inside `server` or `location`. To share a policy, place `map` in `http` and reference the variable in the needed servers/locations.

## 4. access_log if=: Conditional Logging

Syntax:

~~~nginx
access_log path [format [buffer=size] [gzip[=level]] [flush=time]] [if=condition];
~~~

Example:

~~~nginx
map $status $write_access_log {
    default 1;
    ~^[23] 0;
}

server {
    access_log /var/log/nginx/access.log main if=$write_access_log;
}
~~~

With `if=`, Nginx does not log the request if the condition evaluates to an empty string or `"0"`. Any non-empty value other than `"0"` enables logging.

The `if` parameter of `access_log` is available since Nginx **1.7.0**. Check your version with `nginx -v` if an older config reports an unknown parameter.

In the example, 2xx and 3xx responses are not logged; 4xx and 5xx responses are logged. This is only suitable when the real goal is dropping all success/redirect traffic. For systems tracking user behavior or SLOs, use narrower conditions combining URI and status rather than dropping all 2xx/3xx.

### 4.1. Using map Variables as Conditions

A clear pattern:

~~~nginx
map $uri $skip_access_log {
    default 0;
    /healthz 1;
    /readyz  1;
}

map "$skip_access_log:$status" $write_access_log {
    default 1;
    ~^1:2[0-9][0-9]$ 0;
}
~~~

Then:

~~~nginx
server {
    access_log /var/log/nginx/access.log main if=$write_access_log;
}
~~~

Only successful health checks are skipped. Health checks returning 404, 429, or 5xx are still logged to detect misconfiguration or unhealthy backends.

### 4.2. Condition Is Evaluated at Log Time

`$status` is the final status of the response. Therefore, a `map` combining URI and status fits access log conditions well.

If a client closes the connection before the response finishes, Nginx may record status 499. Since this status is not 2xx, the request is retained in the log under the pattern above.

### 4.3. access_log off

You can turn off the access log in a specific context:

~~~nginx
location = /healthz {
    access_log off;
    return 200 "ok\n";
}
~~~

`access_log off` turns off access logging in that context. It does not turn off the error log.

However, this also drops logs when the endpoint returns errors or behaves abnormally. If you want to skip successful health checks while keeping 5xx, use `map` and `if=` instead of `access_log off`.

## 5. Complete Example: Skipping Successful Health Checks and Successful Static Assets

This is a common policy for reverse proxies:

- Skip `/healthz` and `/readyz` health checks when status is 2xx.
- Skip requests under `/assets/`, `/images/`, and `/fonts/` when status is 2xx or 304.
- Still log failing health checks.
- Still log static assets returning 404/403/5xx.
- Still log dynamic requests, redirects, and API errors.

### 5.1. Declaring the map

~~~nginx
http {
    map $uri $low_value_uri {
        default 0;

        /healthz 1;
        /readyz  1;

        ~^/assets/ 1;
        ~^/images/ 1;
        ~^/fonts/  1;
    }

    map "$low_value_uri:$status" $write_access_log {
        default 1;

        # Skip logging only 2xx and 304 for marked URIs.
        ~^1:(2[0-9][0-9]|304)$ 0;
    }

    log_format main
        '$remote_addr [$time_iso8601] '
        '"$request_method $uri" $status '
        'bytes=$body_bytes_sent '
        'request_time=$request_time '
        'upstream=$upstream_addr '
        'upstream_status=$upstream_status '
        'upstream_time=$upstream_response_time';

    upstream application {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        server_name app.example.com;

        access_log /var/log/nginx/app-access.log main if=$write_access_log;
        error_log /var/log/nginx/app-error.log warn;

        location / {
            proxy_pass http://application;
        }
    }
}
~~~

### 5.2. Behavior Table

| URI | Status | `low_value_uri` | `write_access_log` | Outcome |
| --- | ---: | ---: | ---: | --- |
| `/healthz` | 200 | 1 | 0 | Skip log |
| `/readyz` | 204 | 1 | 0 | Skip log |
| `/healthz` | 503 | 1 | 1 | Write log |
| `/assets/app.css` | 200 | 1 | 0 | Skip log |
| `/assets/missing.css` | 404 | 1 | 1 | Write log |
| `/images/logo.svg` | 304 | 1 | 0 | Skip log |
| `/images/private.png` | 403 | 1 | 1 | Write log |
| `/api/orders` | 200 | 0 | 1 | Write log |
| `/api/orders` | 500 | 0 | 1 | Write log |
| `/login` | 302 | 0 | 1 | Write log |

### 5.3. Why Not Skip All 2xx Statuses?

API requests returning 200 are vital signals for measuring traffic, latency, and usage patterns. If all 2xx responses are skipped, logs no longer reflect successful application traffic.

A URI + status policy selectively trims logs while preserving operationally valuable requests.

### 5.4. Why Keep Failing Assets?

Static asset 404s can reveal that the frontend references deleted files, HTML and asset deployments are out of sync, a CDN/browser holds a stale manifest, `root`/`alias` is misconfigured, or someone is probing for sensitive files.

Dropping all logs under `/assets/` erases those clues. Therefore, skip only successful and 304 responses.

## 6. Mapping by Method, Status, and Endpoint

You can include method conditions if health checks are only sent via `GET`/`HEAD`:

~~~nginx
map "$request_method:$uri" $is_health_probe {
    default 0;
    "GET:/healthz"  1;
    "HEAD:/healthz" 1;
    "GET:/readyz"   1;
    "HEAD:/readyz"  1;
}

map "$is_health_probe:$status" $write_access_log {
    default 1;
    ~^1:2[0-9][0-9]$ 0;
}
~~~

With this configuration, a `POST` to `/healthz` is still logged. That is helpful if the endpoint is only defined for `GET`/`HEAD` and you want to catch clients calling the wrong method.

Do not use User-Agent as the sole signal to identify health checks because User-Agent can be spoofed by clients. URI/method and verified source networks are more trustworthy.

### 6.1. Skip Successful OPTIONS Preflights?

An API may receive many CORS `OPTIONS` preflight requests. You can skip successful preflights if other metrics track them and log reduction is needed:

~~~nginx
map "$request_method:$status" $is_successful_options {
    default 0;
    ~^OPTIONS:2[0-9][0-9]$ 1;
}
~~~

Then combine with your log-decision variable. However, if CORS is misconfigured, `OPTIONS` 4xx responses have high diagnostic value and should be retained.

### 6.2. Filtering by Virtual Host

Different policies can be crafted per server:

- Public website: skip health checks and static successes.
- API: retain most requests to analyze latency/status.
- Internal metrics endpoint: restrict access sources and trim successful logs.
- Admin portal: keep full logs per audit policy.

`map` can combine `$host` with `$uri` and `$status` to differentiate virtual hosts. Avoid a blanket policy that inadvertently drops logs for sensitive endpoints.

## 7. access_log Inheritance Rules

`access_log` can be declared in `http`, `server`, `location`, and `if in location` contexts.

Crucial rule: the `access_log` directive is inherited from a parent level if and only if the current level does not declare its own `access_log`.

Example:

~~~nginx
http {
    access_log /var/log/nginx/global.log main;

    server {
        access_log /var/log/nginx/app.log main if=$write_access_log;

        location /api/ {
            proxy_pass http://application;
        }

        location /admin/ {
            access_log /var/log/nginx/admin.log main;
            proxy_pass http://admin_backend;
        }
    }
}
~~~

- `/api/` inherits the conditional access log from the `server` level.
- `/admin/` declares its own access log, so it does not inherit the `server`-level log.
- If you want `/admin/` to write both its own file and the `app` file, declare both `access_log` directives inside that location.

Example:

~~~nginx
location /admin/ {
    access_log /var/log/nginx/app.log main if=$write_access_log;
    access_log /var/log/nginx/admin-audit.log main;

    proxy_pass http://admin_backend;
}
~~~

Both directives write the same request to two files under two different conditions. Check deliberately to avoid unnecessary duplicate logging.

### 7.1. Included Files Must Match Context Rules

If a policy is shared across multiple servers, you can put `access_log` lines into an include file and include it inside each appropriate server/location. `map` and `log_format` must be declared in the `http` context; never place them inside include files loaded inside `server` or `location`.

Splitting configuration across files does not alter directive context rules.

### 7.2. access_log off at Child Level

~~~nginx
location = /metrics {
    access_log off;
}
~~~

This location stops writing the inherited access log. If you still want to record HTTP errors or keep a separate audit log, declare the appropriate access logs instead of disabling all logging.

`access_log off` does not disable the error log and does not erase previously written logs.

## 8. JSON Access Logs and Protecting Sensitive Data

JSON logs work cleanly with collectors like Fluent Bit, Vector, Logstash, or OpenTelemetry Collector. Nginx supports `escape=json` in `log_format` to escape special characters.

Example:

~~~nginx
log_format access_json escape=json
    '{'
      '"time":"$time_iso8601",'
      '"request_id":"$request_id",'
      '"client_ip":"$remote_addr",'
      '"method":"$request_method",'
      '"uri":"$uri",'
      '"status":$status,'
      '"bytes_sent":$body_bytes_sent,'
      '"request_time":"$request_time",'
      '"upstream_addr":"$upstream_addr",'
      '"upstream_status":"$upstream_status",'
      '"upstream_response_time":"$upstream_response_time"'
    '}';
~~~

Use `$uri` instead of `$request_uri` if the query string is not needed. `$request_uri` can contain tokens or personal data sent in query parameters.

### 8.1. Data That Should Not Be Logged Directly

Avoid logging:

- `Authorization` headers.
- Cookies or session IDs.
- CSRF tokens.
- API keys.
- Passwords.
- Request bodies containing personal information.
- Query strings if they may contain tokens or sensitive details.
- Internal identifying headers if unnecessary.

Even when logs are stored internally, they may be forwarded to multiple services, backups, and operations teams. Minimize sensitive data right at the source.

### 8.2. $uri Can Still Contain Personal Data

`$uri` excludes the query string, yet the path itself may contain emails, user IDs, or identifiers. If application URLs place personal data in paths, use route templates or normalized variables rather than logging raw URIs.

For example, log the route:

~~~text
/api/users/:user_id/orders
~~~

instead of a URL containing a real user ID. This can be normalized at the gateway or application, passing a trusted route label. Do not write arbitrary regexes to strip every numeric segment, as that can erase diagnostic info.

### 8.3. escape=json Is Not Data Redaction

`escape=json` only escapes characters so data is valid inside JSON. It does not mask passwords, cookies, tokens, or personal data. Safe log fields must be chosen before formatting.

### 8.4. Version Support for escape=json

The `escape=json` option is supported since Nginx 1.11.8. For older binaries, check version docs and choose a compatible format; do not assume all legacy packages support this option.

## 9. Buffering and Gzip for Access Logs

At high request rates, logs can be buffered to reduce small filesystem writes:

~~~nginx
access_log /var/log/nginx/access.json access_json
    buffer=32k flush=5s if=$write_access_log;
~~~

- `buffer=32k`: writes logs through a 32 KB buffer.
- `flush=5s`: flushes the buffer after the configured maximum interval.
- `if=$write_access_log`: only qualifying requests enter the log.

Gzip can be used if Nginx is built with zlib support:

~~~nginx
access_log /var/log/nginx/access.json access_json
    buffer=32k gzip=5 flush=5s if=$write_access_log;
~~~

Compression reduces written volume at the cost of CPU. Benchmark before enabling on high-traffic systems.

Buffering has a trade-off: if a worker/process crashes before the buffer flushes, some recent buffered logs may not have been written to file. Do not use large buffers when audit requirements demand immediate durable writes for every event.

### 9.1. When Not to Buffer?

- Audit logs with strict durability requirements.
- Systems needing near-real-time log visibility.
- Low request volume where buffering offers no clear benefit.
- Logs being tailed by a process expecting immediate line-by-line delivery.

For business auditing, emit events from the application or a dedicated audit system with guaranteed delivery rather than relying solely on buffered access logs.

## 10. Distinguishing Access Log Suppression from Metrics

Omitting a request from the access log does not mean the request did not happen. Nginx still processes the request; the log variable only decides whether to write an access log line.

If skipping successful health checks, you still need visibility:

- External monitoring probing health endpoints.
- Load balancers tracking backend status.
- Metrics exporters collecting request/connection counters.
- Alerts when health checks fail or backends are marked unhealthy.
- Logs retaining error responses from health endpoints.

Do not use the access log as the single source of truth for all metrics. A suppression policy makes log line counts lower than actual request counts; dashboards must account for this.

## 11. Reducing Static Asset Logs While Retaining Error Signals

Static assets can account for the majority of requests. A common policy:

~~~nginx
map $uri $is_static {
    default 0;
    ~^/assets/ 1;
    ~^/images/ 1;
    ~^/fonts/  1;
}

map "$is_static:$status" $write_access_log {
    default 1;
    ~^1:(2[0-9][0-9]|304)$ 0;
}
~~~

Behavior:

- Static 200/206/204/304 responses are skipped.
- Static 403/404/5xx responses are still logged.
- Dynamic API and HTML requests are logged for all statuses.
- Static 301/302 redirects are still logged to detect cache/URL configuration issues.

If you also want to skip static redirects, expand the status group to 2xx, 3xx, or 304 per policy. Do not include all statuses in the skip group if redirects matter for diagnostics.

## 12. Reducing Health Check Logs While Still Detecting Errors

Health checks may fire every second from multiple nodes. A configuration:

~~~nginx
map $uri $is_health {
    default 0;
    /healthz 1;
    /readyz  1;
}

map "$is_health:$status" $write_access_log {
    default 1;
    ~^1:2[0-9][0-9]$ 0;
}
~~~

Readiness and liveness can be separated if they mean different things:

- Liveness: process is alive; does not necessarily check every dependency.
- Readiness: instance can accept traffic; may verify essential dependencies.
- Startup probe: whether the application has finished starting.

Nginx only filters logs by endpoint/status. Health check semantics must be designed in the application, orchestrator, or load balancer. Do not let a health endpoint return 200 just because Nginx is alive while the backend can no longer serve, if the goal is checking application readiness.

### 12.1. Do Not Rely Solely on User-Agent

A health check may send a custom User-Agent, but any other client can spoof that value. To identify probe sources, combine dedicated endpoints, trusted source networks, and load balancer policies.

## 13. Splitting Access Logs by Virtual Host and Traffic Type

Nginx allows multiple access logs in the same context:

~~~nginx
server {
    access_log /var/log/nginx/app-access.log main if=$write_access_log;
    access_log /var/log/nginx/app-json.log access_json if=$write_access_log;

    location /api/ {
        proxy_pass http://application;
    }
}
~~~

The same request can be written to multiple files. This is useful when you want one human-readable log for operations and one JSON log for analytics pipelines, though it increases I/O and disk usage.

If a location declares its own `access_log`, it does not automatically inherit `access_log` directives from the server. Declare all desired log targets explicitly.

### 13.1. Separating Security/Audit Traffic

You can dedicate a log for sensitive requests:

- `/admin/`
- `/login`
- `/oauth/`
- `/api/payment/`
- Endpoints modifying permissions or critical data.

Do not skip logging these endpoints merely because they return status 2xx. Ensure logs do not contain passwords/tokens and have proper retention and access controls.

## 14. Log Rotation and Disk Management

Conditional logging reduces generated log volume, but does not replace log rotation.

An operational system needs daily or size-based rotation, compression of old logs, retention aligned with legal/operational needs, minimal file read permissions, filesystem disk monitoring, and a reopen procedure after files are rotated.

On Linux, Nginx can reopen log files when its master process receives the `USR1` signal. Common approach:

~~~bash
sudo nginx -s reopen
~~~

Or use `logrotate` with a `postrotate` script matching your package. Confirm the actual user/process and log paths on your system before configuring.

Never delete an open log file without understanding rotation mechanics; the process will keep writing to the old file descriptor.

## 15. Common Mistakes When Using map and access_log if

### 15.1. map Placed in Wrong Context

`map` must be in `http`. Placing it in `server` or `location` causes a configuration error.

### 15.2. Unused map Variable

Declaring `map` does not change logging on its own. You must reference the variable in `access_log if=` or another directive.

### 15.3. Condition Returns an Empty String

`access_log if=` skips logging if the condition is an empty string or `"0"`. If `map` unexpectedly defaults to empty, requests will not be logged.

Use `default 1` for a write-log variable when the policy is log-by-default, returning `0` only for groups to suppress.

### 15.4. Regex Misses Due to URI/Query

If `map` uses `$uri`, the query string does not participate in matching. If `map` uses `$request_uri`, the query string does participate. Verify the source variable using temporary logs or test endpoints.

### 15.5. Location Declares Its Own access_log

A location with its own `access_log` does not inherit `access_log` from `server`. This can unexpectedly drop conditional logging or write requests twice if multiple targets are misconfigured.

### 15.6. Suppressing Too Broadly

For example, mapping `$status` to drop all 2xx loses important successful request data. Scope policies by URI, method, and status.

### 15.7. Confusing error_log with access_log

`access_log if=` does not filter `error_log`. To reduce error logs, choose an appropriate level and fix underlying error causes; do not assume `map` or `access_log` conditions also filter the error log.

## 16. Lab: Configuring Conditional Access Logs

This lab creates a local Nginx with health endpoints, static assets, and an API upstream. The goal is to confirm successful responses in the low-value group create no access log lines, while errors are still retained.

### 16.1. Diagram

~~~text
curl / monitor
      |
      v
Nginx :8080
  |       |        |
  |       |        +--> API upstream :9000
  |       |
  |       +--> static files
  |
  +--> /healthz and /readyz
      |
      v
Conditional access log
~~~

Prerequisites:

- Nginx with HTTP core/proxy modules.
- A lab static directory with at least one CSS/image file.
- A test backend at `127.0.0.1:9000`.
- Read permission on the lab Nginx access log.

### 16.2. Nginx Configuration

~~~nginx
worker_processes 1;

events {
    worker_connections 1024;
}

http {
    map $uri $low_value_uri {
        default 0;
        /healthz 1;
        /readyz 1;
        ~^/assets/ 1;
    }

    map "$low_value_uri:$status" $write_access_log {
        default 1;
        ~^1:(2[0-9][0-9]|304)$ 0;
    }

    log_format lab
        '$time_iso8601 '
        'client=$remote_addr '
        'method=$request_method '
        'uri="$uri" '
        'status=$status '
        'request_time=$request_time '
        'upstream=$upstream_addr '
        'upstream_status=$upstream_status';

    upstream lab_api {
        server 127.0.0.1:9000;
    }

    server {
        listen 127.0.0.1:8080;
        server_name localhost;

        access_log /var/log/nginx/conditional-lab.log lab if=$write_access_log;
        error_log /var/log/nginx/conditional-lab-error.log warn;

        location = /healthz {
            default_type text/plain;
            return 200 "ok\n";
        }

        location = /readyz {
            default_type text/plain;
            return 204;
        }

        location /assets/ {
            alias /srv/www/log-lab/assets/;
        }

        location /api/ {
            proxy_pass http://lab_api;
        }
    }
}
~~~

Replace `/srv/www/log-lab/assets/` with your actual lab directory. Create `app.css` to test a 200 response and request a non-existent file to test 404.

### 16.3. Validate Configuration

~~~bash
sudo nginx -t
sudo nginx -s reload
~~~

If Nginx runs with a custom config prefix, use the exact binary and config file used by the lab service.

### 16.4. Send Successful Health Checks

~~~bash
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/readyz
~~~

Both responses are 2xx. Per the `map`, `write_access_log` evaluates to `0`, so the access log skips these requests.

### 16.5. Send Successful and Failing Static Asset Requests

~~~bash
curl -i http://127.0.0.1:8080/assets/app.css
curl -i http://127.0.0.1:8080/assets/missing.css
~~~

- `app.css` returns 200 and is not logged.
- `missing.css` returns 404 and must be logged.

### 16.6. Send API Request

~~~bash
curl -i http://127.0.0.1:8080/api/ping
~~~

The API request has `low_value_uri` equal to `0`, so it is logged regardless of status. Test both 200 and 500 responses from the backend.

### 16.7. Read the Access Log

~~~bash
sudo tail -n 50 /var/log/nginx/conditional-lab.log
~~~

Confirm:

- No successful `/healthz` or `/readyz`.
- No `/assets/app.css` with status 200.
- `/assets/missing.css` with status 404 is present.
- `/api/ping` requests are present.
- Error log continues working independently.

### 16.8. Try Modifying the Policy

Add a `/metrics` endpoint to `map` and send 200/500 requests. Confirm only the chosen responses are skipped. Do not use `access_log off` if you want to retain error logs for that endpoint.

## 17. Troubleshooting

| Symptom | Possible cause | Check |
| --- | --- | --- |
| No access logs for any request | `map` returns `0`/empty or `access_log if` uses wrong variable | Check `map` default and `if` condition. |
| Failing health checks still missing from log | Policy drops entire URI or location uses `access_log off` | Combine URI with status and keep 4xx/5xx. |
| Static 404 not logged | Regex drops all `/assets/` | Skip only 2xx/304 statuses for static URIs. |
| API 200 missing from log | `map` drops all 2xx | Narrow conditions by URI/method. |
| Requests logged twice | Multiple `access_log` directives or inheritance/declarations across contexts | Check `nginx -T` and include files. |
| Location does not use expected log format | Location declares its own `access_log`, overriding parent inheritance | Declare full `access_log` in location. |
| `unknown directive map` | `map` placed outside `http` context or unsuitable binary/build | Check context and `nginx -V`. |
| `unknown parameter if` | Nginx version too old or syntax error | Check `nginx -v` and version docs. |
| JSON log fails to parse | Missing `escape=json` or field contains special chars | Use `escape=json` and check version. |
| Log contains tokens in URL | Logging `$request` or `$request_uri` containing query | Use `$uri` or normalized route label. |
| Health checks vanish from all observability | Dropped access log without metrics/probe monitoring | Add independent metrics and alerts. |
| Error log still contains health check lines | `access_log if` does not control `error_log` | Configure `error_log` level and fix error source if needed. |
| Buffered logs do not appear immediately | Buffer not full / flush interval not reached | Check `buffer`/`flush` or omit buffering in lab. |
| Old log keeps receiving data after rotation | Nginx did not reopen file after rotate | Use `nginx -s reopen` or proper `postrotate`. |
| `map` does not match URI with query | Using `$uri` so query is ignored | Confirm intent; use `$request_uri` carefully if needed. |
| `map` matches wrong branch due to broad regex | General regex placed before specific regex | Place specific regexes first and test edge-case URIs. |

### Diagnostic Procedure

1. Run `nginx -T` to confirm the actual loaded configuration.
2. Identify which server/location handles the request.
3. Check the `map` source variables: `$uri`, `$status`, method, or host.
4. Check the `map` output value via a temporary log or test endpoint.
5. Check `access_log if=$variable` in the effective context.
6. Check whether the location has its own `access_log` or `access_log off`.
7. Test 2xx, 304, 3xx, 4xx, 5xx, and 499 if possible.
8. Check the error log separately; do not infer from the access log.
9. Check buffering and log rotation.
10. Check whether logs contain query strings, cookies, or sensitive credentials.
11. Compare request counts against metrics/monitoring since suppressed requests are still processed.
12. Expand suppression policies only after verifying impact on investigative capability.

## 18. Pre-Production Checklist

- Clearly identify which requests have low log value and why.
- Use `map` in the `http` context.
- Use `access_log if=$variable` instead of complex rewrite branches.
- Set `default 1` so logging remains on by default in opt-out policies.
- Suppress only successful health checks; retain 4xx/5xx errors.
- Suppress only static 2xx/304 if replacement metrics exist and keep 404/5xx.
- Do not suppress all API 2xx if needed to measure usage/SLOs.
- Verify `access_log` inheritance rules across `server`/`location`.
- Verify whether `access_log off` is genuinely necessary.
- Keep `error_log` operating independently.
- Never log `Authorization`, `Cookie`, session IDs, CSRF tokens, or sensitive request bodies.
- Use `escape=json` when emitting JSON logs and verify version support.
- Evaluate `buffer`/`flush` and log rotation.
- Have replacement metrics/alerts for suppressed request groups.
- Test 2xx, 304, 3xx, 4xx, and 5xx status codes.
- Compare actual request counts with log line counts before and after rollout.
- Ensure the policy can be rolled back by switching `map` back to default logging.

## 19. Exercises and Self-Check Questions

### Exercise 1. Suppressing Successful Health Checks

Write a `map` so `/healthz` and `/readyz` with status 2xx are not written to the access log, while status 503 is still logged. Explain why not to use `access_log off`.

### Exercise 2. Suppressing Static Assets

A website serves CSS, JavaScript, images, and fonts under `/assets/`, `/images/`, and `/fonts/`. Write a `map` suppressing 2xx and 304 statuses for these prefixes while retaining 404 and 5xx.

### Exercise 3. Keeping API Successes

An API must log every response to measure usage and latency. Combine the static asset policy with the API so 200 API responses are still logged.

### Exercise 4. Distinguishing access_log and error_log

A `/healthz` request returns 503 while its access log is skipped. What might the error log still record? Explain why `access_log` conditions do not affect `error_log`.

### Exercise 5. Inheritance Rules

A server declares a conditional `access_log`. A location declares its own `access_log`. Describe which log takes effect and how to write to both files if needed.

### Exercise 6. Protecting Data in Logs

An application passes access tokens in query strings. Why can logging `$request_uri` expose tokens? Propose an alternative format and route normalization approach.

### Exercise 7. Mapping by Method

Only `GET`/`HEAD` requests to health endpoints should be skipped on status 2xx. Write a `map` combining method and URI, then combine with status.

### Exercise 8. JSON Logging

Write a JSON `log_format` including `time`, `request_id`, client IP, method, URI, status, request time, and upstream status. Do not log raw cookies, authorization, or query strings.

### Exercise 9. Buffering

A high-traffic system uses `buffer=32k flush=5s` on its access log. Explain the I/O benefits and the risk if a worker crashes before the buffer flushes.

### Exercise 10. Testing the Policy

Design a test matrix including health 200/503, asset 200/404, API 200/500, and redirect 302. Predict which requests produce access log lines.

### Self-Check Questions

1. How do access logs and error logs differ?
2. In which context is the `map` directive declared?
3. What is the variable produced by `map` used for?
4. For which condition values does `access_log if=` skip logging?
5. Why should `default 1` be set for a write-log variable?
6. How does `$uri` differ from `$request_uri`?
7. Why can query strings leak tokens into logs?
8. How do you skip 2xx health checks while still logging 503?
9. Why should you avoid suppressing all API 2xx statuses?
10. Why should static 404s be retained?
11. Does `access_log off` turn off `error_log`?
12. How does `access_log` in a location affect inheritance?
13. Can multiple `access_log` directives be declared in one context?
14. What does `escape=json` do?
15. Does `escape=json` mask tokens or cookies?
16. How do `buffer` and `flush` reduce I/O?
17. Why can buffering lose some unflushed logs?
18. How does Nginx reopen log files?
19. Can `map` replace authorization or a WAF?
20. Why are replacement metrics needed for requests omitted from access logs?

## 20. Key Takeaways

- **access_log** records HTTP requests; **error_log** records events/errors during Nginx processing.
- **map** creates variables from URI, status, method, host, or combinations of variables; this directive must reside in the `http` context.
- **access_log if=$variable** logs requests when the condition is non-empty and not `"0"`; an empty condition or `"0"` skips logging.
- `$uri` and `$status` can be combined to skip successful health checks and 2xx/304 static assets while keeping errors.
- Do not skip all 2xx if you need to measure API usage, latency, or SLOs.
- `$uri` omits the query string; `$request_uri` holds the original request target with query string and may contain sensitive data.
- `access_log off` disables the access log in that context; it does not disable the error log.
- `access_log` is inherited from the parent level if the current level does not declare its own `access_log`.
- Multiple `access_log` directives can send requests to multiple destinations, though unintended duplication must be avoided.
- `escape=json` escapes strings in JSON logs; it does not redact tokens, cookies, or personal data.
- `access_log if=` does not apply to `error_log`; the two logging systems require separate policies.
- `buffer`/`gzip` can reduce I/O/storage but increase CPU and introduce durability timing trade-offs.
- Conditional logging does not reduce the number of requests Nginx handles; it only reduces access log lines. Replacement metrics/monitoring are needed for suppressed groups.
- Before production, test multiple status codes, confirm location inheritance, protect sensitive data, and prepare a rollback policy.

### Official Documentation for Cross-Reference

- Nginx — ngx_http_log_module (`access_log`, `log_format`, `if`, `buffer`, `gzip`, `flush`): https://nginx.org/en/docs/http/ngx_http_log_module.html
- Nginx — ngx_http_map_module (`map`, map matching priority): https://nginx.org/en/docs/http/ngx_http_map_module.html
- Nginx — Core functionality (`error_log`): https://nginx.org/en/docs/ngx_core_module.html#error_log
- Nginx — Beginner's Guide (access and error logs): https://nginx.org/en/docs/beginners_guide.html
- Nginx — Command-line switches (`reopen`): https://nginx.org/en/docs/switches.html

Hostnames, URIs, statuses, log paths, and buffer values in examples are illustrative. Before production, verify your exact Nginx version, that `map` is loaded in the `http` context, `access_log` inheritance at each location, and reconcile request counts with metrics before suppressing any log group.
