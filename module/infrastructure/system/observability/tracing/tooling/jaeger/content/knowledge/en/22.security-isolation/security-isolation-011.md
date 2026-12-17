# Restricting Access to Admin, Debug, Profiling, and AI Endpoints

Jaeger v2 exposes multiple endpoints serving distinct purposes: receiving OTLP, querying traces, checking health, exporting metrics, viewing internal state, collecting profiles, and providing trace-analysis tools for AI agents. These endpoints do not share the same sensitivity level. If you publish the Jaeger UI while inadvertently leaving health, expvar, zPages, pprof, remote sampling, or MCP API ports open, outsiders can read operational data, observe process internals, capture profiles, or query traces through an alternate interface.

The deployment principle is to classify endpoints by function, bind and publish only genuinely required listeners, restrict access sources via private networks or authenticating proxies, and protect each protocol separately. An HTTP reverse proxy does not automatically protect Query gRPC, health endpoints, or pprof on other ports. Likewise, enabling authentication on the Jaeger UI does not mean all admin and debug extensions are protected identically.

This lesson maps key endpoints in Jaeger v2—distinguishing management/health, debug/profiling, Query APIs, and AI/MCP—and then guides configuring bind addresses, TLS, authentication, NetworkPolicies, and reverse proxies. You will also practice disabling AI when unused, restricting AI to specific user groups, and verifying internal endpoints cannot be reached from unauthorized networks.

## Learning Objectives

After this lesson, you can:

- Classify ingest, query, health, metrics, expvar, zPages, pprof, remote sampling, and AI endpoints.
- Distinguish Query HTTP from Query gRPC and understand why both must be protected.
- Identify default management ports of Jaeger v2 and ports appearing only when extensions are enabled.
- Bind internal endpoints to loopback or private interfaces.
- Avoid publishing debug/profiling ports via public Services, LoadBalancers, or Ingresses.
- Enable `healthcheckv2`, `expvar`, `zpages`, and `pprof` selectively under control.
- Protect Query with TLS and authentication at Jaeger or a reverse proxy.
- Enable dedicated authentication for AI/MCP when needed.
- Disable MCP/AI Assistant when unused by the system.
- Distinguish authentication, authorization, tenant selection, and session identity.
- Restrict AI agent privileges and protect trace data readable by agents.
- Inspect Docker/Kubernetes configurations and verify endpoints are not exposed.

## 1. Identifying Assets and Trust Boundaries

Jaeger v2 is built on the OpenTelemetry Collector and can run in multiple roles: collector, query, ingester, or all-in-one. Each role opens different listeners depending on configuration. In a separated deployment, Collector receives spans, Ingester reads Kafka and writes storage, and Query serves the UI/API to read traces.

Assets to protect:

- **Trace data:** span attributes, events, exception messages, URLs, user identifiers, and business data.
- **Storage credentials:** authentication credentials for Elasticsearch/OpenSearch, Cassandra, Kafka, and Prometheus.
- **Control-plane settings:** sampling policies, endpoint configs, and service topology.
- **Process internals:** goroutine stacks, heap profiles, runtime variables, and pipeline state.
- **Identity context:** users, tenants, sessions, and tokens forwarded by proxies or agents.
- **AI tool results:** trace contents returned by the MCP server to agents and internal skills readable by agents.

A read-only endpoint can still be sensitive. An MCP server does not write traces, yet it can search traces, inspect trace structure, critical paths, span attributes, events, and errors. Anyone permitted to call that endpoint effectively holds telemetry read permissions equivalent to the Query service.

```mermaid
flowchart TB
    subgraph Public["User zone / external network"]
      U["Browser / MCP client"]
    end
    subgraph Edge["Access boundary"]
      P["Ingress / identity-aware proxy"]
    end
    subgraph Private["Internal observability network"]
      Q["Jaeger Query HTTP + gRPC"]
      C["Collector / Ingester"]
      H["Health, metrics, expvar"]
      D["zPages / pprof"]
      A["AI MCP / Assistant"]
      S["Trace storage"]
    end
    U --> P
    P --> Q
    Q --> S
    C --> S
    H -. private scrape/probe .-> C
    D -. operator-only .-> C
    A --> Q
```

Do not treat all endpoints on the same process as one trust zone. Query ports serving users may need proxy-mediated access; pprof and zPages ports should be operator-only; health endpoints are only for probes; metrics endpoints are only for monitoring systems.

## 2. Endpoint Map in Jaeger v2

The table below compiles common ports from Jaeger v2.23 documentation. Actual ports can change based on configuration, role, and enabled extensions. Inspect the configuration of the exact binary/container running rather than inferring from a Jaeger v1 build or another chart.

| Default Port | Endpoint | Function | Recommended Access Level |
|---:|---|---|---|
| 4317 | OTLP gRPC | Receive spans over OTLP | Only authorized apps/Collectors sending data |
| 4318 | OTLP HTTP | Receive spans over OTLP HTTP | Only authorized apps/Collectors sending data |
| 16686 | Query HTTP | Jaeger UI, Query API, and AI routes when enabled | Proxy with TLS/auth; no direct Internet access |
| 16685 | Query gRPC | QueryService and trace-reading API | Private network or gRPC TLS/auth |
| 13133 | `/status` | `healthcheckv2` | Internal probes and monitoring only |
| 8888 | `/metrics` | Jaeger metrics via Prometheus scrape | Prometheus/monitoring only |
| 8889 | Ingester metrics/management | Operational endpoint for Ingester | Internal monitoring only |
| 27777 | `/` | `expvar`, runtime/process variables | Operator-only or disabled if unneeded |
| 1777 | `/debug/pprof/` | Go CPU/heap/goroutine profiling | Operator-only, enabled temporarily during investigation |
| 55679 | zPages, e.g. `/debug/tracez` | Internal Collector state | Operator-only or disabled |
| 5778 | Remote Sampling HTTP | Serve sampling strategies | Only SDKs/Collectors querying policies |
| 5779 | Remote Sampling gRPC | Serve sampling strategies | Only SDKs/Collectors querying policies |
| 17270 | `/`, `/metrics` | Remote Storage HTTP admin | Health probes/monitoring only |
| 17271 | Remote Storage gRPC | Internal storage API | Authorized Jaeger components only |

Key points to remember:

- Jaeger v2 does not use a single admin port per binary like the Jaeger v1 model. Management/health/metrics are provided via distinct extensions and telemetry listeners.
- Query HTTP and Query gRPC are two separate listeners. Securing HTTP does not automatically secure gRPC.
- `pprof` and `zpages` exist only when their respective extensions are configured and enabled.
- The Remote Storage admin port appears only when running the Remote Storage component.
- Remote Sampling is an API controlling sampling policies; do not open it to all workloads if only a subset of SDKs/Collectors use it.

### Do Not Confuse Jaeger v1 Ports with Jaeger v2

Jaeger v1 had a per-binary admin port table—for instance, collector, query, and ingester had dedicated ports. Jaeger v2 builds on the Collector framework and configures endpoints per extension/telemetry block. Legacy Docker/Kubernetes manifests may open v1 ports no longer accurate for v2, or miss newly introduced v2 listeners.

Before creating a Service or Ingress, verify:

1. The process role: collector, query, ingester, or all-in-one.
2. Which extensions exist in the binary and are enabled in `service.extensions`.
3. Actual endpoints/ports in YAML.
4. Whether container image environment variables alter bind addresses.
5. Which ports Services, `hostPort`, Ingresses, and NetworkPolicies publish.

## 3. Bind Addresses Determine Who Can Connect

An endpoint bound to `127.0.0.1` accepts connections only from loopback within the same network namespace. Binding to a private interface IP limits connections to that interface. Binding to `0.0.0.0` listens on all IPv4 interfaces and is typically reachable from any network interface allowed by firewalls.

Example:

```yaml
extensions:
  healthcheckv2:
    use_v2: true
    http:
      endpoint: 127.0.0.1:13133

  expvar:
    endpoint: 127.0.0.1:27777

  zpages:
    endpoint: 127.0.0.1:55679

  pprof:
    endpoint: 127.0.0.1:1777
```

These endpoints listen only on loopback inside the process. This is a good choice for operational tools running on the same host or via port-forward into a pod. In Kubernetes, kubelet or monitoring agents may need access via pod IP; in that case, bind to the pod interface while restricting network paths with internal Services and NetworkPolicies.

### Bind Address Does Not Replace Network Policy

Binding `0.0.0.0` does not make an endpoint inherently public; however, if a Service, `hostPort`, or routing permits it, other workloads can connect. Conversely, binding loopback can cause probes from outside the pod to fail.

Combine three layers:

1. **Listener:** bind to the narrowest possible interface.
2. **Network exposure:** do not create public Services/Ingresses for internal endpoints.
3. **Source authorization:** firewalls or NetworkPolicies allow only required sources.

### Checking Environment Variables

Jaeger v2 allows referencing environment variables in YAML. Some container configs use `JAEGER_LISTEN_HOST` to switch multiple endpoints from `localhost` to `0.0.0.0`. Do not assume this variable affects only the OTLP receiver; inspect health, expvar, zPages, and remote sampling extensions inside the image's embedded configuration.

Receiver configuration example:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "${env:JAEGER_LISTEN_HOST:-localhost}:4317"
      http:
        endpoint: "${env:JAEGER_LISTEN_HOST:-localhost}:4318"
```

If the image sets `JAEGER_LISTEN_HOST=0.0.0.0`, the listeners in this example open on all interfaces. Avoid applying a global environment variable across the entire process when you only want to open one receiver; set explicit endpoints per component when precise scoping is required.

## 4. Managing `healthcheckv2`

`healthcheckv2` provides an endpoint for readiness/liveness probes to check process status. Jaeger v2.23 lists default HTTP port 13133 and path `/status`. The extension can be configured as:

```yaml
extensions:
  healthcheckv2:
    use_v2: true
    http:
      endpoint: 0.0.0.0:13133
      status:
        enabled: true
        path: /status

service:
  extensions: [healthcheckv2]
```

In containers, binding to `0.0.0.0` may be necessary for kubelet to reach the pod IP. That does not require creating a public Service for port 13133. Declare only the `containerPort` for probes and keep the listener outside user Ingress routes.

Health endpoints should return the minimum information needed for probes. Never use health responses to return backend configs, credentials, topology, or exception details. If `healthcheckv2` is configured with additional status/config paths, enable config paths only when genuinely required and restrict access sources.

### Kubernetes Probes

Example:

```yaml
containers:
  - name: jaeger
    ports:
      - name: health
        containerPort: 13133
        protocol: TCP
    readinessProbe:
      httpGet:
        path: /status
        port: health
      initialDelaySeconds: 5
      periodSeconds: 10
    livenessProbe:
      httpGet:
        path: /status
        port: health
      initialDelaySeconds: 15
      periodSeconds: 20
```

This is an illustrative snippet for probes, not a complete Deployment. Verify `healthcheckv2` status semantics and configure readiness/liveness to match startup time, storage dependencies, and how your cluster handles probes. Avoid overly aggressive probe intervals that cause a transiently slow backend to trigger a restart storm.

## 5. Restricting Metrics and `expvar`

Metrics endpoints are typically scraped by Prometheus-compatible monitoring systems. Jaeger v2.23 lists port 8888 for metrics and 8889 for Ingester. Metrics endpoints can expose service names, request counts, errors, component state, queues, and operational details. Although not full trace data, this remains valuable to anyone probing system topology or load.

A Prometheus pull reader configuration can use loopback when Prometheus runs in the same network namespace, or an internal IP if Prometheus scrapes from another pod:

```yaml
service:
  telemetry:
    metrics:
      level: detailed
      readers:
        - pull:
            exporter:
              prometheus:
                host: 127.0.0.1
                port: 8888
```

If Prometheus runs in a separate pod, bind to a pod-network-accessible host while allowing access only from the monitoring namespace/ServiceAccount. Never put `/metrics` onto a public Ingress merely for convenient browser viewing.

### `expvar`

`expvar` exposes standard Go process-level variables, typically on port 27777 and path `/`. It can reveal runtime information or internal state without requiring trace read permissions. Enable it only if your monitoring system actually consumes it, and never publish it to user networks.

```yaml
extensions:
  expvar:
    endpoint: 127.0.0.1:27777

service:
  extensions: [expvar]
```

If you only use Prometheus metrics, do not enable `expvar` merely because it appears in a sample configuration. Every additional listener adds an access surface that must be managed.

## 6. Restricting `zPages` and `pprof`

`zPages` and `pprof` are powerful diagnostic tools and should be treated as privileged endpoints.

### `zPages`

`zPages` exposes internal OpenTelemetry Collector state to aid receiver/exporter and pipeline debugging. `/debug/tracez` can display active traces, spans, and internal errors. This data can reveal services, operations, processing times, and operational details.

Example:

```yaml
extensions:
  zpages:
    endpoint: 127.0.0.1:55679

service:
  extensions: [zpages]
```

If enabled, access only from the host or an internal debug network. Do not add the zPages port to a public Ingress. In production, consider disabling it completely and enabling it only via a time-limited rollout when investigation requires it.

### `pprof`

`pprof` provides Go runtime profiling, typically via `/debug/pprof/`, covering CPU, heap, goroutine, and other profiles. Profiles can expose stack traces, function names, file paths, data sizes, goroutine states, and execution behavior. Capturing profiles also consumes CPU, memory, or I/O; an endpoint open to many users can be abused to induce load.

Example:

```yaml
extensions:
  pprof:
    endpoint: 127.0.0.1:1777

service:
  extensions: [pprof]
```

Never let `pprof` listen on public interfaces without separate protection. When profiling a pod is needed, use `port-forward` or an operator-only path, keep capture windows short, and store profile files in protected locations because files can contain sensitive data.

### Disabling Unused Extensions

Declaring a component under `extensions` does not necessarily activate it; OpenTelemetry Collector requires the extension to be listed under `service.extensions`. If `zpages` or `pprof` are unused, remove them from both the config block and the enabled list. Verify which components are actually running via startup logs and open listening ports.

## 7. Distinguishing Query HTTP and Query gRPC

Query HTTP defaults to port 16686, serving the Jaeger UI and Query API. Query gRPC defaults to port 16685 and serves `QueryService`. Both are capable of reading trace data.

If you place NGINX/Ingress in front of port 16686 while leaving port 16685 reachable from other networks, clients can bypass the proxy and call Query gRPC directly. Therefore, protection policies must apply individually to each listener.

### Protecting Query HTTP

Two common approaches:

- A reverse proxy/identity-aware proxy terminates TLS, authenticates users, and restricts allowed groups.
- The Query server uses an authenticator and TLS directly.

Example using built-in Basic Auth:

```yaml
extensions:
  basicauth/query:
    htpasswd:
      file: /etc/jaeger/query.htpasswd

  jaeger_query:
    http:
      endpoint: 0.0.0.0:16686
      auth:
        authenticator: basicauth/query
      tls:
        cert_file: /etc/jaeger/tls/server.crt
        key_file: /etc/jaeger/tls/server.key
        min_version: "1.2"

service:
  extensions: [basicauth/query, jaeger_storage, jaeger_query]
```

The `htpasswd` file and private key must be mounted from a Secret/secret provider with minimal filesystem permissions. Basic Auth must be paired with TLS so credentials are never transmitted in plaintext over the network. In a full configuration, protect Query gRPC separately if that listener is open.

### Protecting Query gRPC

You can bind gRPC to loopback/private interfaces if only same-host or same-pod components need access. If clients reside in other pods, use TLS/mTLS and an authenticator per Jaeger v2.23 configuration:

```yaml
extensions:
  jaeger_query:
    grpc:
      endpoint: 0.0.0.0:16685
      auth:
        authenticator: basicauth/query
      tls:
        cert_file: /etc/jaeger/tls/server.crt
        key_file: /etc/jaeger/tls/server.key
        min_version: "1.2"
```

An HTTP reverse proxy does not automatically protect the gRPC listener. If external gRPC access to Jaeger Query is not needed, do not publish port 16685 via a public Service or LoadBalancer.

### gRPC Reflection

The Jaeger gRPC service may enable reflection so clients can list services and inspect API descriptors. Reflection aids development and testing, yet it also helps visitors discover Query interfaces. Treat it as part of the Query gRPC surface and apply identical authentication, TLS, and private network policies.

## 8. Placing a Reverse Proxy in Front of Jaeger UI

A reverse proxy is useful when SSO/OIDC, group-based access, rate limiting, and auditing are needed. However, a proxy is effective only when clients cannot reach Query listeners directly to bypass it.

Model:

```mermaid
flowchart LR
    B["Browser / MCP client"] --> P["Ingress / OIDC proxy"]
    P -->|TLS + identity| Q["Jaeger Query :16686"]
    G["Internal gRPC client"] -->|mTLS| R["Query gRPC :16685"]
    M["Prometheus"] -->|private scrape| T["Metrics :8888"]
    O["Operator"] -->|port-forward| D["pprof / zPages"]
```

Operational requirements:

- Terminate TLS at the proxy or Query server.
- Authenticate users via OIDC/SSO or an appropriate mechanism.
- Restrict groups allowed to read traces.
- Block direct client access to Query pods/ports.
- Forward the proper path prefix matching `jaeger_query.base_path`.
- Preserve proxy-controlled authentication/identity headers.
- Never route health, metrics, expvar, zPages, or pprof through public hosts.
- For MCP, forward GET/POST/DELETE, `Mcp-Session-Id`, `MCP-Protocol-Version`, and unbuffered SSE responses.

If the proxy runs on the same host and connects upstream over loopback, MCP has a DNS-rebinding guard. When the proxy sends a public `Host` while connecting upstream over loopback, Jaeger may return `403 invalid Host header`. Prefer rewriting the upstream `Host` to `127.0.0.1` or `localhost` per Jaeger guidance; disable localhost protection only after understanding the risks and having compensating controls.

## 9. AI/MCP Is a Distinct Trace-Reading Surface

Jaeger v2.23 includes two AI surfaces served by `jaeger_query` on the same Query HTTP listener:

- MCP server: `/api/ai/mcp/`, using Streamable HTTP so agents can search traces, inspect trace structures, critical paths, and span details.
- AI Assistant chat gateway: `/api/ai/chat`, accepting AG-UI requests and forwarding to an operator-managed agent over ACP.

Neither endpoint has a dedicated port. They share the default Query HTTP port 16686 with the UI and Query API. Anyone able to reach the query listener can reach the AI routes if enabled and unblocked by policy.

The MCP endpoint has no default TLS or endpoint-level authenticator. Therefore, do not publish the MCP endpoint to remote agent networks before placing TLS/authentication and restricting user groups. An agent can read trace attributes, events, and error messages; read-only access remains sensitive.

### Checking Whether AI Is Enabled

In explicit configurations, the `jaeger_query.ai` block controls MCP and Assistant. Having an `mcp` block enables MCP; `agent_url` points to the ACP agent. If you want MCP only without the chat assistant, set `agent_url: ""`.

Example enabling MCP only:

```yaml
extensions:
  jaeger_query:
    ai:
      agent_url: ""
      mcp: {}
```

If AI is unused, omit the `ai` block from explicit configurations. With embedded all-in-one configurations, inspect the embedded config of the exact image; Jaeger v2.23 documentation notes the all-in-one configuration may enable MCP. It can be disabled via override:

```bash
jaeger --set extensions.jaeger_query.ai.enabled=false
```

Do not assume AI is disabled solely because no chat button appears in the UI. Test the actual endpoint: when MCP is disabled, an initialize request to the MCP route must no longer be served (typically returning 404), while UI/Query API continue working.

## 10. Enabling Dedicated Authentication for AI/MCP

If the UI and Query API must serve a broader group while AI is restricted to a smaller team, Jaeger v2.23 offers `jaeger_query.ai.auth`. This setting applies to the MCP endpoint, chat endpoint, and UI display state of the chat panel; it does not replace authentication for the entire Query listener.

Example using dedicated Basic Auth for AI clients:

```yaml
extensions:
  basicauth/ai:
    htpasswd:
      file: /etc/jaeger/ai.htpasswd

  jaeger_query:
    ai:
      mcp: {}
      auth:
        authenticator: basicauth/ai

service:
  extensions: [basicauth/ai, jaeger_storage, jaeger_query]
```

This configuration illustrates gating AI surfaces; it does not protect the UI or the full Query API. The Basic Auth authenticator returns 401 without sending a `WWW-Authenticate` challenge, so browsers will not automatically display a login prompt and the chat panel may remain hidden for all browser users. For SSO/group-based UX, use an identity-aware proxy or custom authenticator suited to how browsers send sessions/headers.

### Two Authorization Levels to Distinguish

- **Route authorization:** who may call the MCP or chat endpoint. Can use `ai.auth`.
- **Data authorization:** which traces, tenants, and attributes a user may view. Must be enforced at a query interceptor or corresponding data control layer.

Blocking only AI routes while giving users broad Query permissions still lets them read traces via UI/API. Authenticating users without filtering data still lets agents receive telemetry outside what the user is permitted to see.

## 11. Protecting Tenants, Sessions, and Identity Forwarding

Jaeger Query supports multi-tenancy. When enabled, MCP requests must supply a tenant header, defaulting to `x-tenant`. The header selects the tenant, yet does not prove the sender is authorized to use that tenant. The proxy must authenticate callers and check tenant allowlists/authorization before forwarding requests.

Rules to uphold:

- Never trust client-sent tenant headers unless the proxy has authenticated and normalized them.
- Accept only tenants in the permitted list.
- Never treat a tenant header as a credential.
- Use separate sessions per identity/tenant.
- `Mcp-Session-Id` is a session identifier, not an authentication token.
- Never share session IDs across different users or tenants.
- When identity or tenant changes, create a new session.

MCP transport is stateful by default; sessions retain the tenant and identity of the request that created the session. Idle sessions expire after a Jaeger-defined interval. If a load balancer fronts multiple Query replicas, configure session affinity or stateless mode for shared MCP endpoints per Jaeger guidance.

### Forwarding Identity to the AI Agent

AI Assistant may need to pass user identity to the agent for auditing or agent-side policy enforcement. Jaeger provides `header_forwarding` to forward specific request headers. Forward only headers authenticated and set by the proxy; the proxy must strip any client-sent headers of the same name before injecting trusted values.

Example:

```yaml
extensions:
  jaeger_query:
    header_forwarding:
      - http_name: X-Identity-Token
    ai:
      agent_url: ws://127.0.0.1:17000/acp
      agent_headers:
        X-Secret-Key: ${env:AGENT_SHARED_SECRET}
      mcp: {}
```

Two header groups have opposite directions:

- `agent_headers` are credentials Jaeger sends when making outbound connections to the ACP agent.
- `header_forwarding` carries identity from inbound requests forwarded by Jaeger to the agent.

Credentials for the Jaeger → agent connection do not automatically authenticate agent → MCP endpoint requests. The MCP client still needs credentials and CA trust for the Query endpoint.

### Turn-Scoped MCP Endpoints

AI Assistant creates a per-turn MCP endpoint, such as `/api/ai/mcp/<id>/`, for the agent to invoke tools during that chat turn. According to Jaeger v2.23 security documentation, this turn-scoped endpoint is not protected by `ai.auth`. Do not assume enabling `ai.auth` covers every MCP route.

Keep the Query listener on a private network, allow only authorized agents/gateways to connect, and verify policy across the entire query HTTP surface. When deploying multiple Query replicas, turn-scoped endpoints also depend on routing to the exact process owning the session; follow AI Assistant documentation on base URLs and routing.

## 12. Restricting Remote Sampling and Remote Storage

### Remote Sampling

The Remote Sampling API serves sampling strategies to SDKs or Collectors. Jaeger v2 provides HTTP/gRPC endpoints defaulting typically to ports 5778 and 5779 when the extension is enabled. This endpoint influences application sampling decisions; anyone able to read or alter policies can impact collected telemetry volume.

- Open only to SDKs/Collectors needing sampling policies.
- Enable TLS/mTLS if connecting across networks.
- Do not publish on public Ingresses unless required.
- Use firewalls/NetworkPolicies to limit sources.
- Separate sampling credentials from Query/Storage credentials.
- Monitor sampling strategy changes and connection errors.

### Remote Storage

The Remote Storage component exposes a gRPC API on port 17271 and an HTTP admin interface on 17270. Admin HTTP exposes health checks at `/` and metrics at `/metrics`. This is an internal operational interface, not a user endpoint.

- Port 17271 only for Jaeger components needing the storage API.
- Port 17270 only for health probes and monitoring.
- Never place admin HTTP onto a public Ingress.
- Use TLS/network isolation suited to the topology.
- Never treat tenant headers as authentication for Remote Storage.

If Query/Collector uses a custom storage server, inspect both the gRPC API and admin port; protecting the HTTP health/metrics port does not replace protecting the gRPC storage API.

## 13. NetworkPolicy for Kubernetes

An easily controllable deployment pattern creates separate Services for Query HTTP and OTLP while keeping management/debug listeners without public Services. Prometheus and kubelet probes receive appropriate access paths, while browsers traverse only the Ingress.

Service model:

| Service | Port | Allowed Sources |
|---|---:|---|
| `jaeger-query` | 16686 | Ingress/identity proxy |
| `jaeger-otlp` | 4317, 4318 | Application namespaces/OTel Collectors |
| `jaeger-health` | 13133 | Kubelet probes/internal monitoring |
| `jaeger-metrics` | 8888 | Prometheus |
| `jaeger-debug` | 1777, 55679, 27777 | Do not create permanently; operator-only when needed |
| `jaeger-query-grpc` | 16685 | Authorized internal workloads |

Illustrative NetworkPolicy allowing only the `monitoring` namespace to reach the metrics port:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: jaeger-allow-monitoring-metrics
  namespace: observability
spec:
  podSelector:
    matchLabels:
      app.kubernetes.io/name: jaeger
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: monitoring
      ports:
        - protocol: TCP
          port: 8888
```

This is a sample policy for a single metrics flow; if the namespace enforces default-deny, add separate rules for Ingress, OTLP, health probes, storage, and gRPC according to your actual architecture. Do not apply samples verbatim and accidentally block ingest or probes.

### Notes on Kubelet Probes

NetworkPolicy handles node/kubelet traffic differently depending on the CNI. When health endpoints bind to the pod interface, test actual probes after enabling policies. Platform-appropriate rules or probe mechanisms may be needed. Never open health endpoints to the entire cluster merely to fix probes; verify the exact source and port first.

### Do Not Publish Debug Ports

Never add `1777`, `55679`, `27777`, or `13133` to a public LoadBalancer/Ingress. If operators need to debug from local workstations, use Kubernetes `port-forward` or an authenticated bastion, and keep endpoints open only during troubleshooting.

## 14. Docker and Container Port Publishing

In Docker, map only genuinely required ports. Example deploying only for UI and OTLP:

```bash
docker run --rm --name jaeger   -p 16686:16686   -p 4317:4317   -p 4318:4318   jaegertracing/jaeger:2.23.0
```

This is only an illustrative example; configure TLS/auth for Query and OTLP per environment. Do not add `-p 13133:13133`, `-p 1777:1777`, `-p 55679:55679`, or `-p 27777:27777` without an approved operational need.

If local-only access is needed, bind host ports to loopback:

```bash
docker run --rm --name jaeger   -p 127.0.0.1:16686:16686   -p 127.0.0.1:4317:4317   jaegertracing/jaeger:2.23.0
```

Loopback host ports prevent exposing endpoints on other host interfaces. Still, verify Docker networks, container listeners, and other network routes.

## 15. Procedure for Enabling Temporary Profiling

Profiling should be enabled only for specific operational questions, such as rising CPU, growing heap, or stuck goroutines.

Safe procedure:

1. Open an incident/ticket and document why profiling is needed.
2. Select the exact pod/instance to measure; do not enable `pprof` across all replicas unnecessarily.
3. Enable `pprof` with an internal bind address.
4. Connect via `port-forward` or bastion.
5. Capture profiles over a short, bounded window.
6. Store profile files in an access-controlled location.
7. Delete files after analysis per retention policy.
8. Disable the extension or close the debug network path.
9. Verify the port is no longer listening or reachable.
10. Document findings and the operator in the ticket.

`port-forward` example:

```bash
kubectl -n observability port-forward pod/jaeger-query-0 1777:1777
```

Then `pprof` tools can connect to `localhost` on the operator's workstation. Never publish the `pprof` port via Ingress simply so one person can pull a profile.

### Protecting Profile Artifacts

CPU/heap/goroutine profile files can reveal function names, stacks, file paths, and traces of runtime data. Treat profiles as sensitive operational artifacts: store them in ACL-protected locations, never upload them to public issues, and never attach them to external tickets without review.

## 16. Verifying Configuration and Testing Endpoints

After changes, verify both configuration and actual network reachability.

### Checking Components and Listeners

- Confirm extensions exist in the binary and are enabled in `service.extensions`.
- Read startup logs to identify actual bound endpoints.
- Check listening ports inside the pod/container.
- Inspect Services, Ingresses, `hostPort`, and LoadBalancers.
- Inspect NetworkPolicies and firewalls.
- Check whether image environment variables change bind addresses.

### Testing from Two Locations

Run the same test from:

1. An authorized pod/host.
2. An unauthorized pod/host.

Expected results:

| Endpoint | Authorized Source | Unauthorized Source |
|---|---|---|
| Query HTTP | Auth succeeds through proxy | Blocked or 401 |
| Query gRPC | Valid mTLS/auth or private network | Cannot connect |
| Health | Probes/monitoring can access | Out-of-policy workloads blocked |
| Metrics | Prometheus scrapes successfully | Cannot access |
| `pprof`/`zpages`/`expvar` | Operator via tunnel when enabled | Blocked from user network |
| MCP/AI | Authenticated and authorized client | 401/403 or route disabled |

Do not check only HTTP status codes. A proxy may return a 200 HTML page even when the backend is unresponsive; inspect response bodies and backend logs.

### Checking AI Routes

- If AI is disabled, MCP initialize must not be served.
- If AI is enabled, requests without credentials must be rejected per policy.
- Valid clients must send credentials on every request.
- Invalid tenants must be rejected.
- Session IDs must not be reused across identities/tenants.
- Query listeners must not be directly reachable around the proxy.
- Turn-scoped MCP endpoints must not be assumed protected merely because `ai.auth` is enabled.

## 17. Troubleshooting Common Issues

| Symptom | Probable Cause | Remediation |
|---|---|---|
| Health probe fails after binding localhost | Kubelet connects via pod IP | Bind pod interface, restrict via network policy, and test probe |
| Prometheus cannot scrape | Metrics listener bound only to loopback or blocked by policy | Check bind address, Service, and monitoring source |
| `pprof` reachable from user network | Debug port published or bound to all interfaces | Remove Service/Ingress, bind private, and apply NetworkPolicy |
| `zPages` exposes internal data to everyone | Debug listener unrestricted | Disable extension or switch to operator-only |
| UI protected yet Query gRPC remains open | Proxy protects only HTTP 16686 | Protect 16685 with mTLS/auth or private network |
| MCP reachable even though UI hides chat | AI route still enabled in backend | Check `ai` config and call endpoint directly to verify |
| AI auth prevents browser from showing panel | Basic Auth sends no `WWW-Authenticate` challenge | Use identity-aware proxy/custom authenticator suited to browsers |
| AI agent gets 401 | MCP client lacks credentials/CA trust | Configure credentials and CA trust on the client |
| Agent cannot connect to MCP when Query uses TLS | Wrong or unconfigured `mcp.base_url` | Set scheme/authority actually reachable by the agent |
| MCP returns 404 session not found behind load balancer | Stateful session hits different replica | Enable session affinity or `stateless: true` for shared endpoints |
| Valid tenant header yet accesses wrong data | Header selects tenant without authenticating caller | Enforce tenant authorization at proxy/query interceptor |
| Reverse proxy returns 403 invalid Host header | Loopback upstream while preserving public Host | Rewrite upstream Host or evaluate guard per Jaeger docs |
| Remote Storage admin port exposed | Port 17270 mapped onto public network | Remove public mapping; allow internal health/metrics only |
| Debug port stays open despite YAML removal | Embedded config or env variable enables extension | Inspect effective config and startup logs; restart via rollout |

## 18. Hands-On Lab: Isolating Admin and AI Endpoints

Goal: deploy Jaeger Query so users access the UI exclusively via proxy, monitoring reads metrics, probes check health, and only operators can profile.

### Step 1 — Inventory Endpoints

Record role, port, path, bind address, and consumer for each endpoint. Mark which endpoints are needed in production and which are enabled only during investigations.

### Step 2 — Choose Public Path

Publish only Query HTTP via Ingress/identity proxy. Configure TLS and SSO. Keep Query gRPC private if no external client needs it.

### Step 3 — Isolate Management

Bind `healthcheckv2` to the pod interface for probe access. Allow only the Prometheus namespace to reach metrics. Do not create public Services for `expvar`, `zpages`, or `pprof`.

### Step 4 — Disable AI If Unused

Omit the `ai` block from config or use `--set extensions.jaeger_query.ai.enabled=false` with embedded configs. Verify the MCP route is no longer served.

### Step 5 — Enable AI for a Pilot Group

If needed, enable MCP/Assistant and configure `ai.auth` or an identity-aware proxy. Use dedicated test accounts rather than sharing Query administrator credentials with all agents.

### Step 6 — Test Data Authorization

Create two users or tenants with different permissions. Confirm query interceptor/proxy policies prevent users from viewing out-of-scope traces. Do not check only for 401 responses on routes.

### Step 7 — Test Debug Access

From an operator context, use `port-forward` to `pprof`/`zpages` if enabled. From a normal application pod, confirm connections are blocked.

### Step 8 — Test Bypass Paths

Attempt calling the Query pod IP and Query gRPC directly from an unauthorized network. Connections must be blocked; callers must not bypass the proxy by calling internal Services.

### Step 9 — Revoke Temporary Privileges

Disable `pprof`/`zpages` if enabled only for the lab, close `port-forward`, revoke test tokens, and re-verify Services/NetworkPolicies.

Expected outcome: authorized users access the UI through the proxy; Prometheus and kubelet probes use dedicated endpoints; debug/profiling endpoints are unreachable from application/user networks; AI works only when enabled and authenticated.

## 19. Production Checklist

- [ ] Inventoried endpoints by Jaeger role and version.
- [ ] Did not use Jaeger v1 port tables to decide Jaeger v2 exposure.
- [ ] Query HTTP 16686 is protected with TLS and authentication.
- [ ] Query gRPC 16685 is protected separately or bound privately.
- [ ] gRPC reflection is treated as part of the Query surface.
- [ ] `healthcheckv2` 13133 is restricted to probes/monitoring.
- [ ] Metrics 8888/8889 are restricted to internal monitoring systems.
- [ ] `expvar` 27777 is not public.
- [ ] `zPages` 55679 is not public.
- [ ] `pprof` 1777 is enabled only temporarily and operator-only.
- [ ] Remote Sampling 5778/5779 is restricted to required clients with appropriate TLS/mTLS.
- [ ] Remote Storage admin 17270 is restricted to probes/monitoring.
- [ ] Remote Storage gRPC 17271 is restricted to authorized Jaeger components.
- [ ] Debug ports are never published via LoadBalancer or Ingress.
- [ ] Container port publishing opens only required ports.
- [ ] NetworkPolicy restricts sources by namespace/identity.
- [ ] AI/MCP is disabled if unused.
- [ ] If AI is enabled, authentication/TLS and group authorization are configured.
- [ ] `ai.auth` is not confused with data-level authorization.
- [ ] Tenant headers are verified at the proxy; session IDs are not treated as credentials.
- [ ] Turn-scoped MCP endpoints are accounted for in the threat model.
- [ ] Proxy blocks direct access and properly handles MCP headers/SSE.
- [ ] Credentials, certificates, and profile artifacts are handled as sensitive data.
- [ ] Endpoints have been tested from both authorized and unauthorized sources.
- [ ] Procedures exist for enabling/disabling temporary profiling and auditing.

## Conclusion

Securing Jaeger v2 requires segmenting each listener by function. Query HTTP and gRPC endpoints that read traces must have TLS/authentication; health and metrics serve only probes/monitoring; `expvar`, `zpages`, and `pprof` are privileged internal endpoints; Remote Sampling and Remote Storage must be restricted by workload. AI/MCP shares the Query HTTP listener and can read span attributes, events, and errors, so it must be disabled when unused or protected with authentication, tenant authorization, and data policies. Bind addresses, Service exposure, NetworkPolicies, and reverse proxies must work together so no path bypasses the authentication layer.

## References

- [Jaeger v2.23 — Securing Jaeger Installation](https://www.jaegertracing.io/docs/2.23/deployment/security/)
- [Jaeger v2.23 — Deployment and Management Ports](https://www.jaegertracing.io/docs/2.23/deployment/)
- [Jaeger v2.23 — Architecture and Components](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2.23 — AI Assistant and MCP Server](https://www.jaegertracing.io/docs/2.23/ai/)
- [Jaeger v2.23 — MCP Server](https://www.jaegertracing.io/docs/2.23/ai/mcp-server/)
- [Jaeger v2.23 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2.23 — Remote Storage and Utilities](https://www.jaegertracing.io/docs/2.23/operations/tools/)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Collector — Troubleshooting and zPages](https://opentelemetry.io/docs/collector/troubleshooting/)
