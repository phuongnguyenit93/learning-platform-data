# Tracing a Request Through Connector, Valve, Filter, and Servlet

When an application running on Apache Tomcat receives an HTTP request, the request passes through multiple container layers before reaching Servlet code. Each layer has a distinct responsibility: the Connector accepts connections and parses the protocol; Coyote bridges the protocol layer to Catalina; the Mapper resolves the target Engine, Host, Context, and Wrapper; Valves execute container-level logic; Filters process requests within the web application scope; and the Servlet executes business logic. When the response is generated, execution unwinds back through these layers to send data to the client.

Tracing that path helps determine where a request stopped, why a Filter did not run, why the Access Log recorded a status code while the application logged nothing, or why a single request involved multiple dispatches and multiple threads. This lab builds a trace with a correlation ID, logs at Tomcat's access log, inside a Filter, and inside a Servlet, and correlates those milestones for the same request.

The Java examples use the `jakarta.servlet` namespace, suitable for Tomcat 10 and later. For Tomcat 9 and legacy Servlet applications, change `jakarta.servlet.*` imports to `javax.servlet.*` and use the API matching your deployed Servlet version. Valve and Connector configurations must also be checked against your actual Tomcat version.

## 1. Lab Objectives

After this lesson, you will be able to:

- Describe the path of a request from socket to Connector, Coyote, Catalina, Valve, Filter, and Servlet.
- Distinguish a TCP connection from an HTTP request, and understand the effects of keep-alive, HTTP/2, and async processing.
- Identify the roles of Engine, Host, Context, Wrapper, and Valve pipelines.
- Explain how a Filter chain runs before the Servlet and unwinds in reverse order as the response returns.
- Attach a request ID to requests and responses to correlate logs across Filter, Servlet, and AccessLogValve.
- Use curl and logs to inspect real requests, including error requests and dispatch types.
- Recognize the limits of synchronous logging when a Servlet uses AsyncContext.

## 2. Overall Request Diagram

At a high level, the flow of a synchronous HTTP request is as follows:

~~~mermaid
flowchart TD
    A[Client] --> B[TCP socket / Connector]
    B --> C[TLS handshake if HTTPS]
    C --> D[Coyote ProtocolHandler and HTTP Processor]
    D --> E[CoyoteAdapter and Mapper]
    E --> F[Engine Pipeline]
    F --> G[Host Pipeline]
    G --> H[Context Pipeline]
    H --> I[Wrapper Pipeline]
    I --> J[StandardWrapperValve]
    J --> K[Servlet FilterChain]
    K --> L[Servlet]
    L --> M[Response unwinds through FilterChain]
    M --> N[Valve and Catalina unwinding]
    N --> O[Coyote builds HTTP response]
    O --> P[Connector writes data to socket]
~~~

The diagram illustrates the logical path of a typical request. In real implementations, Tomcat may use multiple threads, buffers, processors, and non-blocking mechanisms. HTTP/2 also allows multiple concurrent streams over a single TCP connection. Therefore, never equate one socket with one request or assume the entire request lifecycle always executes on the same thread.

## 3. Connector Accepts the Connection

The Connector is Tomcat's network entry point. A Service can contain one or more Connectors and one Engine. For example, one Connector listens for HTTP on port 8080 and another listens for HTTPS on port 8443. The Connector defines the protocol handler, endpoint, and parameters such as port, timeouts, connection limits, TLS, and executor.

For an HTTP/1.1 NIO Connector, configuration typically looks like:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    maxParameterCount="1000"
    redirectPort="8443" />
~~~

This is an illustrative example of an HTTP connector. When enabling HTTPS, the Connector needs proper SSL configuration and a valid certificate. If TLS terminates at a load balancer or reverse proxy, Tomcat can receive HTTP on the backend hop; in that case, the browser's TLS handshake happens at the proxy, not on Tomcat's internal HTTP Connector.

At the NIO layer, the endpoint manages sockets and readiness. The Acceptor accepts new connections; the Poller monitors socket state; when data is ready to process, Tomcat dispatches the work to the appropriate processing mechanism and the ProtocolHandler parses the request. Thread and processor details depend on the implementation, executor, and version. A new HTTP/1.1 request can reuse an existing keep-alive connection, so not every request opens a new TCP connection.

With direct HTTPS on Tomcat, the TLS handshake happens before the HTTP request is processed. If the handshake fails, Filters and Servlets are never invoked because the HTTP request never reaches the application layer. In that situation, inspect the Connector, TLS provider, keystore, truststore, and TLS logs; the application access log may contain no entry at all.

## 4. Coyote and Catalina Bridge the Protocol Layer and Container

Tomcat splits responsibilities into two major parts:

- **Coyote** handles connection protocols such as HTTP/1.1 and HTTP/2, manages protocol-level requests/responses, reads data from sockets, and writes responses to the network.
- **Catalina** manages the servlet container: Engine, Host, Context, Wrapper, lifecycle, Valves, Filters, and Servlets.

After Coyote receives and parses a request, `CoyoteAdapter` translates the data into Catalina Request/Response objects. The adapter coordinates with the Mapper to locate the target container, then hands control into the Engine pipeline. Applications interact with the Servlet API; application code normally does not manipulate internal Coyote objects directly.

This division helps when reading logs. An HTTP parser error, TLS error, or socket error usually occurs before Filters run. A Context mapping error, Valve error, or Servlet initialization error appears at the Catalina layer. Business logic errors generally occur inside Filters, Servlets, or components called by the application.

## 5. Mapper Resolves Engine, Host, Context, and Wrapper

Before the container pipelines perform primary processing, Tomcat must determine which application owns the request. The Mapper uses the virtual host information and request path to select components:

| Component | Meaning | Example |
|---|---|---|
| Engine | Top-level container receiving requests from Service | Engine named `Catalina` |
| Host | Virtual host selected by hostname | `localhost` or `api.example.com` |
| Context | A web application deployed on the Host | Context path `/orders` |
| Wrapper | Target Servlet within the Context | Servlet mapped to `/trace` |

Suppose a client sends:

~~~http
GET /orders/trace?source=lab HTTP/1.1
Host: app.example.com
Accept: text/plain
~~~

Tomcat must resolve the Host matching `app.example.com`, the Context with path `/orders`, and then the Servlet Wrapper matching the remaining path `/trace`. The root context can be mapped with an empty path; the ROOT application is typically deployed at the empty context path.

Servlet selection follows the Servlet specification's mapping rules: exact match, longest path-prefix match, extension match, and then default mapping. For example, `/trace` matches the exact endpoint; `/api/*` matches paths under `/api`; `*.jsp` matches by extension. When diagnosing a 404, verify the context path and servlet mapping before concluding that the Servlet was skipped.

## 6. Tomcat Valves and Pipelines

A Valve is Tomcat's proprietary extension mechanism for executing logic at the container level. Each Engine, Host, Context, or Wrapper can have a pipeline. Valves in a pipeline perform work before invoking the next Valve; after the downstream call returns, a Valve can inspect or post-process the response or log data. A pipeline has a basic Valve at the end that implements the default behavior of that container.

A request typically traverses pipelines in this order:

1. Engine Pipeline.
2. Host Pipeline.
3. Context Pipeline.
4. Wrapper Pipeline.

Default basic Valves pass the request down to child containers. For instance, the Engine Valve delegates to the Host selected by the Mapper; the Host Valve delegates to the Context; the Context Valve delegates to the Wrapper; and the Wrapper Valve prepares the Filter chain and calls the Servlet. Internal class names and implementation details can vary across versions, but container boundaries and pipeline roles form the key architectural model.

Representative Valves include:

- `AccessLogValve`: writes access log entries after a request is processed, including method, URI, status, duration, and configured headers.
- `RemoteIpValve`: interprets IP/protocol headers from a reverse proxy so Tomcat sees the external client address and scheme. Only trust headers from trusted proxies.
- `RewriteValve`: applies URL rewrite rules at the container layer when configured.
- `Authenticator` and related security Valves: participate in container-managed authentication when configured.

Valves differ from Filters in scope and API. A Valve is tied to Tomcat and can sit at Engine/Host/Context/Wrapper levels; a Filter is a standard Servlet API component declared inside a web application. A Host-level Valve can cover multiple applications on that Host, whereas a Filter operates only within the application where it is registered.

### Placing AccessLogValve at the Host Level

In `conf/server.xml`, add the Valve inside the existing Host element. Example:

~~~xml
<Host name="localhost" appBase="webapps">
    <Valve
        className="org.apache.catalina.valves.AccessLogValve"
        directory="logs"
        prefix="localhost_access_log"
        suffix=".txt"
        pattern="%t %a %m %U %H %s %D %{X-Request-ID}o %I" />
</Host>
~~~

If the file already has a Host element, place the Valve inside that existing Host; do not create a duplicate Host just by pasting the example. The pattern above logs timestamp, remote address, method, URI path, protocol, status, processing time in milliseconds, the `X-Request-ID` response header, and the request-processing thread name.

Commonly used tokens:

| Token | Meaning |
|---|---|
| `%a` | Remote address recognized by Tomcat |
| `%A` | Local address |
| `%m` | HTTP method |
| `%U` | URI path without query string |
| `%q` | Query string |
| `%H` | HTTP protocol |
| `%s` | HTTP status |
| `%D` | Request processing time in milliseconds |
| `%T` | Request processing time in seconds |
| `%I` | Name of the thread handling the request |
| `%{Header-Name}i` | Value of a request header |
| `%{Header-Name}o` | Value of a response header |

An AccessLogValve on Host logs requests routed through that Host. Place the Valve on Engine if you want one unified log across multiple Hosts; place it on Context to scope logging to a single application. Avoid enabling redundant overlapping access logs without a clear operational reason.

Access logs provide container-level evidence. They do not replace business logging inside Servlets, nor do they guarantee a record for connections that fail before an HTTP request is parsed.

## 7. Filter Chain in a Web Application

A Filter is a standard Servlet API component commonly used for cross-cutting concerns such as authentication, CORS, logging, correlation IDs, compression, or request validation. A Filter can inspect requests, set attributes, wrap requests/responses, reject requests, or forward execution to the next Filter.

A Filter chain has the shape:

~~~text
Filter A -> Filter B -> Filter C -> Servlet
~~~

When the Servlet returns, the code after `chain.doFilter` executes in reverse order:

~~~text
Servlet -> post-processing of Filter C -> post-processing of Filter B -> post-processing of Filter A
~~~

Therefore, logging before and after `chain.doFilter` measures the duration of the entire downstream chain wrapped by that Filter. If a Filter does not invoke `chain.doFilter`, subsequent Filters and the Servlet will not run; the Filter may have intentionally returned an error or completed the response.

Filters are mapped by URL pattern, servlet name, and DispatcherType. Common dispatcher types include:

- `REQUEST`: initial client request.
- `FORWARD`: internal forward via RequestDispatcher.
- `INCLUDE`: inclusion of another resource's output.
- `ERROR`: error page handling.
- `ASYNC`: async dispatch returning to the container.

A single request can pass through a Filter multiple times if the application performs a forward, error dispatch, or async dispatch and the Filter is mapped for those DispatcherTypes. When reading logs, record DispatcherType so multiple dispatches are not mistaken for multiple client requests.

Filter ordering should be defined explicitly through registration configuration. In `web.xml`, the order of mapping declarations matters. When using annotations or programmatic registration, do not rely on an unspecified order if logic depends on ordering. In applications with multiple security Filters, declare and test their order deliberately.

## 8. Servlet Executes Business Logic

The Servlet is the application's request entry point after the container selects the Wrapper and the Filter chain calls the Servlet. The Servlet reads the method, path, headers, parameters, or body; invokes the service/domain layer; and produces the status, headers, and response body.

Minimal Servlet example:

~~~java
package com.example.web;

import jakarta.servlet.ServletException;
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.logging.Logger;

@WebServlet(urlPatterns = "/trace")
public class TraceServlet extends HttpServlet {
    private static final Logger LOG =
            Logger.getLogger(TraceServlet.class.getName());

    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response)
            throws ServletException, IOException {

        Object traceId = request.getAttribute(
                RequestTraceFilter.TRACE_ID_ATTRIBUTE);

        LOG.info("servlet id=" + traceId
                + " method=" + request.getMethod()
                + " uri=" + request.getRequestURI()
                + " thread=" + Thread.currentThread().getName());

        response.setStatus(HttpServletResponse.SC_OK);
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("Tomcat request trace");
        response.getWriter().println("requestId=" + traceId);
        response.getWriter().println("dispatcher="
                + request.getDispatcherType());
    }
}
~~~

The `/trace` mapping applies to the path after the context path. If deployed at `/orders`, the full endpoint is `/orders/trace`. If deployed under the ROOT context, the endpoint is `/trace`.

A Servlet instance is normally managed as a single lifecycle object and is not instantiated per request. Multiple requests can invoke the same instance concurrently. Never store request-specific data in mutable instance fields; keep per-request data in local variables, request attributes, or objects with an appropriate lifecycle. Using mutable fields in a Servlet can leak data across concurrent requests.

## 9. Attaching a Request ID in a Filter

To tie together logs from AccessLogValve, Filters, and Servlets, generate an ID per request and store it as a request attribute. The following example generates a UUID in the Filter, sets it in a response header, and logs entry and exit from the Filter.

~~~java
package com.example.web;

import jakarta.servlet.DispatcherType;
import jakarta.servlet.AsyncEvent;
import jakarta.servlet.AsyncListener;
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.annotation.WebFilter;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.util.UUID;
import java.util.logging.Logger;

@WebFilter(
    urlPatterns = "/*",
    dispatcherTypes = {
        DispatcherType.REQUEST,
        DispatcherType.FORWARD,
        DispatcherType.INCLUDE,
        DispatcherType.ERROR,
        DispatcherType.ASYNC
    },
    asyncSupported = true
)
public class RequestTraceFilter implements Filter {
    public static final String TRACE_ID_ATTRIBUTE =
            RequestTraceFilter.class.getName() + ".traceId";
    private static final String ASYNC_LISTENER_REGISTERED =
            RequestTraceFilter.class.getName() + ".asyncListenerRegistered";

    private static final Logger LOG =
            Logger.getLogger(RequestTraceFilter.class.getName());

    @Override
    public void doFilter(
            ServletRequest servletRequest,
            ServletResponse servletResponse,
            FilterChain chain)
            throws IOException, ServletException {

        HttpServletRequest request =
                (HttpServletRequest) servletRequest;
        HttpServletResponse response =
                (HttpServletResponse) servletResponse;

        String id = (String) request.getAttribute(TRACE_ID_ATTRIBUTE);
        if (id == null) {
            id = UUID.randomUUID().toString();
            request.setAttribute(TRACE_ID_ATTRIBUTE, id);
        }

        final String requestId = id;
        response.setHeader("X-Request-ID", requestId);

        long started = System.nanoTime();
        LOG.info("filter-enter id=" + requestId
                + " dispatcher=" + request.getDispatcherType()
                + " method=" + request.getMethod()
                + " uri=" + request.getRequestURI()
                + " thread=" + Thread.currentThread().getName());

        try {
            chain.doFilter(request, response);
        } finally {
            long elapsedMs =
                    (System.nanoTime() - started) / 1_000_000L;

            LOG.info("filter-return id=" + requestId
                    + " dispatcher=" + request.getDispatcherType()
                    + " status=" + response.getStatus()
                    + " asyncStarted=" + request.isAsyncStarted()
                    + " elapsedMs=" + elapsedMs
                    + " thread=" + Thread.currentThread().getName());
        }
    }
}
~~~

The request attribute preserves the ID across dispatches of the same request. When a request goes through FORWARD or ERROR, the Filter may run again while still reading the generated ID. The response header allows both the client and AccessLogValve to record the same ID. If the application needs to preserve a correlation ID from an upstream gateway, accept the header only from trusted proxies, validate its format, and bound its length before using it; an arbitrary client-supplied header should not be treated as a trusted identity.

This Filter measures the duration of each Filter invocation. For synchronous processing, that time typically covers downstream execution from the Filter to the Servlet and back. For async requests, `chain.doFilter` can return right after the application calls `startAsync`; in that case `filter-return` is not when the request finished. You must observe the async lifecycle separately to measure latency until the response truly completes.

### Observing AsyncContext

When a Servlet calls `request.startAsync()`, processing can continue on another thread. The Filter on the initial thread can return before the response is complete. Use an `AsyncListener` to record timeouts, errors, new async cycles, and completion:

~~~java
if (request.isAsyncStarted()
        && request.getAttribute(ASYNC_LISTENER_REGISTERED) == null) {
    request.setAttribute(ASYNC_LISTENER_REGISTERED, Boolean.TRUE);

    request.getAsyncContext().addListener(new AsyncListener() {
        @Override
        public void onComplete(AsyncEvent event) {
            LOG.info("async-complete id=" + requestId);
        }

        @Override
        public void onTimeout(AsyncEvent event) {
            LOG.warning("async-timeout id=" + requestId);
        }

        @Override
        public void onError(AsyncEvent event) {
            LOG.warning("async-error id=" + requestId
                    + " cause=" + event.getThrowable());
        }

        @Override
        public void onStartAsync(AsyncEvent event) throws IOException {
            event.getAsyncContext().addListener(this);
        }
    });
}
~~~

This snippet is an addition inside the Filter after `chain.doFilter`; the `AsyncEvent`, `AsyncListener` imports and `ASYNC_LISTENER_REGISTERED` constant are already declared in the Filter example. `requestId` is the final variable created at the top of `doFilter`. Register the listener once per request and re-register it inside `onStartAsync` if the application starts a new async cycle. In real deployments, avoid logging duplicate completion events for the same request when multiple instrumentation layers observe AsyncContext.

For async to work, the Servlet and every Filter in the chain must enable async support. The Filter annotation in the example sets `asyncSupported = true`; the Servlet must also declare async support if it invokes `startAsync`. If any Filter in the chain does not support async, the container can reject starting async processing.

## 10. Response Returns to the Client

When the Servlet writes the response, data flows back through the Filter chain. Each Filter can add headers, log the status, compress data, or apply a response wrapper. Then the Valves in the container pipelines perform post-processing. AccessLogValve normally writes its entry after request processing finishes and can read response headers set by Filters.

At the protocol layer, the Adapter hands the Catalina result back to Coyote. The ProtocolHandler builds the proper HTTP response—managing headers, status, content length, or chunked transfer encoding—and writes it to the socket. With direct HTTPS on Tomcat, data is protected by TLS before hitting the wire. If a reverse proxy sits in front, the proxy may further modify headers, compress payloads, or alter response delivery externally.

A response may already be committed before a Filter or Servlet attempts to alter the status or headers. Once a response is committed, changing status or headers normally has no effect. Consequently, if the access log shows a different status than expected by application code, inspect exceptions, error dispatches, response wrappers, commit timing, and any upstream proxy.

## 11. Running the Lab

Run this lab in a local or staging environment where you have Tomcat administrative access. Assume the application is deployed at context path `/trace-lab` with `RequestTraceFilter` and `TraceServlet` as shown above.

**Step 1: Enable AccessLogValve.** Add the Valve to the existing Host, save the configuration, and restart Tomcat according to your environment's procedure. Confirm the new access log file appears in the configured logs directory.

**Step 2: Test the endpoint.** Send a request:

~~~bash
curl -i http://localhost:8080/trace-lab/trace
~~~

The expected response has status 200 and an `X-Request-ID` header. The body contains a `requestId` line matching that header. The ID value changes on every new request.

**Step 3: Correlate the three log layers.** Search for the returned ID in the application log and the access log. You should see the Filter enter log, Servlet log, Filter return log, and Tomcat access log. Thread names across Filter/Servlet and access log typically match for synchronous execution, though you should not assume this holds for async or HTTP/2.

**Step 4: Send two independent requests.**

~~~bash
curl -i http://localhost:8080/trace-lab/trace
curl -i http://localhost:8080/trace-lab/trace
~~~

Each request must have a different ID. This demonstrates that the request ID is a correlation unit, not an identifier for the TCP connection.

**Step 5: Call a non-existent URL.**

~~~bash
curl -i http://localhost:8080/trace-lab/not-found
~~~

If the Filter is mapped to `/*` for DispatcherType REQUEST, the Filter may still run before the container returns 404 for the missing resource/Servlet, depending on mapping paths and error handling. The access log records the final status. If the application defines an error page, a Filter mapped to DispatcherType ERROR can run an additional time, producing multiple log lines sharing the same request ID with different dispatchers.

**Step 6: Test through a reverse proxy.** Send requests through the public hostname or staging endpoint. Compare the ID, remote address, scheme, and port seen at the proxy with what Tomcat records. If the proxy terminates TLS, Tomcat sees HTTP on the backend; configure RemoteIpValve to trust headers only from known proxy addresses.

## 12. Reading a Sample Trace

Suppose a synchronous request has ID `9f1c...` and produces the following condensed logs:

~~~text
filter-enter id=9f1c... dispatcher=REQUEST method=GET uri=/trace-lab/trace thread=http-nio-8080-exec-4
servlet id=9f1c... method=GET uri=/trace-lab/trace thread=http-nio-8080-exec-4
filter-return id=9f1c... dispatcher=REQUEST status=200 asyncStarted=false elapsedMs=8 thread=http-nio-8080-exec-4
2026-11-28T10:15:12.120Z 127.0.0.1 GET /trace-lab/trace HTTP/1.1 200 11 9f1c... http-nio-8080-exec-4
~~~

From this we can conclude:

- The request reached the application because both the Filter and Servlet logged it.
- The Filter chain called the Servlet and the final response status was 200.
- Synchronous execution completed on the same thread in this example.
- The access log captured the same request ID from the response header.
- Timings in the Filter and AccessLogValve may differ slightly due to measurement boundaries, log timing, buffering, and container-layer overhead.

If you see only the access log and no Filter log, check the Context, URL pattern, DispatcherType, annotation scanning, and whether the updated application was actually deployed. If you see the Filter log without the Servlet log, check whether the Filter terminated the chain, threw an exception, redirected, or forwarded elsewhere. If neither access log nor Filter log appears, check whether the request reached the right Connector/Host or was rejected at TLS, network, or proxy layers.

## 13. Trace-Based Troubleshooting

| Symptom | Area to Inspect | Diagnostic Questions |
|---|---|---|
| TCP timeout or connection refused | Network, listener, Connector | Is Tomcat listening on the expected IP/port? Is a firewall or proxy blocking traffic? |
| TLS handshake failure | TLS on Connector or proxy | Where does TLS terminate? Are certificates, protocols, and trust chains valid? |
| Connection established but no access log | Connector, Host mapping, log config | Was the request parsed as HTTP? Are Host and AccessLogValve configured properly? |
| Access log shows 404, no Servlet log | Mapper, Context, Wrapper | Are the context path and URL mapping accurate? |
| Filter log exists but no Servlet log | Filter chain | Did the Filter call `chain.doFilter`? Was there an exception or early response? |
| Servlet log exists but client gets 500 | Servlet, exception handling, response | Did an exception occur after the log? Did an error page or proxy alter the status? |
| Status in Filter differs from access log | Response commit, error dispatch, proxy | Did an error dispatch, response wrapper, or proxy change the response? |
| Multiple logs share one request ID | FORWARD, ERROR, ASYNC, or duplicate instrumentation | Which DispatcherType is recorded on each line? |
| Thread changes mid-request | Async, executor, or dispatch | Was `startAsync`, dispatch, or an executor hand-off invoked? |
| Client IP differs from expected address | Reverse proxy and RemoteIpValve | Is Tomcat configured to recognize the trusted proxy correctly? |

### When a Request Does Not Reach the Filter

Check in order:

1. Did the request arrive at the right Tomcat instance and Connector?
2. Does the Host header match a configured virtual Host?
3. Does the context path match the deployed name/context?
4. Is the Filter registered via annotation, `web.xml`, or programmatic registration?
5. Is annotation scanning disabled by metadata/configuration?
6. Do the URL pattern and DispatcherType cover the incoming request?
7. Was the request rejected by a Valve, security constraint, or container component before reaching the Filter?

### When the Servlet Does Not Run

Check whether the Filter calls `chain.doFilter`, whether the Servlet mapping matches, whether the Wrapper initialized successfully, and whether Catalina logs show exceptions during class loading or `init`. If the application uses a framework such as Spring MVC, the Servlet may forward requests to DispatcherServlet before reaching a Controller; missing Controller logs do not automatically mean the container failed to call the Servlet.

## 14. Reverse Proxies and Client Addresses

When Tomcat sits behind a reverse proxy, the remote socket address seen by the Connector is normally the proxy's address. The proxy can send `X-Forwarded-For`, `X-Forwarded-Proto`, or similar headers to describe the original client and scheme. Tomcat can use RemoteIpValve to interpret those headers.

Never trust arbitrary `X-Forwarded-For` headers arriving from the Internet. If a client can spoof headers and Tomcat trusts them directly, logs and security logic can be forged. Configure only the proxy IP ranges you actually control, restrict trusted headers, and verify proxy order in the chain. When no trusted proxy exists, rely on the real peer connection address.

Also distinguish:

- `request.getRemoteAddr()`: the remote address provided by the container; may have been adjusted by RemoteIpValve.
- `request.getScheme()` and `request.isSecure()`: reflect the scheme/security recognized by the container after proper proxy configuration.
- `Host` and `X-Forwarded-Host`: can differ when a proxy routes by hostname.
- `X-Request-ID`: purely a correlation value; by itself it does not authenticate the caller.
- `traceparent`: the W3C Trace Context standard header for distributed tracing; requires proper instrumentation and propagation if used.

## 15. Cases That Make Traces Harder to Read

**Keep-alive:** multiple sequential HTTP/1.1 requests can travel over the same TCP connection. Each request still needs its own ID. Do not use thread names or sockets as unique correlation IDs.

**HTTP/2:** multiple streams can execute concurrently on one connection. Access logs record per request/stream; worker threads may change between dispatches. Request IDs distinguish individual streams and requests.

**Forward and include:** one request can invoke internal resources. Filters mapped for FORWARD or INCLUDE can execute additional times. Log DispatcherType and request URI on every entry.

**Error dispatch:** exceptions or error status codes can trigger an error page. Logs for REQUEST and ERROR may share the same ID while showing different URIs, statuses, or timestamps. Check the root exception in application and Catalina logs.

**Async:** the initial thread can return before the response finishes. Measuring `chain.doFilter` duration does not equal end-to-end latency. Use AsyncListener or tracing instrumentation to measure completion.

**Response buffering:** a Servlet may write to a buffer; the client does not necessarily receive bytes immediately. Access logs are generally written after the container finishes processing the request, not after the client confirms reading the entire body.

**Compression and proxies:** response sizes recorded at Tomcat can differ from bytes received by the client due to gzip, HTTP/2 framing, or proxy transformations. Identify which hop produced each log before comparing byte counts.

## 16. Security and Logging Quality

Logs should contain enough detail to investigate issues without leaking sensitive data. Avoid logging request bodies, passwords, access tokens, session cookies, authorization headers, or query strings that might contain personal data. If logging URIs, consider logging only the path or scrubbing query parameters. Never log private keys, keystore passwords, or credentials.

Request IDs taken from upstream should have bounded length and a safe character set. For client-supplied request IDs, verify trusted sources before treating them as correlation identifiers. An ID must never be used as an authorization grant, session token, or proof of authentication.

Restrict read permissions on log files, configure rotation/retention, protect logs in transit to central log stores, and synchronize clocks across Tomcat, proxies, and logging systems. Logs can contain IP addresses, paths, and user metadata; handle them in accordance with organizational data protection policies.

Avoid leaving overly verbose debug logging enabled in production for extended periods. Logging every request across multiple layers can substantially increase I/O and storage usage. Standardize on a single clean access log layer, add diagnostic application logs where useful, and use sampling for distributed tracing under high load.

## 17. Extension Exercises

1. Add a second Filter that logs before and after the trace Filter. Observe entry/exit order to verify that the Filter chain unwinds in reverse.
2. Add a Servlet mapped to `/hello/*` and `/hello/exact`. Send requests to both URLs to test Wrapper selection rules.
3. Create an endpoint that throws a ServletException. Observe Filter logs, Catalina logs, and error dispatches if the application configures an error page.
4. Create an endpoint that calls `startAsync` and completes the response shortly afterward via an executor. Compare `filter-return` against `async-complete`.
5. Send requests directly to Tomcat and through a reverse proxy. Compare the remote address, scheme, and request ID.
6. Send two concurrent requests using two terminals or a load tool. Confirm that IDs differ and request logs do not mix data.
7. Temporarily change the Servlet's URL mapping and call the endpoint again. Inspect the 404 status and identify which mapping step stopped matching.

After each exercise, record the request ID, timestamp, status, DispatcherType, and thread name. Use these fields to reconstruct timelines rather than relying only on log line order, since concurrent requests interleave their log entries.

## 18. Production Troubleshooting Checklist

- Identify the exact Connector, port, protocol, and where TLS terminates.
- Confirm Host, Context path, and Servlet URL mapping.
- Inspect Engine/Host/Context/Wrapper Valves and AccessLogValve placement.
- Inspect Filter registrations, URL patterns, DispatcherTypes, and Filter ordering.
- Join access logs with application logs using a request ID or trace ID.
- Record status, elapsed time, thread name, and DispatcherType.
- Check error dispatches, forwards, async flows, and response commits when multiple trace lines appear.
- Verify RemoteIpValve trusts only controlled proxies.
- Never log credentials, cookies, tokens, or sensitive bodies.
- Compare proxy, Tomcat, and application logs along the same timeline.
- After investigating, lower debug levels and verify log rotation/retention still work.

## 19. References

- Apache Tomcat Configuration Reference — HTTP Connector: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat Configuration Reference — Valve: https://tomcat.apache.org/tomcat-10.1-doc/config/valve.html
- Apache Tomcat Architecture — Overview: https://tomcat.apache.org/tomcat-10.1-doc/architecture/overview.html
- Apache Tomcat Architecture — Request Process: https://tomcat.apache.org/tomcat-10.1-doc/architecture/requestProcess.html
- Jakarta Servlet Specification: https://jakarta.ee/specifications/servlet/
- Jakarta Servlet API — Filter: https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/filter
- Jakarta Servlet API — AsyncContext: https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/asynccontext

When consulting documentation, match the Tomcat and Servlet branch corresponding to your deployed runtime. Internal details such as Valve class names, connector implementations, and configuration attributes can differ across major versions.
