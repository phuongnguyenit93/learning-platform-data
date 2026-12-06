# Cleaning Up Test Resources and Controlling Incurred Costs

Infrastructure as Code (IaC) testing frequently requires provisioning real resources on cloud or target platforms to verify configurations, dependencies, access permissions, and deployment behavior. A single run may create virtual machines, databases, load balancers, volumes, IP addresses, logs, snapshots, or temporary application environments. Once tests finish, those resources must be decommissioned properly to avoid ongoing charges, retaining unnecessary data, or cluttering environments.

Cleanup is an integral phase of the test lifecycle, not an afterthought. A robust process must identify which resources belong to a test run, who owns them, when they expire, how they are deleted, how partial failures are handled, and which artifacts should be preserved as evidence. At the same time, it must protect shared and production resources from accidental deletion.

## 1. Why Clean Up Resources After Testing?

An IaC test can provision many types of resources with varying cost models:

- Compute instances, node pools, container clusters, or serverless services.
- Database instances, caches, message brokers, and storage volumes.
- Load balancers, NAT gateways, public IPs, firewalls, and network endpoints.
- Snapshots, backups, object versions, and log storage.
- DNS records, certificates, secrets, and supporting services.
- Auxiliary resources created implicitly by modules or providers.

Not all resources stop accruing charges when a test finishes. For example, stopping a virtual machine halts compute charges, yet attached volumes, static IP addresses, and snapshots continue billing. An idle load balancer or NAT gateway still incurs charges without traffic. A forgotten database continues running and storing data.

Leftover resources after testing can cause:

1. **Unnecessary costs:** resources billed by hours, capacity, requests, or bandwidth keep running.
2. **Security risks:** temporary endpoints, credentials, firewall rules, or test data remain exposed.
3. **Environment pollution:** stale resources skew future test results or cause name, quota, and IP conflicts.
4. **Configuration drift:** resources exist outside tracked state or source code.
5. **Poor traceability:** teams cannot tell which pipeline, user, or test run created a resource.
6. **Quota exhaustion:** old resources consume instance, IP, volume, or service limits needed by subsequent runs.

Proper cleanup gives test environments a clear lifecycle, makes costs accountable, and keeps test results repeatable.

## 2. Defining the Test Environment Lifecycle

Before creating resources, define why the test environment exists and when it must be decommissioned.

A typical lifecycle:

~~~mermaid
flowchart TD
    A["Create test request"] --> B["Assign run ID and owner"]
    B --> C["Provision via IaC"]
    C --> D["Run tests and collect evidence"]
    D --> E{"Keep environment?"}
    E -- "No" --> F["Generate cleanup plan"]
    E -- "Yes" --> G["Extend with TTL and approver"]
    G --> D
    F --> H["Review deletion scope"]
    H --> I["Destroy temporary resources"]
    I --> J["Check for leftover resources"]
    J --> K["Record costs and cleanup results"]
~~~

Test environments can be categorized as:

- **Ephemeral environments:** provisioned per pull request, commit, or pipeline run, then destroyed upon completion.
- **Scheduled test environments:** spun up on a schedule, tested periodically, and torn down after each session.
- **Shared test environments:** used by multiple people or pipelines; require booking schedules, permission boundaries, and reset procedures.
- **Long-lived staging environments:** persist longer for integration or acceptance testing; still require budgets, owners, and policies to purge unused resources.

Not every environment should be destroyed after every run. Shared or staging environments may persist, yet temporary resources created inside them still need dedicated lifecycle management.

## 3. Tagging Test Resources with Identifiers and Metadata

To clean up the right resources, you must be able to identify which run created each resource. Naming conventions and tags/labels tie resources back to pipelines, pull requests, owning teams, and expiration times.

A useful metadata schema includes:

| Field | Meaning | Example |
|---|---|---|
| project | Project or module | devops-iac-fundamentals |
| environment | Environment type | test |
| owner | Accountable team or person | platform-team |
| managed_by | Provisioning and management tool | terraform |
| test_run_id | Test run identifier | pr-482-run-03 |
| created_at | Creation timestamp | 2026-12-02T09:00:00Z |
| expires_at | Expiration timestamp | 2026-12-02T11:00:00Z |
| cost_center | Cost-bearing unit | engineering |
| repository | Source repository | infrastructure-repo |

Names and tags must follow platform conventions, length limits, and character constraints. Never put secrets, tokens, personal data, or sensitive information into tags.

Terraform example:

~~~hcl
locals {
  test_tags = {
    Project     = "devops-iac-fundamentals"
    Environment = "test"
    Owner       = "platform-team"
    ManagedBy   = "terraform"
    TestRunId   = var.test_run_id
    ExpiresAt   = var.expires_at
    CostCenter  = "engineering"
  }
}

resource "aws_instance" "test_runner" {
  ami           = var.test_ami_id
  instance_type = var.test_instance_type

  tags = merge(local.test_tags, {
    Name = "iac-test-runner"
  })
}
~~~

This example illustrates passing metadata to taggable resources. Different resources handle tagging differently; verify that modules propagate tags down to all child resources.

Tags do not delete resources automatically. They only supply metadata for humans, cost reports, or cleanup jobs to identify and handle resources. Automated reclamation requires a scheduler or expiration-enforcement tool.

## 4. Cleaning Up with Terraform Destroy

For resources tracked in Terraform state, use the destroy workflow to tear down all resources belonging to the current root module and state.

The **`terraform destroy`** command plans and executes deletion of Terraform-managed resources. In pipelines requiring explicit review, separate planning and execution:

~~~bash
terraform plan -destroy -out=cleanup.tfplan
terraform apply cleanup.tfplan
~~~

This saves the destroy plan for review prior to execution. Plan files can contain sensitive values, so protect artifacts, restrict access, and limit retention.

Understand the scope of destroy:

- Terraform manages only resources present in the current root module's state.
- Resources created manually or by external tools will not be destroyed.
- Resources in other states are not deleted just because they share a project.
- Data sources are not Terraform-managed resources subject to destroy.
- Resources with lifecycle guards or deletion protection can cause destroy plans to fail.
- Some resources may be retained by platform retention policies or mechanisms.

Thus, a successful destroy does not guarantee everything related to a test run is gone. Inspect out-of-state resources and intentionally retained items separately.

### Verifying the Right Workspace and Backend

Before running destroy, verify:

- You are in the right root module directory.
- The backend points to the exact state for the test run.
- The right workspace or environment is selected.
- Input variables and credentials belong to the test account.
- The state holds no production or shared resources.
- No concurrent pipeline is applying or destroying the same state.

Terraform workspaces create separate states within a single configuration/backend. Workspaces do not establish strong security boundaries between production and test. For environments with differing risk levels, isolate backends, accounts/projects, credentials, and permissions.

Never use **`terraform state rm`** as a resource cleanup shortcut. It detaches the resource from state without deleting it on the platform, creating orphan resources.

## 5. Cleaning Up After Partial Test Failures

An apply may provision several resources before failing on a subsequent step. For example, VPC, subnets, and security groups succeed, while a database fails due to quota. If cleanup runs only when tests pass, created resources are left behind.

Cleanup must run after every outcome:

- Tests pass.
- Tests fail.
- Validate or apply fails mid-run.
- Pipeline is canceled or times out.
- User manually aborts the job.
- Runner disconnects or is terminated.

A pipeline cleanup step can be placed in a `finally`-equivalent block or configured to run even when prior steps fail. However, runners can terminate abruptly or lose credentials before cleanup executes. Therefore, pair in-pipeline cleanup with a scheduled out-of-band cleanup job.

Pseudocode example:

~~~yaml
steps:
  - name: Provision test environment
    run: terraform apply -auto-approve

  - name: Run tests
    run: ./run-iac-tests.sh

  - name: Cleanup test environment
    if: always()
    run: terraform destroy -auto-approve
~~~

This illustrates running cleanup on all outcomes. Production-grade pipelines must still validate workspace/backend, preserve logs, and enforce destroy controls. Where important resources exist, avoid `-auto-approve` without reliable guards and isolation boundaries.

In CI, a safer pattern is generating a destroy plan, validating it against policies, and applying it with an identity scoped strictly to deleting resources for that run. Cleanup steps must reference the exact state and run identifier.

## 6. Building a Fallback Cleanup Job

Because in-pipeline cleanup can be skipped on runner crashes, maintain a scheduled job that locates and removes expired resources.

A fallback cleanup job (janitor) typically:

1. Queries resources tagged or labeled as test environments.
2. Reads `owner`, `test_run_id`, `created_at`, and `expires_at`.
3. Excludes production, shared, or explicitly retained resources.
4. Checks whether an active pipeline or user still holds a lease on the resource.
5. Sends warnings or waits through a grace period if required by policy.
6. Produces a dry-run report listing deletion candidates.
7. Deletes eligible resources using least-privilege credentials.
8. Logs successes, errors, and remaining resources.
9. Opens tickets or alerts for resources that failed cleanup.

Logic example:

~~~text
for each resource tagged Environment=test:
    if resource.expires_at is missing:
        report resource for owner review
    else if now > resource.expires_at:
        if resource is not protected or shared:
            if no active test_run owns resource:
                add resource to cleanup candidates
            else:
                defer cleanup
review candidate list
delete approved candidates
record result and notify owner
~~~

A janitor must never delete solely based on a broad tag like `Environment=test`. A test-tagged resource might be a shared environment or an active long-running test. Always check run IDs, expiration timestamps, active leases, and approved exceptions.

### TTL and Grace Periods

Time to Live (TTL) defines how long a resource is allowed to persist. For example, a pull-request environment might expire after a few hours unless extended.

A grace period is a buffer after expiration before deletion. It gives owners time to intervene if the janitor flags an environment still under active debugging or investigation.

Recommended practices:

- Warn owners before expiration.
- Support short, approved extensions.
- Run a dry-run before deleting.
- Apply a grace period for resources with unclear ownership.
- Maintain an allowlist for intentionally long-lived environments.
- Write logs and audit records for every deletion.

## 7. Detecting Orphan Resources Outside State

`terraform destroy` does not remove resources missing from the active state. After cleanup, scan for related resources that are no longer managed.

Common causes of orphan resources:

- Resources created manually during troubleshooting.
- Pipeline created resources but lost state or used the wrong workspace.
- Modules removed from code before resources were destroyed.
- Resources detached via state management commands.
- Auxiliary resources created by another tool.
- Cleanup job failed partway through deletion.

Orphans can be detected via tags, naming conventions, audit logs, cloud inventories, cost allocation reports, and creation-time queries.

Remediation workflow:

1. Determine whether the resource belongs to a test run.
2. Trace owner and origin via tags, audit logs, or pipeline metadata.
3. Verify no active system depends on the resource.
4. Decide whether to import it into state or delete it.
5. Generate a candidate list and review before decommissioning.
6. Delete using the appropriate tool.
7. Re-check dependencies and related resources.

Never delete a resource solely because its name includes `test`. Names can collide or be legacy remnants. Verify account, region, ID, owner, dependencies, and usage status first.

## 8. Controlling Costs Before Running Tests

Post-run cleanup is essential, yet designing tests upfront to minimize spend matters even more.

Measures:

- Pick the smallest instance, database, and storage tiers sufficient for test goals.
- Use lightweight images or fixtures instead of full production topologies where suitable.
- Cap replica counts and execution durations.
- Automatically shut down or decommission environments after deadlines.
- Avoid provisioning NAT gateways, load balancers, or dedicated databases unless tests require them.
- Use simulated services or local tests for logic not needing live cloud APIs.
- Use shared environments for tests that can run sequentially, while isolating data and permissions.
- Limit concurrency to prevent many expensive environments from spinning up simultaneously.
- Enforce quotas or service limits on test accounts.
- Estimate costs before running long-duration or load tests.

Do not replace every integration test with mocks. Live tests remain vital to verify providers, APIs, permissions, networking, and deployment behavior. Match the test layer to the question being answered so expensive infrastructure is provisioned only when warranted.

## 9. Tracking and Attributing Costs

Cloud billing typically aggregates by account, project, service, region, resource tag, or cost center. Without metadata on test resources, teams cannot tell which runs drive spend.

A cost-attribution workflow should:

- Require `owner`, `environment`, `project`, and `test_run_id` tags on taggable resources.
- Enable those tags in cost allocation reports.
- Track spend daily, weekly, or per budget cycle.
- Compare spend across pipelines, teams, and test types.
- Flag billable resources lacking an owner.
- Alert when test spend exceeds expected thresholds.
- Record environment lifetime and cleanup timestamp per run.

A budget alert notifies teams when spend or usage approaches or crosses a threshold. It is not automatically a hard spending cap and does not guarantee resources stop when hit. Pair budgets with quotas, policies, time limits, and cleanup automation.

A tracking dashboard can monitor:

| Metric | Meaning |
|---|---|
| Test environment count | Number of active test environments |
| Expired resource count | Number of resources past expiration |
| Orphan resource count | Resources lacking a known owner or state |
| Average environment lifetime | Mean duration environments remain live |
| Cleanup success rate | Percentage of cleanups completing successfully |
| Cleanup duration | Time from cleanup start to verified completion |
| Cost per test run | Average spend per test execution |
| Unallocated test cost | Spend with no attributed owner |

These metrics give visibility into test environment spend and expose broken cleanup pipelines.

## 10. Managing Concurrency Without Deleting Active Environments

Multiple pull requests or pipelines often spin up test environments simultaneously. If resource names, state, or tags do not distinguish runs, one cleanup job can delete another active test's resources.

Practices:

- Assign a unique `test_run_id` or deployment ID to each environment.
- Create dedicated state for each ephemeral environment.
- Never share workspaces or state across independent runs.
- Restrict cleanup permissions to the run's namespace, project, account, or tagged resource set.
- Check active leases or heartbeats to confirm whether an environment is still in use.
- Enable state locking whenever concurrent processes could touch the same state.
- Prevent janitors from deleting expired-TTL resources while an active lease holds.
- Ensure destroy jobs receive the exact state and variables of the provisioning run.

For example, if two pull requests both create an environment named `test`, without unique identifiers, the first PR's cleanup may destroy the second PR's resources. Environment names need unique components and correspondingly isolated state.

## 11. Protecting Shared and Production Resources

Cleanup jobs hold deletion privileges and therefore require strict permission scoping.

Safeguards:

- Use dedicated test accounts/projects whenever feasible.
- Separate cleanup credentials from production credentials.
- Enforce IAM/RBAC allowing deletion only on resources carrying test tags or within the run scope.
- Prohibit cleanup jobs from accessing production accounts or projects.
- Maintain allowlists/denylists for shared resources.
- Enforce policies blocking deletion of shared databases, backups, networks, or artifacts.
- Require approval for high-cost or stateful resources.
- Write audit logs for all destroy actions.
- Inspect destroy plans before execution.

Never rely solely on workspace names or environment variables to protect production. One misconfigured variable can select the wrong backend or account. Verify cloud identity, account ID, project, region, and state before permitting destroy.

For resources with deletion protection or `prevent_destroy`, require an explicit workflow to disable protection when truly warranted. Never automatically strip guards simply to prevent cleanup pipelines from failing.

## 12. Handling Backups, Snapshots, and Artifacts After Testing

Cleaning up a test environment does not necessarily mean deleting all evidence immediately. Certain outputs should be retained for failure investigation or reproduction.

Categorize items as:

- **Runtime resources:** VMs, clusters, test databases, and load balancers to decommission.
- **Test data:** database seeds, volumes, or objects to purge per data policies.
- **Snapshots/backups:** retain only if needed for debugging or comparison, with explicit retention and owner.
- **Test artifacts:** logs, plans, reports, images, and test results kept for a bounded retention window.
- **Secrets/credentials:** revoke or rotate once the environment is destroyed.
- **DNS/certificates/network rules:** inspect and remove if provisioned solely for the temporary environment.

If keeping snapshots for debugging, tag them with owner, `test_run_id`, expiration, and data classification. Snapshots accrue storage fees and may hold sensitive data. Never let test snapshots linger indefinitely simply because they sit outside the primary cleanup path.

## 13. Verifying Complete Cleanup

A destroy command returning success is an important signal, yet insufficient proof that all associated resources are gone.

Post-cleanup checks:

1. Terraform state contains no remaining ephemeral resources slated for deletion.
2. Cloud inventory shows no resources carrying the finished `test_run_id`, aside from intentionally retained items.
3. No leftover volumes, IPs, load balancers, NAT gateways, snapshots, or unretained logs remain.
4. No temporary DNS records, endpoints, or firewall rules persist.
5. Temporary credentials and secrets are revoked or expired.
6. No background jobs, runners, or controllers recreate deleted resources.
7. Cleanup logs record successes, failures, and skipped items clearly.
8. Projected spend stops or drops in the next billing cycle.

Some services delete asynchronously or lag in inventory updates. Wait per platform behavior before re-checking, and distinguish resources in `deleting` state from abandoned leftovers.

If resources persist, classify the cause: outside state, protected, lingering dependencies, API error, insufficient permissions, cleanup timeout, or asynchronous platform processing.

## 14. End-to-End Example: Per-Pull-Request Test Environment

Suppose each pull request provisions an isolated environment with a VPC, subnets, security groups, an application server, and a test database.

**On provisioning:**

1. Pipeline generates a unique `test_run_id`.
2. Creates dedicated state for the pull request.
3. Attaches `owner`, `environment`, `test_run_id`, and `expires_at` tags to resources.
4. Provisions via IaC modules and runs integration tests.
5. Archives plans, logs, and test results as retention-bound artifacts.

**On test completion:**

1. Pipeline creates a destroy plan against the pull request's state.
2. Verifies the plan includes only resources of that environment.
3. Runs cleanup using least-privilege credentials.
4. Queries cloud inventory by `test_run_id`.
5. Revokes temporary secrets and endpoints.
6. Records cleanup status and environment lifetime.

**When a pipeline is canceled:**

The pipeline may not execute its cleanup step. A scheduled janitor locates resources past `expires_at`, confirms no active lease or pipeline holds them, sends grace-period notices, and decommissions eligible resources.

~~~mermaid
flowchart TD
    A["Pull request opened"] --> B["Create test_run_id and dedicated state"]
    B --> C["Provision resources with TTL/tags"]
    C --> D["Integration tests"]
    D --> E{"Pipeline finishes normally?"}
    E -- "Yes" --> F["Destroy plan and review"]
    E -- "No / canceled" --> G["Resources await janitor"]
    F --> H["Cleanup and inventory check"]
    G --> I["TTL janitor checks lease/owner"]
    I --> H
    H --> J["Revoke secrets and record cost/cleanup report"]
~~~

This design pairs direct in-pipeline cleanup with a fallback mechanism. It lowers the risk of resources lingering after runner failures while enabling cost attribution per pull request.

## 15. Common Mistakes

**Cleaning up only when tests pass.** Failed or canceled pipelines can still leave provisioned resources behind. Cleanup must handle failure paths and be backed by a janitor.

**Assuming `terraform destroy` deletes every resource in a project.** Destroy handles only resources in the active state. Out-of-state resources require separate discovery and management.

**Using `state rm` to save time or bypass errors.** `state rm` only detaches state tracking; it does not delete cloud resources and creates orphans.

**Relying solely on `Environment=test` tags.** Broad tags do not distinguish runs, owners, or active usage. Always require unique IDs, TTLs, and lease checks.

**Deleting immediately at TTL expiration.** Environments may still be under active debugging or long tests. Use grace periods, owners, and extension rules.

**Using overly broad cleanup credentials.** Misconfigured cleanup jobs can hit shared or production resources. Isolate accounts and restrict IAM/RBAC.

**Assuming stopping instances stops all billing.** Storage, IPs, load balancers, snapshots, and auxiliary services continue accruing costs.

**Retaining snapshots and logs indefinitely.** Artifacts incur storage charges and may contain sensitive data. Enforce explicit retention.

**Ignoring out-of-state resources.** Manually created items or resources managed by external tools remain after destroy.

**Treating budget alerts as hard spending caps.** Budgets typically only alert; combine them with quotas, time limits, and automation to control spend.

## 16. Cleanup and Cost-Control Checklist

Before running tests:

- Does the environment have a clear purpose and owner?
- Does each run have a unique `test_run_id` and dedicated state?
- Do resources carry tags/labels, `created_at`, and `expires_at`?
- Are instance sizes, resource counts, and run durations capped?
- Are accounts/projects and credentials isolated from production?
- Which shared resources require allowlisting or destroy protection?
- Are cost estimates and concurrency limits established?

After testing:

- Does cleanup execute even when tests fail or are canceled?
- Is the destroy plan checked for the right state and scope?
- Are out-of-state resources scanned for?
- Are snapshots, volumes, IPs, load balancers, and logs handled per retention policies?
- Have temporary secrets and credentials been revoked?
- Is inventory verified after destroy?
- Are cleanup failures reported to owners and queued for janitor action?
- Are costs attributed by `test_run_id` or cost center?

Periodically:

- Are expired and orphan resource reports generated?
- Are cost-threshold alerts configured?
- Are cleanup permissions and audit logs reviewed?
- Are cleanup success rates and average lifetimes tracked?
- Are repeated TTL extensions audited?

Cleaning up test resources completes the IaC testing lifecycle. Combining dedicated state, per-run identifiers, TTLs, in-pipeline cleanup, fallback janitors, inventory verification, and cost attribution helps teams reclaim the right resources, protect active environments from accidental deletion, and control post-test costs.
