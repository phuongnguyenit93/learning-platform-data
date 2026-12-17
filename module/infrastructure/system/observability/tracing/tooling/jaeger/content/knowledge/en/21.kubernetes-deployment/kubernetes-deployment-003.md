# Managing Jaeger v2 with the OpenTelemetry Operator

Jaeger v2 is a distributed tracing backend built on top of OpenTelemetry Collector. Therefore, on Kubernetes, the appropriate deployment approach is to declare an **OpenTelemetryCollector** resource and let the **OpenTelemetry Operator** manage the Jaeger workload lifecycle. Jaeger v2 configuration uses the same receiver, processor, exporter, and extension model as OpenTelemetry Collector; Jaeger-specific extensions handle trace storage and provide the query API/UI.

This lesson guides you through deploying a Jaeger v2 all-in-one instance for learning, sending traces over OTLP, opening the query UI, and transitioning the configuration to a persistent storage model for real environments.

## Objectives

After completing this lesson, you will be able to:

- Explain the roles of the OpenTelemetry Operator and the `OpenTelemetryCollector` resource when operating Jaeger v2.
- Create a Jaeger v2 instance that receives traces via OTLP/gRPC or OTLP/HTTP.
- Understand how receivers, processors, `jaeger_storage_exporter`, `jaeger_storage`, and `jaeger_query` work together.
- Inspect Deployments, Services, Pods, logs, and reconciliation status on Kubernetes.
- Recognize the limitations of in-memory storage and the requirements when moving to production storage.

## 1. Why Does Jaeger v2 Use the OpenTelemetry Operator?

Jaeger v2 is built on OpenTelemetry Collector. A single Jaeger process can perform one or more roles, such as collector receiving traces, query serving the API/UI, ingester reading data from Kafka, or all-in-one combining collector and query. Jaeger v2 configuration is YAML in OpenTelemetry Collector format.

The OpenTelemetry Operator is a Kubernetes controller. The Operator watches `OpenTelemetryCollector` resources, then creates and updates the resources needed to run the Collector. When the image, replica count, or config changes, the Operator reconciles the live state to match the declaration in that resource.

When using the Jaeger v2 image, the Jaeger process itself runs inside the Pod. The OpenTelemetry Operator is responsible for managing the Kubernetes workload; the Operator does not replace Jaeger storage, provision a database cluster, or decide application sampling policies.

Distinguish between the two Operators:

- **The legacy Jaeger Operator** is marked deprecated and only supports the retired Jaeger v1.
- **The OpenTelemetry Operator** manages Jaeger v2 through the `OpenTelemetryCollector` resource.

Therefore, when deploying Jaeger v2, use the documentation and CRDs of the OpenTelemetry Operator. Do not apply Jaeger v1 CRDs such as the `Jaeger` custom resource to a Jaeger v2 image.

## 2. Architecture and Data Flow

A simple all-in-one configuration has the following processing flow:

    Instrumented application
        |
        | OTLP/gRPC :4317 or OTLP/HTTP :4318
        v
    Kubernetes Service
        |
        v
    Jaeger v2 - OTLP receiver
        |
        v
    Processor (memory_limiter, batch)
        |
        v
    jaeger_storage_exporter
        |
        v
    jaeger_storage backend
        |
        v
    jaeger_query
        |
        | HTTP :16686 / gRPC :16685
        v
    Jaeger UI and Query API

The OpenTelemetry Operator watches the `OpenTelemetryCollector` custom resource and reconciles the corresponding Deployment, Service, and configuration. Applications send spans to Jaeger's Service; Jaeger writes spans to the declared backend. The `jaeger_query` extension reads from the same backend to return results to the UI and API.

| Component | Role |
|---|---|
| OpenTelemetry Operator | Watches custom resources and manages Collector workloads on Kubernetes |
| OpenTelemetryCollector | Declares image, deployment mode, extra ports, and Jaeger configuration |
| OTLP receiver | Receives spans over gRPC or HTTP |
| Processor | Limits memory and batches spans before writing |
| jaeger_storage | Declares trace and metrics storage backends |
| jaeger_storage_exporter | Writes spans to a registered trace backend |
| jaeger_query | Provides the Query API and Jaeger UI |
| Storage backend | Stores data for querying; the memory backend is only suitable for demos |

Common ports:

| Port | Protocol | Purpose |
|---|---|---|
| 4317 | gRPC | Receive OTLP |
| 4318 | HTTP | Receive OTLP |
| 16686 | HTTP | Jaeger UI and Query API |
| 16685 | gRPC | Jaeger Query API |

The Service created by the Operator usually exposes the receiver ports declared in the config. The UI port belongs to the `jaeger_query` extension; it can be declared explicitly in the `ports` field of the custom resource and verified on the Service after reconciliation.

## 3. Preparing Kubernetes and Installing the OpenTelemetry Operator

Before deploying, you need:

- A Kubernetes cluster with permissions to create namespaces, CRDs, Deployments, Services, Secrets, and related resources.
- An OpenTelemetry Operator version compatible with the running Kubernetes version.
- Certificates for the admission webhook as required by the Operator installation method. Some installation paths require installing `cert-manager` first.
- A dedicated namespace for observability.
- A storage backend supported by Jaeger v2 if traces must persist across Pod restarts.

Create the namespace:

    kubectl create namespace observability

Install the OpenTelemetry Operator following the guide for your selected release. The example below uses the latest release manifest for demonstration in a test environment:

    kubectl apply -f https://github.com/open-telemetry/opentelemetry-operator/releases/latest/download/opentelemetry-operator.yaml

In production, replace `latest` with the manifest of a tested Operator version and pin that version in your deployment pipeline. Install webhook certificate providers if required by the release or installation method.

Verify the Operator and CRD:

    kubectl get pods -n opentelemetry-operator-system
    kubectl get crd opentelemetrycollectors.opentelemetry.io

Create the Jaeger instance only after the Operator Pod is Ready and the `OpenTelemetryCollector` CRD is registered.

## 4. Creating a Jaeger v2 All-in-One Instance

Create a file named `jaeger-v2.yaml` with the following content. Replace the image value with a specific Jaeger v2 tag tested in your environment. Do not use the `latest` tag for deployments that require reproducibility or rollback.

    apiVersion: opentelemetry.io/v1beta1
    kind: OpenTelemetryCollector
    metadata:
      name: jaeger-v2
      namespace: observability
    spec:
      mode: deployment
      replicas: 1
      image: jaegertracing/jaeger:<jaeger-v2-version>
      ports:
        - name: jaeger
          port: 16686
      config:
        extensions:
          jaeger_storage:
            backends:
              memstore:
                memory:
                  max_traces: 100000
          jaeger_query:
            storage:
              traces: memstore
            http:
              endpoint: 0.0.0.0:16686
            grpc:
              endpoint: 0.0.0.0:16685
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
            limit_percentage: 75
            spike_limit_percentage: 15
          batch:
            timeout: 5s
        exporters:
          jaeger_storage_exporter:
            trace_storage: memstore
        service:
          extensions: [jaeger_storage, jaeger_query]
          pipelines:
            traces:
              receivers: [otlp]
              processors: [memory_limiter, batch]
              exporters: [jaeger_storage_exporter]

In this manifest:

- **image** selects the Jaeger v2 binary. The image must contain the components declared in `config`.
- **mode: deployment** instructs the Operator to manage the workload as a Deployment.
- **replicas: 1** fits the learning example. Do not increase replicas for a memory backend expecting Pods to share the same data.
- **ports** explicitly adds HTTP port 16686 for the Jaeger UI. OTLP ports are generated from the receivers in the configuration; verify them on the actual Service.
- **jaeger_storage.backends.memstore** registers an in-memory backend named `memstore` and caps the number of retained traces.
- **jaeger_query.storage.traces** points queries to the same `memstore` backend.
- **jaeger_storage_exporter.trace_storage** points trace writes to the same `memstore` backend.
- **memory_limiter** helps constrain memory pressure; **batch** groups spans before writing.
- **service.pipelines.traces** connects the receiver, processors, and exporter into a trace-processing pipeline.

The three backend names in the configuration must match consistently: the name registered under `jaeger_storage.backends`, the name referenced by `jaeger_query.storage.traces`, and the name used by `jaeger_storage_exporter.trace_storage`. If you rename the backend, update all corresponding references.

Apply the resource:

    kubectl apply -f jaeger-v2.yaml

The Operator will read the custom resource and create the workload. The Deployment and Service names typically carry a `collector` suffix; retrieve the actual names from the cluster rather than assuming they are always identical.

## 5. Checking Status and Opening the Jaeger UI

Inspect the custom resource:

    kubectl get opentelemetrycollector -n observability
    kubectl describe opentelemetrycollector jaeger-v2 -n observability

Inspect the created Deployment, Pod, and Service:

    kubectl get deployments,pods,services -n observability

To inspect logs, use the Deployment name returned in the previous step. With the default naming convention, the command typically looks like:

    kubectl logs deployment/jaeger-v2-collector -n observability

You can open the UI using port-forward. If the actual Service is named `jaeger-v2-collector`:

    kubectl port-forward -n observability service/jaeger-v2-collector 16686:16686

Open `http://localhost:16686` in your browser. If the Service has a different name, substitute the name shown by `kubectl get services`.

To verify the trace ingestion flow, send a request to an instrumented application, then search for the corresponding service in the Jaeger UI. If no data appears yet, check the application's OTLP endpoint, Service ports, receiver, and `traces` pipeline before concluding that storage has failed.

## 6. Configuring Applications to Send Traces via OTLP

Applications in the same cluster can use the Jaeger Service DNS. For OTLP/HTTP:

    OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-v2-collector.observability.svc.cluster.local:4318
    OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf

For OTLP/gRPC:

    OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-v2-collector.observability.svc.cluster.local:4317
    OTEL_EXPORTER_OTLP_PROTOCOL=grpc

The Service name in the example must match the actual Service. The application must include the OpenTelemetry SDK and corresponding exporter; setting environment variables alone does not instrument source code. When using another namespace or Service name, update the hostname accordingly.

In production, configure TLS and authentication for telemetry transport when crossing trust boundaries. Restrict access to OTLP ports using NetworkPolicy or an equivalent network control mechanism.

## 7. Transitioning from Memory Backend to Persistent Storage

The memory backend stores traces in the process RAM. Data is lost when the Pod restarts, is replaced, or is deleted; each replica also has its own isolated memory space. Therefore, the sample configuration above is only for labs, demos, or quick verification.

For production:

1. Select a storage backend supported by your Jaeger v2 version, and deploy and operate that backend independently.
2. Declare the backend in `jaeger_storage.backends` using the exact schema for that storage type and Jaeger version.
3. Configure `jaeger_query.storage.traces` to point to that trace backend.
4. Configure `jaeger_storage_exporter.trace_storage` to point to the same backend.
5. Store credentials in Kubernetes Secrets or the platform's secret management mechanism; avoid writing passwords directly into manifests.
6. Establish retention, capacity, backups, TLS, access controls, and alerts for storage.

Jaeger v2 uses the `jaeger_storage` extension to share backend configuration between the writer and query components. Thus, changing only the exporter to a new destination is insufficient; Query must also read from that same backend. If enabling features that query metrics, configure a metric backend and reference it according to the documentation for your deployed Jaeger version.

## 8. Operations, Updates, and Scaling

**The custom resource is the primary source of configuration.** When changing the image, replica count, receivers, processors, exporters, or storage, update the `OpenTelemetryCollector` manifest and reapply it. The Operator will reconcile the resources it manages. Do not edit generated Deployments or ConfigMaps directly, as manual edits may be overwritten during the next reconciliation.

A safe update workflow includes:

1. Pin Jaeger image and OpenTelemetry Operator versions.
2. Validate configuration against the new image version in a test environment.
3. Update the `OpenTelemetryCollector` manifest in Git or a GitOps system.
4. Apply the change and monitor Pods, logs, events, and rollout status.
5. Verify trace ingestion and querying after the update.
6. If errors occur, revert to the last known-working manifest and image tag.

When scaling, distinguish process scaling from data sharing. Trace ingestion capacity can be scaled with multiple Collectors when storage supports concurrent access. However, multiple Jaeger all-in-one Pods using the memory backend create separate isolated stores; querying one Pod will not see traces in another Pod. To scale query or collector properly, design shared storage and an appropriate topology.

For high-traffic systems, you can separate collector and query roles into dedicated workloads, or place OpenTelemetry Collectors as agents/gateways in front of Jaeger. If using distributed tail sampling, route spans belonging to the same trace to the same decision-making instance; random per-span load balancing can leave the sampling policy with incomplete trace data.

## 9. Security and Reliability

- Keep OTLP and Jaeger UI Services on internal networks unless external access is required.
- Do not expose port 16686 directly to the Internet. If remote access is required, place an ingress or proxy with TLS and authentication in front.
- Use NetworkPolicy to restrict which workloads can send traces and which can run queries.
- Use Secrets to provide storage credentials; grant least-privilege RBAC to the ServiceAccount.
- Pin image tags or digests and update via version-controlled workflows.
- Set Pod resource requests/limits, and monitor CPU, memory, span ingestion rate, exporter errors, and storage write latency.
- Set retention and capacity limits on the backend. `batch` and `memory_limiter` do not replace retention policies.
- If zero data loss is required, examine exporter queue/retry settings and write-acknowledgment semantics in the Jaeger v2 docs. A queue may acknowledge spans upon enqueueing; that does not necessarily mean spans have been durably written to storage.

## 10. Troubleshooting Common Issues

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Custom resource exists but no Pod is created | Operator not ready, CRD/webhook error, or reconciliation failure | Check Operator Pod and logs, namespace events, custom resource status |
| Pod in ImagePullBackOff | Wrong image tag, unreachable registry, or missing pull permissions | Check image in custom resource, Pod events, and registry permissions |
| Pod CrashLoopBackOff | Invalid config schema, missing component in image, or backend unreachable | Check container logs, cross-check config with exact Jaeger version |
| Applications cannot send traces | Wrong Service DNS, wrong port, wrong protocol, or blocked by NetworkPolicy | Check Service endpoints, OTLP config, and connectivity from application Pod |
| Pod receives traces but UI is empty | Pipeline missing exporter, backend write errors, or Query reading wrong backend | Check `traces` pipeline, exporter logs, and backend name across all three locations |
| Cannot open UI | Service does not expose 16686 or `jaeger_query` bound to wrong address | Check HTTP endpoint config, Service ports, and port-forward |
| Traces disappear after Pod restart | Using memory backend | Switch to persistent storage and test backups/retention |
| High memory usage or Pod OOMKilled | High traffic, oversized batch/queue, or slow storage | Check memory usage, resource limits, `memory_limiter`, and storage latency |

An important diagnostic point is that the OpenTelemetry Operator does not necessarily validate the entire Jaeger config content before creating the workload. Therefore, the custom resource may be accepted while the Jaeger process exits upon reading the configuration. In that case, container logs are the first piece of evidence to check.

## 11. Deployment Checklist

- [ ] OpenTelemetry Operator is ready and the `OpenTelemetryCollector` CRD exists.
- [ ] Jaeger v2 image is pinned to a tested version.
- [ ] Custom resource includes OTLP receiver, `traces` pipeline, storage exporter, and query extension.
- [ ] Receiver listens on an address reachable inside the Pod.
- [ ] Service exposes the required OTLP and query ports.
- [ ] Applications send traces to the correct DNS, port, and protocol.
- [ ] Traces appear in the Jaeger UI after sending a test request.
- [ ] Production uses persistent storage, Secrets, TLS, retention, and appropriate backups.
- [ ] Image/config changes are applied through the custom resource and can be rolled back.

## References

- [Jaeger v2 - Configuration](https://www.jaegertracing.io/docs/latest/deployment/configuration/) — structure of receivers, processors, exporters, `jaeger_storage`, and `jaeger_query`.
- [OpenTelemetry Operator - Kubernetes](https://opentelemetry.io/docs/platforms/kubernetes/operator/) — installing the Operator and managing Collectors on Kubernetes.
- [OpenTelemetry Operator - Creating an OpenTelemetry Collector](https://github.com/open-telemetry/opentelemetry-operator/blob/main/docs/getting-started/collector.md) — `OpenTelemetryCollector` examples and how the Operator translates config into workloads.
- [Jaeger Operator repository](https://github.com/jaegertracing/jaeger-operator) — deprecation notice for the legacy Operator and guidance on deploying Jaeger v2 using the OpenTelemetry Collector Operator.
