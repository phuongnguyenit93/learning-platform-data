# How Tomcat, the JVM, and the operating system work together

Apache Tomcat is a servlet container that runs inside a Java process. When a web application receives a request, Tomcat orchestrates the servlet lifecycle and handles HTTP; the JVM executes Java code, manages memory and threads; the operating system provides CPU, virtual memory, network sockets, files, and resource access permissions. All three layers participate in a request, so an error or limit at any layer can surface as an application failure.

You can picture a Tomcat instance as a single Java process containing multiple Tomcat components and capable of serving multiple web applications. Each application has its own Context and classloader, yet they still share the JVM, CPU, memory limits, and process resources. This is an important point when deploying and operating Tomcat in production.

## 1. The three layers and each layer's responsibilities

| Component | Primary responsibility | Example resources or activities |
|---|---|---|
| Operating System (OS) | Manages processes, CPU scheduling, virtual memory, TCP/IP, files, and access permissions | PID, native threads, sockets, file descriptors, filesystem, container limits |
| JVM | Creates the Java execution environment, loads classes, performs JIT compilation, manages heap and garbage collection | Heap, Metaspace, code cache, thread stacks, GC, JIT |
| Tomcat | Receives and dispatches HTTP requests, manages web applications, and implements the Servlet API | Connector, Executor, Engine, Host, Context, Wrapper, Filter, Servlet, Session |

Tomcat does not manage the CPU directly or create its own operating system. It calls Java APIs; the JVM implements those APIs using its runtime and platform libraries; the JVM in turn uses OS services. For example, when the Connector opens an HTTP port, Tomcat asks the JVM to create a socket, and the OS creates the socket in the kernel and manages the corresponding TCP state.

A Tomcat process typically has the following relationships:

```mermaid
flowchart TB
    OS["Operating System<br/>CPU · RAM · TCP/IP · Filesystem"]
    JVM["Single JVM Process<br/>Heap · GC · JIT · Native threads"]
    TOMCAT["Apache Tomcat<br/>Catalina · Coyote · Connector"]
    APP1["Web application A<br/>Context + Webapp ClassLoader"]
    APP2["Web application B<br/>Context + Webapp ClassLoader"]
    OS --> JVM
    JVM --> TOMCAT
    TOMCAT --> APP1
    TOMCAT --> APP2
```

Two applications can be isolated in class namespaces and Context configuration, but they do not have a process boundary like two independent services. One application consuming excessive heap, CPU, or threads can affect the other application in the same Tomcat instance.

## 2. From startup command to Java process

When an administrator starts Tomcat via a service manager or script, the OS creates a Java process. On Linux, the process is often managed by systemd; on Windows, it can run as a Windows Service. Scripts such as `catalina.sh` or `catalina.bat` prepare environment variables and JVM arguments before invoking Java.

Common variables:

- `JAVA_HOME`: location of the JDK/JRE used to run Tomcat.
- `CATALINA_HOME`: Tomcat installation directory, typically containing `bin`, `lib`, and default files.
- `CATALINA_BASE`: configuration and data directory for an instance; useful when running multiple instances sharing a single installation.
- `CATALINA_OPTS`: JVM options intended for the Tomcat process, such as heap limits or enabling GC logging.
- `JAVA_OPTS`: Java options used by scripts across startup and several administrative commands; consider the scope of applicability before placing runtime-only flags here.

Once the Java process is running, Tomcat's `Bootstrap` class initializes Catalina. Catalina reads the server configuration, creates the Service and Engine, starts the Connectors, and then deploys configured web applications. When a WAR is deployed, Tomcat creates the corresponding Context, sets up the application's classloader, and initializes web components according to their lifecycles.

Simplified diagram:

```text
systemd / Windows Service
        |
        v
Java Process (PID)
        |
        v
JVM Initialization
        |
        v
Tomcat Bootstrap -> Catalina
        |
        +--> Service -> Connector
        |
        +--> Engine -> Host -> Context -> Wrapper
                                  |
                                  +--> Filter / Servlet
```

If Tomcat fails to start, determine which stage failed: the OS could not spawn the process, the JVM could not initialize, Tomcat could not read configuration, the Connector could not bind the port, or an application failed to deploy. A message saying "Tomcat failed to start" by itself does not pinpoint the failing layer.

## 3. How does an HTTP request travel through the three layers?

When a client sends a request to Tomcat, the general path is as follows:

1. The client sends TCP packets to the server's address and port.
2. The OS kernel handles TCP and routes the connection to the listening socket opened by the Connector.
3. Tomcat's Connector accepts the connection. With the NIO connector, the Acceptor accepts new connections and the Poller monitors I/O events on sockets.
4. When data is ready to process, Tomcat parses HTTP and uses a request-processing thread from the corresponding Executor or thread pool.
5. The request traverses the Container hierarchy: Engine → Host → Context → Wrapper. The Wrapper represents the mapped Servlet.
6. Filters execute in their configured chain, and then the Servlet processes the request and creates the response.
7. Tomcat writes the response through the Connector; the JVM calls socket APIs, and the OS kernel sends the data back to the client.

```mermaid
sequenceDiagram
    participant C as Client
    participant K as OS / TCP kernel
    participant N as Tomcat Connector
    participant E as Tomcat Container
    participant S as Servlet
    C->>K: TCP connection + HTTP bytes
    K->>N: Socket readable
    N->>N: Parse HTTP, dispatch request
    N->>E: Request / Response
    E->>S: Filter chain -> Servlet
    S-->>E: Response
    E-->>N: HTTP response
    N-->>K: Write socket
    K-->>C: TCP packets
```

This is a conceptual model. Detailed processing depends on the Connector, Tomcat version, Executor configuration, and connection state. With NIO, an idle connection waiting for data does not necessarily occupy a dedicated request thread for the entire wait duration. Even so, application processing still requires execution capacity and can be constrained by the thread pool.

### Connection limits are not synonymous

A Connector typically has several limits that must be distinguished:

- `maxConnections`: maximum number of concurrent connections managed by the Connector.
- `maxThreads`: maximum number of threads used to process requests when the Connector uses an internal thread pool.
- `acceptCount`: length of the queue for waiting connections when the connection limit is reached; the effective value is also influenced by the OS and socket backlog.
- `connectionTimeout`: wait timeout during certain phases of reading a request or establishing a connection depending on Connector configuration.

Illustrative configuration example:

```xml
<Connector
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxThreads="200"
    maxConnections="10000"
    acceptCount="100"
    connectionTimeout="20000" />
```

These numbers are example values, not default optimal settings for every system. Increasing `maxConnections` alone does not make the application faster; increasing `maxThreads` also does not fix slow database queries or saturated CPU.

## 4. Tomcat threads are scheduled by the OS

Tomcat's thread pool reuses threads to process requests. With standard platform threads, each Java thread is mapped by the JVM to a native thread scheduled by the OS. The OS decides when a thread runs on a CPU core, gets preempted, or moves into an I/O wait state.

This leads to several operational consequences:

- If requests wait too long for a database or external service, request-processing threads can be held in a waiting state. When many requests wait at the same time, the pool can be exhausted even while CPU remains idle.
- Setting too many threads causes the process to consume more stack memory and forces the OS to manage more native threads. Increased context switching can degrade efficiency.
- Setting too few threads leaves requests waiting to be dispatched even when the server still has spare capacity.
- If the workload is primarily CPU-bound, adding threads generally cannot increase throughput beyond available CPU capacity.

When investigating slow requests, examine busy threads, waiting threads, request processing time, CPU, and wait time at databases or dependent services together. A thread dump helps identify whether threads are running, blocked on locks, or waiting on I/O. Never look solely at thread count and conclude the pool needs to be increased.

## 5. JVM memory and OS process memory

The heap is the JVM memory region used to allocate most Java objects. `-Xms` sets initial heap size and `-Xmx` sets the maximum heap limit. The Garbage Collector reclaims unreferenced objects to reuse heap space.

However, total memory of a Tomcat process is not just the heap:

| Memory area | Used for |
|---|---|
| Java Heap | Objects, collections, session data, and most application data |
| Metaspace | Metadata of loaded classes |
| Code Cache | Machine code generated by the JIT compiler |
| Thread Stack | Per-thread stack space |
| Direct / Native Memory | Direct buffers, native libraries, and JVM internal structures |
| Other process memory | Mapped libraries, runtime structures, and memory allocated by application/native libraries |

Therefore, `-Xmx` is not the limit on the process's total RSS. If a container has a 3 GB memory limit and the JVM is configured with `-Xmx3g`, the process can still exceed the limit once Metaspace, thread stacks, direct buffers, and native memory are included. In that case, the OS or container runtime can terminate the process even before the heap is full.

A planning rule of thumb is:

```text
Process/container memory limit
  > Maximum heap
  + Metaspace and Code Cache
  + Thread stacks
  + Direct / Native memory
  + Auxiliary memory and headroom
```

Basic JVM option examples:

```sh
CATALINA_OPTS="$CATALINA_OPTS -Xms2g -Xmx2g"
CATALINA_OPTS="$CATALINA_OPTS -XX:+HeapDumpOnOutOfMemoryError"
CATALINA_OPTS="$CATALINA_OPTS -XX:HeapDumpPath=/var/log/tomcat/heapdump.hprof"
```

On JDKs supporting unified logging, GC logs can be enabled with `-Xlog:gc*` along with path and rotation settings matching your log retention policy. Logging syntax must be checked against the JDK version in use.

Distinguish two scenarios:

- `java.lang.OutOfMemoryError`: the JVM cannot allocate a required memory area, such as heap or Metaspace.
- Process killed by the OS/container for exceeding memory limits: the JVM may not have time to write a heap dump or Java log; on Linux, an OOM kill status is typically visible in kernel or container runtime logs.

When diagnosing, compare heap usage, GC, Metaspace, direct memory, thread count, and RSS/container memory. Increase `-Xmx` only when actual memory limits allow it and evidence shows heap is the cause.

## 6. Classloaders, WARs, and boundaries between applications

Tomcat uses classloaders to load classes and resources of web applications. Each Context typically has its own Webapp ClassLoader; shared libraries can be placed at the Common level or corresponding configured locations. This mechanism allows applications to use different library versions inside the same Tomcat, within the bounds of delegation rules and core platform classes.

When deploying a WAR, Tomcat reads the file from the filesystem, may unpack the WAR into the application directory, and then loads classes and resources according to configuration. The OS still enforces read/write permissions, disk space, and file limits. An unreadable WAR may be a filesystem permission, path, or disk-space error rather than a Servlet error.

Separate classloaders do not mean complete isolation. Applications still share heap, CPU, process, and many runtime resources. Certain situations can retain an old classloader after undeployment, such as application-created threads that are not stopped, `ThreadLocal` variables holding references to application objects, or libraries registering global callbacks/listeners without unregistering them. When this happens, Metaspace can grow across repeated redeployments.

## 7. Sessions, JNDI, and external resources

HTTP sessions are typically managed by Tomcat in JVM memory according to application configuration. Large numbers of sessions or storing heavy objects increases heap usage and GC overhead. If persistence or clustering is enabled, session data may also be written to the filesystem or exchanged with external components. Evaluate session size, expiration time, and storage approach.

JNDI allows applications to look up configured resources, most commonly a `DataSource`. Tomcat can create a database connection pool and expose the resource via JNDI. Even though the pool is managed by Tomcat, each connection still consumes sockets and resources at the OS level, and the database must allocate a corresponding connection.

If the pool is set too large, the database can become overloaded or hit connection limits. If the pool is too small, requests have to wait for connections even while Tomcat still has available threads. Therefore, monitor simultaneously:

- Active, idle, and waiting connections in the pool.
- Connection borrow time and query execution time.
- Connection limits on the database side.
- Threads waiting to acquire a connection in thread dumps.

## 8. Where does TLS fit in the model?

When configuring HTTPS directly on Tomcat, the Connector accepts TLS connections and performs the handshake, encryption, and decryption before passing the HTTP request to the Container. TLS processing consumes CPU, memory, and sockets of the process; cryptographic implementation depends on JSSE or the implementation supported and enabled in Tomcat.

Certificates, private keys, and Connector configuration must be readable by the process with proper permissions. Errors with certificates, trust chains, aliases, or file permissions can prevent HTTPS from starting or cause handshakes to fail. If TLS is terminated at a reverse proxy/load balancer, identify the real TLS boundary so you do not misdiagnose issues between the proxy and Tomcat.

## 9. Logging, monitoring, and layered diagnostics

A production system should combine application logs, Tomcat logs, JVM logs, and OS metrics. Each source answers a different set of questions:

| Source | Questions to answer |
|---|---|
| Access log | Which requests are slow, which status codes are rising, which endpoints receive high traffic? |
| Catalina / application log | What errors are Tomcat or the application reporting, and at what timestamps did they occur? |
| GC log / JFR | Is GC frequent or prolonged, and where are allocations and CPU consumed? |
| Thread dump | Which threads are running, blocked, deadlocked, or waiting on which resources? |
| OS metrics | Are CPU, RSS, disk I/O, sockets, file descriptors, or resource limits abnormal? |

Common tools:

- `jcmd`: inspect JVM details, capture thread dumps, heap information, or record JFR depending on command and JDK.
- `jstack`: capture thread dumps to inspect thread states.
- `jstat`: observe GC and heap statistics.
- `top`, `ps`, `free`, `vmstat`, `iostat`: check processes, CPU, memory, and I/O on Linux.
- `ss`, `lsof`: check sockets and file descriptors on Linux.
- `journalctl`: read logs for services managed by systemd.

On Windows, use Task Manager, Resource Monitor, Event Viewer, and the corresponding JVM diagnostic tools. Exact command names and required permissions depend on the OS, JDK, and Tomcat packaging.

### Matching symptoms to likely layers

| Symptom | First place to inspect |
|---|---|
| Cannot connect to Tomcat port | Java process, Connector bind address/port, firewall, and listening socket |
| Increasing request wait time, low CPU | Thread pool, thread dump, database pool, I/O, and dependent services |
| Sustained high Java process CPU | Thread dump, JFR, application loops, data processing, and GC |
| Frequent GC or long pauses | Heap allocation, object retention, sessions, caches, and heap dump |
| Process OOM killed | Container/OS limits, RSS, max heap, Metaspace, direct memory, and thread stacks |
| "Too many open files" error | File descriptor limit, unclosed sockets, log/file handles, and connection count |
| Deployment or log reading fails | Filesystem permissions, owner/group, paths, disk space |
| HTTPS handshake fails | Certificates, hostname, trust chain, TLS protocol/ciphers, and Connector config |

For example, if users see HTTP 503, do not increase `maxThreads` by default. Determine whether requests are rejected due to connection limits, thread pool saturation, the application explicitly returning 503, or the reverse proxy failing to get a response. Access logs, Tomcat logs, thread pool metrics, and socket states will help narrow it down.

## 10. Safe operational and tuning workflow

When modifying production Tomcat configuration, follow a measurable sequence:

1. Record a baseline: throughput, p95/p99 latency, error rate, CPU, RSS, heap, GC, thread count, connection count, and connection pool status.
2. Identify the limit being hit: CPU, heap, native memory, thread pool, sockets, file descriptors, disk, or database.
3. Change only the relevant group of parameters. For example, adjust the thread pool only after understanding processing time and I/O wait time.
4. Check the total process memory budget before increasing heap or thread counts.
5. Deploy changes in an observable environment, track the same baseline metrics, and prepare a rollback to the previous configuration.
6. Compare logs and metrics after the change; keep the new configuration when results improve without creating pressure on another layer.

Short checklist before taking Tomcat into production:

- Run Tomcat under a service account with the minimum required privileges.
- Clearly define JDK, `CATALINA_HOME`, `CATALINA_BASE`, and service management.
- Size heap appropriately for the machine or container RAM limit, leaving room for native memory.
- Configure Connector, thread pool, and connection pool based on measured load.
- Manage certificates, private keys, and file read permissions securely.
- Enable access logs, application logs, and GC logs with rotation/retention policies.
- Track metrics for requests, threads, connections, heap, GC, CPU, RSS, and filesystem.
- Verify deploy/undeploy behavior, graceful shutdown, configuration backup, and recovery.

When you understand the boundaries between Tomcat, the JVM, and the OS, incident investigation becomes systematic: Tomcat tells you how requests are dispatched, the JVM tells you how Java code and memory behave, and the OS tells you whether the process has enough CPU, RAM, sockets, and permissions to keep serving.
