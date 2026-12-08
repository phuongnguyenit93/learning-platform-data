# Port Already in Use and Binding to the Wrong Address

## 1. Objectives and Scope

In Apache Tomcat operations, errors such as **Address already in use**, **Cannot assign requested address**, **Permission denied**, or a Connector unreachable from a reverse proxy are often lumped together as “Tomcat port failed.” In reality, these are distinct situations: another process holds the socket, Tomcat tries to bind an IP absent on the host, the service account lacks privileges, configuration listens only on loopback, or the application runs inside a different network namespace.

This lesson belongs to the **Troubleshooting** chapter of the `RUNTIME_SERVLET_CONTAINER_TOMCAT` module. It focuses on Tomcat as a servlet container: Server/Service/Connector, startup lifecycle, WAR deployment, HTTP/HTTPS/AJP ports, IP addresses, IPv4/IPv6, reverse proxies, TLS, logging, and safely restoring service on Linux, Windows, VMs, Docker, and Kubernetes.

After this lesson, readers will be able to:

- Explain accurately how a TCP listening socket is identified by protocol, local address, address family, local port, and network namespace.
- Distinguish port collisions (`EADDRINUSE`), binding a nonexistent local IP (`EADDRNOTAVAIL`), missing privileges (`EACCES`), and client-side refused/timeout connections.
- Read the actual root cause in Catalina logs instead of stopping at “LifecycleException.”
- Identify the process/PID or service holding a port using `ss`, `lsof`, `fuser`, `Get-NetTCPConnection`, and `netstat`.
- Spot two Tomcat instances sharing `server.xml` or `CATALINA_BASE` when meant to run independently.
- Configure `Connector.address`, `Connector.port`, `Server.portOffset`, shutdown port, and `bindOnInit` properly for the context.
- Distinguish the default HTTP Connector bind behavior from the AJP Connector's default bind address.
- Handle IPv4/IPv6, wildcard binds, hostname resolution, and Java networking preferences.
- Explain why `127.0.0.1` suits a same-namespace proxy yet fails when the proxy runs on another host or Pod.
- Troubleshoot Docker port publishing, Kubernetes Service/Pod networking, `hostNetwork`/`hostPort`, and node port conflicts.
- Verify TCP connectivity, HTTP Host/Context routing, and TLS certificates/SNI layer by layer.
- Write evidence-backed checklists and runbooks with bounded blast radius and rollback before touching production.

Examples use **Tomcat 10.1, Java 17/21, HTTP 8080, HTTPS 8443, and AJP 8009** as illustrative values. Never assume every Tomcat instance enables all three Connectors. Every production configuration change or stop/restart must follow system ownership and change-window policies.

## 2. Understanding Sockets, Addresses, and Ports Accurately

A TCP server socket listens on a **local address and port** within a specific network namespace and address family. Individual TCP connections are distinguished by the 4-tuple of source and destination IP/port, yet the exclusivity rules for a **listening port** differ from multiple established connections passing through one port.

~~~mermaid
flowchart LR
    C["Client TCP source IP:ephemeral-port"]
    N["Network / NAT / LB"]
    A["Tomcat Connector socket"]
    S["Servlet pipeline"]
    C --> N -->|"destination IP:port"| A --> S
~~~

### 2.1. A Port Is Not “Occupied” Across the Entire Network

Example port 8080:

~~~text
Host A / network namespace A: 127.0.0.1:8080
Host B / network namespace B: 127.0.0.1:8080
Container C / namespace C:    0.0.0.0:8080
~~~

All three endpoints coexist because they sit in distinct network namespaces. Conversely, two services inside the **same network namespace** generally cannot bind overlapping TCP address/port combinations simultaneously. Special OS socket-reuse flags exist, yet those are not standard ways to run arbitrary Tomcat Connectors on identical endpoints.

### 2.2. Wildcard Bind vs. Specific-Address Bind

| Configured address | Typical practical meaning | Who can connect? |
|---|---|---|
| `127.0.0.1` | IPv4 loopback of the current namespace | Processes in the same namespace via loopback |
| `0.0.0.0` | IPv4 wildcard: all IPv4 addresses in the namespace | Clients reaching any local interface allowed by firewall/NAT |
| `192.0.2.10` | One specific IPv4 address bound to a local interface | Clients routed to that exact IP |
| `::1` | IPv6 loopback | IPv6 clients in the same namespace |
| `::` | IPv6 wildcard | IPv6; may also accept IPv4-mapped depending on JVM/OS/socket settings |
| `hostname` | Resolved to an address at bind time | Depends on DNS/hosts and whether that IP exists locally |

`192.0.2.10` belongs to a documentation IP range, **not** an IP to put into production unless it belongs to your network.

For **Tomcat 10.1 NIO/NIO2 Java Connectors**, official docs state that configuring a wildcard address `0.0.0.0` or `::` can listen on both IPv4 and IPv6 by default unless JVM system properties override behavior. Therefore, seeing `[::]:8080` does not guarantee IPv4 is inactive; verify explicitly using both `curl -4` and `curl -6`.

### 2.3. Wildcard and Loopback Can Overlap

Within the same IPv4 namespace:

~~~text
Process A: 0.0.0.0:8080   (all IPv4 interfaces)
Process B: 127.0.0.1:8080 (falls inside the wildcard range)
~~~

Normally B fails to bind because A already holds the wildcard. Conversely, two **distinct** specific addresses can share a port—such as `127.0.0.1:8080` and `192.0.2.10:8080`—if OS/network settings allow and both IPs exist on the host.

Never abuse address differences to sidestep policy: an HTTP Connector should expose only the interfaces required by topology.

### 2.4. `LISTEN` Is Not `TIME_WAIT`

| TCP state | Meaning | Proves the port is held by a listener? |
|---|---|---|
| `LISTEN` | Socket awaiting inbound connections | Yes, for the displayed address/port/family |
| `ESTABLISHED` | An active TCP connection exchanging data | Not a new listening socket |
| `TIME_WAIT` | Post-close TCP teardown state | Does not automatically mean a service is still listening |
| `CLOSE_WAIT` | Peer closed one direction; local side has not closed yet | Does not automatically prove a listen bind conflict |

Seeing many `TIME_WAIT` sockets with local port 8080 does not explain why Tomcat cannot bind. Inspect the **`LISTEN` socket owner** and specific bind rules; some OSes/socket options exhibit edge cases on rapid restarts, yet you should never flip `reuseAddress` or kill processes based solely on `TIME_WAIT` counts.

### 2.5. TCP Differs from UDP

The Tomcat HTTP/HTTPS/AJP connectors discussed here use TCP. A process listening on `UDP/8080` does not mean it occupies `TCP/8080`. Filter OS tools by protocol. Likewise, Kubernetes Services declare both TCP and UDP ports; never diagnose TCP issues using UDP scan outputs.

### 2.6. Local Bind and Network Reachability Are Separate Problems

Tomcat can bind `0.0.0.0:8080` cleanly while remote clients still time out due to firewalls, security groups, network policies, or routing. Conversely, Tomcat binds `127.0.0.1:8080` and `curl localhost` returns 200 while a remote load balancer cannot connect. **Binding cleanly does not guarantee reachability from everywhere.**

## 3. Distinguishing Initial Error Signatures

Messages commonly seen in Java/Tomcat:

~~~text
java.net.BindException: Address already in use: bind
java.net.BindException: Cannot assign requested address: bind
java.net.SocketException: Permission denied
org.apache.catalina.LifecycleException: Protocol handler initialization failed
org.apache.coyote.AbstractProtocol.init
~~~

Actual output varies by JDK, OS, Connector, and code path. These lines are **illustrative samples**, not verbatim stack traces for a specific release.

### 3.1. `Address already in use` (`EADDRINUSE`)

Typically another listener already holds the endpoint—for example, an older Tomcat still running on 8080 or another service holding a wildcard bind. Always inspect address family, network namespace, and `server.xml`/`portOffset`; seeing `8080` in a stack trace alone never proves which process holds it.

### 3.2. `Cannot assign requested address` (`EADDRNOTAVAIL`)

Tomcat tried to bind an IP address **absent on the machine/namespace at startup**, such as `192.0.2.10` copied into a VM whose IP is `10.30.1.15`, or a cloud IP that changed after replacing a network interface.

This is **not** a port conflict. Changing the port from 8080 to 8181 will not conjure a nonexistent IP address.

### 3.3. `Permission denied` (`EACCES`)

Can stem from privileged ports, Linux capabilities policy, OS security modules, firewall/service restrictions, or system protections. For example, on many Linux hosts, binding a TCP port below `net.ipv4.ip_unprivileged_port_start` requires special privileges. That threshold can vary by configuration, including inside containers.

**Never** fix this by running Tomcat as `root` or Windows Administrator by default. Place a reverse proxy on 80/443 or use approved least-privilege grants, while auditing security boundaries.

### 3.4. `Connection refused`

The client sent SYN to the endpoint, yet no listener accepted at that address/port, or the network stack/firewall actively rejected it. This is a **client-side connect failure**, not proof Tomcat logged `BindException`. Inspect listeners, addresses, firewalls, and proxy targets.

### 3.5. `Connection timed out`

Usually points to dropped packets, broken routing/NAT/security policy, server overload, or an unresponsive endpoint. Distinct from `refused`; never blame “another service occupying the port” immediately.

### 3.6. HTTP 404/502/503

- 404: an HTTP server responded, yet Host/Context/Servlet mapping failed.
- 502: the proxy failed to receive a valid response from upstream.
- 503: upstream/app/LB is unready or overloaded depending on architecture.

Distinguish these via logs and HTTP routing. They are **not** direct proof of a socket bind error.

### 3.7. HTTPS on an HTTP Port and Vice Versa

A TCP listener on 8443 can be serving plain HTTP without TLS configured, while port 8080 could be serving TLS if configured that way. Port numbers **do not define protocols**. Verify TLS handshakes with the right URL/`openssl s_client` instead of assuming a successful TCP connect means the protocol matches.

## 4. Which Ports Does a Tomcat Server Use?

~~~mermaid
flowchart TD
    S["Server in conf/server.xml"]
    P["Shutdown listener: Server.port, if enabled"]
    SV["Service"]
    E["Engine / Host / Context"]
    H["HTTP Connector: TCP 8080"]
    T["HTTPS Connector: TCP 8443"]
    A["AJP Connector: TCP 8009, if enabled"]
    S --> P
    S --> SV --> E
    SV --> H
    SV --> T
    SV --> A
    H --> E
    T --> E
    A --> E
~~~

### 4.1. HTTP Connector

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           address="127.0.0.1"
           connectionTimeout="20000" />
~~~

This fits when a reverse proxy runs in the **same network namespace** or test clients hit localhost. Never blindly copy `address="127.0.0.1"` when the proxy sits on another host.

Tomcat 10.1 HTTP NIO/NIO2 Connectors **default to listening on all local addresses** if `address` is omitted. That can expose HTTP more broadly than intended. Specify `address` explicitly when topology requires restricted exposure.

### 4.2. HTTPS Connector

~~~xml
<Connector port="8443"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           SSLEnabled="true">
    <SSLHostConfig protocols="TLSv1.2,TLSv1.3">
        <Certificate
            certificateKeystoreFile="conf/https.p12"
            certificateKeystoreType="PKCS12"
            certificateKeystorePassword="REPLACE_WITH_MANAGED_SECRET"
            type="RSA" />
    </SSLHostConfig>
</Connector>
~~~

This illustrates TLS structure only. Never store real keystore passwords in source repositories. If binding succeeds while the certificate fails hostname/chain checks, that is a **post-bind** TLS failure requiring separate checks.

### 4.3. AJP Connector

~~~xml
<Connector port="8009"
           protocol="AJP/1.3"
           address="127.0.0.1"
           secretRequired="true"
           secret="REPLACE_WITH_STRONG_SECRET" />
~~~

Per Tomcat 10.1 documentation, **the AJP Connector defaults to binding loopback**, unlike the HTTP Connector. AJP demands strict security boundaries: secrets, trusted proxies, and firewall/network policies. Never open `0.0.0.0:8009` to public networks just to fix a refused proxy connection.

### 4.4. Shutdown Port Is a Separate Port

~~~xml
<Server port="8005" shutdown="SHUTDOWN">
    ...
</Server>
~~~

Port 8005 is a **TCP shutdown listener**, not HTTP. Two Tomcat instances both trying to bind 8005 will collide even if the new instance moved HTTP from 8080 to 8181.

Tomcat allows `Server.port="-1"` to disable the shutdown socket. Per official docs, this works well with Apache Commons Daemon/Windows Service or proper service managers, yet **is incompatible with stopping via standard `catalina.sh stop` / `shutdown.sh` scripts** that rely on the shutdown port. Validate your lifecycle design before changing it.

### 4.5. One Tomcat Server Can Host Multiple Services/Connectors

A single Tomcat process can manage multiple Connectors and ports. Inventory all Connectors rather than just grepping `8080`. One Connector failing may not force the whole Tomcat process to exit, depending on `throwOnFailure` and lifecycle error handling.

### 4.6. Shared Executor Is Not a TCP Port

Tomcat's `StandardThreadExecutor` manages request-processing worker threads; it **does not listen on TCP**. When all workers are busy, clients time out, yet the executor is not “occupying a port.” Never edit `maxThreads` to fix a true Connector `BindException`.

## 5. Misleading `server.xml` Settings

### 5.1. `Connector.address`

~~~xml
<Connector port="8080"
           protocol="org.apache.coyote.http11.Http11NioProtocol"
           address="127.0.0.1" />
~~~

`address` specifies the **local IP the socket binds to**—not the end-user URL, public hostname, or reverse proxy IP. When clients connect from another host, align interfaces, routing, and security policies with architecture.

### 5.2. `Connector.port`

`port` is the local TCP port the Connector requests before `Server.portOffset` is applied. `0` is supported by Tomcat to pick an ephemeral port at bind time, mainly for embedded/testing harnesses; never use it arbitrarily for production services targeted by fixed LB upstreams.

### 5.3. `Server.portOffset`

~~~xml
<Server port="8005" portOffset="1000" shutdown="SHUTDOWN">
    <Service name="Catalina">
        <Connector port="8080" protocol="HTTP/1.1" />
        <Connector port="8443" protocol="HTTP/1.1" SSLEnabled="true">
            <!-- TLSHostConfig/Certificate must be added for real use -->
        </Connector>
    </Service>
</Server>
~~~

Here, an offset of 1000 places **shutdown** at 9005, **HTTP** at 9080, and **HTTPS** at 9443 (once the TLS Connector config is completed and valid). This XML snippet is incomplete and cannot boot as-is.

Never inspect `8080` while overlooking `portOffset`, missing that the actual listening port became `9080`. `portOffset` applies to `Server.port` and nested Connector ports; it does not automatically remap public proxy ports.

### 5.4. `bindOnInit`

Tomcat 10.1 Connectors support:

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           bindOnInit="true" />
~~~

By default `bindOnInit="true"`: the server socket binds during Connector **initialization** rather than waiting for start, and unbinds on destroy. With `bindOnInit="false"`, binding occurs at **start** and unbinding at stop.

This matters especially for **`catalina configtest`**: `configtest` executes load/init, so with `bindOnInit="true"` it **can detect port conflicts during `configtest`**. Even so, `configtest` does not prove Host/Context/WAR health or HTTP readiness. With `bindOnInit="false"`, some bind errors surface only at real startup.

### 5.5. `throwOnFailure`

Per Tomcat 10.1 HTTP Connector docs, `throwOnFailure` defaults to `false`: lifecycle failures may be logged without propagating to abort the entire startup. System property `org.apache.catalina.startup.EXIT_ON_INIT_FAILURE` alters this default. Therefore **never mark a deployment PASS solely on launcher exit code or a live Java PID**; test every expected listener and route.

### 5.6. `proxyName`, `proxyPort`, and `scheme` Do Not Change Bindings

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           proxyName="orders.example.internal"
           proxyPort="443"
           scheme="https"
           secure="true" />
~~~

These proxy/URL attributes influence the server name, port, and scheme reported to applications in certain topologies; they **never** make Tomcat bind port 443 or `orders.example.internal`. Behind a reverse proxy, handle `RemoteIpValve`/forwarded headers, trust boundaries, and `Host` mappings separately.

### 5.7. Spring Boot `server.address` Does Not Configure External Tomcat

When a Spring Boot WAR deploys to **standalone Tomcat**, Connector bindings live in Tomcat's `server.xml` or service config. Spring Boot properties like `server.port` and `server.address` control the **embedded servlet container** when running executable JAR/WARs via `java -jar`; they do not configure an external Tomcat's Connectors.

### 5.8. Never “Fix” a Port Mismatch by Changing the Client URL Only

If Tomcat listens on 8080 while the proxy points to 8181, changing a browser URL to `:8181` only shifts where things break. Identify who owns the port: Tomcat Connector, Docker host publishing, Kubernetes Service/`targetPort`, Nginx upstream, or LB health check target.

## 6. Reading Logs at the Right Component and Timestamp

Illustrative stack trace:

~~~text
SEVERE [main] org.apache.catalina.core.StandardService.initInternal
Failed to initialize connector [Connector["http-nio-8080"]]
org.apache.catalina.LifecycleException: Protocol handler initialization failed
Caused by: java.net.BindException: Address already in use: bind
~~~

Class names, threads, phrasing, and log levels vary by version, OS, and Connector. Start at the specific **`Caused by`** alongside the **Connector name and actual port**, then compare against sockets currently in `LISTEN`.

### 6.1. Log Files and Sinks to Inspect

~~~text
CATALINA_BASE/logs/catalina.YYYY-MM-DD.log
CATALINA_BASE/logs/localhost.YYYY-MM-DD.log
stdout/stderr under systemd journal, Windows Service wrapper, or container logs
application logs of the WAR if startup progressed into the app
~~~

Do not assume every environment writes `catalina.out`; JULI logging and service managers redirect streams differently. Never look at an empty `stdout` file and conclude no `BindException` occurred.

### 6.2. Reading Before and After Errors Chronologically

Collect:

1. Timestamp and which instance failed startup.
2. Connector name, protocol, address, port, and any `portOffset`.
3. Exact `IOException` / `BindException`.
4. Whether the failure hit during `init` or `start`, factoring in `bindOnInit`.
5. Whether sibling Connectors started normally.
6. Whether expected HTTP/HTTPS/AJP health checks pass or fail.
7. Whether the service manager treats the process as active, failed, or crash-looping.

### 6.3. Do Not Confuse WAR Errors with Bind Failures

A WAR throwing `ServletException`, `NoClassDefFoundError`, or JNDI `NameNotFoundException` can return 404/500/503 even when the HTTP Connector bound cleanly. Changing 8080 to 8181 will not fix that WAR. Diagnose layer by layer, moving to classloader/Servlet/JNDI only after socket binding and HTTP routing are verified.

## 7. Linux: Finding the Process Actually Holding a Listening Port

Use read-only socket inspection tools first, then inspect the PID. None of the commands below **stop or modify processes**.

### 7.1. `ss`: First Tool to Try

~~~sh
ss -ltnp
ss -ltnp '( sport = :8080 )'
~~~

Flags: `-l` listening sockets only; `-t` TCP; `-n` numeric ports instead of name resolution; `-p` show process info where permitted. Example:

~~~text
State  Recv-Q Send-Q Local Address:Port Peer Address:Port Process
LISTEN 0      100    0.0.0.0:8080       0.0.0.0:*         users:(("java",pid=24150,fd=61))
~~~

Output is illustrative. Missing PID info usually means `/proc` permissions are restricted or another user owns the process. Never assume a listener has no owner; use authorized operational privileges and check namespaces.

### 7.2. `lsof`: Cross-Checking TCP `LISTEN`

~~~sh
lsof -nP -iTCP:8080 -sTCP:LISTEN
~~~

Example:

~~~text
COMMAND   PID USER    FD TYPE DEVICE NODE NAME
java    24150 tomcat  61u IPv6  ...   TCP *:8080 (LISTEN)
~~~

`lsof` is absent in many minimal container images. On locked-down production hosts, prefer built-in tools or approved debug channels instead of installing packages ad hoc.

### 7.3. `fuser`: Inspect Only, Never Kill Blindly

~~~sh
fuser -n tcp 8080
~~~

This prints PIDs associated with that TCP port when permitted. **Never run `fuser -k 8080/tcp`**, `kill -9`, or stop services just because a PID appeared: it could be another production JVM, a reverse proxy, or a process you do not own.

### 7.4. Verifying Which Instance Owns a PID

Suppose `PID=24150`:

~~~sh
ps -p 24150 -o pid,ppid,user,etime,args
readlink -f /proc/24150/cwd
~~~

Verify service account, process start time, `CATALINA_HOME`, `CATALINA_BASE`, systemd unit/container identity, and JVM startup flags. Seeing `java` alone never tells you whether it is standalone Tomcat, embedded Spring Boot, a Maven test, or an IDE process.

Command lines may contain credentials, tokens, or sensitive paths. Record only sanitized identifiers in tickets/incident logs rather than pasting raw flags verbatim.

### 7.5. When the PID Vanishes Between Two Commands

A crashing service may restart continuously, yielding a different PID between `ss` and `ps`. That signals a crash loop or two automation controllers fighting to launch services. Gather timestamps and service logs; never use a stale PID from minutes earlier to stop a process.

### 7.6. IPv6 `LISTEN` Does Not Mean IPv4 Is Disabled

Example:

~~~text
LISTEN 0 100 [::]:8080 [::]:* users:(("java",pid=24150,fd=61))
~~~

Under Java NIO/NIO2 dual-stack sockets, an IPv6 wildcard listener can accept IPv4 via IPv4-mapped addresses. Test explicitly:

~~~sh
curl -4 --connect-timeout 2 --max-time 5 -i http://localhost:8080/orders/health
curl -6 --connect-timeout 2 --max-time 5 -i http://localhost:8080/orders/health
~~~

`/orders/health` is only an example app-provided endpoint. Receiving 404 can still mean the server bound and parsed HTTP properly; verify the right Context/Host.

### 7.7. Inspect Inside the Right Network Namespace

In Docker/Kubernetes, the host may display a port-forward/proxy process while Tomcat listens inside the container namespace. Checking `ss` on the host alone misses container-internal sockets. Where authorized, inventory listeners in both host and app namespaces before claiming a port conflict.

## 8. Windows: Identifying `OwningProcess` and Services

Tomcat can run via `catalina.bat`, Windows Service/Procrun, an IDE, or another Java launcher. Address/port ownership rules remain identical to Linux.

### 8.1. PowerShell `Get-NetTCPConnection`

~~~powershell
Get-NetTCPConnection -State Listen -LocalPort 8080 |
    Select-Object LocalAddress,LocalPort,OwningProcess
~~~

Example:

~~~text
LocalAddress LocalPort OwningProcess
------------ --------- -------------
0.0.0.0           8080         24150
~~~

If output shows multiple IPv4/IPv6 records, inspect every local address and PID rather than lumping them together as “one port.”

### 8.2. From PID to Process and Command Line

~~~powershell
Get-Process -Id 24150
Get-CimInstance Win32_Process -Filter 'ProcessId = 24150' |
    Select-Object ProcessId,Name,ExecutablePath,CommandLine
~~~

Never paste `CommandLine` strings containing credentials into logs or tickets. Querying processes owned by other service accounts may require elevated privileges; never interpret access denied as “the process does not exist.”

### 8.3. `netstat` and `tasklist`

~~~cmd
netstat -ano -p tcp
tasklist /FI "PID eq 24150"
~~~

`netstat` prints `LISTENING`, `ESTABLISHED`, and other states together. Filter strictly for *Local Address* and `LISTENING`; a remote port 8080 in an established outbound connection does not mean Tomcat holds local 8080.

### 8.4. Mapping a PID to a Windows Service

~~~powershell
Get-CimInstance Win32_Service |
    Where-Object { $_.ProcessId -eq 24150 } |
    Select-Object Name,DisplayName,State,StartName,PathName
~~~

With a verified service name:

~~~powershell
sc.exe queryex TomcatOrders
sc.exe qc TomcatOrders
~~~

`TomcatOrders` is an illustrative name. In PowerShell, always type `sc.exe` instead of `sc` (which aliases `Set-Content`). Never stop a production service with a similar display name by mistake.

### 8.5. `HTTP.sys` and Port Reservations

Some Windows services share `HTTP.sys`, showing `System` / PID 4 as listener owner. **Read-only** diagnostic commands:

~~~powershell
netsh http show servicestate
netsh http show urlacl
netsh interface ipv4 show excludedportrange protocol=tcp
~~~

A URL ACL does not guarantee an active TCP `LISTEN` socket. Excluded port ranges or socket reservations can affect bind privileges under specific conditions. Correlate `Get-NetTCPConnection`, Event Viewer/service logs, and exact exceptions before concluding.

Never delete URL ACLs, disable IIS, alter excluded ranges, or try to kill System/PID 4 to free a port; those are system-wide disruptions.

### 8.6. Windows Firewall Does Not Directly Cause `EADDRINUSE`

An inbound firewall block prevents remote clients from reaching Tomcat even after Tomcat enters `LISTEN`. If startup logs `BindException: Address already in use`, find the listener owner first; if startup succeeds while remote clients time out, inspect firewalls and routing.

## 9. When a Connector Tries to Bind a Nonexistent IP

Suppose `server.xml` from node A was copied onto node B:

~~~xml
<Connector port="8080"
           address="10.10.1.12"
           protocol="HTTP/1.1" />
~~~

Node B holds IP `10.10.1.13`, lacking `10.10.1.12` on any interface. Startup throws `Cannot assign requested address` (`EADDRNOTAVAIL`), not `EADDRINUSE`.

### 9.1. Linux: Inspecting Interfaces and IPs

~~~sh
ip -br address
ip -4 address show
ip -6 address show
~~~

The configured address must exist on a local interface in Tomcat's network namespace. Having a route to another machine's IP or a DNS record pointing to it is **not enough** to bind locally.

### 9.2. Windows: Inspecting Addresses

~~~powershell
Get-NetIPAddress |
    Select-Object IPAddress,InterfaceAlias,AddressFamily,PrefixLength,AddressState
~~~

Check `AddressState` and interface status; tentative, deprecated, or inactive IPs may not bind as ready addresses.

### 9.3. A DNS Hostname Does Not Necessarily Belong to This Host

Example:

~~~xml
<Connector port="8080" address="orders.example.internal" />
~~~

If DNS `orders.example.internal` resolves to a **remote load balancer VIP**, Tomcat cannot bind it as a local IP. `Connector.address` expects a **local interface address**, not a public URL. Cleaner design binds a local interface/wildcard guarded by network policy while DNS/LB mapping stays in infrastructure.

### 9.4. Checking Resolution

~~~sh
getent ahosts orders.example.internal
getent hosts localhost
~~~

~~~powershell
Resolve-DnsName orders.example.internal
~~~

Run these inside the target JVM's DNS/network context: a laptop, another VM, or another Kubernetes Pod may resolve different results.

### 9.5. Container Loopback Is Not Host Loopback

A containerized Tomcat binding `127.0.0.1:8080` listens only on loopback **inside that container**. Docker published ports or Kubernetes Services deliver traffic to the container/Pod interface; if Tomcat listens solely on `127.0.0.1` inside the container, external requests cannot reach it. Binding `0.0.0.0` **inside the container** typically suits Service/NAT traffic, paired with firewalls/NetworkPolicy/ingress and without treating it as a public client-facing IP.

### 9.6. Dynamic Cloud Host IPs

Node or VIP IPs can change after autoscaling, node replacement, or NIC swaps. Hardcoding an old node's IP causes `EADDRNOTAVAIL` on replacement nodes. Inject addresses from orchestration or bind stable local interfaces with proper guardrails, keeping network inventory current.

## 10. IPv4, IPv6, and `localhost`: Subtle Failures

### 10.1. `localhost` Is a Name, Not a Single Address

Many OSes map `localhost` to both `127.0.0.1` and `::1`. If a Connector listens only on `127.0.0.1`, connections to `::1` fail; if it listens only on `::1`, IPv4 clients fail. This surfaces often when scripts call `localhost` while the server binds an explicit IP literal.

### 10.2. Testing Each Address Family

~~~sh
curl -4 --connect-timeout 2 --max-time 5 -i http://localhost:8080/orders/health
curl -6 --connect-timeout 2 --max-time 5 -i http://localhost:8080/orders/health
ss -ltnp '( sport = :8080 )'
~~~

HTTP 404 does not mean the port failed to bind; check the exact Context/Host. If one address family gets `Connection refused`, check the listener family and loopback address.

### 10.3. JVM Networking Properties

~~~text
-Djava.net.preferIPv4Stack=true
-Djava.net.preferIPv6Addresses=true
~~~

These are JVM-wide settings affecting all WARs, JDBC/HTTP clients, and DNS resolution. Never toggle them casually in production; review JDK version, OS socket semantics, and test in staging first.

### 10.4. IPv6 Wildcards and IPv4-Mapped Addresses

A `[::]:8080` listener can accept IPv4 traffic on dual-stack hosts depending on JVM/OS and `IPV6_V6ONLY`. A second Connector trying to bind `0.0.0.0:8080` can still collide. Never judge from a single IPv6 line alone; test both IPv4 and IPv6.

### 10.5. Scoped IPv6 Link-Local Addresses

Addresses starting with `fe80::...` are scoped to a specific interface/zone. Never take another node's link-local address as a `Connector.address` or treat it as a generally routable IP for clients.

### 10.6. Bind Address Differs from `Host` Header and SNI

~~~text
Local socket:      0.0.0.0:8443
Public DNS:        orders.example.internal
HTTP Host:         orders.example.internal
TLS SNI:           orders.example.internal
Servlet Context:   /orders
~~~

Proper socket binding does not prove virtual `Host` routing, TLS certificate/hostname matching, or Context path configuration. Test each layer independently.

## 11. Two Tomcat Instances on One Host: Not Just Port 8080

~~~text
CATALINA_HOME=/opt/tomcat-10.1
CATALINA_BASE(A)=/srv/tomcat/instance-a
CATALINA_BASE(B)=/srv/tomcat/instance-b
~~~

Each instance on the same host namespace requires its own PID, config, logs, temp, work, webapps, and non-conflicting ports.

### 11.1. Copying `server.xml` Collides on Multiple Ports

~~~text
HTTP:     8080
HTTPS:    8443
AJP:      8009 (if enabled)
Shutdown: 8005 (if enabled)
~~~

If A and B both bind wildcards on the same VM, the second instance collides across several listeners. Changing HTTP 8080 to 8180 leaves TLS, AJP, and shutdown ports colliding.

### 11.2. Port Offset Has Clear Scope

Instance A:

~~~xml
<Server port="8005" portOffset="0" shutdown="SHUTDOWN">
    <!-- Connector ports inside Service -->
</Server>
~~~

Instance B:

~~~xml
<Server port="8005" portOffset="1000" shutdown="SHUTDOWN">
    <!-- Connector ports keep base values -->
</Server>
~~~

B listens on shutdown 9005, HTTP 9080, HTTPS 9443, and AJP 9009 if enabled. Offsets do not update reverse proxy upstreams or firewall rules automatically. Setting `Server.port="-1"` disables the shutdown socket so standard shutdown scripts may no longer stop the instance as before.

### 11.3. Never Let Two JVMs Share One `CATALINA_BASE`

Two JVMs reading/writing shared `conf/logs/temp/work/webapps` can race on deployments, JSP compilation, session persistence, and log rotation. Always allocate separate `CATALINA_BASE` directories, service identities, and ports.

### 11.4. Service Wrappers Can Use a Different `BASE` Than Your Terminal

A systemd `EnvironmentFile` or Windows Service JVM options may point to a different `CATALINA_BASE`. Editing `server.xml` in BASE A while the service boots from BASE B changes nothing at runtime. Cross-check startup logs, process args, and service configs.

### 11.5. Inventory Table

| Instance | Host / namespace | HTTP | HTTPS | AJP | Shutdown |
|---|---|---:|---:|---:|---:|
| `orders-a` | VM1 | 8080 | 8443 | Off | -1 |
| `reports-b` | VM1 | 8180 | 8543 | Off | -1 |
| `orders-c` | VM2 | 8080 | 8443 | Off | -1 |

VM1 and VM2 can reuse ports because they inhabit separate namespaces. With `shutdown="-1"`, lifecycle relies on an appropriate service manager rather than a shutdown socket.

## 12. systemd and Linux Service Managers

Production Tomcat often runs as a unit:

~~~sh
systemctl status tomcat-orders.service
systemctl show tomcat-orders.service -p MainPID -p User -p ExecStart -p Environment
journalctl -u tomcat-orders.service --since "15 minutes ago" --no-pager
~~~

Unit names are illustrative. These commands read state without stopping the process.

### 12.1. Two Units Fighting Over One Port

If `tomcat-orders.service` and `tomcat-reports.service` both configure `0.0.0.0:8080`, one fails to bind. Verify the PID owner and change history, identify the legitimate owner, and assign dedicated ports or addresses in source-of-truth config alongside explicit proxy targets.

Never stop an active unit simply because it grabbed the port first; it may be the live production owner.

### 12.2. systemd Socket Activation

A service using a systemd socket unit leaves PID 1 holding the listener. If `ss` shows `systemd` instead of `java`, inspect the socket unit and paired service. Traditional standalone Tomcat does not automatically adopt arbitrary socket-unit file descriptors without custom integration.

### 12.3. JVM Active Even When One Connector Fails

Tomcat can keep running after a Connector fails depending on `throwOnFailure` or `EXIT_ON_INIT_FAILURE`. `systemd` status `active` is insufficient; verify every expected listener and HTTP endpoint and inspect Catalina logs.

### 12.4. Low-Port Permissions

Ports 80 and 443 can require elevated privileges or capabilities under Linux defaults. A safer architecture puts a reverse proxy/LB on 80/443 while Tomcat binds 8080 internally. Avoid elevating the entire JVM to `root` just to resolve `Permission denied`.

### 12.5. Restarts Require Draining and Rollback Plans

If a node holds local sessions or in-flight requests, restarting abruptly drops requests and wipes local sessions. In a cluster, drain from the LB, wait past request deadlines, stop/start via the service manager, and confirm readiness before re-admitting traffic. Always verify the exact service and PID.

## 13. Docker: Host Ports vs. Container Ports Are Distinct Scopes

Example:

~~~sh
docker run --name tomcat-staging -p 18080:8080 my-tomcat-image
~~~

`18080` is the host-published port, while `8080` is the port Tomcat listens on inside the container. Docker uses network translation and may use a userland proxy depending on OS and daemon config; never assume `docker-proxy` will always show up in host `ss`.

### 13.1. Host Port Conflict ≠ Tomcat `BindException`

~~~text
Container A: host :18080 -> container A :8080
Container B: host :18080 -> container B :8080  (host mapping conflict)
~~~

Docker rejects the port allocation **before Container B's Tomcat JVM even launches**. Changing B's internal Connector from 8080 to 8180 will not resolve the collision on host port 18080. Fix the host mapping or resolve port ownership instead.

### 13.2. Binding `127.0.0.1` Inside a Container

~~~xml
<Connector address="127.0.0.1" port="8080" protocol="HTTP/1.1" />
~~~

`curl 127.0.0.1:8080` **inside the container** succeeds, yet host-published traffic still fails to reach the container interface. Under NAT bridge mode, the Connector typically needs `0.0.0.0` or the container interface, paired with security policies on the Docker host/ingress.

### 13.3. Restricting to Host-Local Clients Only

~~~sh
docker run --name tomcat-staging \
  -p 127.0.0.1:18080:8080 \
  my-tomcat-image
~~~

The `127.0.0.1` host IP in Docker `-p` restricts the published port on the host; it does **not** mean Tomcat inside the container should bind `127.0.0.1`. Both addresses reside in separate network namespaces under bridge mode.

### 13.4. Read-Only Mapping Inspection

~~~sh
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker port tomcat-staging
docker inspect tomcat-staging
~~~

`docker inspect` can display environment secrets or sensitive paths; never share raw output in unauthorized channels. Inspect network mode, `HostConfig.PortBindings`, published IP, and actual container listeners.

### 13.5. `host` Network Mode

When containers use `host` networking (where supported), Tomcat directly shares the host network stack and can collide with host services. Under `bridge` networking, each container gets an isolated namespace while Docker host port publishing remains unique per host address/port.

### 13.6. Compose Scaling and Fixed Host Ports

Scaling a Compose service to multiple replicas on one host while publishing fixed `8080:8080` fails because Docker cannot bind the identical host endpoint to every replica. Use service discovery/proxying, dynamic/distinct host ports, or another scheduling architecture.

## 14. Kubernetes: Pod IP, Service, `targetPort`, `hostPort`, and `hostNetwork`

In Kubernetes, each normal Pod has its own network namespace. Two Pods on the same node can both listen on `TCP/8080` because they own distinct Pod IPs. However, **multiple containers inside the same Pod** share one network namespace, so two processes binding `0.0.0.0:8080` in one Pod collide.

### 14.1. Service Port Differs from Tomcat's Listening Socket

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
spec:
  selector:
    app: orders
  ports:
    - port: 80
      targetPort: 8080
      protocol: TCP
~~~

Service `port: 80` is what in-cluster clients dial; `targetPort: 8080` forwards to the Pod endpoint. Tomcat must genuinely listen on the Pod IP or wildcard on `TCP/8080`. Declaring `containerPort: 8080` on a Deployment **does not create a listening socket**.

### 14.2. Pod Listening on Loopback Only

If Tomcat binds `127.0.0.1:8080`, an exec probe running `curl localhost` inside the Pod passes, yet Service traffic hitting `Pod IP:8080` fails. Inspect the listener address and test hitting the Pod IP from an authorized source allowed by `NetworkPolicy`.

### 14.3. Port Collision Scope

| Architecture | Scope where ports can collide |
|---|---|
| Normal Pod, port 8080 | Isolated per Pod network namespace |
| Two containers in one Pod, port 8080 | Shared Pod namespace |
| `hostNetwork: true` | Node network namespace; collides with node services |
| `hostPort: 8080` | Node-level host-port scheduling/allocation |
| ClusterIP Service `port: 80` | Virtual service routing; not Tomcat binding port 80 on the node |
| NodePort | Kubernetes networking implementation; does not appear under Tomcat's Java PID in `ss` |

### 14.4. Observation Commands

~~~sh
kubectl get pods -o wide
kubectl describe pod orders-abc123
kubectl logs orders-abc123 --previous
kubectl get service orders -o wide
kubectl get endpointslices -l kubernetes.io/service-name=orders
~~~

Pod names are illustrative; verify your Kubernetes context, namespace, and RBAC. `--previous` logs may not exist without prior restarts or after rotation. Check Pod events, readiness probes, and sidecar/container ports before triggering rollout restarts.

### 14.5. A Sidecar May Own the Port

Service meshes, log agents, or sidecars in the same Pod can bind a port Tomcat expects to use. Inventory ports across **all containers in the Pod**, not only the Java container. If a sidecar holds 8080, editing Deployment `containerPort` metadata does not alter the underlying socket.

### 14.6. Service Reachability ≠ Binding

Tomcat can listen on `0.0.0.0:8080` with the Pod IP present in `EndpointSlice`, while client Pods still time out due to `NetworkPolicy`/CNI/firewalls, mismatched Service selectors, or wrong `targetPort`. That is a reachability/routing error, not a `BindException`.

### 14.7. Health Probes Must Match Network Paths

Exec probes hitting `localhost` inside the container pass even while Service traffic fails due to loopback binding. Kubelet HTTP probes target the Pod IP directly, exercising different semantics. Test Pod IP endpoints, Service DNS, and Ingress paths as your architecture uses them.

## 15. Reverse Proxies, LBs, and Firewalls: Clean Binding Is Not Enough

Common topology:

~~~mermaid
flowchart LR
    C["Browser: https://orders.example.com"]
    LB["Reverse proxy / Load balancer: :443"]
    T["Tomcat: 10.0.1.12:8080"]
    A["WAR /orders"]
    C -->|"TLS + DNS"| LB -->|"HTTP upstream"| T --> A
~~~

### 15.1. Hop-by-Hop Verification

| Hop | Check | Appropriate test |
|---|---|---|
| Client→LB DNS | DNS/routing to LB | `dig`/`nslookup` and HTTPS request |
| Client→LB TCP/TLS | 443 LISTEN, cert chain, SNI | Verified `curl`, `openssl s_client` |
| LB→Tomcat TCP | Tomcat binds local IP:8080, firewall allows | `curl`/connect from LB host/pod |
| LB→Tomcat HTTP | Right `Host`/headers/path rewrites | `curl` with matching `Host` and URL |
| Tomcat→WAR | Context/Servlet mapping and app readiness | `/orders/health` per contract |

If Tomcat returns 200 on localhost while the LB returns 502, check upstream target IP/port and firewalls before touching Controller code. If an LB dials `127.0.0.1` across **two separate hosts or containers**, that loopback target is invalid.

### 15.2. Binding Public Interfaces Can Be a Security Bug

If Tomcat sits behind an LB and only the LB should reach it, never switch to `0.0.0.0` and open Internet firewall rules just to silence 502s. Bind a private interface IP or wildcard protected by trusted firewalls/network ACLs. Only when the proxy shares the same host/namespace is loopback binding appropriate.

### 15.3. Virtual `Host` Routing and Context Paths

Tomcat Server/Engine/Host routes requests by HTTP `Host`. Verification check:

~~~sh
curl -i --resolve orders.example.internal:8080:127.0.0.1 \
  http://orders.example.internal:8080/orders/health
~~~

This tests the `Host` header against the exact TCP endpoint. Receiving 404 when `/orders` is missing or the WAR failed to start does not mean TCP binding failed; inspect Catalina `HostConfig` and WAR logs.

### 15.4. `X-Forwarded` Headers Do Not Control Bindings

`RemoteIpValve`, `proxyName`, `proxyPort`, and forwarded headers alter the client address/scheme/host seen by applications in certain setups. They never open TCP ports on Tomcat. Never trust `X-Forwarded-For` or `X-Forwarded-Proto` directly from the Internet; accept them strictly from trusted proxies to prevent spoofing.

### 15.5. TLS Termination

Browser HTTPS:443 to LB, then LB HTTP:8080 to Tomcat is a valid topology when the private network is secured and risk-approved. Tomcat does not always require an SSL Connector on 8443. Diagnose where TLS actually terminates.

### 15.6. Connection Refused vs. Timeouts from the LB

If the LB logs `connection refused`, check target address/port and listener state. If it logs `timeout`, check network routes, firewalls, packet drops, accept backlog, `maxConnections`, and backend performance. If it logs TLS handshake errors, check HTTP vs. HTTPS protocol, SNI/certificates, and trust chains. Never generalize every 502 to “port occupied.”

## 16. Systematic Testing: Socket, HTTP, TLS, and Application

A reliable verification flow spans four layers:

~~~mermaid
flowchart TD
    A["OS: LISTENING on right address:port"]
    B["TCP: connect from real client source"]
    C["Protocol: right HTTP or TLS handshake"]
    D["Application: Host + Context + readiness"]
    A --> B --> C --> D
~~~

### 16.1. Local Socket Listener

~~~sh
ss -ltnp '( sport = :8080 )'
~~~

Passes when the listener matches expected TCP protocol, local address/family, and Tomcat PID. If absent, inspect Catalina Connector errors and `portOffset`. **Never substitute a check that merely sees a `java` process alive.**

### 16.2. TCP Connect

~~~sh
nc -vz -w 3 127.0.0.1 8080
~~~

`nc`/`netcat` flags vary by implementation and may be absent on minimal hosts; `curl` with timeouts works as an alternative. TCP connect proves only the network handshake, not HTTP protocol or webapp health.

### 16.3. HTTP Protocol and Context

~~~sh
curl --connect-timeout 2 --max-time 5 \
     --show-error -i http://127.0.0.1:8080/orders/health
~~~

Do not test `/` by default if the application mounts at `/orders`. HTTP 404 shows the socket and HTTP Connector work while the route/Context mismatches. In CI, assert both status and response body contracts rather than grepping casually.

### 16.4. Explicit IPv4 and IPv6 Checks

~~~sh
curl -4 --connect-timeout 2 --max-time 5 -i http://localhost:8080/orders/health
curl -6 --connect-timeout 2 --max-time 5 -i http://localhost:8080/orders/health
~~~

If results diverge, inspect `[::]`, `127.0.0.1`, `::1` listeners, and JVM networking flags. Never alter global DNS records just to fix a localhost check.

### 16.5. HTTPS with Real Hostname Verification

~~~sh
curl --cacert /secure/test-ca.pem \
  --resolve orders.example.internal:8443:127.0.0.1 \
  -i https://orders.example.internal:8443/orders/health
~~~

This is a staging test using an authorized CA trust file. Never pass `curl -k` / `--insecure` to mark TLS PASS, as it disables certificate verification.

### 16.6. Detailed TLS Handshake Check

~~~sh
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername orders.example.internal \
  -verify_hostname orders.example.internal
~~~

Inspect certificate chain, verify result, SNI, and negotiated protocol. Handshake completion still depends on `s_client`'s truststore and flags; cross-check with a strict-verifying HTTPS client.

### 16.7. Testing from Where the Proxy Actually Runs

Local tests on the Tomcat host prove only local paths. When the LB lives on VM2 or Pod2, run TCP/HTTP checks **from the LB's network identity or an equivalent staging node**. Passing locally while failing remotely points to bind addresses, firewalls, NAT, `NetworkPolicy`, or proxy targets.

### 16.8. Ensuring Listeners Did Not Stay Stale Across Restarts

After config changes or redeploys, compare PID, start time, ports, and addresses before and after. If an old process still holds the port while the new process failed startup, never mistake HTTP 200 from the **stale process** for a successful deployment. Expose controlled build version/instance identity in health responses or metrics.

## 17. Failure Categories and Right Actions

| Symptom | Common origin | Priority evidence | Remediation |
|---|---|---|---|
| `EADDRINUSE` at startup | Another listener owns port or wildcard overlaps | `ss`/`Get-NetTCPConnection` + PID | Verify owner; assign non-conflicting port/address |
| `EADDRNOTAVAIL` | Binding IP absent on local interfaces | `ip`/`Get-NetIPAddress`, address config | Fix local address rather than blindly changing ports |
| `EACCES` / `Permission denied` | Privileged port / OS security | Service user, policy, capabilities | Least privilege; terminate 80/443 at proxy |
| Connector init fails, JVM lives | `throwOnFailure` false, single component failed | Catalina logs + per-Connector checks | Fix root cause; assert listener readiness |
| HTTP `127.0.0.1` OK, host IP fails | Loopback-only Connector | `ss` Local Address | Bind private interface or firewalled wildcard |
| IPv6 OK, IPv4 fails | IPv6-only or JVM flag/socket rule | `curl -4/-6`, listener family | Configure intended dual-stack/family |
| IPv4 OK, IPv6 fails | IPv4-only listener or IPv6 route blocked | `curl -4/-6`, `ip -6` | Align family and routing per requirements |
| Client refused, no Tomcat `BindException` | Wrong target IP/port or process down | TCP test from client, proxy config | Fix routing/target or start service |
| Client times out, localhost OK | Firewall, NAT, security group, `NetworkPolicy` | Hop-by-hop checks, firewall rules | Fix network access policy |
| HTTP 404 on right port | Host/Context/Servlet mapping | `HostConfig` logs, URL | Fix route/WAR, not ports |
| Docker port allocation error | Host-published port conflict | `docker ps`/`port`/`bindings` | Fix host port or ownership |
| Pod Ready locally, Service unreachable | Loopback bind, `targetPort`, selector/policy | Pod IP curl, `EndpointSlice` | Fix Pod listener or Service/network |
| Windows PID 4 holds 80/443 | `HTTP.sys` / service reservation | `netsh servicestate`, listener PID | Identify owning HTTP service; never kill System |
| Proxy returns 502 after port edit | Stale proxy upstream/health target | Proxy logs/config + local port | Update proxy target under change control |
| Shutdown 8005 occupied | Multi-instance `Server.port` collision | `server.xml` + listeners | Assign unique ports or disable with proper lifecycle manager |
| TLS handshake error on 8443 | Cert/protocol separate from bind | `openssl`/`curl` strict verify | Fix `SSLHostConfig`, chain, or SNI |
| App deploys, DB returns 500 | Separate JNDI/DB error | WAR logs / `SQLException` | Fix pool, network, or credentials—not TCP bind |

### 17.1. Never Apply “Bump 8080 to 8081” to Every Failure

Changing ports fixes `EADDRINUSE` only when the new port is genuinely allocated and every proxy, firewall, and health check updates with it. It does nothing for `EADDRNOTAVAIL`, `EACCES`, IPv6-only sockets, bad JNDI, TLS hostname mismatches, or 404 routes.

### 17.2. Never “Fix” by Disabling Security

Avoid these workarounds:

- Switching `Connector.address` from `127.0.0.1` to `0.0.0.0` with Internet access when only an LB needs access.
- Disabling AJP `secretRequired`/`secret` when a proxy is refused.
- Running Tomcat as `root`/Admin just to bind a low port.
- Passing `curl --insecure` to skip TLS verification.
- Killing all Java processes on a host to clear 8080.
- Disabling cluster-wide firewalls/`NetworkPolicy` instead of opening one required upstream path.

The goal is the right binding and the right trust boundary—not merely forcing any TCP connection through.

## 18. Process for Deciding Which Port to Change

Suppose two Tomcat apps on one VM, `orders` and `reports`, both request HTTP 8080:

### 18.1. Identify Ownership

Inventory:

~~~text
Service         Orders owner?    Public traffic?    Binding
tomcat-orders   yes              yes                0.0.0.0:8080
tomcat-reports  yes              no (canary)        requested 0.0.0.0:8080
~~~

Never stop `orders` so `reports` can start. Assign a distinct port to `reports` or separate by interface IP where networking genuinely supports it.

### 18.2. Update Every Dependent Mapping

If `reports` moves to port 8180:

- Update `Connector.port` in the right `CATALINA_BASE` or template.
- Check whether `Server.portOffset` applies.
- Update reverse proxy upstreams and health checks.
- Update firewalls/security groups if port-specific rules exist.
- Update deployment inventories, monitors, dashboards, and runbooks.
- Test 8180 `LISTEN` and HTTP Context on `reports`, while confirming `orders` still serves on 8080.

### 18.3. Distinct Local Addresses Instead of Distinct Ports

Where a host holds multiple real local IPs, you can configure:

~~~xml
<Connector address="10.30.1.10" port="8080" protocol="HTTP/1.1" />
~~~

for app A and:

~~~xml
<Connector address="10.30.1.11" port="8080" protocol="HTTP/1.1" />
~~~

for app B. This works only when both IPs are locally attached, the OS allows separate binds, and no overlapping wildcard listener exists. Proxies must route to each specific IP; never pick arbitrary IPs or remote LB VIPs.

### 18.4. One Tomcat with Multiple Contexts vs. Multiple JVMs?

Multiple WAR Contexts can share one Tomcat Service and Connector 8080, separated by Host/Context path. However, that creates shared JVM, GC, common-classloader, lifecycle blast radius, and session/scheduler coupling; it is not a blanket solution for every port collision. Weigh isolation, security, and version compatibility.

### 18.5. Containers Can Reuse the Same Container Port

Two bridge-mode Docker containers or two Kubernetes Pods can both listen on `8080` inside isolated namespaces. Scaling rarely requires changing Tomcat's `Connector.port`; adjust host publishing, Service targets, and ingress routing instead.

## 19. Why `configtest` and Process Status Are Not Enough

Catalina provides `configtest`:

~~~sh
"$CATALINA_HOME/bin/catalina.sh" configtest
~~~

Run with the right `CATALINA_BASE`/JVM/environment, it checks XML parsing and initialization. Because `Connector.bindOnInit` defaults to `true`, many port conflicts **surface during `configtest`**. However:

1. With `bindOnInit="false"`, binding happens only at `start`.
2. Failures may only log depending on `throwOnFailure` and `EXIT_ON_INIT_FAILURE`.
3. `configtest` does not prove WAR Contexts or business endpoints work.
4. A port free during `configtest` can be grabbed by another process before live startup (race condition).
5. Staging/CI environments may differ from final service-manager runtime environments.

Always follow `configtest` with live startup, listener inspection, HTTP/TLS checks, and readiness verification.

### 19.1. XML-Valid `server.xml` Can Still Fail to Bind

~~~xml
<Connector port="8080" address="10.30.1.99" protocol="HTTP/1.1" />
~~~

XML parses cleanly, yet if `10.30.1.99` does not exist on the host, Connector init fails. Static linting catches syntax, not live host interfaces.

### 19.2. Exit Code 0 from Startup Scripts Does Not Guarantee All Connectors Started

`startup.sh`/`catalina.sh start` can return before WARs and Connectors finish starting, and Tomcat can stay alive after a Connector error. CI/CD automation should assert each expected listening endpoint and readiness route rather than trusting script exit codes.

### 19.3. Post-Change Verification Checklist

After configuration edits:

~~~text
configtest PASS with exact BASE
Tomcat service started with expected PID/version
All expected connectors LISTEN on right address/port
curl from local interface PASS
curl from LB-side source PASS
HTTP Host/Context readiness PASS
TLS/AJP trust/security tests PASS where applicable
Old process no longer holds ports unintentionally
~~~

Never test solely through the public LB: the LB may route to healthy older nodes and hide that the new node failed to bind.

## 20. Privileged Ports and OS Security Policies

### 20.1. Linux Privileged Ports

Many Linux setups require privileges for low ports, though kernel parameter `net.ipv4.ip_unprivileged_port_start` can be tuned, including inside container namespaces. Never assert blindly that every port below 1024 is forbidden across all containers.

### 20.2. Least-Privilege Design

When public HTTPS 443 is needed, pick an operations-approved architecture:

- Reverse proxy/LB serves `:443`, while Tomcat listens on `8080` in a private network.
- Service manager grants specific Linux bind capabilities carefully where strictly required.
- Managed network port-forwarding/NAT paired with explicit firewall rules.

Never promote the entire JVM to `root` just to bind one port.

### 20.3. SELinux / AppArmor / Service Policies

When user and capabilities look right yet `Permission denied` persists, OS confinement may block binding. Check audit logs and unit/container security contexts where authorized; fix targeted policies rather than disabling SELinux/AppArmor in production.

### 20.4. Windows Reservations

`HTTP.sys` URL ACLs, excluded port ranges, Windows Firewall, or service account ACLs produce distinct failures. Cross-check TCP `LISTEN` owners, error codes, and service logs instead of calling every permission failure “port occupied.”

### 20.5. Change Tickets and Rollback

Changing ports or addresses affects attack surface, monitoring, firewalls, auth redirects, and service discovery. Change tickets should record old/new bind tuples, host/network namespaces, proxy updates, risks, test evidence, and rollback steps.

## 21. Seven Production Cases and Reasoning

### 21.1. Case A: Second Tomcat Fails on Both 8080 and 8005

**Context:** Instance A runs in production. An operator copies `CATALINA_BASE` and starts B. B throws `Address already in use` on HTTP 8080; after bumping HTTP to 8180, B still fails on shutdown port 8005.

**Evidence:**

~~~text
ss: 0.0.0.0:8080 -> PID Tomcat A
ss: 127.0.0.1:8005 -> PID Tomcat A
Instance B config: HTTP 8180, Server.port 8005
~~~

**Cause:** HTTP and shutdown ports are distinct listeners. Audit all HTTP, HTTPS, AJP, and shutdown ports, assign a dedicated `CATALINA_BASE`, and update proxy targets; never stop production A just to run B.

### 21.2. Case B: New VM Reports `Cannot assign requested address`

**Context:** Config copied from an older VM specifies `Connector.address=10.50.1.20`; the new VM has only `10.50.1.21`. `ss` shows port 8080 is free.

**Cause:** `10.50.1.20` is not local—not a port collision. Switching 8080 to 8081 solves nothing. Bind the right local/private interface or firewalled wildcard, and avoid hardcoding old node IPs in source-of-truth config.

### 21.3. Case C: `curl localhost` Passes, LB Returns 502

**Context:** Tomcat on VM A binds `127.0.0.1:8080`. Local `curl` returns 200; the LB on VM B gets refused connecting to `A:8080`.

**Cause:** VM A's loopback is unreachable from VM B. Bind A's private IP or protected wildcard and verify the LB target; never expose public ports outside the trust boundary.

### 21.4. Case D: Docker Host Port Allocation Failure

**Context:** Container A already published host 18080; Docker fails starting Container B publishing host 18080 before B's JVM starts.

**Cause:** Collision on host-published port, not Tomcat's internal container port. Assign a distinct host port or route via a reverse proxy; bridge-mode containers can both keep listening on 8080 internally.

### 21.5. Case E: Kubernetes Localhost Probe Passes, Service Fails

**Context:** Tomcat in a Pod binds `127.0.0.1:8080`. Exec probe `curl localhost` passes; Service `targetPort=8080` targeting Pod IP gets refused.

**Cause:** Pod loopback rejects traffic arriving at the Pod IP. Bind the Pod interface or wildcard per policy, and verify `EndpointSlice`, readiness probes, and `NetworkPolicy`. No need to change ClusterIP Service port 80.

### 21.6. Case F: IPv6 and IPv4 Wildcard Listeners Overlap

**Context:** Tomcat NIO binds `[::]:8080` dual-stack; a second Connector attempting `0.0.0.0:8080` hits `EADDRINUSE`.

**Cause:** An IPv6 wildcard socket can handle IPv4-mapped connections. Test `curl -4/-6`, check JVM/OS socket flags, and assign separate ports or specific addresses. Never toggle `preferIPv4Stack=true` in production without impact analysis.

### 21.7. Case G: systemd Active, HTTPS 8443 Not Listening

**Context:** Java process is active and HTTP 8080 returns 200, yet HTTPS 8443 is not in `LISTEN`. Catalina logs show Connector init/SSL/bind failures.

**Cause:** A single Connector failing does not necessarily kill the JVM. Monitor every required Connector, verify bind ownership and TLS keystores/certificates, and never treat one HTTP 200 as full release health.

## 22. Staging Labs: Reproducing and Identifying Failures

Run these labs strictly on **owned sandbox/test instances**, never in production.

### 22.1. Lab 1: Controlled `EADDRINUSE`

Use two test instances or a test process holding port 18080 in the same namespace. Start a second Tomcat on the same port, capture `BindException` and `ss`/`Get-NetTCPConnection`. Stop only the test process you created and verify the port frees up.

### 22.2. Lab 2: `EADDRNOTAVAIL`

In staging, configure a documentation IP absent on local interfaces:

~~~xml
<Connector port="18080" address="192.0.2.50" protocol="HTTP/1.1" />
~~~

Observe `Cannot assign requested address`, verify via `ip`/`Get-NetIPAddress` that the IP is absent, then restore a valid address. Never add dummy IPs to production hosts.

### 22.3. Lab 3: Loopback vs. Wildcard

First bind `127.0.0.1:18080` and test localhost vs. private IP. Next bind `0.0.0.0:18080` strictly inside the sandbox and test from an authorized remote client. Document differences between local binding and network filtering.

### 22.4. Lab 4: IPv4 and IPv6

Inspect `localhost` resolution, `ss` IPv6 listeners, and `curl -4/-6`. Setting `address="::1"` in staging causes IPv4 clients to fail. Restore config supporting the required address families.

### 22.5. Lab 5: `portOffset`

Start two test Tomcat instances with different `Server.portOffset` values, verify actual HTTP/shutdown/HTTPS ports, and update test clients. Never confuse port offsets with proxy port mappings.

### 22.6. Lab 6: Docker Host Publishing

Run two containers both listening on container 8080 while publishing host 18080 and 18081; verify both respond. Try publishing both on host 18080 in the sandbox, observe Docker's allocation error, and clean up harness containers.

### 22.7. Lab 7: Kubernetes Pod IP vs. Localhost

In a staging namespace, compare `kubectl exec` `curl localhost` against requests hitting Pod IP via Service. Fix the bind address and verify `targetPort`/`EndpointSlice`. Never modify shared production Services.

### 22.8. Lab 8: TLS After Binding

Start HTTPS 18443 in staging and test `curl` with a trusted CA and matching hostname. Test a wrong hostname to confirm TLS verification fails despite `LISTEN`. Never mark `curl -k` as PASS.

### 22.9. Lab 9: Stale Process Masking Canary Failure

Leave test Tomcat A listening on 18080 and deploy B meant to replace A without stopping A first. A health check hitting 18080 still gets 200 from A even if B failed. Add instance/version identity checks and PID ownership assertions.

### 22.10. Lab 10: Post-Test Cleanup

Stop processes via the owning service manager or container harness, confirm PIDs and ports are released, and leave no stray artifacts. Never kill all Java processes on a shared host.

## 23. Pre- and Post-Startup Observation Script Samples

These scripts **only inspect sockets and send HTTP GETs**—never stopping processes or freeing ports automatically. Use them in sandboxes against app-provided readiness endpoints; production pipelines require stronger identity, logging, and permission controls.

### 23.1. Bash: Socket Inventory + HTTP Smoke Check

~~~sh
#!/usr/bin/env bash
set -euo pipefail

port=18080
url="http://127.0.0.1:18080/orders/health"

echo "Current listener(s):"
ss -ltnp "( sport = :$port )" || true

code="$(curl --silent --show-error \
  --connect-timeout 2 --max-time 5 \
  --output /dev/null --write-out '%{http_code}' "$url")"

if [ "$code" != "200" ]; then
  echo "HEALTH_FAIL: HTTP $code" >&2
  exit 1
fi
echo "HEALTH_PASS"
~~~

If `curl` fails to connect, `set -e` can exit before `HEALTH_FAIL`; CI pipelines should capture exit codes and `curl` stderr. If an old process still answers HTTP 200 while a new canary failed, add identity/version assertions rather than trusting a plain GET.

### 23.2. Bash: Read-Only PID Inspection

~~~sh
#!/usr/bin/env bash
set -euo pipefail

port=18080
ss -ltnp "( sport = :$port )"
echo "READ_ONLY_PORT_INSPECTION_COMPLETE"
~~~

Never parse the PID and kill it inside the same script: PIDs race, different users may own the process, and `java` alone never proves ownership.

### 23.3. Windows PowerShell: Listener and Readiness Check

~~~powershell
$port = 18080
$listeners = @(Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue)
if ($listeners.Count -eq 0) {
    throw "No listener on port $port"
}
$listeners | Select-Object LocalAddress,LocalPort,OwningProcess

$response = Invoke-WebRequest -Uri 'http://127.0.0.1:18080/orders/health' -TimeoutSec 5 -UseBasicParsing
if ([int]$response.StatusCode -ne 200) {
    throw 'Unexpected HTTP status'
}
Write-Output 'HEALTH_PASS'
~~~

In pipelines, `Get-NetTCPConnection` seeing a listener does not prove it belongs to the new Tomcat; verify `OwningProcess` matches `MainPID` and expected build/version. `Invoke-WebRequest` behavior varies across PowerShell versions; verify on the target runner.

### 23.4. Bounded Startup Readiness Retry Loop

~~~sh
#!/usr/bin/env bash
set -euo pipefail

url="http://127.0.0.1:18080/orders/health"
ok=0
for attempt in 1 2 3 4 5 6 7 8 9 10; do
  if curl -fsS --connect-timeout 1 --max-time 3 \
      --output /dev/null "$url"; then
    ok=1
    break
  fi
  sleep 2
done

if [ "$ok" -ne 1 ]; then
  echo "STARTUP_READINESS_TIMEOUT" >&2
  exit 1
fi
echo "STARTUP_READINESS_PASS"
~~~

This illustrates bounded retries without an independent wall-clock deadline. Total duration sums per-attempt timeouts plus sleeps. Wrap CI/orchestrator steps in an outer deadline to prevent hung jobs.

### 23.5. Pre-Startup Port Checks Do Not Eliminate Races

Checking a port is free at T0 does not guarantee it remains free when Tomcat binds at T1. Another process can claim it in between (TOCTOU race). Use authoritative port allocation inventories and **always verify after startup**.

### 23.6. Never Scan Wide Port Ranges to Hunt for “Free” Slots

On shared hosts, scanning thousands of ports to pick the first open slot breaks port inventories, firewalls, and monitoring. Use only allocated ports; port `0` suits test harnesses or embedded apps using real service discovery rather than static LB targets.

## 24. CI/CD Release Gates for Connector Changes

~~~mermaid
flowchart TD
    A["Identify owner + current port inventory"]
    B["Static config / security policy"]
    C["catalina configtest"]
    D["Start Tomcat sandbox"]
    E["Inspect listeners + HTTP/TLS readiness"]
    F["Test from LB / Service network"]
    G["Canary / drain / rollback ready"]
    H{"All checks pass?"}
    I["Roll out in batches"]
    R["Roll back and analyze"]
    A --> B --> C --> D --> E --> F --> G --> H
    H -->|Yes| I
    H -->|No| R
~~~

### 24.1. Minimum Gate Conditions

- Expected listeners match TCP port, local address/family, and Tomcat PID.
- Zero unexpected public listeners, especially AJP, shutdown, or management ports.
- `CATALINA_BASE`, runtime JDK/Tomcat versions, and process user are correct.
- HTTP Context readiness passes on real routes, not just ROOT or TCP connect.
- TLS certificates, hostnames, SNI, and reverse proxy paths tested if HTTPS is active.
- Docker/Kubernetes host, Pod, and Service port mappings align.
- Firewalls/`NetworkPolicy` allow only required sources without broad openings.
- Old nodes cannot mask a failing new canary.
- Rollback steps verified in staging.

### 24.2. `configtest` Catches Bind Conflicts, Yet Remains Insufficient

With `bindOnInit="true"`, `catalina configtest` binds sockets during init and can detect `EADDRINUSE`. Still, PASS does not guarantee the port stays free at start or that every WAR and network hop works. With `bindOnInit="false"`, bind errors appear only at start.

### 24.3. Rolling Back Port Changes Must Revert Every Linked Mapping

When rolling back Tomcat 8180→8080:

1. Restore `Connector.port` or source-of-truth template to the prior revision.
2. Restore `portOffset`/`Server.port` if modified.
3. Restore reverse proxy upstreams, health targets, Docker publishing, or Kubernetes Service `targetPort`.
4. Restore firewall/security rules under least privilege.
5. Drain and restart per release protocol.
6. Verify old version/expected PID, listeners, HTTP/HTTPS, and auth readiness.

Reverting `server.xml` to 8080 while leaving the LB pointed at 8180 continues producing 502s.

### 24.4. Post-Canary Monitoring

Watch connection refused/timeouts, proxy 502/503s, HTTP p99, Tomcat Connector metrics, CPU/GC, socket errors, and readiness failures. A bind-address bug affecting only one network segment can slip past local smoke tests.

### 24.5. Never Turn a Port Edit into a Security Regression

Switching a Connector from a private IP to `0.0.0.0` can accidentally expose management or internal routes. Gates should test inbound paths from both authorized and unauthorized sources, firewall rules, AJP bindings/secrets, and TLS policy—not merely “service reachable.”

## 25. Rescue Runbook When Tomcat Fails to Open a Port

An effective runbook gathers sufficient evidence while avoiding actions that worsen an outage. Apply every step below under proper ownership and SLO recovery priority.

### Step 1. Narrow Down Exact Scope

Identify node, service, `CATALINA_BASE`, container/Pod, Connector, local IP/port, and failure timestamp. Where multiple instances share a host or Java process, never select processes by grepping `tomcat` loosely.

Record:

~~~text
Incident started:
Node / namespace:
Expected Tomcat instance and BASE:
Expected HTTP/HTTPS/AJP addresses and ports:
Observed client result (refused, timeout, 404, 502, TLS):
Deployment/config revision:
~~~

### Step 2. Separate Bind Failures from Reachability Failures

Read Catalina/service logs for root cause:

- `Address already in use` → suspect listening socket collision.
- `Cannot assign requested address` → suspect IP absent locally.
- `Permission denied` → suspect service account/capabilities/security policy.
- No bind error while clients get refused/timeout → suspect target/route/firewall or unlistening process.
- TCP succeeds while HTTP returns 404/500 → HTTP Host/Context/WAR or dependency issue, not binding itself.

### Step 3. Capture Timestamped Socket Inventory

Linux:

~~~sh
ss -ltnp
~~~

Windows:

~~~powershell
Get-NetTCPConnection -State Listen |
  Select-Object LocalAddress,LocalPort,OwningProcess
~~~

Filter by exact family, protocol, and port. In containers, run inside the right namespace. If permissions hide PIDs, note that gap explicitly rather than guessing owners.

### Step 4. Verify Owning Process and Service

Check PID, command, start time, `CATALINA_BASE`, user, systemd/Windows Service, or Docker/K8s deployment. Never send stop signals to an unverified PID.

### Step 5. Check Actual Local Addresses

Compare `Connector.address` against `ip -br addr` or `Get-NetIPAddress`. Check IPv4/IPv6, wildcard/loopback, and local interfaces. If resolving from a hostname, test DNS inside the exact network namespace.

### Step 6. Inspect All Tomcat Ports

Audit `Server.port`, `Server.portOffset`, HTTP, HTTPS, AJP, shutdown, sibling Services/Connectors, and sidecar/reverse proxy ports. A service can fail on HTTPS or shutdown even while HTTP works.

### Step 7. Read Lifecycle Events

Check whether failure struck in `init` or `start`, factoring in `bindOnInit` and `throwOnFailure`. Identify which Connector failed, whether the process stayed alive, and whether `configtest` used the identical environment.

### Step 8. Test Each Client Hop

Compare local `curl`/TCP against LB-side sources, then verify HTTP Host/Context and TLS handshakes. Passing locally while failing remotely points to bind IP, firewall, NAT, or Pod routing—never edit WAR code when traffic never reached the Servlet layer.

### Step 9. Choose the Lowest-Blast-Radius Recovery

- If a new canary collides with live production, keep traffic off the canary and fix its allocation; never stop the production owner.
- If an IP is missing, fix the address in source-of-truth config; never pick random IPs.
- If low-port bind lacks privilege, use proxy/least-privilege capabilities; never run as root arbitrarily.
- If Docker host publishing collides, adjust host mapping; avoid unnecessary Tomcat container port changes.
- If Kubernetes Service/`targetPort` mismatches, fix manifests/network routes; do not blame Pod Java binds.

### Step 10. Validate in Staging/Canary with Rollback Ready

Run `configtest`, then live startup; verify listeners, right version/PID, HTTP readiness, TLS verification, LB-side connectivity, and auth endpoints. Document rollback triggers and review checkpoints.

### Step 11. Roll Out in Batches

Drain nodes when needed; never restart the entire fleet at once. After each batch, watch 5xx, p99, client refused/timeouts, Connector metrics, sessions, and active connections.

### Step 12. Post-Incident Prevention

Add port inventories, static config validation, OS listener assertions, network-path smoke tests, PID ownership checks, and release gates. Document the exact root cause rather than “Tomcat wouldn't come up.”

## 26. Quick Diagnostic Decision Tree

~~~mermaid
flowchart TD
    A["Client cannot reach Tomcat"]
    B{"Catalina log shows BindException?"}
    C{"Address already in use?"}
    D["Identify LISTEN owner/PID, family, namespace"]
    E{"Cannot assign requested address?"}
    F["Compare Connector.address with local interfaces/DNS"]
    G{"Permission denied?"}
    H["Check service account/capabilities/OS policy"]
    I{"Expected socket LISTENING?"}
    J["Read Connector lifecycle, portOffset, startup logs"]
    K{"Local TCP/HTTP PASS?"}
    L["Check protocol, HTTP Host/Context, TLS"]
    M["Check LB proxy target, firewall, Docker/K8s routing"]
    A --> B
    B -->|Yes| C
    C -->|Yes| D
    C -->|No| E
    E -->|Yes| F
    E -->|No| G
    G -->|Yes| H
    G -->|No| J
    B -->|No| I
    I -->|No| J
    I -->|Yes| K
    K -->|No| L
    K -->|Yes| M
~~~

This tree structures triage rather than guaranteeing a single root cause. One host can simultaneously have a bad bind address and a wrong proxy upstream; fixing one side alone still leaves users unable to connect.

### 26.1. Facts to Save Every Incident

- Sanitized error codes and root exception cause chains.
- Actual local address:port/family/protocol and owning process/PID.
- Service/Pod/container identity, `CATALINA_BASE`, and Tomcat/JDK versions.
- Expected vs. observed ports including `Server.portOffset`.
- Config revision and latest deployment timestamp.
- Local HTTP, proxy/LB-side, and TLS verification results.
- Actions attempted, outcomes, rollback state, and approvers.

### 26.2. Never Let One Green Check Dismiss All Hypotheses

Example:

~~~text
systemd active: true
HTTP 8080 healthy: true
HTTPS 8443 LISTEN: false
Browser /orders: 502
~~~

This state is completely possible. `systemd` active and HTTP 8080 healthy never prove 8443 is up. CI and monitoring must verify the entire expected Connector inventory.

### 26.3. Observation Timestamps Are Part of Evidence

Port owners shift across crash loops, post-deploy target updates, and Kubernetes Pod rollouts. Timestamp every snapshot; never compare a pre-rollout PID/port snapshot with errors 10 minutes later without checking intermediate changes.

## 27. Safety Boundaries When Resolving Port Conflicts

### 27.1. Never Kill Before Confirming Ownership

`kill -9`, `fuser -k`, `taskkill /F`, and `Stop-Process -Force` sever live traffic and risk data loss. Never use them as default remedies. Proper order: verify service, drain traffic, stop via lifecycle, confirm socket release, and escalate only when policy demands.

### 27.2. Never Expose Connectors Broadly by Accident

Switching `Connector.address` from loopback to `0.0.0.0` can open ports on Internet-facing NICs. If only a reverse proxy needs access, enforce private bind addresses/ACLs or topology firewalls. AJP needs secrets and trusted proxies; Tomcat Manager and Host Manager should never be public.

### 27.3. Never Skip Certificate Validation

When HTTPS 8443 opens yet TLS clients fail, using `curl --insecure` just to see 200 masks server-identity defects. Tests must verify trust chains, hostnames/SNI, and validity against the right CA. Port binding and TLS trust are separate gates.

### 27.4. Never Alter JVM Flags Unchecked

Changing `preferIPv4Stack`, heap, GC, JVM vendor, or JDK version to work around an unverified conflict impacts every WAR sharing that JVM. Fix the verified root cause, test in staging, and preserve rollback.

### 27.5. Never Disable Firewalls Globally

If remote clients time out while local Tomcat HTTP passes, inspect security groups/network policies for the exact source, destination, and port. Adding one reviewed allow rule differs fundamentally from disabling firewalls or opening `0.0.0.0/0`.

### 27.6. Protect Diagnostic Data

Process command lines, `docker inspect`, systemd `EnvironmentFile`, `server.xml`, and TLS configs can contain secrets. Collect only what is needed, redact credentials/tokens, and restrict ticket/log access and retention.

### 27.7. Run Fault Tests Without Live Traffic

Tests intentionally triggering `BindException`, changing bind IPs, breaking TLS, or mispointing proxy targets belong strictly in authorized sandboxes/canaries—never across live production fleets. Intervene in production only under approved runbooks with recovery plans.

## 28. Production Checklist Before and After Changing Connectors

1. Confirm the exact Tomcat instance, `CATALINA_HOME`, and `CATALINA_BASE`.
2. Verify Tomcat 10.1 version, actual running JDK, and service manager.
3. Verify the owner of every local listening socket via PID/service/container.
4. Maintain an inventory of HTTP, HTTPS, AJP, shutdown, and management ports per node/namespace.
5. Check IPv4/IPv6 family and actual local address, not merely port numbers.
6. Distinguish `127.0.0.1`, `0.0.0.0`, `::1`, `::`, and private interface IPs.
7. Never confuse bind addresses with public hostnames, DNS, or HTTP `Host` headers.
8. Ensure `Connector.address` never specifies a remote LB VIP absent on local interfaces.
9. Verify `Server.portOffset` and actual effective ports of all Connectors.
10. When `Server.port="-1"`, ensure stop lifecycles do not depend on standard shutdown scripts.
11. Audit HTTP Connector and AJP Connector default bind behaviors separately.
12. Enable AJP only when required, with a non-empty `secret` and network trust boundaries.
13. Account for `bindOnInit` when interpreting failures in `configtest` vs. startup.
14. Understand how `throwOnFailure` and `EXIT_ON_INIT_FAILURE` affect error propagation.
15. Never treat process alive or systemd active as proof all Connectors are ready.
16. Where multiple Tomcat instances share a host, ensure zero `CATALINA_BASE` or port overlaps.
17. Confirm no stale old JVM still holds ports intended for a new deployment.
18. Never infer from `TIME_WAIT` sockets that a service is actively in `LISTEN`.
19. On Linux, use `ss`/`lsof`/`fuser` read-only to confirm ownership before acting.
20. On Windows, match `Get-NetTCPConnection` `OwningProcess` to services.
21. For PID 4 / `HTTP.sys`, check URL ACLs and reservations before changing system config.
22. Never kill/stop a process solely because it holds an expected port.
23. In Docker, keep host-published ports and container listening ports distinct.
24. In Kubernetes, separate Service `port`, `targetPort`, Pod IP, `hostPort`, and `NodePort`.
25. Audit co-located containers in the same Pod or `hostNetwork` for port collisions.
26. Test both local loopback and Pod/private IPs rather than relying solely on `exec curl localhost`.
27. Confirm reverse proxy/LB upstreams point to the right IP:port and Host/Context.
28. Restrict firewalls, security groups, and `NetworkPolicy` to necessary sources only.
29. Never open Internet-facing wildcards when only internal proxies need access.
30. Verify real HTTPS handshakes, CA trust, hostname/SNI, and cert expiration.
31. Never mark TLS PASS using `curl --insecure`.
32. When a reverse proxy terminates TLS, do not assume Tomcat must listen on 8443.
33. Test the real Servlet Context `/orders` rather than only ROOT.
34. When Tomcat listens yet the WAR returns 404/500, investigate Host/Servlet/classloader/JNDI.
35. Run startup/`configtest` against the exact `CATALINA_BASE` and rendered environment.
36. Always follow `configtest` with live startup and listener inspection.
37. Test from the client/proxy/LB network path, not solely Tomcat localhost.
38. Enforce timeouts and bounded retries in test harnesses.
39. Maintain canary/drain workflows, rollback mappings, and version/PID identity checks.
40. Monitor 5xx/p99, connection failures, restart loops, and logs post-rollout.
41. Run deliberate fault-conflict tests strictly in owned staging environments.
42. Keep secrets out of process outputs and public diagnostic tickets.
43. Edit configuration in the canonical source of truth so service wrappers do not overwrite fixes.
44. For `Permission denied`, check privileges and OS policies rather than running as root.
45. After fixing, verify zero unexpected public listeners and zero regression on sibling apps.

## 29. Self-Review Questions and Interview Scenarios

**Q1.** Tomcat logs `Address already in use` on 8080. What is your first step?

**Hint:** check the exact local address/family/port and process owner via `ss` or `Get-NetTCPConnection`, then cross-check `CATALINA_BASE` and service identity. Do not stop the process yet.

**Q2.** What is the difference between `EADDRINUSE` and `EADDRNOTAVAIL`?

**Hint:** `EADDRINUSE` means the endpoint is occupied/overlapping at socket bind time; `EADDRNOTAVAIL` usually means the requested IP address does not exist on any local interface in that namespace.

**Q3.** Tomcat binds `127.0.0.1:8080`, local `curl` returns 200, yet a remote reverse proxy returns 502. Why?

**Hint:** a remote proxy cannot connect to the Tomcat host's loopback interface. Bind a private interface or firewalled wildcard per trust policy and align LB upstream config.

**Q4.** With `Server.portOffset=1000` and `Connector.port=8080`, where is the real listener?

**Hint:** `9080`; shutdown `Server.port` is also offset if enabled. Always check actual `server.xml` and startup logs.

**Q5.** Why can Tomcat show `active` even when the HTTPS Connector failed to open?

**Hint:** lifecycle error handling / `throwOnFailure` can let the JVM continue running after one Connector fails. Test every expected listener individually.

**Q6.** Does `configtest` detect port conflicts?

**Hint:** Often yes, because `Connector.bindOnInit` defaults to `true` and `configtest` executes initialization; however, behavior still depends on `throwOnFailure`, config, and runtime conditions, and never replaces live readiness checks.

**Q7.** `docker -p 18080:8080` fails with host port allocation error; should you change `server.xml` 8080?

**Hint:** Not yet. That is a Docker host-publishing collision, whereas container port 8080 can coexist across isolated bridge namespaces.

**Q8.** Kubernetes Pod `curl localhost:8080` passes while Service `targetPort=8080` fails—why?

**Hint:** The Pod may bind loopback only, or Service selectors/endpoints/`NetworkPolicy` are misconfigured. Test the Pod IP and each network hop.

**Q9.** `ss` displays `[::]:8080`; does that mean IPv4 port 8080 is definitely unused?

**Hint:** No. Java NIO/NIO2 dual-stack sockets can accept IPv4-mapped connections. Test `-4`/`-6` and inspect OS/JVM socket settings.

**Q10.** Can raising `maxThreads` fix `BindException`?

**Hint:** No. `maxThreads` governs request-processing concurrency, not local socket bind conflicts.

**Q11.** Two Tomcat instances on one host use different HTTP ports, yet both configure shutdown port 8005. What happens?

**Hint:** They can still collide on the shutdown port. Separate `Server.port`/`portOffset` or disable the shutdown port when managed by a suitable service manager.

**Q12.** Tomcat HTTPS 8443 is in `LISTEN`, yet browsers report certificate mismatch; is that a bind failure?

**Hint:** No. Socket binding succeeded; TLS certificate/SNI/hostname verification failed at the protocol/security layer.

**Q13.** Why shouldn't you run `kill -9` or `fuser -k` immediately upon finding a PID on port 8080?

**Hint:** That PID could be another live production owner; force killing causes an outage and drops in-flight requests. Verify ownership, drain, and stop cleanly first.

**Q14.** A public DNS record points to the LB; should it be set as `Connector.address` on backend Tomcat?

**Hint:** Usually no, because Connectors bind local interfaces rather than remote LB VIPs. Use a local private IP or policy-guarded wildcard.

## 30. Summary Mental Model

When Tomcat fails to serve HTTP, ask in order:

~~~text
1. Right Tomcat process, BASE, service user, and configuration?
2. Is there a BindException? Specifically EADDRINUSE, EADDRNOTAVAIL, or EACCES?
3. Who owns the socket; which address/family/port is in LISTEN?
4. Is Server.portOffset or another Connector colliding?
5. Is Tomcat running inside a host, container, Pod, or special network namespace?
6. Does TCP connect succeed from the exact client/proxy source?
7. Are HTTP/HTTPS/AJP protocols and TLS trust configured cleanly?
8. Are Host/Context/WAR readiness working on that socket?
9. Does the fix introduce security exposure or break sibling services?
10. Are canary, monitoring, and rollback ready?
~~~

**Core takeaways:**

- **`EADDRINUSE`** → find the listening socket owner and overlapping endpoint.
- **`EADDRNOTAVAIL`** → inspect local IPs, DNS, and network namespace.
- **`EACCES`** → inspect service account, capabilities, and OS security policy; avoid running as root by default.
- **Loopback-only** → local `curl` passes while remote proxies fail.
- **IPv6 wildcard** → may overlap IPv4 under Java NIO/OS; test explicitly.
- **Tomcat Connector port ≠ Docker host port ≠ Kubernetes Service port ≠ public LB port**.
- **`configtest` PASS ≠ Connector and WAR ready**, even though `bindOnInit=true` catches init-time conflicts.
- **Process alive ≠ all Connectors healthy**, because failures can isolate to a single Connector.

Port conflicts are not solved by randomly guessing 8081 or 8082 until a service starts. They require pinpointing **local address, TCP port, owner, network namespace, lifecycle, and trust boundary**, then making controlled changes verified from the real client vantage without endangering sibling services.

## 31. Official References

- Apache Tomcat 10.1 — HTTP Connector Configuration (`address`, `port`, `bindOnInit`, `throwOnFailure`): https://tomcat.apache.org/tomcat-10.1-doc/config/http.html
- Apache Tomcat 10.1 — AJP Connector Configuration (loopback, `secretRequired`): https://tomcat.apache.org/tomcat-10.1-doc/config/ajp.html
- Apache Tomcat 10.1 — Server Component (shutdown port, `portOffset`): https://tomcat.apache.org/tomcat-10.1-doc/config/server.html
- Apache Tomcat 10.1 — Service Component: https://tomcat.apache.org/tomcat-10.1-doc/config/service.html
- Apache Tomcat 10.1 — Host Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/host.html
- Apache Tomcat 10.1 — Context Configuration: https://tomcat.apache.org/tomcat-10.1-doc/config/context.html
- Apache Tomcat 10.1 — Security Considerations: https://tomcat.apache.org/tomcat-10.1-doc/security-howto.html
- Apache Tomcat 10.1 — SSL/TLS Configuration How-To: https://tomcat.apache.org/tomcat-10.1-doc/ssl-howto.html
- Apache Tomcat 10.1 — RUNNING.txt (startup/stop): https://tomcat.apache.org/tomcat-10.1-doc/RUNNING.txt
- Apache Tomcat 10.1 — Monitoring and Management: https://tomcat.apache.org/tomcat-10.1-doc/monitoring.html
- Oracle Java 21 — Networking Properties: https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/doc-files/net-properties.html
- Microsoft Learn — `Get-NetTCPConnection`: https://learn.microsoft.com/en-us/powershell/module/nettcpip/get-nettcpconnection
- Microsoft Learn — `netsh http`: https://learn.microsoft.com/en-us/windows-server/networking/technologies/netsh/netsh-http
- Docker Docs — Publishing and Exposing Ports: https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/
- Kubernetes Docs — Service Networking: https://kubernetes.io/docs/concepts/services-networking/service/
- Kubernetes Docs — Pod Networking: https://kubernetes.io/docs/concepts/services-networking/
- Kubernetes Docs — Configure Liveness, Readiness and Startup Probes: https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/
