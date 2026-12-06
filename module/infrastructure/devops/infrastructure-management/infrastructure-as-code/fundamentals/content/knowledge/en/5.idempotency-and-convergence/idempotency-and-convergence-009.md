# Evaluating Idempotence Through Consecutive Executions

An Infrastructure as Code (IaC) configuration is operationally useful only when teams can apply it repeatedly with predictable outcomes. A pipeline may be re-run after a successful deployment, an interrupted run, or a configuration change. If every re-run creates extra resources, inserts duplicate data, renames objects, or causes unnecessary replacements, the workflow becomes unreliable.

Two concepts help evaluate this behavior: **idempotence** and **convergence**. Idempotence describes the result of executing the same operation multiple times. Convergence describes bringing actual state closer to desired state across one or more reconciliation and adjustment cycles. In declarative IaC such as Terraform, an important signal is that after successfully applying a configuration with the same inputs, the next planning run proposes no unexpected changes.

## What Is Idempotence?

An operation is called idempotent if executing it once or repeatedly with the same inputs leaves the system in the same final state. This idea can be expressed as:

\[
f(f(S)) = f(S)
\]

Where `S` is the initial state and `f` is the operation. After the first execution, executing `f` again does not further alter the final state.

For example, requiring that a directory `/opt/app` exist is an idempotent operation. If the directory does not exist, the system creates it; if it already exists, subsequent runs leave the state unchanged. Conversely, a command appending a line to a file on every run creates multiple copies of that line, so it is not idempotent.

```bash
# Repeatable: the directory still exists once
mkdir -p /opt/app

# Not idempotent: each run appends an identical line
echo "APP_MODE=production" >> /etc/app.env
```

For configuration operations, the usual goal is describing the required end state, letting the tool inspect current state, and making changes only when needed. This reduces side effects during pipeline re-runs and makes post-error retries safer.

## Distinguishing Idempotence and Convergence

These two concepts are related yet answer different questions:

| Concept | Question to Answer | Example in IaC |
| --- | --- | --- |
| Idempotence | Does repeating the same operation cause additional changes or side effects? | Does running `terraform apply` again after a successful apply create extra resources? |
| Convergence | Can the system move toward the desired state when actual state differs? | If someone manually edits network config, does the next plan/apply detect and restore the declared config? |

An operation can be idempotent once state is already compliant without being able to fix every form of drift. Conversely, a convergence workflow may need multiple steps or attempts to reach desired state. In IaC, the operational goal is combining both properties: safe repeated application alongside policy-guided drift detection and remediation.

Convergence also does not mean every external change must be overwritten. Some attributes are intentionally delegated to other systems. Teams must specify which resources and attributes IaC owns, which may vary independently, and which cases require alerts or approval.

## How Declarative IaC Supports Repeatability

In imperative management, operators typically script step-by-step instructions: create machine, attach network, install packages, and edit files. Repeating all steps without checking current state can cause failures or duplicate objects.

Declarative IaC describes the desired outcome. The tool reads configuration, state, and platform state to calculate differences, then performs only needed changes. For instance, configuring a bucket with versioning enabled can be declared as:

```hcl
variable "project_name" {
  type    = string
  default = "catalog"
}

variable "environment" {
  type    = string
  default = "dev"
}

locals {
  bucket_name = "${var.project_name}-${var.environment}-audit-logs"
  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "terraform"
  }
}

resource "aws_s3_bucket" "audit_logs" {
  bucket = local.bucket_name
  tags   = local.common_tags
}

resource "aws_s3_bucket_versioning" "audit_logs" {
  bucket = aws_s3_bucket.audit_logs.id

  versioning_configuration {
    status = "Enabled"
  }
}
```

This is an illustrative example for the AWS provider; bucket names must be globally unique within AWS and adhere to service naming rules. After the configuration is applied successfully, Terraform records resource details in state. On the next run, Terraform reconciles configuration, state, and state read from AWS. If they match, the plan typically shows no changes to apply.

Repeatability does not come from `apply` blindly skipping everything. It depends on stable configuration, properly managed state, providers reading and updating resources accurately, and consistent platform API behavior.

## Evaluation Workflow Across Consecutive Runs

To evaluate a configuration, do not test only the initial deployment. Observe outcomes across multiple runs with identical inputs and under varying conditions.

### First Run: Establishing Initial State

On the first run, a fresh environment may have no resources yet. Terraform plans to create the declared resources. Operators must inspect the plan to verify creation scope, critical values, dependencies, and any impactful changes.

```bash
terraform init
terraform validate
terraform plan -out=tfplan
terraform apply tfplan
```

Plan files may contain sensitive data. Do not commit them to public repositories or store them as ordinary artifacts; restrict access, retention, and storage locations per organizational policy.

After apply succeeds, verify actual resources on the platform and required outputs. A command exiting successfully is insufficient on its own to prove the service is ready at the application layer.

### Second Run: Confirming No Unexpected Changes Remain

Keeping source code and input values unchanged, run plan again:

```bash
terraform plan -detailed-exitcode
```

With `-detailed-exitcode`, Terraform typically returns:

- `0`: plan succeeded with no changes.
- `1`: an error occurred while generating the plan.
- `2`: plan succeeded and changes need review.

If the first run applied completely, remote state is stable, and inputs are unchanged, the expected result is exit code `0`. If the second run still proposes changes, investigate the cause before considering the configuration idempotent.

An empty plan is strong evidence for Terraform-managed state at the moment of inspection. It does not prove external side effects did not repeat, nor that the application works properly. For example, a script could send an email twice while Terraform-managed resources remain unchanged.

### Third Run: Testing Convergence Under Drift

Introduce controlled drift in a test environment—such as changing an IaC-managed tag or modifying an explicitly declared configuration attribute. Run plan to see how Terraform detects the drift.

For an IaC-owned attribute, the plan should show the action needed to bring the resource back to the desired configuration. After reviewing and applying, run plan once more. The expected result is no remaining unexpected differences.

Never test drift by deleting critical data-bearing resources or modifying production directly. Use a sandbox or recoverable test resource, record initial state, and define rollback steps beforehand.

### Post-Failure Run: Testing Retries

Deployments can fail midway due to timeouts, API rate limits, dropped connections, or errors on a dependent resource. Some resources may have been created while others did not finish.

On retry, the tool must recognize existing pieces and resume from current state. In Terraform, state updates progressively during apply; when a run is interrupted, run plan to refresh and inspect what was already created before applying again. Never assume a failed command means no changes occurred.

If state and actual resources diverge due to connection or backend errors, investigate before modifying state, importing, or deleting resources. State edits can break management mappings and lead to duplicates or accidental deletions.

## Reading Plan Output for Signs of Non-Idempotence

Common signs during repeated runs:

| Symptom | Possible Cause | Investigation Path |
| --- | --- | --- |
| Same resource continuously updated | Provider normalizes value differently than config, API returns unstable values, or field has default values | Compare config, state, and API read results; check provider version |
| Resource replaced on every run | Required name or attribute changes, dynamic value expressions, or provider always reports diff | Check `forces replacement` attributes, dynamic values, and resource address changes |
| Every run creates additional resources | New unique names, missing stable keys, scripts creating without existence checks, or state failing to track objects | Inspect resource addresses, `count`/`for_each`, names, and remote state |
| Plan always changes tags or metadata | Defaults, ordering/normalization differences, or external actors overwriting them | Identify owner of each attribute and normalize data sources |
| Apply succeeds, yet next run reports resource missing | Inconsistent API reads, eventual consistency, read permissions differing from write permissions, or provider bug | Check wait times, permissions, retries, and provider version |
| Config command repeats side effects | Provisioner or script lacks state checks | Design repeatable operations, use declarative config tools, or add deduplication |

Not every change in a plan is a bug. If inputs changed or desired state was intentionally updated, a plan showing changes is expected. What to look for are repeated changes when inputs and intent remain unchanged.

## Common Causes That Break Repeatability

### Values Changing with Time or Evaluation

Expressions generating new values on every run keep altering the configuration. For instance, `timestamp()` produces the current timestamp string; `uuid()` generates a new UUID. Using these directly in resource names, tags, or replacement triggers can cause plans to propose continuous updates.

```hcl
# Likely to produce diffs on every evaluation
locals {
  deployment_marker = timestamp()
}
```

Use time-varying values only when the explicit intent is recording a moment or triggering a fresh change. For names, keys, and metadata expected to stay stable, use input variables or deterministic values derived from data with a clear lifecycle. If a random value is needed once and persisted in state, use an appropriate resource mechanism and define explicitly what triggers regeneration.

### Scripts or Provisioners with Side Effects

Provisioners like `local-exec` and `remote-exec` execute commands outside a resource's declarative lifecycle. Commands may create users, send notifications, append lines to files, call APIs, or issue tokens. Terraform does not inherently understand a command's full side effects to guarantee safe re-execution.

For example, a script calling `POST /users` on every run can create duplicate users unless the API provides deduplication keys or checks existing records. A better option is using a provider or configuration management tool capable of declaring desired user state. When calling APIs directly is unavoidable, use stable identifiers, pre-creation checks, or idempotency keys per API contract.

### External Changes to IaC-Managed Attributes

An operator, autoscaling system, or another tool may modify a resource after IaC applies it. The next plan detects drift. If IaC is the designated owner of that attribute, restoring it to declared state is the expected convergence behavior.

If the attribute is delegated to another system, establish clear ownership boundaries. Mechanisms like `lifecycle.ignore_changes` can exclude specific intentional attributes, while recognizing this tells Terraform to ignore diffs on those attributes during planning. Overusing it hides drift and weakens configuration control.

### Changing Data Sources

Data sources can query volatile data like latest image lists, current IP addresses, or external system config. Even without IaC code changes, query results may vary between runs. This can generate new plans, which is occasionally desired.

When exact reproducibility is required, pin specific versions or identifiers instead of querying an unstable "latest" value. When automatic updates on new data are desired, treat them as intentional change policies and review impact before applying.

### Provider or API Differences

Providers translate between declarative models and platform APIs. If an API normalizes values, returns attributes differing from inputs, or exhibits eventual consistency, the provider may report repeated diffs. Provider versions, schemas, and remote state reading behavior all affect this.

When encountering this, verify Terraform/provider versions, check documentation and changelogs, inspect specific attributes, and test in isolation. Do not immediately add `ignore_changes` to mask symptoms without understanding the cause.

## Designing Operations for Safe Retries

Retries are normal in distributed systems. A request may be processed by the service while the response gets lost in transit. The caller does not know whether it succeeded and may resend it. Therefore, state-changing operations should include duplicate prevention or ways to inspect prior outcomes.

Design principles:

1. **Use stable identifiers:** identify resources by business keys or stable names instead of generating new names per run.
2. **Check state before changing:** if the resource already matches the required state, skip unnecessary side effects.
3. **Use state-setting operations:** prefer "ensure count equals 3" over "increment count by 1" when managing end state.
4. **Use idempotency keys when supported by the API:** resending the same logical request with the same key lets the API recognize it as one operation.
5. **Separate transient errors from configuration errors:** retry timeouts, throttling, or transient errors per policy; fix root causes for auth or invalid-data errors.
6. **Set retry limits and backoff:** avoid continuous requests that overload services or worsen incidents.
7. **Log correlation identifiers:** persist run IDs, resources, operations, and outcomes to investigate step failures.

Idempotency keys are not universal. The API must support them and define scope, key retention, and behavior when the same key is sent with a different payload. If the API lacks this feature, the caller must implement appropriate checks and deduplication.

## Testing Repeatability and Convergence

A helpful test suite covers multiple states rather than just a single successful run. Organize a matrix such as:

| Scenario | Execution | Expected Result |
| --- | --- | --- |
| Initial deployment | Apply configuration in a fresh environment | Required resources created; no out-of-scope resources |
| Re-run with unchanged inputs | Run plan/apply a second time | Plan has no unexpected changes; no duplicate resources or side effects |
| Intentional input change | Change a supported variable | Plan shows scoped change without harming unrelated resources |
| Drift owned by IaC | Modify a test attribute externally | Plan detects drift and proposes convergence to desired state |
| Drift delegated to another system | Modify an attribute owned elsewhere | IaC honors designed ownership boundaries without unintended overwrites |
| Mid-run failure | Simulate error on a recoverable step | Retry recognizes completed work and resumes safely |
| Invalid input data | Pass wrong type or out-of-range value | Validation stops before modifying infrastructure |
| Concurrent runs | Trigger two pipelines on the same state | State lock or coordination prevents conflicting updates |

With Terraform, a basic verification cycle can include:

```bash
terraform fmt -check -recursive
terraform validate
terraform plan -detailed-exitcode
```

After applying a reviewed change, re-run `terraform plan -detailed-exitcode` with the same inputs. Exit code `0` signals no remaining proposed changes; code `2` needs review; code `1` indicates an error. In CI/CD, handle all three codes distinctly rather than treating every non-`0` code identically.

Drift testing can use a regular plan to see how Terraform wants to align resources with configuration. `terraform plan -refresh-only` previews differences between state and remote objects without proposing infrastructure edits to match code. If you want to update state to match remote state, review and apply the refresh-only plan per team workflow. Pick the right plan mode for the question you need answered.

Tests should run in a test environment with appropriate permissions and data. If tests incur cost or require wait times, ensure controlled cleanup and confirm resources are reclaimed.

## Integrating Checks into CI/CD

A pipeline can run the following stages for each IaC change:

```text
Commit / Pull Request
        |
        v
Format and syntax checks
        |
        v
Validation and policy checks
        |
        v
Generate plan and store output securely
        |
        v
Review scope of changes
        |
        v
Environment approval
        |
        v
Apply
        |
        v
Re-plan to verify steady state
```

The pipeline should preserve reviewed inputs between plan and apply, use a locking-capable state backend with access controls, and restrict state write privileges to necessary jobs. Never run two pipelines modifying the same state concurrently without reliable locking or orchestration.

After apply, generate a confirmation plan to spot remaining differences. If the plan still has changes, save the output and route it to investigation or review instead of looping automatically forever. Some resources exhibit eventual consistency or external state dependencies; use bounded retry policies, wait timeouts, and explicit success criteria.

Manual pipeline reruns must also be safe. Operators must know how far the previous run got, what state was updated, which resources already exist, and whether external actions ran. Logs, plans, state, and correlation IDs provide that visibility.

## Limitations to Understand During Evaluation

A plan with no changes is a positive signal, not absolute proof about the entire system. Terraform can only reconcile what its configuration, state, providers, and APIs can observe. External services, script side effects, application data, and changes unread by providers can lie outside inspection scope.

Repeatability also does not eliminate the need for data protection. A configuration may repeat safely when creating resources yet still destroy data if input changes trigger resource replacement or deletion. Carefully inspect destroy/replace actions, retention policies, backups, and resource protection mechanisms before applying.

Finally, idempotence does not mean "never having changes." When desired state changes, a plan showing changes is right. The criterion is that identical intent and identical inputs produce predictable outcomes; once desired state is reached, re-running creates no unintended changes or side effects.

## Checklist for Evaluating a Configuration

Before promoting an IaC configuration into routine deployments, check:

- Are resource names and keys stable across runs?
- Do identical inputs yield identical derived values?
- Are existing resources recognized rather than duplicated?
- Do references and state accurately identify managed resources?
- Do any scripts, provisioners, or API calls create repeated side effects?
- After a successful apply, is the subsequent plan empty or limited to explainable changes?
- When drift occurs, does the tool detect and handle it along ownership boundaries?
- When apply fails midway, can retries resume without duplicates or data loss?
- Does the pipeline enforce state locking, retry limits, and audit trails for review?
- Are resource replacement or deletion actions inspected and adequately protected?

Evaluating repeatability via consecutive executions exposes unstable configurations, uncontrolled side effects, and unclear ownership boundaries early. When configurations are both safe to re-run and capable of converging to desired state, teams have a solid foundation for reproducing environments consistently and operating IaC reliably in CI/CD.
