# Designing Least Privilege for Providers and Separate Permissions for Backends

Terraform accesses two distinct scopes when managing infrastructure: the provider calls cloud platform APIs to read, create, update, or delete resources; the backend stores and locks Terraform state so concurrent or sequential runs operate on a consistent source of truth. These two scopes have different purposes, data, and permission requirements.

If a single broad administrative credential is used for both the provider and backend, a configuration or pipeline error can affect unrelated resources and state. A secure design separates identities, scopes permissions by environment and resource boundary, uses short-lived credentials, and independently controls read/write access to state, lock files, and encryption keys.

After completing this lesson, learners will be able to:

- Distinguish provider permissions from backend permissions in Terraform.
- Design separate identities for cloud API operations and state operations.
- Apply least privilege by account, region, resource type, state key, and environment.
- Use OIDC/workload identity and role assumption instead of long-lived credentials.
- Separate plan and apply permissions when operational workflows require it.
- Grant least privilege for an S3 backend, state lock files, and KMS keys.
- Protect state, saved plans, backend metadata, and logs.
- Control provider aliases, workspaces, CI concurrency, and audit trails.
- Test permissions via expected operations and verify out-of-scope permissions are denied.

## 1. Two Permission Planes in Terraform

A Terraform run typically interacts with at least two systems:

1. **Provider:** a plugin that calls APIs of AWS, Azure, Google Cloud, or another platform to read and manage resources.
2. **Backend:** a system that stores state, provides state locking, and sometimes stores initialization-related metadata.

Example of a root module deploying a VPC on AWS and storing state in S3:

```mermaid
flowchart TD
    CI[Terraform runner / OIDC identity]
    CI -->|Assume role: provider| PR[Provider role]
    PR -->|EC2, VPC, IAM APIs| CLOUD[Cloud resources]
    CI -->|Backend authentication| BR[Backend state role]
    BR -->|Read/write state and lock object| S3[S3 state bucket]
    BR -->|Encrypt/decrypt data key| KMS[KMS key]
```

The provider role needs API permissions to manage declared resources. The backend role needs permissions to read/write the exact state object, manage lock files, and use the encryption key if the backend uses SSE-KMS. The provider role does not need permission to read raw state merely because Terraform uses an S3 backend; likewise, the backend role does not need permission to create VPCs or instances.

### Why Separate Them?

- **Reduce blast radius:** an exposed provider role does not automatically grant read access to all state; an exposed backend role does not automatically grant rights to modify cloud resources.
- **Separation of duties:** the platform team can manage state storage while workload teams manage only resources in their own scope.
- **Clearer auditing:** logs can distinguish cloud API actions from state read/write actions.
- **Decoupled lifecycles:** changing a provider role does not necessarily alter backend permissions.
- **Easier production control:** backends and providers can require different approvals, identities, and policies.

Separating roles does not mean every organization must maintain two manual login accounts. A single CI workload identity can be permitted to assume two distinct roles, with each role maintaining independent policies and trust conditions.

## 2. Comparing Provider Permissions and Backend Permissions

| Aspect | Provider | Backend |
| --- | --- | --- |
| Purpose | Read and manage resources via service APIs. | Read, write, and lock state. |
| AWS permission examples | `ec2:DescribeVpcs`, `ec2:CreateVpc`, `ec2:DeleteVpc`, `iam:PassRole` when needed. | `s3:ListBucket`, `s3:GetObject`, `s3:PutObject`, and lock file permissions. |
| Data accessed | Resource attributes, data sources, service metadata. | State snapshots, state history/versions, lock metadata. |
| Scope to restrict | Account, region, resource ARN/type, tags, or service conditions. | Bucket, state key, workspace path, and lock object. |
| Encryption key | KMS permissions if the provider directly calls encryption services. | KMS permissions for the backend to read/write encrypted state. |
| Primary risk | Creating, modifying, or deleting the wrong resources. | Exposing state, overwriting state, losing locks, or breaking mappings. |

Some providers may access storage or secret services as managed resources. In that case, the provider role needs the corresponding service permissions for that resource. This remains independent of the backend permissions Terraform uses to store state.

### The Backend Is Initialized Before Providers

Terraform needs backend access during `terraform init` to configure the state location. Backend authentication is configured through the backend's own mechanism; it does not automatically inherit the `provider` block in HCL.

Therefore, an `assume_role` inside the AWS provider does not automatically grant permissions for the S3 backend. If the backend also needs to assume a role, configure the backend identity/role according to the corresponding backend documentation.

## 3. Designing Separate Identities per Environment

Do not use a single role with organization-wide administrative rights for every root module. Define environments and ownership before creating roles.

Example separation:

| Identity | Scope | Purpose |
| --- | --- | --- |
| `terraform-dev-provider` | Dev account/project and permitted resources | Plan/apply development infrastructure. |
| `terraform-staging-provider` | Staging account/project | Pre-production testing. |
| `terraform-prod-provider-plan` | Production resource read scope | Refresh, data lookups, and policy-checked planning. |
| `terraform-prod-provider-apply` | Production resource mutation scope | Execute approved changes. |
| `terraform-prod-state` | Production state key and lock file | Read/write state and lock within exact scope. |

Role names are just conventions. What matters is that the actual policies and trust policies restrict principals, environments, and actions.

### Separating by Account/Project

If dev, staging, and production reside in separate cloud accounts/projects, use separate roles in each account. This creates a stronger boundary than merely changing `var.environment` inside a single account.

If multiple environments share an account, constrain access via resource ARNs, tags, naming conventions, network boundaries, and state keys. Not every API supports resource-level permissions; some `Describe`/`List` operations require `Resource: "*"`. When wildcards are unavoidable, restrict applicable conditions and separate roles by duty.

## 4. Using OIDC and Short-Lived Credentials

CI runners should generally not store long-lived access keys in repositories or shared secrets. On platforms supporting OIDC federation, runners can obtain short-lived tokens and assume roles per trust policy.

General flow:

1. A workflow runs in an authorized repository/branch/environment.
2. The runner receives an OIDC token with issuer, audience, and subject claims.
3. Cloud IAM checks the trust policy.
4. The runner assumes the role granted for that environment and task.
5. Temporary credentials are used during the job and expire after the configured duration.

Trust policies should restrict:

- Exact OIDC issuer and audience.
- Authorized repository/organization or project.
- Authorized branch, tag, or protected environment.
- Workflow identity if the platform supplies an appropriate claim.
- Role dedicated strictly to dev, staging, or production per policy.

Avoid broad wildcard subjects whenever precise constraints are possible. For instance, allowing every repository in an organization to assume a production role undermines most of the benefits of OIDC federation.

### AWS Provider Assume Role Example

A provider can assume a role dedicated to cloud resources:

```hcl
provider "aws" {
  region = var.aws_region

  assume_role {
    role_arn     = var.provider_role_arn
    session_name = "terraform-${var.environment}"
  }
}
```

Source credentials are provided by OIDC/web identity or the AWS SDK credential chain. Never write access keys or secret keys in the provider block, `terraform.tfvars`, module sources, or committed files.

`assume_role` in a provider applies only to that provider configuration. If provider aliases exist, each alias may require a different role and scope.

## 5. Configuring a Backend with a Separate Identity

S3 backend example:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "platform/production/network/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

Backend blocks cannot reference `var.*`, `local.*`, resources, or outputs. Backend values must be provided via static backend configuration, partial backend config, or supported credential mechanisms. Do not put secrets into backend config because configuration details can be stored in the `.terraform` directory and appear in artifacts/logs.

### Backend Role Assumption

The S3 backend has its own assume role configuration. Structural example:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "platform/production/network/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true

    assume_role {
      role_arn = "arn:aws:iam::111122223333:role/terraform-prod-state"
    }
  }
}
```

The role ARN here is a configuration identifier, not a secret. In multi-environment setups, partial backend configuration or separate root modules can be used to select the right role/key. Verify the syntax against the Terraform version in use.

Provider assume role and backend assume role are independent configurations. Changing the provider role does not automatically alter backend role permissions.

## 6. Least Privilege for an S3 Backend

For an S3 backend using native state locking via a lock file (`use_lockfile = true`, Terraform 1.10 or later), permissions should generally be scoped to the specific bucket, state object, and lock object.

Core permissions:

| Resource | Action | Purpose |
| --- | --- | --- |
| Bucket | `s3:ListBucket` | List/identify objects within the required prefix. |
| State object | `s3:GetObject` | Read current state. |
| State object | `s3:PutObject` | Write new state after modifying operations. |
| Lock object (`<key>.tflock`) | `s3:GetObject` | Read lock status. |
| Lock object (`<key>.tflock`) | `s3:PutObject` | Create lock file. |
| Lock object (`<key>.tflock`) | `s3:DeleteObject` | Delete lock file when releasing the lock. |

Do not grant `s3:DeleteObject` on the state object simply because the backend needs to delete the lock file. The state object and lock object are two distinct ARNs. Verify the actual policy against backend options, workspace paths, and state organization.

### Example Policy for a Single State Key

Skeleton policy example for the production network state key:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ListOnlyNetworkStatePrefix",
      "Effect": "Allow",
      "Action": "s3:ListBucket",
      "Resource": "arn:aws:s3:::company-terraform-state",
      "Condition": {
        "StringLike": {
          "s3:prefix": [
            "platform/production/network/terraform.tfstate",
            "platform/production/network/terraform.tfstate.tflock"
          ]
        }
      }
    },
    {
      "Sid": "ReadWriteOnlyNetworkState",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:PutObject"
      ],
      "Resource": "arn:aws:s3:::company-terraform-state/platform/production/network/terraform.tfstate"
    },
    {
      "Sid": "ManageOnlyNetworkLockFile",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:PutObject",
        "s3:DeleteObject"
      ],
      "Resource": "arn:aws:s3:::company-terraform-state/platform/production/network/terraform.tfstate.tflock"
    }
  ]
}
```

This is an illustrative policy for a single state key, not a complete policy for every backend deployment. When using non-`default` workspaces, the S3 backend may store state under a workspace key prefix; expand resource ARNs and `s3:prefix` to cover only authorized workspaces. Also check bucket policies, VPC endpoint policies, permission boundaries, and SCPs, as these layers can restrict or deny rights granted in the identity policy.

### Distinguishing Plan and Apply Permissions at the Backend

Plan typically needs to read state and create/release locks. Apply needs those permissions plus writing state after operations complete. Therefore, if separating backend identities for plan/apply, do not omit lock permissions merely because the plan job does not write state. Conversely, a plan role might not need write permissions to the state object if the workflow and actual backend do not require that operation; verify with the backend/provider versions and workflow in use.

In many deployments, one backend role per state key serves both plan and apply, while provider roles separate read and resource-mutation permissions. This is a simpler option if splitting backend roles adds complexity without creating a useful boundary.

## 7. Protecting State with KMS and Bucket Controls

Terraform state can contain sensitive values from resources, data sources, and variables. Encryption is a critical requirement but does not replace access control.

With S3 SSE-KMS, the backend identity needs corresponding KMS permissions to encrypt/decrypt objects. Common permissions include `kms:Encrypt`, `kms:Decrypt`, and `kms:GenerateDataKey`; exact permissions depend on key usage mechanics and policies.

Backend example:

```hcl
terraform {
  backend "s3" {
    bucket               = "company-terraform-state"
    key                  = "platform/production/network/terraform.tfstate"
    region               = "ap-southeast-1"
    encrypt              = true
    kms_key_id           = "arn:aws:kms:ap-southeast-1:111122223333:key/00000000-0000-0000-0000-000000000000"
    use_lockfile         = true
  }
}
```

The KMS key ARN is a key identifier, not a secret. The key policy must permit the backend role to use the key in the proper context while restricting who can modify the key policy or schedule deletion.

### Additional Protection Layers

- Enable bucket versioning to support object version recovery.
- Enable block public access and disable ACLs if architecture allows.
- Use a bucket policy requiring TLS and appropriate encryption.
- Restrict access through VPC endpoints if suited to runner architecture.
- Record audit logs for object access and policy changes.
- Configure retention/backups per recovery requirements.
- Restrict permissions to delete buckets, object versions, and KMS keys.
- Test recovery permissions independently from routine apply permissions.

Never grant bucket or KMS key administration permissions to a provider role merely because Terraform manages other resources. If Terraform must manage the state bucket itself, use a separate bootstrap stack/role to avoid circular dependencies and locking yourself out of your own state.

## 8. Provider Permissions by Action and Resource

The provider role needs the permissions Terraform and the provider use to refresh, read data sources, compute plans, and execute changes. Permissions are not limited to create/update/delete; plan also needs to read current state.

A design approach:

1. List the resource types managed by the module.
2. Identify read/describe/list APIs needed for refresh and data sources.
3. Identify create/update/delete APIs needed for apply.
4. Identify auxiliary permissions such as pass role, attach policy, create tag, or read KMS key.
5. Scope resource ARNs and conditions by account/region/tag where supported by the service.
6. Remove permissions no longer needed after module changes.

For example, a VPC module might need actions to read VPCs, subnets, route tables, and security groups; on apply, it also needs the corresponding create/modify/delete actions. An EC2 module might need permissions to read AMIs, subnets, security groups, and instance profiles; if attaching an IAM instance profile, it may need `iam:PassRole` scoped to the specific role ARN.

Do not take an `AdministratorAccess` policy as a baseline and simply rename it `TerraformRole`. Build policies around the resource types and operations actually needed. Still, some cloud provider read APIs do not support resource-level ARNs; in those cases wildcards may be necessary for read actions, though wildcards should not be expanded to write permissions unnecessarily.

### Tag Permissions and Tag-Based Conditions

Some services support restricting operations by resource tags or request tags. This can help ensure a role only manages resources belonging to a specific application or environment. Note that a create operation may not have tags yet before the resource exists; policies must use the right condition keys for create requests and resource-level actions.

Do not rely solely on tags if principals have permission to edit tags themselves to bypass policies. Combine tag conditions with account separation, naming, permission boundaries, and tag-management restrictions.

## 9. Separating Read/Plan and Apply Permissions

In pipelines with an approval gate, provider identities can be separated between the plan and apply steps:

| Job | Provider Permissions | Backend Permissions | Purpose |
| --- | --- | --- | --- |
| Pull request plan | Read resources and data sources needed for refresh; no mutate rights if provider/API allows clean separation. | Read state and manage locks; may not need state object write depending on backend flow. | Review impact of changes. |
| Approved apply | Mutate permissions scoped to target resources and required auxiliary operations. | Read/write state, manage locks, and KMS. | Execute the approved plan. |
| Drift/read-only audit | Read permissions needed for refresh and data sources. | Read state and lock per inspection workflow. | Detect drift without modifying infrastructure. |

Plan is not always synonymous with a purely read-only role. Some providers have auxiliary API behaviors, data sources, or features requiring permissions beyond pure reads. Verify permissions using logs and testing in a test environment.

### Saved Plans Are Sensitive Artifacts

Saved plans can contain configuration values and sensitive data. When a pipeline produces a plan awaiting approval:

- Store the artifact in a private store with restricted access.
- Bind the artifact to the commit, root module, workspace, backend state, and environment.
- Limit retention duration and do not print raw plans into public logs.
- Apply the exact reviewed artifact; if state or inputs change, generate a new plan.
- Use the approved provider apply identity.

A saved plan is not an authorization mechanism. Anyone with apply access and valid credentials could still act on a plan; protect both the artifact and the identity.

## 10. Provider Aliases and Multiple Accounts

A root module can use multiple provider configurations to read a central network account and provision workloads in an application account.

```hcl
provider "aws" {
  region = var.aws_region

  assume_role {
    role_arn = var.application_role_arn
  }
}

provider "aws" {
  alias  = "network"
  region = var.aws_region

  assume_role {
    role_arn = var.network_read_role_arn
  }
}

data "aws_vpc" "shared" {
  provider = aws.network
  id       = var.shared_vpc_id
}

module "application" {
  source = "./modules/application"

  providers = {
    aws = aws
  }

  vpc_id = data.aws_vpc.shared.id
}
```

The `network` provider alias holds only the required network read permissions; the default provider holds permissions to manage workloads in the application account. The child module receives only the provider configuration it needs.

### Do Not Pass Excess Providers to Child Modules

If a child module only manages application resources, do not pass it a provider with administrative permissions over the network or security organization account. Provider mapping is part of the permission boundary; modules should receive only the aliases they need.

When using multiple aliases, name them by role or account, check `provider = aws.<alias>` on every resource/data source, and verify the actual identity. An alias named `production` does not prove the credentials actually point to the production account.

## 11. Backend Permissions by Workspace and State Key

State keys should reflect ownership and environment. For example:

```text
platform/dev/network/terraform.tfstate
platform/staging/network/terraform.tfstate
platform/production/network/terraform.tfstate
platform/production/application/terraform.tfstate
```

The backend role for production network does not need to read production application state if the two states have separate owners and lifecycles. Grant permissions to the exact object paths.

When using CLI workspaces with an S3 backend, state objects may be placed under a workspace key prefix. Policies must cover only the exact paths of authorized workspaces; do not open the entire bucket merely because multiple workspaces exist.

Workspaces are not security boundaries. Anyone authorized to read the bucket/prefix can access objects per IAM permissions; never substitute workspaces for account separation or IAM policies.

### Separating Bootstrap State

The state bucket, KMS key, and IAM roles should usually be created by a separate bootstrap stack or platform process. If a root module both manages its own state bucket and depends on the backend inside that bucket, corrupting or accidentally deleting the bucket can destroy the ability to manage state.

The bootstrap identity carries broader permissions but should be used only in a dedicated workflow with approvals and auditing. Workload Terraform roles do not need permission to delete the state bucket or modify key policies.

## 12. Commonly Over-Provisioned Permissions

| Overly Broad Permission/Scope | Risk | Adjustment |
| --- | --- | --- |
| `AdministratorAccess` for every provider job | Can modify or delete every resource in the account. | Separate roles by module/resource scope and action. |
| `s3:*` on the entire state bucket | Can read/delete other environments' state or break locks. | Scope bucket actions and object ARNs by key. |
| `s3:DeleteObject` on the state object | Can delete state snapshots. | Grant `DeleteObject` only on the lock file if required by backend. |
| `kms:*` on all keys | Can decrypt or alter unrelated keys. | Scope key ARN and required actions. |
| Provider role reads the entire state bucket | Exposes state outside workload scope. | Separate backend identity and omit state permissions from provider. |
| One role for both dev and production | Workflow errors can impact the wrong environment. | Separate trusts, roles, and accounts/projects. |
| Long-lived credentials in CI secrets | Hard to rotate and reusable outside the pipeline. | OIDC/workload identity and short-lived credentials. |
| `iam:PassRole` on `*` | Can attach a workload to a stronger role than intended. | Scope role ARN and `iam:PassedToService` condition where appropriate. |
| Permission to modify trust policies from provider role | Can expand principals allowed to assume the role. | Separate IAM administration from workload roles. |

## 13. Never Disable State Locking to Work Around Missing Permissions

Backend locking prevents multiple Terraform operations from modifying the same state simultaneously. With S3 native lock files, Terraform needs permission to read, create, and delete the lock object. If permissions are missing, fix the policy for the exact key/lock object or address the backend error.

Do not use `-lock=false` as a default workaround. Disabling locking allows two concurrent applies to overwrite state and corrupt mappings. If backend locking fails, halt related jobs, verify the lock owner, and follow the runbook.

`terraform force-unlock` should only be used after verifying the lock is genuinely stale and the operator is authorized to intervene. Never manually delete a lock object while a Terraform process is still active.

## 14. Protecting Local Files and Metadata

Beyond the backend, Terraform generates local files that can hold configuration details or metadata:

- `.terraform/` contains plugin/module caches and backend metadata.
- `.terraform.lock.hcl` records provider selections/checksums; this file should normally be committed.
- Saved plans like `tfplan` can contain sensitive values.
- JSON plans from `terraform show -json` can contain sensitive data.
- `TF_LOG` logs and provider diagnostics can contain request/response metadata.
- Temporary variable files and backend configs can contain credentials if misconfigured.

Operational rules:

- Never commit `.terraform/`, state files, saved plans, or credentials.
- Commit `.terraform.lock.hcl` to pin provider dependencies per project policy.
- Restrict read access to the runner's workspace filesystem.
- Delete temporary artifacts per retention policy after completion.
- Do not print environment variables containing credentials to logs.
- Do not share raw state or JSON plans in public pull requests.
- Use secret scanning and artifact access controls.

## 15. Testing Permissions in a Controlled Way

Least privilege must be verified by behavior, not just policy names. A testing workflow can include:

1. Verify the actual principal/role used by the backend.
2. Verify the actual principal/role of each provider alias.
3. Run a plan for a test root module with a small resource scope.
4. Confirm the provider reads necessary resources.
5. Confirm the backend reads state and creates/releases locks on the exact key.
6. Confirm the role cannot read out-of-scope state keys.
7. Confirm the provider role cannot access the state bucket unless required.
8. Confirm the apply role only has permissions to mutate assigned resources.
9. Record `AccessDenied` errors and required policy adjustments.
10. Remove unneeded test permissions and save review evidence.

Never test permissions by deliberately trying to delete production resources or write real state. Use test accounts/projects, state fixtures, and appropriate mock resources.

### Negative Permission Testing

Besides verifying valid operations succeed, verify out-of-scope operations are denied:

- Dev provider role cannot modify production resources.
- Network backend role cannot read application state unless explicitly granted.
- Provider role cannot delete backend lock files.
- Backend role cannot create VPCs or attach IAM policies.
- Workload role cannot modify its own trust policy.

Negative tests uncover wildcards or inherited policies that grant broader access than designed.

## 16. CI/CD and Permission-Based Approvals

A secure pipeline separates stages with distinct purposes:

```mermaid
flowchart TD
    A[Pull request] --> B[Static checks and mock tests]
    B --> C[Plan identity: provider read scope]
    C --> D[Backend identity: read state and lock]
    D --> E[Save protected plan artifact]
    E --> F[Review plan and approval]
    F --> G[Apply identity: provider mutation scope]
    G --> H[Backend identity: state write and lock]
    H --> I[Audit and post-deployment checks]
```

Steps can share a runner or run as separate jobs, provided:

- Pull requests from forks never receive production credentials.
- OIDC trust permits only authorized workflows/repositories/environments.
- Production apply requires a protected environment or equivalent approval.
- The provider apply role is assumed only after approval.
- The backend role accesses only the corresponding state key.
- Concurrency groups bind to state identity to prevent concurrent applies.
- Plan artifacts are protected and tied to commit/environment.
- Audit logs record principal, session, state key, and operation timestamp.

Backend locking remains necessary because pipeline concurrency does not stop someone from running Terraform from a personal machine or another workflow. Conversely, backend locking does not replace CI concurrency policies when controlling release order.

## 17. End-to-End Example: Separating Backend Role and Provider Role

Suppose a root module manages the production network. The backend is S3, and the provider is AWS. Two roles exist:

- `terraform-prod-state`: only reads/writes the network state key and its corresponding lock file.
- `terraform-prod-network-provider`: only manages assigned VPCs, subnets, route tables, and security groups.

Backend configuration:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "platform/production/network/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

Provider configuration:

```hcl
provider "aws" {
  region = "ap-southeast-1"

  assume_role {
    role_arn     = "arn:aws:iam::111122223333:role/terraform-prod-network-provider"
    session_name = "terraform-prod-network"
  }
}
```

Backend identity is provided via the credential chain/backend assume role per S3 backend configuration. Provider identity is assumed in the provider block. Both roles have independent trust policies and IAM policies.

### Backend Permissions

- List only the network state bucket prefix.
- Get/Put only the state object.
- Get/Put/Delete only the lock file.
- Use only the designated KMS key to encrypt/decrypt the object if SSE-KMS is enabled.

### Provider Permissions

- Read VPCs, subnets, route tables, and security groups in the assigned account/region.
- Create/update/delete resource types belonging to the module per change policy.
- Do not read/write the S3 state bucket unless a specific managed resource requires that permission.
- Do not administer IAM trust policies or the state KMS key unless within scope.

### Workflow

1. CI receives an OIDC token.
2. Backend initializes and assumes `terraform-prod-state` to read state/lock.
3. Provider assumes `terraform-prod-network-provider` to refresh and plan.
4. Plan artifact is saved in a protected store.
5. Reviewer inspects the plan and approves production.
6. Apply job uses the approved provider apply identity and appropriate backend identity to lock/write state.
7. Audit logs and post-checks confirm the result.

This is a conceptual model. Actual policies must be based on resource types, API actions, backend options, workspace paths, and the requirements of the Terraform/provider versions in use.

## 18. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Provider assume role succeeds, but `terraform init` fails | Backend uses a separate credential chain/role not yet configured. | Check backend authentication and independent trust policy. |
| `terraform init` succeeds, but plan hits `AccessDenied` | Backend role is correct, but provider role lacks read/data source APIs. | Identify provider alias and denied action; add minimal required permissions. |
| Plan works, but apply hits `AccessDenied` | Plan identity is read-only; apply role lacks mutate actions or role mapping is wrong. | Verify provider apply identity and resource-scoped policy. |
| Plan cannot create lock file | Backend role lacks write rights on lock object or prefix is wrong. | Grant Get/Put/Delete on the exact `.tflock` object. |
| Apply cannot write state | Backend role lacks `s3:PutObject` on state object or KMS permissions. | Check state object ARN, bucket policy, and KMS key policy. |
| Provider role can read the state bucket | Provider policy inherited unnecessary S3 permissions. | Remove backend rights from provider role and use a dedicated backend identity. |
| Backend role can modify cloud resources | Role has provider policies attached or overly broad assume-role rights. | Separate trust and permission policies; audit role chaining. |
| New workspace hits `AccessDenied` | Policy covers only the `default` workspace state path. | Grant exact permissions for approved workspace paths. |
| KMS `AccessDenied` despite valid S3 policy | Key policy or KMS grant does not permit backend role to use the key. | Check key policy, principal, and required KMS actions. |
| CI can apply production from an untrusted pull request | OIDC trust or environment protection is too broad. | Restrict subject claims, protected branches, and approvals. |
| Two jobs write the same state | Missing backend locking or per-state concurrency. | Enable locking, configure concurrency groups, and inspect running jobs. |

## 19. Permission Design and Review Process

1. **Define boundaries:** account/project, environment, root module, state key, and resource ownership.
2. **List identities:** runner identity, backend role, provider role, provider aliases, and apply role.
3. **Separate purposes:** provider APIs and backend state/locks must have independent policies.
4. **Inventory APIs:** identify read, create, update, delete, and auxiliary actions for each resource type.
5. **Restrict scope:** account, region, resource ARN, bucket prefix, state key, lock object, and KMS key.
6. **Design trust:** OIDC issuer/audience/subject, protected branches, and environments.
7. **Separate by stage:** plan/read, apply/mutate, and audit where clearly beneficial.
8. **Protect data:** state, plans, backend metadata, logs, and credentials.
9. **Test permissions:** verify positive and negative permissions in a test environment.
10. **Check concurrency:** backend locking and per-state CI concurrency groups.
11. **Audit:** record principal, role session, resource scope, state key, and change reference.
12. **Review periodically:** remove unused permissions, rotate trust policies, and inspect credential lifetimes.

## 20. Review Checklist

**Provider identity**

- Is the provider role scoped by account/project and region?
- Are read/refresh permissions separated from mutate permissions?
- Do provider aliases use the right roles and pass properly into child modules?
- Are `iam:PassRole` or auxiliary permissions overly broad?
- Does the provider role unnecessarily hold permissions to access the state bucket?

**Backend identity**

- Does the backend have a separate identity from the provider?
- Does the role access only its assigned bucket/prefix/state key?
- Do the state object and lock object have distinct policies?
- Does the lock file have the required Get/Put/Delete permissions for the active backend?
- Does the KMS key policy permit only the required principals?
- Are permissions to delete state/versions and edit bucket policies separated?

**CI/CD and operations**

- Does OIDC trust restrict repository, branch, and environment?
- Are untrusted pull requests blocked from receiving production credentials?
- Does production apply require approval and a protected identity?
- Are saved plans/state/logs protected?
- Are concurrency and backend locking both enabled?
- Are out-of-scope permission denials tested?
- Is there an audit trail and credential revocation procedure?

## Conclusion

Providers and backends are two independent permission planes in Terraform. The provider role needs the exact APIs to read and manage resources; the backend role needs the exact permissions to read/write state, create and release locks, and use KMS when encrypted. Separate identities by environment and duty, use OIDC/short-lived credentials, scope permissions by resource and state key, and protect plans, state, and logs. Combining IAM least privilege with approvals, backend locking, concurrency controls, and auditing minimizes the impact of misconfigurations or exposed credentials while keeping Terraform workflows clear and manageable.
