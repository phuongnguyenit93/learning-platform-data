# Application HTTP 500 Errors and Tracing Cause Chains in Tomcat Logs

HTTP 500 (Internal Server Error) indicates that the server could not complete the request due to a server-side error. For Java applications running on Apache Tomcat, a 500 status can originate from an exception in a servlet, filter, JSP, framework, data access layer, asynchronous task, or downstream dependency. A single HTTP 500 line in an access log only reports the outcome of a request; finding the cause requires correlating that request with stack traces and exception chains in Tomcat and application logs.

This lesson guides you through reading logs by timestamp and correlation ID, tracing from outer wrapper exceptions down to deeper causes, distinguishing application errors from container or reverse proxy errors, and designing production-safe error handling. The scope focuses on WAR-packaged Java web applications on Tomcat; exact log paths and configurations must be checked against your `CATALINA_BASE`, Tomcat version, and logging setup.

## Objectives

After this lesson, you will be able to:

- Explain what causes a request to end with HTTP 500 and distinguish `sendError()` from `setStatus()`.
- Locate the exact logs for a request using timestamps, access logs, and request IDs.
- Read stack traces, `Caused by` chains, nested exceptions, and suppressed exceptions.
- Distinguish errors from application code, JSPs, databases, async tasks, Tomcat, and proxies.
- Log useful context without exposing sensitive data or duplicating the same error multiple times.
- Configure a generic error page and verify behavior after remediation.

## 1. What Does HTTP 500 Actually Tell You?

HTTP 500 is a server-error status code. In a Servlet application, it can be returned when an unhandled exception escapes a servlet or filter, when the application explicitly sends a 500 error, or when an upstream layer in front of the application generates an error response. Frameworks like Spring MVC may catch an exception and convert it into a response before it ever reaches Tomcat; therefore, not every 500 response produces a Tomcat-logged stack trace.

Distinguish three concepts:

- **Application exception:** a Java operation fails, such as a database query, JSP rendering, or external service call.
- **Servlet error dispatch:** the container dispatches the request to an error-handling mechanism after `sendError()` or an unhandled exception.
- **Response HTTP status:** the final code observed by the client or proxy. This code can be altered by a filter, framework, reverse proxy, or gateway.

### 1.1. `sendError()` and `setStatus()` Are Different

`HttpServletResponse.sendError(500)` notifies the container that the request encountered an error. The container can then invoke an error page configured in `web.xml` or the application's error configuration. It also clears any uncommitted response buffer contents per Servlet API rules.

`response.setStatus(500)` only sets the status code. It does not automatically trigger error-page dispatch. Therefore, if you want container error-page handling, use `sendError()` while the response is uncommitted. If a framework renders its own error page or JSON response, it may set the status directly and write the body through its own pipeline.

Once a response is committed—for example, after the application flushes output or writes enough bytes for the container to begin sending the response—that response can no longer be replaced by a normal 500 error page. An exception occurring after commit may close the connection or truncate the body; the access log may still record the status set before truncation. Check when the response commits whenever errors appear only mid-stream or during downloads.

### 1.2. Not Every Server Error Is Tomcat's Fault

Tomcat is a servlet container, while most request-processing logic belongs to the application and its dependencies. A 500 request may follow this path:

~~~mermaid
flowchart TD
    A[Client sends request] --> B[Reverse proxy or load balancer]
    B --> C[Tomcat Connector and Engine]
    C --> D[Filters and Servlet / Framework]
    D --> E[Service or Repository]
    E --> F[Database / External API]
    F -->|Exception or timeout| E
    E -->|Exception propagated| D
    D -->|Unhandled| C
    C --> G[Error dispatch / 500 response]
    G --> H[Client receives response]
~~~

A proxy can return 500 or 502/504 before the request reaches Tomcat. Conversely, Tomcat can return 500 to the proxy while the proxy swaps in a different error page. When multiple layers log events, correlate timestamps, request IDs, upstream statuses, and instance addresses to identify the first layer that failed.

## 2. Finding the Right Logs for a Request

Tomcat writes to multiple log sources with different purposes. No single file holds every detail about every failure.

| Log source | Typical contents | When to use |
|---|---|---|
| `catalina.YYYY-MM-DD.log` | Container startup, shutdown, lifecycle, and system messages routed to this handler. | Investigating startup, config, connector, and container failures. |
| `localhost.YYYY-MM-DD.log` | Messages tied to the `localhost` virtual host and web applications per logging config. | Finding deployment errors, request-handling failures, or app messages captured by the container. |
| `manager.YYYY-MM-DD.log`, `host-manager.YYYY-MM-DD.log` | Activity of the corresponding admin webapps if installed and enabled. | Investigating admin actions, deploy, or undeploy operations. |
| Access log, e.g. `localhost_access_log.*.txt` | Requests, statuses, byte counts, and durations from `AccessLogValve`. | Finding the timestamp, URL, status, and request ID of a failing request. |
| Application-specific logs | Stack traces, business events, queries, or integrations via the app logger. | Finding exceptions and business context. |
| Reverse proxy / gateway logs | Client info, upstream target, upstream status, timeouts, and connections to Tomcat. | Determining whether failure happened before Tomcat or inside the app. |

Actual filenames and contents depend on `conf/logging.properties`, `CATALINA_BASE` layout, handlers, `AccessLogValve`, and the deployment platform. On Linux, `catalina.out` is typically where startup scripts redirect stdout/stderr, though this file does not always exist. Windows Services, systemd, or containers may route stdout/stderr to different files or log collectors. Verify your instance's configuration instead of assuming a fixed file path.

### 2.1. Start with the Access Log

Access logs confirm whether the request reached Tomcat, its final status, processing duration, and response size. With `AccessLogValve`, an example configuration in `server.xml` is:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access_log"
       suffix=".txt"
       pattern="%h %t &quot;%m %U %H&quot; %s %b %D %{X-Request-ID}o" />
~~~

In this pattern:

- `%h`: remote host address seen by Tomcat.
- `%t`: timestamp when the request was processed.
- `%m`, `%U`, `%H`: HTTP method, URL path, and protocol.
- `%s`: response status code.
- `%b`: response body bytes sent, or a hyphen if there is no body.
- `%D`: request processing time in milliseconds.
- `%{X-Request-ID}o`: value of the `X-Request-ID` response header.

`%U` logs the path without the query string, which helps avoid recording personal data or tokens that might appear in query parameters. If you need to log a request header, `AccessLogValve` supports `%{Header-Name}i`; log only headers verified to be safe. Never log `Authorization`, cookies, session IDs, or tokens in access logs.

Access logs do not contain stack traces. When you spot a 500, use the timestamp, path, method, request ID, and instance to locate the matching event in application and container logs. If no 500 entry appears in Tomcat's access log while the client still received 500, inspect the proxy, gateway, or load balancer.

### 2.2. Understanding Tomcat and Application Logging

Tomcat uses JULI, a logging implementation built on `java.util.logging`, typically configured in the instance's `conf/logging.properties`. Applications may use JULI, SLF4J with Logback, Log4j2, or another framework, writing to separate files, stdout/stderr, or a log agent.

When you cannot find a stack trace, verify in order:

1. Which logger framework the application uses and where its configuration lives.
2. Whether the package or class logger is set to `OFF` or a threshold higher than the event's severity, filtering out the log.
3. Whether the appender/handler writes to the expected file or stdout/stderr.
4. Whether the OS account running Tomcat has write permissions to the log directory.
5. Whether log rotation, disk capacity, or a log collector moved or dropped the file.

Do not enable global `DEBUG` logging across all of Tomcat in production just to chase one 500 error. Raise log levels selectively for the relevant package or component, set a time limit, monitor disk usage, and revert after the investigation.

## 3. Reading Stack Traces and Cause Chains

A stack trace can contain multiple nested exceptions. The top exception describes the operation that failed at the outer layer; the deeper cause lies in the `Caused by` sections. Never read just the first line or the last line and jump to a conclusion.

Example:

~~~text
jakarta.servlet.ServletException: Unable to render order page
    at com.example.web.OrderServlet.doGet(OrderServlet.java:84)
    at jakarta.servlet.http.HttpServlet.service(HttpServlet.java:...)
Caused by: org.springframework.dao.DataAccessResourceFailureException:
    Could not obtain JDBC Connection
    at com.example.order.OrderRepository.findById(OrderRepository.java:51)
Caused by: java.sql.SQLTransientConnectionException:
    Connection is not available, request timed out after 30000ms
    at com.zaxxer.hikari.pool.HikariPool.getConnection(HikariPool.java:...)
~~~

In this example, the servlet is only where the exception surfaced. The cause chain reveals that the application could not acquire a JDBC connection within the timeout. Investigation should focus on the connection pool, database, network, active connections, and query duration; editing the JSP page will not fix the root cause.

### 3.1. How to Trace an Exception

When reading logs, follow this sequence:

1. Identify the first exception at the time of the failing request and the application classes/methods appearing in the stack trace.
2. Read all `Caused by` blocks in order, noting the exception type and message at each layer.
3. Locate the first application-code frame in each block to pinpoint where the error originated or propagated across boundaries.
4. Check `Suppressed:` entries if present. These are usually secondary errors thrown while closing resources in `try-with-resources` or during cleanup after the primary failure.
5. For `SQLException`, also inspect `SQLState`, vendor error code, and `getNextException()`, as JDBC drivers can attach chained SQL errors.
6. Correlate timestamps with database, external service, connection pool, and proxy logs.

Common wrappers include `ServletException`, `InvocationTargetException`, `ExecutionException`, and `CompletionException`, which preserve the original failure via `getCause()`. Keep the wrapper context as well because it tells you what operation failed; do not log only `getMessage()` of the deepest cause.

When logging an exception, pass the `Throwable` object to the logger so it prints the stack trace and related causes/suppressed errors:

~~~java
try {
    orderService.loadOrder(orderId);
} catch (SQLException ex) {
    throw new ServletException("Unable to load order", ex);
}
~~~

Here, the servlet layer preserves the original exception as the cause. If the repository, service, and servlet layers each log the same stack trace and rethrow, one failure gets logged multiple times. Pick a single boundary responsible for logging unhandled errors, while lower layers add context by wrapping exceptions and preserving the cause.

### 3.2. Distinguishing Root Errors from Secondary Errors

Certain situations make stack traces misleading:

- `ExceptionInInitializerError` occurs when a static initializer fails; subsequent references to that class may throw `NoClassDefFoundError`.
- `CompletionException` or `ExecutionException` typically wraps errors thrown inside asynchronous tasks. Read the cause to see where the async task actually failed.
- Resource-closing errors may appear under `Suppressed:` beneath the primary exception.
- Failures inside an error page can emit a second stack trace right after the initial error. Locate the earliest exception by timestamp and request ID.
- A library `WARN` log may just reflect a retry or symptom; correlate with the final exception and response status.

Server clocks must be synchronized and timezones clearly understood. If timestamps drift across Tomcat, proxy, and database, correlating events chronologically can lead to false conclusions.

## 4. Generating Request IDs to Correlate Logs

When multiple requests run concurrently, timestamps and URLs are often insufficient to match a stack trace to the exact 500 response under investigation. A unique request ID per request links access logs, application logs, and downstream dependency logs.

If a gateway already supplies a correlation ID, the application can adopt it after validating its format and confirming the gateway is trusted. In the following example, the application generates a UUID to illustrate a server-managed ID:

~~~java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.annotation.WebFilter;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;

import java.io.IOException;
import java.util.UUID;

@WebFilter(urlPatterns = "/*")
public final class RequestFailureLoggingFilter implements Filter {
    private static final Logger log =
            LoggerFactory.getLogger(RequestFailureLoggingFilter.class);

    @Override
    public void doFilter(ServletRequest servletRequest,
                         ServletResponse servletResponse,
                         FilterChain chain)
            throws IOException, ServletException {
        HttpServletRequest request = (HttpServletRequest) servletRequest;
        HttpServletResponse response = (HttpServletResponse) servletResponse;

        String requestId = UUID.randomUUID().toString();
        request.setAttribute("requestId", requestId);
        response.setHeader("X-Request-ID", requestId);
        MDC.put("requestId", requestId);

        try {
            chain.doFilter(request, response);
        } catch (IOException | ServletException | RuntimeException ex) {
            log.error("Unhandled request requestId={} method={}",
                    requestId, request.getMethod(), ex);
            throw ex;
        } finally {
            MDC.remove("requestId");
        }
    }
}
~~~

This filter stores the request ID in a request attribute, a response header, and SLF4J's MDC. The `finally` block always clears MDC because Tomcat reuses worker threads across requests. Without cleanup, subsequent requests on the same thread could inherit a stale ID.

This example uses `jakarta.servlet` for Tomcat 10 and later. For Tomcat 9, replace the Servlet imports with the `javax.servlet` namespace. Register the filter via annotation or `web.xml` according to your application's convention, and avoid registering it twice through both mechanisms.

A filter only catches synchronous exceptions thrown inside `chain.doFilter()`. If a servlet starts async processing and returns control to the container, exceptions thrown later on a worker thread will bypass this `catch` block. For async processing, register an `AsyncListener` to capture `onError()` and `onTimeout()`, and explicitly propagate the request ID/MDC to the worker thread. After the task finishes, always restore or clear MDC on that worker thread to prevent context leakage.

If your framework already has a centralized exception handler, pick one place to log stack traces. Adjust the example filter so it does not duplicate errors already logged by the framework. Avoid catching broad `Throwable` in a filter, as doing so can interfere with fatal JVM errors.

### 4.1. Including the Request ID in Application Logs

In Logback, a pattern can print the `requestId` MDC key:

~~~xml
<pattern>%d{yyyy-MM-dd'T'HH:mm:ss.SSS} %-5level [%thread] requestId=%X{requestId} %logger - %msg%n</pattern>
~~~

If using Log4j2 or JUL, configure the equivalent layout to include the correlation ID on every log line. Verify both application logs and access logs after deployment; having the request ID in only one place is not enough to trace end-to-end.

### 4.2. Recording the Request ID in Access Logs

In the `AccessLogValve` example earlier, `%{X-Request-ID}o` logs the response header created by the filter. If your architecture uses an ID forwarded by a trusted proxy and validated by the application, you can use `%{X-Request-ID}i` to log the incoming request header. Never blindly trust arbitrary client-supplied strings as internal IDs: enforce length limits, allowed character sets, and trusted sources to prevent log injection or trace spoofing.

## 5. Common Causes and Investigation Paths

| Log symptom | Possible cause | Evidence to inspect |
|---|---|---|
| `NullPointerException`, `IllegalStateException` | Invalid assumption in code, request state, or object lifecycle. | First application frame, validated inputs, recent changes, and request flow. |
| `SQLTransientConnectionException`, pool timeout | Pool exhausted, slow database, connection leak, or mismatched pool limits. | Active/idle/pending connections, acquisition time, DB sessions, queries, and network. |
| `SQLException`, constraint violation | Bad query, invalid data, deadlock, or schema mismatch. | `SQLState`, vendor code, transaction, schema version, and DB logs. Never log sensitive query parameters. |
| `SocketTimeoutException`, `ConnectException` | Dependency slow, unreachable, or misconfigured timeouts. | DNS, routing, TLS, upstream latency, retries, and per-layer timeouts. |
| `JasperException`, JSP compile error | JSP syntax error, missing tag library, or incompatible classes. | Deepest cause, JSP line number, TLDs/JARs, and deployment time. |
| `ClassNotFoundException`, `NoSuchMethodError` | Missing or incompatible runtime dependency. | Classloader, JAR source, dependency tree, and Tomcat/JDK versions. |
| `CompletionException`, callback failure | Async task failed, exception wrapped or unobserved. | Worker logs, cause, request ID, timeout, and async listener. |
| `ClientAbortException` or `IOException` writing response | Client/proxy closed connection or aborted mid-request. | Abort timing, response duration, proxy logs, and socket state. Do not assume an app business error by default. |

### 5.1. Database-Layer Errors

When the cause shows JDBC connection acquisition failure, inspect the connection pool before arbitrarily increasing limits. Check whether connections are closed in `finally` or `try-with-resources`, whether transactions are held open too long, whether queries are blocked on locks, and whether the database has reached its connection limit.

For failed queries, distinguish connection failures, syntax errors, data errors, and transaction errors. A `SQLIntegrityConstraintViolationException` may represent invalid client data that belongs in business error handling rather than a 500. Conversely, losing database connectivity mid-request is typically a server or dependency failure and should map according to the API contract.

### 5.2. JSP and View Rendering Errors

`JasperException` is commonly a wrapper thrown by the Jasper JSP Engine. Read the `Caused by` chain to find JSP syntax errors, missing tags, invalid EL method calls, or missing runtime dependencies. If the failure started right after a deploy, check the new WAR, tag libraries, and JSP compilation logs. Clear JSP caches only within the affected context when stale compiled classes are evidenced; clearing caches will not fix syntax or dependency errors.

### 5.3. Downstream Service Timeouts

A single request may call multiple services sequentially. Without well-designed per-layer timeouts, requests can wait too long, tie up worker threads, and exhaust the thread pool. Log start/end times for each dependency call, request ID, configured timeout, and network error type. Retry only operations that are safe to retry; aggressive retries against an already overloaded upstream can amplify an outage.

### 5.4. Asynchronous Processing Errors

With `AsyncContext`, `CompletableFuture`, executors, or callbacks, failures can occur after the initial servlet method returns. Stack traces may appear only on a worker thread and not adjacent to the initial request logs. Log the request ID when submitting tasks, propagate it into the task context, handle exceptions in completion stages or `AsyncListener`, and log timeouts, cancellations, and errors clearly. With `CompletableFuture`, an uninspected exceptional completion may only surface later on `join()` or downstream stages.

## 6. Designing Safe Error Handling and Error Pages

Users need a stable, actionable message; operations teams need stack traces and internal context. These two needs should be served separately.

### 6.1. Configuring an Error Page for HTTP 500

A generic error page can be declared in `WEB-INF/web.xml`:

~~~xml
<error-page>
    <error-code>500</error-code>
    <location>/WEB-INF/errors/500.jsp</location>
</error-page>
~~~

JSPs under `WEB-INF` cannot be requested directly via a public URL, yet the container can forward to them during error dispatch. The error page should display a generic message and the request ID if available. Never print stack traces, server file paths, SQL statements, internal class names, or connection details in the response.

A simple error page might display “Your request could not be processed” along with the request ID. If the application uses a framework exception handler, check handler ordering and scope so JSON/HTML responses still honor the API contract. An error page itself can throw an exception; in that case, logs for both the original failure and the error-page failure may appear sequentially.

### 6.2. Do Not Turn Every Exception into HTTP 200

Never catch `Exception`, log it, and return a success page or JSON with `success=false` and status 200. Clients, proxies, monitoring, and retry systems will misinterpret the outcome. Map exceptions according to semantics:

- Invalid input: typically 400 or 422 per the API contract.
- Resource not found: 404.
- Insufficient permissions: 403; unauthenticated: 401.
- State or data version conflict: 409 or another status defined by the API.
- Unexpected application or dependency failure: 500, or another contracted status such as 503 when temporarily unavailable.

Do not expose raw database or library exception messages to clients. Translate them into stable messages and attach the request ID for support lookup.

### 6.3. Keep Stack Traces in Logs, Not in Client Responses

In production, default container or framework error pages should not reveal internal details. On Tomcat, `ErrorReportValve` can be configured at the `Engine` or `Host` level to suppress detailed reports and server version info:

~~~xml
<Valve className="org.apache.catalina.valves.ErrorReportValve"
       showReport="false"
       showServerInfo="false" />
~~~

Verify the Valve placement and behavior for your Tomcat version. Applications still need proper error pages or exception handlers; configuring the Valve does not replace application-level logging and error handling.

## 7. Production Investigation Workflow for HTTP 500

Follow this sequence to preserve evidence and avoid making changes before identifying the cause:

1. **Confirm scope:** record URL/path, method, timestamp, timezone, client or gateway, Tomcat instance, and client-observed status.
2. **Check access logs:** confirm the request reached Tomcat, its actual status, duration, and request ID. If absent, shift investigation to the proxy or gateway.
3. **Check application logs:** use the request ID or a narrow time window to find `ERROR` lines, stack traces, and business context.
4. **Read the full error chain:** follow `Caused by`, `Suppressed`, `SQLState`, or async exceptions. Note the first application-code frame and any dependency invoked.
5. **Correlate external logs:** database, cache, message broker, external APIs, reverse proxy, and authentication systems.
6. **Verify runtime conditions:** WAR version, Tomcat, JDK, configuration, secret references, pools, timeouts, and recent deployments.
7. **Reproduce safely:** use test data in an appropriate environment; avoid replaying production write requests unless idempotency is verified.
8. **Fix and verify:** deploy a traceable change, send a test request, and confirm status, response, logs, and request ID align.
9. **Monitor post-fix:** watch 500 rates, latency, pool saturation, and recurring errors over a representative window.

Example log search on Linux:

~~~bash
grep -R -n -F '4b7c1b9e-7f0d-4a2b-9e2f-5f8e7a6c1d30' "$CATALINA_BASE/logs"
~~~

Replace the UUID with the actual request ID. In centralized logging systems, filter by `requestId`, `service`, `instance`, and time range. Avoid searching only for `ERROR`: some frameworks log failures at `WARN`, and access logs record status 500 without stack traces.

### 7.1. Checking the Response with a Client

You can use `curl` to inspect status and response headers:

~~~bash
curl -i https://example.test/orders/123
~~~

Check the `HTTP/... 500` line, `X-Request-ID`, and generic error body. If a proxy adds or rewrites headers, compare with a direct instance call in an authorized test environment. Never disable TLS verification in production just to “make it work”; if TLS fails, troubleshoot the certificate and trust chain properly.

## 8. Logging Habits That Make Investigation Harder

Avoid patterns like:

~~~java
try {
    processRequest();
} catch (Exception ex) {
    ex.printStackTrace();
    // continue as if the request succeeded
}
~~~

`printStackTrace()` writes to `stderr`, which may bypass structured logging or log collection pipelines. Swallowing exceptions causes requests to return misleading statuses and erases the original failure from the execution flow.

Follow these practices:

- Use the application logger and pass the `Throwable` to preserve stack traces.
- Log once at the error-handling boundary; lower layers wrap exceptions and preserve the cause when adding context.
- Never log passwords, access tokens, cookies, session IDs, payment card details, personal data, or full request bodies by default.
- Never concatenate raw client input directly into log messages without controlling newlines and length; prefer structured logging with normalized fields.
- Use request IDs to correlate logs; never use sensitive data as a correlation ID.
- Include timestamp, timezone, service name, instance, version, and log level for cross-node comparison.
- Configure log retention, rotation, and access controls; monitor disk capacity so logs do not fill the filesystem.
- Do not leave elevated global log levels enabled indefinitely after an incident ends.

## 9. Post-Fix Verification

After deploying a fix, test both a successful request and a controlled error request in an appropriate environment. Confirm that:

- [ ] Access logs record the correct status, processing duration, and request ID.
- [ ] Application logs carry the matching request ID and complete stack trace for unhandled errors.
- [ ] `Caused by` and `Suppressed` chains are preserved when exceptions are wrapped.
- [ ] Error responses never leak stack traces, SQL, internal paths, or config details.
- [ ] Expected input errors map to 4xx statuses per the API contract.
- [ ] Transient dependency failures are logged and mapped to appropriate statuses.
- [ ] Async tasks have logging paths for errors and timeouts even after the synchronous filter completes.
- [ ] Error pages do not trigger secondary exceptions or alter statuses unexpectedly.
- [ ] Logs are not duplicated across layers and MDC is cleaned up after every request/task.
- [ ] HTTP 500 rates and latency return to expected baselines after the fix.

When reproducing failures, use test-only endpoints or test data. Never induce intentional errors in production if doing so could corrupt data, trigger retries, or affect real users.

## 10. Long-Term Operational Principles

An easily debuggable system connects three layers of evidence: access logs show requests and outcomes, application logs show exceptions with business context, and dependency logs show database or external service states. Request IDs and synchronized timestamps bind these layers into a single event chain.

When faced with an HTTP 500, verify which layer the request reached, locate the earliest exception by request ID, trace all causes and suppressed exceptions, and inspect the dependency called at that moment. Keep public responses concise and consistent while preserving rich technical evidence in access-controlled logs. This discipline separates root causes from symptoms and shortens Tomcat service recovery time.
