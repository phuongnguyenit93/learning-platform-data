# Distinguishing Creating New Resources from Referencing External Resources

When writing Terraform, you need to clearly determine which objects the configuration will manage throughout their lifecycle and which objects only need to be read for information. A resource block describes an infrastructure object that Terraform manages: creating it if absent from state, updating it when configuration changes, and potentially deleting it when requested by the configuration. A data source block queries the provider for information about an existing object or dataset; Terraform uses that result as input for other configurations.

Choosing incorrectly between a resource and a data source can lead to duplicate management of an object, creating resources by mistake, or coupling a configuration to unstable data. This lesson guides you through identifying ownership, writing configurations for both cases, wiring dependencies, and bringing an existing resource under Terraform management when truly needed.

## 1. Learning objectives

After this lesson, learners will be able to:

- Distinguish resources and data sources by lifecycle management responsibility.
- Recognize when to create a new object versus when to only read existing information.
- Write resource blocks and data source blocks in HCL.
- Reference `resource` and `data` addresses properly in expressions.
- Understand how Terraform reads data sources during plan/apply and builds the dependency graph.
- Recognize the risks when multiple states manage the same object.
- Distinguish reading external resources via data sources from importing resources into state.
- Inspect plans to avoid unintended resource creation, replacement, or deletion.

## 2. Resources and data sources solve two different needs

### 2.1. Resource: managing object lifecycle

A resource block declares an object that Terraform is responsible for managing via a provider. For example, a VPC, subnet, virtual machine, bucket, or DNS record can be described by its corresponding resource.

```hcl
resource "aws_vpc" "application" {
  cidr_block           = "10.40.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name        = "application-vpc"
    Environment = "dev"
    ManagedBy   = "Terraform"
  }
}
```

In this example, `aws_vpc` is the resource type provided by the AWS provider, and `application` is the identifier name in the current configuration. Terraform uses the resource address `aws_vpc.application` to track the object in state.

When running plan/apply, Terraform compares configuration, state, and information read from the provider to determine whether to create, update, replace, or delete the object. A resource block expresses the intent to manage that object's lifecycle.

### 2.2. Data source: reading existing information

A data source block instructs the provider to query an object or information that the configuration needs to use. A data source does not tell Terraform to create, update, or delete the queried object.

```hcl
variable "shared_vpc_id" {
  type        = string
  description = "ID of the VPC previously created by the shared platform"
}

data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}
```

Here, Terraform reads the VPC with the provided ID. The configuration can use attributes such as `data.aws_vpc.shared.cidr_block`, `data.aws_vpc.shared.id`, or `data.aws_vpc.shared.tags` without owning the VPC's lifecycle.

### 2.3. Quick comparison

| Criterion | Resource | Data source |
|---|---|---|
| Purpose | Manage object lifecycle | Read information from provider |
| HCL block | `resource` | `data` |
| Reference address | `aws_vpc.application` | `data.aws_vpc.shared` |
| Object creation | Can create when not yet present in state | Does not create queried object |
| Updating/deleting object | Can perform according to configuration and lifecycle | Does not manage updates/deletion of source object |
| Role in state | Stores binding and resource management metadata | Stores query results for Terraform to use in configuration |
| Common use cases | Resources owned by this stack | Shared VPCs, existing AMIs, availability zones, account identity |

The key distinction is management responsibility. A resource is not simply a "new object"; it is an object entrusted to Terraform's management. A data source is not simply an "old object"; it is a way to read data whose lifecycle the configuration does not manage.

## 3. Creating new resources and using results directly

When a stack is responsible for creating an object, declare a resource and reference its attributes directly in dependent resources.

```hcl
resource "aws_vpc" "application" {
  cidr_block = "10.40.0.0/16"

  tags = {
    Name = "application-vpc"
  }
}

resource "aws_subnet" "application" {
  vpc_id            = aws_vpc.application.id
  cidr_block        = "10.40.1.0/24"
  availability_zone = "ap-southeast-1a"

  tags = {
    Name = "application-subnet"
  }
}
```

The expression `aws_vpc.application.id` both provides the VPC ID to the subnet and creates an implicit dependency. Terraform understands that the VPC must exist before creating the subnet. There is no need to re-query the VPC with a data source right after creating it in the same configuration.

When resources are referenced directly, Terraform can build an accurate dependency graph and pass values unknown at plan time to the apply step. This is the clearest pattern when both objects belong to the same managed configuration.

### 3.1. Why shouldn't you re-query a resource you just created?

Configurations sometimes create a VPC with a resource and then look up that same VPC via a data source by tag or ID. This rarely brings any benefit: Terraform already has the resource address and needed attributes. Adding an extra query introduces another dependency path and a point that can fail to match if filter criteria change.

Prefer direct references:

```hcl
# Preferred when the VPC is created in the same configuration
resource "aws_subnet" "private" {
  vpc_id     = aws_vpc.application.id
  cidr_block = "10.40.2.0/24"
}
```

Use a data source when the object belongs to another stack, team, or system and the current configuration only needs to read its information.

## 4. Referencing external resources with data sources

### 4.1. Finding an object by ID

When the object's unique identifier is already known, use the ID attribute if supported by the data source:

```hcl
variable "shared_vpc_id" {
  type = string
}

data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}

resource "aws_subnet" "application" {
  vpc_id            = data.aws_vpc.shared.id
  cidr_block        = "10.80.10.0/24"
  availability_zone = "ap-southeast-1a"
}
```

The subnet resource is managed by the current configuration; the VPC is a shared resource read via a data source. The expression `data.aws_vpc.shared.id` clearly indicates the data source and avoids confusion with a resource created by the module.

### 4.2. Finding an object by conditions

Some data sources allow filtering by tag, name, status, or attribute. For example, reading a subnet tagged for workload use:

```hcl
data "aws_subnet" "application" {
  filter {
    name   = "tag:Role"
    values = ["application"]
  }

  filter {
    name   = "tag:Environment"
    values = ["shared"]
  }
}
```

Filter criteria must be specific enough to return exactly one object if the data source expects a single result. If multiple matching objects exist or none exist, the provider may report an error. Do not rely on a generic tag like `Name` if that tag is not unique within the query scope.

For data sources that return a collection, check element counts and keys before using them. If a specific object is needed, use a stable ID or filter on attributes that truly identify it uniquely.

### 4.3. Reading platform info that isn't a specific resource

Data sources can also read provider-supplied data such as account identity, current region, availability zones, or matching AMIs:

```hcl
data "aws_caller_identity" "current" {}

data "aws_region" "current" {}

data "aws_availability_zones" "available" {
  state = "available"
}

locals {
  account_id = data.aws_caller_identity.current.account_id
  region     = data.aws_region.current.name
  zones      = data.aws_availability_zones.available.names
}
```

These data sources let the configuration inspect the execution environment without hard-coding values that vary across accounts or regions.

## 5. Reference addresses and using attributes

Resources and data sources live in different namespaces. Use the right address when referencing them:

| Block type | Syntax | Example |
|---|---|---|
| Resource | `<TYPE>.<NAME>.<ATTRIBUTE>` | `aws_vpc.application.id` |
| Data source | `data.<TYPE>.<NAME>.<ATTRIBUTE>` | `data.aws_vpc.shared.id` |
| Child module output | `module.<LABEL>.<OUTPUT>` | `module.network.vpc_id` |

Example connecting a shared VPC with a new resource:

```hcl
data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}

resource "aws_security_group" "application" {
  name        = "application-sg"
  description = "Security group for application workload"
  vpc_id      = data.aws_vpc.shared.id
}
```

`aws_security_group.application` is managed in this configuration's state. `data.aws_vpc.shared` only supplies information about the existing VPC. Naming conventions like `shared`, `existing`, or `current` help readers identify the data origin, though accurate addresses and descriptions matter most.

## 6. When is a data source read?

### 6.1. Reading during the plan phase

Terraform typically reads a data source during planning when all required arguments are known. Results can be included in the plan so users can review changes that depend on that data.

For example, if `shared_vpc_id` is an input variable with a clear value before planning, the provider can read the VPC right during plan:

```hcl
data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}

output "shared_vpc_cidr" {
  description = "CIDR of the shared VPC"
  value       = data.aws_vpc.shared.cidr_block
}
```

### 6.2. Deferring reading until apply

If a data source's argument depends on a value only known after creating or updating a resource, Terraform can defer the query until apply. In that case, the data source result shows as unknown in the plan.

The following example illustrates a data source depending on the ID of a newly created resource; in practice, if the resource already exposes the needed attribute, reference that attribute directly instead of re-querying:

```hcl
resource "aws_vpc" "application" {
  cidr_block = "10.90.0.0/16"
}

data "aws_vpc" "lookup" {
  id = aws_vpc.application.id
}
```

In this example, `aws_vpc.application.id` is unknown until the VPC is created, so the data source may be read during apply. This illustrates read timing; in real configurations, using `aws_vpc.application.cidr_block` or `.id` directly is simpler and clearer.

### 6.3. `depends_on` with data sources

Data sources support `depends_on` when there is a real dependency not expressed through query arguments. For instance, a data source searching for objects by fixed filters might need to wait for another resource to finish creating or updating metadata that affects the query result. In that case, `depends_on` expresses a relationship the data source's arguments cannot express.

Only add dependencies in such cases and specify the exact resources to wait for. Do not add `depends_on` just to "be sure": overly broad explicit dependencies can force data source results to remain unknown until apply and make the plan less informative. If a data source already references a resource's attribute in its arguments, Terraform normally infers the dependency from that expression.


## 7. Data sources do not manage source object lifecycles

Data source results may be stored in state so Terraform knows what data was read and can use it in subsequent evaluations. However, storing data in state does not mean Terraform owns the lifecycle of the queried object.

For example, when reading a VPC via `data.aws_vpc.shared`, Terraform has no authority to delete that VPC simply because the data source block is removed from the configuration. A data source does not create a lifecycle-managed resource address like `aws_vpc.shared`.

When a configuration stops using a data source, Terraform stops querying it; the source object continues to exist and remains managed by its current owner. Modifying or deleting the source object must be performed by the system or stack responsible for managing it.

## 8. Import: when you want to adopt management of an existing object

Reading an external object with a data source and taking over management of that object with a resource are two different goals. If an organization decides to transfer management of an existing object to Terraform, you must declare a resource and import the object into state.

### 8.1. When should you import?

Importing is appropriate when:

- The resource already exists and the organization wants Terraform to manage its changes going forward.
- The resource is currently managed manually or by another tool and there is a clear ownership transition plan.
- Part of existing infrastructure needs to be brought into a designated Terraform state.

Do not import just to read the ID or attributes of a shared resource. If the current stack is not tasked with managing that object's lifecycle, a data source is the right choice.

### 8.2. Declaring a resource and importing

Before importing, declare a resource block describing the object to manage. In Terraform versions supporting import blocks (Terraform 1.5 and later), you can describe the import operation in configuration:

```hcl
resource "aws_vpc" "existing" {
  cidr_block           = "10.100.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name = "shared-platform-vpc"
  }
}

import {
  to = aws_vpc.existing
  id = "vpc-0123456789abcdef0"
}
```

The ID above is illustrative only. You must use the real object ID in the right account and region. Run `terraform plan` to review the import operation and any proposed configuration changes; apply only after confirming Terraform binds the right object and does not propose unwanted updates.

### 8.3. Importing via the CLI

You can use the `terraform import` command in appropriate workflows:

```bash
terraform import aws_vpc.existing vpc-0123456789abcdef0
```

The CLI import command binds an existing object to a resource address in state. It does not automatically write a complete `.tf` configuration; the operator still must write the resource block reflecting desired attributes and run a plan to verify.

Importing does not mean making a copy. One object must not be managed simultaneously by multiple independent states, as different states can apply conflicting changes or delete an object the other still relies on.

### 8.4. Transitioning from a data source to a resource

If a resource was initially only read by a data source and is later assigned to this stack to manage, plan the ownership transfer carefully. Do not keep the data source and resource as two independent management mechanisms for the same object if that creates ambiguity or a dependency cycle.

Determine the target state, resource address, actual configuration, permissions, and import workflow. Before applying, review the plan to ensure Terraform adopts the existing object rather than proposing to create a new one.

## 9. Avoiding duplicate management and ownership confusion

### 9.1. One object should have only one management owner

In multi-stack architectures, clearly define which stack manages the lifecycle of each resource. Other stacks can read information via data sources or receive IDs via outputs/module interfaces.

Example:

```text
platform-network stack
  resource "aws_vpc" "shared"
       |
       +---- manages foundational VPC and subnets
       |
       +---- publishes VPC ID via output
                    |
                    v
application stack
  data "aws_vpc" "shared"
       |
       +---- reads existing VPC
       |
       +---- creates security groups and its own workloads
```

Here, the platform stack manages the VPC; the application stack only references it. If the application stack also declared a resource for the same VPC and imported it into its own state, both states would claim management over one object and could conflict.

### 9.2. Use outputs when possible, data sources when querying is needed

If a root module calls child modules within the same configuration, prefer using that module's outputs. If two stacks are independent and have no direct channel for passing values, a data source can look up the object by ID or stable attributes.

In organizational environments, outputs via remote state can be an option for sharing data between Terraform configurations. Grant least-privilege state read permissions because remote state can contain far more sensitive data than the outputs consumers actually need. When only a few public attributes are needed, a parameter registry or dedicated configuration service can provide a cleaner sharing boundary.

### 9.3. Resources modified outside Terraform

A data source reads the current state from the provider at query time. If the external owner changes the VPC, subnet, or policy, the next plan run may receive new values. Dependent resources may therefore produce a different plan.

This is normal when depending on shared resources, though it must be accounted for in operational procedures. Document the owner, data source, filter criteria, and impact when the object changes. With stable IDs and agreements between teams, prefer explicit identifiers rather than looking up by a tag that could be altered.

## 10. Detecting drift and inspecting changes

Resources and data sources participate in the refresh process differently:

- For a managed resource, Terraform reads actual state to compare against state and configuration, detecting drift or required changes.
- For a data source, Terraform queries data from the provider to refresh the information used by dependent expressions.

For example, if someone changes the CIDR or tags of a shared VPC outside Terraform, a data source may read the new values in the next plan. The application stack needs to review the impact on its resources. If a resource managed by this stack itself is modified via the console, the plan may propose restoring attributes to match the configuration.

Do not treat a data source as a mechanism to detect and remediate drift on the source object. It only provides data. Drift remediation belongs to the stack or system responsible for managing that resource.

### 10.1. Reading the plan before apply

When using data sources, inspect the data-reading section and changes to dependent resources. Check:

- Is the data source querying the right account, region, and object?
- Are filters specific enough and returning the right object?
- Have data source values changed since the previous run?
- Are managed resources changing because of new data?
- Are there any unexpected deletions or replacements?
- Does the source object have another owner and a change notification process?

A plan may display unknown data if a data source is deferred to apply. If a change carries high risk, look for ways to supply stable identifiers before planning to improve reviewability.

## 11. Common mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Using a resource for a VPC managed by another stack | Risk of duplicate management or creating a new object | Use a data source if you only need to read info |
| Using a data source for an object the stack needs to manage | Stack does not manage lifecycle and changes are hard to control | Declare a resource and define an import process if the object exists |
| Re-querying a newly created resource | Increases complexity and can cause unnecessary queries | Reference `resource.address.attribute` directly |
| Overly broad data source filters | May return multiple results or misidentify the object | Use an ID or sufficiently specific conditions |
| Forgetting the `data` namespace | Wrong address reference in HCL | Use `data.<TYPE>.<NAME>.<ATTRIBUTE>` |
| Assuming deleting a data block deletes the source object | Misunderstanding ownership | Remember data sources only read data |
| Importing one object into two states | Two states may alter or delete the same object | Designate a single state to manage the lifecycle |
| Not reviewing plan after data source changes | Dependent resources may change unexpectedly | Inspect queried values and all plan changes |
| Overusing unnecessary `depends_on` | Data sources may defer to apply, making plans less informative | Rely on expression-based dependencies when possible |

## 12. Process for choosing resource vs. data source

Before writing a block, answer these questions:

1. Is the current stack tasked with creating, updating, and deleting this object?
2. Does the object already exist and is it managed by another team or system?
3. Does the configuration only need a few attributes to build dependent resources, or does it need to take over lifecycle management?
4. If the object already exists and must move to Terraform, which state will own it after import?
5. Which identifier or filter guarantees reading the exact object?
6. If the source data changes, how will dependent resources react?

This basic decision can be illustrated as follows:

```mermaid
flowchart TD
  A[Target object identified] --> B{Does this stack manage lifecycle?}
  B -- Yes --> C{Does object exist outside state?}
  C -- No --> D[Declare resource to create and manage]
  C -- Yes --> E[Verify ownership and import into one state]
  B -- No --> F[Only need to read attributes?]
  F -- Yes --> G[Declare data source]
  F -- No --> H[Redefine module boundaries and needs]
  G --> I[Review data and dependent plan]
  D --> I
  E --> I
```

## 13. Practice roadmap

You can practice in a sandbox account following these steps:

| Stage | Activity | Expected verification |
|---|---|---|
| 1. Create resources | Declare a VPC resource and a dependent subnet resource | Plan shows VPC created before subnet |
| 2. Read existing resources | Use a data source to read a VPC by ID | Output shows accurate CIDR and ID |
| 3. Create dependent resources | Create a security group inside the read VPC | New resource uses `data.aws_vpc.shared.id` properly |
| 4. Test filters | Query subnets or AMIs using specific conditions | Filter returns the right object or gives a clear error |
| 5. Observe read timing | Use known arguments vs. resource-dependent arguments | Distinguish data sources read in plan vs. deferred to apply |
| 6. Practice safe import | Use an existing test resource and import into a separate state | Post-import plan proposes no duplicates or unwanted changes |
| 7. Check drift | Make a controlled change to an attribute outside Terraform | Distinguish how resources and data sources reflect changes |

Do not perform imports on production resources or resources managed by other teams without a clear handover process. Import exercises should use recoverable sandbox objects and an isolated state.

## 14. Review checklist

- [ ] Clearly identified who owns the lifecycle of each object.
- [ ] Resources are only used for objects this configuration is responsible for managing.
- [ ] Data sources are only used to read required data from providers.
- [ ] Newly created resources are not re-queried when direct references work.
- [ ] Resource and data source addresses use the proper namespaces.
- [ ] Data source filters are specific enough and produce deterministic results.
- [ ] Dependencies are expressed via references; `depends_on` is only added for genuine hidden relationships.
- [ ] Data source read timing and unknown values in the plan have been evaluated.
- [ ] No two states manage the same object simultaneously.
- [ ] Imports are only executed after target state and ownership are confirmed.
- [ ] Plans are reviewed to catch unintended creations, updates, replacements, or deletions.
- [ ] Documentation clearly notes data sources and owners of shared resources.

## 15. Self-assessment questions

1. How do a resource block and a data source block differ in responsibility?
2. Why should you reference a newly created resource directly rather than re-querying it with a data source?
3. What is the syntax for referencing an attribute of a data source?
4. What happens if a data source filters on a non-unique tag?
5. Under what circumstances does Terraform defer reading a data source until apply?
6. Why should `depends_on` not be added arbitrarily to data sources?
7. Does a data source delete the source object when removed from configuration?
8. How does importing differ from reading an object with a data source?
9. Why shouldn't a single object be managed by two independent states?
10. When a shared resource changes outside Terraform, what should a dependent stack check?

Learners are ready for the next lab when they can correctly identify ownership of an object, choose the appropriate resource or data source, explain dependencies in a plan, and describe a safe import workflow when transferring management.
