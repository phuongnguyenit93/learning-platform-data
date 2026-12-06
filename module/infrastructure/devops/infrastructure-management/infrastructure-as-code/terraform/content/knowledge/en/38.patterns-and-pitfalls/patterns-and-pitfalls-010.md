# Building Pre-Deployment and Pre-Destruction Review Checklists

**Chapter: Patterns and Pitfalls**

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, learners practice managing infrastructure with Terraform and HCL, from providers, resources, and modules to plan/apply workflows and the dependency graph. An infrastructure change can provision additional servers, expand networks, replace a database, or delete a system that has operated for years. The exact same configuration can be safe during deployment yet dangerous during destruction, because the two operations have different goals and consequences.

A pre-deployment checklist verifies the right environment, state, permissions, inputs, dependencies, security, cost, and plan contents. A pre-destruction checklist verifies exact resource scope, data ownership, backups, retention, external dependencies, decommissioning sequence, and recoverability. Both must be tied to a concrete plan and appropriate approvers.

This lesson constructs a practical review workflow for Terraform: preparing changes, reading plans, applying under controls, preparing for destroy, executing destruction along the dependency graph, and performing post-operation checks. A checklist does not replace understanding the system; it helps teams record the conditions that must be verified before executing an impactful operation.

## 1. Why are two separate checklists needed?

Pre-deployment and pre-destruction share several checks such as verifying workspace, backend, state, and permissions. However, the core questions to answer differ:

- Pre-deployment: does the new change meet requirements, remain safe, and stay compatible with the existing system?
- Pre-destruction: which resources will be lost, which data must be retained, which consumers will be impacted, and how can we recover?

For example, creating a new database requires checking encryption, networking, backup policies, capacity, and credentials. Destroying a database requires verifying the data owner, retention, final snapshots, migrated consumers, and explicit deletion approval. Successfully creating a database is not proof that it can be safely deleted.

| Aspect | Pre-deployment | Pre-destruction |
|---|---|---|
| Goal | Create or transition to desired state | Remove resources within an approved scope |
| Primary risks | Misconfiguration, outage, excessive privileges, cost | Data loss, consumer disruption, orphaned or wrongly deleted resources |
| Core evidence | Plan, tests, policy results, reviews | Destroy plan, inventory, backup/restore, ownership approval |
| Dependencies | Prerequisite resources needed before creation | Dependent resources that must be cleaned up before deletion |
| Post-checks | Health, connectivity, policy, and drift | No unintended resources left behind; data retained per policy |

## 2. Checklists are evidence-backed control gates

Every checked item must have verifiable evidence, for example:

- Workspace and backend verified via configuration and run metadata.
- State backup recorded with timestamp and secure storage path.
- Plan artifact bound to a specific commit.
- Reviewer and approver logged in the change record.
- Backups backed by restore test results or procedural evidence.
- Data owner confirms retention and decommissioning readiness.

Never check off an item simply because someone “glanced at it”. If an item does not apply, record the reason and who accepted that decision. If evidence is missing, keep the item unchecked.

Checklists should be stored alongside the change request or run record. Never paste credentials, full state files, or secrets into tickets merely as proof of verification.

## 3. First step: verify the right repository, root module, and environment

Before running Terraform commands, verify:

- Repository and branch match the change request.
- The commit under review is the commit intended for deployment.
- The working directory is the exact target root module.
- Terraform CLI version meets configuration requirements.
- Provider and module sources/versions are identified.
- Workspace and backend point to the right environment.
- Variable files and environment variables match the target environment.
- No uncommitted local changes or unrelated modifications exist outside the change request.

A common mistake is running the right command in the wrong directory or workspace. Production configuration can be applied to staging—or vice versa—if context is not verified.

Useful read-only commands:

~~~bash
terraform version
terraform workspace show
terraform workspace list
terraform providers
terraform state list
~~~

Some commands displaying state or provider details can expose sensitive metadata. Restrict read access and never dump full outputs into public logs.

## 4. Verify backend and state before deployment

State defines the resource addresses Terraform currently manages. Prior to changes, confirm:

- Backend type and state key are correct.
- Workspace is correct.
- State is readable and the backend is healthy.
- Locking is supported and no other operation is writing to state.
- State lineage/serial or state version shows no anomalies.
- Current state belongs to the expected account, project, subscription, or tenant.
- Backup/version history satisfies recovery requirements.

If state is unreadable, lineage is unexpected, or another run is actively applying in the workspace, halt deployment and investigate. Never switch backends, force-remove locks, or edit state just to push a pipeline through without understanding the root cause.

State can hold passwords, tokens, endpoints, connection strings, or sensitive attributes. Protect state files, plans, and logs as sensitive data.

## 5. Verify inputs and environment variables

Review every input affecting resources:

- Region, zone, account, project, and subscription.
- CIDRs, subnets, routes, and security groups.
- Instance types, replica counts, disk sizes, and capacity.
- Image IDs, provider versions, and module versions.
- Feature flags and conditional resource creation settings.
- Tags such as owner, environment, cost center, and data classification.
- Secrets and credentials supplied through secure channels.

Check default values. A default suitable for development may be unsafe for production. Check `validation` rules and `precondition`/`postcondition` checks if defined in configuration.

Never commit secrets in `.tfvars` or HCL. When sensitive variables must be stored in CI/CD or a Terraform platform, restrict read permissions and retention per policy.

## 6. Verify provider, module, and dependency versions

Provider and module versions govern schemas, default behaviors, and how resources are created or replaced.

Before deployment:

- Check Terraform's `required_version`.
- Check `required_providers` and version constraints.
- Confirm `.terraform.lock.hcl` changes were intentional.
- Check module sources and versions/refs.
- Confirm provider aliases point to the right accounts/regions.
- Review release notes when upgrading providers or modules.
- Confirm runners can download providers/modules from the registry or mirror.

Avoid upgrading provider versions inside the same large infrastructure change unless lifecycle impacts are fully understood. Whenever possible, separate dependency upgrades from infrastructure changes to keep plans easy to review.

## 7. Verify execution identity and permissions

Terraform provisions resources using the identity of a user, service principal, workload identity, or CI role. Before applying, verify:

- Execution identity matches the expected identity.
- Cloud permissions match required resources and actions.
- Permissions are no broader than necessary.
- State read/write permissions are appropriately separated from cloud mutation permissions.
- Access to Kubernetes APIs or internal services is scoped properly.
- Credentials remain valid for the duration of the run.
- Audit logs can trace both actor and run.

Never grant account-wide administrator permissions just to bypass an access denied error. When permissions are missing, identify the exact API actions and resource scopes required and request least-privilege access.

## 8. Verify networking, security, and data protection

Before deployment, review:

- Do resources have unintended public exposure?
- Are ingress/egress rules restricted by source/destination and port?
- Are private endpoints, DNS, routing, and firewalls accurate?
- Are encryption at rest and encryption in transit enabled?
- Are KMS keys and key usage policies appropriate?
- Could secrets leak into outputs, state, or logs?
- Do databases have proper backups, deletion protection, and retention?
- Do resources carry data classification and owner tags?

A plan with an unremarkable resource count change can still introduce severe risk if security group attributes, IAM policies, or public endpoints change. Inspect critical attributes—do not merely count resources.

## 9. Verify dependencies and creation ordering

Terraform constructs a dependency graph from attribute references and `depends_on`. Before applying, determine:

- Which resources must exist first?
- Are there implicit dependencies involving DNS, IAM propagation, API readiness, or service availability?
- Are there any circular dependencies?
- Are there external dependencies not modeled within the same state?
- Do provider configurations depend on newly created resources?
- Does the change need multiple root configurations or pipeline stages?

`depends_on` controls ordering between resources inside the graph, but does not automatically guarantee external services are ready. For Kubernetes, databases, or systems with separate API readiness, dedicated readiness-check stages may be needed before deploying dependent layers.

## 10. Verify lifecycle and replacements

Plans show whether resources will be created, updated in-place, replaced, or destroyed. Replacement actions warrant close scrutiny.

Review:

- Which attributes force resource replacement?
- Will downtime occur?
- Can old and new resources coexist simultaneously?
- Will names, IPs, DNS records, or quotas collide?
- Is `create_before_destroy` appropriate?
- Is `prevent_destroy` protecting critical resources?
- Does `ignore_changes` conceal unintended drift?
- Is data preserved when compute resources are replaced?

Never apply `create_before_destroy` mechanically. Some resources cannot coexist due to unique names, fixed IPs, attachments, or service limits.

## 11. Verify formatting, validation, and tests

Static checks catch errors before plan review:

~~~bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
terraform test
~~~

Commands and initialization flags should adapt to repository structure, backends, and test setup. Apply-based tests require isolated sandbox environments and dedicated credentials. Never run apply tests against production.

Beyond native Terraform checks, pipelines can run TFLint, Checkov, Trivy, OPA/Conftest, or internal policy engines. Understand clearly which tool validates HCL, provider schemas, security policies, or runtime behavior.

Passing `fmt` and `validate` does not prove a plan is safe. They verify configuration structure and static validity—they do not replace plan review.

## 12. Check for drift before deployment

Drift occurs when actual resource state diverges from configuration or state due to out-of-band edits, service default updates, or operational interventions.

Before applying:

- Check whether manual edits occurred since the last apply.
- Review refresh results and plan diffs.
- Distinguish drift from intentional commit changes.
- Verify missing or unreachable resources.
- Never auto-apply a plan merely because the pipeline generated one.

Standard plans normally refresh resource state before computing diffs. When you need to update state solely to match remote objects without altering infrastructure, evaluate an appropriate `refresh-only` workflow. Never use `refresh-only` to hide drift that ought to be reconciled in HCL.

## 13. Generate and review a saved plan

For changes requiring approval, generate a saved plan and review the exact artifact that will be applied:

~~~bash
terraform plan -out=change.tfplan
terraform show -no-color change.tfplan
~~~

Reviewers should inspect:

- Resource creates, updates, replacements, and destroys.
- Security, network, and identity attributes.
- Changes to data, storage, databases, and retention.
- `(known after apply)` values resolved at apply time.
- Outputs that might expose sensitive details.
- Costs, quotas, and capacity.
- Any resources outside the change request scope.

Saved plans can contain sensitive data. Restrict access, storage location, and retention duration. Never attach raw plans or plan JSON to public tickets.

## 14. Review cost and capacity

Before deployment, check:

- Counts of instances, nodes, disks, and databases.
- Instance types/tiers and storage classes.
- Regional pricing differences.
- Cost impacts from snapshots, logs, NAT gateways, load balancers, or data transfer.
- Autoscaling min/max bounds.
- Sufficient service quotas for the change.
- Whether cost estimates rely on realistic usage assumptions.
- Budget owner approval if thresholds are exceeded.

Cost estimates are projections, not invoices or spending caps. Pair estimates with budgets, billing alerts, quotas, and actual cost monitoring.

## 15. Approval and deployment timing

Before applying, confirm:

- Pull request or change request has been reviewed.
- Approvers hold appropriate authority.
- The plan artifact matches the approved commit.
- Policy/security checks pass, or waivers are valid and scoped accurately.
- A maintenance window is scheduled if the change causes disruption.
- Operators are monitoring during apply.
- A viable rollback/recovery plan exists.
- No other pipeline is writing to the same state.

Never reuse an old approval for a new plan if HCL, variables, or provider versions changed after approval.

## 16. Controlled apply execution

Once the plan is reviewed and approved, apply the exact saved plan:

~~~bash
terraform apply change.tfplan
~~~

During apply:

- Monitor output and provider operations.
- Never run parallel applies on the same state.
- Do not kill the runner merely because an operation takes time without checking status first.
- If cancellation is needed, follow controlled cancellation procedures.
- If the process terminates abnormally, verify state locks and cloud operations before retrying.
- Record run ID, commit, and actor.

An apply executes multiple API operations and is not an atomic transaction. If interrupted midway, some resources may already be altered.

## 17. Post-deployment verification

After apply:

- Verify resources exist in the right account and region.
- Run health, connectivity, and application smoke tests.
- Check DNS, TLS, IAM, and network policies.
- Verify tags, encryption, backups, and monitoring.
- Verify outputs and consumer integrations.
- Confirm state was written and no stale locks remain.
- Archive plans, apply results, and approval evidence per policy.
- Monitor metrics, logs, and alerts following the change.

If apply succeeds yet the application fails to work, do not rush to destroy or rerun apply repeatedly. Diagnose whether the failure sits at the Terraform, cloud resource, network, identity, or application layer and choose targeted remediation.

## 18. When to stop before apply

Stop and investigate if:

- Backend or workspace is wrong or indeterminate.
- A state lock has an unknown owner.
- The plan contains unexpected destroys or replacements.
- Provider identity is incorrect.
- Secrets or sensitive data are exposed.
- Backup or recovery paths fail requirements.
- Dependencies are not ready.
- Policy violations remain unresolved or waivers expired.
- Costs or capacity exceed thresholds without approval.
- The plan changed after review.

An explained stop is always better than an apply you cannot explain or recover from.

## 19. Pre-deployment checklist

| Category | Item to verify | Evidence |
|---|---|---|
| Context | Repository, branch, commit, and root module are right | PR/commit and working directory |
| Versions | Terraform, provider, and module versions align | Version constraints and lock file |
| Backend | Backend, workspace, and state key are right | CLI/platform run metadata |
| Locking | No other writer active; backend locking works | Run queue / lock status |
| Inputs | Variables and environment settings are right | Variable review |
| Identity | Provider uses right principal with least privilege | Identity/audit context |
| Network | CIDRs, routes, endpoints, and firewalls are right | Plan and network review |
| Security | Encryption, IAM, public exposure, and secrets checked | Policy/security scan |
| Data | Backups, retention, and deletion protection configured | Backup policy and owner |
| Dependencies | Resources and external services are ready | Dependency/readiness review |
| Lifecycle | Replacements/destroys are intentional | Plan review |
| Tests | `fmt`, `validate`, `test`, and policy checks pass | CI results |
| Drift | Out-of-band changes are classified | Plan/refresh evidence |
| Cost | Estimates, quotas, and budget owner reviewed | Cost report / approval |
| Approval | Reviewers, approvers, and valid exceptions recorded | Change record |
| Execution | Saved plan matches commit and is protected | Plan artifact ID |
| Recovery | Rollback/recovery path and on-call owner exist | Runbook / owner |

## 20. Why is a dedicated pre-destroy checklist necessary?

Destroying removes resources from infrastructure according to state and target configuration. Consequences can include:

- Data deletion or loss of access.
- DNS, endpoints, or load balancers stopping service.
- Active consumers losing dependencies.
- Backups, logs, or encryption keys deleted prematurely.
- Resources outside Terraform still referencing destroyed resources.
- Ongoing costs from orphaned resources.

Before destroying, verify not only “what Terraform will delete” but also “who or which systems still rely on those resources”.

## 21. Verify the exact state and destruction scope

This is the single most critical check before destroying:

- Exact repository, root module, and working directory.
- Exact backend, state key, and workspace.
- Exact account, project, subscription, and region.
- Exact resource ownership.
- Exact change request and approvers.
- No other state or pipeline co-manages the resources.

Read-only inventory commands:

~~~bash
terraform workspace show
terraform state list
terraform state show aws_instance.application
~~~

`state list` shows the resource addresses managed in the current state. It does not list every resource existing in the cloud. Cross-check provider/cloud inventories and ownership records to detect resources outside state.

Never infer destruction scope solely from folder names or workspace names.

## 22. Inventory data and owners before destruction

For every resource that stores or protects data, verify:

- Data owner and business owner.
- Data classification.
- Retention requirements and legal holds.
- Current consumers and dependencies.
- Whether data must be retained, archived, or transferred.
- Which backups exist and their most recent timestamps.
- Whether restores have been tested.
- Whether encryption keys remain usable after destruction.
- Whether a final snapshot or export must be created.

Never delete databases, object buckets, volumes, or KMS keys merely because they appear in a destroy plan. Make explicit decisions for data and key lifecycles.

## 23. Back up before destruction

Backups must fit the data type and recovery requirements:

| Data/resource | Evidence to inspect |
|---|---|
| Database | Snapshots/backups, transaction logs/PITR, restore test |
| Block volume | Snapshots, consistency, and volume identity |
| Object storage | Versioning, replication, retention/object lock |
| File storage | File-tree backups and access permissions |
| Terraform state | State version/backup, backend path, and timestamp |
| KMS key | Key policy, retention, and plan to retain key for decrypting backups |
| Application artifacts | Images, packages, configurations, and deployment manifests |

A successful backup does not guarantee a successful restore. For critical systems, capture restore test evidence and integrity checks.

Note: a Terraform state backup is not an application data backup. A database snapshot does not restore Terraform resource mappings. Both backup types must be managed separately.

## 24. Check external dependencies

Terraform knows only dependencies modeled within configuration/state. Before destroying, check for dependencies outside the graph:

- DNS records and client caches.
- Certificates, secret managers, and KMS keys.
- IAM roles/policies used by other workloads.
- Peering, transit gateways, private endpoints, and firewall rules.
- Monitoring, alerting, log shipping, and SIEM integrations.
- CI/CD pipelines, deployment agents, and GitOps controllers.
- Database consumers, queue subscribers, and service integrations.
- Backup catalogs, replication targets, and archive workflows.
- Contracts, licenses, or external services.

A resource no longer referenced in HCL may still be actively used by another system.

## 25. Decommission in business sequence

Before destroying resources, you may need to:

1. Notify owners and consumers.
2. Stop accepting new traffic.
3. Shift traffic or dependencies to replacement systems.
4. Halt writes or place the application in maintenance mode.
5. Export/snapshot and verify data.
6. Revoke obsolete credentials or permissions.
7. Clean up dependent resources.
8. Confirm any rollback window has closed.

Business sequence can differ from Terraform's dependency graph order. Terraform sees only declared relationships; humans and pipelines must handle traffic draining, data verification, and consumer notifications.

## 26. Understanding the destroy dependency graph

Terraform generally destroys resources in the reverse order of creation dependencies. If resource B references resource A, B typically must be destroyed before A.

Example:

~~~text
Network
  |
  v
Compute instance
  |
  v
Volume attachment
  |
  v
Application workload
~~~

Real graphs can be more intricate and depend on references, explicit `depends_on`, provider behavior, and resource lifecycles. Inspect the destroy plan to understand planned actions.

`depends_on` applies only within the dependency graph Terraform is currently evaluating. It does not automatically enforce ordering across two root configurations or two independent states. Pipelines must sequence states explicitly.

## 27. Separate states and destroy ordering

If clusters and in-cluster resources, networks and workloads, or databases and applications live in separate states, Terraform cannot build a single shared graph across them.

Pipelines must enforce:

1. Stop or migrate workloads.
2. Destroy application/in-cluster state.
3. Verify dependent resources are cleaned up.
4. Destroy compute/cluster state.
5. Destroy network/identity only after zero consumers remain.

Similarly, during provisioning, foundational states must be created before dependent states. Codify this order in pipelines and runbooks rather than relying on tribal knowledge.

## 28. Review the destroy plan

Generate a saved destroy plan:

~~~bash
terraform plan -destroy -out=destroy.tfplan
terraform show -no-color destroy.tfplan
~~~

Review:

- Total number of resources slated for destruction.
- Resources holding data or affecting security.
- Databases, volumes, buckets, keys, and backups.
- DNS, load balancers, networking, and IAM.
- Shared resources used across multiple workloads.
- Resources outside the change request.
- Resources with deletion protection or `prevent_destroy`.
- Resources with uncleaned external dependencies.

Compare the plan against inventory and the change request. If unfamiliar resources appear or the scope exceeds expectations, stop and investigate.

Saved destroy plans can contain sensitive data. Protect the artifact just like regular deployment plans.

## 29. Using lifecycle guards properly

Terraform's `lifecycle.prevent_destroy` can block destroying a resource while the block remains in configuration. Some cloud services also offer deletion protection or resource locks.

These guardrails do not replace backups and do not block every deletion path. For example, if the resource block is deleted entirely from configuration, `prevent_destroy` inside that block no longer acts as reliable protection for the removed resource.

Before destroying:

- Identify which guardrails protect the resource.
- Identify who is authorized to remove guardrails.
- Record rationale and approval.
- Evaluate the impact of disabling deletion protection.
- Generate a new plan after guardrails are modified.
- Re-verify the exact resources slated for deletion.

Never strip guardrails merely to make a destroy plan succeed.

## 30. Special destruction cases

Certain scenarios demand extra workflows:

| Scenario | Additional checks |
|---|---|
| Database | Final snapshot, retention, PITR, and consumer cutover |
| Object bucket | Versioned objects, object lock, lifecycle rules, and empty/delete behavior |
| KMS key | Whether backups still need decryption; key deletion schedule |
| Kubernetes namespace | PVCs/PVs, finalizers, operators, and controller-managed resources |
| Cluster | In-cluster state must be destroyed before the cluster API disappears |
| Network | Peering, routes, private endpoints, and remaining consumers |
| IAM | Whether other principals or workloads depend on the role/policy |
| Shared service | Whether consumers exist outside the project scope |

For resources with deletion protection, Terraform may error during destroy until protection is disabled via policy. Treat this as a signal for intentional review, not a reason to bypass guardrails.

## 31. Never use `-target` as a default destruction workflow

The `-target` option restricts an operation to specific resources or modules, but alters the graph Terraform evaluates and can omit related changes.

Never use `-target` to “quickly delete” a resource without understanding dependencies. When decommissioning part of a system, verify state ownership, update configuration intentionally, review the plan, and reserve targeting for justified exceptions.

Likewise, never use `terraform state rm` to pretend a resource was destroyed. `state rm` only removes the mapping from state; it does not delete the real resource. The resource can become orphaned and continue incurring cost or risk.

## 32. Approvals and destruction windows

Destruction requires approvals matching its impact:

- Resource owner confirms the resource is no longer needed.
- Data owner confirms retention and backups.
- Security/platform confirms permission, network, and key dependencies.
- Service owner confirms consumers have migrated.
- Finance/cost owner confirms cost implications and stop timing.
- Authorized approver signs off on the final destroy plan.

For production, schedule a maintenance window, notify users, and assign an on-call operator. Approvals must bind to a specific saved destroy plan or commit/run. If the plan changes after review, re-review and re-approve.

## 33. Execute destruction with a saved plan

Once the destroy plan is reviewed and approved:

~~~bash
terraform apply destroy.tfplan
~~~

During destruction:

- Monitor provider operations and logs.
- Never run parallel applies/destroys on the same state.
- Do not kill the process mid-operation without assessing impact.
- On error, determine which resources were deleted and which remain.
- Never blindly rerun destroy.
- Record run ID and actor.

Destruction can complete only partially if a provider API fails or the process stops. Reconcile state and infrastructure before retrying.

## 34. Post-destruction verification

Once the operation completes:

- Confirm target resources no longer exist.
- Confirm resources meant to stay are still alive and healthy.
- Verify backups/snapshots are accessible.
- Verify DNS, routes, IAM, and endpoints hold no stale references.
- Check for orphaned resources outside Terraform state.
- Review cost/billing to spot resources still running.
- Revoke obsolete credentials and access.
- Confirm monitoring/alerts are updated.
- Archive approvals, destroy plans, run results, and evidence.
- Update inventories, owners, and operational docs.

Never treat an empty state as proof all resources were deleted. Resources could have been removed from state earlier or provisioned outside Terraform.

## 35. If destruction fails mid-way

When destruction is interrupted:

1. Halt automatic retries.
2. Confirm exact backend, workspace, and state.
3. Check lock owners and active processes.
4. Identify which provider operations succeeded.
5. Reconcile live resources against state.
6. Verify data and backups remain intact.
7. Decide which resources need retry, import, or reconciliation.
8. Generate a fresh plan and review the entire diff.
9. Proceed only with owner/approver sign-off.

Never restore an old state snapshot merely because destroy failed. Old state may reference resources that were already physically deleted. Determine which snapshot is authoritative before attempting state recovery.

## 36. Pre-destruction checklist

| Category | Item to verify | Evidence |
|---|---|---|
| Scope | Right root, backend, workspace, account, and region | Context/run metadata |
| Ownership | Owners and consumers confirmed | Inventory / owner approval |
| State | State backup/version protected | Backend history / backup record |
| Data | Classification, retention, legal hold, and transfer | Data owner approval |
| Backup | Snapshots/exports can be restored | Backup record and restore test |
| Key | KMS keys/credentials needed for recovery are protected | Key owner review |
| Dependencies | DNS, IAM, network, APIs, and consumers handled | Dependency inventory |
| Traffic | Traffic/writes stopped or shifted | Change record / health checks |
| Lifecycle | Deletion protection/`prevent_destroy` handled intentionally | Guardrail approval |
| Plan | Destroy plan contains only expected resources | Saved plan review |
| Cost | Post-destroy costs and orphans evaluated | Cost/inventory review |
| Approval | Required approvers signed off per risk | Change approval |
| Recovery | Restore/rollback path exists | Runbook and owner |

## 37. Post-destruction checklist

- [ ] Destroy run finished with a confirmed status.
- [ ] Target resources no longer exist.
- [ ] Resources meant to be kept were not accidentally deleted.
- [ ] Backups and snapshots are retained per retention policy.
- [ ] KMS keys required for restore remain available.
- [ ] DNS, network, and IAM references are updated.
- [ ] No orphaned resources remain outside state.
- [ ] Billing/cost reports show no unexpected ongoing charges.
- [ ] Unnecessary credentials and access are revoked.
- [ ] Monitoring, alerts, and inventories are updated.
- [ ] Owner confirms system decommissioning is complete.
- [ ] Evidence and approvals are archived per policy.

## 38. Change record template

A change record can structure details as follows:

~~~text
Change ID:
Environment / Workspace:
Repository / Commit:
Terraform version:
Backend / State key:
Change type: Deploy | Replace | Destroy
Resource scope:
Business owner:
Technical owner:
Data owner:
Plan artifact:
Policy/security result:
Cost estimate:
Backup / restore evidence:
Dependency and consumer review:
Risk and rollback/recovery plan:
Maintenance window:
Reviewer:
Approver:
Execution run ID:
Post-change verification:
Outcome and incident reference:
~~~

This is an illustrative governance template, not a Terraform file or mandatory schema. Organizations can integrate these fields into existing change management systems.

## 39. Scenario example: deploying and destroying a test environment

A team needs to spin up a test environment with networking, compute, a database, and object storage.

Pre-deployment:

1. Confirm staging workspace and backend key.
2. Confirm provider identity has permissions only in the test account.
3. Check CIDR blocks for collisions.
4. Confirm database encryption and backup retention.
5. Confirm compute reaches the database only via private networking.
6. Review plan, cost estimate, and quotas.
7. Approve the saved plan and apply.
8. Verify health, connectivity, and backup jobs.

Before destruction:

1. Confirm no testers or consumers still use the environment.
2. Data owner confirms test data may be deleted.
3. Check retention and legal holds.
4. Take snapshots/exports if evidence must be kept.
5. Stop workloads and drain traffic.
6. Review the destroy plan to verify shared networking or shared IAM is untouched.
7. Destroy application/database resources in order.
8. Delete compute and networking once zero consumers remain.
9. Check for orphaned disks, snapshots, IPs, load balancers, and logs.
10. Verify billing and update inventory.

This scenario illustrates that destroying a test environment still requires owner sign-off, data review, and plan review. “Non-production” never justifies skipping backups or accidentally deleting shared resources.

## 40. Anti-patterns to avoid

| Anti-pattern | Risk | How to improve |
|---|---|---|
| Applying without reading the plan | Unexpected changes applied | Save and review plans |
| Running destroy in terminal without inventory | Deleting the wrong state or environment | Verify scope and saved destroy plan |
| Using workspace name as sole proof | May target wrong backend/account | Check both state key and cloud identity |
| Assuming a backup is restorable | Unknown real recoverability | Perform restore tests |
| Checking only resources inside state | Misses orphaned resources | Cross-check cloud inventory |
| Relying solely on Terraform dependency graph | Misses consumers outside Terraform | Check external dependencies |
| Ignoring costs and quotas | Budget overruns or provisioning failures | Cost/capacity review |
| Using `-target` to clean up arbitrary resources | Incomplete dependency graph | Decommission by ownership and full plan |
| Using `state rm` instead of `destroy` | Resources remain alive outside state | Use `state rm` only for intentional state handoffs |
| Removing guardrails before review | Increases accidental deletion risk | Approval and fresh plan after changes |
| Auto-retrying after failed apply/destroy | Repeats actions blindly without knowing state | Investigate partial operations first |

## 41. Conclusion

Pre-deployment checklists verify that Terraform operates against the right repository, root module, backend, workspace, and identity, and that inputs, dependencies, security, costs, and plans have been reviewed. After apply, verify live infrastructure, health, policies, and state.

Pre-destruction checklists verify exact resource scope, ownership, data, backups/restores, retention, external dependencies, guardrails, destroy plans, and approvals. Destruction must follow dependency order and business sequence; when states are split, pipelines must orchestrate ordering across states.

No checklist substitutes for reading the plan and understanding the system. A checklist's value lies in evidence, accountability, and clear decisions: every change is deployed under control, every destruction is justified, and every mid-flight failure triggers state-to-infrastructure reconciliation before resuming.
