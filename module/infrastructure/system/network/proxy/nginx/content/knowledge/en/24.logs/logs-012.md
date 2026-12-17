# Masking Sensitive Data and Restricting Logging of Tokens, Cookies, or Secret Queries

Nginx logs help identify which virtual host, location, or upstream a request hit, how long it took, and what status it ended with. Yet access logs and error logs can also become credential leaks if configured to record raw request lines, query strings, or headers. A single log line containing an access token, session cookie, API key, or password reset code can be replicated into centralized platforms, dashboards, exports, and backups with retention far outliving the original request.

The core principle is to **log only operationally necessary data, prefer an allowlist of safe fields, and never log secret values**. Nginx provides `log_format`, request variables, `map`, `access_log` conditions, and escape modes to build structured logs. However, stripping query strings from the access log does not automatically redact everywhere: error logs, debug logs, upstreams, applications, CDNs, tracing, and log collectors must also be controlled.

This lesson belongs to the **Logs** chapter of the `NETWORK_PROXY_NGINX` module. The module practices configuring Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; content extends to caching, WebSockets, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of backends. The focus here is **masking sensitive data and restricting logging of tokens, cookies, or secret queries**.

After studying this, you will be able to:

- Identify where Nginx may record request URIs, query strings, and headers.
- Distinguish `$request`, `$request_uri`, `$uri`, `$args`, and `$arg_name`.
- Design an allowlist-based `log_format` and use `escape=json`.
- Use `map` to record credential presence/absence instead of logging values.
- Normalize routes so tokens or sensitive IDs in paths are not logged.
- Filter health checks and special endpoints while preserving audit requirements.
- Recognize the limits of access log redaction regarding error/debug logs.
- Control logging at upstreams, applications, CDNs, APMs, and log collectors.
- Operate rotation, retention, access permissions, and data-leak testing.

## 1. Why Can Logs Leak Secrets?

An HTTP request often carries information helpful for diagnostics, yet some of that information grants access or identifies users. When logged verbatim, logs become a persistent copy of sensitive data.

### 1.1. Types of Data to Avoid Logging

| Data | Example | Risk when logged |
| --- | --- | --- |
| Access token | `Authorization: Bearer eyJ...` | Log readers can replay the token as a credential |
| Session cookie | `Cookie: session=...` | Can hijack login sessions while the cookie remains valid |
| API key | `X-API-Key: ...` | Allows calling APIs under the service/client identity |
| Refresh token | `refresh_token=...` | Can mint long-lived access sessions |
| Password | `password=...` | Directly exposes authentication secrets |
| Reset/verification token | `/reset/abc123...` or `?code=...` | Can hijack password resets or verification |
| OAuth authorization code | `?code=...` | Can be exchanged for tokens under matching conditions |
| Signed URL | `?signature=...&expires=...` | Grants permission to download files or access resources |
| Personal data | email, phone number, address, identifier | Increases privacy risk and incident blast radius |
| Request body contents | payment details, forms, personal data | Can leak large volumes of sensitive data |

Not every field is a secret, yet personal data still requires minimization and capped retention. Even a single ID that is not a credential can identify users when combined with timestamp, IP, and route.

### 1.2. Why Are Logs Riskier Than Short-Lived Requests?

A credential inside a request might expire or apply to a single session. Once written to logs, copies can persist across many places:

- Access/error log files on each Nginx node.
- Container `stdout`/`stderr` and runtime logs.
- Host log collection agents.
- Centralized log systems, indices, and exports.
- Alerts, dashboards, tickets, chat messages, or screenshots.
- Snapshots, backups, and long-term archives.
- Application logs, tracing, APM, or WAFs before/after Nginx.

Therefore, masking data in a single dashboard does not fix secrets already written to source files and shipped to collectors. Prevent logging at the source, then audit every downstream consumer.

### 1.3. What Questions Do Operational Logs Need to Answer?

Typically, to diagnose a reverse proxy, operators need:

- Request timestamp.
- Request ID for correlation between Nginx and backends.
- Virtual host or server name.
- Normalized route without tokens/path secrets.
- HTTP method and status.
- Processing time at Nginx and upstream.
- Bytes sent/received.
- Selected upstream and upstream status if needed.
- Limiter/cache states or select technical headers.

Most of these questions can be answered without logging `Authorization`, `Cookie`, API keys, or entire query strings. Define each field's purpose before adding it to a log format.

## 2. Nginx Variables That May Contain Secret Queries or Headers

Nginx provides convenient variables, yet some contain full client-supplied data. Picking the wrong variable in `log_format` is a common cause of token leaks.

### 2.1. Distinguishing Request and URI Variables

| Variable | Content | May contain query string? |
| --- | --- | --- |
| `$request` | Request line, e.g. `GET /items?token=abc HTTP/1.1` | Yes |
| `$request_uri` | Original request URI, preserving query string | Yes |
| `$uri` | Current normalized URI, excluding query string | No |
| `$args` | Current query string | Yes |
| `$arg_name` | Value of query parameter named `name` | Yes, the parameter value itself |
| `$request_method` | HTTP method | No |
| `$server_name` | Configured server name | No, usually more stable than `$host` |
| `$host` | Host from request line/`Host` header or server name | No query, yet client-supplied data |

Example request:

```http
GET /v1/orders/123?access_token=secret&view=full HTTP/1.1
Host: api.example.com
```

Illustrative values:

- `$request` contains the full request line, including the query.
- `$request_uri` is `/v1/orders/123?access_token=secret&view=full`.
- `$uri` is `/v1/orders/123`.
- `$args` is `access_token=secret&view=full`.
- `$arg_access_token` is `secret`.

If `log_format` includes `$request` or `$request_uri`, query tokens can be logged directly. Logging `$args` or `$arg_access_token` logs the secret as well.

### 2.2. Header Variables

Nginx exposes `$http_name` variables for corresponding request headers. Examples:

- `$http_authorization`
- `$http_cookie`
- `$http_x_api_key`
- `$http_proxy_authorization`
- `$http_x_forwarded_for`
- `$http_referer`
- `$http_user_agent`

Several headers routinely hold credentials or sensitive data. Never dump all `$http_*` into logs for convenience. `$http_referer` can also contain the source page's URL and query; User-Agent can contain device info or application-added identifiers.

Cookies can hold multiple values where a single session cookie suffices for session hijacking. Do not log partial cookies by slicing strings assuming the remainder is safe; cookie names, structure, and length can still leak information.

### 2.3. Response Header Variables

`$sent_http_*` variables read headers Nginx sends to the client, such as `$sent_http_set_cookie`. Never log full `Set-Cookie` headers because they can contain session IDs, CSRF tokens, or privacy attributes. If you need to verify whether a cookie was set, log a present/absent state or allowlisted cookie names—never values.

### 2.4. $uri Is Safer Than $request_uri, Yet Not Absolutely Safe

`$uri` strips the query string, avoiding secrets placed in queries. However, applications may place tokens inside paths:

- `/password-reset/<token>`
- `/invite/<secret>`
- `/download/<signed-id>`
- `/users/<email>`

For these routes, logging `$uri` still leaks secrets. Map URIs to normalized route templates/route names or skip detailed logging for sensitive endpoints per approved policy.

### 2.5. Do Not Log Request Bodies at Nginx as a Default Diagnostic Practice

Standard access logs do not record request bodies. Never arbitrarily enable modules or middleware to log bodies for debugging, because bodies can hold passwords, payment data, personal information, and uploaded files. If body inspection is strictly required, use test environments, synthetic data, restricted access, and separate approval workflows; never make body logging a production default.

## 3. Designing an Allowlist-Based Log Format

A safe log format starts with "which fields are genuinely required?" instead of adding every available variable. Place clearly justified fields on an allowlist and drop unnecessary ones.

### 3.1. Avoid combined Log Format When Data Control Matters

A simple config might use:

```nginx
access_log /var/log/nginx/access.log combined;
```

The `combined` format normally logs `$remote_addr`, `$remote_user`, `$time_local`, `$request`, `$status`, `$body_bytes_sent`, `$http_referer`, and `$http_user_agent`. Note that `$request` can contain query strings, and `$remote_user` can contain Basic authentication usernames.

When systems carry tokens or query secrets, define a custom format and exclude unnecessary request/header variables.

### 3.2. Minimal JSON Log

Example:

```nginx
http {
    log_format safe_json escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"server":"$server_name",'
        '"method":"$request_method",'
        '"route":"$uri",'
        '"status":"$status",'
        '"bytes_sent":"$body_bytes_sent",'
        '"request_time":"$request_time",'
        '"upstream_status":"$upstream_status",'
        '"upstream_time":"$upstream_response_time"}';

    access_log /var/log/nginx/access-safe.jsonl safe_json;
}
```

This format omits `$request`, `$request_uri`, `$args`, `$arg_*`, `$http_authorization`, and `$http_cookie`. JSON escaping ensures variable values follow JSON string rules, preventing quotes or control characters from breaking log structure.

Values are quoted so variables that may be empty or contain hyphens still produce valid JSON. Analytics pipelines can cast `status`, `bytes_sent`, and timings to numbers upon ingestion.

`$request_id` exists since Nginx 1.11.0; the `escape=json` option of `log_format` exists since Nginx 1.11.8. Check your binary version before deploying; on older versions, choose compatible formats/collectors rather than dropping escaping without assessing log injection risk.

### 3.3. Why Use server_name Instead of host?

`$server_name` reflects the server name configured in Nginx. `$host` can originate from the client-sent request. When the goal is grouping by configured virtual host, `$server_name` is more stable and easier to control.

If logging the client-requested hostname is required, verify whether it is truly needed; hostname is not a credential, yet it remains untrusted input. Use `escape=json` and never interpolate it into log queries or shell commands unsafely.

### 3.4. Logging Route Templates Instead of Raw Paths

Use `map` in the `http` context to map URIs to route labels:

```nginx
http {
    map $uri $log_route {
        default "[unclassified]";
        ~^/api/v1/users/[0-9]+$ "/api/v1/users/{id}";
        ~^/api/v1/orders/[0-9]+$ "/api/v1/orders/{id}";
        ~^/password-reset/[^/]+$ "/password-reset/{token}";
        ~^/invite/[^/]+$ "/invite/{token}";
        /healthz "/healthz";
    }

    log_format safe_json escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"route":"$log_route",'
        '"method":"$request_method",'
        '"status":"$status"}';
}
```

For password-reset or invite routes, logs record only the template and never store path tokens. Route templates should stay aligned with the application router to avoid creating too many labels or misclassifying routes.

If `map` only matches selected routes and outputs `[unclassified]` for the rest, logs reduce path PII exposure at the cost of diagnostic granularity. Add safe route labels according to operational needs.

### 3.5. Logging Credential Presence, Not Values

In some situations, operators need to know whether a request sent `Authorization`, cookies, or an API key. Use `map` to convert values into states:

```nginx
http {
    map $http_authorization $auth_state {
        default "present";
        "" "absent";
    }

    map $http_cookie $cookie_state {
        default "present";
        "" "absent";
    }

    map $http_x_api_key $api_key_state {
        default "present";
        "" "absent";
    }

    map $arg_access_token $query_token_state {
        default "present";
        "" "absent";
    }

    map $arg_code $oauth_code_state {
        default "present";
        "" "absent";
    }

    log_format safe_json escape=json
        '{"request_id":"$request_id",'
        '"auth":"$auth_state",'
        '"cookie":"$cookie_state",'
        '"api_key":"$api_key_state",'
        '"query_token":"$query_token_state",'
        '"oauth_code":"$oauth_code_state"}';
}
```

`map` emits only `present` or `absent`; token/cookie values never enter the log. If the application uses other secret parameter names such as `signature`, `session`, `refresh_token`, or `password`, review and add matching state flags as needed.

Do not log hashed token values without a clear justification. Hashed tokens can still enable user correlation, dictionary attacks against weak secrets, or cross-system linkage. Prefer presence states or non-authenticating request IDs.

### 3.6. JSON Escaping Is Not Redaction

`escape=json` protects JSON structure and handles special characters in logged values. It **does not mask** tokens, cookies, emails, or query strings. If `$http_authorization` is logged, JSON escaping merely turns it into a valid JSON string with the secret intact.

Redaction must be achieved by omitting secret variables, mapping to safe states, or suppressing fields/routes. Escaping and redaction solve two different problems.

### 3.7. Do Not Log All Request Headers

Avoid formats like:

```nginx
# Do not use in production:
log_format unsafe '$request $http_authorization $http_cookie $args';
```

Some logging middleware or custom modules also log all request headers/bodies. Audit Nginx config, applications, WAFs, tracing agents, and upstream reverse proxies to ensure no other layer records credentials after Nginx redacts them.

## 4. Handling Query Strings and URLs Containing Secrets

Query strings are commonly used for filters, pagination, and tracking, yet are frequently misused to pass tokens, verification codes, or signed URLs. URLs can end up in access logs, error logs, browser history, `Referer`, and telemetry.

### 4.1. Do Not Put Credentials in Query Strings

Prefer passing credentials in the `Authorization` header or cookies with appropriate attributes rather than URL queries. URLs get copied, bookmarked, cached, logged in proxies, and leaked via `Referer`.

Avoid placing the following values in query strings whenever possible:

- Access/refresh tokens.
- API keys or session IDs.
- Passwords or OTP codes.
- OAuth authorization codes.
- Password reset/invitation tokens.
- Signed URLs or access-granting signatures.
- Unnecessary personal data.

If a protocol forces signed query parameters, minimize validity lifetimes, restrict permissions, avoid logging full URLs, and ensure CDNs/analytics strip those parameters too.

### 4.2. Do Not Log $args or $request_uri

In production log formats, avoid:

```nginx
# Avoid:
log_format unsafe '$request_uri';
log_format unsafe_args '$args';
```

Use `$uri` or a normalized route label:

```nginx
log_format safer '$time_iso8601 "$request_method $uri" $status';
```

Still, `$uri` can contain sensitive data in paths. For routes carrying tokens, use `map` to log route templates or omit detailed paths.

### 4.3. Query Parameters for Diagnostics

If specific non-sensitive query parameters like `page` or `sort` must be logged, select only parameters with strict schemas and bounded values:

```nginx
http {
    map $arg_page $safe_page {
        default "other";
        ~^[0-9]{1,4}$ $arg_page;
    }

    map $arg_sort $safe_sort {
        default "default";
        "created_at" "created_at";
        "name" "name";
    }

    log_format safe_json escape=json
        '{"route":"$log_route",'
        '"page":"$safe_page",'
        '"sort":"$safe_sort",'
        '"status":"$status"}';
}
```

`map` allows only page numbers up to four digits and two known sort values. All other inputs become default labels.

Do not log free-form parameters such as `q`, `search`, `email`, `code`, `token`, or `filter` merely because they help debugging; they can hold personal info or secrets.

### 4.4. Avoid Logging Full URLs in Error Messages and Telemetry

Even when the access log uses `$uri`, some error log messages can record the request line or URI during upstream failures or request parsing errors. Application exceptions, tracing span names, and APM URL capture may also store full URLs. Standard Nginx access logs do not record request bodies; body logging usually comes from extra modules, middleware, or debug instrumentation.

Configure every layer to normalize routes or strip sensitive query parameters. Because Nginx error logs cannot be customized with `log_format` redaction, the most durable defense is keeping secrets out of URLs at the client/application level and restricting error log access and retention.

## 5. Masking Authorization, Cookie, and API Key Headers

Nginx has no global directive that automatically scrubs all secrets from every log format. The cleanest approach is never referencing raw header variables in `log_format`, logging only presence states or allowlisted metadata.

### 5.1. Authorization

Do not log:

```nginx
# Unsafe:
log_format unsafe '$http_authorization';
```

If you need to know whether a request included authentication:

```nginx
map $http_authorization $auth_state {
    default "present";
    "" "absent";
}
```

Log `$auth_state` in the access log. Never log Bearer tokens, Basic credentials, or raw authorization schemes/values.

### 5.2. Cookies and Sessions

Do not log:

```nginx
# Unsafe:
log_format unsafe '$http_cookie';
```

Use a presence state:

```nginx
map $http_cookie $cookie_state {
    default "present";
    "" "absent";
}
```

If you need to check whether a specific cookie was sent, Nginx exposes `$cookie_name`. Use it only to map to `present`/`absent`, never to log its value:

```nginx
map $cookie_session $session_cookie_state {
    default "present";
    "" "absent";
}
```

Never log shortened session cookies or partial prefixes. Partial tokens can still aid correlation or attacks when combined with other data.

### 5.3. API Keys and Custom Credential Headers

Headers such as `X-API-Key`, `X-Auth-Token`, `X-Internal-Key`, or organization-specific headers must be treated as credentials. Map them to states or credential types:

```nginx
map $http_x_api_key $api_key_state {
    default "present";
    "" "absent";
}

map $http_x_internal_key $internal_key_state {
    default "present";
    "" "absent";
}
```

Do not assume only `Authorization` holds secrets. Maintain an inventory of sensitive headers per API contract and update it whenever applications add new authentication headers.

### 5.4. Forwarded Headers and Client Addresses

`X-Forwarded-For`, `Forwarded`, `X-Real-IP`, and `Referer` can carry client-supplied data. IPs may be personal data under organizational policy; `Referer` can carry query strings from originating pages.

Log client addresses only with clear security/operational justification and appropriate retention. When Nginx sits behind load balancers, configure Real IP to trust only known proxies. Never treat raw `X-Forwarded-For` as trusted identity or log the full proxy chain unnecessarily.

### 5.5. Request Bodies and Response Headers

Standard Nginx access logs do not log bodies. Keep it that way in production. Avoid enabling debug modules or custom scripts that dump bodies into error logs.

Likewise, never log `Set-Cookie`, response authorization headers, or arbitrary response payloads. If you must confirm whether the application issued a session cookie, log only a `set_cookie=present` flag at a layer capable of handling it safely—never log the cookie value.

## 6. Filtering Routes and Requests That Need No Detailed Logging

Some requests can be skipped from access logs or logged solely as route labels, subject to audit, security, and investigative requirements.

### 6.1. Omitting Health Checks from Access Logs

Health checks run at high frequency and carry little per-request diagnostic value. Use `map` and `access_log` conditions:

```nginx
http {
    map $uri $loggable {
        default 1;
        /healthz 0;
        /readyz 0;
    }

    log_format safe_json escape=json
        '{"time":"$time_iso8601","route":"$uri","status":"$status"}';

    server {
        access_log /var/log/nginx/access.jsonl safe_json if=$loggable;
    }
}
```

The `if=` condition of `access_log` exists since Nginx 1.7.0 and only decides whether to write the access log entry. It does not block requests, alter responses, or disable error logs.

If health checks require auditing or uptime tracking, maintain dedicated metrics/monitors rather than writing every line to the access log.

### 6.2. Sensitive Routes: Use Route Templates

Map example:

```nginx
map $uri $log_route {
    default "[unclassified]";
    ~^/api/v1/users/[^/]+$ "/api/v1/users/{id}";
    ~^/password-reset/[^/]+$ "/password-reset/{token}";
    ~^/invite/[^/]+$ "/invite/{token}";
}
```

Log route labels instead of raw paths. When routes embed tokens in paths, templates must replace tokens with fixed placeholders.

### 6.3. When to Use access_log off?

You can disable access logging for locations handling particularly sensitive data when another secure audit channel exists:

```nginx
location = /internal/secret-callback {
    access_log off;
    proxy_pass http://callback_backend;
}
```

However, `access_log off` disables only the access log in that scope. The error log can still record request details on failures. Turning off access logs also reduces investigative visibility and may conflict with audit requirements. Never rely on it as the sole fix for secrets in URLs; fix data transmission design and ensure logs at every tier are handled properly.

### 6.4. Conditional Logging Is Not Redaction

`access_log ... if=$loggable` only chooses whether to write a line. It does not scrub tokens from lines when the condition evaluates true. Redaction still belongs in `log_format`/`map` or a purpose-built log processing layer.

### 6.5. access_log Inheritance

When a location declares `access_log`, parent-level configuration is no longer inherited under Nginx rules. When using multiple log files or filters, check `nginx -T` to confirm locations do not accidentally re-enable an unsafe format or drop critical audit logs.

## 7. Error Logs, Debug Logs, and Other Layers

Access logs can follow an allowlist design, yet error logs are generated by Nginx in error contexts and do not share `log_format`. Therefore, never assume access log redaction protects error logs as well.

### 7.1. Error Logs Can Contain Request Details

Certain upstream or request errors can log:

- Client address.
- Server name.
- Request line or URI.
- Upstream address.
- Host.
- Details of request/response read/write errors.

If a token sits in a query or path, an error message can inadvertently include that URL. Keep secrets out of URLs and restrict error log access permissions and retention.

### 7.2. Do Not Leave Debug Logs Enabled Long-Term

Debug logs record substantially more detail than standard error logs. Some builds require `--with-debug`, and debugging can be scoped by client address via `debug_connection`.

Enable debugging only for short intervals, restrict source addresses, use test data, and disable immediately after investigating. Never enable debug logging broadly in production carrying real credentials.

### 7.3. Access Log map Cannot Scrub Error Logs

`map` computes variables for configuration directives; it does not alter error message strings emitted by Nginx. Never assume mapping `$request_uri` to a route template alters request URIs inside error logs.

If error logs risk capturing sensitive URLs, the primary fix is eliminating secrets from URLs on the client/API side. Collector-pipeline filtering/redaction can act as defense-in-depth, yet never rely on collectors to make URL-embedded secrets safe.

### 7.4. Check Upstream and Application Logs

Nginx forwards requests to backends; backends may log request URIs, `Authorization`, cookies, or query strings. Safe access logging at the gateway does not stop applications from logging secrets.

Audit these locations:

- Framework HTTP access logs.
- Request/response logging middleware.
- Exception stack traces and error handlers.
- ORM/SQL query logs with sensitive parameters.
- APM agents and distributed tracing span attributes.
- WAFs, API gateways, CDNs, and load balancers.
- Log collectors, indexing pipelines, alerts, and dashboards.

Configure redaction at the source wherever tools support it. Disable unnecessary header/body capture in APM and tracing.

### 7.5. Header Forwarding Is Not Redaction

`proxy_set_header` controls headers sent to upstreams. It does not remove headers from access logs and does not mask headers inside application logs.

If the backend needs `Authorization` to authenticate, continue forwarding the header per contract without logging its value. Never strip credentials from requests just to clean logs if doing so breaks authentication.

### 7.6. If Secrets Already Appeared in Logs

When credentials are discovered in logs:

1. Identify which secrets, systems, and time ranges are affected.
2. Restrict access and stop sharing exports/dashboards containing secrets.
3. Revoke or rotate credentials if still valid and exposed to access risk.
4. Identify every file, index, backup, and replica that ingested the data.
5. Follow organizational incident/data-handling procedures to purge or expire stored copies per policy.
6. Fix logging configuration across every generating tier and verify with synthetic data.
7. Re-verify after deployment to ensure secrets no longer appear.

Never delete a single line from a dashboard and declare the incident closed; copies and indices often persist elsewhere.

## 8. Log Pipeline, Rotation, and Access Permissions

Protecting logs spans everything from Nginx writing to disk through storage and readers.

### 8.1. File Permissions

Log files should be readable only by authorized operations users/groups. Avoid world-readable permissions or placing log files inside web roots. Log directories also require tight permissions so unprivileged users cannot replace or symlink files.

Verify owner, group, and mode after installing or changing log paths. In containers, verify volume mount permissions and the worker user.

### 8.2. Log Rotation

Nginx holds open file descriptors to active logs. When `logrotate` renames a file, instruct master/workers to reopen new log files:

```bash
nginx -s reopen
```

Specify the exact config/PID file of the running instance. Rotating without reopening leaves Nginx writing to the renamed file, causing collectors to miss new logs or disk usage to remain high.

A `logrotate` rule must include `postrotate` sending `USR1` to the master process appropriately for the system. Avoid using `copytruncate` by default when rename + reopen is available; `copytruncate` can drop or duplicate lines during copying.

### 8.3. Containers and Orchestrators

In containers, a common pattern is writing access/error logs to `stdout`/`stderr` for the runtime or node agent to collect. Avoid writing large local files inside containers while simultaneously capturing `stdout` unless managing two copies intentionally.

Verify rotation policies in Docker/container runtimes, Kubernetes node logging agents, and log backends. Cap sizes and retention so logs cannot exhaust node disks.

### 8.4. Retention and Deletion

Set retention according to operational need, security requirements, and organizational regulations. Do not keep logs indefinitely simply because storage is cheap. Define separate retention windows for access logs, error logs, security events, and audit logs if their purposes differ.

When purging logs that exposed secrets, account for indices, replicas, exports, backups, and archives. Deletion processes must match data policies and actual storage backends.

### 8.5. Secure Log Transport

When shipping logs to centralized systems:

- Use TLS/mTLS or platform transport security.
- Authenticate agents/collectors.
- Scope read permissions by team and environment.
- Never allow public dashboards to read raw logs.
- Audit log access and exports when needed.
- Enforce secondary redaction at the collector as defense-in-depth.
- Never paste logs containing credentials into tickets, chat, or email for troubleshooting.

### 8.6. Buffering and Log Loss

Nginx can buffer access logs to reduce disk writes:

```nginx
access_log /var/log/nginx/access.jsonl safe_json buffer=32k flush=5s;
```

Buffering improves write throughput, yet buffered entries may be lost if the process terminates abruptly before flushing. Choose flush intervals based on durability requirements and load. Avoid buffering if immediate record delivery is required without verified persistence behavior.

## 9. Lab: Creating Safe Logs and Verifying Secrets Do Not Leak

This lab spins up an isolated Nginx on loopback. An example endpoint accepts fake query tokens and fake `Authorization`/cookies; the access log records only route templates and credential presence states. The goal is confirming logs contain no secret values while requests still succeed.

The lab runs on a Linux VM/container with Nginx and `curl`. Use only fake tokens—never real credentials.

### 9.1. Create Directories and Log Path

```bash
mkdir -p safe-log-lab/logs
```

### 9.2. Create Nginx Configuration

Create `safe-log-lab/nginx.conf`:

```nginx
worker_processes 1;
pid logs/nginx.pid;
error_log logs/error.log warn;

events {
    worker_connections 256;
}

http {
    map $uri $log_route {
        default "[unclassified]";
        ~^/api/v1/users/[^/]+$ "/api/v1/users/{id}";
        ~^/password-reset/[^/]+$ "/password-reset/{token}";
        /healthz "/healthz";
    }

    map $http_authorization $auth_state {
        default "present";
        "" "absent";
    }

    map $http_cookie $cookie_state {
        default "present";
        "" "absent";
    }

    map $http_x_api_key $api_key_state {
        default "present";
        "" "absent";
    }

    map $arg_access_token $query_token_state {
        default "present";
        "" "absent";
    }

    map $uri $loggable {
        default 1;
        /healthz 0;
    }

    log_format safe_json escape=json
        '{"time":"$time_iso8601",'
        '"request_id":"$request_id",'
        '"server":"$server_name",'
        '"route":"$log_route",'
        '"method":"$request_method",'
        '"status":"$status",'
        '"auth":"$auth_state",'
        '"cookie":"$cookie_state",'
        '"api_key":"$api_key_state",'
        '"query_token":"$query_token_state",'
        '"request_time":"$request_time"}';

    server {
        listen 127.0.0.1:18087;
        server_name localhost;

        access_log logs/access-safe.jsonl safe_json if=$loggable;

        location / {
            default_type text/plain;
            return 200 "ok\n";
        }
    }
}
```

The configuration binds only to loopback. Logs exclude `$request`, `$request_uri`, `$args`, `$http_authorization`, `$http_cookie`, `$http_x_api_key`, and `$arg_access_token`, logging only presence states.

### 9.3. Validate and Start Lab Nginx

From the parent directory containing `safe-log-lab`:

```bash
nginx -p "$PWD/safe-log-lab/" -c nginx.conf -t
nginx -p "$PWD/safe-log-lab/" -c nginx.conf
```

Proceed only when `nginx -t` reports valid configuration. If Nginx requires an absolute prefix, pass the absolute path to the lab directory.

### 9.4. Send Requests with Fake Query Tokens

```bash
curl -i 'http://127.0.0.1:18087/password-reset/secret-path-token?access_token=FAKE_QUERY_TOKEN&view=full' \
  -H 'Authorization: Bearer FAKE_BEARER_TOKEN' \
  -H 'Cookie: session=FAKE_SESSION_COOKIE' \
  -H 'X-API-Key: FAKE_API_KEY'
```

Nginx returns 200 OK. Inspect the log:

```bash
cat safe-log-lab/logs/access-safe.jsonl
```

The expected log shows route `/password-reset/{token}` and `present` states. It must not contain `FAKE_QUERY_TOKEN`, `FAKE_BEARER_TOKEN`, `FAKE_SESSION_COOKIE`, `FAKE_API_KEY`, or the token value from the path.

### 9.5. Automated Check That No Fake Secrets Appeared

```bash
if grep -E 'FAKE_QUERY_TOKEN|FAKE_BEARER_TOKEN|FAKE_SESSION_COOKIE|FAKE_API_KEY|secret-path-token' safe-log-lab/logs/access-safe.jsonl; then
    echo "FAIL: secret value found in access log"
    exit 1
else
    echo "PASS: no test secret found in access log"
fi
```

If the check fails, locate which variable or log format is capturing raw request/URI/header values. Continue only after identifying and fixing the cause.

### 9.6. Verify Health Checks Are Omitted from Access Log

```bash
curl -i http://127.0.0.1:18087/healthz
wc -l safe-log-lab/logs/access-safe.jsonl
```

The health check still returns a response while adding no line to the access log per `if=$loggable`. Error logging remains active; this does not disable all logging.

### 9.7. Verify JSON Structure

Parse the JSONL file with your environment's JSON validator or ingestion pipeline. Every line must be a valid JSON object. `escape=json` handles quotes/special characters in logged values; it does not replace redaction.

In the lab, dynamic fields are constrained to route labels, method, status, request ID, and `present`/`absent` states. If adding User-Agent or custom headers for debugging, review data sensitivity and apply allowlists/escaping before logging.

### 9.8. Stop the Lab

Stop the lab Nginx:

```bash
nginx -p "$PWD/safe-log-lab/" -c nginx.conf -s quit
```

Delete the lab directory only after confirming the path and verifying no logs need to be retained.

## 10. Common Errors and How to Handle Them

| Symptom | Possible cause | Check |
| --- | --- | --- |
| Access log contains query tokens | Format includes `$request`, `$request_uri`, or `$args` | Switch to route labels or `$uri` after auditing paths |
| Access log contains Bearer tokens | Format includes `$http_authorization` | Remove raw variable; map to `present`/`absent` |
| Access log contains session cookies | Format includes `$http_cookie` or raw `$cookie_*` | Map cookie states; never log values |
| Token absent in access log yet present in error log | Error message prints request URI | Keep secrets out of URLs; restrict error logs and collectors |
| Corrupted JSON logs | Client data contains quotes/newlines and format lacks escaping | Use `escape=json`; still redact sensitive data |
| `$uri` still leaks tokens | Token embedded inside the path | Map to route template or skip logging detailed paths |
| `access_log off` yet requests still appear in logs | Error log remains active or another location logs access | Check both access/error logs and `nginx -T` |
| `map` masked Nginx yet collector still holds secrets | Secret logged by another tier or collector ingests raw headers/bodies | Audit applications, WAFs, CDNs, APMs, tracing, and pipelines |
| Log shows `present` yet still leaks secret | A second format logs raw headers | Search all `access_log`, includes, and logging middleware |
| Log rotated yet old file keeps growing | Nginx has not reopened file | Send `nginx -s reopen` to right instance/PID |
| Log file readable by unrelated users | Overly broad owner/mode/group | Fix permissions and collector access controls |
| Log volume spikes suddenly | Logging excessive health checks or debug output | Use conditional logging, retention, proper sampling, and disable debug |
| No access logs visible in container | Logs go to `stdout`/`stderr` or runtime collector | Check output settings and node agent |
| Secrets already reached backups/indices | Redaction added after ingestion | Execute incident response, rotate credentials, and purge copies |

### 10.1. Checklist When a Log Leak Is Suspected

1. Identify the leaked secret and data category.
2. Inspect the active `log_format` and all `access_log` directives across the merged configuration.
3. Search for `$request`, `$request_uri`, `$args`, `$arg_*`, `$remote_user`, `$http_authorization`, `$http_cookie`, and other `$http_*` variables.
4. Check error/debug logs, upstreams/apps, CDN/WAF, APM, and collectors.
5. Replace raw fields with allowlists, route labels, or presence states.
6. Use fake tokens to send requests with query/header/path secrets.
7. Search for fake values across log files, error logs, and test collectors.
8. Rotate/revoke credentials if real secrets faced exposure risk.
9. Audit access permissions, retention, backups, and exports.

## 11. Production Deployment Checklist

1. **Data inventory:** list tokens, cookies, API keys, passwords, reset codes, signed URLs, and personal data.
2. **Allowlist:** log only fields needed for operations; never dump entire requests/headers.
3. **Request line:** do not use `$request` if queries may carry secrets.
4. **URI:** do not use `$request_uri` or `$args` in unredacted production logs.
5. **Path:** evaluate `$uri`; replace sensitive tokens/IDs with route templates.
6. **Headers:** never log `$http_authorization`, `$http_cookie`, `$http_x_api_key`, or custom credential headers.
7. **Cookies:** if needed, log only presence state; never log partial values.
8. **Queries:** never log tokens, codes, signatures, passwords, or free-form parameters with personal data.
9. **JSON:** use `escape=json` for JSON logs; remember escaping is not redaction.
10. **Server identity:** prefer `$server_name` for configured virtual hosts.
11. **Request ID:** use `$request_id` for correlation; never use it as a credential or limiter key.
12. **Health checks:** omit access logs only if other monitoring/auditing satisfies goals.
13. **Error logs:** assess risk of capturing URIs/request details; restrict debug logging.
14. **Upstreams:** check whether frameworks/middleware log raw URLs, cookies, authorization, or bodies.
15. **APM/WAF/CDN:** turn off unnecessary capture and redact at the source.
16. **Collectors:** apply secondary redaction, tight access control, and secure transport.
17. **Rotation:** use rename + reopen; verify collectors and filesystems.
18. **Retention:** set retention by purpose; never retain indefinitely.
19. **Permissions:** restrict file, dashboard, export, and backup access.
20. **Verification:** test with fake secrets, search access/error logs and collectors, and confirm zero sensitive values appear.

## 12. Practice Questions with Answers

**Question 1.** Which variable typically contains the request line and query string?

**Answer:** `$request`.

**Question 2.** What is the difference between `$request_uri` and `$uri`?

**Answer:** `$request_uri` preserves the original URI and query string; `$uri` is the current normalized URI without the query string.

**Question 3.** What data can `$args` contain?

**Answer:** The entire query string, which may include tokens, signatures, codes, or personal data.

**Question 4.** Why should `$http_authorization` not be logged?

**Answer:** Because it can contain Bearer tokens, Basic credentials, or other credentials usable to access the system.

**Question 5.** How do you record that a request had cookies without logging their values?

**Answer:** Use `map $http_cookie` to convert it into `present` or `absent`.

**Question 6.** Does `escape=json` mask tokens?

**Answer:** No. It escapes characters to produce valid JSON; secrets are still written verbatim if the format references raw variables.

**Question 7.** Why is `$uri` not guaranteed to be safe?

**Answer:** Because tokens or emails can reside inside the path, e.g., `/password-reset/<token>`.

**Question 8.** How do you avoid logging tokens inside paths?

**Answer:** Map URIs to route templates such as `/password-reset/{token}` or skip logging detailed paths per policy.

**Question 9.** Does `access_log off` turn off the error log?

**Answer:** No. It disables only the access log in that scope; the error log can still record request details.

**Question 10.** Why should debug logging not remain enabled long-term?

**Answer:** Debug logs capture extensive request/connection details, inflate log volume, and risk exposing sensitive data.

**Question 11.** Does Nginx `map` automatically redact request URIs inside error logs?

**Answer:** No. `map` creates new variables for config use; it does not alter error messages generated internally by Nginx.

**Question 12.** Why inspect application and APM logs after redacting Nginx access logs?

**Answer:** Because upstreams, middleware, tracing, or collectors may still log raw URLs, headers, or bodies.

**Question 13.** After `logrotate` renames a log file, what must be done so Nginx opens the new file?

**Answer:** Send the reopen signal, typically via `nginx -s reopen` or `USR1` to the master process of the right instance.

**Question 14.** Why avoid logging hashed tokens by default?

**Answer:** Hashes can still allow correlation, dictionary attacks on weak secrets, or data linkage; `present`/`absent` states usually suffice operationally.

**Question 15.** How do you verify a configuration does not log tokens?

**Answer:** Send requests with fake secrets in queries, headers, and paths, then search for those fake strings across access logs, error logs, and test collectors.

**Question 16.** If real secrets already appeared in logs, what steps should be considered?

**Answer:** Determine affected copies, restrict access, revoke/rotate credentials as needed, clean indices/backups per policy, and fix logging at every generating tier.

## 13. Operational Takeaways

```text
Client request
  |
  | URL, query, headers
  v
Nginx
  |
  +--> Request processing --> Upstream application
  |
  +--> Safe access log
         |
         +--> Allowlisted route/method/status/timing
         +--> Credential presence only
         +--> No raw query/token/cookie
         |
         v
     Log collector
         |
         +--> Access control
         +--> Retention and rotation
         +--> Secondary redaction
         +--> Audit of access/export

Error/debug logs and application/APM logs need separate review.
```

Three principles to keep clear:

- **Never log secrets at the source:** avoid `$request`, `$request_uri`, `$args`, and raw credential headers in access logs.
- **Allowlist and normalize:** use `map`, route templates, and `present`/`absent` states; `escape=json` protects only JSON syntax.
- **Protect the full pipeline:** review error/debug logs, upstreams, applications, CDNs, APMs, collectors, access controls, and retention.

**Conclusion:** Useful logs do not need to capture entire requests. Nginx can log normalized routes, methods, statuses, timings, and request IDs while recording only the presence of `Authorization`, cookies, or API keys. Keep secrets out of URLs, use allowlist-based log formats, inspect error/debug logs and upstream layers, and validate with synthetic data before broad rollout. If credentials were already logged, address copies across indices, exports, and backups according to organizational policy.

## References

- [Nginx — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html)
- [Nginx — Core functionality: map](https://nginx.org/en/docs/http/ngx_http_map_module.html)
- [Nginx — Core functionality: error_log](https://nginx.org/en/docs/ngx_core_module.html#error_log)
- [Nginx — ngx_http_core_module: access_log](https://nginx.org/en/docs/http/ngx_http_log_module.html#access_log)
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [RFC 9110 — HTTP Semantics: URI and sensitive information considerations](https://www.rfc-editor.org/rfc/rfc9110.html)
