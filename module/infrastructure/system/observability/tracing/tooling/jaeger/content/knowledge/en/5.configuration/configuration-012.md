# Verifying Configuration Against the Exact Jaeger Version Before Deployment

A syntactically valid YAML file is not guaranteed to run on the deployed Jaeger instance. Each Jaeger v2 release is packaged with a specific set of receivers, processors, exporters, connectors, and extensions; each component has its own schema and dependency versions. A configuration taken from another release's documentation, a full OpenTelemetry Collector build, or Jaeger v1 may contain component IDs, configuration fields, or command-line flags that do not exist in the target binary.

The safe procedure is to identify the exact running binary or container image, check components included in that build, use documentation and examples from the matching release, validate the schema with tools supported by that release, and test startup with a compatible storage backend before rolling out. This article applies to Jaeger v2, the OpenTelemetry Collector-based tracing backend that ingests traces via OTLP and provides processing, storage, and query pipelines.

## 1. Why Must You Verify Against the Exact Release?

Jaeger v2 uses the OpenTelemetry Collector-style configuration format. Configurations normally declare receivers, processors, exporters, connectors, and extensions in YAML; the <code>service</code> block wires components into pipelines and enables extensions. However, Jaeger is not simply a renamed full Collector-contrib distribution. The Jaeger binary contains only the components included in that distribution, comprising upstream components and Jaeger-specific components.

A configuration can fail in several ways:

- Component ID is absent from the binary—for example, taking a receiver from a newer <code>otelcol-contrib</code> that the Jaeger image does not bundle.
- Component exists, yet its schema differs across versions; a new or renamed field causes the configuration to be rejected.
- Receiver is declared yet not wired into the traces pipeline.
- Storage exporter and query extension reference two different logical backends.
- Storage backend has a version or index schema incompatible with the Jaeger release.
- Documentation uses Jaeger v1 syntax such as <code>--collector.*</code>, <code>--query.*</code> flags, or v1 configuration environment variables.
- A custom build added or removed components relative to the official Jaeger image of the same version number.

Therefore, the version recorded in project documentation, the image tag in manifests, and the actual image digest running in the cluster must be reconciled before editing configuration.

## 2. Identifying the Exact Running Binary, Image, and Version

### 2.1. Starting from the Actual Process

If running Jaeger directly on a host, locate the executable being invoked and check its version if supported by the binary:

~~~bash
which jaeger
jaeger --help
jaeger --version
~~~

On Windows PowerShell:

~~~powershell
Get-Command jaeger | Format-List Source
jaeger.exe --help
jaeger.exe --version
~~~

Not every build supports the same version flag. If <code>--version</code> is unrecognized, check the binary's help output, release package metadata, and downloaded file checksum. For self-compiled binaries, record the source commit, Go version, <code>go.mod</code>, builder manifest, and artifact SHA-256. Never infer the release solely from a filename.

### 2.2. Checking Container Images

Jaeger v2 is released as a primary binary/image that can run in roles such as all-in-one, collector, query, or ingester via configuration. Jaeger 2.23 documentation, for instance, publishes the image <code>cr.jaegertracing.io/jaegertracing/jaeger:2.23.0</code>. This is an example release to illustrate verification; select a tag matching your environment and organizational release policy.

~~~bash
# Inspect tag and manifest digest published by the registry
docker buildx imagetools inspect cr.jaegertracing.io/jaegertracing/jaeger:2.23.0

# Pull the exact tag locally
docker pull cr.jaegertracing.io/jaegertracing/jaeger:2.23.0

# Inspect local image ID, RepoDigests, and image metadata
docker image inspect \
  --format '{{.Id}} {{json .RepoDigests}} {{json .Config.Labels}}' \
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
~~~

A tag like <code>2.23.0</code> helps humans recognize a release, whereas the digest identifies immutable image content. A tag can be updated by a registry or point to a multi-architecture manifest; hence, record the digest used for the deployment platform. Never use <code>:latest</code> as a baseline for reproducing production environments.

### 2.3. Checking the Kubernetes Image Actually Running

A Deployment manifest states the desired image, yet running Pods may still run an older image during rollout or due to cache/pull policies. Inspect both spec and runtime status:

~~~bash
# Image declared in Deployment Pod template
kubectl get deployment jaeger -n observability \
  -o jsonpath='{.spec.template.spec.containers[*].image}'

# Actual image and imageID of containers in Pods
kubectl get pods -n observability \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.containerStatuses[*]}{.name}{"="}{.image}{" imageID="}{.imageID}{"\n"}{end}{end}'
~~~

The <code>imageID</code> field usually shows the digest pulled by the runtime. Compare it against the expected digest in the release record. If the cluster runs multiple replicas, check all Pods; during an incomplete rollout, replicas may be running two different digests.

With Helm, record the chart version and Jaeger image version separately. Chart version and application image version are independent pieces of data; upgrading a chart does not prove the image changed to the intended release.

## 3. Inventorying Components in the Exact Binary

### 3.1. Using the Jaeger Binary's Own Command When Available

Start with the help output of the exact artifact:

~~~bash
jaeger --help
~~~

If that release's output lists a <code>components</code> subcommand, run:

~~~bash
jaeger components
jaeger components --help
~~~

This command can only be used when the binary actually advertises it in help output. Some releases or builds may not provide that subcommand; do not guess syntax from another build. Likewise, only use flags confirmed by <code>--help</code> on the target binary.

If <code>components</code> is unavailable, cross-check the component list in the Architecture docs of that exact release and the builder manifest accompanying the source tag. For custom builds, the OCB manifest directly reveals which receivers, processors, exporters, connectors, and extensions were compiled into the binary. Check both component IDs and supported signal types.

### 3.2. Distinguishing Upstream Components from Jaeger Components

Jaeger v2 typically includes three groups:

| Group | Examples | How to Verify |
| --- | --- | --- |
| OpenTelemetry Collector core | OTLP receiver, batch processor, attribute processor | Jaeger release component list and corresponding Collector dependency |
| OpenTelemetry Collector contrib | Kafka receiver/exporter, tail sampling processor, or other extended components | Builder manifest and module versions pinned by the Jaeger release |
| Jaeger-specific components | Storage extension, storage exporter, query extension, adaptive sampling | Jaeger v2 docs and source/builder manifest from the same release |

A component existing in Collector-contrib does not mean it exists in the Jaeger image. If a component outside the default distribution is required, you must build a custom distribution following OCB instructions and pin module versions; you cannot simply add a component name to YAML and expect an implementation automatically.

### 3.3. Checking Component IDs and Signals

Record exact component IDs in the configuration and where they are referenced. For example, the OTLP receiver must be declared and placed in the traces pipeline; the storage exporter must be an exporter present in the binary; storage and query extensions must be enabled per release configuration.

Do not substitute IDs from memory or from an old blog post. A component ID may differ from the Go package name, documentation display name, or the name in another Collector build.

## 4. Using Matching-Version Documentation and Schemas

### 4.1. Opening the Exact Release Documentation

If the binary is Jaeger 2.23.0, use the Jaeger 2.23 documentation set, for example:

- Deployment: <code>https://www.jaegertracing.io/docs/2.23/deployment/</code>
- Configuration: <code>https://www.jaegertracing.io/docs/2.23/deployment/configuration/</code>
- Architecture and component list: <code>https://www.jaegertracing.io/docs/2.23/architecture/</code>
- Storage backends: <code>https://www.jaegertracing.io/docs/2.23/storage/</code>
- Elasticsearch: <code>https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/</code>
- OpenSearch: <code>https://www.jaegertracing.io/docs/2.23/storage/opensearch/</code>
- Cassandra: <code>https://www.jaegertracing.io/docs/2.23/storage/cassandra/</code>

Replace <code>2.23</code> with the running minor release. The <code>latest</code> or <code>2.dev</code> pages are useful for previewing upcoming features, but they are not proof that new components or fields already exist in older images.

### 4.2. Preferring Configuration Examples from the Same Release

Jaeger's Configuration page links to working examples in the repository. For a specific release, pull examples from the corresponding source tag, such as:

- <code>config-{storage}.yaml</code>: collector role with a specific storage backend.
- <code>config-query.yaml</code>: standalone query role.
- Built-in all-in-one configuration embedded in the binary.
- Sampling, SPM, or additional feature examples.

Source links should target the release tag, e.g., <code>https://github.com/jaegertracing/jaeger/tree/v2.23.0</code>, rather than <code>main</code> when reproducing an older release. If release docs state that a field is not yet fully documented, inspect the schema/config source pointed to by those docs; do not grab schemas from `main` and apply them to an older image.

### 4.3. Checking Environment Configuration

Jaeger v2 is configured primarily with Collector-format YAML. It does not interpret configuration environment variables the same way Jaeger v1 did. v2 YAML can reference environment variables, for example:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "${env:JAEGER_LISTEN_HOST:-localhost}:4317"
      http:
        endpoint: "${env:JAEGER_LISTEN_HOST:-localhost}:4318"
~~~

In addition, certain values can be overridden with <code>--set</code> if supported by the binary, for example:

~~~bash
jaeger --set=receivers.otlp.protocols.grpc.endpoint=0.0.0.0:4317
~~~

Verify <code>--set</code> usage in <code>jaeger --help</code> for the target release. Do not confuse OpenTelemetry SDK environment variables, such as <code>OTEL_EXPORTER_OTLP_ENDPOINT</code> in applications, with Jaeger server configuration mechanisms.

## 5. Validating Configuration with the Exact Binary

### 5.1. Checking Whether the validate Command Is Supported

Some Jaeger v2 builds include a <code>validate</code> subcommand. First, check help output:

~~~bash
jaeger --help
jaeger validate --help
~~~

If the release provides this command, run it against the configuration file to be deployed:

~~~bash
jaeger validate --config ./config.yaml
~~~

You can use the container image itself to avoid validating with a mismatched binary version:

~~~bash
docker run --rm \
  -v "$PWD/config.yaml:/etc/jaeger/config.yaml:ro" \
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0 \
  validate --config /etc/jaeger/config.yaml
~~~

The command above illustrates image 2.23.0 having the `validate` subcommand. If <code>--help</code> for the running release does not list <code>validate</code>, do not force this syntax; instead, validate the configuration via a test startup procedure in an isolated environment.

### 5.2. Using jaeger components If Provided by the Release

If <code>jaeger --help</code> lists <code>components</code>, run <code>jaeger components</code> to inspect components advertised by the binary. Compare the output with IDs in YAML. If that subcommand is absent, use Architecture docs, builder manifest, and the matching source tag as the inventory. Never use the component list from another <code>otelcol-contrib</code> binary as a substitute.

### 5.3. Validate Does Not Replace a Test Startup

The `validate` command helps catch structural, reference, or value errors, yet it does not prove every dependency works. A configuration can pass `validate` and still fail during component initialization, opening listeners, connecting to storage, or processing live telemetry. Validation checks on some fields may also not cover all runtime conditions.

Therefore, the workflow needs all three layers:

1. **Static verification**: YAML parses cleanly, component IDs exist, and fields match schema.
2. **Startup with the exact image/binary**: Jaeger loads configuration and initializes extensions, receivers, and storage cleanly.
3. **End-to-end smoke test**: send an OTLP trace, confirm the exporter writes to storage, and query returns the trace.

If no `validate` command is available, run the exact binary with <code>--config</code> in a test namespace using test storage and isolated endpoints. Watch startup logs and health endpoints. Never run an unverified configuration file directly against a production deployment just to see if it starts.

## 6. Distinguishing Jaeger v2 from Jaeger v1 Docs and Collector-contrib

Jaeger v1 and v2 differ in architecture, packaging, and configuration. v1 documentation is now archived; Jaeger v1 reached end-of-life on December 31, 2025. When encountering an older article, verify which version it describes before copying commands or YAML.

| Aspect | Jaeger v1 | Jaeger v2 |
| --- | --- | --- |
| Backend packaging | Multiple binaries/images such as all-in-one, collector, query, ingester, agent | Single primary Jaeger binary/image, configured to run different roles |
| Server configuration | Many command-line flags and v1-style environment variables | OpenTelemetry Collector-style YAML; some values support env interpolation or <code>--set</code> |
| Pipelines | Separate configs and flags per v1 process | <code>receivers</code>, <code>processors</code>, <code>exporters</code>, <code>connectors</code> in <code>service.pipelines</code> |
| Query and storage | Separate v1 processes | Query and storage provided via Jaeger v2 extensions/components |
| Component list | Tied to each v1 binary | Depends on components packaged in the Jaeger v2 distribution or custom build |

Several names are easily confused:

- <code>jaeger-collector</code>, <code>jaeger-query</code>, <code>jaeger-agent</code>, and <code>jaeger-ingester</code> are image/binary names from the v1 architecture. Do not use them as Jaeger v2 image names.
- <code>jaeger_storage</code> is the extension configuring shared backends in Jaeger v2.
- <code>jaeger_storage_exporter</code> is the exporter writing spans to a backend registered in the storage extension.
- <code>jaeger_query</code> is the extension providing the query API and Jaeger UI.
- <code>jaegertracing/jaeger:2.x.y</code> is the Jaeger v2 image naming format; tags must be replaced with a chosen release and verified digest.

Likewise, do not copy the latest Collector-contrib configuration into Jaeger. Even though Jaeger v2 is built on the Collector framework, dependency versions and the set of compiled components are governed by the Jaeger release.

## 7. Verifying Storage Exporter and Query Use a Compatible Backend

### 7.1. Checking the Three Jaeger v2 Components

In v2 configuration, verify the relationship among:

- <code>extensions.jaeger_storage</code>: declares trace storage backends.
- <code>exporters.jaeger_storage_exporter</code>: writes spans to a backend declared in the storage extension.
- <code>extensions.jaeger_query</code>: reads traces from the backend named in <code>storage.traces</code>.

Abbreviated example using memory storage solely for smoke testing:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        memory:
          max_traces: 10000
  jaeger_query:
    storage:
      traces: primary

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
    trace_storage: primary

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
~~~

The logical backend name <code>primary</code> must be consistent across the storage extension, exporter, and query extension. If the exporter writes to <code>primary</code> while query reads <code>archive</code> or another backend name, traces may be ingested without appearing in search results. Memory storage loses data on process stop and is unsuitable for production storage.

### 7.2. Cross-Checking Storage Versions per Jaeger Release

No single backend matrix applies to every release. Consult the storage page for your exact minor release. For example, Jaeger 2.23 docs state:

| Backend | Versions Cited in Jaeger 2.23 Docs | Notes |
| --- | --- | --- |
| Elasticsearch | 7.x, 8.x | Check mapping/index and write mode per configuration |
| OpenSearch | 1.x, 2.x, 3.x | Check API compatibility and connection settings |
| Cassandra | 4.x, 5.x | Check keyspace, schema, TTL, and replication |
| ClickHouse | Experimental | Do not treat experimental status as equivalent to a fully supported production backend |
| Memory | Testing use | Ephemeral data, does not persist across restarts |

This is an example for release 2.23, not a guarantee for older or newer releases. Before upgrading Jaeger, check both backend support and schema/index change instructions. If the backend requires migration, follow release notes and backup/restore procedures prior to rollout.

### 7.3. Verifying Read-After-Write

The smoke test must prove:

1. Receiver ingests spans.
2. Pipeline forwards spans to the right storage exporter.
3. Exporter writes to the registered backend.
4. Query extension reads that exact logical backend.
5. Jaeger UI or API finds the trace by Trace ID and time range.

Merely seeing “receiver started” in logs or OTLP requests returning success does not prove storage and query are compatible.

## 8. Pinning Image Digests for Reproducible Deployments

Use explicit version tags while selecting a release, then retrieve the manifest digest for the right architecture and pin the digest in deployment. Never copy digests from random online examples; digests must be retrieved from the registry of the image your organization uses.

Example checking a digest:

~~~bash
docker buildx imagetools inspect cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
docker pull cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
docker image inspect --format '{{json .RepoDigests}}' cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
~~~

In Kubernetes, configure the image by digest:

~~~yaml
containers:
  - name: jaeger
    image: cr.jaegertracing.io/jaegertracing/jaeger@sha256:<manifest-digest>
    imagePullPolicy: IfNotPresent
~~~

Record the release tag, digest, CPU architecture, and retrieval timestamp in a version matrix or release record. For custom images, also record the source commit and builder manifest. With multi-architecture images, verify whether the pinned digest is a manifest index or platform-specific manifest, and document the platform nodes run on.

Pinning digests does not replace security scanning or patch updates. When upgrading versions, create an intentional change: pick the new tag, verify the new digest, read release notes, run tests, and update the matrix.

## 9. Pre-Deployment Version Matrix

Use a single table to record components that must remain compatible. Never leave values like “latest”, “stable”, or “same as production” in place of concrete version numbers.

| Item | Value to Record | How to Verify |
| --- | --- | --- |
| Jaeger release | E.g., <code>2.23.0</code> | Release page and binary version |
| Image reference | Registry, tag, and digest | Registry manifest, <code>RepoDigests</code>, Kubernetes <code>imageID</code> |
| Platform | E.g., <code>linux/amd64</code> or <code>linux/arm64</code> | Image manifest and node architecture |
| Binary provenance | Official or custom; commit and builder manifest | Release artifact or build metadata |
| Component inventory | Required receivers, processors, exporters, connectors, extensions | <code>jaeger components</code> if available; otherwise docs/source tag and builder manifest |
| Config schema | Release docs and examples from the same tag | Configuration page and source tag |
| CLI validation | Presence/absence of <code>validate</code> and <code>components</code> | <code>jaeger --help</code> of the exact binary |
| Storage backend | Backend type and exact version | Jaeger release storage page |
| Storage schema/index | Schema version, index template, TTL, migration | Backend documentation and release notes |
| Query compatibility | Backend alias read by query | <code>extensions.jaeger_query.storage.traces</code> vs. exporter |
| Deployment package | Helm chart version or manifest revision | Chart metadata/release notes |
| Kubernetes | Cluster version and APIs used | Cluster version and manifest validation |
| Smoke test | Startup, ingest, write, query, restart | Logs, health, trace ID, and query result |

Example row of a release record:

| Field | Illustrative Value |
| --- | --- |
| Jaeger | <code>2.23.0</code> |
| Image | <code>cr.jaegertracing.io/jaegertracing/jaeger:2.23.0</code> |
| Digest | Fill in actual digest retrieved from registry |
| Storage | OpenSearch, version supported by the Jaeger release in use |
| Config source | E.g., <code>config-opensearch.yaml</code> from source tag <code>v2.23.0</code> |
| Validation | Result of <code>jaeger validate --config ...</code> if supported by binary |
| Runtime test | Startup + send OTLP + trace found in Query |
| Rollout | Canary/staging passed, rollback plan in place |

Update the matrix alongside every change to the Jaeger image, storage backend, chart, or custom component. If a cell has not been verified, mark it unverified; do not infer compatibility merely because two versions are both recent.

## 10. Pre-Rollout Testing

### 10.1. Testing in an Isolated Environment

Use the same image digest and configuration file planned for staging. Provision dedicated OTLP, Query, and storage endpoints or a test namespace. Never connect a test Jaeger instance to production storage without assessing schema, index, and data impacts.

Execute in order:

1. Verify image digest, platform, and component inventory.
2. Run `validate` if supported by the binary.
3. Start Jaeger with the exact YAML file and image digest.
4. Confirm OTLP receiver, storage extension, and query extension initialized.
5. Send a multi-span sample trace via OTLP/gRPC or OTLP/HTTP.
6. Search for the trace by Trace ID in Jaeger Query/UI.
7. Verify service name, span count, parent-child relationships, attributes, and timestamps.
8. Restart the process and verify storage persistence behavior matches the chosen backend type.
9. Simulate a storage connection error in the lab to observe retries, queues, backpressure, and logs.
10. Document results and differences relative to the currently running release.

### 10.2. Testing Storage Upgrades

Before upgrading Jaeger, read release notes for schema and index changes. Some releases require proactive operations before new components can use the storage. Backups must be verified by a restore test; having a snapshot alone does not prove recoverability.

If a release introduces protocol changes between Jaeger roles, Deployment documentation specifies the safe upgrade order for decoupled components as upgrading Query first, then Ingester if using Kafka, then Collector. Always prioritize upgrade instructions specific to the release being upgraded and do not apply this order blindly if release notes require otherwise.

### 10.3. Canary and Rollback

Once smoke tests pass, deploy one replica or a small group using the new digest. Monitor:

- Startup logs and component/config errors.
- OTLP receiver requests, rejected spans, and exporter failures.
- Storage write latency, errors, queues/backpressure, and disk usage.
- Query latency, trace lookup errors, and index visibility.
- Memory, CPU, restart count, and health/readiness.

Expand rollout only when the canary is stable and trace queries succeed. Retain the old image digest, old configuration, release record, and rollback plan. If backward-incompatible schema changes occurred, rolling back the binary alone may not suffice; a tested storage recovery plan is required.

## 11. Pre-Deployment Verification Checklist

Use this checklist in pull requests or release reviews:

- [ ] Identified the actual running binary/image, not merely reading a manifest tag.
- [ ] Recorded Jaeger version, registry, digest, platform, and provenance.
- [ ] Confirmed Jaeger v2 vs. Jaeger v1; no mixing of docs or commands between major versions.
- [ ] Used documentation, config examples, and source tag matching the exact Jaeger release.
- [ ] Verified component inventory of the exact binary/custom distribution.
- [ ] Every receiver, processor, exporter, connector, and extension in YAML exists and supports the required signals.
- [ ] Component IDs in pipelines match declared IDs.
- [ ] CLI <code>validate</code> and <code>components</code> are used only when confirmed by <code>jaeger --help</code> for that release.
- [ ] Validated configuration and ran test startup with the exact image digest.
- [ ] Storage backend and its version fall within the Jaeger release's support matrix.
- [ ] Storage exporter and Query extension reference the exact same logical backend.
- [ ] Schema/index, TTL, replication, and migrations have been checked.
- [ ] Sent an OTLP trace and located it in Query/UI.
- [ ] Verified logs, metrics, restarts, and behavior during transient storage failures.
- [ ] Helm chart/Kubernetes manifests are also pinned and tested per version.
- [ ] Canary, rollout stop criteria, backups, and rollback plan are in place.

## 12. Release-Specific Reference Sources

Prefer the following official pages and select the exact Jaeger version being deployed:

- [Jaeger Download](https://www.jaegertracing.io/download/) — binaries, container images, release tags, and v1/v2 lifecycle status.
- [Jaeger 2.23 Deployment](https://www.jaegertracing.io/docs/2.23/deployment/) — running roles and upgrade instructions.
- [Jaeger 2.23 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — Collector YAML, extensions, storage exporter, and config overrides.
- [Jaeger 2.23 Architecture](https://www.jaegertracing.io/docs/2.23/architecture/) — roles, components, and packaged components.
- [Jaeger 2.23 Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/) — supported backends and archive storage.
- [Jaeger 2.23 Elasticsearch](https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/), [OpenSearch](https://www.jaegertracing.io/docs/2.23/storage/opensearch/), and [Cassandra](https://www.jaegertracing.io/docs/2.23/storage/cassandra/) — specific backend versions, schemas, and configuration.
- [Jaeger source release v2.23.0](https://github.com/jaegertracing/jaeger/tree/v2.23.0) — configuration examples, schema source, and release builder manifest.

Verifying against the exact release ensures the configuration reflects what the binary can actually run. Knowing the image digest, component inventory, schema, backend, and smoke test results enables operations teams to deploy Jaeger v2 reproducibly, trace failures to their root cause, and maintain a clear rollback plan.
