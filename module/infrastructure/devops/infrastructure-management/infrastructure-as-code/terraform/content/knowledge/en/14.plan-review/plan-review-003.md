# Understanding `known after apply` Values and Inference Limits Before Execution

## Why Does a Plan Have Values That Cannot Be Determined Yet?

When running `terraform plan`, Terraform reads the HCL configuration, loads input variables, checks state, and typically refreshes resource information through the provider. From that data, Terraform computes planned actions and displays differences for operators to review before modifying infrastructure.

However, not every attribute can be known prior to execution. Some values are only assigned by the platform when creating or updating a resource, such as IDs, dynamic IP addresses, hostnames, or ARNs returned by an API. In the plan, those values typically appear as **`(known after apply)`**. Terraform knows the position and expected data type of the value, but does not yet know its specific content at planning time.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, understanding known and unknown states is an essential skill when reading plans, designing dependent resources, checking `count`/`for_each`, and assessing risk before `apply`. A plan is an informed prediction based on configuration, state, and provider responses; it cannot know with certainty every outcome of the API, runtime environment, or application after deployment.

## Known Values vs. Unknown Values

A **known value** is a value Terraform can determine during the current evaluation phase. For example, literal strings, provided input variables, and expressions depending only on known values can usually be evaluated during plan:

```hcl
variable "environment" {
  type = string
}

locals {
  service_name = "orders-${var.environment}"
  replica_count = 3
}
```

If the `environment` input is `staging`, Terraform can compute `local.service_name` as `orders-staging` during planning.

An **unknown value** is a value that cannot be determined at the current stage. Terraform still knows where the value sits in an expression and usually knows its data type, but its specific content only becomes available after a subsequent operation or query.

Example:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.130.0.0/16"
}

output "vpc_id" {
  value = aws_vpc.main.id
}
```

When the VPC does not exist yet, AWS has not assigned an ID. In the plan, the output may show:

```text
vpc_id = (known after apply)
```

This is a normal state. When `apply` creates the VPC and the provider receives the ID, Terraform can determine the output value and store it in state.

`(known after apply)` is a display representation in the plan interface, not an HCL literal to type into configuration. Unknown also does not mean error: it simply indicates Terraform cannot derive the value at that point in time.

## Common Sources of Unknown Values

### Attributes Assigned by the Provider Upon Resource Creation

Attributes such as `id`, `arn`, `public_ip`, `private_dns`, or endpoints are typically read by the provider from the API after creating a resource. Before creation, these attributes have no concrete values.

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.micro"
  subnet_id     = aws_subnet.app.id
}

output "web_public_ip" {
  value = aws_instance.web.public_ip
}
```

If a new instance is being created, `aws_instance.web.public_ip` may be unknown during plan. Terraform can still plan instance creation because required inputs such as AMI, instance type, and subnet are already known.

### Attributes Depending on Other Resources

Unknownness can propagate through references. If a subnet needs a VPC ID that has not been assigned yet, the subnet's `vpc_id` attribute is also unknown during plan:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.140.0.0/16"
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.140.1.0/24"
}
```

Terraform knows `aws_subnet.app` depends on `aws_vpc.main` through the attribute reference. The dependency graph allows Terraform to create the VPC first, obtain the ID from the provider, and then use that ID to create the subnet. Unknownness here does not prevent determining execution order.

### Data Sources Deferred Until Apply

Data sources are normally read during plan if query arguments are known and there are no dependencies to wait on. If an argument depends on a resource being created or modified, Terraform may defer reading the data source until apply. When that happens, the data source's attributes may also be unknown in the plan.

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.150.0.0/16"
}

data "aws_subnets" "in_vpc" {
  filter {
    name   = "vpc-id"
    values = [aws_vpc.main.id]
  }
}

output "subnet_ids" {
  value = data.aws_subnets.in_vpc.ids
}
```

If the new VPC does not have an ID during plan, Terraform cannot yet send the query with a complete `vpc-id` filter. It may defer reading the data source until the VPC is created. Output `subnet_ids` is therefore also unknown until after apply.

An explicit `depends_on` on a data source can also cause Terraform to defer reading if the dependency target changes in the same plan. Only add `depends_on` when there is an actual dependency that cannot be expressed via data references; unnecessary additions can delay more data source reads and introduce extra unknown values into the plan.

### Values Derived from Dependent Expressions

Unknownness can propagate through string interpolation, arithmetic operations, conditionals, and HCL functions. If an expression requires an unknown attribute, the expression's result can also be unknown.

```hcl
locals {
  api_url = "https://${aws_lb.app.dns_name}"
  has_ip  = aws_instance.web.public_ip != null
}

output "api_url" {
  value = local.api_url
}
```

If the load balancer or instance is newly created, `dns_name` or `public_ip` may be unknown. Terraform cannot evaluate the URL string or comparison result until it gets the values from the provider.

## Unknown Does Not Mean Null or Sensitive

These three concepts have distinct meanings:

| Concept | Meaning | Example |
|---|---|---|
| Known value | Concrete, determined value | `"staging"`, `3`, `false` |
| Unknown value | Content cannot be determined at the current stage | `(known after apply)` |
| `null` | Represents the absence of a value in that context | `description = null` |
| Sensitive value | Value marked sensitive and redacted in certain outputs | Known token that is redacted |

`null` is a value that Terraform knows clearly: the current value is absent. Unknown means Terraform does not yet know whether the final value will be a string, number, ID, or even `null`. Therefore, unknown must not be treated as null.

Sensitivity is also independent of knownness. A password may already be known at plan time, yet Terraform hides its content because it is marked `sensitive`. Conversely, a resource ID not yet created may be unknown even though it is not sensitive. Marking a value sensitive does not make it unknown, nor does it remove the value from state or plan files.

## Terraform Can Still Plan When Attributes Are Unknown

An important distinction when reviewing plans is **unknown attribute values** versus **undetermined instance structure**. Terraform can keep an unknown value in a resource argument and still know which instances need to be created. Conversely, certain expressions determining instance count or identity must be known beforehand so Terraform can construct addresses and the dependency graph.

### `count` Requires a Known Number

`count` determines how many instances will be created. Therefore, the `count` value must be an integer known at planning time.

Unsuitable example if the number of subnets is only known after creating a VPC:

```hcl
resource "aws_instance" "worker" {
  count = length(aws_subnet.private[*].id)

  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

If Terraform does not yet know the number of elements in the collection, it cannot determine how many addresses to create such as `aws_instance.worker[0]`, `[1]`, or `[2]`. The plan may then fail because `count` is undetermined.

If the count is a known input, use a variable:

```hcl
variable "worker_count" {
  type    = number
  default = 2
}

resource "aws_instance" "worker" {
  count         = var.worker_count
  ami           = var.ami_id
  instance_type = "t3.micro"
}
```

### `for_each` Requires Known Keys

For a map `for_each`, Terraform must know the keys to determine each instance's address. Map values can be unknown as long as the keys are known. For a set `for_each`, each element is itself a key, so elements must be known beforehand.

Valid example with known key structure where values can be unknown:

```hcl
resource "aws_vpc" "this" {
  for_each = toset(["app", "data"])

  cidr_block = each.key == "app" ? "10.160.0.0/16" : "10.170.0.0/16"
}

locals {
  vpc_ids = {
    app  = aws_vpc.this["app"].id
    data = aws_vpc.this["data"].id
  }
}

resource "aws_subnet" "this" {
  for_each = local.vpc_ids

  vpc_id     = each.value
  cidr_block = each.key == "app" ? "10.160.1.0/24" : "10.170.1.0/24"
}
```

The `local.vpc_ids` map has keys `app` and `data` known beforehand, even though the corresponding ID values may be unknown. Terraform can identify the two subnet instances and their addresses; the `vpc_id` values will be populated after the VPCs are created.

Conversely, if unallocated VPC IDs are used as `for_each` keys, Terraform cannot determine instance identities:

```hcl
# Unsuitable if the VPCs are being created in the same plan
resource "aws_subnet" "this" {
  for_each = toset([
    aws_vpc.this["app"].id,
    aws_vpc.this["data"].id
  ])

  vpc_id     = each.key
  cidr_block = "10.160.1.0/24"
}
```

In this case, the set elements are the instance keys and are unknown. Use logical keys known from inputs, and keep provider-assigned IDs in attribute values.

## Conditions and Validations May Be Evaluated at Different Times

Terraform can evaluate certain conditions directly during plan if inputs are known. If a condition depends on a value only available after apply, evaluation may be deferred.

For example, a precondition checking a known input:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    precondition {
      condition     = var.instance_type != ""
      error_message = "instance_type cannot be empty."
    }
  }
}
```

If `instance_type` is an empty string, Terraform can detect the failed condition right during plan. If a precondition depends on an unknown attribute, Terraform cannot conclude yet and may wait until apply to evaluate it.

A postcondition typically checks results after a resource or data source is read or created. If the condition needs an attribute assigned by the provider after apply, the outcome can only be determined once the operation completes:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    postcondition {
      condition     = self.id != ""
      error_message = "Provider must return a valid instance ID."
    }
  }
}
```

Validation checks do not turn an unknown value into a known value before the provider returns a result. They only establish a condition Terraform must verify at the stage when sufficient data is available.

## Inference Limits of `terraform plan`

A plan is very useful for previewing impact, but it can only infer based on information Terraform receives during that planning run. Keep several limits in mind:

### A Plan Cannot Foresee Every API Outcome

The provider can determine actions based on schemas and planning logic, but IDs, addresses, or final results usually appear only after calling the API. The API may return errors, reject operations, or return unexpected data due to changing platform conditions.

### External Data May Change After the Plan

A data source read during plan may return an AMI, version, or configuration existing at query time. The external system may change afterward. A saved plan reflects data at planning time; there is no guarantee related systems will remain unchanged until apply.

### A Plan Does Not Prove the Application Will Be Healthy

Terraform can successfully create virtual machines, networks, or load balancers, yet this does not prove the application inside starts properly, connects to the database, or handles load. Health checks, integration tests, and post-deployment observability belong to operational and CI/CD workflows.

### A Plan Does Not Know Changes Occurring After Refresh

Terraform typically refreshes resources during plan. If another person or system modifies a resource after that refresh, actual state may diverge from the information used to plan. During apply, the operation may fail or yield unexpected results. Avoid having multiple systems modify the same resource without a coordination process.

### A Plan May Lack Full Context If Refresh Is Explicitly Disabled

The `-refresh=false` option skips refreshing state from remote objects during planning. This can base the plan on stale state and miss drift. Use it only when you understand the impact and have a specific operational reason; do not treat the result as a complete description of actual state.

### Apply Can Still Fail

A successful plan means Terraform produced a valid plan based on available information, not a guarantee that operations will succeed. Quotas, permissions, naming limits, eventual consistency, service outages, or out-of-band changes can cause the provider to return errors during apply.

## Reading `known after apply` in Plan Review

When you see `(known after apply)`, neither automatically treat it as an error nor approve it without inspection. Identify the origin and impact of the unknown:

1. **Find the source attribute:** is it an ID, ARN, IP, endpoint, or data source result?
2. **Determine the cause:** is a new resource being created, does the provider only return the value after apply, or is a data source deferred?
3. **Trace propagation:** does the unknown affect locals, outputs, other resource attributes, or conditions?
4. **Verify instance addresses:** are `count` and `for_each` keys known beforehand? If not, Terraform may fail to plan.
5. **Assess impact:** is the unknown confined to attributes populated by the provider after apply, or could it alter resource counts/identities?
6. **Review external risks:** are there quotas, permissions, dynamic data, or runtime dependencies that cannot be verified by the plan?
7. **Make a controlled decision:** if the plan meets the goal and risks are understood, save the plan for review/approval; otherwise, supply additional inputs or split deployment stages.

For example, an `instance_id` output is unknown, yet the resource instance is determined and the plan only creates one requested VM. This is usually normal. Conversely, if Terraform does not know `for_each` keys because keys are taken from IDs of resources not yet created, that is a structural plan issue to fix before apply.

## Saved Plans and the Apply Workflow

In CI/CD or approval-gated environments, you can generate a saved plan:

```bash
terraform init
terraform validate
terraform plan -out=tfplan
```

Reviewers inspect create, update, replace, and destroy actions, unknown values, and limits that cannot be verified before execution. After approval, the pipeline applies that exact plan:

```bash
terraform apply tfplan
```

A saved plan preserves decisions and known/unknown values at plan time. When apply succeeds, Terraform executes operations along the graph, receives data from the provider, and resolves unknown values. If state has changed or the plan is no longer valid, Terraform may reject applying it; generate and re-review a new plan.

Plan files can contain sensitive information, including values redacted in terminal output. Protect the file like state: restrict access permissions, do not commit it to Git, do not send it over public channels, and set appropriate retention limits.

After apply, verify outcomes across multiple layers:

- Read outputs and state to confirm provider values were recorded.
- Inspect resources on the platform using appropriate tools or APIs.
- Run application health checks and integration tests.
- Check logs, metrics, and alerts to detect runtime errors.
- Monitor drift in subsequent plans and investigate out-of-band changes.

## Quick Decision Table

| Scenario | Can Terraform Know in Advance During Plan? | How to Handle During Review |
|---|---|---|
| Input variable already supplied | Usually yes | Verify value and variable source |
| New resource ID | Usually unknown | Confirm resource and dependencies are properly defined |
| Output attribute of a new resource | Usually unknown | Wait for apply; check where the output is consumed |
| Data source with known inputs and no pending wait | Usually readable during plan | Check returned data and query stability |
| Data source depending on changing resource | May be unknown until apply | Confirm dependency is intentional and check downstream impact |
| `count` based on an unknown count | Cannot determine instances | Convert count to a known input or split stages |
| `for_each` map with known keys, unknown values | Can determine instances | Keep keys stable; unknowns stay inside attributes |
| `for_each` set with unknown elements | Cannot determine keys | Use logical keys known beforehand |
| Existing sensitive value | Value may be known but redacted | Protect state/plan; do not confuse redaction with unknown |
| Whether the app will be healthy after deployment | Plan cannot prove this | Run health checks and post-apply tests |

## Common Misconceptions

**Treating every `(known after apply)` as an error.** Unknown is a valid state when a provider only returns values after an operation. Check whether the unknown is in a regular attribute or in a position determining instance count/addresses.

**Treating unknown like null.** Unknown may become a concrete value after apply; `null` represents a known absence. The two states behave differently in expressions and resource arguments.

**Assuming sensitive means unknown.** Sensitive only masks values in certain outputs. A value may already be known while still being redacted.

**Using unknown IDs as `for_each` keys.** Terraform needs keys to determine instance addresses before apply. Use logical keys from known inputs and keep provider-assigned IDs in values.

**Assuming a successful plan guarantees a successful apply.** A plan cannot guarantee quotas, permissions, API state, or external services will not change. Monitor apply outcomes and verify runtime behavior.

**Assuming outputs must have concrete values during plan.** Outputs referencing new resources may remain unknown until apply. This does not mean the output is misconfigured.

**Ignoring the impact of deferred data sources.** When a data source is only read after apply, dependent resources and outputs may also become unknown. Confirm the dependency is necessary and avoid overly broad `depends_on`.

## Conclusion

`(known after apply)` indicates that Terraform cannot yet determine a value during the plan phase, usually because the provider only returns the result after creating or updating a resource, or a data source must wait on a dependency. Terraform can still plan when attributes are unknown as long as it knows the instance structure and addresses. Conversely, `count` needs a known count and `for_each` needs known keys; unknowns in those positions can prevent the plan from being built. During review, trace the source of unknowns, distinguish them from `null` and sensitive values, evaluate external data limits, then apply the approved saved plan and verify runtime post-deployment. A plan helps predict changes from current information, though it is not an absolute guarantee of execution outcomes.
