# The Reconciliation Loop Between Configuration and the Running System

In a GitOps model, a repository stores the desired state of an environment: application versions, replica counts, configuration, network resources, and dependencies. Meanwhile, the actual system has its own running state, which can change due to rollouts, autoscaling, node failures, operational actions, or other controllers. GitOps uses a continuous reconciliation loop to detect differences and bring the system back to the declared state.

The reconciliation loop is the core mechanism of GitOps. The controller reads the configuration source, compares the desired state with the observed state, applies the required changes, and checks the outcome. The process repeats until the system converges or a condition requiring attention arises. In **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, understanding the reconciliation loop helps teams control how changes flow from Git to target environments, detect drift, and restore state after incidents.

## 1. Desired State and Actual State

GitOps distinguishes two perspectives:

- **Desired state:** the state the team declares in the authoritative source, typically a Git repository or a managed, versioned configuration source.
- **Observed state:** the state the controller reads from the cluster or target system at the time of inspection.

For example, the repository declares that a Deployment should have four replicas running an image identified by a verified digest. In the cluster, only three replicas are currently ready because one Pod failed. The desired state remains four; the observed state reflects what is actually happening.

| Attribute | Desired state | Observed state |
|---|---|---|
| Replica count | 4 | 3 existing Pods or only 3 Ready Pods |
| Image | Digest of the new release | Digest currently present in the Pod template |
| Configuration | Values declared in the manifest | Actual resource values after API server processing |
| Network route | Service or Ingress per configuration | Routes and endpoints currently applied by the system |
| Information source | Git, Helm values, Kustomize, or chosen config source | Kubernetes API or target platform API |

Observed state is not necessarily just process metrics. The controller can read resource specs, statuses, endpoints, health conditions, or the state of dependent resources. The right signals must be chosen to know whether the system has met its target.

## 2. How Does the Reconciliation Loop Work?

A general reconciliation loop consists of the following steps:

1. **Read source:** fetch the selected revision or configuration version from the repository or desired source.
2. **Validate and render configuration:** check syntax, references, templates, charts, or overlays; produce the final manifests for the target environment.
3. **Read actual state:** query the API of the cluster or target system.
4. **Compare:** identify missing, differing, extra, or no-longer-desired resources.
5. **Plan changes:** decide whether to create, update, keep, or delete resources according to policy.
6. **Apply:** send the necessary operations to the target system.
7. **Verify:** re-read state and monitor sync and health conditions.
8. **Repeat:** continue on a schedule, on events, or after errors.

Conceptual flow:

~~~text
Git / Configuration Source
          |
          v
  Fetch and validate revision
          |
          v
     Render manifests
          |
          v
 Read observed state from target
          |
          v
     Compare desired state
          |
          v
    Plan required changes
          |
          v
      Apply changes
          |
          v
  Check sync and health status
          |
          +------> Repeat reconciliation
~~~

This is a continuous loop, not a script that runs once and exits. An apply operation may succeed while the workload still needs time to start up; the controller continues observing until conditions are satisfied or an error is reported.

## 3. Where Does the Controller Get Configuration From?

The desired source is usually a Git repository, though systems may use several ways to package configuration:

- Directly authored Kubernetes manifests.
- Kustomize bases and per-environment overlays.
- Helm charts with per-environment values.
- OCI artifacts or versioned configuration packages.
- Another configuration source supported by the controller with change-control processes.

What matters is that the controller can identify a specific revision. With Git, the revision is typically a commit SHA or configured ref. Tracking a branch like `main` follows changes continuously; using a tag or pinned commit locks the state to a chosen release.

Do not record only a branch name or mutable tag in release reports. Store the commit, artifact digest, and rendered output so the exact applied configuration can be reproduced.

## 4. Render Configuration Before Comparing

A repository may contain templates rather than final manifests. Helm values, Kustomize patches, environment variables, and cluster-specific parameters must be combined to produce the actual configuration.

For example, the same base can be used for staging and production:

~~~text
deploy/
  base/
    deployment.yaml
    service.yaml
  overlays/
    staging/
      kustomization.yaml
    production/
      kustomization.yaml
~~~

Staging might use two replicas and a test image; production might use more replicas and an approved digest. The controller must render the right overlay for the right target before comparing.

The wrong overlay, wrong values, or wrong target can produce a syntactically valid configuration that violates intent. Therefore, the pipeline should validate rendered manifests, policies, namespaces, target clusters, and image digests before allowing reconciliation.

## 5. Detecting Drift Between Git and the Environment

**Configuration drift** is when actual state differs from the declared authoritative configuration. Drift can arise from:

- An operator directly editing resources in the cluster.
- Another pipeline updating the same resource.
- An autoscaler changing the replica count.
- An admission controller or mutating webhook adding or modifying fields.
- Another product's controller managing the same object.
- A manual change applied without updating the repository.
- Resources created outside the managed source.

The controller compares desired state with observed state to detect differences. Some differences are intentional and managed by another controller; others are drift that must be corrected. Field ownership must be distinguished before deciding to overwrite.

For example, the repository declares four replicas, but someone manually edits it down to two. If Git is the source of truth and policy enables self-heal, the controller can restore the value to four. If the replica count is managed by an HPA, the GitOps configuration must be designed not to continually overwrite the dynamic scaling value.

## 6. Self-Healing and Automatic Synchronization

Self-healing is the controller's ability to detect discrepancies and restore resources to the desired state without an operator fixing each object manually. However, this behavior depends on the controller and sync configuration.

Common modes:

- **Manual sync:** the controller detects changes but waits for an authorized user to confirm application.
- **Auto sync:** the controller automatically applies new revisions from the configuration source.
- **Self-heal:** the controller fixes drift caused by actual state being modified outside the authoritative source.
- **Prune:** the controller deletes resources within its management scope when they are no longer in the desired configuration.

These features can be enabled independently or combined depending on the product. Do not assume every GitOps system automatically overwrites every manual edit or deletes resources absent from Git.

Self-heal is useful when configuration is edited by mistake or resources diverge unintentionally. However, if a manual change is an intentional production hotfix, the controller may revert it. In such cases, the team must commit the hotfix into the authoritative source or pause the apply mechanism under a controlled process.

## 7. Convergence Is an Eventual Consistency Process

In distributed systems, a controller cannot update every resource and every node at the exact same instant. The API server accepts changes, the scheduler places Pods, kubelet pulls images, containers start, probes run, and endpoints update across separate steps.

Therefore, after a commit is selected, the environment can remain in an intermediate state for a period of time. This is the nature of eventual consistency: provided the desired source is stable, the controller functions normally, and dependencies recover, the system gradually converges toward the desired state.

Do not treat a merged commit or a controller issuing an apply command as proof that a release is complete. Wait for sync status, Ready workloads, and post-deployment checks to pass.

A reconciliation cycle may encounter states such as:

| State | Meaning |
|---|---|
| Synced / InSync | Managed resources match the desired configuration per the controller's comparison |
| OutOfSync / Drifted | Differences exist requiring evaluation or application |
| Progressing | Changes have been submitted, but workloads have not finished converging |
| Healthy | Evaluated health conditions are passing |
| Degraded / Failed | One or more resources fail to meet operational conditions |
| Unknown | The controller lacks sufficient data to determine status |

State names vary by tool. Read the definitions of your controller, especially distinguishing sync status from health status.

## 8. Configuration Sync Does Not Mean the Application Is Healthy

A resource can match its manifest completely while the application still fails to serve traffic. For example:

- The Pod template has the right image digest, but the image fails to start.
- The Deployment has enough replicas, but readiness probes fail.
- The Service exists, but has no Ready endpoints.
- The Ingress is applied, but DNS or TLS is misconfigured.
- The Secret reference has a valid name, but the secret value is wrong.
- The Pod runs, but cannot connect to the database or message broker.

Therefore, evaluate at least two dimensions:

1. **Sync:** does the configuration in the environment match the desired state?
2. **Health:** do the resources and application meet operational criteria?

Smoke tests and synthetic checks can be added to verify user-facing business flows. A release should only be considered complete when both configuration state and actual runtime behavior meet requirements.

## 9. Coordinating Ordering and Dependencies Between Resources

An application may depend on a Namespace, ServiceAccount, Secret, ConfigMap, CRD, database schema, or another operator. If the controller applies the workload before dependencies are ready, Pods may error or rollouts may stall.

Teams need to ensure:

- Namespaces and platform policies exist before workloads.
- CRDs are installed before custom resources using those types.
- Secrets and configurations exist before Pods start.
- Controllers/operators are ready before custom resources assigned to them.
- Schema migrations are compatible with both old and new versions.
- Services and endpoints are ready before opening traffic.

Some tools support sync waves, hooks, or dependency graphs. These are controller-specific features, not default behavior in every GitOps engine. If used, understand whether hooks re-run, how timeouts work, and how failed hooks are handled.

Do not rely on file ordering in a repository as a guarantee of apply order. Declare dependencies using mechanisms supported by the controller or split deployment sources into clearly ordered layers.

## 10. Retries and Backoff When Reconciliation Fails

A reconciliation cycle can fail due to transient errors or errors requiring human intervention:

- The API server or Git provider is temporarily unreachable.
- Rate limiting or throttling.
- A resource is rejected by an admission policy.
- The controller lacks read or write permissions.
- Syntax errors in manifests or missing references.
- Insufficient quota or capacity to schedule workloads.
- Two controllers managing the same field.
- Dependencies are not yet ready or health checks fail.

Transient errors can be retried with backoff and jitter. Configuration, permission, or policy errors must be surfaced clearly and wait for a fix. Infinite retries on short intervals can overload the API server, Git provider, and controller without resolving the root cause.

Each reconciliation attempt should have timeouts, status, and enough logs to identify which resource failed. On retry, the controller should re-read actual state rather than assuming the previous attempt had no effect.

## 11. Idempotency of Reconciliation Operations

Controllers typically apply configuration toward a desired state. If a resource is already correct, the next reconciliation should not produce new business-level changes. This property is idempotency, enabling controllers to retry safely after failures or duplicate events.

Examples:

- Setting desired replicas to four is idempotent.
- Adding one more replica on every reconciliation is not idempotent.
- Ensuring a Service has port 8080 is idempotent if the controller manages the right field.
- Creating a new migration on every reconciliation cycle without version checks is unsafe.

Hooks or jobs with side effects need dedicated mechanisms such as idempotency keys, migration versions, checkpoints, or deduplication. Never assume a command attached to a GitOps hook will run only once in every scenario.

## 12. Resource Ownership and Field Conflicts

A resource can be modified by multiple systems simultaneously. For example, GitOps declares a Deployment, an HPA adjusts replicas, an admission webhook injects a sidecar, and an operator updates status. Without clear ownership boundaries, components can overwrite each other continuously.

With Kubernetes Server-Side Apply, field managers record which manager owns each field. When two managers try to change a field with conflicting ownership, the API server may return a conflict error or require forcing ownership depending on the operation.

Guidelines:

- Each field should have one primary management source where possible.
- Let the HPA manage dynamic scaling; GitOps configuration should not unintentionally force replicas to a static value.
- Do not let multiple GitOps applications or controllers own the same resource.
- Use `ignore-difference` or equivalent mechanisms only for fields explicitly identified as managed by another controller.
- Resolve conflicts by aligning ownership, not by blindly forcing overwrites everywhere.

Ignoring a field in comparisons can hide real drift if the ignore rule is too broad. Every exception should have a reason, an owner, and a separate check.

## 13. Resource Deletion and Prune Policies

When a resource is removed from the repository, the controller needs to know whether to delete the existing resource in the environment. Pruning is the deletion of live resources that are no longer part of the managed desired state set.

Pruning helps clean up stale resources, but carries major risks:

- An accidentally deleted file can remove a service or database resource.
- A resource shared by multiple workloads may be deleted when just one source stops referencing it.
- Deleting a Namespace can cascade to many child resources.
- PVCs or stored data may be lost depending on reclaim policies and system behavior.
- Finalizers can cause deletion to hang or get stuck.

Before enabling prune, verify the controller's owned resource inventory, review diffs, apply policies protecting critical resources, and test deletion workflows in non-production environments. For persistent data, maintain backups and dedicated lifecycle procedures.

Never treat deleting a manifest from Git as a harmless cleanup operation. Know exactly which resources will be deleted and their cascading impacts.

## 14. Drift from Manual Changes and Hotfix Workflows

In production, an operator may need to make a quick configuration edit during an incident. If GitOps has self-heal enabled, direct edits may be reverted on the next reconciliation cycle.

A controlled hotfix workflow:

1. Identify the incident and the resource needing adjustment.
2. Check policy to confirm whether direct emergency action is permitted.
3. Record who performed it, when, and the before/after values.
4. Commit the same change into the repository as soon as possible.
5. Review and merge under the emergency workflow.
6. Verify the controller reconciled the revision containing the hotfix.
7. Remove any temporary exceptions or pause modes that were enabled.

If auto-sync or self-heal must be paused temporarily, bound the duration, scope, and responsible owner. Do not leave the environment in an untracked drifted state after the incident ends.

Git should remain the authoritative source for long-term state. Direct edits can serve as short-term mitigation, but must be reflected back in the configuration source to prevent the controller from reverting the system to the prior state.

## 15. Handling Git Source or Controller Unavailability

If the repository or Git provider becomes temporarily unreachable, running workloads generally keep operating in their current state. However, the controller cannot fetch new revisions or verify the desired source, so the environment cannot receive updates.

If the controller stops or loses cluster access, the current state may also keep running, but new drift is neither detected nor corrected. This is why the controller itself and its connectivity must be monitored.

Teams should define:

- Maximum acceptable duration when new configuration cannot be fetched.
- How to detect stale revisions.
- How the controller recovers once Git or the API server returns.
- Whether permissions and credentials can expire or be revoked.
- Whether alerts are needed when the last reconciliation becomes too old.
- An emergency operating procedure if the controller cannot recover.

Do not react by running parallel manual deployments without clarifying ownership. When the controller comes back online, it may reapply desired state and overwrite emergency changes.

## 16. Managing Secrets and Protecting the Configuration Source

Git repositories retain history long-term, so do not put plaintext secrets into ordinary manifests or commits. A secret deleted in a later commit may still exist in repository history and clones.

Common practices:

- Store encrypted secrets using an appropriate tool and manage keys separately.
- Use an external secret controller to retrieve values from a secret manager.
- Grant secret read permissions by namespace, service account, and least-privilege scope.
- Never print tokens or passwords into reconciliation logs.
- Protect branches, require reviews, and verify signatures/provenance where appropriate.
- Monitor changes to repository access permissions and controller credentials.

A controller with cluster write access is a high-impact identity. Restrict RBAC by namespace and resource type, protect credentials, audit actions, and separate permissions between staging and production environments.

## 17. Multiple Environments and Promoting Configuration

GitOps commonly manages multiple environments such as development, staging, and production. You can share base manifests while separating overlays, values, or branches according to policy.

A typical promotion flow:

1. CI builds an artifact from a specific commit and outputs an immutable digest.
2. Development configuration references that digest.
3. After testing, staging configuration is updated to use the same digest.
4. After verification and approval, the digest is promoted to production.
5. Each environment's controller reconciles its corresponding configuration source.

Promoting the same digest reduces the risk of rebuilding different content between environments. Environment-specific configuration differences still need review—especially secret references, replicas, resource limits, ingress, and policies.

If each environment follows a separate branch, establish rules for syncing changes and avoid merging an old production configuration back into a newer branch. If using one branch with overlay directories, review permissions and policies should distinguish by path or target.

## 18. Rollback in the GitOps Model

Rollback is typically done by creating a new change in the authoritative source to bring desired state back to a known-good configuration—for example, reverting a commit to replace a new image digest with the previous one. The controller then reconciles the cluster to the new revision containing the rollback configuration.

Workflow:

1. Identify the release ID, commit, and digest currently applied.
2. Choose a verified stable revision or configuration.
3. Create a revert or new restoration commit.
4. Review/approve per environment policy.
5. The controller reconciles the rollback change.
6. Verify sync, health, traffic, and business functionality.

Git rollback does not automatically reverse database migrations, published messages, sent emails, or external side effects. If the older version is incompatible with the new schema, a forward fix or data recovery per runbook is needed.

Do not rewrite Git history already used as a production release source via force-push without an exceptional process. A new rollback commit preserves history and decision evidence far better in normal workflows.

## 19. Observing the Reconciliation Loop

To know whether GitOps is working properly, teams need to monitor the controller, configuration source, and target resources.

Useful signals:

- Current Git revision tracked by the controller and applied revision.
- Timestamp of the last successful fetch and reconciliation.
- Number of `OutOfSync` or `Drifted` resources.
- Number of failed reconciliations and failure types.
- Time from commit to environment convergence.
- Number of `Progressing`, `Degraded`, or `Unknown` resources.
- Pending Pods, readiness failures, restarts, and image pull errors.
- Prune counts, deleted resources, and rejected operations.
- Field ownership conflicts and manual modifications.
- Credential health and connectivity to the API server and Git provider.

Logs should include application or resource identity, namespace, target cluster, revision, and reconcile ID. Avoid logging secrets or sensitive payloads. When a resource oscillates between two values, investigate which controllers are writing that field and who the valid owner is.

Dashboards should distinguish "configuration synced" from "application healthy." An application can be `Synced` yet `Degraded`; a workload can be `Healthy` yet `OutOfSync` due to uncorrected drift.

## 20. Example: Updating Orders API with GitOps

A team needs to upgrade `orders-api` from an old image digest to a new digest. The production repository holds a Deployment manifest with six replicas and the current image digest.

**Step 1 – Create the change:** CI builds and tests the code, publishes an immutable image, then opens a pull request updating the digest in the production overlay. The pull request includes the release ID and test evidence.

**Step 2 – Review:** authorized reviewers check the digest, resource requests, probes, configuration, and schema compatibility. Once merged, the commit becomes the new production desired state.

**Step 3 – Reconcile:** the GitOps controller fetches the revision, renders the production overlay, reads the current Deployment, and detects the image digest difference. The controller applies the new Pod template.

**Step 4 – Converge:** Kubernetes creates new Pods, waits for readiness, and gradually replaces old Pods via rolling update. The controller continues monitoring sync and health. If new Pods stay Pending or fail readiness, workload status reflects the issue and the rollout is not considered complete.

**Step 5 – Verify:** the team checks the actual digest, Available replicas, smoke tests, error rates, and order creation rates. Once criteria pass, the release is marked complete.

**Step 6 – Handle drift:** if someone edits the image directly in the cluster, the controller detects the discrepancy. Under a self-heal policy, the controller can restore the image to the digest in Git. If the direct change was an approved hotfix, the team must commit the hotfix to the repository so desired state reflects the new decision.

This example illustrates that a GitOps controller does not simply "push YAML" once. It continuously reconciles the authoritative source with the environment, observes intermediate states, and handles drift according to policy.

## 21. Reconciliation Loop Operations Checklist

Before using GitOps to manage an environment, teams can verify:

- [ ] Authoritative source and specific revision strategy are defined for each environment.
- [ ] Manifests are rendered with the correct overlay, values, and target before applying.
- [ ] Syntax, policies, image digests, and configurations are checked before merging.
- [ ] Desired state and observed state are compared under clear field ownership.
- [ ] Manual sync, auto-sync, self-heal, and prune policies are chosen intentionally.
- [ ] Readiness, health, and sync status are tracked separately.
- [ ] Dependency order across Namespaces, CRDs, Secrets, workloads, and migrations is defined.
- [ ] Retries have backoff, limits, and clear error reporting.
- [ ] Critical resources have clear ownership; no multiple controllers write the same field.
- [ ] Prune is scoped and protects persistent data.
- [ ] Direct hotfixes have a process to be recorded back into the authoritative source.
- [ ] Secrets are encrypted or fetched from a secret manager, not stored in plaintext in Git.
- [ ] The controller has least-privilege RBAC and protected credentials.
- [ ] Dashboards show revision, last reconciliation, drift, sync, and health.
- [ ] Rollback uses history-preserving changes and accounts for migrations/data.
- [ ] Source outages, controller outages, apply conflicts, and non-converging resources have been tested.

The reconciliation loop is the mechanism that drives the actual environment toward the declared state. The controller continuously reads the source, compares, applies, and verifies; self-heal and prune execute only according to configured policies. When desired state has clear revisions, ownership does not conflict, health is checked separately from sync, and all drift has a defined handling process, GitOps enables repeatable, traceable, and controlled recovery in deployments.
