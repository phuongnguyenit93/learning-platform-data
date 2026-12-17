# Listen Address, Endpoints, and Network Exposure Scope

## Objectives

Jaeger v2 receives traces over OpenTelemetry Protocol (OTLP), stores data via a storage backend, and provides querying through Jaeger Query/UI. For components to connect to one another, you must configure the right listen address, client endpoint, and permitted network exposure scope.

Three concepts are frequently confused:

- **Listen address:** the address and port the Jaeger process opens to accept connections.
- **Client endpoint:** the address an application or OpenTelemetry Collector uses to send traces to Jaeger.
- **Network exposure:** how container ports, Kubernetes Services, ingress, firewalls, and NetworkPolicy permit or restrict connections to the listener.

A receiver may open the right port yet applications still fail to send data if the client uses the wrong hostname or protocol. Conversely, a port mapping may exist while the process only binds to loopback inside the container, preventing connections from outside the container. This guide explains how to separate those layers, configure OTLP and Query endpoints, and verify access scope from a personal machine to Kubernetes.

After completing this, you will be able to:

- Identify common trace write and read ports in Jaeger v2.
- Configure OTLP gRPC/HTTP listeners using YAML.
- Distinguish receiver addresses from OpenTelemetry SDK exporter endpoints.
- Choose appropriate bind addresses and port publishing when running containers.
- Design Services, ingress, and NetworkPolicy for Jaeger on Kubernetes.
- Diagnose bind address, DNS, protocol, port mapping, and Query API access issues.

## Address Layers in a Connection

A connection from an application to Jaeger traverses multiple layers. For example, an application running on the host sends OTLP/HTTP to a Jaeger container:

```mermaid
flowchart LR
    A[Application on host] -->|http://localhost:4318| B[Host port 4318]
    B -->|Docker port mapping| C[Container port 4318]
    C --> D[OTLP HTTP listener 0.0.0.0:4318]
    D --> E[Jaeger traces pipeline]
```

The address `localhost:4318` on the application side is the host address. `0.0.0.0:4318` in the Jaeger configuration is the server-side bind address, meaning the listener accepts connections on the IPv4 interfaces of the network namespace. Docker port mapping forwards traffic from the host port to the container port. These three values serve three distinct roles and are not interchangeable.

| Term | Example | Where Configured | Meaning |
|---|---|---|---|
| Listen address | `0.0.0.0:4318` | Jaeger receiver YAML | Interface and port opened by the server |
| SDK endpoint | `http://localhost:4318` | OpenTelemetry SDK or environment variable | Destination to which the application sends data |
| Container port | `4318` | Container image or deployment config | Port of the process inside the container |
| Published host port | `127.0.0.1:4318:4318` | Docker `-p` | Forwards connections from host loopback to the container |
| Kubernetes Service port | `4318` | Service manifest | Stable port inside the cluster for clients to connect |

Check each layer along the packet path. No listener inside the container indicates a bind or Jaeger configuration error. Listener present but host cannot connect points to port publishing or firewall rules. Host can connect while an application in another container cannot indicates container DNS or networking issues; in that case `localhost` may be pointing to the wrong container.

## Commonly Used Jaeger v2 Ports

Jaeger supports trace-write and trace-read APIs. The default ports below can be changed via configuration.

| Port | Protocol | Purpose | Common Endpoint |
|---:|---|---|---|
| `4317` | gRPC | Receive OTLP traces | OTLP `ExportTraceServiceRequest` |
| `4318` | HTTP | Receive OTLP traces | `POST /v1/traces` |
| `16685` | gRPC | Query API | Jaeger Query gRPC service |
| `16686` | HTTP | Jaeger UI and Query HTTP API | UI at `/`, API at supported paths |
| `8888` | HTTP | Process/component metrics | `/metrics` |
| `13133` | HTTP | Health check if corresponding extension is enabled | `/status` |

In new environments, prefer OTLP `4317` or `4318` for applications sending traces. Legacy ports such as Jaeger Thrift UDP or compatibility APIs may exist depending on configuration, but should not be chosen as defaults for new instrumentation. Jaeger only stores traces; do not send metrics or logs over OTLP to Jaeger expecting them to be stored as traces.

Query HTTP `16686` typically serves both UI and API. Query gRPC `16685` serves compatible clients. Metrics and health check ports are operational endpoints; allow access only to required monitoring systems or probes. Do not expose every process port merely because it is listening.

## Configuring Listen Addresses in Jaeger v2

Jaeger v2 uses YAML in OpenTelemetry Collector format to configure receivers, processors, exporters, and extensions. Configuration is loaded from a file, for example:

```bash
jaeger --config config.yaml
```

The example below illustrates the OTLP receiver section:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318
```

`endpoint` here is the server bind address. `0.0.0.0` allows accepting connections across the IPv4 interfaces of Jaeger's runtime environment. Using `127.0.0.1` or `localhost` restricts the listener to loopback connections inside that network namespace. When Jaeger runs inside a container or pod and must accept traffic from other containers/pods, the listener typically needs to bind to an interface reachable from the external network, usually `0.0.0.0`.

Binding `0.0.0.0` does not automatically make the service accessible from the Internet. Reachability also depends on port publishing, Service type, ingress, routes, firewalls, and NetworkPolicy. That is why you can bind broadly inside a container while still restricting the host port to loopback or creating only a Kubernetes ClusterIP Service.

### Using Environment Variables in YAML

Jaeger v2 does not read configuration environment variables the way Jaeger v1 did. Instead, YAML supports environment variable interpolation. For example, setting the default hostname to `localhost`, while allowing it to switch to `0.0.0.0` in containers:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "${env:JAEGER_LISTEN_HOST:-localhost}:4317"
      http:
        endpoint: "${env:JAEGER_LISTEN_HOST:-localhost}:4318"
```

When running directly on a host machine, you can keep the `localhost` default. When running inside a container that needs connections from outside networks, set `JAEGER_LISTEN_HOST=0.0.0.0`. Environment variables only substitute values inside YAML; they do not replace the Jaeger v2 configuration file.

You can override some configuration values with `--set`, useful when using the built-in all-in-one configuration:

```bash
jaeger \
  --set=receivers.otlp.protocols.grpc.endpoint=0.0.0.0:4317 \
  --set=receivers.otlp.protocols.http.endpoint=0.0.0.0:4318
```

If using a dedicated configuration file, store listen addresses alongside other components in the file so they can be reviewed, version-controlled, and deployed reproducibly. Check sample configurations for the exact Jaeger version running because component names and configuration fields can change across releases.

## Listen Address of Jaeger Query

The query extension opens HTTP and gRPC servers to serve the UI and API. Example configuration snippet:

```yaml
extensions:
  jaeger_query:
    storage:
      traces: primary
    grpc:
      endpoint: 0.0.0.0:16685
    http:
      endpoint: 0.0.0.0:16686
```

In the example, `storage.traces` references the trace backend declared in `jaeger_storage`. The two `endpoint` fields define the Query API bind addresses. The extension must also be enabled in `service.extensions` together with the storage extension and other required extensions.

For local development environments, Query can bind to `127.0.0.1` so only clients on the same host can connect directly. When Query runs in a container or pod and must accept network connections, bind to an appropriate interface and restrict access scope at the Docker/Kubernetes or reverse proxy layer.

Query HTTP provides both the UI and trace-read API. Anyone with access to Query can read metadata, attributes, events, and operational details in traces. Treat port `16686` as sensitive internal data. Query gRPC `16685` is also a data-read path and requires equivalent protection if exposed to out-of-process clients.

## Distinguishing Server Endpoints from SDK Endpoints

The receiver's listen address lives in Jaeger configuration. The SDK endpoint lives in the application. Both values must point to the same network path, yet they often differ in hostname because client and server may reside in different network namespaces.

For example, an application running directly on the host sends OTLP/HTTP to the published port:

```bash
export OTEL_SERVICE_NAME=checkout
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
```

With the shared endpoint `OTEL_EXPORTER_OTLP_ENDPOINT`, the OTLP/HTTP exporter appends the signal path `/v1/traces` when sending traces. If configuring a traces-specific endpoint, use the exact endpoint format required by the SDK and you may need to specify `/v1/traces` explicitly. For OTLP/gRPC, use the gRPC endpoint on port `4317` and the corresponding SDK protocol.

If the application also runs in Docker Compose on the same network as Jaeger, the endpoint usually uses the service DNS name:

```bash
export OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger:4318
export OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
```

In Kubernetes, applications typically send to the Service DNS, e.g., `http://jaeger-collector.telemetry.svc.cluster.local:4318` if the Service and namespace are named accordingly. This is an example hostname; replace it with the cluster's actual Service name. Do not use `localhost` from an application in another pod to reach Jaeger because `localhost` points to the application's own pod.

| Application Location | Example Endpoint | Why |
|---|---|---|
| Running directly on host | `http://localhost:4318` | Host port is published to loopback |
| Container on same network as Jaeger | `http://jaeger:4318` | Service/container DNS name in that network |
| Another Pod in Kubernetes | `http://jaeger-collector.telemetry.svc.cluster.local:4318` | Internal cluster Service DNS |
| Machine on another network | Controlled exposed DNS/IP endpoint | Requires proper routing, firewall, TLS, and authentication |

An exporter can reach the host and port yet still send the wrong protocol. For instance, HTTP/protobuf cannot be sent to a gRPC port and vice versa. When configuring the SDK, verify endpoint, protocol, TLS mode, and HTTP exporter path simultaneously.

## Docker: Binding Inside Containers and Publishing to Host

When running Jaeger in a container, two separate configurations are needed:

1. Listeners inside the container bind to an interface reachable from outside the container, usually `0.0.0.0`.
2. Docker publishes the specific container ports to the required host interface.

Example running Jaeger v2 all-in-one with host ports opened only on loopback:

```bash
docker run --rm --name jaeger \
  -p 127.0.0.1:16686:16686 \
  -p 127.0.0.1:4317:4317 \
  -p 127.0.0.1:4318:4318 \
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0 \
  --set=receivers.otlp.protocols.grpc.endpoint=0.0.0.0:4317 \
  --set=receivers.otlp.protocols.http.endpoint=0.0.0.0:4318
```

Here, Jaeger receives OTLP on the container interface, while Docker only publishes the ports on the host's `127.0.0.1`. Users on that machine can access `http://localhost:16686`, and host applications can send to `localhost:4317` or `localhost:4318`. Other machines on the LAN cannot connect to these loopback-bound host ports.

Omitting the `127.0.0.1` host address in the port mapping may cause Docker to publish across multiple host interfaces depending on daemon configuration and OS. Only do that when off-host access is genuinely required and appropriate firewall, TLS, authentication, and network restrictions are in place. Do not publish metrics or management ports just for convenience.

In Docker Compose, the equivalent declaration can be written as:

```yaml
services:
  jaeger:
    image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
    command:
      - "--set=receivers.otlp.protocols.grpc.endpoint=0.0.0.0:4317"
      - "--set=receivers.otlp.protocols.http.endpoint=0.0.0.0:4318"
    ports:
      - "127.0.0.1:16686:16686"
      - "127.0.0.1:4317:4317"
      - "127.0.0.1:4318:4318"
```

This illustrates the Jaeger service; when combined with applications in the same Compose project, applications can send to `http://jaeger:4318` over the internal network without publishing OTLP to the host. OTLP port mappings can be omitted if only containers on the same network send data.

### Common Docker Issues

- **Listener binds `localhost` inside container:** port is published, yet connections from other containers or the host fail. Change bind address to `0.0.0.0`.
- **Application inside container uses `localhost:4318`:** application calls its own container. Use Jaeger's service DNS name.
- **Wrong port published:** host port may differ from container port; verify both sides in `-p host:container`.
- **Host port already in use:** Docker cannot bind a port already occupied by another process. Choose another host port and update the SDK endpoint.
- **Firewall blocks connection:** listener and port mapping may be correct while packets cannot reach the container. Check host firewall and network policies.

## Kubernetes: Service and Access Scope

In Kubernetes, Jaeger typically runs in a telemetry namespace. In-cluster applications send traces to a stable Service; the Service routes connections to the matching Jaeger pods. A common architecture uses ClusterIP for OTLP ingestion and internal Query API, exposing only the UI via an authenticated ingress or gateway.

```mermaid
flowchart TB
    subgraph Cluster[Kubernetes cluster]
      A[Application pods] -->|OTLP :4317 or :4318| S[ClusterIP Service]
      S --> J[Jaeger collector pods]
      J --> ST[(Trace storage)]
      Q[Jaeger query pods] --> ST
      I[Internal ingress / gateway] --> Q
    end
    U[Authorized operators] --> I
```

An OTLP Service can declare gRPC and HTTP ports:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-collector
  namespace: telemetry
spec:
  type: ClusterIP
  selector:
    app: jaeger
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: 4317
      protocol: TCP
    - name: otlp-http
      port: 4318
      targetPort: 4318
      protocol: TCP
```

Selectors and labels in the example must match the actual pods. `targetPort` must match the listen port in Jaeger configuration. `containerPort` in the Pod spec primarily documents container ports; declaring it alone neither creates a Service nor opens a firewall. A `ClusterIP` Service provides a stable internal address and does not expose the endpoint to the Internet.

Applications can use the Service DNS in the form:

```text
jaeger-collector.telemetry.svc.cluster.local:4317
jaeger-collector.telemetry.svc.cluster.local:4318
```

For the UI, create a separate Service or port on the query Service matching the chosen collector/query architecture. Use an internal Ingress or gateway to provide HTTPS and authentication for operators. Avoid placing OTLP receivers and Query UI behind a single public LoadBalancer unless there is an explicit requirement and matching protection policies.

### NetworkPolicy and Access Segmentation

NetworkPolicy restricts which pods can connect to Jaeger. A reference design:

- Allow application namespaces to send TCP traffic to Jaeger's OTLP ports.
- Allow the ingress controller or authorized operator groups to access Query HTTP.
- Allow designated clients to access Query gRPC if required.
- Restrict metrics and health endpoints to Prometheus or necessary probes.
- Restrict connections from Jaeger to the storage backend to exact ports and namespaces.

NetworkPolicy is only enforced if the cluster's CNI supports policy enforcement. Inspect both ingress and egress rules, label selectors, namespace selectors, and default policies. Allowing egress from an application to Jaeger does not automatically permit return traffic if the CNI or policies are misconfigured.

### When to Use NodePort or LoadBalancer?

Use NodePort or LoadBalancer only when clients outside the cluster must send OTLP or operators need to access the service from an external network. In that case, define exact permitted source CIDRs, terminate TLS at Jaeger or the gateway, require authentication where appropriate, and restrict exposed ports. For production environments, Query UI contains potentially sensitive trace data; never expose Query HTTP or gRPC publicly without access controls.

## TLS, Authentication, and Endpoint Protection

Listen addresses determine which interfaces accept connections; TLS and authentication determine how connections are protected and clients are identified. These two layers complement each other.

Jaeger supports protecting SDK-to-collector OTLP gRPC or HTTP connections with TLS, including mTLS when client certificate verification is needed. Client connections to Query HTTP/gRPC can also use TLS and mTLS. A reverse proxy or gateway can terminate TLS and enforce authentication, provided direct access to the listener is blocked so clients cannot bypass the proxy.

Deployment principles:

- Bind only to required interfaces. Use loopback for same-host services; use the pod/container interface when internal network traffic is needed.
- Use TLS for traffic traversing untrusted networks; consider mTLS for service-to-service mutual authentication.
- Protect Query UI and APIs with authentication, authorization, or a controlled reverse proxy.
- Restrict Query gRPC to the same level as Query HTTP because both can read traces.
- Do not expose metrics, health check, expvar, or admin ports unnecessarily.
- Use NetworkPolicy and firewalls to restrict connection sources; do not treat binding `0.0.0.0` as an access control measure.

Query HTTP may listen on all interfaces by default without TLS or an authenticator unless configured otherwise. Therefore, when using a public ingress, enable authentication/TLS at Jaeger or the proxy and block direct access to pods/services. In particular, Query gRPC is not protected merely by configuring an HTTP reverse proxy; bind it to a private network or configure independent TLS/authentication for gRPC.

## Layer-by-Layer Connectivity Verification

When applications fail to send traces, inspect in order from server configuration to client:

1. **Jaeger configuration:** verify the receiver is declared, the traces pipeline uses it, and the listen endpoint is right.
2. **Bind address:** inside containers/pods, verify the listener binds to an interface receiving traffic from outside the network namespace.
3. **Port mapping or Service:** compare host port, container port, Service port, and targetPort.
4. **DNS and routing:** verify the client resolves the correct hostname and has a route to the target address.
5. **Firewall and NetworkPolicy:** verify the client source is permitted to reach the target port.
6. **Protocol and path:** distinguish OTLP gRPC from OTLP HTTP; for HTTP, verify the `/v1/traces` path and appropriate content type.
7. **TLS and authentication:** check CA trust, certificate hostname, client certificate, tokens, or proxy authentication.
8. **Application:** inspect SDK exporter settings, batch queue, retries, timeouts, and export error logs.
9. **Jaeger:** inspect receiver logs, received span metrics, processors, and exporters to verify data continues through the pipeline.

Basic checks from the host machine:

```bash
# Check whether the HTTP listener responds (UI/query)
curl -I http://127.0.0.1:16686/

# Check TCP port connectivity
nc -vz 127.0.0.1 4317
nc -vz 127.0.0.1 4318
```

`curl -I` checks Query's HTTP listener; it does not prove OTLP export succeeded. `nc -vz` only verifies the TCP handshake, not a valid OTLP payload. To test end-to-end, send a sample trace from an SDK or OTLP client and locate the trace in Jaeger UI.

| Symptom | Possible Cause | Next Check |
|---|---|---|
| Connection refused | No listener on target address/port or wrong port mapping | Check listen address, process, container port, and host port |
| Timeout | Route, firewall, NetworkPolicy, or unresponsive endpoint | Check DNS, route, policies, and server logs |
| HTTP 404 | Wrong path or sent to Query/UI instead of OTLP receiver | Check `/v1/traces` and port 4318 |
| Protocol error | Sending HTTP to gRPC port or vice versa | Match SDK protocol to receiver port |
| TLS handshake failure | CA, hostname, certificate, or TLS mode mismatch | Check server/client certificates and TLS config on both sides |
| TCP connects but no traces appear | Payload, sampling, exporter, or pipeline issue | Check SDK exporter, receiver metrics, processors, and storage exporter |
| Off-network UI access denied | Query bound only to loopback or ingress/Service not routing | Check bind address, Service selector, ingress, and policies |

## Lab Exercise: Three Different Client Locations

### Scenario A — Application Running on the Host

1. Run Jaeger v2 in a container and bind OTLP receivers to `0.0.0.0` inside the container.
2. Publish OTLP and Query UI only on host `127.0.0.1`.
3. Configure the host application to send OTLP to `http://localhost:4318` using HTTP/protobuf.
4. Send a request and locate the trace at `http://localhost:16686`.
5. Confirm that another machine on the LAN cannot access the loopback-bound host ports.

### Scenario B — Application Running in Docker Compose

1. Place the application and Jaeger on the same Compose network.
2. Keep the receiver bound to `0.0.0.0:4318` inside the Jaeger container.
3. Configure the application's SDK to use `http://jaeger:4318`.
4. Omit publishing port `4318` if no host clients need to send OTLP.
5. Send a request and verify the trace appears in Jaeger UI.

### Scenario C — Application Running in Kubernetes

1. Deploy Jaeger with the receiver bound to the pod interface.
2. Create a ClusterIP Service for the OTLP receiver and check selector/targetPort.
3. Configure the SDK with the Service's full DNS name.
4. Apply a NetworkPolicy allowing only application namespaces to send OTLP.
5. Access Query UI through an internal ingress with TLS and authentication.
6. Confirm unauthorized pods cannot connect to restricted ports.

After each scenario, record the listen address, client endpoint, port mapping or Service, protocol, and test result. You will be able to pinpoint which layer controls access scope.

## Pre-Deployment Checklist

- [ ] OTLP receiver is declared for the protocol used by applications.
- [ ] Listen address fits Jaeger's network namespace.
- [ ] SDK endpoint uses a hostname resolvable from where the application runs.
- [ ] SDK protocol matches receiver port; HTTP path is `/v1/traces`.
- [ ] Docker port mapping or Kubernetes Service forwards to the exact container/pod port.
- [ ] Only genuinely required ports are published or exposed.
- [ ] Query HTTP and gRPC are protected by private networking, TLS, and appropriate authentication.
- [ ] Metrics, health, and management endpoints are open only to systems requiring access.
- [ ] Firewalls and NetworkPolicy allow the exact sources, destinations, and protocols.
- [ ] Sent an end-to-end test trace and verified it is searchable in Jaeger.

## Key Principles to Remember

The listen address specifies where Jaeger opens the port; the SDK endpoint specifies where the application sends data; Docker/Kubernetes/network policies decide who can reach the listener. A working setup must align all three layers along with protocol and TLS. For containers/pods, listeners usually must bind to `0.0.0.0`, while access scope should be restricted via port publishing, internal Services, ingress, firewalls, and NetworkPolicy. Query UI/API must be protected because they allow reading trace data.

## References

- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — YAML config, interpolated environment variables, and `--set` overrides.
- [Jaeger v2 APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/) — OTLP ingest ports, Query HTTP/gRPC, and endpoint formats.
- [Jaeger v2 Deployment](https://www.jaegertracing.io/docs/2.23/deployment/) — running the Jaeger binary/container and operational ports.
- [Securing Jaeger Installation](https://www.jaegertracing.io/docs/2.23/deployment/security/) — TLS, mTLS, authentication, and protecting the Query API.
- [Jaeger Troubleshooting](https://www.jaegertracing.io/docs/2.23/operations/troubleshooting/) — network namespace, bind address, and port publishing issues.
