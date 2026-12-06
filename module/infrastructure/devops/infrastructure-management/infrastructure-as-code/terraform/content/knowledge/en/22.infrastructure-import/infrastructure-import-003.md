# Determining Configuration Addresses and Import Identifiers from Provider Documentation

When importing an existing resource into Terraform, you must determine two independent values accurately: the **resource address in the Terraform configuration** and the **import identifier required by the provider**. The address tells Terraform where to manage the object in configuration and state; the import identifier helps the provider locate the right object on the target platform. Getting either one wrong can cause the import to fail or bring the wrong resource into state.

In module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, import is the step that brings infrastructure created outside Terraform into the management workflow of configuration, state, plan, and apply. This lesson belongs to the **Infrastructure Import** chapter and guides you through reading provider documentation to find the import format, constructing resource addresses matching modules and instances, selecting the right identifier, and verifying the results after importing.

## 1. Distinguishing resource address and import identifier

An import operation requires two pieces of information:

- **Resource address:** the position of the resource in Terraform configuration and state, such as `aws_instance.web` or `module.compute.aws_instance.web`.
- **Import identifier:** the value the provider uses to identify the remote object, such as an instance ID, bucket name, ARM resource ID, or a composite ID string following the resource's convention.

Illustrative example:

```text
Terraform resource address: aws_instance.web
Provider import identifier: i-0123456789abcdef0
Remote object: EC2 instance in AWS
```

These two values are not interchangeable. `aws_instance.web` is not the ID of the EC2 instance; `i-0123456789abcdef0` is not the resource address in the configuration either.

| Concept | Where it is used | Example |
|---|---|---|
| Resource type | Resource block declaration | `aws_instance` |
| Resource name | Local identifier inside a module | `web` |
| Resource address | Identifies resource location in config/state | `module.compute.aws_instance.web` |
| Import identifier | Used by the provider to find the remote object | `i-0123456789abcdef0` |
| Remote object ID | Assigned or used by the target platform to identify the object | Instance ID, ARN, ARM ID |

Before running import, answer two questions:

1. At which address will the resource be declared in the Terraform configuration?
2. According to the documentation of the exact provider and resource type, what value does the provider require to import that object?

## 2. Finding the import format in provider documentation

There is no single universal import identifier format for all resources. Each provider and resource type may use a different style. One resource may be imported by a simple ID, whereas another requires a name, ARN, full path, or a composite string of multiple components.

### 2.1. Opening the exact documentation for the resource type

Lookup process:

1. Identify the resource type in the configuration, such as `aws_instance`, `aws_s3_bucket`, or `azurerm_resource_group`.
2. Open the documentation for the exact provider source, such as `hashicorp/aws` or `hashicorp/azurerm`.
3. Locate the documentation page for that exact resource type.
4. Find the **Import** section or import examples on that page.
5. Read the ID format, required components, and import examples.
6. Match the format against the real object in the account, subscription, project, and region you are operating in.

Examples of official documentation:

- [AWS provider: aws_instance](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/instance)
- [AWS provider: aws_s3_bucket](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/s3_bucket)
- [AzureRM provider documentation](https://registry.terraform.io/providers/hashicorp/azurerm/latest/docs)

Provider documentation is the authoritative source for the import format of the resource type and provider version in use. Do not guess an identifier from the resource name alone or from how another resource is imported.

### 2.2. Identifying the exact resource type and provider source

Resource names usually have a prefix hinting at the provider, but you should cross-check against `required_providers` and the actual provider mapping.

Example:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 6.0"
    }

    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
  }
}
```

`aws_instance` belongs to the AWS provider; `azurerm_resource_group` belongs to the AzureRM provider. If the configuration uses provider aliases or multiple accounts/regions, you must identify which provider configuration manages that resource.

A valid identifier imported using a provider configuration pointing to the wrong account or region may fail to find the object, or in some cases mistakenly point to an object with the same identifier in another environment.

### 2.3. Reading import examples as a format template

Resource documentation usually provides an example command of the form:

```shell
terraform import RESOURCE_ADDRESS IMPORT_ID
```

Identify in the example:

- `RESOURCE_ADDRESS` is the configuration address at which the resource will be managed.
- `IMPORT_ID` is the format required by the provider.
- The ID value may be a single string or consist of multiple components in a specific order.

If the documentation says the ID is an ARN, use the full ARN. If it requires a resource name, do not substitute the Terraform address. If it requires combining a parent ID and a child ID, preserve the exact order, delimiter, and formatting.

Do not use the import example of another resource as the basis for the resource you are handling.

## 3. Determining the resource address in configuration

A resource address is built from the module path, resource type, resource name, and optionally an instance key. Determine the address before importing so state places the object in the right position.

### 3.1. Resource in the root module

For a resource block:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

The resource address is:

```text
aws_instance.web
```

The filename containing the block does not affect the address. Resources in the root module do not have a `module.<name>` prefix.

### 3.2. Resource inside a child module

Suppose the root module calls a child module:

```hcl
module "compute" {
  source = "./modules/compute"

  ami_id = var.ami_id
}
```

Inside the module directory is:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

The full address is:

```text
module.compute.aws_instance.web
```

If modules are nested multiple levels deep, the address includes the entire module path, for example:

```text
module.platform.module.compute.aws_instance.web
```

Do not import into the root address `aws_instance.web` if the resource is configured inside a child module. The resource address must match the current module structure.

### 3.3. Resource using count

If a resource uses `count`:

```hcl
resource "aws_instance" "worker" {
  count         = 2
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

The instance addresses are:

```text
aws_instance.worker[0]
aws_instance.worker[1]
```

Each instance has its own address. When importing a specific object, pick the exact index the configuration will use for that object.

CLI commands should wrap addresses containing brackets in single quotes so the shell does not interpret the characters:

```shell
terraform import 'aws_instance.worker[0]' i-0123456789abcdef0
```

Before importing multiple instances, create a mapping table between indices and remote objects. Do not rely on the order returned by an API if that order is unstable.

### 3.4. Resource using for_each

If a resource uses `for_each`:

```hcl
resource "aws_instance" "service" {
  for_each = {
    api   = "t3.small"
    batch = "t3.medium"
  }

  ami           = var.ami_id
  instance_type = each.value
}
```

The addresses are:

```text
aws_instance.service["api"]
aws_instance.service["batch"]
```

When importing, the key must match the key in `for_each`:

```shell
terraform import 'aws_instance.service["api"]' i-0123456789abcdef0
```

The key is part of the resource address and becomes the instance's identity in state. Choose meaningful, stable keys that are easy to cross-reference with external systems.

### 3.5. Module instance using count or for_each

A module block can also create multiple instances. Example:

```hcl
module "service" {
  for_each = var.services
  source   = "./modules/service"
}
```

A resource inside the module has the address:

```text
module.service["api"].aws_instance.web
```

The import address must include both the module instance key and the internal resource address. Missing the key or using the wrong key can prevent Terraform from finding the target resource in the configuration.

## 4. Determining the import identifier by resource type

Providers may require various forms of identifiers. The following table summarizes common formats to guide lookup; the actual format must always follow the **Import** section for the exact resource in the provider documentation.

| Identifier form | Illustrative example | What to confirm |
|---|---|---|
| Cloud-assigned ID | `i-0123456789abcdef0` | Right resource type, account, and region |
| Unique name | `company-prod-logs` | Uniqueness scope of the name and case-sensitivity rules |
| ARN | `arn:aws:...` | Right partition, account, region, service, and resource path |
| Full resource path | `/subscriptions/.../resourceGroups/...` | Right subscription, resource group, and provider format |
| Composite string | `parent-id/child-id` | Right components, order, and delimiter per documentation |
| Numeric or business ID | `12345678` | Namespace scope and how the provider looks it up |

### 4.1. Platform-assigned IDs

Some resources use IDs assigned by the platform API. For example, an EC2 instance in AWS is commonly identified by its instance ID:

```shell
terraform import aws_instance.web i-0123456789abcdef0
```

This is only an example of the identifier form. In real operations, use the ID retrieved from the right account and region, and confirm the provider configuration points to the same scope.

### 4.2. Resource names

Some resources use a name as the import identifier. For example, an S3 bucket is commonly imported by bucket name:

```shell
terraform import aws_s3_bucket.logs company-prod-logs
```

Do not add an ARN or prefix to the name if the resource documentation requires a plain name. Names may be globally unique or unique only within a scope; check the service's rules.

### 4.3. ARNs or full resource IDs

Some resources require an ARN or full identifier path. When copying the identifier, keep all components intact, including partition, account, region, resource group, or subpaths if present.

For example, Azure typically represents resources with an ARM resource ID of the form:

```text
/subscriptions/<subscription-id>/resourceGroups/<resource-group>/providers/<namespace>/<type>/<name>
```

Do not shorten an ARM resource ID to just the resource group name if the documentation requires the full resource ID.

### 4.4. Composite import IDs

Some resources do not have a single ID sufficient for identification. The provider may require combining multiple values, such as a parent object ID with a child object's name or ID.

When encountering a composite ID, accurately record:

- The first and second components.
- The order of components.
- The delimiter such as `/`, `:`, `,`, or another string.
- Escaping rules if a component contains the delimiter.
- How to distinguish parent, child, account, or scope IDs.

Do not invent a composite ID by guessing. A plausible-looking string may still be parsed by the provider as a different resource or rejected.

## 5. Cross-checking the remote object before import

Before bringing a resource into state, confirm that the remote object is the right one and is not already managed by Terraform at another address in the same state.

### 5.1. Confirming environment scope

Verify the following details:

- Cloud account, subscription, project, or tenant.
- Region or location.
- Terraform backend and workspace currently in use.
- Provider configuration and alias.
- Resource type and remote object ID.
- Owner or system currently responsible for managing the resource.

The environment name in the terminal or workspace name is not enough to prove the provider is pointing to the right account. Verify using authentication configuration and the account info returned by the provider/API.

### 5.2. Verifying the object exists

Use the platform console, CLI, or API to confirm:

- The resource exists and is in an appropriate state.
- The copied identifier is accurate.
- Key attributes such as name, region, network, encryption, or tags match expectations.
- The resource does not belong to another environment with a similar name.
- The resource is not already managed in the current state at another address.

If the resource is already managed by Terraform, importing it again can create two state addresses pointing to the same remote object. This state must be avoided because subsequent operations may conflict.

### 5.3. Checking state before import

You can inspect the current workspace and addresses:

```shell
terraform workspace show
terraform state list
```

Search for related resource types or IDs in state. With a remote backend, ensure you are connected to the right backend and workspace before reading or modifying state.

If you need to inspect an already managed object, use:

```shell
terraform state show 'aws_instance.web'
```

Do not delete a state entry just to re-import without an ownership transfer plan and backup. State operations can cause Terraform to lose its mapping to an existing resource.

## 6. Declaring resource configuration matching the real object

Import only puts the mapping between the Terraform address and remote object into state. It does not automatically generate a complete configuration and does not ensure HCL attributes match the actual resource.

Example resource block:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = "company-prod-logs"

  tags = {
    Environment = "production"
    ManagedBy   = "Terraform"
  }
}
```

If the actual bucket has versioning, encryption, lifecycle, ownership controls, or a policy, those configuration parts must be evaluated and added according to management requirements. Do not assume that having only the bucket name is enough to reflect the entire existing configuration.

### 6.1. Distinguishing arguments, computed attributes, and defaults

When reading resource documentation, pay attention to:

- **Required arguments:** mandatory configuration attributes.
- **Optional arguments:** configurable attributes that usually have a default or default behavior.
- **Computed attributes:** values the provider reads from the remote object, which typically do not need to be assigned in HCL.
- **Optional and computed:** attributes that can either be configured or inferred by the provider.
- **Deprecated arguments:** legacy attributes that may need replacement when managing the resource.

After import, if HCL omits an attribute whose actual value differs from the default applied by the provider, the plan may propose an update. Read the schema and documentation to understand which attributes need explicit declaration.

### 6.2. Do not put secrets into configuration just to make the plan clean

Some resources have secrets or sensitive data. Do not copy credentials, passwords, or private keys into HCL or logs solely to clear diffs from the plan.

Use a secret manager, sensitive variables, and appropriate authentication mechanisms. Marking `sensitive` limits display but does not remove values from state or saved plans. Protect the backend and artifacts according to organizational policy.

## 7. Importing with the CLI command

The CLI command has the form:

```shell
terraform import [options] ADDRESS ID
```

Where:

- `ADDRESS` is the resource address in the configuration.
- `ID` is the import identifier per the provider documentation.
- Options control CLI behavior such as input, lock timeout, or configuration variables if needed.

Example:

```shell
terraform import aws_instance.web i-0123456789abcdef0
```

### 7.1. CLI import workflow

1. Declare the resource block at the target address.
2. Check provider configuration and authentication.
3. Confirm backend, workspace, and account/region.
4. Back up state if this is a critical environment.
5. Look up the import identifier in the exact resource documentation.
6. Run `terraform import ADDRESS ID`.
7. Read state with `terraform state show`.
8. Run `terraform plan` and handle intentional diffs.

The CLI `import` command updates state; it does not create the resource on the target platform and does not automatically write complete HCL configuration for the resource. Operators still need to finalize the resource configuration.

### 7.2. Importing into addresses with an index or key

Example for a resource using `for_each`:

```shell
terraform import 'aws_s3_bucket.logs["archive"]' company-prod-archive
```

The address must match a resource block and key existing in the configuration. Use quotes to protect square brackets and double quotes from the shell.

For a module instance:

```shell
terraform import 'module.compute.aws_instance.web' i-0123456789abcdef0
```

For a module instance using `for_each`:

```shell
terraform import 'module.service["api"].aws_instance.web' i-0123456789abcdef0
```

Before running, cross-check the address against the actual module block and resource block. Do not guess the module path from the directory name if the root module calls that directory using a different module label.

## 8. Importing with an import block in configuration

Terraform supports `import` blocks to describe resource imports in configuration. This allows the import to be reviewed alongside source code and executed via plan/apply.

Example:

```hcl
import {
  to = aws_instance.web
  id = "i-0123456789abcdef0"
}

resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.small"
}
```

Where:

- `to` is the resource address into which the object will be imported.
- `id` is the identifier following the provider's import format.
- The resource block describes the desired configuration after Terraform takes over.

Import blocks are supported starting in Terraform 1.5.0. Your Terraform CLI version must meet this requirement and the provider resource must support import in the declared manner.

### 8.1. Plan/apply workflow with import blocks

After adding the import block and resource configuration:

```shell
terraform init
terraform plan
```

Read the plan to confirm Terraform expects to import the right remote object into the right address. If the plan also includes updates, replacements, or deletes, analyze each change before applying.

Once the plan is appropriate and approved, apply according to team procedure:

```shell
terraform apply
```

After apply, inspect state and re-run plan. The import block can be kept to show import history/intent in configuration, or removed after successful import per repository convention. Removing the import block does not delete the resource from state.

### 8.2. Importing multiple resources with for_each

Starting in Terraform 1.7.0, import blocks support `for_each` to import multiple objects over a stable set of keys.

Example:

```hcl
locals {
  existing_buckets = {
    logs    = "company-prod-logs"
    archive = "company-prod-archive"
  }
}

resource "aws_s3_bucket" "managed" {
  for_each = local.existing_buckets
  bucket   = each.value
}

import {
  for_each = local.existing_buckets
  to       = aws_s3_bucket.managed[each.key]
  id       = each.value
}
```

Here, each key identifies a resource instance and `id` supplies the corresponding bucket name. Ensure the set of keys and ID values do not duplicate or change order/meaning between plan runs.

Do not use `for_each` to obscure an unverified mapping between remote objects and Terraform addresses. The mapping table must be reviewed beforehand.

## 9. Building a mapping table before importing multiple resources

When importing multiple resources, create a mapping table so reviewers can cross-check independently.

| Resource address | Resource type | Import identifier | Environment/scope | Confirmed owner |
|---|---|---|---|---|
| `aws_instance.web` | `aws_instance` | `i-0123456789abcdef0` | AWS production / confirmed region | Platform |
| `aws_s3_bucket.logs` | `aws_s3_bucket` | `company-prod-logs` | AWS production | Storage |
| `module.network.aws_vpc.main` | `aws_vpc` | `vpc-0123456789abcdef0` | AWS production | Network |

The values above are illustrative examples. In real tables, do not leave unverified placeholders or IDs taken from another environment.

A mapping table should include at minimum:

- Exact Terraform address.
- Resource type and provider source.
- Properly formatted import identifier.
- Account/subscription/project and region.
- Verification source for the identifier.
- Person or team responsible for the resource.
- Import result and post-import verification.

Mapping tables are especially useful when multiple people import resources together or when reviewing imports in a pull request.

## 10. Handling cases where the provider does not support import

Not every resource type supports import. If the provider documentation has no import section or states that the resource does not support import, do not invent an ID and try guessing.

Consider the following options:

- Check whether a different resource type is the one that actually needs management.
- Use a data source if you only need to read information without managing the lifecycle.
- Use an alternative resource that supports import if it fits the management model.
- Keep the resource outside Terraform and document the ownership boundary clearly.
- Evaluate transitioning or recreating the resource under a separate plan if Terraform management is required.

A data source is not equivalent to an import. A data source only reads information and does not transfer remote object lifecycle management into state like resource import does.

Do not create a dummy resource block or import into an incompatible resource type just to force Terraform to manage an object.

## 11. Post-import verification

A successful import only confirms Terraform recorded the state mapping at the address. It does not prove the configuration is complete or free of drift.

After import:

```shell
terraform state list
terraform state show 'aws_instance.web'
terraform plan
```

Check the following points:

- The resource address in state matches `to` or the CLI address.
- The provider ID/identifier matches the verified remote object.
- No other address in state is managing the same remote object.
- Critical configuration attributes reflect the actual state.
- The plan does not propose unintended creates/destroys.
- Necessary updates are understood and approved.
- Outputs, dependencies, and module callers reference the resource properly.

If the plan proposes major changes, do not apply just to make the plan clean. Classify the cause: HCL missing arguments, default differing from remote configuration, provider schema change, existing drift, or importing the wrong object.

### 11.1. Import does not automatically sync the entire configuration

For example, an existing bucket has versioning, encryption, lifecycle, ownership controls, or a policy. Importing the bucket resource does not necessarily generate configuration blocks for all of those features. Depending on the resource type, some features may be separate resources or separate configuration blocks.

Read the provider documentation to determine the exact resource model. You may need to import additional auxiliary resources, such as versioning or policy configurations, if the provider models them as separate resources.

When multiple resources represent parts of the same service, define ownership clearly to avoid having two resources manage the same piece of configuration.

## 12. Common errors when determining addresses and import IDs

| Symptom | Common cause | Resolution |
|---|---|---|
| Terraform reports resource address not found | Wrong module path, resource name, or instance key | Cross-check configuration and module calls |
| Provider reports object not found | Wrong ID, account, region, or provider alias | Verify remote object and provider scope |
| Import fails due to ID format | Used name instead of ARN or missing composite ID components | Read the Import section of the exact resource documentation |
| Imported into root while resource is in a module | Missing module path in address | Use full address from root module to resource |
| Imported into wrong instance | Wrong count index or for_each key | Map each remote object to its instance key |
| Plan proposes create after import | Imported into wrong address or different state/backend/workspace | Check state and verify the right environment |
| Plan proposes updating many attributes | Resource configuration does not reflect remote object or defaults differ | Read schema and add intentional configuration |
| One remote object appears at multiple addresses | Same object imported into multiple addresses | Designate one owner and reconcile state mapping carefully |
| Resource cannot be imported | Provider/resource type does not support import | Use a data source or alternative ownership approach |
| Multi-part import ID is incorrect | Wrong order or delimiter | Copy exact format from provider documentation |

## 13. Controlled import process

1. **Identify the remote object:** confirm environment, account, region, resource type, and owner.
2. **Read provider documentation:** check the Import section for the exact resource type and provider version.
3. **Choose the resource address:** determine root/module path, resource name, and instance key.
4. **Choose the import identifier:** use the exact ID, name, ARN, full resource ID, or composite format.
5. **Declare the resource configuration:** describe the attributes Terraform needs to manage.
6. **Check backend and workspace:** ensure the target state is the right state.
7. **Back up state and coordinate locking:** avoid concurrent state operations.
8. **Choose the import method:** CLI for direct operations or import blocks for reviewed plan/apply workflows.
9. **Review results:** confirm the right address and right remote ID.
10. **Verify post-import plan:** analyze drift and updates before applying.
11. **Record ownership:** save the mapping, documentation source, and approver.

## Checklist

- [ ] Correct provider source and resource type identified.
- [ ] Read the Import section in the resource's official documentation.
- [ ] Distinguished resource address from import identifier.
- [ ] Determined exact root/module path and resource name.
- [ ] Checked `count` index or `for_each` key if applicable.
- [ ] Verified account, subscription, project, region, and provider alias.
- [ ] Import identifier matches format: ID, name, ARN, full path, or composite ID.
- [ ] Remote object exists and is not already managed at another address in state.
- [ ] Resource configuration accurately describes the actual object.
- [ ] Backend, workspace, state backup, and locking checked.
- [ ] Appropriate CLI import or import block selected.
- [ ] Plan reviewed before applying.
- [ ] State address and remote ID post-verified.
- [ ] Drift, updates, and replacements analyzed separately.
- [ ] Ownership and mapping clearly recorded.

## References

- [Terraform CLI: import](https://developer.hashicorp.com/terraform/cli/commands/import)
- [Terraform Language: import block](https://developer.hashicorp.com/terraform/language/import)
- [Terraform Language: Resource Addressing](https://developer.hashicorp.com/terraform/cli/state/resource-addressing)
- [Terraform Language: Resources](https://developer.hashicorp.com/terraform/language/resources)
- [Terraform Language: Modules](https://developer.hashicorp.com/terraform/language/modules)
- [AWS Provider: aws_instance import documentation](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/instance#import)
- [AWS Provider: aws_s3_bucket import documentation](https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/s3_bucket#import)
