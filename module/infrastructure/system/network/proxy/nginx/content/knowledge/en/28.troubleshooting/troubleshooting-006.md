# 400 or 431 Errors Related to Headers, Cookies, and Size Limits

A request can fail before Nginx forwards it to the application. A common cause is invalid or oversized request headers: cookies accumulated across multiple logins, authentication tokens with large payloads, duplicated tracing headers, or an upstream proxy adding numerous forwarding fields. Clients may see HTTP 400 or 431 while the backend records no request at all.

When investigating, determine **which component rejected the request** and **which part of the request exceeded the limit**. Request lines, headers, request bodies, and upstream response headers each have distinct limits. Increasing an arbitrary buffer may fail to fix the right error while inflating the memory Nginx allocates across concurrent connections.

This lesson explains how to distinguish 400, 431, 414, and 413; understand **client_header_buffer_size** and **large_client_header_buffers**; identify cookies, `Authorization`, and forwarded headers that bloat requests; diagnose across multiple proxies; and tune limits cleanly under control.

## 1. Understanding HTTP Errors Related to Request Size

Not every "request too large" error shares the same root cause. Before editing configuration, identify which portion of the data hit a limit.

| Status | Meaning | Request Portion Involved | Investigation Direction |
|---|---|---|---|
| **400 Bad Request** | Request is malformed or cannot be parsed under server rules | Invalid header, header field too large per Nginx handling, bad `Host`, or request syntax | Nginx error log, header formatting, and request-reading buffers |
| **431 Request Header Fields Too Large** | Server rejects because header fields are too large, individually or in total | Cookies, `Authorization`, tracing, or total header size | Identify which hop returned 431 and measure each header |
| **414 URI Too Long** | Request target/URI is too long | Path, query string, or request line | URI length, query parameters, and `large_client_header_buffers` |
| **413 Content Too Large** | Request body exceeds allowed limit | Upload, JSON body, form, or file | `client_max_body_size` and body limits across hops |

### 1.1. Why Can Nginx Return 400 When Headers Are Too Large?

Per the behavior documented in Nginx, if a single request header field cannot fit into one large buffer allocated for headers, Nginx returns **400 Bad Request**. If the request line does not fit into one buffer, Nginx returns **414 Request-URI Too Large**.

Therefore, a client seeing 400 does not necessarily mean a syntactically invalid header. The error log may reveal Nginx encountered an oversized header line while reading request headers.

**431** is the HTTP status for oversized request header fields. This status can be emitted by the application, CDN, WAF, API gateway, ingress controller, or another proxy along the path. When seeing 431, do not assume Nginx directly generated that response; determine which hop returned the status.

### 1.2. Distinguishing Request Headers from the Request Body

Example:

~~~http
POST /api/import HTTP/1.1
Host: app.example.com
Content-Type: application/json
Content-Length: 12000000
Authorization: Bearer example-token

{"items":[...]}
~~~

- `Host`, `Content-Type`, `Content-Length`, and `Authorization` belong to request headers.
- The JSON after the blank line is the request body.
- Headers can be constrained by `client_header_buffer_size` and `large_client_header_buffers`.
- The body has separate limits, typically tied to `client_max_body_size` and buffering mechanisms.

If the body is too large, Nginx normally returns 413. Increasing `large_client_header_buffers` is not the way to fix rejected uploads.

### 1.3. Distinguishing Request Headers from Upstream Response Headers

When Nginx proxies to an application, the application can return oversized response headers, such as many `Set-Cookie` headers or long metadata headers. That is the **upstream response** direction, not the client request.

Related directives:

| Directive | Function |
|---|---|
| `client_header_buffer_size` | Initial buffer for reading request headers from the client |
| `large_client_header_buffers` | Maximum count and size of large buffers used when request line/headers need extra space |
| `client_max_body_size` | Maximum allowed request body size |
| `client_body_buffer_size` | Buffer for reading the request body |
| `proxy_buffer_size` | Buffer for reading the first part of an upstream response, typically containing response headers |
| `fastcgi_buffer_size` | Buffer for reading the first part of a FastCGI upstream response |

If the error log records `upstream sent too big header while reading response header from upstream`, investigate response headers and `proxy_buffer_size`. Do not increase request header buffers to resolve response header errors.

## 2. How Nginx Reads the Request Line and Headers Using Buffers

Nginx must read the request line and headers before it can choose a virtual host, select a location, and forward the request upstream. Buffers are allocated per configuration in the `http` or `server` context.

### 2.1. client_header_buffer_size

`client_header_buffer_size` defines the initial buffer size for reading client request headers. The default value is typically **1k**.

Example:

~~~nginx
http {
    client_header_buffer_size 1k;
}
~~~

If the request line and small headers fit within this buffer, Nginx can process them without allocating larger buffers. When the data does not fit, Nginx can fall back to the buffers declared in `large_client_header_buffers`.

Do not make the initial buffer overly large just because some requests carry long cookies. The initial buffer affects far more connections than large buffers allocated only on demand.

### 2.2. large_client_header_buffers

Syntax:

~~~nginx
large_client_header_buffers number size;
~~~

Example:

~~~nginx
http {
    large_client_header_buffers 4 8k;
}
~~~

- `number`: maximum number of large buffers used to read a single request.
- `size`: size of each buffer.
- The default value is typically `4 8k`.
- Large buffers are allocated on demand; once the request finishes and the connection transitions to keepalive, these large buffers are freed per Nginx behavior.

Two limits require attention:

1. The request line must fit inside a single buffer; if it exceeds one buffer's size, Nginx returns 414.
2. Each header field must also fit inside a single buffer; an oversized field can cause Nginx to return 400.

The buffer count caps how much large memory Nginx can use to read one request's headers. Therefore, do not look solely at individual buffer size while ignoring buffer count and concurrent connections.

### 2.3. Controlled Tuning Example

If the application genuinely needs headers larger than the default, you can test:

~~~nginx
http {
    client_header_buffer_size 2k;
    large_client_header_buffers 4 16k;
}
~~~

These values are illustrative, not a universal recommendation. With this configuration, an individual request line or header field must still fit inside a 16 KiB buffer. The maximum large buffer memory configurable per request is 4 × 16 KiB, though buffers are allocated only when needed.

Adjust incrementally, verify with `nginx -t`, deploy to staging, and re-test representative requests. Do not bump to `64k` or `128k` across all virtual hosts without measuring demand and evaluating memory consumption under high concurrency.

### 2.4. How Can Large Buffers Impact Memory?

Suppose many concurrent connections send large headers and Nginx must allocate large buffers. Memory consumption can grow with active header-reading requests and allocated buffers.

Conservative upper-bound estimate for budgeting:

\[
Memory_{header} \approx ConcurrentRequests \times NumberOfBuffers \times BufferSize
\]

This is a simple upper-bound estimate, not an exact prediction of RSS. Nginx allocates buffers on demand; not every connection holds all large buffers simultaneously. Nevertheless, increasing `number` or `size` under high concurrency can significantly raise memory pressure.

Also inspect:

- Concurrent connections and requests currently reading headers.
- `worker_connections` and file descriptor limits.
- Container/cgroup memory limits.
- Rate limits and connection limits.
- Time clients take to send headers and `client_header_timeout`.

### 2.5. client_header_timeout

`client_header_timeout` sets how long Nginx waits for the client to send the full request header. The default value is typically 60 seconds.

Example:

~~~nginx
http {
    client_header_timeout 15s;
}
~~~

This timeout helps limit clients holding connections open while sending headers very slowly. It does not raise the permitted header size. Pick a value appropriate for real client networks; setting it too low can disconnect clients on slow links despite valid headers.

## 3. Headers That Commonly Bloat Requests

Headers that grow over time are often hard to spot. A single request starts small, but after repeated logins or added middleware, total headers can exceed limits.

### 3.1. Accumulated Cookies

Browsers send cookies matching the domain/path in the `Cookie` header. An application can accumulate many cookies from:

- Session and refresh tokens.
- CSRF tokens.
- Preferences or feature flags.
- Cookies set by multiple apps sharing the same domain.
- Legacy cookies left behind after renames or version upgrades.
- Cookies scoped broadly across multiple subdomains.

Example:

~~~http
Cookie: session_id=...; csrf_token=...; locale=vi; preferences=...; experiment=...
~~~

If each cookie holds a JWT or long state, the `Cookie` header grows rapidly. Cookies are re-sent on every matching domain/path request, repeating this overhead across all API calls.

Some browsers enforce their own cookie size limits; rules and total caps vary across browsers. Do not rely on a browser limit as a substitute for proxy and server limits.

### 3.2. Authorization and JWTs

The `Authorization` header can carry a bearer token:

~~~http
Authorization: Bearer eyJ...example...
~~~

A JWT can grow large when its payload holds many claims, roles, groups, permissions, or profile attributes. If tokens are forwarded across services and each service appends metadata, request headers grow even longer.

Ways to reduce size:

- Include only necessary claims in access tokens.
- Use opaque session IDs with server-side state lookups when architecture permits.
- Avoid embedding massive permission lists inside every token.
- Avoid duplicating the same information in both cookies and `Authorization` needlessly.
- Review refresh lifecycles and how the application stores sessions.

Do not truncate tokens, strip claims, or skip signature verification just to make requests fit within limits. Token format changes must be coordinated with the identity provider and backend.

### 3.3. Forwarding and Tracing Headers

These headers can grow as requests traverse multiple layers:

- `X-Forwarded-For`
- `Forwarded`
- `X-Forwarded-Host`
- `X-Forwarded-Proto`
- `X-Request-ID`
- `traceparent`
- `tracestate`
- `baggage`
- Custom headers from gateways or service meshes

`X-Forwarded-For` can accumulate a long chain of IPs if each proxy appends an address. Tracing `baggage` can carry numerous key/value pairs forwarded across services. Some middleware accidentally duplicates headers or concatenates existing values.

Check whether proxies re-add the same header across multiple layers. Only trust forwarded headers from proxies inside the trust boundary; do not treat arbitrary client-supplied `X-Forwarded-For` values as reliable IP sources.

### 3.4. User-Agent, Referer, and Custom Headers

`User-Agent` and `Referer` are usually smaller than cookies/tokens yet can still be very long or anomalous. Clients, SDKs, browser extensions, or crawlers can emit unusual strings. Custom application headers can also embed metadata, context, or encoded JSON.

Do not accept arbitrary unbounded headers just because they come from internal clients. Identify which headers are genuinely needed, cap values at their origin, and remove obsolete headers.

## 4. How to Pinpoint Which Header Caused the Error

### 4.1. Gathering Evidence at the Right Hop

A request may traverse:

~~~text
Browser / Client
    -> CDN / WAF
    -> External Load Balancer
    -> Ingress / API Gateway
    -> Nginx
    -> Application
~~~

Each layer can enforce its own limits and return a different status. Record:

- Status code and response headers received by the client.
- Request ID or correlation ID if present.
- Hostname, timestamp, and request path.
- Logs at the CDN/WAF/load balancer/ingress.
- Nginx error log and access log.
- Application logs if the request reached the backend.

If possible in staging, send the same request directly to Nginx while preserving the proper `Host` header and SNI, bypassing the fronting CDN or load balancer. Comparing responses reveals which hop rejected the request. Do not expose internal listeners to the internet just to test.

### 4.2. Reading the Nginx Error Log

Messages you may encounter:

~~~text
client sent too large header line while reading client request headers
client sent too long URI while reading client request line
client sent invalid method while reading client request line
~~~

The first line suggests an oversized header field; the second suggests an oversized request line/URI. The third indicates invalid request syntax or method.

Exact wording can vary by version and case. When the parser rejects a request early, the access log may lack full request details compared to normally processed requests. Therefore, inspect both the error log and logs from fronting proxies.

### 4.3. Using curl for Controlled Reproduction

Test a normal request:

~~~bash
curl -v --http1.1 https://app.example.com/api/profile
~~~

Test adding a synthetic header of increasing size:

~~~bash
curl -v --http1.1 \
  -H 'X-Diagnostic: test-value' \
  https://app.example.com/api/profile
~~~

Replace the test value with a long synthetic string generated specifically in staging. Do not place real cookies, bearer tokens, or personal data in command history, tickets, or logs.

To compare HTTP/2:

~~~bash
curl -v --http2 https://app.example.com/api/profile
~~~

HTTP/2 uses HPACK to compress headers on the wire, but do not assume compression bypasses logical header size limits on servers or intermediate hops. Proxies can decompress and enforce their own limits. Record the protocol and determine where the response originated.

### 4.4. Inspecting Cookies Without Exposing Values

When identifying which cookies inflate the header:

- Use browser developer tools to inspect cookie names, domains, paths, and sizes.
- Check cookies set by each application/subdomain.
- Use a test profile with synthetic cookies.
- Record counts and byte sizes, not session/token contents.
- Delete groups of cookies in the test profile to isolate the culprit.

Avoid enabling access logs that record full `http_cookie` or `http_authorization`. Those contain sensitive data and can cause severe security incidents.

### 4.5. Distinguishing a Single Header vs. Total Headers

A single header field can exceed one buffer, such as a massive `Cookie` header. In other cases, individual headers are small yet numerous middleware additions push the total size or count over limits.

Measure separately:

- Length of the request line and URI.
- Length of each individual header field.
- Number of header fields.
- Total header size.
- Request body size.

`large_client_header_buffers` has both buffer count and buffer size. Raising `size` allows a longer single field to fit in one buffer; raising `number` allows Nginx to allocate more buffers while reading headers. Tune only based on specific evidence.

## 5. Configuring Nginx to Handle Legitimate Large Headers

### 5.1. Declaring in the Right Context

Example configuration at the HTTP level:

~~~nginx
http {
    client_header_buffer_size 2k;
    large_client_header_buffers 4 16k;
    client_header_timeout 15s;

    server {
        listen 443 ssl;
        server_name app.example.com;

        location / {
            proxy_pass http://app_backend;
        }
    }
}
~~~

These directives can be placed in `http` or `server` contexts per directive documentation. If only one virtual host needs larger headers, consider scoping it to that `server` block to limit blast radius.

Do not place these directives inside `location` if the context is unsupported. Always run `nginx -t` after editing.

### 5.2. Increasing Buffers Step by Step

A safe workflow:

1. Record current settings and status/error logs.
2. Identify the exact header exceeding the limit.
3. Confirm that header is valid and genuinely required.
4. Shrink the header at the source if possible.
5. If still needed, raise `size` by the smallest sufficient increment.
6. Only raise `number` when evidence shows buffer count is the constraint.
7. Check memory and concurrent connection counts.
8. Run `nginx -t`, deploy to staging, and reproduce the request.
9. Test the same request across all intermediate proxies.
10. Monitor 400/431 rates, memory, connections, and error logs after rollout.

Do not apply massive buffer sizes to all servers just because one SSO endpoint carries a long token. Scope to the specific virtual host or route where architecture and context allow.

### 5.3. Aligning Limits Across the Entire Proxy Chain

Suppose a request traverses a CDN, load balancer, Nginx, and application. If the CDN permits 32 KiB while ingress permits only 16 KiB, requests still fail at ingress. If Nginx accepts 32 KiB while the backend HTTP server accepts only 16 KiB, the application can still return 400 or 431.

Build a limit table:

| Hop | Limit to Verify | Evidence |
|---|---|---|
| Client/browser | Cookie quota and header-sending behavior | Developer tools, browser profile |
| CDN/WAF | Request header size/count | Provider config and edge logs |
| Load balancer | Header size/count and protocol | LB config, access logs |
| Ingress/Nginx | `client_header_buffer_size`, `large_client_header_buffers` | `nginx -T`, error log |
| Application server | Header size/count | Server config and application logs |

The effective limit is the smallest limit along the path, while also depending on how each hop measures header size and count. Do not raise Nginx limits when the component actually returning the error is the WAF or application server.

## 6. Directives Commonly Confused with Header Limits

| Directive | Limit or Function | Directly Fixes Client Request Header Errors? |
|---|---|---|
| `client_header_buffer_size` | Initial buffer for reading request headers | Yes |
| `large_client_header_buffers` | Large buffers for reading request line/headers | Yes |
| `client_max_body_size` | Request body size | No; handles 413 errors |
| `client_body_buffer_size` | Request body buffer | No |
| `proxy_buffer_size` | First part of upstream response | No; handles upstream response headers |
| `proxy_buffers` | Buffers for upstream response body | No |
| `fastcgi_buffer_size` | First part of FastCGI response | No |
| `client_header_timeout` | Time waiting for client to send headers | Does not increase permitted size |

### 6.1. client_max_body_size Is Not a Cookie Limit

Example:

~~~nginx
server {
    client_max_body_size 20m;
}
~~~

This directive allows larger request bodies, such as file uploads or JSON payloads. It does not increase header limits. If clients receive 400/431 due to `Cookie` or `Authorization`, raising `client_max_body_size` will not fix the root cause.

### 6.2. proxy_buffer_size Handles the Response Direction

Example:

~~~nginx
location / {
    proxy_pass http://app_backend;
    proxy_buffer_size 16k;
}
~~~

This directive tunes the buffer for reading the first part of an upstream response. If the backend returns many `Set-Cookie` headers or long response headers, Nginx may log `upstream sent too big header while reading response header from upstream`. That is a response-side issue.

Determine whether the request or the response is oversized before fixing. Raising response buffers also carries memory cost and must be tested.

### 6.3. Headers with Underscores and Invalid Headers

Nginx defaults to `underscores_in_headers off` in standard configurations. Header names containing underscores may be treated as invalid/ignored under this setting. `ignore_invalid_headers` also affects how Nginx handles invalid headers.

Example:

~~~nginx
http {
    underscores_in_headers on;
}
~~~

Enable this only if the application genuinely requires underscored header names and every component in the chain handles them consistently. Do not set `ignore_invalid_headers off` or arbitrarily relax header checks to mask client bugs. HTTP header names should follow standard syntax and typically use hyphens.

Syntactically invalid header names are a different problem from valid headers that are too large.

## 7. Fixing Cookies and Tokens at the Source

Increasing buffers should only be part of the solution when large request headers are a legitimate requirement. If cookies or tokens bloat due to application design, fix them at the source.

### 7.1. Reducing Unnecessary Cookies

- Clear legacy cookies upon version changes or renames.
- Scope cookies strictly to required domains/paths.
- Avoid overly broad cookie domains when multiple apps do not need to share them.
- Do not store full preferences or profile payloads inside cookies.
- Use short session IDs with server-side state storage when appropriate.
- Set explicit expirations and cleanup flows for cookies.
- Check whether the application creates duplicate cookie names differing only in `Path` or `Domain`.

Do not arbitrarily strip auth cookies at Nginx. Removing cookies can break login state, CSRF protection, or session semantics.

### 7.2. Shrinking Tokens

JWTs grow when payloads carry extensive claims. You can:

- Include only claims needed for authentication/authorization in the token.
- Look up granular roles or permissions on the backend when needed.
- Use short identifiers for sessions or token references.
- Avoid embedding duplicate data or large JSON blobs.
- Enforce size checks and limits where tokens are issued.

Do not truncate token strings, alter encoding, or bypass signature validation at the proxy. Tokens must obey the system's authentication contract.

### 7.3. Reducing Forwarding and Tracing Headers

- Avoid appending the same IP multiple times to `X-Forwarded-For`.
- Keep only forwarding headers required by the backend.
- Strip obsolete internal headers.
- Cap key count and size of tracing `baggage`.
- Avoid forwarding identical metadata across redundant headers.
- Standardize rules for generating and recording request IDs.

Do not strip `Forwarded` or `X-Forwarded-*` if the backend relies on them to determine scheme, host, or client address without assessing the impact. Changes must preserve trust boundaries and application behavior.

## 8. Diagnostic Workflow from Client to Backend

When receiving 400/431 reports, follow this sequence:

1. **Record the request:** hostname, path, method, protocol, timestamp, and status. Do not store real tokens/cookies in tickets.
2. **Identify the response source:** inspect response headers, request ID, and logs at the CDN/WAF/load balancer.
3. **Compare paths:** if permitted, send the same request directly to Nginx staging or an internal endpoint to bypass individual hops.
4. **Read the Nginx error log:** look for oversized header line, URI too long, or invalid request syntax messages.
5. **Check the access log:** inspect status, `request_length`, and upstream status/address if the request progressed far enough to be logged.
6. **Check the backend:** confirm whether the request reached the application; if the backend returned 431, identify which header field or total header size was rejected.
7. **Measure headers:** inspect cookies, `Authorization`, forwarding, and tracing separately using masked test data.
8. **Classify the limit:** request line, single header field, header count/total, body, or response header.
9. **Fix at the source:** reduce unnecessary cookies/tokens/headers first.
10. **Adjust buffers:** increase the exact directive at the right hop only if large sizes are legitimate and necessary.
11. **Test:** HTTP/1.1, HTTP/2, login/SSO, APIs, and representative clients.
12. **Monitor:** 400/431/414/413 rates, error logs, memory, active connections, and request rates after changes.

### 8.1. Safe Access Log to Assist Investigation

You can record high-level fields:

~~~nginx
log_format request_size_diag
    '$time_iso8601 '
    'request_id=$request_id '
    'host=$host '
    'status=$status '
    'request_length=$request_length '
    'request_time=$request_time '
    'upstream_status=$upstream_status '
    'upstream_addr=$upstream_addr';

access_log /var/log/nginx/request-size-diag.log request_size_diag;
~~~

`$request_length` includes the request line, request headers, and body bytes read; it does not show the exact byte length of each individual header field. A request rejected during early parsing may lack enough context to appear like a normal entry in the access log.

Do not add `http_cookie`, `http_authorization`, or full headers to logs to hunt for the cause. Use staging tools and synthetic data to measure sizes without leaking secrets.

## 9. Common Handling Mistakes

| Wrong Fix | Why Ineffective or Dangerous | Proper Approach |
|---|---|---|
| Increasing `client_max_body_size` to fix 431 | Limits body, not headers | Check `large_client_header_buffers` and the rejecting hop |
| Increasing `proxy_buffer_size` to fix large request cookies | Reads upstream response headers | Inspect client-side request headers |
| Making every buffer huge | Can cause memory pressure under high concurrency | Measure needed size and scale incrementally |
| Fixing only Nginx when CDN returns 431 | Request was blocked before reaching Nginx | Check logs and limits at CDN/WAF |
| Logging `http_cookie` and `http_authorization` in access logs | Leaks sessions and credentials | Log total lengths/counts and use synthetic test data |
| Stripping all cookies so requests pass | Breaks login, CSRF, or sessions | Prune cookies at the app while preserving semantics |
| Truncating JWTs at the proxy | Invalidates tokens and breaks auth | Trim claims at the token issuer |
| Disabling invalid header checks | Accepting malformed input causes hop discrepancies | Fix the client and standardize header names |
| Testing with only one browser | Cookie handling and protocols differ across clients | Test representative clients, SSO flows, and HTTP versions |
| Skipping memory monitoring after raising buffers | Masks immediate errors while creating resource pressure | Monitor memory, connections, and error rates |

## 10. Hands-On Exercise: Investigating 400/431 Caused by Cookies and Authorization

**Scenario:** An API intermittently returns 400 or 431 after SSO login. Requests pass through a CDN, load balancer, and Nginx reverse proxy before reaching the backend. Unauthenticated requests work normally; post-login requests fail on certain endpoints.

**Steps:**

1. Record the hostname, path, method, HTTP version, timestamp, and status of failing requests.
2. Use a test browser profile to inspect cookie names, domains, paths, and sizes; do not copy session/token values into reports.
3. Compare pre-login and post-login requests to see how much `Cookie` or `Authorization` grew.
4. Inspect response headers and request IDs to determine whether CDN, load balancer, Nginx, or backend returned the error.
5. Read the Nginx error log for oversized header line or URI too long messages.
6. Send the same synthetic request directly to Nginx staging with matching `Host`/SNI to compare against the CDN path.
7. Check `client_header_buffer_size` and `large_client_header_buffers` in the effective configuration.
8. Check whether the backend returned 431 and verify header limits on the application server.
9. Isolate `Cookie`, `Authorization`, forwarding, and tracing headers to identify which group causes bloat.
10. Remove stale cookies and unnecessary claims in the application; normalize forwarding/tracing headers.
11. If a valid header still requires a larger limit, raise buffers at the exact virtual host/hop by the smallest sufficient amount.
12. Run `nginx -t`, re-test in staging with HTTP/1.1 and HTTP/2, then verify login, APIs, and representative routes.
13. Monitor 400/431 rates, error logs, request lengths, memory, and connections after deployment.

Example staging configuration:

~~~nginx
http {
    client_header_buffer_size 2k;
    large_client_header_buffers 4 16k;
    client_header_timeout 15s;

    upstream app_backend {
        server 127.0.0.1:8080;
    }

    server {
        listen 8080;
        server_name app.example.test;

        location / {
            proxy_pass http://app_backend;
        }
    }
}
~~~

This configuration merely illustrates a moderate buffer increase. Measure actual headers, check limits across all hops, and evaluate memory before deploying to production.

**Completion Criteria:**

- Distinguish 400, 431, 414, and 413.
- Explain `client_header_buffer_size` and `large_client_header_buffers`.
- Know that the request line and each individual header field must fit inside an appropriate buffer.
- Identify cookies, JWTs, forwarding, and tracing headers that expand request header size.
- Pinpoint which hop generated the 400/431 response.
- Distinguish request headers, request body, and upstream response headers.
- Tune buffers based on need and assess memory impact.
- Never log real cookies/tokens in access logs.
- Re-test across clients and protocols after changes.

## 11. Self-Check Questions

1. Why might an oversized header field cause Nginx to return 400 instead of 431?
2. Which components along the request path can generate status 431?
3. How does an oversized request line differ from an oversized header field?
4. Why does `large_client_header_buffers` specify both buffer count and buffer size?
5. Why should `client_header_buffer_size` not be made excessively large for all connections?
6. How can cookies and JWTs cause request headers to grow over time?
7. Why can multiple proxies appending `X-Forwarded-For` or tracing `baggage` create overly long headers?
8. How does `client_max_body_size` differ from `proxy_buffer_size` and `large_client_header_buffers`?
9. How do you determine whether CDN, load balancer, Nginx, or backend returned 431?
10. Why should `http_cookie` and `http_authorization` not be logged in access logs?
11. Does HTTP/2 header compression eliminate header size limits at intermediate hops?
12. How can increasing buffers affect memory under high concurrent requests?
13. Why should cookie/token sizes be reduced at the source before raising proxy limits?

When handling 400 or 431, pinpoint the hop rejecting the request and which piece of data exceeded the limit. Use error logs, request IDs, masked cookie/token inspections, and effective configuration to distinguish request line, header field, total headers, body, and response headers. Prune unnecessary data first; increase buffers only at the right place, to measured levels, and with memory and real-client testing.
