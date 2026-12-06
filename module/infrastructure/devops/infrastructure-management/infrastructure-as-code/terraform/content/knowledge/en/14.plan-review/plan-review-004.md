# Identifying Unexpected Changes Caused by Providers, Default Values, or Expressions

When running `terraform plan`, Terraform sometimes proposes changes even though the author only edited one small line, modified nothing in the resource, or thought the configuration remained unchanged. These differences can come from provider versions and schemas, default values applied when inputs are omitted, expressions computed from other data, or actual infrastructure state that changed outside Terraform.

To review a plan safely, trace each change back to the source that produced it. Do not rush to apply, add `ignore_changes`, or force replacement just because a plan has a diff. This lesson covers common sources of change, how to distinguish them, and an investigation workflow to determine the required action.

## 1. Learning Objectives

After this lesson, learners can:

- Explain why a plan can change even when a resource block is nearly untouched.
- Identify the effects of provider versions, provider schemas, provider defaults, and API normalization.
- Distinguish between input variable defaults, optional object attribute defaults, and provider or target service defaults.
- Trace expressions through input variables, locals, functions, data sources, `count`, and `for_each`.
- Distinguish configuration changes, provider changes, and drift from actual infrastructure.
- Read `known after apply` attributes, `forces replacement`, and replace actions in a plan.
- Use the Terraform CLI to inspect expressions, providers, and saved plans.
- Propose controlled remediation before approving changes.

## 2. What Is the Plan Comparing?

Terraform builds a plan by combining multiple information sources:

1. **Current configuration:** `.tf` files, modules, input variables, locals, and expressions.
2. **Current state:** bindings between resource addresses and objects Terraform tracks.
3. **State from provider:** data the provider reads from the platform API and the schema describing resources.
4. **Input values:** variables from defaults, tfvars, environment variables, and command-line flags.
5. **Evaluation rules:** expressions, default values, computed attributes, and the dependency graph.

A plan is the result of evaluating these sources at runtime. Therefore, a diff does not necessarily mean someone just edited a resource block. The provider may read or normalize values differently than before; an input may receive a new default; a data source may return a different result; or actual state may have drifted.

### 2.1. Read Actions and Attributes Separately

During review, separate two questions:

- What does Terraform intend to do to the resource: create, update in-place, replace, or destroy?
- Which attribute triggers that action, and where does the new value come from?

Common symbols:

| Symbol | Action | What to Investigate |
|---|---|---|
| `+` | Create | Why did a new resource address appear? |
| `~` | Update in-place | Which attributes changed and what is the source of the value? |
| `-/+` | Destroy then create | Which attribute forces replacement? |
| `+/-` | Create then destroy | Can both run concurrently and shift traffic safely? |
| `-` | Destroy | Was the resource removed from configuration or did its address change? |
| `<=` | Read data source | Did query data change or become unknown? |

Do not draw conclusions solely from the `to add`, `to change`, and `to destroy` counts. Open each resource with a diff and read old values, new values, `forces replacement` comments, and `known after apply` values.

## 3. Unexpected Changes Caused by Providers

### 3.1. Provider Version Upgrades

A provider is a plugin that interprets resource schemas and calls platform APIs. When upgrading a provider version, the behavior for reading, planning, or updating resources can change even if `.tf` files did not change.

Changes that may appear after upgrading a provider:

- Schema adds, removes, or alters attributes.
- An attribute previously treated as computed now has a default value or different planning rules.
- Value comparison rules change because the provider updates data normalization logic.
- An attribute previously updated in-place may be marked as requiring replacement under the new schema.
- The provider begins reading a value from the API that the previous version did not store in state.
- A bug in the provider is fixed, causing an old diff to disappear or a new diff to appear.

For example, a provider version may alter how a resource configuration attribute is handled. After upgrading, the plan may report a field needing replacement or updating a value that was previously unmanaged.

Do not assume a provider upgrade is merely a security patch with no behavioral impact. Check the `.terraform.lock.hcl` diff, the provider changelog, and the resulting plan after upgrading.

### 3.2. Constraints and the Lock File

The `required_providers` block specifies the provider source and accepted version range:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
```

The `~> 5.0` constraint allows Terraform to select matching versions within that branch. `.terraform.lock.hcl` records the selected provider version along with checksums so subsequent `init` runs reuse that selection under matching conditions.

When running `terraform init -upgrade`, Terraform may select the newest provider version satisfying the constraint and update the lock file. If you do not intend to upgrade providers, avoid running `-upgrade` casually in pipelines or before reviewing plans.

Controlled upgrade workflow:

1. Check the current constraint in `required_providers`.
2. Identify the version currently pinned in `.terraform.lock.hcl`.
3. Read provider release notes and breaking changes across the target upgrade range.
4. Run the upgrade on a separate branch and review lock file changes.
5. Generate a plan with the target configuration and test environment.
6. Explain every new diff before merging or applying.

### 3.3. Provider Defaults and Provider-Level Configuration

A provider can apply defaults or shared rules across many resources. For example, a provider can configure a default region, shared tags, endpoints, retries, or authentication behavior. Changing provider configuration can affect many resources at once.

For example, the AWS provider supports `default_tags` to apply shared tags:

```hcl
provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      ManagedBy   = "Terraform"
      Environment = var.environment
    }
  }
}

resource "aws_s3_bucket" "artifacts" {
  bucket = var.artifacts_bucket_name

  tags = {
    Component = "build"
  }
}
```

When `var.environment` or the `default_tags` map changes, many resources using this provider may receive tag updates. This is a change originating from provider configuration, even though the resource blocks themselves did not change.

Provider aliases must also be checked. If a module or resource accidentally uses an alias pointing to a different account, project, subscription, or region, the plan may read a different set of resources or propose creating new ones instead of updating the expected object.

```hcl
provider "aws" {
  alias  = "shared"
  region = "ap-southeast-1"
}

module "network" {
  source = "./modules/network"

  providers = {
    aws = aws.shared
  }
}
```

When a plan shows surprisingly large changes, verify the actual provider configuration and alias used by the resource/module before inspecting individual attributes.

### 3.4. API Normalization and Values Read Back by the Provider

The target platform may normalize data after receiving configuration. For example, an API may:

- Return names or paths in a normalized form.
- Sort or deduplicate elements in a collection.
- Append metadata or computed values.
- Convert empty values into default values.
- Represent the same configuration differently from the input HCL.

Providers usually need to handle these differences to avoid perpetual diffs on every plan. If a provider's comparison logic or the API changes after an upgrade, the plan may show a diff even when configuration did not change.

When suspecting normalization, compare the value in the plan against the attribute read by the provider from the API, and check resource documentation and changelogs. Do not edit configuration solely to mimic an API-returned string if it is merely a normalized representation.

### 3.5. Computed Attributes and `known after apply`

Some attributes are generated by the provider or platform and cannot be known before a resource is created or updated. The plan may show:

```text
~ resource "example_service" "api" {
      name       = "orders-api"
    ~ endpoint   = "https://old.example.net" -> (known after apply)
      id         = "service-123"
  }
```

`known after apply` does not by itself prove an error. It indicates Terraform cannot determine the final value during the plan phase. However, check why the attribute became unknown: the resource is being replaced, an input depends on another resource, a data source is deferred, or the provider changed how it computes the value.

If a computed attribute is used as input to another resource, dependent resources may also show unknown values or cascading diffs. Trace the dependency graph backward to find the root change.

## 4. Changes Caused by Default Values

### 4.1. Input Variable Defaults

An input variable can have a `default`. When the caller does not supply a value, Terraform uses the declared default:

```hcl
variable "instance_type" {
  type        = string
  description = "Application VM instance type"
  default     = "t3.small"
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
}
```

If a variable was previously provided via `terraform.tfvars` but that file was renamed, omitted from the pipeline, or no longer passed with `-var-file`, Terraform may fall back to the default. The plan then shows the instance type changing even though the resource block did not change.

When an input value differs from expectations, inspect all variable sources: default, `TF_VAR_`, `terraform.tfvars`, `*.auto.tfvars`, `-var-file`, and `-var`. Higher-precedence sources override earlier ones.

### 4.2. Optional Object Attribute Defaults

Terraform supports optional object attributes in type constraints. Defaults can be declared directly on `optional` attributes to ensure an object has a consistent shape when a caller omits those fields:

```hcl
variable "application" {
  type = object({
    name          = string
    instance_type = optional(string, "t3.small")
    monitoring    = optional(bool, true)
  })
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.application.instance_type
}
```

When the caller omits `instance_type`, Terraform applies the default from the type declaration. If the team changes the default from `t3.small` to `t3.medium`, any configuration not overriding that attribute may produce a diff.

Optional object attribute defaults are supported in modern Terraform versions; ensure the module's `required_version` matches the syntax in use.

### 4.3. Provider or Target Service Defaults

Some resource attributes are omitted in HCL because the provider or API supplies a default. The final value may depend on the provider version, provider configuration, or service defaults.

General example:

```hcl
resource "example_database" "main" {
  name = "orders"
  # retention_days is not declared
}
```

If the provider previously let the API choose `retention_days` automatically, but a new version begins setting a specific value or reading back a different value, the plan may change. For attributes important to security, cost, or retention, consider declaring values explicitly rather than relying on implicit defaults.

### 4.4. Distinguishing Omitted, `null`, and Concrete Values

In Terraform, `null` represents the absence of a value for an argument or optional attribute; in many cases Terraform treats it like omitting the argument so the provider or API applies its default. However, exact behavior depends on the provider schema and resource rules.

```hcl
variable "retention_days" {
  type     = number
  default  = null
  nullable = true
}

resource "example_database" "main" {
  name           = "orders"
  retention_days = var.retention_days
}
```

Do not equate `null`, empty string `""`, number `0`, and an unprovided value. They can carry different meanings in expressions and provider schemas. When a default behaves unexpectedly, check both the input source and how `null` is passed through modules.

### 4.5. Default Changes Can Affect Multiple Environments

A changed default can impact all root modules that do not pass an override value. Before modifying a shared module's default, search for module call sites and identify which environments rely on that value.

For critical parameters, you can require callers to supply values explicitly by omitting the default, or use validation to restrict accepted values. This makes environment behavior clearer and prevents a single default change from silently altering multiple stacks.

## 5. Changes Caused by Expressions and Input Data

### 5.1. Local Values and Derived Expressions

A resource may receive values through locals rather than writing input variables directly. When an input or formula changes, multiple resources using that local can change together:

```hcl
variable "project" {
  type = string
}

variable "environment" {
  type = string
}

locals {
  normalized_project = lower(replace(trimspace(var.project), " ", "-"))
  name_prefix        = "${local.normalized_project}-${var.environment}"
}

resource "example_service" "api" {
  name = "${local.name_prefix}-api"
}
```

If `project` or `environment` changes, the resource name may change. If the name is an attribute that forces replacement or must be unique, the plan may propose recreating the resource.

When seeing diffs across multiple resources, look for shared locals or expressions referenced by those resources. A change to one input can propagate through multiple layers of locals and modules.

### 5.2. Map Merging Functions and Precedence

Functions like `merge`, `coalesce`, `lookup`, or conditional expressions can select different values when inputs change. With `merge`, later maps override duplicate keys from earlier maps:

```hcl
locals {
  base_tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
  }

  resource_tags = merge(
    local.base_tags,
    var.team_tags,
    { Component = "api" }
  )
}
```

If `var.team_tags` contains an `Environment` key, it can override the value in `base_tags`. When a key changes source, the plan may show tags changing across many resources.

When investigating, read the expression in exact argument order and identify which input supplies the final value. Do not look only at the final local while ignoring earlier maps or input variables.

### 5.3. Conditionals, `coalesce`, and `null`

A conditional expression can choose a different branch when a boolean changes. `coalesce` picks the first value that is neither null nor an empty string according to the function's rules. A small input change can cause multiple attributes to switch to fallback values:

```hcl
locals {
  selected_instance_type = coalesce(
    var.instance_type_override,
    var.environment == "prod" ? "t3.large" : "t3.small"
  )
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = local.selected_instance_type
}
```

When an expression's output changes, inspect each input's value and the selected conditional branch. `terraform console` is helpful for evaluating expressions against the current configuration context.

### 5.4. `count` and `for_each`

Expressions feeding `count` or `for_each` can cause resource instances to appear or disappear. Example:

```hcl
variable "enable_monitoring" {
  type    = bool
  default = false
}

resource "example_monitoring" "app" {
  count = var.enable_monitoring ? 1 : 0

  name = "application-monitoring"
}
```

When the variable changes from `false` to `true`, Terraform creates the instance; when reversed, Terraform proposes destroying it. Similarly, changing map keys used for `for_each` changes resource addresses.

Prefer stable, meaningful keys controlled by inputs. Do not build keys from computed values only known after apply if Terraform needs to identify instances during the plan stage.

### 5.5. Data Sources and Time-Varying Data

Data sources query data from the provider. Results can change when the platform changes, when filters match a different object, or when the provider reads a new value.

```hcl
data "aws_ami" "base" {
  most_recent = true

  owners = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-*-x86_64"]
  }
}

resource "aws_instance" "app" {
  ami           = data.aws_ami.base.id
  instance_type = var.instance_type
}
```

Because the query picks the newest AMI, the result can change when a new image matches the filter. If the AMI ID forces replacement, a new plan may propose recreating the instance even though the resource file did not change.

To reduce unexpected changes, consider pinning the AMI ID or using controlled filter criteria with a dedicated image update workflow. Only use `most_recent` when the team intentionally wants to pick up new images automatically.

### 5.6. Expressions Depending on Time or External Data

Functions that generate point-in-time values such as `timestamp()` or `uuid()` can produce different values across evaluations. Putting their results directly into a resource attribute expected to stay stable can cause the plan to repeatedly report changes.

```hcl
# Avoid using timestamp directly as a stable name
resource "example_object" "report" {
  name = "report-${timestamp()}"
}
```

For values that should remain stable, define clearly which event is allowed to change them and store that value deliberately. Do not use time or UUID functions just to create a difference on every plan run.

File-reading functions like `file` or `fileset` can also yield different results when file contents or file lists in the repository change. When a plan changes, check source data outside the expression as well.

## 6. Distinguishing Configuration Changes from Drift

Drift is the difference between actual infrastructure state and the state Terraform desires or has recorded. Drift can occur when an operator makes changes directly in the cloud console, another automated system updates the resource, or an external process modifies the object outside Terraform.

Common signs:

- A resource in the plan changes even though configuration and inputs did not change.
- The provider reads an actual value that differs from state.
- A tag, policy, size, or attribute was edited outside Terraform.
- A data source returns a new value because a shared resource changed.

Distinguish the sources by comparing:

| Change Source | Sign | How to Verify |
|---|---|---|
| Configuration/input | New value traces back to `.tf`, tfvars, environment variables, or CLI | Compare code diff and variable sources |
| Provider/schema/default | Diff appears after changing provider or provider config | Check lock file, provider config, and release notes |
| Drift/API | Configuration unchanged, but value read remotely by provider differs from state | Check refresh-only plan and inspect the platform |
| Data source | Queried value changed | Check filters, IDs, ordering, and source data |

### 6.1. Using Refresh-Only to Observe Drift

`terraform plan -refresh-only` plans state updates to match actual state without proposing infrastructure changes to match configuration:

```bash
terraform plan -refresh-only
```

This mode helps observe differences the provider detects when reading the API. If you need to record the new state into state, review carefully before running `terraform apply -refresh-only`.

Refresh-only is not a way to automatically fix drift. After recording actual state, a normal plan may continue proposing bringing the resource back to configuration, depending on desired policy.

### 6.2. Do Not Hide Drift Hastily with `ignore_changes`

`ignore_changes` can be useful when another system is assigned to manage certain attributes. However, using it just to make a plan diff disappear can mask real drift or lead to loss of configuration control.

Before ignoring an attribute, determine:

- Which system or team owns that attribute?
- Is the change outside Terraform accepted behavior?
- Does the attribute impact security, cost, or reliability?
- Is there a better way to align ownership or fix the source configuration?

Only ignore attributes with clear ownership documented in the module documentation.

## 7. Workflow for Tracing an Unexpected Change

### Step 1: Confirm the Right Environment

Check the root module directory, workspace, backend, account, subscription/project, region, and provider aliases. A plan run against the wrong environment can show many new or altered resources.

### Step 2: Identify the Resource and Action

Read the resource address, planned action, changed attributes, and `forces replacement` annotations. Record old values, new values, and related `known after apply` values.

### Step 3: Trace the New Value Back

For a changed attribute, follow the chain:

`resource argument → local/module input → variable or data source → tfvars/environment/CLI/provider`

Identify the final expression or data source producing the new value. If the attribute uses a default, determine whether the default resides in a variable, optional object attribute, provider, or target service.

### Step 4: Check Provider and Lock File

Compare the current provider version with the previous one, and check changes in `.terraform.lock.hcl`, constraints, and provider configuration. If changes started after an upgrade, read the release notes and check the relevant resource schema.

### Step 5: Distinguish Drift from Queried Data

If code and inputs did not change, inspect a refresh-only plan or check data sources. Determine whether the API returns a new value due to external changes, provider normalization, or query filters matching a different object.

### Step 6: Assess Impact

Check replacements, downtime, data, quotas, IP/DNS addresses, tags, policies, access permissions, and dependent resources. If the diff cannot be explained, do not approve apply yet.

### Step 7: Choose an Intentional Fix

You may need to declare values explicitly, fix inputs, stabilize expressions, pin the provider, update data source filters, accept drift, transfer ownership, or address a provider bug. Choose the approach based on the true root cause of the diff.

## 8. Investigation Tools

### 8.1. Evaluating Expressions with `terraform console`

`terraform console` lets you evaluate expressions within the initialized configuration context:

```bash
terraform console
```

You can test expressions such as:

```hcl
local.name_prefix
merge(local.base_tags, var.extra_tags)
var.environment == "prod" ? "large" : "small"
data.aws_ami.base.id
```

The console is helpful for confirming values of locals, conditionals, merges, or data sources used by the current configuration. Do not print sensitive values to terminals or shared logs.

### 8.2. Checking Required Providers

```bash
terraform providers
```

This command displays providers required by the configuration and modules. Use it to see which module brings a provider into the dependency graph when configurations are complex.

You can inspect installed provider schemas in JSON format:

```bash
terraform providers schema -json
```

JSON schemas help look up attributes, data types, and metadata published by the provider. The output can be very large; filter by the provider and resource type under investigation. Schemas do not replace release notes and do not by themselves explain every provider planning behavior.

### 8.3. Saving a Plan and Viewing Details

Create a saved plan:

```bash
terraform plan -out=review.tfplan
terraform show review.tfplan
```

You can export JSON for other tools to analyze:

```bash
terraform show -json review.tfplan
```

Plan files and JSON can contain sensitive values, even when the CLI normally masks them. Protect files, restrict access permissions, and do not put this data into public logs or repositories.

### 8.4. Use `-target` and `-refresh=false` with Extreme Caution

`-target` plans only part of the dependency graph and related dependencies. It is not a standard way to make confusing diffs disappear; targeted plans can miss changes in the rest of the configuration.

`-refresh=false` skips refreshing state from the provider. This option can be useful in certain special situations, but it reduces visibility into actual state and is unsuitable for investigating drift.

Use these options only when there is a clear technical reason, you understand their limits, and you subsequently generate a full plan before applying.

## 9. Combined Examples

### 9.1. Provider Default Changes Many Resources

Suppose multiple resources share an AWS provider with `default_tags`. When the team changes the `Environment` tag from `staging` to `production`, the plan may show tag changes across dozens of resources.

Investigation:

1. Confirm all resources use the same provider alias.
2. Check the `default_tags` block and `var.environment` value.
3. Determine whether any resources override the same tag key.
4. Confirm the tag change is intentional and matches the environment.
5. Review effects on policies, billing, and inventory systems that rely on tags.

There is no need to edit each resource if the source of change is the provider default and that shared change is approved.

### 9.2. Variable No Longer Passed Causes Default to Be Used

Suppose `instance_type` was previously provided via `staging.tfvars`, but the pipeline renamed the file to `stage.tfvars` while the command still passes the old name or omits `-var-file`. Terraform may fall back to the default in `variables.tf`.

Investigation:

1. Check the actual plan command and `-var-file` flags.
2. Check auto-loaded variable files in the root module.
3. Check `TF_VAR_instance_type` and `-var` arguments.
4. Compare the final value against the default in the variable declaration.
5. Fix the pipeline or input file, then generate a new plan.

Do not change the resource argument to compensate for a missing variable file; fix the actual input source.

### 9.3. Data Source Selects a New AMI

A data source finding the latest AMI may return a different ID after a new image is published. A resource instance using that ID may undergo replacement.

Investigation:

1. Inspect the data source filters and `most_recent` setting.
2. Compare the old and new AMI IDs along with image metadata.
3. Confirm the new image is compatible with the application.
4. Check whether the AMI attribute forces replacement.
5. Decide whether to pin the ID or accept image updates per the release workflow.

This is a change from queried data, not necessarily drift on the current instance.

### 9.4. `for_each` Expression Changes Keys

Suppose an input map changes a key from `api` to `backend`. Terraform sees the instance address change from `example_service.app["api"]` to `example_service.app["backend"]`. The plan may propose destroying the old address and creating the new address even though other configuration attributes are identical.

Investigate whether this is an actual identity change or just a key refactor. If the same object should be preserved, consider a `moved` block or appropriate state move operation. If the new key represents a new object, review create/destroy as a genuine lifecycle change.

## 10. Reducing Unexpected Changes

- Pin and review provider versions; upgrade only in dedicated changes with reviewed plans.
- Manage `.terraform.lock.hcl` in the repository according to project policy.
- Explicitly declare critical values for security, cost, retention, and compatibility.
- Use validation on input variables to constrain accepted values.
- Document module defaults and the impact of changing them.
- Maintain stable keys for `for_each` and avoid volatile values for identifying attributes.
- Control data source filters and pin identifiers when stable results are required.
- Verify provider aliases, accounts, projects, subscriptions, and regions.
- Only use `ignore_changes` when an external owner is clearly identified.
- Generate a new plan after changing configuration, inputs, providers, or state.

## 11. Common Mistakes

| Mistake | Consequence | How to Improve |
|---|---|---|
| Assuming an unchanged resource block guarantees an empty plan | Overlooks providers, state, defaults, and data sources | Trace all value-producing sources |
| Running `init -upgrade` unplanned | Provider versions or schemas change en masse | Upgrade providers intentionally and review lock files |
| Not checking provider aliases | Plan may target the wrong account or region | Verify provider mappings on resources and modules |
| Relying on defaults for critical attributes | Default changes can impact multiple environments | Pass values explicitly and version-manage defaults |
| Confusing `null` with empty string or `0` | Expressions and providers handle them differently | Clarify semantics of each input |
| Using a data source for latest object without review | Query results can change and cause replacement | Pin IDs or control filters and update schedules |
| Using `timestamp()` in a stable attribute | Plan may produce recurring diffs | Use stable values or deliberate trigger mechanisms |
| Using `ignore_changes` to make a plan look clean | Hides drift and configuration bugs | Identify ownership before ignoring specific attributes |
| Using `-target` to skip diffs | Can miss necessary changes | Investigate root cause and review a full plan |
| Applying without understanding `known after apply` | Final values may differ from expectations | Trace dependencies and assess impact before apply |

## 12. Review Workflow Before Approval

1. Confirm the correct root module, backend, workspace, account, and region.
2. Check provider versions, provider aliases, and the lock file.
3. Review total action counts and identify all resources with diffs.
4. Read changed attributes, old/new values, and `forces replacement` markers.
5. Trace new values back to inputs, defaults, locals, functions, data sources, or providers.
6. Check for drift with refresh-only when configuration does not explain the diff.
7. Assess impacts on data, security, cost, downtime, and dependencies.
8. Choose the fix at the true source of the change.
9. Generate a new plan, save the artifact, and re-review all changes.
10. Only apply a plan that is approved and still valid.

## 13. Checklist for Identifying Unexpected Changes

- [ ] Verified correct backend, workspace, account/project, and region.
- [ ] Checked provider version and `.terraform.lock.hcl`.
- [ ] Checked provider aliases and provider-level default settings.
- [ ] Traced input values through defaults, tfvars, `TF_VAR_`, `-var-file`, and `-var`.
- [ ] Distinguished omitted values, `null`, empty strings, and concrete values.
- [ ] Checked local values, conditionals, `merge`, `coalesce`, and derived expressions.
- [ ] Checked `count`, `for_each`, and resource address keys.
- [ ] Checked data source filters and results.
- [ ] Distinguished diffs from configuration, providers, defaults, data sources, and drift.
- [ ] Read `known after apply` and `forces replacement` in the plan.
- [ ] Evaluated impact of replacements, downtime, and data.
- [ ] Did not use `ignore_changes`, `-target`, or `-refresh=false` just to hide diffs.
- [ ] Regenerated and reviewed the plan after fixing the root source of change.

## 14. Self-Assessment Questions

1. Why can a plan change even if a resource block was not edited?
2. How do provider versions and `.terraform.lock.hcl` affect a plan?
3. How can `default_tags` or a provider alias generate changes across many resources?
4. What happens if a tfvars file is no longer passed and a variable default is used instead?
5. Are `null`, empty strings, and omitted values always equivalent?
6. Why can a data source selecting the latest AMI cause an instance replacement?
7. How do you distinguish configuration changes from drift?
8. What does `known after apply` indicate and which causes should be investigated?
9. Why is `ignore_changes` not the default solution for unexpected diffs?
10. What steps must be completed before approving a plan that contains replacements?

Learners are ready to review plans when they can pinpoint the origin of a diff, explain the effects of providers, defaults, and expressions, distinguish them from drift, and apply remediation at the true source of change.
