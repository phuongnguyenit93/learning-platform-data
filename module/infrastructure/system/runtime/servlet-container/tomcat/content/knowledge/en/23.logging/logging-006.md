# Logging Processing Duration, HTTP Status, and Routing Information

When operating Apache Tomcat, a critical requirement is answering three questions for every HTTP request: **how long the request took**, **which status code the server returned**, and **which address, port, application, and processing path the request actually traversed**. This information helps analyze 4xx/5xx errors, p95/p99 latency, load balancing, reverse proxy failures, host misrouting, and abnormal traffic spikes.

Tomcat provides **`AccessLogValve`** to write one record per HTTP request according to a custom pattern. Access logs differ from JULI container logs or application logs: they focus on HTTP-boundary metadata such as method, URL path, status, processing duration, remote address, hostname, and connection state. Behind a load balancer, routing metadata must be interpreted alongside **`RemoteIpValve` and the trust boundaries of forwarded headers**.

This lesson explains how to choose accurate patterns, distinguish total processing time from response commit time, record HTTP status meaningfully, configure host/port/client IP, add request IDs and route templates, avoid token leaks, collect JSON access logs, test with `curl`, and build production dashboards/alerts. Examples follow Apache Tomcat 11.0.29 and Jakarta Servlet 6.1; when operating another version, consult that specific version's documentation.

## 1. Where Do Access Logs Sit in the Processing Chain?

### 1.1. Request Flow Through Infrastructure

~~~text
Browser / API client
       |
       v
CDN / WAF / Load balancer
       |
       v
Reverse proxy (TLS termination may occur here)
       |
       v
Tomcat Connector: HTTP/1.1 or HTTP/2
       |
       v
Engine -> Host -> Context -> Filter -> Servlet / Framework
       |
       v
Response -> Connector -> Proxy -> Client
       |
       +-- Tomcat AccessLogValve records request metadata
~~~

The duration recorded by `AccessLogValve` reflects **the processing time measured by Tomcat**, not the entire duration from browser DNS lookup, TCP/TLS handshake, and CDN queuing through browser UI rendering.

`AccessLogValve` is installed in the Catalina pipeline at the `Engine`, `Host`, or `Context` level. A Valve attached to a container logs requests passing through that container. The same request may be logged multiple times if nested `AccessLogValve`s are placed at multiple levels without a clear design.

### 1.2. Different Observability Sources

| Data Source | What Does It Have? | What Can It Not Know on Its Own? |
|---|---|---|
| Tomcat `AccessLogValve` | Method, path, HTTP status, processing duration, remote IP, virtual host, selected request attributes | Total browser/CDN time, business durations of every sub-operation |
| JULI container log | Startup, deploy, connector/realm/servlet exceptions | Does not default to one line with latency per request |
| Application log | Business events, exceptions, trace IDs, operation outcomes | Does not automatically reflect requests rejected before reaching the app |
| Reverse proxy/LB log | Edge client, upstream, retries, proxy-generated 502/504, edge TLS | Cannot measure exact time inside each servlet/service |
| Distributed tracing | Spans and dependency durations if instrumented | May be incomplete due to sampling or missing trace context |
| Metrics | Request rate, error rate, p95/p99, queue depth | Insufficient detail to debug one individual request |

A solid observability setup correlates these sources via a **controlled request ID/trace ID**, rather than treating a single access log file as the sole source of truth.

### 1.3. Some Requests Are Rejected Before Reaching a Context

Tomcat may handle certain redirects or malformed requests **before resolving an exact Context**. Tomcat 11 Valve documentation notes that an `AccessLog` implementation is resolved along a fallback path through Engine, default Host, and default Context when the app cannot be determined.

Therefore, enabling access logging on only one `Context` may miss malformed requests or certain misrouted traffic. To diagnose server-wide errors, understand Valve placement along with proxy/Connector logs.

## 2. Minimal `AccessLogValve` Configuration

### 2.1. Declaration in `server.xml`

Example placing `AccessLogValve` inside an existing `<Host>` in `$CATALINA_BASE/conf/server.xml`:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="http-access."
       suffix=".log"
       encoding="UTF-8"
       rotatable="true"
       maxDays="14"
       buffered="true"
       pattern="%a %t &quot;%m %U %H&quot; %s %b %{ms}T" />
~~~

Key meanings:

- `className` selects the default `AccessLogValve` implementation.
- `directory="logs"` is relative to `CATALINA_BASE`, not always `CATALINA_HOME`.
- `prefix`, `suffix`, and `fileDateFormat` determine filenames.
- `rotatable="true"` enables scheduled file rotation.
- `maxDays="14"` retains rotated files for roughly 14 days; this is only an illustrative policy.
- `buffered="true"` reduces small disk writes; records may not appear immediately when a request ends.
- `pattern` specifies the fields written on each line.

This is a **Valve snippet**, not a complete `server.xml`. Do not replace your entire Connector, Engine, and Host configuration with this snippet.

### 2.2. Output Example

Assuming client `203.0.113.18` calls `/shop/orders/42`, an illustrative log line:

~~~text
203.0.113.18 [28/Nov/2026:19:30:00 +0700] "GET /shop/orders/42 HTTP/1.1" 200 624 24
~~~

In this example, the trailing `24` is processing time in **milliseconds** produced by `%{ms}T`. Numbers, timestamps, and addresses are illustrative only.

### 2.3. `AccessLogValve` Differs from JULI

`AccessLogValve` implements its own access log writer to handle high request volumes with low overhead. It is **not simply a JULI handler**.

Editing `conf/logging.properties` to set JULI levels like `FINE`/`INFO` does not change `AccessLogValve`'s pattern, rotation, or precision. Conversely, `AccessLogValve`'s `maxDays` does not manage `catalina.out` or Logback/Log4j logs inside a WAR.

## 3. Patterns for Processing Duration

### 3.1. Distinguishing Units

| Pattern | Unit / Semantics | When to Use? |
|---|---|---|
| `%D` | Total request processing time, **microseconds** | Want latency analysis at µs granularity |
| `%T` | Total processing time, **seconds** | Traditional Apache-style format, coarser granularity |
| `%{ns}T` | Nanoseconds | When fine units are needed, considering actual measurement resolution |
| `%{us}T` | Microseconds, equivalent to `%D` | Prefer explicitly named units |
| `%{ms}T` | Milliseconds | Suited for operational logs and dashboards |
| `%{fracsec}T` | Fractional seconds | When second-scale decimals are needed |
| `%{s}T` | Whole seconds, equivalent to `%T` | Coarser logs |
| `%F` | Time until **response commit**, milliseconds | Distinguish pre-commit work from remaining processing |

Per Tomcat 11 documentation, `%D` is **not milliseconds**. Recording the wrong unit skews alert thresholds and latency charts by a factor of 1,000.

### 3.2. Total Duration vs. Time to Commit

Suppose a log contains:

~~~text
total_ms=245 commit_ms=68 status=200 method=GET path=/api/report
~~~

How to read it:

- Tomcat measured total request processing duration around 245 ms.
- The response was **committed** after around 68 ms.
- The remainder may relate to post-commit response writing/processing or other phases depending on implementation.

**Response commit is not necessarily when the browser receives the first byte.** `%F` reflects when Tomcat committed the response server-side; it does not measure TTFB from an Internet client's perspective. You cannot compute exact network egress solely from `total_ms - commit_ms`.

### 3.3. Measured per Completed Request, Not per Business Transaction

A request returning 202 after enqueuing a job may have low latency even though the job takes 30 seconds. A request making downstream HTTP calls reflects part of downstream wait time, yet does not tell you which specific dependency was slow.

For WebSockets, access logs usually record the opening handshake, **not a separate HTTP access log line per WebSocket message**. For streaming or async Servlets, duration reflects when the request lifecycle completes, unlike short JSON responses.

### 3.4. Normalizing Units During Analysis

If a line has `%D=245000`:

~~~text
duration_microseconds = 245000
duration_milliseconds = 245000 / 1000 = 245 ms
duration_seconds      = 245000 / 1000000 = 0.245 s
~~~

When building analytics pipelines, store a numeric field such as `duration_ms` or `duration_us` with explicit units. Never mix `%D` and `%{ms}T` values into one unitless column.

## 4. Recording Start Time, End Time, and Timezones

### 4.1. Standard Timestamp

`%t` generates a Common Log Format timestamp:

~~~text
[28/Nov/2026:19:30:00 +0700]
~~~

To format timestamps for easier pipeline parsing, Tomcat supports `%{xxx}t` with `SimpleDateFormat` or special extensions.

### 4.2. `begin` and `end`

A very useful Tomcat feature is recording **timestamps at the start and end of a request**:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="timed-access."
       suffix=".log"
       pattern="start_ms=%{begin:msec}t end_ms=%{end:msec}t duration_ms=%{ms}T status=%s method=%m path=%U" />
~~~

`begin:msec` and `end:msec` emit epoch milliseconds at the respective moments. When using `%{xxx}t` with a `SimpleDateFormat` pattern, you can include timezone info, though timezone and formatter must match across nodes.

`msec`, `sec`, and `msec_frac` are Tomcat-specific extensions; they cannot be mixed with `SimpleDateFormat` strings inside **the same token**.

### 4.3. `begin`/`end` vs. Duration When Clocks Shift

Computing `end_ms - start_ms` is only a secondary check; do not replace Tomcat's measured duration using its appropriate clock. Wall clocks are subject to NTP/time adjustments or timezone changes; interval timers have different semantics.

For slow requests, recording start, end, and duration helps place events accurately on an incident timeline. When aggregating across nodes, synchronize clocks via NTP/time sources and attach node/instance metadata through a reliable pipeline.

### 4.4. Log Timestamp Is Not When the Client Sees the Response

With reverse proxies, CDNs, mobile networks, or response streaming, a request can finish on Tomcat before the client finishes downloading the content. For end-user timing, combine **RUM/client timings** or edge metrics instead of treating access log timestamps as the whole user experience.

## 5. Recording HTTP Status and Operational Meaning

### 5.1. `%s` Is the HTTP Response Code

`%s` records the HTTP status code of the response processed at Tomcat:

~~~text
GET /api/items       -> 200
POST /api/orders     -> 201
POST /api/tasks      -> 202
GET /not-found       -> 404
GET /restricted      -> 403
GET /api/failure     -> 500
~~~

A record showing `status=500` indicates the HTTP result was 500, **not which exact exception occurred**. You must check application logs, traces, and related container logs.

### 5.2. Common Status Groups

| Group | Description | Questions to Ask |
|---|---|---|
| 1xx | Informational | Special handshake or protocol upgrade? |
| 2xx | Request accepted/succeeded per HTTP semantics | What do 200, 201, or 202 mean for this API? |
| 3xx | Redirect | Does the redirect have a wrong host, port, scheme, or loop? |
| 4xx | Client error/policy | 400 malformed, 401 auth, 403 permission, 404 mapping, 429 rate limit? |
| 5xx | Server processing failure | 500 from code, 503 overload, dependency error? |

`429` may originate from a WAF/proxy **before reaching Tomcat**. Likewise, an edge proxy can generate `502`/`504` when unable to reach the backend; those requests **do not necessarily produce a Tomcat access log entry**.

### 5.3. Status Must Be Paired with Route/Method

A high 404 rate on `/favicon.ico` has a different priority than 404s on `/api/orders/{id}`. Similarly, a 500 spike on one route can be masked by massive traffic to a health endpoint.

When aggregating:

- Pair status with method, route template, tenant/service (if policy allows), and instance.
- Compute error rates against **the matching request denominator**, not raw error counts alone.
- Track 4xx/5xx and latency trends per route.
- Avoid mixing liveness probes, static assets, and critical APIs in dashboards without segmentation.

### 5.4. Completion Status and Connection State

`%X` reports the connection state when the response completes:

| Value | Meaning |
|---|---|
| `X` | Connection aborted before response completed |
| `+` | Connection may remain keep-alive |
| `-` | Connection will close |

`%X` adds context when clients disconnect or responses stay incomplete, though it does not by itself identify a network/client/proxy fault. Read it alongside `status`, duration, bytes, and exception/edge logs.

### 5.5. Bytes and `sendfile`

`%b` logs response bytes **excluding HTTP headers** and prints `-` when zero; `%B` also logs body bytes but formats zero differently. When Tomcat uses `sendfile`, the actual file transfer happens asynchronously on another thread and the Valve may know only how many bytes were handed to the `sendfile` thread, **not the exact bytes received by the client**.

Do not treat `%b` as the exact byte count downloaded by users. For network billing/bandwidth metrics, measure at the appropriate layer.

## 6. Recording Routing Information: Method, Path, Host, and Port

### 6.1. Common Tokens

| Token | Data |
|---|---|
| `%m` | Method: `GET`, `POST`, `PUT`, etc. |
| `%U` | Requested URL **path**, excluding query string |
| `%q` | Query string, may contain secrets |
| `%r` | Request line; may include query string |
| `%H` | Request protocol, e.g. `HTTP/1.1` |
| `%v` | Local server name from Tomcat's perspective |
| `%p` | Local port Tomcat used to receive the request per API |
| `%A` | Server's local IP address |
| `%a` | Remote client IP in request context |
| `%{peer}a` | TCP peer IP of the connection to Tomcat |
| `%h` | Remote hostname, or IP if reverse lookup is off |
| `%u` | Authenticated username, or `-` |

### 6.2. `%U` Is the URL Path, Not the Controller/Action Name

Example:

~~~text
GET /shop/api/orders/42
GET /shop/api/orders/43
GET /shop/api/orders/44
~~~

`%U` logs **three distinct paths**. For route-level dashboards, you usually want a single label:

~~~text
GET /api/orders/{orderId}
~~~

`AccessLogValve` does not automatically know Spring MVC/JAX-RS/business router templates. The framework or instrumentation must normalize the template and expose it as a **request attribute** or tracing span attribute.

### 6.3. Avoid Logging Query Strings Unless Needed

`%r` and `%q` can record:

~~~http
GET /password/reset?token=NOT_A_REAL_SECRET HTTP/1.1
~~~

For routing analytics, `%m` + `%U` + route template is usually sufficient. Tokens should never be placed in URLs by design; logging only path reduces risk, yet **does not hide secrets embedded inside path segments**.

### 6.4. `%v` and `%p` Do Not Inherently Reflect the Public Host

Tomcat behind a proxy may receive:

~~~text
Client -> https://api.example.test:443 -> proxy -> http://10.10.0.20:8080
~~~

Without proper configuration, `%v` and `%p` may reflect the hostname/port **seen by Tomcat**, not the public hostname/port visited by the user at the edge. Values are also affected by the `Host` header, Connector proxy settings, or `RemoteIpValve`.

Clarify what you intend to measure: local backend endpoint, virtual host, **or** public hostname. Never lump these distinct meanings into a single unannotated `host` field.

### 6.5. Never Trust Raw `Host` Headers as Route Labels

`%{Host}i` logs the request's HTTP `Host` header, which can be spoofed or misforwarded by a proxy. It can introduce high-cardinality values or inject unwanted data into analytics.

If auditing the `Host` header is truly required, enforce ingress validation, character limits, log protection, and separate `request_host_raw` from the normalized virtual host name. Never use raw `Host` values for authorization or tenant routing without allowlist checks.

## 7. Configuring Patterns with Clear Units and Data Safety

### 7.1. Production `AccessLogValve`

Example placed inside the right Tomcat `Host`:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="http-traffic."
       suffix=".log"
       encoding="UTF-8"
       rotatable="true"
       maxDays="14"
       buffered="true"
       pattern="start_ms=%{begin:msec}t end_ms=%{end:msec}t client=%a peer=%{peer}a host=%v port=%p method=%m path=%U protocol=%H status=%s duration_ms=%{ms}T commit_ms=%F bytes=%B conn=%X" />
~~~

Fixed literal labels make logs easy for humans to read, though collectors must validate parsing if any field contains spaces or escaped characters. For structured ingestion at scale, consider `JsonAccessLogValve` below.

### 7.2. Illustrative Line

~~~text
start_ms=1795875000000 end_ms=1795875000245 client=203.0.113.18 peer=10.10.0.10 host=api.example.test port=8080 method=GET path=/shop/api/orders/42 protocol=HTTP/1.1 status=200 duration_ms=245 commit_ms=68 bytes=624 conn=+
~~~

This is **synthetic data**, not a real server measurement. When clients connect through a proxy, getting `client` to show the original IP requires configuring Tomcat's trust boundary and `requestAttributesEnabled` (section 9).

### 7.3. Some Values May Be Missing

Requests rejected very early may lack user, Context, or route metadata. Custom request attributes may not be set. Never assume every line contains `route.template` or a trace ID.

Parsers must tolerate missing values and distinguish "no data" from "error value." Never default an unresolved route to `/` and inadvertently group unrelated failures onto the homepage.

### 7.4. Balancing Cost

Overly long patterns with many headers and attributes increase disk usage, I/O cost, privacy risk, and pipeline ingestion size. Pick fields that answer clear operational questions, limit usernames/session IDs/IPs per policy, and avoid logging every HTTP header just because it is possible.

## 8. JSON Access Log Valve for Structured Analysis

### 8.1. What Is `JsonAccessLogValve`?

Tomcat 11 provides `org.apache.catalina.valves.JsonAccessLogValve`. It inherits `AccessLogValve`'s file-writing engine while outputting RFC 8259 JSON objects instead of traditional text lines.

Example:

~~~xml
<Valve className="org.apache.catalina.valves.JsonAccessLogValve"
       directory="logs"
       prefix="http-json."
       suffix=".json"
       rotatable="true"
       maxDays="14"
       encoding="UTF-8"
       pattern="%a %m %U %H %s %D %F %v %p %X" />
~~~

This is an **alternative** to text `AccessLogValve`, not something you necessarily run alongside it. Configuring both makes Tomcat write two records per request; do so only with a clear justification and log budget.

### 8.2. JSON Mapping Uses Fixed Field Names

Per Tomcat 11 documentation:

| Pattern | JSON Property |
|---|---|
| `%a` | `remoteAddr` |
| `%m` | `method` |
| `%U` | `path` |
| `%s` | `statusCode` |
| `%D` | `elapsedTime` (retains `%D`'s microsecond unit) |
| `%F` | `firstByteTime` (implementation field name; semantics are time-to-commit) |
| `%v` | `localServerName` |
| `%p` | `port` |
| `%H` | `protocol` |
| `%X` | `connectionStatus` |

In JSON output, literal text between pattern codes **is ignored**, and some subkeyed patterns generate different field names than in text mode. Do not rely on prefixes like `status=` to invent new JSON keys.

### 8.3. Route and Trace ID in JSON

`%{route.template}r` and `%{trace.id}r` read `ServletRequest` attributes into a nested `requestAttributes` object under `JsonAccessLogValve`. Inspect real sample output from your exact Tomcat version before configuring parsers/dashboards.

If an exact internal JSON schema is required, transform Tomcat's field names in the collector into standard names like `http.response.status_code` or `http.server.request.duration`, documenting units explicitly in the schema.

### 8.4. Do Not Assume JSON Makes Data Trustworthy

JSON standardizes escaping and parsing, but does not validate raw `Host`, `Forwarded` headers, or application-set request attributes. For client-influenced fields, enforce validation, source trust, retention, and cardinality caps.

## 9. `RemoteIpValve` and Client Addresses Behind a Proxy

### 9.1. Why Can Logged IPs Be Wrong?

A request traversing a reverse proxy:

~~~text
Client public IP: 203.0.113.18
      |
      v
Reverse proxy: 10.10.0.10
      |
      v
Tomcat: 10.10.0.20:8080
~~~

On the raw TCP socket, Tomcat sees peer `10.10.0.10`. To log the real client IP, the proxy must forward trusted metadata, Tomcat must configure `RemoteIpValve`, and `AccessLogValve` must be configured to read that data.

### 9.2. `RemoteIpValve` Processes Forwarded Headers

`org.apache.catalina.valves.RemoteIpValve` interprets headers such as:

- `X-Forwarded-For`: chain of proxy IPs traversed.
- `X-Forwarded-Proto`: original scheme (`HTTPS`/`HTTP`).
- Host/port headers if infrastructure genuinely uses and fully configures them.

Tomcat checks proxies against `internalProxies` and `trustedProxies`; it does not blindly trust every IP in the header. Outside the trust boundary, any client can inject arbitrary headers.

### 9.3. Engine-Level Configuration

Example placing `RemoteIpValve` in `Engine` and `AccessLogValve` in `Host`:

~~~xml
<Engine name="Catalina" defaultHost="localhost">

    <Valve className="org.apache.catalina.valves.RemoteIpValve"
           remoteIpHeader="x-forwarded-for"
           protocolHeader="x-forwarded-proto"
           internalProxies="10.10.0.10/32,10.10.0.11/32"
           requestAttributesEnabled="true" />

    <Host name="localhost" appBase="webapps">
        <Valve className="org.apache.catalina.valves.AccessLogValve"
               directory="logs"
               prefix="http-proxy."
               suffix=".log"
               requestAttributesEnabled="true"
               pattern="client=%a peer=%{peer}a host=%v port=%p method=%m path=%U status=%s duration_ms=%{ms}T" />
    </Host>
</Engine>
~~~

This is a **condensed config diagram**: do not replace your real Engine/Host wholesale and do not use those two example addresses as your production proxy list. Replace `internalProxies` with the exact CIDRs of **proxies you manage**.

### 9.4. Why Is `requestAttributesEnabled` Needed on `AccessLogValve`?

The most commonly missed detail:

- `RemoteIpValve.requestAttributesEnabled` defaults to `true`: it writes the resolved remote address/host/protocol/port into request attributes dedicated to access logging.
- `AccessLogValve.requestAttributesEnabled` defaults to `false`: the Valve ignores those attributes unless explicitly enabled.

`RemoteIpValve` also restores the original request properties after the request exits the Valve, **before access logging runs**. Therefore, without `requestAttributesEnabled="true"` on `AccessLogValve`, logs can still record the peer IP instead of the client IP even when Servlets see the rewritten `getRemoteAddr()`.

### 9.5. Related Request Attributes

Tomcat uses typical attributes:

~~~text
org.apache.catalina.AccessLog.RemoteAddr
org.apache.catalina.AccessLog.RemoteHost
org.apache.catalina.AccessLog.Protocol
org.apache.catalina.AccessLog.ServerPort
org.apache.tomcat.remoteAddr
~~~

Never populate these attributes from browser-sent data to spoof IPs/protocols. They must originate strictly from a verified trust-boundary component.

### 9.6. Ingress Proxies Must Strip Untrusted Headers

The first proxy receiving Internet requests must **strip or overwrite** the forwarding headers it relies on before passing traffic into the trusted zone—such as `X-Forwarded-For`, `X-Forwarded-Proto`, and if used, `X-Forwarded-Host`/`X-Forwarded-Port`.

If the Tomcat Connector remains directly reachable from the Internet, attackers can bypass the proxy and spoof metadata. Use network firewalls/security groups so only authorized proxies can reach the backend.

### 9.7. Comparing Client and Peer

Tomcat 11 supports `%{remote}a` and `%{peer}a` to record remote/client address and connection peer address. When investigating proxy bypass or trust misconfiguration, storing **two clearly defined fields** reveals whether requests arrived via a valid proxy or an external source.

Never treat raw `X-Forwarded-For` as a verified IP list by simply adding `%{X-Forwarded-For}i` to logs. It can hold client-forged strings and introduce log injection or abnormal cardinality.

## 10. Forwarded Scheme, Public Host, and Multi-Layer Routing

### 10.1. One Request Has Multiple Address Layers

~~~text
Browser HTTPS:      api.example.test:443
Edge/CDN:           edge.example.test:443
Reverse proxy:      10.10.0.10:443
Tomcat Connector:   10.10.0.20:8080
Tomcat Context:     /shop
Servlet mapping:    /api/orders/*
Business route:     /api/orders/{orderId}
~~~

These values **are not the same quantity**. A log line containing only `%v`, `%p`, and `%U` may not tell the full routing story. When ingesting into a collector, name fields unambiguously:

| Normalized Field | Source |
|---|---|
| `public_host_verified` | Metadata verified by proxy |
| `tomcat_server_name` | `%v` after Connector/`RemoteIpValve` config |
| `tomcat_server_port` | `%p` per Tomcat semantics |
| `tcp_peer_ip` | `%{peer}a` |
| `client_ip_verified` | `%a` via `RemoteIpValve`/trusted proxies |
| `http_path` | `%U` |
| `http_route` | Route template provided by application router |
| `context_path` | App reads from `HttpServletRequest.getContextPath()` |
| `http_status` | `%s` |

### 10.2. Connector `proxyName` and `proxyPort`

If **all requests on a Connector** share a single fixed public endpoint, you can declare proxy metadata:

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           proxyName="api.example.test"
           proxyPort="443"
           scheme="https"
           secure="true" />
~~~

`proxyName`/`proxyPort` affect `request.getServerName()`/`getServerPort()`. `scheme`/`secure` describe the scheme and security state seen by the application. This is metadata for the app; **it does not enable TLS on the backend Connector**. Use this static model only when the backend truly sits behind a trusted proxy and every request shares the same public hostname.

A Connector serving multiple hosts may require `RemoteIpValve`, multiple virtual Hosts, or another routing mechanism. Never hardcode a single `proxyName` across all requests if it is inaccurate.

### 10.3. `Host` Header and SNI Are Not Synonymous

SNI is the hostname in the TLS handshake, whereas HTTP `Host`/`:authority` belongs to the HTTP request. When TLS terminates at the proxy, Tomcat may never see the original SNI.

To diagnose misrouting, check in order: client hostname, edge SNI and certificate, HTTP `Host` sent by proxy to backend, Tomcat Host mapping, Context path, URL rewrites, and application router.

`%v` does not prove that TLS SNI and the browser's original HTTP `Host` matched. `%{Host}i` can contain attacker-supplied values; use it only in validated audits and never as a trusted identity source.

### 10.4. 3xx Statuses and Redirect Loops

Spikes in 301/302/307/308 can result from:

- Tomcat assuming `http` instead of public `https`.
- Proxy listening on 443 while backend generates URLs with port 8080.
- Missing Context path or trailing slash redirects.
- Application redirecting to an internal hostname.
- Proxy path rewrites causing loops.
- Misaligned `RemoteIpValve` or `proxyName` configuration.

If you must log the `Location` response header for diagnostics, do so temporarily with redaction: `Location` can contain queries, tokens, or PII. Never log `%{Location}o` permanently by default.

## 11. Recording Route Templates and Request IDs

### 11.1. Raw Paths Have Very High Cardinality

~~~text
GET /shop/api/orders/1001
GET /shop/api/orders/1002
GET /shop/api/orders/1003
~~~

`%U` creates three distinct paths, even though all three are handled by one business route:

~~~text
GET /api/orders/{orderId}
~~~

To aggregate p95/p99 latency by route and method, use a **normalized route template**, never raw paths containing IDs as metric labels.

### 11.2. Using `ServletRequest` Attributes in `AccessLogValve`

`AccessLogValve` supports `%{xxx}r` to read request attribute `xxx`:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="http-routes."
       suffix=".log"
       pattern="status=%s duration_ms=%{ms}T method=%m route=%{route.template}r trace=%{trace.id}r" />
~~~

Tomcat **does not automatically know `route.template`**: the application/framework must set this attribute, ideally after routing resolves. If a request is rejected before the app or cannot be routed, the field may be missing; parsers must not blindly default it to `/`.

### 11.3. Example Filter Creating a Correlation ID and Reading Servlet Mapping

~~~java
package com.example.web;

import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.annotation.WebFilter;
import jakarta.servlet.http.HttpServletMapping;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.UUID;

@WebFilter("/*")
public class AccessMetadataFilter implements Filter {

    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {

        if (request instanceof HttpServletRequest http &&
            response instanceof HttpServletResponse res) {

            String correlationId = UUID.randomUUID().toString();

            http.setAttribute("trace.id", correlationId);
            res.setHeader("X-Request-Id", correlationId);

            HttpServletMapping mapping = http.getHttpServletMapping();
            String route = mapping != null
                    ? mapping.getPattern()
                    : "unmapped";

            if (route == null || route.isBlank()) {
                route = "unmapped";
            }

            http.setAttribute("route.template", route);
            http.setAttribute("route.context", http.getContextPath());
        }

        chain.doFilter(request, response);
    }
}
~~~

Here `trace.id` is a **server-generated correlation ID**, not automatically a W3C Trace Context. If the system uses OpenTelemetry, use properly instrumented trace/span IDs to join proxy and app traces rather than generating unrelated IDs at each layer.

### 11.4. Servlet Mapping Is Not Necessarily the Business Route

In an application with `@WebServlet("/api/orders/*")`, `getHttpServletMapping().getPattern()` yields `/api/orders/*`, useful for path grouping.

With Spring MVC, however, `DispatcherServlet` may map `/` for all controllers; the Filter above would record `/` for many distinct endpoints. The **framework router** must set the detailed template after handler resolution, e.g. `/api/orders/{orderId}`. Do not guess business routes from arbitrary URL strings.

### 11.5. Async/Error Dispatches and Missing Metadata

A request can pass through forwards, error dispatches, or Servlet async flows. An attribute written by the first Filter may not reflect the final route. The component knowing the final handler must assign the proper template **before `AccessLogValve` writes the log**.

Requests rejected directly at the Connector lack correlation IDs created by Filters. That is why an app-tier request ID alone cannot confirm whether all edge traffic reached the application.

### 11.6. Never Use Arbitrary IDs as Metric Labels

Do not use the following values as metric labels:

- Raw `%U` with many IDs.
- `%q` and query parameters.
- Session/user IDs.
- Request IDs or trace IDs.
- Raw `Host` or `Referer`.
- Exception messages.

Keep request IDs in logs to look up individual requests, while grouping histograms/metrics by bounded-cardinality fields such as route template, method, status class, and service.

## 12. Combining `AccessLogValve` with Servlet Instrumentation

### 12.1. One Request Has Multiple Spans

~~~mermaid
sequenceDiagram
    participant U as User
    participant P as Proxy
    participant T as Tomcat
    participant A as Servlet/App
    participant D as Database
    U->>P: GET /orders/42
    P->>T: HTTP request
    T->>A: Dispatch
    A->>D: Query
    D-->>A: Result
    A-->>T: Response 200
    T-->>P: HTTP response
    P-->>U: HTTP response
    Note over T,A: Access log measures Tomcat request processing
    Note over A,D: Tracing measures dependency spans
~~~

Access logs answer `status` and `duration` on Tomcat's side. To find which exact database query, cache, downstream network call, or business logic was slow, add application tracing or metrics.

### 12.2. Limitations of Self-Measured Filter Latency

A Filter can measure its own execution time:

~~~java
long startNs = System.nanoTime();
try {
    chain.doFilter(request, response);
} finally {
    long elapsedNs = System.nanoTime() - startNs;
    // Measures only the synchronous Filter/dispatch execution.
}
~~~

**Do not assume this measurement equals `AccessLogValve` duration.** With Servlet async `request.startAsync()`, `chain.doFilter` can return before the response finishes. For end-to-end async duration, use `AsyncListener` or framework instrumentation that tracks true completion.

### 12.3. Multiple Threads Do Not Auto-Propagate Request IDs

Executors, `CompletableFuture`, or reactive frameworks may move execution to different threads. `ThreadLocal`/MDC logging contexts do not automatically cross thread boundaries. Tracing frameworks or explicit context propagation must be configured, cleaned up, and tested.

`AccessLogValve`'s `%I` records the request thread name; it helps correlate with thread dumps, but thread pools reuse threads, so it is not a request ID.

### 12.4. Connection ID Also Differs from Request ID

Tomcat supports `%{c}L` to log a connection identifier. An HTTP/1.1 keep-alive connection can serve many sequential requests; HTTP/2 multiplexes many concurrent streams over one connection.

Use request/trace IDs for per-request correlation. Use connection IDs for investigating connection reuse, network behavior, or proxy routing—not as a business identifier for a single request.

## 13. Conditional Logging and Choosing Valve Scope

### 13.1. `conditionIf` and `conditionUnless`

`AccessLogValve` provides:

- `conditionIf="name"`: logs only if `ServletRequest` attribute `name` is non-null.
- `conditionUnless="name"`: logs unless attribute `name` is non-null.

Example:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="conditional."
       suffix=".log"
       conditionUnless="skip.access.log"
       pattern="%m %U %s %{ms}T" />
~~~

The application can set:

~~~java
request.setAttribute("skip.access.log", Boolean.TRUE);
~~~

However, dropping all health checks can hide when a health endpoint switches to 500 or high latency. Drop or sample only under a policy backed by alternative metrics/alerts, and consider logging health failures.

### 13.2. `condition` Does Not Directly Understand Status Codes

`conditionUnless` checks **the presence of a request attribute**, not expressions like `status < 400`. To separate healthy probes from failing ones, a Filter would need the final response status and set the marker at the right time; with async and error dispatches, status can change after the initial Filter exits.

Never use conditional access logging to suppress mandatory audit logs.

### 13.3. Placing at Engine, Host, or Context?

| Placement | Benefit | Limitation |
|---|---|---|
| `Engine` | Covers multiple virtual hosts and Contexts | Should include explicit vhost/route labels |
| `Host` | Separates traffic per virtual host | Some invalid requests may be rejected before Host resolution |
| `Context` | Separates traffic per WAR | Incomplete for requests rejected before entering Context |
| Multiple levels | Useful for segregated audits/classification | Duplicate lines, higher storage, risk of double-counting |

If multiple `AccessLogValve`s write to **the same file**, write corruption or contention can occur. Tomcat recommends each Valve write to a **distinct file**. Pick one primary log level and add another only with clear justification.

## 14. Protecting Sensitive Data in HTTP Logs

### 14.1. Choose Fields by Need, Not Capability

Tomcat supports many pattern identifiers, which does not mean production should log all of them:

| Field | Risk | Safer Alternative |
|---|---|---|
| `%r` / `%q` | Tokens or OTPs in query strings | `%m %U %H`, redesign APIs to avoid secrets in URLs |
| `%U` | Order/user IDs or secrets in path | Route template or ID-stripped path |
| `%{Authorization}i` | Exposes Bearer/API tokens | Do not log |
| `%{Cookie}i` / `%S` | Exposes `JSESSIONID` | Do not log by default |
| `%{Host}i` | Host spoofing and unbounded cardinality | Ingress allowlist, normalized vhost |
| `%{X-Forwarded-For}i` | Client-forged headers or long proxy chains | `RemoteIpValve` with trusted proxies |
| `%u` | Usernames can be PII | Pseudonymization/retention policy |
| `%{trace.id}r` | Spoofable IDs if taken directly from input | ID verified by server/tracing system |

If a sensitive field must be kept for auditing, define its purpose, read permissions, retention, redaction, encryption, and removal conditions once no longer needed.

### 14.2. Query, Headers, and URL Paths Are Untrusted Data

Clients control much of the URL and headers. Newlines, quotes, or control characters logged unsafely can lead to **log injection** or parser confusion.

Tomcat `AccessLogValve` escapes double quotes, backslashes, control characters, and relevant code points per documentation. Nevertheless, escaping **does not turn `Host`/`X-Forwarded-For` into verified data**. Enforce trust boundaries and size/cardinality limits.

### 14.3. Structured JSON Does Not Automatically Solve Privacy

`JsonAccessLogValve` outputs structured records convenient for collectors. However, if the pattern asks for cookies, session IDs, raw queries, or `Authorization`, JSON still writes that sensitive data.

Start with an allowlist: method, normalized route, status, duration, bytes, connection state, verified client IP when needed, and server-issued correlation ID.

### 14.4. Separate Rotation and Retention of `AccessLogValve`

Per Tomcat 11:

- `rotatable` defaults to `true`.
- `fileDateFormat` defaults to `.yyyy-MM-dd`.
- `buffered` defaults to `true`, so logs may not flush immediately.
- `maxDays` defaults to **`-1`**, meaning rotated logs are never deleted automatically by age.

This differs from JULI file handlers, which typically default to retaining logs for **90 days**. `catalina.out`/stdout and application framework logs also have separate lifecycles.

An example 14-day retention makes sense only when aligned with security/legal policies. Never delete logs actively needed for incident response or mandatory audits.

### 14.5. `maxLogMessageBufferSize` Is Not a Line-Length Limit

Tomcat 11 also has `maxLogMessageBufferSize`, which controls when a large temporary buffer is discarded instead of reused. It is **not** a reliable mechanism to truncate overly long URLs/headers in logs.

To protect against abnormally long paths or headers, enforce Connector/proxy limits, application validation, and proper log policies. Do not expect tweaking a buffer-reuse threshold to prevent log abuse.

## 15. Analyzing Latency, Status, and Routes on Dashboards

### 15.1. Foundational HTTP Metrics

A useful dashboard tracks:

- Requests per second (RPS), broken down by service and route.
- HTTP status counts and 4xx/5xx error rates.
- p50, p95, p99 duration by method and route.
- 301/302/307/308 rates per virtual host.
- Request/response sizes when relevant.
- Connection abort rate via `%X`.
- Share of requests exceeding latency SLOs.
- Comparison of edge, upstream, and Tomcat latencies.
- Traffic skew across Tomcat nodes.
- Trends in requests lacking route templates or correlation IDs.

### 15.2. Computing Error Rates with the Right Denominator

Suppose in a 5-minute window:

~~~text
all_requests        = 10,000
responses_5xx       = 150
total_5xx_rate      = 150 / 10,000 = 1.5%
~~~

Yet if route `POST /api/orders` alone had 200 requests and 100 returned 5xx, that route's error rate is **50%**. A low overall error rate can mask an outage on a critical endpoint.

On dashboards, separate health endpoints, static assets, business APIs, and batch/streaming endpoints consistently.

### 15.3. Percentiles and Sample Data

p95/p99 cannot be computed accurately from an average. You need histograms/distributions or raw latency samples sharing consistent units and time windows.

Questions before comparing p99:

1. Are there enough requests in the measurement window?
2. Did you filter by the same method and normalized route?
3. Are successes and failures separated?
4. Are aborted/timed-out requests included in the sample?
5. Are streaming/large uploads mixed with JSON APIs?
6. Did `AccessLogValve` drop logs due to full disk, pipeline failure, or conditional logging?
7. Are milliseconds mixed with microseconds?

### 15.4. Route Templates Prevent Cardinality Explosion

Reasonable metric labels:

~~~text
service=orders
method=GET
route=/api/orders/{orderId}
status_group=2xx
instance=tomcat-1
~~~

Never use request IDs, session IDs, or raw paths containing millions of order IDs as metric labels. Keep request IDs in logs/traces for debugging without turning each one into a separate time series.

### 15.5. Collection Chain

~~~mermaid
flowchart TD
    A[Tomcat AccessLogValve] --> C[Collector parse and validate]
    B[Reverse proxy access logs] --> C
    C --> N[Normalize units and route labels]
    N --> L[Searchable request logs]
    N --> M[Route/status latency histograms]
    N --> T[Correlate distributed traces]
    M --> E[Alerts for 5xx, p99, redirect loops]
~~~

Collectors must enforce schemas, validation, and retention; if logs from different instances both name a field `duration` with different units, convert them to a single standard unit. Never default missing durations to 0, which artificially makes latency dashboards look healthy.

## 16. Tomcat Duration Is Not End-User Latency

### 16.1. Stages Outside Tomcat

~~~text
Client DNS + TCP/TLS
      |
      v
CDN/WAF queuing and routing
      |
      v
Proxy -> Tomcat network
      |
      v
Tomcat request processing --------- AccessLogValve duration
      |
      v
Proxy buffering/response egress
      |
      v
Client receive and render
~~~

A Tomcat access log showing `duration_ms=200` while the browser records `total=1000ms` does not mean Tomcat mismeasured. The difference can come from proxy queuing, network transit, retries, response buffering, or client processing.

### 16.2. Comparing Four Measurements

~~~text
Client total time:          1,250 ms
Proxy upstream time:          310 ms
Tomcat request duration:      240 ms
Tomcat commit time:            60 ms
~~~

These numbers are synthetic. You cannot simply conclude `1,250 - 240 = 1,010 ms` is purely network time. Check how each layer defines start/end, whether timeouts/retries occurred, and whether clocks are synchronized.

### 16.3. When the Edge Returns 502/504

If the proxy cannot connect to Tomcat:

~~~text
Proxy HTTP 502
Tomcat never receives the request
=> No matching Tomcat access log
~~~

If the proxy times out waiting for the backend:

~~~text
Proxy HTTP 504
Tomcat may still be processing
=> Later Tomcat may log an abort/timeout or another status
~~~

Consequently, edge 5xx counts can exceed Tomcat 5xx counts. Compare across identical time windows, hosts, routes, and correlation IDs instead of looking only at aggregate status counts.

### 16.4. Edge Redirects Differ from Backend Redirects

A 301 HTTP→HTTPS redirect handled by a CDN may never reach Tomcat. A 302 emitted by a Servlet appears in Tomcat's `AccessLogValve`.

When diagnosing redirect loops, inspect both edge and backend, controlled `Location` headers, public schemes, server names, and ports. Never deduce the whole chain from a single log source.

### 16.5. HTTP/2, Keep-Alive, and WebSocket

- HTTP/1.1 keep-alive carries multiple HTTP requests over one connection; access logs normally contain one entry per request.
- HTTP/2 multiplexes multiple streams over one connection; connection ID is not request ID.
- WebSocket opening handshakes appear at the HTTP layer; subsequent messages do not generate new HTTP access log entries.

To measure WebSocket message rates, send latency, or close reasons, instrument WebSocket endpoints and lifecycles separately.

## 17. Lab Exercise: Verifying `AccessLogValve`

### 17.1. Objectives and Environment

Prepare a Tomcat 11 instance running on localhost/staging with a `/shop` application providing:

- `GET /health` returning HTTP 200.
- `GET /missing` returning 404.
- A valid `/api/orders/42` endpoint.
- A controlled test endpoint returning 500 if testing server-error paths.
- A test reverse proxy with an explicit IP/CIDR if testing `RemoteIpValve`.

Never intentionally trigger 500s in production or send real secrets in URLs to verify logging.

### 17.2. Logging Config with Explicit Units

Use this `AccessLogValve` inside an existing Host:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="lab-http."
       suffix=".log"
       encoding="UTF-8"
       rotatable="true"
       maxDays="7"
       pattern="start_ms=%{begin:msec}t end_ms=%{end:msec}t client=%a peer=%{peer}a method=%m path=%U status=%s dur_ms=%{ms}T dur_us=%D commit_ms=%F conn=%X" />
~~~

For `/shop/health`, `%U` shows the path Tomcat received, not an automatic business route template.

### 17.3. Testing Different Statuses with `curl`

~~~bash
curl -i http://localhost:8080/shop/health
curl -i http://localhost:8080/shop/missing

curl -sS -o /dev/null \
  -w 'status=%{http_code} client_total_s=%{time_total}\n' \
  http://localhost:8080/shop/health
~~~

`curl -w` measures **from curl's client perspective**, which differs in definition from Tomcat's `%{ms}T`. On localhost, both measurements may be close yet still differ due to TCP, buffering, and overhead.

### 17.4. Verifying Status and Duration

Confirm `$CATALINA_BASE/logs/lab-http.<date>.log` is created. If buffered logging has not flushed yet, send another request or wait for runtime flush rather than concluding logging is broken.

Verify:

1. Every valid request has a matching log entry.
2. `status` reflects 200/404/500 per actual response.
3. `dur_us` and `dur_ms` match in magnitude after unit conversion.
4. `commit_ms` reflects time to commit rather than client TTFB.
5. `path` excludes query strings.
6. `client` equals `peer` when no trusted proxy rewrites occur.
7. `start_ms` and `end_ms` can correlate timelines.
8. Logs contain no passwords/tokens/query markers.

### 17.5. Testing with Dummy Query Data

~~~bash
curl -i \
  'http://localhost:8080/shop/health?demo_token=NOT_A_SECRET'
~~~

Because the pattern uses `%U` only, the dummy query does not appear **in the Valve's `path` field**. However, proxies and app loggers may log query strings separately; check the entire log pipeline.

### 17.6. Testing Real Client IP Through a Reverse Proxy

In the lab, place a proxy at `10.10.0.10` and restrict Tomcat backend access to only that proxy. The proxy must strip/replace forwarded headers sent by untrusted clients.

Then configure `RemoteIpValve` with the exact proxy CIDR in `internalProxies` and `AccessLogValve.requestAttributesEnabled="true"`. Compare:

~~~text
Before config: client=10.10.0.10, peer=10.10.0.10
After config:  client=203.0.113.18, peer=10.10.0.10
~~~

These addresses are illustrative; actual values depend on topology. If both fields still show the peer IP, inspect the proxy chain, CIDR, request attributes, and Valve order.

### 17.7. Negative Test with Spoofed Headers

From a test client outside the trusted proxy CIDR, test:

~~~bash
curl -i \
  -H 'X-Forwarded-For: 198.51.100.99' \
  -H 'X-Forwarded-Proto: https' \
  http://127.0.0.1:8080/shop/health
~~~

When configured to trust only `10.10.0.10/32`, Tomcat must not accept `198.51.100.99` as the remote client just because the header was sent. In production, the backend Connector should **not be reachable from the Internet**; this direct test is strictly for an isolated lab.

### 17.8. Testing `conditionIf`/`Unless` and Invalid Requests

If conditional logging is enabled, verify both healthy and failing health checks behave per policy. Send an invalid request path **in the lab** to observe how early errors appear in Engine/default Host access logs without ever entering Servlet Filters.

Do not conclude the application never received traffic solely because `trace.id` is absent.

## 18. Case Study: Three Errors with Similar Symptoms

### 18.1. Case A: Tomcat p99 Increases

Symptoms:

~~~text
route=/api/orders/{orderId}
status=200
p99_tomcat_duration_ms jumped from 80 to 900
proxy_upstream_time also increased
~~~

Analysis:

1. Check Connector/thread pool and queued requests.
2. Correlate database/downstream trace spans.
3. Inspect GC/heap pressure.
4. Check slow queries, locks, and application thread saturation.
5. Separate routes/HTTP statuses so static assets do not skew numbers.

Do not start by raising `maxThreads` before knowing where the backend is slow: doing so can push more load onto an already saturated database.

### 18.2. Case B: Users See Slowness While Tomcat Duration Is Low

~~~text
client_total_ms=1500
proxy_total_ms=1400
tomcat_duration_ms=60
status=200
~~~

Suspect DNS/TLS, WAF queues, proxy buffering, edge-to-client network, or edge retries. Check proxy logs, network metrics, and browser timings.

Do not blame the Servlet simply because client total time is high.

### 18.3. Case C: 502s Spike While Tomcat Shows Almost No 5xx

~~~text
proxy status=502
tomcat access log: no matching request
~~~

Possible causes include backend unavailable, connection refused, wrong IP/port routing, DNS issues, exhausted healthy upstream pool, or TLS protocol mismatch between proxy and backend.

Check Connector health and backend routing before inspecting Tomcat's `%s`. No entry does not mean no outage.

### 18.4. Case D: Redirect Loop After Enabling HTTPS

~~~text
Browser: https://api.example.test/order
Proxy: forwards http://10.10.0.20:8080/order
Tomcat thinks scheme=http
App redirects to https://api.example.test/order repeatedly
~~~

Inspect `RemoteIpValve.protocolHeader`, whether the proxy strips/replaces `X-Forwarded-Proto`, Connector `scheme`/`secure`, and `Location` headers. Do not blindly set `secure=true` to mask symptoms when the trust boundary is misconfigured.

## 19. Quick Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| No access log visible | Valve not attached to right Host/Engine, permissions, or buffer not flushed | `server.xml`, log directory, restart/config |
| Two lines per request | Two `AccessLogValve`s writing | Review Engine/Host/Context |
| Duration 1,000x higher than expected | Confused `%D` microseconds with ms | Normalize units |
| `%F` very low while client is slow | Commit time is not end-user TTFB | Compare proxy/client timings |
| Reverse proxy IP logged | `AccessLogValve.requestAttributesEnabled` is false | Enable on `AccessLogValve`, check `RemoteIpValve` |
| Client IP spoofable | Overly broad trust or proxy not stripping headers | CIDR/ingress validation/network ACL |
| `%v`/`%p` wrong public hostname/port | Proxy metadata/Host mapping mismatch | `proxyName`, `proxyPort`, `RemoteIpValve` |
| Repeated 301/302 | Wrong scheme/redirect host | Check public HTTPS and `Location` |
| Route template always `/` | `DispatcherServlet` root mapping | Framework must set business route |
| Log missing `trace.id` | Request rejected before Filter or app didn't set ID | Check Engine/Host and tracing |
| Too many raw path metric series | Using `%U` instead of route template | Normalize routes |
| Log leaks reset token | Pattern includes `%r` or `%q` | Fix pattern, revoke leaked tokens |
| 502/504 at proxy, no Tomcat log | Request never reached Tomcat or timed out before backend | Upstream connection/LB logs |
| 500 in Tomcat, missing app log | Error before servlet, unlogged exception, or logged in JULI | Connector/container logs |
| Access log fills disk | `maxDays=-1` or missing external rotation | Retention, disk alerts |
| JSON parser misses literal key | `JsonAccessLogValve` ignores literal text in pattern | Use supported pattern keys |
| JSON `elapsedTime` looks huge | `%D` is in µs | Convert to ms |
| `%I` cannot isolate one request | Threads are reused | Use request IDs and trace IDs |
| Missing some invalid requests | Valve only on Context | Check Engine/default Host fallback |
| Inconsistent data behind proxy | Node config drift or differing proxy chains | Compare per instance and hop |

## 20. Production Checklist

Before putting latency/status/routing logs into production:

1. Know exact Tomcat version and `CATALINA_BASE` location.
2. Intentionally select `AccessLogValve` placement at Engine/Host/Context.
3. Avoid duplicate logging beyond approved needs.
4. Pattern records method, path, status, and duration with **explicit units**.
5. Distinguish `%D`, `%{ms}T`, `%T`, and `%F`.
6. Standardize timezones and start/end timestamps for correlation.
7. Ensure route templates are populated accurately by the application router.
8. Never use raw paths, queries, or trace IDs as high-cardinality metric labels.
9. Have request/trace IDs generated or verified by a trusted system.
10. Distinguish edge, Tomcat Connector, and vhost hostnames/ports.
11. Configure `RemoteIpValve` `internalProxies`/`trustedProxies` to match topology.
12. First proxy strips/replaces untrusted forwarded headers.
13. Backend Connector is isolated, not directly reachable from public networks.
14. `AccessLogValve` sets `requestAttributesEnabled=true` when processed client IPs are needed.
15. Support comparing client address with peer address during diagnostics.
16. Never log `Authorization`, `Cookie`, `JSESSIONID`, or raw query tokens.
17. Retain IPs/usernames strictly per privacy policy, retention, and access control.
18. Configure rotation/`maxDays` and monitor disk/inodes.
19. For `JsonAccessLogValve`, ensure collectors know exact key names and units.
20. Build dashboards for RPS, 4xx/5xx, and p95/p99 by method/route/instance.
21. Do not equate Tomcat duration with total end-user latency.
22. Correlate with proxy logs, app logs, and traces.
23. Test 200/302/404/500 and upstream 502 scenarios.
24. Run negative tests with spoofed forwarded headers.
25. Test streaming responses, Servlet async, or WebSockets if used by the app.
26. Verify zero token leaks across access/app/proxy logs.
27. Maintain rollback runbooks for pattern or trust-boundary changes.
28. Monitor log schema changes across Tomcat upgrades.

## 21. Summary

**Recording processing duration, HTTP status, and routing information** via `AccessLogValve` is a vital observability layer for Java applications running on Tomcat. `%s` captures HTTP response status, `%U` captures URL path, `%m` captures method, `%v`/`%p` capture server name/port in Tomcat context, `%a` and `%{peer}a` separate client from peer, and `%D`/`%{ms}T`/`%F` track processing duration and response commit timing.

The easiest pitfalls to hit are **confusing latency units**, **assuming behind-proxy IPs are trusted merely because `X-Forwarded-For` exists**, **treating concrete URL paths as route templates**, and **equating Tomcat duration with total user latency**. When using `RemoteIpValve`, establish proper trust boundaries and set `requestAttributesEnabled` on `AccessLogValve` so logs reflect processed values.

For production, pick low-sensitivity patterns with explicit units, log controlled routes and correlation IDs, separate edge errors from Tomcat errors, manage rotation/retention, and build dashboards on bounded-cardinality fields. Access logs deliver the most value when combined with metrics, tracing, and application diagnostics.

## References

- [Apache Tomcat 11.0.29 – The Valve Component](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html): `AccessLogValve`, `%s`, `%D`, `%F`, `%{ms}T`, route/request attributes, `JsonAccessLogValve`, `RemoteIpValve`, and `requestAttributesEnabled`.
- [Apache Tomcat 11.0.29 – HTTP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html): Connector `proxyName`, `proxyPort`, `scheme`, and `secure`.
- [Apache Tomcat 11.0.29 – Proxy Support How-To](https://tomcat.apache.org/tomcat-11.0-doc/proxy-howto.html): reverse proxy mapping and hostname/port handling.
- [Apache Tomcat 11.0.29 – Logging in Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/logging.html): JULI, access logging, stdout, and log pipelines.
- [Apache Tomcat 11 – RemoteIpValve API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/valves/RemoteIpValve.html): proxy chain handling, remote address, and request attributes.
- [Apache Tomcat 11 – AccessLog API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/AccessLog.html): request attributes supporting access logging.
- [Jakarta Servlet 6.1 Specification](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1.html): Servlet requests, filters, async lifecycle, and HTTP mapping.
- [W3C Trace Context Recommendation](https://www.w3.org/TR/trace-context/): `traceparent`, `tracestate`, and distributed trace propagation.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): data protection, correlation, log injection, and retention.
