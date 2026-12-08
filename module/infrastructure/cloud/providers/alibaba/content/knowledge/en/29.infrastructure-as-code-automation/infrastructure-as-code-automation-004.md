# Terraform Alibaba Cloud Provider and Authentication Configuration

## 1. Learning Objectives and Context

When provisioning VPC, ECS, OSS, RDS, or ACK manually on Alibaba Cloud, dev, staging, and production environments quickly drift in ways that are hard to control. **Infrastructure as Code (IaC)** describes desired infrastructure state in code, routes changes through review, and applies them repeatably. **Terraform** is a declarative IaC tool; the **Alibaba Cloud provider** is the plugin that enables Terraform to read and manage resources through Alibaba Cloud APIs.

This lesson belongs to the **IaC and Automation** chapter of the `CLOUD_PROVIDERS_ALIBABA` module, connecting to designing secure, scalable, observable, and cost-controlled infrastructure on Alibaba Cloud. The core focus is **declaring the provider, pinning versions, choosing regions, and configuring authentication identities** before managing live infrastructure.

After this lesson, learners will be able to:

1. Distinguish Terraform Core, provider, resource, data source, backend, and state.
2. Declare `aliyun/alicloud` in `required_providers` and pin its version.
3. Configure authentication via environment variables, shared profiles, ECS instance RAM roles, AssumeRole/STS, and OIDC.
4. Design least-privilege RAM permissions for local development and CI/CD.
5. Write a Terraform configuration to provision a VPC/vSwitch and run the `init → validate → plan → apply` cycle.
6. Separate provider permissions from OSS state backend permissions, identify secret-leakage risks, and troubleshoot authentication errors.

**Note:** Deployment examples assume a lab account/region with appropriate permissions. Run `apply` or `destroy` only on authorized resources after reviewing the execution plan.

## 2. Where Does the Provider Fit in Terraform?

```mermaid
flowchart LR
    A[HCL files: *.tf] --> B[Terraform Core]
    C[(State / Backend)] <--> B
    B --> D[Alibaba Cloud provider]
    E[RAM identity / STS / OIDC] --> D
    D --> F[Alibaba Cloud API]
    F --> G[VPC, ECS, OSS, RDS, ACK...]
```

| Component | Responsibility | Example |
| --- | --- | --- |
| **Terraform Core** | Reads HCL, resolves changes and dependency order | `terraform plan` |
| **Provider** | Connects to platform APIs and manages resource schemas | `aliyun/alicloud` |
| **Resource** | Object whose create/modify/delete lifecycle Terraform manages | `alicloud_vpc` |
| **Data source** | Reads the state of existing objects | `data "alicloud_zones"` |
| **State** | Maps resource addresses in code to real cloud resource IDs | `terraform.tfstate` |
| **Backend** | Stores state and coordinates concurrent access | Local or OSS |
| **RAM/STS/OIDC** | Supplies identity and limits API operations | RAM role, OIDC federation |

Terraform compares **desired configuration**, **state**, and **live state fetched from APIs**. `plan` proposes creations, updates, replacements, or deletions; `apply` executes operations permitted for the active identity.

**Provider and backend authenticate independently:** the provider needs permissions to read/write Alibaba Cloud resources; the OSS backend needs permissions to read/write state objects, plus Tablestore permissions if state locking is configured. Permission to create a VPC does not imply permission to read the state bucket.

## 3. Declaring the Alibaba Cloud Provider Properly

Example `versions.tf`:

```hcl
terraform {
  required_version = ">= 1.6.0"

  required_providers {
    alicloud = {
      source  = "aliyun/alicloud"
      version = "~> 2.3.0"
    }
  }
}
```

The local provider name is `alicloud`; its Registry source address is **`aliyun/alicloud`**. Resource type names typically start with `alicloud_`, such as `alicloud_vpc`. On the Terraform Registry, the `2.3.0` release line was published in November 2026; the constraint `~> 2.3.0` permits patch releases within `2.3.x`. For projects still on the `1.x` provider branch, review changelogs and migration guides before upgrading to `2.x`.

Avoid leaving the provider version unconstrained, or configurations may behave differently on developer laptops versus CI. After `terraform init`, Terraform records the resolved provider version and checksums in **`.terraform.lock.hcl`**. Typically, commit this lockfile to Git so everyone validates the same code against the same plugin set. When intentionally upgrading, run `terraform init -upgrade` and review both the lockfile diff and `plan`.

| Command | Meaning |
| --- | --- |
| `terraform version` | Show installed Terraform and provider versions |
| `terraform providers` | Inspect providers required by root and child modules |
| `terraform init` | Initialize backend, download providers, honor lockfile |
| `terraform init -upgrade` | Explicitly upgrade providers within version constraints |
| `terraform validate` | Check syntax/schema; does not guarantee API or permission success |

## 4. Regions, Zones, and Provider Aliases

`provider.tf`:

```hcl
variable "region" {
  description = "Alibaba Cloud region for the deployment"
  type        = string
  default     = "ap-southeast-1"
}

provider "alicloud" {
  region = var.region
}
```

A region such as `ap-southeast-1` contains multiple availability zones. vSwitches and certain services live inside specific zones; never assume a zone name implicitly from the region. Under current provider docs, omitting `region` in both provider and environment may fall back to `cn-beijing`. **Always specify the region explicitly** so resources are never provisioned in the wrong geography.

When targeting multiple regions:

```hcl
provider "alicloud" {
  region = "ap-southeast-1"
}

provider "alicloud" {
  alias  = "backup"
  region = "ap-southeast-2"
}

resource "alicloud_vpc" "primary" {
  vpc_name   = "tf-primary-lab"
  cidr_block = "10.60.0.0/16"
}

resource "alicloud_vpc" "backup" {
  provider   = alicloud.backup
  vpc_name   = "tf-backup-lab"
  cidr_block = "10.61.0.0/16"
}
```

Resources without `provider =` use the default configuration; `provider = alicloud.backup` forces the aliased configuration. Each alias may also require its own role/account in multi-account topologies. For child modules, pass explicit provider mappings and declare `configuration_aliases` when a module truly uses aliases. Never rely on whichever CLI profile happens to be “logged in” without pinning region and target.

## 5. Supported Authentication Methods

The provider needs credentials to sign API requests. Per current Alibaba Cloud authentication documentation, the main options include:

| Method | Credential source | When to use | Security considerations |
| --- | --- | --- | --- |
| Environment AccessKey | RAM user or STS AccessKey + secret + token | Local lab, runner with secret store | Never store in Git/logs; apply least privilege |
| Shared profile | Alibaba Cloud CLI config/profile | Developers managing multiple envs/accounts | Protect profile file; verify caller identity |
| ECS instance RAM role | STS credentials from ECS instance metadata | Terraform runner hosted on ECS | Harden runner/metadata; restrict role scope |
| AssumeRole | Source identity assumes target RAM role via STS | CI/CD, cross-account setups | Audit trust policy, STS permission, target policy |
| OIDC AssumeRole | OIDC token exchanged for temporary credentials | ACK RRSA or federated CI | Constrain trust subject/audience and token file |
| Credential URI | Custom internal credential broker | Runners with internal token broker | Secure endpoint, token, and transport |
| Cloud Shell | Session credentials issued by the platform | Practice or ad-hoc ops tasks | Verify identity/account before `apply` |

**Production preference:** RAM roles, AssumeRole, or OIDC instead of long-lived AccessKeys. Temporary credentials shrink the exposure window if leaked, though they do not replace least-privilege policies or runner access controls.

### 5.1. Credential Resolution Order

Alibaba Cloud documentation states that the provider checks credentials configured directly in the `provider` block first, followed by environment variables, shared configuration, and fallback methods depending on setup. Consequently:

- `access_key` and `secret_key` placed directly in the `provider` block take precedence over environment variables.
- Leftover environment variables from another account can silently override a configured `profile`.
- `ecs_role_name` only applies when Terraform executes on an ECS instance with that role attached.
- `assume_role` or `assume_role_with_oidc` requires compatible role/trust setup, not just any arbitrary key or token.

To avoid operating on the wrong account, enforce **one primary authentication mechanism per runner/environment**, verify identity prior to `apply`, and avoid unnecessary fallback chains.

## 6. Authenticating with Environment Variables

Keep the provider block limited to region:

```hcl
provider "alicloud" {
  region = var.region
}
```

On Linux/macOS, export variables in the shell session:

```bash
# Placeholders only; retrieve real values from an authorized secret store.
export ALICLOUD_ACCESS_KEY="<ACCESS_KEY_ID>"
export ALICLOUD_SECRET_KEY="<ACCESS_KEY_SECRET>"
export ALICLOUD_REGION="ap-southeast-1"

# If using temporary STS credentials, also export the matching session token:
# export ALICLOUD_SECURITY_TOKEN="<STS_TOKEN>"

terraform init
terraform validate
terraform plan
```

In PowerShell:

```powershell
$env:ALICLOUD_ACCESS_KEY = "<ACCESS_KEY_ID>"
$env:ALICLOUD_SECRET_KEY = "<ACCESS_KEY_SECRET>"
$env:ALICLOUD_REGION = "ap-southeast-1"

# If using STS:
# $env:ALICLOUD_SECURITY_TOKEN = "<STS_TOKEN>"

terraform init
terraform validate
terraform plan
```

Angle-bracketed tokens `<...>` mark placeholders, **not real credentials**. Environment variables reduce the risk of committing secrets in HCL, though they can still leak via process listings, shell history, debug logs, or CI transcripts. Inject them from a secret manager and revoke tokens afterward.

When using STS, you must pair `AccessKeyId`, `AccessKeySecret`, and `SecurityToken` from the same unexpired session. Mixing a `SecurityToken` with a different long-lived AccessKey causes authentication failures. Never use root/main account AccessKeys for routine deployments.

### 6.1. Distinguishing Terraform Variables from Provider Variables

`TF_VAR_region` populates `var.region` in HCL, whereas `ALICLOUD_REGION` is read directly by the provider. Likewise, `ALICLOUD_ACCESS_KEY` supplies provider credentials directly without declaring `variable "access_key"` in Terraform files.

```bash
export TF_VAR_region="ap-southeast-1"
export ALICLOUD_REGION="ap-southeast-1"
```

Never pass secrets via `terraform plan -var="secret_key=..."` or place them in `terraform.tfvars` for convenience. CLI arguments, plans, state files, and run artifacts can persist sensitive values. Setting `sensitive = true` masks selected terminal output, **it does not encrypt state**.

## 7. Authenticating with a Shared Profile

Alibaba Cloud CLI supports multiple credential profiles using AK, STS, RAM role chains, CloudSSO, or other methods depending on CLI/provider version.

```hcl
provider "alicloud" {
  region  = var.region
  profile = "iac-lab"
}
```

Or, where supported by the provider version, select via environment variable:

```bash
export ALICLOUD_PROFILE="iac-lab"
terraform plan
```

Profiles must already be configured in the Alibaba Cloud CLI / shared credentials file with restricted file permissions. Never commit profile contents containing AccessKeys into repositories. With CloudSSO/OAuth, complete the login flow and monitor credential expiration.

If Terraform still targets another account despite specifying `profile`, check for static credentials in HCL or leftover AK environment variables. Specifying `profile` is never a reason to skip identity verification.

## 8. Authenticating via ECS Instance RAM Role

When Terraform runs on an ECS instance with an attached RAM role, the provider fetches STS credentials from instance metadata and refreshes them automatically via supported mechanisms.

```hcl
provider "alicloud" {
  region        = "ap-southeast-1"
  ecs_role_name = "terraform-runner-lab"
}
```

Prerequisites: the role `terraform-runner-lab` must exist, be attached to the ECS runner, and carry policies for the managed resource APIs. Supporting provider versions also read the role name from the `ALICLOUD_ECS_ROLE_NAME` environment variable.

Setup sequence:

1. Create an ECS RAM role with an appropriate trust policy.
2. Attach policies allowing read/write only for required lab resources (e.g., VPC/vSwitch).
3. Attach the role to the ECS runner instance.
4. Verify instance metadata, DNS, and Alibaba Cloud API endpoints are reachable.
5. Restrict who can execute commands on the ECS runner; untrusted apps or SSRF bugs can expose metadata credentials.

**Note:** This does not work on laptops lacking ECS metadata. It also does not automatically grant remote state access on OSS if the role lacks storage/lock permissions.

## 9. AssumeRole for CI/CD and Multi-Account Setups

With `AssumeRole`, a runner holds a **source identity** and calls STS to obtain temporary credentials for a **target RAM role**. This fits centralized CI accounts managing separate application accounts.

```mermaid
sequenceDiagram
    participant CI as Terraform CI runner
    participant STS as Alibaba Cloud STS
    participant RAM as Target RAM role
    participant API as Resource API
    CI->>STS: AssumeRole(role_arn, session_name)
    STS->>RAM: Verify trust and permissions
    RAM-->>STS: Authorized
    STS-->>CI: Temporary AK + token
    CI->>API: API requests under target role permissions
    API-->>CI: Response
```

Example provider using source credentials already present in the environment or ECS role:

```hcl
variable "target_role_arn" {
  type        = string
  description = "RAM role ARN to assume for this environment"
}

provider "alicloud" {
  region = var.region

  assume_role {
    role_arn           = var.target_role_arn
    session_name       = "terraform-iac-lab"
    session_expiration = 3600
  }
}
```

`target_role_arn` follows `acs:ram::<ACCOUNT_ID>:role/<ROLE_NAME>`. `session_expiration` is in seconds and must stay within the target role's maximum session duration. Adding a `policy` parameter inside `assume_role` can only **further restrict** STS session permissions; it cannot grant rights beyond the target role's policies.

Three conditions must hold simultaneously:

1. The source identity has `sts:AssumeRole` permission on the target role.
2. The target role's trust policy trusts the source identity/account.
3. The target role's permission policy allows the required actions (e.g., create/read/modify VPC, vSwitch, ECS, or OSS).

A valid trust policy fails if the source lacks `sts:AssumeRole`; `sts:AssumeRole` permission fails if the target role does not trust the source. In CI, separate staging and production roles, use distinct `session_name` values for ActionTrail auditing, and avoid overly broad pipeline permissions.

## 10. OIDC AssumeRole and ACK RRSA

OIDC federation allows runners to exchange an **OIDC token** from an identity provider for STS credentials without storing long-lived AccessKeys. In ACK, **RAM Roles for Service Accounts (RRSA)** binds a RAM role to a Kubernetes ServiceAccount so workloads receive temporary credentials.

Example configuration once the OIDC IdP and token file are provisioned:

```hcl
variable "oidc_provider_arn" { type = string }
variable "oidc_role_arn"     { type = string }
variable "oidc_token_file"   { type = string }

provider "alicloud" {
  region = var.region

  assume_role_with_oidc {
    oidc_provider_arn = var.oidc_provider_arn
    role_arn          = var.oidc_role_arn
    oidc_token_file   = var.oidc_token_file
  }
}
```

`oidc_token_file` is the **filesystem path** to the token file, not a plaintext token embedded in HCL. In RRSA-enabled ACK clusters, the mutating webhook injects `ALIBABA_CLOUD_OIDC_PROVIDER_ARN`, `ALIBABA_CLOUD_OIDC_TOKEN_FILE`, and `ALIBABA_CLOUD_ROLE_ARN`; compatible provider versions can consume those directly to simplify configuration.

Implementation checklist:

- Create/configure the OIDC IdP and trust relationship with the RAM role.
- Restrict allowed subjects, audiences, and ServiceAccounts in the trust policy.
- Attach least-privilege resource policies to the RAM role.
- Grant the runner read access only to its own OIDC token file; never commit or copy tokens across environments.
- Verify token timeouts/refresh and Pod restart behavior.

When running CI outside Alibaba Cloud, the IdP and token injection mechanism differ from ACK; never copy lab token values or paths verbatim. Verify the `assume_role_with_oidc` schema against your pinned provider version.

## 11. Designing Least-Privilege RAM Permissions for Terraform

`terraform plan` requires read permissions for cloud state; `apply` requires `Create/Modify/Delete` actions plus `List/Describe/Tag` or dependency permissions. Granting create permissions without read permissions prevents Terraform from building plans.

| Scope | Example permissions to evaluate | Risk if overly broad |
| --- | --- | --- |
| VPC/network | Describe/Create/Modify/Delete VPC, VSwitch, SG, routes | Exposing firewalls or deleting production networks |
| ECS | Instances, disks, ENIs, tags, dependencies | Stopping or deleting critical workloads |
| OSS | Buckets, objects, ACL/policies for target scope | Data exposure or deletion |
| RDS | Instances/configs, status reads | Data loss, downtime, unexpected cost |
| Backend state | Read/write OSS state objects and Tablestore lock ops | Corrupting state or stealing secrets |
| CI identity | AssumeRole only into assigned environment | Cross-account privilege escalation |

Safe practice: start from the **exact set of managed resources**, log which API actions are invoked, and craft minimal policies; separate the role that “provisions IAM” from the role that “deploys compute/network.” Some `List/Describe` APIs handle resource scoping differently from write APIs; verify each service's RAM documentation instead of assuming ARN restrictions always apply. Never use `AdministratorAccess` as a default.

## 12. Complete Example: Creating a VPC and vSwitch

This example demonstrates provider and resource configuration; run it only in an authorized lab account/region. Directory layout:

```text
alibaba-iac-lab/
├── versions.tf
├── provider.tf
├── variables.tf
├── main.tf
├── outputs.tf
├── terraform.tfvars.example
├── .terraform.lock.hcl      # created after init; should be committed
└── .gitignore
```

`versions.tf`:

```hcl
terraform {
  required_version = ">= 1.6.0"
  required_providers {
    alicloud = {
      source  = "aliyun/alicloud"
      version = "~> 2.3.0"
    }
  }
}
```

`provider.tf`:

```hcl
provider "alicloud" {
  region = var.region
}
```

`variables.tf`:

```hcl
variable "region" {
  type    = string
  default = "ap-southeast-1"
}

variable "name_prefix" {
  type    = string
  default = "iac-training"
}

variable "vpc_cidr" {
  type    = string
  default = "10.60.0.0/16"
}

variable "vswitch_cidr" {
  type    = string
  default = "10.60.1.0/24"
}
```

`main.tf`:

```hcl
data "alicloud_zones" "available" {
  available_resource_creation = "VSwitch"
}

resource "alicloud_vpc" "lab" {
  vpc_name   = format("%s-vpc", var.name_prefix)
  cidr_block = var.vpc_cidr

  tags = {
    project     = "terraform-training"
    environment = "lab"
  }
}

resource "alicloud_vswitch" "lab" {
  vswitch_name = format("%s-vswitch", var.name_prefix)
  vpc_id       = alicloud_vpc.lab.id
  cidr_block   = var.vswitch_cidr
  zone_id      = data.alicloud_zones.available.zones[0].id
}
```

`outputs.tf`:

```hcl
output "vpc_id" {
  value = alicloud_vpc.lab.id
}

output "vswitch_id" {
  value = alicloud_vswitch.lab.id
}

output "zone_id" {
  value = data.alicloud_zones.available.zones[0].id
}
```

`terraform.tfvars.example`:

```hcl
region       = "ap-southeast-1"
name_prefix  = "iac-training"
vpc_cidr     = "10.60.0.0/16"
vswitch_cidr = "10.60.1.0/24"
```

Explanation:

- `data "alicloud_zones"` queries available zones without creating any zone.
- `alicloud_vswitch.lab.vpc_id = alicloud_vpc.lab.id` creates a dependency: the VPC must exist before the vSwitch.
- `zones[0]` is a lab convenience, not guaranteed optimal or stable in ordering; production must choose zones based on availability, HA, and quotas.
- The vSwitch CIDR must reside within the VPC CIDR without overlapping existing subnets; never copy lab CIDRs blindly into live networks without routing checks.
- Even simple VPCs and vSwitches are **real cloud resources** once applied and can introduce dependencies or related costs as stacks grow.

### 12.1. Command Workflow and Reading the Plan

```bash
# Run inside the lab Terraform directory.
terraform fmt -check
terraform init
terraform validate
terraform plan -out=lab.tfplan

# Review the saved plan before executing in the lab account.
terraform apply lab.tfplan
terraform output
```

`terraform fmt -check` checks formatting only; `terraform init` fetches providers and initializes the backend; `terraform validate` catches HCL/schema issues; `terraform plan` reads cloud state using current credentials; `terraform apply` modifies real resources. Never treat `validate PASS` as proof of RAM permissions, quotas, or service pricing.

In `plan` output, distinguish `+` (create), `~` (update in-place), `-` (destroy), and `-/+` (replace). `-/+` destroys and recreates the resource: scrutinize it carefully for ECS, RDS, storage, and production components.

After applying, verify the VPC/vSwitch in the Console under the **correct region**, match IDs from `terraform output`, and record the live configuration. Re-run `terraform plan` against the same state; with no drift, it should report `No changes`. Re-running does not create duplicate resources.

When finished with the lab, destroy only after confirming state manages solely lab resources:

```bash
terraform plan -destroy
# Run only after verifying impact and with lab cleanup authorization:
terraform destroy
```

`terraform destroy` is not a universally harmless cleanup command: it deletes everything tracked in state and can break dependencies or erase data.

## 13. OSS Backend, Tablestore Locking, and State Access Control

State can store resource IDs, network settings, and sensitive values. When multiple engineers collaborate on an environment, store state in a controlled remote backend rather than emailing `terraform.tfstate` or using shared folders.

Terraform's `oss` backend stores state in OSS and, per HashiCorp documentation, supports **state locking and consistency checks via Tablestore** when configured with a lock table. Both the OSS bucket and Tablestore table must be provisioned beforehand, usually via a separate bootstrap stack.

Conceptual `backend.tf` skeleton:

```hcl
terraform {
  backend "oss" {
    bucket  = "company-iac-state-example"
    region  = "ap-southeast-1"
    prefix  = "envs/lab/network"
    key     = "terraform.tfstate"
    encrypt = true

    # Once a Tablestore instance/table and exact endpoint exist:
    # tablestore_endpoint = "https://<instance>.<region>.ots.aliyuncs.com"
    # tablestore_table    = "terraform-state-lock"
  }
}
```

Replace the bucket name with an existing authorized resource; example names do not pre-exist. A Tablestore lock table must define the primary key required by the backend (`LockID` of type `String` in HashiCorp docs). **Never assume locking is active just because you use the OSS backend**: explicitly configure and verify locking.

| Channel | Required permissions | Failure mode |
| --- | --- | --- |
| **Provider** | API permissions for VPC/ECS/OSS/... in target account | `plan/apply` fails `Forbidden` or touches wrong account |
| **OSS backend** | Object permissions on configured state bucket/prefix | `init` or state writes fail with `AccessDenied` |
| **Tablestore lock** | Read/write/delete on lock/consistency table | Cannot acquire or release locks; concurrent jobs collide |

`assume_role` inside the `provider` block does not automatically make the OSS backend use that role. **The backend is initialized by Terraform Core with its own authentication settings**; check backend documentation for your Terraform CLI version.

Never hardcode AccessKeys inside `backend "oss"` or pass secrets via `-backend-config="secret_key=..."`, because Terraform can cache those values inside `.terraform` and saved plans. Use environment variables, profiles, roles, or backend-supported secret injection, and protect the state bucket with encryption, least privilege, versioning/backups, and auditing. Only one apply job should target a given state at a time; enforce concurrency controls in CI alongside locking.

## 14. Managing Secrets and Terraform Artifacts

Even if `provider.tf` contains no secrets, credentials or sensitive values can appear in state, plans, CLI history, debug logs, and CI/CD artifacts.

Sample `.gitignore`:

```gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
*.tfvars
*.auto.tfvars
crash.log
crash.*.log
override.tf
override.tf.json
*_override.tf
*_override.tf.json
```

A secret-free `terraform.tfvars.example` can be committed. **Do not ignore `.terraform.lock.hcl`** in most Terraform repositories; commit it so provider versions and checksums undergo review.

Key safeguards:

1. Never commit AccessKeys, STS tokens, OIDC tokens, passwords, or private keys to Git.
2. Use a secret manager or ephemeral runner credential issuance; restrict access to runner environment/process details.
3. Restrict read/write permissions on the OSS state bucket and Tablestore lock table; enable encryption and controlled backup/restore.
4. Never publish saved plans (`*.tfplan`); they can hold sensitive values even when masked in terminal output.
5. `sensitive = true` hides values in certain CLI outputs, **it does not encrypt** state or saved plans.
6. Avoid leaving `TF_LOG=TRACE` enabled routinely in production CI; trace logs can leak metadata or sensitive tokens.
7. If an AccessKey is exposed or committed, revoke and rotate it immediately, audit ActionTrail, and scrub Git history per policy; deleting the secret in a new commit does not remove it from older commits.

## 15. CI/CD: Temporary Credentials and Plan Review

```mermaid
flowchart LR
    A[PR edits *.tf] --> B[fmt, validate, scan]
    B --> C[CI obtains temporary credentials]
    C --> D[terraform plan]
    D --> E[Review plan and policies]
    E --> F{Approved?}
    F -->|Yes| G[Apply using environment-scoped role]
    F -->|No| H[Update PR]
    G --> I[Verify, audit, monitor]
```

Recommended workflow:

1. **PR checks:** `terraform fmt -check`, `terraform init -backend=false` where appropriate, and `terraform validate` to check configuration syntax.
2. **Plan:** run with a read-capable identity; some provider operations make API calls even during planning.
3. **Review:** confirm account, region, resources to create/modify/delete, security groups, IAM, data impact, cost, and rollback plan.
4. **Apply:** use AssumeRole/OIDC or an instance role scoped to the target environment, restricted to approved branches and environments.
5. **State lock:** prevent overlapping applies against the same state via backend locking and CI concurrency locks.
6. **Post-apply:** verify live resources, archive audit records, and monitor errors and cost.

A **saved plan** is bound to the state, providers, and backend configuration present when it was created; when applying on another runner, verify matching environment, credentials, backend, and compatible versions. If a plan becomes stale or cloud resources were modified out of band, generate and review a fresh plan.

## 16. Troubleshooting Common Errors

| Symptom | Possible cause | Verification steps |
| --- | --- | --- |
| `No valid credential sources` | Missing valid credentials, profile, or role | Check auth method and runner environment without printing secrets |
| `InvalidAccessKeyId`, signature error | Wrong/revoked AK or mismatched token | Verify RAM credentials and STS session |
| `SecurityTokenExpired` | STS token expired | Refresh credentials; check session duration |
| `UnauthorizedOperation` or `Forbidden` | Missing RAM action/resource permission or explicit deny | Inspect action, caller identity, trust/policy, ActionTrail |
| AssumeRole fails | Missing `sts:AssumeRole` or wrong trust policy | Check both source identity permissions and target role trust |
| OIDC reports invalid token | Mismatched subject/audience/path/trust | Inspect IdP, RRSA, and token file |
| `terraform init` cannot download provider | Wrong source/version, lockfile mismatch, or network block | Check Registry, `terraform providers`, and connectivity |
| `Unsupported argument` | Provider schema mismatch for version | Check docs/changelog for the pinned version |
| Region/zone unavailable | Wrong region, unsupported zone, or exhausted quota | Check `alicloud_zones`, quotas, and product availability |
| `plan` tries to recreate existing resource | Missing state mapping or changed resource address | Inspect `state`; consider reviewed `import` or `moved` block |
| OSS backend `AccessDenied` | Wrong backend permissions, bucket, or region | Check separate backend config and bucket policies |
| State lock held | Another apply running or crashed job left stale lock | Identify lock owner; never `force-unlock` blindly |
| Terraform hits wrong account | Stale shell AK/profile or wrong alias/role | Verify identity, region, and state key before `apply` |

Sensible debugging sequence: (1) `fmt`/`validate`, (2) provider source/version, (3) credential source and expiration, (4) IAM/trust policies, (5) backend/state lock, (6) region/quota/API limits. Never “fix” errors by hardcoding static secrets or granting full cloud admin rights.

## 17. Lab Exercise and Acceptance Criteria

**Task:** Configure a Terraform lab stack creating a VPC and vSwitch, practice authentication, inspect state, and outline a secure transition to CI/CD.

1. Create the HCL files from Section 12, declaring `source = "aliyun/alicloud"` and version, and state the chosen public region in your report.
2. Use an approved authentication method (environment/profile). If an ECS/ACK/CI runner is available, also test ECS RAM role or OIDC/AssumeRole; otherwise, document the design and trust policy without claiming live execution.
3. Run `terraform init`, `fmt -check`, `validate`, and `plan`. Verify account ID, region, and planned resources.
4. Review and `apply` in the lab; cross-check VPC/vSwitch IDs in the Console. Re-run `plan` and confirm `No changes` when no drift exists.
5. Distinguish provider authentication from backend authentication. If an OSS backend is already bootstrapped, configure an isolated state key and locking; otherwise describe the bootstrap plan.
6. Simulate a read permission or `sts:AssumeRole` failure using a restricted test role, log the failing API action, and explain how to narrow/fix the policy safely.
7. Draw a PR → plan → approval → apply pipeline diagram incorporating temporary credentials, state locking, and audit logging.
8. When done, run `plan -destroy` and destroy the lab only after confirming state holds no shared resources.

Report template:

```text
SERVICE_NAME:              CLOUD_PROVIDERS_ALIBABA
Lesson:                    Terraform Alibaba Cloud provider and authentication configuration
Region/account:            <lab environment, no secrets>
Terraform CLI:             <version>
Provider source/version:   aliyun/alicloud / <resolved version>
Auth:                      <env/profile/ECS role/AssumeRole/OIDC>
Role/permissions:          <permission scope, no secrets>
Backend/state/lock:        <local or OSS/Tablestore>
Resources:                 <VPC ID, vSwitch ID>
Validation:                <fmt, init, validate, plan, apply>
Re-plan:                   <No changes or diff explanation>
Security and cost:         <secret handling, quota, cleanup>
```

**Pass criteria:** confirm exact provider source/version and region; demonstrate non-hardcoded credential selection; run `plan`/`apply` in the correct lab account; verify clean re-plan; explain why provider permissions differ from backend permissions and how to keep state/plans secure.

## 18. Self-Check Questions

1. What are the roles of provider, resource, data source, state, and backend?
2. Why are `required_providers.source` and `.terraform.lock.hcl` critical in CI?
3. How do regions and zones differ? What risks arise if `region` is omitted?
4. If both `ALICLOUD_ACCESS_KEY` and static keys in the `provider` block exist, how do you know which credentials Terraform uses?
5. ECS instance RAM roles eliminate long-lived secrets, yet what risks remain?
6. What simultaneous permissions do both the source identity and target RAM role require for `AssumeRole`?
7. How does OIDC RRSA on ACK tie together ServiceAccount, IdP, and STS?
8. Why can `terraform validate` succeed while `terraform plan` still fails with `Forbidden`?
9. Why does `sensitive = true` not replace state encryption and saved-plan protection?
10. If Terraform proposes creating a resource that already exists in the cloud, what state/import checks should you perform before `apply`?
11. What safeguards prevent two pipelines from writing to the same OSS state simultaneously?
12. When should `terraform destroy` and `terraform force-unlock` not be used?

## 19. References

- [Terraform Registry — Alibaba Cloud provider](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs): source, versions, resources, and data sources.
- [Alibaba Cloud — Terraform authentication](https://www.alibabacloud.com/help/en/terraform/terraform-authentication): credential methods, precedence, RAM roles, OIDC, STS, and profiles.
- [Alibaba Cloud — Using the provider](https://www.alibabacloud.com/help/en/terraform/how-to-use-terraform-provider/): Terraform workflow and getting started.
- [Alibaba Cloud — VPC and vSwitch](https://www.alibabacloud.com/help/en/vpc/vpc-and-vswitch): VPC/vSwitch resource examples and zones.
- [HashiCorp — Terraform OSS backend](https://developer.hashicorp.com/terraform/language/backend/oss): OSS state, Tablestore locking, and backend auth permissions.
- [HashiCorp — Provider requirements](https://developer.hashicorp.com/terraform/language/providers/requirements): provider sources, version constraints, and lockfiles.
- [Alibaba Cloud RAM](https://www.alibabacloud.com/help/en/ram/): RAM policies, roles, and STS.

**Key takeaway:** Secure Terraform usage on Alibaba Cloud starts with **the right provider namespace/version, explicit regions, least-privilege temporary identities, and independently protected state**. ECS RAM roles, AssumeRole, and OIDC reduce long-lived AccessKey exposure; thorough plan reviews, permission audits, and proper state/CI controls make automating VPC, ECS, OSS, databases, and containers reproducible, auditable, and cost-controlled.
