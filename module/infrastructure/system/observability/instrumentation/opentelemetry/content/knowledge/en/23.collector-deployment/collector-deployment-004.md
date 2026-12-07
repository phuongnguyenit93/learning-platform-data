# Choosing Listening Endpoints and Limiting Network Exposure

OpenTelemetry Collector receives telemetry via receivers, where OTLP commonly uses two protocols: gRPC and HTTP. Each protocol listens on an IP address and port. This address determines which machines or processes can open connections to Collector, making endpoint configuration part of network and security design.

Distinguish between the **receiver listening address** and the **exporter target address**. The receiver endpoint is where applications connect to Collector; the exporter endpoint is where Collector connects to the backend. This lesson focuses on receiver endpoints, choosing bind addresses by deployment topology, and restricting access across hosts, containers, Kubernetes, and external networks.

## 1. What Does a Listening Endpoint Consist Of?

A TCP endpoint typically has the form:

~~~text
<bind-address>:<port>
~~~

- Bind address specifies the interface or group of interfaces on which the process accepts connections.
- Port specifies the TCP socket used by the receiver.
- Protocol specifies how data is exchanged after the connection is established.

For OTLP, the common default ports are:

| Protocol | Common Port | Purpose |
|---|---:|---|
| OTLP gRPC | 4317 | Receive traces, metrics, and logs over gRPC |
| OTLP/HTTP | 4318 | Receive traces, metrics, and logs over HTTP/protobuf |

These are common conventions, not mandatory requirements. Collector can be configured with other ports; applications, Services, firewalls, and NetworkPolicies must align with the actual ports.

Example receiver configuration:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317
      http:
        endpoint: 127.0.0.1:4318
~~~

Collector only accepts connections on bound addresses. If an application sends to a hostname or IP not belonging to a listening interface, the connection may be refused or time out even though the port is declared in YAML.

### 1.1. Receiver Endpoint Is Not Exporter Endpoint

The two connection directions serve different roles:

~~~text
Java / Spring Boot
       |
       | OTLP export
       v
Collector receiver endpoint
       |
       | Collector pipeline
       v
Collector exporter endpoint
       |
       v
Trace / Metrics / Logs backend
~~~

For example:

- Application sends to `otel-collector.observability.svc:4317`.
- Collector receives on port `4317` on its Pod.
- Collector exports traces to `tempo.observability.svc:4317`.

Both endpoints may use port `4317`, yet they belong to two different processes and two separate connections. Do not use the backend exporter address to configure the Java Agent's endpoint environment variable.

## 2. Choosing a Bind Address

The bind address matters more than the mere presence of a port in the config file. Three common choices are loopback, wildcard, and a specific interface address.

| Bind Address | Listening Scope | When Appropriate |
|---|---|---|
| `127.0.0.1` | IPv4 loopback of the current network namespace | Application on the same host or in the same network namespace |
| `0.0.0.0` | All IPv4 interfaces of the network namespace | Collector needs to receive from other machines/containers/Pods over the network |
| Specific interface IP | Only the interface holding that address | Host has multiple NICs or interface restriction is needed |
| `::1` | IPv6 loopback | Application uses IPv6 in the same namespace |
| `::` | IPv6 wildcard; IPv4 acceptance behavior depends on OS/socket | Explicitly managed IPv6 environments |

### 2.1. Loopback: Receive Only from the Same Network Namespace

`127.0.0.1` and `::1` are loopback addresses. Connections to loopback do not traverse physical NICs and are not routed to other machines.

Use loopback when:

- Collector and the application run directly on the same host.
- Collector runs as a sidecar in the same Kubernetes Pod as the application.
- A local process needs to send telemetry to a local Collector agent.

Example:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317
~~~

A Java application can send to `http://127.0.0.1:4317` when using an OTLP gRPC endpoint with the matching exporter configuration. With the Java Agent, endpoint and protocol must match the enabled receiver.

Loopback narrows network exposure, but is only isolated at the network namespace boundary. Other processes inside the same namespace can still connect to loopback ports.

### 2.2. Wildcard: Receive on All Interfaces

`0.0.0.0` instructs the process to listen on all IPv4 interfaces in the current network namespace.

Use wildcard when Collector needs to accept connections from:

- Another container on the same Docker network.
- Another Pod through a Kubernetes Service.
- Another host or node within permitted networks.
- An internal load balancer or gateway forwarding connections to Pods.

Example:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318
~~~

Wildcard only determines where the socket listens. It **does not open firewalls automatically**, does not create routes, and does not grant access permissions. Even so, if a network path is open, any bound interface can become an ingress path into Collector. Therefore, pair wildcard binds with network policies at the host, container, or cluster level.

### 2.3. Binding to a Specific Interface

A host can have multiple interfaces: management network, application network, storage network, and public network. If Collector only needs to receive from the application network, bind to the private IP address of that interface.

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 10.20.4.15:4317
~~~

Replace the example address with the actual IP assigned to the machine running Collector. If the IP changes at boot or via DHCP renewal, Collector may fail to bind. In dynamic environments like Kubernetes, it is generally better to use Pod interfaces and Services with NetworkPolicy rather than hard-coding Pod IPs.

### 2.4. IPv4 and IPv6

If infrastructure supports IPv6, determine whether receivers listen on IPv4, IPv6, or both. `::` is the IPv6 wildcard, though whether this socket also accepts IPv4-mapped connections depends on OS and socket settings.

Do not assume `::` is always equivalent to `0.0.0.0`. Verify actual sockets and IPv4/IPv6 network paths separately. For literal IPv6 endpoints, the address is placed in brackets when paired with a port, such as `[2001:db8::15]:4317`.

## 3. Choosing Endpoints by Deployment Topology

No single bind address suits all environments. Start from where the application and Collector sit, then determine their network namespaces and the connection path between them.

| Topology | Typical Bind Address | Connectivity Scope |
|---|---|---|
| Application and Collector on the same host | `127.0.0.1` | Local processes on the host |
| Collector sidecar in the same Pod | `127.0.0.1` | Containers within the same Pod network namespace |
| Collector agent receiving from multiple Pods on a node | `0.0.0.0` or specific node interface | Sources permitted by the node network |
| Collector gateway in Kubernetes | `0.0.0.0` inside Pod | Permitted Pods/services over cluster network |
| Collector receiving over a private network between VMs | Private interface IP or wildcard with firewall | Hosts on permitted networks |
| Public Collector ingress | Only with clear need, behind a protective gateway | Authenticated and restricted clients |

### 3.1. Same Host

When a Spring Boot application and Collector run as two processes on the same virtual machine, loopback configuration is usually sufficient:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317
~~~

The application sends to `127.0.0.1:4317`. There is no need to publish ports to the network if no agents or applications on other hosts need to connect.

If Collector runs inside a container while the application runs directly on the host, loopback inside the container is not the host's loopback. In that case, design port publishing or another network path with appropriate access restrictions.

### 3.2. Sidecar in Kubernetes

Containers in the same Pod share a network namespace. The application and Collector sidecar can communicate over loopback:

~~~text
Pod checkout
+------------------------------------+
| Shared Pod network namespace      |
|                                    |
| Spring Boot                        |
|     | 127.0.0.1:4317               |
|     v                              |
| Collector sidecar                  |
|     OTLP receiver                  |
+------------------------------------+
~~~

Receiver configuration:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317
~~~

The application uses endpoint `http://127.0.0.1:4317` with protocol `grpc`. If only gRPC is used, do not enable OTLP/HTTP. Reducing unused listeners shrinks the attack surface.

Loopback inside a Pod remains accessible to every container in that Pod. Do not treat a sidecar container as an absolute security boundary against the application container or helper containers.

### 3.3. Collector Agent Receiving Telemetry from Multiple Pods

A Collector agent deployed as a DaemonSet can receive telemetry from other Pods on the same node or across the cluster. In that case, the agent's loopback is insufficient for other Pods to connect.

Collector usually needs to bind to the Pod interface:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318
~~~

Then configure the access path via the appropriate Service or node address. Do not assume `hostPort` or `hostNetwork` is mandatory; they alter scope and routing behavior, so use them only when the topology truly requires them.

### 3.4. Collector Gateway in Kubernetes

Gateways typically receive data from multiple namespaces or applications. The Pod must bind on its Pod network interface; a Kubernetes Service provides a stable address for clients.

Example internal Service:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: otel-collector
  namespace: observability
spec:
  type: ClusterIP
  selector:
    app: otel-collector
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: 4317
      protocol: TCP
    - name: otlp-http
      port: 4318
      targetPort: 4318
      protocol: TCP
~~~

A `ClusterIP` Service provides an internal cluster address. Applications can use DNS such as `otel-collector.observability.svc:4317` to connect to the gRPC receiver.

`containerPort` in a Deployment only documents the container port the workload expects to use; that declaration neither opens a listener nor restricts access. The receiver must actually bind the right address, the Service must point to the right `targetPort`, and NetworkPolicy must permit the required traffic.

## 4. Limiting Published Ports on Docker

Docker involves multiple address layers: the bind address inside the container, the published host address, and the network between containers. Both sides must be configured properly.

### 4.1. Application and Collector on the Same Docker Network

Containers on the same user-defined bridge network can connect using service/container DNS. Collector needs to listen on the container interface:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
~~~

In Compose, the application can send to hostname `otel-collector:4317`. There is no need to publish ports to the host if no client outside the Docker network needs to connect.

Abbreviated structure example:

~~~yaml
services:
  app:
    image: example/checkout:latest
    environment:
      OTEL_EXPORTER_OTLP_ENDPOINT: http://otel-collector:4317
      OTEL_EXPORTER_OTLP_PROTOCOL: grpc
    networks: [telemetry]

  otel-collector:
    image: otel/opentelemetry-collector:latest
    command: ["--config=/etc/otelcol/config.yaml"]
    volumes:
      - ./collector.yaml:/etc/otelcol/config.yaml:ro
    networks: [telemetry]

networks:
  telemetry:
    driver: bridge
~~~

Image names and command configurations depend on the Collector distribution in use. The key point is that both services share a network and the application calls the service name.

### 4.2. Publishing Only to Host Loopback

If local tools on the host need access to the Collector container, publish only to host loopback:

~~~yaml
services:
  otel-collector:
    ports:
      - "127.0.0.1:4317:4317"
      - "127.0.0.1:4318:4318"
~~~

This port mapping restricts the published host listener to IPv4 loopback. Containers on the same Docker network can still reach container ports directly by service name.

### 4.3. Publishing on All Host Interfaces

A configuration like the following usually publishes the port on all host interfaces:

~~~yaml
ports:
  - "4317:4317"
~~~

This can make Collector reachable from external networks if firewalls and routes permit. Do not use this configuration out of habit when only internal inter-container communication is needed.

`expose` in Compose is not a firewall rule and does not replace restricting port publishing. Verify actual Docker host port mappings, host firewalls, and cloud security groups.

## 5. Restricting Access in Kubernetes

A Kubernetes Service creates a routing path to Pods, but does not replace source connection access controls. For a Collector serving only internal applications, prefer `ClusterIP` and restrict ingress with NetworkPolicy.

Example policy allowing only checkout Pods from namespace `checkout` to connect to Collector in namespace `observability`:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-checkout-to-otel
  namespace: observability
spec:
  podSelector:
    matchLabels:
      app: otel-collector
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: checkout
          podSelector:
            matchLabels:
              app: checkout
      ports:
        - protocol: TCP
          port: 4317
~~~

In the example, only OTLP gRPC port `4317` is allowed. If applications use OTLP/HTTP, add port `4318` only when actually needed. Combined `namespaceSelector` and `podSelector` in the same peer entry restrict sources by both namespace and application label simultaneously.

NetworkPolicy only takes effect if the cluster's CNI plugin enforces it. Verify the policy actually blocks unauthorized sources. Also check egress policies on the application side and ingress policies on the Collector side if the cluster uses default-deny.

### 5.1. Avoid Exposing Services Externally Unless Needed

For internal telemetry, `ClusterIP` is usually the right choice. `NodePort` and `LoadBalancer` can expose endpoints at the node scope or outside the cluster depending on infrastructure.

Use external Service types only when there is a clear use case, such as agents on a separate private network sending telemetry into a gateway. In that case, establish:

- Private networking or VPN between sources and the cluster.
- Firewalls/security groups allowing only known sources.
- TLS and client authentication.
- Rate limits, quotas, and request size limits.
- Procedures for rotating certificates and credentials.

Do not treat hard-to-guess Service addresses or internal DNS as authentication.

## 6. Protecting Receivers When Network Ingestion Is Required

Binding to `0.0.0.0` is normal for a Collector gateway inside a container or Pod, but network paths must be restricted. Layers of defense to combine include:

1. **Network segmentation:** place Collector in a dedicated observability subnet or namespace.
2. **Firewall/NetworkPolicy:** allow only approved application or gateway sources.
3. **TLS:** encrypt data in transit and verify server identity.
4. **Client authentication:** use mTLS or an appropriate authenticator when client verification is needed.
5. **Rate limits and resource limits:** control traffic, request size, batches, and memory.
6. **Telemetry hygiene:** avoid writing secrets or sensitive payloads into attributes/bodies.

Do not enable unauthenticated OTLP listeners on public interfaces. Traces, metrics, and logs can contain service names, routes, exceptions, environment details, and operational metadata; unauthorized telemetry ingestion can leak information or exhaust Collector resources.

### 6.1. TLS on the OTLP Receiver

Example server certificate configuration for OTLP gRPC:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        tls:
          cert_file: /etc/otel/certs/server.crt
          key_file: /etc/otel/certs/server.key
~~~

If using OTLP/HTTP, configure TLS correspondingly under `http`:

~~~yaml
receivers:
  otlp:
    protocols:
      http:
        endpoint: 0.0.0.0:4318
        tls:
          cert_file: /etc/otel/certs/server.crt
          key_file: /etc/otel/certs/server.key
~~~

The certificate must contain a SAN matching the hostname applications use to connect. Certificate and private key files must exist in Collector's filesystem with proper read permissions and be provisioned via the platform's secret mechanism.

If TLS terminates at an ingress or load balancer, the leg from that gateway to Collector must still be restricted within a trusted network. Consider internal TLS or mTLS based on security requirements.

### 6.2. Client Authentication

A TLS server certificate helps clients verify Collector. If Collector needs to verify clients, use mTLS or an authenticator extension supported by your receiver and distribution.

With mTLS, the server must trust the CA issuing client certificates; clients must present valid certificates. With token-based authentication, configure the authenticator and extension according to supported components. Do not assume every Collector distribution includes the same authenticators.

TLS encrypts transit but does not by itself restrict which clients can send data if only a server certificate is configured. Combine client authentication with network restrictions when endpoints serve multiple sources.

### 6.3. Limiting Traffic and Payload Size

An endpoint can be overwhelmed by buggy applications, misconfigured retries, or unwanted sources. Manage:

- Concurrent connections and send rates.
- Request/batch sizes accepted by receivers.
- Memory limiter and batch processor.
- Container CPU/memory requests and limits.
- Queues and backpressure in pipelines.
- Quotas at the gateway or load balancer if present.

Ingress limits do not replace Collector's internal memory limiter. Conversely, the memory limiter does not authenticate senders. Each layer mitigates a different category of risk.

## 7. Do Not Confuse OTLP Listeners with Health Check and Debug Endpoints

Collector can open extra endpoints for health checks, pprof, or zPages. These endpoints are not OTLP receivers and serve different purposes.

| Endpoint | Purpose | Recommended Scope |
|---|---|---|
| OTLP gRPC `4317` | Ingest telemetry over gRPC | Authorized application sources only |
| OTLP/HTTP `4318` | Ingest telemetry over HTTP | Authorized application sources only |
| Health check (commonly `13133`) | Check whether Collector is alive/healthy | Internal probes or management network |
| pprof | Process profiling | Local or restricted management network |
| zPages | Internal Collector diagnostics | Local or restricted management network |

Health check and diagnostic ports can change by configuration/version. Do not expose diagnostic endpoints to the Internet. A passing health check also does not prove exporters are delivering data to backends.

Example keeping health check on loopback:

~~~yaml
extensions:
  health_check:
    endpoint: 127.0.0.1:13133

service:
  extensions: [health_check]
~~~

If Kubernetes liveness/readiness probes need to reach this endpoint from kubelet, design the bind address to match how probes connect in the deployment environment. Open to a broader interface only when needed, while still restricting access sources.

## 8. Configurations by Model

### 8.1. Local Development

Application and Collector run on the same machine:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317
      http:
        endpoint: 127.0.0.1:4318
~~~

The application only needs loopback connections. Do not publish or open ports to the LAN unless testing from another machine is required.

### 8.2. Internal Containers

Application and Collector run in two containers on the same Docker network:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
~~~

The application sends to service hostname `otel-collector:4317`. Publish host ports only if clients from the host or another network are needed; if publishing, restrict the host bind address.

### 8.3. Internal Kubernetes Gateway

Collector gateway receives from multiple Pods over `ClusterIP`:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318
~~~

Combine a `ClusterIP` Service, NetworkPolicy, appropriate TLS/authentication, and resource limits. Enable only protocols applications actually use.

### 8.4. Collector Receiving Over a Private Network

If applications reside on VMs or other clusters, Collector can bind to a private interface IP or wildcard inside a private subnet. Firewalls/security groups allow only defined source ranges. Use TLS and client authentication if the endpoint crosses trust boundaries.

Do not rely on internal-only DNS to consider an endpoint private. DNS only resolves addresses; routes and firewalls govern connectivity, while TLS/authentication verify communicating parties.

## 9. Java/Spring Boot Configuration Must Match the Receiver

The Java Agent or SDK exporter must send to the exact hostname, port, and protocol on which Collector listens.

Example application on the same host as Collector:

~~~bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://127.0.0.1:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
~~~

Example application in Docker Compose on the same network as Collector:

~~~bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
~~~

Example application in Kubernetes sending to the gateway Service:

~~~bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector.observability.svc:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
~~~

These are receiver endpoints. If using OTLP/HTTP, use port `4318` and protocol `http/protobuf`. If Collector requires TLS, the endpoint must use the matching scheme and trust configuration, and the application must have the necessary CA/client certificate or credentials.

### 9.1. Step-by-Step Checks When Connection Fails

Check in order:

1. Has the receiver enabled the protocol the application uses?
2. Is Collector bound to the right interface and port?
3. Is the application calling the right DNS/IP and port?
4. Do routes, firewalls, security groups, or NetworkPolicies permit traffic?
5. Do TLS hostname, CA, and client authentication match?
6. Do Service selectors and `targetPort` point to the right Pods?
7. Is Collector receiving requests and is the pipeline processing that signal?

A `connection refused` error usually indicates no listener exists at the destination address/port or the connection is actively rejected. Timeouts usually call for inspecting routes, firewalls, NetworkPolicies, and endpoint status. TLS handshake failures are a distinct class of issue requiring certificate and trust-chain inspection.

## 10. Verifying Listeners and Access Paths

YAML configuration states intent; verify actual sockets and network paths after Collector starts.

On Linux, inspect TCP listeners:

~~~bash
ss -lntp
~~~

You can filter for OTLP ports:

~~~bash
ss -lntp | grep -E ':4317|:4318'
~~~

The output helps distinguish listeners on `127.0.0.1`, `0.0.0.0`, `::1`, `::`, or a specific interface IP.

On Windows PowerShell:

~~~powershell
Get-NetTCPConnection -State Listen |
  Where-Object { $_.LocalPort -in 4317, 4318 }
~~~

From a client machine, test TCP connectivity:

~~~powershell
Test-NetConnection otel-collector.example.internal -Port 4317
~~~

A successful TCP check only proves a connection to the port can be opened. It does not prove gRPC/OTLP requests are valid, authentication succeeds, or Collector exports data to backends.

In Kubernetes, inspect Services and endpoints using cluster administration tools, and test from both a Pod in an allowed namespace/label and a disallowed Pod. The second test confirms NetworkPolicy is restricting unauthorized sources as intended.

## 11. Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Container app cannot connect to `127.0.0.1` of another Collector container | Loopback belongs to an isolated network namespace | Use service DNS on the Docker network or an intentionally shared namespace topology |
| Other Pods cannot connect to Collector | Receiver only binds loopback | Bind to the Pod interface and expose via an internal Service |
| Collector receives traffic from unintended networks | Wildcard bind combined with broad port publishing or wide firewall | Restrict by interface, firewall, NetworkPolicy, and authentication |
| Docker port exposed on LAN | Port mapping omits host loopback | Publish to `127.0.0.1` or omit publishing if unnecessary |
| Kubernetes Service has port but connection fails | Receiver not listening, wrong selector/`targetPort`, or policy blocks traffic | Inspect sockets, endpoints, and NetworkPolicy |
| `connection refused` | Wrong port or no listener at target address | Compare receiver endpoint and protocol |
| Connection timeout | Route, firewall, or policy blocks traffic | Trace network path from source to Pod/host |
| TLS handshake error | Mismatched CA, SAN, expiration, or client certificate | Verify trust chain and certificates |
| gRPC client hits HTTP listener | Protocol mismatch | Use matching gRPC or HTTP port/protocol |
| Health check works but telemetry never arrives | Health endpoint is separate from OTLP receiver | Check receivers and signal pipelines |
| Public endpoint overloaded | Missing network restrictions or rate controls | Narrow sources, use a gateway, and enforce resource limits |
| `containerPort` declared but unreachable | Metadata declaration does not open a socket | Configure receiver bind and verify process listeners |

## 12. Checklist for Choosing Endpoints and Limiting Exposure

- [ ] Identify whether application and Collector share a host, Pod, Docker network, or separate networks.
- [ ] Identify the network namespaces of the application and Collector.
- [ ] Enable only OTLP gRPC or OTLP/HTTP as needed.
- [ ] Choose loopback when clients share the same network namespace.
- [ ] Choose a specific interface or wildcard when receiving from other networks.
- [ ] Do not confuse `127.0.0.1` inside a container with the loopback of the host or another container.
- [ ] Distinguish receiver endpoints from exporter endpoints.
- [ ] Align ports, protocols, Service `targetPort`, and Java-side endpoints.
- [ ] Avoid publishing Docker ports on all interfaces when only local access is required.
- [ ] Prefer Kubernetes `ClusterIP` for internal gateways.
- [ ] Use NetworkPolicy, firewalls, or security groups to restrict sources.
- [ ] Enable TLS and client authentication when crossing trust boundaries.
- [ ] Keep health checks, pprof, and zPages on restricted management networks.
- [ ] Limit resources and traffic to protect Collector.
- [ ] Verify socket listeners and connectivity from both allowed and blocked sources.
- [ ] Confirm telemetry actually traverses the receiver and reaches backends.

## Conclusion

The listening endpoint defines which interfaces and ports Collector accepts connections on. Loopback fits when applications and Collector share a network namespace; wildcard or a specific interface IP is needed when receiving from other containers, Pods, or hosts. When widening the listening scope, restrict sources with internal Services, firewalls, NetworkPolicies, TLS, and proper authentication. Distinguishing receiver from exporter endpoints, inspecting real sockets, and testing from both allowed and blocked sources ensure Collector ingests telemetry cleanly for your topology without unintentionally expanding the network surface.
