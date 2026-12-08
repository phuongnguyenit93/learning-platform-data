# Lifecycle Relationships Between Server, Service, Engine, Host, and Context

Tomcat manages an instance through components with parent-child relationships that together participate in the lifecycle of initialization, startup, shutdown, and resource release. The five most common components are **Server**, **Service**, **Engine**, **Host**, and **Context**. Understanding the relationships among them helps you read server.xml accurately, know what scope a change affects, and identify where to inspect when Tomcat or a web application fails to start.

Two perspectives should be distinguished. The configuration perspective tells you which component contains or manages which other component. The request-processing perspective tells you how a request flows through Connector, Engine, Host, Context, and then to a servlet. The two perspectives are related but not identical: **Connector sits inside Service at the same configuration level as Engine; Service groups Connectors with an Engine rather than being a URL-routing Container.**

## 1. The Big Picture

A typical Tomcat structure can be depicted as follows:

~~~text
Server
  |
  +-- Service: Catalina
        |
        +-- Connector: HTTP/1.1 :8080
        |
        +-- Connector: HTTPS :8443
        |
        +-- Engine: Catalina
              |
              +-- Host: localhost
              |     |
              |     +-- Context: / (ROOT)
              |     +-- Context: /shop
              |     +-- Context: /admin
              |
              +-- Host: app.example.com
                    |
                    +-- Context: /portal
                    +-- Context: /api
~~~

In this structure:

- **Server** represents the entire Tomcat server instance inside the JVM process.
- **Service** groups one Engine with one or more Connectors. A Service's Connectors forward requests into the same Engine.
- **Engine** is the top-level Container in the Service's web request processing tree.
- **Host** represents a virtual host—a group of applications selected by the request's host name.
- **Context** represents a web application, typically deployed from an application directory or a WAR file.

Engine, Host, and Context all belong to the Container model. They can contain child Containers and participate together in request routing. Server and Service are lifecycle management components at a higher layer, not URL mapping levels.

A Context typically contains Wrappers representing servlets. Wrapper is not among the five levels listed in the title, but it completes the path: Context selects the Wrapper matching the servlet mapping, and the Wrapper manages the corresponding servlet.

## 2. Server: Lifecycle of the Entire Tomcat Instance

Server is the root object in Tomcat's configuration. In a standard configuration, it is declared by the top-level Server element in server.xml and contains one or more Services.

Server is responsible for managing the lifecycle of Services. When Server is initialized, it initializes its child Services; when it starts running, it starts the Services; when stopping, it coordinates stopping the Services and releasing related resources.

Typical responsibilities of Server include:

- Serving as the root of Tomcat configuration within a JVM.
- Managing the collection of Services.
- Coordinating init, start, stop, and destroy down to the Services.
- Managing the shutdown command listener mechanism if the configuration uses a shutdown port.
- Emitting Server-scoped lifecycle events and managing listeners attached to its lifecycle.

Example Server element in server.xml:

~~~xml
<Server port="8005" shutdown="SHUTDOWN">
    <!-- One or more Services -->
</Server>
~~~

Port 8005 in the example is the sample configuration's shutdown port, not the application's HTTP port. The shutdown command is sent to this port to instruct Tomcat to stop according to the configured mechanism. In production, restrict access or disable the shutdown port according to deployment requirements; do not leave such an administrative port open to untrusted networks.

If Server fails to initialize, the error can prevent the entire Tomcat instance from running. If only a single Context fails during deployment, the scope of impact is usually narrower: other applications in the same Host or Service may continue running, depending on the cause and configuration.

## 3. Service: Grouping Engine with Connectors

Service is the layer connecting network communication and the Container model. A Service contains:

- One Engine to handle requests on the Container side.
- One or more Connectors that accept different protocols/connections and pass requests to that Engine.

For example, a Service can have an HTTP Connector on port 8080 and an HTTPS Connector on port 8443. Both Connectors share the same Engine, Hosts, and Contexts behind them. This allows the same application to be accessed over multiple ports or protocols, depending on deployment policy.

Service is not a Container and has no URL mapping of its own. It organizes components that belong to the same request-processing configuration. In standard Tomcat, one Service has one Engine; if you want multiple independent Engine groups, you typically configure multiple Services within the same Server.

Example structure:

~~~xml
<Service name="Catalina">
    <Connector port="8080"
               protocol="HTTP/1.1"
               connectionTimeout="20000"
               redirectPort="8443" />

    <Connector port="8443"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               SSLEnabled="true">
        <!-- TLS configuration appropriate for the Tomcat version -->
    </Connector>

    <Engine name="Catalina" defaultHost="localhost">
        <!-- Host and Context -->
    </Engine>
</Service>
~~~

The XML snippet only illustrates structural relationships; the TLS section is omitted and must be fully configured according to the Tomcat version, certificates, and actual security policy. Connector is a child element of Service, not inside Engine.

Service helps separate errors at the connection-acceptance layer from errors in the application tree. If an HTTP Connector cannot bind a port, the cause might be a port conflict or an invalid protocol configuration. If the Connector accepts requests but an application on a particular Host is not selected, check Engine and Host rather than checking only the port.

## 4. Engine: Root Container Routing by Host

Engine is the highest-level Container in a Service's Container tree. A Service's Connectors pass requests to the Engine. Engine reads the host information from the request, selects the matching Host, and forwards the request to that Host.

Engine typically has a defaultHost attribute. If the request's host name does not match any configured Host, Engine can fall back to defaultHost according to Tomcat's rules. Therefore, defaultHost must point to a valid Host.

Example:

~~~xml
<Engine name="Catalina" defaultHost="localhost">
    <Host name="localhost" appBase="webapps" />
    <Host name="app.example.com" appBase="apps" />
</Engine>
~~~

Engine can contain Engine-level Valves to process requests broadly, such as logging or enforcing a shared policy. Engine also participates in the lifecycle of its child Hosts. When Engine starts, it starts child Containers via Tomcat's lifecycle mechanism; when stopping, it coordinates stopping the subtree.

Engine is often a suitable place for configuration shared across multiple Hosts in the same Service. However, changes at the Engine level can affect all applications underneath, so evaluate the blast radius before deploying.

## 5. Host: Virtual Host and Application Group

Host represents a virtual host in Tomcat. It allows one Engine to serve multiple distinct domain names or hostnames. Engine chooses a Host based on the host name in the HTTP request, and Host then routes to the corresponding Context.

For example, the same Tomcat instance can serve:

- **shop.example.com** with storefront applications.
- **admin.example.com** with administrative applications.
- **api.example.com** with APIs.

Each Host can have its own appBase, where Tomcat looks for deployed applications. HostConfig is an important lifecycle listener commonly used to deploy applications from appBase when Host starts and monitor automatic deployment if enabled.

Example:

~~~xml
<Host name="shop.example.com"
      appBase="webapps-shop"
      unpackWARs="true"
      autoDeploy="true">
</Host>
~~~

Common attributes:

- **name:** host name that Engine matches against requests.
- **appBase:** directory containing web applications deployed for the Host.
- **unpackWARs:** whether to unpack WAR files upon deployment.
- **autoDeploy:** whether to watch for application changes while Tomcat is running; exact behavior depends on Host configuration and deployer.
- **deployOnStartup:** whether to deploy applications when Host starts.

Do not enable autoDeploy or reloadable indiscriminately in production. File watching and automatic reloading can generate I/O load, alter applications outside the release process, or cause disruptions when files are updated asynchronously.

Host can also contain Valves and listeners. Host-level configuration can affect all Contexts belonging to that Host, such as per-virtual-host access logs or application deployment behavior.

## 6. Context: Lifecycle of a Web Application

Context represents a web application. This is the level where deployment configuration, classloader, resources, sessions, ServletContext, and application servlets are managed.

A Context typically has:

- **Context path:** URL prefix for accessing the application.
- **DocBase:** directory or WAR containing the application's content.
- **Web application classloader:** loads the application's classes and bundled libraries.
- **ServletContext:** shared environment for information and resources scoped to the application.
- **Manager and sessions:** manages the application's sessions according to configuration.
- **Pipeline and Valves:** Context-scoped processing before the request reaches a servlet.
- **Wrappers:** represent the servlets mapped inside the application.

Example of Context relationship:

~~~xml
<Host name="localhost" appBase="webapps">
    <Context path="/inventory"
             docBase="/srv/tomcat-apps/inventory"
             reloadable="false" />
</Host>
~~~

This example explains the attributes, not a recommendation to place every Context directly inside server.xml. For normal deployments, Tomcat recommends managing Contexts via separate context descriptor files under conf/Catalina/localhost or via application structure; avoid editing server.xml for individual applications unless necessary. Rules for naming descriptor files, path, and docBase must follow the Tomcat version in use.

The Context path determines the URL prefix. For example, a Context with path /inventory receives URLs starting with /inventory. The ROOT application has an empty context path and is accessed directly from the Host's root.

When Context starts, Tomcat sets up the web application environment, initializes required components, invokes ServletContext lifecycle listeners, and loads servlets configured with load-on-startup. Servlets without load-on-startup may be loaded when the first request requires them. Hence a Context in the STARTED state does not necessarily mean every servlet has been initialized before the first request.

## 7. Configuration Tree and Request Path

Lifecycle relationships and request-processing relationships are directly connected. However, when reading configuration, remember that Connector is not a child Container of Engine.

~~~mermaid
flowchart TB
    S["Server"] --> SV["Service"]
    SV --> C1["Connector HTTP"]
    SV --> C2["Connector HTTPS"]
    SV --> E["Engine"]
    E --> H1["Host: shop.example.com"]
    E --> H2["Host: admin.example.com"]
    H1 --> X1["Context: /"]
    H1 --> X2["Context: /catalog"]
    H2 --> X3["Context: /console"]
~~~

The request path can be illustrated separately:

~~~mermaid
flowchart LR
    R["HTTP request"] --> C["Connector"]
    C --> E["Engine"]
    E --> H["Host"]
    H --> X["Context"]
    X --> W["Wrapper / Servlet"]
    W --> A["Application logic"]
~~~

Main steps:

1. Connector accepts the connection and parses the request according to the protocol.
2. Connector passes the request to the Service's Engine.
3. Engine selects the Host by hostname, or defaultHost if appropriate.
4. Host selects the Context based on the context path.
5. Context selects the Wrapper by servlet mapping.
6. The servlet executes and invokes the necessary business logic components.

For example, the client sends:

~~~http
GET /catalog/items/42 HTTP/1.1
Host: shop.example.com
~~~

If Engine has Host shop.example.com and that Host has Context /catalog, the request is routed to the corresponding application. Context then maps the remaining path to a servlet/controller according to the application's configuration. If Host or Context does not match, the request may receive a 404 or be handled by the default host depending on configuration.

## 8. Lifecycle Sequence: init, start, stop, and destroy

Tomcat components implement the Lifecycle model. LifecycleBase provides state management and lifecycle event firing; concrete classes such as StandardServer, StandardService, and Containers implement the work at each level.

The general lifecycle can be visualized as:

~~~text
NEW
  |
  v
INITIALIZED
  |
  v
STARTING_PREP -> STARTING -> STARTED
                              |
                              v
STOPPING_PREP -> STOPPING -> STOPPED
                              |
                              v
DESTROYING -> DESTROYED

A lifecycle error can move the component into the FAILED state.
~~~

Exact state names and intermediate transitions depend on the Lifecycle implementation. This is a general model to understand task ordering, not a guarantee that every component emits the exact same set of events in the exact same order.

### 8.1. Initialization (init)

In the init phase, Tomcat prepares required objects and resources, but does not yet accept traffic as a fully started server.

General sequence:

1. Server initializes Services.
2. Service initializes Engine and Connectors.
3. Engine, Host, and Context initialize child Container components according to lifecycle relationships.
4. Components validate configuration and prepare pipelines, listeners, and required resources.

An XML configuration error, missing class, or inaccessible resource can cause a component's init to fail. Look for the first exception in the startup logs, as subsequent errors may merely be consequences.

### 8.2. Startup (start)

When Server starts, it coordinates start down to the Services. Service starts Engine and then starts Connectors according to StandardService's mechanism. Engine proceeds to start Hosts; Host starts or deploys Contexts; Context sets up the web application environment.

General sequence:

1. Server transitions into STARTING and instructs Services to start.
2. Service starts Engine so the Container tree is ready to process requests.
3. Engine starts Hosts; Hosts deploy and start Contexts.
4. Context executes application configuration steps, invokes ServletContextListeners, and loads load-on-startup servlets.
5. Service starts Connectors to accept connections as configured.
6. When required components are ready, lifecycle state transitions to STARTED.

The exact order of listeners and internal work depends on version, HostConfig, ContextConfig, and deployment configuration. The architectural takeaway is that Service coordinates Engine with Connectors; Engine/Host/Context manage the web application tree.

Do not rely solely on a "Tomcat started" message to conclude every application is healthy. A Context may fail deployment while the Tomcat process keeps running; readiness checks should verify critical applications and dependencies according to system requirements.

### 8.3. Shutdown (stop)

When Server receives a shutdown request, it coordinates stop to the Services. Service stops accepting new requests via Connectors and stops the Engine/Container tree according to the Tomcat version's procedure.

At the web application level, Context stops the application's components. Callbacks such as ServletContextListener.contextDestroyed and Servlet.destroy are invoked according to their respective contracts if the component was initialized. Application resources must be closed properly: application-created executors, schedulers, connections, file handles, and custom threads.

A good stop procedure should:

- Stop or restrict accepting new requests.
- Give in-flight requests time to finish within the configured graceful shutdown limit.
- Stop Context and release application resources.
- Stop Connectors, Engine, and remaining components.
- Log the stopped status so completion can be confirmed.

Do not assume every in-flight request is guaranteed to finish during shutdown. If the service manager's or container's timeout is shorter than the request processing time, the process may be killed before completion. Applications should keep shutdown hooks/lifecycle callbacks fast and bounded, and not start new background work while stopping.

### 8.4. Destruction (destroy)

Destroy releases resources and configuration state of components after they have stopped. Server coordinates destroy down to Services; Service destroys Engine and Connectors; the Container tree destroys Hosts, Contexts, and child components.

Destroy differs from stop in purpose:

- Stop takes the component out of the active operating state.
- Destroy releases resources tied to the object's lifecycle.

A destroyed object is generally not reused as if it had never been initialized. When a restart is needed, the standard approach is to use supported lifecycle transitions or recreate instances through Tomcat's management process.

## 9. Lifecycle Events and Listeners

Tomcat emits lifecycle events so other components can react when an object is initialized, started, stopped, or destroyed. Listeners can be attached to Server, Service, Engine, Host, or Context depending on the listener type and configuration scope.

Common event groups in the Lifecycle model:

- before_init and after_init.
- before_start, start, and after_start.
- before_stop, stop, and after_stop.
- before_destroy and after_destroy.
- periodic for periodic tasks on certain Containers.

Exact event names and firing times must be checked against the Lifecycle API of the Tomcat version. Do not build application logic assuming every listener at every level receives every event.

At the web application level, the Servlet API has its own callbacks:

- ServletContextListener.contextInitialized when the web application initializes.
- ServletContextListener.contextDestroyed when the web application stops.
- Servlet.init when a servlet is initialized.
- Servlet.destroy when a servlet is destroyed.

These callbacks belong to the web application and servlet lifecycle; they are not synonymous with the entire Server lifecycle. For instance, reloading a Context can re-invoke callbacks for that application while Server and Service remain running.

## 10. Blast Radius When Restarting or Reloading

Understanding the component tree helps choose the smallest-scope action appropriate for an incident.

| Action | Typical Scope Affected | Example Scenario |
|---|---|---|
| Restart entire Server/Tomcat process | All Services, Connectors, Engines, Hosts, and Contexts in the JVM | JDK upgrade, Server-level config change, or process-level failure |
| Restart one Service via supported management mechanism | That Service's Engine and Connectors | Isolating endpoint/protocol groups in multi-Service configs |
| Restart/reload one Context | A single web application | Deploying a new WAR or updating app-specific config |
| Reload a Host or change Host config | Contexts belonging to that Host may be affected | Changing appBase or virtual host configuration |
| Change Connector configuration | Connections passing through that Connector | Port, TLS, protocol, or connection limits |

Not every reload action is supported through the same management interface or is non-disruptive. Implementation and safety depend on Tomcat version, configuration type, request state, and orchestration tools. Changes to server.xml generally require a Tomcat restart to take effect reliably; application changes may be handled by the Host deployer or Manager depending on configuration.

Reloading a Context can recreate the application classloader, close sessions, or interrupt in-flight requests. If the application creates threads, ThreadLocals, JDBC drivers, or static resources without releasing them, repeated reloads can cause classloader leaks and retain memory.

## 11. Diagnosing Errors by Lifecycle Level

When Tomcat does not behave as expected, identify the first component that failed to reach its desired state:

| Symptom | Level to Check First | Evidence |
|---|---|---|
| JVM runs but Tomcat does not start | Server / root configuration | catalina log, server.xml parsing, init exception |
| Service fails to start | Service, Engine, or Connector | connector bind error, Engine init/start failure |
| Port is not listening | Connector | port conflict, bind address, protocol, and TLS |
| Host is not selected | Engine / Host | Host name, defaultHost, request Host header |
| One application is unreachable | Host / Context | deploy log, appBase, context path, WAR, and Context state |
| Context starts but endpoint returns 404 | Context / Wrapper / application | servlet mapping, filter, route, and application log |
| Application errors on stop or reload | Context / application | destroy callbacks, live threads, resource cleanup, and classloader |
| Entire Tomcat stops unexpectedly | JVM / Server / Service | process exit, OOM, shutdown signal, fatal error, and system log |

Practical investigation steps:

1. Verify whether the JVM process exists and uses the right CATALINA_BASE.
2. Read logs from startup time to find the first error.
3. Confirm Server and Service initialized/started.
4. Check whether each Connector bound the right port and address.
5. Check whether Engine selects the right Host by hostname.
6. Check whether Host deployed the Context and Context is active.
7. Check servlet mappings, filters, and application logs.
8. On stop/reload errors, check destroy callbacks, threads, and unreleased resources.

## 12. Practice Reading server.xml Structure

The following example illustrates the Server → Service → Engine → Host relationship. Connector is a direct child element of Service:

~~~xml
<Server port="8005" shutdown="SHUTDOWN">
    <Service name="Catalina">
        <Connector port="8080"
                   protocol="HTTP/1.1"
                   connectionTimeout="20000" />

        <Engine name="Catalina" defaultHost="localhost">
            <Host name="localhost"
                  appBase="webapps"
                  unpackWARs="true"
                  autoDeploy="false">
            </Host>
        </Engine>
    </Service>
</Server>
~~~

In this example, Tomcat has one Server containing a Service named Catalina. The Service has one HTTP Connector and one Engine. The Engine has Host localhost. The Host deploys web applications under appBase webapps. Each deployed application becomes a Context; the application's servlets are managed beneath the Context.

When reading server.xml, answer in order:

1. How many Servers and Services are in the instance configuration?
2. Which Connectors and which Engine does each Service have?
3. Which defaultHost does the Engine use?
4. Which Hosts exist and where is each Host's appBase?
5. Which applications are deployed as Contexts, and what are their context paths?
6. Do Connector, Engine, Host, or Context have special listeners/Valves that alter behavior?

Do not copy this example verbatim into production without verifying version, file permissions, TLS, network exposure, shutdown port, and deploy policy. Real configurations may contain Executors, Realms, Valves, listeners, Resources, and other components.

## Conclusion

Server manages the entire Tomcat instance; Service groups one Engine with Connectors; Engine routes requests to Hosts; Host represents a virtual host and manages Contexts; Context is the lifecycle of a web application. During initialization and startup, lifecycles are coordinated from the top level down to child components to prepare Containers before accepting traffic. During stop and destroy, Tomcat halts processing, shuts down applications, and reclaims resources along the lifecycle tree. Mastering this structure helps you read server.xml, scope the blast radius of changes, and isolate failures at the right layer instead of restarting all of Tomcat for every incident.
