# Separating State by Environment and Limiting Blast Radius

## 1. Learning Objectives

In the **CLOUD_PROVIDERS_ALIBABA** module, learners build and operate Alibaba Cloud infrastructure spanning accounts, RAM, VPC, ECS, OSS, and databases through containers, serverless, and observability. This lesson belongs to the **IaC and Automation** chapter and addresses a core question: **how do you prevent an infrastructure change in dev from accidentally affecting staging, production, or unrelated components?**

After completing this lesson, learners will be able to:

1. Explain what Terraform state is and why an overly large state increases the *blast radius* of a change.
2. Design state boundaries by **environment** and **component lifecycle** such as network, compute, and data.
3. Configure a remote backend on **Alibaba Cloud OSS** with **Tablestore** state locking while protecting state against unauthorized reads/writes.
4. Structure reusable modules and separate root modules for dev, staging, and prod without mistaking Terraform workspaces for security boundaries.
5. Implement an `init → validate → plan → review → apply` workflow that explicitly verifies environment, cloud account, state key, and region.
6. Move resources across states and handle drift or state locks safely without creating duplicate resources or accidental deletions.
7. Verify via a lab exercise that changes in one environment never appear in another environment's execution plan.

## 2. The Problem: One State Managing Everything

Suppose a learning platform runs three environments on Alibaba Cloud:

- **dev:** small ECS instances and networking for rapid development and testing.
- **staging:** mirrors production closely for running migrations and integration tests.
- **prod:** runs ECS/ACK, ApsaraDB RDS, OSS, and critical networking.

Teams newly adopting IaC sometimes use a single Terraform root, single backend, and a single broad-permission identity to manage all three environments. One edit to a module or input variable can produce a plan affecting components far outside the intended scope. If someone runs `terraform apply` from the wrong directory, the risk escalates further.

**Terraform state** stores the mapping between resource addresses in code and live cloud resources, along with attributes and dependency metadata. State is **not** a list of declarative requests; `.tf` files express desired configuration, whereas state records what Terraform currently tracks as managed.

Simple illustration:

| Concept | Example | Meaning |
| --- | --- | --- |
| Resource address | `module.network.alicloud_vpc.main` | Logical identifier inside a state |
| Alibaba Cloud resource ID | `vpc-example-id` | Real resource ID read/written by the provider |
| Backend | OSS bucket + object key | Where state is stored |
| State lock | Lock record in Tablestore | Prevents two processes from writing the same state concurrently |
| Root module | `environments/prod/network` | Execution unit for `plan`/`apply` |
| Provider credentials | CI RAM role or STS session | Effective permissions to mutate Alibaba Cloud APIs |

Sharing one state across VPC, RDS, and ECS for dev and prod causes several issues:

- Apply permissions often allow modifying unrelated components.
- The state file can expose sensitive details across the entire managed footprint.
- Long plans mixing multiple change sources make it hard to spot destructive deletions or replacements.
- Each `apply` locks the entire state, blocking independent teams.
- Rollbacks, migrations, and imports become broad and risky to operate.

**State boundaries define which resources Terraform manages during a given run.** They shrink the blast radius of a run, yet **they do not restrict the caller's IAM/RAM permissions**. You must separate state, permissions, pipelines, cloud accounts, and approval gates together.

## 3. Principles for Designing State Boundaries

### 3.1. Separate First by Environment

Example partitioning:

~~~text
Alibaba Cloud organization
├── Dev account
│   ├── dev/network/terraform.tfstate
│   ├── dev/compute/terraform.tfstate
│   └── dev/data/terraform.tfstate
├── Staging account
│   ├── staging/network/terraform.tfstate
│   ├── staging/compute/terraform.tfstate
│   └── staging/data/terraform.tfstate
└── Prod account
    ├── prod/network/terraform.tfstate
    ├── prod/compute/terraform.tfstate
    └── prod/data/terraform.tfstate
~~~

This tree shows **logical separation**; states do not all need to reside in one bucket. For environments needing strong isolation, use **separate Alibaba Cloud accounts**, distinct execution roles, and usually separate state buckets/namespaces. Even in a single lab account, each environment must still use **its own state object key** and scoped role/policy.

Never share a single `key` between dev and prod. Two independent roots pointing at one state object will fight over “ownership” of the same resources, producing skewed plans or overwriting each other's state.

### 3.2. Separate Further by Lifecycle and Ownership

Within an environment, avoid lumping everything into one state when lifecycles and owners differ:

| State | Typical resources | Owning team | Change cadence |
| --- | --- | --- | --- |
| `network` | VPC, vSwitch, routes, NAT, foundational security groups | Platform/network | Infrequent |
| `data` | RDS, data OSS buckets, backup mechanisms | Database/platform | Tightly controlled |
| `compute` | ECS, SLB/ALB, application runtime resources | Application/platform | More frequent |
| `container` | ACK clusters and cluster-level resources | Platform/SRE | Moderate |
| `observability` | SLS, CloudMonitor alarms, infra dashboards | SRE | Operations-driven |
| `shared` | Truly shared infrastructure | Platform/security | Isolated, restricted access |

Splitting by lifecycle prevents application deployments from touching core security groups or databases. Conversely, splitting into hundreds of tiny states creates heavy cross-state dependencies, operational overhead, and brittle ordering. Choose boundaries based on **ownership, lifecycle, risk level, independent deployability, and dependency flow**.

**Ownership rule:** each physical resource should be directly managed by **at most one state** at any time. Two roots declaring the same physical resource ID is an error to resolve before applying further.

### 3.3. Blast Radius Is a Stack of Safeguards

~~~mermaid
flowchart TB
    A["Pull request changing infrastructure"] --> B["Select environment + stack"]
    B --> C["Separate root module + state key"]
    C --> D["Environment-scoped RAM role"]
    D --> E["terraform plan for that stack only"]
    E --> F{"Policy and approvers accept?"}
    F -->|Yes| G["Apply exact saved plan<br/>in locked runner"]
    F -->|No| H["Revise / reject"]
    G --> I["Verify resources and drift"]
~~~

Even with separated states, credentials authorized to drop every RDS instance in prod remain dangerous. Effective blast radius depends simultaneously on:

1. **State scope:** resources present in the root's Terraform graph.
2. **API scope:** Alibaba Cloud RAM permissions of the execution role.
3. **Deployment scope:** pipeline rules restricting root, environment, branch/commit, and required approvals.
4. **Network and organizational boundaries:** accounts, VPCs, regions, resource groups, and guardrails.
5. **Review rigor:** inspecting every `create`/`update`/`delete`/`replace` action prior to `apply`.

## 4. Remote State on Alibaba Cloud: OSS + Tablestore

### 4.1. Why Avoid Local State for Teams?

By default, Terraform stores `terraform.tfstate` locally on the caller's machine. When engineers keep separate local state files, nobody sees what others provisioned, and files risk loss, overwrites, or accidental Git commits.

The **OSS backend** stores state in an object identified by `bucket + prefix + key`. **Tablestore** provides state locking so two processes cannot mutate the same state simultaneously. This is Alibaba Cloud's recommended shared Terraform pattern: <https://www.alibabacloud.com/help/en/terraform/five-minute-introduction-to-alibaba-cloud-terraform-oss-backend>.

~~~mermaid
sequenceDiagram
    participant CI1 as CI job A
    participant TS as Tablestore Lock
    participant OSS as OSS State
    participant API as Alibaba Cloud APIs
    participant CI2 as CI job B
    CI1->>TS: Request lock for dev/network state
    TS-->>CI1: Lock granted
    CI1->>OSS: Read state
    CI2->>TS: Request lock for same state
    TS-->>CI2: Denied / wait
    CI1->>API: Plan/Apply on target resources
    CI1->>OSS: Write updated state
    CI1->>TS: Release lock
    CI2->>TS: Retry within configured timeout
~~~

If Job A operates on `dev/network` and Job B operates on `prod/data` using **different state keys**, they proceed independently subject to backend policies and quotas. Sharing one Tablestore lock table does not lock all states globally; locks are keyed per individual state.

**Locking does not prevent users with Alibaba Cloud permissions from modifying resources directly via Console/API.** It only coordinates Terraform operations through the supported backend.

### 4.2. Preparing the Backend Before Running Terraform

In a lab, prepare:

- A dedicated OSS bucket for state with `private` ACL, Block Public Access where available, encryption, and versioning/backups per policy.
- A Tablestore instance and lock table. For the current OSS backend, the table requires a primary key `LockID` of type `String`.
- A pipeline RAM role with least-privilege permissions on the managed state object and Tablestore lock operations.
- Accurate OSS/Tablestore endpoints and region; for private network access, verify routes and DNS.
- A rule never to delete the state bucket, state object, or lock table from the same Terraform root that depends on them.

**Bootstrapping** state storage requires its own lifecycle: create it manually via controlled ops or via an isolated bootstrap root with its own state. Never create the backend bucket inside the same state that needs that bucket to initialize.

### 4.3. Backend Block and Per-Environment Config

In each **root module**, create `backend.tf`:

~~~hcl
terraform {
  backend "oss" {}
}
~~~

Backend blocks **cannot directly interpolate `var.environment`** like providers or resources. Instead of `key = var.env`, use **partial backend configuration** and supply the environment's backend file during `terraform init`.

Example `environments/dev/network/backend.tfbackend`:

~~~hcl
# Backend config for dev/network; MUST NOT contain AccessKeys or passwords
bucket              = "example-company-terraform-state"
region              = "ap-southeast-1"
prefix              = "learning-platform"
key                 = "dev/network/terraform.tfstate"
acl                 = "private"
encrypt             = true
tablestore_endpoint = "https://<ots-instance>.ap-southeast-1.ots.aliyuncs.com"
tablestore_table    = "terraform-state-locks"
~~~

The state object path assembled by the OSS backend in this example is:

~~~text
oss://example-company-terraform-state/learning-platform/dev/network/terraform.tfstate
~~~

The corresponding `environments/prod/network/backend.tfbackend` must specify a different key, and can use a **dedicated prod bucket, account, and role**:

~~~hcl
bucket              = "example-company-prod-tfstate"
region              = "ap-southeast-1"
prefix              = "learning-platform"
key                 = "prod/network/terraform.tfstate"
acl                 = "private"
encrypt             = true
tablestore_endpoint = "https://<prod-ots-instance>.ap-southeast-1.ots.aliyuncs.com"
tablestore_table    = "terraform-state-locks"
~~~

Hostnames and bucket names here are placeholders: substitute real authorized resources. Never use `<...>` strings verbatim.

The OSS backend's `encrypt = true` applies server-side encryption per backend options and does not replace access control. If organizational policy mandates SSE-KMS, configure bucket/KMS policies appropriately after verifying backend interaction. **State contents remain plaintext JSON structurally**; encryption at rest does not protect secrets from users who hold state read permissions.

### 4.4. State Permissions and Protection

| Protection layer | Design |
| --- | --- |
| Bucket/namespace | Dev and prod use distinct keys; sensitive environments use separate buckets/accounts |
| RAM | Dev CI roles cannot read/write prod state; prod separates read, edit, and delete |
| Tablestore | Only authorized runners may access the corresponding lock table |
| Encryption | Appropriate OSS SSE, HTTPS/TLS, KMS key access controls where used |
| Recovery | Versioning, retention rules, backups, and tested state restore drills |
| Leak prevention | Never commit `*.tfstate`, `*.tfstate.backup`, `*.tfplan`, or unredacted logs |
| Auditing | Monitor OSS access, ActionTrail API events, and pipeline history |
| Stability | Block direct bucket/backend edits during active `plan`/`apply` runs |

**Never place static AccessKeys in `backend.tfbackend`, `backend.tf`, or CLI flags.** Terraform can cache backend details in `.terraform/` and saved plans. Use RAM roles or temporary identities (STS/OIDC configured by your organization) for runners, injecting any secrets securely.

## 5. Repository Structure for Multiple Environments

A clean, controllable pattern keeps root modules separate while sharing resource definitions via reusable modules:

~~~text
infra/
├── modules/
│   ├── network/
│   │   ├── main.tf
│   │   ├── variables.tf
│   │   └── outputs.tf
│   └── ecs-app/
│       ├── main.tf
│       └── variables.tf
├── environments/
│   ├── dev/
│   │   ├── network/
│   │   │   ├── main.tf
│   │   │   ├── backend.tf
│   │   │   ├── backend.tfbackend
│   │   │   └── dev.tfvars
│   │   └── compute/
│   │       ├── main.tf
│   │       └── backend.tfbackend
│   ├── staging/
│   │   └── network/
│   │       ├── main.tf
│   │       ├── backend.tf
│   │       └── backend.tfbackend
│   └── prod/
│       ├── network/
│       │   ├── main.tf
│       │   ├── backend.tf
│       │   └── backend.tfbackend
│       └── data/
│           ├── main.tf
│           ├── backend.tf
│           └── backend.tfbackend
└── .gitignore
~~~

Here, each directory under `environments/<env>/<stack>` is an **independent root module** with its own state. Shared modules under `modules/` **do not hold their own state** when invoked solely by roots.

### 5.1. Reusable `network` Module

`modules/network/main.tf`:

~~~hcl
variable "environment" {
  type = string
}

variable "vpc_cidr" {
  type = string
}

resource "alicloud_vpc" "main" {
  vpc_name   = format("learning-%s-vpc", var.environment)
  cidr_block = var.vpc_cidr

  tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

output "vpc_id" {
  value = alicloud_vpc.main.id
}
~~~

Dev root at `environments/dev/network/main.tf`:

~~~hcl
terraform {
  required_version = ">= 1.6.0"

  required_providers {
    alicloud = {
      source = "aliyun/alicloud"
    }
  }
}

variable "region" {
  type = string
}

variable "environment" {
  type = string
}

variable "vpc_cidr" {
  type = string
}

provider "alicloud" {
  region = var.region
}

module "network" {
  source      = "../../../modules/network"
  environment = var.environment
  vpc_cidr    = var.vpc_cidr
}

output "vpc_id" {
  value = module.network.vpc_id
}
~~~

`environments/dev/network/dev.tfvars`:

~~~hcl
region      = "ap-southeast-1"
environment = "dev"
vpc_cidr    = "10.20.0.0/16"
~~~

Staging/prod roots invoke the same module with `staging.tfvars` or `prod.tfvars` and their respective backends. To prevent provider drift, pin/validate Terraform and provider versions and commit each root's `.terraform.lock.hcl` to source control after selecting supported versions.

**Note:** `.terraform.lock.hcl` locks provider dependencies, **not Terraform state**. The two locks solve completely different problems.

### 5.2. Why Separate Directories Are Clearer Than One Root with Multiple `.tfvars` Files

If you use a single root and run `plan -var-file=dev.tfvars` followed by `plan -var-file=prod.tfvars` **without switching backend state**, Terraform reuses the old state. Swapping `-var-file` does not switch the backend key. If an operator forgets to re-run `terraform init` to switch states, `plan` can propose massive edits or deletions against the wrong environment.

Separate root modules create explicit boundaries in the filesystem, backend config, and CI permissions, making it clear where pipelines are permitted to execute. A single root with automated backend-selection wrappers is possible, yet demands stricter tooling and discipline; for critical production systems, **separate roots + reusable modules** is easier to govern safely.

## 6. Scope-Verified `init`, `plan`, and `apply` Workflow

### 6.1. Operating on `dev/network`

Run from the `infra` repository root:

~~~bash
# Initialize only the dev/network root backend
terraform -chdir=environments/dev/network init \
  -backend-config=backend.tfbackend

# Validate configuration
terraform -chdir=environments/dev/network validate

# Generate a plan with explicit variable file
terraform -chdir=environments/dev/network plan \
  -var-file=dev.tfvars \
  -out=review.tfplan

# Review the exact saved plan output
terraform -chdir=environments/dev/network show review.tfplan

# After human and automated scope confirmation
terraform -chdir=environments/dev/network apply review.tfplan
~~~

These commands use `\` for Bash line continuation. In PowerShell, put each command on one line or use PowerShell's line continuation. Use `-chdir` explicitly rather than relying ambiguously on your current working directory.

**Important:** `review.tfplan` may contain secrets or sensitive values. Store it only in protected CI artifacts with short TTLs; never commit or publish it. Saved plans also become **stale** if state changes between `plan` and `apply`, requiring a fresh plan and review.

### 6.2. Preflight Before Every `apply`

At the start of a pipeline, print **non-sensitive** context for reviewers to verify:

~~~text
Environment: prod
Stack:       network
Repository:  infrastructure
Commit:      3a4f... (illustrative commit SHA)
Account:     prod-account-alias
Region:      ap-southeast-1
State:       oss://<prod-bucket>/learning-platform/prod/network/terraform.tfstate
Role:        ci-terraform-prod-network
Plan:        0 add, 1 change, 0 destroy (example)
~~~

Never print AccessKeys, STS tokens, plaintext passwords, full state dumps, or sensitive plan contents. Pipelines can verify the actual account ID via an identity API call under the assumed role and fail fast if it mismatches expected targets.

### 6.3. Mandatory CI/CD Stages

| Stage | Control | Acceptance condition |
| --- | --- | --- |
| Pull request | Format, validate, lint, IaC/security scan | Valid config, zero leaked secrets |
| Plan | Run from exact env/stack root with scoped RAM role | Backend key, account, and region match pipeline config |
| Review | Display resource addresses and update/replace/delete actions | Owner confirms scope |
| Policy gate | Evaluate plan JSON via policy engine if present | Sensitive changes approved |
| Apply | Single authorized runner executing the exact saved plan | Valid state lock; no substitutions |
| Verification | Verify live resources, health, and monitoring | Zero unexpected drift or errors |
| Audit | Log commit, approver, pipeline run, plan summary | Full traceability of who changed what and when |

For production, allow `apply` only from approved pipelines and restrict ad-hoc workstation runs. Enforce environment-level approvals, branch protection, and data/network owner sign-offs for sensitive changes.

### 6.4. Limiting Risk Through Both Config and Permissions

A plan touching only `prod/network` can still impact downstream services **through architectural dependencies** (changing routes, CIDRs, or ACLs). Small states limit which resources Terraform manages directly, without eliminating real-world blast radius. Reviews must still examine indirect impacts of network and data changes.

## 7. Why Workspaces Alone Are Not a Security Boundary

`terraform workspace` lets multiple states share one configuration/backend, which is handy for temporary test environments or identical setups. However:

- Workspaces do not create separate **Alibaba Cloud accounts**.
- Workspaces do not isolate RAM roles or access policies.
- Any user with broad backend access can inspect or modify other workspaces' states.
- Sharing a single root risks hitting the wrong workspace without extra checks.
- Environments with differing architectures (multi-subnet prod, HA databases, stricter reviews) benefit from clearer root and permission separation.

| Option | Best suited for | Risks / limitations |
| --- | --- | --- |
| Single state, swapping `.tfvars` | Tiny demos with no isolation needs | Zero change-scope separation; very error-prone |
| Single root, multiple workspaces | Experiments with identical topology and strict automation | Workspaces do not replace account-level authorization |
| Separate roots + separate state keys | Multi-environment setups and independent teams | Requires shared module versioning and workflow standards |
| Separate roots + separate accounts/buckets/roles | High-isolation production systems | Higher identity and operational overhead |
| Alibaba Cloud IaC Service with task/stack-managed state | Managed Terraform execution and template governance | Must understand task/stack/account boundaries and state storage; custom backends shift protection responsibility back to you |

**Practical recommendation:** dev, staging, and prod should have at minimum **separate state keys and pipelines**. Critical production workloads should also have **separate cloud accounts, runner identities, and state permissions**.

## 8. Limiting Blast Radius: Techniques to Use and Avoid Overusing

### 8.1. Splitting Roots/Modules by Ownership

If the application team updates ECS images or instance types frequently, do not force them to apply a state holding production RDS. Separate `compute` and `data` roots; grant the compute role compute APIs without RDS delete rights.

### 8.2. Using `plan` as a Review Contract

Read plans carefully:

- `+ create`: are new resources expected, within budget and quota?
- `~ update`: does an in-place change disrupt connectivity?
- `-/+ replace`: Terraform will recreate the resource; check data loss, downtime, and dependents.
- `- destroy`: does it delete an active RDS, OSS bucket, security group, or vSwitch?
- Does it alter **`output` values** consumed by downstream stacks?

Never approve solely from the summary line when replacements appear. For stateful databases, OSS buckets, or critical VPCs, require explicit owner sign-off.

### 8.3. The `-target` and `-replace` Flags

`terraform plan -target=...` narrows the graph for a single run, yet should be reserved as **an exception for recovery or special cases**, never routine deployments. Targeting leaves the rest of the configuration unevaluated, risking partial updates or drift.

`-replace` forces rebuilding a specific resource, risking destroy/create downtime. Never treat it as a casual “quick fix” in production.

After any exceptional targeted run, execute a **full plan** on that root to reconcile remaining differences. If you routinely want smaller scope, **split states/roots cleanly** instead of relying on `-target`.

### 8.4. Never Disable State Locking “Just to Run Faster”

When supported by the backend, Terraform acquires a lock for state-mutating operations. If another pipeline holds the lock, investigate and wait/coordinate rather than adding `-lock=false` to `plan` or `apply`.

Run `terraform force-unlock <LOCK_ID>` only after verifying the prior job is truly dead, confirming the exact state, and following operational approval. Force-unlocking while a writer remains active creates split concurrent writes and state corruption.

## 9. Cross-State Dependencies: Network, Compute, and Data

Suppose `prod/network` provisions the VPC and vSwitch, while `prod/compute` needs the VPC ID to launch ECS. Because they have separate states, `prod/compute` cannot reference `module.network.vpc_id` directly.

Three main integration patterns exist:

1. **Provider data sources:** query the VPC/vSwitch via Alibaba Cloud APIs by stable ID or tags using least-privilege read access.
2. **Controlled input injection:** pipelines capture network outputs and pass IDs via an authorized internal configuration/parameter store without hardcoding them in app code.
3. **`terraform_remote_state`:** reads outputs from the network state stored in the OSS backend.

Example in the compute root:

~~~hcl
data "terraform_remote_state" "network" {
  backend = "oss"

  config = {
    bucket = "example-company-prod-tfstate"
    region = "ap-southeast-1"
    prefix = "learning-platform"
    key    = "prod/network/terraform.tfstate"
  }
}

locals {
  vpc_id = data.terraform_remote_state.network.outputs.vpc_id
}
~~~

**Security warning:** reading via `terraform_remote_state` grants access to the source state snapshot through the backend—you cannot expose just one output without granting read access to the entire state file. Because source states can contain sensitive attributes, prefer provider data sources or explicitly publishing non-sensitive outputs into a permission-scoped catalog when high isolation is required.

**Deployment ordering:** the `network` state must provision and publish the VPC before `compute` consumes it. Whenever modifying the VPC, evaluate downstream consumers before applying even though the `network` root does not manage `compute`.

Never declare the same VPC in both the network and compute states “for convenience”; each resource has exactly one owning state.

## 10. Migrating Backends or Splitting Existing States

Splitting an older monolithic state carries risk. Distinguish two cases:

### 10.1. Moving Where State Is Stored Without Changing Resource Ownership

For example, moving local state to OSS or changing bucket/key under an approved plan:

1. Pause all pipelines and applies for that root.
2. Take a secure backup of current state and verify readability; never commit backups to Git.
3. Provision the OSS backend and lock table.
4. Run `terraform init -migrate-state` when transitioning from a previous backend to **move state contents** to the new backend. Verify all prompts before confirming.
5. Run `terraform state list` to verify all resource addresses remain intact.
6. Run `terraform plan`; expect **zero** unintended creates or destroys.
7. Only after acceptance, retire the old backend and update CI configs and permissions.

To **reconnect to an existing backend config** without migrating state, `terraform init -reconfigure` applies where appropriate. **Never substitute `-reconfigure` for `-migrate-state`** when transferring prior state.

### 10.2. Splitting Resource Ownership from One Large State into Multiple States

Suppose `prod/all` previously owned VPC, RDS, and ECS, and now you want `prod/data` to own RDS. This is an **ownership transfer**, not merely copying a state file:

1. Define target resource boundaries and map old root addresses to new root addresses.
2. Freeze changes, back up both source and target states, and verify no active writers exist.
3. Ensure the target root HCL matches **the exact live resource**, verifying physical IDs, attributes, and dependencies.
4. Use state-migration mechanisms supported by your Terraform version, or a controlled **remove from source management then import into target** workflow (some Terraform versions support declarative `removed` with `destroy = false` alongside `import` blocks—check version compatibility).
5. Confirm the source plan **does not propose deleting** the transferred resource and the target plan **does not propose recreating or replacing** it.
6. Finalize both states in approved order, verify IDs and ownership, and re-enable pipelines.
7. Update downstream consumers to point to the new data sources or remote_state outputs.

**Never** copy one state file into two backends and run both against the same live resources. Nor should you run `terraform state rm` followed by `terraform apply` without importing into the target state; doing so causes Terraform to treat existing infrastructure as brand new or orphaned.

### 10.3. Renaming Resource Addresses Within the Same State

When renaming a module or resource address inside a single state, use `moved` blocks or `terraform state mv` per your Terraform version and workflow. That differs from transferring resources between **two independent states**. Afterward, always review `plan` to confirm Terraform recognizes an address move rather than a destroy/recreate.

## 11. Drift, Locking, and State Recovery

**Drift** occurs when live Alibaba Cloud configs are altered outside Terraform or diverge from state—for example, someone edits a security group in the console and forgets to update HCL.

Required practices:

- Run scheduled read-only/advisory `terraform plan` checks with appropriate permissions; report diffs rather than blindly auto-applying every drift finding.
- Use `terraform plan -refresh-only` to inspect **state drift against live cloud reality**, understanding that `apply -refresh-only` updates state without reverting cloud resources to HCL.
- Reconcile legitimate out-of-band fixes back into source code via PR and review.
- Alert on abnormally long-lived state locks, OSS/Tablestore permission edits, deleted state objects, or unexpected object versioning activity.
- Perform controlled backups/restores: if state persistence fails, halt applies and verify real resources before restoring a prior state version.

### Distinguishing Incident Scenarios

| Scenario | Correct response |
| --- | --- |
| `Error acquiring the state lock` | Find the active job holding the lock; serialize runs; force-unlock only when confirmed stale |
| `AccessDenied` reading OSS state | Check role, bucket policy, object key, and region; never make the bucket public |
| `AccessDenied` on Tablestore | Check table permissions and endpoint; never disable locking to bypass errors |
| Plan wants to recreate existing resources | Verify state key/account, import/mapping, and drift before applying |
| Dev plan shows prod resources | Halt immediately; check backend, workspace, provider role, vars, and target account |
| Corrupted or missing state object | Halt writers, use versioning/backups and recovery procedure; verify real resource IDs |
| Resource edited in console | Assess drift; decide whether to codify in HCL or revert to desired state |
| State containing secrets shared accidentally | Revoke access, handle secret exposure, and rotate affected credentials if needed |

## 12. Lab: Independent Plans for Dev and Prod

### 12.1. Lab Context

A learning team has permission to provision two test VPCs in one or two Alibaba Cloud accounts. To minimize cost, the lab uses **VPCs** as demo resources instead of live RDS/ACK. Choose a region with service availability and quota.

Logical naming:

- `dev/network`: VPC `learning-dev-vpc`, CIDR `10.20.0.0/16`.
- `prod/network`: VPC `learning-prod-vpc`, CIDR `10.30.0.0/16`.

Even though one is named `prod`, **both remain lab environments**—never connect to real production. Prepare the backend and lock table first, verify CLI/Alibaba Cloud account and region, and avoid account-wide RAM credentials when narrower permissions suffice.

### 12.2. Execution Steps

**Step 1: Prepare two roots.** Follow the Section 5 layout. Create separate `backend.tfbackend` files for dev and prod with distinct object keys.

**Step 2: Initialize dev.**

~~~bash
terraform -chdir=environments/dev/network init \
  -backend-config=backend.tfbackend
terraform -chdir=environments/dev/network validate
terraform -chdir=environments/dev/network plan \
  -var-file=dev.tfvars \
  -out=review.tfplan
~~~

Verify the plan contains only `dev/network` resources in the expected region/account and nothing from prod. Apply only with lab authorization.

**Step 3: Initialize lab prod.** Run the same commands from `environments/prod/network` using `prod.tfvars` and prod's backend config. Never copy the `.terraform` directory from dev to prod.

**Step 4: Modify dev.** Edit a tag or display name on the dev VPC and run `plan`. Never alter the shared module in ways that affect both roots without checking both plans.

**Step 5: Compare both plans.**

| Command | Expected result |
| --- | --- |
| `plan` on `dev/network` | Only the dev VPC reflects the new change |
| `plan` on `prod/network` | Zero changes if prod config is untouched and drift-free |
| `state list` in dev | Only resources owned by `dev/network` |
| `state list` in prod | Only resources owned by `prod/network` |
| Inspect OSS objects | Two state objects at two distinct keys/buckets |
| Check locking | Two jobs on the same state serialize; different states run independently |

**Step 6: Safe contention exercise.** Run a controlled `plan`/`apply` test in the sandbox to observe locking behavior; never simulate race conditions in real production and never use `-lock=false`. Observe how the second job responds while the same state's lock is held.

**Step 7: Lab cleanup.** Only after confirming the right root, account, and resource IDs, run `plan -destroy` and clean up with lab approval. Never delete the backend bucket or Tablestore table while other states still depend on them. Clean up temporary resources and privileges per procedure.

### 12.3. Pass Criteria

- Both environments use **distinct backend keys**, and operators can prove exact state paths.
- Configurations reuse the same module while separating inputs, roots, and access rights.
- Dev changes never appear in the prod plan; prod never changes during a dev apply.
- Each live resource appears in at most one owning state.
- State locking protects each state; concurrent applies on one state are prevented.
- Reviewed plans and workflow evidence are captured without committing plans, state, or secrets to Git.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| One backend `key` for all environments | Overwrites/overlapping ownership, wrong plans | Separate keys, buckets, and roles per env and stack |
| Swapping only `-var-file` thinking state changed | Terraform reuses prior state | Use separate roots / re-init backend and verify state key |
| Relying solely on workspaces to isolate prod | Weak permission boundaries, easy workspace mistakes | Separate roots, roles, accounts/buckets per requirements |
| Putting passwords in backend config | Leaks via Git, `.terraform`, or saved plans | Use RAM roles/STS and secret managers |
| Omitting Tablestore locking | Concurrent pipelines corrupt state | Configure and authorize Tablestore lock table |
| Using `-target` routinely | Plans omit dependent updates | Split state properly; run regular full plans |
| Passing `-lock=false` on backend errors | Disables concurrent-write protection | Fix lock/backend issues and wait for jobs |
| Copying state to a new root and running both | Two owners fighting over one resource | Perform controlled ownership migration |
| Giving dev CI rights to drop prod RDS | Split state without API isolation | Separate RAM roles and cloud accounts |
| Reviewing only total add/change/destroy counts | Misses critical replacements or deletions | Review resource addresses, downstream impact, and plan JSON |
| Deleting state bucket inside a managed stack | Loses source of truth and control | Bootstrap backend independently |
| Exposing outputs via `terraform_remote_state` indiscriminately | Grants full read access to sensitive source state | Use permission-scoped data sources or parameter catalogs |

## 14. Operational Adoption Checklist

- [ ] Environments and root stacks are inventoried; every resource has exactly one owning state.
- [ ] Dev, staging, and prod never share the same backend object key.
- [ ] Production uses accounts, roles, and state storage hardened per risk classification.
- [ ] OSS bucket is private with HTTPS, encryption, versioning/backups, and proper retention.
- [ ] Tablestore lock table exists with `LockID: String` schema and CI permissions.
- [ ] Backend configs hold no AccessKeys/passwords; `.terraform`, state, plans, and secrets are excluded from Git.
- [ ] Root modules are isolated; shared modules have versioned dependencies.
- [ ] Pipelines verify environment, account, region, root, state key, and role before `plan`/`apply`.
- [ ] Plans highlight create/update/replace/delete clearly with assigned reviewers and approvals.
- [ ] Production applies run from saved plans on a single authorized runner with locking enabled.
- [ ] Cross-stack dependency ordering (`network → compute/data`) and safe output sharing are defined.
- [ ] State migration, `force-unlock`, drift, backup, and recovery drills are documented and practiced.
- [ ] Operators halt deployments immediately whenever plans touch out-of-scope resources.

## 15. Self-Check Questions

1. Why can running `terraform plan -var-file=prod.tfvars` in a root pointing at dev state cause severe incidents?
2. What do OSS remote backend and Tablestore each provide, and what kinds of changes does state locking **not** prevent?
3. A team splits `prod/network` and `prod/data` into two states. Is that alone enough to prevent the network RAM role from deleting RDS?
4. When `prod/compute` needs the VPC ID from `prod/network`, why can `terraform_remote_state` create an authorization risk?
5. Why is `terraform workspace` not equivalent to a security boundary between dev and production?
6. How does migrating an old state's backend differ from splitting resources out of one large state into a new state?
7. When a plan proposes recreating an existing ECS instance, what should you inspect before `apply`?
8. Why should `-target` be avoided in routine deployment workflows?

**Answer hints:** (1) Variable files do not change the state key; Terraform matches live resources against the wrong state. (2) OSS stores state and Tablestore serializes writes; neither blocks direct Console/API edits. (3) No—you must also restrict RAM, pipeline, and account permissions. (4) Consumers typically need read permission on the entire source state file. (5) Workspaces do not isolate identities or cloud permissions. (6) One relocates storage for the same resource set; the other transfers ownership across roots/states. (7) Verify root, backend, account/region, state list, real IDs, and drift/imports. (8) It skips parts of the dependency graph; design clean state boundaries instead.

## 16. References

Official documentation to verify against your exact Terraform version, Alibaba Cloud environment, and organizational standards:

1. [Alibaba Cloud Terraform — Quick start for Alibaba Cloud OSS Backend for Terraform](https://www.alibabacloud.com/help/en/terraform/five-minute-introduction-to-alibaba-cloud-terraform-oss-backend) — configuring OSS, Tablestore, and remote state.
2. [Alibaba Cloud Terraform — Terraform state](https://www.alibabacloud.com/help/en/terraform/introduction-to-terraform-state) — state concepts, versioning, locking, and risks.
3. [Alibaba Cloud Terraform — Storage and security of Terraform state files](https://www.alibabacloud.com/help/en/terraform/storage-and-security-of-terraform-state-file) — IAM/RAM, encryption, partitioning, sensitive state, and IaC Service.
4. [Alibaba Cloud Terraform — IaC Service overview](https://www.alibabacloud.com/help/en/terraform/iac-service-overview) — environments, template versions, stacks, and managed state.
5. [HashiCorp Terraform — OSS backend](https://developer.hashicorp.com/terraform/language/backend/oss) — `bucket/prefix/key`, `tablestore_table`, and `LockID` schema.
6. [HashiCorp Terraform — Backend configuration](https://developer.hashicorp.com/terraform/language/backend) — partial backend configuration and `-backend-config`.
7. [HashiCorp Terraform — State locking](https://developer.hashicorp.com/terraform/language/state/locking) — locking mechanics and `force-unlock` precautions.
8. [HashiCorp Terraform — Workspaces](https://developer.hashicorp.com/terraform/language/state/workspaces) — workspace behavior and limits for environment isolation.
9. [HashiCorp Terraform — Resource targeting](https://developer.hashicorp.com/terraform/tutorials/state/resource-targeting) — limitations and appropriate usage of `-target`.
10. [HashiCorp Terraform — Import existing resources](https://developer.hashicorp.com/terraform/language/import) — adopting existing resources during ownership transfers.
