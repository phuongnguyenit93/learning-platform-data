# Deploying OpenTelemetry Collector on Hosts, Containers, and Kubernetes

## Learning Objectives

After this lesson, learners can:

- Choose an appropriate Collector model: agent, gateway, or sidecar.
- Deploy Collector as a service on Linux hosts and manage it with systemd.
- Package Collector with Docker or Docker Compose and connect Java/Spring Boot applications over container networking.
- Deploy Collector on Kubernetes using Deployment, DaemonSet, Service, ConfigMap, and Secret.
- Choose where to collect logs, host metrics, application telemetry, and node/pod data.
- Configure health checks, resource requests/limits, memory limiter, queues, and persistent storage.
- Secure OTLP endpoints, manage access permissions, and avoid unintentionally exposing telemetry ingestion ports.
- Plan rollouts, upgrades, scaling, and post-deployment verification for traces, metrics, and logs.

## Context

This lesson belongs to the `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY` module. The module guides integrating OpenTelemetry into Java/Spring Boot applications to collect traces, metrics, and logs with unified context, teaching span design, propagation, sampling, semantic conventions, and telemetry export via Collector to diagnose cross-service request flows.

OpenTelemetry Collector is the component that receives, processes, and forwards telemetry. Collector can run on the same machine as the application, inside containers, on each Kubernetes node, or in a centralized gateway cluster. How it is deployed determines network paths, log reading permissions, scaling capability, queue durability, and blast radius when Collector fails.

No single deployment model fits every workload. Start from where telemetry is generated, data processing requirements, isolation level, and platform operational capabilities.

## 1. Collector Deployment Models

### 1.1. Agent

An agent is a Collector running close to the telemetry source, typically on the same host or the same Kubernetes node. Applications send OTLP to the local agent; the agent can read log files, collect host metrics, attach metadata, and forward data to a gateway/backend.

Advantages:

- Reduces the number of connections from applications to a centralized gateway.
- Can read log files and host metrics at the node level.
- Attaches node/pod metadata close to the source.
- Isolates failures and collection configurations per node.

In return, you must manage more Collector instances and synchronize configuration updates. Agents should not run stateful tasks requiring visibility across an entire distributed trace without proper routing.

### 1.2. Gateway

A gateway is a Collector running as a centralized service or cluster. Many applications/agents send telemetry to the gateway; the gateway processes, filters, samples, batches, and exports to backends.

Advantages:

- Centralizes export configuration, authentication, filtering, and routing.
- Simplifies managing credentials to backends.
- Allows sharing a single pipeline across multiple services.
- Can run processors that need visibility across multiple data sources, such as tail sampling, provided traces are routed consistently.

The gateway must be designed for the aggregated traffic of many applications. When scaling horizontally, distinguish stateless pipelines that can use standard load balancing from stateful pipelines that require Trace ID affinity.

### 1.3. Sidecar

A sidecar is a Collector running in the same pod or deployment unit as a single application. The application sends OTLP over `localhost`; the sidecar can process data specifically for that application before forwarding.

Sidecars are useful when independent configuration, tenant isolation, or separate network boundaries are needed. The downside is that every pod adds another process/container, consuming CPU and memory; as pod count grows rapidly, Collector instance count grows with it.

### 1.4. Agent Combined with Gateway

A common architecture has applications sending to an agent, the agent sending to a gateway, and the gateway exporting to backends:

```mermaid
flowchart LR
    A[Spring Boot service] --> B[Node agent]
    C[Worker service] --> B
    D[Service on another node] --> E[Node agent]
    B --> F[Collector gateway]
    E --> F
    F --> G[Telemetry backend]
```

The agent collects near the source, while the gateway manages centralized pipelines. This architecture fits when host logs/metrics or per-node metadata are needed. If you only have low-volume application telemetry, applications can send directly to the gateway to reduce component count.

### 1.5. Choosing a Model by Need

| Need | Typically Suitable Model | Considerations |
|---|---|---|
| Single host running a few applications | Collector service on the host | Log file read permissions, systemd, and shared resources. |
| Applications running via Docker Compose | Dedicated Collector container | Service DNS, config volumes, and port publishing. |
| Collecting logs/host metrics per Kubernetes node | DaemonSet agent | Host mounts, RBAC, and file read permissions. |
| Centralized processing, exporting to multiple backends | Deployment gateway | HA, queues, resource limits, and network policies. |
| Per-workload custom configuration | Sidecar | Resource overhead multiplied by pod count and lifecycle coupling. |
| Tail sampling for distributed traces | Gateway with Trace ID affinity | Every span of a trace must reach the same sampler instance. |

## 2. Pre-Deployment Preparation

Before installing Collector, identify the following details:

1. **Data sources:** Java Agent, Spring Boot SDK/starter, Prometheus scrape, log files, host metrics, or Kubernetes events.
2. **Signals to receive:** traces, metrics, logs, or a subset.
3. **Export paths:** OTLP to backend, Prometheus scrape/Remote Write, or other exporters.
4. **Version and distribution:** Core, Contrib, Kubernetes distribution, or a custom distribution containing the exact receivers/processors/exporters required.
5. **Network:** listener addresses, DNS, ports, TLS/mTLS, proxies, and firewalls.
6. **Resource budget:** CPU, memory, disk queues, and peak-hour throughput.
7. **Identity:** `service.name`, environment, cluster, namespace, node, and instance.
8. **Security:** credentials, secret storage, log read permissions, and sensitive data policies.

### 2.1. Choosing the Right Collector Distribution

OpenTelemetry Collector has multiple distributions with different sets of components. The Core distribution fits when all required components are already included; Contrib and custom distributions provide additional receivers, processors, and exporters. The Kubernetes distribution typically bundles components for Kubernetes environments.

A config containing `filelog`, `hostmetrics`, `k8sattributes`, `load_balancing`, or specific exporters may not run on a Core-only binary. Verify the component inventory of your chosen binary/image before deploying.

In production, pin a specific version and ideally pin the image digest. Avoid the `latest` tag, because a pull can change components, defaults, config schemas, or behavior without any change in your repository.

### 2.2. Standardizing Collector Configuration

Example minimal OTLP pipeline used as a baseline across environments:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 400
    spike_limit_mib: 100
  batch:

exporters:
  otlp:
    endpoint: telemetry-backend.example:4317
    tls:
      insecure: false

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
```

This is an illustrative configuration. `limit_mib` and `spike_limit_mib` must be lower than the actual memory budget allocated to Collector, leaving headroom for the runtime and other components. Endpoints, TLS certificates, authentication, and exporters must match the backend. Only enable pipelines/signals that are actually needed.

Collector only initializes components referenced in `service.extensions` or `service.pipelines`. Declaring a receiver/processor/exporter at the top of the file without wiring it into a pipeline means that component will not process telemetry.

## 3. Deploying on Linux Hosts

The host model fits when Java applications run directly on VMs or bare metal and you want Collector to operate as a system service.

### 3.1. Installing the Binary and Directory Structure

Choose a package/binary matching the OS, architecture, and Collector distribution. Directories can be organized as follows:

```text
/etc/otelcol-contrib/
  config.yaml
  certs/
/var/lib/otelcol-contrib/
  queue/
/var/log/otelcol-contrib/
```

- `/etc/otelcol-contrib`: configuration and public certificates that need to be read.
- `/var/lib/otelcol-contrib`: queue/checkpoint data when using persistent storage.
- `/var/log/otelcol-contrib`: log files if Collector logs are not sent to journald/stdout.

Create a dedicated system user such as `otelcol` and grant only required permissions. If using `filelog` to read application logs, grant read access to the exact directories/files via groups or ACLs. Do not run Collector as root just as a quick workaround for permission errors.

### 3.2. Configuring the systemd Service

Example unit file:

```ini
[Unit]
Description=OpenTelemetry Collector
After=network-online.target
Wants=network-online.target

[Service]
User=otelcol
Group=otelcol
ExecStart=/usr/bin/otelcol-contrib --config=/etc/otelcol-contrib/config.yaml
Restart=on-failure
RestartSec=5
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/var/lib/otelcol-contrib
WorkingDirectory=/var/lib/otelcol-contrib

[Install]
WantedBy=multi-user.target
```

Binary paths and executable names depend on the installed package/distribution. If Collector needs to read log files, add appropriate read permissions or bind mounts; if it needs to write queues, declare the exact directory in `ReadWritePaths`. Hardening options should be tested against actual receivers/exporters to avoid blocking required files, sockets, or network access.

If the configuration uses environment variables, reference an environment file via `EnvironmentFile=` in the unit. Keep secrets in a file with restricted permissions or a secret manager; do not put tokens in unit files or repositories.

### 3.3. Starting and Verifying the Service

Common operational commands:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now otelcol-contrib
sudo systemctl status otelcol-contrib
sudo journalctl -u otelcol-contrib -f
```

Service names may vary by package. Before enabling auto-start, verify the config using the validation mode supported by the binary, then start the service and inspect startup logs to confirm components initialized.

If using the `health_check` extension, declare the endpoint bound only to required interfaces:

```yaml
extensions:
  health_check:
    endpoint: 127.0.0.1:13133

service:
  extensions: [health_check]
```

Do not expose the health endpoint to public networks. Local monitoring or a host monitoring agent can check this endpoint.

### 3.4. Firewall and Network

Open only the ports required by telemetry sources. OTLP gRPC commonly uses `4317`, and OTLP HTTP commonly uses `4318`; these are common defaults, not mandatory. If applications are on the same host, bind listeners to loopback and configure `localhost` endpoints.

If applications are on other machines, restrict source CIDRs/firewalls and use TLS/mTLS or an appropriate authentication extension. Do not bind OTLP receivers on all interfaces and leave unauthenticated endpoints reachable from the Internet.

## 4. Deploying with Docker

Containers fit when applications and infrastructure are already managed via images. Collector can run as an independent service on the same Docker network.

### 4.1. Image and Configuration Volume

Example Docker command:

```bash
docker run -d \
  --name otel-collector \
  --restart unless-stopped \
  --user 10001:10001 \
  -p 127.0.0.1:4317:4317 \
  -p 127.0.0.1:4318:4318 \
  -v ./otel-collector.yaml:/etc/otelcol-contrib/config.yaml:ro \
  otel/opentelemetry-collector-contrib:<pinned-version> \
  --config=/etc/otelcol-contrib/config.yaml
```

Replace `<pinned-version>` with a specific version and verify the config path and UID for the image. Only publish ports to the host when needed; the example above restricts the host listener to loopback. Containers do not need published ports if only containers on the same network access them via service/container DNS.

### 4.2. Docker Compose

Example Spring Boot application and Collector on the same network:

```yaml
services:
  app:
    image: example/orders-api:1.4.0
    environment:
      OTEL_SERVICE_NAME: orders-api
      OTEL_EXPORTER_OTLP_ENDPOINT: http://otel-collector:4318
      OTEL_EXPORTER_OTLP_PROTOCOL: http/protobuf
    depends_on:
      - otel-collector

  otel-collector:
    image: otel/opentelemetry-collector-contrib:<pinned-version>
    command: ["--config=/etc/otelcol-contrib/config.yaml"]
    volumes:
      - ./otel-collector.yaml:/etc/otelcol-contrib/config.yaml:ro
    ports:
      - "127.0.0.1:4317:4317"
      - "127.0.0.1:4318:4318"
    restart: unless-stopped
```

In Compose, the `app` service reaches Collector via the hostname `otel-collector`, not `localhost`: inside the application container, `localhost` points to the application container itself. `depends_on` controls basic startup order and does not guarantee Collector is ready to accept data. Configure retries in the exporter/SDK and appropriate health checks to handle startup timing.

### 4.3. Choosing Published Ports

If only applications on the same Compose network send OTLP, omit the `ports` section so the receiver is not exposed to the host. If host access is needed for debugging, bind to `127.0.0.1`. If ingestion from other networks is needed, use firewalls, TLS/authentication, and network restrictions.

### 4.4. Non-Root and Filesystem

Run Collector with a non-root UID/GID when the image supports it. Mount configurations read-only. If using `file_storage`, mount a writable volume to the storage directory. If using `filelog`, mount log directories read-only and grant appropriate read permissions. Do not enable a `read_only` root filesystem without provisioning volumes for runtime directories that require writes.

## 5. Persistent Queues and Data Durability

The batch processor only buffers data in memory; it is not a durable queue. If you need to survive temporary backend outages or Collector restarts, configure the exporter sending queue with an appropriate storage extension.

Example configuration:

```yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/queue

exporters:
  otlp:
    endpoint: telemetry-backend.example:4317
    sending_queue:
      enabled: true
      storage: file_storage
    retry_on_failure:
      enabled: true

service:
  extensions: [file_storage]
```

Verify the example against the exact exporter and storage extension versions in use. The volume must exist, be writable, and have sufficient capacity. Persistent queues reduce the risk of data loss during temporary backend unavailability, but do not guarantee exactly-once delivery; retries can create duplicates and a full disk can still stop the queue from accepting data.

On hosts, use a dedicated filesystem or monitored data directory. With Docker, use a named volume. On Kubernetes, consider PVCs or node-local volumes depending on topology. Do not share one file queue directory across multiple Collector replicas writing concurrently unless the storage extension explicitly supports that model.

## 6. Deploying on Kubernetes

Kubernetes commonly uses two Collector tiers:

- **Agent DaemonSet:** one pod per node, receiving OTLP from workloads and collecting node data.
- **Gateway Deployment:** one or more centralized pods processing and exporting telemetry.

Sidecars can be used for workloads requiring special isolation. Avoid creating excessive Collector instances without a specific need.

### 6.1. ConfigMap Containing Collector Configuration

Example ConfigMap for the gateway:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: otel-gateway-config
  namespace: observability
data:
  config.yaml: |
    receivers:
      otlp:
        protocols:
          grpc:
            endpoint: 0.0.0.0:4317
          http:
            endpoint: 0.0.0.0:4318

    processors:
      memory_limiter:
        check_interval: 1s
        limit_mib: 700
        spike_limit_mib: 150
      batch:

    exporters:
      otlp:
        endpoint: telemetry-backend.observability.svc:4317
        tls:
          insecure: false

    extensions:
      health_check:
        endpoint: 0.0.0.0:13133

    service:
      extensions: [health_check]
      pipelines:
        traces:
          receivers: [otlp]
          processors: [memory_limiter, batch]
          exporters: [otlp]
        metrics:
          receivers: [otlp]
          processors: [memory_limiter, batch]
          exporters: [otlp]
        logs:
          receivers: [otlp]
          processors: [memory_limiter, batch]
          exporters: [otlp]
```

ConfigMaps are suitable for non-secret configuration. Do not store tokens, private keys, or passwords in ConfigMaps. Reference Kubernetes Secrets via environment variables or mounted files as supported by the exporter.

### 6.2. Gateway Deployment

Example abbreviated manifest:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: otel-gateway
  namespace: observability
spec:
  replicas: 2
  selector:
    matchLabels:
      app: otel-gateway
  template:
    metadata:
      labels:
        app: otel-gateway
    spec:
      serviceAccountName: otel-gateway
      containers:
        - name: collector
          image: otel/opentelemetry-collector-contrib:<pinned-version>
          args: ["--config=/conf/config.yaml"]
          ports:
            - name: otlp-grpc
              containerPort: 4317
            - name: otlp-http
              containerPort: 4318
            - name: health
              containerPort: 13133
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
          readinessProbe:
            httpGet:
              path: /
              port: health
            initialDelaySeconds: 5
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /
              port: health
            initialDelaySeconds: 15
            periodSeconds: 20
          volumeMounts:
            - name: config
              mountPath: /conf
              readOnly: true
      volumes:
        - name: config
          configMap:
            name: otel-gateway-config
```

CPU/memory numbers are illustrative only; measure based on actual signal volume, processors, and exporters. `memory_limiter.limit_mib` must be lower than the container memory limit, leaving headroom for the Go runtime, queues, and internal structures. If Collector uses RBAC or Secrets, add the corresponding ServiceAccount/volume mounts.

### 6.3. Internal Service for the Gateway

```yaml
apiVersion: v1
kind: Service
metadata:
  name: otel-gateway
  namespace: observability
spec:
  type: ClusterIP
  selector:
    app: otel-gateway
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: otlp-grpc
    - name: otlp-http
      port: 4318
      targetPort: otlp-http
```

In-cluster applications send to `otel-gateway.observability.svc:4317` or the corresponding HTTP endpoint. `ClusterIP` provides an internal-only endpoint; do not use `LoadBalancer`/`NodePort` unless receiving telemetry from outside the cluster is required and network protections are designed.

### 6.4. Agent DaemonSet

A DaemonSet fits when one Collector per node is needed. Applications can send OTLP to a node-local endpoint; the agent reads logs/host metrics and forwards data to the gateway.

Example skeleton manifest:

```yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: otel-agent
  namespace: observability
spec:
  selector:
    matchLabels:
      app: otel-agent
  template:
    metadata:
      labels:
        app: otel-agent
    spec:
      serviceAccountName: otel-agent
      containers:
        - name: collector
          image: otel/opentelemetry-collector-contrib:<pinned-version>
          args: ["--config=/conf/agent.yaml"]
          ports:
            - name: otlp-grpc
              containerPort: 4317
              hostPort: 4317
            - name: otlp-http
              containerPort: 4318
              hostPort: 4318
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              cpu: 500m
              memory: 512Mi
          volumeMounts:
            - name: config
              mountPath: /conf
              readOnly: true
            - name: pod-logs
              mountPath: /var/log/pods
              readOnly: true
      volumes:
        - name: config
          configMap:
            name: otel-agent-config
        - name: pod-logs
          hostPath:
            path: /var/log/pods
```

This is a skeleton illustrating the model, not a complete production manifest. `hostPort` reserves ports on the node and can affect scheduling; use platform-standard node-local discovery/host networking. If applications do not need to send directly to the agent via node IP, omit `hostPort` and choose another exposure mechanism.

When using `filelog`, mount the runtime's actual log directory and configure appropriate include paths. When using `hostmetrics`, `/proc` and `/sys` mounts/namespaces and permissions must follow receiver documentation. Do not mount the entire host filesystem when only a few data sources are needed.

### 6.5. RBAC and Kubernetes Attributes

The `k8sattributes` processor needs permission to read Kubernetes metadata via the API server. Create a ServiceAccount and Role/ClusterRole granting only required permissions, typically `get`, `list`, and `watch` for pods, namespaces, nodes, and resources actually used in extraction rules.

Do not attach a broad ClusterRole just to keep an example short. If pod metadata is only needed within one namespace, narrow the scope and permissions. Verify the processor runs before processors/policies that depend on those Resource attributes.

### 6.6. Secrets and Certificates

Create dedicated Secrets for credentials or certificates, then mount files read-only or expose them via environment variables according to exporter configuration. Do not commit Secret manifests containing real values. In production, prefer an external secret manager or platform secret management mechanism.

### 6.7. Readiness, Liveness, and Startup

The `health_check` extension provides an endpoint for probes. Readiness helps the Service stop sending traffic to unready pods; liveness helps Kubernetes restart hung processes. If a backend exporter temporarily errors, Collector can still remain active and queue data; do not design readiness so every backend glitch removes pods from the Service and triggers reconnect loops.

For Collectors with slow startup due to many components or large configurations, use a `startupProbe` to prevent the liveness probe from killing the process before initialization finishes. Probes are only one health signal and do not replace monitoring queues, exporter failures, and dropped telemetry.

### 6.8. Autoscaling and Replicas

Stateless gateways can scale via Deployment replicas and HPA based on CPU/memory or custom metrics. Consider throughput, exporter queues, retries, batch sizes, and backend capacity; adding replicas will not solve a backend bottleneck.

If pipelines include tail sampling or stateful routing, do not scale like a standard stateless gateway. Ensure all spans with the same Trace ID reach the same instance, typically via an agent-side load-balancing exporter using `routing_key: traceID` and appropriate service discovery.

## 7. Deploying with the OpenTelemetry Operator

In Kubernetes, the OpenTelemetry Operator can manage Collector custom resources, create workloads/services, and support auto-instrumentation for certain languages/frameworks. The Operator standardizes lifecycle management but does not eliminate the need to understand Collector configuration and Kubernetes permissions.

The typical workflow includes:

1. Install an Operator version compatible with the Kubernetes cluster.
2. Create an `OpenTelemetryCollector` custom resource describing the mode (`deployment`, `daemonset`, or `statefulset`), image, config, resources, and volumes.
3. Create Secrets/ConfigMaps or reference configurations supported by the CRD.
4. Inspect resources created by the Operator: pods, Services, RBAC, probes, and mounts.
5. Check Operator and Collector logs during reconciliation or reload.

CRD schemas and supported fields change across Operator releases. Do not copy an old CRD manifest into a new cluster without checking the version. The Operator also does not guarantee a receiver/exporter exists in the image; the distribution must still include the required components.

## 8. Networking, TLS, and Endpoint Protection

Collector often receives telemetry that can contain trace attributes, log bodies, resource metadata, and business context. Thus, OTLP endpoints are sensitive data ingestion points.

### 8.1. Expose Only Needed Endpoints

| Common Default Port | Role | Recommendation |
|---|---|---|
| `4317` | OTLP gRPC receiver | Allow only authorized workloads/agents to send. |
| `4318` | OTLP HTTP receiver | Enable only if applications or agents use OTLP HTTP. |
| `13133` | Health check extension | Use only for internal probes/monitoring. |
| `8888` | Internal Collector telemetry in many configs | Protect as an internal metrics endpoint; do not expose publicly by default. |

Ports can be changed in config. `containerPort` or Kubernetes Service ports only describe/expose ports; the receiver itself must actually bind to the right address and port.

### 8.2. TLS and Authentication

When data crosses untrusted networks, configure TLS/mTLS and an appropriate authentication extension. Manage CAs, certificate rotation, and client credentials according to platform lifecycle policies. Do not use `insecure: true` in production just to bypass certificate errors.

### 8.3. NetworkPolicy and Firewalls

In Kubernetes, restrict which pods/namespaces can connect to OTLP receivers using NetworkPolicy. On hosts, use firewalls to restrict sources. With Docker, restrict port publishing and network membership. Gateways should only accept authenticated agents/workloads.

### 8.4. Minimizing Sensitive Data

Use processors to filter/redact unnecessary attributes and log fields before exporting. Avoid collecting tokens, passwords, cookies, session secrets, payment data, or PII without a valid purpose. Configure log file read permissions using least privilege.

## 9. Resource Management and Performance

### 9.1. Memory Limiter and Container Memory Limit

Collector processes batches, queues, trace state, Resources, and attributes in memory. If Kubernetes limits a pod to 1 GiB, do not configure `memory_limiter` to allow Collector to consume all 1 GiB; leave headroom for the Go runtime, heap overhead, and other buffers.

Monitor:

- Process/container memory usage and RSS.
- Telemetry received and exported counts.
- Exporter queue size/capacity.
- Retries and send failures.
- Telemetry refused/dropped by memory limiter.
- CPU, GC pauses, and batch/processor latency.

### 9.2. CPU and Batching

The batch processor groups telemetry to reduce network/export overhead. Oversized batches can increase memory and latency; undersized batches increase export request counts. Tune according to throughput, payload size, and backend limits.

### 9.3. Disk Queues

If using file storage, monitor disk usage, inodes, I/O latency, and write permissions. Set appropriate quotas or volume capacities; alert before disks fill up. When a queue is full, Collector may refuse new data or retry extensively depending on the exporter/config.

### 9.4. Scaling Agents and Gateways

DaemonSets generally scale with node count; gateways scale with throughput and processing workload. Do not rely solely on average CPU. For stateful pipelines, replica count and routing strategy are part of correctness. During rollouts, membership changes can scatter in-flight traces across multiple gateways.

## 10. Configuration Updates and Rollouts

Collector reads its config at startup; do not assume every ConfigMap edit automatically applies to running processes. Some deployments require restarting pods/services or using an explicitly supported reload mechanism.

Safe rollout procedure:

1. Store configuration in version control, removing secrets from files.
2. Validate syntax and component availability using the exact binary/image version.
3. Run a canary on one node or one gateway replica.
4. Send test traces/metrics/logs and verify backends receive all signals.
5. Monitor exporter queues, retries, memory, CPU, and dropped data.
6. Expand rollout in waves.
7. Retain previous config/image versions for rollback.

In Kubernetes, you can add a ConfigMap checksum to pod template annotations so Deployments trigger rollouts when config changes. Another option is GitOps/Operator with controlled reconciliation.

Pin image versions and digests to guarantee every pod runs the same binary. Upgrading Collector versions requires checking breaking changes in component configs, defaults, feature gates, and telemetry semantics.

## 11. Post-Deployment Verification

### 11.1. Checking Processes/Pods

On hosts:

```bash
systemctl is-active otelcol-contrib
journalctl -u otelcol-contrib --since "10 minutes ago"
```

Docker:

```bash
docker ps
docker logs --since 10m otel-collector
docker inspect otel-collector
```

Kubernetes:

```bash
kubectl -n observability get pods -o wide
kubectl -n observability get svc
kubectl -n observability describe pod <collector-pod>
kubectl -n observability logs deploy/otel-gateway --since=10m
```

Replace service, container, namespace, and pod names with your actual environment values.

### 11.2. Checking Receivers and Exporters

- Confirm applications send to the correct endpoint/protocol.
- Verify receivers bind to the expected interface/port.
- Confirm Collector initialized the expected pipelines and exporters.
- Check TLS handshakes, authentication, and DNS.
- Observe exporter queues, retries, send failures, and backend rejections.

### 11.3. Sending Test Telemetry

Send an HTTP request through a Spring Boot service, then verify:

- Traces contain expected server spans and downstream spans.
- Metrics carry the service Resource identity and increment accurately.
- Logs include severity, service identity, and trace correlation if configured.
- Collector exports successfully to backends.

An HTTP 200 health check only proves the health endpoint responds. It does not prove Collector received and exported all traces, metrics, and logs.

## 12. Troubleshooting by Environment

| Symptom | Possible Cause | Resolution |
|---|---|---|
| systemd service fails to start | Wrong binary path, config path, file permissions, or component missing from distribution. | Inspect `journalctl`, validate config with the exact binary, and check permissions. |
| Collector cannot read logs | User lacks file read permissions or glob/path is wrong. | Check owner/group/ACLs and mount paths; grant least privilege. |
| Container app cannot connect to Collector | Using `localhost` instead of service DNS, port not exposed on network, or receiver bound wrongly. | Use the service hostname and check network/ports. |
| Docker port open but no telemetry received | Receiver not wired into a pipeline or bound only to container loopback. | Check config and receiver endpoints. |
| Kubernetes pod CrashLoopBackOff | Invalid config, missing component, missing Secret/volume, or memory limit too low. | Inspect pod events/logs and check image and config together. |
| Service does not route to gateway | Wrong selector/labels or mismatched port/targetPort. | Check Service endpoints and pod labels. |
| Readiness probe failing | `health_check` extension undeclared/misbound or wrong probe path/port. | Align extension endpoint with probe settings. |
| Collector OOMKilled | Buffers/queues too large, missing memory limiter, or low pod limit. | Reduce load, configure memory limiter, tune batch/queue, and increase resources after measuring. |
| Log files re-read after restart | Filelog checkpoint non-persistent or storage path changed. | Configure file storage/checkpointing and verify rotation behavior. |
| Temporary backend outage drops telemetry | No suitable retry/queue or queue full. | Configure retries, sending queues/persistent storage, and capacity alerts. |
| Scaling gateway causes traces to miss spans | Standard load balancing splits a trace across multiple tail samplers. | Route by Trace ID or separate stateful pipelines. |
| Pod running but nothing exported | Exporter unreferenced in pipeline, wrong endpoint/TLS, or sampler drops traces. | Check `service.pipelines`, exporter logs, and sampling decisions. |

## 13. Choosing Deployment Options by Scenario

### 13.1. Single VM Running Spring Boot

Run Collector as a systemd service on the same host. Applications send OTLP via loopback; Collector exports over TLS to backends. If reading log files, grant permissions to the Collector user and monitor checkpoints/storage.

### 13.2. Docker Compose for Integration Environments

Run the Collector container on the same network as applications. Applications use service DNS `otel-collector`; config is mounted read-only. Do not publish OTLP ports to the host unless needed. Use a separate volume for persistent queues when testing backend outage resilience.

### 13.3. Kubernetes Cluster Needing Host Telemetry

Use a DaemonSet agent to collect host metrics and node logs while receiving OTLP from node-local workloads. Agents forward data to the gateway Service. Grant selective RBAC and host mounts; use NetworkPolicy to restrict allowed senders.

### 13.4. Kubernetes Cluster with Many Services

Use a Deployment gateway to centralize exporting and processing. Multiple replicas can scale for stateless pipelines. If tail sampling is needed, route spans by Trace ID to the corresponding gateway sampler; do not rely on a standard round-robin Service.

## 14. Pre-Production Checklist

- [ ] Selected the right Collector distribution and version containing all needed components.
- [ ] Pinned image/binary versions; avoided `latest`.
- [ ] Clearly chose agent, gateway, or sidecar per requirements.
- [ ] Receivers/exporters properly wired into `service.pipelines`.
- [ ] Exposed only required OTLP endpoints and restricted network access.
- [ ] Enabled TLS/authentication when data traverses untrusted networks.
- [ ] Stored no credentials in ConfigMaps or repositories.
- [ ] Running non-root with least-privilege read/write permissions.
- [ ] Configured CPU/memory requests/limits and matching memory limiter.
- [ ] Configured retries/queues/storage if required durability demands it.
- [ ] Configured health checks and probes with accurate endpoints.
- [ ] For Kubernetes agents, verified host mounts, RBAC, and DaemonSet scheduling.
- [ ] For stateful gateways, verified Trace ID-based routing.
- [ ] Dashboards/alerts in place for memory, queues, exporter failures, and dropped telemetry.
- [ ] Verified traces, metrics, and logs end-to-end after rollout.
- [ ] Documented upgrade, canary, and rollback procedures.

## Conclusion

OpenTelemetry Collector can run as a host system service, a standalone container, or Kubernetes workloads such as DaemonSet, Deployment, or sidecar. Agents fit near-source collection; gateways fit centralized processing and exporting; sidecars serve cases needing dedicated isolation. Successful deployment requires selecting the right distribution, configuring networking/TLS, log read permissions, resource limits, queues/storage, health checks, and rollout workflows. For stateful pipelines like tail sampling, routing by Trace ID is a correctness requirement when scaling. After deploying, send test telemetry and verify all three signals arrive at backends; a running process or healthy probe alone is not enough to prove the entire pipeline works.

## References

- [OpenTelemetry Collector deployment patterns](https://opentelemetry.io/docs/collector/deploy/)
- [OpenTelemetry Collector on Kubernetes](https://opentelemetry.io/docs/platforms/kubernetes/collector/)
- [OpenTelemetry Collector configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Collector Contrib](https://github.com/open-telemetry/opentelemetry-collector-contrib)
- [OpenTelemetry Operator](https://github.com/open-telemetry/opentelemetry-operator)
