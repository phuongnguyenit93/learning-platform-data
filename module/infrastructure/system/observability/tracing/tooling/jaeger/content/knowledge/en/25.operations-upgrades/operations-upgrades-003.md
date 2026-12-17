# Backing Up Configuration, Dependencies, and Stored Data

A Jaeger v2 deployment can be fully restored only when runtime configuration, software versions, dependencies, and trace data are all preserved. Backing up Elasticsearch/OpenSearch indices alone is insufficient if YAML configs, TLS certificates, Kafka connection details, index templates, or the Jaeger version that created the data are missing. Conversely, preserving every Kubernetes manifest will not recover traces if storage snapshots are lost.

Jaeger v2 collector, query, and ingester processes are largely stateless; durable state resides in datastores. Therefore, a backup strategy must focus on storage and the configuration needed to recreate the processes accurately. This lesson covers asset inventory, defining RPO/RTO, backing up each asset group, and verifying recoverability through a repeatable process.

## 1. Define the Backup Scope

Before choosing tools, map every component that forms the system:

~~~text
Git / artifact registry / secret manager
       |            |             |
       |            |             +--> credentials, certificates, keys
       |            +----------------> Jaeger image / custom distribution
       +-----------------------------> YAML, Helm values, manifests, runbooks
                                      |
                                      v
Applications --> OTLP --> Collector --> Kafka (optional)
                                |              |
                                |              v
                                |           Ingester
                                |              |
                                +--------------+
                                               |
                                               v
                                  Elasticsearch / OpenSearch
                                               |
                                               v
                                         Query / UI

Optional dependencies:
Prometheus-compatible metrics storage, archive storage,
dependency aggregation job, DNS, ingress, IAM and TLS infrastructure
~~~

Divide assets into four groups:

| Group | Contents | Recovery Purpose |
| --- | --- | --- |
| Configuration and software | Jaeger YAML, UI config, Helm values, manifests, image digest, custom builds | Recreate processes with exact behavior |
| Dependencies | Secrets, certificates, CAs, IAM, DNS, Kafka, object storage, metrics backend | Allow components to connect and authenticate |
| Stored data | Trace indices, templates, aliases, lifecycle policies, snapshots, archive | Restore traces and metadata |
| Operational evidence | Backup manifest, snapshot ID, commit SHA, version matrix, restore runbook | Know exactly what to restore and how to verify |

Do not treat Pods or container filesystems as Jaeger backups. When a Pod is deleted, durable data must still reside in the storage backend or an independent backup repository.

## 2. Set RPO and RTO Before Choosing a Backup Schedule

Two recovery objectives drive backup frequency and complexity:

- **RPO (Recovery Point Objective):** the maximum acceptable data loss window, measured from the incident timestamp back to the latest recoverable data point.
- **RTO (Recovery Time Objective):** the maximum acceptable duration to restore service operations.

For example, if RPO is 1 hour, trace snapshots must run frequently enough to bound data loss within that window, or another mechanism must preserve data generated between snapshots. If RTO is 2 hours, you must know whether provisioning the storage cluster, restoring snapshots, mounting secrets, starting Jaeger, and verifying traces fit inside that budget.

RPO/RTO should be defined separately for each group:

| Asset | Questions to Answer |
| --- | --- |
| Jaeger configuration | Which Git commit can restore it? Do config changes need a separate backup after each deploy? |
| Secrets and certificates | Can access to the secret manager/KMS be restored after a regional outage? |
| Trace storage | How many minutes/hours of recent traces can maximally be lost? |
| Kafka buffer | Must records still within retention be replayed after storage recovers? |
| Metrics/SPM | Must historical RED metrics be preserved for post-recovery comparison? |
| Archive | Does long-term trace archive have its own RPO/RTO or share primary storage's? |

Daily snapshots do not meet a 1-hour RPO without a buffer tier or another backup mechanism. Likewise, having valid snapshots without ever testing a restore provides no real evidence of RTO.

## 3. Store Configuration in Reproducible Form

Jaeger v2 uses OpenTelemetry Collector-style YAML and requires passing the config file explicitly via `--config`. The configuration declares receivers, processors, exporters, connectors, extensions, and service pipelines. Inside containers, the file must be mounted into the container filesystem at the exact path passed to the process.

A reference Git layout:

~~~text
observability/jaeger/
  versions/
    release-lock.yaml
  config/
    collector.yaml
    query.yaml
    ingester.yaml
    ui-config.json
  deploy/
    helm-values.yaml
    kubernetes/
  storage/
    index-templates/
    lifecycle-policies/
  dependencies/
    kafka-topics.yaml
    dashboards/
  runbooks/
    backup.md
    restore.md
~~~

This is an organizational repository layout, not mandatory Jaeger filenames. Retain the files actually deployed, along with change history and approvers.

Example collector config using environment variables for endpoints:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "${env:JAEGER_LISTEN_HOST:-0.0.0.0}:4317"
      http:
        endpoint: "${env:JAEGER_LISTEN_HOST:-0.0.0.0}:4318"

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
~~~

Default values in `${env:NAME:-default}` let the configuration run across environments without modifying YAML content. Environment-specific values such as storage endpoints, broker addresses, or listen addresses should be supplied via environment variables or a controlled configuration mechanism.

Jaeger v2 does not automatically read legacy environment variables the way Jaeger v1 did. Environment variables can be referenced inside YAML, and certain `OTEL_*` variables controlling the OpenTelemetry Go SDK are read automatically. Do not rely on old `JAEGER_*` variables unless explicitly referenced in the v2 file.

## 4. Record Exact Versions and Artifacts

A configuration backup must accompany the software versions that ran with it. Record:

- Jaeger release, image tag, and image digest.
- Role of each deployment: collector, query, ingester, or all-in-one.
- Helm chart or Operator version and CRD version if applicable.
- Storage engine and plugin versions.
- Kafka broker/client versions and schema registry if used.
- Custom Jaeger distribution version along with the list of built components.
- Git commit SHAs of configs, manifests, and UI config.

Example internal lock file:

~~~yaml
jaeger:
  version: 2.23.0
  image: jaegertracing/jaeger:2.23.0
  image_digest: sha256:REPLACE_WITH_VERIFIED_DIGEST
  config_commit: 7d4e2c1

deployment:
  method: kubernetes
  helm_chart_version: REPLACE_WITH_CHART_VERSION
  operator_version: REPLACE_WITH_OPERATOR_VERSION

dependencies:
  storage_engine: opensearch
  storage_version: REPLACE_WITH_TESTED_VERSION
  kafka_version: REPLACE_WITH_TESTED_VERSION
~~~

The `REPLACE_WITH_...` values are placeholders for environment-verified versions, not defaults. Do not use the `latest` tag in production because the same manifest may pull a different binary on future deployments.

If building Jaeger with custom components using OpenTelemetry Collector Builder, store the builder manifest, dependency versions, source commit, and built artifacts. Storing only a Docker image tag without preserving how the image was built makes reproduction hard to verify.

## 5. Back Up Secrets, Certificates, and Access Rights

Jaeger may require credentials to connect to storage, Kafka, object storage, metrics backends, OTLP clients, and authentication services. These details typically do not belong in public YAML.

Checklist to review:

- Username/password or API keys for Elasticsearch/OpenSearch.
- Kafka SASL credentials, truststores, and client certificates.
- TLS certificates, private keys, CA bundles, and expiration dates.
- Credentials for the snapshot repository/object storage.
- Secrets used by ingress, reverse proxy, or service mesh.
- IAM roles, service accounts, and policies required to read/write the repository.
- Encryption keys or KMS access permissions if backups are encrypted.

Do not commit plaintext secrets to Git, Helm values, or ConfigMaps. Store references to the secret manager, secret names, secret versions, and re-provisioning procedures. Secret backups must be encrypted, access-restricted, and have recovery keys stored separately.

Example reference configuration:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        elasticsearch:
          server_urls:
            - "${env:ES_URL}"
          username: "${env:ES_USERNAME}"
          password: "${env:ES_PASSWORD}"
~~~

During recovery, the system must re-inject `ES_URL`, `ES_USERNAME`, and `ES_PASSWORD` into the process from the secret manager or Kubernetes Secrets. YAML files in Git do not carry secret values themselves.

Certificates must be backed up alongside the CA chain and hostname/SAN details. Having a certificate file without its private key, CA, or KMS access is insufficient to start TLS connections.

## 6. Back Up Kubernetes and Deployment Configurations

If Jaeger runs on Kubernetes, preserve the objects needed to recreate workloads:

- Deployments/StatefulSets, Services, ServiceAccounts, and RBAC.
- ConfigMaps containing YAML, UI config, and non-sensitive auxiliary configs.
- Secrets or ExternalSecret/SecretStore references, without exporting plaintext secrets into repos.
- Ingress/Gateway, NetworkPolicies, and PodDisruptionBudgets.
- PersistentVolumeClaims only if workloads actually use volumes requiring recovery.
- Helm values, chart version, Operator version, and Jaeger custom resources.
- Resource requests/limits, affinity, topology spread, and termination grace periods.

A ConfigMap is not a backup of storage data. A PersistentVolume snapshot does not automatically replace native Elasticsearch/OpenSearch snapshots either. Identify what data each volume holds before selecting a backup method.

Manifests rendered from Helm or an Operator should be stored as artifacts tied to the release/commit to investigate differences between input values and live applied configurations. If using GitOps, record the commit SHA and last sync state.

## 7. Back Up Elasticsearch or OpenSearch

For Elasticsearch/OpenSearch backends, use the engine's official snapshot/restore mechanism and a snapshot repository located outside the cluster's failure domain. Do not copy a running data node's directory directly as a backup; filesystem copies do not guarantee shard and metadata consistency.

A snapshot must include the trace indices and auxiliary Jaeger data used by the deployment, such as service/operation, dependency, sampling, or index metadata. Index names vary by version, backend, and prefix configuration; retrieve the actual list from the live cluster rather than assuming a fixed pattern.

Example creating a snapshot on a dedicated Jaeger cluster:

~~~http
PUT /_snapshot/jaeger-repository/jaeger-full-2026-12-09?wait_for_completion=true
{
  "include_global_state": true,
  "metadata": {
    "purpose": "jaeger-disaster-recovery",
    "jaeger_version": "2.23.0",
    "config_commit": "7d4e2c1"
  }
}
~~~

This example uses the Elasticsearch/OpenSearch-compatible snapshot API and assumes the repository is registered and verified. On shared clusters, specify exact indices and required metadata rather than backing up unrelated data.

After creating a snapshot, verify status and shard failures:

~~~http
GET /_snapshot/jaeger-repository/jaeger-full-2026-12-09/_status
~~~

Consider a backup successful only when the snapshot reports success and missed shards do not exceed accepted policy. Record the snapshot name, repository, start/end timestamps, cluster version, index list, and check results in the backup manifest.

Default Elasticsearch snapshots can include cluster state and metadata such as index templates, ingest pipelines, and lifecycle policies; node config files, security config files, and repository registrations must be managed separately per Elastic documentation. In OpenSearch, global state and plugin system indices have specific rules; for example, ISM policies live in system indices and require proper restore ordering. Read the exact engine/version docs before setting `include_global_state`.

## 8. Back Up Kafka When Used as a Buffer

If Jaeger uses Kafka between Collector and Ingester, preserve both topic data and configuration so consumers can resume processing:

- Topic names and partition counts.
- Replication factor, min ISR, and retention settings.
- ACLs, SASL/TLS, and broker endpoints.
- Record format/encoding and schema registry if used.
- Consumer group IDs and committed offset management.
- Retention budget and maximum acceptable lag.
- Mirroring/replication procedures or copying topics to another failure domain if RPO requires it.

Kafka replication increases broker fault tolerance but is not an independent backup. Accidental topic deletion, retention expiration, or logical data corruption affects all replicas. Recovering from a cluster-wide failure requires a backup/replication strategy to a different failure domain.

Kafka `__consumer_offsets` stores committed offsets for consumer groups. When recovering brokers or moving to a different cluster, do not assume offsets and topic data align as expected. Decide explicitly:

- Resume from restored committed offsets, if they match topic data.
- Or reset the consumer group to an intentional offset to replay a record window.

Resetting too far forward skips traces; resetting backward creates duplicates. If storage writes are idempotent, replay may be safer, though duplicates and retention still require monitoring.

## 9. Back Up Dependencies Outside Trace Storage

A Jaeger deployment may depend on services that do not store primary traces:

| Dependency | What to Preserve |
| --- | --- |
| Prometheus-compatible metrics backend for SPM | Endpoint, auth, retention, and metrics snapshots/backups if history is needed |
| Archive storage | Bucket/container, object metadata, lifecycle, encryption keys, and IAM |
| Dependency aggregation job | Image/version, Spark job config, schedule, input/output storage, and credentials |
| DNS/Ingress/Load balancer | Hostnames, routes, certificates, health checks, and external base paths |
| Secret manager/KMS | Secret references, key IDs, policies, recovery roles, and unlock procedures |
| Object storage snapshot repository | Bucket, prefix, versioning, lifecycle, encryption, and access policies |
| Custom component registry | Image digests, builder config, plugin versions, and provenance |

Service Performance Monitoring requires a compatible metrics backend; restoring trace storage while forgetting the metrics backend can leave the Monitor tab without history. The service dependency graph may also rely on external jobs to aggregate data and write dependency links. Back up configs, schedules, and outputs of those components if they are within recovery requirements.

## 10. Synchronize Backup Checkpoints Across Components

Storage snapshots, Kafka, and configuration backups do not necessarily occur at the exact same instant. With continuous ingestion, a storage snapshot may capture data up to a different point than records still residing in Kafka.

A consistent backup procedure should:

1. Record Jaeger version, config commit, and start time.
2. Record Kafka consumer lag and committed offsets.
3. If strict consistency is needed, pause or throttle ingest using a tested procedure.
4. Wait for exporter queues and ingesters to flush data intended for the snapshot, or note the backlog that will be replayed.
5. Take the storage snapshot and verify success status.
6. Record Kafka topic/offset/retention details and snapshot metadata.
7. Save the backup manifest along with artifact checksums or IDs.
8. Resume ingest and verify normal pipeline operation.

Stopping ingest is not required for every snapshot. Elasticsearch/OpenSearch snapshots are designed to capture live data; however, snapshots are not atomic distributed transactions across storage, Kafka, and config. For tight RPOs, document exact checkpoints and replay plans.

## 11. Backup Manifest to Link Artifacts

Each backup should have a manifest recording what was saved:

~~~yaml
backup:
  id: jaeger-prod-2026-12-09T020000Z
  created_at: "2026-12-09T02:00:00Z"
  environment: production

jaeger:
  version: 2.23.0
  image_digest: sha256:REPLACE_WITH_VERIFIED_DIGEST
  config_commit: 7d4e2c1
  roles:
    - collector
    - query
    - ingester

storage:
  engine: opensearch
  version: REPLACE_WITH_TESTED_VERSION
  repository: jaeger-repository
  snapshot: jaeger-full-2026-12-09
  status: SUCCESS

kafka:
  enabled: true
  topics:
    - name: jaeger-spans
      partitions: 12
      replication_factor: 3
  consumer_group: jaeger-ingesters
  offsets_recorded_at: "2026-12-09T02:00:00Z"

dependencies:
  secret_bundle_reference: vault://recovery/jaeger/prod/2026-12-09
  kubernetes_manifest_commit: 7d4e2c1
  ui_config_commit: 7d4e2c1
~~~

The manifest contains references and recovery metadata only, never passwords, tokens, or private keys. Every field must be populated with real values; placeholders are not proof of a completed backup.

## 12. Verify Backups and Retain Copies

A technically successful backup job does not prove recoverability. Verify:

- The snapshot repository remains reachable from an independent failure domain.
- Snapshot status is `SUCCESS`, with zero shard failures or explicitly approved exceptions.
- Object storage has appropriate versioning/retention and encryption.
- The backup manifest matches snapshot name, version, commit, and timestamp.
- Secret bundles can be decrypted by a controlled recovery role.
- Image digests still exist in the registry or artifact mirror.
- Helm charts, CRDs, plugins, and custom binaries remain downloadable.
- At least one backup copy is protected against deletion by routine operational accounts.

Apply retention rules aligned with RPO, RTO, and data policies. For instance, retain hourly snapshots briefly, daily snapshots for several weeks, and long-term copies per audit requirements. Specific schedules must reflect capacity, cost, and recovery time.

## 13. Storage Restore Procedure

When trace storage must be recovered:

1. Select a snapshot whose timestamp meets RPO and verify the repository.
2. Provision an Elasticsearch/OpenSearch cluster at a compatible version per the engine's restore matrix.
3. Register the snapshot repository using required credentials and permissions.
4. Restore metadata, templates, aliases, and policies following a tested strategy.
5. Restore trace indices and auxiliary Jaeger data.
6. Monitor shard recovery and cluster health.
7. Verify indices, mappings, aliases, and lifecycle policies post-restore.
8. Re-enable data writes only after confirming the cluster accepts bulk requests.

Do not restore a snapshot into a live production cluster with conflicting index names without checking collisions. Depending on the engine, close, rename, or delete existing indices before restoring. Do not blindly restore global state, as snapshot metadata can overwrite target cluster settings.

With OpenSearch, if restoring ISM, consult the exact version's documentation on restore ordering between managed indices and the `.opendistro-ism-config` system index. With Elasticsearch, verify index templates, ILM policies, aliases, and feature states per version documentation.

## 14. Jaeger and Dependency Restore Procedure

Once storage is ready:

1. Check out the exact Git commits for Jaeger configs and Kubernetes manifests listed in the backup manifest.
2. Pull the exact Jaeger image digest and chart/operator versions.
3. Restore Secret references, credentials, certificates, CAs, and IAM permissions.
4. Restore Kafka topics and ACLs if using buffering; verify retention and partitions.
5. Decide which offsets consumer groups resume from or replay from.
6. Restore metrics backend and archive access if they fall within RTO scope.
7. Deploy Query, Collector, and Ingester using version-locked configs.
8. Verify health endpoints, metrics endpoints, OTLP receivers, and storage connectivity.
9. Send test traces, fetch traces by ID, and search by service/operation.
10. Check consumer lag, exporter queues, storage errors, and data freshness.

If an upgrade must happen simultaneously during disaster recovery, read release notes and schema migration instructions first. Jaeger components are stateless, but storage schemas may require conversion steps. Do not assume a new binary can run against an old snapshot or downgrade to an old binary after schema changes.

## 15. Post-Restore Integrity Checks

A restore passes only when both data and behavior are verified:

- Index counts and shard states match the backup scope.
- A sample set of Trace IDs from before the backup can be retrieved.
- Traces contain complete spans, parent-child relationships, and valid timestamps.
- Service/operation lists appear as expected.
- Searches by time range and attributes work.
- Query reads from the newly recovered backend.
- Kafka consumers do not skip unprocessed records; lag drains as planned.
- New OTLP ingest writes traces to storage.
- Metrics/SPM, dependency graph, and archive work if in scope.
- Logs show no auth, TLS, mapping, or schema errors.

Store a set of verification Trace IDs in the backup manifest or recovery test suite, while avoiding putting Trace IDs containing sensitive details into unprotected documentation.

## 16. Periodic Restore Testing

Run restore drills in an isolated environment instead of merely checking backup job statuses:

1. Pick a recent snapshot.
2. Provision a temporary storage cluster at a compatible version.
3. Restore indices and metadata.
4. Deploy Jaeger from the recorded image digest and config commit.
5. Supply secrets via the recovery role.
6. If Kafka is used, provision or connect a test cluster and test offsets/replay plans.
7. Query selected Trace IDs and search by service.
8. Send new traces via OTLP.
9. Measure elapsed time from start until queries succeed.
10. Document missing data, manual steps, and actual duration.

Compare measured duration against RTO, and recovered data point against RPO. If targets are missed, fix snapshot schedules, network bandwidth, automation, permissions, or runbooks and test again.

## 17. Common Backup/Restore Failures

| Symptom | Cause | Remediation |
| --- | --- | --- |
| Jaeger starts but cannot connect to storage | Missing secret, CA, or endpoint | Restore secret references, certificate chain, and network policies |
| Query returns empty after restore | Missing trace indices or Query pointing to wrong backend | Check index list, aliases, and `jaeger_query.storage.traces` |
| Service/operation search incomplete | Missing auxiliary indices or metadata/templates | Restore all Jaeger indices and templates |
| Snapshot shows partial status | One or more shards were not backed up | Identify failed shards and take a complete snapshot |
| Restore rejected due to version | Snapshot/index incompatible with target version | Use a compatible version or supported migration path |
| Kafka consumer skips records | Offsets restored too far ahead | Stop consumers and perform a controlled offset replay |
| Kafka creates duplicates after restore | Offsets reset backward | Accept intentional replay, use idempotent storage, and monitor |
| SPM has no history | Metrics backend was not backed up/restored | Restore metrics storage or accept history loss per RPO |
| Archive unreadable | Missing bucket, key, IAM, or object metadata | Restore archive dependencies and access rights |
| UI differs from pre-incident | Missing UI config or wrong commit used | Check out the exact UI config commit |
| Custom build fails to run | Missing builder manifest or component versions | Rebuild from version-locked source/artifacts |
| Missed RTO | Restore lacks automation or storage is too large | Rehearse, parallelize appropriately, and optimize transfer paths |

## 18. Lab Exercise

Build a Jaeger v2 lab environment with an OTLP Collector, Query, Kafka (if needed), and Elasticsearch/OpenSearch. Goal: recover a deployment from saved artifacts:

1. Place YAML, UI config, Helm values, and manifests into Git.
2. Record Jaeger image digest, storage version, chart/operator version, and commit SHA in a release lock.
3. Create secrets in a secret manager and store only references in config.
4. Register a snapshot repository outside the storage cluster.
5. Send a set of test traces and record several Trace IDs for verification.
6. Create a snapshot, check status, and write a backup manifest.
7. If using Kafka, record topic configuration, ACLs, retention, group IDs, and offsets.
8. Provision a new storage cluster at a compatible version.
9. Restore the snapshot and deploy Jaeger from the exact locked image/config.
10. Re-provision secrets/certificates and restore Kafka dependencies.
11. Query sample Trace IDs, search by service/operation, and send new traces via OTLP.
12. Measure actual RPO/RTO, document manual steps, and update the runbook.

Learners succeed when they can enumerate every asset needing backup, create a verifiable snapshot, restore configs alongside dependencies, re-query sample traces, and explain why replication or Git configs alone do not replace a complete backup/restore plan.

## 19. Operations Checklist

- [ ] RPO and RTO defined for traces, Kafka, metrics, and archive.
- [ ] YAML, UI config, Helm values, and manifests managed in Git.
- [ ] Jaeger image digest, storage version, and chart/operator versions locked.
- [ ] Custom distributions include builder manifest and dependency versions.
- [ ] Secrets, certificates, CAs, and KMS recovery backed up encrypted.
- [ ] Storage snapshot repository sits outside the cluster's failure domain.
- [ ] Snapshots include trace indices and required Jaeger metadata.
- [ ] Snapshot status and shard failures checked.
- [ ] Kafka topic settings, ACLs, retention, and consumer offsets recorded.
- [ ] Metrics/SPM, archive, and dependency aggregation included in scope if needed.
- [ ] Backup manifest links snapshot, commit, image digest, and secret references.
- [ ] Restore runbook and sample Trace IDs available for verification.
- [ ] Restore drills executed periodically and actual RPO/RTO measured.

## 20. References

- [Jaeger v2.23 – Deployment](https://www.jaegertracing.io/docs/2.23/deployment/): component roles, deployment configs, and upgrade principles.
- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): YAML config, environment references, `--config`, `--set`, and storage extensions.
- [Jaeger v2.23 – Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/): storage backends and related configuration.
- [Jaeger v2.23 – Kafka](https://www.jaegertracing.io/docs/2.23/storage/kafka/): Kafka buffer, collector/ingester, and consumer configuration.
- [Elasticsearch – Snapshot and Restore](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore): snapshot repositories, snapshot contents, and restore compatibility.
- [OpenSearch – Snapshot and Restore](https://docs.opensearch.org/latest/opensearch/snapshot-restore/): creating, checking, and restoring snapshots and global state.
- [OpenSearch – Restoring ISM from a Snapshot](https://docs.opensearch.org/latest/im-plugin/ism/restore/): restore ordering for managed indices and the ISM system index.
- [Kubernetes – ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/): managing non-sensitive workload configuration.
- [Kubernetes – Secrets](https://kubernetes.io/docs/concepts/configuration/secret/): managing sensitive information and Secret access permissions.
