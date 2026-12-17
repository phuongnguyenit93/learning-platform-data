# Distinguishing v2 Deployment Resources from Legacy Jaeger Operator Resources

This lesson belongs to the **OBSERVABILITY_TRACING_TOOLING_JAEGER** module: understanding Jaeger v2 as a distributed tracing backend that receives traces via OpenTelemetry/OTLP, processes pipelines, stores, and queries data. The focus here is identifying the right Kubernetes resources when deploying Jaeger v2, understanding why legacy Jaeger Operator manifests cannot be used as-is, and choosing an appropriate migration path.

## 1. Why Does Jaeger v2 Have a Different Deployment Model?

Jaeger v2 is built on the OpenTelemetry Collector framework. Instead of treating collector, query, and Jaeger v1 processes as separate binaries, Jaeger v2 is distributed as a unified binary/container image. YAML configuration determines which roles the process fulfills, which receivers accept traces, which processors handle spans, which exporters write data, and which extensions provide Jaeger features such as storage or query.

Consequently, the Kubernetes management layer also changes:

- **The legacy Jaeger Operator** manages the **Jaeger** custom resource in the **jaegertracing.io** API group. This Operator only supports the retired Jaeger v1.
- **The OpenTelemetry Operator** manages the **OpenTelemetryCollector** resource in the **opentelemetry.io** API group. It can configure the Jaeger v2 image and pass the Collector pipeline into this resource.
- **The Jaeger Helm Chart v2** packages the required Kubernetes objects into a Helm release. The chart also uses configuration in OpenTelemetry Collector format.
- **Plain Kubernetes manifests** let you explicitly declare Deployments, ConfigMaps, Services, Secrets, Ingresses, and related resources. The operations team takes responsibility for updating and keeping them synchronized.

Jaeger v1 reached end-of-life on December 31, 2025. The Jaeger Operator repository has also been archived and marked deprecated. For greenfield builds, choose v2 resources; when operating legacy systems, verify whether workloads are running Jaeger v1 or v2 before modifying operators.

## 2. Distinguishing Operator, CRD, Helm Chart, and Kubernetes Objects

These concepts frequently appear together but carry distinct responsibilities:

- **Kubernetes objects** are foundational resources such as **Deployment**, **StatefulSet**, **Service**, **ConfigMap**, **Secret**, **Ingress**, **PersistentVolumeClaim**, and **ServiceAccount**.
- **CRD (CustomResourceDefinition)** extends the Kubernetes API so the cluster understands a custom resource type. A CRD only defines the data type and schema; it does not run Jaeger itself.
- **Operator** is a controller that watches custom resources and creates or updates the required objects so actual state matches the declaration.
- **Helm Chart** is a set of templates and configuration values used to render, install, upgrade, and uninstall a group of Kubernetes objects as a release. Helm does not run a continuous reconciliation loop like an Operator.

The following table shows the differences at the resource level:

| Aspect | Legacy Jaeger Operator (v1) | Jaeger v2 Deployment Approach |
|---|---|---|
| Primary CRD | **jaegertracing.io/v1**, **kind: Jaeger** | **opentelemetry.io/v1beta1**, **kind: OpenTelemetryCollector** when using OpenTelemetry Operator |
| Controller | Jaeger Operator | OpenTelemetry Operator |
| Image | Jaeger v1 components | Unified image, e.g., **jaegertracing/jaeger:2.23.0** |
| Configuration | Jaeger v1 configuration model and environment variables | YAML in OpenTelemetry Collector format |
| Managed objects | Deployments, Services, Ingresses, and auxiliary resources for Jaeger v1 | Deployment/Pod/Service plus Collector config created by OpenTelemetry Operator or Helm Chart |
| Upgrade path | Follows Jaeger Operator and v1 operand lifecycle | Follows corresponding image version, CRD/Operator, or chart version |

The name **OpenTelemetryCollector** does not mean Jaeger has turned into a generic Collector without Jaeger capabilities. Jaeger v2 still provides a tracing backend, storage extensions, query API, and the Jaeger UI. The OpenTelemetry Operator simply handles workload management based on the Collector API.

### 2.1. Identifying the Two Custom Resources

A legacy resource typically looks like:

~~~yaml
apiVersion: jaegertracing.io/v1
kind: Jaeger
metadata:
  name: simplest
  namespace: observability
~~~

This object is for the Jaeger Operator v1. The mere presence of this CRD in a Kubernetes cluster does not prove it can deploy Jaeger v2.

With the OpenTelemetry Operator, the resource looks like:

~~~yaml
apiVersion: opentelemetry.io/v1beta1
kind: OpenTelemetryCollector
metadata:
  name: jaeger-v2
  namespace: observability
spec:
  image: jaegertracing/jaeger:2.23.0
  config:
    # OpenTelemetry Collector configuration for Jaeger v2
~~~

The new object declares the Collector's image and configuration. The OpenTelemetry Operator reads the custom resource and creates the corresponding Kubernetes objects. The two CRDs differ in API group, schema, controller, and configuration model; you cannot simply change **apiVersion** or swap the image tag in a v1 manifest to turn it into a v2 configuration.

## 3. Resource Flow Diagram When Running Jaeger v2

When using the OpenTelemetry Operator, the custom resource serves as input for the controller to create workloads. Applications send spans via OTLP to the Jaeger v2 Service. The pipeline ingests spans, processes them, and writes data to the backend; the query extension reads data to serve the UI and API.

~~~mermaid
flowchart TD
    CR["OpenTelemetryCollector CR"]
    OP["OpenTelemetry Operator"]
    K8S["Deployment, Pod, and Service"]
    SDK["Application / OpenTelemetry SDK"]
    OTLP["OTLP Service"]
    PIPE["Jaeger v2: receiver -> processor -> exporter"]
    STORE[("Trace storage")]
    UI["Jaeger Query extension"]
    UI_SERVICE["UI Service"]
    BROWSER["Browser / Query client"]

    CR --> OP
    OP --> K8S
    SDK -->|"OTLP gRPC 4317 or HTTP 4318"| OTLP
    OTLP --> K8S
    K8S --> PIPE
    PIPE --> STORE
    K8S --> UI
    UI --> STORE
    BROWSER -->|"HTTP 16686"| UI_SERVICE
    UI_SERVICE --> K8S
~~~

When using Helm, the management flow starts from the chart and values file:

~~~mermaid
flowchart TD
    VALUES["values.yaml"]
    HELM["Helm release"]
    OBJECTS["Deployment, Service, ConfigMap, Ingress..."]
    POD["Jaeger v2 Pod"]
    VALUES --> HELM
    HELM --> OBJECTS
    OBJECTS --> POD
~~~

Both approaches create Kubernetes objects to run Jaeger v2. The difference lies in configuration and lifecycle management: the OpenTelemetry Operator reconciles a custom resource, while Helm renders and manages objects per release.

## 4. Deploying Jaeger v2 with the OpenTelemetry Operator

This approach fits when the platform already uses the OpenTelemetry Operator to manage Collectors or wants to manage Collector configuration via a Kubernetes custom resource.

### 4.1. Preparing the Cluster

The OpenTelemetry Operator requires **cert-manager** to provide webhook certificates. Install and verify **cert-manager** first, then install the OpenTelemetry Operator per the official guide. Wait until Pods for both components are Ready and confirm the CRD is registered:

~~~bash
kubectl get pods -n cert-manager
kubectl get pods -n opentelemetry-operator-system
kubectl get crd opentelemetrycollectors.opentelemetry.io
~~~

If the CRD does not exist yet, Kubernetes cannot accept **kind: OpenTelemetryCollector**. Do not apply the Jaeger v2 manifest until the Operator and CRD are ready.

### 4.2. Declaring a Simple Jaeger v2 Instance

The example below uses the Jaeger v2.23.0 image, accepts OTLP over gRPC and HTTP, and enables the UI. The **memory** backend allows quick testing but only holds traces in process memory; data will be lost when the Pod restarts or is replaced.

Save the following as **jaeger-v2-collector.yaml**:

~~~yaml
apiVersion: opentelemetry.io/v1beta1
kind: OpenTelemetryCollector
metadata:
  name: jaeger-v2
  namespace: observability
spec:
  image: jaegertracing/jaeger:2.23.0
  ports:
    - name: otlp-grpc
      port: 4317
    - name: otlp-http
      port: 4318
    - name: jaeger-ui
      port: 16686
  config:
    service:
      extensions: [jaeger_storage, jaeger_query]
      pipelines:
        traces:
          receivers: [otlp]
          exporters: [jaeger_storage_exporter]

    extensions:
      jaeger_query:
        storage:
          traces: memstore
      jaeger_storage:
        backends:
          memstore:
            memory:
              max_traces: 100000

    receivers:
      otlp:
        protocols:
          grpc:
            endpoint: 0.0.0.0:4317
          http:
            endpoint: 0.0.0.0:4318

    exporters:
      jaeger_storage_exporter:
        trace_storage: memstore
~~~

In this configuration:

- **spec.image** selects Jaeger v2. Pinning the version prevents subsequent deployments from silently moving to a newer image.
- **spec.ports** declares the ports the Operator should expose on the Service. Declaring ports in the process config and declaring ports on the Kubernetes Service are related but distinct steps.
- **receivers.otlp** opens OTLP gRPC on **4317** and OTLP HTTP on **4318**. The **0.0.0.0** endpoint allows the process to accept connections across Pod interfaces.
- **service.pipelines.traces** connects the receiver to the exporter. Processors like **batch** can be added once properly configured and tested.
- **jaeger_storage** declares the trace storage backend; **jaeger_storage_exporter** writes spans to that backend.
- **jaeger_query** references the same backend name so the UI and Query API can read traces.

Create the namespace if it does not exist, then apply the manifest:

~~~bash
kubectl create namespace observability --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f jaeger-v2-collector.yaml
kubectl get opentelemetrycollector,pods,services -n observability
kubectl describe opentelemetrycollector jaeger-v2 -n observability
~~~

Deployment and Service names are generated by the Operator from the custom resource. Inspect the actual objects with **kubectl get deployments,services -n observability** before using those names in subsequent commands. For instance, if the generated Service is **jaeger-v2-collector**, you can open the UI with port-forward:

~~~bash
kubectl port-forward -n observability service/jaeger-v2-collector 16686:16686
~~~

Open **http://localhost:16686**. Workloads in the same cluster can send OTLP to the corresponding Service DNS on port **4317** or **4318**. Obtain the actual Service name from the cluster rather than assuming generated names remain identical across all Operator versions.

Inspect logs of the Operator-created Deployment if the Pod is not Ready or is not receiving traces:

~~~bash
kubectl get deployments,pods,services -n observability
kubectl logs -n observability deployment/<deployment-name>
kubectl describe pod -n observability <pod-name>
~~~

### 4.3. When Moving to Persistent Storage

Do not use the memory backend for production trace storage. Production configurations require a storage backend supported by Jaeger v2, backend connection details, Secrets holding credentials, and appropriate network/TLS policies.

When replacing the memory backend with a real backend, maintain consistency across three points:

1. **jaeger_storage.backends** declares the backend and its connection settings.
2. **jaeger_storage_exporter.trace_storage** references the exact target backend name for writes.
3. **jaeger_query.storage.traces** references the exact backend the Query API will read from.

For example, if the backend is named **primary**, both exporter and query must reference **primary**. Misnaming can prevent the process from starting or cause writes and reads to target different backends. Separate sensitive values into Kubernetes Secrets; never commit real passwords into manifests or values files.

## 5. Deploying Jaeger v2 with a Helm Chart

Helm Charts fit when the operations team prefers managing Jaeger as a release, storing configuration in **values.yaml**, and using Helm workflows for installs or upgrades. Jaeger 2.23 documentation lists Helm Chart as a supported Kubernetes deployment method.

You can add the repository and view available chart versions:

~~~bash
helm repo add jaegertracing https://jaegertracing.github.io/helm-charts
helm repo update
helm search repo jaegertracing/jaeger --versions
helm show values jaegertracing/jaeger --version <chart-version>
~~~

After choosing a chart version compatible with the Jaeger image and Kubernetes cluster, install or upgrade the release:

~~~bash
helm upgrade --install jaeger jaegertracing/jaeger --namespace observability --create-namespace --version <chart-version> --values values.yaml
~~~

Key points to understand before using the chart:

- The Jaeger v2 chart currently uses an All-in-One model based on OpenTelemetry Collector. One Deployment can provide collector, query, and ingester functionality based on configuration.
- Collector configuration is passed via chart values, where **userconfig** uses OpenTelemetry Collector YAML syntax.
- The default configuration uses memory storage, suitable for testing. The chart does not automatically provision an Elasticsearch, OpenSearch, or Cassandra cluster for production; the storage backend must be provisioned and configured separately.
- The chart README currently warns that the chart is under active development and breaking changes may occur between minor versions. Pin the chart version, check **helm show values**, and read release notes before upgrading.

The example above only installs the chart; it does not create persistent storage, configure UI security, or define Ingress/Gateway routing for production. Those decisions must be reflected in values and verified after rendering/installing.

## 6. When to Use Plain Kubernetes Manifests?

You can run Jaeger v2 without installing an Operator or Helm Chart. This approach uses familiar Kubernetes objects:

- **ConfigMap** stores the Jaeger v2 configuration file.
- **Deployment** runs the **jaegertracing/jaeger:<version>** image and mounts the configuration file into the container.
- Container arguments pass the configuration path via **--config**, e.g., **--config /etc/jaeger/config.yaml**.
- **Service** exposes OTLP and Query UI ports.
- **Secret** stores backend credentials.
- **Ingress** or Gateway API exposes the UI over HTTPS per platform policy.

Plain deployment fits when an organization already has internal templates and controllers or needs fine-grained control over each object. In return, the operations team must manually update the Deployment when config changes, keep Services synced with container ports, and manage probes, rollouts, rollbacks, RBAC, and storage resources.

Whether using the Operator, Helm, or plain manifests, Jaeger v2 still requires a YAML config file in OpenTelemetry Collector format when running roles needing custom config. Jaeger v2 does not accept environment variables in the same way Jaeger v1 used to; environment variables can be referenced inside the YAML file using Collector configuration syntax.

## 7. Workflow for Migrating from Jaeger Operator v1 to v2

Migrating involves changing both the resource model and configuration. It should not be treated as swapping an image tag. You can follow these steps:

1. **Inventory legacy resources.** List custom resources, namespaces, Deployments, Services, Ingresses, ConfigMaps, Secrets, PVCs, image tags, environment variables, sampling settings, OTLP/Jaeger endpoints, and current backends. This command finds Jaeger v1 CRs:

   ~~~bash
   kubectl get jaegers.jaegertracing.io -A
   ~~~

2. **Document storage and query requirements.** Identify backend, retention, capacity, authentication, TLS, archiving, UI access permissions, and recovery requirements. Do not assume data or schemas created by v1 are automatically compatible with every v2 configuration; check backend and Jaeger upgrade guides before reusing an existing datastore.

3. **Choose the v2 deployment mechanism.** Use the OpenTelemetry Operator to manage Collector CRDs; use Helm to manage releases; use plain manifests if the platform has its own object management pipeline. Install the required CRDs/controllers before applying custom resources.

4. **Convert configurations.** Move receivers, processors, exporters, connectors, and extensions into OpenTelemetry Collector YAML format. Configure OTLP explicitly, and declare **jaeger_storage**, **jaeger_storage_exporter**, and **jaeger_query** when trace writing and querying are needed. Translate v1 environment variables into corresponding config fields or reference environment variables from YAML using supported syntax.

5. **Stand up v2 in parallel.** Use a separate namespace or Service name to avoid overwriting v1 resources. Set CPU, memory, replicas, probes, storage limits, network policies, Secrets, and UI access policies. Ensure Services actually expose the ports used by applications.

6. **Verify with test traces.** Send requests across representative services, then check that traces contain all spans, accurate **service.name**, parent/child relationships, and timestamps. Verify SDK/Collector sampling, exporter error logs, data in storage, UI, metrics, and Pod restart behavior.

7. **Switch application endpoints.** Update the OTLP endpoint in SDKs or intermediate OpenTelemetry Collectors to point to the v2 Service. Migrate workload by workload to limit blast radius. Monitor span acceptance rates and export errors during the transition.

8. **Decommission the legacy system after confirmation.** Remove the Jaeger v1 Operator and legacy CRs only when no dependent workloads remain, data retention obligations are met, and the rollback window has closed. Do not delete old CRDs while custom resources still exist that need management or reference.

## 8. Diagnosing Common Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| **no matches for kind OpenTelemetryCollector** | CRD not installed or Operator not ready | Check **kubectl get crd opentelemetrycollectors.opentelemetry.io** and Operator status |
| Webhook errors or certificates not ready | Missing **cert-manager** or component not Ready | Check Pods and events in **cert-manager** and **opentelemetry-operator-system** namespaces |
| Jaeger v2 Pod fails to start | Malformed YAML, non-existent component declared, or wrong backend reference | Use **kubectl describe pod** and inspect container logs |
| Applications cannot send OTLP | Service missing **4317**/**4318**, wrong bind address, or wrong DNS | Check **ports** in CR, Service, EndpointSlice, and SDK endpoint configuration |
| UI unreachable | Port **16686** not exposed, Service selector mismatch, or wrong Ingress/Gateway | Check Service, EndpointSlice, port-forward, and route configuration |
| Traces disappear after Pod restart | Using memory storage | Switch to persistent storage and verify exporter/query reference the same backend |
| Traces missing spans or disconnected | SDK sampling, OTLP transmission error, processor, or exporter issue | Check sampling policy, receiver/exporter logs, and test trace per hop |

A common mistake is declaring a receiver in the configuration file while forgetting to expose the corresponding port via **spec.ports** or the Kubernetes Service. In that case, the process may listen inside the Pod while applications in other Pods cannot connect via the Service.

## 9. Choosing a Deployment Option

| Requirement | Option to Consider | Key Aspects to Manage |
|---|---|---|
| Manage Collector via CRD with controller reconciliation | OpenTelemetry Operator + **OpenTelemetryCollector** | **cert-manager**, CRD, image, config, and Service ports |
| Install/upgrade Jaeger as a release | Jaeger Helm Chart v2 | Chart version, **values.yaml**, external backend, Ingress/Gateway |
| Internal Kubernetes platform managing manifests | Deployment + ConfigMap + Service + Secret | Rollouts, probes, config mounts, RBAC, and rollbacks |
| Currently running Jaeger v1 via **kind: Jaeger** | Plan migration to a v2 option | Inventory CRs, storage, config, app endpoints, and v1 Operator retirement timing |

Do not choose Jaeger Operator v1 for a new Jaeger v2 deployment. If **jaegertracing.io/v1** still exists in the cluster, treat it as a remnant of the v1 system until you verify which controller and workload are managing it.

## 10. Pre-Production Checklist for Jaeger v2

- [ ] Jaeger v2 image and chart/Operator versions are explicitly pinned.
- [ ] Correct CRD is used: **OpenTelemetryCollector** when running via the OpenTelemetry Operator.
- [ ] **cert-manager** and OpenTelemetry Operator are Ready if choosing the Operator approach.
- [ ] Config file has appropriate receivers, pipelines, exporters, storage extension, and query extension.
- [ ] OTLP gRPC/HTTP and Query UI are declared in the Service.
- [ ] Production backend has appropriate capacity, retention, authentication, TLS, backups, and access controls.
- [ ] Sampling policy is verified on both SDK and pipeline sides.
- [ ] UI/API is protected by Ingress/Gateway, TLS, and platform authentication mechanisms.
- [ ] Test traces sent and verified for spans, service relationships, logs, metrics, and persistence across Pod restarts.
- [ ] Plan exists for endpoint cutover, rollback, and decommissioning Jaeger v1 Operator.

## References

- [Jaeger 2.23 — Deploying on Kubernetes](https://www.jaegertracing.io/docs/2.23/deployment/kubernetes/)
- [Jaeger 2.23 — Deployment](https://www.jaegertracing.io/docs/2.23/deployment/)
- [Jaeger 2.23 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger — Downloads and Jaeger v1 Lifecycle](https://www.jaegertracing.io/download/)
- [Jaeger Operator — Deprecated repository, supports Jaeger v1 only](https://github.com/jaegertracing/jaeger-operator)
- [OpenTelemetry Operator — Kubernetes Operator for OpenTelemetry Collector](https://github.com/open-telemetry/opentelemetry-operator)
- [Jaeger Helm Chart v2](https://github.com/jaegertracing/helm-charts/tree/main/charts/jaeger)
