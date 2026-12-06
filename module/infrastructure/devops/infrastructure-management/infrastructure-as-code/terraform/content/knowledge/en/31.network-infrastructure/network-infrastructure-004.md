# Referencing Existing Network Resources via Data Sources

## Objectives

In many systems, Terraform does not own the entire network infrastructure. A platform team may already have created the VPC, subnets, route tables, security groups, or private DNS zones; application teams simply need to deploy workloads into that shared network. Recreating these resources in each module causes duplication, configuration divergence, and ownership conflicts.

Terraform data sources allow reading information about existing resources or data from a provider and using the results in configuration. Data sources let modules reference VPCs, subnets, security groups, or hosted zones without taking over responsibility for creating or managing their lifecycle. To use them safely, choose stable query criteria, verify result cardinality, understand when the provider reads the data, and ensure the identity running Terraform has read permissions.

This lesson belongs to module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. The module teaches practical infrastructure management with Terraform and HCL, from providers, resources, and modules to `plan`/`apply` workflows and the dependency graph; it also helps you protect state, use backends and locking, detect drift, test changes, and integrate CI/CD for controlled infrastructure deployments. In the `Network Infrastructure` chapter, this lesson focuses on referencing existing network resources via data sources so modules can integrate with shared networks while preserving clear ownership boundaries.

Upon completion, you can:

- Distinguish `data` blocks from `resource` blocks and `terraform import`.
- Query existing VPCs, subnets, security groups, route tables, and DNS zones.
- Choose between lookups by ID, filter, or tag.
- Verify queries return the expected number of resources.
- Use `for_each` to read attributes of multiple discovered subnets.
- Reference data source results in resources, modules, and outputs.
- Explain when data sources are read during plan/apply and the impact of dependencies.
- Avoid ambiguous queries, unstable name dependencies, or overly broad read permissions.
- Design modules that accept network IDs via inputs and publish clear output contracts.
- Handle not-found errors, multiple results, stale data, and provider permissions.

## What Is a Data Source?

A data source is a read-only construct provided by a provider. Terraform asks the provider to find or read data, then exposes the returned attributes in HCL expressions. Data sources are typically declared with a `data` block:

```hcl
data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}
```

In the example, `aws_vpc` is the data source type defined by the AWS provider, and `shared` is the local name in the module. Returned attributes can be referenced via `data.aws_vpc.shared`, such as `data.aws_vpc.shared.cidr_block` or `.id`.

A data source does not create a new VPC and does not take lifecycle ownership of the VPC. It instructs the provider to read an existing VPC in the account/region currently targeted by the provider. If the VPC changes outside Terraform, the data source may return updated values on the next refresh.

### How Do Data Sources Differ from Resources?

| Criterion | Data source (`data`) | Managed resource (`resource`) |
|---|---|---|
| Purpose | Read existing data | Create, update, or delete state-managed resources |
| Ownership | Takes no lifecycle ownership | Terraform state tracks resource address and lifecycle |
| Primary action | Read/query | Create, read/refresh, update, delete, or replace depending on provider |
| Config change | Changes query criteria or how results are used | May generate a plan changing real resources |
| Example | Read a VPC by ID | Create a new VPC |
| When not found | Provider typically errors or returns empty results depending on data source | Terraform may create the resource if the plan requires it |

Example resource creating a new VPC:

```hcl
resource "aws_vpc" "application" {
  cidr_block           = "10.40.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true
}
```

Example data source reading an existing VPC:

```hcl
data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}
```

Do not declare both a resource and a data source for the same target expecting Terraform to "infer" ownership automatically. If you want Terraform to manage an existing resource, follow the appropriate import workflow; if you only need a read-only reference, use a data source.

### Data Sources Do Not Replace Import

`terraform import` binds an existing resource to a resource address in state so Terraform begins managing its lifecycle. A data source only reads data and does not transfer ownership.

| Need | Appropriate approach |
|---|---|
| Application needs a VPC ID to create its own subnets | Data source or input VPC ID |
| Platform team retains ownership of the VPC | Data source/reference contract |
| Bring a legacy VPC under Terraform ownership | Resource block and import workflow |
| Only need the CIDR of an existing subnet | Subnet data source |
| Want Terraform to update an existing route table | Import the appropriate resource and manage with a resource block |

This boundary is critical in a shared network model: one team owns the network foundation, while consumer teams reference outputs/IDs rather than managing the same resource across multiple states.

## Choosing How to Query Network Resources

Providers typically offer one or more lookup methods:

- **Direct ID:** stable and unambiguous when the ID is passed from another workspace/module.
- **Filter:** search by attributes such as VPC ID, CIDR, state, or resource type.
- **Tag/label:** search by organization-managed metadata, such as `Environment=prod` or `NetworkRole=shared`.
- **Name or domain:** suitable for named services, though account, region, and private/public scope must be specified.

Prefer explicit IDs when a contract already exists between modules or workspaces. Use filters/tags when controlled discovery is needed. Avoid querying by generic names such as `default`, `main`, or non-unique substrings.

### Looking Up a VPC by ID

```hcl
variable "shared_vpc_id" {
  description = "ID of the VPC managed by the platform team."
  type        = string
}

data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}

output "shared_vpc_cidr" {
  value = data.aws_vpc.shared.cidr_block
}
```

This is the most direct and review-friendly approach. The provider must be configured for the right account and region containing the VPC. A valid VPC ID in another account or region will not be found by the current provider.

### Looking Up a VPC by Tag

When an ID is not supplied upfront, you can look up a VPC by tag and state:

```hcl
data "aws_vpc" "shared" {
  filter {
    name   = "tag:NetworkRole"
    values = ["shared"]
  }

  filter {
    name   = "state"
    values = ["available"]
  }
}
```

The example uses filters according to the AWS provider. Ensure the tag `NetworkRole=shared` is unique within the queried account/region scope. If multiple VPCs match, the data source may fail due to non-unique results. Do not rely on ad-hoc tags that multiple teams might duplicate or alter outside governance.

### Filtering by Multiple Attributes

Filters generally combine with AND logic across filter blocks; each `values` list can contain one or more entries per provider/API rules. Read the provider's data source documentation to understand exact semantics, wildcards, and supported attributes.

For example, finding subnets belonging to a specific VPC with tag `Tier` set to `private`:

```hcl
data "aws_subnets" "private" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.shared.id]
  }

  filter {
    name   = "tag:Tier"
    values = ["private"]
  }
}
```

The result `data.aws_subnets.private.ids` is a list of subnet IDs. This data source finds multiple results, fitting cases where a VPC has multiple private subnets across Availability Zones.

## Referencing Multiple Subnets from a Shared VPC

In many systems, an application module needs individual subnet attributes to attach load balancers or compute. You can combine a list data source with a per-subnet data source.

```hcl
data "aws_subnets" "private" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.shared.id]
  }

  filter {
    name   = "tag:Tier"
    values = ["private"]
  }
}

data "aws_subnet" "private" {
  for_each = toset(data.aws_subnets.private.ids)

  id = each.value
}

output "private_subnet_ids" {
  description = "Available private subnets in the shared VPC."
  value       = sort(tolist(data.aws_subnets.private.ids))
}

output "private_subnet_cidrs" {
  description = "CIDR of each private subnet."
  value = {
    for subnet_id, subnet in data.aws_subnet.private :
    subnet_id => subnet.cidr_block
  }
}
```

`aws_subnets` returns a collection of IDs. `toset` deduplicates and provides stable keys for `for_each`; each `data.aws_subnet.private` instance reads the CIDR, Availability Zone, and other attributes. The first output sorts IDs for deterministic display; the second returns a map from subnet ID to CIDR.

Do not use list indexes as `for_each` keys if API return order can change. Use IDs or stable identifiers so Terraform does not treat the same subnet as a different instance when list order changes.

### Checking Subnet Count

An application may require at least two private subnets in different Availability Zones. You can verify this condition with a `check` block or appropriate precondition. Example `check` for warning:

```hcl
check "private_subnet_count" {
  assert {
    condition     = length(data.aws_subnets.private.ids) >= 2
    error_message = "Shared VPC needs at least two private subnets."
  }
}
```

A `check` block emits a warning when an assertion fails and is not a hard gate. If subnet count is a mandatory requirement before creating workloads, place a precondition on the downstream resource or data source, or use a validation/policy gate with explicit blocking behavior.

Beyond count, verify that subnets belong to the right VPC, right Tier, right Availability Zones, and do not overlap CIDRs per architectural requirements. Do not assume two subnets with different IDs are in two different AZs.

## Reading Existing Security Groups

Applications often need to reference security groups managed by the network/security team rather than creating new rules. You can query a security group by VPC and tag:

```hcl
data "aws_security_group" "application" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.shared.id]
  }

  filter {
    name   = "tag:Purpose"
    values = ["application-ingress"]
  }
}

resource "aws_instance" "api" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = var.private_subnet_id
  vpc_security_group_ids = [data.aws_security_group.application.id]
}
```

The data source only retrieves the security group ID. Terraform does not manage or automatically modify ingress/egress rules of that security group. If rules need changing, coordinate with the owner or use an appropriate ownership/import workflow; do not create another security group resource just to "override" a resource managed by another team.

Filters must be narrow enough to identify exactly one security group. If tags are not unique, add further conditions or switch to passing the ID via module input. Avoid picking the first element of an indeterminate result set.

## Referencing Route Tables and DNS Zones

### Route Tables

When a module needs to read an existing route table, use a data source by ID or provider-supported criteria:

```hcl
variable "private_route_table_id" {
  description = "Route table managed by the network team."
  type        = string
}

data "aws_route_table" "private" {
  route_table_id = var.private_route_table_id
}

output "private_route_table_routes" {
  value = data.aws_route_table.private.routes
}
```

This example reads route attributes for display or conditional logic. If routes need modification, identify the resource owner and route management mechanism; a data source does not grant write authority or ownership to a consumer module.

### Route 53 Hosted Zones

For DNS, data sources can find hosted zones by name and private/public scope:

```hcl
data "aws_route53_zone" "internal" {
  name         = "internal.example.com."
  private_zone = true
}

output "internal_zone_id" {
  value = data.aws_route53_zone.internal.zone_id
}
```

The domain name ends with a trailing dot in FQDN form. For a private hosted zone, verify the zone is associated with the intended VPC using inventory or appropriate API/provider data. If multiple zones share the same name in an account, narrow the query by zone ID or tags if supported by the data source/provider version.

Reading a zone with a data source does not mean the module has permission to create records. Record resources require separate API permissions and must respect the DNS team's ownership.

## Using Data Sources in Resources and Modules

Data source results are ordinary HCL expressions. You can pass IDs into resources:

```hcl
resource "aws_lb" "application" {
  name               = "orders-api"
  internal           = true
  load_balancer_type = "application"
  subnets            = data.aws_subnets.private.ids
  security_groups    = [data.aws_security_group.application.id]
}
```

Or pass them into modules:

```hcl
module "application" {
  source = "./modules/application"

  vpc_id             = data.aws_vpc.shared.id
  private_subnet_ids = data.aws_subnets.private.ids
  security_group_id  = data.aws_security_group.application.id
}
```

The consumer module only needs an input contract: VPC ID, subnet IDs, and security group ID. The module does not need to know whether the platform team looked up those resources by ID, tag, or service catalog. This makes modules more reusable and easier to test.

### Choosing Where to Perform Discovery

There are two common design patterns:

| Pattern | Approach | Suitable when |
|---|---|---|
| Discovery in root module | Root uses data sources, then passes IDs/lists to child modules | You want child modules simple, testable, and free of direct account queries |
| Discovery inside module | Child module accepts criteria and reads data sources itself | Module is explicitly designed to integrate with a specific provider/account |

Prefer performing discovery in the root module or composition layer and passing IDs into shared modules. If a child module discovers resources by tag itself, clearly document the tag contract, provider aliases, and read permission requirements in the module documentation.

## When Data Sources Are Read

Terraform generally reads a data source during the plan phase if all query arguments are known. When results depend on values available only after apply or on incomplete dependencies, Terraform may defer reading until apply. In that case, data source attributes appear as unknown during the plan.

Example reading subnets from an existing VPC ID:

```hcl
data "aws_subnets" "private" {
  filter {
    name   = "vpc-id"
    values = [var.shared_vpc_id]
  }
}
```

If `var.shared_vpc_id` is provided before plan, the provider can usually query during plan. If the data source depends on the ID of a VPC resource created in the same graph, Terraform may have to wait until that resource is created before reading.

### Implicit Dependencies and depends_on

Direct references to resource attributes automatically create dependencies. For example, `data.aws_subnets.private` using `aws_vpc.shared.id` is ordered after the VPC ID becomes available.

Only use `depends_on` when a real dependency exists that cannot be expressed via a reference. For instance, a data source must be read after another resource finishes configuring even though none of its output attributes are referenced:

```hcl
data "aws_subnets" "private" {
  depends_on = [aws_vpc_endpoint.network]

  filter {
    name   = "vpc-id"
    values = [var.shared_vpc_id]
  }
}
```

This example only illustrates a hidden dependency; do not add `depends_on` out of habit. Explicit dependencies can defer data source reads until apply, leaving attributes unknown during plan and restricting the ability to use results as `for_each` or `count` keys on other resources.

If `for_each` needs a subnet list to determine resource instances, the keys must be known before apply. Avoid making ID lists depend on unknown computed values when stable IDs can be passed from a platform contract.

## Cardinality: Zero, One, or Many Results

A common mistake is filters that are too broad or too narrow. Before using results, define the expected count:

| Query type | Expected result | Handling |
|---|---|---|
| VPC by ID | Exactly one | Use specific ID and check provider/account/region |
| VPC by tag | Exactly one | Tag must be unique in scope or add filters |
| Subnets by VPC + Tier | One or more | Handle list; verify count and AZs |
| Security group by Purpose | Exactly one or a defined set | Do not pick arbitrarily if multiple match |
| Hosted zone by name | Exactly one in scope | Specify private/public and VPC association |

Singular data sources usually error if they cannot uniquely identify one object. Plural data sources may return an empty list; the module must decide whether an empty list is valid.

### Using one() When Expecting Zero or One Element

The `one` function takes a collection of zero or one elements: it returns `null` if empty, returns the element if there is one, and errors if there are more than one. Example:

```hcl
locals {
  optional_private_subnet_id = one(data.aws_subnets.private.ids)
}
```

If a subnet is mandatory, do not allow `null` to flow into downstream resources. Add a check or precondition to emit a meaningful error. If multiple subnets are required, keep the collection and validate minimum count rather than using `one`.

Do not use `try` to silently convert all provider errors into an empty list. `try` is suitable for handling expressions that might legitimately be absent, whereas swallowing access errors, wrong regions, or missing permissions can cause a module to deploy with unintended configurations.

## Read Permissions and Provider Configuration

Data sources invoke provider APIs using the provider's configured identity. The Terraform run job needs minimum read permissions to look up relevant network resources, such as describing VPCs, subnets, security groups, route tables, or hosted zones.

Notes:

- The provider must point to the right account/project and region.
- Provider aliases must be passed properly into child modules.
- The planning identity needs read permissions for queried resources.
- Do not grant write permissions just because a module needs to read VPCs/subnets.
- Do not share a credential with read access to the entire network if a job only needs one VPC.
- When using cross-account roles, trust policies and external ID/session policies must be scoped to the workload.

Example child module declaring a provider configuration alias:

```hcl
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
      configuration_aliases = [aws.network]
    }
  }
}

data "aws_vpc" "shared" {
  provider = aws.network
  id       = var.shared_vpc_id
}
```

Root module passing the alias:

```hcl
module "network_lookup" {
  source = "./modules/network-lookup"

  providers = {
    aws.network = aws.network
  }

  shared_vpc_id = var.shared_vpc_id
}
```

Verify provider aliases and account identity before running a plan. A syntactically valid data source querying the wrong account/region can still reference the wrong network.

## Data Sources and Terraform State

Data sources are read-only toward infrastructure, but the data read may be stored in Terraform state so Terraform knows which attributes were used. State can contain VPC IDs, CIDRs, subnet IDs, security group rules, DNS metadata, or sensitive attributes returned by the provider.

Therefore:

- Protect the state backend with encryption, IAM/RBAC, locking, and auditing.
- Do not expose secrets or unnecessary data in outputs.
- Restrict raw state read permissions because state may contain more than published outputs.
- Do not treat data sources as a way to avoid storing data in state.
- Evaluate provider data sources before using them to read secrets or sensitive metadata.

Data sources are re-read according to Terraform's refresh behavior. New results can change when network resources are modified outside Terraform. That can alter downstream plans even if module configuration did not change.

## Stability and Avoiding Ambiguous Discovery

Tag-based discovery is convenient but depends on metadata quality. A VPC may have its tags changed, a subnet may be added to the same Tier, or a security group may be duplicated. In such cases, a data source can return different results from the previous plan.

To reduce risk:

- Use a tag contract with owners and uniqueness rules.
- Combine tags with VPC ID/account/region.
- Do not rely on mutable display names when stable IDs exist.
- Check result counts and key attributes.
- Document explicitly whether the module expects private/public subnets, AZ counts, and CIDR ranges.
- Avoid `most_recent` or picking the first element if ordering is not a clear contract.
- If discovery needs a stable snapshot, consider passing IDs from a service catalog or versioned outputs.

### Impact of Changes Outside Terraform

Suppose the platform team adds a new subnet and tags it `Tier=private`. `data.aws_subnets.private` may return an extra ID on the next refresh. If a module passes that list to a load balancer or autoscaling group, the plan may add the new subnet even though source code did not change.

This is not necessarily a bug: the module may be designed to adopt every private subnet automatically. However, if only an approved set of subnets is permitted, pass explicit IDs or validate the list against a contract. Decide whether discovery behavior should be dynamic or pinned.

| Strategy | Advantages | Risks/costs |
|---|---|---|
| Dynamic discovery by tag | Automatically picks up new resources by convention | Results can change when tags/inventory change |
| Explicit IDs | Clear, easy to review, low ambiguity | Requires updating inputs when resources change |
| Service catalog/output contract | Clear owner and integration interface | Requires versioning and publish/consume process |

## Common Errors and Troubleshooting

| Symptom | Common cause | Resolution |
|---|---|---|
| VPC data source not found | Wrong ID, account, region, or identity lacks read permission | Check provider alias, account/region, and API permissions |
| VPC filter returns multiple results | Tag is not unique or filter is too broad | Add criteria, standardize tags, or pass explicit ID |
| Subnet list is empty | VPC has no subnets, wrong tag, or mismatched filter | Check VPC ID, tag contract, and resource status |
| New subnet appears automatically in plan | Dynamic filter discovered a new resource | Confirm whether intended or switch to explicit IDs |
| `for_each` reports unknown keys | Data source deferred to apply or IDs depend on computed values | Ensure keys are known before plan; drop extra dependencies or pass stable IDs |
| Security group from wrong VPC | Filter uses only name/tag without VPC constraint | Add `vpc-id` filter or use explicit ID |
| Route table lacks expected attribute | Data source type/provider version does not expose that field | Check provider documentation/schema and pick the right resource/data source |
| Hosted zone matched wrong public/private zone | Missing `private_zone` or VPC association in query | Add scope and verify returned zone ID |
| Data source read during apply instead of plan | Unknown inputs or hidden dependencies | Inspect plan graph; reduce unnecessary dependencies or accept deferred read |
| Plan changes despite unchanged HCL | External network resource changed or filter returned different results | Refresh, review remote changes, and confirm discovery contract |
| Provider AccessDenied | Role only has write permissions or lacks describe/read permissions | Grant minimum read permissions for needed APIs; do not grant admin |
| Data source error hidden by `try` | Fallback expression swallowed query failure | Remove overly broad fallback, surface original error, and investigate root cause |

## Network Data Source Review Checklist

- [ ] Identify which team owns the resource and whether the module only needs to read or manage its lifecycle.
- [ ] Choose a data source instead of a resource when only a read-only reference is needed.
- [ ] Use explicit IDs or sufficiently narrow filters/tags.
- [ ] Scope queries to the appropriate account/project, region, and VPC.
- [ ] Define expected cardinality: exactly one, at least one, or many results.
- [ ] Verify subnet count, Availability Zones, CIDRs, and Tiers as needed.
- [ ] Use IDs as `for_each` keys rather than relying on unstable API ordering.
- [ ] Reference data sources directly so Terraform builds dependencies automatically.
- [ ] Use `depends_on` only when a hidden dependency genuinely exists.
- [ ] Ensure all `for_each` keys needed for planning are known before apply.
- [ ] Provider aliases target the right account/region and are passed properly to modules.
- [ ] Identity has only read permissions for required resources.
- [ ] State backend is protected because data source results may be stored in state.
- [ ] Decide between dynamic discovery by tag and pinned explicit IDs.
- [ ] Do not use `try` to mask `AccessDenied` or query ambiguity.
- [ ] Module outputs publish only IDs/metadata needed by consumers.

## Self-Check Exercises

1. How does a data source differ from a managed resource and `terraform import` in terms of ownership?
2. When should you look up a VPC by ID, and when by filter/tag?
3. Why can a singular data source fail when a filter matches multiple results?
4. How do you read CIDRs and Availability Zones of multiple private subnets?
5. Why does `for_each` require keys to be known before apply?
6. When does Terraform read a data source during plan, and when does it defer until apply?
7. Why should you not add `depends_on` to every data source?
8. What information can a data source cause state to store even though it creates no resources?
9. How can dynamic tag discovery change a plan when the platform team adds a subnet?
10. In what cases should IDs be passed from the root module versus having a child module perform discovery itself?

You have completed this lesson when you can integrate a workload into a shared VPC using data sources, choose accurate lookup criteria for subnets/security groups, verify cardinality and read permissions, and explain the impact of discovery results on plans, state, and module dependencies.

In Terraform, data sources bridge new configurations and existing network resources without claiming ownership of those resources. Use IDs or clearly scoped filters/tags, verify result counts and attributes, keep provider identities at least-privilege read access, and design stable module contracts. Remember that read data may still be stored in state and external changes can alter discovery results and plans on subsequent refreshes.

## References

- [Terraform: Data sources](https://developer.hashicorp.com/terraform/language/data-sources)
- [Terraform AWS provider: aws_vpc data source](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/vpc)
- [Terraform AWS provider: aws_subnets data source](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/subnets)
- [Terraform AWS provider: aws_security_group data source](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/data-sources/security_group)
