# The Relationship Between Configuration, Desired State, State, and Real Infrastructure

Terraform manages infrastructure by comparing what operators declare against what Terraform has recorded and what currently exists on the target platform. To accurately read `plan` output, handle unexpected changes, and avoid losing management control over resources, it is necessary to distinguish four concepts: **configuration**, **desired state**, **state**, and **real infrastructure**.

This is the foundation of the Terraform and HCL infrastructure management workflow: configuration describes the needed resources; providers communicate with platform APIs; state maintains mappings between resource addresses in configuration and remote objects; and `plan` and `apply` turn reviewed differences into controlled changes.

## 1. Four Concepts to Distinguish

### Terraform Configuration

Configuration is the collection of `.tf` files written in HCL describing resources, modules, providers, input variables, outputs, and dependency relationships. For example, a configuration can declare which image, machine type, network, and identification tags a virtual machine should use.

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = "ap-southeast-1"
}

resource "aws_instance" "web" {
  ami           = "ami-0123456789abcdef0" # Illustrative example; replace with a valid AMI.
  instance_type = "t3.micro"

  tags = {
    Name = "web-demo"
    Env  = "dev"
  }
}
```

In this example, `aws_instance.web` is the logical address of the resource in configuration. The values `ami`, `instance_type`, and `tags` are the attributes that the configuration instructs Terraform to manage. Configuration can be split across multiple `.tf` files; Terraform merges files within the same module before evaluating them.

Configuration is not a snapshot of a running server. It is the declarative input to Terraform. Some values can be computed from variables, expressions, modules, or data sources; therefore, the desired state Terraform evaluates may depend on the inputs of a given run.

### Desired State

Desired state is the result Terraform derives from the configuration together with variables, default values, expressions, and required data. It describes the target outcome the system should reach after changes are applied.

For example, the configuration asks for virtual machine `aws_instance.web` to use type `t3.micro` and attach two tags: `Name=web-demo` and `Env=dev`. Given the corresponding inputs, those are the desired attributes. If an operator changes `instance_type` to `t3.small`, the desired state changes to reflect the new configuration, even though the virtual machine on AWS has not yet been modified.

Desired state is not a separate state file. It is computed when Terraform reads and evaluates configuration for a run. Distinguish desired state from state: one describes the target to reach, while the other records mappings and information Terraform knows about managed objects.

### Terraform State

State is the data Terraform uses to remember which resources the configuration manages and link them to real objects on the target platform. In the example above, state records that the address `aws_instance.web` corresponds to the virtual machine ID assigned by AWS, such as `i-0abc123456789def0`, along with attributes read by the provider or needed by Terraform.

State typically contains:

- Mappings from Terraform resource or module addresses to remote object identifiers.
- The most recent attributes Terraform recorded from the provider, including some platform-generated values.
- Information needed for Terraform to continue managing resources, such as metadata and dependency relationships.
- Output values and other data relevant to the current management scope.

State is neither configuration nor a complete, always-up-to-date replica of the entire infrastructure. It does not change immediately when someone modifies a resource in the cloud console. It is updated through Terraform operations such as `apply`, refresh-only mode, or intentional state management commands.

State can also contain sensitive data returned by providers. Marking a variable or output as `sensitive` primarily controls how values are displayed; it does not remove values from state or encrypt them automatically. Therefore, you must restrict access to state, protect backups, and choose an appropriate backend.

### Real Infrastructure

Real infrastructure consists of the objects currently existing on the target platform: virtual machines, networks, subnets, buckets, databases, access policies, and their current attributes. Terraform queries this information through providers and platform APIs.

Real infrastructure can differ from configuration because configuration was just edited without running `apply`, someone modified a resource directly in the cloud console, a deployment operation was interrupted, or a resource was deleted outside Terraform. Infrastructure can also be modified by other automated systems.

Terraform does not continuously monitor every change in real time. It typically detects differences when running an operation that includes a refresh, such as `terraform plan` or `terraform apply` in the standard workflow.

## 2. Relationships Among the Four Concepts

The management flow can be visualized as follows:

```mermaid
flowchart TD
    A[HCL configuration] --> B[Terraform evaluates desired state]
    B --> D[Terraform plan]
    C[State: resource address and last known data] --> D
    E[Real infrastructure] -->|Provider reads / refresh| D
    D --> F[Proposed changes]
    F -->|Review and approve| G[Terraform apply]
    G --> E
    G --> C
```

During a normal run, Terraform uses configuration to determine the desired state, uses state to know which objects are under management, and calls providers to read the current status of those objects. From this information, Terraform generates a change plan.

Three common comparisons help explain the result:

1. **Configuration vs. state:** determines how the configuration has changed since the last apply—for example, whether resources were added, had attributes changed, or were removed from configuration.
2. **State vs. real infrastructure:** determines whether stored information still matches the remote objects. This re-reading step is commonly called a refresh.
3. **Desired state vs. refreshed real infrastructure:** determines whether resources need to be created, updated, replaced, or deleted to reach the target.

State acts as the identification bridge between configuration and the platform. A Terraform address such as `aws_instance.web` is the logical name in configuration; an ID such as `i-0abc123456789def0` is the object's identifier on AWS. State maintains the link between these two kinds of identifiers.

## 3. How Does Terraform Detect and Handle Differences?

When running `terraform plan`, Terraform by default re-reads resource details through providers to refresh in-memory data for that planning run. Terraform then compares the retrieved data against configuration and state to propose actions. The `plan` output is a proposal; it does not alter infrastructure by itself.

Common symbols in a plan include:

| Symbol | Meaning |
| --- | --- |
| `+` | Create a new resource or attribute |
| `~` | Update a resource in place |
| `-` | Delete a resource |
| `-/+` | Destroy and then recreate a resource (replace) |
| `+/-` | Create a new resource first, then destroy the old one when configured and supported |

Whether an attribute can be updated in place or requires replacement depends on the provider's schema and behavior for that specific attribute. Do not assume that every attribute change only triggers an in-place update. Read the plan details carefully, especially lines indicating attributes that force replacement.

When running `terraform apply`, Terraform executes the actions in the approved plan. After the operation succeeds, state is updated to reflect the results Terraform recorded. If an operation fails midway, part of the infrastructure may have already changed; read the error messages, re-run `plan` to assess the new situation, and handle it according to the next plan.

## 4. Example: Configuration and Infrastructure Diverging

Suppose the configuration requires:

```hcl
resource "aws_instance" "web" {
  ami           = "ami-0123456789abcdef0"
  instance_type = "t3.micro"

  tags = {
    Name = "web-demo"
    Env  = "dev"
  }
}
```

State records that virtual machine `aws_instance.web` has ID `i-0abc123456789def0` and last known instance type `t3.micro`. Later, an operator changes the machine type directly on AWS to `t3.small`.

Before a refresh, state may still record `t3.micro`. When `terraform plan` runs, the provider reads the resource again and discovers the actual machine type is `t3.small`. Terraform recognizes that the infrastructure differs from the desired state `t3.micro` and may propose changing the machine type back to `t3.micro` according to provider behavior. The operator must review the plan and its impact before applying.

This example illustrates three points:

- Editing configuration changes the desired state, but does not yet change infrastructure.
- Modifying infrastructure outside Terraform creates drift; state may not reflect that change until a refresh occurs.
- `plan` lets you see what actions Terraform intends to take before `apply` modifies resources.

## 5. Drift and Common Scenarios

*Drift* is the discrepancy between the information Terraform expects or has recorded and the current state of infrastructure. Drift can arise from manual operations, other automation tools, platform-initiated changes, or resources being deleted outside Terraform.

| Scenario | What Terraform Can Detect | Common Handling Approach |
| --- | --- | --- |
| Operator modifies a tag directly in the cloud console | Actual tag value differs from configuration after refresh | If Terraform should manage that tag, review the plan and apply to restore the configured tag |
| Operator modifies an attribute managed by Terraform | Provider reads the new value and plan shows the discrepancy | Update configuration if the change was intentional; otherwise, consider applying the plan to restore desired state |
| Resource is deleted outside Terraform | Provider reports the object no longer exists | If configuration still declares the resource, plan typically proposes recreating it |
| Resource was created manually and is not in state | Terraform lacks a mapping to manage that object | Declare the matching resource and import the object into state before applying further changes |
| Resource is renamed in configuration | The new address may be treated as a new resource and the old address removed | Use a `moved` block or `terraform state mv` to inform Terraform of the address change |
| Attribute changed automatically by the platform | Provider may read the new value; not every value is controlled by configuration | Determine whether it is a provider-managed attribute or one that needs to match configuration |

Terraform can only detect changes that the provider can read and represent in its schema. Some attributes are computed, hidden, or cannot be fully read back; therefore, a `plan` output is not proof that every platform detail has been checked.

### Accepting External Changes with refresh-only

Not every drift needs to be reverted. In some cases, a manual change was intentional and the configuration needs to be updated to reflect that decision. First, determine whether the new value should become the long-term desired state.

Refresh-only mode allows reviewing and recording observed changes into state without asking Terraform to modify infrastructure:

```bash
terraform plan -refresh-only
terraform apply -refresh-only
```

The first command creates a plan to update state information based on what providers read. The second command performs the state update after operator review. It neither reverts the resource to the configuration nor edits the configuration itself. If the change should be retained, update the corresponding HCL so future `plan` runs do not keep proposing to restore the old value.

In standard workflows, do not disable refresh just to shorten the plan. The `-refresh=false` option can cause plans to rely on stale information and miss drift; use it only when you fully understand the consequences and have a specific operational reason.

### Limiting Selected Attributes with lifecycle

Some resources can use `lifecycle.ignore_changes` so Terraform ignores changes to specified attributes during update planning. For example, if another system is authorized to adjust a specific tag:

```hcl
resource "aws_instance" "web" {
  ami           = "ami-0123456789abcdef0"
  instance_type = "t3.micro"

  tags = {
    Name       = "web-demo"
    ManagedBy  = "terraform"
  }

  lifecycle {
    ignore_changes = [tags["ManagedBy"]]
  }
}
```

This option requires clear boundaries of responsibility. When ignoring an attribute, Terraform will not proactively remediate drift on that attribute in standard update plans. If used too broadly, configuration and infrastructure can diverge long-term without operators receiving the expected corrective plan.

## 6. Resource Addresses and State Mappings

Terraform identifies resources by logical addresses, for example:

```text
aws_instance.web
module.network.aws_subnet.private[0]
aws_instance.worker["batch"]
```

State uses these addresses to link configuration to remote objects. Thus, renaming a resource can change management semantics even though the cloud object remains untouched. For example, renaming `aws_instance.web` to `aws_instance.frontend` without informing Terraform can cause the plan to show one resource to create and one resource to destroy.

In Terraform versions supporting the `moved` block, you can declare address transitions in configuration:

```hcl
moved {
  from = aws_instance.web
  to   = aws_instance.frontend
}

resource "aws_instance" "frontend" {
  ami           = "ami-0123456789abcdef0"
  instance_type = "t3.micro"
}
```

During planning, Terraform understands that the resource moved from the old address to the new address and can preserve the remote object. For one-time state moves, `terraform state mv` can also be used, but configuration and state changes must be coordinated carefully. In team workflows, `moved` blocks are typically easier to review and reproduce because address changes are recorded in source code.

If state loses the mapping to an object that still exists, Terraform may propose creating a new object when it sees an unmanaged resource in configuration. Before running `apply`, restore state from a backup or import the existing object into the right address. Importing attaches an existing remote object to a resource in configuration; it does not automatically write the full desired configuration for the operator.

## 7. Verification Workflow from Configuration to Infrastructure

A basic workflow to keep configuration, state, and infrastructure aligned can be executed in the following steps:

```bash
# Initialize working directory and required backend/providers
terraform init

# Check configuration formatting and validity
terraform fmt -check
terraform validate

# Create a plan and save it to a file for review
terraform plan -out=tfplan

# Inspect the saved plan
terraform show tfplan

# After the plan is approved, apply that exact plan
terraform apply tfplan

# Verify whether any further changes remain to be handled
terraform plan
```

When reviewing `plan`, verify which resources are created, updated, replaced, or deleted; which attributes trigger the actions; whether sensitive values are exposed; and whether the changes affect shared resources or critical environments. Saved plan files can also contain sensitive data, so protect them as access-restricted artifacts.

In CI/CD, a pipeline can run configuration checks and generate a plan during the review stage. Once an authorized approver signs off, the pipeline applies the exact approved plan in the right environment and workspace. This ties review results directly to specific deployment actions. If state or platform conditions change and invalidate the plan, generate and review a new plan.

## 8. Protecting State to Maintain Accurate Mappings

Because state holds critical mappings between Terraform addresses and real resources, losing or overwriting state can prevent Terraform from accurately recognizing existing objects. Several operational principles should be followed:

- For teams, prefer a suitable remote backend so multiple people share a unified state. The backend must provide managed storage and access controls.
- Enable and use state locking if supported by the backend. Locking prevents concurrent state writes from overwriting or corrupting state.
- Ensure versioning or recoverable backups exist; restrict state read and write permissions by role.
- Never commit state or plan files containing sensitive data to public repositories. Do not share state over unsecured channels.
- Do not manually edit state JSON in routine workflows. Use `terraform state` commands or controlled import/move workflows when mappings need adjustment.

To inspect state contents within granted permissions, you can run:

```bash
terraform state list
terraform state show aws_instance.web
```

`state list` displays the addresses currently managed in state; `state show` displays details for a specific address. The output may contain sensitive values, so only run and share them in appropriate environments.

## 9. Misconceptions to Avoid

**"State is the desired state."** Incorrect. Configuration and inputs produce the desired state; state records mappings and data Terraform already knows about resources.

**"State always reflects current infrastructure."** Incorrect. Changes outside Terraform may not be recorded in state until a refresh occurs. Providers also have limits on what data they can read.

**"Running `plan` modifies infrastructure."** Incorrect. `plan` generates a proposal. `apply` executes approved changes; specifically, `apply -refresh-only` updates state from observed data without modifying infrastructure.

**"Resources already existing in the cloud are automatically managed by Terraform."** Incorrect. Terraform needs a mapping in state. Existing resources typically must be imported into the corresponding resource address before being managed via configuration.

**"Renaming a resource block is just changing a label."** Incorrect. A resource address is part of its management identity in state. Use an address migration mechanism to prevent Terraform from interpreting it as destroy and recreate.

## 10. Self-Check Questions

1. A resource in HCL specifies `instance_type = "t3.micro"`, but an operator changes the virtual machine in the cloud console to `t3.small`. Before the next refresh, what value might state still hold? Why?
2. When `terraform plan` detects drift, what determines whether Terraform proposes restoring the configuration, updating state, or taking no action?
3. A virtual machine already exists but is not yet managed in state. What step must be taken before Terraform can manage that virtual machine?
4. Why does renaming `aws_instance.web` to `aws_instance.frontend` need to be handled as a resource address change?
5. When are `terraform plan -refresh-only` and `terraform apply -refresh-only` useful? Do these two commands modify resources in the cloud?
6. Why are a remote backend with state locking and access control important when multiple people operate on the same module?

When you can answer these questions, you will be able to explain why Terraform requires both configuration and state, how providers help reconcile against real infrastructure, and how to read a plan to decide which changes should be applied.
