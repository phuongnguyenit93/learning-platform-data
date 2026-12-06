# Configuring Backup and Versioning for State Backends

## Role of State and Why It Must Be Protected

Terraform state is the record mapping resource addresses in configuration to real objects managed by providers. State also stores metadata needed for subsequent refresh, plan, and apply runs, along with many attribute values returned by providers. As a result, state is critical operational data: if lost or restored to the wrong version, Terraform may fail to recognize existing infrastructure accurately, propose recreating resources, miss changes, or perform unintended actions.

State can also contain sensitive data such as passwords, tokens, private keys, connection strings, and input values marked `sensitive`. The `sensitive` attribute primarily controls how Terraform displays data in output; it does not guarantee the value is excluded from state. State must be protected like a secrets store and a critical infrastructure record.

When using a remote backend, state is stored in a remote storage service rather than residing solely in the operator's local working directory. A remote backend allows multiple team members and pipelines to share state and can provide state locking. However, a remote backend by itself does not equal a backup strategy. Operators must still configure versioning or snapshots at the storage layer, control access permissions, and test recovery procedures.

## Distinguishing Backup, Versioning, and State Locking

These three mechanisms solve related yet distinct problems:

| Mechanism | Purpose | What it does not solve by itself |
|---|---|---|
| Backup or snapshot | Retains a recoverable copy at a specific point in time | Does not prevent two pipelines from writing state concurrently |
| Object versioning | Keeps previous versions of an object when overwritten or deleted | Does not guarantee old versions are retained indefinitely or reside outside a compromised account |
| State locking | Prevents multiple Terraform operations from writing to the same state concurrently | Does not recover deleted, miswritten, or corrupted state |

Versioning is a very useful protection layer for state because each time Terraform updates the object, the storage service can retain the previous version. When an accidental operation or an apply writes an unexpected state, operators can retrieve a prior version to investigate and recover.

Versioning does not replace independent backups. If an account is compromised, an attacker with sufficient permissions can change retention policies or delete older versions. Therefore, critical systems should consider replicating backups to a separate account or project, setting appropriate retention periods, and restricting copy deletion permissions.

State locking should also be enabled whenever supported by the backend. Locking prevents two `terraform apply` processes from updating the same state simultaneously. A lock is not a backup copy and cannot undo an erroneous change that was already committed successfully.

## Designing State Storage

A state backend should meet the following requirements:

- **Durable remote storage:** choose a Terraform-supported object storage service or backend with suitable durability and recoverability.
- **Encryption:** protect data in transit over the network and at rest on storage media. For critical data, consider organization-managed encryption keys.
- **Least privilege:** grant read, write, list, or version management permissions only to roles that genuinely need them. Bucket/container administrative permissions should be separated from pipeline execution permissions.
- **Versioning and retention:** enable version retention before relying on the backend; define retention durations for older versions and control deletion policies.
- **State locking:** use the backend's locking mechanism to coordinate write operations.
- **Environment separation:** place production, staging, and development states under separate keys, containers, or permission boundaries.
- **Monitoring and testing:** log access operations, policy changes, and version deletions; periodically rehearse recovery.

Do not store state in Git, public shared directories, or pipeline artifacts with broad access. Nor should you share the same key across multiple independent root modules. For example, states can be separated by paths such as `prod/network/terraform.tfstate`, `prod/app/terraform.tfstate`, and `staging/network/terraform.tfstate`. Key structure should align with access boundaries and operational responsibilities.

## Enabling Versioning for Amazon S3

With the S3 backend, versioning is configured on the bucket storing the state. Creating and protecting the bucket should be deployed beforehand via a bootstrap configuration or separate administrative process. Do not let the state you need to protect depend entirely on a bucket created and managed by that very same state; if the backend disappears, Terraform could lose the record needed to recover the backend itself.

The example below illustrates basic settings in a bootstrap configuration:

```hcl
resource "aws_s3_bucket" "terraform_state" {
  bucket = var.state_bucket_name
}

resource "aws_s3_bucket_versioning" "terraform_state" {
  bucket = aws_s3_bucket.terraform_state.id

  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "terraform_state" {
  bucket = aws_s3_bucket.terraform_state.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm     = "aws:kms"
      kms_master_key_id = var.state_kms_key_arn
    }
    bucket_key_enabled = true
  }
}

resource "aws_s3_bucket_public_access_block" "terraform_state" {
  bucket = aws_s3_bucket.terraform_state.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
```

In this example:

- `aws_s3_bucket_versioning` enables object versioning in the bucket. It should be enabled before Terraform starts storing state there so subsequent writes have version history.
- The encryption configuration uses AWS KMS for server-side encryption of objects. The identity running Terraform must be granted appropriate permissions to use the KMS key.
- `aws_s3_bucket_public_access_block` blocks configurations that could accidentally make the bucket or objects public.
- Bucket names must be globally unique according to S3 rules; actual values should be managed in bootstrap configurations and organizational governance processes.

This is foundational configuration, not the complete bucket protection policy. In production environments, supplement it with a bucket policy restricting principals and prefixes, enforcing encryption on upload where appropriate, audit logging, policy change alerts, and lifecycle rules for noncurrent versions. Version deletion permissions must be audited because they can destroy recoverability.

Once the bucket is ready, a root module can declare the S3 backend:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state-prod"
    key          = "prod/network/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    kms_key_id   = "arn:aws:kms:ap-southeast-1:111122223333:key/example"
    use_lockfile = true
  }
}
```

`use_lockfile = true` uses the S3 backend's lock file mechanism in Terraform versions that support this attribute. Verify the Terraform version pinned in your deployment environment and the corresponding backend documentation before applying it. If the organization uses another locking mechanism supported by older versions, standardize the configuration and migration plan rather than enabling unnecessary multiple mechanisms.

The backend block is processed when running `terraform init`. You cannot reference Terraform variables, outputs, or resources like `aws_s3_bucket.terraform_state.id` inside a backend block. Therefore, the bucket and encryption key must be created in advance; backend values are usually supplied via static configuration or partial backend configuration. Do not put access keys or secret keys directly in backend files committed to the repository. Use roles, profiles, environment variables, or runner authentication mechanisms.

If the bucket already contains state and versioning was not previously enabled, enabling versioning protects subsequent writes. It does not retroactively create history for versions overwritten before it was enabled. A separate backup may be needed before modifying the backend or storage policy.

## Versioning on Other Backends

The same protection principles apply to other object storage backends:

| Backend | Versioning mechanism to consider | Write synchronization mechanism |
|---|---|---|
| Amazon S3 | S3 Bucket Versioning, lifecycle for noncurrent versions, KMS encryption | S3 lock file or mechanism supported by the backend and Terraform version |
| Google Cloud Storage | Object Versioning, retention policy, and IAM | Locking mechanism provided by the GCS backend |
| Azure Blob Storage | Blob versioning, soft delete, and retention policies | Blob lease locking of the Azure backend |

Feature names and how they are enabled depend on account configuration, storage account/bucket type, and service version. Check the versioning policy at the storage layer rather than assuming that simply declaring the backend in Terraform enables object history. For GCS or Azure, also ensure the service account or workload identity has the right permissions to read/write state and use the locking mechanism.

## Configuring Retention and Backup Copies

Versioning can increase storage usage because each state change retains a new version. Choose retention matching apply frequency, environment criticality, and incident detection time.

When designing lifecycle rules:

1. Retain enough days or versions to cover error detection and incident response cycles.
2. Only expire noncurrent versions after an approved period.
3. Consider longer version retention for production or systems with audit requirements.
4. Monitor storage consumption and costs of older versions.
5. Restrict permissions to modify or delete lifecycle policies for standard pipeline identities.

Do not set retention too short merely to reduce costs. If an issue is only discovered after several weeks, a policy deleting older versions after a few days eliminates recovery options. Conversely, keeping every version forever can increase costs and leave sensitive data exposed longer. Policies must balance recoverability, audit requirements, cost, and data lifecycle.

For systems requiring recovery from regional or account failures, consider replication or backup to a separate account/project. Copies should have separated administrative permissions, separate encryption, and mechanisms preventing accidental deletion. Replication is not always equivalent to an immutable backup: a deletion or bad write may be replicated depending on configuration. Understand replication and retention behavior before treating it as an independent backup.

## Migrating State to a Remote Backend

When moving from local state to a remote backend or changing backend locations, prepare a migration plan and a backup before running commands. A typical procedure includes:

1. Stop pipelines and Terraform operations that could write to state.
2. Confirm the right workspace, root module, and current state.
3. Create an encrypted, access-restricted backup copy.
4. Create the bucket/container and enable versioning, encryption, permissions, and locking.
5. Declare the new backend in the root module.
6. Run `terraform init -migrate-state` so Terraform guides migrating the existing state to the new backend.
7. Check migration prompts, confirm state appears at the target key, and run `terraform plan` to verify Terraform recognizes existing resources properly.
8. Only re-enable pipelines after confirming the backend, workspace, state, and access permissions are all accurate.

`terraform init -migrate-state` instructs Terraform to transfer existing state to the new backend when backend configuration changes. `terraform init -reconfigure` is intended to reconfigure the backend without performing the same state migration workflow. Do not treat these two options as interchangeable. If it is unclear where state currently lives or the target backend already contains data, stop to investigate before initializing.

## Procedure for Restoring from an Older Version

When state shows signs of being wrong, do not rush to copy an older version over the current object. An older state may not reflect infrastructure changes made after the backup timestamp. Restoring the wrong version can cause Terraform to mismanage resources or propose recreating/deleting running objects.

Controlled recovery procedure:

1. **Freeze writes:** pause pipelines and ask team members not to run apply or state commands against the affected backend.
2. **Identify the exact state:** check account/project, bucket/container, object key, workspace, and root module. Do not pick a version based solely on filename.
3. **Determine the incident time:** correlate apply timestamps, pipeline logs, audit logs, and object version history to identify the version immediately preceding the faulty change.
4. **Back up current state:** save the current state version and related metadata before restoring so you can revert if your assessment was wrong.
5. **Inspect the candidate version:** confirm the older version belongs to the right state, right environment, and matches current infrastructure. If possible, restore to a test copy or isolated environment first.
6. **Restore via backend mechanism:** use the storage service's version restore/copy feature or an approved state recovery procedure. Ensure the operation runs with no other writers active.
7. **Verify with plan:** after restoring, run `terraform plan` with the right backend and workspace. Read planned changes carefully, compare with actual resources, and resolve discrepancies before applying.
8. **Resume writes under control:** only allow pipelines to resume after the owner confirms the state is correct and locking works normally.

Terraform checks `lineage` and `serial` when receiving state via operations like `terraform state push` to prevent an older state from unintentionally overwriting a newer one. Do not bypass those checks with force flags just to make the command succeed. `terraform state push -force` can override important safeguards and cause state data loss; consider it only within an evaluated recovery workflow with a backup and approval from the responsible owner.

If the current object is deleted in a versioned bucket, the storage service may create a delete marker instead of immediately deleting old versions. Operators need to understand how to list and recover versions for their specific backend. With Azure Blob, soft delete and versioning may offer different recovery steps; with GCS, actions depend on Object Versioning and retention. Always test the procedure in a test environment because storage-layer recovery operations vary across services.

## Periodic Checks and Drills

A backup policy is only trustworthy when it can be restored. Periodically verify:

- Versioning is Enabled and has not been altered unexpectedly.
- Old versions still exist within the committed retention window.
- Encryption is active and KMS/key vault keys have not been disabled or lost usage permissions.
- Pipeline identities have only necessary permissions; permissions to delete versions and modify retention are controlled separately.
- State locking functions during concurrent operations.
- Audit logs can trace who read, wrote, deleted, or changed storage policies.
- Backup copies outside the primary account or region are accessible when needed.
- On-call operators know the corresponding keys, workspaces, accounts, and recovery procedures.

You can run drills using a test state in a separate bucket or container: make several controlled changes, confirm new versions appear, select a prior version, and restore it to a test key. Then initialize a test root module with the restored state and run plan to verify state readability. Do not run drills by overwriting production state.

## Pre-Production Backend Readiness Checklist

| Question | Passing criteria |
|---|---|
| Was the backend created independently? | Clear bootstrap process and owner exist |
| Is versioning enabled? | Previous object versions can be viewed |
| Is encryption enabled? | Data is encrypted in transit and at rest |
| Are access permissions restricted? | Pipelines and administrators have appropriate separate permissions |
| Does locking work? | No two concurrent writers on the same state |
| Is retention defined? | Version retention period meets recovery objectives |
| Is there an independent copy? | Recovery option exists if the primary bucket/account fails |
| Has recovery been tested? | Successful drill evidence and up-to-date documentation exist |

## Self-Check

1. Why is enabling versioning on a bucket insufficient to consider state fully backed up?
2. If a pipeline writes an incorrect state, what information should be checked before selecting an older version?
3. What problem does state locking solve, and why does it not replace versioning?
4. Why should the backend bucket be created using an independent bootstrap process?
5. Before restoring production state, why must writers be stopped and `plan` run for verification?

Learners complete this lesson when they can design a state backend with versioning, encryption, permissions, and locking; explain the limits of each mechanism; and execute a controlled backup and recovery procedure without losing track of the relationship between state and actual infrastructure.
