# The Valve Chain Before Reaching the Application

In Apache Tomcat, a Valve is a container-level request processing component. A Valve can log requests, inspect client IP addresses, normalize proxy headers, enforce access policies, or terminate a request before it ever reaches a web application. Tomcat organizes Valves into a Pipeline attached to each Container such as Engine, Host, Context, and Wrapper.

A request typically traverses the Engine, Host, Context, and Wrapper Pipelines. At each level, configured Valves run before that level's Basic Valve. The Basic Valve forwards the request down to the next child Container. When the request reaches the Wrapper, `StandardWrapperValve` invokes the Servlet Filter chain and then the servlet. Valves therefore form a Tomcat-specific processing layer ahead of Filters and servlets.

Configuring Valves properly requires understanding Pipelines at each level, Valve invocation order, how control unwinds as the response is produced, and the boundary between a Valve and a Servlet Filter.

## 1. What Are Valves and Pipelines?

A Valve is a component in the Catalina architecture. It receives the Coyote Request and Response, performs some work, and can pass control to the next Valve in the Pipeline.

A Pipeline is the chain of Valves belonging to a Container. Containers in the Catalina tree each have their own Pipeline:

- **Engine Pipeline:** enforces policies across the entire Engine and all Hosts beneath it.
- **Host Pipeline:** applies to web applications under a specific virtual host.
- **Context Pipeline:** applies to a single web application.
- **Wrapper Pipeline:** scoped to a single servlet wrapper.

Each Pipeline contains added Valves and a Basic Valve at the end. The Basic Valve is the default component that passes the request to the child Container or next processing stage. Custom Valves normally execute before the Basic Valve.

For example, the Engine Pipeline might contain `AccessLogValve` followed by `StandardEngineValve`. `StandardEngineValve` selects the matching Host and invokes the Host's Pipeline. Inside the Host, custom Valves run before `StandardHostValve`; that Basic Valve then selects the Context. In this way, the request moves down toward the Wrapper.

## 2. Where Do Valves Sit in the HTTP Processing Chain?

Valves are invoked after the Connector and Coyote have accepted and parsed the request at the protocol level and created internal request/response objects. The Coyote Adapter hands the request into Catalina's Container tree.

~~~text
Browser / API client
        |
        v
Reverse proxy / Load balancer (if any)
        |
        v
Tomcat Connector
        |
        v
Coyote Protocol Processor
        |
        v
Coyote Adapter
        |
        v
Engine Pipeline
  Custom Valves -> StandardEngineValve
        |
        v
Host Pipeline
  Custom Valves -> StandardHostValve
        |
        v
Context Pipeline
  Custom Valves -> StandardContextValve
        |
        v
Wrapper Pipeline
  Custom Valves -> StandardWrapperValve
        |
        v
Servlet Filter chain
        |
        v
Servlet / Controller / Application
~~~

Valves do not replace the Connector. The Connector accepts connections and handles the HTTP protocol; Valves process the request after it enters Catalina. Nor are Valves Servlet Filters: Filters belong to a web application and operate under the Servlet API, whereas Valves are a Tomcat-specific container mechanism.

## 3. Valve Execution Order Within a Pipeline

A Pipeline has a first Valve, subsequent Valves, and a Basic Valve at the end. In implementations extending `ValveBase`, `getNext()` returns the next Valve. A Valve can call `getNext().invoke(request, response)` to forward the request down the chain. The Basic Valve performs the Container's default action.

~~~text
Host Pipeline

Request
   |
   v
RemoteIpValve
   |
   v
RemoteAddrValve
   |
   v
AccessLogValve
   |
   v
StandardHostValve (Basic Valve)
   |
   v
Context Pipeline
~~~

The actual order is determined by the order in which Valves are configured or added to the Pipeline. If one Valve needs to normalize request data before another Valve reads it, place it appropriately. For example, when Tomcat sits behind a reverse proxy, `RemoteIpValve` must run before logging or IP-filtering Valves if those Valves need to see the restored client IP address.

### Pre- and Post-Processing Around the Next Call

A Valve can perform work before calling the next Valve and continue work after that call returns:

~~~java
public void invoke(Request request, Response response)
        throws IOException, ServletException {
    long started = System.nanoTime();
    getNext().invoke(request, response);
    long elapsedNanos = System.nanoTime() - started;
    record(request, response, elapsedNanos);
}
~~~

This snippet illustrates the structure rather than a complete production Valve class. Real code must use proper Tomcat APIs, manage resources, and handle exceptions appropriately.

When invoking the next Valve, the request travels down through child Valves and Containers. Once downstream processing finishes, control unwinds back up through upstream Valves. This lets a Valve measure total downstream processing duration.

### A Valve Can Short-Circuit Requests Early

Not every Valve has to invoke the next Valve. If a request is invalid or unauthorized, a Valve can generate a response directly and return:

~~~java
if (!isAllowed(request)) {
    response.sendError(HttpServletResponse.SC_FORBIDDEN);
    return;
}
getNext().invoke(request, response);
~~~

When a Valve returns without calling the next step, downstream Valves and the application will not execute for that request. This short-circuit pattern is commonly used for access control, maintenance mode, or policy-based rejection.

## 4. Nested Pipelines Across Engine, Host, Context, and Wrapper

A request does not traverse just one flat list of Valves. It flows through nested Pipelines following the Container tree:

1. Engine Pipeline processes the request at the Service/Engine scope.
2. Engine's Basic Valve selects the Host by hostname.
3. Host Pipeline processes the request at the virtual host scope.
4. Host's Basic Valve selects the Context by context path.
5. Context Pipeline processes the request at the web application scope.
6. Context's Basic Valve resolves the Wrapper by servlet mapping.
7. Wrapper Pipeline processes at the servlet wrapper scope.
8. Wrapper's Basic Valve invokes the Filter chain and servlet.

~~~mermaid
flowchart TD
    A["Coyote Adapter"] --> E["Engine Pipeline"]
    E --> E1["Engine Valves"]
    E1 --> EB["StandardEngineValve"]
    EB --> H["Host Pipeline"]
    H --> H1["Host Valves"]
    H1 --> HB["StandardHostValve"]
    HB --> C["Context Pipeline"]
    C --> C1["Context Valves"]
    C1 --> CB["StandardContextValve"]
    CB --> W["Wrapper Pipeline"]
    W --> W1["Wrapper Valves"]
    W1 --> WB["StandardWrapperValve"]
    WB --> F["Servlet Filter chain"]
    F --> S["Servlet / Application"]
~~~

Standard Basic Valves are responsible for passing requests down to the child level. `StandardEngineValve` selects the Host; `StandardHostValve` selects the Context; `StandardContextValve` selects the Wrapper; `StandardWrapperValve` launches the Filter chain and servlet. Check internal class names and details against your running Tomcat version.

Not every application configures custom Valves at all four levels. Engine, Host, and Context are the most common placements. The Wrapper Pipeline exists in the Container model, though configuring custom Valves at the Wrapper level is far less common.

## 5. Scope of a Valve

Where a Valve is placed determines which requests it affects:

| Location | Scope | Example use |
|---|---|---|
| Engine | All Hosts and Contexts under the Engine | Global policies |
| Host | All Contexts under a virtual host | IP restrictions for a specific domain |
| Context | A single web application | Application-specific policies |
| Wrapper | A single servlet | Specialized handling if supported by configuration |

Placing a Valve on the Engine affects every Host. A misconfigured allow/deny pattern at the Engine level can lock out multiple applications. Always verify scope and ordering before deploying.

## 6. Common Built-in Valves

Tomcat provides built-in Valves for logging, security, proxy handling, and diagnostics. Verify class names and attributes against the documentation for your Tomcat version.

`AccessLogValve` writes access logs. `RemoteAddrValve` enforces remote address access rules. `RemoteIpValve` restores client address and scheme from trusted forwarded headers. `RewriteValve` rewrites URLs. `ErrorReportValve` controls error reporting. `StuckThreadDetectionValve` detects abnormally long-running requests.

| Valve | Purpose | Notes |
|---|---|---|
| AccessLogValve | Writes access logs for requests and responses | Choose appropriate pattern, directory, and retention policy |
| RemoteAddrValve | Allows/denies requests based on remote address | Understand actual remote address when behind a proxy |
| RemoteCIDRValve | Controls access by CIDR ranges | Often easier to express subnets than regex |
| RemoteIpValve | Restores client address, scheme, and proxy info | Trust only configured and controlled proxies |
| RewriteValve | Rewrites URLs by rules | Check ordering and avoid rewrite loops |
| ErrorReportValve | Controls Tomcat-generated error report content | Do not expose server details in production |
| StuckThreadDetectionValve | Detects abnormally slow requests | Used for observability |

### AccessLogValve

`AccessLogValve` logs request/response details such as client address, method, URI, status, byte count, and processing time. It is commonly placed on Host or Engine to cover many requests.

Example:

~~~xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access"
       suffix=".log"
       pattern="%a %l %u %t &quot;%r&quot; %s %b %D" />
~~~

Common pattern tokens:

- `%a`: remote IP address for the current request.
- `%t`: timestamp of the request.
- `%r`: request line.
- `%s`: response status.
- `%b`: response byte count, or `-` if there is no body.
- `%D`: processing duration in milliseconds.

This pattern is an example only. Access logs may capture URIs, query strings, IP addresses, or user identifiers. Never log tokens, passwords, session cookies, or sensitive data; enforce file permissions and retention limits.

### RemoteAddrValve

`RemoteAddrValve` applies allow/deny matching against the remote address. For example, restricting an admin endpoint to loopback addresses:

~~~xml
<Valve className="org.apache.catalina.valves.RemoteAddrValve"
       allow="127\.0\.0\.1|::1" />
~~~

`allow` and `deny` expressions follow Valve pattern rules; verify pattern matching semantics for your Tomcat version. The example above is not a complete security policy for every environment. If Tomcat sits behind a reverse proxy, the remote address visible to the Valve may be the proxy's IP rather than the client's IP.

Do not rely on `RemoteAddrValve` as the sole authentication mechanism for sensitive applications. Combine network controls with strong authentication, authorization, firewalls, and restricted management port exposure.

### RemoteIpValve Behind a Reverse Proxy

When TLS terminates at a reverse proxy, Tomcat may receive internal HTTP connections from the proxy. If the application sees the scheme as HTTP or the remote address as the proxy IP, logs, redirects, and secure cookies can break.

`RemoteIpValve` reads forwarded headers set by trusted proxies and adjusts the request metadata seen by downstream Valves and the application.

Illustrative example:

~~~xml
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       internalProxies="10\.0\.0\.10|10\.0\.0\.11"
       remoteIpHeader="x-forwarded-for"
       protocolHeader="x-forwarded-proto"
       protocolHeaderHttpsValue="https" />
~~~

The addresses above are placeholders for internal proxies. Replace them with the exact addresses or patterns of your trusted proxies. `RemoteIpValve` identifies proxies by the connecting address and trust configuration; the reverse proxy must strip or overwrite client-supplied forwarded headers. Tomcat backends should also restrict network access so only valid proxies can connect. If clients can spoof `X-Forwarded-For` or `X-Forwarded-Proto`, trusting those headers can corrupt logs and bypass security policies.

When combining `RemoteIpValve` with `RemoteAddrValve` or `AccessLogValve`, place `RemoteIpValve` ahead of Valves that need the restored client IP or scheme. Verify ordering and test with requests from both trusted and untrusted networks.

## 7. Configuring Valves in server.xml

Valves are typically declared as child elements of the corresponding Engine, Host, or Context. The following places `RemoteIpValve` and `AccessLogValve` at the Engine level, and a `RemoteAddrValve` specifically on the Host:

~~~xml
<Service name="Catalina">
    <Connector port="8080" protocol="HTTP/1.1" />

    <Engine name="Catalina" defaultHost="localhost">
        <Valve className="org.apache.catalina.valves.RemoteIpValve"
        internalProxies="10\.0\.0\.10|10\.0\.0\.11"
               remoteIpHeader="x-forwarded-for"
               protocolHeader="x-forwarded-proto"
               protocolHeaderHttpsValue="https" />

        <Valve className="org.apache.catalina.valves.AccessLogValve"
               directory="logs"
               prefix="engine_access"
               suffix=".log"
               pattern="%a %t &quot;%r&quot; %s %b %D" />

        <Host name="localhost" appBase="webapps">
            <Valve className="org.apache.catalina.valves.RemoteAddrValve"
                   allow="127\.0\.0\.1|::1" />
        </Host>
    </Engine>
</Service>
~~~

This example illustrates nesting and Valve order, not a universal production template. If `localhost` allows only loopback addresses, requests from external clients arriving via the proxy will be rejected once `RemoteIpValve` restores the client IP, unless the allowlist includes the actual client addresses intended to be permitted. Design allowlists for your real topology rather than copying samples verbatim.

For Contexts, Valves can be configured in the appropriate context descriptor. In typical deployments, manage Contexts via separate descriptor files under `conf/Catalina/localhost` or standard deployment mechanisms rather than adding every Context directly into `server.xml` unnecessarily. Check your Tomcat version documentation for Context configuration rules and file locations.

## 8. How Do Valves Differ from Servlet Filters?

Both Valves and Filters can process requests before a servlet, but they belong to different layers:

| Criterion | Tomcat Valve | Servlet Filter |
|---|---|---|
| API | Tomcat/Catalina-specific API | Standard Servlet API |
| Scope | Engine, Host, Context, or Wrapper Pipeline | Web application and its URL/dispatcher mappings |
| Flow position | Before the Filter chain and servlet | After routing into the web application, before the servlet |
| Configuration | `server.xml`, Context descriptor, or appropriate management config | `web.xml`, annotations, or programmatic registration |
| Portability | Tied to Tomcat and its version/API | Portable across compliant servlet containers |
| Use cases | Access logging, remote IP restoration, container policy, URL rewrite | Application authentication, encoding, CORS, correlation IDs, business validation |

For example, if you need shared access logging across multiple web applications on a Host, `AccessLogValve` is a natural fit. If you need role-based access control for a single application, a Servlet Filter or framework security layer is usually a better choice.

A request can traverse multiple Valves followed by multiple Filters. If a Valve rejects the request before entering the Context, application Filters will not run. If Valves let the request proceed, the Filter chain enforces application-level rules next.

## 9. Valve Ordering and Avoiding Configuration Mistakes

Valve ordering directly changes execution results:

- Valves normalizing the remote address must run before Valves enforcing IP rules.
- Valves populating request attributes must run before Valves or applications reading those attributes.
- `AccessLogValve` should sit where it observes the request/response data you want logged.
- Short-circuiting Valves should run early enough to avoid wasted downstream work.

Configuration principles:

1. Identify the exact Pipeline level needed: Engine, Host, or Context.
2. Document the Valve order and what each Valve produces or reads.
3. Avoid duplicating the same policy across multiple levels without a clear reason.
4. Test allowed requests, denied requests, and error paths.
5. Verify response status, headers, access logs, and application logs after changes.
6. For proxy-related Valves, test both legitimate proxy traffic and spoofed forwarded headers.

A common mistake is placing `RemoteAddrValve` before `RemoteIpValve`. `RemoteAddrValve` then evaluates the reverse proxy's IP, either rejecting valid traffic or allowing unintended scope. Another mistake is placing an overly narrow allowlist at the Engine level, unintentionally blocking every Host beneath it.

## 10. Security Considerations When Using Valves

Valves execute ahead of applications and can affect multiple web applications. Misconfigurations can leak information or lock out an entire server.

### Do Not Trust Forwarded Headers from Arbitrary Clients

`X-Forwarded-For`, `X-Forwarded-Proto`, and `X-Forwarded-Host` are not inherently trustworthy. Accept them only from controlled proxies; block direct backend connections and configure `internalProxies`/`trustedProxies` to match your topology.

### Keep Secrets Out of Access Logs

Avoid logging `Authorization`, cookies, raw session IDs, passwords, tokens, payment card details, or sensitive payloads. For correlation, use a secret-free request ID and mask sensitive fields in application logging.

### Restrict Administrative Access

`RemoteAddrValve` can add an IP-filtering layer for admin endpoints, but pair it with strong authentication, authorization, firewalls, and network segmentation. Never expose Tomcat management ports publicly just because a Valve is configured.

### Control Error Reports

In production, configure error reporting so stack traces, version numbers, and internal details are never exposed to clients. `ErrorReportValve` can participate in container-generated error responses, though application-generated errors may also need dedicated exception handlers.

## 11. Performance and Observability

Every request traverses the Valves in its applicable Pipelines. The more synchronous work a Valve performs, the higher the per-request latency.

Recommendations:

- Keep Valve logic concise with predictable cost.
- Avoid database queries or external API calls inside a Valve.
- Avoid complex regexes or heavy string processing over large payloads.
- Use asynchronous loggers or suitable log collectors for high-volume access logs, while accounting for log loss trade-offs.
- Do not store shared mutable state across requests without thread-safe synchronization.
- Ensure Valves release resources and handle exceptions cleanly.

For observability, combine:

- `AccessLogValve`: status, URI, bytes, and request duration.
- Application logs: request ID, controller/servlet, and exceptions.
- JMX/metrics: request counts, latency, thread pools, and Connector state.
- Distributed tracing: time spent at proxy, Tomcat, application, and dependencies.

If the access log records a request but application logs lack the corresponding request ID, check whether a Valve short-circuited, whether Filters were reached, or whether routing failed. If application logs show the request but access logs do not, check `AccessLogValve` placement, conditions, and logging configuration.

## 12. Diagnosing Valve-Related Issues

| Symptom | Possible cause | How to check |
|---|---|---|
| Request receives 403 before reaching the application | `RemoteAddrValve` or access-control Valve | Check `allow`/`deny`, remote address, and `RemoteIpValve` order |
| Access log records proxy IP instead of client IP | Forwarded headers not processed or proxy untrusted | Check `RemoteIpValve`, `internalProxies`/`trustedProxies`, and headers sent by proxy |
| Redirect produces HTTP URL despite client using HTTPS | Scheme/secure flag not restored after TLS termination | Check `protocolHeader` and proxy configuration |
| Application Filters are not invoked | Upstream Valve short-circuited or request routed to wrong Context | Check Valve logs, status, and Engine/Host/Context mapping |
| Multiple Hosts blocked simultaneously | Engine-level Valve has overly broad `allow`/`deny` | Check Pipeline scope and request remote address |
| Error response exposes server details | Error report or exception handler not hardened | Check `ErrorReportValve` and application exception handling |
| Latency increases after adding a Valve | Valve logic blocking or CPU-heavy | Time each stage, take thread dumps, and trace |
| Rewrite loops or wrong URLs | `RewriteValve` rules or rule order | Inspect `rewrite.config`, redirects, and URIs after each step |

### Isolation Workflow

1. Record the URL, method, timestamp, request ID, and response status.
2. Verify whether the request reached the Connector and Coyote Adapter.
3. Determine which Engine, Host, and Context the request routed to.
4. List the Valves in each Pipeline and their execution order.
5. Identify any Valve that could short-circuit or mutate the request/response.
6. Correlate `AccessLogValve`, application logs, and proxy logs.
7. Disable or adjust one Valve in a test environment to verify your hypothesis.
8. Roll out changes narrowly and monitor status codes, latency, and error rates.

Do not strip out multiple Valves blindly when troubleshooting. Identify the specific Valve and Pipeline so you do not inadvertently disable logging or required security controls.

## 13. Practical Example: Request Traversing Valves Before Filters

Suppose Tomcat hosts `app.example.com` with application Context `/orders`, and external requests arrive through Nginx:

~~~text
Browser
  |
  v
Nginx
  |  X-Forwarded-For / X-Forwarded-Proto
  v
Tomcat Connector
  |
  v
Engine Pipeline
  |-- RemoteIpValve: restores client IP and HTTPS scheme
  |-- AccessLogValve: logs request and duration
  v
Host Pipeline: app.example.com
  |-- RemoteAddrValve: enforces IP policy
  v
Context Pipeline: /orders
  |-- Application-specific Valve (if any)
  v
Wrapper / StandardWrapperValve
  |
  v
Servlet Filter chain
  |-- Authentication / CORS / Logging Filter
  v
Orders Servlet / Controller
~~~

When the request arrives, `RemoteIpValve` recognizes the proxy via its trusted connection IP and restores client metadata. `AccessLogValve` logs the normalized information. `RemoteAddrValve` applies the Host's access policy. If permitted, Context and Wrapper route the request to the servlet, where the Filter chain applies web-application rules.

If `RemoteAddrValve` rejects the request, application Filters and controllers never execute. If the Valve allows it through but the Authentication Filter rejects it, the request entered the web application without reaching the controller. Both cases may return 403, but their failure point and diagnostic logs differ.

## 14. Valve Deployment Checklist

1. Clarify the goal: logging, remote IP restoration, access control, URL rewrite, or diagnostics.
2. Select the right Pipeline level: Engine, Host, or Context.
3. Verify Valve APIs and attributes for your exact Tomcat version.
4. Order Valves according to each component's input and output dependencies.
5. If behind a reverse proxy, define trusted proxies and sanitize forwarded headers.
6. Test allow/deny behavior from both authorized and unauthorized addresses.
7. Protect logs by avoiding credentials, cookies, and sensitive data.
8. Measure Valve overhead under representative workloads.
9. Test short-circuiting, exceptions, and response headers/status codes.
10. Document the configuration, blast radius, and rollback steps.

## Conclusion

Valves are Tomcat's native request-processing mechanism, organized into Pipelines on Engine, Host, Context, and Wrapper containers. A request passes through each level's Valves before its Basic Valve hands it down to the next level; at the Wrapper, Tomcat invokes the Filter chain and then the servlet. Valves can observe, modify, or reject requests, with post-processing running as the response unwinds back up the chain. Choosing the right Pipeline level, Valve order, and proxy trust boundary enables logging, access control, and container policies without disrupting application flow.
