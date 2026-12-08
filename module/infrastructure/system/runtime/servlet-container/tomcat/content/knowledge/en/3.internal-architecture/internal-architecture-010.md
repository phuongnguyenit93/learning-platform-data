# Pipeline, Valve, and the Container Processing Chain

Apache Tomcat organizes request processing using a hierarchical Container system and a processing chain called a Pipeline at each level. Every Pipeline contains Valves—extension components that inspect, transform, or block a request before passing it to the next step. At the end of the chain sits a Basic Valve responsible for the core work of that Container, such as forwarding the request from Engine down to Host or from Context to Servlet.

Understanding Pipelines and Valves helps operators know which components a request traverses, why a request might be rejected before reaching an application, and at which level to place logging, proxy address handling, or access controls.

## 1. Containers in Catalina's Architecture

Tomcat divides the server into nested Containers. The standard structure has four levels:

| Container | Scope | Role |
|---|---|---|
| Engine | One Service | Receives requests passed by Connectors and dispatches to a Host |
| Host | One virtual host | Selects web applications by hostname |
| Context | One web application | Manages the deployed application, configuration, and application lifecycle |
| Wrapper | One Servlet | Manages instantiating and invoking a specific Servlet |

One Engine can contain multiple Hosts; one Host can contain multiple Contexts; one Context can contain multiple Wrappers. Each level can have its own Pipeline, so a request can pass through multiple Valves at different scopes before reaching a Servlet.

```mermaid
flowchart TB
    SERVICE["Service"]
    CONNECTOR["Connector<br/>HTTP / HTTPS"]
    ENGINE["Engine Pipeline<br/>Engine Valves → Basic Valve"]
    HOST["Host Pipeline<br/>Host Valves → Basic Valve"]
    CONTEXT["Context Pipeline<br/>Context Valves → Basic Valve"]
    WRAPPER["Wrapper Pipeline<br/>Wrapper Valves → Basic Valve"]
    FILTER["Servlet Filter Chain"]
    SERVLET["Servlet"]
    SERVICE --> CONNECTOR
    SERVICE --> ENGINE
    CONNECTOR --> ENGINE
    ENGINE --> HOST
    HOST --> CONTEXT
    CONTEXT --> WRAPPER
    WRAPPER --> FILTER
    FILTER --> SERVLET
```

Connector belongs to Service and handles network connections, HTTP protocol, and forwarding requests into Catalina. Engine, Host, Context, and Wrapper are Containers within Catalina. Pipeline is each Container's extension mechanism; it neither replaces the Connector nor serves as the Servlet Filter Chain.

During routing, Tomcat parses request information and determines the matching Host, Context, and Wrapper. Afterward, the Container chain processes the request in order. Mapping the Servlet path and executing Valves are related yet distinct responsibilities: Mapper determines the destination, whereas Pipeline executes processing steps at each Container.

## 2. How Do Pipeline and Valve Work?

A Pipeline is a chain of Valves attached to a Container. Each Valve can perform work before calling the next Valve, after the next Valve returns, or terminate processing right at its own position.

A Pipeline has two key parts:

- **Valve chain:** the list of Valves linked in processing order.
- **Basic Valve:** the final Valve in the chain, implementing the default behavior of the corresponding Container.

When a Pipeline begins processing, the first Valve receives the request and response. To continue, the Valve invokes the next Valve via the `getNext()` link. The last Valve in the chain is the Basic Valve. If a Valve does not invoke the next Valve, the request advances no further in that Pipeline; this is how a Valve can reject a request or return an early response.

```mermaid
flowchart LR
    REQ["Request / Response"]
    V1["Valve A"]
    V2["Valve B"]
    V3["Valve C"]
    BASIC["Basic Valve"]
    NEXT["Next Container<br/>or Servlet"]
    REQ --> V1
    V1 -->|"invoke next"| V2
    V2 -->|"invoke next"| V3
    V3 -->|"invoke next"| BASIC
    BASIC --> NEXT
```

A Valve can typically perform the following steps:

1. Read request details, such as method, URI, client address, or headers.
2. Check conditions or record metrics.
3. If the request is allowed to proceed, invoke the next Valve.
4. After the next Valve returns, read the status or response metadata if needed.
5. Release resources or record elapsed time in a `finally` block.

Call order matters. If Valve A records a start timestamp and then calls Valve B, Valve A only resumes post-processing once B completes. Thus, an outer Valve can measure the duration of all downstream processing within the same Pipeline.

### What is a Basic Valve?

The Basic Valve is the terminal point of a Container's Valve chain and performs the default task to pass the request down to the appropriate tier. For example:

- Engine's Basic Valve selects the mapped Host and invokes the Host's Pipeline.
- Host's Basic Valve forwards the request to the matching Context.
- Context's Basic Valve forwards the request to the matching Wrapper.
- Wrapper's Basic Valve executes the Servlet Filter Chain and invokes the Servlet.

A Basic Valve is not a single Valve shared across all of Tomcat. Each Container type has a Basic Valve tailored to that tier's task.

## 3. How Does a Request Traverse the Pipelines?

Suppose a client sends the request:

```http
GET /orders/42 HTTP/1.1
Host: shop.example.com
Accept: application/json
```

Tomcat processes the request in the following general flow:

1. Connector accepts the connection and parses HTTP.
2. Adapter converts the request from Coyote to Catalina.
3. Mapper uses host and URI information to determine the matching Host, Context, and Wrapper.
4. The request enters the Engine's Pipeline.
5. Engine Valves execute in order; Engine Basic Valve passes the request to the Host's Pipeline.
6. Host Valves execute; Host Basic Valve passes the request to the Context's Pipeline.
7. Context Valves execute; Context Basic Valve passes the request to the Wrapper's Pipeline.
8. Wrapper Valves execute; Wrapper Basic Valve executes the Filter Chain and Servlet.
9. The response travels back through the preceding layers and is written by the Connector to the client.

```mermaid
sequenceDiagram
    participant C as Client
    participant CO as Connector / Coyote
    participant M as Mapper
    participant E as Engine Pipeline
    participant H as Host Pipeline
    participant X as Context Pipeline
    participant W as Wrapper Pipeline
    participant F as Filter Chain
    participant S as Servlet
    C->>CO: HTTP request
    CO->>M: Request host + URI
    M-->>CO: Engine / Host / Context / Wrapper mapping
    CO->>E: Invoke Engine Pipeline
    E->>H: Engine Basic Valve
    H->>X: Host Basic Valve
    X->>W: Context Basic Valve
    W->>F: Wrapper Basic Valve
    F->>S: Invoke Servlet
    S-->>F: Application response
    F-->>W: Return
    W-->>X: Return
    X-->>H: Return
    H-->>E: Return
    E-->>CO: Return
    CO-->>C: HTTP response
```

This diagram illustrates the normal flow to understand Container structure. Certain branches—such as Context not found, Servlet not found, deployment errors, or error page handling—can terminate at a different level. When a Valve rejects a request, downstream Pipelines and the Servlet may never be called.

For instance, if an Engine Valve returns HTTP 403 without invoking the next Valve, the request never reaches Host, Context, Filters, or Servlet. If an error occurs inside the Servlet, outer Valves already invoked still get a chance to observe the response when the inner call returns.

## 4. Roles of Valves at Each Level

Placing a Valve at the right level makes its blast radius predictable.

| Placement | Impact Scope | Example Use Case |
|---|---|---|
| Engine | All Hosts and applications under the Engine | Server-wide request policies or recording |
| Host | All applications on a virtual host | Per-hostname access logs, proxy header handling for the Host |
| Context | A single web application | Application-specific recording or rules |
| Wrapper | A specific Servlet | Behavior tied to a specific endpoint or Servlet |

For instance, if separate access logs per virtual host are needed, placing the Valve on Host is usually appropriate. If a common observation policy is needed across all Hosts, Engine can be considered. If only one application needs special handling, placing it on Context avoids affecting other applications.

Placement also depends on what data is needed. An Engine Valve can observe a request before it enters a Host, whereas a Context Valve has richer application-specific context. Weigh scope, maintainability, and invocation order when choosing placement.

## 5. How Does Valve Differ from Filter and Servlet Interceptor?

Valves and Filters can both perform work before and after downstream processing, yet they reside at different architectural layers.

| Criterion | Tomcat Valve | Servlet Filter | Framework Interceptor |
|---|---|---|---|
| Layer | Catalina / Tomcat | Servlet API | Application framework |
| Scope | Engine, Host, Context, Wrapper | Web application and URL mapping | Per framework configuration |
| Tomcat dependency | Yes | No, per Servlet container standard | Depends on framework |
| Can block downstream execution | Yes, by not calling the next Valve | Yes, by not calling `chain.doFilter()` | Depends on framework |
| Examples | Access log, Remote IP, Rewrite | Authentication, CORS, request wrapping | Permission checks, business logging |

**Valve** is useful when intervening at the container layer, before a request reaches a Servlet or across multiple applications. Valves belong to Tomcat's proprietary API, which can reduce portability if migrating to another Servlet container.

**Filter** is a standard Servlet API component. Filters are normally registered by applications via annotations or deployment descriptors and can wrap Servlet requests/responses. Filters suit web application logic such as authentication, CORS, encoding, or per-endpoint logging.

**Interceptors** usually sit deeper inside a framework, such as around controller or handler calls. They understand framework metadata and business logic, yet cannot replace a Valve's ability to intercept at the Engine/Host level.

Do not push all business logic into a Valve simply because it can intercept requests. Business rules generally belong inside the application; Valves are better suited for Tomcat-layer policies and observability.

## 6. Configuring Valves in server.xml

A Valve is declared inside the Container element to which it belongs. The configuration below shows an Engine with one Valve and a Host with its own access log:

```xml
<Engine name="Catalina" defaultHost="localhost">
    <!-- Engine-level Valve -->
    <Valve className="org.apache.catalina.valves.RemoteIpValve"
           remoteIpHeader="x-forwarded-for"
           protocolHeader="x-forwarded-proto" />

    <Host name="localhost"
          appBase="webapps"
          unpackWARs="true"
          autoDeploy="true">

        <!-- Host-level Valve -->
        <Valve className="org.apache.catalina.valves.AccessLogValve"
               directory="logs"
               prefix="localhost_access_log"
               suffix=".txt"
               pattern="%h %l %u %t &quot;%r&quot; %s %b" />
    </Host>
</Engine>
```

This is a configuration example illustrating placement. Before applying, verify that the class and attributes exist in your running Tomcat version, validate the configuration file, and inspect logs after startup.

Points to remember:

- `className` specifies the Valve class Tomcat will instantiate.
- A Valve directly inside Engine, Host, or Context belongs to that Container's Pipeline.
- Declaration order of Valves dictates processing order in the chain.
- The Basic Valve is managed by the Container and sits at the end of the Pipeline; you do not declare a Basic Valve manually in normal configurations.
- Some Valves have dedicated attributes to narrow scope, log format, or behavior.

When editing `server.xml`, back up the prior configuration, validate XML syntax, restart or reload as required by the component, and then verify logs and live requests. Misconfiguration can prevent Tomcat from starting or alter the behavior of multiple applications simultaneously.

## 7. Common Built-In Valves

Tomcat provides Valves for logging, adjusting request metadata, and other operational needs. Exact lists and attributes can vary across versions.

### AccessLogValve

`AccessLogValve` logs requests in a configured format. Logs typically include client address, timestamp, request line, status code, and response byte count.

Example:

```xml
<Valve className="org.apache.catalina.valves.AccessLogValve"
       directory="logs"
       prefix="access_log"
       suffix=".txt"
       pattern="%h %t &quot;%r&quot; %s %b %D" />
```

Fields such as `%h`, `%t`, `%r`, `%s`, `%b`, and `%D` represent access log details per Tomcat's pattern syntax. Check documentation for your version before building parsers or dashboards tied to a pattern.

Access logs help spot failing endpoints, slow requests, and traffic shifts. However, access logs do not replace application logs, traces, or metrics: they do not fully explain why code inside a Servlet is slow.

### RemoteIpValve

When Tomcat sits behind a reverse proxy or load balancer, the connection address Tomcat sees may be the proxy's address. `RemoteIpValve` can interpret forwarded headers like `X-Forwarded-For` and `X-Forwarded-Proto` to update the client/protocol metadata visible to the application.

Restrict which proxies are trusted. If Tomcat accepts headers from arbitrary clients and treats them as trustworthy, clients can spoof IP addresses or protocols. Configuration must align with actual topology, proxy IP ranges, and whether the proxy overwrites incoming headers.

### RewriteValve

`RewriteValve` enables applying URL rewrite rules at the Tomcat layer according to rewrite configuration. It can be helpful when redirecting or adjusting URIs before the application processes them. Rewrite rules affect routing and must be tested with valid URLs, edge-case URLs, query strings, and HTTP methods.

Do not use rewrites to mask a broken routing configuration or create unbounded redirect loops. Inspect both status codes and `Location` headers in responses.

### StuckThreadDetectionValve

`StuckThreadDetectionValve` tracks requests whose execution exceeds a configured threshold and logs information about long-stuck threads. This Valve helps detect abnormally long-running requests, though it does not automatically resolve deadlocks or terminate running requests.

When long-running requests are detected, combine thread dumps, application logs, and dependency wait times to find the root cause. A slow request can stem from databases, external services, locks, or heavy CPU work.

## 8. Writing a Custom Valve

When built-in Valves do not meet requirements, you can develop a custom Valve using Catalina's API. A custom Valve is usually implemented as a Java class, packaged where Tomcat's classloader can load it, and declared in the Container configuration.

A simple Valve can measure the processing time of downstream Valves:

```java
package com.example.tomcat;

import java.io.IOException;

import jakarta.servlet.ServletException;

import org.apache.catalina.Valve;
import org.apache.catalina.connector.Request;
import org.apache.catalina.connector.Response;
import org.apache.catalina.valves.ValveBase;

public class TimingValve extends ValveBase {

    @Override
    public void invoke(Request request, Response response)
            throws IOException, ServletException {

        long startedAt = System.nanoTime();

        try {
            Valve next = getNext();
            if (next != null) {
                next.invoke(request, response);
            }
        } finally {
            long elapsedNanos = System.nanoTime() - startedAt;

            // Send elapsedNanos to configured metrics/logging.
            // Avoid heavy synchronous logging on the request thread.
        }
    }
}
```

This example illustrates Valve structure. Metric recording should be implemented using your system's observability library. If a Valve has no next Valve, the example exits without doing work; in a normal Pipeline, the Basic Valve sits at the end of the chain.

Declaring a custom Valve in Engine or Host:

```xml
<Engine name="Catalina" defaultHost="localhost">
    <Valve className="com.example.tomcat.TimingValve" />
    <Host name="localhost" appBase="webapps" />
</Engine>
```

When developing a Custom Valve, pay attention to:

- Compile against the matching Tomcat API and maintain version compatibility.
- Place classes where Tomcat's classloader can load them; avoid arbitrarily duplicating container APIs inside WARs.
- Do not store request state in shared fields without thread-safe design; a single Valve instance can handle many concurrent requests.
- Do not retain references to requests/responses after processing finishes.
- Always handle exceptions and release resources appropriately.
- Never invoke the next Valve multiple times or accidentally skip it.
- Measure the cost of the Valve; synchronous logging or network calls inside a Valve can add latency to every request in the Pipeline's scope.

Catalina classes are Tomcat-specific APIs. When upgrading Tomcat, re-verify binary compatibility, Servlet API package (`javax.servlet` vs. `jakarta.servlet`), and version-specific custom class deployment.

## 9. Valve Order, Short-Circuiting, and Response Handling

Valve order determines at which stage a request is observed and modified. For example, a Valve that logs a request before invoking the next Valve sees the request even if an inner Valve rejects it. If it logs after the next call returns, it can capture the final status produced by inner processing.

Common processing pattern:

```java
public void invoke(Request request, Response response)
        throws IOException, ServletException {

    // Pre-processing: validate or record request.

    if (shouldReject(request)) {
        response.sendError(403);
        return;
    }

    try {
        getNext().invoke(request, response);
    } finally {
        // Post-processing: record status, latency, or release resources.
    }
}
```

In the example, `return` terminates processing at the current Valve, so downstream Valves are not called. This is intentional when rejecting requests. If you only want to observe a request and allow normal processing, the Valve must invoke the next Valve.

Common design mistakes:

- Failing to invoke the next Valve, preventing the request from reaching the Container or application.
- Invoking the next Valve twice, causing duplicate processing, committed-response errors, or corrupted state.
- Writing to the response after it has already been committed, which can cause errors or have no effect.
- Throwing exceptions without understanding the Container's error-handling mechanism, generating unexpected 500 responses.
- Logging only before calling `next`, missing the final status or completion time.
- Logging only after calling `next` without a `finally` block, missing cases where errors occur before reaching post-processing.

Not every Valve should have authority to mutate requests or responses. Clearly define each Valve's responsibility, order, and scope to prevent two components from modifying the same header or applying conflicting policies.

## 10. Observing and Troubleshooting Pipelines

When a request fails to reach a Servlet, determine which level stopped it. The Pipeline structure allows isolating issues in order from Engine down to Wrapper.

| Symptom | Where to Check |
|---|---|
| Request rejected before entering application | Engine/Host Valves, proxy metadata, request blocking policies |
| Wrong Host or application selected | Host header, Mapper, virtual host config, and Context path |
| Access log missing or recording wrong client address | `AccessLogValve` placement, pattern, and `RemoteIpValve` config |
| Unexpected URI redirect or alteration | `RewriteValve`, Valve order, and reverse proxy |
| Request does not reach Filter/Servlet | Valve short-circuit, Basic Valve, mappings, and deployment state |
| Slow requests across multiple apps on the same Host | Engine/Host Valves, thread pool, and shared resources |
| Only one application experiences issues | Context/Wrapper Valves, Filters, Servlets, and app dependencies |
| Tomcat fails to start after adding a Valve | Class not found, initialization error, invalid attributes, or binary incompatibility |

A practical investigation workflow:

1. Record the specific request: timestamp, hostname, URI, method, client IP, and correlation ID if available.
2. Inspect access logs and Tomcat logs to confirm whether the request was received and which response status was returned.
3. Verify the request was mapped to the right Host, Context, and Servlet.
4. Inspect Valves on Engine, Host, Context, and Wrapper in exact declaration order.
5. Temporarily narrow observability scope using targeted logs/metrics; avoid enabling verbose logging across all production traffic.
6. If the request is slow, take thread dumps and compare layer timings against databases or dependent services.
7. After fixing configuration, test a successful request, a rejected request, and an error request to verify the intended processing order.

Do not conclude a Valve caused a bug solely because errors began after adding it. Verify the loaded class, declaration placement, invocation order, and logs before/after calling `next`. For custom Valves, timing metrics and short-circuit counters can confirm whether it actually participated in the request under investigation.

## 11. Principles for Designing Operable Pipelines

A well-designed Pipeline should have clear responsibilities and measurable overhead.

- Place a Valve at the smallest scope that satisfies the requirement; place at Engine only when genuinely needed across the entire Service.
- Keep Valves concise; avoid database queries or synchronous network calls on every request.
- Use metrics with bounded cardinality; avoid unbounded labels such as arbitrary URIs or user IDs.
- Never log sensitive data such as tokens, cookies, or credentials into access logs.
- Configure `RemoteIpValve` to trust only verified proxies and ensure proxies sanitize incoming forwarded headers.
- Test Valve ordering, short-circuit branches, status codes, and response headers.
- Monitor execution time and errors of custom Valves under realistic load.
- Consult documentation for your exact Tomcat version before using new attributes or Valves.

Pipelines and Valves provide a powerful extension mechanism at the Catalina layer. The Pipeline defines each Container's processing chain; Valves execute work at individual links; the Basic Valve forwards requests down to child Containers or to the Servlet. When combined at the right placement with logging and metrics, operators can observe requests across Engine, Host, Context, and Wrapper, and pinpoint exactly where a request was altered, rejected, or delayed.
