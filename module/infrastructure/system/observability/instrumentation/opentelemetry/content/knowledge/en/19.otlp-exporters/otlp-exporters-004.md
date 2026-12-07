# Ports, DNS, Proxies, and Container Networking

An OTLP exporter can only send telemetry when the application resolves the host name properly, connects to the right port, and uses a protocol matching the OpenTelemetry Collector receiver. In container environments, errors often stem from using `localhost` in the wrong context, confusing host ports with container ports, binding the Collector only on loopback, service DNS names not sharing a network, or proxies blocking gRPC/HTTP2.

In the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module, Java/Spring Boot applications typically send traces, metrics, and logs via OTLP to the Collector. This article guides you through checking the two OTLP protocols, bind/listen addresses, DNS and port mapping in Docker/Kubernetes, proxies and `NO_PROXY`, TLS, firewalls/network policies, and a layered network troubleshooting workflow.

## 1. The two common OTLP ports

OTLP supports transmitting data over gRPC or HTTP with protobuf. The Collector's common default configuration is:

| Protocol | Default port | Example endpoint | Characteristics |
|---|---:|---|---|
| OTLP/gRPC | `4317` | `http://otel-collector:4317` | Uses gRPC over HTTP/2 |
| OTLP/HTTP protobuf | `4318` | `http://otel-collector:4318` | Sends HTTP POST with protobuf payload |

The exporter and receiver must agree on the protocol. For example, an exporter configured for `grpc` cannot send to a listener that only enables OTLP/HTTP on port 4318. Likewise, HTTP/protobuf cannot send to a gRPC listener on port 4317.

With OTLP/HTTP, the per-signal paths are typically:

- `/v1/traces`
- `/v1/metrics`
- `/v1/logs`

When using `OTEL_EXPORTER_OTLP_ENDPOINT` as the base endpoint, the HTTP exporter normally appends the corresponding signal path. When setting a dedicated endpoint per signal such as `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`, that value is the full endpoint for the signal and must include the appropriate path. Check the rules of your exporter/version when configuring reverse proxies or per-signal endpoints.

Example OTLP/gRPC configuration:

```properties
otel.exporter.otlp.endpoint=http://otel-collector:4317
otel.exporter.otlp.protocol=grpc
```

Example OTLP/HTTP protobuf configuration:

```properties
otel.exporter.otlp.endpoint=http://otel-collector:4318
otel.exporter.otlp.protocol=http/protobuf
```

With environment variables:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
```

These ports use TCP. If you use custom ports, you must simultaneously update the Collector listener, exporter endpoint, Service/port mapping, firewall, and network policy.

## 2. Collector bind address vs. exporter target address

A receiver can only accept connections on the interfaces to which it binds. If the Collector listens only on `127.0.0.1` or `localhost`, another process in a different container/network namespace generally cannot connect to that listener via a container address or Service IP.

When an application in another container needs to send OTLP to the Collector, configure the receiver to listen on an interface that can receive traffic from that network. Example:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318
```

`0.0.0.0` is a bind address for the container's IPv4 interfaces; it is not a hostname for the exporter to connect to. The exporter must use a DNS name or routable address to reach the Collector, such as `otel-collector:4317` in Docker Compose or a Kubernetes Service name.

Do not bind `0.0.0.0` unconditionally on a public host. Expose receivers only on required networks, restrict with firewalls/network policies, and enable TLS/authentication when traffic crosses untrusted boundaries. If IPv6 is needed, confirm that the listener, DNS, and network stack support the corresponding IPv6 addresses.

## 3. Understanding localhost in containers

`localhost` always points to the loopback interface of the network namespace in which the process is running. It does not automatically point to the host machine, another container, or a Kubernetes node.

| Application location | Common endpoint | Meaning |
|---|---|---|
| App and Collector in the same process/network namespace | `http://localhost:4317` | Loopback connection within the same namespace |
| App and Collector are two containers on the same Docker network | `http://otel-collector:4317` | Service/container DNS name on the shared network |
| App runs directly on host, Collector publishes port to host | `http://localhost:4317` | Connects to host port mapped into the container |
| App in Docker Desktop needs to reach Collector running on host | `http://host.docker.internal:4317` | Special name for a container to access the host on Docker Desktop |
| App in Kubernetes calls Collector Service in the same namespace | `http://otel-collector:4317` | Short Service DNS in the current namespace |
| App in Kubernetes calls a Service in another namespace | `http://otel-collector.observability.svc.cluster.local:4317` | Full DNS including service and namespace |

Common mistake: an application inside a container is configured with `localhost:4317` while the Collector runs in another container. The application looks for a listener inside its own container, so connections fail even though the Collector is healthy.

On Docker Engine running on Linux, `host.docker.internal` may require host-gateway configuration depending on the version and environment. Do not assume this name is always available on every runtime. Whenever possible, use service-to-service networking rather than routing via the host.

## 4. Docker Compose: using service names and container ports

Services on the same Docker Compose network can resolve each other by service name. Example of an application sending OTLP to `otel-collector:4317`:

```yaml
services:
  app:
    image: example/checkout-api:latest
    environment:
      OTEL_SERVICE_NAME: checkout-api
      OTEL_EXPORTER_OTLP_ENDPOINT: http://otel-collector:4317
      OTEL_EXPORTER_OTLP_PROTOCOL: grpc
    depends_on:
      - otel-collector

  otel-collector:
    image: otel/opentelemetry-collector-contrib:latest
    command: ["--config=/etc/otelcol/config.yaml"]
    volumes:
      - ./otel-collector.yaml:/etc/otelcol/config.yaml:ro
    ports:
      - "4317:4317"
      - "4318:4318"
```

In this example, `otel-collector` is the service name resolved by Compose's internal DNS. The app uses container port `4317`. The `ports` section maps host ports to container ports so processes outside the Docker network—such as tools running on the host—can reach them.

If only containers on the same network communicate with each other, publishing `ports` to the host is often unnecessary. You can omit `ports` to reduce the exposure surface; the app still connects via `otel-collector:4317` as long as the receiver listens on the proper interface.

`depends_on` controls basic container startup order, not whether the Collector is ready to receive OTLP. Exporters need appropriate retry/backoff, and applications must tolerate slow Collector startup.

### 4.1. Distinguishing container ports from host ports

Suppose the configuration is:

```yaml
ports:
  - "14317:4317"
```

This means host port `14317` is forwarded to container port `4317`.

- App containers on the same network call `otel-collector:4317`.
- Processes running on the host call `localhost:14317`.
- App containers should not call `otel-collector:14317` unless the Collector actually listens on that port inside the container.

`EXPOSE` in a Dockerfile or `expose` in Compose only documents/exposes ports to the internal network depending on the runtime; it does not replace a receiver listener and does not create a host port mapping. `ports` is what declares a host-to-container mapping.

### 4.2. Multiple Docker networks

If the app and Collector are not on the same Docker network, the service name may fail to resolve or no route may exist. Attach both to a shared network, or use a gateway that can route between networks. Do not use fixed container IPs as a long-term solution because IPs can change when containers are recreated.

## 5. Kubernetes: using Service DNS instead of Pod IPs

In Kubernetes, applications usually send OTLP to a stable Service. The Service selects Collector pods by label selector and forwards traffic to the matching `targetPort`.

Example Service for both protocols:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: otel-collector
  namespace: observability
spec:
  selector:
    app: otel-collector
  ports:
    - name: otlp-grpc
      protocol: TCP
      port: 4317
      targetPort: 4317
    - name: otlp-http
      protocol: TCP
      port: 4318
      targetPort: 4318
```

An application in the `commerce` namespace can use the endpoint:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector.observability.svc.cluster.local:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
```

If the app and Collector are in the same namespace, the short name `otel-collector` is usually sufficient. If in different namespaces, use `otel-collector.observability` or the full DNS name. The cluster domain can vary by cluster configuration; `cluster.local` is a common value, not mandatory in every cluster.

The Collector receiver inside the Pod must bind on an interface that can receive traffic from the Service, typically `0.0.0.0:4317` and `0.0.0.0:4318`. A Service port cannot fix a listener bound only to loopback inside the Pod.

### 5.1. NetworkPolicy and service mesh

Even when DNS resolves correctly and the Service exists, a NetworkPolicy can block connections. Check:

- Does the application namespace/pod's egress policy allow TCP to the Collector Service?
- Does the Collector's ingress policy allow traffic from the application namespace/pod?
- Does the Service selector match the labels of the Collector pods?
- Does `targetPort` match the port the receiver is actually listening on?
- Does a service mesh have a sidecar, mTLS, or egress policy altering the traffic path?

When using a service mesh, confirm that OTLP ports are properly declared in mesh policies and mTLS identities are permitted. If the mesh terminates TLS or proxies gRPC, verify HTTP/2 and OTLP metadata support.

### 5.2. Service load balancing and Collector gateways

A Kubernetes Service can distribute connections across multiple Collector replicas. With OTLP/gRPC, a channel typically maintains a long-lived connection to one backend for the lifetime of the channel; this does not guarantee every span/request is evenly balanced across Collectors.

If the Collector performs tail sampling, you need a routing architecture ensuring spans with the same trace ID reach the same tail-sampling instance. Plain connection-level or round-robin load balancing can split a single trace across multiple instances. Use an agent/gateway with a load-balancing exporter or an appropriate trace-aware routing mechanism in front of the tail-sampling tier.

## 6. DNS and service discovery

OTLP connectivity depends on the DNS name used by the exporter. When a name fails to resolve, test from the actual application runtime environment, not just from a laptop or host.

Verification steps:

1. Confirm the app and Collector share a network or have a valid route.
2. Resolve the service name from the app's container/pod.
3. Confirm DNS returns an address on a routable network.
4. Check that the Service/endpoint or Compose service has active targets.
5. Check whether IP addresses change after pod/container recreation.

Example commands in a Linux container:

```bash
getent hosts otel-collector
nslookup otel-collector
```

Not every image includes `getent` or `nslookup`; you can use a dedicated debug container/pod on the same network. If DNS resolves yet TCP still fails, continue checking the listener, port mapping, and policies.

Avoid hard-coding Pod IPs or container IPs in `OTEL_EXPORTER_OTLP_ENDPOINT`. Use service discovery/DNS so endpoints remain stable across scaling and restarts.

## 7. Proxies and the NO_PROXY variable

Applications running in enterprise networks may need to traverse an HTTP proxy to reach external endpoints. Proxies can affect OTLP connections, though how an exporter uses a proxy depends on the protocol, HTTP client, and SDK/agent version.

Common environment variables:

```bash
HTTP_PROXY=http://proxy.example.net:8080
HTTPS_PROXY=http://proxy.example.net:8080
NO_PROXY=localhost,127.0.0.1,otel-collector,.svc,.cluster.local
```

`NO_PROXY` is a list of hosts/domains that bypass the proxy. Support for wildcards, domain suffixes, and ports can vary across HTTP clients/runtimes; verify the behavior of your Java agent/exporter and proxy library. If the Collector sits on an internal network, you typically need to exclude internal endpoints from the proxy so connections go directly.

For example, if the app sends to `otel-collector.observability.svc.cluster.local` but that host is not covered by `NO_PROXY`, the client may send requests to the proxy. The proxy cannot resolve internal DNS or is not allowed to route to the Service, causing failures even though in-cluster DNS works.

### 7.1. gRPC through a proxy

OTLP/gRPC uses HTTP/2. An intermediate proxy must support the gRPC/HTTP2 forwarding method used by the exporter, typically requiring a `CONNECT` tunnel or end-to-end HTTP/2 support. A proxy handling only plain HTTP/1.1 can cause gRPC handshakes to fail or turn into protocol errors.

If a proxy does not support gRPC properly, consider OTLP/HTTP protobuf over port 4318 if policies and exporters allow it. Do not switch the exporter protocol without also enabling the OTLP/HTTP receiver on the Collector.

### 7.2. Proxies and TLS interception

Some enterprise proxies decrypt and re-encrypt TLS. In that case, the JVM must trust the proxy's CA if connections pass through it. When using mTLS, proxy interception can alter or terminate client certificate authentication. Confirm security policies and TLS design before routing OTLP through a proxy.

Never fix certificate errors by disabling TLS verification in production. Install the proper CA, verify hostnames/SANs, and configure client certificates if the Collector requires mTLS.

## 8. TLS, hostnames, and connection ports

When using TLS, the hostname in the endpoint must match the server certificate under hostname verification rules. For example, if the Collector certificate is issued for `otel-collector.observability.svc`, use that DNS name in the endpoint; connecting by IP can fail SAN verification if the IP is not present in the certificate.

Check the following:

- The exporter uses `https` or a secure gRPC channel when the receiver requires TLS.
- The JVM truststore contains the required CA.
- The endpoint hostname matches a DNS SAN in the certificate.
- With mTLS, client certificate/key and trust chain are configured correctly.
- Proxies/service meshes do not alter TLS in an incompatible way.
- The port is the actual TLS receiver port, not a plaintext port.

Example OTLP/HTTP with a TLS endpoint:

```bash
OTEL_EXPORTER_OTLP_ENDPOINT=https://otel-collector.observability.svc:4318
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
```

With OTLP/gRPC, endpoint schemes and secure channel behavior depend on the exporter/SDK. Read the documentation for your Java exporter version to configure TLS, CAs, and client credentials; do not infer behavior across all APIs solely from a URL starting with `https`.

## 9. Firewalls, routing, and port mapping

A typical OTLP connection is TCP from the application to the Collector. Check both the outbound path and return path of the connection:

| Checkpoint | Question |
|---|---|
| Application | Can it open an outbound TCP connection to Collector `host:port`? |
| Container network | Are the two containers on the same network or have a valid route? |
| Collector | Is the receiver bound to the right interface and port? |
| Docker/Kubernetes | Is the port mapping or Service `targetPort` correct? |
| Firewall | Are there rules allowing TCP 4317/4318 for the right source/destination? |
| NetworkPolicy | Do egress and ingress permit the connection? |
| Collector egress | Can the Collector connect onward to the target backend/exporter? |

Opening the OTLP ingest port does not mean the Collector can deliver data to the backend. The two hops are independent connections: app → Collector and Collector → backend. Check Collector exporter errors if the app sends successfully yet the backend receives no data.

Do not open 4317/4318 to the Internet without a clear requirement and proper layers of protection. Restrict access sources by subnet, namespace, or workload identity.

## 10. Layered verification workflow

When an exporter reports timeouts, connection refused, or name resolution errors, check in the following order to isolate the root cause.

### 10.1. Check effective configuration

Confirm:

- `OTEL_EXPORTER_OTLP_ENDPOINT` or per-signal endpoint is right.
- `OTEL_EXPORTER_OTLP_PROTOCOL` matches the receiver.
- Port 4317/4318 matches the protocol.
- TLS/authentication headers are appropriate.
- Spring Boot profiles or environment variables do not unintentionally override the endpoint.

### 10.2. Check DNS

From the application container/pod, resolve the Collector hostname:

```bash
getent hosts otel-collector
```

If it fails to resolve, check service name, namespace, Docker network, Kubernetes DNS, and search domains.

### 10.3. Check TCP reachability

```bash
nc -vz otel-collector 4317
nc -vz otel-collector 4318
```

`succeeded` shows the TCP handshake to the port succeeded; it does not prove the OTLP protocol, TLS, or Collector pipeline works. `Connection refused` typically suggests no listener or connecting to the wrong port/address. Timeout typically suggests routing, firewall, policy, or an unreachable listener.

### 10.4. Check HTTP endpoint

For OTLP/HTTP, you can test reachability with `curl`:

```bash
curl -v http://otel-collector:4318/v1/traces
```

This GET command is not a valid OTLP export; a response like `405 Method Not Allowed` still shows that TCP and the HTTP server responded. To verify actual exporting, send an OTLP protobuf POST from an exporter or an OTLP-capable tool.

### 10.5. Check TLS and HTTP/2

For TLS, check the certificate and hostname with an appropriate tool, for example:

```bash
openssl s_client -connect otel-collector.example.net:4317 -servername otel-collector.example.net
```

For gRPC, confirm HTTP/2/ALPN and that proxy paths support gRPC. A successful TCP connection does not guarantee HTTP/2 negotiation succeeds.

### 10.6. Check Collector and backend

- Check Collector logs for receiver, processor, or exporter errors.
- Check that the OTLP receiver has the matching protocol/port enabled.
- Check that pipelines attach that receiver to traces, metrics, and logs respectively.
- Check whether the Collector exports to the backend successfully.
- Check queues, retries, memory limiters, and dropped telemetry.

## 11. Common errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| `UnknownHostException` or DNS lookup failed | Wrong service name, namespace, or network | Check DNS from the actual container/pod |
| `Connection refused` | No listener, wrong port, or loopback bind | Check receiver endpoint and bind address |
| Timeout | Firewall, NetworkPolicy, routing, or proxy block | Check TCP path and policies on both ends |
| gRPC `UNAVAILABLE` | Collector unreachable, protocol/HTTP2, or proxy error | Check port 4317, HTTP/2, and gRPC path |
| HTTP 404 | Wrong path or misrouted reverse proxy | Check `/v1/{signal}` and base/per-signal endpoint |
| HTTP 405 on GET | Reached HTTP endpoint but wrong method | Test with an actual OTLP POST |
| TLS handshake/hostname error | Invalid CA, SAN, TLS mode, or proxy interception | Check truststore, hostname, and certificate chain |
| App sends fine but backend has no data | Collector receiver/pipeline/exporter or backend error | Check Collector logs and each pipeline hop |
| Container fails calling `localhost` | `localhost` resolves to the app container itself | Use service DNS or an appropriate host gateway |
| Fails only inside cluster | Wrong Service DNS, NetworkPolicy, mesh, or namespace | Check Service, endpoints, and policies |

## 12. Deployment workflow for Java/Spring Boot

1. Choose OTLP/gRPC 4317 or OTLP/HTTP protobuf 4318 and confirm the corresponding Collector receiver is enabled.
2. Identify whether the app runs on a host, Docker Compose, or Kubernetes.
3. Choose a hostname resolvable from the application's actual runtime environment; avoid `localhost` between containers.
4. Configure the Collector to bind on an interface receiving traffic from the app, not only loopback.
5. In Docker Compose, use service names and container ports; only publish host ports when host access is needed.
6. In Kubernetes, use Service DNS, the right `targetPort`, and a NetworkPolicy permitting traffic.
7. Configure `NO_PROXY` for internal endpoints if the exporter/client uses proxy environment settings.
8. Confirm proxies support HTTP/2/gRPC if using OTLP/gRPC.
9. Configure TLS, CA, hostname, and authentication according to network trust boundaries.
10. Verify DNS, TCP, protocol, TLS, Collector pipelines, and backend in order.
11. Monitor export errors, retries, dropped data, and Collector health.

## 13. Key takeaways

- OTLP/gRPC typically uses TCP 4317; OTLP/HTTP protobuf typically uses TCP 4318.
- Exporter endpoint and protocol must match the active receiver on the Collector.
- `0.0.0.0` is a listener bind address, not a hostname for exporters to connect to.
- `localhost` inside a container points to that container/network namespace itself.
- Container-to-container uses service DNS and container ports; host port mappings are only needed for access from outside the network.
- Kubernetes should use Service DNS instead of Pod IPs; verify selectors, `targetPort`, and NetworkPolicies.
- `NO_PROXY` needs to cover internal endpoints if clients route traffic through a proxy; verify syntax for your HTTP client.
- gRPC requires HTTP/2 and compatible proxies; OTLP/HTTP protobuf is an alternative when appropriate.
- TLS requires valid CAs and hostnames/SANs; never disable certificate verification in production.
- Check app-to-Collector and Collector-to-backend separately since they are two independent network hops.
