# How Filter Differs from Valve in Scope and Lifecycle

## 1. Learning Objectives

After this lesson, learners will be able to:

- Distinguish a Servlet Filter from a Tomcat Valve by position in the request-processing flow, scope of impact, and API used.
- Explain how a Filter chain and a Valve pipeline forward requests, as well as how each component can halt or wrap processing.
- Compare configuration, execution order, lifecycle, and deployment between Filter and Valve.
- Choose the right extension point for a specific requirement, such as checking permissions in an application, writing Host-wide access logs, or handling proxy metadata.
- Recognize common mistakes caused by choosing the wrong scope, sharing unsafe state, or leaving resources alive after application redeployment.

## 2. Two Extension Points at Two Different Layers

**Filter** is a component of the Servlet API. It resides inside a web application and intercepts requests/responses before or after the target Servlet. Filters suit web-application-level logic such as authorization checks, request normalization, adding headers, recording request IDs, or wrapping requests/responses.

**Valve** is an extension point specific to Apache Tomcat in the Catalina architecture. A Valve is attached to the Pipeline of a Container such as Engine, Host, Context, or Wrapper. It intercepts requests at the container layer before processing proceeds to the next component in the Catalina tree.

Both components can appear in the same request. They are not two ways of writing the same API:

- Filter belongs to the Servlet API, is declared by the application, and is invoked by the container according to mappings.
- Valve belongs to Tomcat's internal extension API and is configured into Catalina's Pipeline.

This distinction determines their scope, portability across servlet containers, configuration method, and lifecycle.

## 3. Position in the Request-Processing Flow

An HTTP request enters Tomcat through a Coyote Connector. Catalina then routes the request through the Container tree. Each Container level can have its own Pipeline containing Valves. Once the request reaches the matching Context and Wrapper, Tomcat constructs the Filter chain per the application's mappings and invokes the Servlet.

~~~mermaid
flowchart TD
    C[Client] --> CO[Coyote Connector]
    CO --> EP[Engine Pipeline: Engine Valves]
    EP --> HP[Host Pipeline: Host Valves]
    HP --> CP[Context Pipeline: Context Valves]
    CP --> WP[Wrapper Pipeline: Wrapper Valves]
    WP --> FC[Servlet Filter Chain]
    FC --> S[Target Servlet]
    S --> FC
    FC --> WP
    WP --> CP
    CP --> HP
    HP --> EP
    EP --> CO
    CO --> C
~~~

The diagram highlights the main layers for comparison. Pipelines can be simplified or extended depending on configuration and Container type. The Filter chain is created only after the request has been routed to the web application and its corresponding Servlet mapping.

### 3.1. Valves run inside the Catalina Pipeline

Tomcat organizes Catalina along the Server, Service, Engine, Host, Context, and Wrapper tree. Inside Containers that have Pipelines, Valves are linked into a chain. Each Valve receives Tomcat's Request and Response objects, performs its work, and normally calls the next Valve.

For example, a Valve attached to a Host can record requests for every web application on that Host. A Valve attached to a Context affects only that single web application. A Valve attached to an Engine has a broader scope, spanning the Hosts beneath that Engine.

The standard Valve at the end of a Pipeline, commonly called the basic Valve, continues dispatching the request down to the child Container or to the corresponding Servlet processing. Additional Valves run in Pipeline order before the basic Valve.

### 3.2. Filters run inside the Servlet Filter chain

Filters are selected based on the web application's mapping configuration. Mappings can target URL patterns or Servlet names and can be restricted by dispatcher type such as `REQUEST`, `FORWARD`, `INCLUDE`, `ERROR`, or `ASYNC`.

A Filter receives `ServletRequest`, `ServletResponse`, and `FilterChain`. It can:

- Read or modify request data before forwarding.
- Wrap request/response using `HttpServletRequestWrapper` or `HttpServletResponseWrapper`.
- Call `chain.doFilter` to pass control to the next Filter or target Servlet.
- Omit calling `chain.doFilter` to terminate the request early, e.g., returning 401 or 403.
- Perform post-processing work after downstream Filters/Servlet finish.

~~~mermaid
sequenceDiagram
    participant Client
    participant ValveA as Host / Context Valve
    participant ValveB as Wrapper Valve
    participant F1 as Authentication Filter
    participant F2 as Trace Filter
    participant Servlet
    Client->>ValveA: Request
    ValveA->>ValveB: invoke(next)
    ValveB->>F1: Filter chain
    F1->>F2: chain.doFilter()
    F2->>Servlet: chain.doFilter()
    Servlet-->>F2: Response
    F2-->>F1: Response
    F1-->>ValveB: Response
    ValveB-->>ValveA: Response
    ValveA-->>Client: Response
~~~

In practice, Valves can be placed at several different levels; the diagram simply illustrates the wrapping relationship between the Valve layer and the Filter chain. If a Valve does not invoke the next Valve or a Filter does not call `chain.doFilter`, the request stops advancing along the normal processing path.

## 4. Comparing Scope of Impact

Scope is the most important difference when deciding between Filter and Valve.

| Configuration Location | Typical Scope |
|---|---|
| Filter in a web application | Application requests matching URL/Servlet mappings and dispatcher types |
| Valve at Wrapper | Requests passing through the corresponding Wrapper/Servlet |
| Valve at Context | Requests belonging to one web application |
| Valve at Host | Requests belonging to applications on that virtual host |
| Valve at Engine | Requests passing through the Engine, typically spanning multiple Hosts |

A Filter declared in application A does not automatically apply to application B. To reuse a Filter across multiple applications, you must package it as a library and declare its configuration in each application, or create a suitable deployment mechanism.

Conversely, a Valve attached to Host or Engine can apply across multiple applications without modifying individual WARs. That is why Valves are often used for Tomcat-layer policies or capabilities. However, a broader scope also magnifies the blast radius of a Valve misconfiguration or deployment bug.

### 4.1. Example of choosing scope

Suppose one Tomcat runs two applications:

- `/shop` running on Host `shop.example.com`.
- `/admin` running on the same Host.

If you only want to check access permissions for administrative URLs in the admin app, a Filter inside the admin app is the natural choice. If you want to record access logs for every application on the Host, `AccessLogValve` at the Host level is a better fit. If you want to normalize client addresses from a trusted reverse proxy across multiple Hosts, consider `RemoteIpValve` at a level matching your deployment architecture.

## 5. Comparing API and Request/Response Data

| Criterion | Servlet Filter | Tomcat Valve |
|---|---|---|
| API | Servlet API, part of Jakarta Servlet or legacy Java EE | Tomcat-specific API, part of Catalina |
| Request/response types | `ServletRequest`/`ServletResponse`; commonly `HttpServletRequest`/`HttpServletResponse` | `org.apache.catalina.connector.Request` and `Response` |
| Forwarding mechanism | `FilterChain.doFilter(request, response)` | Next Valve via `getNext().invoke(request, response)` |
| Wrapping request/response | Standard Servlet wrappers available | Works directly with Tomcat request/response objects; does not use Servlet Filter wrappers as its primary mechanism |
| Mapping | URL pattern, Servlet name, and dispatcher type | Valve placement inside a Container's Pipeline |
| Portability | Portable across servlet containers conforming to the same Servlet API version | Coupled to Tomcat and its corresponding internal API version |
| Common purpose | Web-application-layer logic | Container/server-layer logic |

Filters use standard Servlet API types, so code is generally easy to port to another servlet container as long as the application does not depend on Tomcat-specific APIs. Valves can access Catalina-specific capabilities, at the trade-off of coupling source code and binaries to Tomcat.

A Filter normally receives request/response abstractions from the Servlet API. A Valve operates on Tomcat's objects, enabling access to certain connector/container information and features not standardized by the Servlet API. When relying on such internal APIs, verify compatibility across Tomcat upgrades.

## 6. Configuration and Execution Order

### 6.1. Declaring a Filter

Filters can be declared via annotations, the `web.xml` deployment descriptor, or programmatic registration via `ServletContext`. Example using annotations:

~~~java
import jakarta.servlet.DispatcherType;
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.FilterConfig;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.annotation.WebFilter;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.UUID;

@WebFilter(
    urlPatterns = "/*",
    dispatcherTypes = DispatcherType.REQUEST
)
public class RequestIdFilter implements Filter {

    @Override
    public void init(FilterConfig config) throws ServletException {
        // Read configuration or prepare application-scoped resources.
    }

    @Override
    public void doFilter(
            ServletRequest request,
            ServletResponse response,
            FilterChain chain
    ) throws IOException, ServletException {
        String requestId = UUID.randomUUID().toString();
        request.setAttribute("requestId", requestId);

        if (response instanceof HttpServletResponse) {
            ((HttpServletResponse) response)
                    .setHeader("X-Request-Id", requestId);
        }

        chain.doFilter(request, response);
    }

    @Override
    public void destroy() {
        // Release resources owned by the Filter.
    }
}
~~~

This example generates a new request ID for each `REQUEST`-type dispatch. In production systems, if the same ID must be preserved across multiple services, the application must define how to accept and validate IDs sent by upstream services; never trust an arbitrary client-supplied header without validation rules.

When declaring Filters in `web.xml`, the order of declarations and mappings affects the order in which Filters apply. Filters can be mapped by URL pattern, Servlet name, and dispatcher type. With dynamic registration, the application can also specify mappings and registration order per Servlet API rules.

### 6.2. Declaring a Valve

Valves are declared in Tomcat configuration on the Container owning the Pipeline. For example, `AccessLogValve` can be placed inside a Host to write access logs for applications on that Host:

~~~xml
<Host
    name="shop.example.com"
    appBase="webapps"
    unpackWARs="true"
    autoDeploy="true">

    <Valve
        className="org.apache.catalina.valves.AccessLogValve"
        directory="logs"
        prefix="shop_access"
        suffix=".txt"
        pattern="common" />
</Host>
~~~

This snippet illustrates placement inside `server.xml`; when applying, place the Valve in the right declared Host and verify attributes against your running Tomcat version. Other Valves can be configured at Engine, Host, or Context depending on the desired functionality and scope.

For a custom Valve, the implementation class typically extends `ValveBase` and implements `invoke`. The class must reside where Tomcat's classloader can load it during configuration startup, and must match the API of the target Tomcat version.

~~~java
import jakarta.servlet.ServletException;
import java.io.IOException;
import org.apache.catalina.connector.Request;
import org.apache.catalina.connector.Response;
import org.apache.catalina.valves.ValveBase;

public class RequestTimingValve extends ValveBase {

    @Override
    public void invoke(Request request, Response response)
            throws IOException, ServletException {
        long startedAt = System.nanoTime();
        try {
            getNext().invoke(request, response);
        } finally {
            long elapsedNanos = System.nanoTime() - startedAt;
            getContainer().getLogger().info(
                "Request processing time (ns): " + elapsedNanos
            );
        }
    }
}
~~~

This snippet illustrates how a Valve wraps the next call. In a real implementation, finalize the log format, handle the case where there is no next Valve if the Pipeline structure allows it, avoid logging sensitive data, and ensure logging does not create a performance bottleneck.

### 6.3. Order and halting requests

For Filters, execution order is governed by mappings and Servlet container rules. The first Filter can call the next Filter via `chain.doFilter`. When that call returns, the Filter can perform post-processing before the response completes.

For Valves, order is governed by the Container's Pipeline. A Valve invokes the next Valve via `invoke`. It can perform work before the next call and, in a `finally` block, perform work after the request has traversed the rest of the Pipeline.

Both can halt processing:

- A Filter can omit calling `chain.doFilter`, set a status code, and write a response.
- A Valve can omit calling the next Valve, set response status, or handle errors per container policy.

Halting a request must be intentional. If a Filter or Valve forgets to forward the request on the normal path, the application may return an empty response or an unexpected status.

## 7. Lifecycle and Resource Management

Both Filters and Valves are reused across many requests. They are not instantiated per request. Because multiple threads can invoke the same instance concurrently, mutable state stored in fields must be protected or designed to be thread-safe.

### 7.1. Filter lifecycle

A Filter's lifecycle is tied to the web application:

1. Tomcat reads Filter configuration and creates an instance at application startup or when the Filter is needed per configuration.
2. The container invokes `init(FilterConfig)` once on the instance to pass configuration and the associated `ServletContext`.
3. The container invokes `doFilter` for requests/dispatches matching the mapping.
4. When the web application stops or reloads, the container calls `destroy` so the Filter releases resources.

A Filter can read init parameters, access `ServletContext`, and use Servlet API abstractions. When an application redeploys, the old Filter instance is destroyed and a new instance is created from the new configuration.

If a Filter creates background threads, timers, connections, or registers global listeners, it must stop or cancel those resources in `destroy`. Otherwise, resources can retain the old classloader and cause memory leaks across repeated redeploys.

### 7.2. Valve lifecycle

A Valve's lifecycle is tied to the Catalina Container and Pipeline where it is installed. Valves are typically created by Tomcat from configuration during Container tree initialization; a Valve's lifecycle is managed alongside starting, stopping, or destroying the corresponding Container/Pipeline.

`ValveBase` participates in Tomcat's lifecycle and exposes internal hooks for init, start, stop, and destroy. Custom Valve classes generally focus on implementing `invoke`; if long-lived resources must be allocated, use proper lifecycle hooks and release them when the Valve stops or is destroyed.

Configuration scope determines the actual lifespan:

- Valves on Engine or Host typically live as long as that Container tier, continuing to exist while a child web application redeploys.
- Valves on Context are tied to the lifecycle of that application Context.
- Valves on Wrapper are tied to the Container managing the corresponding Servlet.

Therefore, do not assume every WAR redeploy recreates Engine or Host Valves. Conversely, a Valve placed on Context can be stopped and recreated when the Context reloads.

### 7.3. Lifecycle comparison

| Aspect | Filter | Valve |
|---|---|---|
| Owner | Web application | Catalina Container/Pipeline |
| Initialization | Container instantiates and calls `init(FilterConfig)` | Tomcat instantiates from config and manages Valve lifecycle |
| Request handling | `doFilter` by mapping and dispatcher type | `invoke` when request traverses the Pipeline containing the Valve |
| Termination | `destroy` when application stops/reloads | Lifecycle stop/destroy with Container/Pipeline |
| Runtime context | Servlet mapping, init parameters, `ServletContext` | Valve attributes and Container configuration |
| Redeploy scope | Tied to the web application containing the Filter | Depends on the Container level hosting the Valve |

For both, resource cleanup must match resource ownership. Never retain request, response, or user data in instance fields after a request completes.

## 8. When to Use Filter vs. Valve?

| Requirement | Usually Suitable Choice | Reason |
|---|---|---|
| Checking permissions based on app user, role, or session | Filter | Has `ServletContext`, `HttpServletRequest`, and URL mapping |
| Adding headers or request IDs for one application | Filter | Application-level logic using standard APIs |
| Wrapping request to read body or normalize data for Servlet | Filter | Servlet wrappers are designed for this purpose |
| Writing shared access logs for multiple apps on a Host | `AccessLogValve` | Placed on Host for centralized application |
| Normalizing IP/scheme info from a trusted reverse proxy | `RemoteIpValve` | Processes request metadata at Tomcat layer before the app reads it |
| Applying a container policy across multiple web apps | Valve at appropriate level | Scope can be Context, Host, or Engine |
| Code must run across multiple servlet containers | Filter | API belongs to the Servlet specification |
| Needs access to Catalina-specific APIs | Valve | Valves integrate directly into the Tomcat Pipeline |

Practical selection rules:

1. If the requirement ties to business logic, users, sessions, or URLs of one application, start with a Filter.
2. If the requirement belongs to Tomcat operations and must apply before entering the app or across multiple apps, consider a Valve.
3. If deploying across different servlet containers, prefer Filters and the standard Servlet API.
4. If writing a custom Valve, accept Tomcat version coupling and test on upgrades.
5. Place the extension point at the narrowest scope that satisfies requirements to limit blast radius on failure.

Filters and Valves can complement one another. For instance, `RemoteIpValve` normalizes client addresses at the Tomcat layer; an application Filter then uses the container-processed request info to record traces or enforce business rules.

## 9. Common Design Mistakes

### 9.1. Using a Valve for single-application business logic

A Valve placed on Engine or Host can affect multiple applications. If logic depends on roles, sessions, or business settings specific to one WAR, placing it in a global Valve increases coupling between server config and the application. A Filter is usually better because it provides the Servlet API and explicit mappings.

### 9.2. Using a Filter to alter connector behavior

A Filter is only invoked after a request has entered a web application. It is not an appropriate extension point for changing how Connectors accept connections, normalizing proxy info at the server layer, or configuring listeners/ports. Those belong to Tomcat configuration or suitable Valves.

### 9.3. Placing a Valve at too broad a scope

A broken Valve on Engine can disrupt requests across multiple Hosts and applications. Before deploying, pinpoint the exact Container owning the Pipeline, test in staging, and prepare a configuration rollback.

### 9.4. Unsafe concurrency handling

A single Filter or Valve instance can serve many concurrent requests. Never store request ID, current user, start time, or request objects in shared fields. Use local variables, request attributes, or proper synchronization structures.

### 9.5. Forgetting to release resources

Background threads, executors, timers, file handles, or connections created by a Filter/Valve must be closed according to that component's own lifecycle. If owned by the app, release in Filter `destroy` or app stop. If owned by a Valve, release when the Valve stops/destroys per Container lifecycle.

### 9.6. Trusting forwarded headers from any client

`RemoteIpValve` and forwarded-header handlers are only safe when Tomcat accurately identifies trusted proxies. If arbitrary clients can send `X-Forwarded-For` or `X-Forwarded-Proto` and Tomcat trusts them, logs, redirects, absolute URLs, or IP-based access controls can be spoofed.

## 10. Example Combined Processing Flow

Suppose Tomcat runs two applications on the same Host. The Host has an `AccessLogValve`; the shop application's Context has a timing Valve; the shop app registers `RequestIdFilter` and `AuthenticationFilter`.

~~~mermaid
flowchart TD
    R[HTTP request] --> H[Host AccessLogValve]
    H --> C[Shop Context Pipeline]
    C --> V[Context Timing Valve]
    V --> W[Wrapper Pipeline]
    W --> F1[RequestIdFilter]
    F1 --> F2[AuthenticationFilter]
    F2 --> S[Shop Servlet]
    S --> F2
    F2 --> F1
    F1 --> W
    W --> V
    V --> C
    C --> H
    H --> O[HTTP response]
~~~

In this flow:

1. `AccessLogValve` records requests at the Host scope, so it can also log requests for the other app on that Host.
2. The Context Timing Valve measures only requests traversing the shop Context.
3. `RequestIdFilter` generates or establishes the request ID at the application scope.
4. `AuthenticationFilter` verifies the login session or access permissions per shop policy.
5. The Servlet executes business logic and produces the response.
6. Filters and Valves perform post-processing after downstream calls complete.

If `AuthenticationFilter` rejects a request and skips `chain.doFilter`, the Servlet is not called. However, Valves wrapping the Context still execute their post-processing, and `AccessLogValve` still logs the result if the request passed through its position.

## 11. Safe Deployment Workflow

Before deploying a Filter or Valve, define requirements, scope, and resource ownership.

- Explicitly document which requests must pass through the extension point and which should not.
- Choose Filter for application-layer logic; choose Valve for Tomcat-layer logic.
- Place the Filter mapping or Valve on the exact URL, Servlet, dispatcher type, or Container.
- Define execution order and behavior when the component rejects or errors.
- Verify thread-safety because one instance can serve many concurrent requests.
- Verify logging never writes tokens, cookies, session IDs, or sensitive data.
- Close resources inside the appropriate lifecycle hook.
- Test normal requests, error requests, forward/include/error dispatches, and async if used by the app.
- For custom Valves, verify classloader placement and API compatibility with the target Tomcat version.
- Deploy to a staging environment, monitor logs/metrics, and prepare a rollback plan.

## 12. Conclusion

Both Filter and Valve can inspect, modify, or block a request before it reaches a Servlet, and perform post-processing when the response returns. The core difference lies in the architectural layer they inhabit: Filter is the standard Servlet extension point inside a web application; Valve is Tomcat's proprietary extension point in Catalina's Pipeline.

Filters suit application logic requiring the Servlet API, URL mappings, sessions, and portability across servlet containers. Valves suit Tomcat-layer functionality needing scope from a single Context up to Host or Engine, or requiring Catalina-specific capabilities. Choosing the right scope and tying resource allocation/cleanup to the right lifecycle makes systems easier to operate, test, and upgrade.
