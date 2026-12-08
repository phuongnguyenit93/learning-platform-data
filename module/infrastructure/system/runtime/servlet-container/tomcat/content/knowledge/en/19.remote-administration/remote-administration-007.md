# JMX and MBeans for Managing Tomcat

## 1. Lesson Objectives

Apache Tomcat is a Servlet container running inside the JVM. Alongside the Connectors, Engine, Hosts, Contexts, Servlets, Managers, and ThreadPools that process requests, Tomcat also publishes extensive management data via Java Management Extensions (JMX). Using JMX, operators can inspect request counts, processing times, thread utilization, session counts, JVM memory, and certain configuration states without adding endpoints to every WAR application.

However, JMX is not merely a metrics channel. Several MBeans expose writable attributes or operations that can alter system state. Therefore, **JMX connectivity—especially write/invoke privileges—must be treated as sensitive administrative access**, not ordinary dashboard viewing.

After this lesson, learners will be able to:

- Explain JMX, MBeans, `MBeanServer`, `ObjectName`, attributes, and operations.
- Distinguish standard JVM MXBeans from Catalina/Tomcat MBeans.
- Query Connector, request processor, session Manager, and JVM MBeans with appropriate tooling.
- Understand cumulative counters, gauges, and units to build unambiguous alerts.
- Connect locally for monitoring with JConsole and recognize when remote JMX/RMI is needed.
- Configure remote JMX with authentication, TLS, network restrictions, and dual RMI ports.
- Use the JMX Proxy Servlet in Tomcat Manager to read data over HTTP under controlled conditions.
- Know why `manager-jmx` differs from `manager-status` and why JMX Proxy carries high privilege/CSRF risks.
- Write a Java program to query MBeans via `JMXConnector` in read-only mode.
- Troubleshoot firewall/RMI stub issues, authentication, SSL trust, and missing MBeans.
- Build a checklist for monitoring, auditing, rollback, and securing the production management plane.

Examples apply to Tomcat 10.1 and JDK 17/21. Hostnames, ports, and applications in this lesson are illustrative. Never use real credentials or expose JMX to the public Internet.

## 2. Where Does JMX Sit in Tomcat's Architecture?

JMX is a standard Java management/monitoring API suite. Each managed object can be exposed as an **MBean (Managed Bean)** registered in an **MBeanServer**. Monitoring tools access the `MBeanServer` to read data or, if permitted, invoke operations.

~~~mermaid
flowchart TB
    subgraph JVM["JVM running Apache Tomcat"]
        T["Tomcat components: Connector, Engine, Host, Context, Manager"]
        M["MBeanServer / Platform MBeanServer"]
        J["JVM MXBeans: Memory, Threads, GC, Runtime"]
        T -->|"Registers MBeans"| M
        J --> M
    end
    JC["JConsole / JMX client"] -->|"JMX RMI or local attach"| M
    EX["Monitoring collector / exporter"] -->|"Read attributes"| M
    JP["Tomcat Manager JMXProxyServlet"] -->|"Query / manipulate MBeans"| M
~~~

In modern JVM configurations, Tomcat registers many MBeans on the platform `MBeanServer`, alongside standard JVM MXBeans. A JMX tool can browse both `java.lang` domain objects and `Catalina` domain objects.

Concepts not to confuse:

| Concept | Meaning |
|---|---|
| MBean | Managed object exposing attributes, operations, and notifications |
| MXBean | Standardized MBean mapping types cleanly between client and server; many JVM management beans are MXBeans |
| MBeanServer | In-JVM registry and access point for JMX MBeans |
| ObjectName | Identifier of an MBean using syntax `domain:key=value,...` |
| Attribute | Readable property, optionally writable if the MBean permits |
| Operation | Exposed management method, either read-only or state-changing |
| Notification | Event emitted by an MBean to registered listeners |
| JMXConnector | Client connection channel to an `MBeanServer`, potentially over RMI |
| JMXProxyServlet | HTTP interface inside Tomcat Manager, not a JMX/RMI endpoint |

Tomcat also includes Manager to deploy/reload WARs and Host Manager to manage virtual Hosts. These tools overlap in function with certain MBeans, but **are not identical** to JMX.

## 3. `ObjectName`: How MBeans Are Identified

An `ObjectName` typically looks like:

~~~text
domain:key1=value1,key2=value2
~~~

Examples:

~~~text
java.lang:type=Memory
java.lang:type=Threading
java.lang:type=Runtime
Catalina:type=ThreadPool,name="http-nio-8080"
Catalina:type=GlobalRequestProcessor,name="http-nio-8080"
Catalina:type=Manager,host=localhost,context=/shop
~~~

**Domain** is simply a namespace, not a DNS domain. `java.lang` represents standard JVM MBeans; `Catalina` is Tomcat's common JMX domain when the Engine/Service uses the default name `Catalina`.

Key-value properties in `ObjectName` such as `type`, `name`, `host`, and `context` distinguish individual objects. Actual names depend on:

- Connector/protocol name and port.
- Engine and Service names.
- Host, Context path, and web application version.
- Whether the Connector uses an internal thread pool or a shared `Executor`.
- Tomcat version, MBean registry config, and enabled features.

### 3.1. Query by Pattern Before Fetching Attributes

Do not hardcode a single `ObjectName` assuming it exists across every Tomcat instance. Discover first:

~~~text
Catalina:type=ThreadPool,*
Catalina:type=GlobalRequestProcessor,*
Catalina:type=Manager,*
java.lang:type=GarbageCollector,*
java.lang:type=MemoryPool,*
~~~

JMX `ObjectName` supports wildcard patterns with `*` in valid positions. When calling `MBeanServer.queryNames`, these patterns discover registered beans on the target JVM.

Some connectors are named `http-nio-8080`, `https-jsse-nio-8443`, or custom names per configuration. When querying a full `ObjectName` containing special characters, construct `javax.management.ObjectName` and quote values properly instead of arbitrary string concatenation.

### 3.2. `MBeanInfo` to Discover Attributes

Do not guess a bean's attributes from its name alone. JMX provides `MBeanInfo`, revealing:

- Attribute list, data types, and whether each is readable/writable.
- Operations list, parameters, and return types.
- Supported notifications.
- Vendor-published descriptions.

Before modifying an attribute, verify exact writability, type, side effects, and persistence behavior. **An attribute writable via JMX does not mean the change is written to `server.xml` or survives a restart.**

## 4. Essential JVM MBeans

The JDK provides standard MXBeans for monitoring the JVM independently of Tomcat:

| ObjectName / Group | Observable Data | Purpose |
|---|---|---|
| `java.lang:type=Memory` | `HeapMemoryUsage`, `NonHeapMemoryUsage`, `ObjectPendingFinalizationCount` | Inspect heap/non-heap usage |
| `java.lang:type=Threading` | `ThreadCount`, `PeakThreadCount`, `DaemonThreadCount`, deadlock detection | Monitor JVM-wide threads |
| `java.lang:type=Runtime` | `Uptime`, `StartTime`, `VmName`, `VmVersion` | Identify JVM and uptime |
| `java.lang:type=ClassLoading` | `LoadedClassCount`, `TotalLoadedClassCount`, `UnloadedClassCount` | Track classloading |
| `java.lang:type=GarbageCollector,name=*` | `CollectionCount`, `CollectionTime` | Monitor GC per collector |
| `java.lang:type=MemoryPool,name=*` | `Usage`, `PeakUsage`, `CollectionUsage` if supported | Inspect heap/metaspace pools |
| `java.nio:type=BufferPool,name=*` | `Count`, `MemoryUsed`, `TotalCapacity` | Track direct/mapped buffer pools |

For `java.lang:type=Memory`, `HeapMemoryUsage` is a `CompositeData` containing `init`, `used`, `committed`, and `max`. Values are normally byte counts, not percentages.

Example:

~~~text
HeapMemoryUsage:
  used      = 536870912
  committed = 805306368
  max       = 2147483648
~~~

In this example, heap uses 512 MiB, has 768 MiB committed, and a 2048 MiB max limit. Committed does not mean all objects are live; a GC cycle can drop `used` while `committed` does not shrink immediately.

### 4.1. View JVM and Tomcat Together

When CPU spikes or latency rises, looking at heap alone is insufficient. Correlate:

- GC counts/times and allocation pressure.
- Thread counts, blocked/waiting threads, and deadlocks.
- Connector busy threads and request rates.
- Active sessions and JDBC pools.
- Process-wide CPU and host load.

JMX helps connect symptoms, though it does not replace tracing, profiling, or application logs.

## 5. Tomcat-Specific MBeans

Tomcat exposes MBeans for Catalina and Coyote components. Common groups:

| ObjectName Group | Key Data | How to Interpret |
|---|---|---|
| `Catalina:type=ThreadPool,*` | `currentThreadCount`, `currentThreadsBusy`, `maxThreads` when Connector manages its own pool | Connector saturation |
| `Catalina:type=GlobalRequestProcessor,*` | `requestCount`, `errorCount`, `processingTime`, `maxTime`, `bytesReceived`, `bytesSent` | Cumulative Connector requests and errors |
| `Catalina:type=Manager,*` | `activeSessions` and session counters per implementation | Context session manager health |
| `Catalina:type=Connector,*` | Connector properties, protocol/port/config | Verify Connector config |
| `Catalina:type=Executor,*` | Shared `Executor` attributes, if used | Shared thread pool metrics |
| `Catalina:type=Context,*` | Web application state/configuration per registered MBean | Observe Context status |
| `Catalina:type=DataSource,*` | Datasource/pool metrics if MBeans published | Track JDBC pools, implementation-dependent |

Not all of these MBeans appear on every instance. For instance, datasources using HikariCP, Tomcat JDBC Pool, or Commons DBCP have distinct `ObjectName`s and attributes; an app without JNDI DataSources may lack that group entirely.

### 5.1. `ThreadPool`: `currentThreadsBusy` and `maxThreads`

For a Connector using an internal thread pool, you may see:

~~~text
ObjectName: Catalina:type=ThreadPool,name="http-nio-8080"
currentThreadCount = 80
currentThreadsBusy = 45
maxThreads         = 200
~~~

Busy threads is a point-in-time gauge. A 45/200 ratio shows thread occupancy against the configured limit at sample time; by itself it does not explain why requests are slow.

**Important exception:** when a Connector uses a shared `Executor`, the Connector's `maxThreads` attribute may report `-1` via JMX because its internal pool config is inactive. In that case, read the `Executor` MBean rather than dividing `busy / -1` to calculate utilization.

Beyond thread counts, Connectors have connection limits, accept queues, keep-alives, and other parameters. Low busy threads do not rule out socket backlogs or upstream stalls.

### 5.2. `GlobalRequestProcessor`: Cumulative Counters

Suppose a Connector reports:

~~~text
requestCount    = 150000
errorCount      = 450
processingTime  = 7200000
maxTime         = 8000
bytesSent       = 1250000000
~~~

`requestCount`, `errorCount`, `processingTime`, and byte counts are typically cumulative counters since processor startup/reset; `maxTime` is the highest observed duration, in milliseconds in common configurations. **Never treat `processingTime` as the latency of the current request.**

To measure throughput over 60 seconds:

~~~text
requestCount at t0 = 150000
requestCount at t1 = 153600
delta              = 3600 requests
request rate       = 3600 / 60 = 60 requests/second
~~~

Error rate over the same interval should use `delta(errorCount) / delta(requestCount)`, not total `errorCount / total requestCount` as an instantaneous ratio.

If the process restarts or counters reset, deltas can become negative. Dashboards must detect resets and avoid plotting negative rates.

### 5.3. `Manager`: `activeSessions`

Each Context's Tomcat session Manager can publish metrics like:

- `activeSessions`: active sessions currently tracked by the Manager.
- `sessionCounter`: total sessions created over lifecycle/statistics window.
- `expiredSessions`: expired sessions.
- `rejectedSessions`: sessions rejected due to limits or policy.

The `ObjectName` typically contains `host` and `context` path. With parallel versioned deployments, distinguish context/version when reading metrics; do not mistakenly merge MBeans just because they share a base context path.

**`activeSessions` does not equal logged-in users.** Sessions may be anonymous, one user may hold multiple sessions, expired sessions may not be swept immediately, and stateless apps may avoid `HttpSession`.

### 5.4. `DataSource`: Verify per Implementation

With Tomcat JDBC Pool, MBeans may publish active/idle connections and related counters. Always inspect exact JMX names and attributes via `MBeanInfo`.

When database timeouts rise, correlate connection pool utilization with request latency and busy threads. An exhausted pool can stall many worker threads waiting for connections while JVM heap looks completely normal.

## 6. JConsole: Try Local JMX Connections First

When inspecting directly on the Tomcat host, the simplest method is a **local** JMX connection without opening new remote ports.

With a full JDK installed:

~~~sh
jconsole
~~~

In the connection screen, pick the JVM running the target Tomcat process. If multiple Tomcats share one host, verify PID, command line, `CATALINA_BASE`, and OS user to avoid inspecting the wrong instance.

Inside JConsole:

1. **Overview**: heap, threads, classes, and CPU charts per JVM support.
2. **Memory**: heap/non-heap and individual memory pools.
3. **Threads**: thread states, stacks, and deadlock detection if supported.
4. **Classes**: loaded/unloaded class counts.
5. **VM Summary**: JVM details, arguments, and runtime environment.
6. **MBeans**: list of `java.lang`, `Catalina`, and library domains.

In the MBeans tab, pick an `ObjectName` and view Attributes. If an attribute is writable, JConsole lets you edit the value; **never modify production values simply because an input box appears**.

### 6.1. Local Attach Permission Requirements

JConsole generally discovers local JVMs running under the same OS user or permitted via JVM attach/JMX mechanisms. If Tomcat runs under a service account and JConsole runs under a different account, the process may not appear or attach may fail.

Instead of opening JMX to the network/Internet to work around local attach permissions, use proper OS/JDK administration mechanisms or deploy a local collector with appropriate privileges.

Note that JConsole incurs overhead; enabling live charts, thread inspection, or high-frequency sampling increases JVM work. In production, keep interactive inspection brief and rely on dedicated metrics collectors for continuous sampling.

### 6.2. Do Not Confuse JConsole with `jcmd`

- JConsole uses JMX to browse MBeans and optionally invoke operations.
- `jcmd` talks to the target JVM via the JDK diagnostic framework for thread dumps, GC, JFR, and VM commands.
- `jstat` reads JVM performance counters, not a general-purpose remote JMX client.
- Tomcat Manager `/status` serves a subset of status metrics over HTTP, not the full JMX MBean registry.

Pick the tool matching your goal and the sensitivity of the data accessed.

## 7. When Is Remote JMX Needed?

Remote JMX is used when a collector or JConsole on another host must query Tomcat's `MBeanServer`. On standard JDKs, the default management agent uses **JMX over RMI**. It does not run over the same protocol as HTTP Connector 8080 or HTTPS Connector 8443.

~~~mermaid
flowchart LR
    O["JConsole / collector in management network"]
    R["RMI registry: jmxrmi, port 9010"]
    C["RMI JMX connector: port 9011"]
    M["Tomcat JVM / MBeanServer"]
    O -->|"Step 1: fetch connector stub"| R
    R -.->|"Stub contains endpoint host:port"| O
    O -->|"Step 2: JMX operations"| C
    C --> M
~~~

There are typically **two RMI endpoints to manage**:

1. `com.sun.management.jmxremote.port`: the RMI registry port used to look up `jmxrmi`.
2. `com.sun.management.jmxremote.rmi.port`: the RMI connector port carrying actual JMX traffic after the client obtains the stub.

If `rmi.port` is omitted, the JMX connector picks an ephemeral random port; this complicates firewalls and causes clients to succeed on the first step yet fail on the second.

Besides those two remote endpoints, some JDKs open a local management connector/attach port. Do not confuse that local port with the remote ports required in the management network.

### 7.1. Four Design Decisions Before Opening Ports

| Decision | What to Define |
|---|---|
| Who may connect? | Which monitoring service accounts, admin workstations, or jump hosts |
| From which networks? | Internal management/VPN, network ACLs, deny Internet |
| Authentication and authorization? | Read-only vs. read-write; TLS and client identity |
| Remote endpoints and routing? | RMI registry port, connector port, bind IP, advertised hostname |

Enable remote JMX only when genuinely needed. If a collector can run on the same node and export a few selected metrics, a network-restricted local exporter is often simpler than distributing RMI access across hosts.

## 8. Remote JMX Configuration Example with TLS and Authentication

The example below illustrates **configuration components** on an internal management host. Substitute addresses, keystores/truststores, authentication methods, and hostnames per your real architecture. Never copy verbatim to expose a server to the Internet.

~~~properties
# JVM system properties passed via -D at Tomcat startup
com.sun.management.jmxremote.port=9010
com.sun.management.jmxremote.rmi.port=9011
com.sun.management.jmxremote.host=10.0.20.15
java.rmi.server.hostname=tomcat-mgmt.example.internal
com.sun.management.jmxremote.authenticate=true
com.sun.management.jmxremote.ssl=true
com.sun.management.jmxremote.registry.ssl=true
com.sun.management.jmxremote.ssl.need.client.auth=true
com.sun.management.jmxremote.password.file=/opt/tomcat/conf/jmxremote.password
com.sun.management.jmxremote.access.file=/opt/tomcat/conf/jmxremote.access
javax.net.ssl.keyStore=/opt/tomcat/conf/jmx-server-identity.p12
javax.net.ssl.keyStoreType=PKCS12
javax.net.ssl.trustStore=/opt/tomcat/conf/jmx-trusted-clients.p12
javax.net.ssl.trustStoreType=PKCS12
~~~

This is a listing of **system property names and values**, not a file the JVM reads automatically simply because it has a `.properties` extension. When configuring startup, prefix each with `-D` and pass them via `CATALINA_OPTS`, service configuration, environment/secret management, or an appropriate launcher mechanism.

The keystore/truststore files must exist, contain valid certificates/CAs, and receive passwords via a managed secret mechanism. When client certificate authentication is enabled, the collector must hold its own certificate/private key and trust the server certificate. Any JMX client lacking registry TLS/mTLS support must be replaced or properly configured—never turn off TLS just for connection convenience.

**JMX RMI registry note:** the Java Management Agent includes an option to secure the RMI registry with TLS. When enabling registry SSL and client certificate auth, clients must support matching socket factories/SSL handshakes. Test directly from your collector/JConsole before rollout; do not assume every JMX client works automatically with every TLS/RMI registry configuration.

### 8.1. Explaining the System Properties

| Property | Function |
|---|---|
| `com.sun.management.jmxremote.port` | Opens the registry for remote JMX |
| `com.sun.management.jmxremote.rmi.port` | Fixes the JMX RMI connector port |
| `com.sun.management.jmxremote.host` | Binds the agent to a specific network address when supported by the JDK |
| `java.rmi.server.hostname` | Host/IP embedded in the RMI stub for the client's second-step connection |
| `com.sun.management.jmxremote.authenticate` | Enables remote JMX authentication |
| `com.sun.management.jmxremote.ssl` | Enables SSL/TLS for the JMX connector |
| `com.sun.management.jmxremote.registry.ssl` | Secures the RMI registry with SSL/TLS |
| `com.sun.management.jmxremote.ssl.need.client.auth` | Requires a client certificate during TLS |
| `com.sun.management.jmxremote.access.file` | Defines read/write roles for file-based JMX users |
| `com.sun.management.jmxremote.password.file` | Username/password file for the management agent |
| `javax.net.ssl.keyStore` / `trustStore` | JSSE identity/trust material for TLS connections |

Java system property names must be passed verbatim as `-D` flags; do not write them as arbitrary shell variables expecting the JVM to pick them up automatically.

Example in `setenv.sh` when the service actually uses Tomcat's startup scripts:

~~~sh
CATALINA_OPTS="$CATALINA_OPTS \
 -Dcom.sun.management.jmxremote.port=9010 \
 -Dcom.sun.management.jmxremote.rmi.port=9011 \
 -Dcom.sun.management.jmxremote.host=10.0.20.15 \
 -Djava.rmi.server.hostname=tomcat-mgmt.example.internal \
 -Dcom.sun.management.jmxremote.authenticate=true \
 -Dcom.sun.management.jmxremote.ssl=true \
 -Dcom.sun.management.jmxremote.registry.ssl=true \
 -Dcom.sun.management.jmxremote.ssl.need.client.auth=true \
 -Dcom.sun.management.jmxremote.password.file=/opt/tomcat/conf/jmxremote.password \
 -Dcom.sun.management.jmxremote.access.file=/opt/tomcat/conf/jmxremote.access"
~~~

This snippet specifies network/auth properties only and **omits `keyStore`/`trustStore` configuration for TLS**, so it is not usable standalone in production. JVM options must also be placed wherever the service manager reads them: Windows Service, systemd unit, Docker/Kubernetes, or `CATALINA_OPTS`. Editing `setenv.sh` has no effect if Tomcat launches through a different mechanism.

### 8.2. Separating Read-Only and Read-Write

Illustrative `jmxremote.access` file:

~~~text
monitorRole readonly
controlRole readwrite
~~~

Illustrative `jmxremote.password` syntax, **containing no usable passwords**:

~~~text
monitorRole REPLACE_WITH_A_UNIQUE_SECRET
controlRole REPLACE_WITH_ANOTHER_UNIQUE_SECRET
~~~

Role names are examples. Traditional password files store secrets in cleartext, which Oracle warns is not ideal for production; prefer stronger identity controls (such as TLS client certificate auth or JAAS/LDAP per JVM and organizational policy) whenever feasible. When file-based auth is used, restrict read access solely to the Tomcat service user, never commit files to Git, and never expose passwords on CLI/process listings.

`readonly` permits many queries, which does not make every MBean non-sensitive. `readwrite` allows powerful changes and must be restricted to very few accounts, used over jump hosts/dedicated admin channels with auditing and change processes.

### 8.3. Network Restrictions: Do Not Rely Solely on Passwords

Best practices:

- Bind listeners to internal management interfaces as supported by the JDK.
- Restrict firewall allowlists strictly to collector/jump-host source IPs.
- Never expose TCP 9010/9011 to the Internet; never open broad RMI port ranges.
- Use TLS with managed CAs, hostname verification, and certificate lifecycles.
- Monitor abnormal connection attempts and account permissions.
- Enable remote JMX only on instances that need it; disable when unused.

Tomcat Security Considerations emphasizes that JMX privileges can equal very high-level administrative control over the JVM; network and identity controls must match that sensitivity.

## 9. RMI Host, NAT, and Firewalls: The Two-Step Failure

Typical JMX/RMI URL:

~~~text
service:jmx:rmi:///jndi/rmi://tomcat-mgmt.example.internal:9010/jmxrmi
~~~

This URL reaches the RMI registry on port 9010. After fetching the stub, the client connects to port 9011 (per the config above). If the registry returns an unreachable hostname/IP, step one succeeds yet JMX fails.

### 9.1. Common Scenarios

| Symptom | Primary Suspect |
|---|---|
| TCP 9010 is open yet JConsole reports Connection refused | RMI stub contains a different host/port or 9011 is blocked |
| Registry connection succeeds, then times out | Firewall/NAT blocks the connector port |
| Stub advertises `127.0.0.1` to remote clients | `java.rmi.server.hostname` resolves to localhost on target server |
| Registry returns a private IP unroutable via jump host | Advertised hostname mismatches the management path |
| TLS error immediately when fetching stub | Registry SSL/CA/client cert mismatch |
| Authentication failed after connecting | Invalid user/password or JAAS/cert mapping |
| Local JConsole works, remote fails | Local attach uses a different transport/ACL than remote |

### 9.2. Bind Host vs. Advertised Hostname

- `com.sun.management.jmxremote.host` controls which interface address the management agent listens on.
- `java.rmi.server.hostname` controls the address embedded in the RMI stub for the client's callback connection.

These two values can differ in proxy/NAT topologies, provided routing and security policies remain aligned. Never set `java.rmi.server.hostname` to `0.0.0.0`: that is a wildcard listen address, not a client-routable destination hostname.

### 9.3. SSH Tunnels/VPNs Do Not Automatically Rewrite RMI Stubs

When accessing JMX over an SSH tunnel, account for both the registry port and the connector port, plus the address advertised in the stub. Some tunnel setups forward only the registry port, causing JConsole to fail at step two.

When remote JMX cannot be opened across the management network, simpler alternatives include running JConsole from an approved jump host, using a local exporter to ship metrics out, or setting up a tested dual-port RMI/tunnel config. Never use unauthenticated JMX over public HTTP to "work around" a firewall.

## 10. Tomcat Manager JMX Proxy Servlet

Tomcat Manager can expose an HTTP interface to the JMX `MBeanServer`:

~~~text
/manager/jmxproxy/
~~~

The JMX Proxy Servlet does not use the same protocol as remote JMX/RMI. It runs over Manager's HTTP/HTTPS web application, accepting query parameters to read/write MBeans or invoke operations as supported by the Servlet.

Primary command groups:

| Main Parameter | Function | Risk Level |
|---|---|---|
| `qry` | Lists ObjectNames/MBeans matching pattern | Read-only, yet exposes internals |
| `get` + `att` + optional `key` | Reads an attribute or a key inside `CompositeData` | Read-only, still sensitive data |
| `set` + `att` + `val` | Modifies a writable attribute | State-changing |
| `invoke` + `op` + `ps` | Invokes an MBean operation | Potentially very dangerous depending on operation |

### 10.1. Manager Roles: `manager-jmx` vs. `manager-status`

Tomcat Manager distinguishes these roles:

| Role | Typical Scope |
|---|---|
| `manager-gui` | Manager HTML interface |
| `manager-status` | Server status page only |
| `manager-script` | Automation text interface and status page |
| `manager-jmx` | JMX Proxy Servlet and status page |

**`manager-jmx` is not a read-only metrics privilege.** JMX Proxy can call `set`/`invoke`; Tomcat rates this privilege close to very powerful low-level administration. Never grant `manager-jmx` to users who only view dashboards. If server status suffices, prefer `manager-status` or an exporter exposing selected metrics.

The Manager app requires authentication and corresponding roles; Tomcat does not ship default Manager accounts with these privileges enabled. Beyond auth, restrict Manager via network allowlists, VPN, and HTTPS.

### 10.2. CSRF Risks on Script/JMX Interfaces

Tomcat documentation warns that Manager's text/JMX interfaces lack the HTML interface's CSRF protections. Therefore:

- Use separate accounts for automation; never share with `manager-gui`.
- Never log into `manager-jmx` in a browser and then browse untrusted websites.
- Close all browser windows after testing text/JMX in a browser; prefer controlled CLIs.
- Never expose Manager to public networks.
- Never embed Manager credentials in URLs, public scripts, or everyday personal accounts.

Using an HTTPS URL does not eliminate CSRF or privilege abuse: TLS protects transport, not authorization or CSRF controls.

### 10.3. Read-Only MBean Query Example

Against a protected management endpoint, using a user with `manager-jmx`:

~~~sh
curl --user jmx-operator --get \
  --data-urlencode 'qry=Catalina:type=ThreadPool,*' \
  'https://admin.example.internal/manager/jmxproxy/'
~~~

Passing only the username lets curl prompt interactively for the password. Never pass `user:password` directly on the command line, where it can leak via shell history, process listings, or CI logs.

Here, `--data-urlencode` encodes colons, commas, and wildcards in the query string. An empty query can dump the entire MBean registry, exposing extensive internals. Query only the specific groups needed.

Reading used heap memory:

~~~sh
curl --user jmx-operator --get \
  --data-urlencode 'get=java.lang:type=Memory' \
  --data-urlencode 'att=HeapMemoryUsage' \
  --data-urlencode 'key=used' \
  'https://admin.example.internal/manager/jmxproxy/'
~~~

Tomcat Manager supports this syntax to extract fields from `CompositeData`. Even for read-only calls, log permitted `ObjectName`/attribute queries without logging credentials.

### 10.4. `set` and `invoke` Must Be Separately Controlled

`set` and `invoke` parameters can alter attributes or call operations on MBeans, affecting Contexts, Connectors, pools, logging, and other internals. Never run these operations in production as part of read-only checks.

Before using `set`/`invoke` in a runbook:

1. Verify the exact `ObjectName` and `MBeanInfo` on the target instance.
2. Confirm whether the operation is idempotent and whether it disrupts requests/sessions.
3. Check permissions and pass change approval.
4. Record the old value, change timestamp, and rollback plan.
5. Test in staging first, then execute in an approved maintenance window.
6. Verify new state and logs afterward.

Do not treat JMX `set` as automatically persisting config. Many runtime attributes revert to configured defaults on restart.

## 11. When You Only Need Status: Manager `/status`

Tomcat Manager also provides status endpoints for JVM, request processors, and thread pools without granting `manager-jmx`:

~~~text
/manager/status
/manager/status?JSON=true
/manager/status/all?JSON=true
~~~

These endpoints require an appropriate Manager role, such as `manager-status`, and secure network access.

Comparison:

| Need | Suitable Option |
|---|---|
| Overview of JVM/Connector status | Manager `/status` with `manager-status` or a metrics exporter |
| Read a detailed MBean attribute | Read-only JMX client if feasible, or JMX Proxy inside management network |
| Collect metrics periodically at scale | Local agent/exporter/pull collector storing time series |
| Controlled runtime parameter change | JMX write operation via dedicated admin account |
| Deploy/reload WAR | Manage deployments via pipeline/Manager; never grant JMX lightly |

Tomcat Manager JSON status can be convenient for dashboards with fewer privileges than JMX Proxy. However, it does not replace the full JMX MBean registry, and available fields should be verified against your Tomcat version.

## 12. Java Example for Reading MBeans

Inside tooling running **within the same appropriately authorized JVM**, you can access the platform `MBeanServer`:

~~~java
import java.lang.management.ManagementFactory;
import java.util.Set;
import javax.management.MBeanInfo;
import javax.management.MBeanServer;
import javax.management.ObjectName;

public final class LocalMBeanInspector {
    public static void main(String[] args) throws Exception {
        MBeanServer server =
                ManagementFactory.getPlatformMBeanServer();

        ObjectName pattern =
                new ObjectName("Catalina:type=ThreadPool,*");
        Set<ObjectName> names = server.queryNames(pattern, null);

        for (ObjectName name : names) {
            MBeanInfo info = server.getMBeanInfo(name);
            System.out.println("ObjectName = " + name);
            System.out.println("Class = " + info.getClassName());

            for (var attribute : info.getAttributes()) {
                if (attribute.isReadable()) {
                    System.out.println(
                            "Readable attribute: " + attribute.getName());
                }
            }

            try {
                Object busy =
                        server.getAttribute(name, "currentThreadsBusy");
                System.out.println("Busy threads = " + busy);
            } catch (javax.management.AttributeNotFoundException e) {
                System.out.println(
                        "This MBean has no currentThreadsBusy attribute");
            }
        }
    }
}
~~~

**Note:** compiling and running this program as a **standalone** Java process reads the new process's platform `MBeanServer`, **not a running Tomcat instance**. To inspect Tomcat from outside its process, you must use a remote JMX connector, local attach, or a properly deployed agent/exporter.

This code illustrates `queryNames`/`getMBeanInfo`/`getAttribute`, not advice to expose a public HTTP Servlet for arbitrary JMX queries. An HTTP endpoint reading arbitrary MBeans can leak configs, credentials, or sensitive properties.

### 12.1. Why Catch `AttributeNotFoundException`?

An `ObjectName` pattern can match multiple similar MBeans with differing implementations. A bean may publish only certain attributes; attempting to read `currentThreadsBusy` on a bean without it throws an exception.

Monitoring code should:

- Query actual MBean lists.
- Check attribute existence/readability.
- Handle MBeans disappearing after redeploy/reconfiguration.
- Never treat null/`AttributeNotFoundException` as a metric value of 0.

### 12.2. Remote Java Read-Only JMX Client Example

A client running on an authorized monitoring host can connect via `JMXConnector`:

~~~java
import java.util.HashMap;
import java.util.Map;
import javax.management.MBeanServerConnection;
import javax.management.ObjectName;
import javax.management.remote.JMXConnector;
import javax.management.remote.JMXConnectorFactory;
import javax.management.remote.JMXServiceURL;

public final class RemoteJmxRead {
    public static void main(String[] args) throws Exception {
        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "Provide one approved JMX service URL");
        }

        String username = System.getenv("JMX_USER");
        String password = System.getenv("JMX_PASSWORD");
        if (username == null || password == null) {
            throw new IllegalStateException(
                    "Configure credentials in a secure runtime");
        }

        JMXServiceURL url = new JMXServiceURL(args[0]);
        Map<String, Object> env = new HashMap<>();
        env.put(JMXConnector.CREDENTIALS,
                new String[] {username, password});

        try (JMXConnector connector =
                JMXConnectorFactory.connect(url, env)) {
            MBeanServerConnection server =
                    connector.getMBeanServerConnection();
            ObjectName heap =
                    new ObjectName("java.lang:type=Memory");
            Object value =
                    server.getAttribute(heap, "HeapMemoryUsage");
            System.out.println(value);
        }
    }
}
~~~

This example reads credentials from environment variables for simplicity; in production, process environments can also be read by privileged users. Prefer organization-supported identity mechanisms, TLS/mTLS, and secret managers; never hardcode credentials in source. The client must also configure proper truststores/keystores if the JMX endpoint uses TLS or registry SSL. When client-certificate auth is required, username/password alone is insufficient.

Common remote JMX URL format:

~~~text
service:jmx:rmi:///jndi/rmi://tomcat-mgmt.example.internal:9010/jmxrmi
~~~

The program above never calls `setAttribute` or `invoke`. Still, read-only client code does not replace server-side authorization. Always enforce `readonly` on the JMX server side.

## 13. Periodic Metrics Collection and Dashboards

JMX excels at inspecting live runtime state, not long-term metric storage. JMX attributes are point-in-time values; viewing daily, weekly, or monthly trends requires a collector and time-series backend.

Typical pipeline:

~~~mermaid
flowchart LR
    T["Tomcat JVM / Catalina MBeans"]
    E["JMX collector / exporter"]
    P["Metrics backend"]
    G["Dashboard / alerts"]
    T -->|"Local JMX, controlled RMI, or agent"| E
    E -->|"Selected metric samples"| P
    P --> G
~~~

Some setups run a Java-agent JMX exporter inside the JVM, mapping MBean attributes to labeled metrics; others use external collectors. If an exporter exposes an HTTP `/metrics` port, that becomes **a new endpoint to protect**: restrict network access, omit sensitive properties, manage certificates/credentials per architecture, and avoid exposing to the public Internet.

### 13.1. Gauges and Counters

| Illustrative MBean Attribute | Common Type | How to Interpret |
|---|---|---|
| `currentThreadsBusy` | Gauge | Busy threads at sample time |
| `currentThreadCount` | Gauge | Current threads in the pool |
| `activeSessions` | Gauge | Sessions currently managed by Manager |
| `HeapMemoryUsage.used` | Gauge | Heap bytes currently used |
| `requestCount` | Counter | Total requests since startup/reset |
| `errorCount` | Counter | Total errors per request processor definition |
| `bytesSent` | Counter | Total bytes sent per connector metrics |
| `processingTime` | Counter/cumulative time | Total request processing time; take interval deltas |
| `maxTime` | Max observed | Largest request processing time recorded in the stats window |

`processingTime` in Tomcat's request processor is typically measured in milliseconds; when exporting to Prometheus conventions, you can convert to seconds for consistency. Never mix bytes, MiB, milliseconds, and seconds on the same chart.

### 13.2. Sampling and Rate Calculation Example

Suppose the collector samples:

~~~text
T0:
  requestCount = 100000
  errorCount   = 150

T1 after 60 seconds:
  requestCount = 103600
  errorCount   = 168
~~~

Results:

~~~text
requestDelta = 103600 - 100000 = 3600
errorDelta   = 168 - 150       = 18
RPS          = 3600 / 60       = 60
errorRatio   = 18 / 3600       = 0.005 = 0.5%
~~~

The error ratio in this window is 0.5%. However, check how `errorCount` is defined for your Connector/Tomcat version; do not assume it always equals total HTTP 5xx entries in access logs. Differences can arise with proxy errors, aborted requests, and HTTP edge cases.

When the process restarts, counters reset to 0 or MBeans are recreated. Rate calculators must detect resets rather than producing negative values or huge spikes.

### 13.3. Avoiding Excessive Label Cardinality

`ObjectName`s can include Connector, Context, Host, session manager, and dynamic keys. Turning every name component into a metric label or exporting per-`RequestProcessor`/thread metrics can explode time-series counts.

Recommendations:

- Export only MBeans/attributes actively used for observability.
- Use stable labels such as `instance`, `connector`, `host`, and `context`.
- Never use session IDs, usernames, arbitrary request URIs, or emails as labels.
- Keep high-value operational metrics separate from sensitive administrative metadata.
- Bound scrape intervals and timeouts to avoid noticeable overhead.
- Re-test during app redeploys, Connector changes, and restarts.

### 13.4. Multi-Signal Alerting

An alert watching only `currentThreadsBusy` can trigger false positives during normal traffic bursts. Combine signals:

- Busy/max ratio sustained over multiple minutes **when** `maxThreads` is meaningful.
- Rising error ratio.
- Rising HTTP latency from instrumentation/proxies.
- Connection pool saturation, queue backlogs, or dropped connections.
- JVM GC pauses/heap pressure.
- Abnormal jumps in request rate or processing time.

If a Connector uses a shared `Executor`, read limits and busy threads from the `Executor` MBean; `maxThreads=-1` on the Connector does not mean negative thread capacity.

## 14. MBean Lifecycles and WAR Applications

Tomcat MBeans follow the lifecycle of their components:

- Connectors can be created/destroyed on config changes or Tomcat restarts.
- Context MBeans appear when apps deploy and vanish on undeploy.
- Session Managers belong to Contexts and are recreated on reload.
- JVM Memory/GC MXBeans live longer, though names/collectors depend on JDK/GC algorithm.

### 14.1. Why Do Metrics Vanish After a Redeploy?

When a WAR redeploys, the old bean may unregister and the new bean may carry a different name/context version. A collector hardcoding the old bean name will hit `InstanceNotFoundException` or drop metrics.

Handling:

1. Re-query `ObjectName` patterns instead of holding permanent handles.
2. Distinguish temporarily absent metrics from zero values.
3. Add a deployment version label if needed, while bounding cardinality.
4. Configure dashboards/alerts not to fire false incidents during brief approved redeploys.

### 14.2. Application Custom MBeans

Applications can register custom MBeans with the platform `MBeanServer` to expose business metrics or internal state. Tomcat also uses `mbeans-descriptors.xml` to describe MBeans for Catalina components.

When registering custom MBeans:

- Choose a distinct `ObjectName` namespace/domain to avoid collisions.
- Expose minimal data; never leak secrets or PII.
- Keep observation beans read-only.
- Unregister MBeans when the `ServletContext` stops to prevent classloader leaks.
- Never retain references to undeployed WAR objects in static container-level registries.

If a custom MBean exposes operations that mutate data or run shell commands, granting remote JMX read-write effectively hands over deep application control. Design and review it like an admin API.

## 15. JMX Security: Part of the Management Plane

JMX is a powerful interface. Tomcat's Security Considerations notes that JMX sensitivity approaches local admin control, and warns that many JREs lack full login lockout or auditing for remote JMX.

### 15.1. Key Risks

| Risk | Impact | Mitigation |
|---|---|---|
| JMX port exposed to Internet | Brute force, config enumeration, runtime compromise | Network isolation, allowlists, mTLS, VPN |
| `authenticate=false` | Any network-reachable client can access JMX | Never use in production |
| `ssl=false` | Credentials/data unprotected by TLS | Enable TLS and endpoint verification |
| Unprotected RMI registry | Risks stub spoofing/registry attacks | Registry SSL and client certs per JDK guide |
| Exposed password file | Credentials reused maliciously | Secret management, strict file permissions, rotation |
| Granting `readwrite` to collectors | Collector can edit/invoke MBeans | Server-side read-only, privilege separation |
| Granting `manager-jmx` to regular users | Low-level JMX Proxy access | Do not grant if status/metrics suffice |
| Proxy Servlet lacks GUI-style CSRF protection | Exploitable via active browser sessions | Keep browsers off script/JMX; separate accounts |
| ObjectNames/attributes leak secrets | Runtime data and config exposure | Filter metrics, restrict queries, audit |
| Misconfigured truststore/keystore | Broken TLS verification or failed connections | Valid CA/trust chain, hostname, cert lifecycle |

Some online tutorials set `ssl=false` and `authenticate=false` to test JConsole quickly. **That is not safe for remote production.** Even read-only access can disclose JVM internals and topology that should stay private.

### 15.2. Role Separation by Purpose

Design three distinct privilege tiers:

1. **Monitoring reader:** needs selected metrics only; prefer an exporter/Manager status or JMX `readonly`.
2. **Incident investigator:** inspects detailed MBeans over the management network using an individual identity and logging.
3. **Administrator/change operator:** writes attributes or invokes MBean operations, gated by change approval and auditing.

Never give a `controlRole` `readwrite` account to a dashboard that only reads heap, `requestCount`, and `currentThreadsBusy`.

### 15.3. Secrets and Runtime Access

JMX can expose runtime properties or system operations. Watch out for:

- JVM command-line arguments containing sensitive system properties.
- Datasource or application config MBeans holding URLs/usernames/secrets.
- User-defined MBeans returning sensitive objects via attributes.
- Automation logs printing full JMX query responses and leaking unwanted details.

Before granting broad MBean query access to a monitoring vendor or new staff, audit what data is readable and how the client stores/logs responses.

## 16. Troubleshooting JMX Connections

| Symptom | Causes to Check | Resolution |
|---|---|---|
| Local JConsole does not see Tomcat | Different user, attach permissions, missing JDK tools | Check JVM PID and OS user; use matching JDK/JConsole |
| `java.rmi.ConnectException: Connection refused` | Registry or connector port not listening | Check `jmxremote.port`, `rmi.port`, and service |
| Registry connects yet JConsole times out | Stub contains unreachable hostname/port | Check `java.rmi.server.hostname`, firewall/NAT, and both ports |
| Host in stub is localhost or wrong private IP | Wrong advertised address | Set a hostname routable from the collector |
| Authentication failed | Bad credentials, missing perms, or bad JAAS setup | Check account/trust, file permissions, and JMX auth |
| Access denied on `set`/`invoke` | Read-only account or blocking policy | Verify whether write access is actually justified |
| `SSLHandshakeException: PKIX path building failed` | Client does not trust JMX TLS endpoint CA | Fix the client's truststore |
| `bad_certificate` / `certificate_required` | Missing or rejected mTLS client cert | Check client keystore, EKU, CA, and truststore |
| RMI registry SSL error | Client lacks registry SSL support or bad cert config | Check JMX TLS config and client socket factories |
| `InstanceNotFoundException` | Wrong `ObjectName` or bean unregistered | Re-run `queryNames`; check redeployed Context/Connector |
| `AttributeNotFoundException` | Wrong attribute name or different bean impl | Inspect `MBeanInfo` before calling `get` |
| `currentThreadsBusy` MBean missing | Wrong Connector/Executor name or unexpected pool setup | Query ThreadPool/Executor and actual config |
| `maxThreads=-1` | Connector uses shared `Executor` | Read actual limit from `Executor` MBean |
| `activeSessions` mismatches online users | Anonymous sessions, multi-sessions, clustering, or metric definition | Check Session Manager and metric definitions |
| JMX Proxy returns 401/403 | Missing credentials or lacks `manager-jmx` role | Check Manager Realm/roles and network restrictions |
| JMX Proxy errors on `get` | Mismatched `ObjectName`/`att`/`key` | Query first; inspect `MBeanInfo` and `CompositeData` keys |
| Metrics spike after restart | Collector miscalculates counter resets | Detect restarts and handle counter resets |
| Metric collection spikes CPU | Polling too frequently, broad `queryNames`, dumping too many MBeans | Reduce polling rate and narrow observed MBeans |

### 16.1. 10-Step Triage Workflow

1. Confirm correct Tomcat PID/instance/host and Java version.
2. Check local JMX first if host access is authorized.
3. If remote, identify both the registry port and connector port.
4. Check bind IP, advertised hostname, and routing from collector.
5. Check firewall ACLs and verify only authorized sources are permitted.
6. Verify TLS/mTLS, truststores, and authentication.
7. Once connected, query `ObjectName` patterns instead of guessing names.
8. Read `MBeanInfo` and attributes before building dashboards/alerts.
9. Verify metrics across deploys/restarts and over time.
10. Turn off unnecessary debug flags, scrub logs/secrets, and document root cause.

### 16.2. When an Expected MBean Is Missing

Do not assume Tomcat lacks that feature. Possible reasons:

- Service/Engine domain is not `Catalina`.
- Connector uses another protocol or name.
- Component is not enabled.
- Tomcat version registers the MBean under a different `type`/`name`.
- App undeployed or Context version changed.
- JDBC pool uses an implementation that does not publish the expected MBean.

Run `queryNames("*:*")` in a controlled tool when exploring if necessary, while avoiding dumping full output to public HTTP/logs. Once the bean is located, switch the collector to a narrow pattern.

## 17. Three Practical Scenarios

### 17.1. Rising Busy Threads and HTTP Latency

Suppose a dashboard shows:

~~~text
Connector: http-nio-8080
currentThreadsBusy: 180
currentThreadCount: 200
maxThreads: 200
request rate: 40 request/s
error ratio: rose from 0.2% to 3%
~~~

Steps:

1. Verify the `ThreadPool` MBean matches the Connector and no shared `Executor` is used.
2. Check busy threads across consecutive samples to rule out transient noise.
3. Compare request rate against processing time; high busy threads at low RPS suggest blocked I/O.
4. Inspect connection pools, database latency, and outbound service calls.
5. Capture thread dumps per authorized diagnostic procedure to locate `WAITING`/`BLOCKED` stacks.
6. Read HTTP errors alongside app logs to pinpoint the root cause.

Do not blindly bump `maxThreads` from 200 to 1000. If requests are queued behind a 20-connection database pool, adding threads only lengthens queues, increases memory usage, and degrades performance. JMX reveals symptoms, not automatically the optimal fix.

### 17.2. Rapid Session Growth After a Deploy

Suppose the `/shop` Manager MBean shows `activeSessions` jumping from 1000 to 5000 within minutes.

Steps:

1. Identify the exact Context/version; check for parallel deployment.
2. Inspect `sessionCounter` and `expiredSessions` alongside `activeSessions`.
3. Correlate with traffic/new clients, login errors, and cookie policies.
4. Check if the app unconditionally creates new sessions via `request.getSession(true)` on every request.
5. Check session cookie `Path`, `Domain`, `Secure`, `SameSite`, and proxy headers if browsers keep dropping cookies.
6. Assess session timeout, session size, and heap consumption.

Rising session counts do not guarantee rising real users. A bug creating a fresh session on every request produces the exact same graph.

### 17.3. Remote JMX Connects to Registry Yet Fails on MBeans

Suppose:

~~~text
JConsole -> tomcat-mgmt.example.internal:9010: OK to registry
JConsole -> remote MBean server: timeout
Tomcat startup options:
  jmxremote.port=9010
  rmi.port=9011
  java.rmi.server.hostname=127.0.0.1
~~~

Most likely cause: the registry returns a stub advertising `127.0.0.1:9011` to the remote client. From JConsole's workstation, `127.0.0.1` refers to the workstation itself, not the Tomcat server.

Remediation:

1. Check the advertised host in the RMI stub.
2. Set a hostname/IP routable from the management client.
3. Bind JMX to the internal interface per policy.
4. Allow only the collector to reach the required registry and connector ports.
5. Keep TLS/auth/mTLS enabled and re-test both steps end to end.

Never set `java.rmi.server.hostname` to a public IP and open broad firewall rules just to resolve a timeout. Doing so turns the management plane into a severe attack surface.

## 18. Pre-Production JMX Deployment Checklist

### 18.1. Access Scope

1. Clear justification exists for JMX rather than Manager status or a minimal exporter.
2. Authorized collectors, jump hosts, and operator groups are identified.
3. Remote JMX listens only on management networks, never exposed to the Internet.
4. Network ACLs allow only required source IPs and necessary RMI ports.
5. Neither `authenticate=false` nor `ssl=false` exists in remote production configs.
6. If using JMX Proxy, Manager is restricted by IP/TLS and `manager-jmx` is limited to approved admins.
7. `manager-jmx` users are never shared with `manager-gui` or everyday browsing accounts.

### 18.2. Identity and TLS Protection

8. TLS certificates/CAs are valid; clients verify hostnames and chains.
9. For mTLS, client keys/certs and server truststores are properly configured.
10. RMI registry TLS is secured appropriately and clients support that configuration.
11. If password files are used, only the service account can read them and they stay out of Git; stronger auth is preferred in production.
12. Read-only access for collectors is separated from read-write access for admins.
13. Credential/certificate rotation and access revocation procedures exist.

### 18.3. Metric Collection and Interpretation

14. Real `ObjectName`s are discovered via `queryNames`/`MBeanInfo` instead of hardcoded guesses.
15. Internal `ThreadPool`s are distinguished from shared `Executor`s.
16. Counters vs. gauges, units, and reset behaviors are properly documented.
17. Dashboards account for restarts, redeploys, and Context versions.
18. Secrets, tokens, usernames, and session IDs are never exported as metric labels.
19. Scrape intervals and query patterns avoid unnecessary overhead.
20. Alerts combine multiple signals and are tested against real saturation scenarios.

### 18.4. Operations and Changes

21. `set`/`invoke` are never executed during read-only checks.
22. Approved operations, impacts, maintenance windows, and rollbacks are documented.
23. Auditing/logging is enabled where supported alongside supplementary network monitoring.
24. Runbooks cover failures where the registry port connects yet the connector port does not.
25. After restarts or Tomcat/JDK upgrades, connections, `ObjectName`s, attributes, and exporter mappings are re-verified.

## 19. Self-Check Questions

**Question 1.** JConsole connects to port 9010 and then fails. Where could the cause lie?

**Suggested answer:** JMX/RMI uses a two-step connection; the RMI connector port may be blocked by a firewall or `java.rmi.server.hostname` in the stub points to an unreachable address. Verify both registry and connector ports, bind host, and advertised hostname.

**Question 2.** Why is `manager-jmx` inappropriate for someone who only needs a `requestCount` dashboard?

**Suggested answer:** `manager-jmx` grants access to JMX Proxy, which can set attributes and invoke MBean operations. Using `manager-status` or a read-only metrics exporter provides a much narrower privilege scope.

**Question 3.** If a Connector's `maxThreads` in JMX equals `-1`, is Tomcat broken?

**Suggested answer:** Not necessarily. A Connector using a shared `Executor` can report `maxThreads=-1` because its internal `maxThreads` attribute is unused. Check the `Executor` MBean and Connector config.

**Question 4.** A chart shows `requestCount` rising from 100000 to 106000 over 60 seconds. What is the RPS?

**Suggested answer:** Delta = 6000, RPS = 6000/60 = 100. If the process restarted between samples, counter resets must be handled rather than subtracting naively.

**Question 5.** Why does running `LocalMBeanInspector` with `java` in a new process fail to see Tomcat's `Catalina` MBeans?

**Suggested answer:** `ManagementFactory.getPlatformMBeanServer` returns the current JVM's `MBeanServer`. Inspecting a separate Tomcat process requires a `JMXConnector`/attach or an agent/exporter running inside Tomcat.

**Question 6.** JMX has SSL enabled, yet accounts use weak password files. Is it secure?

**Suggested answer:** No. TLS protects only the transport channel; strong authentication, file permissions, access controls, network isolation, password rotation, registry SSL/mTLS, and auditing are still required.

## 20. Conclusion

JMX provides a detailed view into the JVM and Tomcat internals via MBeans. Key groups include `java.lang` (Memory, Threading, Runtime, GC) and `Catalina` (ThreadPool, GlobalRequestProcessor, Manager, Connector, Executor). Reading the right `ObjectName`s and attributes lets operators analyze thread saturation, request errors, session activity, and runtime state.

Remote JMX on standard JVMs relies on an RMI registry plus an RMI connector, requiring careful setup of both ports, bind host, advertised hostname, and firewalls. Never expose management interfaces to the Internet; apply TLS, authentication, authorization, and management-network isolation. While Manager's JMX Proxy Servlet is convenient over HTTP, its operational power means `manager-jmx` must never be treated as a read-only privilege.

When building monitoring, inspect `MBeanInfo` instead of guessing names, distinguish gauges from counters, handle counter resets, and restrict exported data. **JMX empowers diagnostics and control over Tomcat; precisely because it grants control, it must be guarded like a critical administrative port.**

## 21. References

- Apache Tomcat 10.1 - Monitoring and Managing Tomcat: https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html
- Apache Tomcat 10.1 - Manager App How-To, JMX Proxy Servlet: https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html
- Apache Tomcat 10.1 - Security Considerations, JMX: https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html
- Apache Tomcat 10.1 - MBeans Descriptors How-To: https://tomcat.apache.org/tomcat-10.1-doc/mbeans-descriptors-howto.html
- Apache Tomcat 10.1 - The HTTP Connector: https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1 - The Manager Component (HTTP sessions): https://tomcat.apache.org/tomcat-10.1-doc/config/manager.html
- Oracle Java 21 - Monitoring and Management Using JMX Technology: https://docs.oracle.com/en/java/javase/21/management/monitoring-and-management-using-jmx-technology.html
- Oracle Java 21 - Java SE Monitoring and Management Guide: https://docs.oracle.com/en/java/javase/21/management/
- Java SE - JMX API `javax.management`: https://docs.oracle.com/en/java/javase/21/docs/api/java.management/javax/management/package-summary.html
- Java SE - JMX Remote API: https://docs.oracle.com/en/java/javase/21/docs/api/java.management/javax/management/remote/package-summary.html
- Prometheus JMX Exporter (upstream project): https://github.com/prometheus/jmx_exporter