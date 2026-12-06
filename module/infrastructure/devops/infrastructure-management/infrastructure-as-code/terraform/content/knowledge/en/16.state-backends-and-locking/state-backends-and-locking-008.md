# Protecting State with Encryption, Access Control, Versioning, and Retention Policies

## Objectives

Terraform state maps resource addresses in configuration to real resources and stores attributes needed for subsequent plan/apply runs. State can contain identifiers, network configurations, endpoints, passwords, or tokens recorded by providers. Therefore, protecting state is part of protecting infrastructure: someone without read authorization could gather internal details or extract secrets; someone with mis-scoped write permissions could corrupt state and disrupt resource lifecycles.

This lesson belongs to the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM` module. The module guides hands-on infrastructure management with Terraform and HCL, from providers, resources, and modules to `plan`/`apply` workflows and dependency graphs; it also helps you protect state, use backends and locking, detect drift, test changes, and integrate CI/CD for controlled infrastructure delivery. Within the `State Backends and Locking` chapter, this lesson focuses on four protection layers: encryption in transit and at rest, least-privilege access control, versioning/backups for recovery, and retention policies suited to both operational and security needs.

After completing this lesson, you can:

- Explain why Terraform state must be protected as sensitive data.
- Distinguish encryption in transit from encryption at rest.
- Design backend access permissions following the principle of least privilege.
- Use versioning and backups to restore state during incidents.
- Establish retention policies for state versions, backups, and plan artifacts.
- Distinguish encryption, access control, versioning, and state locking.
- Design CI/CD workflows that access state using dedicated identities with auditing.
- Perform state recovery in a controlled workflow, avoiding overwriting healthy state.

## Why Does Terraform State Need Protection?

State is not merely a list of resource IDs. Depending on the provider and resource, state may contain attributes read from APIs or values sent when creating resources. These data can include:

- Account IDs, project names, bucket names, cluster names, and resource addresses.
- Private IPs, internal hostnames, CIDRs, endpoints, and network configurations.
- Database configuration details, usernames, connection strings, or credentials.
- Secrets, tokens, certificates, or bootstrap values stored by providers.
- Root module outputs and data read from data sources.

Marking `sensitive = true` masks values in certain CLI outputs, but does not automatically encrypt state or prevent values from being stored. Saved plans, state backups, and old object versions can also contain sensitive data. Therefore, all copies of state and plans must be protected at the same level as the original data.

A state incident can impact operations in two ways. Confidentiality breaches expose data and secrets; loss of integrity or availability can cause Terraform to lose accurate resource mappings, propose unintended replacements or deletions, or become unable to deploy changes. Protection design must address all three goals: confidentiality, integrity, and availability.

## Four Layers of State Protection

| Control Layer | Question to Answer | Primary Measures |
|---|---|---|
| Encryption | Who can read data in transit or at rest? | TLS, server-side encryption, disk encryption, and key management |
| Access Control | Who can read, write, restore, or delete state? | IAM/RBAC, least privilege, dedicated identities, and auditing |
| Versioning and Backup | Can a pre-incident state version be restored? | Object versioning, tested backups, and restore procedures |
| Retention | How long are state versions and artifacts retained? | Retention policies, lifecycle rules, classification, and secure deletion |

These layers complement each other. Encryption does not replace access control; versioning does not replace verified backups; locking does not hide state contents; retention that is too short can lose recovery points, whereas indefinite retention increases the volume of sensitive data that must be protected.

## Encryption in Transit and at Rest

### Encryption in Transit

When the Terraform CLI exchanges state with a remote backend, data must be transmitted over a TLS-secured connection. TLS helps protect data from interception or tampering in transit between client and backend.

Fundamental principles:

- Use official HTTPS/TLS endpoints provided by the backend.
- Do not disable TLS certificate verification to work around connection errors.
- Use TLS versions and cipher suites securely supported by the platform.
- Avoid intermediate proxies or gateways that could log request bodies containing state.
- Never transmit state over unencrypted HTTP or uncontrolled sharing channels.

TLS only protects data in transit. Once state reaches the backend or is written to local disk, separate encryption at rest is required.

### Encryption at Rest

Remote backends typically offer storage encryption options. For example, the S3 backend can require server-side encryption:

```hcl
terraform {
  required_version = ">= 1.10.0"

  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "network/prod/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    kms_key_id   = "arn:aws:kms:ap-southeast-1:111122223333:key/00000000-0000-0000-0000-000000000000"
    use_lockfile = true
  }
}
```

This is an illustrative example. Bucket, KMS key, and ARN must be replaced with your organization's actual resources. With the S3 backend, `encrypt = true` enables server-side encryption; `kms_key_id` specifies the KMS key when using SSE-KMS. `use_lockfile` enables native S3 state locking and requires Terraform 1.10 or later. IAM policies must grant appropriate permissions for the state object, lock file, and KMS key.

If the backend supports customer-managed keys, the organization can control key policies, rotation, and key usage auditing. However, a user or role with both object read permission and decrypt permission can still retrieve state contents. KMS does not replace backend access restrictions.

With the local backend, Terraform does not automatically provide a state encryption layer equivalent to a remote service. State files and backups are typically JSON files in the working directory. Store them on encrypted disks, restrict OS-level access permissions, and avoid personal sync folders or unmanaged devices.

### Verifying Backend Encryption Policies

Do not rely solely on `encrypt = true` in HCL. Operators must verify actual encryption policies at the storage service:

- Does the bucket/container have default encryption enabled?
- Is an approved KMS key enforced?
- Is there a policy denying unencrypted requests or requests using the wrong key?
- Does the key policy restrict who can encrypt/decrypt?
- Are audit logs enabled for object reads and key usage?
- Do state versions, backups, and replicas share the same encryption level?

A backend may be configured with default service-side encryption even if not every attribute is explicitly written in Terraform. Verify the actual backend configuration and platform documentation in use.

## Least-Privilege Access Control

Only necessary users and processes should read or write state. Anyone with state read permission can view metadata and secrets; anyone with write permission can alter resource mappings, disrupt deployment workflows, or enable unintended destructive operations.

Permissions should be separated:

| Role | Typical Permissions Needed | Permissions to Restrict |
|---|---|---|
| Developer reading plans | Read configuration and controlled shared plan artifacts | Reading raw production state or writing state |
| CI job generating plan | Read state, acquire lock, and run provider operations needed for refresh/plan | Deleting state, modifying backend policies, or administering KMS |
| CI job applying | Read/write state, lock, and permissions to modify assigned resources | Accessing state of unrelated environments |
| State/backend administrator | Manage buckets, policies, versioning, retention, and keys | Using administrative privileges for daily resource deployments |
| Auditor | Read audit logs and required metadata | Reading secrets inside state unless required for duties |

Role names are illustrative; actual permissions depend on the backend, provider, and CI/CD architecture. Some backends require object read/write, prefix listing, and lock file operations. Refer to backend documentation to grant exact permissions rather than granting `AdministratorAccess` just to make init/plan/apply succeed.

### Separating Permissions by Environment

Development, staging, and production states should have separate access scopes. You can separate by bucket, container, object key, workspace, or backend account, depending on architecture. Do not treat workspaces as an automatic security boundary: if multiple workspaces share one bucket and a role can read the entire bucket, access can still span beyond a single environment.

Example S3 key organization:

```text
terraform-state/
├── dev/network/terraform.tfstate
├── staging/network/terraform.tfstate
└── prod/network/terraform.tfstate
```

Policies for production jobs should only allow access to the required production prefix and corresponding lock object. Development jobs must not have permission to read or write production state merely because they reside in the same bucket.

### Dedicated Identities for CI/CD

Do not use an engineer's personal credentials as a static pipeline identity. Use workload identity, OIDC federation, IAM roles, or service principals with appropriate lifetimes and permission scopes. Separate identities for plan and apply if the control model requires it; the apply job should only receive deployment permissions after valid approval.

Credentials must not be written into backend blocks, provider blocks, committed `.tfvars` files, or command lines likely to appear in process lists. Use secret stores and platform authentication mechanisms.

## Versioning and Backup

Versioning preserves previous versions of the state object whenever state is overwritten. This enables recovery after state is miswritten, corrupted, or altered unintentionally. Backups are copies created through a separate workflow and can be stored in an independent location to increase resilience.

### S3 Object Versioning

With the S3 backend, enable bucket versioning to retain state object versions. When Terraform writes new state to the same key, S3 creates a new version and can retain old versions for recovery.

Example configuring bucket versioning with Terraform in a separate platform stack:

```hcl
resource "aws_s3_bucket_versioning" "terraform_state" {
  bucket = aws_s3_bucket.terraform_state.id

  versioning_configuration {
    status = "Enabled"
  }
}
```

The resource above illustrates configuring versioning for a state bucket. In practice, backend buckets should be bootstrapped and protected through a dedicated workflow; you should not depend on the state stored inside that bucket to initially create the bucket itself.

Versioning alone does not guarantee safe recovery. You must know how to identify a healthy version, who is authorized to restore, how to coordinate with locking, and how to verify state after restoration.

### Versioning in Other Backends

Platforms implement this differently:

| Backend | Common Mechanism | Items to Verify |
|---|---|---|
| Amazon S3 | Bucket versioning and native lock file | Version history, IAM, KMS, lifecycle, and lock object permissions |
| Azure Blob Storage | Blob versioning/soft delete depending on storage account config | Retention, lease locking, container access permissions, and restore capability |
| Google Cloud Storage | Object versioning and bucket retention policies | Version lifecycle, IAM, encryption keys, and recovery permissions |
| HCP Terraform/Terraform Enterprise | Platform-managed state versions | Workspace permissions, state history, retention, and organizational policies |

Do not assume every backend shares the same versioning, locking, or retention capabilities. Verify the actual configuration and documentation of the selected backend.

### Independent Backups

Backups complement versioning by creating copies in another location or system. A solid backup workflow should define:

- Backup frequency and timing before/after major changes.
- Backup storage location, encryption, and who has read/restore permissions.
- How lineage, serial, backend key, workspace, and creation timestamp are recorded.
- Backup retention duration and how expired copies are deleted.
- How to test recovery without overwriting production state.

A backup is not useful merely because a file was created. Test restoration in a test environment or via drills to ensure copies are readable and contain complete metadata.

## State and Artifact Retention Policies

A retention policy specifies what data is kept, for how long, when it is deleted, and who approves deletion. For Terraform, policies can apply to:

- Current state and state versions.
- Local state backups or independent backups.
- Saved plan files and JSON plans used for policy checks.
- CI/CD logs, debug logs, and build artifacts.
- Backend and KMS access audit logs.

Do not apply a single retention period to every data type. State versions must be kept long enough to recover from deployment errors or late-detected discrepancies; plan artifacts generally only need to exist during review/apply and short-term auditing; audit logs may need longer retention under compliance policies.

Example policy specifications:

| Data Type | Purpose | Retention Principle |
|---|---|---|
| Current state | Terraform operations | Keep throughout state lifecycle; do not auto-delete on routine schedules |
| State versions | Recover from errors or mistaken operations | Keep enough versions/duration for RPO/RTO and audit needs |
| Independent backups | Recover when backend suffers outage | Store on backup schedule, test restore periodically, restrict permissions |
| Saved plans | Review and apply the exact same plan | Delete after approval/deployment window expires per artifact policy |
| Debug logs | Incident diagnostics | Enable only when needed, limit contents, and keep short retention |
| Audit logs | Trace who accessed/changed data | Retain per organizational security and compliance requirements |

Specific durations must be determined by the organization based on legal, operational, cost, and sensitivity requirements. Do not set overly short retention on production state versions merely to save storage space.

### Caution with Lifecycle Expiration

Lifecycle rules can automatically delete old state versions or expired artifacts. If configured too aggressively, the organization can lose all recovery points before an error is noticed. Before applying lifecycle expiration, check:

- Are enough recent versions and pre-major-change milestones preserved?
- Should separate backups be retained outside the primary bucket?
- Would versions under legal hold or audit requirements be deleted?
- Are deletion permissions separated from routine apply permissions?
- Are alerts triggered if version counts drop unusually or retention policies change?

Versioning combined with lifecycle rules must be designed as one policy. Versioning creates recovery points; lifecycle rules define which points are kept and which expire. Both configurations must be reviewed together.

## What Does State Locking Protect?

State locking helps prevent concurrent write operations to the same state when the backend supports locking. When one Terraform operation holds a lock, another operation on the same state must wait or fail depending on timeout settings. This reduces the risk of two processes updating state simultaneously and overwriting each other's results.

Locking is neither encryption nor access control. Anyone with permission to read the state object can still read data; anyone with backend write permission outside Terraform workflows can still cause harm if policies allow. Locking must be combined with encryption, IAM/RBAC, and auditing.

With the S3 backend, Terraform 1.10 and later support native lock files via `use_lockfile = true`. Other backends and versions have their own mechanisms, such as Azure Blob leases or service-managed locking. Do not delete lock files manually just because you see them; verify active operations and use controlled unlock commands only when genuinely dealing with a stale lock.

## Controlled State Recovery Workflow

When state is miswritten, lost, or corrupted, do not immediately push a backup onto the production backend. First prevent pipelines from making further state changes and identify a valid recovery source.

Recommended workflow:

1. **Freeze changes:** Pause plan/apply pipelines and notify teams using the state.
2. **Identify the backend:** Check backend, key/path, workspace, account, and region to ensure you are handling the right state.
3. **Select recovery point:** Inspect timestamp, version ID, lineage, and serial of state versions/backups; choose a verified pre-incident copy.
4. **Back up current status:** Save the current state securely so you can revert if restoration goes wrong.
5. **Restore to a test area:** If procedures permit, load the candidate restore copy into a test area first rather than overwriting production directly.
6. **Verify integrity:** Confirm state is readable, has the expected lineage and serial, and contains expected resource addresses.
7. **Execute restore:** Authorized personnel perform the approved backend/version restore or state operation.
8. **Run verification plan:** After restoring, run a plan and carefully inspect every create/update/destroy/replace before reopening pipelines.
9. **Document incident:** Record the restored version, operator, timestamp, reason, and verification results.

If you must use `terraform state push`, exercise extreme caution: this command writes state to the backend and can overwrite current state. Only use it after verifying the state file, backups, lineage/serial, and locking procedure. Never use a state file from an untrusted personal machine as a production recovery source.

## State Protection Checks in CI/CD

Pipelines must use dedicated identities and access only the backend/state belonging to the target environment. Reference workflow:

```text
Checkout reviewed commit
        |
        v
Select backend, workspace, and environment
        |
        v
Obtain temporary identity from workload identity/secret store
        |
        v
terraform init -input=false
        |
        v
terraform plan -input=false -out=tfplan
        |
        v
Review + approval
        |
        v
terraform apply -input=false tfplan
        |
        v
Audit log + artifact retention
```

Key controls:

- Separate plan and apply roles if write permissions must be restricted.
- Scope backend permissions to the exact bucket/key/container/workspace needed.
- Enable encryption and state locking according to backend capabilities.
- Protect saved plans like state because plans can contain secrets.
- Do not print `terraform state pull`, `terraform show -json`, or `terraform output -json` into ordinary logs.
- Record audit logs for state access, policy changes, KMS usage, and restore operations.
- Audit retention settings and alert when lifecycle policies change.
- Conduct scheduled state recovery drills with reviewed outcomes.

## Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| State is encrypted yet still exposed | Principal has both object read and key decrypt permissions | Narrow IAM/RBAC, audit permissions, and review KMS decrypt scope |
| Plan/apply reports AccessDenied on backend | Identity lacks permissions to read/write state or manage locks | Grant least-privilege permissions per backend docs; avoid broad admin permissions |
| Cannot restore old version | Versioning not enabled, version expired, or missing restore permissions | Verify versioning/retention and independent backups; run periodic recovery drills |
| State versions deleted too early | Lifecycle expiration does not match recovery needs | Adjust retention, add independent backups, and review policy before applying |
| Development pipeline reads production state | Role or bucket policy permits overly broad prefix access | Separate identities, prefixes, buckets, or accounts; enforce least privilege |
| Two pipelines write state concurrently | Locking disabled/not working or out-of-band operations outside Terraform | Enable locking, inspect backend, and restrict direct write permissions |
| State restore triggers unexpected changes | Wrong version, workspace, or state mismatched with configuration | Halt apply, verify backend/key/workspace, lineage/serial, and resource mappings |
| State backup retains old secrets after rotation | Old backups/versions remain within retention window | Protect copies, evaluate retention, and revoke old credentials; do not only delete current state |

## Backend and State Protection Checklist

- [ ] State is stored in an approved backend.
- [ ] TLS is used for backend connections.
- [ ] Encryption at rest is enabled and key policies are controlled.
- [ ] IAM/RBAC restricts read, write, delete, and restore permissions as needed.
- [ ] Production state is isolated from other environments.
- [ ] CI/CD uses workload identity or temporary credentials, not personal credentials.
- [ ] State locking is enabled and its protection scope is understood.
- [ ] Versioning/backups are enabled and restorable.
- [ ] Retention preserves sufficient recovery points and does not delete state versions prematurely.
- [ ] Saved plans, backups, and logs are protected like state.
- [ ] Audit logging covers state reads/writes, policy changes, and key operations.
- [ ] Restore procedures are rehearsed and have designated approvers.

## Self-Check Exercises

1. What risks do encryption in transit and encryption at rest protect state against?
2. Why does encryption at rest not replace IAM/RBAC?
3. How does state locking differ from versioning and backups?
4. When using the S3 backend, how does bucket versioning aid state recovery?
5. Why must lifecycle expiration be reviewed alongside RPO/RTO requirements?
6. Why are workspaces not automatically a security boundary between production and development?
7. When restoring state, what details must be verified before writing to the production backend?

You have completed this lesson when you can propose an encrypted backend with per-environment access control, versioning/backups, and appropriate retention; and describe a controlled state recovery workflow that preserves resource mapping integrity.

In Terraform, state is a critical operational asset that may contain sensitive data. Combine encryption, least privilege, locking, versioning, backups, auditing, and retention into a unified policy; then validate that policy through recovery drills rather than relying solely on the fact that a backend was configured.
