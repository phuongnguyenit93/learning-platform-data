# Planning Changes with terraform plan

`terraform plan` is the step that lets operators preview the changes Terraform intends to make to infrastructure. The command reads the configuration, current state, refreshes information from providers by default, and then computes the difference between the actual state and the state described by the configuration. The result is an execution plan consisting of actions to create, update, replace, or destroy resources.

In the Terraform infrastructure management workflow, a plan provides the basis for review before applying. Reviewers can confirm the correct account and workspace, understand why changes are happening, inspect impacts on the dependency graph, detect drift, evaluate sensitive data, and decide whether to authorize deployment. A successfully generated plan does not mean changes have occurred; infrastructure is only modified when an apply command is executed.

After this lesson, learners will be able to:

- Explain the purpose and main steps of running `terraform plan`.
- Prepare the proper directory, backend, workspace, providers, and input variables before planning.
- Read create, update, replace, and destroy symbols in a plan.
- Distinguish intended changes from drift detected in infrastructure.
- Use common options such as `-var-file`, `-out`, `-replace`, `-refresh-only`, and `-detailed-exitcode`.
- Save, inspect, and protect a saved plan before applying.
- Review plans following safe workflows in development and CI/CD environments.

## 1. What Does `terraform plan` Do?

Terraform compares three sources of information:

1. **Configuration:** `.tf` files describing the desired state of infrastructure.
2. **State:** Terraform's record of managed objects, including resource addresses and known attributes.
3. **Actual infrastructure:** Information read by providers from the external platform when refresh is enabled.

From this information, Terraform builds a plan to bring the infrastructure into the state requested by the configuration. A basic command:

```bash
terraform plan
```

The command does not create, update, or destroy managed resources. It evaluates what needs to be done and prints the result for the user to review.

### Plan Is Not Just Comparing Configuration Files with State

State can become stale relative to real infrastructure due to manual changes, actions from another system, or an incomplete previous apply. Therefore, Terraform refreshes information from providers by default during a plan. Refreshing helps the plan more accurately reflect the current state of resources.

Plan can also read data sources, evaluate expressions, and identify values that remain unknown until apply. If a new resource provides an ID needed by a data source, Terraform notes that the data source will be read during apply and marks the related result as unknown.

### Basic Flow

```mermaid
flowchart TD
    A[Read configuration and input variables] --> B[Read backend, workspace, and state]
    B --> C[Refresh information from providers]
    C --> D[Evaluate data sources and expressions]
    D --> E[Compare current state with configuration]
    E --> F[Build dependency graph and plan]
    F --> G[Display result for review]
    G --> H{Approved for deployment?}
    H -- No --> I[Adjust configuration or stop]
    H -- Yes --> J[Apply following approved process]
```

Internal steps may interleave according to the dependency graph; the diagram above illustrates the conceptual flow for learners to follow easily.

## 2. Preparing Before Planning

A plan is only meaningful when generated from the right configuration and deployment context. Before running the command, verify the working directory, backend, workspace, providers, and input variables.

### Select the Correct Root Module

Run Terraform in the directory containing the root module you intend to deploy. Running in the wrong directory may cause Terraform not to find the configuration or to generate a plan for a different module.

```bash
cd infrastructure/production
```

In repositories with multiple environments, clearly identify the root module directory and how variables are structured for each environment. Do not rely on terminal titles or open editor tabs to guess the current directory.

### Initialize the Backend and Providers

```bash
terraform init
```

`init` prepares the backend and downloads providers and modules according to the configuration. In pipelines with a reviewed lock file, you can enforce that dependency selections do not change:

```bash
terraform init -lockfile=readonly
```

If the backend configuration changes intentionally, follow a dedicated backend migration workflow and review the results before continuing. Do not use `init -reconfigure` or `-migrate-state` just to work around a plan error without understanding the impact on state.

### Check Formatting and Validity

```bash
terraform fmt -check -recursive
terraform validate
```

`fmt -check` checks HCL formatting; `validate` checks syntax and internal consistency of the configuration after initialization. Neither command replaces plan: they do not confirm that credentials have infrastructure permissions, that data sources return expected data, or that actual changes are safe.

### Verify Workspace and Provider Targets

```bash
terraform workspace show
terraform providers
```

The workspace determines which state is used in a workspace-supporting backend. Provider configuration determines the region, account, endpoint, or role used by resources and data sources. Before planning production, cross-check this information against the approved deployment target.

If a module uses multiple provider aliases, verify that resources and data sources are attached to the right provider configuration. A syntactically valid plan can still target the wrong account or region if provider configuration is wrong.

## 3. Passing Input Variables to plan

Terraform can receive variable values from declaration defaults, variable files, environment variables, or CLI arguments. Across multiple environments, explicitly passing a variable file helps reviewers see what data was used to generate the plan.

Example `production.tfvars`:

```hcl
environment = "production"
region      = "ap-southeast-1"
instance_type = "t3.small"
replicas     = 3
```

Planning with a variable file:

```bash
terraform plan -var-file="production.tfvars"
```

Individual variables can be passed directly:

```bash
terraform plan -var="environment=staging" -var="replicas=2"
```

When using environment variables, Terraform supports the `TF_VAR_name` convention, such as `TF_VAR_environment`. Pay attention to naming rules and how values are escaped for your shell or CI system.

If passing multiple `-var-file` flags, check their order and the final value applied when keys overlap. Prevent pipelines from accidentally using a production variable file for a staging workspace or vice versa.

### Sensitive Variables

Avoid passing passwords, tokens, or access keys directly on the command line because they can appear in shell history or process listings. Prefer a secret manager and the CI/CD platform's credential injection mechanism. Setting `sensitive = true` on a variable instructs Terraform to redact the value in certain outputs, but it does not exclude the value from state or a saved plan.

## 4. Reading Actions in a Plan

Terraform uses symbols to indicate the planned action for each resource. Common symbols:

| Symbol | Meaning | Behavior |
| --- | --- | --- |
| `+` | Create | Create a new resource. |
| `~` | Update in-place | Update an existing resource without replacing it. |
| `-` | Destroy | Destroy the resource. |
| `-/+` | Destroy then create | Destroy the old instance, then create a new one. |
| `+/-` | Create then destroy | Create the new instance first, then destroy the old one, typically due to `create_before_destroy`. |
| `<=` | Read | Read a data source. |

Example plan output:

```text
  # aws_security_group.application will be created
  + resource "aws_security_group" "application" {
      + name   = "application-sg"
      + vpc_id = "vpc-0123456789abcdef0"
    }

  # aws_instance.application will be updated in-place
  ~ resource "aws_instance" "application" {
      ~ instance_type = "t3.small" -> "t3.medium"
    }

  # aws_instance.worker must be replaced
  -/+ resource "aws_instance" "worker" {
      ~ ami = "ami-old" -> "ami-new" # forces replacement
    }

Plan: 1 to add, 1 to change, 1 to destroy.
```

This is an illustrative formatting example. Actual output depends on the provider, Terraform version, state, and configuration.

### Distinguishing Update from Replacement

An attribute may update in-place or force replacement depending on the provider schema and service API. Do not draw conclusions based solely on attribute names. Read the diff and look for `# forces replacement` annotations or corresponding Terraform messages.

If a resource is configured with `create_before_destroy`, the plan may show `+/-` to indicate creating the replacement first before destroying the old resource. Confirm that the platform allows both resources to coexist and has enough names, quotas, IPs, or capacity for the transition period.

### Reading the Summary Counts

At the end of the plan, there is usually a summary count of resources to add, change, and destroy. These numbers are a quick summary and do not replace reading each resource. A plan with only one destroyed resource can still be high-risk if that resource is a database, shared network, or resource containing critical data.

## 5. Reading Data Sources and Unknown Values

A data source can be read during plan when its arguments are known and it does not depend on changing resources. If arguments depend on a new resource or the data source has `depends_on` referencing a changing object, Terraform may defer reading until apply.

Example:

```hcl
resource "aws_vpc" "application" {
  cidr_block = var.vpc_cidr
}

data "aws_subnets" "application" {
  filter {
    name   = "vpc-id"
    values = [aws_vpc.application.id]
  }
}
```

If the VPC is being newly created, its ID is not yet known during plan. The data source will be read once the ID becomes available during apply. The plan may state:

```text
# data.aws_subnets.application will be read during apply
# (config refers to values not yet known)
```

Unknown does not mean `null` or an empty collection. It simply means Terraform cannot determine the value at plan time. Resource attributes can contain unknown values as long as Terraform can still determine instance addresses; conversely, `count` and `for_each` keys must be known during plan so Terraform can plan resource instances.

When reviewing unknown values, trace their source:

- IDs or ARNs assigned by newly created resources.
- Results of deferred data sources.
- Module outputs that depend on unfinished operations.
- Expressions or conditions depending on values only known after apply.

Unknown values can be completely normal. However, if an unknown value affects resource counts or addresses, check the design before applying.

## 6. Recognizing Drift in a Plan

Drift is the difference between actual infrastructure and the state Terraform has recorded or the desired configuration. Drift can happen when someone modifies a resource outside Terraform, another tool updates the configuration, or an attribute is adjusted by the platform itself.

By default, `terraform plan` refreshes information from providers and compares it against the configuration. Thus, a plan can detect out-of-band changes and propose bringing infrastructure back to the state described in code.

For example, the configuration requests two replicas, but someone manually increased the count to three. The plan may show Terraform reducing the count back to two. Before applying, determine whether the manual change was intentional operationally. If it is a desired change, update the configuration and management workflow so Terraform does not keep reverting it.

### Distinguishing Drift from Code Changes

| Scenario | Common Signs | Review Action |
| --- | --- | --- |
| Code-driven change | Plan reflects differences between new configuration and current state/infrastructure. | Confirm the change request and impact. |
| Drift outside Terraform | Refresh detects actual attributes differing from state or configuration. | Find the source of change and decide whether to update code or restore infrastructure. |
| Provider/API normalization | Provider normalizes or reads values differently after refresh. | Check schema, provider version, and API behavior. |
| Unknown values | Terraform cannot determine values before apply. | Trace dependencies and assess downstream resource impact. |

Not every diff is drift. Examine which attributes changed, the data source, and deployment history if available.

### Using a Refresh-Only Plan

If the goal is to update state to reflect actual infrastructure without changing infrastructure, you can generate a refresh-only plan:

```bash
terraform plan -refresh-only
```

A refresh-only plan shows state changes to be recorded from provider data. After review, you can save and apply that plan:

```bash
terraform plan -refresh-only -out=refresh.tfplan
terraform show refresh.tfplan
terraform apply refresh.tfplan
```

A refresh-only apply updates state to match the observed real-world state; it does not perform normal configuration changes to reconcile infrastructure with code. Afterward, run a regular plan to see where actual infrastructure currently differs from the configuration.

`-refresh=false` has a different effect: it skips the state refresh step during planning. Results may rely on stale state and fail to reflect current drift. Only use this option intentionally when you understand its limitations; do not use it as a default for deployment reviews.

## 7. Common `terraform plan` Options

| Option | Purpose | When to Use |
| --- | --- | --- |
| `-var-file=FILE` | Load variables from a file. | Generating a plan for a specific environment. |
| `-var='name=value'` | Pass a single variable directly. | Testing or simple non-sensitive parameters. |
| `-out=FILE` | Save the plan as a saved plan file. | When a plan must be reviewed and the exact same plan applied. |
| `-input=false` | Disable interactive input prompts. | CI/CD or automated environments. |
| `-lock-timeout=5m` | Wait up to the specified duration for a state lock. | Avoid immediate failure when another process holds the lock. |
| `-detailed-exitcode` | Return exit codes distinguishing no changes, changes present, and errors. | Pipelines that need to know whether a plan has a diff. |
| `-refresh-only` | Plan only state updates from actual state. | Investigating or recording drift. |
| `-replace=ADDRESS` | Force replacement of a specific resource in the plan. | Drills or handling situations requiring intentional replacement. |
| `-destroy` | Plan destruction of managed resources. | Reviewing teardown procedures. |
| `-target=ADDRESS` | Limit the plan to a resource or module and its required dependencies. | Special remediation cases, not daily deployment workflows. |
| `-parallelism=n` | Limit concurrent operations during Terraform execution. | Intentionally tuning load or API rate limits. |

### Notes on `-target`

Targeting creates an intentional narrow view but does not represent the entire configuration. A plan using `-target` can omit changes outside the target scope, even though Terraform still evaluates required dependencies. Only use it for recovery or special situations; follow up with a full plan to verify the entire configuration.

### Notes on `-replace`

Example:

```bash
terraform plan -replace=aws_instance.application
```

This option tells Terraform to plan replacing the specified resource address. It does not apply automatically. Carefully review the create/destroy order, names, capacity, and dependencies before authorizing execution.

### Notes on `-destroy`

```bash
terraform plan -destroy
```

This command plans to destroy resources managed by the configuration and state. Because this is a high-impact operation, verify the workspace, backend, account, and state scope before reviewing or applying a destroy plan.

## 8. Saving a Plan and Applying the Exact Reviewed Plan

Normally, operators run plan, inspect the output, and then run apply. In approval-gated workflows or CI/CD, save the plan to a file so reviewers and the apply step operate on the exact same plan.

Create a saved plan:

```bash
terraform plan -var-file="production.tfvars" -out=production.tfplan
```

Inspect the saved plan contents:

```bash
terraform show production.tfplan
terraform show -no-color production.tfplan
```

If automated processing is needed, you can use JSON:

```bash
terraform show -json production.tfplan
```

Once the plan is reviewed and approved, apply that exact file:

```bash
terraform apply production.tfplan
```

When passing a saved plan to `terraform apply`, Terraform executes the saved plan instead of generating a new interactive plan and asking for confirmation as `apply` without a plan file does. Therefore, the approval step must happen before this command.

A saved plan can contain configuration values, sensitive information, or data redacted in terminal output. Plan files must not be treated as harmless exports. Store them in an access-controlled artifact store, encrypt at rest and in transit, limit retention, and never commit them to the repository.

### Plans Can Become Stale

A saved plan is tied to the state and context at the time it was created. If state changes or required conditions no longer hold, Terraform may reject applying the saved plan. In that case, generate a new plan and review it again; do not attempt to force an old plan by bypassing safety checks.

## 9. State Locking and Concurrent Operations

With backends that support locking, Terraform automatically locks state during operations requiring protection to prevent concurrent state modifications. `terraform plan` may acquire a lock while reading and planning depending on the backend and operation. If another pipeline is running, the command can wait or report that state is locked.

You can specify a wait timeout:

```bash
terraform plan -lock-timeout=5m
```

Do not use `-lock=false` as a routine workaround for lock errors. Disabling locking in shared environments allows concurrent processes to operate on the same state, causing conflicts or inconsistency. Identify the process holding the lock and handle it according to your organization's backend procedures.

Before planning, confirm:

- The backend points to the right environment's state.
- The correct workspace is selected.
- Credentials have permission to read state and query providers.
- No other deployment workflow is modifying the same state.
- Provider lock files and modules are kept consistent across environments.

## 10. Using `-detailed-exitcode` in CI/CD

By default, an exit code of 0 usually indicates command success and non-zero indicates an error. Adding `-detailed-exitcode` instructs Terraform to distinguish three outcomes:

| Exit Code | Meaning |
| ---: | --- |
| `0` | Plan succeeded with no changes. |
| `1` | An error occurred during planning. |
| `2` | Plan succeeded with proposed changes. |

Example:

```bash
terraform plan -detailed-exitcode -input=false -var-file="production.tfvars"
```

In a pipeline, exit code `2` should not be treated as a technical failure; it signals there are changes to review. Exit code `1` is the actual error. Configure the CI step to handle all three cases separately and ensure plans with changes go through the appropriate approval gate.

A reference CI/CD flow:

```mermaid
flowchart TD
    A[Pull request or commit] --> B[terraform init]
    B --> C[fmt -check and validate]
    C --> D[terraform plan -out]
    D --> E{Plan succeeded?}
    E -- No --> F[Return error and request fix]
    E -- Yes --> G[Publish plan result securely]
    G --> H{Any changes?}
    H -- No --> I[Mark as no changes]
    H -- Yes --> J[Review and approve]
    J --> K[Apply saved plan]
    K --> L[Post-deployment verification]
```

In practice, pipelines must also manage credentials, state locks, workspaces, plan artifacts, approval permissions, and log protection policies. Do not post plans or JSON containing sensitive data on public pull requests.

## 11. Hands-on Example: Planning an Application Change

Suppose a module contains an EC2 resource and a security group. We want to upgrade the instance type, update tags, and create a new security group.

**main.tf**

```hcl
variable "ami_id" {
  type = string
}

variable "instance_type" {
  type = string
}

variable "subnet_id" {
  type = string
}

variable "environment" {
  type = string
}

resource "aws_security_group" "application" {
  name        = "application-${var.environment}"
  description = "Security group for application"
  vpc_id      = var.vpc_id

  ingress {
    description = "HTTPS"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["10.0.0.0/8"]
  }
}

resource "aws_instance" "application" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = var.subnet_id
  vpc_security_group_ids = [aws_security_group.application.id]

  tags = {
    Name        = "application-${var.environment}"
    Environment = var.environment
  }
}
```

To make the example complete, declare the `vpc_id` variable as well:

```hcl
variable "vpc_id" {
  type = string
}
```

**production.tfvars**

```hcl
ami_id        = "ami-0123456789abcdef0"
instance_type = "t3.medium"
subnet_id     = "subnet-0123456789abcdef0"
vpc_id        = "vpc-0123456789abcdef0"
environment   = "production"
```

Create the plan:

```bash
terraform init
terraform fmt -check -recursive
terraform validate
terraform plan -var-file="production.tfvars" -out=production.tfplan
```

Review the saved plan:

```bash
terraform show -no-color production.tfplan
```

Reviewers should check whether the new security group has the right VPC and desired ingress rules; whether the instance is updated in-place or replaced; whether the subnet and AMI IDs match the target environment; and whether any resources are unexpectedly replaced. If the plan is accurate and approved, only then does the deployment step run:

```bash
terraform apply production.tfplan
```

The example uses placeholder IDs to illustrate syntax. In a real environment, IDs must come from appropriate state, inputs, or data sources, and credentials must point to the correct account.

## 12. Common Errors When Running plan

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Terraform reports init is required | Backend, providers, or modules are not initialized. | Run `terraform init` in the correct root module. |
| Missing variable value | A required variable was not provided by any input source. | Check `-var-file`, `-var`, environment variables, and defaults. |
| Cannot reach provider API | Wrong credentials, permissions, region, or endpoint. | Verify identity, provider aliases, and read/refresh permissions. |
| State is locked | Another process is using the same state. | Wait for completion or resolve the lock via backend procedures; do not disable locks arbitrarily. |
| Data source will be read during apply | Unknown arguments or changing dependencies. | Trace unknown values and verify deferral matches the design. |
| Plan proposes unexpected replacement | Attribute forces replacement, provider schema changed, or configuration differs from state. | Read the diff, check provider versions, and inspect lifecycle rules. |
| Plan detects extensive drift | Infrastructure was changed outside Terraform or state is stale. | Identify the source of change; decide whether to update code or run refresh-only to record it. |
| Saved plan cannot be applied | State or environment conditions changed since the plan was created. | Create a new plan, review it again, and re-approve. |
| Plan misses real-world changes | `-refresh=false` was used, or wrong workspace/backend selected. | Check the execution context and generate a full plan with default refresh. |

## 13. Limitations to Remember When Reviewing Plans

A plan is a snapshot of configuration, state, and provider data at planning time. External infrastructure can still change afterward. A data source may return different results on a subsequent run; quotas may be consumed by another system; credentials or permissions may change; or APIs may reject operations even though the plan succeeded.

Therefore:

- Do not treat a successful plan as a guarantee that apply will succeed.
- Do not treat a plan as proof that the application will be healthy once resources are created.
- Do not apply an old saved plan after state or configuration has changed.
- Do not ignore unknown values if they affect resource identities or counts.
- Do not share plans, state, or plan JSON in unauthorized channels.
- Do not use `-target`, `-refresh=false`, or `-lock=false` as default shortcuts to make plans pass more easily.

## 14. Controlled Plan Review Process

When reviewing a plan for approval, follow this sequence:

1. **Verify context.** Check the repository, root module, backend, workspace, account, region, and provider aliases.
2. **Verify inputs.** Check variable files, environment variables, default values, and credential sources.
3. **Verify configuration quality.** Confirm fmt, validate, and provider lock files follow project workflow.
4. **Read the overview.** Check counts of resources to create, update, replace, and destroy.
5. **Inspect critical changes.** Prioritize databases, networks, IAM, storage, shared resources, and production assets.
6. **Check replacements.** Identify attributes forcing replacement, create/destroy ordering, names, and temporary capacity.
7. **Check drift.** Separate code-driven changes from out-of-band changes and identify who owns the change.
8. **Check unknown values and dependencies.** Trace data sources, module outputs, `count`, `for_each`, and `depends_on`.
9. **Check sensitive data.** Protect plans, state, outputs, and logs.
10. **Assess operational risk.** Review quotas, downtime windows, backups, readiness, rollback, and cost impact.
11. **Approve the exact artifact.** If using a saved plan, apply the exact reviewed file and ensure the artifact has not been substituted.
12. **Post-apply verification.** Cross-check outputs, state, health checks, and actual service status.

## 15. Checklist

Before running `terraform plan`:

- Are you in the right root module and repository?
- Do the backend and workspace point to the right environment?
- Do provider configurations specify the right account, region, and role?
- Have `terraform init`, `fmt -check`, and `validate` been run?
- Are the proper variable files and credentials loaded?
- Is state locking active and not held by another process?

Before approving a plan:

- Are all created, updated, replaced, and destroyed resources understood?
- Are replacements happening for valid reasons and in the right order?
- Are there enough names, quotas, and capacity for transition states?
- Has drift been explained with a clear decision on how to handle it?
- Do unknown values impact `count`, `for_each`, or critical resources?
- Do data sources, modules, and providers target the intended environment?
- Are the saved plan, state, and logs protected?
- Is the artifact being applied the exact artifact that was reviewed and approved?

## Conclusion

`terraform plan` turns a Terraform configuration into a reviewable change plan before infrastructure is updated. To get reliable results, use the right backend, workspace, providers, and input variables; understand create, update, replace, destroy, and data source read actions; and check drift, unknown values, state locks, and sensitive data. A saved plan ensures the approval and apply steps operate on the same plan, but it should only be deployed after the artifact has been reviewed for the correct environment and remains valid.