# Deploying Jaeger v2 with a Version-Compatible Helm Chart

Helm packages the Kubernetes resources required for Jaeger into a release that can be installed, configured, upgraded, and rolled back. However, a Helm chart named Jaeger is not automatically compatible with every Jaeger release. Chart version, application version, image tag, Jaeger v2 configuration structure, storage backend, and Kubernetes version must all be cross-checked before deployment.

Jaeger v2 is based on the OpenTelemetry Collector architecture. Its pipeline, receiver, processor, exporter, extension, and storage configuration can differ significantly from charts built for Jaeger v1 or the legacy Jaeger Operator. If a chart only creates a Jaeger v1 all-in-one deployment, changing the image to Jaeger v2 is not enough to make that chart compatible. Templates, ConfigMaps, ports, probes, services, and storage wiring must also match the new application.

This lesson belongs to the **OBSERVABILITY_TRACING_TOOLING_JAEGER** module. It covers how to select a compatible chart, check Chart version and App version, verify images and values schema, deploy Jaeger v2 on Kubernetes, configure OTLP and storage, manage Secrets, test the release, and perform controlled upgrades and rollbacks.

## 1. Helm Chart, Application Version, and Image Version

A Helm chart involves multiple versions that must be distinguished:

| Component | Meaning | Example |
|---|---|---|
| Chart version | Version of the Helm package and templates | 1.8.2 |
| appVersion | Application version the chart targets | 2.23.0 |
| Image tag | Actual container image version running | 2.23.0 |
| Image digest | Immutable identifier of the image artifact | sha256:... |
| Kubernetes version | Cluster API/runtime version | 1.xx |

Chart version and appVersion do not necessarily share the same number. A chart can update templates without changing the Jaeger app; Jaeger can release a new version before the chart is updated. Some charts allow overriding the image tag, so `appVersion` in `Chart.yaml` does not guarantee the running image is actually that version.

When deploying, record at least the chart name, chart version, appVersion, image repository, image tag/digest, and Kubernetes version. Do not rely solely on the release name or chart name to conclude which Jaeger version is running.

### 1.1. Why Legacy Charts May Not Fit Jaeger v2

Charts built for Jaeger v1 may contain:

- Legacy command-line flag configuration structures.
- ConfigMaps following the v1 schema.
- Mismatched service ports or container ports.
- Readiness/liveness probes using endpoints that are no longer suitable.
- Deployment topologies assuming v1 all-in-one, separate collector/query, or legacy agent daemonsets.
- Environment variables and storage wiring from prior versions.
- Legacy Jaeger Operator CRDs or custom resources that no longer apply.
- RBAC, ServiceAccount, and security contexts unsuitable for the new image.

Jaeger v2 uses a pipeline and component model based on OpenTelemetry Collector. Therefore, you must verify that the chart supports Jaeger v2 and the configuration of your target release. Do not take a v1 chart and merely change the image tag.

### 1.2. Selecting a Chart Based on Compatibility Evidence

Before selecting a chart, confirm:

1. The chart is published from a trusted repository or OCI registry.
2. Chart documentation explicitly lists the supported Jaeger v2 release.
3. `appVersion` or image defaults match the target release.
4. Templates generate the required command, config file, and ports.
5. The values schema can configure storage, OTLP, probes, resources, and security.
6. The chart has release notes and a maintenance history.
7. The chart supports the cluster's Kubernetes version.
8. The chart does not pull in legacy Jaeger Operator/CRDs if the deployment does not use them.
9. Tested upgrade and rollback procedures exist.

If no upstream chart is compatible with the required release, you can maintain an internal or organization-vetted chart. In that case, the owner is responsible for tracking Jaeger v2 changes, updating templates, and testing the chart for every release.

## 2. Identifying the Chart Repository and Version

Charts can be distributed via traditional Helm repositories or OCI registries. How you add a repository depends on the publisher; always obtain the URL from official documentation or an organization-approved repository.

### 2.1. Exploring the Chart Repository

For a Helm repository:

~~~bash
helm repo add jaeger <documented-helm-repository-url>
helm repo update
helm search repo jaeger --versions
~~~

For an OCI registry, use the chart reference per the publisher's documentation:

~~~bash
helm show chart oci://<registry>/<namespace>/<chart> --version <chart-version>
~~~

Do not guess repository URLs or chart names from project names. A single repository may contain multiple charts, such as application charts, operator charts, or auxiliary charts.

### 2.2. Reading Chart.yaml and Metadata

Inspect:

~~~bash
helm show chart <chart-reference> --version <chart-version>
~~~

Verify:

- `name`.
- `version`.
- `appVersion`.
- `kubeVersion` if declared by the chart.
- `dependencies`.
- `maintainers` and `sources`.
- `annotations` or support metadata.

If the chart declares `kubeVersion`, compare it against the cluster. Even if omitted, you still must check the Kubernetes APIs used by the templates. The `appVersion` field is only metadata; verify the image tag in values and rendered manifests.

### 2.3. Reading Default Values

~~~bash
helm show values <chart-reference> --version <chart-version>
~~~

Read the full values file to understand:

- `image.repository`, `image.tag`, and `image.pullPolicy`.
- `command/args`.
- `configuration` or `configMap`.
- `service` ports and protocols.
- `ingress/gateway`.
- `resources` and `replicas`.
- `probes`.
- `securityContext` and `podSecurityContext`.
- `serviceAccount/RBAC`.
- `persistence/PVC` if supported by the chart.
- Storage credentials.
- `nodeSelector`, `affinity`, and `tolerations`.
- Network policy and monitoring integration.

Do not copy a `values.yaml` from a blog post or another chart version without comparing the schema. A renamed or ignored key can cause Helm to install successfully while the application runs with unexpected default settings.

## 3. Cross-Checking Jaeger v2 with the Chart

A compatible chart must produce the proper Jaeger v2 runtime configuration. Verify the following layers:

### 3.1. Container Image and Entrypoint

The image must be the chosen Jaeger v2 distribution. Verify repository, tag/digest, architecture, and entrypoint. A chart may define custom `command` or `args` to run a legacy binary/config. If the chart overrides the entrypoint, verify that the command is valid for the v2 image.

Do not rely on `appVersion` to confirm the container. Render the manifest and inspect the `image` field of the actual Deployment/StatefulSet.

### 3.2. Pipeline Configuration

Jaeger v2 configuration is based on the OpenTelemetry Collector component model. A deployment configuration may include:

- Receivers to ingest OTLP.
- Processors to batch, enrich, or process spans.
- Exporters to write traces to storage.
- Extensions for health, authentication, or storage integration.
- Service pipelines connecting receivers, processors, and exporters.
- Query components to serve queries according to Jaeger configuration.

Component names, schemas, and available parts depend on the Jaeger release/distribution. Do not assume every Collector Contrib component is included in the Jaeger image. If a connector or processor is missing from the distribution, choose a verified approach such as a separate Collector Contrib instance.

The chart should allow mounting or rendering the configuration file in the right schema. Verify that the ConfigMap is mounted at the expected path and the container command reads that exact file.

### 3.3. Service Ports

Cross-check receivers and service ports:

- OTLP/gRPC typically uses port 4317.
- OTLP/HTTP typically uses port 4318.
- Jaeger Query/UI uses the endpoint and port configured in the release.
- Health/metrics endpoints may use dedicated ports.

These port numbers are common conventions, not substitutes for actual configuration. Service port, targetPort, container listener, NetworkPolicy, and Ingress must align. Do not expose the OTLP receiver to the Internet without authentication, TLS, and appropriate access controls.

### 3.4. Probes and Graceful Shutdown

Probes must check the appropriate state of the Jaeger v2 process and required components. Do not use a legacy chart's health endpoint if the new image does not provide it.

- `startupProbe` allows time for startup and configuration loading.
- `readinessProbe` prevents routing traffic before the receiver/query is ready.
- `livenessProbe` detects a wedged process using appropriate criteria.
- `terminationGracePeriodSeconds` allows time to close listeners and flush data if supported by the application.

Overly strict probes can cause continuous pod restarts when storage is slow. Overly lax probes can route traffic to unready pods.

## 4. Preparing the Kubernetes Cluster

Before installing Jaeger, inspect the cluster and namespace:

~~~bash
kubectl version
kubectl get nodes -o wide
kubectl get namespaces
kubectl create namespace observability
~~~

If the namespace already exists, there is no need to recreate it. Verify deployment permissions and cluster policies.

### 4.1. Permissions and Admission Policies

Check:

- Does the deployer have permission to create Deployments, Services, ConfigMaps, Secrets, and PVCs?
- Does Pod Security Admission or a policy engine block the `securityContext`?
- Is there an image registry allowlist or signature verification requirement?
- Does the namespace have a `ResourceQuota`/`LimitRange`?
- Does a default `NetworkPolicy` deny traffic?
- Does the `ServiceAccount` have minimal required permissions?

A chart may render valid resources that are still rejected by an admission controller at creation time. Check events after `helm install`.

### 4.2. Capacity and Scheduling

Calculate CPU/memory requests and limits based on throughput, span count, batch size, storage latency, and replica count. Confirm nodes have adequate capacity and topology. Collectors/Jaeger often experience load spikes with traffic; do not set requests artificially low just to make pods schedule easily.

For workloads requiring stability, consider topology spread, anti-affinity, and disruption budgets as supported by the chart. Do not scale replicas if the pipeline contains stateful processing without designing appropriate routing.

### 4.3. Storage Backend

Jaeger v2 can use storage backends supported by the release and distribution. In production, identify a backend external to the Jaeger process along with its scaling, authentication, TLS, retention, and backup setup.

A chart may deploy the Jaeger process without deploying a database. Do not assume installing the Jaeger chart gives you production-ready storage. If the chart includes a storage dependency, verify whether it is meant for testing or production and who owns its operation.

## 5. Designing Environment-Specific Values

Separate values by environment to manage changes cleanly:

~~~text
deploy/
  jaeger/
    values-common.yaml
    values-dev.yaml
    values-staging.yaml
    values-production.yaml
~~~

Keep shared settings in common values and apply per-environment overrides. Never put passwords, tokens, private keys, or credentials into values files committed to Git.

### 5.1. Illustrative Values Example

The structure below only illustrates what needs to be configured. Key names must be verified against the chosen chart's values schema; not all charts use the same schema:

~~~yaml
image:
  repository: cr.jaegertracing.io/jaegertracing/jaeger
  tag: "2.23.0"
  pullPolicy: IfNotPresent

replicaCount: 2

service:
  type: ClusterIP
  ports:
    otlpGrpc: 4317
    otlpHttp: 4318
    query: 16686

resources:
  requests:
    cpu: 500m
    memory: 512Mi
  limits:
    cpu: "2"
    memory: 2Gi

podSecurityContext:
  runAsNonRoot: true

securityContext:
  allowPrivilegeEscalation: false
  readOnlyRootFilesystem: true

terminationGracePeriodSeconds: 30
~~~

Do not apply this snippet verbatim if the chart does not define these keys. Some charts use different object structures, require a dedicated config block, or do not support `replicaCount` as shown.

### 5.2. Separating Jaeger v2 Configuration

Keep the Jaeger v2 configuration in a dedicated file or values block supported by the chart. Example logical structure:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:

exporters:
  # Declare the storage exporter according to your actual backend and Jaeger release.

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [<configured-storage-exporter>]
~~~

This is an illustrative skeleton, not a complete runnable config file. Replace the exporter with a storage component supported by your Jaeger v2 release, and add extension/query components and service pipelines per the corresponding documentation. Do not leave placeholders in production configuration.

### 5.3. Version-Controlled Configuration Management

Whenever upgrading the chart or Jaeger, record:

- Chart version.
- `appVersion`.
- Image tag/digest.
- Applied values.
- Config schema/version.
- Kubernetes version.
- Storage backend/version.
- Release notes and change decisions.

Pin the chart version in install commands and CI/CD pipelines. Avoid referencing the latest chart without review.

## 6. Managing Secrets and Credentials

Do not store credentials in `values.yaml`, ConfigMaps, command-line flags, or Git. Use Kubernetes Secrets created via a secure workflow, External Secrets, or workload identity provided by the platform.

Some charts allow referencing an existing Secret. Inspect the values schema to see how environment variables, file mounts, or secure settings are injected.

Example creating a Secret from a local file:

~~~bash
kubectl create secret generic jaeger-storage-auth \
  --namespace observability \
  --from-file=credentials=./storage-credentials
~~~

The credentials file must be protected and never committed to a repository. In CI/CD, use the pipeline's secret store or workload identity; avoid printing Secret values in logs.

### 6.1. Access Permissions

Grant least-privilege permissions to Jaeger:

- Read/write storage access according to function.
- Read access only to required Secrets in the namespace if needed by the chart.
- Never grant `cluster-admin` to Jaeger workloads.
- Separate the Jaeger service account from deployment automation accounts.
- Restrict Query UI/API access by network and identity.

When using external storage, verify TLS and authentication from pods to the backend. Never disable certificate verification to bypass configuration errors.

## 7. Installing a Release with a Pinned Chart Version

After verifying the chart reference, chart version, values, and config, pre-render the templates:

~~~bash
helm template jaeger <chart-reference> \
  --namespace observability \
  --version <chart-version> \
  -f values-common.yaml \
  -f values-staging.yaml \
  > rendered-jaeger.yaml
~~~

Inspect the rendered manifest to check:

- Image repository/tag/digest.
- Deployment/StatefulSet and replicas.
- ConfigMap and mount path.
- Container `command/args`.
- Service ports and targetPorts.
- Probes.
- Resources and security context.
- Secret references.
- Ingress/NetworkPolicy.
- PVCs and storage class if present.

After reviewing, install:

~~~bash
helm upgrade --install jaeger <chart-reference> \
  --namespace observability \
  --version <chart-version> \
  -f values-common.yaml \
  -f values-staging.yaml \
  --wait \
  --timeout 10m
~~~

In production pipelines, consider `--atomic` so Helm automatically rolls back if an upgrade fails within the timeout. Understand the rollback scope and chart hook behavior before enabling it. Do not use `--create-namespace` if namespaces are managed separately by the platform without a convention allowing it.

### 7.1. Checking Release Status

~~~bash
helm list -n observability
helm status jaeger -n observability
helm get values jaeger -n observability
helm get manifest jaeger -n observability
~~~

Compare the stored values against the actual manifest. By default `helm get values` may show user-supplied values; use the appropriate flag if you need to inspect computed values. Never post outputs containing Secrets or sensitive data into public tickets.

## 8. Post-Installation Verification

### 8.1. Checking Kubernetes Resources

~~~bash
kubectl get pods,deployments,services -n observability -o wide
kubectl get events -n observability --sort-by=.lastTimestamp
kubectl describe pod <jaeger-pod> -n observability
~~~

Confirm:

- Pod is Ready.
- No `CrashLoopBackOff` or `OOMKilled`.
- Image matches the expected tag/digest.
- ConfigMap and Secret mounted successfully.
- Service has endpoints.
- Probes are not failing.
- Resource usage is within bounds.
- Events show no admission or scheduling errors.

### 8.2. Checking Logs

~~~bash
kubectl logs deployment/<jaeger-deployment> -n observability
~~~

Read startup logs to confirm the config was parsed, receivers bound the expected ports, storage connection succeeded, and the query component started. If the chart creates multiple containers or sidecars, inspect the specific container.

Do not rely solely on Pod `Running` status. A process may be running while the pipeline is missing an exporter, a receiver is not wired to the traces pipeline, or storage writes are failing.

### 8.3. Checking Service Endpoints

~~~bash
kubectl get svc,endpoints,endpointslices -n observability
~~~

Confirm the Service selector matches the pods, `targetPort` matches the listener, and endpoints show Ready addresses. If applications fail to send OTLP, also check DNS and NetworkPolicies from the application namespace.

### 8.4. Verifying End-to-End OTLP

Deploy a test workload instrumented with OpenTelemetry and send several requests. Verify:

1. The SDK exports successfully to the OTLP endpoint.
2. The Collector/Jaeger receiver accepts spans.
3. The pipeline processes spans without unexpected drops.
4. The storage exporter writes data.
5. Jaeger Query finds the trace.
6. The trace has accurate `service.name`, span tree, timestamps, and status.

An open port does not prove traces are reaching storage. Verify by TraceId or service/operation/time range in the Jaeger UI/Query.

### 8.5. Checking Query UI/API Exposure

If using Ingress or Gateway:

- Valid TLS certificate.
- Authentication is enabled.
- Query UI/API is not unintentionally exposed publicly.
- Path prefixes and rewrites are accurate.
- Backend service/port are correct.
- NetworkPolicy restricts access sources.
- CORS and proxy headers are correct if browser clients connect.

Keep the OTLP receiver on internal networks or protect it with TLS/authentication and appropriate policies. The Query UI may contain sensitive operational data and requires access control.

## 9. Configuring Ingress and Networking

Ingress should only serve the Query UI/API if required by the chart and architecture. The OTLP receiver is usually accessed internally via ClusterIP or a dedicated gateway; avoid sharing the same public route for all protocols without an explicit design.

Items to verify:

- The Ingress controller supports the required protocols.
- gRPC has proper HTTP/2 configuration.
- HTTP/OTLP routes preserve paths expected by the receiver.
- Timeouts are sufficient for payloads and queries.
- TLS termination and backend TLS are properly configured.
- Authentication does not break OTLP clients.
- Rate limiting fits query traffic.
- NetworkPolicy allows the proper sources.

If a service mesh is present, check mTLS, sidecar injection, protocol detection, and routing. A gRPC port behaves differently from HTTP/1.1; declare service port names/protocols as required by the mesh.

## 10. Storage and Persistence

The Jaeger chart does not automatically ensure persistent storage. You must define the storage backend and data management strategy.

### 10.1. External Storage

In production, storage is typically operated as a separate service or dedicated cluster. Jaeger requires the appropriate endpoint, credentials, TLS, and schema. The chart must inject that configuration into Jaeger v2 properly.

Verify:

- Backend version is supported.
- Network connectivity from the Jaeger namespace.
- Authentication and TLS.
- Index/template/schema migrations.
- Retention and capacity.
- Backup/snapshot and restore testing.
- Query latency and write rejections.

### 10.2. Persistent Volumes

If the deployment uses local/embedded storage or queues that must survive restarts, verify the PVC, storage class, access modes, and filesystem permissions. Never use an ephemeral container filesystem for data that must survive pod replacement.

With a StatefulSet, verify the claim template and PVC retention/deletion policy during Helm uninstall or scale down. Never delete a release or PVC to attempt a rollback without knowing where data resides.

### 10.3. Collector Queues and Jaeger Storage Are Separate Layers

If a standalone Collector sits in front of Jaeger, the Collector's persistent queue only holds telemetry waiting to be exported. It does not replace Jaeger storage retention. Conversely, Jaeger storage cannot recover spans that were never exported from the SDK or Collector.

Maintain separate dashboards for queues, exporter errors, storage capacity, and retention.

## 11. Topology Deployment and Scaling

Jaeger v2 can run ingestion and query pipelines together depending on release configuration. Splitting receivers, gateways, query, or storage into separate deployments depends on architecture and supported components. Do not copy Jaeger v1 or legacy Operator topologies without verifying them against Jaeger v2.

### 11.1. Replica Count

Increasing replicas for stateless workloads can increase request ingestion and query capacity, but processor state must be considered. Tail sampling requires routing spans with the same TraceId to the same sampler instance; random scaling can split traces. When using stateful connectors/processors, design routing or deployment topology per component documentation.

### 11.2. Horizontal Pod Autoscaler

If the chart supports HPA, choose metrics reflecting actual load such as CPU, memory, or appropriate custom metrics. Low CPU does not guarantee the pipeline is free of network/storage bottlenecks. Monitor queue growth, exporter latency, and receiver refusals alongside autoscaling.

HPA does not replace storage capacity planning. When query load increases, scaling the query layer can help; when backend writes are slow, adding Jaeger replicas can overload storage further.

### 11.3. Pod Disruption and Availability

With multiple replicas, consider PodDisruptionBudgets, topology spread, and anti-affinity. Verify readiness so traffic is not routed to unready pods. Set a termination grace period long enough for shutdown and component flush behavior.

Do not set PDBs or replica counts mechanically. A single replica cannot maintain availability during a node drain; too many replicas increase cost and storage load.

## 12. Upgrading the Chart and Jaeger v2

Chart upgrades and Jaeger upgrades are two independent changes. A new chart may only modify templates; a new app image may change config schemas or storage behavior. Track both.

### 12.1. Before Upgrading

1. Record current chart version, `appVersion`, image digest, and values.
2. Read the chart release notes.
3. Read the release notes/migration guide for the target Jaeger version.
4. Compare the values schemas.
5. Check Kubernetes API compatibility.
6. Check storage backend compatibility and migrations.
7. Check ConfigMaps, Secrets, probes, ports, and service names.
8. Back up storage if schemas or indices change.
9. Render new manifests and review diffs.
10. Test in staging.

### 12.2. Render and Diff

~~~bash
helm template jaeger <chart-reference> \
  --namespace observability \
  --version <target-chart-version> \
  -f values-common.yaml \
  -f values-production.yaml \
  > rendered-target.yaml
~~~

Compare the rendered manifest against the current version stored in configuration management. You can use the Helm diff plugin if installed and approved by your organization. Pay special attention to changes affecting pods, PVCs, Services, ConfigMaps, Secrets, ingress, or RBAC.

Do not assume Helm merges all values changes as expected. Omitted keys may retain old values or pick up new defaults depending on the upgrade path and chart. Inspect computed values and manifests after upgrading.

### 12.3. Performing a Controlled Upgrade

~~~bash
helm upgrade jaeger <chart-reference> \
  --namespace observability \
  --version <target-chart-version> \
  -f values-common.yaml \
  -f values-production.yaml \
  --wait \
  --timeout 10m
~~~

Watch pod rollouts, logs, endpoints, receiver metrics, exporter errors, and the Query API. Run a canary trace through the entire pipeline. Do not close the change window simply because Helm reports the release as deployed.

### 12.4. Rollback

Check history:

~~~bash
helm history jaeger -n observability
~~~

Roll back to a previous revision:

~~~bash
helm rollback jaeger <revision> -n observability --wait --timeout 10m
~~~

Helm rollback restores the release's Kubernetes manifests, but does not automatically revert data changes in storage. If the Jaeger upgrade ran migrations or changed index schemas, a separate compatibility plan is required. Do not roll back an older image onto upgraded storage if the older Jaeger version does not support the new schema.

## 13. Managing CRDs and Operators

Some charts deploy an Operator or install CRDs. Distinguish Jaeger application charts from Jaeger Operator charts.

- If running Jaeger v2 Deployments directly, do not install Operators/CRDs if unnecessary.
- If using an Operator, confirm the Operator version supports the target Jaeger v2 release.
- Read the migration guides for CRDs and custom resources.
- Manage CRD lifecycles separately per chart/operator documentation.

Helm treats CRDs placed in a chart's `crds` directory specially: CRDs are not automatically upgraded or deleted like normal templated resources. When a chart updates CRDs, follow the publisher's dedicated CRD upgrade procedure. Do not delete CRDs to work around Helm errors, as doing so can impact all matching custom resources across the cluster.

## 14. Security and Hardening

Chart configuration should comply with cluster policies:

- Run as non-root if supported by the image.
- Disallow privilege escalation.
- Use a read-only root filesystem if supported by the application.
- Drop unnecessary Linux capabilities.
- Apply an appropriate seccomp profile.
- Avoid `hostNetwork`/`hostPID` without clear justification.
- Use a dedicated ServiceAccount.
- Restrict RBAC.
- Use Secrets or workload identity for storage.
- Enable TLS/authentication on appropriate transport paths.
- Restrict Ingress and OTLP network exposure.
- Pin image digests and verify image provenance.
- Manage vulnerability scanning and image updates.
- Audit deploy/upgrade/rollback operations.

Some `securityContext` settings may prevent the image from starting if the application needs to write to the filesystem or use a specific UID. Test in staging and adjust directory/volume permissions properly; never disable all hardening just to make a pod run.

## 15. Troubleshooting Helm Deployments

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Helm cannot find chart | Wrong repository/OCI reference or un-updated index | Verify chart source and version |
| Desired chart version unavailable | Repository has not published or has removed the version | Check publisher release history |
| Helm install succeeds but pod crashes | Incompatible image/command/config | Inspect rendered manifest and container logs |
| Config parse error | Jaeger v1 config or wrong schema for v2 | Cross-check config docs for the exact Jaeger release |
| Pod Ready but no traces | Receiver/pipeline/exporter wired incorrectly | Check OTLP receiver, service ports, and storage export |
| OTLP connection refused | Wrong Service targetPort or receiver not bound | Check Service, endpoints, and logs |
| ImagePullBackOff | Wrong registry auth, image tag, or architecture | Check image reference and pull Secret |
| PVC Pending | Incompatible StorageClass or access mode | Check PVC events and provisioner |
| Helm upgrade timeout | Bad probe, unready pod, or slow storage | Check rollout, events, and startup logs |
| UI unreachable | Wrong Ingress path/TLS/service port | Check ingress controller and backend service |
| Storage write errors | Credentials, TLS, backend health, or schema | Check exporter logs and backend health |
| Rollback does not restore data | Storage migrations do not revert via Helm | Apply dedicated restore/schema plan |
| Chart creates legacy CRDs | Using an Operator chart or v1 chart | Verify chart purpose and compatibility |

### 15.1. Investigation Commands

~~~bash
helm status jaeger -n observability
helm history jaeger -n observability
helm get values jaeger -n observability
helm get manifest jaeger -n observability

kubectl get pods -n observability -o wide
kubectl get events -n observability --sort-by=.lastTimestamp
kubectl describe deployment <jaeger-deployment> -n observability
kubectl logs deployment/<jaeger-deployment> -n observability
kubectl get svc,endpoints,endpointslices -n observability
~~~

When troubleshooting, start with the rendered manifest, then inspect live resources and logs. Do not change multiple values at once; change only one related group at a time to identify which change resolves the issue.

## 16. Hands-on Practice: Deploying Jaeger v2 to Staging

### Step 1: Select the Chart

Find a chart from a trusted source. Confirm the chart documentation explicitly supports the target Jaeger v2 release. Record the chart version, `appVersion`, and image repository/tag.

### Step 2: Inspect the Values Schema

Run `helm show values` and inspect keys needed for image, config, ports, probes, resources, security, and storage. Do not borrow values from a different chart/operator.

### Step 3: Prepare the Namespace and Secret

Create the namespace if needed. Provision the Secret containing storage credentials via a secure workflow. Verify the ServiceAccount and NetworkPolicy.

### Step 4: Prepare the Jaeger v2 Configuration

Create the OTLP receiver, processors, and storage exporter configuration matching the release schema. Verify components exist in the Jaeger distribution or deploy Collector Contrib separately if needed.

### Step 5: Render the Chart

Use `helm template` with the pinned chart version and environment values. Inspect the manifest to verify image, command, config mounts, ports, probes, resources, and Secret references.

### Step 6: Install the Release

Run `helm upgrade --install` with an explicit `--version`, `--wait`, and an appropriate timeout. Monitor the rollout and Kubernetes events.

### Step 7: Verify Ingestion and Querying

Send a test trace via OTLP. Confirm the receiver accepts it, storage writes succeed, and Jaeger Query finds the trace. Test the UI/API through the secured endpoint.

### Step 8: Test an Upgrade

Select the next chart/Jaeger version in staging. Compare values schemas and rendered manifests, run a canary trace, and verify storage compatibility.

### Step 9: Test a Rollback

Roll back the Helm revision in staging. Confirm pods, config, services, and queries work. If storage migrations occurred, test the dedicated recovery procedure rather than assuming Helm rollback suffices.

### Step 10: Record the Release Inventory

Save the chart version, `appVersion`, image digest, values revision, config revision, Kubernetes version, storage version, and test results. Use this record as the baseline for the next upgrade.

## 17. Operational Principles

- Choose a chart with proven support for the target Jaeger v2 release.
- Distinguish chart version, `appVersion`, image tag, and digest.
- Do not turn a Jaeger v1 chart into v2 just by swapping the image.
- Pin chart versions and image digests in production.
- Read the values schema and release notes before upgrading.
- Render and review manifests before applying.
- Verify command, config path, receiver ports, probes, and storage.
- Never store credentials in public values or Git.
- Separate Query UI exposure from OTLP ingestion when needed.
- Test traces end-to-end rather than only checking Pod Ready status.
- Define storage retention, backups, and migrations independently of Helm.
- Manage CRD lifecycles separately if using an Operator.
- Test upgrades and rollbacks in staging.
- Monitor receiver, exporter, storage, and query health post-deployment.
- Maintain a release inventory so deployments are reproducible.

## 18. Completion Checklist

- [ ] Target Jaeger v2 release identified.
- [ ] Chart chosen from a trusted source and verified to support that release.
- [ ] Chart version, `appVersion`, and image tag/digest recorded.
- [ ] Kubernetes version and API compatibility verified.
- [ ] Values schema read for the exact chart version.
- [ ] Confirmed chart does not carry incompatible Jaeger v1 configuration.
- [ ] Command, args, and config mount path verified.
- [ ] OTLP receiver and Service ports configured properly.
- [ ] Storage exporter/backend compatibility confirmed.
- [ ] Credentials managed via Secrets or workload identity.
- [ ] Appropriate resources, probes, and graceful shutdown configured.
- [ ] Manifests rendered and reviewed before installation.
- [ ] Release installed with a pinned chart version.
- [ ] Pods, events, logs, services, and endpoints verified.
- [ ] Test trace sent and verified via Jaeger query.
- [ ] Query UI/API and OTLP receiver protected.
- [ ] Independent storage backup/retention in place.
- [ ] CRD lifecycle checked if using an Operator.
- [ ] Upgrade and rollback tested in staging.
- [ ] Release record and test results documented.

## References

- [Jaeger documentation](https://www.jaegertracing.io/docs/)
- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger project Helm charts and release sources](https://github.com/jaegertracing/helm-charts)
- [Helm — Charts](https://helm.sh/docs/topics/charts/)
- [Helm — Values files](https://helm.sh/docs/chart_template_guide/values_files/)
- [Helm — Upgrade](https://helm.sh/docs/helm/helm_upgrade/)
- [Helm — Rollback](https://helm.sh/docs/helm/helm_rollback/)
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/)
- [Kubernetes — Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
