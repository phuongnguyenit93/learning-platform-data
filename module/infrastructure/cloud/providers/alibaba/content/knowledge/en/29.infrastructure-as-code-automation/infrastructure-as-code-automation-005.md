# Terraform Modules for VPC, ECS, OSS, and Databases on Alibaba Cloud

## 1. Why Split Infrastructure into Terraform Modules?

In **CLOUD_PROVIDERS_ALIBABA**, learners practice building applications on Alibaba Cloud across VPC networking, ECS compute, OSS storage, databases, containers, serverless, monitoring, and cost control. As environments grow from a single sandbox to development, staging, and production, provisioning resources manually leads to configuration drift, opaque access controls, and unreliable disaster recovery.

**Infrastructure as Code (IaC)** declares infrastructure in version-controlled, peer-reviewable code that can be deployed repeatedly. **Terraform** is a declarative IaC tool; the **Alibaba Cloud Provider** exposes resource types such as VPC, vSwitch, ECS, OSS, and ApsaraDB RDS so Terraform can manage them through APIs.

A **Terraform module** is a set of Terraform files in one directory that accepts inputs (**variables**), declares resources, and returns results (**outputs**). Every Terraform configuration is a module; the directory where commands are invoked is the **root module**, and any modules it calls are **child modules**.

Lesson objectives:

1. Organize reusable modules for **VPC/vSwitch/security group**, **ECS**, **OSS bucket**, and **ApsaraDB RDS**.
2. Connect modules via outputs and inputs without hardcoding resource IDs.
3. Distinguish configuration, state, plan, apply, import, and drift.
4. Configure remote state management in OSS with state locking for team workflows.
5. Verify changes, protect stateful resources and data, and estimate costs prior to deployment.

Examples follow Terraform **HCL** and common resources from the **`aliyun/alicloud` provider**. Instance types, images, zones, database engines/versions, and quotas must be verified against your target account, region, and provider version. These snippets are **educational templates requiring environment-specific values**, not turnkey deployments guaranteed to run unchanged in every region.

## 2. Module Architecture for an Application

Suppose an order-management application team needs an isolated VPC, an ECS instance for the backend, an OSS bucket for files, and an RDS MySQL instance for transactional data. The internal network is split into an application vSwitch and a database vSwitch, both inside the VPC.

~~~mermaid
flowchart TD
    R["Root module: live/dev"] --> N["module network"]
    R --> C["module compute"]
    R --> S["module storage"]
    R --> B["module database"]
    N --> V["VPC"]
    N --> SW1["App vSwitch"]
    N --> SW2["DB vSwitch"]
    N --> SG["Security Group"]
    SW1 -. "vswitch_id" .-> C
    SG -. "security_group_id" .-> C
    SW2 -. "vswitch_id" .-> B
    V --> SW1
    V --> SW2
    C --> ECS["ECS instance"]
    S --> OSS["OSS bucket"]
    B --> RDS["RDS MySQL"]
    ECS -. "policy-controlled private access" .-> RDS
    ECS -. "OSS API via RAM permissions" .-> OSS
~~~

**You do not need `depends_on` on every module.** When the compute module consumes `module.network.app_vswitch_id`, Terraform builds the dependency graph automatically from that reference. However, dependencies without direct value references (such as waiting on an external configuration step) may still require explicit coordination.

| Module | Primary inputs | Provisioned resources | Primary outputs |
| --- | --- | --- | --- |
| `network` | Name, CIDR, zone | VPC, app/db vSwitches, app security group | `vpc_id`, `app_vswitch_id`, `db_vswitch_id`, `app_sg_id` |
| `compute` | Zone, app vSwitch, SG, image, ECS class | ECS instance | `instance_id` |
| `storage` | Bucket name, tags | OSS bucket and private ACL | `bucket_name` |
| `database` | DB vSwitch, app CIDR, RDS class/storage | RDS instance and logical database | `instance_id`, `database_name` |

These modules follow a **clear single-responsibility boundary**. Production topologies typically add modules for ALB, NAT Gateway, PrivateLink/endpoints, KMS, backups, CloudMonitor, and multi-zone HA. Never dump everything into one giant module merely because components belong to the same app.

## 3. Directory Structure and Module Contracts

A learning repository can be structured as follows:

~~~text
iac-alibaba/
├── modules/
│   ├── network/
│   │   └── main.tf
│   ├── compute/
│   │   └── main.tf
│   ├── storage/
│   │   └── main.tf
│   └── database/
│       └── main.tf
└── live/
    ├── dev/
    │   ├── versions.tf
    │   ├── variables.tf
    │   ├── main.tf
    │   ├── outputs.tf
    │   └── terraform.tfvars.example
    └── prod/
        └── ...
~~~

For readability, these examples place variables, resources, and outputs in **one `main.tf` per child module**. Real projects should split them into `variables.tf`, `main.tf`, `outputs.tf`, and a `README` as modules grow.

### 3.1. Module Interface Rules

- **Inputs** expose what callers are allowed to customize: CIDRs, zones, instance sizes, storage capacity. Add `type`, `description`, and `validation` blocks where helpful.
- **Outputs** export IDs or attributes needed by sibling modules, avoiding direct references into child module internals from the root.
- Child modules should not configure **provider credentials** or hold AccessKeys. The root sets up providers and passes aliases when targeting multiple accounts or regions.
- Never rely on randomly generated names across modules; pass values explicitly via outputs.
- Document migration paths and inspect `plan` carefully whenever changes may replace or delete resources.
- Pin provider and module versions explicitly to prevent surprises on updates.

## 4. Provider, Authentication, and Regional Availability Checks

In `live/dev/versions.tf`, declare Terraform and provider versions. The constraint below is an **example pinned to the `2.3.x` line**; confirm approved versions and compatibility documentation before upgrading.

~~~hcl
terraform {
  required_version = ">= 1.6.0"

  required_providers {
    alicloud = {
      source  = "aliyun/alicloud"
      version = "~> 2.3.0"
    }
  }
}

provider "alicloud" {
  region = var.region
}
~~~

Authentication should prefer **temporary RAM Role/STS credentials** over long-lived keys. When running Terraform on ECS, use an instance RAM role. In ACK/CI with OIDC trust configured, assume a RAM role via OIDC where supported by the environment and provider. For local development, the provider supports environment variables or CLI profiles per official guidance.

This Linux/macOS snippet **illustrates environment variable names only**—never embed real values in shared commands:

~~~bash
export ALICLOUD_ACCESS_KEY="<ID_FROM_SECRET_STORE>"
export ALICLOUD_SECRET_KEY="<SECRET_FROM_SECRET_STORE>"
# If using temporary STS credentials:
export ALICLOUD_SECURITY_TOKEN="<TEMPORARY_TOKEN>"
~~~

Never commit AccessKeys, tokens, `.tfvars` files containing secrets, or sensitive CLI outputs to Git. Credentials passed as command-line arguments can leak into process history and logs; in CI, use secret managers and identity federation.

### 4.1. Zone-Specific Resource Availability

A region contains multiple availability zones. Specific ECS instance types and RDS instance classes are not necessarily available in every zone or compatible with every disk/storage type. Before applying the root configuration:

1. Pick a region offering all required services.
2. Query valid zones and instance classes via console/API or provider data sources.
3. Confirm the compute vSwitch sits in a zone supporting the chosen ECS class.
4. Confirm the DB vSwitch sits in a zone where RDS supports your class, engine, storage, and billing model.
5. For multi-zone production, provision additional vSwitches and proper High Availability configurations; **two vSwitches in the same zone do not provide multi-zone HA**.

Data sources such as `alicloud_zones`, `alicloud_db_zones`, and `alicloud_db_instance_classes` help discover valid combinations. In the examples below, `zone_id`, `ecs_instance_type`, `image_id`, and `rds_instance_type` are passed from the root so constraints remain visible before applying.

## 5. Child Module `network`: VPC, vSwitch, and Security Group

`modules/network/main.tf`:

~~~hcl
variable "name"          { type = string }
variable "zone_id"       { type = string }
variable "vpc_cidr"      { type = string }
variable "app_cidr"      { type = string }
variable "db_cidr"       { type = string }

resource "alicloud_vpc" "this" {
  vpc_name   = format("%s-vpc", var.name)
  cidr_block = var.vpc_cidr
}

resource "alicloud_vswitch" "app" {
  vpc_id       = alicloud_vpc.this.id
  zone_id      = var.zone_id
  cidr_block   = var.app_cidr
  vswitch_name = format("%s-app-vsw", var.name)
}

resource "alicloud_vswitch" "db" {
  vpc_id       = alicloud_vpc.this.id
  zone_id      = var.zone_id
  cidr_block   = var.db_cidr
  vswitch_name = format("%s-db-vsw", var.name)
}

resource "alicloud_security_group" "app" {
  name   = format("%s-app-sg", var.name)
  vpc_id = alicloud_vpc.this.id
}

output "vpc_id" {
  value = alicloud_vpc.this.id
}

output "app_vswitch_id" {
  value = alicloud_vswitch.app.id
}

output "db_vswitch_id" {
  value = alicloud_vswitch.db.id
}

output "app_sg_id" {
  value = alicloud_security_group.app.id
}
~~~

Explanation:

- `alicloud_vpc` defines the private VPC CIDR; `alicloud_vswitch` creates subnets in the chosen zone.
- The **VPC CIDR** must encompass both `app_cidr` and `db_cidr`, and the two subnets must not overlap.
- The **Security Group** filters network traffic for ECS. This sample adds no public Internet ingress rules; define explicit rules per your access architecture (ALB/bastion/VPN) and verify the **default rules** of the chosen Security Group type.
- Placing both vSwitches in one zone keeps the lab simple; production requires multi-zone independence, routing, NAT, private endpoints, and hardened network policies.

Example addressing:

| Resource | Illustrative CIDR | Role |
| --- | --- | --- |
| VPC | `10.40.0.0/16` | Private address space |
| App vSwitch | `10.40.1.0/24` | Application ECS instances |
| DB vSwitch | `10.40.2.0/24` | RDS databases |

**Never open `0.0.0.0/0` to SSH port 22 or database port 3306** just to make a demo work. For administrative access, use controlled mechanisms such as an approved bastion host or VPN.

## 6. Child Module `compute`: ECS Inside the Created Network

`modules/compute/main.tf`:

~~~hcl
variable "name"              { type = string }
variable "zone_id"           { type = string }
variable "vswitch_id"        { type = string }
variable "security_group_id" { type = string }
variable "instance_type"     { type = string }
variable "image_id"          { type = string }

resource "alicloud_instance" "this" {
  instance_name              = var.name
  availability_zone          = var.zone_id
  instance_type              = var.instance_type
  image_id                   = var.image_id
  vswitch_id                 = var.vswitch_id
  security_groups            = [var.security_group_id]
  system_disk_category       = "cloud_essd"
  instance_charge_type       = "PostPaid"
  internet_max_bandwidth_out = 0
}

output "instance_id" {
  value = alicloud_instance.this.id
}
~~~

Why is this structure useful?

1. The compute module does not create its own VPC: it accepts vSwitch and Security Group IDs from `network`, letting Terraform evaluate network changes across the dependency graph.
2. `image_id` and `instance_type` are inputs rather than hardcoded values that may expire or be unavailable in other regions.
3. `internet_max_bandwidth_out = 0` avoids assigning public outbound bandwidth directly via this parameter in the lab; verify public IP behavior against any other attached network resources.
4. `system_disk_category = "cloud_essd"` works only when supported by the zone and instance class; adjust per regional availability.

To serve production web traffic, you still need load balancing, health checks, application deployment, autoscaling, image updates, and secret management. Terraform provisions base infrastructure; it does not deploy applications without additional provisioning or deployment mechanisms.

## 7. Child Module `storage`: OSS Bucket and Private Access

OSS is Alibaba Cloud's object storage service, commonly used for product images, documents, backups, and static assets. Bucket names must be **globally unique within the OSS namespace per service rules**. Application data buckets need private access, encryption, and lifecycle policies.

`modules/storage/main.tf`:

~~~hcl
variable "bucket_name" { type = string }
variable "tags" {
  type    = map(string)
  default = {}
}

resource "alicloud_oss_bucket" "this" {
  bucket        = var.bucket_name
  storage_class = "Standard"
  tags          = var.tags

  server_side_encryption_rule {
    sse_algorithm = "AES256"
  }

  versioning {
    status = "Enabled"
  }

  lifecycle {
    # ACL is managed by a separate resource.
    ignore_changes = [acl]
  }
}

resource "alicloud_oss_bucket_acl" "private" {
  bucket = alicloud_oss_bucket.this.bucket
  acl    = "private"
}

output "bucket_name" {
  value = alicloud_oss_bucket.this.bucket
}
~~~

**Provider version note:** the inline `acl` attribute on `alicloud_oss_bucket` is deprecated in modern provider releases; this sample uses the standalone `alicloud_oss_bucket_acl` resource. Managing the same setting in both the bucket and a sub-resource can cause perpetual opposing diffs; `ignore_changes = [acl]` prevents conflicts with the ACL sub-resource.

Additional controls to consider:

- **Block Public Access**, bucket policies, and least-privilege RAM policies; a private ACL alone does not guarantee another policy cannot expose data.
- **SSE-KMS** when centralized key management is required; the example uses `AES256` for simplicity. Choose an organization-approved option.
- **Versioning** protects against accidental overwrites/deletions but increases storage costs as old versions accumulate.
- **Lifecycle rules** expire or transition older objects where policy permits; handle prior versions carefully.
- **Logging, access auditing, retention, and replication** depending on business and compliance needs.

Never embed AccessKeys in application configs to access OSS. Workloads on ECS/ACK should use **RAM roles** or federated identities scoped to the specific bucket and prefix.

## 8. Child Module `database`: ApsaraDB RDS MySQL

**ApsaraDB RDS** is Alibaba Cloud's managed database service. This module provisions an RDS instance and a logical database, exporting the ID for downstream permission or application wiring.

`modules/database/main.tf`:

~~~hcl
variable "name"           { type = string }
variable "vswitch_id"     { type = string }
variable "app_cidr"       { type = string }
variable "instance_type"  { type = string }
variable "storage_gb"     { type = number }

resource "alicloud_db_instance" "this" {
  instance_name            = var.name
  engine                   = "MySQL"
  engine_version           = "8.0"
  instance_type            = var.instance_type
  instance_storage         = var.storage_gb
  db_instance_storage_type = "cloud_essd"
  instance_charge_type     = "Postpaid"
  vswitch_id               = var.vswitch_id

  # Lab: permit only the app subnet CIDR in the RDS whitelist layer.
  security_ips = [var.app_cidr]
}

resource "alicloud_db_database" "app" {
  instance_id = alicloud_db_instance.this.id
  name        = "shopdb"
}

output "instance_id" {
  value = alicloud_db_instance.this.id
}

output "database_name" {
  value = alicloud_db_database.app.name
}
~~~

Key details:

- `instance_type` must be an RDS class supporting MySQL 8.0, `cloud_essd`, the billing mode, and the target zone. Otherwise `plan` may succeed while `apply` is rejected by the API.
- `storage_gb` must fall within the valid range and step increments for the selected RDS class; `20` GB is an illustrative starting point, not guaranteed valid for every class.
- `security_ips` is the RDS network whitelist. Allowing the entire app subnet is convenient in a lab, whereas production should narrow access using supported IP/Security Group models alongside VPC isolation.
- This creates the logical database `shopdb`, without creating DB users or passwords. Provision least-privilege DB accounts, manage credentials via a secret store, and enforce client-side SSL/TLS.
- Production RDS data requires backups, tested restore procedures, storage monitoring, high availability, and **deletion protection**. Configure and verify these explicitly rather than assuming defaults enable them.

**Never hardcode passwords in HCL.** Even variables marked `sensitive = true` only hide terminal output—they do not keep secrets out of Terraform state. Use dedicated secret management and strict state access controls.

## 9. Root Module Wiring VPC, ECS, OSS, and RDS

### 9.1. Declaring Variables for the Dev Environment

`live/dev/variables.tf`:

~~~hcl
variable "region" {
  type    = string
  default = "cn-hangzhou"
}

variable "zone_id" {
  type        = string
  description = "Zone supporting the selected ECS and RDS classes"
}

variable "project" {
  type    = string
  default = "shop-dev"
}

variable "vpc_cidr" {
  type    = string
  default = "10.40.0.0/16"
}

variable "app_cidr" {
  type    = string
  default = "10.40.1.0/24"
}

variable "db_cidr" {
  type    = string
  default = "10.40.2.0/24"
}

variable "ecs_instance_type" {
  type = string
}

variable "ecs_image_id" {
  type = string
}

variable "oss_bucket_name" {
  type = string
}

variable "rds_instance_type" {
  type = string
}

variable "rds_storage_gb" {
  type    = number
  default = 20
}
~~~

### 9.2. Calling Modules and Passing Outputs as Inputs

`live/dev/main.tf`:

~~~hcl
module "network" {
  source   = "../../modules/network"
  name     = var.project
  zone_id  = var.zone_id
  vpc_cidr = var.vpc_cidr
  app_cidr = var.app_cidr
  db_cidr  = var.db_cidr
}

module "compute" {
  source            = "../../modules/compute"
  name              = format("%s-api", var.project)
  zone_id           = var.zone_id
  vswitch_id        = module.network.app_vswitch_id
  security_group_id = module.network.app_sg_id
  instance_type     = var.ecs_instance_type
  image_id          = var.ecs_image_id
}

module "storage" {
  source      = "../../modules/storage"
  bucket_name = var.oss_bucket_name
  tags = {
    Project     = var.project
    Environment = "dev"
    ManagedBy   = "terraform"
  }
}

module "database" {
  source        = "../../modules/database"
  name          = format("%s-mysql", var.project)
  vswitch_id    = module.network.db_vswitch_id
  app_cidr      = var.app_cidr
  instance_type = var.rds_instance_type
  storage_gb    = var.rds_storage_gb
}
~~~

In this file, `module.compute` does not know the vSwitch ID ahead of time. Referencing `module.network.app_vswitch_id` establishes provisioning order automatically.

`live/dev/outputs.tf`:

~~~hcl
output "vpc_id" {
  value = module.network.vpc_id
}

output "ecs_instance_id" {
  value = module.compute.instance_id
}

output "oss_bucket_name" {
  value = module.storage.bucket_name
}

output "rds_instance_id" {
  value = module.database.instance_id
}

output "database_name" {
  value = module.database.database_name
}
~~~

Never export passwords, tokens, or secrets as outputs. If an output must carry sensitive information, mark it `sensitive = true` and restrict state read permissions; `sensitive` does not encrypt or scrub values from state.

### 9.3. Environment Variable File

Sample `live/dev/terraform.tfvars.example`:

~~~hcl
region            = "cn-hangzhou"
zone_id           = "<zone-id-supported>"
project           = "shop-dev"
ecs_instance_type = "<ecs-class-supported>"
ecs_image_id      = "<image-id-in-region>"
oss_bucket_name   = "<globally-unique-private-bucket-name>"
rds_instance_type = "<rds-mysql-8-class-supported>"
rds_storage_gb    = 20
~~~

Angle-bracketed values are **mandatory placeholders**. This example file is safe to commit because it holds no secrets; live variable files and backend secrets must follow repository security policy. For OSS buckets, pick a globally unique valid name rather than generic ones like `my-bucket`.

To deploy another environment, create a **separate root module** under `live/prod`, reusing the same child modules with dedicated variables, an isolated state backend, and stricter protection controls. Do not merely swap the environment name and expect a single-zone layout to deliver production HA.

## 10. Terraform State and OSS Backend

### 10.1. What Is State?

Terraform **state** stores the mapping between HCL resources and real resource IDs/attributes. State enables Terraform to determine what to add, update, replace, or destroy when comparing desired configuration against live infrastructure.

Core commands:

| Command | Effect | Notes |
| --- | --- | --- |
| `terraform init` | Initializes providers, modules, and backend | Re-run when changing backend, providers, or modules |
| `terraform fmt -check` | Checks HCL formatting | Does not verify API validity |
| `terraform validate` | Checks syntax and schema against installed providers/modules | Does not guarantee quotas or regional support |
| `terraform plan` | Reads/refreshes state and calculates proposed changes | Does not create or delete resources |
| `terraform apply` | Executes approved changes | Can incur charges and downtime |
| `terraform output` | Reads outputs from state | Guard against leaking sensitive info |
| `terraform import` | Brings an existing resource into state at an address | Requires matching HCL before/after import |
| `terraform state mv` | Updates state mappings when refactoring resource addresses | Use carefully during module refactors |
| `terraform destroy` | Destroys resources managed by the configuration | Risks data loss and side effects |

**State can contain sensitive values**, including attributes marked `sensitive` or provider-recorded fields. Never commit `terraform.tfstate`, state backups, or sensitive plan files to Git.

### 10.2. Why Remote State and Locking Matter

If two engineers run `apply` concurrently against local state or an unlocked shared path, updates can overwrite one another and corrupt tracking. Alibaba Cloud supports Terraform's **OSS backend** for storing state in OSS, paired with **Tablestore** for state locking.

~~~mermaid
flowchart LR
    C1["CI pipeline"] --> L["Tablestore lock"]
    C2["Engineer (authorized)"] --> L
    L --> S["State file in OSS"]
    S --> R["Terraform plan/apply"]
    R --> A["Alibaba Cloud API"]
~~~

The state backend must **exist beforehand** (bootstrapped). Never manage the state bucket itself inside the same state it stores; deleting or misconfiguring that bucket breaks infrastructure management.

Example `backend` block in `live/dev/backend.tf` (replace placeholders for your environment):

~~~hcl
terraform {
  backend "oss" {
    bucket              = "<dedicated-terraform-state-bucket>"
    prefix              = "environments"
    key                 = "dev/terraform.tfstate"
    region              = "cn-hangzhou"
    encrypt             = true
    tablestore_endpoint = "https://<ots-instance>.<region>.tablestore.aliyuncs.com"
    tablestore_table    = "<existing-lock-table>"
  }
}
~~~

Notes:

1. The **bucket**, **Tablestore instance**, and **lock table** must already exist; for traditional Tablestore locking, the lock table requires primary key `LockID` of type `String` per backend documentation.
2. Verify exact endpoint hosts, region, and `prefix`/`key` paths for your account. These hosts are **illustrative only**—never guess production endpoints.
3. Authenticate without putting secrets in backend HCL. The backend uses its own credential resolution; **do not assume provider auth automatically propagates to the backend**.
4. State buckets need **Block Public Access**, least-privilege RAM permissions, encryption, versioning, auditing, and backups. Strictly limit who can read and write state.
5. Separate **dev/staging/prod** state by permission boundary and blast radius; never share one key across multiple root modules.
6. State locking serializes concurrent runs against a properly configured backend; it does not provide change approval or guard against accidental deletions.

Migrating local state to remote state requires running `terraform init` per Terraform guidance, keeping a secure backup, and verifying state afterward. Never delete local state before confirming the remote backend holds the full state.

## 11. Running Terraform from Lab to CI/CD

### 11.1. Safe Execution in a Lab Environment

Inside `live/dev`, after replacing placeholders and authenticating:

~~~bash
terraform init
terraform fmt -check -recursive
terraform validate
terraform plan -out=dev.tfplan
terraform show dev.tfplan
~~~

After the responsible reviewer **inspects the plan and approves** per process:

~~~bash
terraform apply dev.tfplan
terraform output
~~~

`dev.tfplan` may hold sensitive details; keep it inside secure build environments and purge per retention rules. Apply saved plans only against the matching state, backend, provider, and configuration. If infrastructure or state changes after planning, generate a fresh plan.

### 11.2. Reading Changes in a Plan

Terraform typically reports:

- **`+ create`:** provisions a new resource.
- **`~ update in-place`:** modifies attributes without recreating.
- **`-/+ replace`:** destroys and recreates the resource per provider semantics; risks IP changes, downtime, or data loss.
- **`- destroy`:** deletes the resource.
- **`No changes`:** desired state matches live state at plan time.

Edits such as changing a **vSwitch CIDR** or **ECS `image_id`** can force replacement or reboot depending on the resource and provider version. Never approve based on HCL diff line count; review the **exact actions Terraform proposes**.

For RDS and OSS, apply extra scrutiny:

| Change | Risk | Protection |
| --- | --- | --- |
| Delete or replace RDS instance | Data loss, downtime | Backups, deletion protection, approval workflow |
| Change DB class/storage | Cost or connection interruption | Maintenance window, staging test, class docs |
| Delete OSS bucket | Application data loss | Prevent destroy, backups/versioning, access controls |
| Overly broad security group | Service exposure | Policy-as-code, rule-by-rule review |
| Change subnet/CIDR | Recreates vSwitch/ECS, shifts IPs | Migration plan and dependency audit |
| Major/minor provider upgrade | Schema/update behavior changes | Pin versions; test `plan` in staging first |

For critical resources, `lifecycle.prevent_destroy` causes Terraform to reject plans that would destroy them under supported conditions. This is only one layer: pair it with RAM permissions, backups, approvals, and governance. Never remove `prevent_destroy` just to rush a destroy without a data plan.

### 11.3. Automation Pipeline

Typical Terraform pipeline:

~~~mermaid
flowchart LR
    PR["Pull Request"] --> F["fmt + validate"]
    F --> P["plan"]
    P --> G["Code review + policy + cost"]
    G --> A["Approved apply"]
    A --> V["Verify resource + monitor"]
~~~

In enterprise setups:

- Run `fmt`, `validate`, linters, and policy checks on PRs; store plans in protected storage.
- Use **RAM Roles/OIDC** or temporary identities with distinct roles for `plan` and `apply`; grant write rights only to `apply`.
- Restrict approvers, enforce branch protections, and define emergency break-glass procedures.
- Log **who applied what, to which environment, from which commit**, and capture Alibaba Cloud audit trails.
- Run scheduled **drift** checks via controlled `plan` runs; reconcile out-of-band edits via `import` or code updates rather than blind overwrites.
- Apply `project`/`team`/`environment` tags and monitor budgets/quotas; note that some resources differ in tag limits or schemas.

Never allow two pipelines to manage the same state without locking and serialization.

## 12. Module Reuse and Lifecycle Management

### 12.1. Local Modules vs. Registry Modules

| Source type | Example `source` | When appropriate |
| --- | --- | --- |
| Local path | `../../modules/network` | Labs or monorepos |
| Versioned Git source | Git repository pinned to a verified tag/commit | Sharing modules across repositories |
| Registry module | Published, versioned module | Large organizations with shared standards |

Separate **module versions** from **provider versions**. Modules can evolve input/output contracts while providers change resource schemas; test both together.

### 12.2. Avoid Turning Modules into Black Boxes

A good module provides:

- Documentation stating its purpose and managed resources.
- Typed, validated inputs with sensible defaults.
- Stable outputs without exposing secrets.
- Documented prerequisites: supported zones, RDS classes, ECS images, RAM permissions.
- Upgrade notes highlighting breaking or replacement impacts.
- A minimal, testable root example.
- Versioned releases with changelogs and migration notes when resource addresses move.

Avoid exposing an optional variable for every conceivable provider attribute if it obscures intent. Reusability means **a clean interface for a coherent set of needs**, not stuffing every knob into one monolithic module.

### 12.3. Refactoring Without Accidental Resource Deletion

Moving `alicloud_instance.api` from root into `module.compute.alicloud_instance.this` makes Terraform see two distinct state addresses. Moving HCL alone without migration causes `plan` to propose destroying the old instance and creating a new one.

During refactors, use Terraform **`moved` blocks** where supported or controlled `terraform state mv`, then run `plan` to confirm zero unintended replacements.

Conceptual example:

~~~hcl
moved {
  from = alicloud_instance.api
  to   = module.compute.alicloud_instance.this
}
~~~

`from` must match the old state address and `to` must exist in the new configuration. Changing providers or resource types requires separate migration steps; `moved` does not cover every scenario.

### 12.4. Importing Existing Resources

Organizations often already have VPC/ECS/OSS/RDS resources before adopting IaC. Decide which resources belong under Terraform management. For existing assets, `terraform import` requires the exact resource ID and matching HCL configuration:

~~~bash
# Example importing an existing VPC to manage:
terraform import 'module.network.alicloud_vpc.this' '<vpc-id>'
terraform plan
~~~

Importing records only the state mapping; it neither writes complete HCL nor guarantees a clean plan. Inspect every attribute afterward so Terraform does not quietly plan updates or replacements against live settings.

### 12.5. Environment Separation and Permissions

**Dev, staging, and production** should have distinct state files, RAM roles, and change controls—reusing the same child modules with different variables, policies, and approvals.

Never treat Terraform workspaces as security boundaries across environments: if multiple workspaces share one backend and IAM identity, operators can still impact production. For critical environments, separate backend buckets/prefixes, cloud accounts/projects, and IAM policies per real risk boundaries.

## 13. Cost, Security, and Recovery

### 13.1. IaC Does Not Mean Free Infrastructure

Every provisioned resource can incur charges:

| Resource | Cost components | What to monitor |
| --- | --- | --- |
| ECS | Instance-hours, disks, bandwidth, public IP/EIP | Instance class, uptime, data disks |
| VPC/vSwitch | Associated network services, NAT/endpoints/traffic | Actual network topology |
| OSS | Capacity, API requests, egress bandwidth, versioning, storage tier | Bucket count, object lifecycle, Internet egress |
| RDS | Instance class, storage, backups, add-ons | HA, disk size, read replicas, provisioned IOPS |
| State backend | OSS state storage, Tablestore locks, audit logs | State size, retention, permissions, run volume |

Never hardcode fixed pricing into templates since rates and availability vary by region, plan, and time. Check Alibaba Cloud's Pricing Calculator and billing console, set budgets, and use tags for cost allocation.

### 13.2. IaC Lifecycle Security

Minimum requirements:

1. **Execution identity:** least-privilege RAM policies and temporary credentials whenever possible.
2. **State protection:** private backend, encryption, restricted read/write access, auditing, and locking.
3. **Secrets:** no passwords/AccessKeys in HCL, public `.tfvars`, outputs, or logs; understand state sensitivity.
4. **Networking:** never expose security groups broadly to the Internet; keep RDS private with tight whitelists; avoid public IPs on ECS by default.
5. **Data:** OSS Block Public Access, encryption/versioning, RDS backups, and restore testing.
6. **Change lifecycle:** code review, plan inspection for replace/destroy, pre-apply approval, rollback/migration plans.
7. **Monitoring:** CloudMonitor/SLS/ARMS or configured observability to verify live resource health post-apply.

For RDS, backup and recovery are critical operational responsibilities. `terraform apply` is not a transactional data rollback mechanism: if a schema or instance is dropped erroneously, recovery depends on backups, PITR, DB capabilities, and tested procedures.

### 13.3. Avoiding Drift Between Console and HCL

If an engineer modifies a Security Group in the console without updating HCL, the next `terraform plan` will propose reverting it. That divergence is drift between live state and desired code.

Handling workflow:

1. Identify who changed it and why.
2. Evaluate the diff against security requirements and live system behavior.
3. If valid, update HCL or perform proper state import/migration.
4. If unauthorized, restore the approved baseline via peer-reviewed `plan`/`apply`.
5. Never scatter `ignore_changes` broadly to mask critical drift on security groups, RDS whitelists, or OSS policies.

## 14. Lab: Building a Reusable Dev Stack

**Task:** Provision one VPC, two vSwitches, one private ECS instance, one private OSS bucket, and one RDS MySQL instance in an Alibaba Cloud lab account. No real application installation is required; the focus is verifying module layout, state, and plan output.

### Step 1 — Select Supported Parameters

Verify region/zone, ECS image, ECS instance type, RDS MySQL 8.0 class and storage type, and a globally unique bucket name. Check RAM permissions and quotas; estimate test costs.

### Step 2 — Set Up the Repository

Create the directory structure described earlier. Copy the module snippets into each `main.tf`, configure the provider in root, and supply variable values. Use local module paths and confirm inputs and outputs align.

### Step 3 — Pre-Deployment Validation

Run:

~~~bash
terraform init
terraform fmt -check -recursive
terraform validate
terraform plan
~~~

If `validate` reports schema errors, check your provider version and matching resource docs. If `plan`/`apply` fails due to unavailable instance classes, images, or zones, verify regional offerings rather than guessing values.

### Step 4 — Controlled Deployment

Once approved, apply the plan. Verify outputs return valid VPC, ECS, RDS, and bucket IDs. Confirm in the console or via CLI that resources exist in the target region.

### Step 5 — Security and Connectivity Checks

Confirm app/db vSwitches do not overlap; ECS has no unintended public inbound rules; RDS sits inside the VPC with a scoped whitelist; and the OSS bucket enforces private ACL plus expected encryption/versioning. If live access needs extra network paths or RAM roles, document those additional resources clearly.

### Step 6 — Testing a Change

Modify a harmless tag or safe parameter in the lab and run `plan` to observe the diff. Test what happens when changing ECS class or CIDR (without necessarily applying) to observe replacement plans; apply only when consequences are understood.

### Step 7 — Handover and Lab Cleanup

Document configurations, outputs, regions, costs, plans, and issues encountered. Before destroying lab resources, **review `plan -destroy`**, check backups/data, and get cleanup approval. Non-empty versioned OSS buckets and RDS instances may require extra steps; never assume `destroy` always succeeds cleanly or safely.

| Criterion | Completion evidence |
| --- | --- |
| Modularization | Four child modules with clear inputs/outputs |
| Wiring | Root passes `app_vswitch_id`, `db_vswitch_id`, and SG ID |
| Regional validity | Zones and instance classes verified as supported |
| Authentication | Zero hardcoded credentials in HCL |
| State | Backend/locking documented or configured for authorized env |
| Validation | `fmt` and `validate` pass; `plan` reviewed |
| Resources | VPC, ECS, OSS, RDS provisioned as intended |
| Security | Security group, DB whitelist, and private OSS verified |
| Cost | Cost estimate and lab cleanup policy documented |

## 15. Common Errors and Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Provider fails to download | Wrong source/version, proxy, or unreachable registry | Check `required_providers`, Terraform version, and network |
| Unauthorized/Forbidden | RAM role lacks permissions or credentials invalid/expired | Check caller identity, permission scope, and STS session |
| Invalid zone / instance type | ECS/RDS class unavailable in zone | Verify class/zone via data source or console |
| Subnet `InvalidParameter` | CIDR outside VPC or overlapping vSwitches | Check CIDR math and VPC bounds |
| `BucketAlreadyExists` | OSS bucket name already taken globally | Pick another valid globally unique name |
| RDS creation fails | Unsupported engine/class/storage/zone or quota | Check supported combinations and service quotas |
| State lock error | Concurrent apply, stale lock, or Tablestore misconfig | Check active jobs, permissions, endpoint, and lock; never `force-unlock` blindly |
| Plan wants to replace critical resource | Changed `ForceNew` property or resource address | Stop apply; inspect migration, `moved`/`import`, and backups |
| Repeated OSS ACL diff | Bucket and ACL resource both managing `acl` | Use standalone ACL resource with `ignore_changes` on bucket |
| Drift after console edit | Reality diverged from HCL/state | Review change; update code or reconcile per policy |

## 16. Production Checklist for Terraform Modules

- [ ] Each module has one clear responsibility, typed inputs/outputs, and documentation.
- [ ] Provider and module versions are pinned with a tested upgrade process.
- [ ] Root modules are separated by environment, state, and RAM permissions.
- [ ] Region, zone, instance class, and disk types are verified prior to `apply`.
- [ ] VPC/vSwitch CIDRs do not overlap; security groups expose only necessary ports.
- [ ] ECS is not exposed publicly unintentionally; workloads avoid long-lived AccessKeys where safer auth exists.
- [ ] OSS buckets are private with public access blocks, encryption, and data-appropriate lifecycle/versioning.
- [ ] RDS uses minimal network access, dedicated accounts, backups, and a tested recovery plan.
- [ ] Remote state on OSS is protected with locking, and secrets never leak into plans/logs/Git.
- [ ] CI runs `fmt`, `validate`, `plan`, policy checks, and approved `apply`.
- [ ] Every replacement/destruction of stateful resources evaluates downtime and backups.
- [ ] Tags, cost estimates, monitoring, and lab teardown schedules are in place.

Terraform modules help teams build Alibaba Cloud infrastructure consistently, reusably, and with pre-deployment verification. The greatest value comes from **clean module interfaces**, **secure state management**, **accurate resource references**, **disciplined plan/review/apply workflows**, and **ongoing post-deployment operations**, rather than merely shrinking HCL line counts.

## References

- [Terraform Registry — Alibaba Cloud Provider](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs)
- [Terraform Registry — VPC resource](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/vpc)
- [Terraform Registry — ECS instance resource](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/instance)
- [Terraform Registry — OSS bucket resource](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/oss_bucket)
- [Terraform Registry — RDS instance resource](https://registry.terraform.io/providers/aliyun/alicloud/latest/docs/resources/db_instance)
- [HashiCorp — OSS backend](https://developer.hashicorp.com/terraform/language/backend/oss)
- [Alibaba Cloud — Terraform authentication](https://www.alibabacloud.com/help/en/terraform/terraform-authentication)
- [Alibaba Cloud — OSS remote state and Tablestore locking](https://www.alibabacloud.com/help/en/terraform/five-minute-introduction-to-alibaba-cloud-terraform-oss-backend)

These links serve as the reference point for the latest specifications before running; examples in this lesson are conditional, as resource availability and provider behavior may evolve across versions.
