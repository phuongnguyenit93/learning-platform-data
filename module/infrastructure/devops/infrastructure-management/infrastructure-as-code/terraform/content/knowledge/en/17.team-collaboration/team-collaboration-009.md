# Avoiding Conflicts When Multiple Root Modules Affect the Same Resource

In an organization, multiple teams may use separate Terraform root modules to deploy networking, shared platforms, databases, and applications. Splitting root modules separates responsibilities and release cycles, yet it also creates risk if multiple configurations manage the same live resource or write to the same state. When that happens, plan/apply runs can overwrite one another's changes, create duplicate resources, or destroy resources another team depends on.

The core rule is explicit ownership: each live resource should have only one authoritative management address in one state at any point in time. Other root modules should consume information through outputs, data sources, or a clearly published interface. State locking prevents concurrent writes to the same state; it does not lock a cloud resource organization-wide when that resource is managed across separate states.

## 1. Root Modules and Management Scope

A root module is the Terraform configuration in the directory where operators run commands like `terraform init`, `terraform plan`, and `terraform apply`. Each root module can have its own backend, workspace, provider configuration, input variables, and state.

For example, an organization might organize configurations like this:

```text
infrastructure/
├── network/
│   ├── main.tf
│   └── versions.tf
├── data-platform/
│   ├── main.tf
│   └── versions.tf
└── applications/
    ├── catalog-api/
    │   ├── main.tf
    │   └── versions.tf
    └── billing-worker/
        ├── main.tf
        └── versions.tf
```

Each directory can be an independent root module with its own state. Splitting this way establishes release, access, and accountability boundaries. However, directory boundaries do not automatically enforce resource ownership. Teams must specify which root module creates, updates, and deletes each VPC, subnet, database, bucket, security group, or shared service.

## 2. What Risks Arise When Multiple States Manage One Resource?

Suppose the `network` root module declares a VPC and stores that address in state A. The `application` root module also declares the same VPC or imports it into state B. Both states can hold the ID of the exact same AWS object.

When that happens:

- Root module A might alter CIDR or tags per the network team's configuration.
- Root module B might apply a different configuration and overwrite attributes on that same VPC.
- A's plan does not necessarily know B just applied, because state A is not updated by state B.
- B's plan likewise does not know state A just made changes.
- One root module might propose destroying or replacing the object while the other still relies on it.

Terraform does not provide a global lock for shared cloud resources across states. Providers can read current state, yet two states can still claim ownership of the same object. The outcome can be recurring drift, configuration tug-of-war, unexpected deletions, or states that no longer consistently reflect ownership.

## 3. Distinguishing Same-State Conflicts from Cross-State Conflicts

These two scenarios involve different mechanisms and remedies:

| Scenario | What happens | Does locking help? |
|---|---|---|
| Two pipelines share one backend key/workspace and one state | Both access the same state; one operation may have to wait for the other | Yes, backend locking can serialize operations requiring locks |
| Two root modules use separate states yet manage the same live resource | Each state has its own lock and is unaware of the other's ownership | No, state A's lock does not lock state B or the cloud resource |
| Two root modules share one state but have different configurations | One state is interpreted by multiple root configurations; each may propose deleting addresses missing from its own config | Locking only prevents concurrent writes; it does not fix improper state sharing |
| Two root modules manage separate resources with dependent references | Independent states exchange data through an interface | Requires pipeline ordering; state locks do not create cross-root transactions |

Do not share a backend key merely to “share” state across root modules. One state should belong to one root configuration with clear responsibility. If two root modules must coordinate, pass required data via outputs or data interfaces instead of co-managing the same object.

## 4. State Locking Is Scoped to a Single State

When a backend supports locking, Terraform acquires a lock before state-protecting operations. For instance, two pipelines running apply against the same workspace/state are typically serialized by the backend.

However, if `network` uses state key `network/production.tfstate` while `catalog-api` uses `apps/catalog/production.tfstate`, the two states have independent locks. If both declare the same VPC, network's lock will not stop the application pipeline from modifying that VPC.

Therefore, distinguish among:

- **State lock:** protects against concurrent operations on a single state.
- **Resource ownership:** establishes which root module is the authoritative configuration source for a live resource.
- **Pipeline coordination:** sequences execution order and preconditions across independent root modules.
- **Cloud API controls:** IAM, policies, and platform permissions restricting who can modify resources.

Preventing cross-state conflicts requires solving ownership architecture, access control, and deployment orchestration. Raising `-lock-timeout` or enabling locking alone will not solve multiple states managing the same object.

## 5. Establishing Ownership Boundaries by Infrastructure Layer

A common approach is assigning ownership by domain or infrastructure layer:

| Root module | Owned resources | Data published to other teams |
|---|---|---|
| `network` | VPCs, subnets, route tables, NAT gateways, shared security groups | VPC ID, subnet IDs, route/domain metadata |
| `identity` | Shared IAM roles, policies, workload identities | Role ARNs, policy identifiers, trust contracts |
| `data-platform` | Shared databases, caches, storage | Endpoints, ports, database names, non-secret connection metadata |
| `catalog-api` | Application-specific compute, service resources, and configuration | Application endpoints or service metadata if needed |

The owning team handles resource changes, drift remediation, backups, and lifecycle. Consuming teams receive only the values they need without redeclaring shared resources in their own states.

Boundaries should be granular enough for teams to release independently, yet a single resource should not be split across multiple owners. If one resource has attributes managed by different teams, consider placing that resource in a single owning root module and providing an interface for teams to propose changes. Some providers offer specialized sub-resources to split ownership by configuration section, though use them only when provider documentation confirms the pattern does not cause contention.

## 6. Sharing Information via Outputs and `terraform_remote_state`

An infrastructure-owning root module can publish outputs for other root modules to consume. Example `network` root module:

```hcl
output "vpc_id" {
  description = "Shared VPC ID for applications"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "Private subnets for workloads"
  value       = [for subnet in aws_subnet.private : subnet.id]
}
```

An application root module can read outputs from remote state:

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "company-terraform-state"
    key    = "network/production.tfstate"
    region = "ap-southeast-1"
  }
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = data.terraform_remote_state.network.outputs.private_subnet_ids[0]
}
```

The application root module uses the subnet ID created by the network root module. It does not redeclare the VPC or subnet and thus does not become a second owner of those resources.

`terraform_remote_state` only reads output data from another state; it does not allow the consuming root module to modify resources belonging to that state. However, reading remote state typically requires permission to access the state object itself, not just the published outputs. Because state can contain secrets and sensitive attributes, protect access permissions and publish only necessary data. For sensitive information or interfaces requiring narrower permissions, consider Parameter Store, a secret manager, service discovery, or a dedicated configuration API.

## 7. Remote State Does Not Automatically Order Deployments Between Two Root Modules

A `terraform_remote_state` reference creates a data relationship in the consumer's configuration, not a shared transaction or dependency graph across two independent applies.

For instance, `catalog-api` reads `private_subnet_ids` from the network state. Terraform can read existing outputs, yet it will not automatically trigger the network pipeline or wait for the network root module to complete a pending change. If network is replacing subnets, teams must coordinate release order and ensure consumers pick up the right outputs.

A pipeline workflow might look like:

1. Plan and apply the network root module when foundational changes occur.
2. Verify network infrastructure outputs and health.
3. Run plan on the application root module to read published values.
4. Review and apply the application once dependencies are ready.

If two root modules change independently with no data or operational dependencies, pipelines can run in parallel. Where dependencies exist, express them via stages, artifacts, approvals, or CI/CD orchestration. Never assume state locking coordinates multiple states into a deployment sequence.

## 8. Using Data Sources to Look Up Existing Resources

In some cases, a consuming root module can look up shared resources using a data source rather than reading remote state. For example, an application looks up a VPC by ID or tag:

```hcl
data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}

resource "aws_security_group" "app" {
  name   = "catalog-api"
  vpc_id = data.aws_vpc.shared.id
}
```

A data source reads resource information without owning that resource's lifecycle. This works well when a stable identifier or clear lookup criterion exists. However, avoid ambiguous tag queries if multiple resources might match or tags are uncontrolled.

Remote state outputs fit well when consumers need outputs published by the owning root module; data sources fit well when the provider offers an API to look up resources by ID or criteria. Both approaches are read-only and do not replace ownership workflows.

## 9. Do Not Redeclare Shared Resources in Consuming Root Modules

A common mistake is copying a network resource block into an application root module because the application needs a VPC ID. This creates two Terraform addresses across two states pointing to the same VPC if the object is imported or configured with matching IDs.

Example of what not to do:

```hcl
# Network root module
resource "aws_vpc" "main" {
  cidr_block = "10.40.0.0/16"
}
```

```hcl
# Application root module - do not redeclare a VPC owned by the network state
resource "aws_vpc" "shared" {
  cidr_block = "10.40.0.0/16"
}
```

Applying these two blocks independently can create two separate VPCs even though the configurations look identical. If the resource in the application root module is imported to point to the same VPC, two states end up claiming ownership of one object. Both outcomes must be avoided: duplicate infrastructure or unsafe shared ownership.

Instead, the application root module receives `vpc_id` via a variable or data source and manages only application-owned resources such as its own security groups, instances, target groups, or services.

## 10. Sharing a Module Source Does Not Mean Sharing Ownership

Two root modules can call the same child module source, yet each call creates distinct resource instances inside that root module's own state. If both root modules pass the same identifier and target the same live object, sharing a module source does not prevent conflicts.

For example, both root modules call `./modules/shared-database` with the same identifier. Each state may create its own address such as `module.database.aws_db_instance.primary`, yet those addresses are not automatically unified. Designate one single root module as the database owner; the other root module reads published endpoints or metadata.

Child modules are a configuration reuse mechanism, not a global ownership lock. Ownership is still determined by state and the team's operational conventions.

## 11. Separating Backend Keys, Workspaces, and Access Permissions

Each root module/environment needs a clear state identifier. For example, with an S3 backend:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "network/production.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

An application root module should use its own key, such as `applications/catalog-api/production.tfstate`. Never share a single key between two independent root modules. If using workspaces, verify how the backend constructs per-workspace keys and how IAM policies restrict read/write permissions.

Backend permissions can reinforce ownership:

- The network team has permission to apply the network state.
- Application teams have permission to apply application states.
- Consumers receive read permission only for needed outputs if the sharing mechanism supports it.
- Production pipelines use dedicated workload identities or roles with auditing.

Note that `terraform_remote_state` typically requires permission to read the complete state object. If policy dictates consumers may read only a few values, export data to a system with narrower access controls instead of granting full state read access.

## 12. CI/CD Orchestration and Preventing Concurrent Applies

In CI/CD, enforce concurrency control per state key/workspace to prevent two pipelines from applying to one state simultaneously. Backend locking provides an additional safety net; pipelines can reduce queueing and clearly surface who holds the state.

For multiple root modules with dependencies, pipelines should:

1. Map dependencies among root modules.
2. Run producers before consumers that need new outputs.
3. Store plan artifacts bound to the corresponding commit, workspace, and state.
4. Require reviews for changes affecting shared root modules.
5. Run apply with identities and permissions scoped to the exact state.
6. Verify outputs post-apply before opening consumer stages.

Do not use a single global mutex across all root modules if they manage independent resources; that reduces parallel deployment capability. Lock per state when state serialization is needed, and orchestrate by dependency when relationships exist across root modules.

## 13. Procedure for Transferring Ownership Between Root Modules

Occasionally an organization needs to move a resource from one root module to another. This is a sensitive operation because two states might temporarily manage the object—or neither state might manage it—during a transition window.

The workflow must be planned and reviewed:

1. Identify the current resource address, live ID, source backend, and source workspace.
2. Choose the target root module, provider configuration, and new resource address.
3. Pause apply pipelines for both source and target during the transfer.
4. Back up the source state and verify restore capability; inspect the target state before importing.
5. Use a state transfer workflow supported by your backend/version, or remove the mapping from the source state and import it into the target state under a controlled plan.
6. Verify only the target state manages the resource and the source state no longer contains that address.
7. Run plan in both root modules; ensure the source does not propose recreating/deleting the resource and the target does not propose unintended replacements.
8. Re-enable pipelines after new ownership is verified.

Do not apply the source root module after removing the resource from its state if source HCL still declares the resource; Terraform may propose recreating it. Do not apply the target root module before the resource is imported and HCL accurately describes its live state. For address changes within the same state, `moved` blocks can be used; `moved` does not replace the workflow for transferring ownership between two independent states.

## 14. Detecting and Addressing Conflict Symptoms

Signs that multiple root modules may be affecting the same resource:

| Symptom | How to investigate |
|---|---|
| Two states hold the same resource ID | Check `terraform state list` and `terraform state show` in each root module/workspace |
| One root module's plan repeatedly reverts changes made by another team | Determine which HCL is the intended source of truth and who owns the resource |
| A resource is unexpectedly duplicated across environments | Check backend keys, workspaces, and `for_each`/module configurations |
| Independent pipelines alter the same endpoint or security rule | Inspect dependencies, IAM policies, and resource ownership boundaries |
| State locks fail to prevent competing changes | Verify whether pipelines are targeting different states |
| Applying one root module proposes destroying a shared resource | Check removed resource addresses in configuration, state, and dependent consumers |

Useful state inspection commands:

```bash
terraform state list
terraform state show 'aws_vpc.main'
terraform workspace show
```

To compare live infrastructure with configuration, generate a plan inside each root module and its proper workspace. Never use `state rm`, `import`, or `force-unlock` experimentally to resolve conflicts; first determine the owner and establish a clear state-operation plan.

## 15. End-to-End Example: Network Owner and Application Consumer

The `network` root module owns the VPC and subnets:

```hcl
variable "vpc_cidr" {
  type        = string
  description = "CIDR of the shared VPC"
}

variable "private_subnets" {
  type = map(object({
    cidr_block        = string
    availability_zone = string
  }))
}

resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr

  tags = {
    Name = "shared-production"
  }
}

resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id            = aws_vpc.main.id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone
}

output "vpc_id" {
  value = aws_vpc.main.id
}

output "private_subnet_ids" {
  value = [for subnet in aws_subnet.private : subnet.id]
}
```

The `catalog-api` root module consumes the published subnet IDs:

```hcl
variable "ami_id" {
  type        = string
  description = "Application AMI ID"
}

variable "instance_type" {
  type        = string
  description = "EC2 instance type"
  default     = "t3.micro"
}

data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "company-terraform-state"
    key    = "network/production.tfstate"
    region = "ap-southeast-1"
  }
}

resource "aws_security_group" "catalog" {
  name   = "catalog-api"
  vpc_id = data.terraform_remote_state.network.outputs.vpc_id
}

resource "aws_instance" "catalog" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = data.terraform_remote_state.network.outputs.private_subnet_ids[0]
  vpc_security_group_ids = [aws_security_group.catalog.id]
}
```

In this design, the network root module owns the VPC and subnets; the catalog root module owns its dedicated security group and EC2 instance. Catalog reads outputs without redeclaring the VPC or subnets. Pipelines deploy network before catalog needs new subnets. If a network change alters a subnet ID, catalog's plan reflects the new value and the application team reviews the impact before applying.

## 16. Best Practices for Multi-Team Collaboration

To prevent multiple root modules from affecting the same resource, agree on a single owner for every resource and document the corresponding backend key/workspace. Separate states along responsibility boundaries; never share one state across independent root configurations. Publish outputs with clear contracts, pass only the data consumers need, and protect state read access.

State locking protects a single state, not a resource organization-wide. Use CI/CD to serialize operations on the same state and coordinate producers/consumers across states. When transferring ownership, pause pipelines, back up, move mappings in a controlled manner, verify source/target states, and resume applies only after both sides' plans are clean.

A sound collaboration model enables each team to deploy independently within defined boundaries while sharing infrastructure data through explicit interfaces. When ownership, state, backends, and pipeline ordering are managed consistently, teams reduce conflicts, avoid unintended overwrites, and keep dependencies across infrastructure layers clear.
