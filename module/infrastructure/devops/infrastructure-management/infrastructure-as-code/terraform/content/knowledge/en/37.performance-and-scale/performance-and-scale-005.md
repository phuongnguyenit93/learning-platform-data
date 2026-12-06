# Reducing overly broad dependencies and duplicate data lookups

Terraform plans changes using a dependency graph across resources, data sources, and modules. The more accurately the graph reflects true relationships, the more independent branches Terraform can compute concurrently and the earlier values become known during plan. Conversely, an overly broad dependency can force Terraform to wait on an entire group of resources, defer data source reads, or mark many values as unknown. Duplicate data sources also multiply API calls, wait times, and the risk of hitting provider limits.

Within the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM` module, this topic belongs to the **Performance and Scale** chapter. Optimization here starts with how data relationships and execution order are expressed: keep necessary dependency edges, eliminate redundant edges, look up external data once within the appropriate scope, and reuse the result.

## Learning objectives

After this lesson, you can:

- Explain how attribute references create implicit dependencies in the Terraform graph.
- Identify resource-level or module-level `depends_on` declarations that broaden the graph beyond actual requirements.
- Structure data sources to prevent repeated queries for the same object.
- Pass lookup results across module inputs and outputs while keeping module boundaries clear.
- Evaluate impacts on plan/apply duration, API call volume, and parallelization potential.
- Choose evidence-based measurement and tuning over shortcuts like blindly raising concurrency or routinely using `-target`.

## 1. How does Terraform use the dependency graph?

Terraform analyzes configuration to construct a graph of operations to execute. Nodes can represent resources, data sources, or modules. Edges express that one operation needs information or results from another.

When one resource references an attribute of another resource, Terraform creates an implicit dependency. Example:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.40.0.0/16"
}

resource "aws_subnet" "private" {
  vpc_id            = aws_vpc.main.id
  cidr_block        = "10.40.1.0/24"
  availability_zone = var.availability_zone
}
```

Terraform knows the subnet requires the VPC to exist first because `vpc_id` directly references `aws_vpc.main.id`. There is no need to add `depends_on` for this relationship.

Branches without dependencies can be processed concurrently, subject to parallelism limits and provider constraints. Accurate graphs therefore both enforce correct ordering and unlock concurrent execution.

### Implicit and explicit dependencies

There are two ways to express relationships:

- **Implicit dependencies:** inferred by Terraform from reference expressions such as `aws_vpc.main.id`, `module.network.subnet_ids`, or an output.
- **Explicit dependencies:** `depends_on` configurations describing ordering relationships that input expressions do not convey.

Use explicit dependencies only when an execution-order constraint cannot be inferred from data flow. If a reference already establishes the right edge, adding the same dependency explicitly adds no new information.

## 2. Why do overly broad dependencies slow down plan and apply?

### Resource-level `depends_on`

`depends_on` instructs Terraform to complete operations on all listed objects before handling the current object. When the list contains more objects than actually required, Terraform must honor those extra edges.

For example, if an instance only needs to wait for an IAM policy to attach to its role, express that exact relationship:

```hcl
data "aws_iam_policy" "read_only" {
  arn = "arn:aws:iam::aws:policy/ReadOnlyAccess"
}

resource "aws_iam_role" "app" {
  name = "app-role"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = { Service = "ec2.amazonaws.com" }
      Action    = "sts:AssumeRole"
    }]
  })
}

resource "aws_iam_role_policy_attachment" "app_read" {
  role       = aws_iam_role.app.name
  policy_arn = data.aws_iam_policy.read_only.arn
}

resource "aws_iam_instance_profile" "app" {
  name = "app-profile"
  role = aws_iam_role.app.name
}

resource "aws_instance" "app" {
  ami                  = var.ami_id
  instance_type        = var.instance_type
  iam_instance_profile = aws_iam_instance_profile.app.name

  # Required behavioral constraint: the policy must be attached before the instance boots.
  depends_on = [aws_iam_role_policy_attachment.app_read]
}
```

The instance already references the instance profile, so Terraform knows the profile must be created first. However, referencing the profile does not convey that the policy attachment must finish beforehand. Here, the explicit dependency targets the exact attachment needed.

### Module-level `depends_on`

A module call can declare `depends_on` pointing to another resource or module. Placed at the module level, Terraform applies that dependency to resources and data sources inside the dependent module. This wide scope can force otherwise independent operations to wait on each other.

The example below introduces a whole-module dependency:

```hcl
module "application" {
  source = "./modules/application"

  depends_on = [module.foundation]
}
```

If the application only needs the VPC ID and subnet list from the foundation module, pass those values via inputs instead:

```hcl
module "application" {
  source = "./modules/application"

  vpc_id     = module.foundation.vpc_id
  subnet_ids = module.foundation.private_subnet_ids
}
```

Output references establish specific dependency edges to only the required values. Terraform still knows the application must wait for those values, without forcing it to wait for unrelated operations inside the foundation module.

A module-level `depends_on` may still be warranted when the entire module truly relies on external behavior not captured by input data. Keep it only when justified, document the reason, and inspect its impact on data sources inside the module.

### Impact on data sources and unknown values

Data sources are normally read during plan if their required arguments are known and no dependency forces them to wait. If Terraform cannot resolve inputs until apply, or a data source uses `depends_on` targeting a changing resource, reading can be deferred until apply.

When a data source read is deferred, its attributes become unknown during plan. Resources consuming those attributes then show more `known after apply` values. Plans become less concrete, reviews get harder, and downstream operations wait longer.

A broad module-level dependency can trigger this effect across multiple data sources that do not genuinely need to wait. When analyzing plans, watch for `Reading...` lines, data source read timing, and values marked unknown.

## 3. Identifying duplicate data lookups

Data sources let Terraform read information about externally managed objects such as AMIs, existing VPCs, subnets, policies, or account identities. Each data source block has its own address in configuration and can trigger a provider read during plan/apply.

Signs of duplicate queries:

- Multiple child modules declare data sources looking up the exact same VPC, AMI, or policy.
- Root and child modules query data the root module already holds.
- Configuration fetches large lists from an API and filters in Terraform when the provider supports specific filters.
- The same data source is declared repeatedly with identical criteria simply because multiple resources consume its result.
- A resource managed within the current configuration is queried again via a data source instead of referenced directly.

Not every data source maps to a single HTTP request. Providers may issue multiple requests to complete one read depending on the API. The goal is to cut unnecessary logical lookups and avoid repeatedly querying the same data.

### One data source, multiple consumers

For instance, if multiple modules need the same filtered AMI, declare it once in the root:

```hcl
data "aws_ami" "application" {
  most_recent = true
  owners      = ["self"]

  filter {
    name   = "name"
    values = ["application-*"]
  }

  filter {
    name   = "state"
    values = ["available"]
  }
}

module "api" {
  source  = "./modules/api"
  ami_id  = data.aws_ami.application.id
}

module "worker" {
  source  = "./modules/worker"
  ami_id  = data.aws_ami.application.id
}
```

Both modules share the same lookup result. Terraform does not need a second data source just for a second consumer. If the API and worker modules have different AMI requirements, they should use separate data sources or inputs with distinct criteria rather than sharing an incorrect result.

### Passing data across module boundaries

If the root module already looks up the VPC and subnets, pass the required IDs down to child modules:

```hcl
data "aws_vpc" "shared" {
  filter {
    name   = "tag:Environment"
    values = [var.environment]
  }

  filter {
    name   = "state"
    values = ["available"]
  }
}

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

module "application" {
  source = "./modules/application"

  vpc_id     = data.aws_vpc.shared.id
  subnet_ids = data.aws_subnets.private.ids
}
```

The child module receives the values it needs to create resources. It does not need to re-query the same VPC and subnets unless it has an independent lookup requirement.

In the child module, declare matching inputs:

```hcl
variable "vpc_id" {
  type = string
}

variable "subnet_ids" {
  type = list(string)
}
```

This design clarifies responsibilities: the caller selects which infrastructure objects to use; the child module deploys its components using those inputs.

Avoid passing large objects when the child module only needs two IDs. Narrow inputs make module interfaces easier to understand, test, and decouple from internal data source schemas.

### Referencing managed resources directly

If a resource is declared and managed in the same configuration, reference its attributes directly instead of looking it up with a data source.

Example:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = var.log_bucket_name
}

resource "aws_s3_bucket_lifecycle_configuration" "logs" {
  bucket = aws_s3_bucket.logs.id

  rule {
    id     = "expire-old-objects"
    status = "Enabled"

    expiration {
      days = 90
    }
  }
}
```

Referencing `aws_s3_bucket.logs.id` expresses both the value and the dependency. Adding a data source to look up the newly created bucket queries an object already tracked in state and adds an unnecessary API call.

Data sources fit objects managed outside the current configuration's scope, or information owned by another system.

## 4. Reusing results while keeping configuration readable

### Using local values for repeated expressions

Local values name an expression or existing result so multiple places in configuration use it consistently:

```hcl
data "aws_caller_identity" "current" {}
data "aws_region" "current" {}

locals {
  account_id = data.aws_caller_identity.current.account_id
  region     = data.aws_region.current.name

  common_tags = {
    Environment = var.environment
    AccountId   = local.account_id
    Region      = local.region
    ManagedBy   = "Terraform"
  }
}

resource "aws_s3_bucket" "artifacts" {
  bucket = "${var.name_prefix}-artifacts-${local.account_id}"

  tags = local.common_tags
}

resource "aws_s3_bucket" "backups" {
  bucket = "${var.name_prefix}-backups-${local.account_id}"

  tags = local.common_tags
}
```

Here, two data sources are declared once and locals name the reused attributes. `locals` are not a persistent cache across Terraform runs and do not turn duplicate queries into stored data. Declaring two identical data sources at separate addresses and assigning them to locals later will not eliminate the extra lookup.

### Using outputs to expose module-owned data

Modules should publish values consumers need through outputs:

```hcl
# modules/network/outputs.tf
output "vpc_id" {
  description = "ID of the VPC managed by this module"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "List of private subnets"
  value       = aws_subnet.private[*].id
}
```

The root module can feed these outputs as inputs to other modules. Consumers do not need to know internal resource names or re-query resources owned by the module.

Outputs should not expose sensitive data unless consumers require it. Design module interfaces around the minimal set of necessary values.

### Choosing where to place data lookups

Two common options:

| Lookup location | Suitable when | Considerations |
|---|---|---|
| Root module | Multiple child modules share the same object or lookup result | Root is responsible for selecting the object and passing inputs |
| Child module | Module independently locates an external object under its own contract | Multiple module instances may repeat identical queries without proper input design |

There is no rule forcing every data source into the root. If a module is a standalone unit that resolves its own external integration target, an internal lookup can simplify its interface. However, when multiple modules look up the exact same object, consider lifting the query to the caller and passing results down.

## 5. Narrowing queries at the provider

A data source can return multiple objects. When you only need one object, use provider-supported filters to shrink returned payloads and eliminate Terraform-side filtering.

For example, rather than fetching a broad list of instances and filtering by tag in locals, filter directly in the data source:

```hcl
data "aws_instances" "web" {
  instance_tags = {
    Role        = "web"
    Environment = var.environment
  }

  instance_state_names = ["running"]
}

locals {
  web_instance_ids = data.aws_instances.web.ids
}
```

This example narrows the instance set by tags and state right in the query. Exact filter syntax varies by data source and provider version; use attributes supported by your provider's documentation.

Helpful guidelines:

- Filter by ID, tags, state, region, or identifying attributes directly in the data source when supported.
- Avoid fetching all objects and filtering locally when a more precise query exists.
- Request only needed fields if the API/provider supports field selection.
- Avoid issuing one lookup per element when a single query can return the needed set.
- Never share one lookup across different environments, regions, or accounts if selection criteria differ.

## 6. Dependencies and lookups that should be kept

Graph optimization does not mean stripping all dependencies or merging every lookup into one. Keep edges and data sources when they represent genuine conditions.

### Behavioral dependencies not expressible as values

Some operations must wait for another even without reading an attribute directly. For instance, an instance waiting for a policy attachment before starting so it has required permissions is a valid reason for a narrow `depends_on`.

Add a comment explaining the behavior being protected. Future readers will understand why the edge exists and can re-evaluate it if the architecture changes.

### Lookups depending on newly created resources

A data source may need to read an object created or updated in the same apply. In that case, the dependency and deferred read are necessary to fetch up-to-date data. Do not try to force a data source to evaluate during plan if its inputs do not yet exist or are unstable.

### Lookups with different criteria

Two data sources of the same type targeting different regions, accounts, environments, or filters are not duplicates. They represent distinct objects and should remain separate.

### Different ownership boundaries

If another module or team owns a resource, a data source can be the right read interface. Do not replace a data source with a direct resource reference that does not exist in the current configuration's state.

## 7. Measuring results after edits

Never judge success solely by fewer lines of HCL. Compare before-and-after behavior using the same workspace, Terraform/provider versions, and inputs.

Track:

| Metric | How to observe | What to look for |
|---|---|---|
| Plan duration | Time the plan command | Did it drop after removing redundant dependencies? |
| Apply duration | Time apply completion | Are independent branches running more concurrently? |
| Data source read count | Inspect Terraform/provider logs and API traces | Is the same object still queried multiple times? |
| Unknown values | Compare before/after plans | Are there fewer `known after apply` values from deferred lookups? |
| Throttling or retry errors | Check provider errors and API logs | Have repeated requests or API pressure dropped? |
| Plan clarity | Review plan output | Are changes easier to read and predict? |

Measurement steps:

1. Record current plan/apply times, data source read lines, and unknown values.
2. Pick one cluster of dependencies or lookups showing redundancy.
3. Make a small, focused change: remove duplicate edges, narrow `depends_on`, or consolidate a data source.
4. Run `terraform validate` and generate a new plan under identical conditions.
5. Compare operation counts, ordering, plan values, and durations.
6. Verify required ordering constraints remain intact and no managed objects are dropped.

Do not use `-target` as a routine optimization to bypass a broad dependency graph. Targeted operations touch only part of the graph and can leave related changes unapplied elsewhere. It helps in specific recovery or intentional scenarios, not as a substitute for fixing configuration dependencies.

Similarly, lowering `-parallelism` can ease API pressure or handle throttling in specific environments, but does not reduce duplicate lookups. Raising `-parallelism` cannot bypass a mandatory dependency edge either. Address root causes before tuning execution flags.

Do not disable refresh or skip fresh data just to shorten plan time without understanding the risks. Plans need sufficiently fresh data to evaluate changes. If providers or APIs are slow, measure read times separately and determine which lookups are genuinely required.

## 8. End-to-end example: sharing network data across modules

Suppose a system has network, API, and worker modules. The root module looks up an existing VPC and passes its ID and subnets via outputs or inputs:

```hcl
data "aws_vpc" "selected" {
  filter {
    name   = "tag:Environment"
    values = [var.environment]
  }

  filter {
    name   = "state"
    values = ["available"]
  }
}

data "aws_subnets" "private" {
  filter {
    name   = "vpc-id"
    values = [data.aws_vpc.selected.id]
  }

  filter {
    name   = "tag:Tier"
    values = ["private"]
  }
}

module "api" {
  source = "./modules/api"

  vpc_id     = data.aws_vpc.selected.id
  subnet_ids = data.aws_subnets.private.ids
}

module "worker" {
  source = "./modules/worker"

  vpc_id     = data.aws_vpc.selected.id
  subnet_ids = data.aws_subnets.private.ids
}
```

In this layout, the root module performs the VPC and subnet lookups once. Both API and worker receive the same input data. Attribute references create implicit dependencies on those lookup results, eliminating any need for `depends_on = [data.aws_vpc.selected, data.aws_subnets.private]` on each module.

If the worker needs separate subnets matching different criteria, add an appropriate lookup or pass a selected list under a clear contract. Never force two modules onto the same subnet set just to cut a data source if it violates architectural requirements.

## 9. Common optimization pitfalls

- **Deleting all `depends_on`:** can break behavioral ordering Terraform cannot infer. Remove edges only after confirming why they exist.
- **Replacing data sources with locals:** locals only name and reuse expressions; they do not read external resources or cache API calls across runs.
- **Lifting every lookup to root:** can couple child modules too tightly to root details. Share results only when multiple consumers use them or callers govern selection.
- **Using data sources to look up resources managed by the same configuration:** loses direct-reference benefits and may add an extra API read.
- **Querying overly broad datasets:** adds API load and unnecessary local processing. Tighten provider filters.
- **Adding module-level `depends_on` to fix ordering errors:** can defer many data sources and obscure plans. Pinpoint the exact behavior requiring waiting and narrow the edge.
- **Running targeted plan/apply out of habit:** risks missing related changes in the graph. Fix configuration and review full plans in normal workflows.
- **Measuring only total duration:** hides whether the bottleneck is the provider, data sources, dependencies, or API. Observe each operation group.

## Self-check

1. Why is referencing `module.network.private_subnet_ids` usually better than declaring `depends_on = [module.network]` when an application only needs the subnet list?
2. A root module and three child modules all look up the same VPC by identical tags. How would you structure lookups and inputs?
3. Why is a local value not a cache for a data source?
4. When is a data source deferred until apply, and how does that affect plan values?
5. A team reduced its data source count, yet apply duration stayed unchanged. What else should you measure before concluding the optimization had no effect?

A strong answer identifies actual data relationships, which dependency edges must remain, which lookups can be reused, and the evidence used to compare performance.
