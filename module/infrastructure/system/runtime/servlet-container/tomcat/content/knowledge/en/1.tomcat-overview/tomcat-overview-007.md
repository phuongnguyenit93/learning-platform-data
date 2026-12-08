# One Tomcat serving multiple applications vs. one application running across multiple instances

Apache Tomcat can host multiple web applications within the same process, and conversely a single application can be deployed across multiple independent Tomcat instances. These two layouts address different needs: the first consolidates multiple applications into one runtime; the second replicates the runtime of a single application to increase serving capacity, isolate faults, and deploy node by node.

To choose the right model, distinguish three concepts: a **Tomcat installation** is the Tomcat binary distribution, a **Tomcat instance** is a running runtime with its own configuration and resources, and a **web application** is an application managed by Tomcat as a `Context`. One Tomcat instance can contain multiple `Context`s; conversely, the same application can appear across multiple Tomcat instances.

## 1. Deployment structure in Tomcat

Tomcat receives connections through a `Connector`, passes requests through `Engine` and `Host`, and routes them to the matching `Context`. A typical hierarchy looks like this:

```text
Server
└── Service
    ├── Connector (HTTP/HTTPS)
    └── Engine
        └── Host (e.g. localhost or app.example.com)
            ├── Context /catalog
            ├── Context /orders
            └── Context /admin
```

- `Server` is the root object managing the entire Tomcat runtime.
- `Service` connects a group of `Connector`s to one `Engine`.
- `Connector` listens on a network port and accepts protocols such as HTTP or HTTPS.
- `Engine` processes requests; inside an Engine there may be one or more `Host`s.
- `Host` represents a virtual host, typically selected by the hostname in the HTTP request.
- `Context` represents a web application. A Context has its own path, lifecycle, and web environment.

Within a single `Host`, each Context must have a unique context path. For instance, `/catalog` and `/orders` can coexist, whereas two applications cannot simultaneously occupy `/orders` in the same Host. The `ROOT` application uses an empty context path and is typically accessed at `/`.

## 2. One Tomcat serving multiple applications

This is the model of deploying multiple WARs inside one Tomcat instance. For example, one server might run `catalog.war`, `orders.war`, and `admin.war` in the same `webapps` directory:

```text
$CATALINA_BASE/
├── conf/
│   └── server.xml
├── webapps/
│   ├── catalog.war  -> Context /catalog
│   ├── orders.war   -> Context /orders
│   └── admin.war    -> Context /admin
├── logs/
├── temp/
└── work/
```

When auto-deployment is enabled, Tomcat detects WARs in `appBase` (commonly `webapps` by default) and creates Contexts based on application names. For instance, `orders.war` is typically deployed at `/orders`. Contexts can also be configured via individual descriptors in `conf/<Engine>/<Host>/`, though you should standardize on one deployment management approach to avoid duplicate or hard-to-trace configurations.

When the request `GET /orders/123` arrives at the HTTP port, the Connector accepts the request, the Engine selects the Host, and then Tomcat finds Context `/orders` and passes the request to that application's pipeline. Servlet mappings inside the application then pick the matching servlet. The `/catalog` and `/admin` applications are routed by the same mechanism.

Each Context has its own `ServletContext`, configuration, listeners, servlets, session manager, and web application classloader. Consequently, applications can keep libraries in `WEB-INF/lib` and maintain separate configurations without bundling everything into a single WAR. JNDI can also supply DataSources or resources per application according to Context configuration.

However, the applications still share the Tomcat JVM process. They share the heap, garbage collector, CPU, OS resources, Connectors, thread pools, and many server-level resources. If one application spawns too many threads, consumes excessive memory, or puts heavy load on the database, the remaining applications can be impacted. A fatal JVM crash also brings down all applications in that instance simultaneously.

Separate classloaders help reduce library conflicts across web applications, but they do not create a strong security boundary. Applications remain in the same JVM under the same OS process privileges. Putting two untrusted tenants or untrusted applications into two Contexts should not be treated as a secure isolation mechanism.

**When to use:** applications with the same trust level, similar operational needs, moderate traffic, and willingness to share the Tomcat lifecycle. This model is simple when managing a single runtime, one set of Connectors, and one monitoring target.

## 3. One application running on multiple Tomcat instances

When you need to serve more requests, increase availability, or limit blast radius when a node fails, the same application version can be deployed across multiple Tomcat instances. Each instance runs in its own JVM process with its own configuration and runtime resources. A load balancer or reverse proxy distributes requests across nodes:

```mermaid
flowchart TB
    U[Client] --> LB[Load balancer / Reverse proxy]
    LB --> T1[Tomcat instance A<br/>App /orders]
    LB --> T2[Tomcat instance B<br/>App /orders]
    LB --> T3[Tomcat instance C<br/>App /orders]
    T1 --> DB[(Shared database)]
    T2 --> DB
    T3 --> DB
    T1 --> S[(Session store / shared storage)]
    T2 --> S
    T3 --> S
```

Instances typically run the same artifact and the same application configuration version. For instance, three nodes all deploy `orders.war` at context path `/orders`. From the client's perspective, the application still has one service address; the load balancer chooses an appropriate backend for each request.

Each instance has its own JVM, heap, garbage collector, classloader, thread pool, Connectors, and application lifecycle. If instance A's JVM stops, instances B and C can keep serving if the load balancer removes A from the backend pool. This model also supports rolling deployments: drain one node from traffic, update the application, verify health, and bring the node back into rotation.

### 3.1. Multiple instances do not automatically share state

Independent instances do not automatically share HTTP sessions, in-memory caches, uploaded files, or data stored on local disks. One request may land on instance A while the next lands on instance B. If the application stores login state or shopping carts only in A's memory, B may not know that state.

Several approaches address this:

- **Stateless design:** every request carries all needed context; business state is stored in a shared database or service. This is usually the easiest path to scale.
- **Shared session store:** store sessions in an external system accessible by all instances. Verify consistency, session expiration, and fault tolerance of the store.
- **Tomcat session replication:** configure a cluster to replicate sessions across nodes. This requires network design, cluster configuration, and verification that session attributes are serializable; it does not happen automatically just by running multiple Tomcats.
- **Sticky sessions:** the load balancer tries to route a given client to the same backend. This can reduce session-synchronization needs, but does not replace durable storage. When a node fails or a client switches backends, local sessions can be lost.

Uploaded files also need shared storage such as object storage or a shared filesystem if subsequent requests can hit another node. Local caches remain useful for performance, provided you accept per-instance cache copies and have an expiration or refresh strategy.

### 3.2. Calculating resources by instance count

Multiplying instances also multiplies certain configuration limits. If each instance has a database connection pool max of 40 connections and you deploy 4 instances, total maximum connections can reach roughly 160, excluding other applications or processes. Calculate total pool capacity across all backends so you do not overload the database.

Similarly, each JVM needs its own heap and native memory; each instance has its own thread pool and logs. Increasing instances can improve parallelism while host resources remain available, yet it can also increase context switching, memory pressure, connection counts, and operational overhead. Measure real traffic and check CPU, RAM, file descriptors, threads, and database limits before adding nodes.

## 4. Running multiple Tomcat instances on the same machine

Multiple instances do not have to reside on separate physical hosts. You can share one Tomcat installation while creating multiple `CATALINA_BASE` directories. This separates each instance's configuration and runtime data.

- `CATALINA_HOME` points to the installation directory containing shared Tomcat binaries and libraries.
- `CATALINA_BASE` points to the configuration and data directory of a specific instance, typically containing `conf`, `logs`, `temp`, `webapps`, `work`, and optionally its own `bin/setenv.sh` or `lib`.

Example layout of two instances for the same application:

```text
/opt/apache-tomcat/          # Shared CATALINA_HOME
├── bin/
├── lib/
└── ...

/srv/tomcat/orders-a/        # Instance A CATALINA_BASE
├── conf/server.xml
├── webapps/orders.war
├── logs/
├── temp/
└── work/

/srv/tomcat/orders-b/        # Instance B CATALINA_BASE
├── conf/server.xml
├── webapps/orders.war
├── logs/
├── temp/
└── work/
```

They can be started sequentially on Linux as follows:

```bash
export CATALINA_HOME=/opt/apache-tomcat

export CATALINA_BASE=/srv/tomcat/orders-a
"$CATALINA_HOME/bin/startup.sh"

export CATALINA_BASE=/srv/tomcat/orders-b
"$CATALINA_HOME/bin/startup.sh"
```

Each `CATALINA_BASE` requires its own configuration. If two instances run on the same host, listening ports must differ. Example:

| Setting | Instance A | Instance B |
|---|---:|---:|
| Shutdown port (`Server port`) | 8005 | 8006 |
| HTTP Connector | 8080 | 8081 |
| HTTPS Connector (if enabled) | 8443 | 8444 |
| AJP Connector (if enabled) | 8009 | 8010 |

The HTTP Connector's `redirectPort` must point to that same instance's HTTPS port. The AJP port should be configured only if the architecture actually uses AJP; do not open unnecessary protocols or ports. Beyond ports, separate logs, temp directories, work directories, PID files, or process management so instances do not overwrite one another.

The example above creates two Tomcat processes on the same host. They have separate configurations and JVMs, yet still share the host's CPU, RAM, disk, and network. Therefore, this approach helps separate lifecycles or configurations, but does not provide host-level fault tolerance. For machine-level redundancy, place instances across separate hosts or failure domains.

## 5. The same application across multiple Contexts in one Tomcat

One setup easily confused with scale-out is deploying the same application codebase into multiple Contexts inside one Tomcat instance, such as `orders-a.war` at `/orders-a` and `orders-b.war` at `/orders-b`.

Each Context has its own sessions, web configuration, and classloader, so it can be used to test two configurations or serve user groups on distinct paths. However, both Contexts still run in the same JVM and share Connectors and thread pools. If the Tomcat process stops or the JVM runs out of memory, both are affected. This model does not provide the process isolation or scale-out capacity of two independent Tomcat instances.

When deploying this way, ensure context paths differ and configure resources appropriately per Context. If both Contexts connect to the same database, account for the combined connection pool total. If they share an external resource, review data conflicts and access permissions.

## 6. Comparing the two models

| Criterion | Multiple applications in one Tomcat | One application across multiple Tomcat instances |
|---|---|---|
| Deployment unit | Multiple Contexts/WARs | Multiple runtimes, each deploying the application |
| JVM process | Typically shares one JVM | Each instance has its own JVM |
| Connectors and thread pools | Shared at the Tomcat level | Each instance has its own configuration |
| Sessions | Separate per Context | Not automatically shared between instances |
| Load scaling | Bounded by a single runtime | Can add backends and distribute requests |
| Impact when JVM stops | All applications in the instance stop together | Traffic can continue on remaining healthy instances |
| Operations | Fewer runtimes to manage | Requires load balancer, health checks, and configuration sync |
| Best suited for | Mutually trusted applications, moderate load | Scale-out, rolling deployments, or process isolation |

## 7. Workflow for selecting and operating a model

Before deploying, answer the following questions:

1. Do the applications share the same trust level and can they share one JVM? If not, separate processes or containers.
2. Do they need to be upgraded, restarted, and scaled independently? If so, separate instances or at least separate deployment units.
3. Does the application store sessions, caches, or files in memory or on local disk? If running multiple instances, decide how state is shared or accept state loss when switching backends.
4. Do total connection pools, heap, threads, and file descriptor limits fit the planned instance count?
5. Does the load balancer have health checks, timeouts, connection limits, and unhealthy-backend eviction? Does the deployment workflow drain a node from traffic before restarting?

In production, monitor both individual instances and the overall service: request rate, latency, error rate, busy threads, queues, CPU, heap, garbage collection, database connections, sessions, and log disk usage. Logs from each instance must identify the host, instance, and application version so they can be correlated when requests traverse a load balancer.

When deploying multiple applications on one Tomcat, monitor resources at the JVM level and per Context where supported by tooling; set resource limits per application and prevent one application from exhausting threads or heap. When running multiple instances, verify health checks after startup, test stopping one backend, confirm requests continue to be served, and verify session behavior while switching backends.

## 8. Common misconceptions

- **Multiple WARs mean multiple Tomcats:** incorrect. Multiple WARs in the same `webapps` directory are typically multiple Contexts in one Tomcat instance and one JVM.
- **Each Context is a security boundary:** incorrect. Separate classloaders and web configs do not replace process-level or OS-level isolation.
- **Running the same WAR on multiple instances automatically syncs sessions:** incorrect. You need stateless design, a session store, cluster replication, or sticky sessions depending on requirements.
- **Using multiple `CATALINA_BASE` directories gives host redundancy:** insufficient. Instances on the same host still depend on the same hardware and OS.
- **Adding instances always makes the system faster:** incorrect if the bottleneck sits at the database, memory, I/O, or a shared service. Measure and sum resources before scaling out.
- **Multiple instances can share runtime directories:** do not do this. Each instance needs its own config, logs, temp, work, and appBase directories; otherwise processes can conflict or overwrite data.

## Conclusion

A single Tomcat instance fits serving multiple applications when they can share a JVM, Connectors, and operational lifecycle. Multiple Tomcat instances fit replicating the same application to distribute load, perform rolling deployments, and limit the blast radius of a process failure. The key decision hinges on isolation boundaries, application state, resource limits, and operational practices; the count of WAR files or deployment directories alone does not tell you how many independent runtimes a system has.
