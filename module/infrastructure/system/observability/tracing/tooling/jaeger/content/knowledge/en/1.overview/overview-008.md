# Scope of Jaeger v2 and How to Identify Documentation and Configs Written for v1

Jaeger is an open-source system for collecting, storing, querying, and visualizing distributed traces. When deploying or operating Jaeger, clearly identify which version is in use because Jaeger v1 and Jaeger v2 differ in configuration models and component organization. A v1 guide may still accurately explain tracing concepts or an ingestion protocol, yet its launch commands, environment variables, storage settings, and deployment manifests may not apply directly to v2.

Jaeger v2 is built on the OpenTelemetry Collector architecture. Instead of configuring a set of specialized Jaeger v1 processes, operators define ingestion, processing, exporting, storage, and query components using component- and pipeline-based configuration. Jaeger v2 ingests traces over OTLP and, depending on packaged and configured receivers, continues supporting other ingestion protocols. Therefore, when reading documentation, distinguish shared conceptual knowledge from version-dependent instructions.

## 1. Which Part of Observability Does Jaeger Address?

Jaeger focuses on **distributed tracing**: recording the path of a request or workflow across multiple services. Each trace consists of spans; each span describes an operation with start and end times, service, operation, attributes, events, status, and relationships to other spans.

A typical tracing system involves these steps:

1. Applications instrument source code or use auto-instrumentation libraries to create spans.
2. An SDK or agent inside the application sends trace data to an ingestion endpoint.
3. A collector pipeline receives, processes according to policy, and forwards traces to a storage backend.
4. A query component reads stored data and provides an API or UI to search and view traces.
5. Operators use traces to analyze latency, errors, dependencies, and cross-service execution flows.

Jaeger handles the tracing backend: ingestion, pipeline processing, storage integration, querying, and the trace UI. It does not auto-instrument applications on its own. Applications still need to create spans and propagate context across communication boundaries. OpenTelemetry provides the APIs, SDKs, semantic conventions, and instrumentation libraries typically used on the application side.

Nor does Jaeger replace complete metrics or logs systems. Traces show where a request went and how long each step took; metrics enable trend observation and system-wide alerting; logs store detailed application events. These signals complement one another during incident investigations.

## 2. Architectural Differences Between Jaeger v1 and v2

The most important difference lies in the runtime foundation and configuration model.

| Aspect | Jaeger v1 | Jaeger v2 |
|---|---|---|
| Collector foundation | Dedicated Jaeger-specific components | Distribution based on the OpenTelemetry Collector |
| Ingestion and processing model | Configured per binary/role with Jaeger-specific options | Receivers, processors, exporters, and service pipelines |
| Configuration | Many CLI flags, environment variables, and per-component configs | YAML following OpenTelemetry Collector component structure, plus Jaeger components |
| Familiar deployment components | Agent, Collector, Query, All-in-One, and auxiliary components depending on architecture | A v2 process can run required pipelines and extensions; multiple instances can be deployed by role and load |
| Data ingestion | Jaeger protocols and receivers enabled in the deployment | OTLP is the standard ingest path; compatible receivers can be configured if included in the build |
| Storage integration | Storage configured via Jaeger v1 options and plugins | Jaeger v2 storage components paired with corresponding exporters/extensions |
| Pipeline extensibility | Relied on v1-specific components and mechanisms | Built on the OpenTelemetry Collector component ecosystem |

In v1, names like **jaeger-agent**, **jaeger-collector**, **jaeger-query**, and **jaeger-all-in-one** routinely appear in startup commands, containers, Helm docs, and manifests. V2 changes this model: capabilities are composed from components inside a Collector configuration. That does not mean every v2 deployment is a single pod or single process. You can run multiple collector gateways, separate ingest from query/storage, or scale individual roles based on operational requirements.

This architectural change does not invalidate core tracing concepts. Traces, spans, trace context, sampling, service names, attributes, and span relationships remain fundamental concepts. Documentation explaining those concepts generally applies to both versions, provided examples and terminology do not depend on a specific API or configuration format.

## 3. Core Scope of Jaeger v2

### 3.1 Trace Ingestion

Jaeger v2 uses the OpenTelemetry Collector pipeline to receive telemetry. Applications instrumented with OpenTelemetry usually send traces over OTLP:

- OTLP/gRPC commonly uses port 4317 in many default deployments.
- OTLP/HTTP commonly uses port 4318 in many default deployments.

These are common defaults, not mandatory addresses. Actual endpoints depend on receiver configuration, Kubernetes Services and Ingresses, as well as network policies and TLS. Applications must point to the exact endpoint and matching protocol.

Jaeger v2 can ingest data from legacy Jaeger protocols or other formats when the corresponding receiver is present in the distribution and declared in configuration. Thus, a system sending legacy protocols does not necessarily have to migrate every application at once. However, verify that the specific receiver is supported in your running image and test compatibility before changing endpoints.

### 3.2 Pipeline Processing

A Collector pipeline defines data flowing from receivers, through processors, to exporters. For traces, a minimal pipeline can look like:

~~~text
OpenTelemetry Application
        |
        | OTLP
        v
OTLP receiver
        |
        v
Batch processor
        |
        v
Jaeger storage exporter
        |
        v
Trace storage backend
~~~

Receivers define protocols and ingestion endpoints; processors apply processing steps such as batching, filtering, limiting, or sampling where components and configuration support them; exporters forward data to destinations. Extensions supply shared capabilities or auxiliary services, such as storage and query configuration in Jaeger v2.

Not every OpenTelemetry Collector component is automatically included in every Jaeger v2 image. Distributions are built with a specific component set. When copying example configurations, confirm each component exists in the image in use, with the exact component name, version, and configuration schema.

### 3.3 Storage and Querying

Traces must be written to a storage backend to be queryable after ingestion. Jaeger v2 structures storage integration through appropriate Jaeger and OpenTelemetry Collector components. Storage configuration defines the backend, connection details, limits, and operational options; query configuration defines how the query component accesses persisted data.

The concrete backend can be in-memory for testing or a persistent storage system supported in the distribution. Process memory is generally unsuitable for production because data is lost on process restart and fails capacity, durability, or scalability requirements. Check documentation for the specific storage component to verify backend versions, authentication, TLS, retention, indexing, and resource requirements.

Do not lift v1 storage environment variables directly into v2. Map the configuration intent—which backend, which endpoint, which credentials, which storage policy—into the components and schema supported by Jaeger v2.

### 3.4 UI and Query API

Jaeger provides a UI to search traces by service, operation, time, duration, and supported query conditions; operators can open a trace to view the span tree, attributes, and events. External API or UI integrations must be verified against the running version's endpoints, base path, authentication, and query configuration.

An accessible Jaeger v1-style UI URL does not prove the backend behind it has moved to v2. Identify the actual image/process, query config, and API version rather than relying solely on the open web page.

## 4. Reading v2 Configuration Through Components and Pipelines

When reading Jaeger v2 YAML, identify the main blocks:

| Configuration Block | Role |
|---|---|
| **receivers** | Declares protocols and endpoints for receiving traces |
| **processors** | Declares data processing stages inside pipelines |
| **exporters** | Declares output destinations, such as a storage exporter |
| **extensions** | Declares auxiliary services or shared capabilities used by the process |
| **service.pipelines** | Connects receivers, processors, and exporters into per-signal pipelines |
| **service.extensions** | Enables declared extensions so they become active |

The example below illustrates a Jaeger v2 pipeline structure with memory storage for testing. In-memory configuration is non-persistent and unsuitable for production trace storage; in real deployments, replace the backend with supported storage and configure authentication, TLS, retention, and resources per the release documentation.

~~~yaml
extensions:
  jaeger_storage:
    backends:
      local_memory:
        memory:
          max_traces: 100000
  jaeger_query:
    storage:
      traces: local_memory
      traces_archive: local_memory
    base_path: /

receivers:
  otlp:
    protocols:
      grpc: {}
      http: {}

processors:
  batch:

exporters:
  jaeger_storage_exporter:
    trace_storage: local_memory

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
~~~

Component names and schemas must be checked against the exact Jaeger v2 image. If a pipeline references an undeclared component or one absent from the binary, the process may reject the configuration on startup. Memory storage is useful for verifying ingestion and query paths in test environments; data can be lost when the process stops or restarts.

A real deployment configuration must also account for TLS, authentication, request size limits, memory limiter, retries, sending queues, batching, health checks, internal telemetry, persistent storage, retention, and query authorization. Do not expose ingestion endpoints or the query UI to public networks without appropriate protection layers.

## 5. Identifying Documentation and Configs Written for Jaeger v1

When searching the Internet, repositories, or internal docs, inspect multiple indicators at once. A single keyword can appear in both versions; rely on the deployment model and configuration schema.

### 5.1 Clues in Binary Names and Process Models

Instructions directly invoking **jaeger-agent**, **jaeger-collector**, **jaeger-query**, or **jaeger-all-in-one** typically describe v1 deployments. For example, commands such as:

~~~bash
jaeger-all-in-one
~~~

or manifests creating separate Deployments for Agent, Collector, and Query are signs to verify the version. These component names carry historical context and may still appear in architectural explanations, but should not be assumed as how Jaeger v2 is launched.

For v2, look for Jaeger v2 images and binaries, Collector component configurations, and pipelines declared in YAML. Inspect actual image tags in Pod specs or startup commands; a Deployment name chosen by an operations team is not enough to identify the version.

### 5.2 Clues in Environment Variables and CLI Flags

v1 documentation commonly configures via Jaeger-specific environment variables, per-binary CLI flags, or options like storage type, collector address, and sampling. Names such as **SPAN_STORAGE_TYPE**, or prefixes like **COLLECTOR_**, **QUERY_**, or **JAEGER_** often appear in v1 setups.

A **JAEGER_** prefix alone is insufficient to conclude v1, as some compatibility variables or protocols may appear elsewhere. Check which binary reads the variable, which version it belongs to, and whether it remains part of the supported configuration schema. For v2, the source of truth is Collector component configuration and documentation for the exact Jaeger v2 release.

### 5.3 Clues in YAML Structure

If a configuration centers on Jaeger v1-specific keys like collector/query blocks, storage type, and per-binary flags, verify whether it is a v1 file. Some v1 examples define separate blocks for **collector**, **query**, **agent**, or **allInOne** in Helm values.

v2 YAML follows OpenTelemetry Collector component structure: **receivers**, **processors**, **exporters**, **extensions**, and **service.pipelines**. When reading a file, do not look only at `receivers`; examine the full pipeline and how extensions are enabled. A file containing `otlp` is not guaranteed to be v2 configuration if it is still loaded by a v1 binary or chart.

### 5.4 Clues in Network Ports and Protocols

Ports commonly seen in v1 deployments:

| Common Port | Historical Usage |
|---|---|
| **6831/UDP** | Jaeger Thrift compact via agent |
| **14250/TCP** | Jaeger gRPC ingest to collector |
| **14268/TCP** | Jaeger Thrift HTTP ingest |
| **16686/TCP** | Jaeger query UI and API |

In OTLP deployments, **4317/TCP** is commonly used for OTLP/gRPC and **4318/TCP** for OTLP/HTTP. These ports are merely clues, not a definitive version test: ports can be changed, proxied, or customized; Jaeger v2 can also enable receivers compatible with legacy protocols. Always verify ports against the running process, receivers, and actual configuration.

### 5.5 Clues in Helm, Kubernetes, and Operators

Charts, CRDs, and manifests can be tightly coupled to one deployment generation. Values creating **agent**, **collector**, **query**, or **allInOne** workloads alongside v1-style storage options must be verified against the chart version. CRDs or custom resources using a Jaeger Operator API group/version must likewise be checked against the corresponding Operator version.

Do not infer Jaeger v2 solely because an application runs on Kubernetes. Inspect container image tags, command/args, mounted ConfigMaps, volumes, Service ports, readiness/liveness probes, and chart/Operator versions. A ConfigMap might keep the name `jaeger-config` even after its contents changed; conversely, a Deployment named `jaeger-v2` could mistakenly point to an old image.

## 6. Which v1 Documentation Remains Usable?

Not all v1 documentation needs to be discarded. Categorize by content:

| Content Type | How to Use When Working with v2 |
|---|---|
| Trace, span, context propagation, and sampling concepts | Usable if consistent with current OpenTelemetry standards |
| Meaning of service, operation, span attributes, and trace ID | Generally still helpful; verify semantic conventions and attribute names |
| Legacy ingestion protocols | Use only when the corresponding receiver exists in the v2 build and is configured |
| v1 binary launch commands | Do not copy as v2 deployment commands |
| v1-specific environment variables and flags | Must be mapped to v2 configuration; do not assume support |
| v1 storage configuration | Treat as backend requirements; rewrite using v2 storage components |
| v1 Helm values, Operator CRDs, and manifests | Must verify chart, CRD, and image versions; do not apply verbatim |
| UI/query APIs or paths | Verify compatibility and query configuration for the running version |

For example, an article explaining W3C Trace Context and how to inject `traceparent` remains helpful for applications sending traces to Jaeger v2. In contrast, instructions enabling Jaeger Agent v1 UDP ports or setting `SPAN_STORAGE_TYPE` on legacy binaries should be treated as v1-dependent until compatibility is proven.

When maintaining team documentation, explicitly note the target version in the title or prerequisites. For configuration examples, record the verified image tag or release. That prevents readers from applying a v1-valid snippet to a v2 environment.

## 7. Procedure to Identify Version in a Running Environment

Follow this sequence to draw evidence-based conclusions:

1. **Inspect the image:** read each container's image repository and tag in the Pod spec. If a custom tag or `latest` is used, verify the digest or build metadata.
2. **Inspect the process:** check command and args to see which binary actually executes. Deployment or container names may have been chosen arbitrarily by operators.
3. **Inspect mounted config:** locate the exact ConfigMap/Secret and configuration file loaded by the process. Read the schema and components inside that file.
4. **Inspect ingestion endpoints:** match Service ports, targetPorts, protocols, receivers, and application-side endpoints.
5. **Inspect pipelines:** verify receivers connect to processors and exporters in `service.pipelines`; confirm required extensions are enabled.
6. **Inspect storage and query:** identify which backend is used, which extension/exporter accesses it, and which data store the query service reads from.
7. **Cross-reference release docs:** consult official documentation matching the identified image/chart version. Document any remaining assumptions and differences.

For example, on Kubernetes, the following command inspects Pod images and commands:

~~~bash
kubectl get pod <pod-name> -n <namespace> \
  -o jsonpath='{range .spec.containers[*]}{.name}{"  "}{.image}{"  "}{.command}{"  "}{.args}{"\n"}{end}'
~~~

Next, inspect the ConfigMap or volume mounted into the specific container. Do not run `kubectl get svc` alone and infer the version from network ports: a Service only shows how traffic enters, not which component is listening inside.

## 8. Migrating a v1 Configuration to v2

Migration should begin with operational intent and then map to v2 components. A safe approach is building a mapping table:

| Question from the v1 System | What to Define in v2 |
|---|---|
| Which agent or collector do apps send traces to? | Which receiver accepts OTLP or compatible protocols; which endpoint and Service expose the receiver? |
| Which protocols did v1 Collector accept? | Does the v2 image include the corresponding receiver; is it enabled in the pipeline? |
| What processing did v1 processors perform? | Which Collector processors fulfill batching, filtering, memory limiting, or sampling needs? |
| Which backend did v1 storage use? | Which v2 storage component supports that backend; how are schema, credentials, TLS, and retention configured? |
| Which data store did v1 Query read? | Which backend does the v2 query extension/service connect to; have endpoints or base paths changed? |
| How did v1 Agent handle sampling or trace forwarding? | How do SDKs, collector gateways, and sampling/forwarding mechanisms handle those duties in the new architecture? |

Do not migrate simply by renaming YAML keys. The two versions can express the same intent through different structures, or differ in components, defaults, and execution timing. In particular, re-verify retries, queues, batching, memory limiter, tail sampling, and grouping spans of the same trace if the pipeline spans multiple collectors.

A practical migration path usually includes:

- Pick a test ingestion path and confirm applications send OTLP successfully.
- Stand up a v2 pipeline with a test backend, verifying traces are written and queried.
- Compare span counts, trace IDs, attributes, statuses, latency, and sampling against v1.
- Validate load handling, retries, memory limits, retention, authentication, TLS, and recovery.
- Gradually shift workloads or traffic under a prepared rollback plan.
- Decommission v1 agents/collectors only after confirming no applications or integrations still rely on legacy endpoints.

## 9. Common Misconceptions

- **Seeing port 16686 means v1:** the UI port does not identify version; inspect the image and process.
- **Seeing OTLP means v2:** v1 can also be configured to accept OTLP; inspect the actual binary and configuration.
- **Assuming v2 cannot accept Jaeger protocols:** support depends on bundled and enabled receivers; check the build and config.
- **Running v1 YAML on a v2 image:** schemas and components differ; rewrite using Collector pipelines.
- **Keeping old storage env vars and swapping only the image:** v2 uses a different storage component model; verify new config and backend data.
- **Renaming a Deployment to `jaeger-v2`:** Kubernetes names do not replace evidence from images, binaries, and configuration.
- **Assuming v2 is always a single process:** instances and pipelines can be separated by scale, availability, and network boundaries.
- **Assuming v2 auto-creates spans for apps:** the backend only processes submitted data; instrumentation and context propagation are still needed in applications.

## 10. Checklist Before Applying Documentation

Before running a command or copying a Jaeger configuration, check:

- Does the doc specify Jaeger v1, Jaeger v2, or general tracing concepts?
- What image, binary, Helm chart, or Operator version does the example target?
- Does the configuration use v1 binary flags/env vars or Collector component YAML?
- Is the required receiver included in the build and wired into the pipeline?
- Do processors and exporters use the right components, schemas, and processing order?
- Do the storage backend and query service use matching configuration, data, and credentials?
- Do endpoints, ports, protocols, TLS, and authentication match actual workloads?
- Have assumptions around sampling, retries, queues, retention, and resource limits been verified?

Once these questions are answered, operators can tell which documentation applies directly to Jaeger v2, which serves only as conceptual reference, and which configurations require migration. For Jaeger v2, treat the actual image/release and its distribution's component schemas as the source of truth, then verify the complete path from OTLP receiver through the pipeline to storage and query.
