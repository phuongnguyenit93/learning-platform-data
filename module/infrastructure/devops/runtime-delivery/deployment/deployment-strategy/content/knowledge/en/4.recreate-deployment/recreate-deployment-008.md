# Building a Recovery Plan When the New Version Fails to Start

> **Chapter:** Recreate Deployment  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`  
> **Scope:** building a recovery plan when the new version fails to start or fails to reach readiness; restoring images, configurations, and dependencies, verifying data, restoring traffic, and monitoring the service on Kubernetes or cloud platforms.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain why Recreate can disrupt the service when the new version fails to start.
2. Classify `Pending`, `ImagePullBackOff`, `CreateContainerConfigError`, `CrashLoopBackOff`, and readiness failures.
3. Prepare the last known-good version, configurations, secrets, schemas, and recovery commands.
4. Execute a runbook on Kubernetes while preserving evidence for investigation.
5. Determine when to roll back the application versus when to forward-fix or restore data.
6. Verify traffic, endpoints, business logic, and background workers after the service resumes.

## 2. Recreate Characteristics and Why Recovery Must Be Prepared

With the **Recreate** strategy, when updating a Deployment, Kubernetes stops Pods of the old version before creating Pods for the new version. During the transition, the Service may have no ready endpoints to serve requests. This strategy suits workloads that tolerate a maintenance window or cannot run two versions concurrently, at the trade-off of potential downtime.

Typical scenario:

1. `checkout-api:v1` is serving transactions.
2. The operations team updates the Deployment to `checkout-api:v2`.
3. v1 Pods are terminated per the Recreate strategy.
4. v2 Pods are created but fail to start due to a missing secret or an unpullable image.
5. The Service has no Ready endpoints; user requests fail or time out.
6. The operations team must restore the known-good version or fix the configuration error so the service runs again.

Without the old image, matching configuration, and a data-compatibility plan, the outage can last much longer than the planned deployment duration.

**Key principle:** Recreate does not immediately delete ReplicaSet history by default. If the Deployment retains revisions and old artifacts still exist, the Pod template can be reverted to a previous revision so Kubernetes recreates old-version Pods. However, application rollback does not automatically restore separately modified ConfigMaps/Secrets, database schemas, written data, or external side effects.

### Recreate and Recovery Time

User-impacted duration can consist of:

```text
Actual downtime
  = old version stop time
  + scheduling / image pull time
  + startup and warm-up time
  + remediation time if the new version fails
  + verification and traffic reopening time
```

Two metrics to distinguish:

- **RTO (Recovery Time Objective):** maximum target time to restore the service.
- **RPO (Recovery Point Objective):** maximum acceptable data loss, typically expressed as a data time window.

Application RTO might be met via a fast image rollback, yet RPO can still be violated if the new version wrote bad data or a migration lost data. Plan for both.

## 3. Preparing Before Starting Recreate

The best recovery starts before stopping the old version. Every deployment should include an information package sufficient for the on-call engineer to recover without hunting during an incident.

### 3.1. Save the Known-Good Version

Record:

- Immutable image digest of the healthy running version, e.g., `registry.example.com/checkout-api@sha256:...`.
- Deployment revision and approved manifest.
- ConfigMap version, Secret references, and related environment variables.
- Runtime version, sidecars, init containers, and service account.
- Startup, readiness, liveness parameters, resource requests/limits, and termination grace period.
- Chart version or Git commit if deployed via Helm/GitOps.
- Commands or workflow to revert to the known-good state.

Do not record only mutable tags like `latest` or tags that can be overwritten. If a tag is reused, a rollback command may pull a different image than the one previously running. Image digests pinpoint the exact artifact.

### 3.2. Confirm Deployment History Is Retained

A Kubernetes Deployment has `revisionHistoryLimit` to limit how many old ReplicaSets are kept. If set to 0, no ReplicaSet history remains for revision-based rollback after a rollout finishes.

Example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 3
  revisionHistoryLimit: 5
  progressDeadlineSeconds: 300
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      terminationGracePeriodSeconds: 45
      containers:
        - name: api
          image: registry.example.com/checkout-api@sha256:REPLACE_WITH_DIGEST
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /startup
              port: 8080
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /live
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
```

This is an illustrative manifest. Replace the digest and endpoints with real values. `progressDeadlineSeconds` enables the controller to report a stalled rollout within the specified timeframe; the `ProgressDeadlineExceeded` condition **does not automatically roll back the Deployment**. Alerting systems or runbooks must respond to that state.

### 3.3. Prepare Versioned Configurations and Secrets

Deployment revisions mainly track changes in the Pod template. If a ConfigMap or Secret is edited separately without changing the Pod template, rolling back the Deployment will not necessarily bring back the old configuration content.

Recommended practices:

- Manage configurations with versions or immutable objects where appropriate.
- Attach a ConfigMap checksum to the Pod template so configuration changes create a new revision.
- Use a versioned secret manager and know how to select the previous version.
- Document which new environment variables/secrets are mandatory for v2.
- Check service account, RBAC, IAM, and secret access permissions.

Never place secret values into runbooks, logs, or command history. Runbooks should record only secret names and how to verify existence/permissions.

### 3.4. Assess Migrations and Data Compatibility

Before Recreate, determine whether v2 modifies databases, caches, queues, or file formats. Answer:

- Can v1 read the schema after migration?
- Does v2 write data that v1 cannot understand?
- Are there new messages in queues that old workers cannot process?
- Are there destructive or irreversible migrations?
- Have backups and restore procedures been tested?

Prefer Expand–Migrate–Contract: expand the schema first, deploy compatible code, migrate data, and remove old structures only after the rollback window closes. If v2 already made incompatible changes, rolling back code can keep the service failing.

### 3.5. Confirm Resource Provisioning Capability

Verify beforehand:

- Nodes have enough allocatable CPU/memory to run the old Pod group again.
- Namespace and cloud quotas have not hit limits.
- Old image still exists in the registry and nodes can pull it.
- PersistentVolumes, mounts, DNS, network policies, and dependencies remain ready.
- Autoscaler, registry credentials, and image pull secrets work.

Recreate usually does not require keeping two Pod groups simultaneously, yet sufficient capacity is still needed to restart the old version after stopping the new one.

## 4. Identifying Failure States When the New Version Fails to Start

Not every failure is an application bug. Distinguish whether Pods cannot be created, containers cannot start, processes crash, or the app runs but is not Ready.

| State / Symptom | Common Causes | First Place to Check |
|---|---|---|
| `Pending` | Insufficient CPU/memory, quota, node selector, taint/toleration, unbound PVC | Pod events, scheduler events, quotas, and nodes |
| `ErrImagePull` / `ImagePullBackOff` | Wrong image/tag/digest, registry unavailable, missing imagePullSecret | Pod events, registry, and image reference |
| `CreateContainerConfigError` | Missing ConfigMap/Secret, wrong key, invalid volume/config | Pod describe, Pod spec, and referenced resources |
| `CrashLoopBackOff` | App exits repeatedly, startup error, missing env var, migration failure | Container logs, previous logs, exit code |
| `Running` but `0/1 Ready` | Readiness endpoint failing, dependency unready, warm-up too slow | Probe events, app logs, dependency health |
| `OOMKilled` | Memory limit too low, leak, or startup spike | Container status, memory metrics, logs |
| `ProgressDeadlineExceeded` | Deployment made no progress within configured time | Deployment conditions, ReplicaSet, and Pods |

Pod phase `Running` does not mean the application can serve traffic. Services normally include only Ready endpoints in the serving backend pool. Check both Pod conditions and EndpointSlices.

### Initial Inspection Commands

```bash
kubectl get deployment checkout-api
kubectl get replicasets -l app=checkout-api
kubectl get pods -l app=checkout-api -o wide
kubectl describe deployment checkout-api
kubectl get events --sort-by=.lastTimestamp
```

Select a failing new Pod to inspect root causes:

```bash
kubectl describe pod <new-pod-name>
kubectl logs <new-pod-name> -c api
kubectl logs <new-pod-name> -c api --previous
```

`--previous` is useful when a container has restarted and you need logs from the prior run. Collect logs, events, image digest, exit code, and failure timestamps before deleting Pods or altering manifests so evidence is preserved.

## 5. Incident Response Workflow When Recreate Fails

A practical runbook should proceed in sequence to minimize outage duration while preserving diagnostic data.

### Step 1 — Declare Incident and Halt Further Changes

- Confirm the service is disrupted or has not achieved readiness.
- Pause pipelines/automation that keep applying the same version.
- Assign an incident coordinator and a cluster operator.
- Notify stakeholders per internal procedure if downtime affects users.
- Do not run multiple concurrent deploy/rollback commands from multiple sessions.

The goal is to prevent the Deployment state from being repeatedly overwritten during diagnosis.

### Step 2 — Collect Minimum Evidence

Record:

- Namespace, Deployment, ReplicaSet, and new Pods.
- Current revision, image digest, and rollout timestamp.
- Deployment conditions, Pod events, exit codes, and restart counts.
- Application logs, init container logs, and previous-run logs.
- Service, EndpointSlice, and probe states.
- Recent ConfigMap/Secret changes, schema migrations, and dependency changes around deploy time.

Do not delete old ReplicaSets or clean up resources before confirming necessary information has been saved.

### Step 3 — Classify Failure and Decide Rollback vs. In-Place Fix

**Fix in place** if the cause is clear, the change is small, and remediation fits within RTO—for example, adding a missing config key, fixing an `imagePullSecret`, or restoring changed permissions.

**Roll back early** if the bug lies in the image, startup logic, runtime, or a complex unknown issue, and the previous version remains compatible with the current schema and data.

**Do not blindly roll back code** if migrations dropped/altered schemas, v2 emitted new messages v1 cannot parse, or data was irreversibly transformed. In those cases, forward-fix to restore compatibility or execute an RPO-assessed restore/compensation plan.

### Step 4 — Restore the Known-Good Version

If the Deployment has a previous revision and history is retained, inspect history:

```bash
kubectl rollout history deployment/checkout-api
kubectl rollout history deployment/checkout-api --revision=<revision>
```

After confirming the target revision is known-good, roll back:

```bash
kubectl rollout undo deployment/checkout-api --to-revision=<revision>
kubectl rollout status deployment/checkout-api --timeout=5m
```

If using GitOps or Helm as the source of truth, revert the commit or roll back the release through that exact workflow. Direct `kubectl` edits may be overwritten back to the broken state by the reconciler.

Rolling back the Deployment reverts the Pod template to the previous revision and creates new Pods via the Recreate strategy. Old v1 Pods are not "resumed" from memory; Kubernetes initializes fresh Pods from the old template. Therefore, old images, configurations, and dependencies must still be available.

If revision history is gone or exact artifacts must be restored, update the manifest to the saved image digest and known-good config version through the deployment management source. Do not guess tags from release names.

### Step 5 — Restore Accompanying Configurations and Dependencies

Check separately:

- ConfigMap/Secret references and versions.
- Service account, RBAC/IAM, and imagePullSecret.
- DNS, certificates, network policies, and dependent endpoints.
- Database connections, caches, brokers, and queues.
- Init containers, migration jobs, or startup scripts that ran.

If configuration is managed separately, revert configuration to a version compatible with the rolled-back image. Restart Pods if the application reads configuration only at startup; updating a ConfigMap does not automatically reload contents inside running processes.

### Step 6 — Verify Endpoints and Reopen Traffic

Do not treat Running Pods as proof of recovery. Verify:

```bash
kubectl get pods -l app=checkout-api
kubectl get endpointslices -l kubernetes.io/service-name=checkout-api
kubectl rollout status deployment/checkout-api --timeout=5m
```

Then run smoke tests from the real user path or via ingress/gateway:

- Health endpoint and a business read request.
- A safe test write flow in a test environment/tenant.
- Authentication/authorization.
- Database and dependency connectivity.
- Request timeouts, HTTP 5xx, queue lag, and error logs.

Reopen traffic or end maintenance mode only when endpoints are Ready and business checks pass. If queues buffered traffic during downtime, ramp processing throughput gradually to avoid creating a downstream spike.

### Step 7 — Monitor Post-Recovery

Monitor for a period suited to load and SLO:

- Ready replica count and restart counts.
- HTTP 5xx, timeouts, p95/p99 latency.
- Business transaction success rate and business errors.
- Database connections, query latency, locks, and replication lag.
- Queue backlog, consumer lag, and job retries.
- CPU/memory, OOMs, and autoscaling.
- Signs of duplicate, lost, or double-processed data.

Record downtime start, endpoint Ready time, smoke test pass time, and full service normalization time to calculate actual RTO.

## 6. Kubernetes Runbook Example from Recreate to Rollback

Suppose Deployment `checkout-api` was running well with an old image digest, then was updated to a new image. v2 Pods fail to start and the Deployment stalls.

### 6.1. Inspect Status

```bash
kubectl get deployment checkout-api -o yaml
kubectl get rs -l app=checkout-api
kubectl get pods -l app=checkout-api -o wide
kubectl describe deployment checkout-api
kubectl get events --sort-by=.lastTimestamp
```

If Pods report `CreateContainerConfigError`, read Events to identify the missing Secret/ConfigMap or key. If `CrashLoopBackOff`, fetch current and previous logs. If `Pending`, check scheduler and quota before concluding the image is broken.

### 6.2. Inspect Revisions and Select Good Version

```bash
kubectl rollout history deployment/checkout-api
kubectl rollout history deployment/checkout-api --revision=4
```

Revision 4 is only an example. Operators must cross-check image digest, timestamp, and configuration changes to confirm it is the known-good release.

### 6.3. Roll Back

```bash
kubectl rollout undo deployment/checkout-api --to-revision=4
kubectl rollout status deployment/checkout-api --timeout=5m
kubectl get pods -l app=checkout-api -o wide
```

If no revision is specified, `kubectl rollout undo deployment/checkout-api` normally selects the previous revision in rollout history. During production incidents, specifying a verified revision reduces mistakes.

### 6.4. Verify Service After Rollback

```bash
kubectl get endpointslices -l kubernetes.io/service-name=checkout-api
kubectl get deployment checkout-api
kubectl get pods -l app=checkout-api
```

EndpointSlice must contain ready endpoints matching the Service selector. If Pods are Ready but no endpoints appear, check label selectors, namespace, ports, and readiness conditions.

### 6.5. If Rolling Back via GitOps

With GitOps, the proper workflow is:

1. Identify the known-good commit/release.
2. Revert the image/config change in Git with a commit following the incident procedure.
3. Wait for the controller to sync.
4. Observe the Deployment and verify endpoints.
5. Do not continue manually editing the same resource while the controller reconciles.

Do not alter or delete GitOps state-management metadata to force a rollback. Preserve change history for post-incident investigation.

## 7. Root-Cause Analysis by Failure Category

### 7.1. ImagePullBackOff

Common causes:

- Image tag/digest does not exist or registry has not received the artifact.
- Node cannot reach the registry due to DNS, network, or TLS.
- Image pull secret is wrong, expired, or lacks permissions.
- Registry rate limit or outage.

Handling:

1. Verify exact image reference in Pod spec.
2. Check events for pull error details.
3. Verify referenced `imagePullSecret` and node/service account permissions.
4. Confirm the registry holds the artifact.
5. If the new image cannot be pulled within RTO, roll back to an accessible old digest.

Do not arbitrarily substitute another tag, as you may run a different binary than tested.

### 7.2. CreateContainerConfigError

Common causes are invalid Secret/ConfigMap references, missing keys, or invalid volumes/container configs.

Handling:

- Run `kubectl describe pod` to inspect Events.
- Cross-check resource names and keys against approved manifests.
- Verify namespace and access permissions.
- Restore a compatible config version or roll back the Pod template.

Do not print Secret contents to the terminal/logs while checking. Only verify that resources/keys exist and read permissions are valid.

### 7.3. CrashLoopBackOff

Possible causes:

- Config parsing error or missing environment variable.
- Application requires a runtime/library absent from the image.
- Startup migration failed.
- Cannot connect to DB or mandatory service.
- Memory limit too low causing OOM.
- Logic bug during initialization or dependency injection.

Handling:

1. Collect current and `--previous` logs.
2. Read exit code, reason, and restart count.
3. Cross-check configs, dependencies, and image digest.
4. If the error cannot be fixed quickly, roll back to known-good image/config when data is compatible.
5. If a migration already altered data, evaluate separately before starting the old version.

### 7.4. Running but Not Ready

Containers may start successfully yet fail readiness probes. In that case, Pods are not considered ready Service backends.

Check:

- Does the readiness endpoint use the right path/port and return a success status?
- Has the application finished warming up?
- Are required dependencies reachable?
- Do readiness timeout/threshold settings fit actual startup behavior?
- Do Service selectors and container ports match?

Never disable the readiness probe just to turn the Deployment green. Doing so can route requests to an unsafe application and turn startup errors into user errors.

### 7.5. Migrations or Dependencies Causing New Version Failure

If startup runs a migration and fails mid-way, determine whether the migration uses transactions or checkpoints, is safe to rerun, and what state the schema is currently in. Do not rerun migrations or run down-migrations without understanding their impact.

If a downstream service does not yet support the new API, rolling back the app or restoring compatible endpoints/configs may be required. Check timeouts, TLS, auth scopes, rate limits, and connection pools—not just DNS.

## 8. Cases Where You Should Not Immediately Roll Back

Application rollback is a good choice when the old version remains compatible with the data state. Situations exist where rolling back can worsen the incident:

- v2 dropped or renamed columns needed by v1.
- v2 wrote enum values or serialization formats v1 does not understand.
- v2 emitted new messages to old consumers.
- v2 executed payment transactions, sent emails, or caused external side effects.
- Migrations made irreversible data changes.
- New configs/secrets are mandatory for all versions after rotation.

In these cases, options include:

1. **Forward-fix:** patch v2 so it can start and continue serving on the current schema.
2. **Restore compatibility:** re-add structures/adapters so v1 can run.
3. **Restore:** restore backups or snapshots per RPO, assessing impact on transactions created after the snapshot.
4. **Compensation/reconciliation:** fix data or compensate transactions with auditing and idempotency.

Decisions must be grounded in actual data state. Do not restore a DB just because the app fails to start; restoring can erase valid transactions that already occurred.

## 9. Designing to Reduce Recreate Outage Duration

Recreate still has a service gap, but that gap can be shortened and made more predictable.

### 9.1. Complete Preparation Before Stopping the Old Version

- Build, scan, test, and push images prior to the maintenance window.
- Verify image pulls from nodes/registry.
- Validate manifests with server-side dry-run.
- Check secrets/configs/dependencies and quotas.
- Run compatible migrations beforehand if possible.
- Stage rollback image digests and config versions.
- Test recovery in staging with deliberate failures.

### 9.2. Reduce Startup Time

- Optimize image size and startup path.
- Avoid running large synchronous migrations during app startup if they can be separated into a Job.
- Tune startup probes to measured startup times.
- Plan cache or connection pool warm-up.
- Avoid overly premature or overly aggressive readiness checks.
- Set adequate resource requests so the scheduler places Pods fast and the app avoids excessive throttling.

### 9.3. Reduce User Impact

- Choose maintenance windows during low traffic.
- Communicate maintenance times and expected failure behavior.
- If appropriate, route traffic to a static maintenance page or independent fallback endpoint.
- Buffer jobs in queues if business logic supports it and verify idempotency.
- Drain in-flight requests before stopping Pods; configure proper graceful shutdown.

Recreate cannot be turned into zero-downtime using readiness probes alone. If business requirements cannot tolerate a backend gap, evaluate another deployment strategy such as Rolling Update or Blue-Green.

## 10. Controlled Recovery Rehearsal

Do not wait until a production incident to test rollback commands. Rehearse in staging or a test namespace:

1. Deploy v1 and verify smoke tests.
2. Save image digest, Deployment revision, and configuration.
3. Prepare a v2 with an intentional startup failure, e.g., pointing to a nonexistent test ConfigMap.
4. Switch the Deployment to Recreate and apply v2.
5. Observe Pod failures, events, Deployment conditions, and endpoint loss time.
6. Collect logs/events before making changes.
7. Roll back to the verified v1 revision.
8. Wait for v1 Pods Ready, check EndpointSlices, and run smoke tests.
9. Measure RTO from outage start to business recovery.
10. Document which steps caused delays, missing permissions, missing artifacts, or missing information.

### Rehearsal Record Template

| Milestone | Timestamp | Evidence |
|---|---|---|
| Recreate starts | | Change record / rollout timestamp |
| v1 Pods terminate | | Pod events |
| v2 Pods startup error | | Pod status, exit code, logs |
| Incident detected | | Alert / on-call engineer |
| Rollback starts | | Revision and command/commit |
| v1 Pods Ready | | Deployment/Pod conditions |
| Endpoints restored | | EndpointSlice |
| Smoke test PASS | | Test results |
| Service normal | | SLO/metric dashboard |

Compare actual RTO against the agreed target. If it exceeds the target, update the runbook, reduce manual steps, or stage artifacts/configs better.

## 11. On-Call Recovery Checklist Template

**Before deployment**

- [ ] Identify healthy serving image digest and revision.
- [ ] Confirm ReplicaSet history suffices for rollback.
- [ ] Save manifests and ConfigMap/Secret reference versions.
- [ ] Confirm DB migrations are compatible with the old version.
- [ ] Verify images, registry, quotas, node capacity, and dependencies.
- [ ] Define RTO/RPO, maintenance window, and coordinator.

**When the new version fails to start**

- [ ] Halt pipelines/automation continuing to deploy.
- [ ] Capture Deployment conditions, ReplicaSets, Pod status, and Events.
- [ ] Save current logs and `--previous` logs.
- [ ] Classify Pending, ImagePullBackOff, config error, CrashLoop, or readiness failure.
- [ ] Determine whether migrations/side effects have executed.
- [ ] Choose in-place fix, rollback, forward-fix, or restore based on data state.

**Post-recovery**

- [ ] Pods are Ready and Service has valid EndpointSlices.
- [ ] Image digest and configuration match the chosen version.
- [ ] Smoke tests and business flows pass.
- [ ] Queues, DB, caches, and downstream systems are stable.
- [ ] Error metrics, latency, saturation, and restarts return within thresholds.
- [ ] Record actual RTO, root cause, and preventive actions.

## 12. Self-Check Questions

1. **Why can Recreate leave a Service with no endpoints during deployment?**  
   *Because old Pods are stopped before new Pods reach Ready state; the Service has no ready backends to receive requests.*

2. **Does `ProgressDeadlineExceeded` automatically roll back a Deployment?**  
   *No. It is a condition indicating the rollout made no progress within the deadline; alerting or operators must execute recovery.*

3. **Does `kubectl rollout undo` restore ConfigMaps, Secrets, and databases?**  
   *No. It restores the Pod template by revision; separately managed configurations and data require separate procedures.*

4. **When should you not immediately roll back to v1?**  
   *When schemas/messages/data changed in ways v1 cannot understand or irreversible side effects occurred; forward-fix or restore compatibility first.*

5. **Are Running Pods sufficient to close an incident?**  
   *No. Pods must be Ready, appear in EndpointSlices, pass smoke tests, and show normal business metrics.*

**Conclusion:** a recovery plan for Recreate must prepare known-good artifacts, versioned configurations, Deployment history, migration assessments, and a runbook executable within RTO. When the new version fails to start, operators must preserve evidence, classify the root cause, choose rollback or forward-fix based on data compatibility, and verify Ready Pods, endpoints, business logic, and metrics before closing the incident.
