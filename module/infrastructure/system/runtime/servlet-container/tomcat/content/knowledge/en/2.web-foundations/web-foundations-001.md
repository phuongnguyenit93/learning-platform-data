# From Browser URL to Servlet Application

When a user enters an address into a browser and presses Enter, the browser must turn that address into a network request, send the request to the server, receive an HTTP response, and render the result. For a Java application running on Apache Tomcat, the request passes through multiple layers: network and TLS, the Tomcat Connector, Catalina's router, the web application, the filter chain, and finally the Servlet handling business logic.

Understanding this path helps answer common operational questions: Why does the browser report that it cannot connect even though the application is running? Why does a URL return 404 when the WAR is already deployed? Why does a request reach the right application but not the expected Servlet? Why can a slow request tie up a Tomcat thread? This article traces a request from the address in the browser bar to the Servlet's `doGet()` or `doPost()` method, and then back to the browser.

## 1. Parsing the URL before sending the request

A typical URL looks like this:

~~~text
https://app.example.com:8443/shop/orders/42?expand=items#details
~~~

The components have different meanings:

| Component | Example | Role |
|---|---|---|
| Scheme | https | Selects the protocol and how the secure connection is established |
| Host | app.example.com | Server name to resolve via DNS |
| Port | 8443 | Service port; HTTPS typically uses 443, HTTP typically uses 80 |
| Path | /shop/orders/42 | Resource or endpoint path |
| Query | expand=items | Additional data in the URL, starting after the `?` |
| Fragment | details | Browser-side position or state, starting after the `#` |

The fragment is not sent in the HTTP request. The browser may use `#details` to scroll to an element or let a JavaScript application manage state, but Tomcat and the Servlet do not receive this fragment. The path and query are the parts directly involved in server-side request routing.

A URL is also not synonymous with a file path on the server. For example, `/shop/orders/42` does not mean Tomcat must look for a file `orders/42` in the deployment directory. That path may be mapped to a Servlet, a filter, a static resource, or an endpoint registered by a framework.

## 2. From browser to network connection

Before sending an HTTP request, the browser needs to locate the server and establish an appropriate connection.

1. **DNS resolution:** The browser or operating system looks up the IP address corresponding to `app.example.com`. The result may come from cache, the operating system's DNS resolver, or a DNS server.
2. **Connection establishment:** With HTTP/1.1 or HTTP/2 running over TCP, the client performs a TCP handshake to the target IP and port. Some systems have a reverse proxy or load balancer sitting between the browser and Tomcat.
3. **TLS establishment when using HTTPS:** The client and server negotiate the TLS version and cipher suite, verify the certificate, and generate session keys. ALPN may be used to negotiate HTTP/2 or HTTP/1.1.
4. **Sending the HTTP request:** Once a suitable transport channel is established, the browser sends the method, path, headers, and possibly a body.

In production environments, the TLS connection typically terminates in one of two places: at Tomcat or at the reverse proxy/load balancer. If the proxy decrypts HTTPS and then forwards internal HTTP to Tomcat, Tomcat sees that internal connection. When the application needs to recognize that the original scheme was HTTPS, administrators must configure a trusted proxy information forwarding mechanism, such as `RemoteIpValve` and headers controlled by the proxy. You should not trust arbitrary `X-Forwarded-*` headers from Internet clients.

### HTTP/1.1 and HTTP/2 represent requests differently

With HTTP/1.1, a request typically has a request line, headers, and a body:

~~~http
GET /shop/orders/42?expand=items HTTP/1.1
Host: app.example.com:8443
Accept: application/json
Cookie: JSESSIONID=abc123

~~~

HTTP/2 does not send a text-based request line as shown above. Instead, the equivalent information is represented by pseudo-headers such as `:method`, `:scheme`, `:authority`, and `:path`. HTTP/2 also allows multiple concurrent streams over a single connection. Therefore, you should not assume that every request always corresponds to its own dedicated TCP connection.

When there is a reverse proxy, the request Tomcat receives may differ from the request the browser sent: the proxy may terminate TLS, modify headers, add original client information, compress data, or forward the request to a different backend. When investigating issues, you need to identify clearly whether you are observing the request at the browser, the proxy, or Tomcat.

## 3. Tomcat receives the request via a Connector

Tomcat is a servlet container. It provides the Servlet execution environment, manages web applications, maps URLs, manages component lifecycles, and handles HTTP communication. Tomcat does not inherently understand the business meaning of `/orders/42`; its job is to route the request to the right component in the application.

In Tomcat, the **Connector** is the entry point for external connections. A simple configuration in `conf/server.xml` may declare an HTTP Connector like this:

~~~xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    redirectPort="8443" />
~~~

This is an illustrative example of an HTTP/1.1 configuration using NIO; actual values must be based on the Tomcat version, infrastructure, and operational requirements. Do not copy a sample configuration directly into production without evaluating connection limits, timeouts, TLS, proxies, and expected load.

A Connector consists of cooperating components:

- **ProtocolHandler** coordinates the processing of a protocol, such as HTTP/1.1.
- **Endpoint** manages sockets and the I/O mechanism. With NIO, Tomcat may use an acceptor to accept connections, a poller to monitor I/O events, and worker threads to process work.
- **Processor** parses protocol data and constructs request/response information at the HTTP layer.
- **Coyote Adapter** connects the Coyote protocol layer to the Catalina container layer.

Internal names and implementation details may vary by version or Connector type. Operationally, what matters is that the Connector manages accepting connections and passing HTTP data into the container. With NIO, you should not imagine that Tomcat must dedicate one worker thread for the entire lifetime of each socket; I/O monitoring and request processing are coordinated across components.

The Connector also enforces limits and timeouts that affect requests, such as header size, header count, read wait timeouts, and body size at the relevant layers. When a request is rejected before reaching the application, check the Connector logs and limit configurations rather than looking only for bugs in Servlet code.

## 4. Catalina routes through Server, Service, Engine, Host, Context, and Wrapper

After the protocol layer parses the request, Tomcat hands the request to Catalina to determine the target web application and Servlet. The container hierarchy is typically described as follows:

~~~text
Server
└── Service
    ├── Connector(s)
    └── Engine
        └── Host
            └── Context (a web application)
                └── Wrapper (a Servlet)
~~~

Role of each layer:

| Component | Responsibility |
|---|---|
| Server | Top-level Tomcat object managing Services |
| Service | Connects an Engine to one or more Connectors |
| Connector | Receives and processes connection protocols |
| Engine | Receives requests from Connectors and selects the virtual host |
| Host | Represents a virtual host, typically associated with a hostname |
| Context | Represents a deployed web application |
| Wrapper | Represents a specific Servlet within a Context |

### Step 1: Select the virtual host

Tomcat uses the request's host information to select the matching Host within the Engine. An Engine can contain multiple Hosts, allowing a single Tomcat instance to serve multiple hostnames. In HTTP/1.1, the hostname is usually in the `Host` header; in HTTP/2, the equivalent information is in `:authority`.

If the hostname does not match the configuration, the request may go to the default Host or be handled according to the Engine's configuration. Therefore, a successfully deployed application may still be inaccessible as expected if DNS, the `Host` header, or the virtual host configuration is incorrect.

### Step 2: Select the web application (Context)

Each web application is managed by Tomcat as a Context. A Context is typically identified by a context path:

- The `ROOT` application usually has an empty context path, so URLs start directly with `/`.
- An application deployed with context path `/shop` receives URLs starting with `/shop`.
- The WAR name usually participates in determining the context path when using default deployment rules, though it can be changed via Context configuration or other deployment methods.

Suppose an application has context path `/shop`; the request URI `/shop/orders/42` belongs to that application's Context. The `/shop` portion is used to select the application; it is not part of the servlet mapping inside the application.

### Step 3: Select the Servlet (Wrapper)

After selecting the Context, Tomcat matches the remaining path against the servlet mappings registered in the application. Common mapping types include:

| Mapping type | Example | Matching requests |
|---|---|---|
| Exact mapping | /health | Only the path `/health` |
| Path mapping | /orders/* | `/orders`, `/orders/42`, `/orders/42/items` |
| Extension mapping | *.jsp | Paths with the `.jsp` extension |
| Default mapping | / | Requests that do not match another specific mapping |

Selection rules prioritize more specific mappings: exact mapping is evaluated first, followed by longest-matching path mapping, then extension mapping, and finally default mapping. This is why `/orders/*` can receive `/orders/42`, while an exact mapping `/health` only receives `/health`.

Example of registering a Servlet using an annotation:

~~~java
import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

@WebServlet("/orders/*")
public class OrderServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        String orderPath = request.getPathInfo();
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().println("Order path: " + orderPath);
    }
}
~~~

The example uses the `jakarta.servlet` namespace, suitable for Tomcat versions that support Jakarta Servlet. Tomcat 9 and older versions use the `javax.servlet` namespace; source code and libraries must align with the container version, and you cannot mix the two namespaces merely by changing configuration.

## 5. Distinguishing contextPath, servletPath, pathInfo, and requestURI

This is a group of properties that often causes confusion when debugging routing. For the request:

~~~text
GET /shop/orders/42?expand=items
~~~

with an application whose context path is `/shop` and a Servlet mapped to `/orders/*`, the values are typically:

| API | Value | Explanation |
|---|---|---|
| getRequestURI() | /shop/orders/42 | Request URI on the server, excluding the query string |
| getContextPath() | /shop | Path portion identifying the web application |
| getServletPath() | /orders | Path portion that matched the servlet mapping |
| getPathInfo() | /42 | Remaining portion after the path mapping |
| getQueryString() | expand=items | Raw query string |
| getMethod() | GET | HTTP method |

The exact values of `servletPath` and `pathInfo` depend on the mapping type. With exact mapping or extension mapping, `pathInfo` is typically `null`. When debugging, log each value separately instead of slicing URL strings manually with `substring()`.

## 6. In-application components that run before the Servlet

A request that has reached the right Context and resolved its target Servlet may still pass through other components before the Servlet is invoked.

### Container Pipeline and Valve

Tomcat has pipelines at container levels such as Engine, Host, Context, and Wrapper. Valves participate in request processing within the pipeline. Some Valves handle access logging, authentication, access control, or request information adjustment. Valves are a Tomcat-specific mechanism, distinct from Filters in the Servlet API.

### Filter Chain

Application Filters can inspect or transform the request/response before and after the Servlet. Applications commonly use filters for:

- application-level authentication and authorization;
- logging correlation IDs, processing time, or request details;
- checking encoding, CORS, or security headers;
- compressing, rate-limiting, or normalizing data;
- redirecting or blocking invalid requests.

A filter typically calls `chain.doFilter(request, response)` to pass control to the next filter or the Servlet. If the filter does not call this method, the request may terminate right at that filter.

~~~java
public class RequestLogFilter implements jakarta.servlet.Filter {
    @Override
    public void doFilter(
            jakarta.servlet.ServletRequest request,
            jakarta.servlet.ServletResponse response,
            jakarta.servlet.FilterChain chain)
            throws java.io.IOException, jakarta.servlet.ServletException {
        long started = System.nanoTime();
        try {
            chain.doFilter(request, response);
        } finally {
            long elapsedMs = (System.nanoTime() - started) / 1_000_000;
            System.out.println("Request processing time: " + elapsedMs + " ms");
        }
    }
}
~~~

Filters can be mapped by URL pattern or servlet name and by dispatcher types such as `REQUEST`, `FORWARD`, `INCLUDE`, `ERROR`, or `ASYNC`. Filter ordering must be configured intentionally, especially when authentication, logging, and error-handling filters depend on one another.

## 7. The Servlet receives the request and executes according to its lifecycle

The servlet container manages the creation, initialization, invocation, and destruction of Servlets. A typical Servlet has the following lifecycle:

1. **Class loading and instantiation:** The container loads the class and creates a Servlet object on demand or at startup if `load-on-startup` is configured.
2. **Initialization:** The container calls `init()` once for that instance, passing `ServletConfig` so the Servlet can read initialization parameters.
3. **Serving requests:** For each matching request, the container calls `service()`. `HttpServlet` dispatches based on HTTP method to `doGet()`, `doPost()`, `doPut()`, `doDelete()`, and corresponding methods.
4. **Destruction:** When the application is stopped, reloaded, or undeployed, the container calls `destroy()` so the Servlet can release resources.

A single Servlet instance can typically be called concurrently by multiple request threads. Therefore, you should not store per-request data in shared mutable fields of the Servlet.

~~~java
public class CounterServlet extends jakarta.servlet.http.HttpServlet {
    // Wrong in concurrent applications: every request modifies this variable.
    private int requestCount = 0;

    @Override
    protected void doGet(
            jakarta.servlet.http.HttpServletRequest request,
            jakarta.servlet.http.HttpServletResponse response)
            throws java.io.IOException {
        requestCount++;
        response.getWriter().println(requestCount);
    }
}
~~~

The example above illustrates shared state susceptible to race conditions; incrementing the variable is unsafe when accessed by multiple threads. If a shared counter is needed, appropriate synchronization must be used or the state must be moved to a dedicated component. Data belonging only to a single request should be placed in local variables, request attributes, or objects with an appropriate lifecycle.

### Reading request data

`HttpServletRequest` provides method, URI, headers, cookies, parameters, body, client address, and session information. It is important to distinguish:

- Query parameters come from the URL's query string.
- Form parameters can come from the form body in an encoding format supported by the Servlet container.
- JSON or custom payloads are typically read from `getInputStream()` or `getReader()`.

Do not read the body indiscriminately in multiple places. `getReader()` and `getInputStream()` are mutually exclusive ways of reading the body in the Servlet API; calling `getParameter()` may also cause the container to parse the form body. If both a filter and a Servlet need to read the body, design a wrapper capable of caching the body or agree on a single component responsible for reading it.

### Creating the response

The Servlet writes the status, headers, and body via `HttpServletResponse`. Status and headers should be set before the body is committed:

~~~java
response.setStatus(HttpServletResponse.SC_OK);
response.setContentType("application/json");
response.setCharacterEncoding("UTF-8");
response.getWriter().write("{\"id\":42,\"status\":\"ready\"}");
~~~

In real applications, use a JSON library instead of concatenating strings manually. Choose the `Content-Type` appropriate for the returned format and set the encoding consistently. Once the response is committed, changing the status or headers may no longer take effect.

## 8. Sessions and cookies in the request flow

HTTP is inherently stateless between requests. When an application needs to recognize multiple requests belonging to the same user session, the Servlet API provides `HttpSession`.

When an application creates or accesses a session, Tomcat typically uses the `JSESSIONID` cookie to send the session identifier back to the browser. The browser sends that cookie on subsequent requests within the cookie's effective scope. For example:

~~~http
Set-Cookie: JSESSIONID=abc123; Path=/shop; HttpOnly; Secure
~~~

A subsequent request may contain:

~~~http
Cookie: JSESSIONID=abc123
~~~

A session is not necessarily created for every request. `request.getSession()` creates a session if one does not exist; `request.getSession(false)` only retrieves the current session and returns `null` if none exists. Consider session lifetime, data stored in the session, `Secure`, `HttpOnly`, and `SameSite` cookie attributes, and behavior when users disable cookies. Do not put session IDs or authentication credentials in URLs, as URLs can appear in browser history, logs, and referrer headers.

## 9. The response returns to the browser

After the Servlet and filters finish, the response travels back through Tomcat's pipeline, through the Connector's protocol layer, and is written to the network connection. If there is a reverse proxy, the proxy forwards the response back to the client.

An HTTP response typically consists of a status code, headers, and a body. For example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 24

{"id":42,"status":"ready"}
~~~

Tomcat can manage keep-alive to reuse connections, handle chunked transfer encoding with HTTP/1.1 when appropriate, or transmit data via HTTP/2 framing. With HTTPS, data is encrypted via TLS on the corresponding hop. The browser relies on the status, headers, and body to render the page, update a JavaScript application, load subsequent resources, or display an error.

A response can be generated by a Servlet, a filter, an error page configured in the application, or the container when a request cannot be processed. Therefore, the status code is an important signal but not enough on its own to pinpoint which layer caused an error; combine access logs, application logs, proxy logs, and request details.

## 10. Tracing the entire path with an example

Suppose:

- Hostname: `app.example.com`
- Tomcat receives HTTP on port 8080 behind an HTTPS reverse proxy
- Application context path: `/shop`
- Servlet mapped to `/orders/*`
- Browser sends `GET /shop/orders/42?expand=items`

The processing flow can be summarized as follows:

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant P as Reverse Proxy
    participant C as Tomcat Connector
    participant E as Catalina Engine/Host
    participant A as Web Application
    participant S as OrderServlet

    B->>B: Resolve DNS and establish HTTPS
    B->>P: GET /shop/orders/42?expand=items
    P->>C: Forward HTTP request
    C->>C: Parse protocol and create request
    C->>E: Pass request into Catalina
    E->>E: Select Host and Context /shop
    E->>A: Apply pipeline and filter mapping
    A->>S: Match /orders/* and invoke service()/doGet()
    S-->>A: Generate status, headers, and body
    A-->>E: Complete filter chain
    E-->>C: Return response
    C-->>P: Write response over internal connection
    P-->>B: Return HTTPS response
    B->>B: Read response and update UI
~~~

Inside `OrderServlet`, the following values can be observed:

~~~java
String uri = request.getRequestURI();       // /shop/orders/42
String context = request.getContextPath();  // /shop
String servlet = request.getServletPath();  // /orders
String path = request.getPathInfo();        // /42
String query = request.getQueryString();    // expand=items
~~~

From there, the Servlet can extract the order identifier `42` from `pathInfo` and read the `expand` option from the query parameter. In real applications, format and access permissions must be validated before querying data; the fact that a URL mapped to the right Servlet does not mean the user is authorized to view that resource.

## 11. Isolating errors stage by stage

When a URL does not work, determine which layer the request stopped at. Common symptoms include:

| Symptom | Where to check first |
|---|---|
| Cannot resolve hostname | DNS, domain configuration, DNS cache |
| Connection refused or timeout | IP/port, firewall, proxy, Connector, Tomcat process status |
| Certificate or TLS handshake error | Certificate, hostname, trust chain, TLS and proxy configuration |
| 400 Bad Request | Invalid request, header or body exceeding limits, proxy/Connector |
| 401 or 403 | Authentication mechanism, authorization, security constraint, filter, or Valve |
| 404 Not Found | Host, context path, deployment status, servlet mapping, or resource |
| 405 Method Not Allowed | Target Servlet does not support the HTTP method sent |
| 413 Payload Too Large | Body size limit at proxy, Connector, or application |
| 500 Internal Server Error | Exception in filter, Servlet, or business logic layer |
| 502 or 503 from proxy | Tomcat backend unavailable, health check, timeout, or overload |

A practical inspection sequence:

1. Use `curl -v` to observe DNS/connection, TLS, request, and response from the client side. When needed, test the internal endpoint of the proxy or Tomcat directly in an authorized environment.
2. Confirm the request reaches the right proxy, backend IP/port, and Connector.
3. Check the access log to see whether Tomcat received the request, what status was returned, and the processing time.
4. Confirm the hostname selects the right Host, the context path selects the right Context, and the servlet mapping matches the path.
5. Check filters, security constraints, and application logs to find where the request was blocked or threw an exception.
6. If the request reaches the Servlet but is slow, examine processing time, thread pool, database connections, external service calls, and synchronous I/O operations.

Example request check:

~~~bash
curl -v "https://app.example.com/shop/orders/42?expand=items"
~~~

When you need to test hostname-based routing specifically against a known IP, you can use curl's `--resolve` option in a test environment:

~~~bash
curl -v --resolve app.example.com:443:203.0.113.10 \
  "https://app.example.com/shop/orders/42?expand=items"
~~~

This keeps the hostname in the URL so that TLS SNI and the `Host` header still reflect the domain under test, while forcing the connection to the specified IP. Replace the example address with an IP in an environment you are authorized to test.

## 12. Key principles for deployment and operations

- **Separate the layers:** DNS, TLS, proxy, Connector, Catalina, Context, mapping, and Servlet code are distinct checkpoints. Pinpointing the right layer shortens troubleshooting time.
- **Do not treat a URL path as a file path:** Servlet mappings can route URLs to Java code; static resources are served through the application's resource mechanism.
- **Manage context paths explicitly:** Changing a WAR filename or Context configuration can change public URLs. Reverse proxies and applications must agree on paths.
- **Design thread-safe Servlets:** Avoid storing request state in shared fields; manage resources and timeouts intentionally.
- **Trust proxies in a controlled way:** Accept forwarded headers only from trusted proxies and configure Tomcat to recognize the original scheme/client properly.
- **Maintain end-to-end observability:** Use a request ID or correlation ID across proxy, access log, and application logs; avoid logging tokens, passwords, session IDs, or sensitive personal data.
- **Align API versions:** Use `javax.servlet` or `jakarta.servlet` matching the Tomcat version and application dependencies.
- **Control limits and timeouts:** Configure request sizes, timeouts, thread pools, and resource limits according to actual load; do not arbitrarily raise limits to mask errors.

## Conclusion

A request from a browser to a Servlet is a continuous processing pipeline. The browser resolves the hostname, establishes a connection, and sends HTTP; the Tomcat Connector receives the data and passes it through Coyote into Catalina; Engine and Host select the virtual host, Context selects the web application, and Wrapper together with servlet mapping selects the Servlet; Valves and filters perform intermediate steps; the Servlet processes the request and generates the response. The response travels back through those layers to reach the browser.

By understanding each boundary clearly, developers can design accurate URLs and Servlet mappings, while operators can trace logs and configurations to determine whether a request stopped at DNS, TLS, proxy, Connector, Context routing, or application code.
