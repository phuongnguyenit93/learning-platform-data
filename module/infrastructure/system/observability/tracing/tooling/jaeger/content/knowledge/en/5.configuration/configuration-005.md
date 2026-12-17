# Declaring jaeger_query for HTTP, gRPC, and User Interface

In Jaeger v2, the **jaeger_query** extension launches HTTP and gRPC servers to read traces from storage. The HTTP server simultaneously serves Jaeger UI, so the user interface and HTTP query API share a single listener. The gRPC server provides the Query API for applications and tools that need to query traces over Protobuf.

Configuring this extension properly requires ensuring three parts match: the trace storage backend read by the query service, the addresses/ports the HTTP and gRPC servers listen on, and the path browsers or reverse proxies use to open the UI. Opening the port without pointing the query extension to the right storage may leave the UI running but unable to find traces.

## Role of jaeger_query in Jaeger v2 Architecture

Jaeger v2 uses YAML configuration following the OpenTelemetry Collector format. Components that ingest traces reside in the receiver → processor → exporter pipeline; **jaeger_query** is the extension serving read operations after traces have been written to storage.

~~~mermaid
flowchart LR
    A["OpenTelemetry Application"] -->|"OTLP :4317 / :4318"| B["Collector pipeline"]
    B --> C["Jaeger storage exporter"]
    C --> D[("Trace storage")]
    D --> E["jaeger_query extension"]
    E --> F["HTTP :16686"]
    E --> G["gRPC :16685"]
    F --> H["Jaeger UI / HTTP Query API"]
    G --> I["QueryService Protobuf"]
~~~

The query extension is not an OTLP receiver. The default OTLP ports are **4317** for gRPC and **4318** for HTTP; those two ports receive traces from applications. The default query ports are **16685** for gRPC and **16686** for HTTP/UI. Distinguishing these two port groups avoids the common mistake of configuring applications to send traces to query ports or checking the UI on OTLP ports.

| Default Port | Protocol | Function |
| --- | --- | --- |
| **16686** | HTTP | Jaeger UI and HTTP Query API. |
| **16685** | gRPC | QueryService; API v3 Protobuf is recommended for programmatic queries. |
| **4317** | OTLP gRPC | Applications send traces to the collector. |
| **4318** | OTLP HTTP | Applications send traces to the collector. |

Ports can be changed in configuration. Synchronize endpoint values across Kubernetes Services, container port mappings, firewalls, and client configurations.

## Binding the Query Extension to Trace Storage

Jaeger uses the **jaeger_storage** extension to declare trace storage backends. The query extension references a backend by name in the **storage.traces** field. Using this reference name allows write and read components to share the same storage configuration.

Example declaring an in-memory backend:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      traces_local:
        memory:
          max_traces: 100000

  jaeger_query:
    storage:
      traces: traces_local
    grpc:
      endpoint: 0.0.0.0:16685
    http:
      endpoint: 0.0.0.0:16686

service:
  extensions: [jaeger_storage, jaeger_query]
~~~

In the example:

- **jaeger_storage.backends.traces_local** creates a trace backend named traces_local.
- **jaeger_query.storage.traces** references that exact backend name.
- **grpc.endpoint** sets the address and port of the gRPC query server.
- **http.endpoint** sets the address and port of the HTTP query server, which also serves the UI.
- Both extensions must be listed in **service.extensions** to be started.

Backend names in both sections must match exactly. If you rename **traces_local** in the storage extension but forget to update the reference in the query extension, the query server cannot initialize storage as expected.

The memory backend is suited for testing within a single process. Data resides in that process's memory and is lost when the process stops. When deploying collector and query as two separate processes, the two processes do not share the same memory space. In that case, use an external backend accessible to both processes, such as Elasticsearch, OpenSearch, Cassandra, or a supported remote storage; configure the corresponding backend name and connection details on both write and read sides.

### All-in-One Configuration to Test Query and UI

The full example below ingests OTLP traces, writes them to memory storage, and lets the query extension read traces back. This configuration is suitable for local machines or lab exercises:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      traces_local:
        memory:
          max_traces: 100000

  jaeger_query:
    storage:
      traces: traces_local
    base_path: /
    ui:
      log_access: true
    grpc:
      endpoint: 0.0.0.0:16685
    http:
      endpoint: 0.0.0.0:16686

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: traces_local

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
~~~

Start the binary with the configuration file:

~~~bash
jaeger --config config.yaml
~~~

After the process starts successfully, open **http://localhost:16686/** to access Jaeger UI. Applications send traces to OTLP gRPC on port 4317 or OTLP HTTP on port 4318. Once the exporter writes spans successfully to traces_local, the UI and query API can read data from the same backend.

This is a local configuration with memory storage. It is not suitable for long-term retention or running multiple independent query replicas. When separating collector and query roles, replace memory with a shared backend and provide appropriate storage configuration to both.

## Configuring the HTTP Query Server

The HTTP server is declared under **extensions.jaeger_query.http**. The endpoint field takes the form host:port:

~~~yaml
extensions:
  jaeger_query:
    http:
      endpoint: 0.0.0.0:16686
~~~

Common bind options:

| Endpoint | Meaning |
| --- | --- |
| **127.0.0.1:16686** | Accepts connections only from loopback on the host running Jaeger. Useful when the UI is accessed over an SSH tunnel or local reverse proxy. |
| **0.0.0.0:16686** | Listens on all IPv4 interfaces of Jaeger's runtime environment. Usually required inside containers or Pods so other hosts can connect over the network. |
| **jaeger-query.internal:16686** | Binds to a specific hostname/interface if the environment has matching network configuration and the hostname resolves at the process. |

The HTTP listener serves HTML, static UI assets, and the API. Thus, there is no need to create a separate HTTP server for the UI. Port 16686 is also the HTTP query API port; clients can call this API without interacting through a browser UI.

### HTTP Query API

The current stable HTTP API is the JSON version of QueryService v3. For example, retrieving a trace by trace ID:

~~~bash
curl -sS "http://localhost:16686/api/v3/traces/4bf92f3577b34da6a3ce929d0e0e4736"
~~~

This path returns the trace in JSON format based on the OTLP model. You can append **prettyPrint=true** to format the JSON for readability:

~~~bash
curl -sS "http://localhost:16686/api/v3/traces/4bf92f3577b34da6a3ce929d0e0e4736?prettyPrint=true"
~~~

Jaeger UI uses the v3 HTTP APIs to load traces. Other routes under **/api/** serve internal UI features such as dependencies or performance monitoring. Those internal routes may change between versions and should not be used as an integration contract for external applications. For clients requiring stable queries, prefer HTTP API v3 or gRPC QueryService v3.

### Enabling Access Logs

You can enable access logs for the query UI/API:

~~~yaml
extensions:
  jaeger_query:
    ui:
      log_access: true
~~~

Set **log_access** under **jaeger_query.ui**. Access logs help correlate HTTP requests with operator query timestamps and investigate route or client errors. Apply appropriate log retention policies and avoid logging unnecessary sensitive headers or details at the upstream proxy layer.

## Configuring the gRPC Query Server

The gRPC query server is declared under **extensions.jaeger_query.grpc**:

~~~yaml
extensions:
  jaeger_query:
    grpc:
      endpoint: 0.0.0.0:16685
~~~

Port **16685** serves **jaeger.api_v3.QueryService** with Protobuf payloads based on the OTLP model. The gRPC v3 API is the recommended choice for applications needing programmatic queries. Jaeger still supports legacy QueryService API v2 for compatibility with existing clients.

gRPC is well suited when clients want IDL and stubs generated from Protobuf, structured data transfer, and gRPC mechanisms instead of handling JSON/HTTP manually. Clients need the endpoint, service definition, and the TLS/authentication policy required by the query server.

You can inspect the gRPC server using `grpcurl` if reflection is enabled in the binary:

~~~bash
grpcurl -plaintext localhost:16685 list
~~~

The output lists the gRPC services advertised by the server. In TLS-enabled environments, do not use **-plaintext**; configure the CA and appropriate client/server certificates. If reflection is restricted or the client does not support reflection, use Jaeger's Protobuf IDL files to generate a client and call QueryService.

An HTTP reverse proxy does not automatically protect the gRPC listener. If the HTTP UI is protected via a proxy while port 16685 remains directly open, clients on the network can access the gRPC query API according to the host's network policy. Bind gRPC to an internal interface or configure TLS and authentication independently for gRPC.

## Serving Jaeger UI and Customizing the Interface

Jaeger UI is served directly on the query extension's HTTP endpoint. When opening the root address, the browser downloads HTML and static assets; searching services, operations, and traces continues to call the HTTP query API.

You can specify a UI configuration file with **ui.config_file**:

~~~yaml
extensions:
  jaeger_query:
    ui:
      config_file: /etc/jaeger/ui-config.json
      log_access: true
~~~

The UI file can be in JSON or JavaScript format. With JSON, the file directly contains the configuration object. With JavaScript, the file must define a top-level function named **UIConfig()** that returns the configuration object; omitting this function can prevent the query service from loading UI configuration at startup.

Simple JSON file example:

~~~json
{
  "themes": {
    "enabled": true
  },
  "dependencies": {
    "menuEnabled": true,
    "dagMaxNumServices": 200
  },
  "monitor": {
    "menuEnabled": false
  },
  "search": {
    "maxLookback": {
      "label": "2 Days",
      "value": "2d"
    },
    "maxLimit": 1500
  },
  "criticalPathEnabled": true,
  "traceIdDisplayLength": 16
}
~~~

Fields in the example:

- **themes.enabled** enables the toggle allowing users to switch between light and dark themes. Disabled by default.
- **dependencies.menuEnabled** controls the Dependencies button; **dagMaxNumServices** caps the number of services before the dependency graph is disabled to prevent oversized rendering.
- **monitor.menuEnabled** controls the Monitor tab. Enable it only when SPM data and the corresponding metrics storage are configured.
- **search.maxLookback** limits the maximum search time intervals shown; **search.maxLimit** limits the result count.
- **criticalPathEnabled** enables critical path visualization.
- **traceIdDisplayLength** controls how many trace ID characters are displayed in the UI, making lists easier to read.

UI config governs frontend presentation and behavior. It does not replace storage configuration, open HTTP/gRPC ports, or grant access permissions. If the JSON file is unreadable, syntactically invalid, or not mounted at the right path inside the container, the query service may fail when loading UI config.

### Monitor Tab and Metrics Storage

The Jaeger query extension can read a dedicated metrics backend to power Service Performance Monitoring. If using SPM, declare the metrics backend in **jaeger_storage.metric_backends**, then reference its name in **jaeger_query.storage.metrics**. The UI file can enable the Monitor menu via **monitor.menuEnabled**.

Abbreviated configuration example:

~~~yaml
extensions:
  jaeger_storage:
    metric_backends:
      metrics_prometheus:
        prometheus:
          endpoint: http://prometheus:9090

  jaeger_query:
    storage:
      traces: traces_local
      metrics: metrics_prometheus
    ui:
      config_file: /etc/jaeger/ui-config.json
~~~

This snippet assumes the **traces_local** trace backend is already declared in the same storage extension. The metrics backend must be configured and populated with appropriate data; merely enabling the Monitor menu in the UI does not generate RED metrics or replace a Prometheus system.

## Configuring base_path Behind a Reverse Proxy

By default, Jaeger UI and HTTP routes are served at the host's root path. When sharing a hostname with other applications, a reverse proxy can place Jaeger under a prefix, for example:

~~~text
https://observability.example.com/jaeger/
~~~

Jaeger distinguishes the external prefix seen by the browser from the internal prefix forwarded by the proxy to Jaeger. **base_path** describes the internal prefix that Jaeger receives; the reverse proxy is responsible for mapping the public URL to the internal path.

| Proxy Forwards to Jaeger | base_path Value |
| --- | --- |
| Sends requests to root, e.g., proxy strips the /jaeger prefix before forwarding | **/** |
| Preserves the /jaeger prefix in the path sent to Jaeger | **/jaeger** |
| Rewrites external prefix to another internal prefix, e.g., /observe | **/observe** |

Configuration example:

~~~yaml
extensions:
  jaeger_query:
    base_path: /jaeger
    http:
      endpoint: 0.0.0.0:16686
~~~

The **base_path** value must start with a forward slash and must not contain **..** or double slashes. Trailing slashes are stripped. Starting from Jaeger v2.18.0, the UI automatically detects the external prefix from the browser URL on page load; the query service still needs `base_path` to match the internal path forwarded by the proxy.

When the UI loads the main page but CSS, JavaScript, or API calls return 404, check the proxy's forward/strip/rewrite rules and `base_path` first. Do not blindly set `base_path` to match the public URL if the proxy already strips the prefix before forwarding requests.

## Securing HTTP, gRPC, and the Query UI

The Query API permits reading traces, span attributes, events, and operational metadata. Even though it does not write traces, the readable data can still contain sensitive application information. Query endpoints should not be publicly exposed without an access control policy.

Key principles:

- In local environments, publish the HTTP port only on host loopback if access is only needed from that machine. Inside containers, the endpoint may need to bind **0.0.0.0**, while host port mapping can be restricted to **127.0.0.1**.
- In shared environments, configure TLS and authentication on the query server or a managed reverse proxy; restrict direct access to the listener.
- HTTP and gRPC must be protected separately. An HTTP reverse proxy does not automatically protect the gRPC port.
- If configuring TLS directly in Jaeger, source certificates and private keys from a secret store; never put private keys in configuration files or source control.
- Verify firewalls, Kubernetes NetworkPolicy, Ingress, and Services so only required clients can reach query ports.
- Restrict trace read permissions because spans may include URLs, user details, internal errors, or business metadata.

Jaeger supports TLS and authentication configuration for both HTTP and gRPC query servers. You can use a Collector server authenticator and reference it in each listener; the authenticator must be enabled in **service.extensions**. Basic authentication must be paired with TLS to protect credentials in transit. When using a reverse proxy, block direct paths to Jaeger so clients cannot bypass the proxy's authentication layer.

## Verifying the Query Extension After Startup

After configuring and running Jaeger, check each layer in order:

1. Check startup logs to confirm **jaeger_storage** and **jaeger_query** initialized, the trace backend opened, and HTTP/gRPC listeners bound without errors.
2. Open **http://localhost:16686/**; confirm Jaeger UI serves the page and static assets load cleanly.
3. Send a test trace through the OTLP receiver on port 4317 or 4318; wait for the exporter to write to the backend.
4. Search for the trace in the UI using the right service and time range.
5. Call HTTP API v3 by trace ID to confirm HTTP query returns data.
6. Check the gRPC listener with `grpcurl` or a Protobuf client if applications require QueryService.
7. If running behind a proxy, test the public URL, internal `base_path`, and API routes under the prefix.

Common issues and troubleshooting:

| Symptom | Common Cause | How to Check |
| --- | --- | --- |
| UI cannot be opened | HTTP endpoint bound incorrectly, port not published, or firewall blocked | Check endpoint, container port mapping, Service, and network policy. |
| UI loads but shows no traces | Query storage references wrong backend or collector writes to different storage | Compare backend names in jaeger_storage and jaeger_query.storage.traces. |
| UI returns 404 for assets or API behind proxy | base_path does not match path forwarded by proxy | Check proxy strip/rewrite rules and internal prefix received by Jaeger. |
| HTTP API reachable but gRPC fails | gRPC listener disabled, wrong port, TLS/auth mismatch, or network blocked | Check grpc.endpoint, certificates, auth, and TCP connectivity. |
| Query returns storage error | Backend unavailable, wrong connection details, or query and collector use different configs | Read extension/storage logs and verify actual backend. |
| Monitor tab has no data | Metrics backend unconfigured, no RED metrics, or UI menu disabled | Check metric_backends, storage.metrics, metric source, and monitor.menuEnabled. |
| Jaeger fails to start after adding UI config | Invalid JSON syntax, wrong path, or JS file missing UIConfig() | Check mount, read permissions, and file format. |

## Choosing Configuration by Environment

| Environment | HTTP/gRPC Endpoint | UI and Security |
| --- | --- | --- |
| Local machine | HTTP 127.0.0.1:16686; gRPC 127.0.0.1:16685 if no off-host clients needed | UI at root; memory storage usable for testing. |
| Local container | Bind 0.0.0.0 inside container; publish host port to loopback if local-only | UI at root; restrict host port mapping. |
| Internal Kubernetes | Bind to Pod interface, expose via ClusterIP Service | Internal Ingress or authenticated proxy; use TLS and NetworkPolicy. |
| Shared environment | Listeners open only on trusted network or behind proxy | Enable authentication/TLS, restrict trace read access, and monitor access logs. |

It is unnecessary to enable both HTTP and gRPC for every system. If only Jaeger UI is used, the HTTP query listener is required; enable gRPC only when clients or tools need QueryService. If using both, document the endpoint in client configurations and security policies for each protocol.

## References

- [Jaeger v2 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2 – APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/)
- [Jaeger v2 – Frontend/UI Configuration](https://www.jaegertracing.io/docs/2.23/deployment/frontend-ui/)
- [Jaeger v2 – Securing Jaeger Installation](https://www.jaegertracing.io/docs/2.23/deployment/security/)
- [Jaeger v2 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/)
