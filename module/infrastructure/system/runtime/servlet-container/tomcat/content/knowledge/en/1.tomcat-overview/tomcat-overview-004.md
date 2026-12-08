# Catalina, Coyote, and Jasper in the overall architecture

Apache Tomcat is built from multiple cooperating components to accept network connections, route requests to Java applications, and execute web content. The three names most commonly seen in the core architecture are **Coyote**, **Catalina**, and **Jasper**:

- **Coyote** handles the connection and protocol layer. It receives bytes from sockets, handles protocols such as HTTP, and passes requests into the servlet container.
- **Catalina** is the servlet container. It manages web applications, maps URLs to servlets, controls component lifecycles, and executes the Servlet processing chain.
- **Jasper** is the JSP engine. It translates and compiles JSP pages into Java servlets so JSP pages can run inside Catalina.

These three components are not three independent servers. They are parts of the same Tomcat process with clear boundaries of responsibility. An application that uses only servlets or REST APIs still needs Coyote and Catalina; Jasper participates when the application uses JSP.

## 1. Position of the three components inside Tomcat

Tomcat can be viewed as three layers of responsibility:

| Component | Layer of responsibility | Question the component answers |
|---|---|---|
| Coyote | Connection and protocol | How do we receive bytes from the network, understand HTTP, and send responses? |
| Catalina | Servlet container and web applications | Which application does a request belong to, which servlet must handle it, and how are application lifecycles managed? |
| Jasper | JSP | How do we turn a JSP page into Servlet-compatible executable code? |

The overall flow starts from the network connection. Coyote accepts and parses the protocol, then passes the request through an adapter to Catalina. Catalina locates the right application and servlet. If the mapped servlet is **JspServlet**, Jasper processes the corresponding JSP page. The final result travels back through Catalina and Coyote to the client.

The following diagram illustrates these relationships conceptually:

~~~mermaid
flowchart LR
    Client["Browser or HTTP client"] --> Network["TCP / TLS connection"]
    Network --> Coyote["Coyote<br/>Connector and protocol handling"]
    Coyote --> Adapter["CoyoteAdapter"]
    Adapter --> Mapper["Catalina Mapper"]
    Mapper --> Containers["Engine → Host → Context → Wrapper"]
    Containers --> Pipeline["Pipeline / Valve"]
    Pipeline --> Filters["Filter chain"]
    Filters --> Choice{"Mapped servlet"}
    Choice -->|"Servlet / REST"| Servlet["Application servlet"]
    Choice -->|"JSP"| Jasper["Jasper / JspServlet"]
    Jasper --> Generated["Servlet generated from JSP"]
    Servlet --> Response["Generate response"]
    Generated --> Response
    Response --> Back["Coyote serializes HTTP response"]
    Back --> Client
~~~

The diagram does not show every internal detail or every error-handling branch. It highlights the coordination points: Coyote works with the protocol, Catalina works with the Servlet model, and Jasper provides JSP execution within that model.

## 2. Coyote: accepting connections and handling protocols

Coyote is Tomcat's connector layer. It operates at the boundary between the network and the servlet container. Clients send bytes over TCP connections; Coyote is responsible for receiving the data, interpreting the protocol, and creating request/response representations that the rest of Tomcat can process.

### 2.1. Connector and processing components

In Tomcat configuration, a **Connector** element specifies the port and protocol the server listens on. Example:

~~~xml
<Connector
    port="8080"
    protocol="HTTP/1.1"
    connectionTimeout="20000"
    redirectPort="8443" />
~~~

With the configuration above, Tomcat opens HTTP port 8080. The **protocol** value selects the appropriate protocol handler; in this case, HTTP/1.1. TLS configuration is also attached to the connector, because the TLS handshake and encrypted connection handling take place at this communication layer.

Internally, Coyote can be understood through these roles:

- **Connector** is the configuration and integration point between the connector and Tomcat.
- **Protocol handler** coordinates handling of a specific protocol, such as HTTP/1.1.
- **Endpoint** manages accepting connections and the I/O mechanism. Depending on configuration and version, Tomcat may use mechanisms such as NIO or NIO2.
- **Processor** parses protocol data and constructs Coyote-level request/response information.
- **Adapter** bridges Coyote's request/response model to Catalina's request/response model. In Tomcat, this integration class is implemented by **CoyoteAdapter**.

This is a division of responsibilities for understanding the architecture; implementation details and class names may vary by Tomcat version or protocol handler type.

### 2.2. Responsibilities belonging to Coyote

Coyote handles concerns tied to connections and protocols, including:

- Opening and managing listening ports and accepting client connections.
- Reading HTTP data and parsing the request line, headers, and request body.
- Handling configured protocol features, such as HTTP/1.1, HTTP/2, or AJP when supported by the version and configuration.
- Performing or coordinating TLS processing on HTTPS connectors.
- Managing writing response data according to the protocol and closing or reusing connections under the corresponding rules.

Coyote does not decide which servlet a URL belongs to and does not manage servlet lifecycles. Once the request is handed off to Catalina, routing and application execution are the servlet container's responsibility.

### 2.3. Example when Coyote encounters an issue

Suppose an application is unreachable at **http://localhost:8080/orders**. If Tomcat has not opened port 8080, the process cannot bind the port, or connections are refused, check the connector and network layer first. If the browser reports a TLS handshake error, check the HTTPS configuration, certificates, and corresponding connector.

Conversely, if the HTTP connection succeeds and Tomcat returns a 404 page, Coyote has typically completed its protocol-reception job. At that point, inspect how Catalina maps the path to the application and servlet.

## 3. Catalina: servlet container and web application lifecycle

Catalina is the Servlet execution core of Tomcat. It receives requests converted to the Servlet model, finds the right application component, and drives execution. Catalina also manages web application lifecycles and the services applications need at runtime.

### 3.1. Hierarchical container structure

Catalina organizes routing and application management using a container tree. The four commonly referenced levels are:

| Container | Role |
|---|---|
| **Engine** | Represents the servlet engine processing requests within a **Service**. |
| **Host** | Represents a virtual host, typically selected based on the hostname in the request. |
| **Context** | Represents a deployed web application, typically corresponding to a WAR or application directory. |
| **Wrapper** | Represents a specific servlet inside a web application. |

The common relationship is:

**Engine → Host → Context → Wrapper**

For example, a Tomcat instance might have an **Engine** named **Catalina**, a **Host** named **localhost**, a **Context** with context path **/orders**, and a **Wrapper** representing the servlet handling **/api/orders**.

These levels carry distinct meanings:

- **Engine** is the entry point of the container hierarchy.
- **Host** allows a single Tomcat instance to serve multiple hostnames.
- **Context** isolates configuration, resources, classloaders, and lifecycle for each web application.
- **Wrapper** manages the configuration and lifecycle of a specific servlet, including initializing the servlet when needed.

### 3.2. Catalina maps requests to servlets

After receiving a request from Coyote, Catalina must determine where that request belongs. Catalina's mapper uses hostname, context path, and URL patterns to find the matching containers:

1. Identify the **Host** matching the request's hostname.
2. Identify the **Context** based on the application's context path.
3. Identify the **Wrapper** based on servlet mappings within the application.
4. Pass the request into the container and application processing pipeline.

For example, the **orders** application is deployed with context path **/orders** and has a servlet mapping **/api/\***. The request **GET /orders/api/items** can be routed to the servlet mapped to **/api/\*** inside that application.

Servlet selection follows the mapping rules of the Servlet specification. Therefore, when a URL returns 404 or hits an unexpected servlet, check the context path, deployment configuration, and servlet mappings in the application.

### 3.3. Pipeline, Valve, and Filter

Catalina provides **Pipeline** and **Valve** to process requests at container levels. A **Valve** can perform work before or after the next component in the pipeline, such as access logging, checking conditions, or applying container-level integration logic.

A **Filter** belongs to the Servlet model and is declared in the web application. Filters are typically used for cross-cutting concerns such as authentication, authorization checks, CORS, or recording request metadata before the request reaches the servlet.

These two mechanisms differ in position and scope:

- **Valves** attach to pipelines of Tomcat containers such as Engine, Host, Context, or Wrapper.
- **Filters** belong to the web application and execute according to Servlet filter mappings.

Do not treat Valve and Filter as two names for the same mechanism. When analyzing processing order, consider both Catalina's pipeline and the application's filter chain.

### 3.4. Application lifecycle, classloader, and sessions

Beyond routing, Catalina manages critical components of the application lifecycle:

- Deploying, starting, stopping, and undeploying web applications.
- Creating the execution environment and dedicated classloader for each application according to Tomcat's model.
- Initializing servlets and invoking lifecycle methods such as **init**, **service**, and **destroy** per Servlet rules.
- Managing sessions via the web application's **Manager** mechanism.
- Integrating authentication and authorization according to security configuration, Realms, and related mechanisms.
- Managing resources and configuration components scoped to the **Context**.

For example, when a user logs in, the application may store state in **HttpSession**. Catalina manages the session on the server side. Cookies such as **JSESSIONID** are exchanged in HTTP requests/responses; transmitting cookies over the network goes through Coyote, while the session object and its lifecycle belong to the servlet container.

This separation helps identify where to look: cookie transmission or header issues belong to the HTTP layer; errors creating, finding, or expiring sessions usually require inspecting Catalina and application logic.

## 4. Jasper: the JSP translation and execution engine

JSP (Jakarta Server Pages in newer Tomcat lines, previously commonly called JavaServer Pages) lets you write web pages containing HTML content and server-side dynamic structures. Tomcat does not execute a JSP file as a static HTML document. Jasper translates the JSP into equivalent Java code, compiles it into a servlet class, and lets the servlet container execute it.

### 4.1. How is a JSP turned into a servlet?

The general process consists of the following steps:

1. The client requests a URL mapped to a JSP page, such as **/reports/monthly.jsp**.
2. Catalina routes the request to the JSP-handling servlet, usually **JspServlet** provided by Jasper.
3. Jasper reads the JSP content and translates it into Java source code.
4. The Java code is compiled into bytecode for a servlet class.
5. The servlet class is loaded and executed within the web application context.
6. The servlet generates response content; the output returns through Catalina and Coyote.

Consequently, once a JSP has been compiled, subsequent visits can reuse the generated servlet. When the JSP file changes and change-checking is enabled, Jasper can recompile it. Checking and recompilation behavior depend on deployment configuration.

### 4.2. What is Jasper responsible for?

Jasper's main responsibilities include:

- Parsing and translating JSP into Java source code.
- Compiling generated source code into servlets.
- Supporting JSP constructs, Expression Language (EL), and tag libraries according to the specification version supported by Tomcat.
- Managing generated servlet classes and coordinating with the application's classloader.
- Reporting translation or compilation errors when a JSP has syntax errors, missing tag libraries, or invalid type references.

Jasper focuses on JSP. It is neither the component receiving HTTP connections nor a replacement for the servlet container. An application that uses only servlets, REST controllers, or another view technology may not need JSP processing at runtime.

### 4.3. Precompiling JSPs before deployment

In development environments, Jasper can typically translate and compile JSPs on first access or when it detects content requiring recompilation. This is convenient when editing views.

In tightly controlled deployment environments, development teams can precompile JSPs using the **JspC** tool in the build/deploy pipeline. Precompilation catches JSP errors early and reduces compilation work on first access. Either way, servlets generated from JSP still run inside Catalina and responses still go through Coyote.

## 5. How does an HTTP request flow through all three components?

Consider the request:

**GET http://localhost:8080/orders/reports/monthly.jsp**

Assume Tomcat has an HTTP connector on port 8080, the **orders** application is deployed with context path **/orders**, and the page **reports/monthly.jsp** exists.

### Step 1: Coyote accepts the connection

The browser opens a connection to **localhost:8080** and sends an HTTP request. Coyote accepts the connection and parses the **GET** method, path, headers, and necessary protocol information.

### Step 2: Coyote passes the request into Catalina

CoyoteAdapter converts Coyote's request/response representations into the representations Catalina uses. From here, the request is processed under the container and Servlet model.

### Step 3: Catalina selects the application and servlet

Catalina identifies the **Host** corresponding to **localhost**, selects the **Context** with context path **/orders**, and then maps the remaining path to the JSP-handling servlet. Pipelines and related processing mechanisms execute as configured.

### Step 4: Jasper processes the JSP

The request is forwarded to **JspServlet**. If the page does not yet have a valid compiled servlet, Jasper translates and compiles the JSP. The generated servlet then processes the request and produces HTML content.

### Step 5: Catalina and Coyote return the response

The servlet returns the result to Catalina. Coyote receives the response through the adapter, encodes headers and body according to the HTTP protocol, and sends the data back to the browser.

Responsibilities in this scenario can be summarized as follows:

| Task | Primary component |
|---|---|
| Listening on port 8080 and receiving the HTTP request | Coyote |
| Converting the request into the Servlet model | CoyoteAdapter |
| Selecting Host, Context, and servlet | Catalina |
| Managing the lifecycle of servlets and the **orders** application | Catalina |
| Translating/compiling **monthly.jsp** into a servlet | Jasper |
| Managing execution of the generated servlet | Catalina |
| Sending the HTTP response back to the browser | Coyote |

## 6. Configuration showing the relationship between Coyote and Catalina

A simplified configuration in **server.xml** might look like this:

~~~xml
<Server port="8005" shutdown="SHUTDOWN">
    <Service name="Catalina">
        <!-- Coyote Connector: accepts HTTP on port 8080 -->
        <Connector
            port="8080"
            protocol="HTTP/1.1"
            connectionTimeout="20000"
            redirectPort="8443" />

        <!-- Catalina Engine: processes requests from Connectors -->
        <Engine name="Catalina" defaultHost="localhost">
            <Host
                name="localhost"
                appBase="webapps"
                unpackWARs="true"
                autoDeploy="true" />
        </Engine>
    </Service>
</Server>
~~~

This structure illustrates several important points:

- **Service** groups one or more **Connector** elements with one **Engine**.
- **Connector** is the network communication configuration point, connecting Coyote's protocol handler to Catalina.
- **Engine** and **Host** belong to the container tree managed by Catalina.
- One **Engine** can receive requests from multiple connectors within the same **Service**.
- Web applications are deployed inside **Host**; each application creates a corresponding **Context**.

Jasper does not typically appear as a peer configuration element alongside **Connector** or **Engine** in this configuration snippet. JSP capability is integrated through the JSP-handling servlet and application/Tomcat configuration.

## 7. Separating responsibilities during troubleshooting

When Tomcat encounters an error, identifying the originating layer helps narrow the investigation scope:

| Symptom | Where to check first | Reason |
|---|---|---|
| Cannot connect to Tomcat port | Coyote and operating system | Connector may not have started, bound the wrong port, or is not accepting connections. |
| HTTPS handshake or certificate error | Connector/Coyote TLS configuration | TLS is handled at the connection and protocol layer. |
| Malformed HTTP request or abnormal headers | Coyote | This is the protocol-parsing layer. |
| Returns 404 or hits the wrong application | Catalina and deployment configuration | Check Host, Context path, and servlet mapping. |
| Servlet fails to initialize or filter does not run as expected | Catalina and application | Involves servlet lifecycle, pipeline, and filter chain. |
| Session not found or expires unexpectedly | Catalina and application | Check Manager, session configuration, and application logic. |
| JSP reports translation or compilation error | Jasper | Check JSP syntax, EL, tag libraries, and referenced types. |
| JSP compiles but fails at execution | Jasper-generated servlet, Catalina, and application | The error may be in generated Java code or logic invoked from the JSP. |

The table above indicates where to start investigating; it does not claim every error has a single cause. For instance, a 500 error can originate from a regular servlet, from Java code generated by Jasper, or from a Valve/Filter.

A practical investigation sequence is to trace the request in order:

1. Confirm the Tomcat process and connector are listening on the right address and port.
2. Check protocol, TLS, and connector logs if requests are not reaching the application.
3. Check hostname, context path, WAR, and servlet mappings if HTTP is received but misrouted.
4. Check application logs, servlet lifecycle, Filters, Valves, and sessions if errors happen during processing.
5. Check JSP translation/compilation messages and the generated servlet class if errors occur only on JSP pages.

## 8. Common misconceptions

**Are Coyote and Catalina two separate servers?**  
No. They are two functional groups within the same Tomcat instance. Coyote handles connections/protocols and passes requests to Catalina; Catalina handles them under the Servlet model.

**Is Catalina a specific servlet?**  
No. Catalina is the servlet container. Servlets are application components managed and invoked by the container to handle requests.

**Does Jasper process every HTML page?**  
No. Static HTML can be served as a static web resource. Jasper participates only when a request is routed to the JSP processing mechanism.

**Is a JSP executed directly as a text file on every request?**  
No. Jasper translates JSP into Java code and compiles it into a servlet. That servlet is loaded and executed inside the container.

**Does session management belong to Coyote because the session ID is sent via cookie?**  
No. Coyote handles transmitting HTTP headers and cookies. Catalina manages server-side sessions through the web application's session mechanism.

**Does Jasper replace Catalina when an application uses JSP?**  
No. Jasper creates and provides the JSP-processing servlet. Catalina still manages routing, lifecycle, and execution of that servlet.

## 9. Architectural takeaway

When looking at a request in Tomcat, divide questions by responsibility:

- If the question involves **connections, ports, HTTP, HTTPS, TLS, or protocol data**, think of **Coyote**.
- If the question involves **web applications, context paths, servlet mappings, filters, sessions, classloaders, or servlet lifecycles**, think of **Catalina**.
- If the question involves **JSP, JSP translation, JSP compilation, EL, or tag libraries**, think of **Jasper**.

The three components cooperate as a unified processing path: Coyote brings requests from the network into Tomcat, Catalina routes and manages application execution, Jasper turns JSPs into servlets when needed, and Coyote sends responses back to the client. Grasping these boundaries helps you read Tomcat configurations, understand request flows, and isolate production issues more accurately.
