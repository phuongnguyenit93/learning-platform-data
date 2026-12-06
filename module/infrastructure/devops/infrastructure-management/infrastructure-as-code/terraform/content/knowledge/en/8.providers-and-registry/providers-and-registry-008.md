# Reading Provider Schemas, Resource Documentation, and Data Source Documentation

## 1. Why Read Provider Schemas and Documentation?

Terraform Core does not inherently know every attribute of virtual machines, networks, databases, or cloud services. Providers supply resources and data sources along with schemas describing how to use them. When authoring configuration, operators need to know which attributes are required, which are optional, which values are computed by the provider, what nested blocks look like, and which changes can trigger resource replacement.

Two sources of information complement each other:

- **Provider documentation on Terraform Registry** explains attribute meanings, configuration examples, service-specific behaviors, lifecycle notes, and usage scenarios.
- **Provider schema** is the structured description exposed by the plugin to Terraform. You can query the schema using `terraform providers schema -json` to inspect resource/data source names, data types, and flags such as `required`, `optional`, and `computed`.

Reading documentation helps you understand how a component works in practice; reading the schema confirms the exact structure advertised by the current provider. Combining both prevents guessing attribute names, passing wrong types, or relying on documentation from a provider version different from the installed one.

## 2. Identifying the Active Provider and Version

Before looking up a resource or data source, determine the exact provider source and version required by your configuration. For example:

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

In this example, `aws` is the local name, while `hashicorp/aws` is the source address. The constraint `~> 5.0` lets Terraform select a matching version in the 5.x branch under pessimistic constraint rules. The exact selected version and checksum details are recorded in `.terraform.lock.hcl`.

Useful commands:

```bash
terraform init
terraform providers
```

`terraform init` downloads providers according to requirements and the lock file. `terraform providers` prints provider requirements for the configuration and modules, showing which module uses which provider.

When checking documentation on the Registry, select the exact provider source and version matching your configuration. If the lock file selects a 5.x version, documentation for version 6.x may describe different attributes or behavior. Pages labeled `latest` are not always valid for the deployed version.

## 3. Finding the Right Resource or Data Source on the Registry

A Provider Registry typically organizes documentation by provider, version, and component kind. Within a provider, documentation is usually split into:

- **Resources**: resource types Terraform can create, read, update, or delete following the lifecycle implemented by the provider.
- **Data Sources**: query types used to read information about existing resources or available data.

For example, with the AWS provider, `aws_instance` is a resource representing an EC2 virtual machine, while `aws_ami` is a data source that queries an Amazon Machine Image matching filter criteria.

When looking up a component, verify all of the following:

1. **Full name:** confirm the exact type, such as `aws_instance` vs. `aws_ami`.
2. **Provider version:** ensure the documentation page matches your locked or allowed version.
3. **Component kind:** distinguish resources from data sources; names can look similar yet serve different purposes and syntaxes.
4. **Arguments Reference:** inspect input arguments, data types, required attributes, and nested blocks.
5. **Attributes Reference:** inspect values returned by the provider after creation or query.
6. **Examples and notes:** check how attributes combine, special conditions, replacement behavior, and service limits.

Do not copy an example from search results without confirming its version and context. An HCL snippet may be valid on a newer provider version yet invalid on the version your project uses.

## 4. Understanding Resource Documentation Structure

Resource documentation typically describes the HCL block used to declare a Terraform-managed resource. For example:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Name        = "web-server"
    Environment = var.environment
  }
}
```

When reading the `aws_instance` documentation, examine these information sections:

- **Required arguments:** attributes that must be provided for the resource to be valid, such as AMI or instance type depending on the provider version's schema.
- **Optional arguments:** attributes users can supply to customize behavior, such as tags or monitoring settings.
- **Nested blocks:** sub-blocks such as `root_block_device`, `network_interface`, or `ebs_block_device`, each with its own attributes and rules.
- **Attributes Reference:** values referencable after the provider creates or reads the resource, such as ID, IP address, or DNS name.
- **Import:** instructions for importing existing resources into state if the resource supports import.
- **Lifecycle and replacement notes:** conditions deciding whether a change updates in-place or forces resource replacement.
- **Timeouts and other notes:** timeout limits, special behavior, or platform API requirements.

Pay special attention to how documentation describes attribute changes. Some attributes update in-place; changing others forces Terraform to destroy and recreate the resource. `terraform plan` is where concrete impact on your current configuration and state is confirmed.

## 5. Understanding Data Source Documentation Structure

Data sources query information from a provider. HCL syntax uses a `data` block:

```hcl
data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"]

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd/ubuntu-jammy-22.04-amd64-server-*"]
  }
}
```

This data source queries an AMI by owner and name filter. Other resources can reference the result:

```hcl
resource "aws_instance" "web" {
  ami           = data.aws_ami.ubuntu.id
  instance_type = "t3.small"
}
```

When reading data source documentation, distinguish:

- **Arguments:** criteria or parameters used to look up data, such as `owners`, `most_recent`, and `filter` blocks.
- **Attributes Reference:** data returned after querying, such as `id`, `name`, `architecture`, or `root_device_type` depending on the data source.
- **Read timing:** a data source may be read during `plan` if arguments are already known, or deferred until `apply` if it depends on values unknown before resource creation.
- **Effect:** a data source reads information; it does not create or manage the lifecycle of the queried object like a resource does.

Do not use a data source in place of a resource when the goal is creating or managing a resource's lifecycle. Conversely, if a resource already exists and you only need to look up its attributes, a data source may be more appropriate than declaring a new resource.

## 6. Common Attribute Flags in Schemas

Provider schemas annotate attributes with flags indicating how they are configured and how the provider handles values. Common flags include:

| Flag | Meaning | How to Interpret in HCL |
| --- | --- | --- |
| `required` | Required attribute | Must provide a value per schema |
| `optional` | Optional attribute | Can be omitted; provider may apply a default or specific behavior |
| `computed` | Value computed or returned by provider | Usually does not need—and cannot be—set as a normal user input |
| `sensitive` | Sensitive value | Terraform limits display in some outputs, though state must still be protected |
| `deprecated` | Attribute marked obsolete | Check documentation for replacements and migration plans |

An attribute can be both `optional` and `computed`. This usually means the user can supply a value, yet if omitted, the provider can choose or compute one. Never assume every `optional` attribute has a fixed default value; read the provider's description.

Conceptual example:

```hcl
resource "example_service" "app" {
  # required: user must supply
  name = "catalog"

  # optional: user may omit
  description = "Service for catalog API"

  # computed: returned by provider, not assigned in configuration
  # endpoint = ...
}
```

The comments only illustrate how to read flags. They do not represent actual attribute names or a real schema of a specific provider.

## 7. Understanding Nested Blocks and Data Types

Schemas describe more than simple scalar attributes. Resources and data sources can contain nested blocks or attributes with complex types. For example, a virtual machine resource may have blocks configuring the root disk, network interfaces, and metadata options.

When reading nested blocks, look for:

- The sub-block name and its purpose.
- `nesting_mode` or how documentation indicates whether the block can appear once, multiple times, or as a set.
- Minimum/maximum counts if specified.
- Attributes inside the block and their `required`, `optional`, and `computed` flags.
- Differences between sub-blocks and `object`/`list`/`map` attributes.

HCL example illustrating a nested block:

```hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.small"

  root_block_device {
    volume_size = 20
    volume_type = "gp3"
    encrypted   = true
  }
}
```

`root_block_device` is a nested block in the AWS provider schema; inside are disk configuration attributes. You cannot arbitrarily replace this block with an attribute of the same name. Consult documentation for the exact provider version because occurrence limits and attribute sets can vary across resources and versions.

## 8. Exporting Provider Schemas with Terraform CLI

Terraform includes `terraform providers schema -json` to export the schemas of providers required by the current configuration as JSON. First initialize the directory so providers are installed:

```bash
terraform init
terraform providers schema -json > provider-schema.json
```

This command reads schemas from installed plugins and outputs a structured description. The JSON file typically contains the `provider_schemas` key, under which providers are keyed by source address, such as `registry.terraform.io/hashicorp/aws`.

Inside each provider schema, key sections include:

- `provider`: schema of the provider configuration block.
- `resource_schemas`: schemas for each resource type.
- `data_source_schemas`: schemas for each data source type.

Each resource or data source may contain `version` and `block`. Inside `block`, `attributes` describes attributes; `block_types` describes nested blocks. Data types are represented using Terraform's JSON type structure, not always a simple string.

This command exports schemas only for providers relevant to the initialized configuration. It does not fetch a list of every provider on the Registry and is not documentation explaining service behavior. To inspect another provider, add it to configuration and initialize appropriately.

## 9. Querying Specific Schemas with `jq`

Once `provider-schema.json` is saved, you can use `jq` to inspect its structure. For example, list resource names of the AWS provider:

```bash
jq -r '.provider_schemas["registry.terraform.io/hashicorp/aws"].resource_schemas | keys[]' provider-schema.json
```

List data source names:

```bash
jq -r '.provider_schemas["registry.terraform.io/hashicorp/aws"].data_source_schemas | keys[]' provider-schema.json
```

Inspect flags and types of attributes in the `aws_instance` schema:

```bash
jq '.provider_schemas["registry.terraform.io/hashicorp/aws"].resource_schemas.aws_instance.block.attributes' provider-schema.json
```

Show only attribute names and basic flags:

```bash
jq '
  .provider_schemas["registry.terraform.io/hashicorp/aws"]
  .resource_schemas.aws_instance.block.attributes
  | to_entries[]
  | {
      name: .key,
      type: .value.type,
      required: (.value.required // false),
      optional: (.value.optional // false),
      computed: (.value.computed // false),
      sensitive: (.value.sensitive // false)
    }
' provider-schema.json
```

Inspect nested blocks of a resource:

```bash
jq '.provider_schemas["registry.terraform.io/hashicorp/aws"].resource_schemas.aws_instance.block.block_types' provider-schema.json
```

Inspect the schema of data source `aws_ami`:

```bash
jq '.provider_schemas["registry.terraform.io/hashicorp/aws"].data_source_schemas.aws_ami.block' provider-schema.json
```

These commands assume the provider source address and resource/data source names exist in the installed version. If `jq` reports a missing key, verify the source address, component name, and whether the provider has been initialized in the configuration directory.

## 10. Workflow for Reading Documentation and Schemas Before Writing Configuration

A repeatable workflow when adopting a new resource or data source:

1. **Clarify the goal:** do you need to create/manage a resource or only query existing information?
2. **Locate the right provider:** verify source address and local name in `required_providers`.
3. **Check the version:** read `.terraform.lock.hcl` and pick the matching documentation version on the Registry.
4. **Find the exact component:** open the resource or data source page by its exact name.
5. **Read arguments:** distinguish required fields, optional fields, computed fields, and nested blocks.
6. **Read attributes:** identify which values can be referenced from other resources or outputs.
7. **Read lifecycle notes:** recognize force-replacement attributes, import support, timeouts, deletion conditions, and limits.
8. **Inspect JSON schema:** use `terraform providers schema -json` to confirm names, types, and flags from the installed plugin.
9. **Write minimal configuration:** declare only required/needed attributes, use valid types, and write clear references.
10. **Validate and plan:** run `terraform fmt`, `terraform validate`, and `terraform plan`; carefully inspect create, update, replace, or delete actions.

If documentation and schema appear to disagree, first check whether both refer to the same provider version. The schema reflects the exact structure advertised by the installed plugin; documentation explains meaning and behavior. Never resolve discrepancies by guessing attributes.

## 11. Distinguishing Schema, State, and Plan

These three concepts are often confused:

| Component | Description | Question Answered |
| --- | --- | --- |
| Provider schema | Describes resource/data source structure supported by the plugin | Which attributes and blocks can be declared? |
| State | Records mappings and data Terraform manages for resource instances | Which objects is Terraform managing and what values are stored? |
| Plan | Result of comparing configuration, state, and provider info at planning time | What will this run change? |

The schema does not show what state a specific resource currently has in an account. State is not an exhaustive list of every attribute a provider supports. A plan does not replace resource documentation because it only reflects the impact of the current configuration and state.

To know whether an attribute is valid in the active provider version, read the matching version's documentation and schema. To know which concrete resources Terraform manages, inspect state. To know the impact of a change, inspect the plan.

## 12. Common Mistakes When Reading Provider Documentation

| Mistake | Consequence | How to Fix |
| --- | --- | --- |
| Reading `latest` docs while project locks an older version | Attributes or behaviors do not exist in the installed version | Switch docs to the exact provider version |
| Confusing resource with data source | Configuration creates new resources when only querying was wanted, or vice versa | Clarify goal and consult the right documentation section |
| Assigning a value to a `computed` attribute | Terraform reports the attribute cannot be configured or invalid configuration | Check Attributes Reference and let the provider return the value |
| Overlooking nested blocks | Missing required configuration or using invalid HCL structure | Read block types and resource examples |
| Assuming `optional` always has a fixed default | Misunderstanding what value the provider picks when omitted | Read attribute descriptions and inspect the plan |
| Assuming `sensitive` encrypts state | Secret values may still reside in state or plan | Protect backend, logs, artifacts, and state read permissions |
| Failing to check provider source address | Looking up the wrong provider with similar resource names | Verify source address in `required_providers` |
| Using schema from another configuration | Desired provider or resource is missing | Run commands inside the initialized root module |

## 13. Conclusion

Provider documentation on the Registry explains how to use resources and data sources, while the schema provides a structured definition of attributes, data types, nested blocks, and `required`, `optional`, `computed`, and `sensitive` flags. When looking things up, select the exact active provider source and version, distinguish arguments from attributes, and understand the lifecycle impact of each attribute.

`terraform providers schema -json` lets you inspect the schema of installed plugins and can be paired with `jq` for quick lookups. Using schemas alongside documentation, state, and plans enables writing accurate configurations, understanding provider-returned values, and predicting impact before altering infrastructure.
