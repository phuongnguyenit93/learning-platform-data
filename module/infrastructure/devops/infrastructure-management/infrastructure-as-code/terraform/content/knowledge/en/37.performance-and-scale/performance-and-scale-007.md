# Designing data contracts between states to reduce tight coupling

When a Terraform system is split across multiple states, each state manages a slice of infrastructure and deploys independently. This reduces locking scope, shortens plan/apply cycles, and clarifies team ownership. Yet the parts still need to exchange information: applications need network, subnet, or endpoint IDs created by the foundation layer; observability may need service names or addresses published by application teams.

If states depend directly on each other's internal structure, a minor module refactor or resource rename can force multiple teams to update at once. Data contracts solve this by exposing a small, stable, business-meaningful set of outputs. The owning state decides internal implementation; consuming states rely strictly on the published interface.

## 1. Why do states need contracts?

In Terraform, state stores bindings between resource addresses and live objects alongside provider-read attributes. When infrastructure moves to separate states, other states can no longer reference its resource addresses directly as if everything lived in one configuration. They need an exchange mechanism—typically outputs read via `terraform_remote_state` or an external configuration store.

For example, the platform team manages VPCs, subnets, and route tables in a `network` state. Application teams manage instances, load balancers, and autoscaling in an `application` state. Applications need `vpc_id` and private subnet IDs to provision resources. If the application state depended on internal addresses like `module.shared.aws_subnet.private[0].id`, refactoring the network module would break consumers even though the network interface stayed unchanged.

Data contracts establish clear boundaries:

- The producer state owns the resources, lifecycle, configuration, and mutation rights.
- Consumer states read published values and pass them as inputs to their own infrastructure.
- Output names, data types, and semantics form an interface maintained intentionally.
- Producer internal changes do not affect consumers as long as the contract holds.

A good contract exposes only what consumers actually need. It is neither a dump of the entire state nor a list of every attribute a provider returns.

## 2. Defining state boundaries before defining outputs

State boundaries should follow ownership and operational lifecycles. Resources belong in the same state when they are changed, deployed, and recovered as a single unit. Consider splitting state when owning teams differ, change cadences diverge, permission scopes separate, or deployment pipelines need independence.

For example, a system might split into:

| State | Responsibility | Data to publish |
| --- | --- | --- |
| `network` | VPC, subnets, routes, gateways, shared network rules | VPC ID, subnet IDs by role, network CIDR, shared security groups |
| `platform` | Clusters, platform identities, registries, shared services | Cluster endpoint, cluster name, registry URL, role ARNs |
| `application` | Workloads, services, load balancers, app-specific config | Service endpoints, resource names, required integration metadata |
| `observability` | Logs, metrics, alerts, dashboards | Workspace ID, telemetry ingestion endpoint, or policy IDs |

Never split state merely because a module directory grew large or holds many resources. Splitting introduces data interfaces, pipeline orchestration, state read permissions, and cross-team failure handling. If two resource groups always change together without distinct ownership boundaries, keeping them in one state may be simpler.

When splitting, ensure every resource has exactly one owning state. Consumers may reference resource IDs, but must never declare a resource block managing the same underlying object in their own state.

## 3. Designing outputs as public interfaces

Root module outputs are the natural publication point for cross-state consumers. Outputs should carry stable names reflecting the value's role rather than internal resource names. For example, `private_subnet_ids` communicates intent better than `aws_subnet_private_ids` if internal modules change.

Example `network` producer publishing a structured object:

```hcl
output "network_contract" {
  description = "Shared network info for consumer states"

  value = {
    contract_version   = 1
    network_id         = aws_vpc.main.id
    network_cidr       = aws_vpc.main.cidr_block
    private_subnet_ids = sort([for subnet in aws_subnet.private : subnet.id])
    public_subnet_ids  = sort([for subnet in aws_subnet.public : subnet.id])
  }
}
```

Grouping related fields into one object forms a cohesive interface. The producer can rename resources or reorganize child modules while preserving `network_contract.network_id` and published fields. Lists are sorted so consumers see consistent ordering across plans; where order matters, define sorting explicitly or use a keyed map instead of relying on positional indices.

Outputs can only be read from the root module. If a value originates in a child module, the root module must expose an intermediate output:

```hcl
module "network" {
  source = "./modules/network"
}

output "network_contract" {
  description = "Network interface published for other states"
  value       = module.network.network_contract
}
```

Contracts should exhibit these properties:

- **Stable names:** consumers rely intentionally on output and field names.
- **Explicit types:** strings for IDs, lists for ID sets, objects for grouped attributes, maps for role-based lookups.
- **Clear semantics:** `private_subnet_ids` always means workload-ready private subnets, never shifting meaning per environment.
- **Minimal surface:** expose only values consumers need for integration.
- **Versioned:** incompatible changes can introduce a new interface version during migration windows.

Avoid exporting whole resource objects or unneeded provider attributes. Doing so couples consumers to implementation details and risks breaking contracts on provider schema updates or module refactors.

## 4. Reading contracts from producer states

`terraform_remote_state` is a built-in data source enabling consumer configurations to read root outputs from another state. Example `application` consumer reading an S3-backed `network` state:

```hcl
variable "network_state_bucket" {
  type        = string
  description = "Bucket storing network Terraform state"
}

variable "network_state_key" {
  type        = string
  description = "State key for the network environment"
}

variable "aws_region" {
  type = string
}

data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = var.network_state_bucket
    key    = var.network_state_key
    region = var.aws_region
  }
}

locals {
  network = data.terraform_remote_state.network.outputs.network_contract
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = local.network.private_subnet_ids[0]
}
```

The data source requires the backend type, bucket, key, and region. Access should come through the runner's identity or standard backend auth; never hardcode access keys or secrets in HCL. Bucket/key values are usually supplied via environment variables so consumers point to the matching producer state.

While `terraform_remote_state` exposes only root outputs in HCL expressions, backend read permission for a state object generally grants access to the entire state snapshot. State can hold sensitive resource attributes even when not exported as outputs. Treat remote state read access as state-level sensitive data access, not merely read access to a handful of outputs.

If a producer state holds data consumers must not read, publish the contract through a narrower-scoped store such as Parameter Store, DNS, a service registry, or a governed config repository. The producer writes allowed fields there; consumers receive read access solely to those fields. This avoids granting broad state read privileges.

## 5. Compatibility rules and contract versioning

Contracts are shared interfaces, so treat edits like API changes. Adding a new optional field is usually low-risk if existing consumers ignore unknown fields. Removing or renaming fields, changing types, altering units, or changing semantics are breaking changes for consumers.

| Change | Typical compatibility | Handling |
| --- | --- | --- |
| Adding a new optional field | Compatible if old consumers ignore extra fields | Publish addition and document meaning |
| Adding a required field for new consumers | May remain compatible with old consumers; check consumer logic | Roll out consumer updates in stages |
| Renaming or removing a field | Breaking | Introduce a new output version; keep old field during transition |
| Changing string to list or object | Breaking | Add a new field with the new type |
| Changing meaning or scope of an ID | Breaking despite identical data type | Bump contract version and document differences |
| Changing list ordering | Can break consumers indexing by position | Sort deterministically or switch to a keyed map |

A straightforward pattern is embedding `contract_version` in the output object. For breaking changes, the producer exposes a new output or versioned object:

```hcl
output "network_contract_v1" {
  value = {
    contract_version   = 1
    network_id         = aws_vpc.main.id
    private_subnet_ids = sort([for subnet in aws_subnet.private : subnet.id])
  }
}

output "network_contract_v2" {
  value = {
    contract_version = 2
    network_id       = aws_vpc.main.id
    subnets_by_zone = {
      for subnet in aws_subnet.private : subnet.availability_zone => subnet.id...
    }
  }
}
```

Here, v2 delivers subnets as a map keyed by availability zone instead of a flat list. Updated consumers can pick subnets by zone without relying on list indices. The producer keeps v1 live during migration so legacy consumers keep working. Once all consumers migrate to v2 and v1 has zero dependents, the owning team schedules v1 removal.

Do not bump the version just because an internal resource was renamed if the public output remains identical. Versions track contract changes, not every internal implementation edit. Likewise, never reuse the same version number for two differing structures or semantics.

## 6. Avoiding internal coupling and circular dependencies

A good contract advertises a capability or role, hiding how the producer builds it. A consumer needing private subnets uses `private_subnet_ids`; it does not need to know whether the producer uses `aws_subnet.private`, a `network-core` module, or a third-party module.

Avoid these coupling patterns:

- Consumers relying on producer internal resource addresses or child module names.
- Consumers parsing raw state directly for unpublished fields as an ad-hoc interface.
- Producers reading consumer outputs to complete their own configuration, creating a bidirectional dependency loop.
- Consumers relying on unstable list indices.
- One state publishing values derived from resources owned by a different state.

Terraform's dependency graph only models relationships inside a single configuration run. `terraform_remote_state` reads a point-in-time snapshot of the producer state; it does not span a unified dependency graph across two states. Terraform will not automatically apply `network` before `application`, nor re-run consumers when producer outputs change.

Therefore, CI/CD or orchestration systems must enforce order: deploy producer, verify apply completion, then plan/apply consumers. Even when consumers run independently, pipelines must ensure the producer has published the needed contract. You cannot use `depends_on` in a consumer to force another state to apply first.

Unidirectional ownership prevents cycles. For example, network publishes subnet IDs; application consumes subnet IDs and publishes app endpoints; observability consumes endpoints to configure monitoring. If networking needs application details to build routes or policies, consider feeding shared parameters from a pipeline/config layer rather than letting two states read each other.

## 7. Managing changes and data read timing

Producer outputs update only when the producer state is written after a successful apply. Consumers read whatever snapshot exists when the data source evaluates. If a producer config changed but has not been applied, consumers still read old values. If a producer is mid-apply, consumers may read the pre-update snapshot.

When a producer edit alters a contract:

1. Identify which outputs changed and whether the change is backward-compatible.
2. Deploy the producer and confirm apply succeeded and state wrote the new snapshot.
3. Inspect published outputs or verify data in the publishing store.
4. Run consumer plans to preview changes triggered by updated values.
5. Assess impact on running resources before applying consumers.

If a consumer runs `plan` before the producer applies, its plan captures stale remote state values. With saved plans, remote state values read at plan time are embedded in the plan file; do not assume applying an old plan re-reads an updated contract. Once a producer changes, generate a fresh consumer plan to evaluate current state.

Avoid applying consumers concurrently with breaking producer changes. A transition period maintaining both v1 and v2 in the producer allows step-by-step consumer migration, retiring v1 only after confirming zero remaining users. Teams deploy on independent schedules while keeping interfaces intact.

## 8. Security and access control for published data

Outputs are stored in state. Setting `sensitive = true` masks values in certain CLI/UI displays, but does not encrypt them in state or turn outputs into a secure secret channel. Never publish passwords, private keys, tokens, database credentials, or secrets simply because consumers need them.

```hcl
output "database_endpoint" {
  description = "Database connection endpoint"
  value       = aws_db_instance.main.address
}
```

Endpoints are routing metadata, not credentials. Consumers should retrieve secrets through a dedicated secrets manager using least-privilege runtime identities. For example, a producer can publish a secret's ARN or reference name, while the workload fetches the secret value directly at runtime. This keeps secrets out of multiple states and outputs.

Evaluate producer state read permissions carefully. Using `terraform_remote_state` often requires read access to the entire state object. Scope permissions by bucket/key or workspace where supported, enable encryption and access auditing, and avoid granting broad state read access to every consumer when state contains unshared sensitive data.

When using Parameter Store or a service registry as the publication channel, write only approved shareable fields, protect producer write vs. consumer read permissions, and namespace/version keys to prevent cross-environment overwrites. External channels still need contract conventions and compatible rollout processes.

## 9. Complete producer and consumer example

The producer manages networking and publishes a contract from its root module:

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id            = aws_vpc.main.id
  cidr_block        = each.value.cidr
  availability_zone = each.key
}

output "network_contract" {
  description = "Contract v1 for workloads using private networking"

  value = {
    contract_version   = 1
    network_id         = aws_vpc.main.id
    private_subnet_ids = { for zone, subnet in aws_subnet.private : zone => subnet.id }
  }
}
```

The consumer reads the contract and validates the version before using it:

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = var.network_state_bucket
    key    = var.network_state_key
    region = var.aws_region
  }
}

locals {
  network_contract = data.terraform_remote_state.network.outputs.network_contract
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = local.network_contract.private_subnet_ids[var.availability_zone]

  lifecycle {
    precondition {
      condition     = local.network_contract.contract_version == 1
      error_message = "Network contract version is not supported by this consumer."
    }
  }
}
```

The precondition halts plan/apply if the contract version is unsupported. Consumers should also handle missing zones in the map, validate input keys, and verify the selected subnet fits the workload. A version check complements—never replaces—content and permission checks.

This example shows a compact interface: the consumer receives the network ID and zone-keyed subnets without knowing producer resource names or module layout. Real deployments must add backend configs, variables, IAM permissions, and remaining required resource attributes.

## 10. Data contract review checklist

Before publishing an output to other states, check:

1. Are ownership boundaries clear, with one owning state per resource?
2. Which fields do consumers truly need? Can unused attributes be dropped?
3. Do output and field names convey stable intent rather than internal resource names?
4. Are types, units, list ordering, map keys, and empty values clearly defined?
5. Which edits are backward-compatible and which require a new version?
6. Can consumers read producer state without overly broad privileges?
7. Does the contract exclude secrets and unnecessary sensitive data?
8. Does the pipeline ensure the producer finishes applying before consumers generate new plans?
9. Is there a deprecation workflow to verify all consumers migrate off old outputs?
10. If producer or consumer fails mid-run, which team owns recovery and reconciliation?

## 11. Scenario exercise

An organization maintains three states: `network`, `application`, and `monitoring`. Currently, `application` reads numerous raw fields from `network` remote state, including IDs of individual subnets, route tables, and internal security groups. The network team plans to refactor its modules and organize subnets by availability zone. Meanwhile, `monitoring` needs application endpoints but lacks a stable output.

Propose a redesigned data contract and explain:

1. Which fields `network` should publish to `application`, and which should stay internal?
2. Should subnet IDs use a list or a map if consumers select subnets by availability zone?
3. How can legacy consumers stay functional while transitioning to the new contract version?
4. Why can `depends_on` not guarantee the `network` state applies before the `application` state?
5. If `monitoring` only needs public endpoints, should it read remote state or a narrower publication channel? Consider access permissions and state contents.
6. When is it safe to remove legacy outputs without breaking other teams' pipelines?

A well-designed contract allows producers to evolve internal implementations independently, lets consumers rely on a small versioned interface, and relies on pipelines to sequence cross-state deployments. Contracts should be stable enough to cut tight coupling while clear enough that every team understands the exact values consumed.
