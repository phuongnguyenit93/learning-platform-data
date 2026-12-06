# Selecting a Backend by Storage, Locking, and Access Control Capabilities

**Chapter: State Backends and Locking**

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, learners practice managing infrastructure with Terraform and HCL, from providers, resources, and modules to plan/apply workflows and dependency graphs. When multiple people or pipelines jointly manage infrastructure, where Terraform state is stored directly impacts collaboration, consistency, security, and post-incident recovery. The backend determines where Terraform stores state and what mechanisms are used to coordinate operations.

Selecting a backend requires evaluating at least three capability areas: state storage and recovery, state locking during concurrent operations, and access control over who can read or write data. A suitable backend helps teams share a single source of state, reduce conflicts, and meet the operational requirements of each environment.

## 1. What Is a Backend?

A backend is the component Terraform uses to store state and, depending on the backend type, perform related operational functions such as locking or remote execution. If no other backend is declared, Terraform uses the **local backend**, storing state on the machine running Terraform.

With a remote backend, state is stored in a remote service. People or pipelines with appropriate permissions can work against the same state without manually passing state files via Git, email, or other sharing channels.

The backend is typically declared in the **terraform** block:

~~~hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "network/production/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
~~~

This example uses the Amazon S3 backend. State is stored in the object with the specified key; storage encryption is enabled per the backend configuration, and locking uses the S3 backend's lock file mechanism in Terraform versions that support this option. Credentials for accessing AWS should be supplied via an IAM role, credential chain, or protected environment variables, not written directly into the configuration.

## 2. Distinguishing Backend, Provider, and State

These three concepts are related but serve different roles:

| Component | Role | Example |
|---|---|---|
| Provider | Communicates with APIs to read, create, update, and delete resources | AWS, Azure, Google Cloud |
| State | Stores bindings between resource addresses and real objects, along with managed attributes | terraform.tfstate |
| Backend | Determines where state is stored and which state management mechanisms the backend supports | local, S3, GCS, AzureRM, Consul, HCP Terraform |

The provider manages resources on the target platform. The backend manages where Terraform stores state data. For example, a configuration can use the AWS provider to create a VPC, while storing state in the S3 backend. S3 does not replace the AWS provider; it is where Terraform stores and locks state.

Do not choose a backend solely based on the cloud provider in use. A team deploying to AWS can still use HCP Terraform or another backend if it fits organizational requirements.

## 3. Backend Selection Criteria

Before choosing a backend, identify the team and environment requirements:

1. **Storage location:** Which system, region, and account must hold the state?
2. **Shareability:** Do multiple people and pipelines need to share the same state?
3. **State locking:** Does the backend support locking during concurrent operations?
4. **Access control:** Can read, write, delete, and administrative permissions be restricted by role?
5. **Encryption:** Is data encrypted in transit and at rest?
6. **Versioning and recovery:** Can a previous state snapshot be restored?
7. **Audit:** Is it logged who accessed or modified state?
8. **Operability:** Does the team have the capability to manage the service, credentials, backups, and backend incidents?
9. **CI/CD integration:** Can pipelines authenticate securely and use the same backend consistently?
10. **Cost and availability:** Does the service meet cost, latency, region, and SLA requirements?

There is no single optimal backend for every organization. For personal labs, the local backend may suffice. For teams deploying to production, a remote backend with locking, centralized access permissions, versioning, and auditing is usually more appropriate.

## 4. Local Backend

The local backend stores state on the machine running Terraform. This is the default choice when no other backend is declared.

Example:

~~~hcl
terraform {
  backend "local" {
    path = "terraform.tfstate"
  }
}
~~~

If no backend block is declared, Terraform still uses the local backend with the default location in the working directory.

**Advantages:**

- Easy to get started; no remote storage service needs to be created.
- Suitable for learning, testing, and small configurations managed by one person.
- No need to configure access permissions for a separate backend system.

**Limitations:**

- State resides on a local machine and risks being lost if the device fails or the directory is deleted.
- Sharing state among multiple people is difficult if files must be copied manually.
- Does not provide centralized locking for collaborative teams.
- Backup, versioning, access control, and auditing depend on the filesystem and external processes.

Do not use Git as a state synchronization mechanism. Committing state to a repository can expose sensitive data and create competing copies of state. For teams, use an appropriate remote backend instead of passing state files around.

## 5. Remote Backends and Collaboration Benefits

A remote backend stores state in a remote service, allowing Terraform runs to access the same data source according to granted permissions.

Common benefits:

- State is stored centrally rather than on personal machines.
- Multiple people and pipelines share a single state in a controlled manner.
- The backend may support locking to prevent multiple concurrent writes.
- The storage service can provide encryption, versioning, auditing, and access policies.
- CI/CD workflows can run from runners without manually transferring state.

A remote backend does not automatically guarantee security. Administrators still need to configure least-privilege permissions, encryption, versioning, auditing, and credentials. If state read permissions are too broad, sensitive data in state can still be accessed.

## 6. Comparing Common Backends

The following backends illustrate common options. Specific capabilities depend on the Terraform version, backend configuration, and storage service.

| Backend | State Storage Location | Locking Mechanism | Key Evaluation Points |
|---|---|---|---|
| Local | File on the machine running Terraform | No remote lock for teams | Backups and file permissions are managed by the operator |
| S3 | Object in Amazon S3 | S3 lock file on supported versions; legacy configs may use DynamoDB locking | IAM, bucket policy, encryption, versioning, audit |
| GCS | Object in Google Cloud Storage | Backend generation/precondition mechanism | IAM, bucket versioning, retention, and audit |
| AzureRM | Blob in Azure Storage | Blob lease | RBAC, storage encryption, network access, and service soft delete/versioning |
| Consul | Consul key/value store | Consul locking mechanism | ACLs, cluster availability, and Consul operations |
| HCP Terraform / Terraform Enterprise | HashiCorp managed state service | Managed run/state service with locking mechanism | Workspaces, team permissions, policy, audit, and execution model |

Verify features against the backend documentation and the Terraform version in use. Do not infer that a backend supports locking merely because the storage service allows multiple clients to access objects concurrently.

## 7. S3 Backend: Storage, Encryption, and Locking

The S3 backend stores state in an object within a chosen bucket. An illustrative configuration:

~~~hcl
terraform {
  required_version = ">= 1.10.0"

  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "platform/production/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
~~~

In this example, `use_lockfile = true` uses the lock file mechanism supported by the S3 backend in Terraform 1.10 and later. If using a different version or legacy configuration, check the corresponding backend documentation and select a supported locking mechanism.

Controls to consider:

- Enable server-side encryption for state objects; consider an organization-managed KMS key if policy requires it.
- Enable versioning so previous snapshots can be restored.
- Use bucket policies and IAM policies to restrict read/write permissions to the exact bucket and prefix.
- Restrict object deletion and version deletion permissions.
- Enable access auditing consistent with organizational requirements.
- Use TLS when accessing S3 and protect runner credentials.
- Separate keys/prefixes by module, environment, or state scope to reduce confusion.

This example contains no access keys or secret keys. The S3 backend should obtain credentials via the AWS credential chain, an IAM role, or an organization-managed authentication mechanism.

## 8. GCS and AzureRM Backends

### 8.1. Google Cloud Storage

The GCS backend stores state in a bucket object. Example:

~~~hcl
terraform {
  backend "gcs" {
    bucket = "company-terraform-state"
    prefix = "network/production"
  }
}
~~~

Factors to consider:

- IAM roles grant only the necessary permissions to the service account or workload identity.
- Enable object versioning if restoring older state versions is needed.
- Configure retention and protect the bucket against accidental deletion.
- Monitor audit logs and restrict bucket administration permissions.
- Verify encryption configuration and organizational storage region requirements.

The GCS backend uses a generation/precondition-based synchronization mechanism to support locking and prevent concurrent overwrites. Check the backend documentation for your running Terraform version.

### 8.2. AzureRM

The AzureRM backend stores state in an Azure Storage blob:

~~~hcl
terraform {
  backend "azurerm" {
    resource_group_name  = "rg-terraform-state"
    storage_account_name = "companytfstate"
    container_name       = "tfstate"
    key                  = "network/production.tfstate"
  }
}
~~~

Azure Blob Storage provides a lease mechanism to support state locking. Access permissions can be managed via Azure RBAC and Azure-supported authentication mechanisms.

Factors to consider:

- Scope permissions accurately to the storage account, container, and blob.
- Prefer workload identity or authentication mechanisms that do not store long-lived secrets.
- Check network restrictions, private endpoints, and access policies.
- Enable versioning/soft delete features appropriate for the service and recovery requirements.
- Monitor audit logs and protect storage account administrative permissions.

## 9. HCP Terraform and Terraform Enterprise

HCP Terraform and Terraform Enterprise provide a centralized workspace and state management model, along with operational features depending on the plan and deployment configuration. Depending on the model, they can coordinate remote runs, retain execution history, manage team permissions, enforce policies, and provide approval workflows.

A cloud integration configuration can look like:

~~~hcl
terraform {
  cloud {
    organization = "example-platform"

    workspaces {
      name = "network-production"
    }
  }
}
~~~

This is the cloud integration configuration for HCP Terraform/Terraform Enterprise. It differs from object storage backends like S3 or GCS: the platform can manage both workspaces and the execution workflow.

When evaluating this option, assess:

- Workspace mapping and how environments are split.
- Team, user, and service account permissions.
- Remote execution versus local execution.
- Policy checks, approvals, variable sets, and secret handling.
- Audit history, state versions, and recovery capabilities.
- Network connectivity from remote runners to internal APIs.

Do not place HCP Terraform tokens directly in configuration files or repositories. Use environment variables or a platform-supported authentication mechanism.

## 10. What Problem Does State Locking Solve?

State locking is a mechanism that locks state while a write-capable operation is underway, if supported by the backend. The goal is to prevent two Terraform processes from updating the same state simultaneously and losing or overwriting each other's changes.

A scenario without locking:

1. Pipeline A and pipeline B both read state snapshot S0.
2. A creates resource X and writes snapshot S1.
3. B, based on S0, creates resource Y and writes snapshot S2.
4. If B overwrites state without detecting the change, X's binding may be lost from the new state.

With locking, only one process can hold the lock for that state at a time. Other processes must wait or receive a message that the state is locked.

State locking protects state; it does not lock all cloud resources. Users can still modify resources via the console or API if permissions allow; that is a source of drift that locking does not prevent.

## 11. Lock Timeouts and Handling State Locks

Terraform has the **-lock-timeout** option to wait for a lock for a specified duration:

~~~bash
terraform plan -lock-timeout=5m
terraform apply -lock-timeout=5m
~~~

If the state is locked by another process, Terraform can wait until the lock is released. If the time expires, the operation stops with a lock error.

Do not use **-lock=false** in normal workflows. Disabling locking can allow multiple processes to write state concurrently and cause inconsistency.

When encountering a leftover lock:

1. Identify which process or pipeline is holding the lock.
2. Check whether the job is still running, waiting on an API, or hung.
3. Only take action on the process after understanding the operation and state status.
4. Only use **terraform force-unlock LOCK_ID** when you confirm the lock was abandoned and no legitimate process is using the state.
5. After releasing the lock, run a plan to verify state and resources.

Force-unlock only releases lock metadata; it does not restore state and does not cancel a running cloud operation. Misusing it can allow two processes to write state concurrently.

## 12. Backend Locking Does Not Replace Other Protection Layers

The following mechanisms address different problems:

| Mechanism | What Does It Protect? | Does Not Replace |
|---|---|---|
| State locking | Prevents concurrent state writes | IAM, backups, API rate limits |
| Backend encryption | Protects data at rest/in transit per configuration | Access permissions and auditing |
| IAM/RBAC | Restricts who can read/write/delete state | Encryption and recovery |
| Versioning/backup | Restores previous snapshots | Locking and access control |
| Audit log | Tracks accesses and changes | Preventing all unauthorized access |
| CI/CD approval | Controls who is permitted to deploy | State consistency if locking is missing |

A backend with locking that grants state read permissions to too many people still risks data exposure. A bucket with versioning but without locking can still experience concurrent writes. Appropriate control layers must be combined.

## 13. Backend Configuration and Backend Block Limitations

The backend block has several important limitations:

- The backend must be determined before Terraform initializes state; input variables, locals, or data sources cannot be used to dynamically compute backend configuration.
- Backend configuration cannot reference resources or outputs in the same configuration.
- Each root module configures only one backend at a time.
- Changing backend configuration typically requires re-running **terraform init**.
- Sensitive credentials should not be placed directly inside the backend block.

Example using partial configuration:

~~~hcl
terraform {
  backend "s3" {}
}
~~~

Non-sensitive parameters can be supplied during initialization:

~~~bash
terraform init -backend-config="bucket=company-terraform-state" -backend-config="key=network/production.tfstate" -backend-config="region=ap-southeast-1"
~~~

A separate backend configuration file can be used to manage non-sensitive parameters. However, that file should be controlled in the repository and must not contain credentials.

Terraform stores initialized backend metadata in the **.terraform** working directory. Therefore, `.terraform` should not be treated as casually shareable data; it may contain the merged backend configuration. Protect this directory and do not commit it to the repository.

## 14. Providing Credentials for the Backend

The backend needs to authenticate with the state storage system. How credentials are provided depends on the backend and platform:

- AWS: IAM role, instance profile, web identity, credential chain, or protected environment variables.
- Google Cloud: workload identity, service account impersonation, or equivalent authentication mechanism.
- Azure: managed identity, workload identity, or service principal per policy.
- HCP Terraform: token supplied via environment variables or credential store.
- Consul: token/ACL per Consul's authentication mechanism.

General principles:

1. Do not hard-code access keys, secret keys, passwords, or tokens in HCL.
2. Do not commit backend files containing credentials.
3. Grant least-privilege access to the specific bucket, container, object key, or workspace needed.
4. Prefer workload identities and short-lived credentials.
5. Rotate and revoke credentials per policy.
6. Avoid printing environment variables or backend configuration to logs.

State access permissions should be separated from cloud resource management permissions whenever possible. A pipeline may need permission to write state, while only needing cloud permissions corresponding to the resources that pipeline manages.

## 15. Migrating from a Local Backend to a Remote Backend

When a team begins collaborating or needs centralized state storage, state can be migrated from a local backend to a remote backend. The migration must be executed in a controlled manner to avoid creating two independent states managing the same set of resources.

High-level workflow:

1. Create the target bucket, container, or workspace.
2. Configure encryption, versioning, locking, IAM/RBAC, and auditing.
3. Update the backend block in the root module.
4. Stop other pipelines and Terraform operations using the old state.
5. Back up the current state and verify the correct workspace.
6. Run **terraform init -migrate-state** to instruct Terraform to migrate state to the new backend.
7. Confirm state was migrated and the new backend can read it.
8. Run a plan to verify there are no unexpected changes.
9. Update CI/CD and access permissions so all runs use the new backend.

Example:

~~~bash
terraform init -migrate-state
terraform workspace show
terraform state list
terraform plan
~~~

The **-migrate-state** option tells Terraform to migrate the existing state when the backend configuration changes. Carefully read all confirmations and prompts during init; do not ignore warnings or proceed if you are unsure which state is being migrated.

## 16. Distinguishing -migrate-state and -reconfigure

These two options serve different purposes:

| Option | Purpose | When to Use |
|---|---|---|
| **-migrate-state** | Migrates current state to a new backend or new backend configuration | When you want to keep and move managed state |
| **-reconfigure** | Discards previously initialized backend info and reinitializes using the current configuration without automatically migrating state | When you want to reconfigure the backend and have a clear plan for state |

Do not use **-reconfigure** assuming that state will be moved automatically. If the goal is to migrate state, follow the **-migrate-state** workflow and verify the result.

## 17. Backends, Workspaces, and Keys/Prefixes

A single backend can store multiple states. How they are separated depends on the backend:

- S3 typically uses bucket and key; workspaces can create separate state paths per backend rules.
- GCS uses bucket and prefix.
- AzureRM uses storage account, container, and key.
- HCP Terraform uses workspaces as the unit of state management.
- Consul uses configured paths/keys.

Example key/prefix organization:

~~~text
terraform-state/
├── network/
│   ├── development.tfstate
│   └── production.tfstate
├── application/
│   ├── development.tfstate
│   └── production.tfstate
└── data/
    ├── staging.tfstate
    └── production.tfstate
~~~

Key/prefix names should clearly indicate the module, environment, and ownership scope. Avoid sharing a key across multiple independent root modules. Verify the backend's workspace rules to prevent two workspaces or configurations from writing to the same state object.

Workspaces help separate state, but they do not automatically create a security boundary. If production requires independent permissions, credentials, lifecycle, and deployment workflows, consider a separate backend or account.

## 18. State Protection and Recovery Capabilities

State may contain sensitive attributes, so the backend must be protected as a critical data store.

Protection checklist:

- Encrypt data in transit and at rest.
- Enable versioning or snapshot retention as required.
- Restrict permissions to read, write, delete objects, and delete versions.
- Enable state locking if supported by the backend.
- Enable audit logging and monitor administrative actions.
- Separate backend administration permissions from day-to-day infrastructure apply permissions where appropriate.
- Protect credentials and prefer workload identities.
- Maintain a tested state recovery procedure.
- Never store state or state backups in public repositories.

When recovery is needed:

1. Stop active apply runs targeting that state.
2. Identify the workspace, backend key, and snapshot to restore.
3. Check the snapshot's serial, timestamp, and origin.
4. Make a copy of the current state before restoring.
5. Restore the snapshot using the backend's versioning/backup mechanism.
6. Run a plan to reconcile against actual infrastructure.
7. Only resume applying once bindings and impacts are confirmed.

Do not restore an older snapshot without evaluating infrastructure changes that occurred after that snapshot was created. Rolling back state does not automatically roll back cloud resources.

## 19. Common Mistakes When Selecting and Operating a Backend

| Mistake | Consequence | Remediation |
|---|---|---|
| Using a local backend for a multi-person team | State is hard to share and easily produces conflicting copies | Switch to an appropriate remote backend |
| Two root modules sharing the same state key | Stacks overwrite or manage each other's resources | Design distinct keys/prefixes by ownership |
| Assuming remote backends always have locking | Concurrent runs can occur and overwrite state | Verify locking is supported and properly configured |
| Using **-lock=false** to bypass lock errors | Risk of multiple processes writing the same state | Verify the lock-holding process and use lock timeout |
| Force-unlocking while a process is still running | Two applies can write to state concurrently | Only force-unlock once confirmed the lock is stale |
| Putting credentials in the backend block | Exposes secrets in repositories or local metadata | Use credential chains and secret stores |
| Not enabling versioning/backups | Difficult to recover state after accidental write or deletion | Enable versioning and test restoration |
| Using **-reconfigure** expecting migration | The new backend may lack the old state | Use **-migrate-state** when state needs to be moved |
| Not verifying workspace/key | Risk of impacting the wrong environment | Confirm workspace and backend before plan/apply |
| Thinking locking prevents console changes | Drift can still occur | Use IAM/RBAC, auditing, and change management workflows |

## 20. Pre-Deployment Backend Verification Workflow

Before running plan/apply in an environment:

1. Confirm the root module and backend block being used.
2. Check that the backend has been initialized with **terraform init**.
3. Confirm the workspace and state key/prefix.
4. Verify read/write state permissions of the executing identity.
5. Verify locking is supported and no other process holds the lock.
6. Check encryption, versioning, and auditing per policy.
7. Confirm credentials come from a secure source, not inside HCL.
8. Run a plan and review it before applying.
9. After applying, confirm state is updated and the lock is released.

Basic verification commands:

~~~bash
terraform init
terraform workspace show
terraform state list
terraform plan -lock-timeout=5m
~~~

These commands illustrate the verification workflow. In production, approval gates, saved plans, access policies, and post-deployment checks are required per organizational standards.

## 21. Conclusion

The backend determines where Terraform stores state and what operational capabilities the team can use. A local backend works well for learning or personal work; a remote backend is generally better for teams and production environments requiring shared state, locking, encryption, versioning, centralized access control, and auditing.

Choose a backend based on storage, locking, access control, recovery, CI/CD, and operational capacity requirements. Configure credentials securely, separate state keys by ownership, understand the difference between **-migrate-state** and **-reconfigure**, and verify the workspace before every run. These controls ensure state always has a reliable storage source and reduce conflict risk when multiple people jointly manage infrastructure.
