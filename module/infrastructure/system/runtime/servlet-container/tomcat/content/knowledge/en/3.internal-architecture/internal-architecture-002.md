# Service and the Relationship Between Connector and Engine

In Tomcat, `Service` is the component that pairs an `Engine` with one or more `Connector` instances. A Connector accepts network connections and handles protocols such as HTTP; an Engine receives the request passed into the container and routes it to the corresponding virtual host, web application, and servlet. Service maintains the link between the two sides so that a single Engine can serve applications across multiple ports or connection types.

This relationship is fundamental for reading and designing `server.xml`. If someone mistakenly thinks the Connector selects the servlet, or believes every Connector requires its own Engine, the configuration becomes hard to scale and debugging often starts at the wrong layer. This lesson belongs to the `RUNTIME_SERVLET_CONTAINER_TOMCAT` module, where we explore Tomcat's architecture and operations from connectors, servlet lifecycle, classloaders, and WARs to sessions, JNDI, TLS, logging, monitoring, performance, and production troubleshooting.

## 1. Overview of the Component Tree

Tomcat organizes its core components in a hierarchical structure. At the level needed to understand the Connector–Engine relationship, the configuration tree looks like this:

```text
Server
├── Service "Catalina"
│   ├── Connector :8080 (HTTP)
│   ├── Connector :8443 (HTTPS)
│   └── Engine "Catalina"
│       ├── Host "localhost"
│       │   ├── Context "/app-a"
│       │   │   └── Wrapper -> Servlet
│       │   └── Context "/app-b"
│       │       └── Wrapper -> Servlet
│       └── Host "shop.example.test"
│           └── Context "/"
└── Service "Internal"
    ├── Connector :9080 (Internal HTTP)
    └── Engine "InternalEngine"
        └── Host ...
```

The diagram illustrates a configuration with two Services. Service `Catalina` has two Connectors both feeding requests to a single Engine; Service `Internal` has its own Connector and Engine. Names, ports, and counts in the diagram are design examples only.

| Component | Primary Responsibility | Not Primarily Responsible For |
|---|---|---|
| `Server` | Root of the Tomcat configuration; manages Services and overall lifecycle | Parsing HTTP or selecting servlets for individual requests |
| `Service` | Pairs an Engine with the Connectors belonging to that Service | Parsing URLs itself or executing servlets |
| `Connector` | Opens network endpoints, handles protocols, and passes requests into the container | Selecting the final web application and servlet |
| `Engine` | Top-level entry point of Catalina; routes requests to a Host | Accepting TCP sockets and decrypting TLS |
| `Host` | Represents a virtual host; selects Context by host and context path | Managing network listeners |
| `Context` | Represents a web application | Listening on its own HTTP port |
| `Wrapper` | Represents a servlet inside a Context | Managing TCP connections |

In a typical configuration, one Tomcat process has one top-level Server and one or more Services. One Service has exactly one Engine along with one or more Connectors. Connectors within the same Service share that Engine.

## 2. Server and Service: Management Scope

### 2.1. Server is the root of a Tomcat configuration

`Server` is the highest-level component in the Catalina model. It contains Services and manages their lifecycles. In a standard standalone Tomcat installation, `server.xml` defines one Server for the running instance.

Example root element:

```xml
<Server port="8005" shutdown="SHUTDOWN">
    <!-- Listener, GlobalNamingResources, Service ... -->
</Server>
```

The `port` attribute in the example is the traditional shutdown port, not an application HTTP port. If the shutdown port is enabled, it must be protected from untrusted network access; depending on the version and deployment method, an organization may configure Tomcat to disable this mechanism. Do not confuse this port with port `8080` of an HTTP Connector.

Server is also where certain instance-wide components are placed, such as Listeners or `GlobalNamingResources`. Consequently, changes at the Server level can affect multiple Services within the same instance.

### 2.2. Service is the boundary pairing Connector with Engine

A Service groups Connectors that share the same container-level processing entry point, which is a single Engine. Service does not create an extra URL routing layer of its own; it defines which network inputs deliver requests to which Engine.

You can picture a Service as a cluster of inputs feeding a processor:

```text
             Service "Catalina"
      ┌──────────────┼──────────────┐
      │              │              │
  HTTP :8080    HTTPS :8443    HTTP/2 over TLS
      │              │              │
      └──────────────┴──────────────┘
                     │
               Engine "Catalina"
                     │
             Host -> Context -> Servlet
```

Two Connectors may differ in port, protocol, TLS settings, or connection attributes while still serving the same set of web applications through the shared Engine. This is why you generally do not need to create a separate Engine just to open an HTTPS port for an application already running on HTTP.

Service also manages the lifecycle of the Engine and Connectors it owns. When the Service starts, its components are initialized in sequence so the container is ready before accepting requests. When stopping, connection acceptors are closed and processing components are shut down according to the container lifecycle.

## 3. What Does the Connector Do Before a Request Reaches the Engine?

The Connector is the bridge between the network and Catalina. A Connector is configured with a listening port, protocol, connection handling mode, timeouts, and resource limits. For instance, an HTTP Connector typically uses a Coyote protocol handler to process HTTP/1.1; HTTP/2 configuration can add HTTP/2 support depending on the Tomcat version and TLS conditions.

### 3.1. Processing steps on the Connector side

Conceptually, a request passes through a Connector in these steps:

1. The Endpoint opens a socket on the configured address and port, then accepts connections from clients or reverse proxies.
2. The protocol handler reads data from the connection. For HTTP, it parses the request line or frames, headers, and body according to the protocol.
3. TLS configuration, if present, performs the handshake and decrypts data before HTTP processing at the upper layer.
4. Connector/Coyote creates internal request and response representations.
5. The Adapter connects Coyote to Catalina, passing the request into the Engine of the Service containing the Connector.

With the NIO connector, Tomcat can use an Acceptor to accept connections and a Poller to monitor non-blocking I/O state. Requests are then processed by appropriate execution threads. Exact thread and endpoint details vary by protocol handler, Tomcat version, and configuration; do not assume that each connection always occupies one thread for its entire lifetime.

```mermaid
sequenceDiagram
    participant Client
    participant Endpoint as Connector Endpoint
    participant Coyote as Protocol Handler / Coyote
    participant Adapter as Coyote Adapter
    participant Engine as Catalina Engine
    Client->>Endpoint: TCP connection
    Endpoint->>Coyote: Socket / byte stream
    Coyote->>Coyote: TLS and HTTP parsing
    Coyote->>Adapter: Internal Request / Response
    Adapter->>Engine: Pass request into container
    Engine-->>Adapter: Processing result
    Adapter-->>Coyote: Response
    Coyote-->>Client: HTTP response
```

The diagram focuses on the main path. In practice, there may be proxies, network filters, asynchronous processing, multiple reads/writes, and Pipeline layers inside Catalina.

### 3.2. Common Connector configurations

Example HTTP Connector:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000"
    redirectPort="8443" />
```

Notable attributes:

| Attribute | Meaning |
|---|---|
| `port` | Port on which the Connector listens; `address` can be used to restrict the bind address |
| `protocol` | Protocol handler, such as HTTP/1.1 NIO or an appropriate HTTP/2 configuration |
| `connectionTimeout` | Wait time for connection/request reading according to Connector and version semantics |
| `redirectPort` | Target HTTPS port used when an application's security constraint requires a transport guarantee |
| `maxConnections` | Limit on connections handled/held by the endpoint |
| `acceptCount` | Size of the queue for incoming connections waiting when the processing limit is reached |
| `maxThreads` | Limit on request-processing threads when the Connector uses its internal executor |

`redirectPort` does not mean every HTTP request is automatically redirected to HTTPS. It is used when processing security constraints that require a secure transport channel. Redirecting all HTTP traffic to HTTPS is usually configured at a reverse proxy or via an appropriate application policy.

Default values and supported attributes can vary between Tomcat versions or Connector types. Check the documentation for your exact version before applying configurations to production.

## 4. Engine Receives Requests and Routes to Host

Engine is the highest entry point of the Container tree in Catalina. After receiving a request from a Connector via the Adapter, Engine uses request information to pick the matching Host, usually based on the server name in the HTTP `Host` header and the default virtual host configuration.

Example Engine:

```xml
<Engine name="Catalina" defaultHost="localhost">
    <Host name="localhost" appBase="webapps" />
    <Host name="shop.example.test" appBase="shop-apps" />
</Engine>
```

If a request has Host `shop.example.test`, Engine finds the corresponding Host. If no Host matches, Engine uses the configured `defaultHost`. Then Host selects Context based on context path; Context further selects Wrapper/servlet based on servlet mapping.

Container-layer routing flow can be summarized as:

```text
Connector
   |
   v
Service -> Engine
             |
             v
          Host (virtual host)
             |
             v
          Context (web application)
             |
             v
          Wrapper (Servlet)
```

Engine does not open TCP ports and does not decrypt TLS itself. Those tasks belong to the Connector and related network components. Conversely, the Connector does not choose a servlet based on URL; choosing Host, Context, and Wrapper belongs to Catalina's Container tree.

### 4.1. Host header and TLS SNI occur at two different moments

When HTTPS is used, distinguish between TLS certificate selection and HTTP virtual host selection:

- SNI (Server Name Indication) is sent during the TLS handshake so the server selects the TLS configuration/certificate matching the domain name before the HTTP request is decrypted.
- The HTTP `Host` header resides inside the HTTP request after the TLS connection is established; Engine uses this information to select the Host in the Catalina tree.

The two names are usually identical but serve two different steps. Both `SSLHostConfig` and the Engine's Host configuration must align with the domains the system serves.

## 5. One Service with Multiple Connectors: Use Cases

This is a common pattern when a group of applications needs to be accessed over multiple ports or protocols while still sharing a single Engine/Host/Context tree.

### 5.1. HTTP and HTTPS serving the same applications

A Service can have an HTTP Connector on port 8080 and an HTTPS Connector on port 8443. Both pass requests to the same Engine. An application at Context `/portal` can thus be accessed through both entry points, depending on network and security policies.

```xml
<Service name="Catalina">
    <Connector
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        connectionTimeout="20000"
        redirectPort="8443" />

    <Connector
        port="8443"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        SSLEnabled="true">
        <SSLHostConfig>
            <Certificate
                certificateKeystoreFile="${tomcat.keystore.path}"
                certificateKeystorePassword="${tomcat.keystore.password}" />
        </SSLHostConfig>
    </Connector>

    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps" />
    </Engine>
</Service>
```

This is a structural example, not a complete configuration for all versions. In practice, secrets must be supplied via the environment's secret management mechanism; never commit keystore passwords into `server.xml` or repositories. Verify TLS settings, certificate chains, protocols, and cipher suites against security policy.

### 5.2. Internal Connector and External Connector

An application may require a public endpoint behind a reverse proxy and an internal endpoint for health checks or administrative traffic. Multiple Connectors can be configured in the same Service if both endpoints genuinely need to enter the same Engine. When doing so:

- Use `address` or network policies/firewalls to restrict which addresses can connect.
- Do not treat a separate port as a security boundary if it still runs in the same process and shares the same application tree.
- Authenticate and authorize internal endpoints at the application or proxy layer.
- Ensure health checks do not inadvertently expose sensitive endpoints to the public network.

If the goal is strong workload or access isolation, consider separate processes or containers instead of simply adding another Connector.

## 6. Multiple Services in One Server

Tomcat allows a single Server to contain multiple Services. Each Service has its own Engine and its own Connectors. This pattern is useful when one instance needs multiple entry groups with distinct routing configurations or application sets.

Simplified example:

```xml
<Server port="-1">
    <Service name="Public">
        <Connector port="8080" protocol="HTTP/1.1" />
        <Engine name="PublicEngine" defaultHost="public.example.test">
            <Host name="public.example.test" appBase="public-apps" />
        </Engine>
    </Service>

    <Service name="Private">
        <Connector
            port="9080"
            address="127.0.0.1"
            protocol="HTTP/1.1" />
        <Engine name="PrivateEngine" defaultHost="localhost">
            <Host name="localhost" appBase="private-apps" />
        </Engine>
    </Service>
</Server>
```

This example illustrates two Services that are independent in terms of Connector–Engine wiring. Port `9080` is bound to loopback to accept only local connections on the machine; in production, still check network namespaces, proxies, and other access paths. `port="-1"` illustrates disabling the traditional shutdown port on Server; check support and exact configuration for your running version.

Multiple Services in one Server still share the same JVM process and process-level resources such as CPU, heap, garbage collector, and operating system. A critical failure in the process can affect every Service. Thus, Service organizes entry paths and Engine trees; it does not replace process/container-level isolation boundaries.

## 7. Distinguishing Three Commonly Confused Configuration Structures

| Requirement | Usually Suitable Structure | Reason |
|---|---|---|
| Same application accepting HTTP and HTTPS | One Service, multiple Connectors, one Engine | Multiple entry points share the same Host/Context tree |
| Endpoint groups needing separate application/virtual host trees | One Server, multiple Services; each Service has its own Engine | Separates Connector–Engine wiring and routing scope |
| Need isolation of failures, resources, or deployment schedules | Multiple Tomcat instances/processes/containers | Services in the same Server still share one JVM |

You do not need to create a new Service just to add a port. Nor should you create a new Connector trying to separate applications if the real requirement is process isolation. Start from the question: do requests need to enter the same application tree or a different tree, and at what level is an isolation boundary required?

## 8. Sequence for Tracing a Request When Debugging

When a request fails to reach the application or hits the wrong web application, tracing the layers in order narrows down the scope faster.

### Step 1: Check connection and Connector

- Are the bind address and port correct? Did the Connector initialize successfully?
- Is the client connecting directly or through a proxy/load balancer?
- Do firewalls, network policies, DNS, and routing allow the connection?
- Are the TLS handshake, certificate, SNI, and protocol appropriate?
- Are there port bind errors, protocol handler errors, or connection limit errors in the logs?

If TCP cannot be established, start at the network and Endpoint. If TCP succeeds but TLS fails, focus on the TLS Connector and certificate. If the connection succeeds but HTTP returns an error before entering the application, inspect the protocol handler, connection limits, and Tomcat logs.

### Step 2: Identify the right Service and Engine

Check which Service encloses the Connector in `server.xml`. That Connector only forwards requests to the Engine of that specific Service. You cannot assume a Connector can reach every Engine in the Server.

If a request arrives on the right port but reaches the wrong set of applications, check the Service–Connector–Engine wiring before editing servlet mappings.

### Step 3: Check Host and Context

- Does the `Host` header carry the right virtual host name?
- Does the Engine have an appropriate `defaultHost`?
- Is the corresponding Host declared and configured with the right `appBase`?
- Is the context path of the WAR or Context correct?
- Was the application deployed successfully?

### Step 4: Check servlet mapping and application

Once the request has entered the right Context, inspect servlet URL mappings, filters, security constraints, and application logic. At this point, the fault usually lies in a lower Catalina layer or in the application itself, not in the Connector.

### Step 5: Cross-check logs and metrics

Access logs help confirm which Connector received the request if the log format and topology are designed to distinguish them. Container logs show initialization errors for Service, Connector, Engine, Host, or Context. JMX/metrics help inspect threads, connections, request states, and resources. Correlate timestamps across the proxy, Tomcat, and the application to identify which layer stopped the request.

## 9. Common Configuration Mistakes and Misconceptions

**Creating two Connectors and expecting them to automatically serve two different sets of applications.** If both sit inside the same Service, they both route requests to the same Engine. To have a different Engine tree, you must design corresponding Services.

**Creating two Services just to get HTTP and HTTPS ports for the same application.** This is usually unnecessary; one Service with two Connectors is simpler if both entry points share an Engine.

**Thinking the Connector selects the servlet based on the URL.** The Connector handles connections and protocols. Engine, Host, Context, and Wrapper perform container-level routing.

**Thinking `redirectPort` automatically redirects all HTTP requests to HTTPS.** This attribute relates to the transport guarantee of security constraints. Full HTTP-to-HTTPS redirection should be configured explicitly at the proxy or application.

**Using multiple Services as a security isolation mechanism.** Multiple Services still share the JVM and process resources. Do not use them in place of a container/process boundary when strong isolation is required.

**Editing `server.xml` without verifying the actual configuration after restart.** XML may be malformed, a port may be occupied, or a Connector may fail to initialize. Always read startup logs and test requests against every endpoint after making changes.

## 10. Service and Connector Design Checklist

Before moving a configuration to production, verify:

- [ ] Each Service has exactly one Engine and its Connectors are clearly identified.
- [ ] Each Connector is placed inside the right Service and uses the right protocol handler.
- [ ] Ports, bind addresses, TLS, proxies, and forwarded headers are defined.
- [ ] `maxConnections`, `acceptCount`, threads/executor, and timeouts match expected load.
- [ ] `redirectPort` is properly understood for security constraints, not used in place of a global redirect policy.
- [ ] Engine has `defaultHost` and corresponding Hosts configured accurately.
- [ ] Context paths and servlet mappings have been tested across every Connector meant to serve them.
- [ ] Internal and administrative ports are restricted to trusted networks.
- [ ] Startup logs have been read, Connector/Engine status confirmed, and both HTTP and HTTPS tested.
- [ ] If strong isolation is needed, the architecture evaluates multiple processes or containers instead of just adding Services.

## 11. Conclusion

The most important relationship to remember is: **Service pairs one Engine with one or more Connectors**. A Connector accepts connections and processes protocols; an Engine receives requests from Connectors and feeds them into the Catalina tree to select Host, Context, and servlet. Consequently, a single Service can expose multiple entry points while sharing one application tree.

When application trees need to be separated, you can use multiple Services with separate Engines inside the same Server. When resource, fault, or deployment lifecycle isolation is needed, evaluate process/container boundaries. Understanding these three levels of choice makes Tomcat configurations easier to operate, easier to debug, and better suited for production requirements.
