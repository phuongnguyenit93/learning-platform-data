# Temporary Environments: Setting Expiration, Tracking, and Reclamation

During development and testing, teams often need a dedicated environment to test changes without affecting staging or production. This environment may serve a pull request, a feature branch, a demo session, an integration test run, or a short-term experiment. When the work finishes, the environment is no longer needed, yet resources can keep running, storing data, and incurring costs if not reclaimed.

A **temporary environment** is an environment created for a defined purpose and timeframe, with an owner, management trail, and clear termination workflow. Setting an expiration (time to live — TTL) defines when the environment expires. Tracking shows which environments are active, who is responsible, and what their reclamation status is. Controlled reclamation releases resources, access permissions, and data according to policy.

In the `DEVOPS_IAC_FUNDAMENTALS` module, IaC helps create and manage these environments consistently. However, being able to provision an environment with code is not enough: the lifecycle must cover provisioning, renewal, expiration, cleanup, verification, and error handling.

## 1. Why Temporary Environments Are Needed

Temporary environments allow testing a change under realistic conditions without maintaining a permanent environment for every branch or user.

Common use cases include:

- **Pull request preview environments:** each pull request gets its own application and infrastructure instance for reviewers to inspect.
- **Integration testing environments:** spin up dependent services, networks, and test data to run a test suite.
- **Developer sandboxes:** provide a private experimentation space for a limited duration.
- **Demo environments:** stand up a system for a presentation or workshop, then automatically reclaim it.
- **Performance or resilience experiments:** provision resources per scenario, collect results, and delete when done.

Temporary environments reduce provisioning wait times, limit contention between teams, and make tests repeatable. They also let teams pay only for active usage time instead of keeping every environment running continuously.

However, each new environment adds resources, identities, access permissions, connection endpoints, and data. Without boundaries and reclamation workflows, the number of environments can grow unchecked, causing waste and expanding the attack surface.

## 2. Defining the Lifecycle Before Creating Environments

A temporary environment needs clearly defined lifecycle states. The following states can be used:

| State | Meaning | Primary Action |
| --- | --- | --- |
| Requested | A request to create an environment exists | Validate requester, purpose, duration, and quotas |
| Provisioning | Resources are being created | Run IaC, record IDs and provisioning results |
| Ready | Ready for use | Run smoke tests and publish endpoints to the right audience |
| Active | Currently in use | Track TTL, owner, activity, and costs |
| Expiring | Approaching expiration | Notify owner, allow renewal per policy |
| Cleanup pending | Expired or requested for termination | Check safety conditions and plan reclamation |
| Cleaning | Reclaiming | Delete resources in order, revoke permissions, and log |
| Deleted | Reclaimed and verified | Store evidence, update inventory |
| Failed / Quarantined | Creation or reclamation failed, needs handling | Retain diagnostics, bounded retry, or escalate to operators |

Ready or Active states should not rely solely on whether virtual machines are running. An environment should only be considered ready when required resources have been created, configurations applied, and health checks passed.

Similarly, the Deleted state must be confirmed by verifying that resources within the managed scope have been reclaimed or transitioned to a defined retention policy. A job exiting with a success code is not always enough to prove no orphaned resources remain.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Provisioning
    Provisioning --> Ready
    Provisioning --> Failed
    Ready --> Active
    Active --> Expiring
    Expiring --> Active: Renewal approved
    Expiring --> CleanupPending: Expired
    Active --> CleanupPending: Request closed
    CleanupPending --> Cleaning
    Cleaning --> Deleted
    Cleaning --> Failed
    Failed --> Provisioning: Controlled re-initialization
    Failed --> Cleaning: Recovery and reclamation
    Deleted --> [*]
~~~

## 3. Setting TTL and Expiration Timestamps

TTL defines how long an environment is permitted to exist. Teams can define TTLs by environment type, purpose, or risk level.

Illustrative policy example:

| Environment Type | Default TTL | Renewal |
| --- | --- | --- |
| Pull request preview | 3 days after last update or when pull request closes | Auto-renewed on valid activity; capped at maximum limit |
| Integration test environment | 24 hours | Renewed by test pipeline or owner |
| Personal sandbox | 7 days | Owner requests renewal, up to policy maximum |
| Demo or workshop | Until declared end time | Requires confirmation from accountable person |
| Performance test | Per approved test window | No auto-renewal if cost or load is high |

These durations are examples only. Organizations must choose TTLs based on task duration, cost, data type, and environment sensitivity.

### 3.1. Using explicit expiration timestamps

An easy-to-manage approach is recording the expiration timestamp in a timezone-aware standard such as RFC 3339/ISO 8601, for example `2026-12-05T09:00:00Z`. Lifecycle management can compare the current time against this value to find environments needing warnings or reclamation.

Store both the creation timestamp and expiration timestamp. TTL is a duration; `expires_at` is a concrete timestamp that different systems can interpret consistently.

### 3.2. Do not refresh TTL on every apply

The expiration timestamp should remain stable within a lifecycle. If configuration computes `expires_at` from the current time on every Terraform run, each plan/apply pushes the expiration forward. In that case, an environment might never expire because the deployment pipeline itself keeps renewing it.

Instead, the pipeline creating the environment should compute `expires_at` once and pass a fixed value into IaC. The value changes only when a recorded renewal request occurs. Creation time and expiration can be stored in environment inventory or metadata so cleanup controllers can read them without inferring from job history.

### 3.3. Renewals must be conditional

Do not renew indefinitely simply because an environment still exists or an arbitrary job just ran. A renewal policy should specify:

- Who is authorized to request a renewal?
- Is the environment still in use or is there open work?
- What are the maximum TTL and maximum number of renewals?
- Is approval from an accountable person required?
- Where is every renewal recorded?

For preview environments, new pull request activity can renew within bounds. For sandboxes containing sensitive data or expensive test environments, explicit approval may be required.

## 4. Tagging Metadata for Identification and Tracking

TTLs only work when the system knows which resources belong to which environment and who is responsible. Therefore, resources should be labeled or tagged consistently.

A reference metadata set:

| Field | Example | Purpose |
| --- | --- | --- |
| environment_id | pr-482-api | Unique identifier of the environment |
| environment_type | preview | Classifies the environment |
| owner | team-platform or internal user ID | Identifies the accountable person/team |
| created_at | 2026-12-02T09:00:00Z | Creation timestamp |
| expires_at | 2026-12-05T09:00:00Z | Expiration timestamp |
| source_ref | pull/482 | Links to pull request, branch, or request |
| managed_by | DEVOPS_IAC_FUNDAMENTALS | Identifies the managing system |
| cost_center | engineering | Cost allocation |
| lifecycle_state | active | Tracks lifecycle state |

Exact tag names depend on platform conventions. Use a consistent set of keys and avoid multiple names for the same meaning. Do not put secrets, tokens, passwords, or sensitive personal data in tags because metadata is broadly visible and can appear in cost reports.

Example tag configuration in Terraform:

~~~hcl
variable "environment_id" {
  type = string
}

variable "owner" {
  type = string
}

variable "created_at" {
  type = string
}

variable "expires_at" {
  type = string
}

locals {
  common_tags = {
    EnvironmentId = var.environment_id
    Environment   = "temporary"
    Owner         = var.owner
    CreatedAt     = var.created_at
    ExpiresAt     = var.expires_at
    ManagedBy     = "iac"
  }
}
~~~

`created_at` and `expires_at` values should be supplied stably from the pipeline or lifecycle management source. Modules should not alter these timestamps on every run.

Not every resource supports tags. For resources that do not support metadata, maintain mappings in a central inventory or place them within a dedicated scope identifiable by ownership relationships.

## 5. Isolating Temporary Environments

Temporary environments still require clear security and operational boundaries. The goal is to limit impact if test code is flawed, credentials leak, or an environment is deleted by mistake.

### 5.1. Isolating resources and management scope

Environments can be created in separate resource groups, projects, accounts, subscriptions, namespaces, or workspaces depending on the platform. Dedicated boundaries help:

- Track costs per environment.
- Apply appropriate quotas and policies.
- Restrict deletion permissions within the environment scope.
- Easily identify related resources during reclamation.
- Prevent a destroy operation from affecting shared resources.

If sharing networks, registries, clusters, or foundational services, clearly distinguish what belongs to the temporary environment versus what is a shared resource. Only resources identified as belonging to the environment fall within automatic reclamation scope.

### 5.2. Isolating state and access permissions

Each temporary environment needs its own state or an equivalent state-bounded mechanism. State must be locked during writes so two pipelines cannot concurrently apply or destroy the same environment.

Terraform workspaces can help separate state per workspace, yet workspaces do not automatically create a strong security boundary. Workspaces can still share backends, credentials, and access permissions. If strong isolation is required between teams or environments, use separate backends, accounts/projects, or identities per platform policy.

Permissions for environment-creation pipelines should be restricted to necessary resources. Reclamation permissions should likewise be scoped to the corresponding `environment_id` or resource group, avoiding a broad credential that could delete production resources.

### 5.3. Do not use production data arbitrarily

Temporary environments are often created from pull requests or code from multiple contributors. Do not automatically copy production data or supply production secrets to these environments.

Prefer synthetic, mock, or anonymized data. If near-real data is required, enforce an approval workflow, access restrictions, retention limits, and deletion methods. Secrets for temporary environments should be separate, short-lived, and revocable when the environment ends.

In particular, pipelines running code from external pull requests must be isolated from credentials with access to production. Test code can execute arbitrary scripts; therefore, never grant broad permissions simply to make preview environment creation more convenient.

## 6. Tracking Inventory and Environment State

Tags on individual resources are useful data sources, though not always sufficient. A central inventory aggregates all environments and lifecycle states.

An inventory record can include:

- `environment_id` and environment type.
- `owner`, team, and link to the source request.
- `created_at`, `expires_at`, and latest renewal.
- Account/project/resource group or namespace containing the environment.
- Backend/state key or workspace identifier.
- `provisioning`, `active`, `cleanup`, or `failed` status.
- Health check results and last observation time.
- Estimated cost or cost allocation details.

Inventory can be stored in a database, environment management service, or internal metadata system. Importantly, define which source is authoritative when tags and inventory disagree.

### 6.1. Signals to monitor

Operations teams should monitor:

- Number of active environments and environments nearing expiration.
- Expired environments that still have remaining resources.
- Environments that failed creation or did not finish bootstrapping.
- Environments with invalid owners or missing metadata.
- Resources lacking `environment_id` or unmapped to inventory.
- Costs by owner, team, environment type, and age.
- Cleanup success rate, retry counts, and average reclamation duration.

These alerts help detect both orphaned resources and bugs in the automation workflow itself.

### 6.2. Expiration warnings

Notifying before expiration gives owners a chance to finish work or request renewal. Warnings can be sent at intervals, such as 24 hours and 1 hour prior. Notifications should include `environment_id`, `owner`, `expires_at`, source link, and instructions for requesting renewal.

If the owner does not respond, the system proceeds according to published policy. An unread notification should not allow an environment to persist indefinitely.

## 7. Scheduled Automatic Reclamation

A cleanup controller (or janitor) can run periodically to find expired environments. The workflow should separate discovery, eligibility checks, planning, and execution of reclamation.

~~~mermaid
flowchart TD
    A["Cleanup schedule"] --> B["Read inventory and metadata"]
    B --> C["Find expired environments"]
    C --> D["Check owner, state, and policy"]
    D --> E{"Eligible for reclamation?"}
    E -->|No| F["Flag for attention and notify"]
    E -->|Yes| G["Plan destroy"]
    G --> H["Review scope and dependencies"]
    H --> I["Reclaim resources"]
    I --> J["Verify and update inventory"]
    J --> K["Log and report"]
~~~

A safe cleanup workflow can include:

1. Find environments where `expires_at` is earlier than the current time and no valid renewal state exists.
2. Verify `environment_id`, `owner`, environment type, account/project, and source request.
3. Exclude protected environments, environments undergoing active deployment, or those with valid holds.
4. Check resource scope to ensure the plan affects only resources belonging to that environment.
5. Generate a reclamation plan and store the output for inspection.
6. Execute destroy or invoke the corresponding cleanup procedure.
7. Revoke environment-specific credentials, tokens, public endpoints, and access permissions.
8. Verify resources are deleted or transitioned to an approved retention policy.
9. Update inventory, record the outcome, and notify the owner.

For large numbers of environments, cleanup can run in batches and cap concurrent operations. This reduces API load, avoids exceeding quotas, and lets the process halt if anomalous errors appear.

## 8. Safe Reclamation with IaC

IaC provides traceable reclamation, yet `destroy` can still delete critical data or resources if management scope is inaccurate.

Before executing, verify:

- State belongs to the right `environment_id` and backend key.
- No other pipeline is concurrently applying or destroying the same state.
- Resources managed in state belong to the temporary environment's scope.
- Shared resources are excluded from the deletion plan.
- Clear policies exist for volumes, snapshots, databases, object storage, and test data.
- The environment does not have a valid hold or unfinished work.

With Terraform, a destroy plan can preview deletion operations. Review the plan and scope before applying. Do not run a bulk deletion command relying solely on tags if tags can be missing, wrong, or altered.

### 8.1. Reclaiming in dependency order

An environment may include applications, load balancers, virtual machines, databases, networks, and secrets. Reclamation must account for dependency relationships:

- Stop accepting new traffic or remove public endpoints.
- Stop workloads and data-writing processes.
- Revoke environment-specific credentials, tokens, and access permissions.
- Delete application and compute resources.
- Handle databases, volumes, snapshots, and object storage according to data policies.
- Delete private network resources if they serve only that environment.
- Update or remove state per tool procedures and retain required evidence.

Exact ordering depends on architecture. For example, snapshots may need to be preserved before deleting volumes; databases may need test data exported before reclamation if test goals require preserving results.

### 8.2. Data retention policies

Not all data should be deleted immediately upon environment expiration. Teams must distinguish:

- Temporary data that can be deleted right away.
- Test results that must be kept for a period.
- Artifacts or logs kept for traceability.
- Snapshots or backups retained per policy.
- Sensitive data that must be deleted or revoked per security requirements.

If part of the data must be retained, decouple it from the lifecycle of running resources. For instance, export test reports to an artifact store with its own retention period, then reclaim compute and networking. Do not keep an entire environment alive just to save one result file.

## 9. Handling Partially Created Environments and Failed Cleanups

Not every environment creation succeeds. A pipeline might create networks and servers and then fail before recording the Ready state. If cleanup only searches for Active environments, partially created resources can be forgotten.

Therefore, every environment creation request should be recorded in inventory starting at the Requested state. If provisioning fails, the system still knows the `environment_id`, resource scope, and owner to run recovery or cleanup workflows.

Cleanup can also fail mid-way due to API errors, revoked permissions, busy resources, or undeletable dependencies. In that case:

1. Keep the status as Cleanup pending or Failed; do not mark Deleted.
2. Record deleted resources and remaining resources.
3. Classify transient errors versus errors needing intervention.
4. Retry with bounded backoff for transient errors.
5. Re-read state and platform status before continuing.
6. Move to Quarantined if scope cannot be verified or shared resources are at risk.
7. Notify the owner and operations team with enough details to resolve.

Do not delete state just to clear error messages. State may be the only evidence showing which resources were created. If resources were deleted manually, verify actual state and handle state recovery using an appropriate procedure.

## 10. Controlling Costs and Preventing Long-Lived Environments

TTL is one cost-control layer, but limits and reporting are also needed:

- Set default TTL and maximum TTL by environment type.
- Cap the number of environments per owner or pull request.
- Enforce quotas on compute, storage, IP addresses, and billable services.
- Track costs by tags and `environment_id`.
- Alert on environments nearing expiration and environments exceeding budget.
- Reclaim resources with baseline costs such as volumes, IPs, load balancers, and databases when no longer needed.
- Report overdue or ownerless environments.

An environment may have no compute left yet still incur costs from volumes, snapshots, IPs, logs, or managed services. Cleanup must therefore inspect all related resources, not just servers.

## 11. Example: Pull Request Preview Environment

Suppose each pull request for a web service needs a preview environment. The pipeline can use the pull request number as part of `environment_id`, such as `pr-482-web`. When the pull request opens or updates, the pipeline creates a separate environment; when the pull request closes or the TTL expires, the environment is reclaimed.

A deployment flow:

1. A pull request event triggers the pipeline.
2. The pipeline validates the request source, generates `environment_id` and `expires_at`.
3. IaC creates a dedicated resource group or project, network, compute, and endpoint using standardized modules.
4. The pipeline deploys the application artifact for the pull request commit.
5. Health and basic functional checks run before publishing the preview URL.
6. Inventory records owner, pull request, commit, `created_at`, `expires_at`, and Active status.
7. When the pull request closes, the pipeline marks Cleanup pending and starts reclamation.
8. Cleanup verifies scope, reclaims resources, credentials, and endpoints, then marks Deleted.
9. A scheduled job scans for leftover expired environments if the pull request close event was missed or the pipeline was interrupted.

Example metadata passed into IaC:

~~~hcl
module "preview_environment" {
  source = "../../modules/preview-environment"

  environment_id = var.environment_id
  owner          = var.owner
  created_at     = var.created_at
  expires_at     = var.expires_at
  source_ref     = var.pull_request_ref
}
~~~

When the pull request is updated, the pipeline can deploy a new application version into the same environment. TTL is renewed only per policy and recorded in inventory. When the pull request closes, cleanup triggers immediately rather than waiting for the next TTL cycle.

Preview environments should not use production secrets or broad access permissions. If a pull request comes from a fork or untrusted source, the pipeline must run with restricted credentials and isolated resources.

## 12. Temporary Environment Lifecycle Design Checklist

- Does every environment have a unique `environment_id` and clear owner?
- Are purpose, environment type, `created_at`, and `expires_at` recorded?
- Are default TTL, maximum TTL, and renewal conditions defined?
- Does the expiration timestamp stay stable across applies?
- Can every resource be mapped back to an environment or inventory?
- Are state and credentials isolated to the necessary scope?
- Does the environment use synthetic or approved data?
- Does the pipeline hold least privilege and avoid unnecessary production access?
- Does cleanup check owner, state, dependencies, and scope before destroy?
- Do data, snapshots, logs, and artifacts have separate retention policies?
- Are partially created environments, failed cleanups, and orphaned resources handled?
- Are cost reporting, expiration warnings, and periodic audits in place?

## Conclusion

Temporary environments must be managed as resources with a full lifecycle. TTL defines when they expire; metadata and inventory show who owns them, what purpose they serve, and what state they are in; automated cleanup releases infrastructure, access permissions, and data according to policy.

IaC enables consistent creation and reclamation of environments, yet workflows must protect state, verify dependencies, limit permissions, and confirm scope before deletion. With stable TTLs, clear ownership, centralized tracking, and recovery mechanisms for failed cleanups, teams can use temporary environments flexibly while controlling costs, security, and leftover resources.
