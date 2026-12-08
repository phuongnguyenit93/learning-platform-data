# Listening Address, Ports, and Access Restrictions

A Tomcat Connector is the network entry point of a Tomcat Service. Each Connector is bound to a protocol and a listening endpoint consisting of an IP and a TCP port. Configuring the right address and port determines which machines can open a connection to Tomcat; connection limits, thread pools, timeouts, and firewall rules determine how much traffic the system can sustain and which requests are allowed through.

In production operations, distinguish three things: the local address the Tomcat process binds to on the host, the TCP port the Connector listens on, and the client source addresses permitted to access it. The Connector's `address` attribute controls the local bind address; it is not an allowlist of permitted client IPs. Restricting access sources must be handled at the firewall, reverse proxy, or an appropriate Valve policy.

## 1. Where does a Connector listen?

An HTTP Connector can be thought of as a socket server listening on an address pair:

```text
Local IP + TCP port
Example: 10.20.1.15:8080
```

When a client connects to this address, the operating system delivers the TCP connection to the socket opened by the Connector. Tomcat reads the HTTP data, creates the request/response, and passes the request into the Service's Engine.

Basic configuration example:

```xml
<Connector
    address="127.0.0.1"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    connectionTimeout="20000" />
```

In this example, the Connector listens only on IPv4 loopback. Applications or a reverse proxy running on the same host can connect to `127.0.0.1:8080`; other machines on the network cannot connect directly via the host's network address.

### Common address types

| Address | Meaning | Use case |
|---|---|---|
| 127.0.0.1 | IPv4 loopback | Clients running on the same host only |
| ::1 | IPv6 loopback | IPv6 clients on the same host only |
| 10.x.x.x, 172.16–31.x.x, 192.168.x.x | Private IPv4 addresses | Listening on an internal network interface |
| 0.0.0.0 | All local IPv4 interfaces | Accepting connections on all IPv4 interfaces |
| :: | IPv6 wildcard address | Listening on IPv6 interfaces; receiving IPv4 depends on OS/dual-stack socket behavior |

If the `address` attribute is omitted, the Connector typically binds to local addresses according to the implementation's and OS's defaults. Do not infer exposure scope solely from the absence of this attribute; inspect the actual socket after Tomcat starts.

For example, a host has both a management interface `10.20.1.15` and a public interface `203.0.113.20`. If the Connector binds to `0.0.0.0`, it can accept connections across both IPv4 interfaces. If it only needs to serve an internal reverse proxy, binding to `10.20.1.15` or loopback narrows the network exposure.

### Bind address is not client address

Distinguish between:

- `address`: the server's local IP on which the Connector opens a socket.
- Source address: the IP of the client connecting to the socket.
- `RemoteAddrValve` or `RemoteCIDRValve`: Tomcat mechanisms that can allow/block requests based on the client address Tomcat sees.
- Firewall/security group: the network layer that can block connections before requests reach Tomcat.

For example, setting `address` to `127.0.0.1` does not mean "only allow clients with IP `127.0.0.1`" across all interfaces. It means the socket binds only to loopback. Conversely, binding `0.0.0.0` does not automatically open the port to the Internet if firewalls and network policies still block external traffic.

## 2. TCP ports and how to choose a port

A port is a TCP endpoint number on an IP address. TCP ports are 16-bit, ranging from 0 to 65535; ports 1 through 1023 are commonly called well-known/privileged ports. On Unix/Linux, normal processes require elevated privileges or appropriate capabilities to bind ports below 1024. When running Tomcat under an unprivileged service account, a common deployment pattern is letting a reverse proxy listen on 80/443 and forward to internal ports like 8080/8443.

Commonly seen ports in Tomcat environments:

| Example port | Common role | Notes |
|---|---|---|
| 8080 | Internal HTTP Connector | Not mandatory; can be changed per environment |
| 8443 | HTTPS Connector | Only HTTPS when the Connector is configured with TLS |
| 8009 | AJP Connector in some configs | Enable only when needed and restrict access |
| 8005 | Shutdown port in some legacy/default configs | Not HTTP; restrict internally or disable per supported config |

The values above are examples. Inspect `server.xml`, socket state, and reverse proxy configuration rather than assuming a Tomcat instance uses these ports.

### Listening ports differ from outbound ports

When Tomcat calls a database or external HTTP service, the outbound connection typically uses an ephemeral source port assigned by the OS. This ephemeral port is not a listening Connector and does not need to be declared in `server.xml`.

Example:

```text
Client -> Tomcat:8080
Tomcat -> Database:5432
Tomcat -> External API:443
```

The Connector controls ports accepting inbound connections. Outbound firewalls and application network configuration determine whether Tomcat can call external services.

### Avoiding port conflicts

On the same IP address, two processes normally cannot simultaneously bind the same TCP port with the same socket type. If Tomcat reports `Address already in use`, possible reasons include:

- Another Tomcat instance already occupies the port.
- Another service is listening on that port.
- Two Connectors in the same instance declare overlapping port and address.
- An old process did not stop completely after a previous restart.

The same port can be used on two distinct specific IP addresses if allowed by the OS and bind options. However, a Connector bound to `0.0.0.0:8080` usually conflicts with another Connector bound to `10.20.1.15:8080`, because the wildcard socket already covers that address.

When running multiple Tomcat instances on one machine, each instance needs non-conflicting ports, its own `CATALINA_BASE`, and its own logs. Do not change only the HTTP port while forgetting HTTPS, AJP, or shutdown ports if those ports remain enabled.

## 3. Configuring `address` and `port` in `server.xml`

Connectors are declared inside a `Service`. Example of an HTTP Connector accepting connections only from a reverse proxy on the same host:

```xml
<Service name="Catalina">
    <Connector
        address="127.0.0.1"
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        connectionTimeout="20000"
        maxConnections="500"
        acceptCount="100" />

    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps" />
    </Engine>
</Service>
```

If the reverse proxy is on another machine in a private network, replace loopback with the appropriate private address, such as `10.20.1.15`. At the same time, configure the firewall to allow only the proxy's IP or subnet to connect to port 8080.

If you want the Connector to listen on all IPv4 interfaces, you can use:

```xml
<Connector
    address="0.0.0.0"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol" />
```

This bind style may be necessary in containers, where proxies or load balancers reach the socket over the container's network interface. In that case, restrict access via port publishing, firewalls, security groups, or network policies. Binding wildcard inside a container does not automatically expose the service to the Internet; exposure also depends on how the container port is published.

### One Service with multiple Connectors

You can declare HTTP and HTTPS Connectors within the same Service to feed requests into a single Engine:

```xml
<Service name="Catalina">
    <Connector
        address="10.20.1.15"
        port="8080"
        protocol="org.apache.coyote.http11.Http11NioProtocol" />

    <Connector
        address="10.20.1.15"
        port="8443"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        SSLEnabled="true">
        <SSLHostConfig>
            <Certificate
                certificateKeystoreFile="/etc/tomcat/server.p12"
                certificateKeystorePassword="${keystore.password}"
                type="RSA" />
        </SSLHostConfig>
    </Connector>

    <Engine name="Catalina" defaultHost="app.internal">
        <Host name="app.internal" appBase="webapps" />
    </Engine>
</Service>
```

The two Connectors can have separate bind, TLS, and limit policies. If TLS terminates at a reverse proxy, Tomcat may only need an internal HTTP Connector; if TLS terminates directly at Tomcat, manage certificates, private keys, protocols/ciphers, and keystore read permissions.

`SSLEnabled="true"` is what enables TLS handling for the Connector per its configuration. Choosing port 8443 alone does not encrypt connections. Similarly, port 8080 does not have to be plain HTTP in every architecture; the actual protocol is governed by the `protocol` attribute and Connector configuration.

## 4. Connection limits: `maxConnections`, `acceptCount`, and `maxThreads`

These three attributes are often mistaken for limiting the same user count. They control different parts of the request path:

| Attribute | Controls | When the limit is reached |
|---|---|---|
| `maxConnections` | Concurrent connections managed by the Connector | The Connector stops accepting additional connections for processing until a slot frees up; further queuing behavior depends on OS and Connector |
| `acceptCount` | Queue of pending connections at the socket layer when processing capacity reaches threshold | Connections may wait in the backlog; if the backlog fills, clients may time out or be refused |
| `maxThreads` | Request-processing worker threads when the Connector uses an internal thread pool | Requests must wait for a free worker or are subject to queue limits |

`maxConnections` limits the TCP connections currently managed by the Connector. A keep-alive connection can persist across many HTTP requests; therefore, connection count does not equal concurrently executing requests.

`acceptCount` relates to the socket backlog. It is not an application queue guaranteed to hold the exact configured number of requests. The OS may cap or adjust the backlog limit, and full-queue behavior depends on the OS, kernel, and Connector type.

`maxThreads` controls the Connector's worker threads when using an internal pool. If the Connector references an external Executor, adjust the limit on the Executor. Raising `maxThreads` does not make a database faster and can push concurrent requests past dependency capacity.

Configuration example illustrating limits:

```xml
<Connector
    address="10.20.1.15"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxConnections="500"
    acceptCount="100"
    maxThreads="100"
    connectionTimeout="20000" />
```

These numbers are not a universal optimal configuration. Measure actual load, p95/p99 latency, connection counts, busy workers, CPU, heap, and database capacity before tuning.

### When should each limit be increased?

- Increase `maxConnections` when valid concurrent connections regularly hit the limit and the host still has sufficient socket resources, memory, and processing capacity.
- Adjust `acceptCount` when a backlog is needed for short bursts; an overly large backlog only makes requests wait longer if the application cannot keep up.
- Increase `maxThreads` when the worker pool is a verified bottleneck and dependencies can handle more concurrent requests.
- If workers are held up by slow database queries or HTTP calls, examine timeouts, connection pools, and dependency processing times before raising thread counts.

## 5. Keep-alive and connection timeouts

HTTP/1.1 typically uses persistent connections (keep-alive), allowing multiple request/response exchanges to reuse the same TCP connection. This reduces TCP and TLS handshake overhead, though idle sockets still occupy a slot in the Connector's connection limit.

Attributes to consider:

| Attribute | Role |
|---|---|
| `connectionTimeout` | Limits wait time during request/connection reading per Connector behavior |
| `keepAliveTimeout` | Wait time for the next request on a keep-alive connection when configured |
| `maxKeepAliveRequests` | Maximum number of requests that can be handled on one keep-alive connection |
| `maxConnections` | Limit on concurrent connections managed by the Connector |

If timeouts are too long, slow clients or idle connections can occupy slots for a long time. If timeouts are too short, clients may reconnect frequently, increasing TCP/TLS overhead and server load.

Do not set an extremely low timeout to "block slow clients" without considering mobile networks, proxies, and valid request body transfer times. Align timeouts across clients, reverse proxies, load balancers, and Tomcat so outer layers do not wait longer than inner layers or cut off requests while the backend is still processing.

## 6. Restricting access sources with firewalls and proxies

The `address` attribute only determines which local interface Tomcat listens on. To allow only specific hosts or subnets to access it, use source-control layers.

A common architecture:

```mermaid
flowchart LR
    INTERNET["Internet / Client"]
    FW["Firewall / Security Group<br/>Allow trusted sources"]
    PROXY["Reverse Proxy<br/>TLS, ACL, rate limit"]
    TOMCAT["Tomcat Connector<br/>Private IP:8080"]
    APP["Web application"]
    INTERNET --> FW --> PROXY --> TOMCAT --> APP
```

In this model:

- The firewall opens only required public ports, typically 443 at the reverse proxy.
- Tomcat port 8080 allows only the reverse proxy's address or internal subnet.
- Tomcat does not need to listen on a public interface if it only accepts requests from a private network.
- If the proxy and Tomcat are on the same host, the Connector can bind to loopback.
- If there are multiple proxies, list the exact IP ranges of all proxy nodes in the firewall.

Linux example with UFW, allowing only the proxy subnet to reach port 8080:

```bash
sudo ufw allow from 10.20.0.0/16 to any port 8080 proto tcp
sudo ufw status numbered
```

An allow rule must pair with an appropriate inbound policy and be reviewed alongside existing rules. Do not assume a single Allow rule blocks other sources if broader permissive rules already exist in the firewall.

Windows Firewall example:

```powershell
New-NetFirewallRule -DisplayName "Tomcat HTTP from reverse proxy" -Direction Inbound -Protocol TCP -LocalPort 8080 -RemoteAddress 10.20.0.0/16 -Action Allow
```

These commands are examples; replace the subnet with your real network and inspect existing firewall policies. A new Allow rule may not take effect if a higher-priority Block rule or another layer's policy exists.

### IP restrictions at the Tomcat layer

In some scenarios, a Valve can apply allow/deny rules at the Engine, Host, or Context level. Illustrative example:

```xml
<Engine name="Catalina" defaultHost="app.internal">
    <Valve
        className="org.apache.catalina.valves.RemoteCIDRValve"
        allow="10.20.0.0/16,192.0.2.25/32" />

    <Host name="app.internal" appBase="webapps" />
</Engine>
```

This config illustrates CIDR-based restriction. Verify the Valve's syntax and attributes in your Tomcat version. When Tomcat sits behind a proxy, the client address seen by the Valve may be the proxy's address; configure `RemoteIpValve` and trusted proxies properly before relying on client IP. Only trust forwarded headers from proxies you manage, because clients can spoof headers themselves.

Network-layer firewalls should still serve as the primary protection for internal ports. Valves are an additional request-control layer, not a replacement for network policy.

## 7. Reverse proxy, TLS termination, and internal ports

A common architecture places Nginx, Apache HTTP Server, or a load balancer receiving HTTPS on port 443, then forwarding HTTP over an internal network to Tomcat on port 8080.

```mermaid
flowchart TB
    CLIENT["Browser / API client"]
    HTTPS["Reverse proxy<br/>Public :443 / TLS"]
    PRIVATE["Private network<br/>HTTP :8080"]
    CONNECTOR["Tomcat Connector<br/>10.20.1.15:8080"]
    ENGINE["Engine / Host / Context"]
    CLIENT -->|"HTTPS"| HTTPS
    HTTPS -->|"Internal HTTP"| PRIVATE
    PRIVATE --> CONNECTOR
    CONNECTOR --> ENGINE
```

Benefits of this model:

- TLS certificates are centralized at the proxy/load balancer.
- Tomcat can bind to loopback or a private interface.
- The firewall only needs to permit the proxy to access Tomcat's port.
- The proxy can handle rate limiting, request filtering, access logging, and health checks.
- The number of Tomcat backends can scale without exposing individual internal ports publicly.

If TLS terminates at the proxy, configure forwarded headers and `RemoteIpValve` properly so the application receives the accurate scheme, host, and client address. Trust headers only from identified proxies. If encryption is also required on the proxy-to-Tomcat leg, configure HTTPS on the backend Connector or use an appropriate network security mechanism.

## 8. Ports in containers and orchestration environments

In Docker or Kubernetes, distinguish ports inside the container from ports published on the host or Service.

Docker example:

```bash
docker run -p 127.0.0.1:8080:8080 tomcat-image
```

This syntax publishes host port 8080 only on host loopback and maps it to container port 8080. Tomcat inside the container typically needs to bind to the container's network interface (often wildcard) so traffic from the host/bridge can reach the socket. If Tomcat binds only to `127.0.0.1` inside the container, connections to the container's IP from outside its namespace may fail to reach the Connector.

Binding wildcard inside the container does not mean publishing the port on all host interfaces. You can restrict the host address when publishing ports, apply firewalls, or expose only via a private network. In Kubernetes, Service, Ingress, and NetworkPolicy govern how clients reach Pods; `containerPort` in a manifest mainly documents the port and does not create a firewall policy by itself.

Conceptual example:

```yaml
containers:
  - name: tomcat
    image: tomcat:10.1
    ports:
      - name: http
        containerPort: 8080
```

A `NetworkPolicy` can restrict which Pods may connect to the Tomcat Pod on port 8080. Verify that the CNI supports NetworkPolicy and check active policies in the namespace. A `containerPort` declaration alone is not an access control measure.

## 9. Checking listening ports and addresses

After changing a Connector, inspect the live socket. Do not rely solely on Tomcat logging `Server startup`, because the Connector might be bound to a different address or port than expected.

### Linux

List TCP sockets in `LISTEN` state:

```bash
sudo ss -ltnp
sudo ss -ltnp 'sport = :8080'
```

You can also use `lsof` if installed:

```bash
sudo lsof -nP -iTCP:8080 -sTCP:LISTEN
```

The output identifies the PID, process, and bind address. `0.0.0.0:8080` indicates IPv4 wildcard; `127.0.0.1:8080` indicates loopback only; a specific private IP indicates binding to that interface.

### Windows PowerShell

Check the socket:

```powershell
$listener = Get-NetTCPConnection -State Listen -LocalPort 8080 | Select-Object -First 1
$listener | Select-Object LocalAddress, LocalPort, OwningProcess
Get-Process -Id $listener.OwningProcess
```

Test connectivity from a client machine:

```powershell
Test-NetConnection -ComputerName 10.20.1.15 -Port 8080
```

Or use `curl` to inspect the HTTP response:

```bash
curl -v http://10.20.1.15:8080/
```

A successful TCP connection only proves the port can accept connections. It does not prove the right Context path or business dependencies are ready. Check an appropriate health endpoint as well.

## 10. Interpreting symptoms when clients cannot connect

| Symptom | Possibilities to check |
|---|---|
| Connection refused | No process listening on IP:port; bound to wrong interface; Connector failed to start |
| Connection timed out | Firewall, security group, routing, NetworkPolicy, or full backlog blocking/dropping packets |
| Works from localhost but not from another machine | Connector bound to loopback or firewall permits local only |
| Works from host but not from another container | Container bind address, port publishing, bridge/network policy |
| HTTP 404 | TCP/HTTP reached the server; check Host, Context path, and mappings |
| HTTP 403 | Denied by Valve, proxy ACL, application, or security policy |
| HTTP 502/504 from proxy | Proxy cannot reach backend, upstream timeout, or overloaded backend |
| Address already in use at startup | Port already claimed by another process/Connector |
| Slow requests under high load | Thread pool, `maxConnections`, backlog, dependencies, and keep-alive |
| Connections increase while CPU stays low | Clients holding keep-alive, requests waiting on I/O, or blocked dependencies |

The troubleshooting order should go from outside in:

1. Identify which hostname, IP, and port the client is connecting to.
2. Check DNS or upstream addresses at the reverse proxy.
3. Check firewalls/security groups and routing between the two machines.
4. On the Tomcat host, confirm the process is in `LISTEN` state on the expected IP:port.
5. Test connecting from the Tomcat host itself, then from the proxy host.
6. Check Connector startup logs and access logs.
7. If HTTP reaches Tomcat, check the `Host` header, Context path, Valves, and the application.

Do not change `address`, `port`, and firewall simultaneously before knowing which layer is blocking. Each check should eliminate one specific layer.

## 11. Real-world scenario: only the reverse proxy may access Tomcat

Suppose a system has:

- Reverse proxy: `10.20.0.10`.
- Tomcat: `10.20.1.15`.
- Public HTTPS accepted by the proxy on port 443.
- Internal Tomcat HTTP on port 8080.

Connector configuration:

```xml
<Connector
    address="10.20.1.15"
    port="8080"
    protocol="org.apache.coyote.http11.Http11NioProtocol"
    maxConnections="500"
    acceptCount="100"
    connectionTimeout="20000" />
```

Firewall on the Tomcat machine allows only the proxy:

```bash
sudo ufw allow from 10.20.0.10 to any port 8080 proto tcp
```

Test from the proxy:

```bash
curl -v http://10.20.1.15:8080/health
```

The expected result is that the proxy connects to Tomcat and receives a valid health response. From another client machine on the network, direct connections to port 8080 must be refused or timed out by firewall policy. External clients only access HTTPS on the reverse proxy.

If the proxy cannot connect, check in order: whether Tomcat bound `10.20.1.15`, whether a route exists, whether the firewall permits source `10.20.0.10`, whether the proxy targets the right backend port, and whether the application responds on the endpoint.

## 12. Adjusting limits for production load

There is no single set of `maxConnections`, `acceptCount`, and `maxThreads` values optimal for all applications. Gather a baseline before making changes:

- Concurrent connections and keep-alive ratio.
- Request rate, p95/p99 latency, and error rate.
- Busy threads, current thread count, and Executor queue.
- CPU, heap, garbage collection, and native memory.
- Database connection pool and query duration.
- Wait time on external services and timeout rate.
- File descriptors, socket states, and network throughput.

Principles:

- Ensure `maxConnections` fits server memory and OS socket capacity.
- Keep `acceptCount` large enough for short bursts, while avoiding excessive backlogs that make clients wait too long.
- Set `maxThreads` based on CPU, I/O wait time, and database/dependency limits.
- Configure finite timeouts across the Connector, proxy, and dependencies.
- Use keep-alive sensibly to cut connection overhead without holding idle sockets too long.
- Monitor connection counts on both the proxy and Tomcat to detect mismatches or connection leaks.
- Change one parameter group at a time and compare before/after under the same workload.

If you raise `maxThreads` from 100 to 500 when the database can only handle 80 active connections, the application may queue more requests waiting for the database, increasing latency and timeouts. In that case, optimize queries, connection pools, or request throttling instead of adding more threads.

## 13. Pre-production Connector hardening checklist

- [ ] Confirm the Connector belongs to the right Service and protocol.
- [ ] Choose `address` for the intended interface: loopback, private IP, or intentional wildcard.
- [ ] Confirm `port` does not conflict with other processes or instances.
- [ ] Do not expose the shutdown port or AJP to untrusted networks.
- [ ] Publish only necessary Tomcat ports; prefer a proxy/load balancer as the public entry point.
- [ ] Use firewalls/security groups to allow only trusted sources to reach internal ports.
- [ ] If using `RemoteCIDRValve`, verify client addresses and trusted proxies.
- [ ] Distinguish `maxConnections`, `acceptCount`, and `maxThreads`.
- [ ] Set `connectionTimeout` and `keepAliveTimeout` per client/proxy characteristics.
- [ ] Check TLS, certificates, and private keys if the Connector serves HTTPS directly.
- [ ] Verify the `LISTEN` socket after startup and test from both local and proxy hosts.
- [ ] Monitor latency, connection count, thread pool, and error rate after deployment.
- [ ] Keep a rollback configuration and record the previous port/address before making changes.

The Connector is Tomcat's first network boundary. The bind address defines the local interface, the port defines the TCP endpoint, and firewalls/proxies/Valves define which request sources are permitted to connect or proceed. By separating these roles clearly and tuning limits against real load metrics, Tomcat can serve connections reliably while keeping network exposure within intended bounds.
