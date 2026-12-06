# Mapping Identities in Code to Existing Resources

Many environments already have resources created manually, by scripts, or by another tool before a team adopts Infrastructure as Code (IaC). In such cases, the resource already exists on the platform, but the IaC tool's state does not yet know which declaration in code it belongs to. If you simply add a declaration and apply, the tool may attempt to create a new resource instead of adopting the existing one.

To manage safely, a clear link must be established between the **resource address in code** and the **identity of the real object**. In Terraform, this operation is usually called import. Importing updates state so Terraform knows a configuration address represents an existing resource. It is a controlled transfer of management authority, not a resource creation operation.

In the **DEVOPS_IAC_FUNDAMENTALS** module, accurate mapping ensures state reflects real infrastructure, supports change planning, enables drift detection, and keeps environments consistent across applies.

## Two pieces of information required to create a mapping

When importing a resource, you must determine two components accurately:

- **Configuration address (resource address):** the logical location of the declaration in Terraform, such as `aws_s3_bucket.artifacts` or `module.network.aws_vpc.main`.
- **Target system ID (import ID):** the identifier the provider uses to locate the exact existing object, such as a bucket name, VPC ID, ARN, or a composite string of multiple attributes.

For example, an existing bucket on AWS is named `company-legacy-artifacts`. The team wants to manage that bucket with the declaration `aws_s3_bucket.artifacts`:

```hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = "company-legacy-artifacts"
}
```

The configuration address is `aws_s3_bucket.artifacts`. For the AWS provider's `aws_s3_bucket` resource, the import ID is typically the bucket name:

```text
company-legacy-artifacts
```

An import ID is not always a uniform `id` field across all resources. The format is defined by each provider; some resources use a name, others use an API ID, ARN, or composite ID. Always check the import documentation for the exact resource and provider version in use.

## How does import create a binding in state?

State stores the relationship between a configuration address and a remote object. Before import, Terraform has no binding for the existing bucket. After import, state records that the address `aws_s3_bucket.artifacts` manages the bucket `company-legacy-artifacts`.

```text
Before import

Configuration code                  AWS
aws_s3_bucket.artifacts             bucket company-legacy-artifacts
        |                                      |
        +------ no binding in state yet -------+

After import

Configuration code                  Terraform state              AWS
aws_s3_bucket.artifacts  ---------> remote ID/name ------------> bucket
                                  company-legacy-artifacts
```

Terraform can use this binding to read current attributes, compare them against the configuration, and calculate a change plan. Importing does not mean every attribute already matches the code; after adoption, the team still needs to review and adjust the configuration.

## Preparing before import

Importing modifies state and establishes which tool will manage a resource. Before executing it, prepare by:

1. **Identifying the exact object:** check the name/ID, account or project, region, subscription, and provider alias.
2. **Checking ownership:** ask the team operating the resource and verify whether it is already managed by another state.
3. **Inventorying actual configuration:** read critical attributes such as networking, encryption, policies, tags, versioning, backup, and lifecycle.
4. **Choosing the target address:** decide whether the resource belongs in the root module, a child module, or an instance in `for_each`/`count`.
5. **Writing the corresponding declaration:** create the resource block with desired attributes and required inputs.
6. **Protecting state:** verify the right backend, working locking if supported, appropriate write permissions, and backups per procedure.
7. **Planning changes:** decide whether the resource should remain unchanged after import or have specific attributes intentionally adjusted.

Do not import based solely on a name that looks right. A valid ID in another account or region can still cause the team to bind the wrong object. Verify via the platform's API/CLI and confirm the provider context before modifying state.

## Method 1: using an import block

Terraform supports `import` blocks to declare import operations within configuration. This fits Git- and CI/CD-based review workflows because the import intent is stored with the code and appears in the plan.

Example with an existing bucket:

```hcl
resource "aws_s3_bucket" "artifacts" {
  bucket = "company-legacy-artifacts"

  tags = {
    ManagedBy = "terraform"
    Purpose   = "build-artifacts"
  }
}

import {
  to = aws_s3_bucket.artifacts
  id = "company-legacy-artifacts"
}
```

Where:

- `to` is the resource address in the configuration that the object will be bound to.
- `id` is the import ID according to AWS provider conventions for this resource.
- The `resource` block describes the desired configuration after Terraform adopts the resource.

Typical workflow:

```bash
terraform init
terraform validate
terraform plan -out=import.tfplan
terraform show import.tfplan
terraform apply import.tfplan
```

The plan must be read carefully. A plan may include the import action alongside attribute updates, replacements, or even deletions if the configuration does not match. Do not apply simply because you see an import line. Proceed only when the proposed actions match your adoption intent and all additional changes are understood and approved.

After the import succeeds, the `import` block may be removed if the organization does not need to keep import history declarations in configuration. Many teams keep import blocks for a period for review, traceability, and reproducibility; align on a repository convention.

## Method 2: using the `terraform import` command

The Terraform CLI also provides a command to import directly into the current state:

```bash
terraform import aws_s3_bucket.artifacts company-legacy-artifacts
```

The command takes the configuration address and the import ID. The corresponding resource block must already be declared in the configuration. The CLI command creates the binding in state but **does not automatically generate the full resource configuration**. After importing, inspect state and write/adjust the configuration to reflect the desired attributes accurately.

Example post-import checks:

```bash
terraform state list
terraform state show aws_s3_bucket.artifacts
terraform plan
```

`terraform state list` shows the addresses being managed. `terraform state show` displays state attributes for the specified address. `terraform plan` helps determine whether the current configuration matches the resource.

CLI import is useful for controlled operations or manual onboarding workflows. For changes requiring Git review and persistence, `import` blocks usually make intent clearer because reviewers can see both the target address and import ID before apply.

## Choosing the right address with modules, `for_each`, and `count`

The target address must point to the exact instance the configuration creates.

### Resources inside a module

If the resource resides in a child module, the address must include the module path:

```hcl
module "storage" {
  source = "./modules/storage"
}

import {
  to = module.storage.aws_s3_bucket.artifacts
  id = "company-legacy-artifacts"
}
```

The `aws_s3_bucket.artifacts` resource must be declared inside the `storage` module. An `import` block in the root module can reference the full address of the child resource.

### Resources using `for_each`

When a resource uses `for_each`, the address includes the instance key:

```hcl
resource "aws_s3_bucket" "logs" {
  for_each = toset(["development", "production"])
  bucket   = "company-${each.key}-logs"
}

import {
  to = aws_s3_bucket.logs["production"]
  id = "company-production-logs"
}
```

Here, only the production bucket is bound to `aws_s3_bucket.logs["production"]`. If importing multiple instances, each object requires its corresponding address and ID.

### Resources using `count`

With `count`, the address includes the index:

```hcl
resource "aws_instance" "worker" {
  count         = 2
  ami           = var.ami_id
  instance_type = "t3.small"
}

import {
  to = aws_instance.worker[0]
  id = "i-0123456789abcdef0"
}
```

Confirm that the imported instance belongs at that exact index and that the index meaning is stable. If a list or ordering changes, addresses can shift and require handling with an appropriate address-move mechanism.

## Reconciling configuration after import

Import only creates the binding in state; the configuration may not yet reflect all current attributes. After import, a plan may propose updates to align the resource with the code.

A typical reconciliation workflow includes:

1. Reading state after import with `terraform state show`.
2. Comparing critical attributes against the resource configuration.
3. Identifying which attributes must be declared and which are defaulted or computed by the provider/API.
4. Running plan to inspect discrepancies.
5. Adjusting the configuration if the plan shows unintended changes.
6. Repeating until the plan reflects the intended desired state.

Do not mechanically copy every attribute displayed in state into code. Some attributes are computed, read-only, or normalized by the provider. Conversely, attributes critical to security and data—such as encryption, public access, retention, backup, or deletion protection—must be explicitly reviewed.

Some Terraform versions offer an option to generate suggested configuration during an import plan, such as `-generate-config-out`. If used, treat the output as a draft requiring review: check the provider schema, remove unnecessary attributes, standardize names/variables/modules, and verify the plan before applying. Never treat auto-generated configuration as a final design.

## Importing resources managed elsewhere

A resource may already exist in the state of another Terraform project. You should not import the same object into a new state while the old state continues managing and retaining permission to modify it. Two states owning the same remote object can produce conflicting plans, overwrite configuration, or cause unintended resource deletion.

Transferring ownership requires a plan:

1. Identify the current state and address managing the resource.
2. Agree on a change freeze window and the receiving owner team.
3. Back up both old and new states following data protection procedures.
4. Choose the transfer method: move the binding with appropriate state operations, or remove the binding from the old state and import into the new state.
5. Verify that the old state no longer manages the object after handoff and that the new state holds the correct binding.
6. Run plan on both sides to confirm no unintended create/delete actions exist.

`terraform state rm` removes the binding from the current state without deleting the remote resource. This command can be useful during ownership transfer, but it must target the right state at the right time. If the resource remains in the old state's configuration, subsequent plans there will propose recreating the resource because Terraform no longer has a binding. Update the configuration or handoff workflow accordingly.

If you are only changing the address of the same resource within a single state, consider a `moved` block or `terraform state mv`. That is a management address move; it differs from importing an object that has no binding in the target state.

## Limitations and risks to understand

- **Import does not create resources:** it binds an existing object into state.
- **Import does not automatically sync all configuration:** plans after import may propose updates or replacements.
- **Import IDs depend on the provider:** the same conceptual resource type in another provider may use a different ID format.
- **Not all resources support import identically:** check documentation for the exact provider and version.
- **One object should have only one state owner:** avoid multiple states controlling the same remote object.
- **State may contain sensitive data:** protect backends, backups, plan files, and access permissions.
- **Importing from the wrong account or region can bind the wrong object:** verify provider aliases and scope before acting.
- **Never apply blindly after import:** carefully read update, replace, and destroy actions in the plan.

## Checklist for adopting existing resources

| Step | What to verify | Evidence |
| --- | --- | --- |
| 1. Inventory | Which resources will be brought into IaC? | List of names, IDs, types, and owners |
| 2. Scope | Right account, project, region, and provider alias? | Query results from the platform |
| 3. Ownership | Is any state or tool already managing the resource? | State list, repositories, and owner confirmation |
| 4. Address | Is the target configuration address accurate? | Resource block and module path |
| 5. Import ID | Does the ID match the provider format? | Provider documentation and API query |
| 6. State safety | Are backend, locking, backup, and permissions ready? | Backend configuration and backup procedure |
| 7. Plan | Are there any unintended change actions? | Reviewed plan |
| 8. Reconcile | Does the configuration reflect desired state? | State show, plan, and attribute documentation |
| 9. Ownership handoff | Does only one state own the resource? | Inspection results of old and new states |

## Complete workflow example

Suppose a team discovers an artifact storage bucket created earlier via the console. The team wants to bring the bucket under Terraform while keeping existing data and policies intact.

**Step 1: verify the object.** Use the AWS CLI or console to check the bucket name, account, region, versioning, encryption, public access block, lifecycle, and bucket policy. Record the owner and confirm the bucket is not managed by another state.

**Step 2: declare the resource.** Write `aws_s3_bucket.artifacts` with key settings matching the desired state. Related settings like versioning, encryption, or public access may be managed as separate resources depending on the current provider schema.

**Step 3: declare the import.** Add an `import` block with address `aws_s3_bucket.artifacts` and ID set to the bucket name per AWS provider documentation.

**Step 4: create and review the plan.** Check that the plan indicates the bucket will be imported, and inspect whether any updates or replacements are proposed. If the plan proposes changing policies, encryption, or data-impacting attributes that the team did not intend, stop to adjust and review the configuration.

**Step 5: apply and verify.** Apply the approved plan, then use `terraform state show` to confirm the binding and run plan again. The goal is zero unexpected changes within the managed resource scope.

This workflow brings an existing resource under IaC management without creating a duplicate. Adoption is complete only when state, code, and ownership are consistent.

## Self-check exercise

A team wants to manage an existing VPC with Terraform. The VPC is in the production account, owned by the Network team, and has ID `vpc-0123456789abcdef0`. The Application team wants to create a new subnet inside that VPC.

Identify:

1. Which resource address belongs in the Network configuration and which import ID should be used?
2. What information must the team verify before importing?
3. If the VPC is already managed by a Network state, how should the Application team reference the VPC instead of importing the same VPC into the Application state?
4. After importing, the plan proposes changing the VPC's CIDR. What should the team do before applying?
5. Why does `terraform state rm` not equal deleting the VPC on AWS?

Hint: resource address and import ID are two different values; verify account, region, and owner before operating. If the VPC remains in the Network state, the Application team should consume a published ID/output or use a data source to read the VPC. A plan proposing a CIDR change must be stopped and investigated because it may be destructive or inconsistent with adoption intent. `state rm` only removes the binding from state without calling the resource deletion API.

When adopting existing infrastructure, establish the right **address in code, import ID, owning state, and desired state**. Import creates the initial binding; the plan and configuration reconciliation confirm the resource is managed properly. Clarifying ownership and protecting state allows existing infrastructure to be brought under IaC while keeping its lifecycle under control.
