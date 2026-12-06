# Checking Input Prerequisites and Dependency Readiness

Before introducing an application version into a target environment, the deployment team must confirm that the artifact, configuration, access permissions, resources, and dependent services all meet operational conditions. A deploy command may succeed technically while the application still fails to start, cannot connect to the database, or cannot serve requests. Therefore, **pre-deployment checks** serve as a critical control gate in the release workflow.

In DEVOPS_DEPLOYMENT_FUNDAMENTALS, input checks help detect errors while the blast radius is still small, avoid starting a rollout when the environment is not ready, and provide evidence for deciding whether to proceed, delay, or cancel the deployment. Checks must reflect the characteristics of the application: a batch-processing worker has different dependencies from a transactional API, and a change that only updates static content carries different risks from a database migration.

## 1. Goals of pre-deployment checks

A deployment must satisfy three general conditions:

- **Correct and trustworthy inputs:** the artifact is the right version, has verifiable provenance, and passed required build and test steps.
- **Environment capable of receiving the change:** resources, permissions, networking, configuration, and dependent services meet minimum requirements.
- **Controllable change:** compatibility, impact, deployment timing, monitoring, and recovery plans have been evaluated.

Preflight does not prove that the new version is completely free of bugs. It eliminates known causes that could make the deployment fail right at the start, while confirming the conditions needed for the rollout to be observed and stopped safely.

A good workflow distinguishes **mandatory conditions** from **warning conditions**. If the artifact does not exist or the pipeline lacks deployment permissions, it must stop. If a non-essential analytics service is slow while the application has a well-designed degraded mode, it may proceed according to approved policy. Do not turn every warning into a blocker, nor skip an essential condition just because the pipeline needs to run fast.

## 2. Checking the artifact and release provenance

An artifact is the unit of software to be deployed, such as a container image, binary, package, or application bundle. Before deploying, confirm:

- The artifact exists in an authorized registry or repository.
- The version identifier or digest matches the selected release.
- The artifact was produced from the expected commit and pipeline run.
- The build and required tests completed successfully.
- Signatures, provenance, and software composition analysis results comply with organizational policy.
- The artifact can be downloaded by the target environment and its format is compatible with the runtime, CPU architecture, and execution platform.

For container images, deploy using a verified digest when content immutability must be guaranteed. Tags such as `stable` or `latest` can be moved and therefore are insufficient to prove the exact content that will run. If the process promotes an artifact from staging to production, reuse the same tested artifact rather than rebuilding a new one.

If an artifact has been revoked, flagged with a critical vulnerability, or is no longer approved, preflight must reject the deployment. This check must inspect the artifact's status at deployment time, since earlier scan results may become stale when a new vulnerability is disclosed.

## 3. Checking configuration and secrets

An artifact is often reused across multiple environments, whereas configuration varies by deployment target. Before rollout, verify that the configuration selected matches the target environment and includes all required fields.

Configuration groups that commonly require checking:

**Dependent service addresses:** hostnames, ports, database endpoints, queues, caches, internal APIs, and external services. Verify values point to the right environment so staging does not accidentally call production or vice versa.

**Runtime parameters:** listening port, CPU/memory limits, worker count, timeouts, retries, connection pools, storage paths, and feature flags. Values must lie within valid ranges and align with environment quotas.

**Secrets and certificates:** tokens, passwords, certificates, private keys, and authentication credentials. Confirm secrets exist, are still valid, have the right scope, and the workload has permission to retrieve them. Never print secret values into preflight logs.

**Network and security configuration:** ingress/egress, policies, TLS, CORS, firewall rules, service accounts, and access permissions. Syntactically valid configuration can still fail if permissions or network paths do not allow the application to operate.

Validate configuration against a schema or validation rules before applying it. For critical configurations, record the revision or checksum to know exactly which version was used in the deployment. Secrets should be referenced via a secret manager and injected at runtime; do not embed secrets inside the artifact.

## 4. Verifying the target environment and deployment permissions

Deploying to the wrong environment is an error that can cause major damage even when the artifact is completely valid. Before modifying resources, the pipeline must verify the deployment target using checkable identifiers such as account/subscription/project ID, cluster ID, namespace, region, and environment label.

Do not rely solely on display names such as `prod` or `staging`, because names can collide or be misconfigured. The pipeline should compare the actual target with the target declared in the release request and reject if they do not match.

At the same time, check the execution identity:

- Credentials or workload identity are valid and issued for the correct environment.
- The role has sufficient permissions for the deployment operation without over-privileged access.
- Permissions to read artifacts, configurations, and secrets are granted appropriately to the job.
- Production approvals or change window steps are complete if required by policy.
- Audit logs can record the requester, approver, pipeline run, and modified resources.

Use short-lived credentials instead of long-lived keys. If a token expires mid-rollout, the pipeline must handle the error cleanly and avoid leaving the deployment in a half-finished state without recovery information.

## 5. Checking environment capacity and health

The target environment must have sufficient capacity to accept the new version. A deployment may temporarily require more resources than usual because old and new versions run concurrently during a rolling or blue-green rollout.

Conditions commonly needing verification:

- CPU, memory, disk space, inodes, and quotas are sufficient for the rollout and expected load.
- Nodes or workers are healthy; the scheduler can place workloads onto resources meeting requirements.
- Registry, storage, network, DNS, and platform control plane services are reachable.
- No other rollout is modifying the same resources or causing conflicts.
- Platform and existing workload health are acceptable to begin a change.
- Sufficient capacity exists to maintain minimum service levels while replacing instances.

For example, a deployment needs three new replicas and policy allows at most one unavailable. If the current cluster is already short on nodes or near memory limits, starting a rollout can push available replicas below the limit. In that case, restore capacity or adjust the plan before deploying.

Do not check only instantaneous capacity. Account for peak load, temporary parallel-run resources, log volume, image caches, volumes, and database connection limits. Measurements should be based on observable metrics and defined safety margins.

## 6. Checking dependency readiness

Applications rarely operate in isolation. They may depend on databases, caches, message brokers, object storage, DNS, identity providers, payment services, internal APIs, or external systems. Before deployment, classify dependencies by criticality.

**Hard dependency:** if unreachable, the application cannot start or cannot perform its core function. For example, a transactional API needs a database connection to read and write orders.

**Soft dependency:** if unavailable, the application can still serve core functionality, though some features are degraded. For example, a product recommendation service can be temporarily unavailable while order placement still works.

**Runtime dependency:** not required at startup, but needed when handling a specific request type or job. For example, a worker only accesses object storage when receiving a file-processing job.

For each dependency, verify:

- Are the endpoint and connection identity correct for the environment?
- Does DNS resolve properly, and do routes and firewalls permit the connection?
- Are TLS certificates valid and is the trust chain intact?
- Do credentials have permission to perform required operations?
- Does service health or readiness meet criteria?
- Are timeouts, retries, and connection pools aligned with dependency limits?
- Are there quotas, rate limits, maintenance windows, or ongoing changes on the dependency side?

A successful TCP check only proves a network-level connection can be opened; it does not prove the database permits queries or the API returns valid data. When needed, preflight should call a health endpoint or run a lightweight, read-only, time-bounded query with no side effects. Never execute real data-write operations merely to test connectivity.

### Determining appropriate readiness criteria

Not every dependency must pass the same criteria before rollout. The primary database may be a hard prerequisite; an asynchronous reporting system may only need to be monitored. For soft dependencies, the application must have a designed and tested degraded mode rather than assuming every error can be ignored.

If a dependency is not ready, the team must decide whether to stop the deployment, wait within a bounded window, or proceed in an approved degraded mode. Avoid unbounded retries, which can add load to a struggling service.

## 7. Data compatibility and schema changes

An application version may require a new schema, indexes, database permissions, or data changes. Before rollout, verify that migrations have been reviewed, can execute within the expected time, and are compatible with versions running during the transition phase.

In rolling deployments, old and new versions often operate concurrently for a period. Therefore, the schema should support both versions during that phase. A common approach is:

1. **Expand:** add new columns, tables, or structures in a way that does not break the old version.
2. **Migrate:** convert or backfill data in controlled batches whose progress can be tracked.
3. **Switch:** deploy the new application and verify reads/writes against the new structure.
4. **Contract:** remove old structures only after no version or consumer still uses them.

Preflight must verify that migrations are approved, execution permissions are present, backup/restore meets targets, and storage and table-locking durations stay within limits. If a migration can cause locking or heavy load, evaluate the impact on current workloads and schedule appropriately.

Application rollback does not automatically undo data changes. If a migration is not backward-compatible, the team needs a separate roll-forward or data recovery plan. This condition must be clarified before starting the change.

## 8. Checking change policy and recoverability

Before rollout, confirm the change is within scope and meets governance conditions:

- The change request or release record clearly specifies the artifact, environment, timing, and accountable owner.
- Required tests, security reviews, and approvals are complete.
- Change windows, maintenance notices, or coordination with dependent teams are confirmed if needed.
- Rollout stop criteria exist based on health, error rate, latency, or business metrics.
- A rollback or roll-forward plan exists along with trigger conditions and decision-makers.
- Previous artifacts and compatible configurations remain available.
- Backups, snapshots, or data recovery mechanisms fit the type of change.
- Operations on-call staff know how to observe, communicate, and act if the rollout fails.

Not every change needs the same approval workflow. Controls should be proportional to risk, blast radius, data sensitivity, and reversibility.

## 9. An automatable preflight workflow

Checks should be organized into clear steps with machine-readable outputs so the pipeline can decide whether to proceed or stop.

```mermaid
flowchart TD
    A[Release request] --> B[Verify artifact and provenance]
    B --> C[Validate config and secrets references]
    C --> D[Verify target and identity]
    D --> E[Check capacity and platform health]
    E --> F[Check dependencies and data compatibility]
    F --> G[Verify approvals and recovery plan]
    G --> H{All required gates pass?}
    H -- No --> X[Stop and report blockers]
    H -- Yes --> I[Authorize rollout]
```

For example, a preflight report can record gate statuses without exposing secrets:

```yaml
preflight:
  artifact: PASS
  config_validation: PASS
  target_identity: PASS
  capacity: PASS
  database_dependency: PASS
  external_payment_api: WARN
  migration_compatibility: PASS
  approval: PASS
  decision: CONTINUE_WITH_APPROVED_DEGRADED_MODE
```

This is an illustrative structure, not a mandatory schema for any specific tool. In the example, the external payment API is in warning state; proceeding is only permitted if the application has a verified degraded mode and release policy allows it. If the primary database or target verification fails, the decision must be STOP.

Preflight steps should have timeouts, log failure reasons, and avoid repeating operations with side effects. Results should be linked to the release ID, artifact digest, environment ID, and check timestamp for traceability. If environment state changes significantly after preflight, certain gates should be re-checked right before rollout.

## 10. Example: preparing to deploy Orders API

Suppose a team is preparing to deploy `orders-api:3.4.0` to production. This version adds a delivery status field and calls a new routing service. Before rollout, the pipeline verifies the image digest and signature, validates the production configuration, retrieves secrets from the secret manager, and confirms the deployment role only has permissions on the production cluster.

Next, the pipeline checks that the cluster has enough capacity for a rolling update, the database is healthy, and the expand migration has completed. The routing service is checked via its health endpoint; if it is not yet ready, the team checks whether order placement can run without route suggestions. At the same time, the team confirms that version `3.3.x` remains compatible with the new schema during the rollout window.

If all mandatory conditions pass, the pipeline logs the preflight result and begins rolling out in small batches. If the database is unreachable or the migration is incomplete, the pipeline halts before modifying any instances. If only the optional routing service has a warning, the pipeline proceeds only when degraded mode has been tested and the owner approves under policy.

After rollout, health checks and business metrics continue verifying the new version. Preflight is therefore the pre-deployment gate, while post-deployment checks confirm the application actually works in the target environment.

## 11. Checklist before authorizing rollout

Owners can use the following checklist to verify critical condition groups:

- Artifact has the right version/digest, provenance, and valid test results.
- Configuration is validated and points to the right endpoints and environment.
- Secrets exist, are valid, and the workload has access without exposing values.
- Account/project, cluster, namespace, and region have been verified.
- Pipeline identity has least-privilege permissions and required approvals are complete.
- Capacity, quotas, node health, and current rollout state allow accepting the change.
- Networking, DNS, TLS, and hard dependencies are ready.
- Soft dependencies have a clear degraded mode if proceeding on warning is permitted.
- Migrations, backups, and data compatibility meet rollout phase requirements.
- Stop criteria, monitoring signals, accountable owners, and recovery plans are in place.

Checking input prerequisites and dependencies ensures the deployment workflow begins from a controllable state. When gates are defined by criticality, bounded in automation, and backed by recorded evidence, teams reduce failures caused by misconfiguration or environment issues and make clear decisions when a prerequisite is not yet ready.
