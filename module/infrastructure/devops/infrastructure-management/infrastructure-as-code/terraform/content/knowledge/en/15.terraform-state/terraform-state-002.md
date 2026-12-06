# Distinguishing state, configuration, and infrastructure backups

Terraform manages infrastructure by combining declarative configuration, state, and information read from the target system. These three concepts are closely related but are not interchangeable. HCL files describe the desired state; state records how Terraform maps resource addresses to real-world objects; and infrastructure backups protect data and services against failures. Confusing them can prevent a team from recovering resources or data during an incident.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, state is the central component Terraform uses to track resources, generate plans, and execute changes safely. This lesson helps distinguish configuration, state, state backups, and infrastructure data backups, while presenting how to protect, inspect, and restore each type of data for its proper purpose.

## Objectives

After this lesson, learners can:

- Distinguish HCL configuration, Terraform state, saved plans, and infrastructure data backups.
- Explain how state links resource addresses to provider-managed objects.
- Identify sensitive data that may reside in state and plans.
- Choose an appropriate backend, versioning, locking, and access control to protect state.
- Create and verify state backups following a controlled procedure.
- Handle lost state, corrupted state, or drift scenarios without unintentionally creating or deleting resources.
- Build a backup and restore-testing strategy for both state and infrastructure data.

## 1. Three components with distinct roles

A Terraform system typically involves at least three layers of data:

1. **Configuration:** `.tf` files, modules, variable definitions, and required inputs describing the desired infrastructure.
2. **State:** data Terraform stores to remember managed resource instances, target system identifiers, and metadata needed for subsequent runs.
3. **Backup:** a copy that can be used to restore a specific type of data. State backups protect state; infrastructure backups protect data or services such as databases, volumes, and object storage.

A saved plan is another type of artifact: it records the planned actions computed at a specific point in time. A plan file is not a backup of configuration, state, or target system data.

| Component | Question answered | Example |
| --- | --- | --- |
| Configuration | How should infrastructure be described and managed? | `main.tf`, `variables.tf`, module source, `terraform.tfvars` without secrets. |
| State | Which address is Terraform linking to which real-world resource? | `terraform.tfstate` or state in a remote backend. |
| State backup | To what point in time can Terraform's management record be restored? | A state object snapshot/version or a securely stored state file. |
| Infrastructure/data backup | How can actual data and services be restored? | Database snapshot, volume snapshot, object versioning, platform backup. |
| Saved plan | What actions did Terraform expect to perform at planning time? | `review.tfplan`. |

No single file contains everything—configuration, state, credentials, change history, and application data—needed to restore an entire environment.

## 2. Terraform configuration describes desired state

Configuration is the source of truth the team develops and reviews in Git. It declares providers, resources, data sources, modules, variables, outputs, and related rules.

For example:

```hcl
terraform {
  required_version = ">= 1.4.0"

  required_providers {
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}

variable "service_name" {
  type    = string
  default = "orders-api"
}

resource "terraform_data" "service" {
  input = {
    name = var.service_name
    port = 8080
  }
}

output "service_name" {
  value = terraform_data.service.output.name
}
```

HCL files express management intent. They do not automatically remember every ID assigned by a provider, do not store the full history of changes outside Terraform, and do not contain copies of application data inside resources.

To reproduce a run, in addition to `.tf` files, a team may need:

- A compatible Terraform CLI version.
- `.terraform.lock.hcl` to record selected provider versions and checksums.
- Pinned module sources or module versions.
- Environment-specific input values, stored and supplied under appropriate policies.
- Backend configuration and authentication credentials supplied securely from the execution environment.

Do not commit secrets or credentials to Git just to make a configuration runnable again. Use a secret manager, environment variables, or the CI/CD platform's identity mechanisms.

## 3. What does Terraform state store?

State is the data Terraform uses to track managed resources. For each resource instance, state typically contains:

- The resource address in configuration, including module path, `count` index, or `for_each` key if applicable.
- The resource type and provider used to manage it.
- Identifiers from the target system, such as ID, ARN, or resource name.
- Attributes read or stored by the provider in the state schema.
- Internal metadata used for refresh, dependencies, and instance management.
- Root module outputs and state format/version information.

For example, state may link a Terraform address to a resource ID:

```text
Address in configuration:
  aws_instance.application

Identifier from target system:
  i-0123456789abcdef0

Some recorded attributes:
  instance_type = "t3.small"
  subnet_id     = "subnet-0123abcd"
  availability_zone = "ap-southeast-1a"
```

This is an illustrative example of the association, not the complete JSON structure of a state file. The actual state structure is managed by Terraform and may vary across format versions.

State is not a full copy of a cloud API or database. It stores the information Terraform needs to manage resources, but it does not contain the entire contents of volumes, databases, object storage, or servers. If a bucket holds millions of objects, state typically tracks only the bucket resource and some of its attributes, not a backup of each object.

## 4. Why does Terraform need state?

With only HCL configuration, Terraform cannot always know which resource in the cloud corresponds to each resource block. State maintains the link between configuration addresses and real-world object identifiers.

State helps Terraform:

- Identify which resource instances have already been created and are under management.
- Compare attributes in configuration with state and provider-refreshed data.
- Build the dependency graph and determine operation ordering.
- Detect resources that need to be created, updated, replaced, or deleted.
- Store outputs and metadata needed across runs.

For example, the configuration has `aws_instance.application` and state links that address to ID `i-0123456789abcdef0`. When running plan, the provider can read the instance by this ID to compare actual status against the configuration.

If state is lost while the instance still exists, Terraform may no longer know which address that resource belongs to. If apply is run from an empty state, Terraform may propose creating a new resource or run into name/identifier conflicts. This is why state must be protected and an import/recovery procedure must exist.

## 5. State differs from configuration and actual status

The three sources of information may not be completely identical:

| Source | Content | Who updates it? |
| --- | --- | --- |
| HCL configuration | Desired values declared by the team | Developers/reviewers via configuration changes. |
| Terraform state | Values and identifiers currently recorded by Terraform | Terraform during refresh, apply, or controlled state operations. |
| Actual status | Values currently existing on the target platform | Provider/API, controllers, operators, or other systems. |

When running plan, Terraform typically refreshes data from the provider and compares it with the configuration. If external changes exist, plan can detect drift and propose actions to bring the resource back to the configuration. Some attributes can be intentionally ignored using `ignore_changes`, in which case Terraform will not attempt to reconcile differences on those specified attributes during normal updates.

For example:

- HCL declares `desired_capacity = 3`.
- An autoscaler increases actual capacity to `5`.
- The provider reads the actual value during refresh.
- If the attribute is managed normally by Terraform, plan may propose returning it to `3`.
- If ownership is delegated to the autoscaler and `desired_capacity` is ignored, Terraform does not try to overwrite that value during a normal update plan.

State can be updated to match values read by the provider after a refresh. Therefore, state should not be viewed as an immutable copy of HCL or as the sole source of truth for the target system.

## 6. State is not an infrastructure data backup

This is a dangerous misconception: backing up `terraform.tfstate` does not mean you have backed up databases, files, objects, or server contents.

For example, the state of a database resource may contain:

- Database instance identifier.
- Engine, version, and capacity configuration.
- Endpoint or connection attributes.
- Metadata and some information stored by the provider.

However, state does not back up tables, transactions, records, or data files inside the database. If the database is deleted or data is corrupted, restoring an old state does not recover the records.

Similarly:

- Object storage state does not contain a copy of every object in the bucket.
- Block volume state does not contain a snapshot of the filesystem inside the volume.
- VM state does not contain a full disk copy or application data.
- Kubernetes deployment state does not back up persistent volume data.

Data backups must be designed per service: database backups/snapshots, volume snapshots, object versioning/replication, backup agents, or dedicated backup mechanisms. Retention, encryption, access permissions, and recovery objectives (RTO/RPO) must be defined according to system requirements.

## 7. Distinguishing state backup from infrastructure backup

The two types of backups protect different goals:

| Criterion | State backup | Infrastructure/data backup |
| --- | --- | --- |
| Goal | Restore Terraform's management relationship. | Restore real-world resources, data, or services. |
| Content | State snapshot or state version. | Database dump/snapshot, volume, object, file, or service configuration. |
| What it restores | Terraform resumes recognizing resources by recorded addresses and IDs. | Applications and data return to a recovery point. |
| What it does not protect | Does not restore application data contents. | Does not automatically restore Terraform address-to-resource mappings. |
| Testing | Pull/restore state in an isolated workflow, verify plan and mappings. | Perform an actual restore, verify integrity and application behavior. |

A production system needs both. After restoring a database snapshot, an accurate state may still be needed for Terraform to continue managing the database resource. Conversely, restoring state does not mean database data is recovered.

## 8. Local state and remote backend

With the local backend, Terraform typically stores state in the `terraform.tfstate` file in the working directory. This approach is simple for personal labs but difficult to coordinate when multiple people or pipelines manage an environment together.

A remote backend stores state in a remote service. For example, you can use Terraform Cloud/HCP Terraform or a storage backend supported by Terraform such as S3, Azure Blob Storage, or GCS depending on the platform and configuration.

A remote backend helps teams:

- Share a centrally managed state.
- Apply access controls at the workspace, bucket, or service level.
- Use state locking if supported by the backend.
- Combine versioning or state history to recover when needed.
- Reduce the risk of each person working against a different local state copy.

Illustrative S3 backend configuration example:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "platform/dev/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

The backend must be configured according to the Terraform version and features the backend supports. The example above assumes the Terraform/AWS backend version supports S3 lockfile; if using another locking mechanism, follow the documentation for the corresponding version. Do not put access keys or secrets directly in the backend block.

## 9. What do locking and versioning protect?

State locking and state versioning are often confused as the same mechanism, but their goals differ:

- **Locking:** prevents multiple processes from writing to state simultaneously when supported by the backend. It reduces the risk of race conditions or state overwrites.
- **Versioning:** retains previous state versions so a version can be inspected or restored when needed.
- **Encryption:** protects state contents at rest or in transit according to backend capabilities.
- **Access control:** restricts which identities can read, write, delete, or restore state.

Locking does not create backups. Versioning does not by itself prevent two writers from running concurrently if the backend lacks locking. Encryption does not replace access control.

A secure remote backend should have:

1. Encryption at rest and in transit.
2. Least-privilege access for users and CI/CD.
3. Supported locking or concurrency control mechanisms.
4. Versioning/snapshots with appropriate retention.
5. Audit logs for read, write, delete, and restore operations.
6. A process for restore testing and post-recovery state verification.

## 10. Creating controlled state backups

With an appropriate backend and permissions, `terraform state pull` outputs the current state to stdout. You can save the output to a backup file:

```bash
terraform state pull > terraform-state-backup.json
```

This command reads the state of the currently selected backend/workspace. Before running it, confirm the right root module, backend, and workspace. The generated file contains complete state data and must be protected like a secret.

A backup procedure should include:

1. Confirm workspace, backend, and environment.
2. Verify no apply or state operation is running concurrently.
3. Use the backend's locking/concurrency mechanism per team procedures.
4. Export or create a state snapshot.
5. Store the backup in an encrypted repository/vault with restricted access and defined retention.
6. Record the timestamp, workspace, backend, Terraform version, and operator.
7. Verify the backup file is readable without exposing sensitive contents in logs.

If the backend has built-in versioning or snapshots, prioritize the backend's official mechanism and record metadata about the version to restore. Manual backups are an additional layer of protection, not the sole method.

## 11. Inspecting and reading state safely

Useful commands:

```bash
# List managed resource addresses
terraform state list

# View a specific resource instance
terraform state show 'aws_instance.application'

# Export the current state
terraform state pull

# View overall state in a human-readable format
terraform show
```

`terraform state pull` can output the entire state as JSON. Do not print state to CI logs or share it verbatim in tickets/chats. When you only need to inspect one resource, use `terraform state show` to narrow the displayed scope, though the output may still contain sensitive information.

The `sensitive = true` attribute in variables or outputs mainly masks values in certain CLI outputs. It does not encrypt state and does not remove values from the state file or saved plans. Protect state in the backend and in every downloaded copy.

## 12. Recovering state when lost or corrupted

When state is lost, miswritten, or unreadable, do not immediately run `apply` from an empty state. Stop pipelines that may write to state and verify the exact backend/workspace first.

General handling procedure:

1. **Stop writers:** pause pipelines and apply/state operations to prevent further changes.
2. **Confirm scope:** check the affected workspace, backend, key/path, and environment.
3. **Create a copy of current state:** if state is still readable, save a snapshot of the current status before making fixes.
4. **Select recovery source:** identify the state backup or backend version corresponding to the last known-good point.
5. **Restore via backend mechanism:** use the backend's restore/versioning feature or an approved state procedure; avoid direct overwrites without checking lineage/serial and locking.
6. **Verify mappings:** check whether resource addresses and IDs still correspond to real-world resources.
7. **Generate a plan:** run plan in the proper workspace and review all unusual creates, updates, destroys, or replacements.
8. **Re-enable writers:** resume CI/CD only after state and plan are verified.

Do not blindly restore an old state. Resources may have been created, deleted, or modified after the backup timestamp. An old state can cause Terraform to fail to recognize new resources or propose dangerous actions.

### When resources still exist but state is lost

If state cannot be recovered while real-world resources still exist, those resources need to be brought back into state via an import workflow. Terraform currently supports declarative `import` blocks in configuration; the `terraform import` command can also be used in appropriate workflows.

Example import block:

```hcl
import {
  to = aws_instance.application
  id = "i-0123456789abcdef0"
}
```

After declaring it, run plan to see how Terraform will import the resource and identify attributes. Write HCL configuration matching the actual resource before applying the import. Do not use import as a way to create backups; import only restores management mappings in state.

If there are many resources, compile a list of addresses and IDs by provider type, verify API permissions, and perform imports in a controlled manner. Avoid running a plan that creates everything from scratch against an empty state while old resources still exist.

## 13. Why should state JSON not be edited manually?

State has internal structure, metadata, and fields used by Terraform/providers. Editing JSON directly can break mappings, lineage, serial, or data required to manage resources.

Prefer dedicated state commands such as:

- `terraform state mv` to change a management address.
- `terraform state rm` to remove a mapping from state without deleting the real-world resource.
- `terraform import` or an `import` block to add a mapping for an existing resource.
- `terraform state pull` to read state and save a copy.

These commands can still significantly impact infrastructure management. Before executing them, back up state, confirm the right workspace/backend, and review the subsequent plan. Do not use `terraform state rm` as a resource deletion command; it only removes the resource from state, causing Terraform to stop managing that address.

`terraform state push` can write state to the backend and includes safety checks such as lineage/serial. This is a sensitive operation; use it only when you understand the exact source state, destination, locking, and your team's recovery procedure. Do not use force flags to bypass warnings before determining the root cause.

## 14. Infrastructure data backups by resource type

State backup does not replace a dedicated backup strategy for each service. For example:

| Resource | Data to protect | Appropriate backup mechanism |
| --- | --- | --- |
| Database managed service | Schemas, tables, transactions, and application data | Snapshots, point-in-time recovery, logical dumps, or platform backup service. |
| Block volume | Filesystem and data on the volume | Volume snapshots, backup agents, or replication. |
| Object storage | Object contents and versions | Versioning, replication, retention lock, or dedicated backup. |
| Virtual machine | Disks, OS configuration, and applications | Images/snapshots, file-level backups, and restore procedures. |
| Kubernetes persistent volume | Volume contents and related metadata | CSI snapshots, platform backups, or cluster/data protection tools. |
| Terraform state | Resource mappings and management metadata | Backend versioning, snapshots, and encrypted exports. |

Each mechanism needs retention policies, encryption, access controls, and consistency checks. A successful snapshot alone does not prove recoverability; periodic restore tests must be performed.

## 15. Scenario where state and data recovery must be coordinated

Suppose an application consists of VMs, a database, and networking managed by Terraform. An incident destroys the database and corrupts the current state.

Proper recovery requires two coordinated streams:

1. Restore the database from a verified snapshot or point-in-time recovery.
2. Restore state from a good version or re-import resources if state is unusable.
3. Verify HCL accurately describes the resources existing after recovery.
4. Run plan to detect which resources Terraform wants to create, modify, or delete.
5. Verify endpoints, networking, security policies, and application connectivity.
6. Only proceed with apply once state and data are consistent.

If only state is restored, the database may still have lost data. If only the database is restored, Terraform may still fail to recognize the resource properly. The DR plan must clearly describe the recovery order and dependencies between both streams.

## 16. Establishing a backup policy and restore testing

A backup policy should define:

- **Scope:** which backends/states, workspaces, and data resources require backup.
- **Frequency:** scheduled, prior to major changes, or prior to sensitive state operations.
- **Retention:** how many versions to keep and for how long.
- **Security:** encryption, read/write permissions, account separation, and audit logs.
- **Recovery:** who is authorized to restore, the process for selecting versions, and post-restore verification.
- **RTO/RPO:** target recovery time and acceptable amount of data loss.
- **Testing:** restore test frequency, isolated environment, and success criteria.

Example responsibility matrix:

| Task | Responsible person/team | Evidence to retain |
| --- | --- | --- |
| State backup | Platform/IaC team | Backend version ID, timestamp, workspace. |
| Database backup | Database/SRE team | Snapshot ID, retention, and job result. |
| Access permission review | Security/Platform team | Policies, audit logs, and review results. |
| Restore test | SRE and application team | Restore duration, verification data, and health check results. |
| Terraform state verification | IaC owner | `state list`, post-restore plan, and mapping confirmation. |

Do not treat a "backup job succeeded" status as sufficient proof. Test restoration and confirm the application can use the recovered data.

## 17. Common mistakes and remediations

| Mistake or incident | Consequence | Remediation |
| --- | --- | --- |
| Thinking state is a copy of infrastructure | Cannot recover application data when resources are lost | Design separate backups for databases, volumes, objects, and VMs. |
| Thinking HCL is enough for Terraform to recognize old resources | May propose creating new ones or encounter conflicts | Restore state or import existing resources. |
| Committing state to Git | Secrets and internal metadata are exposed; hard to control sensitive versions | Use a remote backend and an access-controlled backup store. |
| Enabling locking without versioning | May prevent concurrent writes but lacks recovery history | Combine locking with versioning/snapshots. |
| Restoring old state without checking current resources | Terraform may propose incorrect destroy/create actions | Stop writers, verify mappings, run plan, and review carefully. |
| Using `state rm` to delete resources | Resources still exist but are unmanaged by Terraform | Use a destroy plan/apply if the goal is to delete infrastructure. |
| Sharing state pull or plan JSON in logs | Exposes secrets and sensitive attributes | Restrict permissions, encrypt, and avoid printing contents to logs. |
| Never running restore tests | Unknown whether backups are actually usable | Perform periodic restore tests in an isolated environment. |

## 18. Verification checklist before and after backing up state

Before backup:

1. Confirm the correct root module, backend, key, and workspace.
2. Verify no apply or state mutation operation is running concurrently.
3. Identify the current state version and how the backend locks writes.
4. Create a snapshot/version or export state to a protected store.
5. Record backup metadata and confirm the file/version exists.

After backup:

1. Verify the backup is readable and access permissions are appropriate.
2. Do not place state contents into logs or unprotected storage.
3. Record retention and the person responsible for restoration.
4. On schedule, perform restore tests in an isolated environment.
5. After a restore test, verify resource mappings and plan; do not accidentally connect to the production backend.

Common inspection commands:

```bash
terraform workspace show
terraform state list
terraform state pull > terraform-state-backup.json
terraform show
```

The `state pull` command in the example exports sensitive data to a file. Set file permissions and storage location before running it; securely delete the file or move it into managed storage according to policy once finished.

## 19. Hands-on exercise

Create a lab root module using `terraform_data` to observe differences between configuration and state without needing a cloud account:

```hcl
terraform {
  required_version = ">= 1.4.0"
}

variable "service_name" {
  type    = string
  default = "orders-api"
}

resource "terraform_data" "service" {
  input = {
    name = var.service_name
    port = 8080
  }
}

output "service_id" {
  value = terraform_data.service.id
}
```

Complete the following steps:

1. Run `terraform init`, `terraform validate`, and `terraform plan`.
2. Apply in the lab directory to create the initial state.
3. Open the configuration file and identify the section describing desired state.
4. Run `terraform state list`, `terraform state show terraform_data.service`, and `terraform show`; record the information state is managing.
5. Use `terraform state pull` to export a state backup into a protected lab directory.
6. Change `service_name` in HCL, run plan, and compare the new configuration against the current state.
7. Explain why the state backup does not contain a copy of application data and why `terraform_data` does not represent a cloud infrastructure backup.
8. Describe how to restore state from backend versioning and how to import a resource if state is lost while the real-world resource still exists.
9. Use `terraform destroy` in the lab directory to clean up the test resource.
10. Delete or archive the state backup according to the lab environment's data protection policy.

In your report, build a table distinguishing configuration, state, saved plan, state backup, and data backup; for each type, document storage location, authorized personnel, backup frequency, and restore procedure.

## Self-check

- How do HCL configuration, Terraform state, and actual status differ?
- What information does state store for Terraform to manage resources?
- Why is state not a backup of a database or volume?
- What goals do state backups and infrastructure/data backups protect?
- How does locking differ from versioning and encryption?
- Why must state and saved plans be protected as sensitive data?
- When state is lost but resources still exist, what must be done before running apply?
- How does `terraform state rm` differ from a resource destroy operation?
- Why is it necessary to test restores instead of only confirming that a backup job succeeded?
