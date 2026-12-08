# server.xml and Server Structure Configuration

Apache Tomcat uses XML configuration to describe the structure of a server: the Server process, Services, Connectors accepting connections, the Engine routing requests, and Hosts representing virtual hosts. Each Host can deploy multiple web applications; each application has its own Context and resources.

The central configuration file is typically `CATALINA_BASE/conf/server.xml`. This is where server-level structure and components are declared. Understanding the relationships between elements helps administrators open network ports, arrange virtual hosts, configure thread pools, TLS, logging, and shared resources without accidentally affecting other applications.

## 1. Where Is server.xml Located and What Is Its Role?

Tomcat uses two main directories:

- CATALINA_HOME: the location where the Tomcat distribution is installed, containing the core binaries and libraries.
- CATALINA_BASE: the location containing the configuration, logs, applications, and runtime data of a Tomcat instance.

The main configuration file is usually located at:

```text
$CATALINA_BASE/conf/server.xml
```

If a separate CATALINA_BASE is not set, Tomcat typically uses CATALINA_HOME as the base. When running multiple instances from the same installation, each instance has its own CATALINA_BASE and therefore its own server.xml, ports, logs, and application directory.

server.xml describes the server structure and shared components. Common contents placed here include:

- Listeners monitoring server startup and shutdown lifecycle events.
- GlobalNamingResources containing Server-wide JNDI resources.
- Services grouping Connectors and an Engine.
- Connectors configuring ports, protocols, TLS, and connection limits.
- Engine, Host, and container-level request management components.
- Realms and Valves applying authentication, logging, or policies at the container scope.

Configuration specific to a single web application is usually managed via a Context descriptor in the appropriate conf directory or via the application's metadata. You should not turn server.xml into a place holding all business configuration for individual applications.

## 2. Hierarchical Structure of server.xml

A typical server.xml has an overarching structure as follows:

```mermaid
flowchart TB
    SERVER["Server<br/>Lifecycle and shutdown"]
    LISTENER["Listener"]
    GLOBAL["GlobalNamingResources"]
    SERVICE["Service"]
    EXECUTOR["Executor (optional)"]
    CONNECTOR1["HTTP Connector"]
    CONNECTOR2["HTTPS Connector"]
    ENGINE["Engine"]
    REALM["Realm (optional)"]
    ENGINEVALVE["Engine Valve"]
    HOST1["Host A"]
    HOST2["Host B"]
    HOSTVALVE["Host Valve"]
    CONTEXT["Context / Web application"]
    WRAPPER["Wrapper / Servlet"]
    SERVER --> LISTENER
    SERVER --> GLOBAL
    SERVER --> SERVICE
    SERVICE --> EXECUTOR
    SERVICE --> CONNECTOR1
    SERVICE --> CONNECTOR2
    SERVICE --> ENGINE
    ENGINE --> REALM
    ENGINE --> ENGINEVALVE
    ENGINE --> HOST1
    ENGINE --> HOST2
    HOST1 --> HOSTVALVE
    HOST1 --> CONTEXT
    CONTEXT --> WRAPPER
```

Key relationships:

| Element | Contains or links to | Responsibility |
|---|---|---|
| Server | Service, Listener, GlobalNamingResources | Represents a Tomcat server instance |
| Service | Connector, Engine, Executor | Groups connection endpoints with an Engine |
| Connector | Referenced Executor | Accepts connections and passes requests to Engine |
| Engine | Host, Realm, Valve | Dispatches requests to virtual hosts |
| Host | Context, Valve, Realm | Manages applications for a hostname |
| Context | Wrapper, Resource, Valve, Realm | Represents a web application |
| Wrapper | Specific Servlet | Manages a single Servlet within a Context |

A Server can have multiple Services. Each Service links Connectors with an Engine. Engine is the top-level Container in a Service and typically contains multiple Hosts. Connectors do not contain the Engine; they are declared together inside the Service.

## 3. Server: Lifecycle and Shutdown Port

The Server element is the root of Tomcat configuration. It controls the instance lifecycle and provides a mechanism to receive shutdown commands via an internal administrative port.

Example structure:

```xml
<Server port="8005" shutdown="SHUTDOWN">
    <!-- Listener, GlobalNamingResources, and Service -->
</Server>
```

Common attributes:

- port: the port on which Tomcat listens for the shutdown command. A negative value `-1` can be used to disable the shutdown port mechanism according to the supported Tomcat version.
- shutdown: the command string used to request the Server to stop.
- address: the bind address for the shutdown port in versions that support this attribute.

The shutdown port is not an HTTP Connector. It does not serve application requests; it is a lifecycle management interface. You should not expose this port to untrusted networks. If this mechanism is not needed, consider disabling it using configuration supported by your Tomcat version and using a service manager to stop the process.

Listeners are often declared directly under Server to participate in lifecycle events:

```xml
<Server port="-1">
    <Listener className="org.apache.catalina.startup.VersionLoggerListener" />
    <Listener className="org.apache.catalina.core.JreMemoryLeakPreventionListener" />
    <!-- Server-level components -->
</Server>
```

Listener class names, locations, and attributes must be verified against the documentation for the exact version. Listeners are typically initialized by Tomcat during startup; a misconfigured Listener can cause startup to fail.

## 4. Service: Grouping Connectors and Engine

Service creates the association between connection endpoints and an Engine. For example, a Service can have both an HTTP Connector and an HTTPS Connector forwarding requests into a single Engine:

```xml
<Service name="Catalina">
    <Connector port="8080"
               protocol="HTTP/1.1"
               connectionTimeout="20000" />

    <Connector port="8443"
               protocol="org.apache.coyote.http11.Http11NioProtocol"
               SSLEnabled="true">
        <!-- SSLHostConfig -->
    </Connector>

    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps" />
    </Engine>
</Service>
```

The `name` attribute identifies the Service and may appear in component names, logs, or JMX. If you need to separate independent port groups and routing configurations, you can declare multiple Services, each with its own Engine.

When reading a configuration, check which Service a Connector belongs to. A Connector placed outside a Service will not form a valid structure. Also distinguish the Service name from the hostname sent by clients in the HTTP Host header.

## 5. Executor and Shared Thread Pool

An Executor is a thread pool that can be shared by one or more Connectors within a Service. This approach helps manage worker counts in one place and regulate resources when multiple ports receive requests simultaneously.

Example:

```xml
<Service name="Catalina">
    <Executor name="tomcatThreadPool"
              namePrefix="catalina-exec-"
              maxThreads="200"
              minSpareThreads="20" />

    <Connector port="8080"
               protocol="HTTP/1.1"
               executor="tomcatThreadPool"
               maxConnections="10000"
               acceptCount="100" />

    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps" />
    </Engine>
</Service>
```

Key points:

- The Executor must be declared inside the Service before any Connector that references it.
- The `executor` attribute on the Connector points to the Executor name.
- When a Connector uses an external Executor, the worker limit is controlled by the Executor; you should not expect `maxThreads` declared directly on the Connector to control that pool.
- `maxThreads` is the worker limit of the pool; `minSpareThreads` is the minimum number of idle threads maintained as configured.
- The thread pool is not the socket connection limit. The number of connections and the number of requests being processed are different metrics.

Setting `maxThreads` too high can increase native thread counts, thread stack usage, and pressure on the database pool. Setting it too low can cause requests to wait even when CPU capacity is still available. Tune it using latency metrics, thread dumps, CPU usage, database wait times, and load testing.

## 6. Connector: Ports and Connection Protocols

A Connector is the component that accepts network connections, handles the protocol, and passes requests to the Engine. A Service can have multiple Connectors, such as HTTP on port 8080 and HTTPS on port 8443.

HTTP example:

```xml
<Connector
    address="0.0.0.0"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    maxConnections="10000"
    acceptCount="100" />
```

Common attributes:

| Attribute | Meaning |
|---|---|
| port | TCP port the Connector listens on |
| address | IP address/interface used to bind; if omitted, bind behavior depends on configuration and version |
| protocol | Connector protocol and implementation, e.g., HTTP/1.1 NIO |
| connectionTimeout | Timeout during certain stages of reading requests/connections |
| maxConnections | Number of concurrent connections managed by the Connector |
| acceptCount | Connection queue length when the Connector reaches its limit |
| redirectPort | Target HTTPS port for requests constrained to CONFIDENTIAL transport |
| executor | Shared Executor name, if configured |

These parameters are related but do not replace each other. `maxConnections` controls the number of connections managed by the Connector; `maxThreads` controls worker capacity for processing requests when using an internal pool; `acceptCount` relates to the queue of waiting connections. Actual values are also constrained by the OS, socket backlog, host resources, and Tomcat version.

If you need to listen only on localhost or an internal interface, set `address` appropriately instead of binding all interfaces. Firewalls and network policies must still be configured at the infrastructure layer.

### HTTP and HTTPS

An HTTP Connector can redirect certain requests to HTTPS via `redirectPort` when an application declares a security requirement for a resource. The `redirectPort` attribute does not automatically redirect all HTTP requests.

Example HTTPS configuration using a keystore:

```xml
<Connector
    port="8443"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    SSLEnabled="true">

    <SSLHostConfig>
        <Certificate
            certificateKeystoreFile="${catalina.base}/conf/localhost.p12"
            certificateKeystorePassword="${keystore.password}"
            type="RSA" />
    </SSLHostConfig>
</Connector>
```

This is an illustrative example. `keystore.password` is a system property that should be supplied securely at startup; private key passwords should not be stored directly in configuration files managed by source control. Ensure the Tomcat process has read permissions for the keystore, a valid certificate chain, and a hostname matching the certificate.

If TLS terminates at a reverse proxy, the backend Connector usually receives internal HTTP. In that case, configure proxy metadata and trust the right proxy so the application understands the scheme, host, and client address. You should not enable HTTPS directly just because an `X-Forwarded-Proto` header is present; determine where TLS actually terminates.

### AJP Connector

AJP can be used when connecting Tomcat to a web server/proxy that supports the AJP protocol. Enable it only when the architecture truly requires it; restrict the bind address and network access, configure the secret according to the version, and ensure only trusted proxies can connect. Do not expose the AJP port to public networks.

## 7. Engine and Host: Routing to Applications

Engine is the top-level Container of a Service. The `defaultHost` attribute specifies the default Host when a request does not match a configured Host name according to Tomcat's rules.

```xml
<Engine name="Catalina" defaultHost="shop.example.com">
    <Host name="shop.example.com"
          appBase="shop-apps"
          unpackWARs="true"
          autoDeploy="true">
        <Alias>www.shop.example.com</Alias>
    </Host>

    <Host name="admin.example.com"
          appBase="admin-apps"
          unpackWARs="true"
          autoDeploy="false" />
</Engine>
```

Host represents a virtual host. Common attributes:

- name: primary hostname of the Host.
- appBase: directory containing applications deployed for the Host.
- unpackWARs: whether to unpack WAR files during deployment.
- autoDeploy: whether to watch and deploy applications while Tomcat is running.
- deployOnStartup: whether to deploy applications at startup.
- Alias: additional hostnames accepted for the Host.

`defaultHost` must point to a declared Host. The Host name should match the hostname sent by clients and the DNS/reverse proxy in use. A Host can serve multiple Contexts; each Context typically corresponds to a web application or an application path.

`autoDeploy` and `deployOnStartup` affect how Tomcat discovers applications in `appBase`. In immutable production deployments, choose an explicit deployment mechanism to avoid WAR files or application directories being modified outside the release pipeline. Do not enable/disable these attributes without understanding how the current deployment pipeline works.

## 8. Context and Per-Web-Application Configuration

Context is the Container representing a web application. It manages the classloader, resources, sessions, application configuration, and the Wrappers/Servlets inside.

Context can be configured in a separate descriptor under the Host, typically following this structure:

```text
$CATALINA_BASE/conf/Catalina/localhost/orders.xml
```

The descriptor filename usually determines the context path; for example, `orders.xml` corresponds to the application at `/orders`. An illustrative Context descriptor:

```xml
<Context reloadable="false">
    <WatchedResource>WEB-INF/web.xml</WatchedResource>

    <ResourceLink
        name="jdbc/OrdersDB"
        global="jdbc/OrdersDB"
        type="javax.sql.DataSource" />
</Context>
```

Context can be declared in server.xml, but embedding many application configurations into this file makes administration harder to scale and application configuration changes often require restarting the Server. Organizing via separate Context descriptors is usually easier to maintain. Before choosing a declaration method, verify the deployment and context path rules for your Tomcat version.

Items that can live in a Context include:

- Resource and ResourceLink for JNDI.
- Application-scoped Realm or Valve.
- WatchedResource to monitor descriptors that trigger reloads.
- Manager and session configuration.
- Loader and Resources for class/resource loading.
- Parameter, Environment, and Servlet container application settings.

Do not declare the same Context twice through different deployment mechanisms. Duplicate context paths or duplicate docBase values can cause deployment errors, unexpected application selection, or confusing warning logs.

## 9. GlobalNamingResources, Realm, and Shared Resources

GlobalNamingResources is the section for declaring Server-wide JNDI resources. An application can access a global resource via a ResourceLink in its Context.

Example global resource declaration:

```xml
<Server port="-1">
    <GlobalNamingResources>
        <Resource
            name="jdbc/OrdersDB"
            auth="Container"
            type="javax.sql.DataSource"
            factory="org.apache.tomcat.jdbc.pool.DataSourceFactory"
            driverClassName="org.postgresql.Driver"
            url="jdbc:postgresql://db.internal:5432/orders"
            username="orders_app"
            password="${orders.db.password}"
            maxActive="50"
            maxIdle="10"
            maxWait="10000" />
    </GlobalNamingResources>

    <!-- Service -->
</Server>
```

The example above illustrates Resource structure; factory, pool attributes, and API types must be verified against the Tomcat version, pool implementation, and JDBC driver. Passwords should be supplied through a proper secrets mechanism and not committed to the repository.

In Context, ResourceLink maps the global resource into the application's namespace:

```xml
<Context>
    <ResourceLink
        name="jdbc/OrdersDB"
        global="jdbc/OrdersDB"
        type="javax.sql.DataSource" />
</Context>
```

Realm is the authentication and authorization component at the Container layer. A Realm can be declared at the Engine, Host, or Context level depending on the desired scope. For example, UserDatabaseRealm references a global user resource. Distinguish Tomcat's Realm from the login system implemented by the application itself.

## 10. Combined server.xml Example

The following example combines a Listener, global JNDI resource, Executor, two Connectors, Engine, Realm, and Host. This is an illustrative configuration for reading the structure; replace hostnames, ports, paths, and secrets with your environment's values.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<Server port="-1">

    <Listener className="org.apache.catalina.startup.VersionLoggerListener" />

    <GlobalNamingResources>
        <Resource
            name="UserDatabase"
            auth="Container"
            type="org.apache.catalina.UserDatabase"
            factory="org.apache.catalina.users.MemoryUserDatabaseFactory"
            pathname="conf/tomcat-users.xml" />
    </GlobalNamingResources>

    <Service name="Catalina">

        <Executor
            name="tomcatThreadPool"
            namePrefix="catalina-exec-"
            maxThreads="200"
            minSpareThreads="20" />

        <Connector
            port="8080"
            protocol="org.apache.coyote.http11.Http11NioProtocol"
            executor="tomcatThreadPool"
            connectionTimeout="20000"
            maxConnections="10000"
            acceptCount="100"
            redirectPort="8443" />

        <Connector
            port="8443"
            protocol="org.apache.coyote.http11.Http11NioProtocol"
            SSLEnabled="true">
            <SSLHostConfig>
                <Certificate
                    certificateKeystoreFile="${catalina.base}/conf/server.p12"
                    certificateKeystorePassword="${keystore.password}"
                    type="RSA" />
            </SSLHostConfig>
        </Connector>

        <Engine name="Catalina" defaultHost="app.example.com">

            <Realm
                className="org.apache.catalina.realm.UserDatabaseRealm"
                resourceName="UserDatabase" />

            <Host
                name="app.example.com"
                appBase="webapps"
                unpackWARs="true"
                autoDeploy="false"
                deployOnStartup="true">

                <Alias>www.app.example.com</Alias>

                <Valve
                    className="org.apache.catalina.valves.AccessLogValve"
                    directory="logs"
                    prefix="app_access_log"
                    suffix=".txt"
                    pattern="%h %t &quot;%r&quot; %s %b %D" />
            </Host>
        </Engine>
    </Service>
</Server>
```

Items to verify before using the example:

- Resource and Realm must match the actual authentication mechanism.
- The HTTPS Connector must have a keystore and password supplied through a secure mechanism.
- If using a dedicated Executor, tune the pool on the Executor and measure under real load.
- The Host must match `defaultHost`; DNS or the proxy must route the hostname properly.
- `appBase` must exist, have appropriate read permissions, and contain the right artifacts.
- `autoDeploy=false` is an illustrative choice for a controlled deployment workflow; ensure applications are deployed by another mechanism before serving requests.

## 11. Configuration Organization and Maintenance Rules

Tomcat configuration should be separated by scope for readability and to reduce risk during changes:

| Scope | Common configuration location | Examples |
|---|---|---|
| Server lifecycle | server.xml | Server, Listener |
| Connections and routing | server.xml | Service, Connector, Engine, Host |
| Container-level policies | server.xml or corresponding descriptor | Valve, Realm |
| Shared JNDI resources | server.xml | GlobalNamingResources |
| Per-application configuration | Context descriptor | ResourceLink, WatchedResource, Context |
| Web deployment metadata | WAR | WEB-INF/web.xml, application classes and resources |
| Application configuration | Per application mechanism | Environment, external config, secrets |

Maintenance principles:

- Keep server.xml under controlled configuration management and save a backup before making changes.
- Do not place database passwords, private keys, or secrets directly into Git.
- Use explicit paths and verify how Tomcat resolves relative paths against CATALINA_BASE.
- Set file permissions on configuration files and keystores following the principle of least privilege.
- Keep the shutdown port and internal management ports away from untrusted networks.
- Bind Connectors only on required interfaces; use firewalls to restrict access sources.
- Enable AJP only when needed and restrict connections at the network layer.
- Synchronize configuration across instances via a release process, while keeping ports, logs, and CATALINA_BASE separate.
- Read the documentation for the exact Tomcat version before using new attributes or migrating configuration.

## 12. Safe Workflow for Modifying server.xml

Changes to server.xml can affect the entire Tomcat instance. A small error in XML structure or class name can prevent the server from starting, while Connector changes can disrupt all traffic on that port.

Recommended workflow:

1. Identify the running instance, PID, CATALINA_HOME, CATALINA_BASE, and actual server.xml path.
2. Read the current configuration and identify the elements to change, along with which Service/Connector/Engine/Host is affected.
3. Back up the configuration file and record values before the change.
4. Edit a clearly targeted group of attributes; avoid changing ports, thread pools, deployment settings, and TLS simultaneously without a verification plan.
5. Verify well-formed XML using an appropriate parser. Valid XML does not guarantee Tomcat accepts every class or attribute.
6. Start/restart the instance following operational procedures and read startup logs for parsing, port binding, class loading, deployment, or TLS errors.
7. Check listening ports, hit HTTP/HTTPS endpoints, verify hostnames, certificates, and access logs.
8. Monitor thread pools, connection counts, latency, error rates, heap, and CPU after the change.
9. If startup or smoke tests fail, restore the backed-up configuration and verify the instance recovers.

Do not edit production configuration directly without a rollback path. For port changes, check firewalls, load balancers, health checks, and service discovery at the same time.

## 13. Troubleshooting Server Structure Configuration

| Symptom | Common cause | Inspection direction |
|---|---|---|
| Tomcat fails to start with XML error | Missing closing tag, invalid attribute syntax, invalid nesting | Read the error line in catalina log, validate XML |
| Address already in use | Connector port or shutdown port already used by another process | Check PID and listening sockets, change port or stop the right process |
| No requests reach the application | Connector bound to wrong interface, firewall, or proxy routing error | Check bind address, port, firewall, health check |
| Default host does not exist | `defaultHost` does not match a declared Host name | Check Engine and Hosts |
| Application does not deploy | Wrong `appBase`, WAR, Context path, or filesystem permissions | Check deploy logs, artifact, and read/write permissions |
| Cannot use JNDI resource | Missing Resource, wrong ResourceLink name, or factory/driver cannot be loaded | Check GlobalNamingResources, Context descriptor, and classpath |
| HTTPS fails to start | Wrong keystore, missing password, unreadable certificate, or wrong SSLHostConfig | Check startup log, file, permissions, and certificate configuration |
| Client IP is always proxy IP | Missing or misconfigured RemoteIpValve/proxy metadata | Verify headers and trusted proxy |
| Thread pool saturated | Workers held by I/O, database, or locks | Take thread dumps, measure dependencies, and check Executor |
| One instance affects another | Overlapping ports, base directory, or unintended shared resources | Check each CATALINA_BASE, port, and process |

When errors appear after modifying configuration, read the first startup log entry with the root cause rather than looking only at the final error message. A class-not-found error may stem from a missing library; a bind error may mean the port is already taken; a deployment error may stem from the application itself rather than the Server structure.

## 14. Pre-Production Configuration Checklist

- [ ] Confirm the exact CATALINA_HOME, CATALINA_BASE, and server.xml of the instance.
- [ ] Verify the Server → Service → Connector/Engine → Host relationships.
- [ ] Confirm `defaultHost` and the hostnames forwarded by proxy/DNS.
- [ ] Set bind addresses and firewall rules according to the required access scope.
- [ ] Set Executor, `maxConnections`, and `acceptCount` based on load testing.
- [ ] Verify the shutdown port and AJP are not exposed to untrusted networks.
- [ ] Verify TLS, certificate chain, hostname, and keystore read permissions.
- [ ] Check GlobalNamingResources, ResourceLink, and connection pools.
- [ ] Separate per-application configuration into appropriate Context descriptors.
- [ ] Enable access logs and manage rotation and retention.
- [ ] Save a backup of the configuration before changes and establish a rollback procedure.
- [ ] Check startup logs, HTTP/HTTPS endpoints, and metrics after deployment.

server.xml is the structural blueprint of a Tomcat instance. Server manages lifecycle; Service groups Connectors with an Engine; Connectors accept connections; Engine routes to Hosts; Hosts manage Contexts and applications. By placing each configuration at the right level and checking the relationships between them, administrators can scale server structure, protect connection ports, and operate multiple applications in a controlled manner.
