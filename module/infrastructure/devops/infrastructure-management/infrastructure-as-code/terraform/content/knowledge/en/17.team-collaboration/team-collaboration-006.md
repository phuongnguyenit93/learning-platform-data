# Managing State Read Permissions and Resource Modification Permissions Independently

## 1. Why Separate State Permissions and Resource Permissions?

When multiple people work with Terraform, they need different permissions depending on their tasks. One person may need to view a deployment plan to review it, a pipeline needs to read state and create infrastructure, and an operations team might only need to investigate state without being permitted to modify resources.

Terraform operates across two distinct permission domains:

- **Backend/state permissions:** grant access to where Terraform state is stored, to read or write state, and to perform locking operations if the backend supports them.
- **Provider/resource permissions:** allow calling platform APIs to read, create, update, or delete resources.

These two permission groups are not automatically equivalent. Someone authorized to read state does not necessarily need permission to create EC2 instances, VPCs, or databases. Conversely, an identity with permission to read cloud information via a provider is not implicitly authorized to read a workspace's state.

Separating permissions enables teams to:

- Allow reviewers to inspect changes without granting deployment privileges.
- Allow investigators to read state without granting infrastructure modification privileges.
- Limit blast radius if credentials leak.
- Divide responsibility between state administrators and resource administrators.
- Audit who accessed state and who called APIs to modify resources.
- Design plan/apply pipelines following least privilege.

This is a foundational principle in managing infrastructure with Terraform and HCL. The backend protects Terraform's management data; the provider executes operations on the target platform. Permissions must be granted separately per role.

## 2. Backend and Provider Are Two Access Control Boundaries

The backend is where Terraform stores state and coordinates operations on state. With remote backends, permissions are typically controlled by IAM, RBAC, tokens, or the storage service's authentication mechanism.

The provider is a plugin calling APIs of the target cloud or service. Provider permissions are controlled by the identity used by the provider, such as an IAM role, service principal, managed identity, or API token.

| Aspect | Backend/state | Provider/resources |
|---|---|---|
| Protected objects | State objects, workspaces, state keys, lock records | VPCs, VMs, databases, buckets, policies, and services |
| Read operations | Reading state and related metadata | Reading resources, querying data sources, refreshing |
| Write operations | Writing state after apply, updating locks when needed | Creating, updating, replacing, or deleting resources |
| Authorization mechanism | Backend IAM/RBAC, workspace permissions, or tokens | Target platform IAM/RBAC/API permissions |
| Risk when over-privileged | Exposing state, secrets, infrastructure details | Modifying or deleting out-of-scope resources |
| Example identities | `terraform-state-reader`, `terraform-state-writer` | `infrastructure-readonly`, `infrastructure-deployer` |

One person may hold different roles across different contexts, yet broad permissions should not be granted to all members by default. Issue identities scoped by task, environment, and required duration.

## 3. Understanding Permissions Across Plan and Apply Stages

Terraform requires different permissions at each stage. The matrix below is a reference model; exact permissions depend on the backend, provider, resources, and organizational workflows.

| Stage | Backend/state | Provider/resources |
|---|---|---|
| `terraform init` | Access backend, workspace, or state location as needed | Install providers; does not yet require resource creation permissions |
| `terraform plan` | Read state and use locking if supported by backend | Usually needs read/refresh resource permissions and data source query permissions |
| Plan review | May only need access to read protected plan artifacts | Does not necessarily need provider credentials if reviewing only artifacts |
| `terraform apply` | Read state, lock, and write new state | Needs API permissions to perform approved operations |
| State investigation | Read state permissions matching the investigation scope | May not need resource modification permissions |
| Independent cloud audit | Does not necessarily need to read state | Can use separate cloud API read permissions |

Plan typically invokes providers to refresh resources and read data sources. Hence, a plan job may need API read permissions even if it is not allowed to create or delete resources. Some providers or data sources have specific permission requirements; verify against actual configuration.

Apply can perform creates, updates, deletes, or replacements. The apply job's provider identity needs permissions matching authorized actions. The backend also needs state write and locking permissions to persist results.

Do not equate “can run plan” with “authorized to apply.” Nor assume someone reviewing a plan needs access to read the entire backend state.

## 4. State Is Sensitive Data

Terraform state can contain far more information than what is visible in HCL. Providers can store attributes returned by APIs, including passwords, tokens, connection strings, internal endpoints, network addresses, resource IDs, and other sensitive data.

Marking a variable or output with `sensitive = true` causes Terraform to redact values in certain UIs and outputs, but it does not prevent the values from being stored in state. Anyone authorized to read state may be able to view sensitive data stored there.

Therefore, state read access must be treated as access to sensitive data, not ordinary source code read access.

Key principles:

- Grant state read permissions only to people and processes that genuinely need them.
- Scope permissions by workspace, bucket, container, object key, or prefix when supported by the backend.
- Encrypt state at rest and in transit.
- Never place state or state copies in a repository.
- Never print entire state contents to CI logs or tickets.
- Protect saved plans and JSON plans as sensitive artifacts.
- Monitor read, write, and download activities using backend auditing capabilities.
- Maintain a process to revoke access when members switch teams or leave an assignment.

## 5. Designing Team Roles

A Terraform team can divide roles by responsibility:

| Role | Duties | Appropriate permissions |
|---|---|---|
| Developer | Propose HCL changes and run checks in dev environments | Dev state read and scoped dev provider permissions |
| Plan runner | Generate automated plans | State read/lock and provider read permissions needed for refresh |
| Reviewer | Evaluate plans and policy results | Plan artifact read access; no apply permissions needed |
| Apply runner | Execute approved plans | Backend read/write/lock and environment-scoped deploy permissions |
| State operator | Investigate or perform state migrations | Narrowly scoped state permissions and approval workflow |
| Cloud auditor | Inspect live resources | Cloud API read permissions; no state read access by default |

Roles do not have to be static user accounts. You can use IAM/RBAC groups, short-lived roles, workload identity, or OIDC federation to assign identities per pipeline.

What matters is defining permissions by action and scope rather than relying solely on group names or job titles.

## 6. Example: Separating Permissions with AWS S3 Backend and AWS Provider

Suppose a root module uses S3 for state storage and the AWS provider to create network resources. Two roles can be used:

- `TerraformStateAccess`: accesses only the bucket/prefix holding state and lock files, if used.
- `InfrastructureDeployer`: reads and modifies the AWS resources managed by the module.

Illustrative configuration:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "network/production.tfstate"
    region       = "ap-southeast-1"
    profile      = "terraform-state"
    use_lockfile = true
  }

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }
  }
}

provider "aws" {
  region  = "ap-southeast-1"
  profile = "infrastructure-deployer"
}
```

The backend profile and provider profile are separate configurations. They can map to two different roles. The backend role needs permissions to access state objects and lock files per the backend mechanism; the provider role needs permissions to manage VPCs, subnets, or other resources.

This example assumes an S3 backend and a Terraform version supporting S3 lock files. If another locking mechanism is used, required permissions differ. Consult backend documentation and actual IAM policies.

Do not grant full bucket permissions or AWS admin rights just for Terraform to read/write a single state key. Scope permissions by prefix and only the operations genuinely needed.

## 7. State Read and Write Permissions Should Be Distinguished

Some backends distinguish state read permissions from state write permissions at the object or workspace level. When designing policies, consider operation types:

- Reading the current state object.
- Reading object metadata or versions.
- Writing new state.
- Creating, reading, and deleting lock records.
- Listing workspaces or keys if required by the backend.
- Reading backups or older versions during investigations.

Not every backend supports granular per-operation permissions. Some services enforce permissions at the workspace or project level; some object stores restrict by bucket/prefix. Apply the finest-grained permissions the backend actually supports.

### Example Role Separation

| Backend role | Intended permissions |
|---|---|
| State reader | Read required state and metadata; cannot write state |
| Plan runner | Read state and use locks as required by the backend |
| Apply runner | Read/write state and use locks |
| State migration operator | Read source state, write target state, and execute approved migration actions |
| Backup operator | Read or restore backups under a separate procedure |

A plan runner may need lock manipulation permissions even when not permitted to write final state. Locking is an operation synchronization mechanism; it does not equate to permission to alter cloud resources.

Also verify how the backend implements locks. For example, S3 lock files use object operations; backends using DynamoDB or other services have different permission requirements. Never copy one IAM policy blindly across backends.

## 8. Provider Permissions Should Cover Only Necessary APIs

The provider identity needs read permissions to refresh resources and write permissions matching authorized deployment actions.

For instance, a module managing only VPCs and subnets likely does not need IAM, database, or EC2 administrative privileges. If a provider role has account-wide admin permissions, a configuration mistake or leaked credential can affect resources outside the module's scope.

Determine permissions based on:

- Resource types managed by the module.
- Data sources queried by the module.
- Read operations required during plan.
- Create/update/delete operations required during apply.
- Auxiliary APIs called by the provider to check status or wait for completion.
- Corresponding cloud environment and account.

Provider permissions should not be inferred solely from HCL arguments appearing in resource blocks. Providers may call extra APIs to refresh, read metadata, look up resources, or execute supporting steps. Rely on provider documentation and audit logs in non-production testing to determine actual required scope.

### Provider Aliases Do Not Replace Backend Access Control

Provider aliases allow configuring multiple identities or regions within the same root module:

```hcl
provider "aws" {
  region  = "ap-southeast-1"
  profile = "network-deployer"
}

provider "aws" {
  alias   = "audit"
  region  = "ap-southeast-1"
  profile = "cloud-auditor"
}
```

Resources can select the appropriate alias:

```hcl
data "aws_caller_identity" "audit" {
  provider = aws.audit
}
```

Provider aliases affect how resources/data sources call APIs. They do not create separate backends and do not grant state read permissions. The backend remains configured independently inside the `terraform` block.

## 9. Reviewer Permissions: Reading Plans Is Not Reading State

Reviewers typically need to know:

- Which resources are created, updated, replaced, or destroyed.
- Which attributes change.
- Whether the change affects production.
- Whether policy checks pass.
- Whether there are unknown values or warnings to review.

This information can be delivered via saved plans, sanitized reports, or CI/CD system interfaces. Reviewers do not necessarily need permission to read the backend state directly.

However, saved plans and JSON plans can still contain sensitive data. Access to download artifacts must be protected similarly to state:

- Only designated reviewers can access them.
- Do not attach plans to public issues or pull requests.
- Do not print full JSON into logs.
- Sanitize reports to strip secret values.
- Set artifact retention limits.
- Bind artifacts to the exact commit, workspace, and pipeline run.

A summary report can display resource addresses, action types, and policy rules without copying full before/after values. When detailed inspection is required, reviewers can use an access-controlled interface.

## 10. Distinguishing State Access, Remote State, and Shared Outputs

A module can read another state's outputs via the `terraform_remote_state` data source. This lets root modules share data such as VPC IDs or subnet IDs.

Example:

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "company-terraform-state"
    key    = "network/production.tfstate"
    region = "ap-southeast-1"
  }
}

locals {
  vpc_id = data.terraform_remote_state.network.outputs.vpc_id
}
```

Even though the configuration reads only the `vpc_id` output, the credential accessing the source backend may require permission to read the entire state snapshot. Do not assume a user can read only one output merely because HCL references only that output.

If you need to share low-sensitivity values, consider a dedicated publishing mechanism with appropriate access controls, such as a parameter store or internal configuration service. Share only truly necessary data and restrict read access by consuming team.

Do not use remote state to distribute secrets broadly. The source state may contain many other attributes beyond the outputs consumed by the calling module.

## 11. State Locking Is Not an Authorization Mechanism

State locking prevents concurrent Terraform operations from colliding on the same state when supported by the backend. Locking coordinates who is currently operating, but it does not determine whether that actor is authorized to read state or modify resources.

Distinguish between:

- **Authentication:** verifying the identity of a person or process.
- **Authorization:** deciding which states that identity may read/write or which APIs it may call.
- **Locking:** coordinating concurrent operations on state.
- **Review/approval:** confirming the change is authorized for deployment under organizational workflows.

Someone with valid credentials who lacks permission to read a state object still cannot fetch state. A pipeline with provider permissions but improper backend permissions still cannot complete the state workflow. A held lock does not mean the operation was approved by reviewers.

Do not disable locking to fix authorization errors. Fix the backend permissions or handle the lock via operational procedures.

## 12. Scoping Permissions by Environment and Workspace

Dev, staging, and production states should be isolated to prevent one team or pipeline from accidentally impacting another environment.

Separation options include:

- Dedicated workspaces.
- Dedicated backend keys or prefixes.
- Dedicated buckets/containers.
- Dedicated cloud accounts or subscriptions.
- Dedicated IAM roles or service principals.
- Different approval policies per environment.

Example matrix:

| Environment | State access | Provider read | Provider change |
|---|---|---|---|
| Development | Developers and dev CI | Developers/dev CI | Dev CI or authorized group |
| Staging | Staging CI and operators | Staging CI, appropriate reviewers | Staging apply runner |
| Production | Designated apply runners and state operators | Plan runner/auditor | Production apply runner after approval |

Do not rely on workspace names as the sole security boundary if the backend or management system does not enforce per-workspace permissions. Verify how the backend actually enforces authorization.

For production environments, restrict identities able to write state and identities able to modify cloud resources. Sensitive permissions must be audited and granted through an approval process.

## 13. Designing CI/CD with Separate Plan and Apply Permissions

A pipeline can use different identities for each stage:

```mermaid
flowchart TD
    A["Pull request"] --> B["Plan job"]
    B --> C["Backend read + lock"]
    C --> D["Provider read-only"]
    D --> E["Saved plan + policy report"]
    E --> F["Reviewer approval"]
    F --> G["Apply job"]
    G --> H["Backend read/write + lock"]
    H --> I["Provider deploy role"]
    I --> J["Apply approved plan"]
```

### Plan Job

The plan job needs to:

- Read state and use backend locking.
- Read resources via the provider to refresh.
- Query data sources.
- Generate the saved plan and report.
- Have no cloud modification permissions if policy mandates read-only plans.

Not every provider can plan using a purely read-only role. Some data sources or validation APIs may need additional permissions. Test permissions in a non-production environment and add only the exact missing read APIs.

### Apply Job

The apply job needs to:

- Access the exact backend/workspace/state.
- Use locks and write state after deployment.
- Hold provider permissions for operations in the approved plan.
- Receive the exact saved plan from the plan job.
- Use short-lived, just-in-time credentials.

If plan and apply run in separate jobs, ensure configuration, provider versions, backend, and saved plan are bound to the same run. If state changes and invalidates the saved plan, generate a new plan and re-run policy checks and approvals.

### Never Pass Secrets Through Artifacts

Artifacts should contain saved plans and reports protected by policy. Never include access keys, tokens, or credential files in artifacts. The apply job must obtain its own credentials from a secret manager or workload identity.

## 14. Collaboration and Approval Workflow

A clear team workflow may include:

1. Developer creates a branch and modifies HCL.
2. Pull request triggers validation and plan.
3. Plan runner uses state read and provider read permissions.
4. Policy checks analyze changes and produce a report.
5. Reviewer evaluates resource actions, risks, and impact.
6. Authorized approver approves production.
7. Apply runner obtains its own credentials and applies the saved plan.
8. Backend writes state and releases the lock.
9. Pipeline writes an audit record capturing commit, approver, executing identity, and result.
10. Team verifies post-deployment status per operational procedures.

Developers should not casually use production apply runner credentials on personal machines. When emergency action is required, use a time-bound break-glass procedure with logged justification, scoped permissions, and post-incident review.

## 15. Auditing and Revoking Access

Access control is only effective when reviewed regularly. When someone switches teams, leaves the organization, or finishes an assignment, revoke state and provider permissions that are no longer needed.

Monitor:

- Who read or downloaded state.
- Who created, updated, or deleted state.
- Who performed lock/unlock operations.
- Which identity called cloud APIs to modify resources.
- Which pipeline, commit, and saved plan were used for an apply.
- Who approved changes.
- Which permissions were granted temporarily and when they expire.

Backend logs and cloud provider logs often live in different systems. Correlating them with pipeline IDs, commit SHAs, and workspaces lets you trace a change from review to state update.

Never store tokens or secrets inside audit records. Record only the principal/role, timestamp, resource address, action, and necessary event IDs.

## 16. Common Access Control Errors

| Symptom | Possible cause | Remediation |
|---|---|---|
| `terraform init` fails with AccessDenied | Backend identity lacks state or workspace read permissions | Check backend credentials and policy |
| Plan fails to read resources | Provider identity lacks API read/refresh permissions | Identify denied API and grant required read permission |
| Plan succeeds, but apply fails | Provider role has read-only permissions | Grant modification permissions to apply runner scoped to the plan |
| Apply creates resources, fails to write state | Backend lacks write or lock permissions | Check backend writer and lock permissions |
| Reviewer cannot view plan artifact | Artifact permissions not granted | Grant dedicated review permissions without necessarily granting state access |
| Reviewer can read state unnecessarily | Backend policy is overly broad | Restrict by workspace, key, prefix, or group |
| Remote state consumer can read sensitive data | Credential accesses the entire source state | Use a narrower output-sharing mechanism for less sensitive data |
| Dev job affects production | Shared credentials or backend scope | Separate workspaces, state keys, roles, and approvals |
| Lock denied | Missing lock operation permissions or active lock exists | Distinguish authorization failures from lock contention |

When encountering an error, identify which component rejected the request first: backend, provider, artifact store, or approval system. Avoid granting broad administrative permissions to resolve an uncategorized error.

## 17. Checklist for Designing Independent Permissions

Before bringing a module into team collaboration, confirm:

- Backend and provider have separate identities or clearly separated permission mechanisms.
- Review-only users lack production apply permissions.
- Plan runner has state read, lock, and required provider read permissions.
- Apply runner has state write and scoped resource modification permissions.
- State readers are restricted by workspace/key/prefix where supported by the backend.
- State read access is treated as sensitive data access.
- Provider roles have only necessary API permissions.
- Remote state does not inadvertently broaden read access to secrets.
- State locking is enabled and not used as a substitute for authorization.
- Saved plans and logs are protected.
- Credentials are short-lived and never committed to Git.
- Auditing and access revocation processes exist.
- Production has approvals and a controlled break-glass procedure.

## 18. Key Takeaways

Permissions to read Terraform state and permissions to modify resources via providers are two separate authorization boundaries. Backend identity controls access to state, workspaces, and locks; provider identity controls APIs that read or modify infrastructure. Plan typically requires state and provider read access, while apply additionally requires state write access and permissions for approved actions.

Grant permissions by role, environment, and task; scope state readers, plan runners, reviewers, and apply runners to what they need. Because state and saved plans can contain sensitive data, read access must also be strictly protected. Combining IAM/RBAC, state locking, policy checks, approvals, auditing, and short-lived credentials lets teams collaborate safely while keeping deployment workflows traceable.
