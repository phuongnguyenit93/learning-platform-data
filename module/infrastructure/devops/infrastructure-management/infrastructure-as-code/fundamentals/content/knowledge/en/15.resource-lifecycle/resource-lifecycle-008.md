# Renaming or Restructuring Code While Keeping Real Resources

As Infrastructure as Code (IaC) evolves, teams frequently need to rename resources, move resources into different modules, reorganize directories, or change `for_each` keys. These changes may only aim to make code easier to understand and maintain. However, Terraform identifies managed resources through their addresses in configuration and state. If an address changes without informing state, Terraform may interpret the new declaration as a resource to create and the old address as a resource to destroy.

To refactor code structure while keeping real resources intact, move the **management address in state** from the old location to the new location. With Terraform, you can declare moves using a `moved` block or perform them directly with `terraform state mv`. Both approaches change the binding in state; they do not rename physical objects or recreate objects on the platform.

In the **DEVOPS_IAC_FUNDAMENTALS** module, this technique supports organizing IaC code long-term while keeping state consistent, reducing replacement risk, and preserving production infrastructure lifecycles.

## Code Addresses vs. Physical Resource Identity

Terraform manages a resource via a logical address, for example:

```text
aws_instance.web
module.network.aws_vpc.main
aws_instance.worker[0]
aws_instance.worker["batch"]
```

An address can include a module path, resource type, local name, and instance index or key. State binds that address to a concrete object on the platform, such as an instance ID or VPC ID.

For example:

```text
Address in configuration       Terraform state       AWS Resource
aws_instance.web        --->   i-0123abcd...    ---> EC2 instance
```

The name `web` is a local label chosen by the configuration author. AWS does not need to rename the instance when this label changes. If you only change the configuration address from `aws_instance.web` to `aws_instance.application` and move the binding properly, the same instance ID continues to be managed at the new address.

This differs from changing a physical attribute of the resource:

```hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = "company-build-artifacts"
}
```

Renaming the label `artifacts` to `build_storage` only changes the configuration address. Changing the `bucket` value may rename the actual bucket or force creating a different resource, depending on the API and provider. When reviewing a refactor, identify exactly what changed: the HCL label, module path, instance key, or a remote object attribute.

## When Do Addresses Need to Be Moved?

Common scenarios:

- Renaming a resource to reflect a new role or naming convention.
- Moving a resource from the root module into a child module or between modules.
- Renaming a module to clarify responsibility scope.
- Converting a single resource to `count` or `for_each`.
- Changing a `count` index or `for_each` key when collection structure changes.
- Splitting or merging declaration groups during code reorganization when resource addresses must change.

For example, initial code:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

After refactoring, the team wants to use the name `application`:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

Renaming the block without moving the address in state can cause Terraform to propose creating `aws_instance.application` and deleting `aws_instance.web`. That is not the intended result if the goal is solely logical renaming.

## Using `moved` Blocks to Declare Refactors

Terraform supports the `moved` block to describe the old address and new address. This feature is supported in Terraform 1.1.0 and later.

Example renaming a resource:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"
}

moved {
  from = aws_instance.web
  to   = aws_instance.application
}
```

When Terraform plans, the block indicates that the binding from `aws_instance.web` should move to `aws_instance.application`. During apply, state is updated so the new address continues representing the same instance. Terraform does not need to call APIs to create another EC2 instance just because the resource label changed.

`from` is the pre-refactor address; `to` is the post-refactor address. The target address must match a declaration present in the configuration. If the target address is already managed in state by another object, the move may be rejected due to conflict.

### Moving a Resource into a Module

Suppose a resource originally lived in the root module:

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}
```

Later, the team moves the declaration into the `network` module:

```hcl
module "network" {
  source    = "./modules/network"
  vpc_cidr  = var.vpc_cidr
}

moved {
  from = aws_vpc.main
  to   = module.network.aws_vpc.main
}
```

Inside `./modules/network`, the resource is still declared with the internal address `aws_vpc.main`. The full address at the root is `module.network.aws_vpc.main`. The `moved` block at the root connects the old address to the new address.

When moving an entire module, you can move the module address:

```hcl
moved {
  from = module.network
  to   = module.platform_network
}
```

This works well when the whole module is renamed or relocated while resources inside retain their corresponding structure. If only a subset of resources is moved or internal structure also changes, declare specific mappings and inspect the plan to ensure every instance maps correctly.

### Migrating an Instance from `count` to `for_each`

Suppose a resource originally used `count`:

```hcl
resource "aws_instance" "worker" {
  count         = 1
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

The instance address is `aws_instance.worker[0]`. After refactoring, the team wants to use meaningful keys:

```hcl
resource "aws_instance" "worker" {
  for_each = {
    primary = "t3.small"
  }

  ami           = var.ami_id
  instance_type = each.value
}

moved {
  from = aws_instance.worker[0]
  to   = aws_instance.worker["primary"]
}
```

The block moves the binding from index `0` to the instance keyed `primary`. With multiple instances, determine each instance's mapping by its actual identity or role. Do not assume a `count` index and a `for_each` key share the same meaning just because they sit at the same list position.

### Changing a `for_each` Key

If the old key was `batch` and the team wants to rename it to `background`, the state address also changes:

```hcl
resource "aws_instance" "worker" {
  for_each = {
    background = "t3.medium"
  }

  ami           = var.ami_id
  instance_type = each.value
}

moved {
  from = aws_instance.worker["batch"]
  to   = aws_instance.worker["background"]
}
```

Renaming a key must reflect the same logical instance. If `batch` is being retired and `background` is a new machine for a different purpose, do not use `moved` to force two distinct objects into one. Distinguish address refactoring from intentional business changes.

## Using `terraform state mv` When Appropriate

`terraform state mv` changes the address of an object recorded in state. For example:

```bash
terraform state mv 'aws_instance.web' 'aws_instance.application'
```

This command moves the binding from the old address to the new address in the currently selected state. It does not create, delete, or alter attributes of the instance on AWS.

This command can be used when:

- The Terraform version in the workflow does not yet support `moved` blocks.
- A one-time controlled state move outside configuration is needed.
- Moving resources between addresses or modules within the same state and the workflow requires CLI operations.

Example moving a resource into a module:

```bash
terraform state mv \
  'aws_vpc.main' \
  'module.network.aws_vpc.main'
```

Before running, the new configuration must have the matching target address. Perform it on the right workspace and backend, within an agreed change window, while ensuring no other pipeline or operator is applying against the same state. Backends with locking help prevent some concurrent operations, though they do not replace cross-team change coordination.

### Comparing `moved` Blocks and `terraform state mv`

| Criterion | `moved` Block | `terraform state mv` |
| --- | --- | --- |
| Declaration method | Stores old/new mapping in HCL code | Runs CLI command directly against state |
| Review | Reviewable via pull request and plan | Requires process to log CLI actions and results |
| Execution | Terraform applies binding moves per configuration | Operator runs command to move binding |
| Best suited for | Git-managed refactors, module upgrades | Controlled manual moves or cases requiring CLI |
| Reusability | Module consumers receive mappings on upgrade | Command affects only the selected state at runtime |
| Primary risk | Wrong address mapping or missing instances | Selecting wrong workspace/state or wrong source/target address |

Do not arbitrarily mix both methods for the same mapping. Choose one clear workflow, verify state afterward, and avoid re-running the command once the binding has already moved.

## Changes That Are More Than Address Refactors

A `moved` block only says that an old management address continues under a new address. It does not turn a physical configuration change into a safe refactor.

For example:

```hcl
resource "aws_instance" "application" {
  ami           = var.new_ami_id
  instance_type = "t3.large"
}

moved {
  from = aws_instance.web
  to   = aws_instance.application
}
```

The binding can be moved, yet if `ami` or `instance_type` forces replacement according to provider schema and behavior, the plan may still propose replacing the instance. `moved` does not prevent replacement caused by actual attribute changes.

Similarly, the following changes must be evaluated separately:

- Changing a bucket name, database identifier, or resource name on the target API.
- Changing subnets, VPC, region, or account.
- Changing AMI, image, machine size, or force-new attributes.
- Changing encryption keys, policies, network interfaces, or data configurations.
- Moving a resource to a different provider or changing resource type.

If you refactor addresses and change physical attributes simultaneously, the plan may contain both moves and updates/replacements. Separating the two types of changes into distinct pull requests usually makes review and diagnosis much easier.

## Safe Refactoring Workflow

Before changing addresses, follow these steps:

1. **Define the goal:** clarify whether only names/structure are changing or resource attributes are also changing.
2. **Check Terraform version:** confirm support for `moved` blocks if choosing that approach.
3. **Inventory current addresses:** use `terraform state list` and `terraform state show` to confirm bindings.
4. **Check state and workspace:** verify backend, workspace, account, region, and access permissions.
5. **Protect state:** confirm backend locking and backups per procedure; state may contain sensitive data so protect copies.
6. **Perform code refactor:** rename or move resources/modules and add matching mappings.
7. **Generate a plan:** use the exact tool version, provider, and environment inputs.
8. **Read the plan carefully:** confirm Terraform recognizes the address move; check that there are no unintended creates/destroys/replacements.
9. **Review and apply:** approve the exact plan artifact and apply per environment workflow.
10. **Verify state:** use `terraform state list`, `terraform state show`, and a fresh plan to confirm the new address manages the exact old resource.

Example review cycle:

```bash
terraform state list
terraform state show aws_instance.web
terraform plan -out=refactor.tfplan
terraform show refactor.tfplan
terraform apply refactor.tfplan
terraform state list
terraform plan
```

`terraform state show` and plans can display sensitive attributes; never post outputs or plan files publicly. When using a remote backend, follow the backend's backup and locking policies. Do not pull state onto personal machines unless organizational policy allows it.

## Reading the Plan After Adding `moved` Blocks

When mappings are correct and no other attributes changed, the plan normally shows that the resource has moved from the old address to the new address. The desired outcome is for Terraform to keep managing the same object without creating or deleting it.

Signs to check:

- The plan confirms the old address moves to the new address.
- No destroy/create actions occur solely from renaming labels or module paths.
- Dependent resources still reference the right addresses or outputs.
- No unexpected changes appear on physical attributes.
- No conflicts occur from the target address already being used in state for another resource.

If the plan still proposes destroy/create, stop. Check the `from` and `to` addresses, module paths, instance indices or keys, resource configuration, and Terraform version. Do not apply hoping the provider will recognize it as the same resource.

## Maintaining `moved` Blocks in Shared Modules

If a module is used by multiple teams or repositories, `moved` blocks can help consumers upgrade without running `terraform state mv` themselves. For example, a module renames an internal address from `aws_security_group.app` to `aws_security_group.application`. Keeping the mapping in the new module version lets older consumers' states migrate when they upgrade.

Do not remove `moved` blocks too early in widely distributed modules. Consumers upgrading from older versions may still need those mappings. Before removing them, understand your compatibility policy and the version range your organization supports. For internal-only root configurations, teams can clean up mappings once all relevant states have migrated and no upgrade workflows need the old mappings; this decision should be documented in repository conventions.

A public or shared module may need to retain mapping history long-term to support consumers jumping across multiple old versions. When refactoring across multiple steps, test address transition paths so consumers on supported versions can upgrade safely.

## Constraints and Cautionary Scenarios

- **Target address already exists:** Terraform cannot arbitrarily merge two different bindings into the same address. Clarify which resource will be managed and resolve conflicts first.
- **Changing instance keys:** map each instance accurately; the new key must represent the same logical object.
- **Changing resource type:** do not assume `moved` blocks can move every resource type to another type. Verify state move capabilities supported by the provider and Terraform version; a separate migration process may be needed.
- **Different state/backend:** `moved` blocks operate within the state managed by the current configuration. Moving resources between two states requires a separate handoff process, backups, and coordination so two states do not both own one object.
- **Simultaneous physical changes:** moving does not suppress replacements caused by attribute changes.
- **Different provider or account:** moving addresses does not move resources between accounts, regions, or providers. Check appropriate import/migration workflows.
- **Concurrent state operations:** running a refactor while another pipeline applies can cause conflicts. Coordinate and lock before making changes.
- **Unprotected state copies:** state can contain sensitive data; backups must be encrypted, access-controlled, and stored per policy.

## Common Mistakes

- **Renaming a block and applying immediately.** Terraform may treat the new address as a new resource and the old address as a resource to delete.
- **Confusing HCL labels with physical names.** Renaming `aws_instance.web` is not the same as changing the `name` attribute or service name on the platform.
- **Using `moved` to mask real configuration changes.** Mappings do not prevent replacement when attributes force recreating the resource.
- **Failing to map individual `for_each`/`count` instances.** Wrong instances can be moved or old bindings left unhandled.
- **Running `terraform state mv` in the wrong workspace.** The command may move bindings in a different environment's state than intended.
- **Forgetting to update references and outputs.** Code may still use old module names or addresses in other expressions.
- **Deleting `moved` blocks too soon.** Module consumers who have not yet upgraded from old addresses may hit unintended replacements.
- **Not reading the plan after refactoring.** Syntactically valid code does not guarantee state mapped correctly.

## Self-Check Exercise

A team has the resource `aws_instance.worker[0]` in production state. The team wants to convert the configuration from `count = 1` to `for_each` with key `primary`, while also renaming the module containing the resource from `compute` to `application_compute`. The goal is solely to clarify code structure; the running instance must remain untouched.

Determine:

1. What is the full old address in state?
2. What is the full new address after changing the module and `for_each`?
3. What mapping is needed to move the exact instance?
4. Which attributes must stay unchanged to avoid physical replacement?
5. What evidence in the plan proves only an address move occurs?
6. Which workspace, backend, backup, and pipeline checks are needed before applying?

Hint: identify the complete source and target addresses, including the module path and instance key. Use an appropriate `moved` block if the Terraform version supports it; keep physical attributes unchanged during this refactor. Generate the plan against the right production state and stop if destroy/create appears. After applying, verify the instance ID did not change and the new state address manages the exact object.

When renaming or restructuring IaC code, distinguish **refactoring management addresses** from **modifying real resources**. Use `moved` blocks or `terraform state mv` to transfer bindings, review the plan before applying, and verify state after the change. Following these steps lets code evolve toward new architecture while keeping running infrastructure intact.
