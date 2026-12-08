# Managing Terraform State, Locking, and Backend Access Control

> **Chapter:** IaC and Automation  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Application Context:** Building and operating Alibaba Cloud infrastructure with Infrastructure as Code (IaC), spanning RAM, VPC, ECS, OSS, and RDS through containers, automated deployment, monitoring, security, and cost control.

## 1. Learning Objectives

After completing this lesson, learners will be able to:

1. Explain the role of **Terraform state** in mapping IaC configurations to live resources on Alibaba Cloud.
2. Distinguish **local state**, **remote state**, **backend**, **state locking**, **workspaces**, **state file versions**, and **drift**.
3. Design an **Alibaba Cloud OSS** backend with encryption, private buckets, **Tablestore locking**, and isolated state keys across environments.
4. Define least-privilege RAM permissions for backend admins, CI/CD runners, and auditors while preventing credential leaks via source code, plan artifacts, or state.
5. Initialize, migrate, and inspect state using appropriate Terraform commands without two processes overwriting each other.
6. Diagnose lock errors, permission failures, wrong state paths, and lost state, and coordinate safe recovery.
7. Propose testing and backend protection workflows for a Spring Boot application running on ECS/ACK with VPC, ALB, OSS, and RDS.

**Running Scenario:** A development team deploys an online store on Alibaba Cloud with Terraform. Engineer A updates a security group, Engineer B deploys RDS simultaneously, and CI/CD also runs `terraform apply`. If everyone uses different state files or lacks locking, Terraform can misinterpret existing resources and trigger unintended changes.

## 2. What Is Terraform State and Why Does It Matter?

Terraform describes desired infrastructure in `.tf` files. When managing resources, Terraform maintains **state** to record the link between each **resource address** in the configuration and the corresponding provider **resource ID and attributes**.

Illustrative mapping:

| Terraform configuration | Object on Alibaba Cloud | Information Terraform tracks |
| --- | --- | --- |
| `alicloud_vpc.shop` | A specific VPC | VPC ID, CIDR, and provider-returned attributes |
| `alicloud_vswitch.app` | A vSwitch inside the VPC | vSwitch ID, VPC ID, zone, and dependencies |
| `alicloud_security_group.web` | Security group | Security Group ID, rules, and managed state |
| `alicloud_instance.app` | ECS instance | Instance ID, configuration, and API-fetched attributes |

Terraform relies on state to decide which resources to **create, update, replace, or destroy**, and to detect differences after refreshing from APIs. State is typically JSON containing fields like `lineage`, `serial`, resource addresses, IDs, attributes, and outputs.

**State is not the sole source of truth about the real world:** live infrastructure can be modified manually outside Terraform, producing **drift**. Terraform combines configuration, state, and remote API reads to compute a plan; corrupted or mispointed state can produce dangerous plans.

### 2.1. Why Should `terraform.tfstate` Never Be Pushed to Git?

- It can contain **passwords, tokens, connection strings, database properties, and network details** readable once decrypted.
- Anyone cloning the repository gains access to sensitive details they do not need.
- Concurrent commits from two engineers create merge conflicts, risking older state overwriting newer state.
- Git lacks appropriate state locking for live Terraform runs, and Git history retains secrets even after a file is deleted in a later commit.

Setting **`sensitive = true`** on variables or outputs hides certain values in CLI output, **it does not strip sensitive data from state**. Treat the entire state file as sensitive data.

### 2.2. Local State vs. Remote State

| Criterion | Local state | Remote state in OSS |
| --- | --- | --- |
| Storage location | Caller's machine, default `terraform.tfstate` | Object inside an OSS bucket |
| Best suited for | Solo learning and small experiments | Team collaboration and CI/CD |
| Sharing | Requires manual file transfer | Any authorized runner shares the same backend |
| Locking | Local OS locks where supported; does not protect copied files across machines | Tablestore locking **when configured** |
| Recoverability | Depends on local disk and backups | Supports OSS versioning, access controls, and retention |
| Security | Depends on workstation/file protection | IAM/RAM, private bucket, SSE, TLS, auditing |

Remote state reduces conflict risks, yet **does not automatically enable locking, assign proper permissions, or configure backups**. All three must be explicitly designed.

## 3. Distinguishing State, Backend, Locking, and Workspaces

| Concept | Role | Pitfall to avoid |
| --- | --- | --- |
| **State** | Snapshot mapping managed resources | Treating state as a config file to hand-edit freely |
| **Backend** | Storage layer where Terraform reads/writes state; some support locking | Assuming an OSS bucket provides locking without Tablestore |
| **Lock** | Blocks concurrent processes from mutating active state | Bypassing locks whenever a pipeline waits |
| **State key/path** | Object path of the state inside OSS | Pointing dev, staging, and prod to the same object |
| **Workspace** | Separates multiple states within one config/backend | Treating workspaces as IAM/account security boundaries |
| **Root module** | Execution unit typically owning one state | Putting an entire organization into one giant state |
| **Provider** | Calls Alibaba Cloud APIs to manage resources | Confusing provider permissions with backend permissions |
| **Plan artifact** | Serialized execution plan | Uploading sensitive plan files to public artifacts |

### 3.1. How State and Locking Work Together

~~~mermaid
sequenceDiagram
    participant DevA as Runner A
    participant DevB as Runner B
    participant OTS as Tablestore Lock Table
    participant OSS as OSS State Object
    participant Cloud as Alibaba Cloud APIs
    DevA->>OTS: Request lock for state S
    OTS-->>DevA: LockID granted
    DevB->>OTS: Request lock for state S
    OTS-->>DevB: Already locked / wait or fail
    DevA->>OSS: Read state S
    DevA->>Cloud: Read/apply changes
    Cloud-->>DevA: Resource results
    DevA->>OSS: Write updated state S
    DevA->>OTS: Release lock S
    OTS-->>DevB: May retry acquiring lock
~~~

When the backend supports locking, Terraform automatically acquires a lock for state-mutating operations. Commands still execute **on the local machine or CI runner** and call Alibaba Cloud APIs directly; an OSS backend does not turn Terraform into a remote execution service.

**Locks do not replace change reviews:** a previously approved plan can become stale if resources change beforehand, even when each run acquires a lock.

## 4. OSS + Tablestore Backend Architecture

Alibaba Cloud's OSS backend combines:

- **OSS bucket:** stores `.tfstate` objects with optional versioning, server-side encryption, and audit logs.
- **Tablestore instance/table:** stores backend lock records per state, preventing concurrent writes when `tablestore_table` is configured.
- **RAM role/STS:** grants backend access and infrastructure management permissions to authorized runners/users.
- **Terraform CLI or CI/CD runner:** talks to OSS/Tablestore for state and provider APIs for VPC/ECS/RDS/OSS/ALB.
- **KMS/OSS SSE:** protects state at rest; TLS protects data in transit.

~~~mermaid
flowchart TB
    A["Authenticated developer"] --> CI["CI/CD: plan → approve → apply"]
    B["Runner via RAM Role / STS"] --> CI
    CI --> TF["Terraform OSS backend"]
    TF --> OTS["Tablestore: LockID, state lock"]
    TF --> OSS["OSS private bucket: state object"]
    CI --> API["Alibaba Cloud APIs: VPC, ECS, RDS, ALB, OSS"]
    OSS --> V["OSS Versioning / Encryption / Logging"]
    CI --> Audit["Audit log + redacted pipeline logs"]
~~~

**Bootstrap prerequisite:** the OSS bucket and Tablestore lock table must **exist before** application Terraform runs `init` on the backend. Bootstrap them via an approved admin procedure or a separate bootstrap root module/account. Never store the backend's own infrastructure solely inside the remote state that depends on it.

## 5. Preparing Backend Infrastructure

### 5.1. Creating a Dedicated OSS Bucket for State

Choose an approved region—such as Singapore `ap-southeast-1`—aligned with data residency, cost, and network rules. **Bucket names must be globally unique across OSS**; example names in this lesson are placeholders to replace before use.

Bucket setup checklist:

1. Use a clear name, e.g., `org-tfstate-example`.
2. Set **bucket ACL to private** and enable **Block Public Access**.
3. Enable **server-side encryption** (SSE-OSS/AES256 or SSE-KMS per policy). If using KMS, ensure operational roles hold required key permissions.
4. Enable **versioning** so prior state versions can be restored after accidental overwrites or deletions.
5. Grant RAM/bucket policies only to principals that truly need state read/write access.
6. Enable **logging, anomalous access alerts, and retention policies**; do not configure lifecycle rules that prematurely purge recovery history.
7. Separate buckets or prefixes logically by **account, team, and environment**, keeping in mind that **a prefix is not a security boundary** if a RAM policy grants bucket-wide read access.

**Versioning is not locking.** Versioning provides historical snapshots for recovery, whereas locking prevents concurrent mutations. High-rigor operations need both.

### 5.2. Creating the Tablestore Lock Table

Per Terraform OSS backend documentation, the lock table must have a **primary key named exactly `LockID` of type `String`**.

Checklist:

1. Provision a Tablestore instance in a region and network reachable by Terraform runners.
2. Create the lock table, e.g., `terraform_locks`, with primary key `LockID` (`String`).
3. Copy the **exact Tablestore endpoint** from the console; Internet and VPC endpoints differ.
4. Verify CI/CD roles have permissions to read, write, and delete lock records as needed.
5. Avoid TTL/lifecycle rules that expire locks while a long Terraform job is still running; test thoroughly if auto-cleanup is considered.
6. Protect the lock table from direct user edits or deletions and from colliding configurations.

Multiple states can share one lock table because the backend keys records by **state path/`LockID`**. Still, splitting lock tables by security domain or account can simplify permission management and recovery.

### 5.3. Separating Backend Admin Rights from Deployment Rights

| Role | OSS state bucket | Tablestore lock table | Alibaba Cloud infrastructure |
| --- | --- | --- | --- |
| **Bootstrap admin** | Create/configure bucket, versioning, policies | Create instance/table | Create bootstrap resources |
| **CI plan runner** | Read state plus backend lock/metadata perms | Required lock operations | Read resources and permissions needed for planning |
| **CI apply runner** | Read/write state under assigned path | Acquire/write/release locks for state | Create/modify/delete approved resources |
| **Developer** | Typically no direct write access to prod state | No direct manipulation of prod locks | Role-scoped dev/test permissions |
| **Auditor** | Read metadata/logs when needed without raw state download | Inspect lock change trails if needed | Read resources/audits |
| **Break-glass responder** | Conditional/approved emergency access | Permission to resolve stuck locks | Procedure-governed emergency rights |

**Note:** `terraform plan` often acquires a state lock and calls read/refresh APIs; never assume granting only `oss:GetObject` lets a plan runner function. Determine backend permissions based on **operation type and Terraform version**, then test with a restricted identity.

## 6. Configuring OSS and Tablestore Backend in Terraform

Example `backend.tf` for **a shop application's isolated production state**:

~~~hcl
terraform {
  required_version = ">= 1.6.0"

  backend "oss" {
    bucket              = "org-tfstate-example"
    prefix              = "apps/shop/prod"
    key                 = "terraform.tfstate"
    region              = "ap-southeast-1"

    # Instance name and endpoint are illustrative only.
    tablestore_endpoint = "https://shop-state-lock.ap-southeast-1.ots.aliyuncs.com"
    tablestore_table    = "terraform_locks"

    acl     = "private"
    encrypt = true
  }
}
~~~

**Field reference:**

| Field | Meaning | Misconfiguration risk |
| --- | --- | --- |
| `bucket` | Pre-existing OSS bucket | Reads/writes fail on missing bucket or hit wrong bucket |
| `prefix` | Path prefix for state | Environment points to wrong prefix |
| `key` | State filename | Dev and prod sharing a key collide on resources |
| `region` | Region of the OSS bucket | Endpoint errors or cross-region access failure |
| `tablestore_endpoint` | Endpoint of the Tablestore instance | Runner cannot connect or hits wrong instance |
| `tablestore_table` | Lock table name | No locking or lock-creation errors |
| `acl` | Object ACL applied to state | State exposed to unintended readers |
| `encrypt` | Requests OSS SSE AES256 | State fails encryption policy requirements |

With the default workspace above, state typically lands at `apps/shop/prod/terraform.tfstate`. Named workspaces follow backend-specific path conventions; **verify actual paths in the OSS console or authorized tools** rather than guessing formatting across workspaces.

**Important:** `encrypt = true` in the Terraform OSS backend uses OSS server-side **AES256** encryption. If policy requires **SSE-KMS with a customer-managed key**, configure bucket/KMS encryption policies explicitly and verify actual objects, decrypt permissions, and version support—never assume `encrypt = true` selects a specific KMS key.

### 6.1. Backend Initialized Before Providers

The `backend` block lives inside `terraform {}` and is initialized during `terraform init`. It **cannot reference** `var.*`, `local.*`, data sources, or resource outputs from the same configuration. **Invalid** example:

~~~hcl
# Invalid: backend blocks cannot reference input variables like this.
terraform {
  backend "oss" {
    bucket = var.state_bucket
  }
}
~~~

To parameterize per environment, use **partial backend configuration** with a non-secret `.tfbackend` file, or generate a static file in the pipeline prior to `init`. Never put AccessKeys in backend configs.

~~~hcl
# In root module, declare only the backend type:
terraform {
  backend "oss" {}
}
~~~

~~~hcl
# File prod.oss.tfbackend (no secrets):
bucket              = "org-tfstate-example"
prefix              = "apps/shop/prod"
key                 = "terraform.tfstate"
region              = "ap-southeast-1"
tablestore_endpoint = "https://shop-state-lock.ap-southeast-1.ots.aliyuncs.com"
tablestore_table    = "terraform_locks"
acl                 = "private"
encrypt             = true
~~~

~~~bash
terraform init -backend-config=prod.oss.tfbackend
~~~

**Handle backend configs carefully:** Terraform caches merged backend settings inside `.terraform/` and can embed them in saved plan files. Even via `-backend-config`, inline secrets can be persisted. Never commit `.terraform/`, `*.tfplan`, or any credential file.

### 6.2. Separating Backend Authentication from Provider Authentication

The backend reads/writes **OSS + Tablestore**. The `alicloud` provider calls **ECS, VPC, RDS, RAM, ALB, OSS...** APIs for managed infrastructure. These two permission sets serve distinct purposes, even if a single RAM role covers both in a lab.

- On laptops: use profiles or temporary STS credentials scoped to dev/test.
- In CI: prefer **RAM roles / temporary STS credentials** issued to the runner via supported mechanisms; minimize long-lived AccessKeys.
- Role switching: the `oss` backend supports `assume_role_role_arn` and related environment variables; check Terraform version compatibility and session limits.
- **Provider authentication** is configured independently in the Alibaba Cloud provider; never assume setting `assume_role_role_arn` on the backend automatically authenticates the provider with the same role.

Environment variables documented for the backend include `ALIBABA_CLOUD_ACCESS_KEY_ID`, `ALIBABA_CLOUD_ACCESS_KEY_SECRET`, and `ALIBABA_CLOUD_SECURITY_TOKEN`, depending on the auth mode. Never echo secret environment variables into logs, shell outputs, or CI artifacts.

## 7. Least-Privilege RAM Policies for the Backend

State protection aims to **prevent unauthorized reads**, **prevent unauthorized writes/deletes**, and **prevent breaking locks**.

### 7.1. OSS Permissions to Review

For a designated state path, an operational role typically evaluates these permissions depending on commands run:

| Need | Typical API/permission | Scope |
| --- | --- | --- |
| Check bucket/prefix and objects | `oss:ListObjects` or required listing actions | Target bucket/path |
| Read state | `oss:GetObject` | Granted state object/prefix |
| Write new state version | `oss:PutObject` | Granted state object/prefix |
| Manage/delete objects when required | `oss:DeleteObject`, versioning perms if truly needed | Restricted grant; avoid for routine runners |
| Inspect bucket metadata/config | Metadata read APIs if required by backend | Specific bucket, never all buckets |

**This is a design guide, not copy-paste policy JSON.** Exact actions, resource ARNs, and conditions must match the APIs your Terraform version actually invokes and current OSS/RAM docs. Some workflows never delete state; avoid granting `DeleteObject` out of habit, while ensuring required list/read metadata actions are not omitted.

**Conceptual OSS ARN format** (substitute real values and verify syntax):

~~~text
Bucket: acs:oss:*:*:org-tfstate-example
Object: acs:oss:*:*:org-tfstate-example/apps/shop/prod/*
~~~

Use a **dedicated bucket for production** or prefix-scoped policies across teams; never grant `oss:*` account-wide to an application CI job.

### 7.2. Tablestore Permissions for Locking

Tablestore permissions use the `ots:` prefix. Typical lock actions include:

- `ots:GetRow`: read lock records.
- `ots:PutRow`: conditionally write locks.
- `ots:DeleteRow`: release locks.
- Any instance/table describe actions required by the backend or auth flow.

Scope permissions to the specific **instance/table** where supported. Never grant `ots:GetRow` alone—runners will be able to read but fail to acquire or release locks. **Never grant permission to drop the entire table or instance to apply runners.**

Conceptual policy scope:

~~~text
Service: Tablestore
Resource: organization's exact lock table
Actions: GetRow, PutRow, DeleteRow (+ required metadata read APIs)
Identity: shop-production-ci-apply-role
Conditions: network and time constraints where supported
~~~

Never grant `ots:*` across all instances just to silence `AccessDenied`. Inspect the denied action in audit logs and adjust minimally.

### 7.3. Bucket Policies, Block Public Access, and Auditing

- Verify **private bucket ACL** and **Block Public Access** after creation rather than assuming defaults.
- Ensure **RAM policies and bucket policies** align, since an explicit deny overrides allow rules.
- Grant production state read access strictly to roles that need it; **reading state can expose every secret inside**.
- Enable logging/auditing for OSS, Tablestore, and policy changes, and restrict access to the logs themselves.
- Require approval for emergency privileges, log grant/revocation timestamps, and review afterward.

## 8. Separating State by Environment and Lifecycle

A practical rule: **every set of resources with its own owner, change cadence, and permissions merits its own state**.

| Root module | Suggested state key | Deployment role |
| --- | --- | --- |
| `foundation/network` | `foundation/network/prod/terraform.tfstate` | Platform team |
| `applications/shop` | `apps/shop/prod/terraform.tfstate` | Shop CI apply role |
| `applications/shop` in staging | `apps/shop/staging/terraform.tfstate` | Shop staging CI role |
| `data/rds` | `data/orders/prod/terraform.tfstate` | Database/platform team |
| `observability` | `shared/monitoring/prod/terraform.tfstate` | SRE role |

Names are examples. Use separate buckets instead of prefixes when stronger **permission isolation**, separate accounts, or distinct backup/retention rules are needed.

### 8.1. Separate State Does Not Mean Zero Dependencies

Applications need VPC IDs or vSwitch IDs from the networking module. Controlled ways to share them:

1. Publish approved **non-sensitive outputs** from the foundation root module.
2. Use provider data sources to look up resources by stable ID or tag.
3. Use a dedicated parameter store or configuration contract with explicit access controls.

`terraform_remote_state` can read root outputs from another state, yet doing so usually requires permission to **read the entire source state snapshot**, including sensitive fields omitted from outputs. Exposing only `vpc_id` **does not limit what the backend credentials can download**. Prefer publishing non-sensitive values explicitly when teams should not read each other's state.

### 8.2. Workspaces and Production Isolation

Terraform CLI workspaces maintain multiple states for a single configuration. However:

- Workspaces do not create separate **Alibaba Cloud accounts**.
- Workspaces do not isolate RAM roles or access controls.
- Anyone with broad backend rights can view or modify states across workspaces.
- Sharing one root increases the risk of applying to the wrong workspace if checks are skipped.
- Environments with divergent architectures (multi-subnet prod, HA databases, stricter approvals) benefit from **separate root modules/backends** rather than workspaces alone.

Enforce naming checks in CI: verify workspace, key, account ID, and region before running `plan`/`apply`. Each job should log non-sensitive backend metadata confirming its target.

## 9. Safe Backend Initialization Workflow

### 9.1. Bootstrap Preparation

**Dependency-ordered sequence:**

1. Platform team creates a private OSS bucket with encryption and versioning.
2. Create Tablestore instance and lock table (`LockID: String`).
3. Grant runner roles/policies and verify connectivity to OSS/Tablestore endpoints.
4. Assign a unique state key per root module and environment.
5. Add the `backend` block to the root module with zero credentials.
6. Provide temporary credentials through a secure channel.
7. Run `terraform init` in the authorized workspace.
8. Run `terraform validate`, `terraform plan`, and inspect state inventory per process.

Example commands for an authorized **dev/test** environment:

~~~bash
terraform init -backend-config=dev.oss.tfbackend
terraform validate
terraform workspace show
terraform state list
terraform plan -lock-timeout=5m
~~~

`terraform state list` prints tracked resource addresses, confirming access to the intended state—though it **does not prove the right account/region** if the state is empty or was moved. Verify provider identity and runner scope separately.

**Never run `terraform apply` in production just to “test if the backend works.”** Validate in a sandbox or alongside an approved change.

### 9.2. Recommended Repository Structure

~~~text
infra/
  bootstrap-backend/         # separate platform root/workflow
  shop/
    backend.tf               # declares backend "oss" {}
    main.tf
    variables.tf
    outputs.tf
    env/
      dev.oss.tfbackend      # contains no secrets
      staging.oss.tfbackend
      prod.oss.tfbackend
  .gitignore
~~~

Sample `.gitignore`:

~~~gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
*.tfplan.*
crash.log
crash.*.log
override.tf
override.tf.json
*_override.tf
*_override.tf.json
*.tfvars
*.tfvars.json
~~~

**Note:** If your organization intentionally version-controls non-secret `*.tfvars` files, adjust `.gitignore` accordingly. Never rely on `.gitignore` in place of secret scanning, repository access controls, and PR reviews.

## 10. Migrating from Local State to the OSS Backend

State migration is critical because real resources can be double-managed or recreated if tracking is lost.

### 10.1. Pre-Migration Prerequisites

- Confirm the **root module, workspace, account, region**, and existing state are accurate.
- Pause **`apply`/`destroy`** on all runners targeting either old or new state.
- Take a controlled state backup with tight read restrictions.
- Provision the OSS backend and Tablestore lock table first, with required roles.
- Confirm no legacy CI job can write concurrently.
- Verify endpoint reachability, versioning, encryption, and policies.

### 10.2. Controlled Migration

~~~bash
# Execute inside the exact approved root module and workspace.
terraform init -migrate-state -backend-config=prod.oss.tfbackend

# After migration completes, verify:
terraform workspace show
terraform state list
terraform plan -lock-timeout=5m
~~~

When Terraform detects a backend change, `terraform init -migrate-state` **attempts to copy existing state** to the new backend. It may prompt for confirmation and handle multiple workspaces. Never confirm prompts without verifying source and destination; never bypass prompts blindly in production automation.

**`terraform init -reconfigure` differs from `-migrate-state`:** `-reconfigure` discards the prior backend config and initializes the new backend **without migrating state**. Using it by mistake leaves the new backend empty and causes `plan` to propose recreating live resources. If that occurs, stop immediately, verify the source state, and follow recovery procedures.

### 10.3. Backing Up State Without Leaking Secrets to Logs

`terraform state pull` fetches remote state and **prints JSON to stdout**. When backing up, redirect to secure temporary storage with tight ACLs, encryption, and retention; **never print state contents into CI logs**.

Example on a hardened admin workstation:

~~~bash
# Example path: use a protected directory only; never commit to Git.
terraform state pull > /secure-backups/shop-prod-before-migration.tfstate
~~~

Once migration is verified, retain backups per retention policy and securely shred obsolete temporary files. **Backups can contain secrets** and carry the same sensitivity classification as production state.

### 10.4. Verifying Migration Success

- `terraform state list` shows all expected resource addresses.
- `terraform plan` does not propose recreating existing infrastructure.
- The state object sits in the **exact expected bucket/key** with private ACL and server-side encryption.
- Concurrent lock tests from two runners in **dev/test** confirm simultaneous writes are blocked.
- Legacy CI jobs are updated so nothing writes to stale local state.
- Check `lineage`/`serial` and object versions if needed without copying raw state into untrusted channels.

## 11. Team Rules for State Locking

### 11.1. Automatic Locking

Terraform locks state automatically for state-writing commands whenever the backend supports it. With OSS, **Tablestore lock table configuration is required for Tablestore-backed locking**.

Safe pipeline flow:

~~~text
Commit / Pull request
    ↓
Lint / validate / security scan
    ↓
terraform init
    ↓
terraform plan (wait for lock within timeout)
    ↓
Review plan + prod approval
    ↓
terraform apply (acquires lock to update state)
    ↓
Record outcome, monitor drift
~~~

Never run two `apply` jobs against the same state simultaneously even with locking enabled: locking prevents concurrent writes, yet a second pipeline waiting on a lock could still apply an outdated plan afterward. Add a **CI concurrency group/queue per state key** to serialize runs and re-plan after upstream merges.

### 11.2. Handling `Error acquiring the state lock`

Normal contention scenario:

~~~text
Runner A: running terraform apply, holding lock for apps/shop/prod
Runner B: runs terraform plan, fails to acquire lock
Outcome: Runner B waits up to -lock-timeout or exits with error
~~~

Response steps:

1. Confirm the actual **state key, workspace, and account** of both runners.
2. Inspect active CI jobs, Terraform processes, and lock creation timestamp.
3. If Job A is healthy and running, **wait** or supply an appropriate `-lock-timeout`.
4. If Job A crashed, verify whether its process or cloud API calls are still active.
5. Only after confirming **no valid writer holds the lock**, consider `terraform force-unlock` under emergency approval.
6. After unlocking, run `plan` and inspect live resources before any `apply`.

Example waiting flags:

~~~bash
terraform plan -lock-timeout=5m
terraform apply -lock-timeout=5m
~~~

**Never pass `-lock=false` to bypass errors** in shared or CI environments. Doing so disables write serialization and risks lost updates or corrupted state.

### 11.3. When Is `force-unlock` Appropriate?

If a Terraform process dies after acquiring a lock, the lock entry may remain orphaned. Terraform provides:

~~~bash
# Execute only after investigating and confirming no active lock owner remains.
terraform force-unlock LOCK_ID
~~~

`LOCK_ID` must match the exact ID printed in the lock error message; never guess it. This command **clears the backend lock record** without modifying cloud resources, and **it does not terminate any running process elsewhere**. If the original job is still alive, force-unlocking allows two concurrent writers.

**Never delete Tablestore rows directly** or hand-edit OSS state objects without an approved recovery plan. Never script `-force` on `force-unlock` merely for convenience; emergency automation requires strict guards and proof that no writer remains.

## 12. Distinguishing Backend Errors from Provider Errors

When `terraform init` or `plan` fails, pinpoint **which layer failed** before modifying policies or resources.

| Symptom | Common cause | What to check |
| --- | --- | --- |
| `NoSuchBucket` or OSS 404 | Wrong bucket/key, missing bucket, or wrong region | Bucket name, region, OSS endpoint, state path |
| OSS `AccessDenied` | RAM/bucket policy, Block Public Access, KMS, expired STS | Actual principal, Action, Resource, OSS logs |
| Tablestore `OTSNoPermissionAccess` | Role lacks lock table permissions | `ots:GetRow/PutRow/DeleteRow` and table/instance policy |
| Cannot reach OTS endpoint | Wrong URL, VPC/Internet routing, DNS/TLS | Official endpoint, routes, network ACLs |
| `Error acquiring the state lock` | Active job holds lock or stale lock left behind | CI jobs, lock metadata, timestamp |
| Plan proposes recreating entire VPC/ECS | Empty backend/wrong path or unmigrated state | Halt apply; compare backend key and source state |
| Provider reports `Forbidden.RAM` | Role lacks permission for ECS/RDS/... | **Provider** permissions and target account |
| `InvalidAccessKeyId` / expired token | Invalid backend/provider credentials or expired STS | Credential source, session TTL, assumed role |
| Backend config changes repeatedly | Runner swapped `.tfbackend` or stale `.terraform` cache | Check active config; re-run `init` properly |
| State lists resource missing/changed in cloud | Drift, manual deletion, or faulty import | `plan`, cloud APIs, ActionTrail history |

### 12.1. Ordered Diagnostic Steps

1. Read the **first error message** and classify it as OSS, OTS, STS, or provider.
2. Confirm the runner uses the **expected backend config and identity** without printing credentials.
3. Check least-privilege permissions for the denied action and inspect explicit denies.
4. Verify bucket/key, endpoint, region, and `LockID` table schema.
5. Check active processes/CI jobs, timeouts, and connectivity for stuck locks.
6. Retry a **non-destructive command** in dev/test or an approved plan.
7. Update RAM, backend, or lock state only with documented evidence; record actions taken.

### 12.2. Why Granting `FullAccess` “Just to Unblock” Is Dangerous

Granting `AliyunOSSFullAccess` or `AliyunOTSFullAccess` in production allows runners to read or delete other teams' state files, lock tables, or bucket policies. Troubleshoot using audit logs to craft minimal policies instead; keep break-glass access time-bound and audited.

## 13. Recovering Lost or Corrupted State

### 13.1. Defense-in-Depth Model

1. **Preventive controls:** private bucket, Block Public Access, tight policies, MFA/STS, encrypted storage/transit.
2. **Write serialization:** Tablestore locking plus CI concurrency queues per state key.
3. **Version recovery:** OSS versioning, pre-migration backups, and version-deletion protections.
4. **Detection:** audit `PutObject`/`DeleteObject`, anomalous lock errors, pipeline failures, unexpected large diffs.
5. **Verified recovery:** read-only `plan` before `apply`, cross-checking live resources and `lineage`/`serial`.

OSS versioning retains historical object versions upon overwrite or adds delete markers upon deletion where configured. It does not replace independent off-bucket/off-account backups if the entire bucket or account is compromised. Old versions also incur storage costs and require managed retention rules.

### 13.2. When State Is Overwritten Incorrectly

Suggested playbook:

1. **Halt all `apply`/`destroy` jobs** for the affected state, open an incident, and identify the impacted key.
2. Preserve evidence: timestamps, logs, object versions, live cloud changes, and writer identity.
3. Compare prior OSS versions and **`lineage`/`serial`** to confirm the snapshot matches the root module.
4. Inspect discrepancies between the candidate state version and live infrastructure, since partial changes may have run.
5. Restore the approved state version through formal procedures rather than ad-hoc copying/overwriting.
6. Run a read-only `terraform plan` to confirm no unexpected creates/deletes before re-enabling CI.

**`terraform state push` is dangerous**: it can overwrite remote state. Terraform validates `lineage` and `serial` to reduce mistakes, yet you should not pass `-force` to override safety checks without an approved recovery plan. Prefer formal backup/version restoration with auditing and plan checks.

### 13.3. When Resources Exist in Cloud but Are Missing from State

- If a real resource exists **outside Terraform management**, evaluate `terraform import` to the right resource address.
- If module/resource addresses changed during refactoring, use **`moved` blocks**, `terraform state mv`, or controlled migration.
- To make Terraform **stop managing** a resource while leaving it running in the cloud, use state removal (`state rm` or `removed` blocks); this detaches management **without immediately deleting cloud resources**.
- If `plan` proposes deleting critical infrastructure after a refactor, **halt `apply`** and inspect state history and causes.

Never run bulk `import`/`state rm`/`state mv` in production just to “turn the plan green” without verifying every real resource matches its target address.

## 14. Real-World Failure Scenarios

### 14.1. Two Engineers Apply Concurrently

**Scenario:** Engineer A runs `apply` to change a VPC route table while CI job B runs `apply` to update a security group, both targeting the same shop root module.

**Without Tablestore locking:** A and B can read the same state snapshot and write conflicting updates, losing changes or leaving state inconsistent depending on timing.

**With locking:** B blocks or fails while A holds the lock. Once A finishes, B fetches the updated state and must **re-plan** if its earlier plan is stale.

**Lesson:** combine locking, CI concurrency queues, and plan review—never rely on just one.

### 14.2. Staging and Production Point to the Same Backend Key

**Symptom:** Running `terraform plan` in staging proposes modifying or recreating production RDS and ECS. An engineer discovers staging used `prod.oss.tfbackend`.

**Response:** halt `apply`; verify workspace, region, account, key, and tracked resource IDs; fix pipeline backend config; re-run `plan` only after confirming state was not corrupted. **Never use `terraform state rm` to purge “unfamiliar” resources**, as they may be live production assets.

**Prevention:** separate state keys, account-scoped RAM roles, CI environment guards, and pre-deploy account ID verification.

### 14.3. CI Job Canceled While Holding a Lock

**Symptom:** New `apply` fails with `Error acquiring the state lock`, though no CI job appears active.

**Response:** check other runners, timeouts, lock metadata, and Alibaba Cloud API activity; once confirmed no writer remains, an authorized operator runs `terraform force-unlock LOCK_ID`. Then run a fresh `plan` to reconcile state against live infrastructure, as the aborted job may have made partial changes.

**Mistake:** immediately running `terraform apply -lock=false` to bypass the error.

### 14.4. Full State Downloaded via `terraform_remote_state`

**Symptom:** An application team only needed a VPC ID, yet received `oss:GetObject` on the networking state containing other sensitive details. Although unused fields were omitted from outputs, their credentials could download the entire state object.

**Fix:** publish VPC/vSwitch IDs via authorized parameter stores, outputs catalogs, or data sources instead of granting full state read access to unrelated teams.

## 15. Production CI/CD Deployment Workflow

Reference pipeline:

| Stage | Actor | Mandatory checks |
| --- | --- | --- |
| PR / review | Developer + reviewer | HCL quality, change intent, secret hygiene, tagging |
| `terraform fmt`/`validate` | CI validate role | Formatting and syntax |
| `terraform init` | CI plan role | Correct backend account/region/key, permissions, and lock |
| `terraform plan` | CI plan role | Proposed changes; flag creates/deletes/replacements |
| Approval | Owner/Platform/Security as required | Approve plan, rollback plan, and blast radius |
| `terraform apply` | CI apply role | Serialized per state key, locked, re-plan if stale |
| Post-apply | CI + SRE | Live verification, health checks, metrics, audit, drift |
| Recordkeeping | Governance system | Commit SHA, approver, state key metadata, no secrets |

### 15.1. Required Technical Conditions

- **Concurrency:** allow at most one `apply` job per state key; independent states may run concurrently when dependencies are coordinated.
- **Identity:** short-lived CI roles scoped per account/environment; never use the Alibaba Cloud root account.
- **Review:** treat `plan` as the contract; never apply stale saved plans after other jobs mutate state.
- **Approval:** `destroy` and edits to RDS/SLB/VPC or critical resources require explicit approval gates.
- **Artifacts:** keep state, saved plans, `.terraform`, and sensitive logs private.
- **Telemetry:** track Terraform failure rates, lock wait times, failed applies, and IAM/OSS policy changes.

### 15.2. Backend Costs

An OSS + Tablestore backend incurs modest costs across:

- State storage and **multiple OSS object versions** when versioning is enabled.
- `GET`/`PUT` request volume, retrieval fees, access logs, and cross-region traffic if runners sit elsewhere.
- Tablestore instance/table capacity and lock read/write operations.
- KMS keys, SSE-KMS operations, and audit logging if used.
- CI runner compute, lock wait time, and incident response overhead.

State files are tiny relative to application data, yet **mission-critical**. Never disable locking or open public read access to cut minor backend costs.

## 16. How Alibaba Cloud IaC Service Differs from Custom Backends

Beyond self-managed Terraform CLI, Alibaba Cloud offers **IaC Service** for tasks, jobs, and resource stacks. Per “Storage and security of Terraform state files” (updated **2026-08-20**):

- **No `backend` block in template:** IaC Service manages state within its own infrastructure; access is governed via RAM and IaC Service APIs/UI without direct bucket downloads.
- **Custom `backend` block:** Terraform uses your configured storage (e.g., an organizational OSS bucket), and you remain responsible for **permissions, encryption, locking, and recovery**.
- Service-managed state suits teams that prefer not to bootstrap/maintain backends themselves, though you must evaluate features, limits, data residency, costs, and workflows against organizational needs.

**Do not assume the two models share the same state paths, permissions, or `force-unlock` steps.** Moving between service-managed state and custom backends requires a planned migration aligned with IaC Service tools and permissions.

## 17. Lab: OSS Backend with Locking in a Lab Environment

**Objective:** Set up a shared Terraform backend for small lab resources, verify locking behavior, and practice troubleshooting without touching production.

**Prerequisites:** A lab account permitted to create an OSS bucket, Tablestore table, and low-cost test resources, with appropriate RAM permissions; Terraform CLI installed; temporary credentials available. Check service pricing beforehand.

### Part A — Design and Bootstrap

1. Diagram **Runner → Tablestore lock → OSS state → Alibaba Cloud provider**.
2. Create bucket `org-tfstate-lab-example` in an authorized region with private ACL, Block Public Access, encryption, and versioning.
3. Create a Tablestore instance and table `terraform_locks` with primary key `LockID` (`String`).
4. Grant the lab CI role least-privilege permissions on the exact OSS bucket/path and Tablestore table.
5. Create root module `shop-lab` with `backend.tf` (or partial backend config) and a unique `key`.
6. Run `terraform init` and `terraform validate`, verifying **backend initialization succeeds** without printing secrets.

### Part B — Deliberate State Inspection

1. Use a minimal lab config and review `terraform plan` prior to `apply`.
2. If authorized to create resources, `apply` one low-cost test resource briefly, then run `terraform state list`.
3. In the OSS console, verify the state object sits at the **exact prefix/key**, private, encrypted, and versioned.
4. Verify Tablestore has `LockID` configured and inspect metrics/history if supported.
5. Edit one harmless attribute in the lab, run `plan`, and record the proposed change. Never hand-edit state JSON.
6. Check the new OSS object version after updating and explain why a new version appeared.

### Part C — Safe Contention Simulation

Demonstrate on paper or with **two authorized lab runners** that a second runner cannot write to the same state while the first holds the lock. If no safe live environment is available for contention tests, walk through simulated error outputs on paper.

- Runner A holds a state operation while Runner B invokes a lock-requiring command.
- Record **state key, lock ID, owner, operation, and timestamp** without secrets.
- Runner B observes wait/failure behavior and uses `-lock-timeout` rather than `-lock=false`.
- Discuss `force-unlock` criteria only; **never `force-unlock` an active job**.
- After Runner A finishes, Runner B acquires the lock and reads fresh state.

### Part D — Lab Report

| Item | Evidence |
| --- | --- |
| Backend | Bucket, region, prefix, and key (redacted as needed) |
| Locking | Tablestore instance/table and `LockID` (`String`) key |
| Security | Private bucket, Block Public Access, encryption, RAM role |
| State | `terraform state list` matching lab resources |
| Collaboration | Demonstration that two runners cannot write concurrently |
| Recovery | Versioning, backups, and stuck-lock resolution procedure |
| Cleanup | Lab resources destroyed via approved plan; bucket/OTS handled after states are cleared |

**Pass criteria:** explain state and locking separately; configure OSS + Tablestore backend; verify backend permissions differ from provider permissions; know when to use `init -migrate-state`; and resolve lock errors without `-lock=false`.

## 18. Common Mistakes and Operational Checklist

| Mistake | Risk | Remediation |
| --- | --- | --- |
| Committing `terraform.tfstate` or `.terraform/` | Config and secret leakage | `.gitignore`, secret scanning, artifact controls |
| Storing secrets in `backend` block | Secrets cached in `.terraform`/plans | Use RAM roles, STS, env vars, or profiles |
| Using OSS without Tablestore locking | Concurrent runs overwrite state | Configure `tablestore_table` with `LockID` |
| Sharing one key across dev and prod | Destroying or altering wrong environment | Separate state keys, accounts, IAM, and pipelines |
| Granting `oss:*`/`ots:*` to all runners | Cross-team state/lock theft or deletion | Scope actions and resources minimally |
| Force-unlocking while a job is still running | Two simultaneous state writers | Verify owner and process before unlocking |
| Passing `-lock=false` on errors | Overwrites and state corruption | Wait for locks; serialize in CI queues |
| Running `init -reconfigure` to migrate state | Empty new backend / missing resources | Use `-migrate-state` with backups and verification |
| Disabling versioning or purging versions too soon | Cannot recover corrupted state | Enforce retention and test restores |
| Storing state alongside public assets | Risk of wrong ACL or bucket policy | Use dedicated private state buckets |
| Sharing `terraform_remote_state` broadly | Exposes entire sensitive state snapshot | Publish non-sensitive outputs via safer channels |
| Assuming `sensitive=true` scrubs state | Secrets remain in state JSON | Avoid secrets in state where possible; encrypt and restrict access |
| Skipping plan review because locking is enabled | Unintended changes still apply | Enforce reviews, approvals, identity, and drift checks |
| Backing up OSS without testing recovery | Backups unusable during incidents | Drill restores and verify `lineage`/`serial` |

**Production deployment checklist:** right account/region/workspace/key → right RAM role → backend locking active → `init` succeeds → plan reviewed → no concurrent writer in CI queue → approved apply → health/monitoring checks → audit trail saved securely.

## 19. Self-Check Questions

1. What does Terraform state store? Why can state hold secrets even when variables are marked `sensitive = true`?
2. Why is OSS remote state **not enough** on its own to stop two engineers from writing concurrently?
3. What primary key name and type must a Tablestore lock table define?
4. What does `encrypt = true` do in the `oss` backend? Does it imply SSE-KMS with a customer-managed key?
5. Why might a CI `plan` runner need lock table permissions even though it only runs plans?
6. What happens if staging and production share the same backend key?
7. When migrating from local state, how does `terraform init -migrate-state` differ from `terraform init -reconfigure`?
8. Why should `terraform apply -lock=false` never be used in production?
9. What evidence must you verify before running `terraform force-unlock`?
10. Why can `terraform_remote_state` create a data-exposure risk for a team that only needs a VPC ID?
11. How does versioning help recover state, and why does it still not replace independent backups?
12. In Alibaba Cloud IaC Service, who manages state if a template specifies a custom backend?

**Hints:** (1) State tracks resource attributes/IDs and may retain plaintext-readable secrets. (2) Locking requires Tablestore. (3) `LockID` / `String`. (4) Enables backend SSE AES256; KMS keys require separate config. (5) Plan/refresh inspects state and the backend acquires locks. (6) Risk of managing/overwriting wrong environment resources. (7) One copies state, the other re-initializes backend config without migrating. (8) Allows concurrent state overwrites. (9) Owner, running job status, lock ID, in-flight API effects. (10) Grants read access to the entire state snapshot. (11) Keeps prior object versions, yet bucket/account compromises still require isolated backups. (12) The user configuring the custom backend owns storage, permissions, and locking.

## 20. Official References

Verify Alibaba Cloud and HashiCorp documentation against **your exact Terraform version, OSS backend, region, RAM policies, and IaC Service behavior**, as parameters and UI paths evolve:

1. [Terraform — OSS backend](https://developer.hashicorp.com/terraform/language/backend/oss) — `bucket/prefix/key`, `tablestore_table`, STS, and `encrypt`.
2. [Terraform — State locking](https://developer.hashicorp.com/terraform/language/state/locking) — automatic locking, `-lock=false`, and force unlock.
3. [Terraform — Backends: state storage and locking](https://developer.hashicorp.com/terraform/language/state/backends) — remote state behavior and `state push` risks.
4. [Terraform — Backend block configuration](https://developer.hashicorp.com/terraform/language/backend) — variable restrictions, partial configuration, and cached secret risks.
5. [Terraform — `terraform init` command](https://developer.hashicorp.com/terraform/cli/commands/init) — `-migrate-state`, `-reconfigure`, `-lock-timeout`.
6. [Terraform — `terraform force-unlock` command](https://developer.hashicorp.com/terraform/cli/commands/force-unlock) — lock ID requirements and unlock mechanics.
7. [Terraform — CLI Workspaces](https://developer.hashicorp.com/terraform/language/state/workspaces) — scope and limitations for isolating credentials/environments.
8. [Alibaba Cloud — Quick start for Alibaba Cloud OSS Backend for Terraform](https://www.alibabacloud.com/help/en/terraform/five-minute-introduction-to-alibaba-cloud-terraform-oss-backend) — OSS state and Tablestore locking.
9. [Alibaba Cloud — Storage and security of Terraform state files](https://www.alibabacloud.com/help/en/terraform/storage-and-security-of-terraform-state-file) — IaC Service managed state vs. custom backend and state security.
10. [Alibaba Cloud — Introduction to Terraform state](https://help.aliyun.com/en/terraform/introduction-to-terraform-state) — team collaboration with remote state.
11. [Alibaba Cloud OSS — Create a bucket](https://www.alibabacloud.com/help/en/oss/user-guide/create-a-bucket-4) — private ACL, encryption, and versioning.
12. [Alibaba Cloud OSS — Block Public Access](https://www.alibabacloud.com/help/en/oss/user-guide/block-public-access) — preventing unintended public exposure.
13. [Alibaba Cloud OSS — RAM Policy](https://www.alibabacloud.com/help/en/oss/user-guide/ram-policy/) — OSS actions, resources, and conditions.
14. [Alibaba Cloud Tablestore — RAM Policy](https://www.alibabacloud.com/help/en/tablestore/tablestore-ram-policy/) — Tablestore authorization.
15. [Alibaba Cloud Tablestore — Authorization policy syntax](https://www.alibabacloud.com/help/en/tablestore/table-store-service/authorization-policy-syntax-and-elements) — `ots:GetRow`, `ots:PutRow`, `ots:DeleteRow`.

---

**Takeaway:** Terraform state is **critical and sensitive operational data**. Safely running Terraform with a team on Alibaba Cloud requires **a least-privilege, encrypted, versioned OSS remote backend**, **Tablestore locking**, **scope-isolated state keys**, **non-concurrent CI/CD writes**, and **tested backup, migration, and recovery procedures**.
