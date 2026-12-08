# Servlet container, HTTP server, and application server

In a Java web system, the terms **HTTP server**, **servlet container**, and **application server** often appear together. They may participate in handling the same request, yet they carry different layers of responsibility. Understanding these boundaries properly helps you choose a deployment architecture, configure Tomcat, and troubleshoot issues without confusing the network layer, the web application runtime, and the enterprise service platform.

Apache Tomcat can accept HTTP connections, serve static resources, and run Servlet-based applications. As a result, Tomcat has several capabilities commonly seen in an HTTP server while serving as a servlet container. However, Tomcat is not a full Jakarta EE application server. To determine which component fits, you need to look at the protocols it handles, the APIs it provides, and the services the application requires.

## 1. Distinguishing by responsibility

The three concepts can be understood through three questions:

- **HTTP server:** Which component receives and handles HTTP communication between the client and the system?
- **Servlet container:** Which component provides the execution environment and manages the lifecycle of components conforming to Jakarta Servlet?
- **Application server:** Which component provides a runtime platform along with many application-level services, typically including both a servlet container and enterprise services?

| Aspect | HTTP server | Servlet container | Application server |
|---|---|---|---|
| Primary responsibility | HTTP communication, routing, and request distribution | Running web applications according to the Servlet API | Providing a runtime and foundational platform services for applications |
| Typical input | HTTP/HTTPS connections | Requests mapped to a web application | Requests and service invocations inside the application |
| Typical capabilities | TLS, static files, reverse proxy, caching, request limits | Servlet, Filter, Listener, session, dispatching | Servlet plus transactions, messaging, dependency injection, persistence, and other platform-dependent services |
| Examples | Nginx, Apache HTTP Server, Caddy | Apache Tomcat, Eclipse Jetty | WildFly, Payara, GlassFish, Open Liberty |
| Relationship to Tomcat | Tomcat has an HTTP Connector and can serve HTTP | This is Tomcat's core role | Tomcat does not provide the full Jakarta EE platform |

This is a role-based classification, not three completely separate product categories. A single product can fulfill multiple roles. For instance, Tomcat both has an HTTP Connector and executes Servlets; a full application server typically also includes an HTTP listener and a servlet container.

## 2. HTTP server: the HTTP communication layer

An HTTP server is the component sitting on the client-facing side. It accepts connections, reads HTTP requests, enforces communication policies, and returns responses. When running over HTTPS, this component may also perform or participate in the TLS handshake and manage certificates.

Common responsibilities include:

1. **Connection acceptance:** listening on an IP address and port, managing TCP connections, keep-alive, and supported HTTP versions.
2. **Protocol handling:** parsing the request line, headers, and body, and formatting valid responses.
3. **Serving static content:** returning HTML, CSS, JavaScript, images, fonts, and downloadable files.
4. **Request routing:** selecting an upstream or target application based on host, path, headers, or configuration rules.
5. **Reverse proxy and load balancing:** forwarding requests to one or more backends, checking backend health, and distributing traffic.
6. **Edge policies:** enforcing body size limits, timeouts, rate limits, compression, caching, and various HTTP-layer protections.

Nginx, Apache HTTP Server, and Caddy are commonly placed at this layer. For example, Nginx can accept HTTPS from browsers, serve CSS and image files directly, and then forward dynamic requests to Tomcat.

An HTTP server does not automatically become a Java Servlet runtime. An HTTP server can forward requests to a Java application via an HTTP reverse proxy or a supported backend connection protocol. Executing Servlets remains the responsibility of the servlet container.

### Example: an HTTP server in front of Tomcat

Suppose a website uses the domain **app.example.com**. Nginx listens on public port 443, terminates TLS, and forwards dynamic requests to Tomcat on an internal network:

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/certs/app.crt;
    ssl_certificate_key /etc/nginx/certs/app.key;

    location / {
        proxy_pass http://127.0.0.1:8080;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
~~~

This example illustrates the role of a reverse proxy, not a complete production configuration. In real deployments, you must configure certificates, TLS protocols, timeouts, request limits, logging, health checks, and trust policies for forwarded headers. Tomcat should trust these headers only when requests arrive from a trusted, controlled proxy.

## 3. Servlet container: execution environment for Java web applications

A servlet container is a runtime that implements components conforming to the Jakarta Servlet Specification. In older versions, this specification belonged to Java EE and used the **javax.servlet** namespace; newer Jakarta EE versions use the **jakarta.servlet** namespace. Source code, libraries, and the Tomcat version must be compatible with the namespace and specification version required by the application.

Web applications are typically packaged as a WAR file or deployed as a web application inside the container. The container provides the environment for the application to receive requests and produce responses without having to manage HTTP sockets, connection threads, or the full servlet lifecycle directly.

The core responsibilities of a servlet container include:

- **Loading and deploying applications:** reading the web application structure, the deployment descriptor if present, and discovering or registering servlets, filters, and listeners.
- **Lifecycle management:** creating instances and invoking initialization and destruction callbacks as required by the Servlet API.
- **URL mapping:** identifying the servlet that matches a request based on URL patterns and application configuration.
- **Creating request and response objects:** providing API objects for servlets to read request details, write responses, and handle headers, cookies, and bodies.
- **Running the filter chain:** allowing filters to inspect, augment, or transform requests/responses before and after servlet processing.
- **Session management:** supporting user identification and state retention across multiple requests, commonly via session cookies such as **JSESSIONID**.
- **Request dispatching:** supporting forward, include, error dispatch, and asynchronous processing according to the specification.
- **Web security:** enforcing authentication, authorization, and security constraints within the scope supported by the container.
- **Application isolation:** managing classloaders, resources, and configurations per web application within the boundaries of the container model.

The servlet container does not dictate the application's entire business logic. It provides the environment and technical contract for application code to run. Pricing rules, order processing, inventory checks, and business queries belong to the application and the services it calls.

### How does a container process a request?

A request entering a servlet container generally goes through these high-level steps:

1. The Connector accepts the connection and parses the protocol.
2. The container identifies the web application based on host and context path.
3. The container locates the servlet mapped to the URL.
4. Matching filters are invoked in configured order.
5. The servlet processes the request and generates the response.
6. Filters finish post-processing, and the container sends the response back to the client.

In a Spring MVC application, the servlet is typically **DispatcherServlet**. This servlet receives the request from the container and dispatches it further to the matching controller. Spring manages many components inside its application context; Tomcat remains responsible for executing the servlet under the Servlet API contract.

## 4. How does Tomcat fulfill the servlet container role?

Tomcat is designed primarily to run Java web applications based on Servlets. Tomcat's architecture consists of cooperating components:

- **Coyote** provides the connector layer, accepting connections and handling protocols such as HTTP to pass requests into the container.
- **Catalina** is the container that implements the Servlet model. Its structure is typically described through Engine, Host, Context, and Wrapper; these levels route requests to the right application and servlet.
- **Jasper** handles JavaServer Pages (JSP), including compiling JSPs into Java code and executing the result in the web environment.

The diagram below illustrates the general path of a request when Nginx sits in front of Tomcat:

~~~mermaid
flowchart LR
    U["Browser / API client"] --> P["Nginx or HTTP server"]
    P --> C["Tomcat Connector<br/>Coyote"]
    C --> E["Catalina<br/>Engine → Host → Context → Wrapper"]
    E --> F["Filter chain"]
    F --> S["Servlet<br/>e.g. DispatcherServlet"]
    S --> A["Application logic"]
    A --> D["Database / external services"]
~~~

In the diagram, Nginx handles edge policies and forwards requests to the backend. Coyote accepts connections at Tomcat. Catalina locates the right web application and servlet. The servlet delegates work to business components. Databases and external services are dependencies of the application, not default features of the servlet container.

Nginx is optional. For small systems or internal environments, clients can connect directly to Tomcat's HTTP Connector. In that case, Tomcat both receives HTTP and executes Servlet applications. In production environments, a reverse proxy or load balancer is usually added to manage TLS, routing, rate limiting, and request distribution.

## 5. Application server: an application-level runtime platform

Application server is a broader concept than servlet container. In the Java ecosystem, the term typically refers to a runtime that provides many platform services for deploying enterprise applications. A full Jakarta EE application server implements the set of Jakarta EE specifications corresponding to its version.

Beyond running Servlet-based web applications, an application server may provide services such as:

- **Dependency injection and component management:** such as CDI for managing beans and component lifecycles.
- **Persistence:** Jakarta Persistence (JPA) integration for working with relational data.
- **Transactions:** Jakarta Transactions (JTA) support, including transaction coordination in applicable scenarios.
- **Messaging:** Jakarta Messaging (JMS) support for asynchronous message exchange.
- **Web services and APIs:** may provide Jakarta RESTful Web Services or other web service technologies.
- **Security:** platform-level authentication, authorization, and identity integration mechanisms.
- **Naming and resource management:** registering and looking up resources such as DataSources via JNDI and managing connection pools.
- **Runtime administration:** configuration, monitoring, application deployment, resource management, and other operational capabilities.

The exact list of services depends on the product, version, profile, and packaging. You should not assume every product called an application server supports all the same APIs or services.

WildFly, Payara, GlassFish, and Open Liberty are examples of runtimes targeting the Jakarta EE platform. They are often suitable when an application needs many standardized services provided by the application server and the organization wants to manage those services centrally in the runtime.

### Why is Tomcat not a full Jakarta EE application server?

Tomcat focuses on the core web specifications it supports, notably Servlet, JSP, Expression Language, and WebSocket for its corresponding version. By default, it does not provide the complete set of Jakarta EE services like a full application server does.

This does not make Tomcat inferior or unsuitable. If an application only needs the Servlet API and application-layer libraries/frameworks, Tomcat is often a lightweight and easy-to-operate choice. If an application depends directly on platform-provided services such as an EJB container, JTA, or JMS, you need to choose a compatible application server or add standalone services and integrate them explicitly.

An application can still use JPA, messaging, or transactions when running on Tomcat if the development team integrates the required libraries and services themselves. The difference lies in the fact that those capabilities do not automatically become services provided by Tomcat simply because the application runs on Tomcat.

## 6. Comparison across practical deployment patterns

### Pattern A: Tomcat receives requests directly

~~~text
Client
  |
  v
Tomcat HTTP Connector
  |
  v
Servlet / Spring MVC
  |
  v
Application logic
~~~

This pattern is simple and easy to set up for development, testing, or systems with modest infrastructure requirements. Tomcat accepts HTTP, serves web resources, and runs servlets. When exposing to the Internet or scaling up, you need to evaluate TLS, rate limiting, reverse proxies, load balancing, and edge protection requirements.

### Pattern B: HTTP server in front, Tomcat behind

~~~text
Client
  |
  v
Nginx / Apache HTTP Server
  |---- static files
  |
  v
Tomcat
  |
  v
Servlet / Application
~~~

This pattern separates responsibilities more clearly. The HTTP server can serve static files, terminate TLS, apply routing, and forward dynamic requests to Tomcat. Tomcat focuses on running the Java application. With multiple Tomcat instances, the proxy or load balancer can distribute requests across them.

When storing sessions in the local memory of each instance, you must account for sticky sessions or a shared/distributed session mechanism. A reverse proxy does not automatically solve session consistency; that remains an application and operational architecture decision.

### Pattern C: Using a Jakarta EE application server

~~~text
Client
  |
  v
Jakarta EE Application Server
  |---- Web / Servlet runtime
  |---- Dependency injection
  |---- Transaction services
  |---- Messaging / persistence integration
  |
  v
Application components
~~~

This pattern fits when applications require integrated platform services and the organization wants to standardize how they are deployed, configured, secured, and administered. In return, the operations team needs to understand the configuration model, resources, classloading, and lifecycle of the chosen application server.

### Pattern D: Spring Boot with embedded Tomcat

With a common Spring Boot web configuration, the application can be packaged into a single JAR file with embedded Tomcat. When running the JAR, the Java process starts Tomcat inside the same application process; the deployment team does not need to install a standalone Tomcat to run that application.

Embedded Tomcat is still a servlet container. Packaging changes where and how the runtime is managed, but the application still relies on the Servlet API and its rules. A Spring Boot application can also be packaged as a WAR to deploy to an external servlet container if configurations and versions are compatible.

## 7. Which component should you choose for your system?

Start from the real needs of the application:

| Need | Common choice | Reason |
|---|---|---|
| Serving static files, TLS, routing, caching, and reverse proxying | An HTTP server such as Nginx or Apache HTTP Server | Focuses on HTTP communication and edge policies |
| Running a WAR or Servlet-based Java application | Tomcat or a compatible servlet container | Provides the required Servlet runtime |
| Running a Spring Boot application packaged as a JAR | Embedded Tomcat or another embedded container as configured | The runtime is packaged with the application |
| Needing many runtime-managed Jakarta EE services | An appropriate Jakarta EE application server | Provides platform services aligned with the specification and version |
| Needing multiple backends, centralized TLS, and load balancing | HTTP reverse proxy/load balancer in front of runtimes | Separates edge handling from application processing and distributes traffic |

Do not choose an application server just because the name sounds more complete, and do not choose Tomcat just because it is popular. List the APIs and services the application actually uses, identify which services are provided by frameworks, which by the runtime, and which live in external systems. Then verify support against the exact product version.

Useful design questions:

1. Does the application need only Servlet/JSP, or does it depend on other Jakarta EE APIs?
2. Which component will terminate TLS and manage certificates?
3. Are static files served from a CDN, an HTTP server, or directly from the application?
4. Are reverse proxying, load balancing, health checks, and request limits needed?
5. Where are sessions stored when running multiple instances?
6. Which component configures, provisions, and monitors DataSources, transactions, messaging, and secrets?
7. Is the Servlet/Jakarta EE version the application compiles against compatible with the deployment runtime?

## 8. Common misconceptions

**"Tomcat is not an HTTP server."** Tomcat has an HTTP Connector and can directly receive HTTP requests as well as serve static resources. However, its core role in Java web systems is a servlet container; systems may place an additional dedicated HTTP server in front.

**"Tomcat is a full application server."** Tomcat provides a runtime environment for web applications according to the specifications it supports, but it does not implement the full Jakarta EE platform by default. Each API required by the application must be checked.

**"With Nginx, you don't need Tomcat."** Nginx can proxy requests, but it does not replace a servlet container to execute Servlet applications. If the backend is a Java Servlet application, a compatible runtime is still required.

**"Using embedded Tomcat means there is no servlet container anymore."** Embedded only describes how it is packaged and started. Tomcat still performs the servlet container role inside the application process.

**"Spring Boot and Tomcat are the same thing."** Spring Boot is a framework that helps configure and launch applications; Tomcat is a servlet container commonly used as the embedded web server in standard Spring MVC setups. The two components have distinct responsibilities.

**"One product can only play one role."** In practice, roles overlap. Tomcat can both accept HTTP and run Servlets; application servers often integrate multiple runtime layers. Evaluate based on concrete capabilities rather than product labels alone.

## 9. Relevance to Tomcat operations

Distinguishing roles accurately helps narrow down incidents faster:

- If a TCP connection cannot be established or TLS handshake fails, check listeners, firewalls, certificates, and the HTTP server/proxy in front.
- If the proxy returns 502 or 503, check upstreams, Tomcat process status, Connector ports, timeouts, and connectivity from the proxy to the backend.
- If Tomcat receives the request but returns 404, check context path, URL mapping, application deployment status, and servlet configuration.
- If the request reaches the servlet but business logic fails, check application logs, dependencies, databases, messaging, and external services called by the application.
- If errors appear when scaling out instances, check sessions, sticky routing, connection pools, and state sharing.

In production operations, clearly define the trust boundary between the proxy and Tomcat. Open backend ports only to allowed sources; do not expose administrative ports or unnecessary connectors. Configuration for forwarded headers, client IP, and HTTPS scheme must be consistent between the proxy and Tomcat so logs, redirects, secure cookies, and application-generated URLs reflect the original request accurately.

## Conclusion

An HTTP server handles HTTP communication and edge policies; a servlet container provides the runtime to execute web applications under the Servlet API; an application server provides a broader platform with multiple application-level services. In Java web architectures, Nginx or Apache HTTP Server can sit in front of Tomcat, Tomcat executes Servlets, and application servers such as WildFly or Payara fit when applications need runtime-managed Jakarta EE services. Tomcat can handle several parts of the HTTP flow, but runtime selection must be based on the actual APIs and services the application requires.
