# Why Reverting a Commit Does Not Guarantee Restoring Resources or Data

When a software change introduces a bug, development teams often revert the commit to bring the source code back to a previous version. With Infrastructure as Code (IaC), that operation only returns the **configuration description in the repository** to its prior state. It does not automatically return cloud resources, Terraform state, or application data back to their pre-deployment state.

For example, a new commit removes a database declaration from the configuration. After `terraform apply`, Terraform may delete the database on the platform. If the team reverts that commit, the database declaration reappears in code. Yet the deleted resource does not reappear with its old data. Terraform may create a new database—typically with a new identifier and empty data—if current state no longer manages the old resource.

To handle IaC incidents safely, distinguish three separate tasks: **reverting source code**, **restoring infrastructure resources**, and **restoring data**. Each task has its own mechanisms, evidence, and execution order.

## Three Distinct States That Need Restoration

An IaC system has at least three interrelated state layers:

| Layer | Contents | Examples | Primary Recovery Mechanism |
| --- | --- | --- | --- |
| Source code and desired configuration | Resource declarations, variables, modules, policies, and dependency versions | Git commits, `.tf` files, module versions | Revert commit, fix code, and generate a new plan |
| Actual infrastructure and Terraform state | Existing cloud objects and bindings between resource addresses and IDs | VPCs, databases, instances, state backend | Recreate, import, restore snapshot, or reconcile state |
| Data and application state | Records, files, transactions, runtime config, and user content | Database tables, objects in buckets, volumes | Backups, snapshots, point-in-time recovery, replication, or application recovery procedures |

The three layers relate to one another but do not replace one another. Git stores descriptions; Terraform state stores resource management metadata; data backups store content needing recovery. Reverting Git does not restore old state, and restoring old state does not restore lost database contents.

## What Does Reverting a Commit Actually Do?

### Reverts Desired Change, Does Not Undo Past Actions

The `git revert` command creates a new commit applying the inverse diff of a chosen commit. It changes the repository's content history in a reviewable, shareable way, yet it makes no cloud API calls to undo actions that a prior `terraform apply` already executed.

Suppose history has two commits:

```text
Commit A: declare database and storage
       |
       v
Commit B: remove database declaration
       |
       v
terraform apply: database is deleted
       |
       v
Commit C: revert B, database declaration reappears
```

After Commit C, the desired configuration includes the database. However, the outcome of the next deployment depends on current state, actual resources, the provider, and whether data is still recoverable. Reverting does not automatically execute a data recovery workflow.

### Terraform Reacts to Current Configuration and Current State

Terraform compares configuration, state, and information read from providers to build a plan. It does not treat a prior Git commit as a snapshot of the entire infrastructure.

If a resource was successfully deleted and state was updated so it no longer manages that resource, bringing the resource block back typically causes Terraform to propose creating a new resource. The new resource may have a different ID, network address, endpoint, or credentials. Data from the old resource can only return if the service still has an appropriate recovery mechanism or protected backups exist.

If a resource only had an attribute changed, reverting configuration may produce a plan to update that attribute back. However, if the attribute is a type forcing replacement (ForceNew/replace), Terraform may propose replacing the resource instead of modifying it in-place. Replacement does not guarantee contents inside the old resource are copied to the new resource.

## Example: Deleting a Database Then Reverting the Commit

Suppose the initial configuration contains a database:

```hcl
resource "aws_db_instance" "app" {
  identifier        = "catalog-prod"
  engine            = "postgres"
  instance_class    = "db.t3.medium"
  allocated_storage = 100
  username          = var.db_username
  password          = var.db_password
  skip_final_snapshot = false
  final_snapshot_identifier = "catalog-prod-final"
}
```

A later commit removes the `aws_db_instance.app` block. When applied, Terraform may propose destroying the database. Depending on configuration, service, and provider, deletion may require a final snapshot or be blocked by protection policies.

After the database is deleted, the team reverts the commit and brings the resource block back. Several distinct situations exist:

1. **The database was not deleted:** the previous operation failed or was blocked. Inspect state and actual status; do not assume reverting is sufficient.
2. **The database was deleted, but a snapshot exists:** the snapshot can be restored into a new database, followed by updating configuration and state to manage the restored resource properly.
3. **The database was deleted and the service still supports point-in-time recovery:** a new database can be created from a recovery point still within the retention window.
4. **The database was deleted and no snapshot/PITR remains:** data recovery may not be feasible. Creating a new database only restores empty infrastructure, not lost records.

The HCL snippet above only illustrates common attributes; verify the schema and behavior of the AWS provider version in use. The example also does not replace real restore testing. A final snapshot may fail to be created if deletion was configured to skip snapshots or the service could not complete the operation.

## Resource Replacement Can Also Cause Data Loss

Not only destroy operations carry risk. A configuration change can make Terraform replace a resource because an attribute cannot update in-place, because a resource address changed, or because replacement conditions were declared.

Plans typically indicate replacement actions with destroy/create or replace markers. Before applying, inspect which resources are replaced and whether they hold data or identifiers that applications depend on.

### `create_before_destroy` Is Not a Data Copy Mechanism

The `create_before_destroy` lifecycle meta-argument instructs Terraform to try creating the new resource before destroying the old resource during replacement. This mechanism can reduce downtime if the service permits two resources to coexist.

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    create_before_destroy = true
  }
}
```

However, `create_before_destroy` does not copy data on the instance, does not synchronize volumes, and does not guarantee applications switch to the new resource without disruption. It can also fail if resource names must be unique or service limits prevent parallel creation.

For stateful resources like databases, volumes, and buckets, a separate data migration plan is required: snapshot/restore, replication, export/import, final sync, and integrity verification.

### Changing Terraform Addresses Does Not Restore Resources

Refactoring code can change resource addresses, such as moving a resource into a module or changing a `for_each` key. `moved` blocks or `terraform state mv` can help Terraform keep recognizing the same object under a new address.

These tools alter management bindings in state; they do not restore deleted resources and do not recover lost data. Distinguish state address migration from resource restoration.

## Terraform State Is Not an Infrastructure or Data Backup

State records the mapping between Terraform addresses and actual objects, along with attributes needed for management. It does not contain full database contents, object storage, filesystems, or application data.

For example, state may record that `aws_db_instance.app` corresponds to a DB instance identifier and endpoint. State is not a copy of PostgreSQL tables inside the database.

### Restoring Old State Can Introduce New Drift

Suppose an apply deleted a resource and current state reflects that the resource is no longer managed. Overwriting state with an old backup can put the deleted resource's ID back into state. Terraform may then error during refresh, propose inappropriate actions, or fail to manage the right object.

Do not restore an old state just because you want to "go back before the commit". Before using a state backup, determine whether resources in that snapshot still exist, what changes occurred after the backup timestamp, and whether cloud actions can be independently reversed.

### What Role Do State Backups Serve?

State backups are useful for recovering management metadata when state is corrupted, overwritten by mistake, or loses bindings. They must be stored securely, encrypted, and read-access controlled because state may contain sensitive values.

A state backup does not replace data backups. When recovering, reconcile state against real resources and import or adjust state through a reviewed process if needed.

## Distinguishing Rollback, Roll-Forward, and Restore

These three incident-handling approaches have different objectives:

| Approach | Primary Action | When Suitable | Limitations |
| --- | --- | --- | --- |
| Code rollback | Revert commit or return config to prior version | New code change caused a bug and infrastructure state can be safely adjusted | Does not automatically restore deleted resources or lost data |
| Roll-forward | Create a new fix commit on top of current state | Infrastructure already changed; rollback might trigger extra replacements or incompatibilities | Requires understanding and handling current state without ignoring lost data |
| Restore | Recover resource or data from snapshot, backup, PITR, or replica | Resource/data was deleted, corrupted, or must return to a point in time | May lose data after the backup timestamp; requires time and consistency verification |

In production incidents, roll-forward is sometimes safer than trying to push the entire system back to an old configuration. For example, if a database schema has been upgraded and the application has written data under the new schema, redeploying the old application may be incompatible. Backward-compatible migrations or a verified data recovery plan are needed.

## Designing Safeguards Before Applying Destructive Changes

### Review Destroys and Replaces in the Plan

Every IaC plan must be reviewed for create, update, replace, and destroy actions. For critical resources, reviewers need to know:

- Does the resource hold data or identifiers used by applications?
- Does the change require destroy/replace?
- Which snapshots or backups will be created and where are they stored?
- Are backups still within retention and recoverable?
- Which downstream dependencies will be impacted?
- What is the expected downtime and traffic-shifting plan?
- Who approves the operation and who verifies post-deployment?

Never approve solely based on the count of changed resources. A single change to a database can carry far more risk than many small changes to stateless resources.

### Use `prevent_destroy` for Critical Resources

Terraform has the `prevent_destroy` lifecycle meta-argument to block a plan from destroying a resource while that declaration remains present in the configuration:

```hcl
resource "aws_db_instance" "app" {
  identifier = "catalog-prod"
  # Other database attributes

  lifecycle {
    prevent_destroy = true
  }
}
```

If a plan requests destroying this resource, Terraform raises an error instead of executing. This is a useful guardrail for critical resources, though not a backup mechanism. It also does not protect the resource if the block is removed from configuration, because the lifecycle rule is then no longer declared. Therefore, combine policy checks, IAM permissions, service-side deletion protection, and approval workflows.

### Enable Service-Side Deletion Protection and Retention

Many services have built-in protection mechanisms, such as deletion protection for databases, retention policies for object storage, object versioning, soft delete, or retention locks. These features can prevent accidental deletion or retain old versions after deletion.

Understand the exact scope and duration of each mechanism. Versioning does not always protect against permanent deletion of all versions; retention can be misconfigured; snapshots may sit in the same account and be impacted if the account is compromised. Critical backups should have appropriate permissions and independent fault domains.

### Configure Backups and Test Restores

Backups are only useful if they can recover within allowable timeframes. Determine:

- **RPO (Recovery Point Objective):** maximum acceptable data loss, typically expressed as the timeframe of data that could be lost.
- **RTO (Recovery Time Objective):** target time to restore service.
- Backup frequency, retention duration, and region/account storing copies.
- Encryption methods and decryption key management.
- Who has permission to delete backups or modify retention.
- Restore workflows, integrity checks, and switching applications to restored data.

Test restores periodically to verify backups are genuinely usable. A job reporting "backup completed" does not prove data can be restored accurately or meet RTO/RPO.

## Workflow When an IaC Change Causes an Incident

When a deployment causes resource or data loss, prioritize stopping further damage and preserving evidence before making additional changes.

### 1. Halt Subsequent Applies

Pause pipelines or lock deployment workflows that could touch the same state. Do not repeatedly run `apply`, `destroy`, or multiple reverts without knowing actual state. Preserve logs, plan artifacts, commit SHAs, run IDs, and execution identity details.

### 2. Determine Incident Scope

Identify which commit ran, which plan was applied, which state backend/workspace was affected, which resources were created/deleted/replaced, and which accounts/regions are involved. Separate issues across code, state, cloud control plane, and application data.

### 3. Preserve Remaining Data

If resources still exist, limit write operations that could corrupt or overwrite data. If there is risk of continued data deletion, isolate access per incident procedures. Take snapshots or safe copies if supported by the service and the action will not worsen the situation.

### 4. Select a Recovery Strategy

Decide whether to roll back code, roll forward, restore resources, restore data, or combine approaches. Base this on actual state and recovery capabilities, not just the prior Git commit.

### 5. Restore Infrastructure and Data in Order

Usually prepare networking, permissions, secrets, and foundational services first; then restore storage or database resources; finally restore workloads and shift traffic. Exact ordering depends on the system's dependency relationships.

### 6. Synchronize Terraform State

Once resources are restored or recreated, check state. If the new resource has a different ID, configuration and state must manage the right new object. You may need to import the restored resource or update references through appropriate Terraform workflows. Never blindly overwrite state with an old copy.

### 7. Verify Data and Services

Check record counts, integrity, data relationships, recovery timestamp, access permissions, application connectivity, health checks, and logs. If restoring to a point before the incident, determine whether transactions after that point can be replayed or were lost.

### 8. Generate a Fresh Plan and Deploy Under Control

Once code, state, and infrastructure are reconciled, generate a full plan from current state. Review remaining actions and apply per approval procedures. Run `plan` again post-deployment to confirm no unexpected changes remain.

## Example Restoring a Database from Snapshot

Suppose a production database is deleted after an apply. The team has a snapshot created prior to the change. A high-level workflow:

```text
Detect database deletion
          |
          v
Halt pipelines that could modify the database
          |
          v
Identify valid snapshot/PITR
          |
          v
Create restored database from snapshot
          |
          v
Verify data, permissions, and network settings
          |
          v
Bring restored database under IaC management
          |
          v
Update endpoint/secrets and application config
          |
          v
Test application and shift traffic
          |
          v
Full plan and confirm stable state
```

A database created from a snapshot is typically a new resource. Endpoints, identifiers, or connection addresses may differ; applications must receive the new configuration through secret/configuration stores or discovery mechanisms. If transactions occurred after the snapshot timestamp, evaluate log replay or transaction recovery per database features.

For Terraform, you can declare the new resource with the matching identifier or import the restored resource into state. How this is executed depends on the provider and remaining state. Before importing, verify the resource is not already managed by another state. After importing, run `plan` and resolve any differences before applying.

## Reading Plans to Spot Data-Loss Risks

Before applying, look for these signs:

| Sign in Plan | Meaning | Question to Ask |
| --- | --- | --- |
| `-/+` or replace action | Old resource replaced by new resource | Are data and identifiers migrated? |
| `-` or destroy | Resource will be destroyed | Do snapshots, retention, or deletion protection exist? |
| Identifier or resource name change | May create a different resource or force replacement | Do consuming systems depend on old name/ID? |
| Volume, disk, or database storage change | May affect stored contents | Are snapshots and restore plans verified? |
| Bucket, object, or version deletion | May lose stored data | Do versioning, retention, and independent backups exist? |
| Encryption key or secret change | May render data undecryptable or revoke app access | Is the old key still usable and is there a rotation process? |
| IAM role or policy deletion | Workloads may lose data access | Is there a replacement role and safe transition order? |

Not every replace action causes data loss; some services retain data or offer dedicated migration mechanisms. However, every replace/destroy on stateful resources must be explicitly evaluated before approval.

## Common Misconceptions

| Misconception | Reality |
| --- | --- |
| Reverting a commit returns the cloud to its exact prior state | Reverting only changes code; plan/apply and possibly separate restoration are needed |
| Terraform state is a database backup | State stores management metadata, not application data contents |
| `create_before_destroy` preserves data | It controls create/destroy ordering, not data copying |
| `prevent_destroy` protects resources in every scenario | Rule applies only while block and lifecycle rule stay in config; does not replace backups or cloud permissions |
| Recreated resources keep the same ID and data | New resources can have different IDs, endpoints, and contents |
| Failed apply means no changes happened | Partial operations may have completed before the error occurred |
| Successful backup means recovery is guaranteed | Only restore tests verify workflow and integrity |
| Rollback is always safer than roll-forward | Schemas, data, and dependencies may have moved forward; roll-forward is sometimes less risky |

## Checklist Before Potentially Destructive Changes

Before merging or applying an IaC change, confirm:

- Does the plan contain any destroy or replace actions?
- Does the affected resource hold data, session state, or critical identifiers?
- Can the change happen in-place or does it force creating a new resource?
- Are suitable backups/snapshots available outside the primary resource's failure domain?
- Have restores been tested and do they meet RPO/RTO?
- Are deletion protection, retention, or `prevent_destroy` configured properly?
- If a new resource is created, how will endpoints, DNS, secrets, and app permissions transition?
- Do downstream dependencies need updating in order?
- Have approvers inspected the exact plan and target environment?
- Do a recovery runbook, responsible owner, and data verification steps exist?

## Checklist When Incident Recovery Is Needed

- Have pipelines capable of modifying the same resource/state been paused?
- Have commits, plans, logs, current state, and run IDs been saved for investigation?
- Has it been confirmed whether the real resource still exists or was deleted/replaced?
- Has a valid snapshot, backup, or PITR matching the recovery point been identified?
- Has a clear choice been made among code rollback, roll-forward, or data restore?
- Have foundational resources and permissions been restored before workloads?
- Has state been updated/imported to match the actual resource?
- Have data, endpoints, secrets, permissions, and applications been verified?
- Has a fresh full plan been generated and reviewed before applying the rest?
- Have root cause and improvements to safeguards/backups/testing been documented?

Reverting a commit is a source-code management tool, not a recovery mechanism for the entire infrastructure. With IaC, every change must be evaluated by its impact on resources, state, and data. Only by combining plan reviews, deletion protection, independent backups, restore testing, and state synchronization workflows can teams recover under control rather than expecting old code to automatically bring the system back to its old state.
