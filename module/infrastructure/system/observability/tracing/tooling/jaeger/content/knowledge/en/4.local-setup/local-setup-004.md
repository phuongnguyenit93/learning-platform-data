# Port Mapping, Container Networking, and Distinguishing Localhost Across Processes

When running Jaeger v2 on a development machine, a common issue is that an application sends traces yet Jaeger does not receive them, or the Jaeger UI opens on the host yet a containerized application cannot connect. Many cases stem not from Jaeger itself, but from how Docker maps ports and how each process sees its own network.

To establish a stable local environment, identify which process runs on the host, which resides inside a container, which port the service actually listens on, and which address routes to that service. Jaeger v2 ingests traces via OpenTelemetry/OTLP and provides a query interface; therefore, you typically need separate connections for OTLP gRPC, OTLP HTTP, and the Jaeger UI. The ports below are common defaults, but must match the running Jaeger v2 configuration.

## 1. Listening Ports and Port Mapping

A process opens a port within its own network environment to accept connections. When a process runs directly on the host, that port belongs to the host network stack. When a process runs inside a container, the port belongs to the container's network namespace.

Docker can publish container ports to the host using the `-p` flag or the `ports` field in Compose. Basic syntax:

```text
HOST_IP:HOST_PORT:CONTAINER_PORT
```

For example:

```text
127.0.0.1:4318:4318
```

This means Docker listens on port `4318` on the host's loopback address and forwards connections to port `4318` inside the container. Host port and container port can differ:

```text
127.0.0.1:14318:4318
```

In this case, an application running on the host connects to `127.0.0.1:14318`; Docker forwards traffic to port `4318` of the container. An application in another container on the same Docker network typically connects directly to the service name and container port `4318`, not the host port `14318`.

`EXPOSE` in a Dockerfile only documents the ports an image expects to use; it does not publish ports to the host. To access from the host, publish via `-p` or `ports`. Conversely, an unpublished port can still be reached by another container on the same network if the service listens on an appropriate network interface.

## 2. Commonly Used Ports When Running Jaeger v2

A Jaeger environment usually has three primary ports of interest:

| Common Default Port | Protocol | Purpose | Where Clients Typically Connect From |
|---|---|---|---|
| `4317` | OTLP over gRPC | Ingest traces via gRPC | OpenTelemetry SDK or Collector |
| `4318` | OTLP over HTTP | Ingest traces via HTTP/protobuf | OpenTelemetry SDK or Collector |
| `16686` | HTTP | Jaeger Query/UI | Browser on the development machine |

These ports only work if the Jaeger v2 configuration actually enables the corresponding receiver or query endpoint and binds to a reachable address. If a receiver binds only to `127.0.0.1` inside the container, connections from another container over the Docker network may not reach it. For a service that must accept connections from other containers, the receiver usually needs to bind to an appropriate container interface, typically `0.0.0.0`, while network rules and firewalls permit traffic.

Do not assume every Jaeger v2 image or configuration opens all three ports by default. Check the configuration file, startup logs, and active listening ports for the exact version. If you change a port inside Jaeger, update both the Docker mapping and client endpoints at the same time.

## 3. `localhost` Depends on Process Location

`localhost` or `127.0.0.1` always refers to the loopback of the network namespace in which the calling process runs. It does not mean "the user's physical machine" in every context.

<table>
  <tr>
    <th>Application Location</th>
    <th>Address Typically Used to Call Jaeger</th>
    <th>Reason</th>
  </tr>
  <tr>
    <td>Application running directly on the host</td>
    <td><code>http://127.0.0.1:4318</code> or <code>http://127.0.0.1:14318</code></td>
    <td>Uses the published host port; the second example applies if host port 14318 maps to container port 4318</td>
  </tr>
  <tr>
    <td>Application in a container on the same Docker network</td>
    <td><code>http://jaeger:4318</code></td>
    <td>Uses service DNS name and container port; <code>localhost</code> only points to the application container itself</td>
  </tr>
  <tr>
    <td>Browser on the host</td>
    <td><code>http://127.0.0.1:16686</code></td>
    <td>Uses the UI port published on the host</td>
  </tr>
  <tr>
    <td>Container needing to call a service on the host</td>
    <td><code>host.docker.internal</code> on supported Docker environments</td>
    <td>Special hostname allowing containers to reach the host; Linux may require configuring host-gateway</td>
  </tr>
</table>

For example, with two containers `app` and `jaeger` on the same Docker network:

```text
app container                  jaeger container
localhost:4318  ────────────>  app container itself
jaeger:4318     ────────────>  Jaeger's OTLP HTTP receiver
```

If the app inside the container sets `OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318`, the SDK looks for a receiver inside the `app` container itself. The connection succeeds only if the app also runs a receiver at that address. To call the Jaeger container, use the service name, e.g., `http://jaeger:4318`.

## 4. Running Jaeger v2 and Publishing Ports to the Host

The example below illustrates publishing common ports only on host loopback. Replace `<v2-tag>` with your chosen Jaeger v2 tag and supply a configuration file matching the build in use:

```powershell
docker run --rm --name jaeger-v2 `
  -p 127.0.0.1:16686:16686 `
  -p 127.0.0.1:4317:4317 `
  -p 127.0.0.1:4318:4318 `
  -v "${PWD}/jaeger-v2.yaml:/etc/jaeger/config.yaml:ro" `
  jaegertracing/jaeger:<v2-tag> `
  --config=/etc/jaeger/config.yaml
```

This is an example of port mapping and config mounting. Verify command syntax, config path, and bundled components against the actual image tag. The Jaeger v2 configuration must enable the OTLP receiver and Query/UI on the exact published ports. If the build uses a different entrypoint or config loading mechanism, adjust the command according to that tag's documentation.

Binding host ports to `127.0.0.1` suits development environments accessed only from the local machine. Omitting the host IP usually causes Docker to publish on all host interfaces, making the ports reachable from other machines if firewalls and networks permit. Expose to broader interfaces only intentionally and with authentication, TLS, and appropriate access rules configured.

After startup, verify the container and published ports:

```powershell
docker ps --filter name=jaeger-v2
docker logs jaeger-v2
docker port jaeger-v2
```

A browser on the host can open `http://127.0.0.1:16686` if Query/UI is listening and the port is published. Applications running directly on the host can send OTLP to `127.0.0.1:4317` or `127.0.0.1:4318` depending on protocol.

## 5. Connecting an Application Running on the Host

If the application runs directly on the development machine and Jaeger runs in a container, point the exporter to the published host port. Example with OTLP HTTP:

```powershell
$env:OTEL_SERVICE_NAME = "checkout-api"
$env:OTEL_EXPORTER_OTLP_PROTOCOL = "http/protobuf"
$env:OTEL_EXPORTER_OTLP_ENDPOINT = "http://127.0.0.1:4318"
```

With OTLP gRPC, the endpoint is typically `http://127.0.0.1:4317` and the protocol must match the SDK in use. Environment variable support varies by language and SDK; some SDKs use trace-specific variables or require configuring the exporter in code.

For OTLP HTTP, SDKs normally append `/v1/traces` automatically when using the base `OTEL_EXPORTER_OTLP_ENDPOINT` variable. When using a trace-specific variable like `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT`, check the SDK's rules to see whether a full path is required. Avoid appending `/v1/traces` twice.

## 6. Connecting an Application Running in Docker Compose

When the application and Jaeger belong to the same Compose project, Compose creates a network for the services. Containers resolve service names via internal DNS. The application should call `jaeger:4318`, while users open the UI via the published host port.

Example `compose.yaml` skeleton:

```yaml
services:
  jaeger:
    image: jaegertracing/jaeger:${JAEGER_VERSION}
    command: ["--config=/etc/jaeger/config.yaml"]
    volumes:
      - ./jaeger-v2.yaml:/etc/jaeger/config.yaml:ro
    ports:
      - "127.0.0.1:16686:16686"
      - "127.0.0.1:4317:4317"
      - "127.0.0.1:4318:4318"

  app:
    build: .
    environment:
      OTEL_SERVICE_NAME: checkout-api
      OTEL_EXPORTER_OTLP_PROTOCOL: http/protobuf
      OTEL_EXPORTER_OTLP_ENDPOINT: http://jaeger:4318
    depends_on:
      - jaeger
```

This is an illustrative skeleton; supply `JAEGER_VERSION`, a valid `jaeger-v2.yaml`, and an instrumented application. In Compose, `app` connects to hostname `jaeger` on container port `4318`. Publishing `4318` on the host is primarily for processes outside Compose.

`depends_on` controls container creation order, not whether Jaeger is ready to receive OTLP. Applications should implement retries with backoff when the exporter cannot connect yet, or Compose can use a healthcheck and matching dependency condition if the service supports it.

If `app` and `jaeger` belong to two separate Compose projects, service names do not automatically resolve between projects. Connect them to a shared Docker network or publish host ports and configure an endpoint reachable from the container.

## 7. Choosing the Right Address by Connection Flow

Identify the source and destination of the connection before picking an endpoint:

| Source | Destination | Address to Try | Notes |
|---|---|---|---|
| Browser on host | Jaeger UI in container | `http://127.0.0.1:16686` | Requires published UI port |
| App on host | OTLP HTTP in container | `http://127.0.0.1:4318` | Use published host port |
| App on host | OTLP gRPC in container | `127.0.0.1:4317` | Select gRPC exporter/protocol |
| App container | Jaeger container on same network | `jaeger:4318` or `jaeger:4317` | Use service DNS and container port |
| Jaeger container | Backend running on host | `host.docker.internal:<port>` | Backend must bind an interface reachable from Docker |
| Container in Kubernetes | Jaeger Service in same cluster | `<service>.<namespace>.svc:<port>` | Use Service DNS; never use localhost for another Pod |

With Kubernetes port-forward, operators can open a local tunnel to a Service or Pod, for example:

```bash
kubectl port-forward service/jaeger 16686:16686
```

A browser on the machine running that command can then access `http://127.0.0.1:16686`. This command only creates a session tunnel; it does not change the address other Pods in the cluster use to call Jaeger. Service name and target port must match the deployed resource.

## 8. Checking Connectivity Layer by Layer

When traces fail to arrive, do not start by randomly changing endpoints. Check systematically from the process up through the network and receiver:

1. **Verify the process is running.** Check containers, startup logs, and exit codes. If the container has stopped, port mapping cannot establish a connection.
2. **Verify the service is listening.** Match the Jaeger v2 config against actual ports and protocols; startup logs usually show receiver or query endpoint configuration errors.
3. **Verify port mappings.** Use `docker port` or `docker ps` to see which container port each host port maps to.
4. **Verify the right network namespace.** From the host use host IP/port; from a container on the same network use service DNS/container port; from a container to the host use the proper host gateway.
5. **Verify the protocol.** OTLP gRPC must reach the gRPC receiver; OTLP HTTP must reach the HTTP receiver. An open port does not mean the protocol matches.
6. **Check firewalls and bind addresses.** The service must bind an interface accepting connections from the source; host firewalls and Docker networks must allow traffic.
7. **Check the data path.** Inspect exporter logs on the app, receiver in Jaeger, processors, and storage. A successful connection does not guarantee traces were written and are queryable.

Useful inspection commands in Windows PowerShell:

```powershell
docker ps --filter name=jaeger-v2
docker port jaeger-v2
docker logs --tail 100 jaeger-v2
Test-NetConnection 127.0.0.1 -Port 4318
Test-NetConnection 127.0.0.1 -Port 16686
```

`Test-NetConnection` only verifies TCP connectivity to the host port. It does not validate OTLP payloads, check whether Jaeger accepts the protocol, or prove traces entered storage.

## 9. Common Mistakes

| Symptom | Common Cause | Fix |
|---|---|---|
| Browser cannot open Jaeger UI | UI port not published, Query not listening, or host port occupied | Check Query config, `docker port`, logs, and host ports |
| App on host cannot send OTLP | Endpoint uses wrong container port or wrong protocol | Use published host port and matching OTLP HTTP/gRPC |
| App container fails calling `localhost:4318` | Localhost points to the app container | Use service name such as `jaeger:4318` on a shared network |
| Jaeger container cannot reach backend on host | Using `localhost` inside container | Use `host.docker.internal` or suitable host-gateway |
| TCP connects yet no traces appear | Receiver disabled, wrong protocol/path, sampling, or exporter error | Check receiver, OTLP protocol, SDK logs, and pipeline |
| Host port fails to publish | Port already used by another process or invalid bind IP | Pick another host port and inspect listening processes |
| Other containers cannot connect even though host can | Receiver binds only loopback inside container or containers are on different networks | Bind receiver to proper container interface and attach to same network |
| Traces appear delayed | Queuing, retries, batching, or slow storage | Check logs, queues, processors, exporters, and storage latency |

## 10. Security When Exposing Local Ports

A local environment can still accidentally expose endpoints to a LAN or the Internet if published on all host interfaces. Bind to `127.0.0.1` when access is only needed from the development machine. Publish the OTLP receiver only for clients that need to send data; publish the UI only for authorized users.

Do not expose the Jaeger UI or OTLP receiver to public networks without protection. When access from other machines is required, evaluate TLS, authentication, firewalls, network policies, and source restrictions. Traces can contain URLs, attributes, exceptions, and sensitive operational details; manage access permissions and collected data carefully.

## 11. Best Practices

- Document an endpoint table for each environment: connection source, hostname, host port, container port, and protocol.
- Use Docker Compose service names for container-to-container communication; avoid hard-coding container IPs.
- Use `localhost` only when client and server share the same network namespace or when the host port is published and the client runs on the host.
- Keep host ports and container ports identical unless there is a reason to differ; if changed, document both host and internal endpoints clearly.
- Align OTLP protocol, endpoint, TLS, and receiver settings between the application and Jaeger v2.
- Check listening ports and startup logs before changing firewall or network rules.
- Implement retry/backoff for apps that start before Jaeger; do not treat plain `depends_on` as a readiness check.
- Bind local ports to loopback when external sharing is unnecessary; open only required ports.
- Use a specific Jaeger v2 tag and matching config file; do not assume all images enable the same default ports.
- Verify the full path from OTLP receiver through storage to Jaeger UI; a TCP connect success is only one verification step.

## 12. Summary

Port mapping connects a port on the host to the port a service listens on inside a container. `localhost` always resolves to the calling process's network namespace, so apps on the host normally use published host ports, whereas apps in containers on the same Docker network use service DNS and container ports. Jaeger typically uses `4317` for OTLP gRPC, `4318` for OTLP HTTP, and `16686` for the UI, though the actual configuration determines which ports are active.

When setting up Jaeger v2 locally, identify each process's location, publish the proper ports, choose matching protocols, and check bind addresses, Docker networks, firewalls, and receiver status. Clearly distinguishing host ports from container ports and host `localhost` from container `localhost` prevents most connectivity errors when sending traces and opening the Jaeger UI.
