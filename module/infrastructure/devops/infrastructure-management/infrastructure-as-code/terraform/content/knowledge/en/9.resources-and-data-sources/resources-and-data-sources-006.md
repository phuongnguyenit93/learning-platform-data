# Understanding When Data Sources Are Read During Plan and Apply

Terraform uses resources to manage resource lifecycles and uses data sources to read information from providers or external systems. A data source can be read immediately during the planning phase (plan), or deferred until the execution phase (apply). The read timing depends on whether Terraform already knows all of the data source's arguments and whether any of its dependencies are changing in the plan.

Understanding when data sources are read helps operators explain why one value appears immediately in the plan, why another value shows as unknown until apply, and why resources depending on that data also have undetermined attributes. This is essential knowledge when building Terraform infrastructure with multiple dependent resources, multiple modules, and data queried from cloud APIs.

After this lesson, learners will be able to:

- Distinguish resources from data sources and understand the role of data-reading operations.
- Explain when Terraform can read a data source during plan.
- Identify the conditions that cause a data source to be deferred to apply.
- Understand how unknown values propagate to resources, outputs, `count`, and `for_each`.
- Use implicit references and `depends_on` appropriately to express dependency ordering.
- Read plan messages and inspect data source results after apply.

## 1. How do resources and data sources differ?

A resource describes an object whose lifecycle Terraform manages, such as creating, updating, or destroying virtual machines, networks, buckets, or service accounts. A data source describes a query to read information that already exists or is managed by another system.

Resource example:

```hcl
resource "aws_vpc" "application" {
  cidr_block = "10.40.0.0/16"
}
```

Terraform manages this VPC. During apply, the provider can create the VPC and return the AWS-assigned ID.

Data source example:

```hcl
data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd/ubuntu-jammy-22.04-amd64-server-*"]
  }
}
```

This data source queries AWS for a matching AMI. Terraform does not create the AMI, nor does it manage the lifecycle of the discovered AMI. It receives the read result from the provider so other configurations can reference it, for example:

```hcl
resource "aws_instance" "application" {
  ami           = data.aws_ami.ubuntu.id
  instance_type = "t3.small"
}
```

A data source performs a read operation through the provider. Terraform can usually read it during plan when all inputs are known. If the data can only be queried after another change takes place, Terraform defers the read to apply.

## 2. When is a data source read during plan?

Terraform can read a data source during the plan phase when the arguments needed for the query are known and no changing dependency forces the read operation to wait. The provider executes the query to return attributes that the configuration can use in the plan.

For example, the AMI data source in the previous section has fixed inputs:

- `most_recent` is `true`.
- `owners` contains a known account ID.
- The AMI name filter is a known string.

Terraform has sufficient information to send the query to AWS during plan. If the query succeeds, `data.aws_ami.ubuntu.id` can be known before apply.

You can see this process in plan output, with messages similar to:

```text
data.aws_ami.ubuntu: Reading...
data.aws_ami.ubuntu: Read complete after 1s [id=ami-0123456789abcdef0]
```

Formatting and displayed duration vary by provider, Terraform version, and environment. The meaning of the message is that the provider read the data source during planning and returned results so Terraform can compute dependent changes.

### Example using existing data

A configuration can look up subnets by tag in an existing VPC:

```hcl
variable "existing_vpc_id" {
  type = string
}

data "aws_subnets" "private" {
  filter {
    name   = "vpc-id"
    values = [var.existing_vpc_id]
  }

  filter {
    name   = "tag:Tier"
    values = ["private"]
  }
}

output "private_subnet_ids" {
  value = data.aws_subnets.private.ids
}
```

If `existing_vpc_id` is supplied and all other query criteria are deterministic, Terraform can read the subnet list during plan. Resources or outputs using `data.aws_subnets.private.ids` can receive the concrete list right in the plan.

This is useful when a module needs to look up resources managed by another team or system. Ensure the query is precise enough to select the right resources, because external tag or resource changes can alter results between plan runs.

## 3. When is a data source deferred until apply?

Terraform defers a data source read operation until apply when the query cannot be reliably executed during plan. Two common situations are:

1. One or more arguments of the data source depend on values unknown until a resource is created or updated.
2. The data source has `depends_on` referencing a managed resource with pending changes in the plan, forcing Terraform to wait for that resource to complete before reading.

When deferred, Terraform still includes the data source in the plan. Its attributes are marked as unknown until the actual read occurs during apply.

### Case 1: argument depends on an ID created during apply

Consider this configuration:

```hcl
resource "aws_vpc" "application" {
  cidr_block = var.vpc_cidr
}

data "aws_subnets" "in_application_vpc" {
  filter {
    name   = "vpc-id"
    values = [aws_vpc.application.id]
  }
}
```

`aws_vpc.application.id` is an ID assigned by AWS when the VPC is created. On the initial plan, Terraform does not know this actual ID yet. Because the data source's `values` argument is incomplete, Terraform cannot send a subnet query with a concrete VPC ID.

Terraform plans to create the VPC first, then read the data source once the ID becomes known during apply. Plan output may display a message similar to:

```text
# data.aws_subnets.in_application_vpc will be read during apply
# (config refers to values not yet known)
```

After the VPC is created, the provider can query subnets by that ID. In the plan, `data.aws_subnets.in_application_vpc.ids` is unknown; after apply, Terraform saves the read result in state and dependent expressions can use the concrete value.

### Case 2: explicit dependency via `depends_on`

Sometimes all data source arguments are already known, yet the data is only meaningful after another resource finishes changing. In that case, you can use `depends_on` to declare a dependency that Terraform cannot infer directly from expressions.

For example, a module needs to query the list of subnets in a VPC after subnets created by another component are ready:

```hcl
data "aws_subnets" "available_after_network_setup" {
  filter {
    name   = "vpc-id"
    values = [var.vpc_id]
  }

  depends_on = [module.network_subnets]
}
```

If `module.network_subnets` has pending changes in the plan, Terraform can defer reading the data source until apply to ensure the query runs after the module completes. Consequently, the data source's attributes cannot be used as known values during plan.

`depends_on` should be used when a real dependency exists that data references cannot express. If you can directly reference a resource's attribute, prefer that reference so Terraform builds the dependency graph from expressions. Adding broad or unnecessary `depends_on` declarations can defer many read operations and make the plan less informative.

## 4. Data source read sequence across plan and apply

Terraform constructs the dependency graph from configuration references and declared `depends_on` relationships. From this graph, Terraform determines which operations can run during plan and which must wait until apply.

```mermaid
flowchart TD
    A[Read configuration and dependency graph] --> B{Are data source arguments known?}
    B -- Yes --> C{Any pending dependency changes to wait for?}
    C -- No --> D[Read data source during plan]
    C -- Yes --> E[Mark to be read during apply]
    B -- No --> E
    D --> F[Include read values in plan]
    E --> G[Apply dependent resources first]
    G --> H[Read data source via provider]
    H --> I[Update state and evaluate remaining apply steps]
    F --> J[Review plan]
    I --> K[Complete apply]
    J --> K
```

The flow can be understood step by step:

1. Terraform reads configuration, input variables, provider requirements, and current state.
2. Terraform analyzes references to establish dependency ordering.
3. For data sources with all inputs known and no pending changing dependencies, Terraform reads data during plan.
4. For data sources with unknown inputs or waiting on dependent resources, Terraform records that reading will happen during apply.
5. During apply, Terraform performs the required changes first, then reads the data source once dependency conditions are satisfied.
6. Results are written to state and used for subsequent operations or outputs.

When running `terraform apply` directly, Terraform still plans first before executing. When using a saved plan, such as `terraform plan -out=tfplan` and `terraform apply tfplan`, apply executes the previously created and reviewed plan; reads deferred during plan run during the apply phase.

## 5. How do unknown values propagate?

If a data source has not been read yet, its attributes do not have concrete values. Terraform represents them as unknown in the plan. An expression or resource using those attributes can also become unknown.

Example:

```hcl
resource "aws_vpc" "application" {
  cidr_block = "10.50.0.0/16"
}

data "aws_subnets" "application" {
  filter {
    name   = "vpc-id"
    values = [aws_vpc.application.id]
  }
}

output "subnet_ids" {
  value = data.aws_subnets.application.ids
}
```

In the first plan:

- The VPC ID is unknown because the VPC has not been created yet.
- The data source cannot query subnets yet and will be read during apply.
- The `data.aws_subnets.application.ids` list is unknown.
- The `subnet_ids` output also has no concrete value in the plan.

This is normal behavior, not necessarily a configuration error. After apply creates the VPC and the data source completes its read, Terraform can store the subnet list in state.

### Unknown vs. null and empty collections

| Value | Meaning | Example |
| --- | --- | --- |
| Concrete value | Terraform already knows the data | `"subnet-123"` |
| `null` | Absence of a value per configuration | An optional attribute set to null |
| Empty collection | Collection known to have zero elements | `[]` or `{}` |
| Unknown | Terraform cannot determine the value yet | Resource ID assigned only at apply |

Do not replace unknown with an empty string or empty list just to make the plan look clearer. Those values carry different meanings and can cause the configuration to behave incorrectly.

## 6. Impact on `count` and `for_each`

A resource can accept an unknown attribute in a plan as long as Terraform can determine the resource address to manage. However, `count` and `for_each` keys must be known early enough for Terraform to determine instance counts and addresses.

The example below can fail when the subnet list is only read during apply:

```hcl
resource "aws_instance" "worker" {
  for_each = toset(data.aws_subnets.application.ids)

  ami           = data.aws_ami.ubuntu.id
  instance_type = "t3.small"
  subnet_id     = each.value
}
```

If `data.aws_subnets.application.ids` is unknown until apply, Terraform cannot determine the `for_each` keys during plan. Terraform needs to know in advance which instances will exist to plan resource addresses.

Similarly, `count = length(data.aws_subnets.application.ids)` cannot be used when the list length is only known after apply, because Terraform needs to know the instance count during plan.

If a data source is only read during apply, Terraform cannot know how many instances to plan.

More suitable design approaches include:

- If resources are created in the same configuration, reference the resources directly rather than re-querying with a data source.
- If `for_each` is needed, use a map or set whose keys are known at plan time.
- If external data must be queried to determine instance count, ensure the data source can be read during plan using known inputs.
- If data only exists after apply, split the workflow into intentional apply stages or redesign so instance count does not depend on unknown values.

For example, if Terraform creates subnets within the same module, you can use the resource map directly:

```hcl
resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id            = aws_vpc.application.id
  cidr_block        = each.value.cidr
  availability_zone = each.value.az
}
```

The keys in `var.private_subnets` are known upfront, even though `aws_vpc.application.id` is unknown. Terraform can determine each subnet's address and pass the unknown VPC ID into an attribute that will be resolved during apply.

## 7. Implicit references and `depends_on`

Terraform automatically infers a dependency when a configuration references an attribute of another resource or module. This is an implicit dependency.

Example:

```hcl
resource "aws_vpc" "application" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "private" {
  vpc_id     = aws_vpc.application.id
  cidr_block = var.private_subnet_cidr
}
```

Because the subnet uses `aws_vpc.application.id`, Terraform knows to create the VPC before creating the subnet. There is no need to add `depends_on` for this relationship.

`depends_on` is an explicit dependency, used when ordering must be declared that attribute references cannot express. For instance, a data source needs to be read after a network setup module finishes an auxiliary change:

```hcl
data "aws_subnets" "private" {
  filter {
    name   = "vpc-id"
    values = [var.vpc_id]
  }

  depends_on = [module.network_setup]
}
```

If the module has changes in the plan, reading can be deferred until apply to guarantee ordering. This can make the data source result unknown in the plan even though `var.vpc_id` is known.

### Why avoid overusing `depends_on`?

When an explicit dependency is added, Terraform must enforce that ordering. For a data source, if the dependency has pending changes in the plan, Terraform may be unable to read the data right away. Consequences can include:

- Data source values changing from known to unknown in the plan.
- Resources using that data also getting more unknown attributes.
- Terraform being unable to determine `count` or `for_each` if they depend on deferred results.
- Less informative plans, making it harder for reviewers to predict certain values.

Prefer referencing the required attributes directly. Only use `depends_on` when a genuine dependency exists that cannot be expressed through data references.

## 8. Reading data source messages in a plan

When running:

```bash
terraform plan
```

pay attention to messages related to data sources.

**Read during plan:**

```text
data.aws_ami.ubuntu: Reading...
data.aws_ami.ubuntu: Read complete after 1s [id=ami-0123456789abcdef0]
```

This indicates Terraform called the provider to read the data source and obtained results during the plan phase.

**Read during apply:**

```text
# data.aws_subnets.application will be read during apply
# (config refers to values not yet known)
```

This indicates Terraform could not read the data source during plan. Its attributes will be resolved once the dependent values become available during apply.

Some Terraform or provider versions may format messages slightly differently. Focus on the meaning: whether the read completed during plan or is scheduled for apply.

### Using a saved plan to inspect

You can save a plan and inspect it:

```bash
terraform plan -out=tfplan
terraform show tfplan
```

`terraform show` displays the saved plan, including resource changes and data source reads scheduled for apply. You can use JSON format for automated tooling:

```bash
terraform show -json tfplan
```

JSON output may contain configuration values or sensitive data depending on the module and provider. Do not upload plan files or JSON plans to public storage; protect them according to your organization's state and artifact security policies.

## 9. Comprehensive practice: creating a VPC and querying subnets

Suppose a module needs to create a VPC and some internal subnets. After the subnets are created, a data source queries the subnet list in the VPC to display summary information. This example illustrates both an implicit dependency via VPC ID and an explicit dependency to wait for subnets to finish.

**variables.tf**

```hcl
variable "vpc_cidr" {
  type    = string
  default = "10.60.0.0/16"
}

variable "private_subnets" {
  type = map(object({
    cidr = string
    az   = string
  }))

  default = {
    private_a = {
      cidr = "10.60.1.0/24"
      az   = "ap-southeast-1a"
    }
    private_b = {
      cidr = "10.60.2.0/24"
      az   = "ap-southeast-1b"
    }
  }
}
```

**main.tf**

```hcl
resource "aws_vpc" "application" {
  cidr_block = var.vpc_cidr

  tags = {
    Name = "application-vpc"
  }
}

resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id            = aws_vpc.application.id
  cidr_block        = each.value.cidr
  availability_zone = each.value.az

  tags = {
    Name = each.key
    Tier = "private"
  }
}

data "aws_subnets" "all_private" {
  filter {
    name   = "vpc-id"
    values = [aws_vpc.application.id]
  }

  filter {
    name   = "tag:Tier"
    values = ["private"]
  }

  depends_on = [aws_subnet.private]
}

output "queried_private_subnet_ids" {
  value = data.aws_subnets.all_private.ids
}
```

Read timing analysis:

1. Terraform knows the VPC CIDR and `private_subnets` map upfront, so it can plan resource addresses.
2. The ID of `aws_vpc.application` is unknown before the VPC is created. The data source's filter argument depends on this ID.
3. The subnets depend on the VPC ID and are created during apply.
4. `depends_on` tells the data source to wait for the subnets to complete. During apply, Terraform reads the subnet list after the subnet creation operations finish.
5. In the plan, the data source's ID list may show as unknown or be explicitly noted as read during apply. After apply, the output contains the concrete list of IDs.

In a production module, if you only need the IDs of subnets created by the configuration itself, reference `aws_subnet.private[*].id` or an appropriate map expression directly. The data source in this example makes sense when the goal is to re-query a set of resources by condition, including resources that might be created by another component. Do not add a data source solely to re-read values that a resource already provides directly.

Verification commands:

```bash
terraform init
terraform fmt -check -recursive
terraform validate
terraform plan
```

After reviewing the plan and receiving deployment approval, run apply per your environment's process:

```bash
terraform apply
```

Once apply completes, check the output:

```bash
terraform output queried_private_subnet_ids
```

You do not need to run apply against a real account just to learn data source read mechanics; you can observe this using mock examples or an authorized practice environment.

## 10. Common issues and troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Plan displays `will be read during apply` | Data source arguments contain unknown values or a dependency has pending changes. | Trace arguments and dependencies to find the resource/module producing the unknown value. |
| Data source is not read in plan even though input variables are known | Has `depends_on` on a managed resource undergoing changes. | Determine whether the dependency is needed; remove unnecessary dependencies or keep it if data must be read after changes. |
| Resource using data source output becomes unknown | Data source is deferred, so output attributes are also unknown. | Confirm this is a valid unknown; avoid using that value as `for_each` keys or `count` in the same plan. |
| `for_each` fails to determine keys | Collection used as keys depends on a data source only read during apply. | Use known keys from inputs or direct resource references; consider splitting into deployment stages. |
| Data source returns an empty list | No matching resources, incorrect filter, or query ran before resources existed. | Check filters, region, account, tags, and dependencies; confirm the data exists. |
| Data source reads in plan but results differ on next plan run | External data changed between queries. | Check whether the data source is stable; re-review the new plan before apply. |
| Apply fails while reading data source | Credentials, API permissions, endpoint, or dependency not ready. | Verify read permissions, provider configuration, and dependency order; do not assume data sources only need local state read access. |

## 11. State, saved plans, and sensitive data

Data source results are stored by Terraform in state to describe the data the configuration references. Therefore, even though a data source only performs a read operation, returned values can still be written into state and plan files.

If a data source queries sensitive information, such as secret versions, tokens, or configurations containing credentials:

- Protect the backend and state with least-privilege access, encryption, and proper locking.
- Protect saved plans and CI/CD artifacts containing data source results.
- Use the `sensitive` attribute where appropriate to reduce displaying values in CLI output, while understanding that `sensitive` does not remove data from state.
- Avoid printing sensitive data in outputs, debug logs, or `terraform show -json` in shared pipelines.
- Grant least-privilege read permissions to the identity used by the provider.

Read timing does not alter data protection requirements. Whether read during plan or apply, data source results must still be handled according to the module and backend security policies.

## 12. Process for determining data source read timing

When reviewing a data source, proceed step by step:

1. **Read all arguments.** Identify whether values come from variables, locals, resources, or modules.
2. **Look for unknown values.** Pay special attention to IDs, ARNs, endpoints, or attributes assigned by the provider only during apply.
3. **Check dependencies.** See if the data source has direct or indirect `depends_on` pointing to changing resources.
4. **Read plan messages.** Confirm whether the data source was read during plan or scheduled to be read during apply.
5. **Trace where results are used.** Inspect outputs, resource arguments, `count`, `for_each`, and modules receiving data source values.
6. **Evaluate the dependency graph.** Use direct references when possible; add `depends_on` only when hidden relationships must be expressed.
7. **Review the saved plan.** Ensure unknown values and deferred reads are expected and do not unintentionally alter resource counts or addresses.
8. **Protect data.** Confirm state, plans, and logs are secured if data source results contain sensitive information.

## 13. Checklist

Before completing a change involving data sources, verify:

- Is the data source reading an external resource or re-querying a Terraform-managed resource?
- Are all data source arguments known at plan time?
- Are any uncreated resource attributes causing values to remain unknown?
- Does the data source have `depends_on` pointing to a changing resource/module?
- If deferred to apply, are dependent resources and outputs designed to accept unknown values?
- Are any unknown results used as `for_each` keys or `count` values?
- Are dependencies expressed via implicit references, or is explicit `depends_on` genuinely needed?
- Does the plan show the right read operations and the right region/account/provider?
- Could data source results be altered by an external system between plan and apply?
- Are state, saved plans, and logs properly secured?

## Conclusion

Terraform reads a data source during plan when all arguments are known and it does not need to wait on a changing dependency. If arguments depend on values only available after a resource is created, or if `depends_on` forces waiting for another change, the read operation is deferred until apply. By understanding how unknown values propagate, using implicit references and `depends_on` deliberately, and reviewing plans while protecting state, operators can build clear dependency graphs and predict when data will be ready.
