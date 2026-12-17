# Correlating Logs, Metrics, and Traces; Checking Supported Tracing Modules

## 1. Why combine logs, metrics, and traces?

In the **NETWORK_PROXY_NGINX** module, Nginx serves as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS. Extended topics include caching, WebSocket, gRPC, access control, rate limiting, logging, and fault diagnosis. When a system has multiple proxy layers and backends, you must observe both overall health and the journey of individual requests.

Three commonly used observability signals are:

- **Logs:** record specific events, which request occurred, which status was returned, and what error details appeared.
- **Metrics:** time-aggregated numerical data such as request rate, error ratio, latency, connections, CPU, and memory.
- **Traces:** describe a request's journey across multiple services via spans with parent/child relationships and individual durations.

```text
Client
  |
  v
Edge NGINX
  | access/error logs
  | request metrics
  | OpenTelemetry span
  |
  v
Gateway NGINX
  | access/error logs
  | upstream metrics
  | OpenTelemetry span
  |
  v
Application
  | application logs
  | application metrics
  | child spans
  |
  v
Database / internal services
  | dependency metrics and spans

        +----------------------+
        | OpenTelemetry        |
        | Collector            |
        +----------------------+
          ^        ^        ^
          |        |        |
        traces   metrics   logs
          |        |        |
          +--------+--------+
                   |
             Observability
                Backend
```

Each signal answers a different group of questions. Metrics reveal rising 5xx rates, logs help locate specific requests and causes, and traces pinpoint which hop consumed most of the time. Combining them transitions you from a broad alert straight to investigating a specific request.

This lesson focuses on three parts: designing log schemas and correlation IDs, collecting Nginx metrics, and enabling distributed tracing via the NGINX-supported OpenTelemetry module. The module-verification part helps identify available packages, compatible versions, dynamic module loading, and handling binaries without the module.

After this lesson, learners will be able to:

1. Distinguish logs, metrics, and distributed traces.
2. Select key metrics to monitor Nginx and upstreams.
3. Configure JSON access logs and correlate logs using request IDs/trace IDs.
4. Distinguish request IDs from W3C trace IDs, span IDs, and `traceparent`.
5. Verify the supported `ngx_otel_module` for NGINX Open Source or NGINX Plus.
6. Verify packages, versions, ABI, architecture, and dynamic module paths.
7. Configure the OTLP/gRPC exporter and W3C trace context propagation.
8. Choose appropriate sampling and avoid high-cardinality spans/attributes.
9. Distinguish the tracing module from metric-collection mechanisms like `stub_status`, exporters, or NGINX Agent.
10. Combine logs, metrics, and traces to investigate latency, 5xx, retries, and upstream failures.
11. Build a lab with Nginx, OpenTelemetry Collector, and a backend to observe telemetry data.
12. Design security, retention, alerts, and health checks for the telemetry pipeline.

## 2. Three observability signals complement each other

### 2.1. Logs record events

A log is a record of a specific event. With Nginx, access logs typically record:

- Request completion timestamp.
- Client address and virtual host.
- Method, URI, status.
- Request time and byte counts.
- Upstream address/status/timing.
- Request ID or trace ID if configured.

Error logs record events such as upstream connection failures, timeouts, resets, TLS errors, or configuration errors.

For example, an access log can tell you a request returned 502 and took 3 seconds. An error log can tell you Nginx could not connect to the upstream. Logs are useful when investigating a specific request or event.

### 2.2. Metrics reveal trends

Metrics are timestamped numbers, typically aggregated over intervals. Key metrics for Nginx include:

| Group | Example metrics | Question |
| --- | --- | --- |
| Traffic | requests/s, connections/s | Is traffic spiking unusually? |
| Errors | 4xx/s, 5xx/s, 429/s | Are errors or rate-limited requests rising? |
| Latency | p50, p95, p99 | How long are users waiting? |
| Upstream | active/failing servers, response time | Which backend is slow or unhealthy? |
| Connections | active, reading, writing, waiting | Is Nginx overloaded on connections? |
| Resources | CPU, memory, disk, network | Is the host/container running short on resources? |
| Cache | hit ratio, miss, bypass | Is caching offloading backends? |
| TLS | handshake rate/failures, certificate expiry | Are there HTTPS issues? |

Metrics suit dashboards and alerts. They do not retain full details of individual requests; when you need to know which request failed, switch to logs or traces.

### 2.3. Traces describe request journeys

A trace consists of multiple spans. Each span describes an operation or processing segment in the system, carrying:

- Trace ID: identifies the entire journey.
- Span ID: identifies a single span.
- Parent span ID: parent span.
- Start/end times and duration.
- Status and attributes.
- Events or links if supported by instrumentation.

Example:

```text
Trace ID: T1
|
+-- Span A: Edge NGINX (35 ms)
    |
    +-- Span B: Gateway NGINX (28 ms)
        |
        +-- Span C: Application (20 ms)
            |
            +-- Span D: Database query (12 ms)
```

Parent/child span relationships pinpoint whether time was spent in edge, gateway, application, or a dependency. A lone Nginx span only describes Nginx activity; to see application and database spans, those components must also be instrumented.

### 2.4. When to use which signal?

| Question | First signal to inspect |
| --- | --- |
| Did 5xx increase over the last 10 minutes? | Metrics |
| Why did a specific Request ID return 502? | Logs and error log |
| Which service spent 2 seconds on a request? | Trace |
| Which upstream has rising p99? | Metrics, then trace |
| Did a WAF rule or rate limit just block requests? | Logs and metrics |
| Did cache HITs reduce backend traffic? | Metrics and access logs |
| Was a request retried across multiple upstreams? | Access logs and trace |

No single signal completely replaces the other two. Metric dashboards detect issues; traces locate the slow layer; logs provide request and error facts.

## 3. Data model and identifiers

### 3.1. Request ID

Nginx provides `$request_id` to generate a request identifier. This ID is helpful for joining access logs across edge, gateway, and application when all layers forward the same header.

Example:

```nginx
proxy_set_header X-Request-ID $request_id;
add_header X-Request-ID $request_id always;
```

A Request ID is not a Trace ID. It usually identifies one HTTP handling pass at the edge. One trace can span multiple requests, messages, or background operations; conversely, a request might not be sampled for tracing.

### 3.2. W3C trace context

W3C Trace Context defines two main headers:

- **traceparent:** carries trace ID, parent span ID, and trace flags.
- **tracestate:** carries vendor-specific supplementary information.

Example `traceparent` format:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Its structure comprises version, trace ID, parent ID, and flags. Do not fabricate `traceparent` values arbitrarily to simulate instrumented tracing; use an SDK or tracing module to manage context and spans.

### 3.3. Trace ID and span ID differ

| ID | Scope | Purpose |
| --- | --- | --- |
| Request ID | One request per system convention | Search requests in logs |
| Trace ID | Entire distributed trace | Join spans across a journey |
| Span ID | One operation inside a trace | Distinguish individual services/hops |
| Parent span ID | Parent/child relationship | Build the span tree |
| Connection serial | One connection in one Nginx instance | Correlate certain error logs |

Do not put request IDs, trace IDs, or user IDs into metric labels if doing so creates unbounded cardinality. Trace IDs have virtually unlimited values; they belong in logs/traces, not metric labels.

### 3.4. Resource attributes

OpenTelemetry resources describe the entity emitting telemetry, for example:

- `service.name`: service name such as `edge-nginx` or `api-gateway`.
- `service.instance.id`: replica identifier.
- `deployment.environment.name`: environment such as `dev`/`staging`/`prod`.
- `service.version`: configuration/software version.
- `cloud.region` or `host.name` where appropriate.

Use consistent `service.name` values to separate edge Nginx, gateway Nginx, and applications. Each replica needs a distinct instance ID to analyze node skew.

### 3.5. Cardinality and sensitive data

Avoid putting the following values into metric labels or broad span attributes:

- Raw URLs containing user IDs or order IDs.
- Query strings containing tokens.
- `Authorization` or `Cookie` headers.
- Emails, phone numbers, or personal data.
- Request IDs or trace IDs as metric labels.
- Arbitrary client-supplied values.

Use route templates like `/orders/{id}` instead of `/orders/12345`. In logs, keeping request IDs/trace IDs enables searching; in metrics, prefer labels with bounded value sets such as route, method, status class, and upstream group.

## 4. Structured logs to correlate with traces

### 4.1. JSON access logs

Nginx supports `log_format` with `escape=json`. Once the OTel module is loaded, you can record request ID, trace ID, and span ID:

```nginx
http {
    log_format observability_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"service":"edge-nginx",'
          '"request_id":"$request_id",'
          '"trace_id":"$otel_trace_id",'
          '"span_id":"$otel_span_id",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":$status,'
          '"request_time":$request_time,'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_response_time":"$upstream_response_time"'
        '}';

    access_log /var/log/nginx/observability.json observability_json;
}
```

`$otel_trace_id` and `$otel_span_id` exist only when `ngx_otel_module` is loaded. If the module is not installed, a configuration referencing these variables can cause `nginx -t` to fail with `unknown variable`. Without the module, use another log format recording only `$request_id` and core fields.

### 4.2. Do not log query strings by default

The example uses `$uri` instead of `$request_uri`. `$request_uri` and `$request` can contain query strings; queries may carry access tokens, reset tokens, or personal data.

`escape=json` only escapes JSON characters. It does not redact tokens, cookies, or sensitive information. Choose minimal fields, filter data before logging, and protect log access permissions.

### 4.3. Linking logs with traces

When logs contain `trace_id` and `span_id`, operators can:

1. Look up the trace by trace ID in the tracing backend.
2. Search access logs sharing the same trace ID.
3. Compare `span_id` to see which span a log belongs to if applications log span context.
4. Compare statuses, upstreams, and latencies across layers.

Request ID remains useful for client support tickets or HTTP-request correlation. Both request ID and trace ID can be logged simultaneously.

### 4.4. Error logs and access logs

Access logs can record trace IDs using module variables. Default error logs do not support custom `log_format` like access logs. To link error logs:

- Use timestamps and node/instance.
- Record request ID/trace ID in application logs.
- Correlate connection serial and remote address where applicable.
- Inspect upstream address and status in access logs.
- Enable debug logs within a narrow scope when needed.

Do not leave debug logging enabled indefinitely; logs can grow huge and contain sensitive data.

## 5. Nginx metrics

### 5.1. Metrics do not automatically come from the tracing module

`ngx_otel_module` generates and exports distributed traces over OTLP/gRPC. It does not replace a metrics exporter for Nginx.

Metrics can be collected through:

- **`stub_status`:** basic connection/request metrics from Nginx.
- **NGINX Plus API:** advanced metrics on server zones and upstreams on NGINX Plus.
- **Prometheus exporter:** reads `stub_status` or the API and converts into Prometheus metrics.
- **NGINX Agent:** collects NGINX Open Source/Plus and host metrics, exportable via OpenTelemetry Collector.
- **Log-derived metrics:** log pipelines can aggregate statuses/latencies, though they do not replace native metrics in all cases.

Choose metric sources according to edition, modules, requirements, and existing infrastructure.

### 5.2. stub_status

The `ngx_http_stub_status_module` module provides basic metrics. Verify the binary supports this module; depending on the build, `--with-http_stub_status_module` may be needed.

Internal endpoint example:

```nginx
server {
    listen 127.0.0.1:8081;

    location = /nginx_status {
        stub_status;
        allow 127.0.0.1;
        deny all;
    }
}
```

The endpoint binds only to loopback in this example. If the exporter runs on another host/container, use a private network and appropriate ACLs. Do not expose status endpoints publicly.

Typical fields:

```text
Active connections: 291
server accepts handled requests
 16630948 16630948 31070465
Reading: 6 Writing: 179 Waiting: 106
```

- `Active connections`: currently active connections.
- `accepts`: total accepted connections.
- `handled`: total handled connections.
- `requests`: total requests served.
- `Reading`: Nginx reading request headers.
- `Writing`: Nginx sending responses.
- `Waiting`: keepalive connections waiting for the next request.

`accepts`, `handled`, and `requests` are cumulative counters since Nginx started. To compute rates, the exporter or monitoring system must take deltas over time. `stub_status` does not provide full per-route or per-upstream latency.

### 5.3. NGINX Plus API

NGINX Plus includes an admin/monitoring API for detailed metrics on upstream groups, server zones, and HTTP activity. Enable the API per documentation for your exact release and protect the endpoint via internal networks/ACLs.

Do not confuse the NGINX Plus API with `stub_status`; the two mechanisms have different data scopes. Do not assume the API endpoint exists in Nginx Open Source.

### 5.4. Prometheus exporter

A Prometheus exporter can scrape `stub_status` or the NGINX Plus API and expose a `/metrics` endpoint for Prometheus.

Typical flow:

```text
NGINX stub_status / Plus API
             |
             v
    NGINX Prometheus Exporter
             |
             v
        /metrics
             |
             v
          Prometheus
             |
             v
      Grafana / Alerting
```

The exporter is a separate component, not `ngx_otel_module`. Pin the exporter version and configure the exact data source.

### 5.5. NGINX Agent and OpenTelemetry metrics

NGINX Agent can collect metrics from NGINX Open Source and NGINX Plus alongside host metrics such as CPU, memory, disk, and network. The Agent can use a built-in OpenTelemetry Collector to export to NGINX One or compatible platforms.

This is an operational option with its own management component. Check version requirements, permissions, management plane, and collector config for your environment. Do not treat the Agent as a built-in feature enabled in every Nginx binary.

### 5.6. Metrics to put on dashboards

| Metric | Category | Usage |
| --- | --- | --- |
| requests per second | Traffic | Detect bursts and load shifts |
| status 4xx/5xx rate | Errors | Track client and server errors |
| p95/p99 request latency | Latency | Assess user experience |
| active connections | Capacity | Detect abnormal connection growth |
| upstream response time | Backend | Spot slow backends |
| upstream failure count | Reliability | Detect unhealthy servers |
| cache hit ratio | Cache | Evaluate cache effectiveness |
| rate limit rejects | Security/traffic | Track 429s and bursts |
| WAF blocks | Security | Track blocks and false positives |
| CPU/memory | Host | Detect resource shortages |
| certificate expiry | TLS | Alert on soon-to-expire certificates |

Metrics should use bounded labels such as `environment`, `service`, `instance`, `route` template, `method`, `status_class`, and `upstream_group`. Avoid labels containing IDs or arbitrary values.

## 6. Checking the ngx_otel_module tracing module

### 6.1. Role of the module

**ngx_otel_module** is a dynamic module providing distributed tracing for Nginx. It supports:

- W3C trace context propagation via `traceparent`/`tracestate`.
- Exporting spans over OTLP/gRPC to an OpenTelemetry Collector or compatible endpoint.
- Enabling/disabling tracing per `http`, `server`, or `location`.
- Setting service name, span name, and span attributes.
- Controlling sampling using Nginx variables.

This module focuses on traces. Metrics and logs still require separate collection sources.

### 6.2. Supported versions and packages

According to NGINX documentation:

| Edition | Package | Prebuilt package milestone |
| --- | --- | --- |
| NGINX Open Source | `nginx-module-otel` | From 1.25.3 |
| NGINX Plus | `nginx-plus-module-otel` | From 1.23.4 |

These milestones are package milestones stated in module documentation; not every binary or repository installs the module automatically. Verify your repository, OS, architecture, and running Nginx version.

### 6.3. Gathering binary information

Run:

```bash
nginx -v
nginx -V 2>&1
nginx -t
```

Record:

- Nginx version.
- Package source/repository.
- Configure arguments.
- OS and architecture.
- Dynamic module directory.
- Module package version if installed.

Do not mix modules from another repository with the current Nginx binary without verifying compatibility.

### 6.4. Checking packages

On Debian/Ubuntu, check:

```bash
apt-cache policy nginx nginx-module-otel
dpkg -l | grep -E 'nginx|otel'
```

On RPM systems:

```bash
dnf info nginx nginx-module-otel
rpm -qa | grep -E 'nginx|otel'
```

Package names and availability depend on repositories. Install the module from the official repository matching your Nginx binary; packages from the same release source reduce mismatch risk.

### 6.5. Checking module file and dependencies

After installation, locate the `.so` file from package metadata or the configured module directory. Example:

```bash
file /usr/lib/nginx/modules/ngx_otel_module.so
ldd /usr/lib/nginx/modules/ngx_otel_module.so
```

Paths are examples only. Verify the file exists, matches CPU architecture, and has no missing shared libraries.

Do not download `.so` files from untrusted sources and load them into Nginx. Dynamic modules execute inside the Nginx process and must come from trusted sources with verified compatibility.

### 6.6. Loading the module

Place `load_module` in the `main` context, outside `events` and `http`:

```nginx
load_module modules/ngx_otel_module.so;

events {
    worker_connections 1024;
}

http {
    # HTTP configuration
}
```

If the package installs the file elsewhere, use the actual path. Do not place `load_module` inside `server` or `location`.

### 6.7. Checking supported directives

Main directives:

| Directive | Context | Purpose |
| --- | --- | --- |
| `otel_exporter` | `http` | Endpoint and batch export |
| `otel_service_name` | `http` | `service.name` resource attribute |
| `otel_resource_attr` | `http` | Additional resource attributes |
| `otel_trace` | `http`/`server`/`location` | Enable/disable tracing or use a variable |
| `otel_trace_context` | `http`/`server`/`location` | Extract/inject/propagate/ignore context |
| `otel_span_name` | `http`/`server`/`location` | Set span name |
| `otel_span_attr` | `http`/`server`/`location` | Add span attribute |

Certain directives/resource attributes appeared in specific module versions. Read documentation for your exact version instead of copying newer directives onto an older module.

### 6.8. If the module is unsupported or fails to load

Common errors:

- `unknown directive otel_exporter`: module is not loaded or binary lacks the module.
- `cannot open shared object file`: wrong path or missing file.
- `module is not binary compatible`: module was built for a different Nginx binary.
- `undefined symbol`: ABI or dependency mismatch.
- `connection refused` when exporting: Collector is not listening on the right endpoint.
- `TLS verification failed`: wrong CA, hostname, or certificate chain.
- No spans seen: tracing is off, sampling dropped requests, or exporter failed to send batches.

Do not disable TLS verification or force-load modules to work around compatibility errors. Verify module provenance and version first.

## 7. Configuring the OpenTelemetry exporter

### 7.1. OTLP/gRPC endpoint

Basic example:

```nginx
http {
    otel_exporter {
        endpoint 127.0.0.1:4317;
    }

    otel_service_name edge-nginx;
}
```

Port 4317 is standard for OTLP/gRPC. The Collector must enable the gRPC receiver at that address. If Nginx and Collector run in different containers, the Nginx container's `localhost` is not the Collector's `localhost`; use a DNS/service name or proper network address.

### 7.2. Batch export

You can configure:

```nginx
otel_exporter {
    endpoint 127.0.0.1:4317;
    interval 5s;
    batch_size 256;
    batch_count 2;
}
```

- `interval`: maximum interval between two export runs.
- `batch_size`: maximum spans per batch per worker.
- `batch_count`: maximum pending batches per worker.

If spans exceed pending batch limits, the module may drop spans. That is why Collector availability, exporter queues/drops, and sensible sampling must be monitored.

### 7.3. TLS to the Collector

If the Collector is reachable over a network, protect telemetry with TLS:

```nginx
otel_exporter {
    endpoint https://otel-collector.internal:4317;
    trusted_certificate /etc/nginx/otel/collector-ca.pem;
}
```

CA path is an example. Verify SANs, hostname, certificate chain, and expiration. Do not disable TLS verification to fix certificate errors.

Authentication headers can be added if required by the Collector:

```nginx
otel_exporter {
    endpoint https://otel-collector.internal:4317;
    trusted_certificate /etc/nginx/otel/collector-ca.pem;
    header Authorization "Bearer REPLACE_WITH_SECRET";
}
```

Do not commit secrets to public repositories or write secrets to logs. Use controlled secret management/environment templating and restrict read permissions on configuration files.

### 7.4. Setting service name and resource attributes

```nginx
http {
    otel_service_name edge-nginx;
    otel_resource_attr deployment.environment.name staging;
    otel_resource_attr service.version "1.0.0";
}
```

Resource attributes describe the service emitting traces. Use a stable `service.name`; never use request IDs or client IPs as the service name.

The `otel_resource_attr` directive was added in module version 0.1.2. If your installed module is older, check version documentation or omit this directive to avoid `unknown directive` errors.

### 7.5. Collector receiver

A minimal Collector config to receive OTLP/gRPC and print traces to logs looks like:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317

processors:
  batch:

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

This is a lab config to test the pipeline. In production, replace the `debug` exporter with an approved tracing backend and add TLS, authentication, memory limiters, retries/queues, and monitoring per your Collector version docs.

## 8. Enabling tracing and context propagation

### 8.1. Enabling trace on a location

```nginx
location / {
    otel_trace on;
    otel_trace_context propagate;

    proxy_pass http://app_backend;
}
```

`otel_trace on` creates a trace span for requests matching the location. `otel_trace_context propagate` extracts context from incoming requests and updates context sent upstream so downstream services continue the same trace.

### 8.2. Context modes

| Value | Behavior |
| --- | --- |
| `extract` | Reads existing trace context from the request |
| `inject` | Creates a new context and overwrites existing headers |
| `propagate` | Combines extract and inject to continue incoming context and pass it upstream |
| `ignore` | Skips processing trace context headers |

Default is `ignore`. Choose `propagate` when Nginx sits between services in a distributed trace and needs to bridge context from callers to upstreams.

`inject` overwrites incoming context. Use it only when Nginx is intentionally designed to start a new context, not mechanically when you need to continue a trace from an upstream caller.

### 8.3. Span names and route templates

By default, span names are based on the location. You can set clearer names:

```nginx
map $uri $otel_route {
    ~^/orders/[0-9]+$ /orders/{id};
    ~^/users/[0-9]+$ /users/{id};
    default other;
}

server {
    location / {
        otel_trace on;
        otel_trace_context propagate;
        otel_span_name "$request_method $otel_route";
        otel_span_attr nginx.route $otel_route;

        proxy_pass http://app_backend;
    }
}
```

`map` resides in the `http` context. Route templates keep cardinality low and let dashboards group requests of the same type.

Do not use raw URIs containing order IDs or user IDs as span names. Span names should describe operations/routes, not per-request identifying data.

### 8.4. Span attributes

The module can add attributes:

```nginx
otel_span_attr nginx.virtual_host $server_name;
otel_span_attr nginx.status $status;
otel_span_attr nginx.upstream_addr $upstream_addr;
```

Pick attributes that help diagnose issues. Avoid adding raw `Authorization`, cookies, query strings, or bodies. Upstream addresses can hold multiple values and require cardinality consideration when backend pools are large.

The module also automatically adds default span attributes such as `http.method`, `http.target`, `http.route`, `http.scheme`, `http.user_agent`, and `http.status_code`. In particular, `http.target` can reflect URI/query; verify redaction policies so tokens or personal data do not leak into traces.

### 8.5. Ratio-based sampling

Tracing all traffic can drive up storage and export costs. You can sample by ratio:

```nginx
split_clients $otel_trace_id $trace_sample {
    10%     on;
    *       off;
}

server {
    location / {
        otel_trace $trace_sample;
        otel_trace_context propagate;
        proxy_pass http://app_backend;
    }
}
```

This example samples roughly 10% based on trace ID. In systems with an upstream parent sampling decision, use `$otel_parent_sampled` to honor the parent trace's decision:

```nginx
location / {
    otel_trace $otel_parent_sampled;
    otel_trace_context propagate;
    proxy_pass http://app_backend;
}
```

Sampling must be consistent across services to keep complete traces. Do not sample independently at every hop if doing so drops required spans from the same trace.

### 8.6. Tracing and special routes

You can turn off tracing for high-frequency health checks or static assets:

```nginx
location = /healthz {
    otel_trace off;
    return 200 "ok\n";
}

location /assets/ {
    otel_trace off;
    root /srv/www;
}
```

Exclude routes only when those requests never need trace investigation. If health checks cause load or errors, metrics and logs must still capture them even with tracing off.

## 9. Combining logs, metrics, and traces in operations

### 9.1. Correlation workflow

An investigation workflow can start from a metric:

1. Dashboard detects rising p99 latency.
2. Select affected service, route, and time window.
3. Find a slow trace matching that route.
4. Identify the span consuming the most time.
5. Use the trace ID to search access/application logs.
6. Read upstream status, error messages, and request metadata.
7. Check upstream, host, and dependency metrics to confirm blast radius.

```text
Metric alert
    |
    v
Select service + route + time window
    |
    v
Find slow/error trace
    |
    v
Identify slow span / failing hop
    |
    v
Search logs by trace_id / request_id
    |
    v
Compare upstream and host metrics
    |
    v
Root cause hypothesis + evidence
```

### 9.2. Example upstream error

Suppose:

- Nginx 5xx rate rises.
- p95 upstream response time rises.
- Traces show the application span taking 2.4 seconds.
- Application logs record `database pool exhausted`.
- Nginx access logs record upstream status 504.

Together, the signals point to the application waiting on the database/pool rather than TLS or client network issues. Metrics show scale, traces pinpoint where latency occurs, and logs reveal the exact cause.

### 9.3. Example TLS error

- Handshake failure metric rises.
- Nginx error log records `certificate verify failed` when calling an HTTPS upstream.
- Trace span at Nginx is incomplete or carries error status.
- Upstream connect time may rise or requests fail before receiving headers.

Check CA, hostname, certificate expiry, SNI, and trust chain. Never disable verification just to silence alerts.

### 9.4. Example cache HIT

- Nginx access log records `upstream_cache_status` `HIT`.
- Request latency is low.
- Application metrics show no corresponding request.
- Traces may contain only an Nginx span with no application span.

This is expected behavior when the cache serves responses. Do not treat missing application logs as an error when a cache `HIT` is the intended outcome.

### 9.5. Example rate limit

- 429 metrics rise by route or client group.
- Access log records status 429 and limit status.
- Requests have no application upstream span.
- Error logs may not show errors if this is a normal policy decision.

Review rate limit policies, keys, bursts, and client distribution.

## 10. Monitoring telemetry pipeline health

### 10.1. Checking from Nginx to Collector

Verify:

- Module is loaded.
- `otel_exporter` endpoint is correct.
- Collector is listening on the right IP/port.
- Nginx workers can connect to Collector.
- TLS and authentication succeed if enabled.
- Collector receives spans.
- Collector's exporter sends spans to the backend.
- No queue overflows or dropped spans occur.

A missing span in the UI could be due to sampling, module config, network, Collector processors, or backend ingestion. Check each hop.

### 10.2. Batching and drops

The exporter module buffers batches per worker. If the Collector slows down or becomes unavailable, pending batches are bounded; spans beyond the limit may be dropped.

Monitor:

- Export errors.
- Queue/batch saturation.
- Collector receiver accepted/refused spans.
- Collector exporter send failures.
- Backend ingestion lag.
- Disk/memory pressure.

Do not expand batches indefinitely. Balance memory, traffic, sampling, and Collector capacity.

### 10.3. Checking the metrics pipeline separately

If using a Prometheus exporter:

- Scrape target `UP`.
- Scrape duration.
- Sample count.
- Exporter scrape errors.
- Counter resets after Nginx restarts.
- Label cardinality.

If using NGINX Agent, inspect agent status, collector logs, pipeline config, and management-plane connectivity.

### 10.4. Time synchronization

Synchronize clocks across Nginx, Collector, applications, and observability backends via NTP or equivalent. Trace context preserves span parent/child links, yet clock skew across hosts makes timelines confusing to read.

Do not rely solely on timestamps to join logs; use trace IDs/request IDs as correlation keys.

## 11. Security and observability costs

### 11.1. Protecting telemetry endpoints

- Permit Nginx to connect to Collector only over private networks or appropriate loopback interfaces.
- Use TLS when telemetry crosses untrusted networks.
- Use authentication headers/credentials if required by Collector.
- Restrict firewalls and listeners.
- Do not expose OTLP receivers publicly.
- Rotate credentials and protect configuration files.

### 11.2. Protecting data inside spans/logs

Do not send tokens, cookies, passwords, raw queries containing personal data, or sensitive request bodies into attributes/logs. Audit default module span attributes and redaction policies in Collector/backends.

Even URI paths can contain emails, account IDs, or reset tokens. Prefer route templates and attribute allowlists.

### 11.3. Sampling and retention

Sampling cuts costs yet can miss traces of rare events. Consider:

- Head sampling at Nginx.
- Parent-based sampling to preserve trace context.
- Tail sampling at Collector when decisions require seeing the full trace.
- Custom sampling rates for sensitive routes.
- Keeping 100% of error traces if infrastructure supports that policy.

Variable-based sampling in the NGINX module does not perform tail sampling by itself. Tail sampling requires a Collector pipeline with full span visibility.

### 11.4. Cardinality and costs

- Use route templates instead of raw URLs.
- Avoid trace IDs/request IDs as metric labels.
- Limit span attributes.
- Pick suitable batch sizes and intervals.
- Set retention matching investigative value.
- Monitor dropped spans and log ingestion volume.
- Disable tracing on low-value traffic when justified.

## 12. Lab: Nginx sending traces to OpenTelemetry Collector

This lab uses Nginx with `ngx_otel_module`, OpenTelemetry Collector, and a Node.js backend. All ports bind to loopback for local single-host testing.

### 12.1. Diagram and ports

```text
curl
 |
 v
NGINX 127.0.0.1:18089
 |  ngx_otel_module
 |  access log JSON
 |
 +----------------------> OTLP/gRPC Collector
 |                         127.0.0.1:4317
 |
 v
Node.js backend
127.0.0.1:3208

NGINX stub_status
127.0.0.1:18090/nginx_status
```

| Component | Address |
| --- | --- |
| Nginx HTTP | `127.0.0.1:18089` |
| Nginx status | `127.0.0.1:18090` |
| Collector OTLP/gRPC | `127.0.0.1:4317` |
| Node.js backend | `127.0.0.1:3208` |
| Nginx access log | `/tmp/nginx-otel-access.json` |

### 12.2. Checking prerequisites

Before running:

```bash
nginx -v
nginx -V 2>&1
nginx -t
```

Confirm the `ngx_otel_module` package matches the binary and the module file exists. Verify Collector is installed or runnable in the lab. If the module is missing, stop at the package/build check step; do not add `otel` directives to an unsupported binary.

### 12.3. Creating Collector config

Create `otel-collector.yaml`:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 127.0.0.1:4317

processors:
  batch:

exporters:
  debug:
    verbosity: basic

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [debug]
```

Start Collector using the matching binary/distribution:

```bash
otelcol --config ./otel-collector.yaml
```

The executable name may be `otelcol-contrib` depending on distribution. The Collector `debug` exporter prints spans to stdout; this is a test sink, not a production backend.

### 12.4. Creating the Node.js backend

Create `app.js`:

```javascript
const http = require("node:http");

const server = http.createServer((req, res) => {
  const record = {
    time: new Date().toISOString(),
    method: req.method,
    url: req.url,
    requestId: req.headers["x-request-id"] || null,
    traceparent: req.headers.traceparent || null,
    tracestate: req.headers.tracestate || null
  };

  console.log(JSON.stringify(record));

  res.writeHead(200, {
    "Content-Type": "application/json",
    "Cache-Control": "no-store"
  });

  res.end(JSON.stringify(record) + "\n");
});

server.listen(3208, "127.0.0.1", () => {
  console.log("observability lab backend listening on 127.0.0.1:3208");
});
```

Run:

```bash
node app.js
```

The backend logs the `traceparent` received from Nginx. This lab does not yet instrument Node.js with an OTel SDK, so Collector receives only Nginx's span; to obtain application child spans, instrument the backend with the OpenTelemetry SDK.

### 12.5. Configuring Nginx

In the `main` context, load the module:

```nginx
load_module modules/ngx_otel_module.so;
```

Inside HTTP context:

```nginx
worker_processes 1;

events {
    worker_connections 256;
}

http {
    upstream obs_backend {
        server 127.0.0.1:3208;
    }

    map $uri $otel_route {
        ~^/orders/[0-9]+$ "/orders/{id}";
        default other;
    }

    otel_exporter {
        endpoint 127.0.0.1:4317;
        interval 5s;
        batch_size 128;
        batch_count 2;
    }

    otel_service_name nginx-observability-lab;

    log_format observability_json escape=json
        '{'
          '"time":"$time_iso8601",'
          '"request_id":"$request_id",'
          '"trace_id":"$otel_trace_id",'
          '"span_id":"$otel_span_id",'
          '"method":"$request_method",'
          '"uri":"$uri",'
          '"status":$status,'
          '"request_time":$request_time,'
          '"upstream_addr":"$upstream_addr",'
          '"upstream_status":"$upstream_status",'
          '"upstream_response_time":"$upstream_response_time"'
        '}';

    access_log /tmp/nginx-otel-access.json observability_json;

    server {
        listen 127.0.0.1:18089;
        server_name obs.lab.test;

        location / {
            otel_trace on;
            otel_trace_context propagate;
            otel_span_name "$request_method $otel_route";
            otel_span_attr nginx.route $otel_route;

            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://obs_backend;
        }
    }

    server {
        listen 127.0.0.1:18090;
        server_name localhost;

        location = /nginx_status {
            stub_status;
            allow 127.0.0.1;
            deny all;
        }
    }
}
```

If the module path differs, substitute the actual file. If `stub_status` is not compiled into the binary, omit the status server from the lab or install/build Nginx with that module. Do not place `load_module` inside the HTTP context.

### 12.6. Validating config and starting

```bash
nginx -t -c ./nginx.conf
nginx -c ./nginx.conf
```

If the lab config needs a separate prefix, use `-p` pointing to the lab directory. Check listeners:

```bash
ss -lntp | grep -E '18089|18090|4317|3208'
```

Confirm Collector, backend, and Nginx are all listening on the intended loopback addresses.

### 12.7. Sending requests

```bash
curl --noproxy '*' -i \
  --resolve 'obs.lab.test:18089:127.0.0.1' \
  http://obs.lab.test:18089/hello
```

Expectations:

- Nginx returns HTTP 200.
- Response/backend log has `X-Request-ID`.
- Backend receives `traceparent` injected/propagated by Nginx.
- Access log has `request_id`, `trace_id`, and `span_id`.
- Collector debug output prints Nginx's span after the batch interval.

### 12.8. Testing multiple routes

```bash
curl --noproxy '*' http://127.0.0.1:18089/orders/123
curl --noproxy '*' http://127.0.0.1:18089/orders/456
```

Both requests have different trace IDs yet share the same route-template span name `/orders/{id}`. This groups traces by operation type without creating separate span names for each order ID.

### 12.9. Checking basic status metrics

```bash
curl --noproxy '*' http://127.0.0.1:18090/nginx_status
```

Expect Nginx to return `Active connections`, `accepts`, `handled`, `requests`, and `Reading`/`Writing`/`Waiting`. These are basic metrics; Prometheus metrics require a separate exporter or agent.

### 12.10. Inspecting logs and Collector

View access logs:

```bash
cat /tmp/nginx-otel-access.json
```

Locate the trace ID in Collector output and match it with `trace_id` in the access log. Confirm the backend log shows the corresponding `traceparent`.

If Collector does not show spans yet, check:

1. `otel_trace on` applies to the matched location.
2. `otel_exporter` endpoint is correct.
3. Collector listens for OTLP/gRPC on 4317.
4. Firewall/network allows connections.
5. Module version supports the used directives.
6. Batch interval has elapsed and Collector output is being observed.

### 12.11. Cleaning up the lab

Stop the lab Nginx using its configured PID file, stop Node.js with Ctrl+C, and stop Collector. Remove files only inside the lab directory and lab access logs once investigation finishes. Do not stop or delete production services.

## 13. Verifying modules and troubleshooting

### 13.1. Compatibility checklist

| Check | Question |
| --- | --- |
| Nginx edition | Open Source or Plus? |
| Nginx version | Within supported package/module range? |
| Repository | Where did the package come from? |
| Architecture | Does `.so` module match CPU architecture? |
| ABI/build | Compatible with running Nginx binary? |
| Module path | Does `load_module` point to the right file? |
| Dependencies | Are shared libraries satisfied? |
| Collector | Is OTLP/gRPC receiver listening? |
| TLS | Are CA/hostname/credentials valid? |
| Config | Does `nginx -t` succeed? |

### 13.2. Verification commands

```bash
nginx -v
nginx -V 2>&1
nginx -t
file /usr/lib/nginx/modules/ngx_otel_module.so
ldd /usr/lib/nginx/modules/ngx_otel_module.so
ss -lntp
```

Adjust module path to match the actual package. Do not share full `nginx -T` output or logs externally without reviewing and redacting internal details.

### 13.3. Common errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `unknown directive otel_exporter` | Module not loaded or binary unsupported | Check package, `load_module`, and `nginx -t` |
| `unknown variable otel_trace_id` | Module not loaded while log format references variable | Use fallback log format or install module |
| `cannot open ngx_otel_module.so` | Wrong path or missing file | Check package/module directory |
| `module not binary compatible` | Module built for different Nginx binary | Install matching repo/version package or build for target |
| `undefined symbol` | ABI/dependency mismatch | Inspect binary, module, and shared libraries |
| Collector connection refused | Collector not listening or wrong endpoint | Check receiver and address/port |
| Missing spans | Tracing off, sampling off, or export error | Check `otel_trace`, parent sampling, and Collector |
| Trace split into multiple traces | Context not propagated or upstream drops header | Check `traceparent`/`tracestate` and `otel_trace_context` |
| Trace lacks application span | Application not instrumented | Install suitable OTel SDK/agent in application |
| Span name has millions of values | Raw URI/ID used as span name | Normalize route templates |
| Collector drops spans | Queue/batch full or Collector overloaded | Tune sampling, batching, Collector capacity, and monitoring |
| TLS export failure | Wrong CA, SAN, hostname, or clock | Check certificate chain and `trusted_certificate` |
| Metrics absent from trace exporter | Confusing tracing module with metrics exporter | Configure `stub_status`, Plus API, exporter, or Agent |
| Metric counters reset | Nginx restart/reload or exporter reset | Handle counter resets in queries |
| 429/5xx rise without traces | Sampling or request rejected before trace creation | Correlate metrics and access logs |

### 13.4. Ordered investigation

1. Confirm Nginx version/edition and package source.
2. Check module file and dependencies.
3. Run `nginx -t`.
4. Confirm `otel_exporter` and `otel_trace` are applied.
5. Check trace context mode.
6. Check Collector receiver.
7. Check Collector's exporter/backend.
8. Correlate access logs with trace ID.
9. Check sampling and batch/drops.
10. Check application instrumentation.
11. Check the separate metrics pipeline.
12. Audit redaction, cardinality, and telemetry access permissions.

## 14. Common misconceptions

| Misconception | Reality |
| --- | --- |
| Logs, metrics, and traces are the same data type | They have different structures and purposes |
| `ngx_otel_module` exports Nginx metrics | This module provides distributed tracing; metrics need separate sources |
| NGINX Open Source has no official OTel module | The `nginx-module-otel` package exists from the milestone documented by NGINX |
| Every Nginx binary includes the module built in | Usually requires installing a dynamic module and `load_module` |
| NGINX Plus and Open Source share the same package name | Package names and support milestones differ |
| Request ID is a Trace ID | Request ID correlates logs; Trace ID links spans |
| `traceparent` can be crafted arbitrarily | SDK/modules must manage valid trace context |
| `otel_trace on` automatically creates application spans | It creates spans for Nginx; applications need their own instrumentation |
| `otel_trace_context inject` is always better than `propagate` | `inject` overwrites existing context; choose according to topology |
| Enabling 100% tracing is always safe | Heavy traffic can create substantial export/storage costs |
| Trace ID is a good metric label | Cardinality is far too high; keep trace IDs in logs/traces |
| `escape=json` masks sensitive data | It only escapes JSON; it does not redact secrets |
| `stub_status` provides full upstream latency | It provides only basic status |
| NGINX Plus API exists in OSS | Advanced monitoring API is an NGINX Plus feature |
| Collector receiving a trace means the backend stored it | Collector still has to process and export to the backend |
| Missing application span proves Nginx failed to forward request | The application may simply lack instrumentation |
| Access log and trace must appear simultaneously | Batch exports/log buffering can delay data |
| Trace context replaces Request ID in every scenario | The two identifiers serve different goals and scopes |

## 15. Practice exercises

### Exercise 1 — Choosing signals

A dashboard shows rising p99 and rising 5xx. State the order in which to use metrics, traces, and logs to find the root cause.

### Exercise 2 — Distinguishing IDs

Explain differences among Request ID, Trace ID, Span ID, and connection serial. Give a scenario where a request has no trace yet still has a Request ID.

### Exercise 3 — Checking modules

An Nginx host reports `unknown directive otel_exporter`. Write a procedure checking edition, version, package, `load_module`, module path, and ABI.

### Exercise 4 — Configuring exporter

Write an `otel_exporter` configuration using OTLP/gRPC to an internal Collector, setting `service.name` and enabling tracing for a location.

### Exercise 5 — Propagating trace context

Distinguish `extract`, `inject`, `propagate`, and `ignore`. Select the suitable mode for an Nginx reverse proxy sitting between edge and application.

### Exercise 6 — Sampling

Design 10% request sampling by trace ID. Explain why independent sampling at each proxy should be avoided and when to use parent-based sampling.

### Exercise 7 — Metrics pipeline

Compare `stub_status`, NGINX Plus API, Prometheus exporter, and NGINX Agent. Identify a suitable solution for Nginx Open Source.

### Exercise 8 — Analyzing slow upstream

A trace shows a 1.8-second Nginx span and a 1.6-second application span. Application logs record `database pool timeout`. Identify which evidence points to the dependency as the cause.

### Exercise 9 — Cardinality

A team proposes putting raw URI, user ID, and trace ID as labels in Prometheus. Explain the risks and propose alternative route templates/labels.

### Exercise 10 — Securing telemetry

Design network/TLS/authentication for an OTLP receiver. List data that must never be written into spans/logs.

### Exercise 11 — Lab

Deploy Nginx, Collector, and the Node.js backend. Send a request and verify `traceparent` at the backend, spans at Collector, trace ID in access logs, and `stub_status` metrics.

### Exercise 12 — Diagnosing missing traces

A request has an access log yet does not appear in the tracing backend. Build a checklist covering sampling, exporter batching, network, Collector receiver, and backend exporter.

### Acceptance criteria

- Accurately distinguish logs, metrics, and traces.
- Design correlation across request ID, trace ID, and span ID.
- Properly verify `ngx_otel_module` for your NGINX edition/version.
- Load dynamic modules in the `main` context and verify ABI/dependencies.
- Configure OTLP/gRPC exporter and W3C context propagation.
- Choose sampling and span attributes with bounded cardinality.
- Distinguish the tracing module from the metrics pipeline.
- Use `stub_status`/Plus API/exporters/Agent within their intended scope.
- Combine metrics, traces, and logs to investigate upstream latency/5xx.
- Complete the lab and inspect data across Nginx, Collector, and backend.
- Protect telemetry endpoints and sensitive data.

## 16. Official references

- [NGINX Module ngx_otel_module](https://nginx.org/en/docs/ngx_otel_module.html): package availability, directives, trace context, span attributes, and embedded variables.
- [NGINX Open Source installation](https://docs.nginx.com/nginx/admin-guide/installing-nginx/installing-nginx-open-source/): packages and dynamic modules for NGINX Open Source.
- [NGINX Agent — Export NGINX instance metrics](https://docs.nginx.com/nginx-one-console/agent/configure-otel-metrics/): collecting NGINX Open Source/Plus and host metrics via OpenTelemetry Collector.
- [NGINX Stub Status Module](https://nginx.org/en/docs/http/ngx_http_stub_status_module.html): basic connection and request status.
- [NGINX Plus API](https://nginx.org/en/docs/http/ngx_http_api_module.html): NGINX Plus management and metrics API.
- [NGINX Log Module](https://nginx.org/en/docs/http/ngx_http_log_module.html): access logs, `log_format`, and JSON escaping.
- [OpenTelemetry Documentation](https://opentelemetry.io/docs/): signals, SDKs, Collector, context propagation, and semantic conventions.
- [OpenTelemetry Collector](https://opentelemetry.io/docs/collector/): receivers, processors, exporters, and pipelines.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent` and `tracestate`.
- [Prometheus Documentation](https://prometheus.io/docs/introduction/overview/): metrics, scrape model, and labels.
