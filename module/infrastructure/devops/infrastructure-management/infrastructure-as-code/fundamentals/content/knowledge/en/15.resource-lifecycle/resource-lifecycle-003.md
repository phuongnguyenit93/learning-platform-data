# Create Before Destroy and Constraints on Naming, Quotas, and Cost

When changing an attribute requires an infrastructure resource to be replaced, the IaC tool typically must create a new resource and remove the old one. The order of those two operations can determine whether the service experiences an outage. If the old resource is deleted first, the system may lose a serving endpoint while the new resource is being provisioned. If the new resource is created first, the service has a chance to maintain operation during the transition, provided the team ensures the platform allows both resources to coexist.

The **create before destroy** strategy helps reduce outage windows in certain scenarios. However, it requires non-conflicting resource names, sufficient quotas and capacity for the parallel run phase, acceptable budget, timely dependency cutover, and safe data handling. Ignoring these constraints can cause the replacement operation to fail or create a state that is difficult to recover from.

In the `DEVOPS_IAC_FUNDAMENTALS` module, resource lifecycle management must combine desired-state declarations with an understanding of platform APIs, state, dependencies, and costs. The goal is to replace resources under control, keep services operating within allowable limits, and avoid accidentally deleting data or shared resources.

## 1. Why Care About Replacement Order?

Some resource attributes can be updated in-place. Other attributes cannot be changed after creation, or the provider/API requires creating a new resource to apply the new value. In those cases, the tool must replace the resource.

For example:

- Resizing a virtual machine may update in-place or require a reboot depending on the platform and machine type.
- Changing a machine's zone or subnet may require creating a new machine.
- Changing certain encryption attributes or storage types may require creating a replacement resource.
- Changing a cluster configuration may require creating a new node pool and then migrating workloads.

If destroy runs first, the system may lose the serving resource before the replacement is ready. If create runs first, two versions may coexist for a period. The team must choose the order based on parallel execution capability, traffic shifting ability, data state, and target service limits.

| Strategy | Order | Advantages | Risks or Constraints |
| --- | --- | --- | --- |
| Destroy before create | Delete old then create new | No parallel run needed; avoids name collisions when names must be unique | May cause downtime; if new creation fails, the old resource is already lost |
| Create before destroy | Create new, shift dependencies, then delete old | Can reduce downtime and retain a fallback path during transition | Requires distinct names, quotas, and cost for two resources; must manage cutover |
| Blue-green | Maintain two environments, shift traffic between them | Can test the new version before switching; rollback by switching back | Consumes resources during parallel period; data must be compatible |
| Rolling replacement | Replace portions of a resource group at a time | Reduces the need to create the whole group at once | Requires controlling minimum capacity and availability at each step |

Create before destroy is a choice of lifecycle ordering, not a guarantee that replacement will be non-disruptive. The new resource still needs time to initialize, pass health checks, and connect to dependencies before receiving traffic.

## 2. How Does Terraform Manage Create-Before-Destroy?

In Terraform, the `lifecycle` meta-argument has the `create_before_destroy` option. When a change requires replacing a resource, this option instructs Terraform to prioritize creating the replacement before deleting the old version, provided the provider and platform support doing so.

For example:

~~~hcl
resource "example_instance" "application" {
  name          = var.instance_name
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  lifecycle {
    create_before_destroy = true
  }
}
~~~

If changing `instance_type` forces replacement, Terraform will attempt to create the new instance first. Once the new instance is created and dependency conditions are satisfied, the old instance is deleted according to the plan.

### 2.1. Terraform Must Still Follow the Dependency Graph

Terraform builds a dependency graph from references and lifecycle rules. Create-before-destroy can affect the ordering of dependent resources. Terraform may propagate create-before-destroy behavior to necessary dependencies to avoid deleting a dependency before the new resource depending on it is created.

This means changing a lifecycle rule on one resource can impact the processing order of related resources. When reviewing a plan, examine the entire group of changes rather than just the resource line declaring `lifecycle`.

### 2.2. Not Every API Allows Two Copies to Coexist

Terraform can arrange the order of creation and deletion, but it cannot bypass API constraints. If the platform requires unique names and the old resource still holds that name, the request to create a new resource with the same name may be rejected.

Similarly, some resources are tied to fixed identifiers or endpoints that cannot exist simultaneously. In such cases, create-before-destroy may not be achievable without renaming or using a different transition architecture.

### 2.3. Lifecycle Does Not Replace Service Transition Processes

Finishing creation of a new machine does not mean the application is ready. Installation, data synchronization, load balancer registration, DNS updates, health endpoint checks, or switching consumers to the new endpoint may still be required.

Terraform manages operation ordering on resources within the dependency graph. Orchestrating cutover at the application level typically requires additional pipelines, orchestration systems, or operational workflows.

## 3. Naming Constraints and Identifier Collisions

Many services require resource names to be unique within a scope such as an account, project, region, or globally. When create-before-destroy creates a new copy before deleting the old one, a fixed name can cause conflicts.

For example, the current resource uses the name:

~~~hcl
resource "example_bucket" "assets" {
  name = "company-assets"
}
~~~

If an attribute change forces replacement while the name remains `company-assets`, the API may reject creating the new bucket because the name is already used by the old copy.

### 3.1. Use Versioned Names or Unique Suffixes

One approach is adding an identifier component so two versions can coexist:

~~~hcl
resource "example_service" "api" {
  name = join("-", [var.service_name, var.release_id])

  lifecycle {
    create_before_destroy = true
  }
}
~~~

`release_id` can be a version code, build ID, or unique identifier provided by the pipeline. Ensure the resulting name complies with length limits, valid characters, casing rules, and platform uniqueness scopes.

Do not use a fresh random string on every plan if it causes the name to change continuously. The identifier should remain stable for the same release and only change when intending to create a new version of the resource.

### 3.2. Choose a Naming Strategy by Resource Type

| Resource Type | Common Naming Issue | Approach to Consider |
| --- | --- | --- |
| Virtual machine or instance | Display name may duplicate while platform ID is separate | Use a version suffix or deployment ID |
| Bucket or storage account | Name may be globally or account-unique | Use a versioned name; migrate references and data before deleting old |
| Database | Endpoint/name may be tied to a unique identifier | Use a new instance and a data/endpoint migration mechanism |
| Load balancer | Name and IP address may have uniqueness limits or scope | Create a new LB with a distinct name, switch targets or DNS |
| DNS record | Same name may represent an active serving endpoint | Prepare transition records, TTL, and rollback strategy |
| Resource group or namespace | Name may be constrained by organizational scope | Create a new versioned scope if architecture permits |

Versioned naming enables parallel creation but introduces reference management requirements. Callers need to know which endpoint is active, which resource is the old copy, and when the old copy can be deleted.

### 3.3. Keep Names Stable at the Routing Layer

In many architectures, backend resources have version-specific names, but users access them through a stable address such as a DNS name, service name, or load balancer. In this setup, a new backend can be created, tested, and then routing switched at the intermediate layer.

This reduces changing public endpoints on every replacement. However, the routing layer itself also needs controlled updates and a rollback path if post-cutover tests fail.

## 4. Quotas, Capacity, and Parallel Creation Capability

Create-before-destroy requires the platform to allocate new resources while old resources still exist. Therefore, the team must check quotas and capacity before applying.

Limits that may be encountered:

- Maximum number of instances in a region or account.
- Total allowed vCPU, RAM, GPU, or IP addresses.
- Number of volumes, snapshots, databases, or load balancers.
- Bandwidth, throughput, or connection limits.
- Name limits, API request rates, and concurrent operation limits.
- Subnet capacity or available IP addresses.

For example, if the quota only allows 10 instances and the environment already uses all 10, creating a new instance before deleting an old one may return a quota exceeded error from the API. The replacement plan will fail even though the IaC configuration is valid.

### 4.1. Calculate Peak Capacity During Replacement

Do not check only the final resource count. Calculate the total capacity required during the period when both versions coexist.

For example, a group has 6 old machines and needs to replace all 6 with new machines. During a create-before-destroy phase, peak demand can reach 12 machines, excluding standby machines or testing resources.

Replacing in batches can reduce peak demand. For instance, replacing 2 machines per batch, checking health, and shifting load before moving to the next batch. This approach must ensure the remaining pool still has sufficient capacity to serve the load.

### 4.2. Check Quotas Before Applying

The pipeline or reviewer should check:

1. Current account and region quotas.
2. Resources currently in use and remaining quota headroom.
3. Quantity and specifications of new resources in the plan.
4. Temporary resources needed for migration, snapshots, or rollback.
5. Buffer quota for scale-out or emergency operations.

Do not rely solely on a quota figure recorded in outdated documentation. Actual quotas can change by account, region, service type, and pending quota increase requests.

### 4.3. Quotas and Concurrency

Multiple concurrent replacements can exceed quotas even if each individual change is valid. Limiting the number of pipelines or resource replacements running concurrently helps reduce this risk.

If an API has rate limits, throttle call rates and handle throttling errors with a bounded retry policy. Aggressive retries can prolong new resource creation and extend the time both versions must run in parallel.

## 5. Cost of the Parallel Run Phase

While old and new resources coexist, costs can increase for a period of time. Costs come not only from compute, but also from storage, IPs, load balancers, databases, backups, logs, and data transfer.

A simple estimate:

\[
C_{\text{overlap}} \approx C_{\text{old}} \times t + C_{\text{new}} \times t + C_{\text{transfer}} + C_{\text{temporary}}
\]

Where:

- \(C_{\text{old}}\) is the cost per unit time of the old resource.
- \(C_{\text{new}}\) is the cost per unit time of the new resource.
- \(t\) is the duration both versions coexist.
- \(C_{\text{transfer}}\) is the data transfer or replication cost.
- \(C_{\text{temporary}}\) is the cost of snapshots, logs, IPs, or auxiliary resources.

The formula is an estimate; actual billing depends on the platform's pricing model. Some services bill per hour, second, capacity, request, or usage level.

### 5.1. Reduce Overlap Duration

Costs can be reduced by:

- Preparing images, packages, and configurations before starting the replacement window.
- Creating new resources within a controlled time window.
- Running automated health checks instead of waiting on prolonged manual checks.
- Shifting traffic in stages with clear acceptance criteria.
- Deleting old copies immediately after confirming the new copy is stable and meets retention policies.
- Setting cost alerts when old and new resources coexist longer than expected.

Do not shorten testing to the point of skipping necessary checks just to reduce cost. Overlap cost must be balanced against downtime risk and recovery cost.

### 5.2. Budget for the Rollback Plan

Keeping old resources during the transition window can be part of a rollback plan. The budget needs to account for this period. If the new version fails criteria, traffic can be shifted back to the old version without recreating it from scratch.

However, rollback is only safe if data and protocols are compatible. If the new version has written data using a schema incompatible with the old version, shifting traffic back can cause errors or data loss. Compatibility must be checked before treating retention of the old copy as a recovery option.

## 6. Dependencies and Transition Timing

Creating the new resource is only part of the process. Dependent components must be switched to the new version before deleting the old version.

A typical sequence:

1. Create the new resource with a distinct identifier.
2. Configure networking, security groups, IAM, and required dependencies.
3. Install software or deploy workloads.
4. Synchronize data or configurations if needed.
5. Verify readiness, health endpoints, connectivity, and policies.
6. Add the new copy to the load balancer or update references.
7. Monitor errors, latency, and load during the transition phase.
8. Shift full traffic once criteria are met.
9. Retain the old copy for the defined rollback window.
10. Delete the old copy and verify no dependencies still reference it.

~~~mermaid
flowchart TD
    A["Old resource serving"] --> B["Create new resource"]
    B --> C["Configure and synchronize"]
    C --> D["Check readiness and policies"]
    D --> E{"Meets criteria?"}
    E -->|No| F["Halt transition and resolve errors"]
    F --> B
    E -->|Yes| G["Shift traffic or references"]
    G --> H["Monitor new version"]
    H --> I{"Stable?"}
    I -->|No| J["Revert to old version"]
    I -->|Yes| K["Rollback window ends"]
    K --> L["Delete old resource"]
    L --> M["Verify and update state"]
~~~

The actual sequence depends on the resource type. For a stateless machine group, new machines can be added to the load balancer and old ones drained down. For a database, a process for data replication, consistency verification, and connection switching is needed. For storage, object or file synchronization, checksum verification, and concurrent write handling are required.

## 7. Data Can Complicate Create-Before-Destroy

Not every resource can simply create a replacement and delete the old copy. Resources containing data require dedicated handling.

### 7.1. Databases

Creating a new database does not automatically copy data from the old database. The team must choose an appropriate migration method:

- Backup/restore within a maintenance window.
- Replication or continuous synchronization mechanisms.
- Backward-compatible schema migrations.
- Switching connections after verifying data is synchronized.

If both old and new applications write data during the overlap period, synchronization or write-source partitioning is needed. Otherwise, the two databases can diverge in data.

### 7.2. Volumes and Storage

A new volume may require a snapshot or data copy. Filesystem, mount points, access permissions, and write-freeze timing must be identified. Deleting the old volume before verifying the copy can cause data loss.

### 7.3. Identifiers and IP Addresses

Some services tie IPs, endpoints, or identifiers to the old resource. The new copy may receive a different address. If clients, firewalls, or DNS still point to the old address, the service will fail after deletion.

A stable routing layer such as a load balancer or DNS can be used to transition endpoints, but DNS caching, TTL, open connections, and client configuration refresh times must be factored in.

### 7.4. Do Not Equate Creating New Resources with Backups

Keeping the old resource for a few minutes or hours does not replace backups. A logic bug or deletion operation can affect both versions if they share data. For critical data, independent backups and restore testing are still required.

## 8. Related Lifecycle Rules in Terraform

Beyond `create_before_destroy`, Terraform has other `lifecycle` meta-arguments to understand when managing replacements.

| Meta-argument | Role | Notes |
| --- | --- | --- |
| create_before_destroy | Prioritize creating the replacement before deleting the old copy | Requires parallel coexistence, non-conflicting names, and sufficient quota |
| prevent_destroy | Reject plans that destroy the resource while this rule remains declared | Not a backup mechanism; if the resource block is removed completely from config, the rule is no longer present to protect it |
| ignore_changes | Ignore specific attribute changes during reconciliation | Can mask drift; use only intentionally with a clear management owner |
| replace_triggered_by | Require replacing the resource when a specified resource or attribute changes | Understand the impact and resulting plan |

Combined example:

~~~hcl
resource "example_instance" "worker" {
  name          = join("-", [var.name, var.release_id])
  instance_type = var.instance_type

  lifecycle {
    create_before_destroy = true
  }
}
~~~

Naming by `release_id` lets the new and old versions coexist. However, a step to shift references and clean up the old copy is still required. Without that step, old resources can persist longer than expected and continue incurring costs.

### 8.1. Do Not Use `prevent_destroy` as the Sole Lifecycle Management Mechanism

`prevent_destroy` can help block accidental destruction operations while the resource block remains in the configuration. However, if a user removes the resource block or restructures code in a way that removes the resource from the configuration, this rule is not a standalone barrier to protect data.

For critical databases or storage, combine backups, restricted delete permissions, platform-side policies, plan reviews, and recovery procedures. Do not treat a single lifecycle meta-argument as a complete data protection measure.

## 9. When Create-Before-Destroy Is Not Suitable

This strategy is unsuitable or requires a different architecture in the following cases:

- Resource names must be unique and cannot be changed.
- The service only permits one resource within a scope.
- Quotas or capacity are insufficient to create the new copy before deleting the old one.
- Parallel run costs exceed budget.
- Two versions cannot concurrently access data or are incompatible.
- The new copy cannot be created while the old copy holds a lock or address.
- Creating a new copy causes side effects that cannot be safely repeated.
- The API/provider does not support the required replacement order.

Alternatives can include:

- **Destroy before create with a maintenance window:** accept scheduled downtime when parallel runs are impossible.
- **Blue-green:** create an independent new environment, test, and shift traffic via a routing layer.
- **Rolling update:** replace a portion of resources per batch, keeping sufficient serving capacity.
- **In-place update:** use in-place updates if supported by the platform and the disruption level is acceptable.
- **Staged migration:** separate schema, data, endpoint, and resource changes into distinct phases.

No single replacement strategy fits every resource type. Choose based on platform capabilities, availability requirements, data, quotas, and costs.

## 10. Pre-Replacement Review Workflow

Before enabling `create_before_destroy` or applying a change that forces replacement, perform these steps:

1. **Identify the replacement cause.** Which attribute changed and what behavior does the provider/API require?
2. **Check names and identifiers.** Can the new copy coexist with the old copy? Will names, IDs, or addresses collide?
3. **Check quotas and capacity.** What is the total peak demand during overlap? Are there enough IPs, CPU, RAM, storage, and quotas?
4. **Estimate costs.** How long must both versions coexist? Are there data transfer, snapshot, backup, or auxiliary service costs?
5. **Review dependencies.** Which components reference the old copy? When are references switched?
6. **Evaluate data.** Is synchronization, backup, migration, or consistency verification needed?
7. **Generate a plan.** Verify create/update/destroy ordering and any unexpected operations.
8. **Define cutover criteria.** Which readiness, health check, latency, error rate, and policy checks must pass before shifting traffic?
9. **Define the rollback window.** How long is the old copy kept and what conditions allow deletion?
10. **Approve and monitor.** Record the responsible owner, timing, cost, and outcome of each stage.

## 11. Example: Replacing Application Servers Without Changing Public Endpoints

Suppose an API service is running on a group of machines with an old configuration. The team needs to move to a new image and a new machine type. The change requires creating new instances.

**Preparation:** the pipeline generates a stable `release_id`, checks regional quotas, and calculates cost for old machines plus new machines. IaC declares instance names using `release_id` to avoid name collisions.

**Creation:** Terraform creates the new machine group, attaches IAM roles, security groups, and runtime configurations. The current load balancer does not shift all traffic yet.

**Verification:** the pipeline checks readiness, database connectivity, secret manager access, metrics, and logs. New machines are only added to the target group when health checks pass.

**Traffic shifting:** the load balancer gradually shifts traffic to the new group. Operations monitors error rates, latency, and resources. If criteria fail, traffic can be routed back to the old group within the rollback window.

**Decommissioning:** after a stabilization period and once no active connections remain to the old group, the pipeline deletes the old machines. The team verifies instances, volumes, IPs, and auxiliary resources have been handled per policy.

In this example, the service's public endpoint does not change because the load balancer acts as a stable routing layer. Backend resources have version-specific names and IDs. Overlap costs are bounded by the cutover duration and defined rollback window.

## 12. Controlling Old Resources After Replacement

Once the new copy is operational, old resources should not be kept indefinitely. Define decommissioning criteria and deadlines:

- The new copy passes health checks and integration tests.
- Traffic has shifted completely or reached the approved transition ratio.
- No consumers or dependencies reference the old copy.
- Data has been synchronized and backed up as required.
- The rollback window has ended or the owner approves early decommissioning.
- Snapshots, logs, or artifacts that must be kept have been separated with their own retention periods.
- Costs of old resources are tracked until deletion completes.

Tag metadata such as `release_id`, `owner`, `created_at`, `replacement_for`, and `cleanup_after` to identify the relationship between new and old copies. Metadata does not replace state, but it supports inventory and orphan resource checks.

If cleanup fails, do not mark the resource as decommissioned. Record what was deleted, what still exists, and the error; re-read state along with API status before retrying. Do not delete state to hide resources that still exist on the platform.

## 13. Checklist Before Using Create-Before-Destroy

- Does the changed attribute genuinely require replacing the resource?
- Do the provider and API support creating a new copy while the old copy still exists?
- Can names and identifiers differ while maintaining a stable endpoint?
- Does the platform have enough quotas, IPs, CPU, RAM, storage, and capacity during the overlap window?
- Have the costs of both versions and auxiliary resources been estimated?
- In what order will dependencies, DNS, load balancers, and consumers be switched?
- How does data need to be synchronized or backed up?
- Are readiness, health checks, and cutover criteria clear?
- Are there a rollback window and conditions for deleting the old copy?
- Does the plan have the right order without deleting unexpected resources?
- Are state, locks, and inventory updated, protected, and traceable?
- Is there a time limit so the old copy does not continue incurring costs?

## Conclusion

Create before destroy can reduce disruption during resource replacement, but it is only effective if the platform allows two versions to coexist and the team manages naming, quotas, capacity, cost, dependencies, and data. Terraform can control ordering through `create_before_destroy`, but a lifecycle rule does not automatically perform application cutover, data synchronization, or service health verification.

A reliable replacement workflow identifies the cause of replacement, verifies parallel run feasibility, generates and reviews a plan, prepares traffic transition paths, verifies the new copy, maintains a rollback window, and only then deletes the old copy. Finally, the team checks state, inventory, and costs to ensure no orphan resources remain. As a result, the resource lifecycle is controlled from creating the new version through final decommissioning.
