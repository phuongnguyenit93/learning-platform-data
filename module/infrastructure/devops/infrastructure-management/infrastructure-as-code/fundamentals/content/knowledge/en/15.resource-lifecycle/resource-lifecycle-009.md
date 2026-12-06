# Deleting Resources with Ownership, Dependency Confirmation, and Recovery Plans

Deleting an infrastructure resource is a change that can affect services, data, access permissions, and teams using that resource. A virtual machine might have stopped receiving traffic yet still hold a disk containing data; a subnet might appear to have no workloads yet still host another system's endpoint; a bucket might be shared by multiple applications. Therefore, before deleting, identify who owns the resource, who still depends on it, what data must be kept, and how to recover if the outcome differs from expectations.

In Infrastructure as Code (IaC), tools can calculate deletion order from the dependency graph, but the graph only reflects relationships expressed by the configuration and provider. It does not automatically know all external consumers, data retention requirements, or organizational operational commitments. A decommissioning workflow must combine ownership information, inventory, plan review, backups, approvals, and post-execution verification.

In the `DEVOPS_IAC_FUNDAMENTALS` module, this content helps govern resource lifecycles consistently, protect state and data, and control infrastructure changes through CI/CD. Examples use Terraform/HCL; specific commands and lifecycle features should be checked against the tool and provider versions in use.

## 1. Resource Deletion Is a Decommissioning Process

Decommissioning is the process of taking a resource or group of resources out of operation in a controlled manner. This process usually involves more steps than clicking delete in a cloud console or running an IaC command.

A decommissioning process must answer:

- Which resource will be deleted and what is its actual identifier?
- Who is the owner responsible for confirming retirement?
- Which services, teams, or resources still depend on it?
- Is there any data, log, snapshot, or evidence that must be retained?
- Will deletion affect availability, security, cost, or compliance?
- Who approves and which identity is permitted to execute?
- If deleted by mistake or an incident occurs, how can it be recovered and in what timeframe?

Never treat a resource as safe to delete just because it saw no traffic over a short period or does not appear on a primary dashboard. A resource might serve scheduled jobs, disaster recovery, infrequent integrations, or another team.

## 2. Identifying Resource Ownership and Scope

Before planning a deletion, pinpoint the exact resource and responsible person. A display name is not always enough to uniquely identify an object, especially across multiple accounts, projects, regions, or environments.

### Details to Reconcile

- **Resource identifiers:** resource address in IaC, provider-assigned ID, physical name, account/project/subscription, and region.
- **Ownership:** service team, technical owner, business owner, and operational point of contact.
- **Context:** development, test, staging, or production; workspace, backend, and state managing the resource.
- **Purpose:** workload, function, environment, or workflow served by the resource.
- **Criticality:** criticality level, availability requirements, data classification, and retention period.
- **Usage relationships:** consumers, related resources, recurring schedules, and external connections.

This information can be cross-referenced from tags/labels, CMDB, inventory, cloud resource graphs, IaC repositories, state, and operational records. Do not rely on a single source, as tags may be missing, state may be stale, and CMDBs may be out of date.

### Using Tags to Support Ownership

A tagging convention might include:

| Tag | Example | Purpose |
|---|---|---|
| `owner_team` | `payments-platform` | Responsible team |
| `service` | `payments-api` | Service using the resource |
| `environment` | `production` | Environment |
| `managed_by` | `terraform` | Primary management mechanism |
| `cost_center` | `CC-204` | Cost allocation |
| `data_classification` | `confidential` | Data classification level |
| `lifecycle` | `temporary` or `long-lived` | Lifecycle hint |

Tags help locate and contact owners, but do not replace direct confirmation. Before deleting production or shared resources, obtain owner confirmation of scope and execution timing per organizational process.

### When No Owner Is Found

If an owner cannot be identified, do not assume the resource is abandoned. Query inventory, change history, tags, cost allocation, and likely consuming teams; then escalate to asset management or operations contacts for verification. For unowned resources, follow an exception process with explicit approval before deletion.

## 3. Confirming Dependencies Before Deletion

A resource may be used by multiple components. Deleting a foundational component can cause consumers to lose connectivity or fail to start.

### Checking Dependencies Within IaC

In Terraform, attribute references between resources normally create implicit dependencies. For example, a server references a subnet ID, so the tool knows the subnet must exist before the server.

```hcl
resource "example_network" "main" {
  cidr_block = "10.100.0.0/16"
}

resource "example_subnet" "app" {
  network_id = example_network.main.id
  cidr_block = "10.100.1.0/24"
}

resource "example_server" "api" {
  subnet_id = example_subnet.app.id
}
```

During creation, the order is network → subnet → server. During deletion, the tool usually reverses the dependency order: server first, subnet next, and finally network. This prevents deleting a foundational component while directly dependent resources remain in the same graph.

Some dependencies cannot be expressed through attribute references. When a real ordering relationship exists in configuration, Terraform can use `depends_on`. However, `depends_on` only adds ordering to the graph known to the tool; it does not automatically detect every consumer in other systems.

### Checking Dependencies Outside Configuration

Beyond the IaC graph, look for relationships that may not reside in the same repository or state:

- Applications or other teams calling the resource's endpoint, DNS name, or IP.
- Workloads connecting to databases, queues, buckets, or file shares.
- Firewall rules, routes, peering, VPNs, or private endpoints used by other systems.
- Backups, snapshots, replication, or recovery workflows relying on the resource.
- Cron jobs, schedulers, monitoring, alerting, or automation referencing the resource.
- Shared identity systems, policies, or certificates.
- Data stored in volumes, object storage, or managed services.

If dependencies sit in another state or repository, coordinate with that part's owner and sequence changes in order. Never assume a single root module's plan shows the full impact across the organization.

## 4. Assessing Impact and Defining Deletion Conditions

Before deleting, determine whether the resource can be removed outright or requires a transition period.

### Impact Assessment Questions

1. Is the resource still receiving traffic, requests, connections, or scheduled jobs?
2. Are any consumers using its ID, hostname, IP, ARN, or endpoint?
3. Is there data requiring export, snapshot, archiving, or mandatory retention?
4. Is the resource tied to encryption keys, certificates, identities, or audit logs?
5. Will deletion cause unrecoverable data loss, outages, or address changes?
6. Are there quotas, retention policies, legal holds, or compliance rules blocking deletion?
7. Can the resource be restored with the same identifier, or must a new identifier be created?

### Distinguishing Resource Deletion from Data Deletion

Some resources have independent data lifecycles. Deleting a VM may keep or delete its boot volume depending on configuration; deleting a database may delete data; deleting a bucket may require emptying it or deleting all objects; deleting an encryption key can render encrypted data undecryptable.

Therefore, read provider behavior and attributes such as `delete_on_termination`, `deletion_protection`, `force_destroy`, retention, or snapshot policies if supported by the resource type. Do not rely on generic attribute names across providers because their meanings can differ.

## 5. Checking Deletion Plans in Terraform

Plans identify which operations Terraform intends to perform. For a configuration whose entire managed resource set needs to be destroyed, you can preview with:

```shell
terraform plan -destroy
```

This command plans destroying the resources managed in the current configuration/state of the selected root module and workspace. It does not mean deleting only a single resource. Confirm the right backend, workspace, account, and configuration scope before using it.

The `terraform destroy` command executes the workflow to destroy resources in the current configuration after CLI confirmation. This is a destructive operation; do not run it as a routine check and never use it in production without properly scoped approval.

### Deleting a Specific Resource

If the goal is removing one resource from managed infrastructure, the standard workflow is:

1. Identify the resource block and related references/consumers.
2. Update the configuration to remove the resource or adjust dependent components per design.
3. Run `terraform plan` to clearly inspect destroy, replace, or related changes.
4. Review the plan and obtain approval commensurate with impact.
5. Apply the approved plan.

Do not use `-target` as a routine deletion workflow. Targeting creates an incomplete view of the configuration and can leave unapplied changes on related resources. Use it only in exceptional situations per tool guidance and with impact review.

### Reading Destroy and Replace Indicators Carefully

In the plan, distinguish:

- **Destroy:** the resource will be deleted.
- **Replace:** the old resource is destroyed and a new resource is created, usually because an attribute cannot be updated in-place or due to lifecycle rules.
- **Update in-place:** the resource is updated without replacement; even so, it can still disrupt service depending on the attribute.

Reviews must watch for indirect changes caused by dependencies, not just the resource the proposer intends to delete. If the plan proposes deleting additional databases, networks, keys, or shared resources outside the intended scope, stop and investigate why.

## 6. `prevent_destroy` and Deletion Protection Layers

Terraform provides the `prevent_destroy` lifecycle meta-argument so Terraform throws an error if a plan needs to destroy the resource while that configuration still declares `prevent_destroy = true`.

```hcl
resource "example_database" "production" {
  name = "payments-production"

  lifecycle {
    prevent_destroy = true
  }
}
```

This is a helpful guardrail for critical resources. However, understand its limits:

- `prevent_destroy` only takes effect while the resource configuration containing that lifecycle rule remains present.
- If the resource block is removed completely from the configuration, the rule is also removed and no longer guards against destruction caused by the block disappearing.
- It does not stop users from deleting resources directly outside Terraform if cloud permissions still allow it.
- It does not replace backups, approvals, platform deletion protection, or retention policies.

For critical resources, combine multiple layers:

- `prevent_destroy` in code for managed resources;
- provider/platform deletion protection or resource locks;
- IAM/RBAC permissions restricting delete operations;
- policy as code checking destroy/replace changes;
- independent approval before deletion;
- tested backups, snapshots, and recovery workflows.

Guardrails need a controlled exception workflow. When a protected resource needs to be deleted, the owner must confirm, authorized approvers must approve, and code/policy changes must be reviewed before removing protection layers.

## 7. Backup and Recovery Plans

Before deleting, clearly determine what might need recovery and how thoroughly that plan has been verified. "Having backups" does not equal "recoverable within the required timeframe".

### What May Need Backing Up

- database, object storage, or file system data;
- volume snapshots or machine images;
- configurations, schemas, policies, certificates, and metadata needed to rebuild the service;
- IaC state and the latest state version;
- logs/audit evidence required by policy;
- mappings between old IDs, new IDs, and consumers needing updates.

### Defining Recovery Requirements

Before deleting, determine:

- **RPO (Recovery Point Objective):** maximum acceptable data loss.
- **RTO (Recovery Time Objective):** maximum time to restore service.
- **Retention:** duration backups or archived data must be kept.
- **Restore procedure:** who executes it, using which account, and post-recovery verification steps.
- **Recovery dependency:** which networks, keys, roles, DNS, or services must exist to restore.

Backups should be encrypted, access-controlled, given retention durations, and periodically restore-tested. If data is encrypted with a customer-managed key, ensure the key and related policies remain intact throughout the data retention period.

### Recovery Does Not Always Restore Exact State

A recreated resource may receive a new ID, IP, hostname, or endpoint. A snapshot may restore data without automatically restoring DNS, permissions, routes, secrets, or consumer connections. Therefore, the recovery plan must encompass both data and the dependencies needed for the service to function again.

Do not delete backups or encryption keys at the same time as the primary resource if retention obligations or potential recovery needs still remain.

## 8. Distinguishing Resource Deletion from Removing Management from State

In Terraform, removing a resource from state and deleting the real object on the platform are two different actions.

### Removing the Binding from State

Command:

```shell
terraform state rm example_server.legacy
```

`terraform state rm` removes the address from state without deleting the real resource. Afterward, Terraform no longer manages the object via that address. If the resource block remains in the configuration, the next plan may propose creating a new resource because state no longer tracks the old object.

Only use this operation when intentionally transferring ownership to another system or handling state via a special procedure. Identify the new owner and how the resource removed from state will continue to be managed.

### Using `removed` Blocks to Stop Managing While Keeping the Resource

In Terraform versions supporting `removed` blocks (Terraform 1.7 and later), you can declare removing a resource from state without destroying the real object:

```hcl
removed {
  from = example_server.legacy

  lifecycle {
    destroy = false
  }
}
```

`destroy = false` expresses intent to keep the resource on the platform and only remove it from this configuration's state. Before doing so, identify who will manage it next to avoid leaving an orphaned resource with no owner or patching.

### Do Not Confuse Unmanaging with Decommissioning

If the goal is retiring and deleting infrastructure, removing from state alone will not complete the job. If the goal is transferring a resource to another tool or team, deleting the real resource can cause an outage. Clarify the desired outcome before selecting an action.

## 9. Controlled Decommissioning Workflow

A reference workflow consists of the following phases:

```mermaid
flowchart TD
    A[Decommission request] --> B[Identify resource and owner]
    B --> C[Check consumers and dependencies]
    C --> D[Assess data, retention, and impact]
    D --> E[Back up and verify restore capability]
    E --> F[Generate plan and review destroy/replace]
    F --> G{Owner and authorized approver approve?}
    G -- No --> H[Stop or provide more information]
    G -- Yes --> I[Execute within change window]
    I --> J[Verify resources, data, and state]
    J --> K[Update inventory, owner, and operational records]
    K --> L[Close decommission request]
```

### Detailed Steps

1. **Intake request:** record purpose, reason, target resources, and desired timing.
2. **Verify owner:** reconcile tags, inventory, repositories, and responsible individuals.
3. **Map dependencies:** check the IaC graph, other root modules/states, consumers, DNS, networking, and schedules.
4. **Assess data:** determine data requiring export, backup, retention, or secure erasure.
5. **Build recovery plan:** specify RPO/RTO, executors, trigger conditions, and recovery verification.
6. **Generate plan:** use the right backend, workspace, account, and commit; check all unexpected destroys/replaces.
7. **Review and approve:** owner and authorized approvers confirm scope, timing, and impact.
8. **Execute:** run via pipeline or least-privilege identity inside an appropriate change window.
9. **Verify:** check that resources were deleted or retained as intended, consumers function, state is accurate, and no broken dependencies remain.
10. **Close record:** update inventory/CMDB, tags, documentation, costs, alerts, and related access permissions.

## 10. CI/CD Integration

Decommissioning pipelines require stricter controls than standard deployment pipelines because deletion operations can be irreversible.

Controls can include:

- running only from permitted branches, commits, and environments;
- verifying resource ownership and metadata;
- requiring explicit confirmation inputs for environment, workspace, and scope;
- generating plan artifacts and displaying all destroy/replace actions;
- blocking if the plan exceeds requested scope or includes protected resources;
- requiring independent approval for production, data, or shared resources;
- limiting concurrency on state and using dedicated deployment identities;
- verifying backups and recovery conditions prior to the apply step;
- retaining logs, approvers, plans, commits, and results.

A manual confirmation step like typing the environment name helps avoid mistakes, though it does not replace checking backend, account, workspace, and resource IDs. Pipelines must verify context from execution configuration rather than trusting user-supplied strings alone.

### Checking the Plan Before Apply

Reviewers must confirm:

- the plan targets the right environment and state;
- deleted resources match the approved list;
- destruction order aligns with dependencies;
- shared resources or foundational resources with active consumers are not deleted;
- data and backups satisfy retention requirements;
- deletion protection layers are handled per approval;
- the recovery plan can be executed within required RTO/RPO.

If the plan changes after review, re-review is required. Never apply a plan that differs from what the owner and approvers confirmed.

## 11. Post-Deletion Verification

After apply completes, verify both platform status and IaC management state.

### Resource Verification

- Was the resource deleted in the right account/project/region?
- Were retained resources preserved as requested, such as snapshots or backups?
- Were any dependent resources left behind or broken?
- Have related DNS, routes, firewall rules, identity bindings, and endpoints been updated?
- Are remaining services operating without abnormal alerts?

### State and Inventory Verification

- Has the resource address been removed from state if full deletion was the goal?
- Do any real resources still exist without an owner or management?
- Was state written cleanly without abnormal locks?
- Have inventory/CMDB, tags, documentation, and cost allocation been updated?
- Are backups, snapshots, and logs within retention properly protected?

Never treat a successful apply exit code as the sole proof that decommissioning is complete. Verify actual platform state and relevant consumers.

## 12. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Deleting by name without verifying ID and environment | May delete a similarly named resource in another account | Reconcile resource ID, account, region, workspace, and state |
| Not asking owners or consumers | Other services may lose connectivity | Confirm ownership and dependencies both inside and outside IaC |
| Viewing only one root module's graph | Misses dependencies in other repositories, states, or systems | Check inventory, networking, DNS, consumers, and related workflows |
| Using `terraform destroy` for a single resource | Can plan destroying all resources in the current configuration | Remove the resource intentionally and review the resulting plan |
| Using `terraform state rm` to delete infrastructure | Real resource persists while Terraform stops managing it | Distinguish object deletion from removing state bindings |
| Relying solely on `prevent_destroy` | Removing the rule from config eliminates the guardrail | Combine platform deletion protection, IAM, policies, and approvals |
| Deleting a database before backup/restore testing | Data loss or failure to meet RTO/RPO | Verify backups, retention, and restore before deletion |
| Deleting encryption keys alongside stored data | Can render backups undecryptable | Keep keys for the data retention duration with separate lifecycle controls |
| Not verifying after apply | Orphaned resources, broken consumers, or out-of-sync state | Check cloud, state, services, and inventory before closing the request |

## 13. Recommended Practice Workflow

When deleting an IaC-managed resource, follow this sequence:

1. Verify resource ID, owner, environment, account, region, and state.
2. Locate consumers and dependencies across configurations, repositories, inventory, and operational systems.
3. Evaluate impact, data, retention, deletion protection, and compliance requirements.
4. Back up needed data/state and verify restore capability.
5. Update code per the deletion or management-transfer objective.
6. Generate a plan and inspect all destroys/replaces and dependency ordering.
7. Obtain owner and authorized approver sign-off on the exact plan.
8. Apply via a least-privilege pipeline with concurrency controls.
9. Verify resources, consumers, state, backups, and inventory after the change.
10. Close the decommission record once all conditions are complete.

## 14. Self-Check

Suppose a team wants to delete an old production database and a subnet serving only that database. Answer:

- Who owns the database, the subnet, and applications that may connect to them?
- Do any consumers, backup jobs, replicas, DNS records, or dashboards still reference them?
- How long must data be exported or retained? Have backups been restore-tested?
- Do encryption keys, snapshots, and logs need to be kept after the database is deleted?
- Does the plan propose deleting any resources outside the approved scope?
- In what order should the database, subnet, and dependent resources be deleted?
- If data loss or consumer disruption is detected, who triggers the recovery plan and what are the RTO/RPO targets?
- After deletion, how will you verify that state, inventory, and costs reflect the change accurately?

Only when ownership, dependencies, data, approvals, and recovery plans are all clear can resource deletion be carried out responsibly. IaC provides the plan and operation ordering; operations teams are responsible for confirming scope and ensuring remaining services function properly after decommissioning.
