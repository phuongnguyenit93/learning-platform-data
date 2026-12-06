# Practicing Size or Image Changes and Inspecting Replacement Impact

Changing a server's size or image is one of the most common Terraform operations when scaling capacity, patching operating systems, or moving workloads to an approved image. However, not all changes carry the same impact. One attribute may update in place, while another forces Terraform to destroy the old resource and create a new resource (replacement). Replacements can cause downtime, change IP addresses, lose data on disks tied to the instance lifecycle, or require updating dependencies.

Terraform providers determine which attributes support updates and which require recreating the resource. Exact behavior depends on resource type, provider version, cloud APIs, and current configuration. Therefore, never infer impact solely from attribute names. Read the plan, verify create/destroy ordering, check storage persistence, and prepare rollout/rollback procedures before applying.

After completing this lesson, learners can:

- Distinguish in-place updates from replacements in Terraform plans.
- Assess impacts when changing instance type, machine size, or image ID.
- Understand the role of provider schemas and APIs in replacement decisions.
- Interpret `-/+`, `+/-`, `~`, and `known after apply` indicators.
- Use `create_before_destroy`, `prevent_destroy`, and `ignore_changes` purposefully.
- Separate compute lifecycles from persistent storage when data must be preserved.
- Plan backups, snapshots, migrations, and rollbacks.
- Inspect dependencies, IP/DNS, health checks, and capacity during replacement.
- Collect before/after evidence and verify post-apply state.

## 1. What Are In-Place Updates and Replacements?

Terraform compares configuration against state and information read from the provider to decide what actions to perform. For a given resource, changes are handled in two primary ways:

- **In-place update:** the provider calls an API to update attributes on the existing resource. Resource identity usually stays the same, though the service may still require a stop/start or experience brief disruption.
- **Replacement:** Terraform creates a new resource and removes the old one, or removes the old one before creating the new one. The resource ID typically changes; dependencies and data attached to the resource must be re-evaluated.

An in-place change does not mean zero downtime. For instance, changing machine size may require stopping the machine, altering virtual hardware settings, and starting it again. Conversely, a replacement does not necessarily cause downtime if the architecture supports parallel execution, health checks, and controlled traffic switching.

### Providers Determine Behavior Per Attribute

Terraform Core constructs plans based on provider schemas and logic. Providers may mark attributes as requiring replacement or perform updates via API. Cloud APIs also impose rules: some attributes are immutable after creation, some can change via stop/start, and some only allow scaling up without scaling down.

Therefore:

- Never conclude `instance_type` is always in-place or always replacement across all providers/resources.
- Never conclude an image change is always safe just because the plan shows a single resource.
- Check the exact resource type, provider version, and plan generated in the target environment.
- If a plan is unclear due to unknown values, clarify inputs and dependencies before approving.

## 2. Reading Action Indicators in a Terraform Plan

Common plan symbols:

| Symbol | General Meaning | What to Inspect |
| --- | --- | --- |
| `+` | Create new resource. | New resource ID, dependencies, and cost. |
| `~` | Update resource in place. | Which attributes change; whether stop/start or disruption occurs. |
| `-` | Destroy resource. | Data, dependencies, and service outage impact. |
| `-/+` | Destroy old resource then create new resource. | Whether service gap or data deletion occurs. |
| `+/-` | Create new resource first then destroy old resource. | Whether parallel run is possible; name/IP/quota conflicts. |
| `<=` | Read data source. | Whether provider-returned data changes resource inputs. |

Plans may also show attributes as `known after apply` when values are determined only after the provider executes the operation. If critical attributes like IDs, endpoints, or disk mappings are unknown, reviewers must understand why and whether that affects rollout ordering.

### Replacement Example

A plan might show:

```text
# aws_instance.application must be replaced
-/+ resource "aws_instance" "application" {
      ~ ami           = "ami-old" -> "ami-new" # forces replacement
      ~ id            = "i-old123" -> (known after apply)
        instance_type = "t3.small"
    }
```

This illustrates how a plan describes replacement; exact output depends on the provider and version. Reviewers must confirm whether the old resource is destroyed before the new one is ready and whether other resources reference the old instance ID.

### Read the Full Plan, Not Just the Summary Line

A summary like `1 to add, 0 to change, 1 to destroy` does not convey ordering or impact. Open every resource diff, examine changed attributes, the dependency graph, outputs, and dependent resources. A single replacement can ripple into load balancer targets, DNS records, IAM attachments, volume attachments, or autoscaling groups.

## 3. Changing Machine Size or Instance Type

Machine size determines CPU, memory, network throughput, or virtual hardware characteristics. Resizing usually aims to add capacity, handle load spikes, or cut costs. Impact depends on the cloud API and compute resource type.

AWS EC2 example:

```hcl
variable "instance_type" {
  description = "EC2 instance type for the application"
  type        = string
  default     = "t3.small"
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  tags = {
    Name        = "orders-application"
    Environment = var.environment
  }
}
```

When `instance_type` changes from `t3.small` to `t3.medium`, AWS may need the instance stopped to switch machine type and restarted. The provider may represent this as an in-place update. Yet on another resource type or platform, changing size may force replacement. Use the plan and provider documentation for your exact version to confirm.

### Factors to Check Before Resizing

- Is the new instance type available in the region/zone with sufficient quota?
- Is the CPU architecture compatible with the AMI, binaries, drivers, and licenses?
- Do memory/network capacities meet workload needs?
- Is a stop/start or maintenance window required?
- Does the instance use ephemeral instance store?
- Are there Elastic IP, ENI, placement group, or reservation constraints?
- Do autoscaling groups/launch templates need coordinated updates?
- Are health checks and application startup times appropriate?

### Changing Size in an Auto Scaling Group

If compute is managed via a launch template and Auto Scaling Group, updating the launch template affects new instances while existing instances may keep running the old configuration until an instance refresh or controlled replacement occurs.

Never assume changing a launch template alone has upgraded the whole fleet. Define rollout strategy, minimum healthy percentage, warm-up time, health checks, and rollback capabilities.

## 4. Changing Images or AMIs

Images contain the OS, base packages, agents, runtimes, and startup configuration. Changing images is usually a sensitive operation because it can replace existing instances with new ones.

Pinned AMI ID example:

```hcl
variable "ami_id" {
  description = "Tested and approved AMI"
  type        = string
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  tags = {
    Name        = "orders-application"
    Environment = var.environment
  }
}
```

When the AMI ID changes, `aws_instance` typically requires replacement because an instance's image cannot be swapped as an ordinary attribute after creation. The plan must clearly show old and new instances.

### Selecting Images via Data Source

Images can be looked up by owner, name, and filters:

```hcl
data "aws_ami" "approved" {
  most_recent = true
  owners      = [var.approved_ami_owner]

  filter {
    name   = "name"
    values = [var.ami_name_pattern]
  }

  filter {
    name   = "state"
    values = ["available"]
  }
}

resource "aws_instance" "application" {
  ami           = data.aws_ami.approved.id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}
```

With `most_recent = true`, the newest matching image can change between plans whenever a new image is published. This can trigger replacements even when HCL did not change. For production, use a promotion workflow for tested images and pin specific IDs or versions in release inputs.

### Pre-Replacement Image Checks

- Are the image owner/publisher trustworthy?
- Does the image match required architecture, OS, disk layout, and boot mode?
- Are management, monitoring, security, and backup agents included?
- Is user data/cloud-init compatible?
- Are package/runtime versions compatible with the application?
- Has the image been scanned and tested in staging?
- Can it boot, register services, and pass health checks?
- Do local data or instance configurations need migration?

## 5. Changing Storage and Separating Disks by Lifecycle

Compute resources and storage can have distinct lifecycles. Before changing an image or instance, identify where data resides:

- Root disks created alongside the instance.
- Data disks managed as independent resources.
- Instance stores or ephemeral disks tied to the machine lifecycle.
- Network file systems or managed database storage.
- Object storage and data outside the compute instance.

If critical data resides only on a root disk with `delete_on_termination = true`, replacement can delete the data when the old instance terminates. For data that must survive replacement, use independent storage or proper backup/restore mechanisms.

### Root EBS Volumes

Root block device configuration example:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  root_block_device {
    volume_type           = "gp3"
    volume_size           = 30
    encrypted             = true
    delete_on_termination = true
  }
}
```

With `delete_on_termination = true`, the root volume is deleted when the instance terminates per EC2 behavior. If the root disk must be preserved during instance replacement, configure retention appropriately while managing leftover volumes to avoid orphaned resources.

### Independent Data Volumes

For data that must survive instance replacement, manage an EBS volume separately:

```hcl
resource "aws_ebs_volume" "application_data" {
  availability_zone = var.availability_zone
  size              = var.data_volume_size_gb
  type              = "gp3"
  encrypted         = true

  tags = {
    Name        = "orders-application-data"
    Environment = var.environment
  }
}

resource "aws_volume_attachment" "application_data" {
  device_name = "/dev/sdf"
  volume_id   = aws_ebs_volume.application_data.id
  instance_id = aws_instance.application.id
}
```

When the instance is replaced in the same Availability Zone, the independent volume can detach from the old instance and attach to the new instance in proper dependency order. An EBS volume cannot attach across Availability Zones; changing zones typically requires snapshotting/copying and creating a new volume.

### Increasing Capacity Does Not Auto-Expand the Filesystem

Some volumes allow increasing size in place while disallowing direct decreases. After the cloud volume expands, OS partitions and filesystems may remain at the old size. Perform appropriate OS-level grow/resize steps, verify filesystem type, and take backups before operating.

Never conflate cloud volume resizing with filesystem resizing into a single assumption. A plan can show the volume changed size without proving the OS has utilized the extra capacity.

## 6. Reading Replacement Impact on Data and Dependencies

When a compute resource is replaced, objects referencing its ID may also need changes:

- Network interfaces and volume attachments.
- Load balancer target registrations.
- DNS records pointing to IPs/hostnames.
- Monitoring, backup, and security agents.
- IAM instance profiles or service registrations.
- Autoscaling groups or orchestration controllers.
- External systems storing instance IDs.

Some dependencies are expressed directly via HCL references; others live outside the graph and appear only in operational workflows. List both.

### Inspecting the Dependency Graph

Terraform builds the graph from references. For instance, `aws_volume_attachment.application_data` references both the volume and the instance, so Terraform knows the attachment depends on both resources. However, an external CMDB or service registry does not automatically appear in the graph without integration.

When planning instance replacement, check:

1. Which resources must be created first?
2. Which resources must be detached or deleted first?
3. Do any dependencies experience ID changes?
4. Do external consumers need updates?
5. Can old and new instances run in parallel?
6. Are quotas/IPs/volume capacity sufficient for temporary extra resources?

## 7. Using `create_before_destroy` When Parallel Execution Is Needed

The lifecycle meta-argument `create_before_destroy` directs Terraform to create the replacement resource before destroying the old one when the provider and dependency graph permit.

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  lifecycle {
    create_before_destroy = true
  }
}
```

This can reduce the service gap during replacement, though it does not create zero downtime by itself. The application still needs health checks, load balancers, target registration, and traffic-shifting workflows.

### Limitations of Create-Before-Destroy

- The new resource may fail to create if names or addresses must be unique.
- Quotas or capacity may be insufficient to run both resources.
- Static IPs, ENIs, or volume attachments may not allow simultaneous attachment.
- Downstream dependencies may need updates to point to the new resource.
- Terraform may propagate `create_before_destroy` to dependencies to maintain graph order.
- If the provider requires deleting the old resource first, this option cannot override API constraints.

Enable it only with a concrete operational plan. Inspect the plan to confirm Terraform executes the desired order, and verify the new resource is healthy before shifting traffic.

## 8. Using `prevent_destroy` to Protect Critical Resources

`prevent_destroy` makes Terraform error if a plan needs to destroy the resource while the lifecycle rule remains in configuration.

```hcl
resource "aws_ebs_volume" "critical_data" {
  availability_zone = var.availability_zone
  size              = 500
  type              = "gp3"
  encrypted         = true

  lifecycle {
    prevent_destroy = true
  }
}
```

This helps protect volumes or resources that must not be deleted in routine workflows. However, `prevent_destroy` is neither a backup nor a cloud IAM lock. It is purely a guardrail in Terraform configuration.

If you delete the resource block entirely from configuration, the lifecycle rule disappears as well; Terraform can then plan destroying the resource. Therefore, combine it with restricted cloud permissions, backups, retention policies, and mandatory reviews.

`prevent_destroy` can also block replacements because replacement involves destroying the old resource. When a protected resource must be replaced, follow a clear migration/exception process rather than stripping the guardrail casually.

## 9. Using `ignore_changes` Selectively

`ignore_changes` instructs Terraform to ignore diffs on specified attributes during updates. It suits cases where another system is authorized to manage an attribute after resource creation.

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    ignore_changes = [tags["LastPatchedBy"]]
  }
}
```

This example ignores changes to a tag written by a patch management system. Use it only when ownership of the tag is clearly established.

Avoid using `ignore_changes = all` or ignoring `ami`/`instance_type` just to suppress replacements in a plan. Doing so hides outdated images, non-compliant compute configurations, or drift needing attention. If another system manages an attribute, document the owner, rationale, scope, and audit method.

## 10. Distinguishing Attribute Changes from Resource Address Changes

Replacements triggered by attribute changes differ from changing a Terraform address. Renaming a resource block or changing `count`/`for_each` structures can make Terraform interpret the old resource as deleted and a new one as created even though the remote object does not need changing.

Renaming example:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

Changed to:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

If only the address changes and resource identity must be preserved, use an appropriate `moved` block:

```hcl
moved {
  from = aws_instance.app
  to   = aws_instance.application
}
```

A `moved` block tells Terraform to remap state from the old address to the new address. It does not change images or sizes and does not replace resource migration procedures. After changing addresses, inspect the plan to verify no unintended destroy/create occurs.

## 11. Pinning Images and Managing Promotion Workflows

A data source picking the latest image can alter plan results whenever a new image is published. While helpful in auto-updating environments, it can trigger production replacements at unexpected times.

A controlled promotion workflow:

1. Build the image in a dedicated pipeline.
2. Scan the image and run security tests.
3. Deploy the image to dev.
4. Run integration/acceptance tests.
5. Promote the exact same image ID/version to staging.
6. Verify health, performance, and compatibility.
7. Pass the concrete image ID as input to production Terraform.
8. Generate a plan and review replacements.
9. Apply within an appropriate maintenance/release window.
10. Retain the old image for the approved rollback period.

Do not let production automatically pull `most_recent` if teams need exact control over when image changes happen. If dynamic image lookup is used, insert a promotion step that pins the concrete ID prior to production planning.

## 12. Backups and Snapshots Before Replacement

Before changing an image or compute resource, confirm which data must survive after the old instance terminates.

Backup checklist:

- Identify root disks, data disks, and ephemeral storage.
- Confirm the latest backups/snapshots and retention.
- Verify snapshots are completed and restorable.
- For databases, use engine-consistent backup/replication mechanisms.
- If filesystems have active writes, consider quiescing/freezing or application-consistent backups.
- Confirm KMS keys remain available and restore permissions are valid.
- Define RPO/RTO and recovery owners.
- Check snapshot costs and restore durations.

Crash-consistent snapshots do not necessarily equate to application-consistent backups. Workloads writing data continuously require application- or database-consistent procedures.

### Never Treat Snapshot Existence as Proof of Restorability

An existing snapshot only proves the snapshot job ran. Test restore procedures periodically in test environments, verifying both data and recovery time.

## 13. Blue/Green and Rolling Replacement

If a workload requires high availability, use blue/green or rolling update strategies rather than replacing a single instance in place.

### Blue/Green

- Blue is the currently serving instance group.
- Green is the new instance group running the tested image/size.
- Green is provisioned and health-checked before receiving traffic.
- Traffic switches via load balancer/DNS/service discovery.
- Monitor errors and latency after switching.
- Delete Blue only after stability criteria and rollback window pass.

### Rolling Update

Replace slices of the fleet while keeping a healthy capacity percentage throughout. With Auto Scaling Groups, instance refresh rolls out new launch template versions by batch and health criteria.

Terraform manages desired configuration and some rollout settings. Autoscaling/orchestration systems replace instances per their policies. Clarify who owns the lifecycle: Terraform, ASG instance refresh, or a deployment controller.

## 14. Checking Impact on IP, DNS, and Service Identity

Replacement can generate a new instance ID and private IP. If clients connect directly to the old IP or external systems cache the instance ID, replacement can cause outages even when the new instance is healthy.

Before applying, check:

- Does the workload rely on DNS/service discovery rather than hardcoded IPs?
- Is an Elastic IP preserved and re-associable to the new instance?
- Can ENIs detach/attach within the right Availability Zone and dependency order?
- Does load balancer target registration update automatically?
- Do health checks allow enough startup time?
- Do certificates, IAM identities, or host registrations depend on instance ID?
- Do monitoring/backup agents re-register after machine replacement?

When stable endpoints are needed, use load balancers, DNS records, or network identities decoupled from the instance lifecycle.

## 15. Plan Generation and Review Workflow

Before creating a plan, verify workspace, backend, provider identity, Terraform version, and provider lock file. Then generate and save the plan for review.

```bash
terraform fmt -check
terraform validate
terraform plan -out=compute-change.tfplan
terraform show -no-color compute-change.tfplan
```

These commands illustrate the workflow; do not run commands solely while reading the lesson. In HCP Terraform/Enterprise, plans can be reviewed in the run UI or API per workspace workflow.

### Plan Review Table

| Question | Evidence to Inspect |
| --- | --- |
| Which image is used? | Old and new AMI/image IDs, owner, and version. |
| What sizes change? | Instance type, CPU/memory, or capacity attributes. |
| Update or replacement? | Resource action and attribute causing replacement. |
| What is the replacement order? | `-/+`, `+/-`, dependency graph, and lifecycle settings. |
| Are disks deleted? | Root block device, `delete_on_termination`, volume resources. |
| Do endpoints change? | Instance ID, private/public IPs, DNS, ENIs, and load balancers. |
| Is capacity sufficient? | Quotas, subnet IPs, AZ capacity, and volume limits. |
| Are there unknown values? | `known after apply`, data sources, and dependencies. |
| Is rollback feasible? | Old image, snapshots, capacity, and traffic switches. |

### Cases Requiring Investigation and Stop

- The plan deletes a volume containing critical data.
- AMI/image owner or version is unapproved.
- Unexpected replacements appear.
- Old and new instances cannot coexist due to names, IPs, or quotas.
- Dependent resources still point to old IDs.
- The plan modifies resources outside intended scope.
- State/backend/workspace points to the wrong environment.
- Adequate backups or rollback paths do not exist for data.

## 16. Executing Apply and Monitoring Rollout

After plan review, apply the exact approved plan following workspace procedures.

Before apply:

- Confirm the plan is not stale.
- Confirm no other run is applying to the same state.
- Confirm approvals, change window, and owner.
- Confirm backups/snapshots are complete.
- Confirm quotas/capacity and network dependencies.
- Confirm rollback artifacts and the old image remain available.

During apply:

- Track which resources are being created, updated, detached, or deleted.
- Watch for provider diagnostics.
- Monitor health checks and service metrics.
- Avoid manual interventions on Terraform-managed resources outside an incident runbook.
- If an error occurs midway, determine remote and state status before retrying.

After apply:

- Verify new resource IDs and expected attributes.
- Verify data volumes attached and mounted properly.
- Verify services are healthy and endpoints respond accurately.
- Verify monitoring, backup, and security agents are active.
- Run a follow-up plan to detect unintended diffs.
- Record run ID, commit, plan, and verification results.

## 17. Verifying Compute After Replacement

Control-plane checks:

- Is the instance/VM in `running`/`ready` state?
- Are image ID and instance type correct?
- Are security groups, subnet, ENI, and IAM identity correct?
- Do root/data volumes match expected size, type, and encryption?
- Does the instance profile/managed identity work?
- Do tags and metadata reflect environment/owner?

Data-plane/application checks:

- Boot and cloud-init completed.
- Agents/monitoring/security tooling registered.
- Service processes are running and listening on expected ports.
- Health checks pass from load balancer or service monitor.
- Synthetic transactions or smoke tests succeed.
- Error rates, latency, and saturation stay within thresholds.
- Clients connect through expected DNS/service endpoints.

Never rely solely on `running` status. A running VM may still fail to start the application, mount disks, or register services.

## 18. Verifying Storage and Data After Changes

For each critical volume, verify:

- Volume ID is accurate and was not unexpectedly replaced.
- Size, type, IOPS/throughput, and encryption are correct.
- Snapshots/backups remain accessible.
- The volume attached to the new instance with the right device mapping.
- The filesystem mounted properly with expected permissions.
- OS-reported capacity matches the cloud volume after filesystem expansion.
- Application read/write tests succeed.
- No orphaned old volumes or unmanaged new volumes remain.

### Checking Data Integrity

For critical data, apply checksums, database consistency checks, or appropriate application-level validations. A successfully attached volume does not prove data is uncorrupted or the application points to the correct data directory.

## 19. Rollback When a New Image or Size Fails

Rollback strategy depends on change type:

| Change | Typical Rollback Approach | Risks to Watch |
| --- | --- | --- |
| Image replacement | Redeploy old image ID or shift traffic back to old group. | Old image must still exist and remain compatible with new data. |
| Instance size update | Revert to old instance type and apply a new plan. | May require stop/start and prior capacity may be unavailable. |
| Data volume increase | Usually cannot shrink in place; keep larger size or restore/migrate to a new volume. | Do not try to shrink directly if API does not support it. |
| Volume replacement | Restore snapshot to a new volume, verify data, then attach. | Check AZ, encryption key, and downtime. |
| Fleet rollout | Halt rollout and route traffic back to old version. | Maintain capacity and health of the old group. |

Not every change has a symmetrical rollback. For example, an expanded volume may not be shrinkable. In such cases, rollback may keep the larger volume, or create a new volume from a snapshot if reverting to the prior state is mandatory.

### Do Not Roll Back Simply by Restoring Old State

Restoring old Terraform state does not revert images, instances, volumes, or remote data. Restoring state can mislead Terraform about current resource identities. Prefer reverting HCL to a safe configuration, generating a new plan, and reconciling state with remote infrastructure.

## 20. Drift and Changes Outside Terraform

Compute/storage can be modified via console, autoscaling controllers, patch managers, or backup systems. When remote state differs from configuration, Terraform plans may propose updates or replacements.

Before applying a plan that fixes drift:

1. Identify the actor and reason from audit logs if available.
2. Confirm whether the change was legitimate or violated policy.
3. Evaluate data and service impact.
4. Update HCL if the change is accepted.
5. If reverting is needed, generate a plan and obtain approval.
6. Confirm no external controller continues overwriting attributes.

For example, an Auto Scaling Group may replace instances outside Terraform based on desired capacity. Terraform should manage the launch template and ASG configuration; avoid managing ephemeral individual instances directly when another controller owns instance lifecycles.

## 21. Testing Image/Size Changes

Testing should separate configuration logic tests from integration tests on real cloud infrastructure.

### Terraform Test/Plan Assertions

You can assert inputs passed to resources:

```hcl
run "uses_approved_compute_size" {
  command = plan

  variables {
    instance_type = "t3.medium"
    ami_id        = "ami-test-approved"
  }

  assert {
    condition     = aws_instance.application.instance_type == "t3.medium"
    error_message = "Application must use the tested instance type provided."
  }

  assert {
    condition     = aws_instance.application.ami == "ami-test-approved"
    error_message = "Application must use the approved image ID."
  }
}
```

This assertion validates intended configuration. It does not prove whether the provider updates in place or replaces across all versions; verify that behavior in plans with pinned provider versions.

### Integration Tests

In an isolated test account/project, test:

- Launching instances from the new image.
- Changing instance size and confirming stop/start or replacement behavior.
- Attaching independent data volumes to new instances.
- Verifying data survives replacement.
- Checking health checks and endpoint switching.
- Testing rollback to old image/size.

Never run integration apply tests against production. Use isolated fixtures, quotas, and cleanup; identify beforehand which resources will be created/deleted.

## 22. Evidence to Retain

A thorough change record helps others understand how resources changed and how data was protected.

| Category | Evidence |
| --- | --- |
| Change scope | Ticket, owner, environment, workspace, and purpose. |
| Source | Commit SHA, image ID/version, and provider lock version. |
| Before state | Instance ID, type, image, volume IDs, size, and attachment mappings. |
| Plan | Action summary, attributes causing replacement, create/destroy ordering, and saved plan reference. |
| Backup | Snapshot/backup ID, timestamp, and validation results. |
| Approval | Reviewer, approver, change window, and decision. |
| Apply | Run ID, actor, timestamps, and diagnostics. |
| After state | Resource IDs, image/size, volume attachments, IP/DNS, and service health. |
| Data verification | Mounts, checksums/database checks, or application tests. |
| Rollback readiness | Old image, snapshots, traffic switches, and owner. |

Never put credentials, raw state, or plans with sensitive values into public tickets. Store evidence in systems with proper access controls.

## 23. Common Issues and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Image change triggers instance replacement | Image ID requires creating a new instance. | Review replacement, back up disks, and plan rollout strategy. |
| Size change disrupts service | Provider/API requires stop/start or workload cannot tolerate restart. | Use maintenance window, health checks, and standby capacity. |
| Replacement loses data | Data lived on root/ephemeral disk deleted with instance. | Separate data volumes, back up/snapshot, and verify retention. |
| Volume size grew but OS still shows old size | Partition/filesystem not yet expanded. | Run OS-level grow/resize per filesystem and verify afterward. |
| `create_before_destroy` fails creating new resource | Unique name, quota, IP, or attachment constraints. | Design new naming/identity or roll out via fleet/load balancer. |
| `prevent_destroy` blocks plan | Replacement requires destroying old resource. | Follow reviewed migration/exception process; do not strip guardrails lightly. |
| Plan keeps old image even after new image published | Data source filter/cache/refresh or pinned old ID input. | Inspect data source, filters, and actual image ID value. |
| Plan swaps images automatically across runs | Using `most_recent` while image catalog updates. | Promote and pin release image ID/version. |
| New instance healthy yet traffic hits old instance | Target registration/DNS/endpoint not updated. | Inspect load balancer, service discovery, and TTLs. |
| Old volume lingers after replacement | Retention or delete-on-termination left volume behind. | Reconcile ownership, backups, and cleanup per policy. |
| Restoring state causes plan to destroy resources | State no longer matches current remote resources. | Reconcile HCL/state and generate a new plan; do not use state restore as default rollback. |

## 24. End-to-End Practice Workflow

1. **Define objective:** resize, swap image, expand storage, or replace compute resource.
2. **Identify owners:** workspace, account, region, resource address, and service owner.
3. **Collect baseline:** instance/image/size, volume IDs, IP/DNS, health, and dependencies.
4. **Assess data:** root disk, data disks, ephemeral storage, backups, and RPO/RTO.
5. **Prepare inputs:** pin image version and pick tested size.
6. **Run static checks/tests:** format, validate, and plan assertions.
7. **Generate plan:** read actions, ForceNew/replacements, create/destroy ordering, and dependency changes.
8. **Evaluate rollout:** downtime, quotas, IPs, health checks, traffic switching, and maintenance window.
9. **Back up:** create snapshots/backups and verify restorability.
10. **Review/approve:** compute owner, storage owner, and platform/security review based on risk.
11. **Apply:** execute the reviewed plan and monitor the run.
12. **Verify compute:** image, size, ID, networking, IAM, and service health.
13. **Verify storage:** volumes, encryption, mounts, filesystems, and data integrity.
14. **Verify traffic:** DNS, load balancer, endpoints, and application smoke tests.
15. **Post-apply plan:** confirm no unintended diffs remain.
16. **Store evidence:** commit, plan, backups, approvals, run ID, and test results.
17. **Monitor:** metrics, error rates, capacity, and drift post-change.

## 25. Pre- and Post-Replacement Review Checklist

**Compute and Image**

- Is the image ID/version approved and pinned?
- Are architecture, OS, agents, and packages compatible?
- Does the new size have quota/capacity in the region/AZ?
- Do provider version and plan clearly show in-place vs. replacement?
- Is a stop/start or maintenance window needed?

**Storage and Data**

- Does data reside on root, data, or ephemeral disks?
- Does `delete_on_termination` match retention requirements?
- Are volumes separated from instance lifecycles when needed?
- Have snapshots/backups completed and been verified restorable?
- Does the filesystem need growing after a volume size increase?
- Has data integrity been checked after attach/restore?

**Dependencies and Availability**

- Which resources reference the old instance ID?
- Do IPs, ENIs, DNS, or load balancer targets change?
- Can old/new resources run in parallel?
- Is `create_before_destroy` feasible with naming, quotas, and attachments?
- Does `prevent_destroy` block planned migrations?
- Are health checks, traffic switching, and rollback criteria explicit?

**Plan and Evidence**

- Are workspace, account, region, and commit correct?
- Does the plan contain unexpected replacements or destroys?
- Is the saved plan protected and non-stale?
- Are approvals, backups, run ID, and after-state evidence stored?
- Is the post-apply plan clean?

## Conclusion

Changing machine size, image, or storage can result in either an in-place update or a replacement depending on the resource, provider, and cloud API. The Terraform plan is essential evidence to determine actions, attributes triggering replacement, and create/destroy ordering; reviewers must also evaluate downtime, dependencies, IP/DNS, and data lifecycles. Separate persistent storage from compute when data must be kept, take backups before risky operations, use lifecycle meta-arguments deliberately, and verify services and data after applying. A change is complete only when new compute is healthy, data is preserved, traffic flows properly, and evidence is traceable.
