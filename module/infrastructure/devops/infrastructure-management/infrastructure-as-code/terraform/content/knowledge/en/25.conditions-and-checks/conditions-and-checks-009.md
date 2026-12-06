# Avoiding Duplicate Checks or Creating Unnecessary Dependencies

Terraform provides multiple layers of conditions and checks: variable validation, preconditions, postconditions, check blocks, tests, and CI policies. They serve different purposes. Placing the same rule in multiple places easily leads to conflicting error messages and leaves operators unsure which source is authoritative. Using `depends_on` to force ordering when HCL references already express the relationship makes the dependency graph wider and more conservative than necessary.

Good design starts by identifying what needs to be checked, when it should be checked, and which system owns it. Each invariant should have one primary check location; dependencies should be expressed through real data flow so Terraform can build the graph automatically.

## 1. Learning Objectives

After this lesson, learners can:

- Distinguish variable validation, preconditions, postconditions, and check blocks.
- Choose a check layer based on input data, pre-action assumptions, provider results, or operational status.
- Avoid repeating the same invariant across multiple layers without reason.
- Understand conditions with unknown values and when Terraform can evaluate assertions.
- Distinguish operation-blocking assertions from warning-only check assertions.
- Recognize which HCL references already create implicit dependencies.
- Use `depends_on` only when a real dependency exists that cannot be expressed via references.
- Avoid overly broad dependencies at the module and data source level.
- Organize locals, outputs, and module inputs to reuse data instead of duplicating queries or checks.
- Use `terraform graph`, plans, and tests to inspect dependency graph quality.

## 2. Why Do Duplicate Checks and Redundant Dependencies Cause Problems?

### 2.1. Duplicate Checks Obscure the Source of Truth

Suppose the rule that `environment` accepts only `dev`, `staging`, or `prod` is checked in variable validation, preconditions on several resources, and a check block. When the rule changes, the team must update multiple places and might miss an outdated assertion.

Common consequences:

- Multiple different error messages for the same input.
- The rule in one place is updated while another place still enforces old limits.
- Plan/apply runs unnecessary extra assertions.
- Reviewers struggle to identify which condition is the mandatory requirement.
- Modules become coupled to implementation details rather than clear contracts.

### 2.2. Redundant Dependencies Make Plans Conservative

Terraform infers dependencies automatically when an expression references another resource's output or attribute. Adding `depends_on` to every resource or module forces Terraform to wait on more components, defers data source reads, and turns more values into unknowns until apply.

This can lead to:

- Plans displaying more `(known after apply)` values.
- Data sources being deferred even when inputs could be known at plan time.
- Consumer modules depending on the entire producer module instead of just the needed output.
- Dependency graphs becoming hard to read and hard to debug for cycles.
- Independent changes being needlessly serialized.

### 2.3. Design Principles

For every condition, answer three questions: what data does the condition check, when can that data be known, and on failure should it halt the operation or just warn? For every dependency, ask which value from the upstream node is actually used by the downstream node.

## 3. Choosing the Right Check Layer

| Mechanism | Checks What? | Timing | On Failure |
|---|---|---|---|
| Variable validation | Does input have right type, format, and domain? | When Terraform evaluates inputs | Halts with validation error |
| Preconditions | Do assumptions hold before creating/updating a resource or publishing an output? | Before the related action | Halts the related operation |
| Postconditions | Do provider/resource results after reading or creation meet requirements? | After results arrive | Reports error and may block downstream |
| `check` block | Is an operational or observational condition being met? | End of plan/apply once assertion can evaluate | Warning; does not automatically block apply |
| `terraform test` | Does the configuration/module meet defined test cases? | During test workflow | Test fails |
| Policy as code | Do changes comply with organization policies? | In CI or policy workflow | Depends on policy enforcement |

Do not use one layer for everything. Place assertions where sufficient data exists and the semantics match.

## 4. Variable Validation: Checking the Input Contract

### 4.1. Use for Input Rules

Variable validation suits formats, value ranges, choice lists, and structures of data passed by callers.

```hcl
variable "environment" {
  description = "Deployment environment"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging, or prod."
  }
}

variable "instance_count" {
  description = "Instance count"
  type        = number

  validation {
    condition     = var.instance_count >= 1 && var.instance_count <= 20
    error_message = "instance_count must be between 1 and 20."
  }
}
```

Rules sit right at the input, so callers receive feedback close to where they supply data.

### 4.2. Avoid Repeating Validation on Every Resource

Do not repeat `contains(["dev", "staging", "prod"], var.environment)` inside every resource's precondition if it is purely an input validity rule. Place it once in variable validation.

Resource preconditions should be reserved for assumptions tied to a resource's action or context, such as requiring logging to be enabled in production before creating a resource group.

### 4.3. Validation Across Multiple Inputs

Starting in Terraform 1.9, variable validation can reference other objects in the configuration, including other input variables. This allows checking relationships between two inputs at the contract layer when appropriate.

```hcl
variable "min_size" {
  type = number
}

variable "max_size" {
  type = number

  validation {
    condition     = var.max_size >= var.min_size
    error_message = "max_size must be greater than or equal to min_size."
  }
}
```

For modules supporting Terraform prior to 1.9, do not assume cross-variable validation works. Place the condition in a resource precondition or require an appropriate minimum CLI version. Declare `required_version` accordingly in the module.

### 4.4. Do Not Use Validation to Check Remote State

Variable validation is not the place to confirm whether a resource already exists, an endpoint is healthy, or a policy has been applied in the cloud. Those conditions require data sources, preconditions/postconditions, or checks suited to provider data.

## 5. Preconditions: Checking Assumptions Before an Action

### 5.1. When to Use?

Preconditions fit when a resource or output is valid only if a contextual assumption is satisfied. The assertion lives close to the action it guards.

```hcl
variable "environment" {
  type = string
}

variable "enable_flow_logs" {
  type    = bool
  default = false
}

resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr

  lifecycle {
    precondition {
      condition     = var.environment != "prod" || var.enable_flow_logs
      error_message = "prod environment must enable VPC flow logs."
    }
  }
}
```

This condition does not duplicate `environment` format rules; it checks a specific deployment requirement: if production, flow logs must be enabled.

The precondition here only checks the input declaring the choice to enable flow logs. The module still must use `var.enable_flow_logs` to configure the corresponding flow log resource; this assertion itself does not create flow logs and does not prove the logging service is working.

### 5.2. Preconditions in Outputs

Outputs can use preconditions to ensure published values satisfy the contract:

```hcl
output "application_endpoint" {
  value = aws_lb.application.dns_name

  precondition {
    condition     = var.publish_endpoint
    error_message = "Only publish endpoint when publish_endpoint is enabled."
  }
}
```

The condition sits on the output because it controls publishing the value. If the condition is actually an input rule, place it in variable validation instead of duplicating it on outputs.

### 5.3. Preconditions Can Depend on Unknown Values

Some values are only known after a provider creates a resource or reads a data source. When a condition cannot yet be computed during plan, Terraform can defer evaluation until the value becomes known.

Do not force every assertion into a precondition solely to surface errors early. Pick the right layer and understand that unknown values may cause checks to evaluate later.

## 6. Postconditions: Checking Results After the Provider

### 6.1. Checking Returned Attributes

Postconditions fit when you need to confirm a resource or data source returned results meeting requirements after being read or created.

```hcl
data "aws_ami" "approved" {
  most_recent = true
  owners      = ["self"]

  filter {
    name   = "tag:Approved"
    values = ["true"]
  }

  lifecycle {
    postcondition {
      condition     = self.architecture == "x86_64"
      error_message = "Selected AMI must use the x86_64 architecture."
    }
  }
}
```

The assertion checks the result returned by the data source. If the module only needed to check an `architecture` input passed by the caller, variable validation would fit better.

### 6.2. Postconditions Can Protect Downstream

When a resource/data source postcondition fails, Terraform reports an error and does not proceed with downstream operations depending on the unsatisfactory result.

This suits invariants on real results, such as ensuring an image belongs to an approved owner or a returned endpoint meets a mandatory requirement.

### 6.3. Do Not Repeat the Same Condition in Precondition and Postcondition

Preconditions check assumptions before an action; postconditions check results after an action. Use both only if they represent two genuinely distinct invariants.

For example: a precondition confirms the input requests encryption to be enabled; a postcondition confirms the resource after creation actually returns the matching encryption attribute. These are two control layers with different purposes, not two copies of the same expression.

## 7. Check Blocks: Monitoring and Warning

### 7.1. Checks Are Not Hard Gates

The `check` block was introduced in Terraform 1.5. It contains one or more `assert` blocks to evaluate conditions about system state or operation. If an assertion fails, Terraform emits a warning while continuing plan/apply operations.

Therefore, checks fit observational and health signals that should not automatically block deployments. If a violation must halt resource creation, use variable validation, preconditions, postconditions, or appropriate policy enforcement.

### 7.2. Example Checking a Health Endpoint

```hcl
check "application_health" {
  data "http" "health" {
    url = var.health_endpoint
  }

  assert {
    condition     = data.http.health.status_code == 200
    error_message = "Application health endpoint did not return HTTP 200."
  }
}
```

The example requires declaring and configuring the corresponding HTTP provider. The check evaluates the endpoint as an operational signal; a failed assertion emits a warning rather than acting as an authorization mechanism or hard gate.

### 7.3. Do Not Use Checks to Repeat Variable Validation

There is no need for a check block to repeat that `environment` accepts only three values if variable validation already handles it. Check blocks should evaluate conditions meaningful at operational time, such as whether an endpoint responds or an external service remains reachable.

### 7.4. Checks Can Generate Extra Queries

Data blocks inside checks can call providers/data sources to gather signals. Avoid creating multiple duplicate checks querying the same endpoint or reading the same resource when one fetch can be reused.

Only create checks when results add operational insight. If nobody monitors an assertion or takes action on it, the check adds time and complexity without delivering value.

## 8. Using the Right Check Layer: A Combined Example

Suppose a module creates a VPC for an application. There are four requirements:

1. `environment` must be one of three supported values.
2. Production must enable flow logs.
3. The VPC CIDR returned by the provider must match the configured CIDR.
4. An external monitoring endpoint must respond with HTTP 200.

They can be placed at different layers:

| Requirement | Appropriate Layer | Reason |
|---|---|---|
| Environment belongs to allowed set | Variable validation | Input rule |
| Production must enable flow logs | Resource precondition | Assumption before creating resource |
| Actual CIDR from provider matches config | Resource postcondition | Checking provider result |
| Monitoring endpoint returns HTTP 200 | Check block | Health signal, warning only |

There is no need to repeat all four conditions across all four layers. Each invariant has one primary location matching the timing and data required.

## 9. Distinguishing Checks from Tests and Policies

### 9.1. Terraform Test

`terraform test` runs test cases described in `.tftest.hcl` files. Tests fit verifying module behavior, valid/invalid inputs, outputs, and resource plans against fixtures.

```hcl
variable "environment" {
  type = string
}

output "environment" {
  value = var.environment
}

test {
  name = "valid_environment"

  run "accepts_staging" {
    command = plan

    variables {
      environment = "staging"
    }

    assert {
      condition     = output.environment == "staging"
      error_message = "Output environment must preserve staging value."
    }
  }
}
```

The example illustrates structure; real tests must declare all relevant variables and modules/resources. Tests do not replace runtime guardrails in deployed configurations.

### 9.2. Policy as Code

Organization rules such as forbidding public storage, requiring encryption, or restricting regions can be checked by a policy engine in CI or compatible Terraform Cloud/HCP Terraform workflows.

Do not embed entire organization policies into repeated identical preconditions across every resource. Use a centralized policy layer when rules span multiple modules or repositories.

### 9.3. Choosing Check Locations by Scope

| Rule Scope | Usually Fits Best |
|---|---|
| Single module input | Variable validation |
| Specific resource or output | Precondition/postcondition |
| Health or operational signals | Check block/monitoring |
| Module behavior across cases | Terraform test |
| Organization-wide policy | Policy as code in CI/platform |

## 10. Dependency Graph: Terraform Infers Relationships from References

### 10.1. Implicit Dependencies

When one resource uses an attribute of another resource, Terraform automatically creates a dependency in the graph.

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = var.subnet_cidr
}
```

`aws_subnet.application` references `aws_vpc.main.id`, so Terraform knows the VPC must be created before the subnet and can read the required ID.

There is no need to add `depends_on = [aws_vpc.main]` in this example. The attribute reference already expresses the dependency accurately.

### 10.2. Referencing Module Outputs

```hcl
module "network" {
  source = "./modules/network"
}

module "application" {
  source = "./modules/application"

  subnet_ids = module.network.private_subnet_ids
}
```

The application module depends on the `private_subnet_ids` output of the network module. Terraform infers the dependency from the output reference; do not add `depends_on = [module.network]` merely to ensure network runs first.

### 10.3. Dependencies Are Data Relationships, Not File Order

Terraform does not execute resources in the order they appear in files. `.tf` files in the root module are merged into one configuration and the graph is built from references and explicit dependencies.

Reordering blocks or files is generally not how deployment order is controlled. Express the output data that the downstream resource actually needs.

## 11. When Is depends_on Needed?

### 11.1. Hidden Dependencies That Cannot Be Expressed by Attributes

`depends_on` is appropriate when a real ordering relationship exists yet the downstream resource does not directly reference an attribute from the upstream resource.

For example, a deployment system needs a policy attachment to finish before an external task uses the role, yet the consumer resource's configuration API has no argument referencing the attachment. In that case, the dependency may need to be declared explicitly.

```hcl
resource "aws_iam_role" "application" {
  name               = "orders-application"
  assume_role_policy = data.aws_iam_policy_document.assume_role.json
}

resource "aws_iam_role_policy_attachment" "application" {
  role       = aws_iam_role.application.name
  policy_arn = var.application_policy_arn
}

resource "terraform_data" "post_role_setup" {
  input = aws_iam_role.application.arn

  depends_on = [
    aws_iam_role_policy_attachment.application,
  ]
}
```

The example uses `terraform_data` to illustrate a step needing to wait for the attachment even though its input only references the role ARN. In a real module, keep this dependency only if the subsequent step genuinely requires the policy to be attached first; if there is no actual dependent operation or condition, omit the orchestration resource.

### 11.2. Use the Narrowest depends_on

Declare the dependency on the exact resource that must be awaited rather than adding it to an entire module or unrelated resources. The broader the scope, the more conservative Terraform must be when planning.

### 11.3. Do Not Add depends_on When a Reference Exists

Unnecessary example:

```hcl
resource "aws_subnet" "application" {
  vpc_id = aws_vpc.main.id

  depends_on = [aws_vpc.main]
}
```

`vpc_id` already creates an implicit dependency. `depends_on` here duplicates the same relationship and adds no new information.

## 12. Avoiding Overly Broad Module-Level depends_on

### 12.1. Module-Level depends_on

You can declare `depends_on` on a module block, but doing so creates a dependency between the consumer module and the entire target module. If the consumer only needs one output, referencing that output usually describes the relationship more precisely.

Avoid:

```hcl
module "application" {
  source = "./modules/application"

  subnet_ids = module.network.private_subnet_ids

  depends_on = [module.network]
}
```

In this example, `subnet_ids` already references the network module's output. The module-level dependency is redundant.

### 12.2. Consequences of Broad Module Dependencies

When a consumer module depends on an entire producer module, Terraform may defer data source reads and value evaluations until apply. This makes plans less specific and can cause unnecessary cascading changes.

### 12.3. Using Interfaces to Express Exact Dependencies

Design modules with specific inputs/outputs:

- Producers export the exact IDs or endpoints consumers need.
- Consumers accept those values through input variables.
- Terraform infers dependencies automatically from output references.
- Add explicit dependencies only for remaining hidden relationships.

## 13. Data Sources and Read Timing

### 13.1. Data Sources Can Be Read During Plan

When a data source's arguments are known and it has no dependency forcing it to wait on a changing resource, Terraform can normally read the data source during plan.

```hcl
data "aws_caller_identity" "current" {}

data "aws_region" "current" {}

locals {
  account_id = data.aws_caller_identity.current.account_id
  region     = data.aws_region.current.name
}
```

These data sources supply information usable in multiple places across the root module without repeating the same query or adding depends_on for each consumer.

### 13.2. Explicit Dependencies Can Defer Data Reads

If a data source is declared to depend on a resource that will change in the same apply, Terraform may have to defer reading until apply. The data source values can then be unknown during plan.

Only add `depends_on` to a data source if the read result genuinely depends on changes to the upstream resource. Do not use it as a trick to force Terraform to re-read every data source on every apply.

### 13.3. Using One Data Source in Multiple Places

When multiple resources need the same account ID, region, or identical lookup information, declare one data source in an appropriate scope and reference its result via locals or directly.

Do not copy the same data block into many modules if the data can be passed through a clear interface from the root module. However, avoid turning one module into a dumping ground for unrelated lookups; place data sources near the domain owning the data.

## 14. Locals Help Reuse Expressions Without Creating Fake Dependencies

### 14.1. Centralizing Derived Values

```hcl
locals {
  common_tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
  }

  is_production = var.environment == "prod"
}
```

Resources can use `local.common_tags` and `local.is_production` to avoid repeating expressions. A local value is not a resource and makes no API calls; it is a way to name expressions inside the configuration.

### 14.2. Do Not Repeat the Same Condition on Every Resource

If multiple resources need the same derived value, use a local. If it is an input contract, keep validation on the variable. If it is a mandatory condition for a specific resource, place a precondition on that resource.

Do not create identical preconditions everywhere simply because multiple resources share a local; determine which action the condition actually protects and place it at the appropriate scope.

## 15. Avoiding Dependency Cycles

### 15.1. Direct Dependency Cycles

Logical example:

```text
Resource A needs output from Resource B
Resource B needs output from Resource A
```

Terraform cannot order creating these two resources if each requires the other first. Adding `depends_on` does not break a cycle; it only makes the dependency more explicit while the graph remains cyclic.

### 15.2. Breaking Cycles

- Extract shared baseline values into inputs supplied from the root module.
- Create an independent bootstrap resource before both components.
- Move part of the configuration to a later deployment phase.
- Design outputs so they do not depend back on consumers.
- Combine tightly coupled initialization resources into the same module/state if appropriate.

### 15.3. Do Not Use depends_on to Replace Data Design

The dependency graph reflects relationships needed to create and update resources. If you cannot describe the data to pass, revisit the module interface or resource lifecycle instead of adding more explicit ordering.

## 16. Reading and Inspecting the Dependency Graph

### 16.1. Viewing the Graph

```bash
terraform graph
```

The command outputs a DOT-format graph representation. Graphviz can render it into an image when analyzing large configurations.

### 16.2. Looking for Abnormal Signs

- One module having too many dependent nodes solely because of a broad `depends_on`.
- Data sources deferred even though their arguments do not wait on new resources.
- Independent resources chained together without reason.
- Dependency cycles or long chains that are hard to explain.
- A consumer depending on an entire producer module despite using only one output.

### 16.3. Combining Graph with Plan

The graph shows dependency relationships, while the plan shows the actions Terraform intends to take. Use both when investigating why a resource is deferred, why values are unknown, or why one change pulls in many nodes.

Do not try to shrink the graph at all costs. A genuinely required dependency must be preserved, even if the graph becomes longer.

## 17. Comprehensive Example: Right Check Layer and Minimal Dependencies

The following root module example illustrates input validation, preconditions, output references, and implicit dependencies:

```hcl
variable "environment" {
  description = "Deployment environment"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging, or prod."
  }
}

variable "vpc_cidr" {
  type = string

  validation {
    condition     = can(cidrhost(var.vpc_cidr, 0))
    error_message = "vpc_cidr must be a valid CIDR."
  }
}

variable "subnet_cidr" {
  type = string
}

variable "enable_flow_logs" {
  type    = bool
  default = false
}

resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr

  lifecycle {
    precondition {
      condition     = var.environment != "prod" || var.enable_flow_logs
      error_message = "Production must enable flow logs."
    }

    postcondition {
      condition     = self.cidr_block == var.vpc_cidr
      error_message = "VPC CIDR returned by provider does not match input."
    }
  }
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.main.id
  cidr_block = var.subnet_cidr
}

output "vpc_id" {
  description = "ID of the created VPC"
  value       = aws_vpc.main.id
}

output "subnet_id" {
  description = "Application subnet ID"
  value       = aws_subnet.application.id
}
```

In the example:

- Variable validation checks environment and input CIDR.
- Precondition checks the production-specific requirement.
- Postcondition verifies the provider result.
- Subnet references `aws_vpc.main.id`, so the dependency is inferred by Terraform.
- No `depends_on` is needed on the subnet or outputs.

The example only illustrates condition placement. In a real deployment module, add the flow log resource and destination configuration; the precondition only verifies that the `enable_flow_logs` input is enabled in production.

If you need to monitor a health endpoint after deployment, add a separate check block for that signal; do not copy input validations into the check.

## 18. Process for Auditing Conditions and Dependencies

1. List each invariant and the data it needs.
2. Classify the invariant as input, pre-action assumption, provider result, or operational signal.
3. Place each invariant at the appropriate layer and pick one primary location as the source of truth.
4. Remove duplicate assertions that add no new timing or semantics.
5. Check whether HCL references already express the required data dependencies.
6. Add `depends_on` only when a hidden relationship exists that cannot be expressed via argument/output references.
7. Narrow dependencies to the exact resource or module that must be awaited.
8. Review whether any data sources are unnecessarily deferred.
9. Run fmt, validate, test, and plan in an appropriate environment.
10. Use `terraform graph` when investigating complex relationships.
11. Read the plan to confirm values are not unexpectedly unknown or actions deferred.
12. Document the reason for explicit dependencies and operational assertions.

## 19. Common Mistakes

| Mistake | Consequence | How to Improve |
|---|---|---|
| Repeating input validation on many resources | Multiple errors and rules easily diverge | Keep contracts in variable validation |
| Using check block for conditions that must block apply | Failed assertion only emits a warning | Use validation, pre/postconditions, or policy enforcement |
| Using precondition to check post-deploy health | Checked at the wrong time | Use postcondition or appropriate check/monitoring |
| Using postcondition to check simple inputs | Condition evaluated too late | Move to variable validation |
| Adding depends_on despite referencing attributes | Redundant dependency | Rely on implicit dependencies |
| Overly broad module-level depends_on | Data reads deferred and plans less specific | Pass specific outputs and narrow dependencies |
| Using depends_on to fix a dependency cycle | Graph stays cyclic | Redesign inputs/outputs or bootstrap sequence |
| Repeating the same data source in multiple places | Extra API calls and harder management | Place lookup in one appropriate place and reuse outputs |
| Using try/can to mask all errors | Bad inputs can silently fall back | Use only for intentional optional/normalization cases |
| Failing to inspect graph when plans show many unknowns | Broad dependencies go unnoticed | Combine graph, plan, and data source timing |

## 20. Review Checklist

- [ ] Every invariant is clearly classified as input, precondition, postcondition, check, test, or policy.
- [ ] Input constraints sit in variable validation when appropriate.
- [ ] Preconditions guard pre-action assumptions.
- [ ] Postconditions verify actual provider results.
- [ ] Check blocks are used only for signals suited to warning semantics.
- [ ] Same assertions are not duplicated across layers without a clear reason.
- [ ] Error messages state the condition and how to fix it.
- [ ] Behavior with unknown values has been considered.
- [ ] Resource references create the needed implicit dependencies.
- [ ] No `depends_on` is added when arguments already reference the resource/output.
- [ ] Explicit `depends_on` has a reason and narrow scope.
- [ ] Consumer modules depend on needed outputs, not entire modules unnecessarily.
- [ ] Data sources are read at the right time.
- [ ] No dependency cycles exist.
- [ ] Plans and graphs have no unexplained dependency chains or unknowns.
- [ ] Tests/policies are placed at layers matching rule scope.

## 21. Self-Assessment Questions

1. How does variable validation differ from preconditions in data and check timing?
2. When should a postcondition be used instead of variable validation?
3. Why is a failed check assertion different from a failed precondition?
4. Should one invariant be repeated across variable validation, precondition, and check block? Why or why not?
5. From what kinds of references does Terraform create implicit dependencies?
6. When is `depends_on` genuinely necessary?
7. Why can module-level `depends_on` make plans conservative?
8. Under what circumstances can a data source be deferred until apply?
9. Why does adding `depends_on` not resolve a dependency cycle?
10. What issues can `terraform graph` help detect?
11. When should tests or policy as code be used instead of runtime conditions?
12. How do you maintain a single source of truth for each invariant?

Learners are ready to design conditions and dependencies when they can place each check at the right layer, distinguish blocking assertions from warnings, let Terraform infer relationships from real data, and declare explicit ordering only when genuinely needed.
