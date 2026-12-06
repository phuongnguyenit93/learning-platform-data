# Controlling Leftover Test Resources After Cancelled Deployments

> **Chapter:** Capacity and Cost  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`  
> **Scope:** identifying temporary resources created during deploy/test that remain after a pipeline is cancelled, timed out, or aborted; designing ownership, tagging, TTL, idempotent cleanup, orphan detection, and cost control on Kubernetes/cloud without deleting shared resources or data that must be retained.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain why cancelling a deployment does not mean all test resources have been reclaimed.
2. Inventory resources created by each release, pipeline run, and ephemeral environment.
3. Design ownership, expiration, cost center, and retention class labels for traceability.
4. Distinguish ephemeral resources, shared resources, data to retain, and production resources.
5. Design dependency-ordered cleanup that is repeatable and resilient to retries.
6. Handle cancellations, timeouts, aborts, runner crashes, and failed cleanup jobs.
7. Use a TTL controller/janitor to detect and reclaim orphaned resources.
8. Control Kubernetes namespaces, workloads, Services, Ingresses, PVCs, snapshots, and cloud resources.
9. Measure costs incurred by leftover resources and configure alerts/quotas.
10. Build a safe cleanup runbook with auditing and data protection guardrails.

## 2. Why Do Test Resources Remain After a Cancelled Deployment?

A pipeline can create many resources before finishing a release:

- Namespaces or ephemeral environments.
- Deployments, ReplicaSets, Pods, Jobs, and CronJobs.
- Services, Ingresses, Gateways, load balancers, and public IPs.
- PVCs, PVs, disks, snapshots, and backups.
- Test databases/schemas/users.
- Queues, topics, subscriptions, and event source mappings.
- Secrets, ConfigMaps, IAM roles, service accounts, and policies.
- DNS records, certificates, and secret sync objects.
- Container registry images, build artifacts, and log storage.
- Cloud network interfaces, security groups, NAT gateways, or rules.
- Temporary buckets, object prefixes, caches, or test datasets.

Pipeline cancellation can happen at any point: before creating resources, mid-provisioning, after deploy but before smoke tests, or when a rollout has partially run. The pipeline's cleanup step may never execute if the runner is killed, times out, loses permissions, disconnects, or crashes.

A cancel command usually only stops or marks the pipeline execution state. It does not guarantee every API call already sent to a cloud provider is aborted. A request to create a load balancer or disk may finish after the pipeline has stopped; the resource still gets created even though the job never received the result.

Therefore, design cleanup as an independent resource lifecycle backed by an inventory and fallback reclamation mechanism.

## 3. Distinguishing Pipeline State from Resource State

Do not use pipeline state as the sole evidence for deciding deletion.

| Pipeline State | Possible Resource State | Action to Consider |
|---|---|---|
| Running | Resources are being created | Continue tracking owner and dependencies |
| Succeeded | Test resources may need retention during review | Apply TTL/retention per policy |
| Cancelled | Partially created resources still exist | Run cleanup from inventory |
| Failed | Resources may remain despite deploy step failure | Reclaim ephemeral parts; preserve investigation evidence |
| Timed out | Provisioning requests may complete late | Reconcile inventory after a grace period |
| Aborted by rollout gate | Candidate, routes, and test data may remain | Clean up Candidate per policy and check traffic |
| Runner crashed | No `finally`/cleanup callback executed | Use an independent janitor to detect orphans |

Also distinguish:

- **Pipeline cancellation:** a user or system requests stopping the workflow.
- **Deployment abort:** the release controller halts promotion and transitions rollout state.
- **Resource deletion:** the API/provider actually deletes the resource.
- **Data cleanup:** deleting data or state inside the resource.
- **Ownership release:** the resource is transferred to another owner or promoted to a shared resource.

These actions are not synonymous and may complete at different times.

## 4. Establishing Ownership at Resource Creation Time

Cleanup is safe only when you know who owns a resource, why it was created, and who is authorized to reclaim it.

### 4.1. Minimum Metadata Set

Every temporary resource should carry consistent traceability metadata:

| Metadata | Purpose | Example |
|---|---|---|
| `app`/`service` | Identify the workload | `checkout-api` |
| `environment` | Separate production/staging/ephemeral | `pr-482` |
| `owner`/`team` | Responsible person or team | `team-checkout` |
| `pipeline_run_id` | Link to the run that created the resource | `ci-88421` |
| `deployment_id`/`release_id` | Link to the release | `checkout-v42` |
| `managed_by` | Creating and managing system | `ci-pipeline` |
| `resource_scope` | `ephemeral`/`shared`/`protected` | `ephemeral` |
| `created_at` | Creation time | UTC timestamp |
| `expires_at` | Scheduled reclamation deadline | UTC timestamp |
| `cost_center`/`project` | Cost attribution | `platform-dev` |
| `retention_class` | Retention/deletion policy | `short-lived-test` |
| `cleanup_policy` | Reclamation method | `delete-after-run` |

Actual label/tag keys must comply with Kubernetes or cloud provider constraints. Use annotations/metadata when values are long or unsuitable as label selectors.

### 4.2. Kubernetes Label and Annotation Example

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: checkout-pr-482
  labels:
    app.kubernetes.io/part-of: checkout
    environment: ephemeral
    resource-scope: ephemeral
    managed-by: ci-pipeline
    owner-team: team-checkout
  annotations:
    delivery.example.com/pipeline-run-id: "ci-88421"
    delivery.example.com/release-id: "checkout-v42"
    delivery.example.com/created-at: "2026-11-30T09:00:00Z"
    delivery.example.com/expires-at: "2026-11-30T21:00:00Z"
    delivery.example.com/retention-class: "short-lived-test"
```

This example only illustrates a metadata schema. Labels such as `environment` and `resource-scope` should be enforced via policies/admission rules so workloads cannot arbitrarily attach protected or owner labels to evade cleanup.

### 4.3. Do Not Rely on Resource Names Alone

A name prefixed with `pr-`, `test-`, or `preview-` is not enough proof that a resource can be deleted. Names can be reused, a resource may have been promoted to shared, or a temporary environment may hold data that must be retained.

Before deleting, cross-check at least:

- Provider resource ID.
- Owner/project/account/subscription.
- Pipeline run and release ID.
- `managed-by` tag/label.
- Creation time and expiry.
- Dependencies and references from other resources.
- Current state of the owner.

If metadata is missing or conflicting, place the resource into a review queue instead of auto-deleting.

## 5. Classifying Resources Before Cleanup

Do not apply a single deletion rule to every resource type.

| Category | Examples | Typical Policy |
|---|---|---|
| Ephemeral compute | Pods, Jobs, temporary Deployments | Delete after run ends and grace period expires |
| Ephemeral routing | Candidate Services, test Ingresses/routes | Drain traffic, verify zero callers, then delete |
| Shared platform | Clusters, ingress controllers, shared gateways | Never delete per pipeline run |
| Stateful test data | PVCs, databases, buckets holding test data | Delete under a separate data/retention policy |
| Evidence | Redacted logs, traces, test reports, crash dumps | Retain long enough for investigation/audit |
| Credentials | Temporary secrets, IAM roles/keys | Revoke per dependency and security policies |
| Cloud networking | ENIs, security groups, temporary LBs | Delete after detaching dependencies |
| Artifacts | Images, packages, charts | Retain per rollback/audit window |

### 5.1. Ephemeral Does Not Mean Immediate Deletion

A test namespace may hold logs needed for debugging, data to reproduce a bug, or artifacts for review. Define evidence retention durations and data owners before cleanup.

### 5.2. Shared Resources Need Separate Ownership

Clusters, shared namespaces, gateways, registries, database instances, and monitoring stacks should not share ownership with a single pipeline run. If multiple releases share a resource, a pipeline that used or touched it must not have permission to delete it when that run cancels.

### 5.3. Stateful Resources Need Data Policies

PVCs, databases, buckets, and snapshots can hold important data even when the environment is named `test`. Separate explicitly:

- Safe to delete immediately.
- Delete only after retention window.
- Requires approval.
- Must be snapshotted/exported before deletion.
- Never auto-delete.

## 6. Ephemeral Resource Lifecycle

A manageable lifecycle has clear states:

1. **Requested:** pipeline requests resource creation.
2. **Provisioning:** provider is creating the resource.
3. **Active:** resource is in use for testing/deployment.
4. **Cancelled/Aborted:** workflow cancelled or rollout halted.
5. **Cleanup pending:** resource flagged for reclamation.
6. **Deleting:** cleanup controller deleting in dependency order.
7. **Deleted:** provider confirms resource no longer exists.
8. **Retained/Transferred:** resource kept or transferred to a new owner by explicit decision.

~~~text
Requested
    |
    v
Provisioning ---> Failed/Timed out
    |                    |
    v                    v
  Active             Cleanup pending
    |                    |
    +-- Cancelled -------+
    |                    |
    +-- Aborted ---------+
                         |
                         v
                   Dependency check
                         |
                  +------+------+
                  |             |
                Safe          Blocked
                  |             |
                  v             v
               Deleting      Review/Retry
                  |
                  v
                Deleted

Active / Cancelled
       |
       +--> Retained or transferred (explicit owner decision)
~~~

Mark a resource `Deleted` only after the provider confirms deletion. A delete API call returning an operation ID or `Accepted` status does not necessarily mean the resource is completely gone.

## 7. Cleanup Must Be Idempotent and Retry-Tolerant

A cleanup job may execute multiple times due to timeouts, retries, duplicate webhooks, or controller restarts. Cleanup operations must therefore be idempotent: re-running them causes no extra damage and never deletes unrelated resources.

### 7.1. Idempotency Principles

- If the resource already does not exist, treat that as completed.
- If the resource is already deleting, track the existing operation instead of issuing conflicting destructive actions.
- If the resource has a different owner, halt and report a conflict.
- If dependencies have not detached yet, retry with backoff.
- If the resource transitioned to `shared`/`protected`, do not delete.
- Persist per-resource state so work resumes cleanly after worker crashes.
- Give each cleanup run an operation ID and an audit record.

### 7.2. Dependency Ordering

Reclamation usually runs in reverse creation order, but must follow the actual dependency graph.

Example for a preview environment:

1. Stop accepting new traffic and drain requests.
2. Disable environment-specific triggers, schedules, or event source mappings.
3. Stop Jobs/workers and wait for in-flight tasks per policy.
4. Delete dedicated routes/Ingresses/Gateway backends.
5. Delete Services and compute workloads.
6. Reclaim network interfaces, load balancers, and IPs after detachment.
7. Handle PVCs/databases/buckets per data retention policy.
8. Revoke temporary secrets, service accounts, IAM roles, and credentials.
9. Delete the namespace or resource group last, if appropriate.
10. Verify zero orphans remain and record the outcome.

Do not delete IAM roles or secrets before confirming running resources no longer need them for draining or cleanup. On some providers, deletion order depends on specific resource dependencies and APIs.

### 7.3. Stateful Cleanup Tracking

Each resource can have a tracking record:

| Field | Meaning |
|---|---|
| `resource_id` | Provider's unique ID |
| `owner_run_id` | Owning pipeline run |
| `cleanup_state` | `pending`/`running`/`blocked`/`deleted`/`retained` |
| `attempt_count` | Number of attempts |
| `last_error` | Most recent redacted error |
| `next_retry_at` | Next retry timestamp |
| `deleted_at` | Confirmed deletion timestamp |
| `reviewer` | Handler if approval is needed |

Do not log only a generic "cleanup failed" line. Know exactly which resource failed and what the next step is.

## 8. Handling Cancellation in CI/CD

In-pipeline cleanup is the first line of reclamation, not the only line.

### 8.1. Always Have a Cleanup/`finally` Step

A pipeline should include a cleanup step that runs on success, failure, or cancellation if the CI system supports `finally`/`always` blocks. This step should invoke the cleanup controller using the pipeline run ID rather than guessing resources from logs.

Pseudocode example:

```text
run_id = current_pipeline_run()

try:
    provision_ephemeral_environment(run_id)
    deploy_candidate(run_id)
    run_tests(run_id)
    promote_if_approved(run_id)
finally:
    mark_run_finished_or_cancelled(run_id)
    request_cleanup(run_id)
```

This is pseudocode. Some CI runners get hard-terminated or lose connectivity so `finally` blocks are not guaranteed to execute. An independent TTL janitor is therefore required.

### 8.2. Distinguishing Cancellation from Timeouts

- User cancellation: record the actor and reason if available.
- Timeout: record the stage and resource operation that was running.
- Runner crash: use leases/heartbeats to detect runs with no active owner.
- Deployment abort: link the rollout ID and candidate resources.
- Pipeline retry: avoid assigning new ownership to old resources if run IDs/release IDs are reused improperly.

A pipeline retry should have its own attempt ID while linking back to the parent run so each attempt's resources are cleaned up accurately.

### 8.3. Do Not Rely Solely on Shell Traps

Traps or `finally` blocks help trigger fast cleanup, yet cannot replace external inventory. Processes can receive `kill -9`, hosts can lose power, runners can be reclaimed, or cloud API calls can remain in flight after the process exits.

Combine cleanup callbacks with a janitor/TTL controller for fault resilience.

## 9. TTL and Orphan Janitor

TTL defines the expiration lifetime of temporary resources. A janitor is a periodic worker/controller that finds expired resources or resources lacking a valid owner and processes them per policy.

### 9.1. TTL Must Be Recorded at Creation Time

Do not wait until cancellation to attach an expiry. Resources should carry `expires_at` right at provisioning. If the pipeline forgets cleanup, the janitor can still catch them.

TTL may be extended when:

- The pipeline is still active with a valid heartbeat.
- An owner explicitly extends it per policy.
- The resource transitions to `retained`/`shared` with approval.
- An incident or investigation hold is active.

Extensions require an owner, reason, and new deadline; never allow resources to auto-extend indefinitely.

### 9.2. Orphan Detection

A resource may be flagged as an orphan candidate when:

- Its owning pipeline is terminal or its lease/heartbeat has expired.
- The resource is past TTL with no approved extension.
- No valid reference exists from an active release/environment.
- Tags/labels explicitly specify `ephemeral` scope.
- The resource is not in `protected`/`shared` scope.
- No legal/data retention hold applies.
- The dependency graph allows cleanup.

Do not delete merely because a resource is older than a threshold. A long-lived staging environment might still be actively used; verify owner and state.

### 9.3. Two-Phase: Detect Then Delete

For costly or stateful cloud resources:

1. Janitor detects the candidate.
2. Enqueues it in the cleanup queue with evidence.
3. Waits through a grace period.
4. Re-checks owner, heartbeat, dependencies, and protection status.
5. Generates a dry-run plan/report.
6. Deletes per automated policy or routes for approval.
7. Polls until the provider confirms `deleted`.
8. Records audit logs and updates the cost inventory.

Two-phase cleanup prevents accidental deletion if a pipeline was briefly paused or an owner was extending the resource.

### 9.4. Leases and Heartbeats

Leases help the janitor know an environment is still in active use:

- The pipeline/controller renews the lease periodically.
- Leases carry an owner and expiry.
- The janitor treats a resource as orphaned only after the lease expires and the grace period elapses.
- If heartbeats drop briefly during a network outage, the grace period reduces false-positive cleanup.
- If the pipeline reaches a clear terminal state, cleanup can start sooner per policy.

TTLs and leases must have maximum caps so resources are not held indefinitely.

## 10. Cleanup on Kubernetes

### 10.1. Ephemeral Namespaces

One way to isolate preview environments is creating a namespace per pull request or pipeline run. The namespace contains dedicated Deployments, Services, ConfigMaps, Secret references, Jobs, and routes.

Before deleting a namespace:

- Verify owner/run ID labels.
- Inspect resources inside the namespace.
- Check PVCs/PVs and reclaim policies.
- Check external resources created by controllers, such as load balancers or DNS.
- Check finalizers and whether operators run custom cleanup.
- Save logs/test reports that must be retained.

Example read-only command to inventory namespaces labeled `ephemeral`:

```bash
kubectl get namespaces \
  -l environment=ephemeral,managed-by=ci-pipeline \
  --show-labels
```

Inspecting resources inside a specific namespace:

```bash
kubectl get all,ingress,configmap,secret,pvc -n checkout-pr-482
```

Inventory commands require appropriate read permissions. Resource types returned by `kubectl get all` do not include all custom resources or cluster-scoped objects; extend inventory queries for the operators in use.

### 10.2. Namespace Deletion Does Not Mean All Cloud Resources Are Gone

Deleting a namespace can trigger controllers to clean up `LoadBalancer` Services or operator-managed resources. This happens asynchronously and depends on finalizers and providers. Wait for deletion to finish and inspect cloud resource inventory afterward.

Never delete a namespace and assume load balancers, IPs, disks, or DNS records are gone without verifying.

### 10.3. PVCs, PVs, and Reclaim Policies

A PVC may bind to a PV with a reclaim policy:

- `Delete`: the PV/storage asset may be deleted when the claim is deleted, depending on the provisioner.
- `Retain`: the storage asset is preserved and requires manual handling.

Snapshots, volume backups, and cloud disks can outlive the namespace independently. Before cleanup, check data classification and policy. Do not automatically delete PVCs/PVs solely because the namespace is ephemeral if data must be kept or volumes might be shared.

### 10.4. Jobs, CronJobs, and In-Flight Work

Deleting a Job does not undo side effects already completed. Before reclaiming:

- Stop issuing new invocations.
- Wait for or cancel workers per policy.
- Check in-flight messages and retries.
- Record batch state.
- Reconcile side effects that may have occurred.

For a `CronJob`, deleting namespace resources prevents future scheduled runs yet does not automatically revert already-spawned Jobs.

### 10.5. Finalizers and Namespaces Stuck `Terminating`

A resource with a finalizer stays in `Terminating` until its controller finishes cleanup. If the controller fails or loses permissions, the resource can get stuck.

Never strip finalizers blindly. First identify which controller added the finalizer, which external resources need releasing, and how to clean them up safely manually. Force-removing finalizers can leave orphaned cloud resources behind.

## 11. Cleanup on Cloud Providers

Cloud resources frequently outlive Kubernetes namespaces. Rely on tags, project/subscription boundaries, IaC state, and provider inventories.

### 11.1. Resource Tags

Apply consistent tags to:

- Compute instances/container services.
- Load balancers, target groups, and public IPs.
- Disks, snapshots, and backups.
- Databases/schemas/instances.
- Queues/topics/subscriptions.
- Buckets/object prefixes.
- Network interfaces, security groups, NATs, and routes.
- IAM roles/policies/service principals.
- Log groups and artifact repositories.

Tags must reflect owner, run ID, environment, expiry, cost center, and protection class. For resource types that do not support tags, store resource ID mappings in an inventory ledger.

### 11.2. IaC State and Destroy

If resources were created by Terraform or another IaC tool:

- Use the environment's exact workspace/state/backend.
- Inspect the plan before running destroy.
- Verify resources belong to that state and owner run ID.
- Never run destroy on shared state just because one child pipeline was cancelled.
- Check out-of-state resources created indirectly by providers.
- Save plans/audits and verify dependencies.

IaC destroy removes resources tracked in state, yet may miss out-of-state resources or external side effects. Conversely, resources whose ownership was transferred or imported into another state must not be destroyed by the old pipeline.

### 11.3. Indirectly Created Resources

For example, creating a Kubernetes `Service` of type `LoadBalancer` can provision a cloud load balancer, IP, health check, and firewall rules. Deleting the Service triggers cleanup, yet you cannot assume all sub-resources vanish instantly.

A managed database may create subnet groups, security groups, or backups. A deployment tool may create artifact buckets or log groups. Inventory using provider APIs and dependency relationships rather than the root manifest alone.

### 11.4. Regions and Accounts

An ephemeral environment may provision resources across multiple regions/accounts/projects. Cleanup must cover that entire scope.

- Record region/account/subscription/project in the resource ledger.
- Do not search only the CLI's default region.
- Authenticate cleanup permissions in the exact target account.
- Avoid giving broad production credentials to cleanup jobs when scoped roles suffice.
- Check whether resources were replicated or transferred before deletion.

## 12. Protecting Data and Shared Resources

Automated cleanup must fail closed whenever ownership is uncertain.

### 12.1. Conditions That Must Block Auto-Delete

- Resource carries a protection label/class.
- Current owner does not match the pipeline run.
- Resource is referenced by multiple workloads.
- PVC/database/bucket contains unclassified data.
- Active backup/retention/legal hold exists.
- Resource belongs to a production/shared account.
- Provider fails to return enough information to confirm ownership.
- Resource has an in-progress operation/update/attachment.
- Dependencies are still active or undrained.
- Resource was transferred to another release/environment.

In any of these cases, route to a review queue rather than forcing deletion.

### 12.2. Reference Counting and Ownership Transfer

A resource may start as ephemeral and later be retained as a demo or shared test environment. Upon transfer:

1. Record the new owner.
2. Detach links to the old pipeline run.
3. Update retention class and expiry.
4. Confirm acceptance from the recipient.
5. Ensure the old cleanup job no longer has permission to delete it.
6. Log an ownership transfer audit entry.

If multiple releases share a database or test cluster, use reference counts/leases rather than a single owner tag.

### 12.3. Test Data Also Needs Governance

Test data may contain copied real data or sensitive data. Before cleanup:

- Identify data classification.
- Redact/anonymize per policy.
- Never write sensitive payloads into cleanup logs.
- Preserve approved evidence.
- Delete data per retention policy and check related copies/backups.

## 13. Controlling Cost and Detecting Resource Leaks

Leftover resources can accrue charges even with zero traffic. An idle load balancer, NAT gateway, unattached disk, public IP, database instance, or long log retention continues billing.

### 13.1. Commonly Overlooked Cost Sources

| Resource | Why It Keeps Billing |
|---|---|
| Load balancer | May bill hourly and by LCU/capacity |
| Public IP/NAT gateway | May bill for holding addresses or data processing |
| Disk/PVC/snapshot | Storage persists after Pods are deleted |
| Database | Instances, storage, backups, and I/O continue billing |
| Queue/topic | Retention, throughput, or requests |
| Object storage | Stored data, versioning, replication, and requests |
| Logs/traces | Ingestion, indexing, and retention |
| Container registry | Old images/layers consume storage |
| Compute | Nodes/VMs/Cloud Run min instances or lingering workers |
| Network | Egress, endpoints, NAT, and cross-region traffic |

### 13.2. Estimating Orphan Resource Cost

A simple model:

```text
orphan_cost =
  sum(resource_hourly_rate × orphan_hours)
  + storage_cost
  + request_or_data_transfer_cost
  + backup_or_retention_cost
```

Illustrative example: a test load balancer and disk remain alive for 72 hours after a pipeline cancels. Total cost depends on region, SKU, disk size, traffic, and provider pricing. For actual measurements, use billing exports/cost APIs and resource IDs rather than estimating from resource counts alone.

### 13.3. Cost Attribution

Every temporary resource needs a cost center and run ID to trace spend back to teams/pipelines. Dashboards can group by:

- Service/team.
- Environment.
- Pipeline run/release.
- Resource type.
- Region/project.
- Age/TTL status.
- Cleanup status.
- Monthly cost.

If a provider does not support billing tags for a resource type, use the resource inventory to map IDs to owners.

### 13.4. Budgets and Alerts

Set guardrails:

- Maximum budget per ephemeral environment.
- Maximum concurrent environments per team.
- Default TTL and maximum TTL.
- Alerts for expired resources.
- Alerts for resources missing owner tags.
- Alerts for sudden spend spikes.
- Quotas for public IPs, load balancers, disks, and databases.
- Automated cleanup after grace periods with clear allowlists.

Do not rely solely on end-of-month bill alerts; continuous orphan detection curtails waste before it compounds.

## 14. Designing the Cleanup Controller / Janitor

An independent janitor can run periodically or react to pipeline completion events. It requires an inventory, a policy engine, and provider adapters.

### 14.1. Processing Flow

1. Fetch resources with `ephemeral` scope.
2. Read owner/run ID and expiry.
3. Query pipeline/lease state.
4. Skip active resources or validly extended ones.
5. Wait through a grace period for incomplete provisioning operations.
6. Build the dependency graph.
7. Evaluate protection/data-retention rules.
8. Generate a dry-run plan.
9. Delete in dependency order or enqueue for approval.
10. Poll provider status.
11. Retry transient errors with backoff.
12. Record audit trail, cost impact, and outcome.

### 14.2. Error Classification

| Error Type | Example | Handling |
|---|---|---|
| Transient | API timeout, throttling, network error | Retry with exponential backoff + jitter |
| Dependency | LB still has targets, disk still attached | Detach dependency, then retry |
| Permission | Missing IAM/RBAC | Stop, alert owner/platform |
| Ownership conflict | Resource transferred to new owner | Stop auto-delete, route to review |
| Protection | Legal hold, protected tag | Retain and audit |
| Unknown | Unrecognized resource type | Fail closed, manual review |
| Provider accepted | Delete request accepted, not finished | Poll operation/resource state |

Never retry infinitely on permission or ownership-conflict errors. Cap attempts, dead-letter blocked cleanup items, and alert owners.

### 14.3. Dry-Run and Allowlists

Before enabling auto-delete:

- Run in inventory-only mode for a period.
- Export candidate lists with reasons.
- Reconcile with owners/teams.
- Test cleanup in a sandbox.
- Enable allowlists by resource type/account/namespace.
- Enable denylists for production/shared/stateful scopes.
- Expand scope incrementally.

A cleanup job with broad delete privileges has a huge blast radius. Give it a dedicated identity, least privilege, and strict account/project/namespace boundaries.

### 14.4. Do Not Trust Self-Declared Metadata from Untrusted Pipelines

A pipeline could stamp an `ephemeral` label onto a resource it does not own. Admission policies or platform APIs should govern who can create resources with which owner/run IDs. The janitor should cross-check provider resource IDs and the inventory ledger rather than blindly trusting workload-supplied tags.

## 15. Example Cleanup Integration in a CI Pipeline

A pipeline can invoke the cleanup controller at the end of a run:

```text
run_id = create_pipeline_run()

try:
    environment = provision_ephemeral(run_id)
    deploy_candidate(environment)
    run_smoke_and_integration_tests(environment)
    record_release_result(environment)
finally:
    request_cleanup(
        owner_run_id = run_id,
        scope = "ephemeral",
        preserve_evidence = true
    )
```

The cleanup controller processes the resources registered in the ledger. The pipeline does not need to guess and delete individual resources by inferred names.

### 15.1. Resource Ledger

A record might store:

```json
{
  "runId": "ci-88421",
  "environment": "checkout-pr-482",
  "state": "cleanup-pending",
  "resources": [
    {
      "provider": "kubernetes",
      "scope": "cluster-a/production",
      "kind": "Namespace",
      "id": "checkout-pr-482",
      "retention": "ephemeral"
    },
    {
      "provider": "cloud",
      "scope": "project-a/region-1",
      "kind": "LoadBalancer",
      "id": "lb-preview-482",
      "retention": "ephemeral"
    }
  ]
}
```

This is illustrative JSON, not a standard provider schema. In practice, resource IDs must be unique provider IDs rather than display names alone. Never store secret values in the ledger.

### 15.2. Cleanup After Cancellation

Upon receiving a cancel event:

1. Authenticate the event and run ID.
2. Confirm the pipeline state is terminal.
3. Mark cleanup requested.
4. Prevent new pipeline attempts from reusing the stale environment.
5. Stop traffic/triggers and handle in-flight work.
6. Clean up resources one by one.
7. Record `deleted`/`retained`/`blocked`.
8. Report results back to the pipeline/audit system.

If a cancel event arrives twice, the second delivery must resume existing cleanup state rather than launching an uncontrolled parallel deletion.

## 16. Runbook: Reclaiming a Preview Environment After an Aborted Rollout

**Context:** a pipeline created a preview namespace for `checkout-api`, a LoadBalancer, Ingress, Deployment, migration test Job, test PVC, and temporary secret. Canary aborted after error metrics spiked. The runner was cancelled before its cleanup step ran.

### Phase A — Identify Resources

1. Record pipeline run ID, release ID, cluster, account, and region.
2. Query the resource ledger by run ID.
3. Locate namespaces and cloud resources carrying matching ownership tags.
4. Check which resources finished creating and which are still provisioning.
5. Check whether the environment is held for investigation.

### Phase B — Protect Traffic and Data

1. Verify Canary weight is back on Stable.
2. Stop new routes/triggers hitting Candidate.
3. Check Jobs/workers and in-flight events.
4. Preserve logs, traces, metrics, and test reports needed for investigation.
5. Check whether test PVCs/databases have data holds or need snapshots.
6. Confirm no resource was promoted to shared.

### Phase C — Cleanup

1. Mark the namespace `cleanup-pending`.
2. Stop Jobs/CronJobs and drain workloads per policy.
3. Delete dedicated routes/Ingresses and Services once traffic leaves Candidate.
4. Delete Deployments/Pods/ReplicaSets/Jobs.
5. Reclaim load balancers/IPs/network resources after detachment.
6. Handle PVCs/PVs/snapshots per retention policy.
7. Revoke temporary secrets and IAM roles once dependencies are gone.
8. Delete the namespace once inner resource cleanup is confirmed.
9. Verify cloud resource inventory shows zero orphans.
10. Update the ledger and record cost estimates.

### Phase D — Post-Verification

- Inspect queues/backlogs and any side effects generated.
- Verify no DNS records/certificates/routes still point to deleted resources.
- Check registry/log storage against retention rules.
- Log blocked or retried cleanup items.
- Notify owners of retained resources and reasons.
- Update TTL/automation if cleanup missed anything.

## 17. Lab Exercise: Detecting and Cleaning Up Orphaned Resources

**Context:** a pipeline creates 5 preview environments during a day. Two runs succeed, one is cancelled, one times out while creating a LoadBalancer, and one is aborted after Canary analysis. The system discovers two LoadBalancers, three disks, and one IAM role still tagged `environment=ephemeral`.

### Tasks

1. Design a resource ledger with run ID, provider resource ID, owner, and expiry.
2. Classify which resources are safe for auto-delete vs. manual review.
3. Identify which runs are terminal and which still have active leases.
4. Check whether the two LoadBalancers still have targets or traffic.
5. Check whether the three disks have attachments, snapshots, or data retention holds.
6. Determine whether the IAM role is shared by another workload.
7. Produce a dry-run report showing candidates, block reasons, and estimated costs.
8. Build the dependency order for cleanup.
9. Simulate a provider API timeout after accepting a delete request.
10. Run cleanup a second time to verify idempotency.
11. Simulate a resource transferring ownership while the janitor runs.
12. Design alerts for missing owner tags or expired TTLs.
13. Calculate orphan costs from resource-hours and storage.
14. Write audit logs and report retained resources.

### Cleanup Decision Matrix

| Condition | Action |
|---|---|
| Ephemeral, terminal owner run, TTL expired, no dependencies | Safe for automated cleanup |
| Active pipeline and valid lease | Retain |
| Owner validly extended TTL | Retain until new expiry |
| Resource transferred to shared owner | Transfer ownership, do not delete |
| PVC/disk with data hold or unknown data | Review/retention, do not auto-delete |
| LoadBalancer still has routes/traffic | Drain/detach first, then clean up |
| IAM role used by another principal | Do not delete; investigate dependencies |
| Provider deletion pending | Poll operation, do not issue duplicate destructive calls |
| Owner cannot be determined | Fail closed and send to review queue |
| Resource in production/shared scope | Block auto-delete |

### Self-Check Questions

1. **Does a cancelled pipeline mean resources were deleted?**  
   *No. Provisioning calls may finish after cancellation and cleanup steps might never run.*

2. **Why is a janitor independent of the pipeline necessary?**  
   *Runners can crash or be killed before `finally`/cleanup runs; a janitor uses TTLs and inventory to catch leftover orphans.*

3. **Can every namespace named `preview-` be deleted?**  
   *No. Ownership, scope, dependencies, data retention, and owner state must all be verified.*

4. **Does deleting a namespace guarantee load balancers and disks are deleted?**  
   *No. Cloud controllers, finalizers, reclaim policies, and external resources can make cleanup asynchronous or require separate handling.*

5. **What does idempotent cleanup mean?**  
   *Re-running causes no new side effects; already-deleted resources count as complete, while conflicts or protected items are held for review.*

6. **When should auto-delete be blocked?**  
   *When ownership is unclear, resources are shared, data must be kept, dependencies remain active, or items belong to protected/production scopes.*

## 18. Checklist for Controlling Leftover Test Resources

**Ownership and inventory**

- [ ] Every resource has owner/team, run ID, and release ID.
- [ ] `environment`/`resource-scope` and `managed-by` metadata present.
- [ ] `created_at`, `expires_at`, cost center, and retention class set.
- [ ] Resource IDs and provider scopes stored in a ledger.
- [ ] Shared/protected resources marked with deletion-prevention policies.

**Cancellation and lifecycle**

- [ ] Cleanup step runs on success/failure/cancel where CI supports it.
- [ ] Independent cleanup request mechanism handles runner crashes.
- [ ] Pipeline retries use distinct attempt IDs and clear owner mappings.
- [ ] Asynchronous provisioning operations are tracked.
- [ ] Cleanup has a state machine and audit logging.

**Janitor and safety**

- [ ] TTLs and grace periods configured.
- [ ] Leases/heartbeats track active environments.
- [ ] Detect and delete run in two phases with dry-run support.
- [ ] Cleanup is idempotent with backoff retries and attempt caps.
- [ ] Dependencies drained/detached in proper order.
- [ ] Ownership conflicts and unknown resources fail closed.
- [ ] Allowlists and denylists configured by account/project/resource type.
- [ ] Cleanup identity uses least privilege.

**Kubernetes and cloud**

- [ ] Namespaces/workloads/routes/Jobs inventoried.
- [ ] PVCs/PVs/snapshots/reclaim policies checked separately.
- [ ] Finalizers and external controllers handled properly.
- [ ] LoadBalancers/IPs/DNS/network resources verified post-deletion.
- [ ] IaC state/workspace verified before destroy.
- [ ] Secrets/IAM roles revoked only after dependencies stop.
- [ ] All relevant regions/accounts/projects checked.

**Cost and audit**

- [ ] Cost attribution tracked by owner/run ID.
- [ ] Dashboard tracks resource age and cleanup status.
- [ ] Budgets/quotas/alerts set for ephemeral environments.
- [ ] Investigation evidence preserved before deletion.
- [ ] `deleted`/`retained`/`blocked` outcomes logged with reasons.
- [ ] Orphan costs measured to improve TTLs and automation.

**Conclusion:** a cancelled deployment is only the trigger to start reclamation, not proof that resources are gone. Attach ownership and expiration right at resource creation, track provider IDs in an inventory ledger, run dependency-ordered idempotent cleanup, and use an independent janitor to handle incomplete runs. TTL is only a detection signal; deletion decisions must also verify owners, leases, traffic, dependencies, data, and retention. Safe cleanup fails closed when ownership is unclear while measuring leftover costs to stop orphans from accumulating across releases.
