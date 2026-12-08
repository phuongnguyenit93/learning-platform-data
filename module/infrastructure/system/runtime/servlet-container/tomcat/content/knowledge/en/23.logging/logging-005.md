# `AccessLogValve` and Access Log Patterns

When operating Apache Tomcat, the question "which request reached the machine, what status did it receive, and how long did it take?" often must be answered even when the application logs nothing at all. **`AccessLogValve`** is the Catalina component that writes HTTP access logs according to a configured `pattern`. It helps investigate 4xx/5xx errors, traffic volume, request processing times, connection sources, and the impact of reverse proxies/load balancers.

Access logs are **not** the same as Servlet exception logs, Tomcat JULI logs, or access logs from an upstream Nginx/Apache HTTP Server. One request may produce one access log line on Tomcat, several application log lines, and one proxy log line; these three sources reflect different layers. To avoid false conclusions in production, you must know where each field is measured, its units, how to determine trusted client IPs, file rotation mechanics, and the risks of exposing sensitive data.

In particular, the `%D` pattern token is in **milliseconds on Tomcat 9**, whereas on **Tomcat 10.1/11** it is in **microseconds**. Copying dashboards/parsers across Tomcat branches without adjusting units can skew latency measurements by a factor of 1,000.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish `AccessLogValve`, JULI, application logging, and reverse proxy logs.
- Choose Valve placement at `Engine`, `Host`, or `Context` based on the desired observation scope.
- Configure directory, prefix/suffix, pattern, encoding, buffering, rotation, and retention.
- Read `common` and `combined` presets along with `%a`, `%U`, `%s`, `%b`, `%D`, `%T`, `%F`, `%I`, and `%{xxx}i`/`o` tokens.
- Design log patterns containing enough data for latency and error analysis without recording sensitive query strings, cookies, or session IDs.
- Understand request start/end timestamps, time precision/units, and differences across Tomcat 9/10/11.
- Configure `RemoteIpValve` together with `requestAttributesEnabled` to capture proxy-verified client addresses.
- Know how to use `conditionIf`/`conditionUnless` for special cases and understand the risk of missing events.
- Understand `ExtendedAccessLogValve` and `JsonAccessLogValve` on supported Tomcat branches.
- Diagnose missing files, wrong IPs, duplicate logs, lost lines, wrong timezones, and skewed monitoring metrics.

## 1. Where Do Access Logs Sit in the Request Path?

A normal request passes through the Connector, the Coyote processor, and Catalina pipelines before entering Filters/Servlets. `AccessLogValve` is a Catalina **Valve** placed inside whichever container pipeline it is attached to. Once request processing completes, the Valve records details about the request/response:

~~~text
Browser
   |
   | HTTPS
   v
Reverse proxy / Load balancer
   |
   | HTTP(S) / AJP
   v
Tomcat Connector -> Coyote
   |
   v
Engine pipeline
   |
   +-- Engine-level AccessLogValve (if configured)
   |
   v
Host pipeline
   |
   +-- RemoteIpValve (if present, trusts proxy)
   +-- Host-level AccessLogValve (common example)
   |
   v
Context pipeline
   |
   +-- Context-level AccessLogValve (if present)
   |
   v
Filters / Servlet / framework -> HTTP response
   |
   v
Valve writes access log when request finishes through the pipeline
~~~

The diagram is a conceptual model: each Valve can sit at different levels, and actual execution order depends on configuration. Some requests rejected early during HTTP parsing, or automatically redirected from `/foo` to `/foo/`, **never reach a Servlet**. Tomcat documentation describes how Access Log records them at the appropriate Context/Host/Engine if Tomcat resolves the target, or falls back to AccessLog on Engine/default Host/ROOT when no Context is resolved. Consequently, an access log placed **only on a specific Context** may miss rejected requests sent to the instance.

### 1.1. Log Types That Cannot Replace One Another

| Source | What Does It Record? | Typical Configuration |
|---|---|---|
| `AccessLogValve` | One record/request: IP, method, path, status, bytes, duration | `<Valve>` in `server.xml` or Context descriptor |
| JULI (Tomcat logging) | Container messages, startup, lifecycle errors, stack traces | `$CATALINA_BASE/conf/logging.properties` |
| Application log | Business events, exceptions, correlation IDs | SLF4J/Logback/Log4j2/JUL per application |
| Reverse proxy access log | Requests reaching proxy, selected backend, connect/upstream times | Nginx, Apache httpd, Envoy, LB |
| JVM/GC log | Heap, pauses, garbage collection | JVM options or JFR/monitoring |

**`AccessLogValve` writes files using its own dedicated mechanism, not via Apache Commons Logging/JULI.** Changing `org.apache.catalina` levels in `logging.properties` does not change `AccessLogValve`'s `pattern` or file output location. Conversely, editing `AccessLogValve` does not add application exception stack traces.

An HTTP 500 request can have `status=500` in the access log without any exception log if the app intentionally returned 500. Conversely, a caught exception returning HTTP 200 may appear only in application logs. Finding the root cause requires correlating both.

## 2. Choosing Scope: Engine, Host, or Context

Tomcat allows attaching `AccessLogValve` to three primary containers:

| Placement | Typical Scope | When Appropriate |
|---|---|---|
| `Engine` | Requests passing through the Engine and all its Hosts | Want one shared logging layer at Engine/instance level |
| `Host` | Requests for a virtual Host and its Contexts | Common for per-hostname/Host access logging |
| `Context` | Requests belonging to one web application | Need separate policy, retention, or format for a single WAR |

Example for Host `localhost` in `$CATALINA_BASE/conf/server.xml`:

~~~xml
<Host name="localhost" appBase="webapps"
      unpackWARs="true" autoDeploy="true">
    <Valve className="org.apache.catalina.valves.AccessLogValve"
           directory="logs"
           prefix="localhost_access_log"
           suffix=".txt"
           pattern="common" />
</Host>
~~~

This is a **fragment** showing Valve placement inside an existing Host, not an instruction to create a duplicate Host. If the Host already has an `AccessLogValve`, edit the **existing Valve** or plan separation carefully rather than pasting another Valve without checking.

### 2.1. Avoiding Duplicate Writes and File Collisions

- Placing `AccessLogValve` at both Engine level and Host level can log a single request into **two files**. That may be intentional, but easily causes analytics to double-count RPS if both are aggregated.
- When using multiple `AccessLogValve`s, **each Valve must write to a distinct output file** via `directory`, `prefix`, and `suffix`. Two independent writers targeting the same file can interleave data and break rotation.
- If using a Context-specific log due to sensitive data, still evaluate whether Engine/Host/proxy logs also record sensitive details from that Context.
- Do not treat the absence of a request in a Context log as proof it never reached Tomcat: the request may have been rejected before Context resolution.

### 2.2. Logging When a Host Has Multiple Contexts

A single Host serving `/catalog`, `/reports`, and `/manager` can route all of them into one Host `AccessLogValve`. Use `%U` to identify paths, but do not rely on path prefixes alone to classify sensitive resources: URL rewriting, proxy path mapping, or special routing can change how paths appear. For Manager/JMX, restrict network access and keep separate audits rather than relying solely on filtering access log lines.

## 3. Minimal Configuration and File Lifecycle

Production-like example for **Tomcat 10.1/11**:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="app_access"
       suffix=".log"
       pattern="%a %t %m %U %s %b %{ms}T"
       rotatable="true"
       fileDateFormat=".yyyy-MM-dd"
       buffered="true"
       encoding="UTF-8"
       maxDays="14" />
~~~

Place this snippet **inside the chosen `Host`/`Engine`/`Context`**, not directly under `Server` or `Service`. Values like `maxDays="14"` are **illustrative only**: pick retention based on traffic volume, disk capacity, legal requirements, and organizational policy.

If `CATALINA_BASE=/srv/tomcat-instance-a`, a typical file on a hypothetical date 2026-11-28 would be:

~~~text
/srv/tomcat-instance-a/logs/app_access.2026-11-28.log
~~~

The filename is built from **prefix + timestamp per `fileDateFormat` + suffix**. `directory="logs"` is relative to `CATALINA_BASE`, not necessarily the process working directory. If `rotatable=false`, the timestamp portion of the filename is omitted and Tomcat performs no date-based file rotation.

### 3.1. Key Attributes

| Attribute | Meaning | Default / Note per Tomcat 10.1/11 Docs |
|---|---|---|
| `className` | Concrete Valve class | `org.apache.catalina.valves.AccessLogValve` |
| `directory` | Log directory | `logs`, relative to `CATALINA_BASE` |
| `prefix` | Filename prefix | `access_log` if omitted |
| `suffix` | Filename suffix | Empty string if omitted |
| `pattern` | Record tokens or `common`/`combined` | Must be set for required observability fields |
| `encoding` | Log file character set | `UTF-8` |
| `buffered` | Whether writes are buffered | Default `true` |
| `rotatable` | Rotate file when formatted timestamp changes | Default `true` |
| `fileDateFormat` | Timestamp portion of filename | Default `.yyyy-MM-dd` |
| `renameOnRotate` | Attach timestamp only when rotating | Default `false` |
| `maxDays` | Max age in days to retain rotated files | Default `-1` (no automatic age-based deletion) |
| `requestAttributesEnabled` | Use attributes set by `RemoteIpValve`/similar Valves | Default `false` |
| `conditionIf`/`conditionUnless` | Log conditionally by request attribute | Use only with clear justification |
| `locale` | Locale for custom formatted timestamps | Defaults to JVM locale; CLF uses `en_US` |

Tomcat uses its own file-writing logic optimized for high request rates. `buffered=true` generally keeps overhead low, though a log line **may not appear immediately** on disk. `buffered=false` writes sooner after each request at the cost of higher I/O. Never equate buffered writes with `fsync` or crash durability across process/OS failures.

## 4. `common` and `combined` Presets

Tomcat supports two standard aliases:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs" prefix="access" suffix=".log"
       pattern="common" />
~~~

`common` expands to **Common Log Format (CLF)**:

~~~text
%h %l %u %t "%r" %s %b
~~~

In order: remote hostname/IP, identd username (usually `-`), authenticated username, CLF timestamp, request line, status, and response body bytes sent.

Example **simulated data**:

~~~text
192.0.2.10 - - [28/Nov/2026:15:23:07 +0700] "GET /catalog/items HTTP/1.1" 200 5321
~~~

With `pattern="combined"`, Tomcat appends `Referer` and `User-Agent` headers after `common`:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs" prefix="access" suffix=".log"
       pattern="combined" />
~~~

Simulated example:

~~~text
192.0.2.10 - - [28/Nov/2026:15:23:07 +0700] "GET /catalog/items HTTP/1.1" 200 5321 "https://app.example.test/catalog/" "ExampleClient/1.0"
~~~

**Security warning:** `common` includes `%r` (request line) and `combined` adds `Referer` and `User-Agent`. URLs/query strings or `Referer` headers can accidentally expose emails, reset codes, OAuth authorization codes, tokens, or personal data. `combined` is convenient for web analytics, but **is not necessarily appropriate by default in production handling sensitive data**. A minimal pattern separating `%m` and `%U` is usually safer to control.

## 5. Basic Tokens in Patterns

Custom patterns combine literal text and tokens starting with `%`:

| Token | Value | Use Case / Caveats |
|---|---|---|
| `%%` | Literal percent sign `%` | Use when a literal `%` is needed |
| `%a` | Remote IP after request processing | With reverse proxies, verify the trust chain |
| `%A` | Tomcat's local IP | Useful on multi-interface hosts |
| `%h` | Remote hostname, or IP if no reverse DNS | Can interact with Connector `enableLookups` |
| `%l` | identd username | Per Tomcat docs, normally always `-` |
| `%u` | Authenticated user, or `-` | May be PII; do not log by default |
| `%t` | Common Log Format timestamp | Read with timezone offset |
| `%r` | First line of the request | Can expose query strings and sensitive URIs |
| `%m` | HTTP method, e.g. `GET`/`POST` | Lower risk than logging full request line |
| `%U` | Requested URL path | Fits per-endpoint metrics; still check for IDs/tokens in paths |
| `%q` | Query string, prefixed with `?` if present | **Avoid by default** as it often holds PII/tokens |
| `%s` | HTTP response status | Analyze 2xx, 4xx, 5xx |
| `%b` | Bytes sent excluding headers; `-` if 0 | `0` rendered as `-` in some cases |
| `%B` | Bytes sent excluding headers, numeric | Displays `0` instead of `-` |
| `%H` | Request protocol, e.g. `HTTP/1.1` | HTTP/2 proxies may speak HTTP/1.1 upstream |
| `%p` | Local port receiving request | Tomcat's port, not necessarily the public port |
| `%v` | Local server name | Useful for virtual hosts |
| `%I` | Name of thread handling the request | Correlate with thread dumps |
| `%X` | Connection status when response completes | `X` aborted; `+` keep-alive; `-` closed |
| `%S` | Valid `HttpSession` ID if present | **Never log**: session IDs are bearer credentials |

Do not pick `%S` to "count users" and never log `%{JSESSIONID}c` for production debugging. One user can have multiple sessions, an unauthenticated session may exist, and leaked session IDs allow session hijacking.

### 5.1. Interpreting `%b` and Byte Counts

Per Tomcat documentation, `%b` and `%B` count response body bytes **excluding HTTP headers**, not total wire bytes and not request body bytes received by the server. When `sendfile` is used, data may be written asynchronously by another thread and `AccessLogValve` may know only the bytes **handed off to the sendfile thread**. Do not use this metric for exact egress billing or TLS record volume.

### 5.2. When `%h` Differs from `%a`

`%a` is an IP address, whereas `%h` can resolve to a hostname if the Connector enables reverse DNS lookups. Reverse DNS is rarely needed in production access logs because it adds latency and DNS dependency; use `%a` when you only need the resolved address.

## 6. Processing Time: `%D`, `%T`, `%F`, and Units

This is the most critical detail to verify when building dashboards:

| Token | Tomcat 9 | Tomcat 10.1/11 | Interpretation |
|---|---|---|---|
| `%D` | **Milliseconds** | **Microseconds** | Request processing time at Tomcat layer |
| `%T` | Seconds with millisecond resolution as documented in Tomcat 9 | Seconds | Request processing time in seconds |
| `%F` | Milliseconds | Milliseconds | Time taken to commit the response |
| `%{ms}T` | Verify support on target version | Milliseconds | Explicit unit alternative to `%D` |
| `%{us}T` | Verify support on target version | Microseconds | Equivalent to `%D` on Tomcat 10.1/11 |
| `%{fracsec}T` | Depends on target version | Fractional seconds | Use when observing second-scale precision |

Example when a request takes **125 ms**:

~~~text
Actual elapsed time (illustrative): 125 milliseconds
Tomcat 9,    %D -> 125
Tomcat 10.1, %D -> 125000
Tomcat 11,   %D -> 125000
Tomcat 11,   %{ms}T -> 125
~~~

**Never** combine `%D` data from Tomcat 9 and Tomcat 11 into the same histogram without unit normalization. If a log parser treats every value as milliseconds, a 125 ms request on Tomcat 11 will be plotted as 125 seconds.

`%F` measures time to **commit the response**, which is not identical to network "Time To First Byte" seen by browsers/proxies. Tomcat processing time excludes client DNS, external TLS handshakes, proxy queuing, and browser rendering. With streaming, async requests, or `sendfile`, carefully evaluate the exact endpoint where the Valve stops the clock.

### 6.1. Using Explicit Units for Dashboards

Example for Tomcat 10.1/11:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs" prefix="latency_access" suffix=".log"
       pattern="%{begin:msec}t %a %m %U %s %B %{ms}T %F %I" />
~~~

`%{begin:msec}t` is the request start timestamp in epoch milliseconds. `%{ms}T` is elapsed time in milliseconds. `%F` is time to commit response in milliseconds. When ingesting into a log pipeline, name fields with explicit units like `duration_ms` and `commit_ms` rather than an ambiguous `duration` column.

A request waiting long on a service/DB may have `%F` close to `%{ms}T` if the response commits late. Conversely, streaming responses may commit early while taking much longer to finish completely. Use real measurements and backend traces to explain the difference.

## 7. Timestamps: Start, End, Timezone, and Custom Formats

Tomcat supports additional custom timestamps:

| Token | Meaning |
|---|---|
| `%t` | CLF timestamp, e.g. `[28/Nov/2026:15:23:07 +0700]` |
| `%{msec}t` | Milliseconds since Unix epoch, defaulting to request completion time |
| `%{begin:msec}t` | Epoch milliseconds at request start |
| `%{end:msec}t` | Epoch milliseconds at request end |
| `%{yyyy-MM-dd'T'HH:mm:ss.SSSZ}t` | Time formatted using Java `SimpleDateFormat` |
| `%{begin:yyyy-MM-dd'T'HH:mm:ss.SSSZ}t` | Same, using request start time |

Special formats `sec`, `msec`, and `msec_frac` **cannot be mixed with `SimpleDateFormat` inside a single token**. If you need two timestamps, add two separate tokens and name columns explicitly:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       pattern="%{begin:msec}t %{end:msec}t %m %U %s %{ms}T" />
~~~

A log record may describe a request that **started before midnight and finished after midnight**; which daily file receives it depends on rotation configuration and when Tomcat writes the record, so do not equate filename date with request start date. Preserve timezone offsets or normalize all records to UTC in the analytics pipeline.

`locale` affects certain explicitly formatted timestamps; CLF timestamps are formatted by Tomcat in `en_US`. Filename `fileDateFormat` follows its own Tomcat-documented rule fixed to the `en_US` locale. Never change OS timezones assuming every log consumer interprets them identically.

## 8. Accessing Headers, Cookies, and Attributes in Patterns

Beyond single-character tokens, `AccessLogValve` supports `%{xxx}X` where `xxx` is a header/attribute name or unit:

| Token | Data Source | Purposeful Example |
|---|---|---|
| `%{X-Request-ID}i` | HTTP request header client → server | **Sanitized/verified** correlation ID |
| `%{X-Request-ID}o` | HTTP response header server → client | Correlation ID emitted by proxy/app |
| `%{User-Agent}i` | Inbound header | Client agent; may contain PII/spoofed data |
| `%{Location}o` | Outbound header | Debug redirects, though may contain tokens/PII |
| `%{JSESSIONID}c` | Session cookie | **Do not log in production** |
| `%{tenant}r` | `ServletRequest` attribute `tenant` | Do not log if value is sensitive |
| `%{cartId}s` | `HttpSession` attribute `cartId` | Avoid logging personal state |
| `%{remote}a` | Effective remote address | Processed via proxy trust policy |
| `%{peer}a` | TCP/AJP peer address connecting to Tomcat | Useful to distinguish proxy from client |
| `%{ms}T` | Elapsed time | Use explicit millisecond units |
| `%{c}L` | Connection identifier | Do not treat as a unique request ID |

In systems with tracing, a correlation ID can come from `traceparent` (W3C Trace Context) or an edge-proxy-issued ID header. Never trust arbitrary client-sent `X-Request-ID` values: enforce length/character limits, and never use it for access control or as an unbounded-cardinality metric label.

### 8.1. Controlled Correlation ID Pattern

Example **minimizing sensitive data** for Tomcat 10.1/11:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="catalog_access"
       suffix=".log"
       pattern="%{begin:msec}t %a %m %U %s %B %{ms}T %{X-Request-ID}o" />
~~~

Here, the application or proxy attaches a generated, validated `X-Request-ID` to the response. If the header is absent, the log writes the missing-value placeholder per implementation rules. To correlate requests with application logs, ensure the same ID is placed into the app's logging context (MDC) and cleared after the request so it never leaks across worker threads.

This pattern intentionally **excludes** `%q`, `%r`, `%S`, `%{Cookie}i`, and `%{Authorization}i`. However, `%U` itself can still expose emails, order numbers, or tokens if URLs embed them in paths; patterns do not automatically redact sensitive path segments.

### 8.2. Example Output

For a simulated request:

~~~http
GET /catalog/products HTTP/1.1
Host: app.example.test
~~~

The pattern can produce an illustrative line:

~~~text
1795850587000 192.0.2.10 GET /catalog/products 200 5321 127 rq-7c12ab
~~~

Here `127` is **milliseconds** because `%{ms}T` is used, not microseconds. All values are completely synthetic, not real logs from any system.

## 9. Access Logs When Tomcat Sits Behind a Reverse Proxy

A typical production topology is:

~~~text
Browser 203.0.113.10
      |
      | HTTPS
      v
Reverse proxy 10.50.0.5
      |
      | Internal HTTP + proxy-normalized X-Forwarded-*
      v
Tomcat 10.50.0.11
      |
      v
AccessLogValve
~~~

Without proxy-aware configuration, `%a` may record `10.50.0.5` (the proxy) rather than the browser's IP. Some deployments want to log **both the verified client IP and the actual peer IP**, yet you must never read raw client-supplied `X-Forwarded-For` and treat it as trusted.

### 9.1. `RemoteIpValve` + `requestAttributesEnabled`

Example inside a **Host** in Tomcat 10.1/11 when trusting only proxy `10.50.0.5`:

~~~xml
<Host name="app.internal.example.test" appBase="webapps">
    <Valve className="org.apache.catalina.valves.RemoteIpValve"
           internalProxies="10.50.0.5/32"
           remoteIpHeader="x-forwarded-for"
           protocolHeader="x-forwarded-proto"
           protocolHeaderHttpsValue="https" />

    <Valve className="org.apache.catalina.valves.AccessLogValve"
           directory="logs"
           prefix="app_access"
           suffix=".log"
           requestAttributesEnabled="true"
           pattern="%{begin:msec}t %a %{peer}a %m %U %s %{ms}T" />
</Host>
~~~

This snippet **only illustrates two Valves inside an existing Host**. Never create a duplicate Host or paste whole configs onto an instance with mismatched Host/Engine names. `RemoteIpValve` sets request attributes such as `org.apache.catalina.AccessLog.RemoteAddr`, while `AccessLogValve` requires `requestAttributesEnabled="true"` to consume those values for supported fields.

A mandatory security requirement is that **the first proxy in the trust chain must strip/overwrite forwarded headers sent by external clients**. In Tomcat 11, `internalProxies` configuration accepts CIDR; check the corresponding syntax when running Tomcat 9/older branches. Default internal network lists may be broader than your trusted topology; do not leave defaults if untrusted clients exist on those networks.

### 9.2. Distinguishing Three Addresses

| Concept | Example | Meaning |
|---|---|---|
| Proxy-verified client IP | `203.0.113.10` | Client sending the request from the Internet |
| Connection peer to Tomcat | `10.50.0.5` | Proxy directly opening the connection to the Connector |
| Local Tomcat address | `10.50.0.11` | Connector interface receiving the request |

When configured properly, you can log `%a` for the client derived from trusted proxy metadata and `%{peer}a` to observe the actual network hop. When using AJP or multi-hop proxies, behavior can vary depending on how metadata is forwarded; cross-check proxy logs and perform controlled spoofing tests in staging.

### 9.3. Do Not Just Add `%{X-Forwarded-For}i`

The pattern:

~~~text
%{X-Forwarded-For}i
~~~

only writes the **raw request header string**; it does not verify which IP came from a trusted proxy or whether the client forged the header. Using this raw string as an IP for audits, IP allowlists, fraud detection, or rate limiting can lead to flawed security decisions. For trustworthy client IPs, enforce the trust chain at the edge and Tomcat, not via a log token.

## 10. Dedicated Patterns for Error and Latency Analysis

An access log should carry enough detail to answer:

- How many requests returned 4xx/5xx by path and method?
- Which endpoints have high p95/p99 latency?
- On which node/Host are errors concentrated?
- Did errors originate before the Servlet, inside Tomcat, at the proxy, or in the database?
- What patterns appear when clients abort connections?

Recommended pattern for Tomcat 10.1/11:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="service_access"
       suffix=".log"
       pattern="%{begin:msec}t %v %a %{peer}a %m %U %s %B %{ms}T %F %I %X %{X-Request-ID}o"
       requestAttributesEnabled="true" />
~~~

Configure log parsers with **explicit column schemas** or switch to JSON to avoid breakage when fields contain spaces. If `%U` logs complex/encoded paths, verify the parser matches Tomcat's escaping rules. Never compute p95 from successful requests alone: timed-out and rejected requests also affect user experience.

### 10.1. Understanding `%X`: Connection Status

Per documentation, `%X` has three states:

- `X`: connection aborted before the response completed.
- `+`: connection may be kept alive after the response.
- `-`: connection will close once the response finishes.

`%X` is not an HTTP status code, an LB retry count, or a network ping result. Even an HTTP 200 request can experience a client disconnect depending on timing/streaming; correlate with proxy and application logs.

### 10.2. `%I` and Thread Dumps

`%I` is the name of the thread that processed the request. When suspecting worker thread exhaustion, you can find thread names appearing frequently in slow logs and compare them with `jcmd Thread.print`/thread dumps taken at the time of the incident. Thread names are reused across many requests; `%I` is **not an immutable request ID** and cannot reliably link a finished request to a thread dump taken much later.

## 11. Conditional Logging: `conditionIf` and `conditionUnless`

Tomcat supports conditional logging based on request attributes:

| Valve Attribute | When Is the Access Log Line Written? |
|---|---|
| `conditionIf="auditThis"` | Written only when `ServletRequest.getAttribute("auditThis") != null` |
| `conditionUnless="skipAccessLog"` | Written only when attribute `skipAccessLog` is `null` |
| `condition="skipAccessLog"` | Legacy alias equivalent to `conditionUnless` |

Example for **lab** purposes: suppress logging for health-endpoint checks from a trusted source to reduce log volume. Inside a configured Context or Host:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="app_access"
       suffix=".log"
       conditionUnless="skipAccessLog"
       pattern="%a %m %U %s %{ms}T" />
~~~

An application Filter running on Tomcat 10.1/11 can set the attribute:

~~~java
package com.example.catalog.web;

import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.annotation.WebFilter;
import java.io.IOException;

@WebFilter(urlPatterns = "/health/ready")
public final class SuppressLabHealthAccessLog implements Filter {
    @Override
    public void doFilter(ServletRequest request,
                         ServletResponse response,
                         FilterChain chain)
            throws IOException, ServletException {
        // Use only in labs with alternative observability policies.
        request.setAttribute("skipAccessLog", Boolean.TRUE);
        chain.doFilter(request, response);
    }
}
~~~

Tomcat checks the **request attribute**, not a client-sent `skipAccessLog` header. Requests rejected **before reaching the Filter** lack this attribute and will still be logged by the container. If the app uses special dispatchers or async flows, test the Filter execution path and logging timing.

**Warning:** suppressing health requests can hide scanning, DoS traffic, or real readiness failures. In production, default to **logging all** significant requests, or suppress only a very narrow category when reliable proxy logs/metrics exist. `conditionIf` carries an even higher risk of accidentally dropping all requests if the app fails to set the attribute; test normal, error, and early-reject cases.

## 12. Rotation and Retention: Preventing Disk Exhaustion

Access logs grow quickly on high-traffic systems. With an average line of ~220 bytes and 2,000 requests/second:

~~~text
2,000 request/s × 220 byte/line = 440,000 byte/s
≈ 38 GB/day (decimal, example only, excluding other logs).
~~~

With 14-day retention, plan for hundreds of GB per node unless compressing, forwarding, or deleting per policy. Measure actual figures, since `combined`, `Referer`/`User-Agent`, custom headers, and long paths can increase line sizes.

### 12.1. Daily or Hourly Rotation

Tomcat defaults to `rotatable=true` and `fileDateFormat=".yyyy-MM-dd"`. Example:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access"
       suffix=".log"
       fileDateFormat=".yyyy-MM-dd.HH"
       rotatable="true"
       maxDays="7"
       pattern="%a %m %U %s" />
~~~

With this format, Tomcat switches files whenever the hour part of the timestamp changes. `maxDays` limits the age of rotated files managed by Tomcat; it does not cap the size of the active open file. Do not leave `maxDays=-1` (infinite retention by default) on systems with strict disk limits.

### 12.2. `renameOnRotate`

- `renameOnRotate=false` (default): the active file already includes the date in its name, e.g. `access.2026-11-28.log`; at day rollover, Tomcat closes it and opens a new file.
- `renameOnRotate=true`: the active file keeps a stable name like `access.log`, and at rotation Tomcat renames it to append the timestamp.

If a log collector/sidecar tails a specific path, these two modes behave differently. Verify whether the collector tracks file renames/inodes and whether it duplicates or drops lines across day boundaries.

### 12.3. Tomcat Rotation vs. OS `logrotate`

Do not let both Tomcat and external `logrotate` arbitrarily rename/delete **the same active file** without a coordinated reopen design. If an external tool renames the file while Tomcat continues writing to the old file handle, logs may appear "lost" even though the process keeps writing.

`checkExists` on `AccessLogValve` checks whether the file still exists before writing, aiding certain external file-management scenarios, but does not automatically solve every race between writer, rotator, and collector. Let one component own rotation/retention and test it under load.

### 12.4. Access Permissions and Disk Space

The log directory must be writable by the Tomcat OS account and must not sit inside `webapps` or static WAR folders. Restrict read access to logs and backups because they contain IPs, paths that can identify users, timestamps, and request metadata. Monitor free disk space and inodes; a full disk can stop `AccessLogValve` writes or break applications/containers.

## 13. Logging in Containers/Kubernetes and Collectors

In containers, most apps write to stdout/stderr for runtime collection; `AccessLogValve`, however, **writes to files in `CATALINA_BASE/logs` by default** and does not automatically go to stdout just because JULI logs to console. You must plan to:

- Attach a volume with proper permissions and capacity for access log files, with an appropriate lifecycle.
- Run an agent/sidecar/collector to tail the files and ship them centrally, handling rotation/renames cleanly.
- Or use a tested mechanism to direct access logs to stdout/stderr if the platform requires it—never assume stdout is `AccessLogValve`'s default target.
- Attach instance/pod/Host/Context labels in the **pipeline**, avoiding high-cardinality labels from raw URLs.
- Design backpressure and behavior when the collector is unavailable so disk space does not fill.

Do not confuse `catalina.out` with access log files. `catalina.out` is typically console redirection from certain Unix launch scripts, not a uniform standard output across all Tomcat modes, especially systemd services, Windows services, or containers.

## 14. Structured Access Logs: Extended and JSON

Tomcat provides additional Valves for access logging:

### 14.1. `ExtendedAccessLogValve`

`ExtendedAccessLogValve` writes in W3C Extended format using different token names than `AccessLogValve`:

~~~xml
<Valve className="org.apache.catalina.valves.ExtendedAccessLogValve"
       directory="logs"
       prefix="w3c_access"
       suffix=".log"
       pattern="date time c-ip cs-method cs-uri-stem sc-status time-taken-ms" />
~~~

Notable tokens:

- `date` and `time`: GMT date/time.
- `c-ip`: client IP.
- `cs-method`: HTTP method.
- `cs-uri-stem`: URL path.
- `sc-status`: response status.
- `time-taken-ms`: elapsed time in milliseconds.

This uses **W3C Extended** syntax, not interchangeable with `%a %m %U %s` from default `AccessLogValve`. Tomcat 11 docs also list `time-taken-us`, `cs-uri-query`, headers, and app-specific values. Avoid query strings to protect sensitive data.

### 14.2. `JsonAccessLogValve`

Tomcat 10.1/11 includes `org.apache.catalina.valves.JsonAccessLogValve`, which uses the **same style of pattern tokens** as `AccessLogValve` but emits JSON objects:

~~~xml
<Valve className="org.apache.catalina.valves.JsonAccessLogValve"
       directory="logs"
       prefix="access_json"
       suffix=".json"
       pattern="%a %m %U %s %D %{X-Request-ID}o"
       buffered="true" />
~~~

With the JSON Valve, `%s` maps to key `statusCode`, `%U` maps to `path`, `%m` maps to `method`, and `%D` maps to `elapsedTime`; outbound headers can appear under a `responseHeaders` object. `%D` on Tomcat 10.1/11 is in **microseconds**, so collectors must convert to milliseconds when needed. **Literal text outside pattern tokens is ignored.** You cannot define custom JSON keys by typing `status=` or JSON braces around tokens.

Illustrative JSON record shape (exact keys/types/structure depend on version):

~~~json
{
  "remoteAddr": "192.0.2.10",
  "method": "GET",
  "path": "/catalog/products",
  "statusCode": "200",
  "elapsedTime": "127000",
  "responseHeaders": {
    "X-Request-ID": "rq-7c12ab"
  }
}
~~~

**Do not copy the sample above as an immutable JSON schema**; verify actual output, types, and keys on your exact target Tomcat version before building dashboards/parsers. For instance, `127000` represents **127 ms** in `%D` microseconds on Tomcat 10.1/11, not 127,000 ms. If a log pipeline requires a long-term stable schema, version your parsers and test across upgrades.

### 14.3. Choosing a Log Format by Purpose

| Format | Human Readability | Machine Parsability | Notes |
|---|---|---|---|
| `common` / `combined` | High | Fair, with standard CLF parsers | Prone to sensitive URIs/queries, Referer/UA |
| Custom text pattern | High if few columns | Requires explicit column schema | Explicit field choice; watch escaping/delimiters |
| Extended/W3C | Fair | Good with W3C parsers | Tokens and rules differ from custom text |
| JSON Access Log | Medium | Excellent for JSON pipelines | Uses tokens only; literal text cannot set keys |

Never assume JSON automatically sanitizes sensitive data. Choosing `%S`, `%q`, or `%{Authorization}i` still writes sensitive values into JSON.

## 15. Security of Access Logs and Personal Data

**Access logs are operational data, yet can still be sensitive data.** Seemingly harmless fields like URL path, IP, and User-Agent combined with timestamps can reveal user behavior or identify devices/individuals.

### 15.1. Do Not Log the Following by Default

| Source | Example Token/Method | Risk |
|---|---|---|
| Session ID | `%S`, `%{JSESSIONID}c`, `%{Cookie}i` | Session hijacking while ID remains valid |
| Authorization header | `%{Authorization}i` | Exposes Bearer tokens, Basic credentials |
| Set-Cookie response | `%{Set-Cookie}o` | Exposes server-issued sessions/tokens |
| Query string | `%q`, `%r` on URLs with queries | Exposes reset tokens, emails, OAuth codes |
| Referer | `combined` or `%{Referer}i` | Can expose prior page URLs containing sensitive data |
| User/session attributes | `%{xxx}s` and `%{xxx}r` | Exposes business data/PII |
| URL path containing secrets | `%U` if app embeds tokens in paths | Secret extraction even without `%q` |

Tomcat escapes certain dangerous characters in log fields (such as quotes, newlines, control characters) to mitigate log-format injection, but **escaping is not redaction and does not make sensitive data safe to store**. A real token remains a real token after escaping.

### 15.2. Data Minimization Principles

1. Define logging goals: incident response, SLA, capacity, audit; do not log "everything" out of convenience.
2. Avoid raw queries/headers/cookies unless genuinely justified and reviewed.
3. Use low-cardinality URL templates/route names in analytics where possible instead of raw path IDs.
4. Secure permissions on log files, collectors, storage, backups, exports, and log search access.
5. Enforce policy-compliant retention and delete data per applicable obligations.
6. Verify redaction at **every hop**: browser, LB, Tomcat, app logs, traces, APM, and log shipping.
7. Use short correlation IDs containing no user-identifying info; never reuse that ID as an auth token.

When temporary sensitive logging is needed during an incident, prefer an isolated environment with time-bounded approval, strict access control, and post-incident disablement and data cleanup per policy.

## 16. Log Analysis: What Can Be Measured and What Cannot?

Access logs are useful for computing:

- Request rates by HTTP status, method, or normalized endpoint paths.
- HTTP 5xx/4xx error rates by node and over time.
- Latency distributions to estimate p50/p95/p99 for **recorded** requests.
- Relative response body volume to spot traffic anomalies.
- Client abort indicators via `%X`.
- Partial retry/routing behavior when IDs/nodes are logged and correlated with proxy logs.

They **do not directly provide**:

- Root causes of slow database queries, exception stack traces, or SQL statements.
- Full client DNS/TLS time, LB network/queue time, or browser render time.
- Exact online user counts from IP/session alone.
- Requests that never reached Tomcat or were blocked by a proxy.
- Request records lost on process crash, unflushed buffers, or collector outages.

### 16.1. Example: Extracting 5xx Errors from Normalized JSON

Once the collector normalizes records into JSON objects with `statusCode` and `path`, you can use `jq` in a lab:

~~~bash
# Run only on authorized JSON log data.
# Use tonumber since parsers/sources may store statusCode as a string.
jq -r 'select((.statusCode | tonumber) >= 500) | .path' access.json
~~~

This example reads an existing log file; it neither alters Tomcat configuration nor creates production metrics. To compute an error rate, divide failed requests by **total matching requests in the same time window** within the right Host/Context scope; never double-count proxy logs alongside Tomcat logs.

### 16.2. p95 Cannot Be Read from a Single Line

`%{ms}T` is the duration of a single request. p95 is a **percentile statistic** over a population of requests in a defined time window. Use histograms/distributions with sufficient sample size, segmented by endpoint and status if needed. Never call a single 950 ms request "p95" without a distribution.

## 17. Diagnosing Common Logging Issues

| Symptom | Possible Cause | How to Check |
|---|---|---|
| No access log file | Valve not attached to right Host/Context, wrong `directory`, write permission | Check active `server.xml`/Context, `CATALINA_BASE`, and startup logs |
| File written in "wrong place" | Confused `CATALINA_HOME` with `CATALINA_BASE` | Check instance `BASE` and relative/absolute `directory` |
| Lines appear delayed | `buffered=true` or collector hasn't flushed/tailed yet | Check after request completion and inspect collector lag |
| Two lines per request | `AccessLogValve` configured on both Engine and Host/Context | Inspect all Valve locations on the path (within authorized scope) |
| Only LB IP visible | Trusted forwarded headers not processed | Check `RemoteIpValve` and `requestAttributesEnabled` |
| Spoofable client IP logged | Trusting `X-Forwarded-For` from untrusted sources | Check edge header sanitization and proxy allowlist |
| Duration jumped 1,000x after upgrade | `%D` changed from ms (Tomcat 9) to µs (Tomcat 10+) | Normalize units/parsers; prefer `%{ms}T` where supported |
| Malformed 400 requests missing | Context log misses early-rejected requests | Check Engine/default Host access log and proxy |
| Health requests missing | `conditionUnless` or a Filter set the attribute | Check conditions; consider audit/proxy logs |
| Line contains `???X???` | Unsupported or mistyped pattern token | Check Valve docs for the exact version |
| Today's file has wrong name | `fileDateFormat`, `rotatable`, `renameOnRotate` | Check active/rotated filename and timezone |
| Disk full from logs | `maxDays=-1`, slow collector, duplicate logs | Measure disk/inodes, rotation/retention/compression |
| Column parser misaligned | Pattern changed or field values contain spaces/escapes | Version schema; use JSON/W3C if suitable |
| Optional JSON key missing | Header/attribute absent or different pattern | Check `JsonAccessLogValve` and actual output |
| No stack trace in access log | `AccessLogValve` logs only access metadata | Check JULI, application logs, tracing, and error responses |
| Logs lost after external rename | Rotator/collector racing with active file writer | Assign one rotation owner and test under load |

### 17.1. Layered Investigation Procedure

1. Record exact Tomcat version, JVM, instance, `CATALINA_BASE`, Host, and Context under observation.
2. Confirm whether you are reading **`AccessLogValve`**, JULI, proxy logs, or stdout; do not check every file with "access" in its name blindly.
3. Verify the Valve sits on the right Engine/Host/Context without duplicates or shared file collisions.
4. Check `directory + prefix + fileDateFormat + suffix` and file/volume permissions.
5. Send a test request with known method/path/status; verify the log entry appears **after the request finishes**.
6. Behind proxies, verify peer IP, header trust chain, and `requestAttributesEnabled`.
7. For dashboards, verify `%D`/`%T`/`%{ms}T` units and timestamp reference points.
8. For missing logs, check `conditionIf/Unless`, early rejections, buffered output, and collectors.
9. Review sensitive tokens, retention, and access permissions after pattern edits.
10. Run controlled smoke/load tests before rolling changes out to the fleet.

## 18. Lab: Generating Access Logs and Analyzing Results

**Preparation:** a lab Tomcat 10.1/11 instance with Context `/catalog`, one endpoint returning 200, one returning 404, and read access to files under `CATALINA_BASE/logs`. Do not use real user data, real session tokens, or production admin endpoints.

### 18.1. Step 1 — Enable a Safe Pattern

Add or update the existing `AccessLogValve` in Host:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="lab_access"
       suffix=".log"
       pattern="%{begin:msec}t %a %m %U %s %B %{ms}T %I"
       rotatable="true"
       maxDays="3" />
~~~

Restart the lab instance appropriately after Host-level changes. Before starting, run `configtest` if the script is available:

~~~bash
"$CATALINA_HOME/bin/catalina.sh" configtest
~~~

`configtest` checks only certain configuration errors; it does not guarantee access log files are written, IPs are right, or fields match expectations. Verify with real requests.

### 18.2. Step 2 — Generate Simulated Traffic

~~~bash
# Lab HTTP example on localhost; production should use HTTPS.
curl -i http://localhost:8080/catalog/health
curl -i http://localhost:8080/catalog/not-found
curl -i -X HEAD http://localhost:8080/catalog/health
~~~

Depending on endpoint/Servlet mapping, `HEAD` requests may yield different status codes or byte counts than `GET`. Verify whether three corresponding records appear in the log file and durations are in milliseconds. Never assume a single `curl` invocation produces exactly one request if redirects or retries occur.

### 18.3. Step 3 — Read Logs Without Exposing Data

~~~bash
# Replace with the actual current date filename.
tail -n 20 "$CATALINA_BASE/logs/lab_access.2026-11-28.log"
~~~

The filename in this command uses an illustrative lab date, not a mandatory real date. Pick the currently active file. Observe `timestamp, IP, method, path, status, bytes, duration_ms, thread` and document the column mapping.

### 18.4. Step 4 — Test Proxy and Rotation

1. Place a lab reverse proxy receiving client requests and connecting to Tomcat over a private IP.
2. Before `RemoteIpValve`, note that `%a` records the proxy's address.
3. Configure the trust chain to accept only the lab proxy; enable `requestAttributesEnabled=true`; compare `%a` and `%{peer}a`.
4. Send a spoofed `X-Forwarded-For` header from the client **in the lab**; confirm the edge proxy sanitized it and Tomcat did not trust the spoofed IP.
5. Test `pattern="common"` and `combined` with URLs **containing no sensitive data**, noting which fields capture headers and queries.
6. Test changing `fileDateFormat` to hourly and verify the log collector handles new files/renames properly.
7. Compare `%D` and `%{ms}T` on Tomcat 10.1/11 to confirm the 1,000x factor; do not rely on Tomcat 9 assumptions for the same unit.
8. Restore the minimal pattern, retention, and file permissions before finishing.

The expected outcome is an **explicit field mapping table with units**, functioning file rotation, trusted client IP handling, and zero sessions/tokens/PII written to access logs.

## 19. Production Checklist

- [ ] `AccessLogValve` is placed on the right Engine/Host/Context without unintended duplicate Valves.
- [ ] Each Valve has a distinct output file/path, valid write permissions, and disk/inode monitoring.
- [ ] `pattern` has explicit field mappings and units; `%D` is never copied between Tomcat 9 and 10+/11 without unit adjustment.
- [ ] Minimal fields including timestamp, method, path, status, and latency are chosen per requirements.
- [ ] `JSESSIONID`, `Cookie`, `Authorization`, `Set-Cookie`, and token-bearing URLs/queries are excluded by default.
- [ ] Behind reverse proxies, edge headers are sanitized, `RemoteIpValve` has an accurate allowlist, and `AccessLogValve` uses `requestAttributesEnabled=true` where needed.
- [ ] Client IP and connection peer are not confused, especially across multi-hop AJP/HTTP proxies.
- [ ] `fileDateFormat`, `rotatable`, `renameOnRotate`, `maxDays`, and collectors handle rotation cleanly.
- [ ] Tomcat and external `logrotate` do not rename the same active log concurrently without coordination.
- [ ] Access log files do not reside inside webapp directories or public static content.
- [ ] Retention, read permissions, storage/backup encryption, and data protection policies are agreed upon.
- [ ] Conditional logging is used intentionally; critical and error requests retain sufficient evidence.
- [ ] In containers, access logs are genuinely collected even though JULI logs go to stdout.
- [ ] Dashboards classify fields/statuses properly and avoid double-counting requests across proxy and Tomcat.
- [ ] Log shipping lag, dropped events, file permissions, and storage usage are monitored.
- [ ] Patterns are tested across Tomcat/JDK/proxy upgrades, covering 2xx/4xx/5xx and aborted connections.
- [ ] Runbooks correlate access logs with application logs, traces, and proxy metrics via safe correlation IDs.

## 20. Key Takeaways

- `AccessLogValve` records HTTP access metadata per `pattern` in the Catalina pipeline; it **does not use JULI** to write access log files.
- Placing the Valve on Engine, Host, or Context sets observation scope; early-rejected requests may require looking at a broader layer.
- `common` and `combined` are readable presets but easily capture sensitive request lines, `Referer`, or `User-Agent`; minimal custom patterns are usually safer.
- `%D` is in **milliseconds on Tomcat 9** and **microseconds on Tomcat 10+/11**; use `%{ms}T` for explicit milliseconds on supported versions.
- `%F` measures time to response commit, not necessarily client-observed TTFB.
- Behind proxies, `%a` is trustworthy only when forwarded header chains and `RemoteIpValve` are configured and verified; raw `%{X-Forwarded-For}i` is just unverified header text.
- `buffered`, file rotation, retention, and log collectors all affect log completeness.
- `conditionIf`/`conditionUnless` filter records by request attributes, but overly broad suppression can blind incident investigations.
- `ExtendedAccessLogValve` and `JsonAccessLogValve` suit W3C/JSON structured pipelines; still enforce PII controls and parser versioning.

## References

- [Apache Tomcat 11 — The Valve Component: Access Log Valve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [Apache Tomcat 10.1 — The Valve Component: Access Log Valve](https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html)
- [Apache Tomcat 9 — The Valve Component (note %D/%T)](https://tomcat.apache.org/tomcat-9.0-doc/config/valve.html)
- [Apache Tomcat 11 — AccessLogValve API](https://tomcat.apache.org/tomcat-11.0-doc/api/org/apache/catalina/valves/AccessLogValve.html)
- [Apache Tomcat 11 — Proxies Support / RemoteIpValve](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html)
- [Apache Tomcat 11 — Logging in Tomcat](https://tomcat.apache.org/tomcat-11.0-doc/logging.html)
- [Apache Tomcat 11 — Tomcat Configuration: Host](https://tomcat.apache.org/tomcat-11.0-doc/config/host.html)

By designing access logs with **clear fields, units, scope, and trust levels**, you can trace requests from proxies to Tomcat and applications, pinpoint production bottlenecks or errors, and reduce the risk of leaking sessions, tokens, and personal data through the logging pipeline.
