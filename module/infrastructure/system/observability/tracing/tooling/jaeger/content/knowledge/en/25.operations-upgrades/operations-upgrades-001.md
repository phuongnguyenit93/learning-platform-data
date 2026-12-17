# Managing Configuration, Versions, and Changes Through a Reproducible Process

## Objectives and Context

Jaeger v2 is an observability service with many configurable components: OTLP receivers, processors, storage extensions, exporters, the Query service, health checks, internal telemetry, and environment variables. When deployed across multiple environments or multiple clusters, manually editing individual Pods easily causes configuration drift. One instance may run a new image with an old ConfigMap; a Query service may read a different storage backend than the Collector; or an upgrade may change component behavior without being detected before production.

Configuration and version management must ensure that every deployment can answer four questions:

1. **Which version is running?** Image tag/digest, Jaeger release, versions of packaged Collector components, and storage backend version.
2. **Which configuration is running?** Configuration files, environment variables, Secret references, and corresponding checksums.
3. **How were the changes verified?** Schema, startup, ingest, query, storage compatibility, and rollback capability.
4. **Can it be reproduced or rolled back to the previous state?** Manifests, config artifacts, image digests, and deployment procedures must be versioned.

This lesson belongs to the **Operations and Upgrades** chapter of the `OBSERVABILITY_TRACING_TOOLING_JAEGER` module. The goal is to apply configuration-as-code, pin versions, manage secrets separately, validate configuration before rollout, deploy in stages, observe after changes, and roll back in a controlled manner.

## Configuration Management Principles

### Configuration Is Part of the Release

A Jaeger release cannot be identified by image tag alone. Actual behavior also depends on YAML files, environment variables, Secrets, ConfigMaps, process flags, and backend configuration. A release can be identified by the set of:

```text
Jaeger image digest
+ Jaeger configuration revision
+ Secret version references
+ Kubernetes manifests / Helm values
+ Storage backend compatibility state
+ Deployment parameters
```

Every time a member of this set changes, runtime behavior may change. Record both the configuration and the image in the same release record so deployments can be reproduced accurately.

### Use Configuration-as-Code

Store Jaeger configuration and deployment manifests in Git or a configuration management system with version history. Every change goes through a defined review, validation, and release process.

A reference repository structure:

```text
observability-jaeger/
  config/
    base/
      jaeger.yaml
    overlays/
      dev/
        values.yaml
      staging/
        values.yaml
      production/
        values.yaml
  kubernetes/
    base/
      deployment.yaml
      service.yaml
    overlays/
      dev/
      staging/
      production/
  policies/
    retention.md
    rollout.md
    rollback.md
  releases/
    release-record-template.yaml
```

This is an illustrative layout; you can use Helm, Kustomize, or whichever GitOps tool is standardized by your organization. What matters is that rendered artifacts used for deployment can be traced back to the source revision.

### Separate Configuration and Secrets

Non-sensitive configuration such as receiver ports, pipelines, batch settings, storage backend names, and log levels can live in configuration files/ConfigMaps. Credentials, tokens, private keys, and passwords must be managed via Secrets or a secret manager.

Example of Jaeger v2 referencing environment variables:

```yaml
extensions:
  jaeger_storage:
    backends:
      traces_backend:
        elasticsearch:
          server_urls:
            - ${env:ES_URL}
          auth:
            basic:
              username: ${env:ES_USERNAME}
              password: ${env:ES_PASSWORD}

  jaeger_query:
    storage:
      traces: traces_backend

exporters:
  jaeger_storage_exporter:
    trace_storage: traces_backend
```

Actual values are injected at runtime. Do not commit passwords to Git, and do not pass tokens in command-line arguments or URLs. If using Kubernetes Secrets, enforce RBAC and encryption-at-rest according to cluster policy; Secret objects must also be protected in the GitOps pipeline.

## Managing Jaeger and Dependency Versions

### Pin Image Versions

Do not use mutable tags such as `latest` in production. Select a specific Jaeger release and record the image digest in manifests when stronger reproducibility is required.

Example:

```yaml
containers:
  - name: jaeger
    image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
    imagePullPolicy: IfNotPresent
```

In strict release environments, pin the digest:

```yaml
image: cr.jaegertracing.io/jaegertracing/jaeger@sha256:<approved-image-digest>
```

The digest in the example is a placeholder; you must retrieve the verified digest from your organization's registry. The tag helps humans identify the release, while the digest identifies immutable image contents. Record both the tag and the digest in the release record.

### Track Storage Backend Versions

Jaeger and the storage backend have related but non-identical lifecycles. A Jaeger upgrade may require changes to mappings, index templates, schemas, or index creation behavior; an Elasticsearch/OpenSearch/Cassandra upgrade may change APIs, authentication, or query/write behavior.

Before upgrading any component, check:

- Current and target Jaeger versions.
- Versions of Collector components packaged in the Jaeger release.
- Storage backend version and compatibility requirements.
- Index templates/mappings, index prefix, and lifecycle policies.
- Authentication/TLS libraries and proxies/gateways.
- Helm chart/operator and Kubernetes API versions if used.
- Application-side SDK/agent/OTLP client versions.

Do not assume Jaeger is compatible with every backend version just because a TCP connection succeeds. Check release notes and compatibility documentation for both sides.

### Store a Release Manifest

Each release should have a record capturing at minimum:

```yaml
release:
  name: jaeger-production-2026-12-09
  jaeger_version: 2.23.0
  image_digest: sha256:<approved-image-digest>
  config_revision: <git-commit-sha>
  deployment_revision: <git-commit-sha>
  secret_versions:
    storage_credentials: <secret-version-reference>
  storage:
    type: elasticsearch
    version: <approved-backend-version>
    index_prefix: jaeger-prod
  deployed_at: <timestamp>
  change_reference: <change-ticket>
```

Do not record secret values in the release record. Record only secret versions/references so you can identify which credential version was injected.

## Reproducible Change Process

A configuration change should follow the same sequence of steps regardless of whether it modifies a receiver, batch processor, storage, query, sampling, or internal telemetry.

```mermaid
flowchart TD
    A[Propose change and objective] --> B[Commit config/manifests]
    B --> C[Review and schema check]
    C --> D[Render artifact for environment]
    D --> E[Deploy dev/staging]
    E --> F[Smoke test ingest, storage, query]
    F --> G{Checks pass?}
    G -->|No| H[Roll back staging and fix change]
    G -->|Yes| I[Approve production rollout]
    I --> J[Canary / rolling deployment]
    J --> K[Observe metrics, logs, traces]
    K --> L{SLOs and data stable?}
    L -->|No| M[Roll back per release record]
    L -->|Yes| N[Close change and store evidence]
```

### 1. Describe Objective and Scope

A change request should describe:

- Problem to solve or reason for upgrade.
- Affected components: Collector, Query, Ingester, storage, or UI.
- Target environment and cluster.
- Config fields/image/backend version to be changed.
- Expected impact on ingest rate, query latency, memory, storage, and availability.
- Success criteria and rollback criteria.

Avoid change requests like “update Jaeger to latest”. Specify the exact release, key differences, and rationale for choosing that release.

### 2. Make Changes in Git

Create a dedicated branch or commit for a single change objective. Keep diffs small so reviewers can easily see which configuration changed and why. Do not edit running Pods directly as a primary deployment method; unrecorded runtime changes cause configuration drift and undermine reproducibility.

Reviews should check:

- YAML indentation and component structure.
- Whether receivers/exporters/extensions are declared and enabled in the right places.
- Whether backend names referenced by the storage exporter and Query match.
- Whether environment variables and Secret references are complete.
- Whether ports, endpoints, TLS, and authentication match the environment.
- Whether resource requests/limits and probes are appropriate.
- Whether retention or sampling changes affect data.

### 3. Render the Final Configuration

If using Helm/Kustomize, inspect the rendered manifests rather than reading only values or templates. In particular, verify image, args, ConfigMap name, Secret reference, Service selector, probes, and environment variables.

Example with Helm:

```bash
helm template jaeger ./chart \
  --namespace observability \
  -f config/overlays/staging/values.yaml \
  > rendered-jaeger.yaml
```

Example with Kustomize:

```bash
kubectl kustomize kubernetes/overlays/staging \
  > rendered-jaeger.yaml
```

The rendered file is an inspection artifact. Do not commit output containing rendered secrets or directly interpolated credentials. With a secret manager, verify references/permissions separately in the target deployment environment.

### 4. Validate Configuration Before Rollout

Run checks appropriate for your toolchain:

```bash
kubectl apply --dry-run=server -f rendered-jaeger.yaml
```

A server-side dry run validates Kubernetes API schemas and admission policies, but does not verify that Jaeger can parse the Collector-style configuration file inside the ConfigMap. Add a step that runs the exact target Jaeger image with the candidate config in a test environment to catch nonexistent components, invalid fields, or unenabled extensions.

Example running Jaeger with a candidate config file in a test container:

```bash
docker run --rm \
  -v "$PWD/config/jaeger.yaml:/etc/jaeger/config.yaml:ro" \
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0 \
  --config /etc/jaeger/config.yaml
```

This is smoke validation using the actual binary of the target release; the process may keep running if the config is valid, so pipelines must enforce a timeout and inspect startup/exit logs appropriately. If the release provides a dedicated validation command, prefer the command documented in the release documentation. Do not treat `kubectl apply --dry-run` as Jaeger's config parser.

### 5. Test in Staging

Staging should closely match production in pipeline structure, storage type, auth/TLS, and version. It does not need to have the same scale, but it must verify compatibility and the real data path.

Minimum smoke tests:

1. Pod starts and the startup probe succeeds.
2. Readiness probe adds the Pod to the Service at the right time.
3. OTLP receiver listens on the expected protocol/port.
4. Send a test trace with a known trace ID.
5. Receiver accepted spans increase.
6. Storage exporter writes successfully with no sustained send failures.
7. Query API/UI finds the trace ID.
8. Query service, health endpoint, and internal metrics work.
9. Inspect logs for unexpected config or deprecation errors.
10. Confirm retention/index policy still applies to data properly.

If the change involves sampling, compare retained trace ratios by error/latency and check that services in the same trace preserve context. If the change involves storage, check write/read latency, mappings, index growth, and lifecycle.

## Managing Environment Differences

### Use One Structure with Per-Environment Overlays

Keep a shared pipeline structure and override only necessary values such as endpoints, resource attributes, replica counts, resource limits, and storage credentials.

| Attribute | Dev | Staging | Production |
|---|---|---|---|
| Jaeger version | Same release candidate or current release | Version about to be deployed | Approved version |
| Storage | Memory or small dedicated backend | Production-compatible backend | Durable backend with backup/retention |
| Replicas | 1 | Per test topology | Per HA/SLO |
| Sampling | Can be high for debugging | Close to production | Per production policy |
| Credentials | Dev secret | Staging secret | Dedicated production secret |
| Resource limits | Small per workload | Representative of workload | Per capacity plan |

Do not let staging overlays share production Secrets or production index prefixes. Do not use the same admin credential across all three environments.

### Prevent Config Drift

Signs of drift:

- Pods in the same Deployment running different ConfigMap revisions.
- Inconsistent image tags across replicas.
- An environment missing environment variables or Secret keys.
- Direct edits via `kubectl edit` without updating Git.
- Helm release and GitOps manifests at different revisions.
- Query service and Collector using different storage configurations.

Reduce drift by:

- Managing manifests and config in a single source of truth.
- Using versioned ConfigMaps/Secrets or checksum annotations to trigger rollouts when content changes.
- Recording image digests and config revisions in release records.
- Enabling GitOps drift detection if the platform supports it.
- Periodically comparing live manifests with desired state.
- Restricting direct edit permissions in the production namespace.

Example checksum annotation in a Deployment:

```yaml
spec:
  template:
    metadata:
      annotations:
        checksum/config: "<sha256-of-rendered-config>"
```

When ConfigMap contents change and the checksum changes, the Pod template changes as well, causing the Deployment to trigger a new rollout. Do not put Secret contents in annotations; if you need to trigger rollouts when a Secret version changes, use an appropriate version/reference mechanism or secret controller.

## Jaeger Upgrade Strategy

### Read Release Notes and Breaking Changes

Before upgrading:

1. Read Jaeger release notes from the current version through the target version.
2. Check for deprecated or schema-changed component configurations.
3. Check for changes to default ports, endpoints, health checks, UI, and Query API.
4. Check Collector component compatibility and internal telemetry changes.
5. Check storage schemas, index templates, mappings, and migration requirements.
6. Check Kubernetes chart/operator versions and API compatibility.
7. Identify sequential upgrade requirements if any; do not skip versions when documentation requires intermediate releases.

Do not infer compatibility just because the old YAML file parses successfully. A deprecated field may be ignored, allowing the config to run while behaving differently than expected. Compare startup logs and component behavior after upgrading.

### Upgrade by Role

If deploying Collector, Ingester, and Query separately, each role can be upgraded according to a verified compatibility strategy:

- Query may be upgraded before or after Collector depending on storage/API compatibility; check release guidance.
- Collector requires checking receiver/exporter behavior, OTLP protocol, and queue/retry.
- Ingester requires checking offset commit, replay semantics, and storage write behavior.
- Storage backends must be upgraded according to their own compatibility matrix and backed up before migration.

Do not assume every role can be upgraded independently if they share a schema or internal protocol. With all-in-one, all components share one process, so rollouts and rollbacks affect ingest and query simultaneously.

### Rolling Updates and Canaries

With multi-replica Deployments, rolling updates can reduce downtime but do not automatically guarantee zero data loss. Check:

- `maxUnavailable` and `maxSurge`.
- PodDisruptionBudget if disruption must be bounded.
- Readiness/startup probes.
- Graceful shutdown and termination grace period.
- OTLP client retry and exporter queue persistence semantics.
- Whether remaining replicas have sufficient capacity while one Pod is being replaced.

A canary on one replica or a slice of traffic can surface issues before full rollout. Monitor accepted/refused spans, exporter failures, queue utilization, storage write latency, query latency, and Pod restarts during the defined observation window.

If the collector uses an in-memory queue, Pod restarts can lose buffered data not yet written. If restart resilience is required, verify that a persistent queue or durable buffer (such as Kafka) is configured and working. Do not claim a zero-data-loss rollout based solely on `maxSurge`.

## Managing Storage Changes

Storage changes carry higher risk than UI or log-level changes because they affect persisted data.

Before changing storage:

- Take a snapshot/backup using the backend's mechanism and verify restore capability.
- Record index prefixes, index templates/mappings, and lifecycle policies.
- Check storage capacity and disk watermarks.
- Check Jaeger read/write permissions and TLS certificates.
- Determine whether migration/reindex is needed.
- Determine whether the old Query can read data after migration.
- Prepare a maintenance window or dual-write/read strategy if needed.

Do not run destructive migrations without a verified backup. When changing index prefixes, backends, or mappings, define clearly how old data will be queried during the transition and when it will be retired.

### Changing Endpoints/Credentials

When rotating endpoints or credentials:

1. Create new credentials with least-privilege permissions.
2. Verify Jaeger can connect, read, and write with the new credential in staging.
3. Update the Secret reference through the release pipeline.
4. Roll out in the appropriate role order.
5. Verify exporter success and Query results.
6. Revoke old credentials once no workloads use them.

Do not rotate passwords by manually editing Secrets without recording the version. If Secret updates do not automatically trigger Pod restarts or process reloads, have a controlled rollout mechanism.

## Controlled Rollback

Rollback must revert to a known release set, not just swap the image tag back to an older version. The release record should point to the corresponding image digest, config revision, manifest revision, and Secret version/reference.

Rollback triggers may include:

- Startup/readiness failures exceeding thresholds.
- Sustained increases in exporter send failures or refused spans.
- Query error rate or P95/P99 latency violating SLOs.
- Storage write rejections, mapping errors, or degraded cluster health.
- Pod restart loops, OOMKilled, or abnormal CPU throttling.
- Data correctness issues such as new traces not being queryable.

Rollback procedure:

1. Halt further rollout.
2. Capture current metrics/logs and revision to preserve evidence.
3. Select a prior release verified to be compatible with current storage.
4. Roll back image, config, and manifests as a single unit.
5. Do not automatically roll back storage schemas if migration already modified data; follow a backend-specific procedure.
6. Verify Pod Ready, receiver accepted spans, exporter sent/failed spans, and Query API.
7. Send a test trace and confirm it is queryable.
8. Document root cause, impact duration, and any potentially lost data.

Application rollback cannot always reverse a storage migration. Some migrations are one-way compatible; in such cases, you may need a forward fix or a planned snapshot restore rather than downgrading the backend version.

## Post-Change Monitoring

During the post-rollout observation window, compare against the pre-change baseline:

| Group | Signals | Question |
|---|---|---|
| Availability | Pod Ready, restart count, health endpoint | Are replicas stable? |
| Ingest | Receiver accepted/refused spans | Are traces being accepted normally? |
| Processing | Processor drops, memory limiter, queue | Is the pipeline congested or dropping spans? |
| Storage | Exporter sent/failed spans, write latency, backend health | Are traces being written successfully? |
| Query | API error rate, P95/P99 latency | Are both new and old traces queryable? |
| Resource | CPU, memory, heap, disk, network | Are there any resource regressions? |
| Correctness | Test trace ID, service/operation visibility | Is data complete and in the right environment? |

Do not check only whether Pods transition to Running. Running does not mean Ready; Ready does not mean storage writes succeed; exporter success alone does not prove Query can read traces. Smoke tests must traverse ingest → storage → query.

## Runbook for Misconfiguration After Rollout

1. Identify the running revision/image digest on each Pod.
2. Retrieve ConfigMap/Secret references and injected environment variables; do not print secret values.
3. Compare live Deployment/ConfigMap against artifacts rendered from Git.
4. Inspect Jaeger startup logs for invalid fields, missing components, or deprecated fields.
5. Check health endpoints, receiver metrics, and pipeline metrics.
6. Send a test trace via OTLP and monitor receiver/exporter counters.
7. Check storage write responses and Query API using the trace ID.
8. If errors are widespread, halt rollout and roll back both config and image to a known-good release.
9. If the error is caused by a Secret/endpoint, fix the configuration source and create a new revision; do not patch individual Pods.
10. Save evidence, change reference, and root cause to update the runbook.

## Operations and Upgrades Checklist

- [ ] Jaeger image is pinned to a specific release; production has a verified digest.
- [ ] Config and Kubernetes manifests are managed under version control.
- [ ] Each release records image digest, config revision, deployment revision, and Secret references.
- [ ] Credentials reside in Secrets/secret manager, not in Git or release records.
- [ ] Config is rendered and validated per target environment before rollout.
- [ ] Kubernetes dry run and Jaeger startup/config validation are executed separately.
- [ ] Staging verifies ingest, storage, query, health, and internal telemetry.
- [ ] Release notes and compatibility for Jaeger, Collector components, storage, and Kubernetes have been reviewed.
- [ ] Storage migrations have backup/restore and a compatibility plan.
- [ ] Rollout includes a canary/rolling strategy, probes, capacity, and graceful shutdown.
- [ ] Queue persistence/durable buffering is well understood before claiming zero data loss.
- [ ] A baseline and post-rollout observation window are defined.
- [ ] Rollback covers image, config, and manifests; storage rollback is evaluated separately.
- [ ] Live state is compared against desired state to detect config drift.
- [ ] Change records store evidence and post-deployment results.

## Key Takeaways

Sustainable Jaeger management requires treating the image, configuration, Secret references, Kubernetes manifests, and storage compatibility as a unified release. Store configuration as code, pin images by version/digest, separate secrets, render artifacts per environment, and validate both Kubernetes schemas and Jaeger's config parser before rollout.

Upgrades should pass through staging, smoke test ingest → storage → query, and then proceed via canary or rolling deployment with a baseline and clear rollback criteria. Rolling updates do not automatically guarantee zero span loss if the exporter queue is memory-only. Storage migrations require backups and dedicated plans; application rollback does not necessarily reverse schema/backend migrations. Every change must have a release record and evidence so it can be reproduced, investigated, and recovered.

## References

- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): Collector-style configuration structure, extensions, pipelines, and environment variables.
- [Jaeger v2.23 – Deployment](https://www.jaegertracing.io/docs/2.23/deployment/): how to deploy and operate Jaeger v2.
- [Jaeger v2.23 – Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/): configuration, characteristics, and requirements of storage backends.
- [Jaeger – Releases](https://github.com/jaegertracing/jaeger/releases): release notes and changes between versions.
- [Kubernetes – Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rolling updates, rollout status, and Deployment rollback.
- [Kubernetes – ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/): managing non-sensitive configuration.
- [Kubernetes – Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): managing sensitive data and Secret references.
- [Kubernetes – Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): startup, readiness, and liveness probes in rollouts.
- [OpenTelemetry Collector – Configuration](https://opentelemetry.io/docs/collector/configuration/): receivers, processors, exporters, extensions, and service pipelines.
- [OpenTelemetry Collector – Resiliency](https://opentelemetry.io/docs/collector/resiliency/): queues, retries, buffering, and data durability.
