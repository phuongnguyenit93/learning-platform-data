# Re-running the Same Configuration to Observe Idempotency

One key property of Infrastructure as Code (IaC) is the ability to re-run the same definition multiple times without causing unintended changes. When configuration describes the desired state, the IaC tool must bring infrastructure to that state and keep it stable across subsequent runs.

This property is commonly called idempotency. With an idempotent configuration, the first run may create or update resources; subsequent runs with the same inputs will not create duplicate resources or repeat unnecessary side effects. If external changes cause infrastructure to drift from configuration, the tool must detect the discrepancy and converge the system back to the desired state via a reviewed plan.

This lab uses Terraform and the `local` provider to observe this behavior without creating cloud resources. Learners will create a file, re-run the same configuration, modify the file externally to simulate drift, and run plan/apply to observe convergence.

## 1. Understanding Idempotency in IaC

In mathematics, a transformation $f$ is idempotent if applying it multiple times to the same input does not change the result after the first application:

\[
f(f(x)) = f(x)
\]

In IaC, this can be understood simply:

- Configuration describes the desired state.
- The tool reads state and actual status observed by the provider.
- The tool computes the difference.
- Apply brings the resource to the desired state.
- Re-running the same configuration with no external changes produces a stable result.

For example, configuration requests a file with specific content. The first apply creates the file. The next apply sees that the file already exists with the right content, so it does not rewrite it or create a second file.

A non-idempotent configuration may create additional resources on every run, alter values unnecessarily, or trigger repeated side effects. Such behaviors make pipelines unpredictable and increase risk during scheduled runs.

### Idempotency Does Not Mean Every Run Does Nothing

If infrastructure is modified externally, the next run may need to fix the resource. That still aligns with the goal of convergence. Idempotency refers to a stable outcome given the same inputs and desired state; it does not mean the tool ignores drift.

| Situation | Expected behavior |
|---|---|
| First run, resource does not exist yet | Create resource per configuration |
| Re-run, no external changes | No changes to apply |
| Resource modified outside IaC | Detect drift and propose convergence |
| IaC code changed intentionally | Generate plan showing new changes |
| Unstable input on every run | May trigger repeated unintended changes |

## 2. Distinguishing Idempotency, Convergence, and Repeatability

These three concepts are related yet describe different aspects.

**Idempotency** means repeating the same operation under the same conditions produces no further unintended effects once the required state is reached.

**Convergence** refers to the process of bringing actual state to desired state. If a resource is altered, the tool detects and adjusts it so the two states align again.

**Repeatability** means the same code, tool versions, providers, inputs, and environmental conditions produce equivalent results. Repeatability also depends on version pinning, variable management, and controlling data sources.

Examples:

- A Terraform plan showing no changes after a prior apply signals stable convergence.
- An Ansible playbook using a module declaring a package state as `present` can run multiple times without reinstalling an existing package.
- A pipeline injecting a fresh timestamp into a tag on every run may lack repeatability because inputs constantly change.

All three aspects must be maintained: configuration can run repeatedly, state converges properly, and subsequent runs do not introduce spurious changes.

## 3. Preparing a Safe Lab Environment

This lab uses Terraform with the `local` provider to create a test file. All operations affect only the current lab directory.

Create a separate directory, for example:

~~~text
iac-idempotency-lab/
  main.tf
~~~

Do not run the lab inside a production repository or a directory holding important data. Never use a production backend, cloud credentials, or providers capable of modifying live infrastructure for this exercise.

Check the tool:

~~~bash
terraform version
~~~

You need the Terraform CLI installed and write permissions in the lab directory. The `local` provider will be downloaded when running init.

## 4. Writing the First Terraform Configuration

Create `main.tf` with the following contents:

~~~hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    local = {
      source  = "hashicorp/local"
      version = "~> 2.5"
    }
  }
}

resource "local_file" "greeting" {
  filename = "generated.txt"
  content  = "Infrastructure as Code is repeatable.\n"
}

output "generated_file" {
  description = "Path of the file managed by Terraform"
  value       = local_file.greeting.filename
}
~~~

This configuration declares a file named `generated.txt` with fixed content. Terraform manages the file via the `local_file` resource.

The provider version is constrained to a compatible range. A dependency lock file is generated during init to record the selected provider version. In real projects, commit the lock file to version control so environments use the same provider version.

Do not add timestamps, new UUIDs, or random values to the file content in this lab. The goal is to keep inputs stable to observe results across repeated runs.

## 5. Formatting, Initializing, and Validating Configuration

Run these commands from the `iac-idempotency-lab` directory:

~~~bash
terraform fmt
terraform init
terraform validate
~~~

Meanings:

- `fmt` standardizes HCL formatting.
- `init` downloads providers and initializes the working directory.
- `validate` checks configuration structure and data types.

This lab declares no remote backend, so Terraform uses local state in the working directory. Do not use local state storage for multi-person environments or production pipelines.

After init, inspect the created files. Terraform creates a `.terraform` directory and dependency lock file. State will appear after the first apply.

## 6. Observing the First Plan and Apply

Generate a plan:

~~~bash
terraform plan -out=first.tfplan
~~~

The projected plan shows Terraform will create the `local_file.greeting` resource because the file is not yet managed and does not exist.

Apply the plan:

~~~bash
terraform apply first.tfplan
~~~

After apply succeeds:

- `generated.txt` is created in the lab directory.
- Terraform writes the resource mapping to state.
- Output `generated_file` displays the file path.
- The first deployment is complete.

You can check the file content with:

~~~powershell
Get-Content .\generated.txt
~~~

Expected output:

~~~text
Infrastructure as Code is repeatable.
~~~

This is the first time the configuration is applied. Creating the file is an expected change, not a sign that the configuration lacks idempotency.

## 7. Re-running the Same Configuration to Observe No-Op

Do not edit `main.tf`, do not edit `generated.txt`, and do not change input variables.

Run a second plan:

~~~bash
terraform plan
~~~

Terraform should display a message equivalent to:

~~~text
No changes. Your infrastructure matches the configuration.
~~~

Then you can run apply again:

~~~bash
terraform apply
~~~

Terraform will generate a new plan and report there are no changes to perform. The file is not duplicated, and no extra resources are created.

This is the core observation of the lab:

| Run | State before run | Expected result |
|---|---|---|
| 1 | No file, no binding in state | Creates file and writes state |
| 2 | File has right content, state recorded | No-op, zero changes |
| 3 | No changes since run 2 | Remains no-op |

There is no need to create a separate file for each apply. Resource address `local_file.greeting` still represents the same managed object.

### Checking the Plan Exit Code

You can use the `detailed-exitcode` flag to distinguish states:

~~~powershell
terraform plan -detailed-exitcode
$LASTEXITCODE
~~~

Exit codes are typically interpreted as:

- 0: plan succeeded with no changes.
- 1: error generating plan.
- 2: plan succeeded with proposed changes.

In pipelines, treat code 2 as a status with changes to review, not a technical failure. Code 1 indicates a planning error.

## 8. Observing State and Actual State

State stores the information Terraform uses to link a resource address to a real object. In this lab, you can inspect the managed resource:

~~~bash
terraform state list
~~~

Expected output includes the address:

~~~text
local_file.greeting
~~~

View binding details:

~~~bash
terraform state show local_file.greeting
~~~

Key attributes include `filename`, `content`, or checksum details stored by the provider, depending on the provider version's schema.

Distinguish between:

- **Desired configuration:** content and path in `main.tf`.
- **Terraform state:** mapping data and attributes known to Terraform.
- **Actual state:** the file existing on the filesystem.

A plan can refresh data from the provider and compare it against configuration. If the actual file differs from desired content, Terraform can detect the discrepancy.

Never edit the state file manually. For deep inspection, use supported state commands and protect the contents because state can contain sensitive data in real projects.

## 9. Simulating Drift by Modifying the File Externally

To observe convergence, edit `generated.txt` with an operation outside Terraform.

PowerShell example:

~~~powershell
Set-Content -Path .\generated.txt -Value "Changed outside Terraform"
~~~

Read the file back:

~~~powershell
Get-Content .\generated.txt
~~~

Actual state now differs from desired configuration. Run:

~~~bash
terraform plan
~~~

Terraform refreshes the resource via the provider and detects that the file content no longer matches. The plan may propose updating or replacing the resource depending on the provider version's schema and behavior.

It is vital to read the plan before applying. In the local lab, changes are confined to `generated.txt`. In cloud environments, drift can involve permissions, networking, databases, or data; never apply automatically without understanding the impact.

### Distinguishing Drift from Desired Changes

If an operator intentionally modifies file content, decide on one of two paths:

- Update the code so the new content becomes the desired state.
- Keep the existing code and let Terraform restore the file to the declared content.

Avoid modifying files outside Terraform while expecting the next apply to preserve those changes when the code still specifies the old value.

## 10. Applying to Return State to Desired Configuration

In the lab, if the goal is restoring the content declared in `main.tf`, run plan and review first:

~~~bash
terraform plan -out=reconcile.tfplan
~~~

Confirm the plan affects only the lab file, then apply:

~~~bash
terraform apply reconcile.tfplan
~~~

Check again:

~~~powershell
Get-Content .\generated.txt
~~~

Content should return to:

~~~text
Infrastructure as Code is repeatable.
~~~

Run plan one more time:

~~~bash
terraform plan
~~~

The expected result is a no-op. Observation covers three phases:

1. Create resource from non-existent state.
2. Re-run same configuration and produce zero changes.
3. Detect drift, converge back to desired state, then return to no-op.

That is a concrete demonstration of idempotency and convergence.

## 11. Testing an Intentional Configuration Change

Idempotency does not prevent a team from changing infrastructure when requirements genuinely change. If desired state changes in code, Terraform must generate a corresponding new plan.

For example, update `content` in `main.tf`:

~~~hcl
resource "local_file" "greeting" {
  filename = "generated.txt"
  content  = "The desired state has been updated.\n"
}
~~~

Run plan:

~~~bash
terraform plan
~~~

The plan will display the change needed for the file to match the new content. Review and apply:

~~~bash
terraform apply
~~~

Run plan again after apply. If there are no external changes, the result must return to no-op.

Thus, idempotency does not mean immutable configuration. It means the same configuration and conditions create no new changes once state has converged.

## 12. Configuration Patterns That Break Idempotency

Certain patterns can make every run produce different values or repeat side effects.

### Using Time Values That Change Every Plan

Example:

~~~hcl
resource "some_resource" "example" {
  name = "application"

  tags = {
    LastEvaluatedAt = timestamp()
  }
}
~~~

`timestamp()` is re-evaluated on every run. The tag value constantly changes, causing plans to continually propose updates.

If you need to record a release timestamp, pass a stable release identifier from the pipeline and only change it on a new release. Avoid using current time as a permanent configuration value without an explicit requirement.

### Generating Random Resource Names Every Run

If code generates a new name on every run via an external script outside Terraform, the pipeline may create a new resource instead of recognizing the old one.

Use deterministic names derived from environment, service, and a stable identifier. If the `random` provider is needed, store the result in state and only change it when inputs or keepers are intentionally updated.

### Using `count` with Unstable List Ordering

If an input list changes order, index-based resource addresses can shift and generate plans that alter multiple resources.

For collections of objects with stable identifiers, consider `for_each` using meaningful keys. This helps Terraform bind each instance to the right object when the collection changes.

~~~hcl
variable "subnets" {
  type = map(string)
}

resource "some_resource" "subnet_binding" {
  for_each = var.subnets

  subnet_id = each.value
}
~~~

This is a structural example; resource types and attributes must be replaced with actual provider resource types.

### Feeding Unstable Data into Configuration

Data sources reading continuously changing data, external programs returning differing outputs, or unstable external APIs can cause plans to change on every run.

Distinguish intentional inputs from dynamic state, and pin or version data sources accordingly.

## 13. Side Effects and Provisioners

Some actions not directly managed via desired state can produce side effects that are hard to repeat safely.

Examples:

- Sending an email or notification on every pipeline run.
- Creating records in external systems without a stable identifier key.
- Running a script that creates a new user on every execution.
- Calling an external API without checking if the object already exists.
- Using provisioners to run commands lacking pre/post state detection.

Terraform provisioners tie into resource lifecycles, yet external side effects may not be fully reflected in state. When a resource is replaced or a provisioner re-runs, the action can repeat.

Prefer native resources/providers or configuration management tools with declarative state mechanisms. If a script is unavoidable, design it to be idempotent:

1. Check if the object or state already exists.
2. Create or update only when necessary.
3. Use stable identifiers to avoid creating duplicates.
4. Handle retries and mid-run errors.
5. Return exit codes accurately reflecting outcomes.
6. Never print secrets to output.
7. Ensure it can be re-run safely after interruption.

A script can execute multiple times without creating duplicate users, rules, or records if it checks state before acting.

## 14. Idempotency in Ansible and Configuration Tools

This concept applies beyond Terraform. Configuration management tools like Ansible also aim to describe target states.

Ansible example:

~~~yaml
- name: Ensure nginx is installed
  ansible.builtin.package:
    name: nginx
    state: present

- name: Ensure nginx is enabled and running
  ansible.builtin.service:
    name: nginx
    state: started
    enabled: true
~~~

Running the playbook repeatedly does not reinstall the package if it is already present and the service is running in the desired state.

Compare with invoking raw commands directly:

~~~yaml
- name: Run package installation command
  ansible.builtin.command: apt-get install -y nginx
~~~

A command task simply executes the command; Ansible does not inherently understand the full desired state of the package. You may need dedicated modules or appropriate `creates`/`removes` and `changed_when` conditions. Prefer state-declaring modules because they inspect current state before making changes.

Idempotency of individual tasks must be evaluated alongside task ordering and overall playbook side effects.

## 15. State, Locking, and Concurrent Runs

Having the same configuration does not guarantee two pipelines can apply concurrently and safely.

Terraform state is the data used to track resources. If multiple processes write to one state simultaneously, results can conflict or a stale plan may be applied after state changed.

Principles:

- Use a remote backend with supported locking for shared environments.
- Allow only one write stream at a time against the same state.
- Verify the right workspace and backend before planning/applying.
- Never reuse a saved plan after state or inputs change.
- Generate a new plan after another apply has updated state.
- Separate state by reasonable ownership and lifecycle boundaries.

Locking serializes write operations, yet does not solve two pipelines using the wrong backend key or managing the same resource in two separate states. Add guardrails for identity, workspace, and ownership.

## 16. Eventual Consistency and Convergence Time

Some cloud APIs do not reflect changes immediately across every endpoint. After creating an IAM role, DNS record, or load balancer target, queries may temporarily return stale status.

This is eventual consistency. It can cause checks immediately after apply to miss final results even though creation succeeded.

How to handle:

- Use waiters or state-polling mechanisms supported by the provider/SDK.
- Set an overall timeout.
- Bounded retries for transient errors.
- Distinguish propagation delays from configuration errors.
- Never retry infinitely.
- Once status is reached, run real functional checks.

Avoid adding long fixed sleeps to every resource if specific waiters or health checks exist. A wait condition based on actual status is far more predictable than an arbitrary delay.

## 17. Testing Idempotency in CI/CD

Pipelines can turn this lab exercise into an automated check.

Reference flow:

~~~mermaid
flowchart TD
    CODE["Commit IaC code"] --> STATIC["Format, validate, and lint"]
    STATIC --> PLAN1["Generate first plan"]
    PLAN1 --> REVIEW["Review and approval"]
    REVIEW --> APPLY1["Apply"]
    APPLY1 --> VERIFY["Verify resources and services"]
    VERIFY --> PLAN2["Generate second plan"]
    PLAN2 --> RESULT{"Any unexpected changes?"}
    RESULT -- "No" --> PASS["Convergence check passed"]
    RESULT -- "Yes" --> INVESTIGATE["Investigate drift or unstable inputs"]
    INVESTIGATE --> FIX["Fix code or handle exception"]
    FIX --> PLAN2
~~~

Recommended controls:

- Format, validate, and lint.
- Pin provider/module versions and commit dependency lock files.
- Generate plan against the right backend/workspace.
- Review replace/destroy operations.
- Apply upon approval.
- Check resource status after apply.
- Re-run plan to confirm no unexpected changes remain.
- Record drift if the follow-up plan is not a no-op.
- Protect state and artifacts containing sensitive data.

In production environments, do not automatically apply a second time just to test idempotency. Run a plan and require review if changes appear. Only local labs use repeated applies to observe behavior safely.

## 18. Reading Results When the Second Plan Still Shows Changes

If a second plan still proposes changes, do not immediately blame a provider bug. Check in order:

1. Did anyone or any process modify the resource outside IaC?
2. Were input variables stable between the two runs?
3. Are there timestamps, UUIDs, or dynamic data in configuration?
4. Does the provider read back all actual attributes completely?
5. Is another service controlling the same attribute?
6. Was a resource replaced or recreated due to address/index shifts?
7. Is there eventual consistency or a transient API error?
8. Did another pipeline update the same state or resource?

Diagnostic table:

| Symptom | Possible cause | What to check |
|---|---|---|
| Every plan changes a tag | Time value or changing input | Search for `timestamp` and variable sources |
| Resource repeatedly replaced | `ForceNew` attribute, unstable ID, or unstable key | Read diff and provider schema |
| Duplicate resources appear | Dynamically generated names or state fails to recognize old resource | Check addresses, IDs, and state |
| Plan changes after manual edit | Drift | Reconcile actual state and audit logs |
| Run right after apply misses resource | Eventual consistency | Use waiters and check status after timeout |
| Two pipelines produce different plans | Different backend, inputs, or commit | Compare run metadata and state |
| Ansible always reports `changed` | Task uses `command`/`shell` without declaring state | Switch to dedicated module or idempotent conditions |

## 19. Principles for Maintaining Idempotency

- Describe desired state instead of merely listing commands to run.
- Use resources and modules with declarative state behavior.
- Keep inputs stable and versioned.
- Use stable resource identifiers.
- Avoid unnecessary timestamps or random values.
- Manage side effects with native resources or state-checking scripts.
- Use state and locking properly.
- Clearly define the owner of each attribute.
- Detect drift and review plans before reconciling.
- Use bounded timeouts and retries for eventual consistency APIs.
- Run post-apply no-op checks in appropriate environments.
- Store evidence to trace commits, providers, inputs, and state.

Idempotency is a property of the whole workflow, not just a single line of HCL. Code, providers, state, pipelines, inputs, and external systems must align so repeated runs produce stable outcomes.

## 20. Common Mistakes When Testing Idempotency

| Mistake | Consequence | Fix |
|---|---|---|
| Re-running config while changing inputs | Cannot conclude idempotent behavior | Keep commit and variables identical when comparing |
| Using `timestamp` in resource arguments | Plan continually proposes updates | Use a stable release identifier |
| Generating random resource names outside state | Creates duplicate resources | Use deterministic names or store random result in state |
| Applying without reviewing plan | May reconcile wrongly or destroy resources | Plan and review before changing |
| Ignoring drift | Infrastructure no longer matches desired state | Classify and resolve drift |
| Using command tasks without state checks | Task reports `changed` on every run | Use declarative state modules |
| Running multiple concurrent applies | State race or lock conflict | Locking and concurrency control |
| Retrying infinitely | Masks config errors and stalls pipelines | Bounded timeouts and retries |
| Confusing no-op with healthy service | Resource matches yet app is broken | Combine health, network, and permission tests |
| Editing state manually | Loss of consistency and hard recovery | Use supported state commands |

## Lab Checklist

- [ ] Create a separate lab directory; do not use production environments.
- [ ] Pin provider version and initialize Terraform.
- [ ] Configure a resource with fixed inputs.
- [ ] Run format, init, and validate.
- [ ] Generate the first plan and confirm the resource will be created.
- [ ] Apply the first time and verify the actual file.
- [ ] Run a second plan and confirm zero changes.
- [ ] Apply a second time and confirm no new resource is created.
- [ ] Check resource address in state.
- [ ] Modify the file externally to simulate drift.
- [ ] Run plan and confirm the difference is detected.
- [ ] Review plan before reconciling.
- [ ] Apply to restore the file to desired content.
- [ ] Run a final plan and confirm no-op.
- [ ] Explain the differences among idempotency, convergence, and repeatability.
- [ ] Identify how timestamps, random inputs, side effects, and concurrency break stability.

Through this lab, learners observe that IaC does not merely create resources once. A well-structured configuration can be run repeatedly, detect drift, and bring actual state back to desired state. When the subsequent run produces no unexpected changes, the system has converged and operations can proceed with far more predictable outcomes.
