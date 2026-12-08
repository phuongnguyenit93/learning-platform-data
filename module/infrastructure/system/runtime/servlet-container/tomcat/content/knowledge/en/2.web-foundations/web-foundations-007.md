# Bind Address, Listening Port, and Hostname

When running a Java web application on Apache Tomcat, operators frequently need to answer three questions: Which IP address does Tomcat accept connections on, which port does it listen on, and which hostname do users use to access the application? These three pieces of information are related, yet they represent different layers of networking.

The **bind address** specifies the local network address to which a Tomcat socket attaches. The **listening port** specifies the transport-protocol endpoint receiving connections on that address. The **hostname** is typically the DNS name clients use to locate the destination address and direct requests to the right website. Understanding these three concepts helps configure Tomcat securely, design reverse proxies, and troubleshoot issues like "works locally on the server, but other machines cannot connect."

## 1. Three concepts at three different layers

### 1.1. IP address and bind address

An IP address identifies an endpoint at the network layer. A server can have multiple IP addresses: a loopback address, an internal NIC address, a management NIC address, an IPv6 address, or multiple addresses assigned to the same interface.

When a process opens a socket in listening mode, the operating system needs to know which local address that socket should accept connections for. The address to which the process binds the socket is called the **bind address**. This address determines which network interfaces can deliver connections to the socket, subject to network routing and firewall rules.

Common IPv4 addresses:

| Address | Meaning when binding |
|---|---|
| `127.0.0.1` | Accepts connections only via the machine's own IPv4 loopback interface |
| `0.0.0.0` | IPv4 wildcard address, requesting to listen on suitable local IPv4 addresses |
| `192.168.1.20` | Binds the socket only to this specific IPv4 address, if configured on the machine |
| `10.0.0.15` | Another private IPv4 address; binding succeeds only if the host owns that address |

`0.0.0.0` is a wildcard address used when binding, not a destination address users should enter into a browser. To access a service on the same host, use `127.0.0.1` or `localhost`; to access it from another host, use a network address routable to the server.

With IPv6, `::1` is loopback and `::` is the unspecified/wildcard address. Whether a wildcard IPv6 socket accepts both IPv4 and IPv6 connections or only IPv6 depends on the operating system and socket configuration. Never assume all environments share identical dual-stack behavior.

### 1.2. Listening port

A TCP or UDP port is a 16-bit number used to distinguish service endpoints on an IP address. Tomcat typically opens a TCP listening socket for its HTTP Connector, such as `8080`. When a client connects to that IP address and port, the OS delivers the connection to the listening socket.

A web service is typically identified by an **IP address and port** pair along with the transport protocol. For example:

- `127.0.0.1:8080` — TCP port 8080 on IPv4 loopback.
- `192.168.1.20:8080` — TCP port 8080 on an internal network address.
- `[2001:db8::20]:8080` — TCP port 8080 on an IPv6 address; square brackets separate the IPv6 address from the port number.

TCP and UDP have separate port spaces. A process can open the same port number for both TCP and UDP if allowed by the application and OS, though those two sockets serve different protocols. A standard Tomcat HTTP Connector uses TCP.

Not every port belongs to the server. When a browser opens a connection to `app.example.com:8080`, the client typically uses an ephemeral source port assigned by the OS and connects to destination port `8080`. Therefore, distinguish Tomcat's listening port from the client's ephemeral source port.

### 1.3. Hostname and DNS

A hostname such as `app.example.com` is a human-friendly name clients use to identify a service. DNS resolves that name into one or more IP addresses through `A` (IPv4), `AAAA` (IPv6), or related records.

A hostname does not automatically create a bind address. DNS helps clients find the target IP address; the bind address determines which local address Tomcat's socket accepts connections on. A DNS name may point to a reverse proxy or load balancer rather than directly to the Tomcat host.

For example, `app.example.com` may resolve to the public IP address of a reverse proxy. The proxy forwards requests over an internal network to Tomcat at `127.0.0.1:8080` or `10.0.0.15:8080`. Users only know the public domain name, while Tomcat may listen strictly on loopback or a private network.

## 2. Where does Tomcat use bind addresses and ports?

Tomcat accepts connections through **Connectors** declared in its server configuration. HTTP Connectors are typically configured in `conf/server.xml`. Two attributes to pay attention to are:

- `port`: the port the Connector opens to accept connections.
- `address`: the local IP address the Connector binds to.

Example of an HTTP Connector accepting IPv4 connections only from the local host:

~~~xml
<Connector
    address="127.0.0.1"
    port="8080"
    protocol="HTTP/1.1"
    connectionTimeout="20000"
    redirectPort="8443" />
~~~

In this example, Tomcat opens an HTTP Connector on `127.0.0.1:8080`. The application can be accessed from the same machine via `http://127.0.0.1:8080/`, while another machine cannot connect directly to that host's loopback address.

To accept connections across local IPv4 addresses, you can configure:

~~~xml
<Connector
    address="0.0.0.0"
    port="8080"
    protocol="HTTP/1.1"
    connectionTimeout="20000" />
~~~

Wildcard binding lets connections reach any suitable local IPv4 address available on the host. That alone does not automatically expose the service to the Internet: routing, NAT, OS firewalls, security groups, network policies, and other control layers still govern traffic paths.

If the `address` attribute is omitted, Tomcat's Connector typically listens on local addresses according to the version/runtime default behavior. When you need to restrict the access surface, explicitly configure a specific address and verify the actual listening socket after startup.

Changing `address` or `port` typically requires restarting Tomcat so the Connector creates sockets under the new settings. When editing `server.xml`, back up the configuration, validate XML syntax, and check startup logs for bind or configuration errors.

## 3. The bind address is not the address users visit

A common mistake is treating Tomcat's bind address as the public URL. In practice, the address clients connect to may differ from Tomcat's bind address because a reverse proxy, NAT, load balancer, or container network sits in between.

~~~mermaid
flowchart LR
    C[Browser] -->|app.example.com:443| P[Reverse proxy]
    P -->|10.0.0.15:8080| T[Tomcat Connector]
    T --> A[Java web application]
    DNS[DNS: app.example.com] -.->|Resolves to proxy IP| P
~~~

In this topology:

1. DNS helps the browser find the reverse proxy's IP address.
2. The browser connects to the proxy on port 443.
3. The proxy forwards the request to Tomcat at internal address `10.0.0.15`, port 8080.
4. Tomcat processes the request and returns the response through the proxy to the browser.

The external URL is `https://app.example.com/`; the backend URL used by the proxy might be `http://10.0.0.15:8080/`. These two addresses serve different purposes. There is no need to expose the backend port to the Internet if only the proxy is permitted to connect to Tomcat.

## 4. Distinguishing hostname, HTTP Host header, and Tomcat virtual hosts

The hostname appears at multiple stages of a web connection, each with a distinct role.

### 4.1. DNS name

The DNS name is resolved by the client to locate the destination IP address. Resolution may rely on public DNS, internal DNS, hosts files, or runtime name-resolution mechanisms. DNS does not decide which application Tomcat selects after receiving the request.

### 4.2. HTTP Host header

In HTTP/1.1, a request typically carries a `Host` header, for example:

~~~http
GET /orders HTTP/1.1
Host: app.example.com
~~~

The `Host` header tells the HTTP server which authority name the client wants to access. Many websites can share a single IP address and port; the server uses the hostname in the request to select the matching site.

In HTTP/2 and HTTP/3, authority information is carried in the `:authority` pseudo-header; proxies and servers translate or map this information into their respective processing models. When analyzing traffic, account for which HTTP protocol version is in use.

### 4.3. TLS SNI

With HTTPS, the TLS handshake takes place before the server sees the decrypted HTTP request. The client typically sends the desired hostname in the **Server Name Indication (SNI)** extension of the TLS `ClientHello`. The server can use SNI to choose the TLS configuration or certificate matching that hostname.

SNI and the HTTP `Host` header are related but are not the same field:

- SNI is sent during the TLS handshake to help choose the TLS configuration/certificate.
- `Host` or `:authority` appears at the HTTP layer after the TLS channel is established.

If SNI, the `Host` header, the certificate, and virtual host configuration are inconsistent, users may encounter certificate warnings, reach the wrong website, or be routed incorrectly.

### 4.4. Virtual hosts in Tomcat

In Tomcat, a `<Host>` element inside `<Engine>` represents an application-layer virtual host. It allows Tomcat to select the web application matching the request's hostname. This virtual host configuration is not an OS socket bind operation.

These responsibilities can be mapped as follows:

| Component | Question answered |
|---|---|
| DNS | Which IP address does the domain name resolve to? |
| Connector `address` | Which local IP address does Tomcat accept connections on? |
| Connector `port` | Which port does Tomcat accept connections on? |
| TLS SNI | Which hostname is the client trying to establish TLS for? |
| HTTP `Host` / `:authority` | Which website is the request targeting? |
| Tomcat `<Host>` | Which virtual host and group of web applications does Tomcat select? |
| Context path | Which web application within the virtual host handles the path? |

A single request passes through several steps: connecting to the Connector socket, completing TLS if enabled, being parsed as an HTTP request, selecting a virtual host, and mapping to a context and servlet. The bind address and listening port only govern the connection-acceptance step.

## 5. Bind address, port, and hostname across deployment environments

### 5.1. Tomcat running directly on a host

If Tomcat and a reverse proxy run on the same host, the Connector can bind to `127.0.0.1:8080`. The proxy connects over loopback, while external clients only reach the proxy on public ports.

If other hosts on an internal network need to call Tomcat directly, bind to the appropriate internal IP address, such as `10.0.0.15:8080`, and permit access to that port only from the required network sources.

### 5.2. Tomcat running in a container

A container has its own network namespace. `127.0.0.1` inside a container is the container's loopback, not the host's loopback. If the Connector binds strictly to loopback inside the container, host port publishing typically cannot forward connections to that loopback address as expected.

A common pattern is having Tomcat inside the container bind to an appropriate address inside the container (usually the wildcard address of the container interface), and then publishing the port from the host in a controlled manner. For example with Docker:

~~~bash
docker run --name tomcat-app -p 127.0.0.1:8080:8080 tomcat
~~~

In this illustrative example, the host publishes port 8080 only on the host's loopback. A proxy running on the host can connect to `127.0.0.1:8080`, while other machines cannot connect directly to that published port over external network interfaces. Actual behavior also depends on the container image, network driver, and how the container is launched.

Do not confuse the bind address inside a container with the published address on the host. They are two separate configuration layers; verify both the listening socket inside the container and the container runtime's port mapping.

### 5.3. Tomcat behind NAT or a load balancer

When Tomcat sits behind NAT or a load balancer, the IP address seen by the client may not exist on the Tomcat machine at all. Clients connect to a public address; the intermediary forwards traffic to the backend's private address.

Therefore, do not attempt to bind Tomcat to a public IP that the backend host does not own. Tomcat must bind to a local address actually configured on the host or container network interface. The public IP is handled at the NAT, load balancer, or proxy layer.

### 5.4. Multi-homed environments

A server may have one interface for application traffic and another for administration. If Tomcat binds to a wildcard address, the Connector can accept connections arriving on multiple interfaces. If it binds only to the application interface address, connections sent to the management address will not be accepted by that socket.

Clearly define which interfaces are allowed to receive application traffic. Do not use wildcard binding merely because it is faster to configure when the host spans multiple networks with different trust levels.

## 6. Choosing a bind address and port

### 6.1. Choosing an address based on access flow

| Scenario | Typically suitable setting | Notes |
|---|---|---|
| Only a proxy on the same host accesses Tomcat | `127.0.0.1` | Backend accepts no direct IPv4 connections from external networks |
| Only machines on an internal network call Tomcat | Specific internal IP address | Combine with firewall or network policy |
| Container must accept traffic via container interface | Suitable container address, usually container wildcard | Restrict published ports and allowed sources on the host |
| Service must listen on multiple IPv4 interfaces | `0.0.0.0` | Use only when intentionally exposing across all suitable interfaces |
| Service serves IPv6 only | Specific IPv6 address or `::` as required | Verify OS dual-stack socket behavior |

Wildcard addresses expand reachability but also enlarge the network surface exposed by the Connector. Choose the smallest bind scope that satisfies the architecture.

### 6.2. Choosing a port

Tomcat commonly uses `8080` for HTTP in default configurations, though this is just a changeable convention. The port must:

- Not already be occupied by another process on the same address and protocol.
- Be permitted by OS and deployment environment policies.
- Be opened in firewalls or network policies if remote clients need access.
- Be declared consistently across Tomcat, proxies, load balancers, container mappings, and operational documentation.

On some Unix-like operating systems, ports below 1024 may require special privileges or capabilities. Exact privilege mechanisms depend on the OS and service packaging. Many deployments run Tomcat under an unprivileged account on a high backend port, letting a reverse proxy or load balancer accept traffic on public ports.

Two TCP sockets can share the same port number if they bind to different local IP addresses without conflicting with wildcard binds or socket options. However, do not rely on this to build complex layouts when a single Connector or reverse proxy meets the requirement more cleanly.

### 6.3. Choosing a hostname

The hostname should reflect the service name users or client systems use, such as `app.example.com` or `admin.example.com`. Ensure:

- DNS `A`/`AAAA` records point to the intended public or internal address.
- TLS certificates include names matching the hostnames used by clients.
- Reverse proxies preserve or forward the expected `Host` header or `:authority` if the backend relies on it.
- Tomcat virtual hosts declare matching hostnames and aliases when Tomcat directly serves multiple websites.
- Callback URLs, redirects, cookie domains, and application configuration use hostnames consistently.

Avoid using IP addresses as long-term URLs if the system relies on domain-based certificates, virtual hosting, or backend IP changes. IP addresses remain useful for connectivity tests and fault isolation.

## 7. Common configuration errors

| Symptom | Possible causes | What to check |
|---|---|---|
| Tomcat logs `Address already in use` at startup | Port or socket address is already held by another process | Identify the listening PID; check bind address and port |
| `localhost:8080` works, but other machines cannot connect | Connector bound to loopback; firewall blocks; missing route or NAT | Check actual bind address and test from a host on the same network |
| Reachable by IP, but hostname fails | Incorrect DNS, DNS cache, proxy, or unconfigured virtual host | Resolve DNS, inspect `Host` header, and check virtual host config |
| Hostname points to right IP, but browser shows certificate error | Certificate does not cover hostname; wrong SNI/TLS configuration | Inspect certificate, SNI, and HTTPS Connector |
| Connects to right port, but serves the default website | `Host` header does not match virtual host or request falls back to default host | Inspect `Host` header, `<Engine defaultHost>`, and `<Host>` entries |
| Connection times out | Firewall, security group, route, NAT, or unresponsive backend | Check each network hop and socket state |
| Connection refused immediately | Nothing listening at destination address/port or firewall actively rejects | Check Connector, startup logs, and listening state |
| Only IPv4 or only IPv6 works | DNS returns both A and AAAA, but Connector or network supports only one family | Check A/AAAA resolution and IPv4/IPv6 listening sockets |

A problem can span multiple layers. For example, DNS resolving accurately while a firewall blocks the port still prevents clients from connecting. Conversely, a listening socket does not prove that the hostname, certificate, or virtual host is configured correctly.

## 8. Diagnostic procedure from client to Tomcat

Test in order from domain name to process to pinpoint the failing layer.

### Step 1: Verify name resolution

On Linux, you can use:

~~~bash
getent hosts app.example.com
~~~

Or:

~~~bash
nslookup app.example.com
~~~

On Windows:

~~~powershell
Resolve-DnsName app.example.com
~~~

Compare the returned addresses against the intended reverse proxy, load balancer, or server address. If DNS returns multiple addresses, verify each address as well as both IPv4 and IPv6 records.

### Step 2: Check listening sockets on the Tomcat machine

On Linux:

~~~bash
ss -ltnp
~~~

You can filter by port:

~~~bash
ss -ltnp 'sport = :8080'
~~~

On Windows:

~~~powershell
Get-NetTCPConnection -LocalPort 8080 -State Listen
~~~

Output should show the local address, port, and process owning the socket. For example, `127.0.0.1:8080` differs from `0.0.0.0:8080` and from `10.0.0.15:8080`.

### Step 3: Test connecting locally on the server

~~~bash
curl -v http://127.0.0.1:8080/
~~~

If the Connector binds to a specific internal network address, test that exact address:

~~~bash
curl -v http://10.0.0.15:8080/
~~~

An HTTP `404` still proves that TCP connectivity and HTTP exchange reached a server; in that case, check context path or application routing. `Connection refused` typically means no socket is listening at that endpoint or the connection was rejected. Timeouts usually indicate network routing or packet filtering issues.

### Step 4: Test from another client host

~~~bash
curl -v http://10.0.0.15:8080/
~~~

Or check TCP connectivity on Windows:

~~~powershell
Test-NetConnection 10.0.0.15 -Port 8080
~~~

If local access works while remote access fails, focus on bind address, firewall, routing, NAT, and network policies.

### Step 5: Verify hostname and virtual host

You can force `curl` to connect to a specific IP while still sending the desired hostname:

~~~bash
curl -v --resolve app.example.com:8080:10.0.0.15 http://app.example.com:8080/
~~~

This command is useful to separate DNS issues from HTTP hostname handling issues. For HTTPS, use an HTTPS URL and inspect the corresponding certificate/SNI; never disable certificate verification as a long-term workaround.

### Step 6: Correlate logs and configuration

If the socket does not appear after Tomcat starts, check startup logs for bind errors, port conflicts, or `server.xml` parsing errors. If the socket exists but the wrong application responds, check the access log, `Host` header, virtual hosts, and context paths. When a reverse proxy is involved, correlate proxy logs with Tomcat logs using timestamps, request URIs, and request IDs if available.

## 9. Example configurations for two architectures

### 9.1. Tomcat serving only a backend on the same host

Suppose Apache HTTP Server accepts HTTPS on port 443 and forwards requests to Tomcat. The backend Connector can bind to loopback:

~~~xml
<Connector
    address="127.0.0.1"
    port="8080"
    protocol="HTTP/1.1"
    connectionTimeout="20000" />
~~~

Traffic flow:

~~~mermaid
flowchart LR
    B[Browser] -->|HTTPS :443| H[Apache HTTP Server]
    H -->|HTTP 127.0.0.1:8080| T[Tomcat]
    T --> W[Web application]
~~~

The advantage is that the Tomcat backend accepts no direct connections from external network interfaces. Ensure the proxy actually runs on the same host and is configured to forward to that loopback address.

### 9.2. Tomcat accepting connections from an application network

If the reverse proxy runs on a separate machine in a private network, Tomcat must bind to the backend host's internal network address:

~~~xml
<Connector
    address="10.0.0.15"
    port="8080"
    protocol="HTTP/1.1"
    connectionTimeout="20000" />
~~~

Traffic flow:

~~~mermaid
flowchart LR
    B[Browser] -->|HTTPS| P[Proxy / Load balancer]
    P -->|Private network: 10.0.0.15:8080| T[Tomcat]
    T --> W[Web application]
~~~

The backend's firewall should permit only the required proxies or workloads to reach TCP port 8080. Do not open the backend port to all sources if the architecture requires only internal traffic.

## 10. Pre-production checklist

- Clearly determine whether clients connect directly to Tomcat or pass through a reverse proxy/load balancer.
- Select a bind address matching the intended network interface; use loopback for same-host backends where appropriate.
- Confirm the port has no conflicts and is declared consistently across Tomcat, proxies, container mappings, and firewalls.
- Verify DNS `A`/`AAAA` records and confirm the hostname points to the system's intended entry point.
- Align hostnames across URLs, TLS certificates, SNI, `Host` headers, and virtual hosts.
- Restrict source access to backend ports via firewalls or network policies.
- Test both IPv4 and IPv6 if DNS or infrastructure advertises both.
- Verify listening sockets after every configuration change and inspect Tomcat startup logs.
- Document backend addresses, ports, public hostnames, and intermediary paths for operational support.

## 11. Takeaways

Bind address, listening port, and hostname complement one another:

- The **bind address** specifies which local address Tomcat's socket accepts connections on.
- The **listening port** specifies which TCP/UDP port receives connections for the service.
- The **hostname** helps clients locate the service's entry point and helps HTTP/TLS layers choose the right website, certificate, or virtual host.

When troubleshooting, trace the path from DNS, destination IP, firewall, and listening socket through TLS, `Host` header, virtual host, and the application. This layered approach pinpoints errors accurately while avoiding exposing Tomcat wider on the network than necessary.
