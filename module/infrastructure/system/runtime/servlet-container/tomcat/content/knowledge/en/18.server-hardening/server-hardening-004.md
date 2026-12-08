# Restricting Listen Addresses and Network Segmentation

## 1. Why is the listen address a security decision?

A Tomcat instance can host multiple Java web applications, HTTP/HTTPS Connectors, an AJP Connector, management endpoints, and monitoring components. If a service meant only for an internal reverse proxy listens on every network address of the host, any device with a network path to that port can attempt a connection.

**Restricting the listen address** (*bind address*) determines the local IP address on which a server socket accepts connections. **Network segmentation** determines which groups of sources, destinations, and flows are permitted to communicate via firewalls, security groups, VLANs, Kubernetes NetworkPolicies, or equivalent mechanisms.

The two measures complement each other:

- Binding the right address reduces the number of interfaces that can accept connections.
- Firewalls/ACLs restrict which sources may connect to that interface and port.
- Authentication, TLS, and application authorization protect further once a request traverses the network.
- Network observability and logs help detect misconfigurations, attacks, or unintended changes.

For example, browsers access `https://shop.example.com` through a reverse proxy. Tomcat running on HTTP port 8080 should accept connections only from the proxy. If Tomcat also exposes port 8080 to the Internet, users can bypass TLS, WAF, rate limiting, or header normalization policies enforced at the proxy.

**Core principle:** every port must have a reason to exist, a permitted source group, and a clear configuration owner. Without an operational reason, do not open the port.

## 2. Threat model of a Tomcat instance

Consider this system:

~~~text
                         Internet
                            |
                            | HTTPS :443
                            v
                  [Load balancer / WAF]
                            |
                            | HTTP :8080 or HTTPS :8443
                            | only from proxy group
                            v
                   [Tomcat application]
                            |
                +-----------+-----------+
                |                       |
          JDBC :5432               Metrics/JMX
          only to DB                 only from
                |                monitoring/admin
                v                       ^
           [Database]            [Ops network]
~~~

Scenarios to prevent:

1. Internet users bypass the reverse proxy and connect directly to Tomcat.
2. AJP, JMX, debug, shutdown, or Tomcat Manager ports are exposed to untrusted networks.
3. A machine on the same internal network is compromised and moves laterally to other Tomcats.
4. Containers/Pods can freely connect to databases, secret stores, or unnecessary services.
5. Operators change only the Connector `address` while overlooking security groups, NAT, IPv6, or another listener.
6. Reverse proxies pass uncontrolled `X-Forwarded-*` information, leading to spoofed host/scheme/IP.

The term **internal network** does not mean **trusted network**. An RFC1918 network can contain workloads with varying trust levels. Segmentation should follow function and least privilege rather than just "public IP" versus "private IP".

## 3. How does socket binding work?

A TCP listener is defined by at least a **local IP address, port, and protocol** (within a network namespace). Examples:

| Bind address | Socket example | Typical meaning |
|---|---|---|
| IPv4 loopback | `127.0.0.1:8080` | Accepts IPv4 connections entering loopback in the same network namespace |
| IPv6 loopback | `[::1]:8080` | Accepts IPv6 connections over loopback |
| Specific private IPv4 | `10.20.10.5:8080` | Accepts connections destined for `10.20.10.5` on the host |
| IPv4 wildcard | `0.0.0.0:8080` | Accepts connections across eligible local IPv4 addresses |
| IPv6 wildcard | `[::]:8080` | Accepts across IPv6 addresses; receiving IPv4 via dual stack depends on OS/socket settings |

**A bind address is not a source-address whitelist.** `address="10.20.10.5"` means the server listens on destination IP `10.20.10.5`; it does not mean "only client `10.20.10.5` may call." If that IP is reachable from multiple network segments, those sources can still attempt connections unless blocked by a firewall or network policy.

Conversely, binding `127.0.0.1` creates no authentication mechanism. Any process with loopback network access in **the same network namespace** can usually try connecting to the port. Thus the host, processes, and internal APIs must also be secured.

## 4. The `address` attribute of Tomcat's HTTP Connector

Tomcat provides the `address` attribute on Connectors to select the local IP address that receives connections. Example restricting an HTTP Connector to IPv4 loopback:

~~~xml
<Service name="Catalina">
    <Connector
        port="8080"
        address="127.0.0.1"
        protocol="org.apache.coyote.http11.Http11NioProtocol"
        connectionTimeout="20000" />

    <Engine name="Catalina" defaultHost="localhost">
        <Host name="localhost" appBase="webapps" />
    </Engine>
</Service>
~~~

This is an illustrative fragment, not a complete `server.xml` file. In a real instance, edit the existing Connector in the right `Service` rather than adding a duplicate Service/Engine.

Meaning:

- `port="8080"`: TCP port the Connector attempts to bind.
- `address="127.0.0.1"`: chosen local network address.
- `protocol`: Tomcat's HTTP/1.1 NIO implementation.
- `connectionTimeout`: I/O wait timeout parameter, **not** a network policy.
- `Engine`/`Host`: routes web applications at the Catalina layer; does not replace socket binding.

When **`address` is not configured**, the Connector may listen on available local addresses per Tomcat/protocol handler defaults. Do not assume the default is localhost; inspect the actual socket state of your running version.

If IPv6 loopback support is needed, verify whether a Connector binds `::1` separately. Using an IPv4 loopback address does not mean connections to IPv6 loopback will work.

## 5. Choosing the listen address by deployment model

| Model | Typically suitable address | Additional conditions |
|---|---|---|
| Reverse proxy and Tomcat on same host/network namespace | `127.0.0.1` or `::1` | Proxy genuinely connects to loopback; backend port is not public |
| Reverse proxy on another host | Private IP of the backend interface | Firewall permits only proxy subnet/IP; verify routing |
| Public-facing Tomcat HTTPS directly | Public serving IP/interface or controlled wildcard | Proper TLS, firewall, and Connector hardening |
| Tomcat inside a container | Usually must bind container interface, possibly `0.0.0.0` | Control host port publishing, services, and network policies |
| Kubernetes Pod behind Service | Usually listens on Pod network interface / wildcard | Service, Ingress, and NetworkPolicy restrict reachability |
| Management-only listener | Loopback or dedicated management network | TLS/auth, firewall, and admin privileges |

No single `address` value fits every environment. For instance, `127.0.0.1` works well when proxy and Tomcat share a host, but makes it **impossible** for a reverse proxy on another machine to connect. In Docker, `127.0.0.1` inside a container is the **container's** loopback, not the host's loopback, which can prevent standard port mappings from reaching the service.

Always map out **from which namespace/interface the client reaches which IP:port** before changing configuration.

## 6. Loopback reduces the attack surface but has limits

Loopback is commonly chosen for machine-local backends:

~~~text
Browser -> public :443 -> Nginx on host
                              |
                              | 127.0.0.1:8080
                              v
                         Tomcat
~~~

Example:

~~~xml
<Connector port="8080"
           address="127.0.0.1"
           protocol="org.apache.coyote.http11.Http11NioProtocol" />
~~~

With this configuration, clients from external machines typically cannot connect directly to the host's public IP on port 8080 because Tomcat does not bind that IP. However, do not treat loopback as a boundary against all attackers:

- Processes on the same host can reach loopback.
- A reverse proxy or compromised software on the same host can send requests.
- SSH port forwarding or proxy/namespace mechanisms can create access paths established by administrators.
- Containers and the host do not always share loopback; understand the exact network namespace.

Also, if Tomcat has another Connector bound to wildcard or a private IP, restricting **one** Connector to loopback does not mean every endpoint on the instance is protected.

## 7. Binding a private IP on a backend network

Suppose the proxy is at `10.20.10.20`, Tomcat at `10.20.10.5`, and database at `10.30.20.10`:

~~~text
Users
  |
  v
Proxy 10.20.10.20:443
  |
  | allow -> Tomcat 10.20.10.5:8080
  v
Tomcat 10.20.10.5:8080
  |
  | allow -> Database 10.30.20.10:5432
  v
Database 10.30.20.10:5432
~~~

Tomcat Connector:

~~~xml
<Connector port="8080"
           address="10.20.10.5"
           protocol="org.apache.coyote.http11.Http11NioProtocol" />
~~~

This configuration succeeds only if **`10.20.10.5` is actually assigned to an interface on the Tomcat host**. Mistyping the proxy's IP, an unassigned IP, or another host's IP can cause bind errors such as `Cannot assign requested address`.

A firewall is still required:

- Inbound: only the proxy may connect via TCP 8080 to Tomcat.
- Outbound from Tomcat: only required destinations, such as DB TCP 5432 and approved services.
- Database inbound: only from the application workload group, never open to the Internet.
- Management/JMX: only from authenticated management networks with separate monitoring.

A private IP does not prove network isolation; cloud routing, VPNs, or peering can make that IP reachable from multiple zones.

## 8. Is binding 0.0.0.0 and :: always wrong?

**No.** Wildcard binding is a reasonable technical choice in dynamic-routing environments such as containers or Pods with changing IPs. The real question is **whether network boundaries restrict paths to that listener**.

On a multi-interface VM, `0.0.0.0:8080` can cause the Connector to accept traffic on both public and private interfaces. If firewall rules are missing, the backend becomes unintentionally exposed.

In Kubernetes, Pods normally need to listen on the Pod IP or `0.0.0.0` so Services can connect; binding `127.0.0.1` allows access only from processes in the same Pod network namespace. This model relies on NetworkPolicies, Service types, and proper Ingress/Gateway configuration to ensure only permitted sources reach the Pod.

With IPv6, a `::` listener may behave as dual-stack on some platforms. Do not inspect IPv4 output alone; check IPv6 and OS settings affecting dual-stack sockets.

Policy should explain **why wildcard is required**, and document the firewall, security group, or NetworkPolicy layers compensating for the broader listening surface.

## 9. Distinguishing bind address from source ACLs

Two independent operations:

~~~text
Layer 1: Listener
  Tomcat binds 10.20.10.5:8080

Layer 2: Network policy
  Allow source 10.20.10.20 -> destination 10.20.10.5:8080
  Deny other sources       -> destination 10.20.10.5:8080
~~~

The `address` attribute **does not** restrict client sources. The primary mechanism for controlling source addresses is the host firewall, security group, subnet ACL, network policy, or a trusted proxy in front of the service.

You can add IP allow/deny controls via a Tomcat Valve or Filter at the HTTP layer; for example, `RemoteAddrValve` can use regex against the client address seen by Tomcat. However:

- Valves operate at the container layer after the TCP connection has already reached the process.
- Valve behavior can be affected by how Tomcat determines the remote address through a proxy.
- This is not a replacement for a network firewall, especially for non-HTTP services like JMX or AJP.
- The evaluation order of proxy-aware Valves and ACLs must be understood before using IP as an authorization condition.

A sound architecture blocks unauthorized traffic **before** connections reach the application.

## 10. Segmentation by role: public, application, data, and management

A common model divides the environment into tiers:

| Zone | Role | Expected inbound flows | Expected outbound flows |
|---|---|---|---|
| Public/edge | Reverse proxy, WAF, TLS termination | Client HTTPS 443 | To application backend |
| Application | Tomcat and application services | Only from edge or approved internal services | Required DB, cache, IAM, DNS/telemetry |
| Data | Database, message broker, cache | Only from approved application and admin services | Minimal per architecture |
| Management | Bastion, monitoring, JMX/SSH | Only from authenticated admin or monitoring | To management endpoints per authorization |

A Tomcat server serving HTTP and having management ports should not be configured naively as "if HTTP 8080 is open from the proxy, open JMX from every source on the proxy subnet too."

Proper segmentation also requires **egress controls**. If an application suffers SSRF or RCE, outbound rules restricting access to metadata endpoints, other databases, management networks, and sensitive services reduce blast radius.

Still, deny-all egress without dependency inventory can break DNS, OCSP/CRL, SSO, secret managers, telemetry, or business integrations. Design from actual flow inventories, not guesses.

## 11. Building a connection matrix before configuring

An illustrative matrix:

| Source | Destination | Protocol/port | Policy | Reason |
|---|---|---|---|---|
| Internet | Edge proxy | TCP 443 | Allow | Public HTTPS access |
| Internet | Tomcat | TCP 8080 | Deny | Prevent bypassing edge |
| Edge proxy | Tomcat | TCP 8080 | Allow | Internal HTTP backend |
| Tomcat | Database | TCP 5432 | Allow | PostgreSQL JDBC |
| Internet | Database | TCP 5432 | Deny | Keep database private |
| Monitoring network | Metrics endpoint | Dedicated port | Restricted allow | Metric collection |
| Internet | JMX/debug/AJP | Respective ports | Deny | Reduce attack surface |
| Admin network | SSH/Bastion | Per policy | Restricted allow | Controlled administration |

This is a sample table, not a rule that every app uses PostgreSQL or port 8080. A real system must record **source/destination CIDRs, owner, environment, review date, and authentication mechanism**.

The network matrix also aids regression testing: after firewall changes, verify not only that valid paths still work, but also that invalid paths remain denied.

## 12. Direct HTTPS vs. TLS termination at the proxy

Two architectures must be distinguished:

~~~text
A. TLS terminates at Tomcat:
Browser --- HTTPS:8443 ---> Tomcat

B. TLS terminates at the proxy:
Browser --- HTTPS:443 ---> Proxy --- HTTP:8080 ---> Tomcat
~~~

In model A, Tomcat must have an HTTPS Connector with an appropriate keystore, certificate, and TLS policy. The listener may bind a public or private IP depending on topology, yet still requires a firewall, port restrictions, and TLS hardening.

In model B, **Tomcat does not directly see TLS from the browser**. The proxy owns the outer certificate/cipher policy; the HTTP backend must be segmented and direct access blocked. If the proxy–Tomcat hop crosses an untrusted network or policy mandates end-to-end encryption, use backend HTTPS/mTLS with proper certificate verification.

**Do not treat private HTTP as inherently secure.** Acceptability depends on threat model, infrastructure, observability, and compliance requirements. Also configure Tomcat to recognize the original scheme/host from trusted proxies so it does not generate redirects or cookies lacking security attributes.

## 13. Forwarded headers and trust boundaries

Proxies may send headers such as:

~~~http
X-Forwarded-For: 203.0.113.24
X-Forwarded-Proto: https
X-Forwarded-Host: shop.example.com
~~~

The IP `203.0.113.24` is a documentation example address, not a real user.

These headers **can be forged by clients** unless the proxy strips/overwrites incoming headers and Tomcat trusts values only from designated proxies. If misconfigured, the application can trust a spoofed remote IP, generate insecure redirects, or log incorrect sources.

In Tomcat, `RemoteIpValve` is a mechanism supporting forwarded headers from trusted proxies. Conceptual example:

~~~xml
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       internalProxies="10\.20\.10\.\d+"
       remoteIpHeader="x-forwarded-for"
       protocolHeader="x-forwarded-proto"
       hostHeader="x-forwarded-host" />
~~~

`internalProxies` is a **regular expression matching proxy addresses**, not a CIDR string. The expression above only illustrates a proxy IP range; adjust it for real infrastructure and verify syntax/compatibility with your Tomcat version.

Protection workflow:

1. Firewall allows only trusted proxies to call the backend.
2. Proxy strips or overwrites untrusted forwarded headers sent by clients.
3. Tomcat accepts proxy metadata only from permitted sources.
4. Application uses `request.getScheme()`, `isSecure()`, and `getServerName()` appropriately after configuration.
5. Test with requests from both permitted and blocked sources.

Do not replace step 1 with `RemoteIpValve` alone; it does not block TCP sockets from other sources.

## 14. AJP Connector and network restrictions

AJP is a communication protocol between AJP-capable proxies and Tomcat, traditionally using port 8009. It is **not a public web protocol for browsers**.

If AJP is unused, **do not configure/enable an AJP Connector**. If used, enforce at minimum:

- Bind to loopback or a private backend network IP.
- Permit only specific AJP proxies through the firewall.
- Configure a secret via the `secretRequired`/`secret` mechanism supported by your Tomcat version and manage the secret securely.
- Control allowed request attributes passed over AJP per Connector/version policy.
- Monitor logs and update Tomcat when related security patches are released.

Illustrative example:

~~~xml
<Connector port="8009"
           address="10.20.10.5"
           protocol="AJP/1.3"
           secretRequired="true"
           secret="REPLACE_WITH_SECRET" />
~~~

**Do not use `REPLACE_WITH_SECRET` as a real value.** Inject the secret via controlled configuration management, protect the file, restrict read/write access, and check proxy support.

Enabling AJP on a wildcard IP can expose an internal protocol to untrusted clients, creating high risk especially when firewalls are missing or legacy Connector settings are used. Use AJP only when the architecture truly requires it; HTTP/HTTPS reverse proxying is generally simpler at protocol boundaries.

## 15. Tomcat's shutdown port is not an HTTP Connector

Some traditional Tomcat configurations include:

~~~xml
<Server port="8005" shutdown="SHUTDOWN">
    <!-- Services and Connectors -->
</Server>
~~~

This is the Server's **shutdown listener**, not an HTTP/AJP Connector. Default settings, binding behavior, and stop mechanisms depend on the version and `server.xml` in use. Do not assume port 8005 is secured simply because Connector 8080 binds loopback.

If the shutdown port is not needed, disable it via Tomcat's supported mechanism:

~~~xml
<Server port="-1">
    <!-- Services and Connectors -->
</Server>
~~~

When disabling the shutdown port, scripts sending shutdown commands over that port will no longer work as before. Service stopping must use an appropriate signal/process manager (systemd, Windows Service, container runtime), with a graceful shutdown timeout and verification.

If the shutdown port remains in use, tightly restrict its address/network path, config permissions, and admin workflow. Never expose a process-control interface to a network relying solely on the shutdown command string as authentication.

## 16. JMX, remote debugging, and non-Connector ports

Not every listening socket in the Tomcat JVM originates from a `<Connector>` in `server.xml`. Other sources include:

- **JMX/RMI remote management** configured via JVM flags.
- **JDWP remote debugging** if the JVM starts with debug options.
- Monitoring agents, profilers, APMs, or exporters with their own listeners.
- Applications opening their own `ServerSocket`/Netty/gRPC endpoints inside the same JVM.
- Health/metrics services running outside Tomcat on the same host.

For instance, an operator may have no AJP, bind HTTP to loopback, yet still enable `-agentlib:jdwp=transport=dt_socket,server=y,...` on a wildcard address. The JVM then retains a debug channel posing severe risk if accessed without authorization.

JMX/RMI may use separate registry and service ports; NAT/firewalls complicate configuration. If remote JMX is needed, enforce TLS/auth, binding/network controls, and secure administrative access. Never open JMX or JDWP publicly for troubleshooting convenience.

**Hardening must inventory all TCP/UDP listeners on the host/container**, not just `<Connector>` entries in `server.xml`.

## 17. Protecting Tomcat Manager and Host Manager

Management applications such as `/manager` or `/host-manager`, if deployed, are sensitive surfaces because they can deploy, undeploy, or control application resources.

Good practices:

1. If unused, remove or do not deploy management web applications.
2. If strictly required, place behind a dedicated management path, VPN/bastion, or authenticated reverse proxy.
3. Restrict source IPs via network ACLs and optionally add an appropriate Valve on the management app.
4. Use dedicated accounts, minimal roles, strong passwords, and MFA on the management gateway when possible.
5. Monitor access, deploy operations, and login failures.

Merely hiding `/manager` under a different URL path is not sufficient security. If the app remains present and reachable from untrusted zones, renaming the path does not replace authentication, authorization, and network controls.

A subtle point: protecting Manager with an HTTP Valve inside the web app does not protect JMX/AJP/debug ports. Each listener needs its own policy.

## 18. Containers and Docker port publishing

When running Tomcat in Docker, consider at least three layers:

~~~text
Internet/Host interface
       |
       | Docker published host port
       v
Docker network / bridge / NAT
       |
       v
Container IP + Tomcat listener
~~~

Suppose Tomcat inside the container binds `0.0.0.0:8080`. You can publish the port only on the **host's** loopback:

~~~bash
docker run --rm \
  -p 127.0.0.1:8080:8080 \
  your-approved-tomcat-image
~~~

This is an example of **host port publishing**, not Connector configuration. It lets processes on the host connect via host loopback per Docker's mechanism without intentionally exposing the port on all host interfaces.

Caveats:

- Container `127.0.0.1` is not host `127.0.0.1`.
- If Tomcat binds only `127.0.0.1` **inside the container**, connections from the Docker bridge to the container IP cannot reach it.
- `-p 8080:8080` often makes the host port accessible across multiple interfaces depending on Docker and system configuration; verify empirically.
- Docker networking and firewalls have multiple modes; do not assume the host frontend firewall controls every NAT path identically.
- Containers on the same network may have different reachability than external host clients.

Do not deploy a new image or port to production using sample commands; use approved artifacts and verify rootless mode, NAT behavior, and actual network policies.

## 19. Kubernetes: Ingress, Service, and NetworkPolicy

In Kubernetes, a Tomcat Pod typically listens on a container port such as 8080. Traffic from a Service reaches the Pod via the Pod IP, so binding `127.0.0.1` inside the container is usually unsuitable if other Pods must connect.

Topology:

~~~text
Internet
   |
   v
Ingress / Gateway :443
   |
   v
ClusterIP Service :8080
   |
   v
Pod Tomcat :8080
   |
   v
Database Service :5432
~~~

Distinct components:

- **Ingress/Gateway:** routes public or internal HTTP/TLS.
- **Service type:** governs how the service is exposed (`ClusterIP`, `NodePort`, `LoadBalancer`, etc.).
- **NetworkPolicy:** expresses allowed Pod ingress/egress flows by labels, namespaces, `ipBlock`, and ports, if enforced by the CNI.
- **Pod security/host networking:** affects the network namespace and exposure surface.

Conceptual NetworkPolicy allowing Pods labeled `app=edge-proxy` in the matching namespace to call Tomcat 8080:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-proxy-to-tomcat
spec:
  podSelector:
    matchLabels:
      app: tomcat
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              app: edge-proxy
      ports:
        - protocol: TCP
          port: 8080
~~~

This is a minimal example. A `podSelector` under `from` selects Pods in the **same namespace** as the NetworkPolicy by default; if the proxy runs in another namespace, pair `namespaceSelector` with `podSelector` appropriately. NetworkPolicies take effect only if the deployed CNI supports them and the cluster is configured properly. An ingress-only policy does not restrict egress.

Also check Service types and unintended `NodePort`/`LoadBalancer` ports. Even with a correct NetworkPolicy, an unexpectedly exposed Service can still create risk depending on infrastructure and implementation.

## 20. IPv6, dual stack, and overlooked paths

A common hardening mistake is checking IPv4 only:

~~~text
0.0.0.0:8080  -> IPv4 wildcard
[::]:8080     -> IPv6 wildcard
127.0.0.1    -> IPv4 loopback
::1          -> IPv6 loopback
~~~

If the host has a public IPv6 address and Tomcat binds `::`, operators may accidentally expose the port over IPv6 even though the IPv4 firewall blocks it. Conversely, clients connecting to `localhost` may prefer `::1` while the Connector binds only `127.0.0.1`, causing confusing connection errors.

Points to check:

- Does the IPv6 interface have any public or ULA addresses?
- Is the listener IPv4-only, IPv6-only, or dual-stack?
- Does the host firewall have matching policies for both IPv4 and IPv6?
- Do reverse proxy/backend connections use DNS AAAA records and IPv6 routing?
- Do health check clients call `localhost`, `127.0.0.1`, or `::1`?

Do not assume wildcards `0.0.0.0` and `::` behave identically across all OSes. Inspect actual sockets with OS tools and test connections from relevant sources.

## 21. Inspecting listeners on Linux

On a Linux host with process inspection privileges, use read-only commands:

~~~bash
ss -ltnp
ss -ltnp '( sport = :8080 or sport = :8009 )'
~~~

With `ss -ltnp`:

- `LISTEN` is the server socket state.
- `Local Address:Port` shows the bound IP/port.
- Process info may require administrative privileges to display completely.
- Do not infer all network policy from a single listener line; external firewalls/NAT still apply.

Inspect local interfaces and routes:

~~~bash
ip -brief addr
ip route
ip -6 route
~~~

To inspect active firewall policies, use **read-only** commands as appropriate:

~~~bash
sudo nft list ruleset
sudo iptables -S
sudo ip6tables -S
~~~

Systems may use `nftables`, `iptables`, `firewalld`, `ufw`, or cloud/security group rules; not all commands will be present everywhere. Never rush firewall edits from a remote SSH session: untested changes can lock out management access.

When seeing `127.0.0.1:8080`, also test from proxies/other hosts to verify the intended path. When seeing `0.0.0.0:8080`, verify policies blocking unauthorized sources.

## 22. Inspecting listeners on Windows

Tomcat may also run as a Windows service. Use PowerShell to view listening TCP ports:

~~~powershell
Get-NetTCPConnection -State Listen |
  Where-Object { $_.LocalPort -in @(8080, 8009, 8443) } |
  Select-Object LocalAddress, LocalPort, OwningProcess
~~~

Look up the corresponding process:

~~~powershell
Get-Process -Id <PID>
~~~

`<PID>` is a placeholder; replace it with the process ID from `OwningProcess`. PowerShell may require appropriate privileges to view full details.

To test connectivity from an **authorized** machine:

~~~powershell
Test-NetConnection -ComputerName tomcat.internal.example -Port 8080
~~~

If the command fails to connect, distinguish the cause: firewall deny, missing route, wrong bound interface, listener down, or DNS error. Do not use a successful `Test-NetConnection` to conclude the Connector is TLS-protected or that an API enforces authentication.

Windows Defender Firewall, enterprise policies, and cloud NSGs can all govern reachability. Verify the entire path, not just `LocalAddress`.

## 23. Testing reachability by source and destination

A thorough test suite validates **paths that must work** and **paths that must be blocked**.

| Test source | Destination | Expected |
|---|---|---|
| Authorized reverse proxy | Tomcat private IP:8080 | TCP and HTTP succeed per app behavior |
| Internet client host | Tomcat backend:8080 | Cannot connect directly |
| Host in unapproved subnet | Tomcat backend:8080 | Blocked |
| Authorized bastion/monitoring | Protected management endpoint | Accessible per authorization |
| Internet host | AJP/JMX/JDWP/shutdown | Unreachable |
| Tomcat | Required DB/service | Connects on expected port |
| Tomcat | Other DBs or off-duty networks | Blocked by egress policy |

Example HTTP check from an authorized source:

~~~bash
curl -i --connect-timeout 3 \
  http://10.20.10.5:8080/shop/health
~~~

If Tomcat Host routing requires a specific hostname:

~~~bash
curl -i --connect-timeout 3 \
  -H 'Host: shop.example.com' \
  http://10.20.10.5:8080/shop/health
~~~

**HTTP 403/404 indicates at least an HTTP server was reached**, not proof that a firewall blocked the socket. Conversely, timeouts or connection refused do not prove policy correctness either: the service might be down or routing broken. Combine reachability tests, listener state, and firewall/Connector logs for diagnosis.

Test only sources/destinations you operate or are authorized to test. Never run broad port scans outside authorized system scope.

## 24. Diagnosing errors when changing bind addresses

| Symptom | Possible cause | How to investigate |
|---|---|---|
| Tomcat fails to start, bind error | IP address does not belong to host, port in use, or insufficient privilege | Check Catalina logs, interface addresses, `ss`/`Get-NetTCPConnection` |
| Proxy returns 502/503 after binding localhost | Proxy on another machine/container cannot reach Tomcat's loopback | Verify network namespace and backend address |
| IPv4 works, IPv6 fails | Connector/firewall configured for only one IP family | Check `127.0.0.1` and `::1`, IPv6 listener/routing |
| Backend still publicly reachable despite address edit | Second Connector exists, NAT forwarding, or wrong `CATALINA_BASE` edited | Inventory all listeners and exact instance |
| App runs in Docker but host port unreachable | Tomcat binds loopback inside container | Check container listener, `docker port`, publishing, and networks |
| Pod receives no Service traffic | Binds loopback only or wrong selector/NetworkPolicy | Check Pod IP, EndpointSlice, Service, and CNI policy |
| JMX still open on public IP | JMX is a JVM listener separate from Connector | Check JVM flags, JMX/RMI ports, and firewall |
| Manager returns HTTP 200 from unauthorized network | Missing ACL/Valve or network controls | Check actual source, auth, and proxy |
| Redirects turn into HTTP behind proxy | Forwarded headers/`RemoteIpValve` not properly configured | Check scheme, trusted proxies, `Host` |
| AJP connection fails after hardening | Secret mismatch, proxy IP not allowed, or non-existent address | Inspect AJP config/secret/firewall and logs |
| DB connection times out after egress deny | Missing allow for DB/port, DNS, or route | Trace dependency matrix and flow logs |
| Only one node works | Hardcoded IP from another node or mismatched security group | Inspect manifests, interfaces, and per-node config |

Investigation order should be **right process/instance → listening IP/port → namespace/interface → route/NAT → firewall/network policy → TLS/proxy → HTTP Host/Context → Servlet**. Layer-by-layer debugging avoids changing application code when the root issue is network-level.

## 25. Risks of hardcoding private IPs

An address like `10.20.10.5` may be stable on a traditional VM yet change when:

- The VM is recreated or NICs are replaced.
- A container/Pod receives a new IP.
- Failover moves the service to another node.
- Staging and production environments use different subnets.
- One deployment runs multiple replicas sharing the same configuration file.

If a Connector binds an IP **not present on the host**, the server may fail to start. Choose the binding policy to match infrastructure lifecycle:

- Stable VMs with clear backend interfaces: bind specific private IP alongside firewall ACLs.
- Dynamic Pod/container IPs: bind appropriate interface/wildcard within the namespace and use NetworkPolicy/security groups/Services to restrict reachability.
- Local reverse proxy: loopback if sharing the namespace, avoiding dynamic IP dependencies.

Do not embed a node's IP inside a WAR so the app decides its own Listener; Connectors belong to Tomcat instance configuration. Separate infrastructure config from business artifacts and manage it via controlled pipelines, templates, or config/secret systems.

## 26. Change plan and rollback

Because bind address directly affects reachability, a minor typo in `server.xml` can cause a complete outage.

Recommended process:

1. Inventory every JVM, host, and container listener; record ports/IPs, owners, and network requirements.
2. Diagram request paths and the source–destination matrix.
3. Choose target bindings/ACLs, verifying addresses exist on the host and proxies can reach them.
4. Back up instance configs and record the corresponding commit/release.
5. Test in staging with identical topology, including IPv6 and health checkers.
6. In multi-node setups, drain one node from the load balancer and update a canary.
7. Restart/redeploy using the Tomcat/service manager-supported method; watch for bind errors.
8. Test both permitted **and** denied connections; inspect HTTP responses and logs.
9. Return the canary to the pool after readiness passes; monitor 4xx/5xx and latency.
10. Expand rolling rollout, recording final config/flow test results upon completion.

The rollback plan must specify how to **restore previous addresses/ports** and preserve management access if the proxy cannot reach the backend. When altering remote firewalls, maintain an independent console/bastion or platform-supported timed rollback to avoid locking yourself out.

Do not simultaneously change bind addresses, DNS, certificates, firewalls, proxies, and replica counts without isolating causes during testing. Separating changes makes diagnosis and rollback safer.

## 27. Monitoring service exposure

Do not check listeners only once at install time. Monitor changes over time:

- Listening IP:port sockets and process owners.
- Whether firewall/security group/network policy rules changed outside planned changes.
- Public endpoints tested from authorized probing zones.
- Direct backend HTTP access bypassing the proxy (where it ought to be blocked).
- Unexpected AJP/JMX/debug connection attempts.
- Configuration change events, restarts, and bind errors.
- Cross-node consistency (configuration drift).
- Unusual outbound paths from application processes.

An effective inventory ties every listener to **service name, purpose, owner, environment, sensitivity, and allowed source set**. If a new socket appears from an APM library, Java agent, or debug option, operations must have a review workflow before accepting it as normal.

## 28. Common misconceptions

**"Binding a private IP prevents Internet access."** Not necessarily. VPNs, NAT, peering, load balancers, or routes can expose private IPs. Verify actual security groups/firewalls.

**"Exposing only 8080 through the proxy secures all Tomcat endpoints."** Insufficient. AJP, JMX, debug, shutdown, and non-Connector services can have separate ports.

**"Binding 127.0.0.1 in Docker means the host only exposes localhost."** Wrong about network namespaces. Container loopback differs from host loopback; inspect host port publishing and container listeners separately.

**"`RemoteIpValve` blocks clients bypassing the proxy."** No. It processes forwarded client IP/protocol metadata per trust configuration; blocking direct connections is the job of network controls.

**"Firewalls block it, so authentication isn't needed."** No. When an in-network workload is compromised or firewall policies shift, authentication/authorization and TLS remain essential defenses.

**"Disabling `autoDeploy` or changing context paths is network hardening."** No. Those are application deployment/routing policies and do not replace bind addresses or ACLs.

**"Testing HTTP 200 through the proxy is enough."** No. Run negative tests from unauthorized sources and verify all interfaces, IP families, Connectors, and management ports.

## 29. Pre-production hardening checklist

**Connectors and system**

- Confirmed exact `CATALINA_BASE`, `server.xml`, Service/Connectors, and JVM process.
- Only needed Connectors enabled, with addresses/ports suited to topology.
- Avoided wildcards on multi-interface hosts without corresponding network policies.
- Checked both IPv4 and IPv6; did not overlook dual-stack listeners.
- Disabled AJP and shutdown port if unused, via Tomcat-supported mechanisms.
- Protected JMX, JDWP/debug, and metrics listeners outside Connector config.
- Restricted Tomcat Manager/Host Manager or omitted if unneeded.

**Network and proxy**

- Defined source–destination–port matrix, applying deny-by-default where appropriate.
- Firewalls/security groups permit only edge proxies to reach backend HTTP/HTTPS.
- Segmented data and management networks; controlled required egress as well.
- When terminating TLS at proxy, blocked bypass and trusted forwarded headers only from trusted sources.
- In containers/Kubernetes, checked host port publishing, Service type, and CNI-enforced NetworkPolicies.
- Verified access from permitted **and** blocked sources.

**Operations**

- Versioned configurations, reviewed firewall/bind changes, and prepared rollback.
- Used canary/rolling updates to minimize impact when changing listeners.
- Monitored socket inventory, configuration drift, and anomalous access.
- Checked logs on Tomcat bind failures, avoiding misdiagnosing them as Java app bugs.
- Periodically reviewed open ports and obsolete network exceptions.

## 30. Conclusion

Restricting listen addresses is a concrete hardening step that reduces the connection surface of Apache Tomcat. However, a Connector's `address` controls only **the local destination IP the process binds**, not the list of permitted clients. Real protection combines proper binding, firewalls/ACLs, network segmentation, protocol security, and application authentication.

In production, account for HTTP/HTTPS, AJP, shutdown, JMX, remote debug, container/Kubernetes networking, and reverse proxies alike. A well-hardened Tomcat instance is one where **every listener is inventoried, every connection path is approved, every sensitive endpoint has layered protections, and every change is tested on both allow and deny paths**.
