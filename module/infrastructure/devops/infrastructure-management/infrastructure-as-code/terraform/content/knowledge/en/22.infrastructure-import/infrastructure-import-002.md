# Distinguishing Resource Import from Inferring the Entire Architecture

## 1. What problem does import solve?

In many organizations, infrastructure already exists before Terraform is introduced. Resources may have been created manually in the cloud console, via scripts, by another team, or by a previous IaC tool. When bringing these resources under Terraform management, the team must link them to configuration and state.

**Import** is the process of bringing an existing object into Terraform state at a specific resource address. Import enables Terraform to recognize that a resource in the configuration corresponds to an actual object managed by the provider.

For example, an existing EC2 instance has ID `i-0123456789abcdef0`. The team wants to manage it at address `aws_instance.web`. Import creates the link between that address and the ID assigned by AWS.

Import does not mean Terraform automatically discovers the entire system. It does not automatically infer all VPCs, subnets, routes, security groups, IAM, databases, DNS, modules, variables, outputs, or architectural relationships from a single imported resource.

Distinguish three activities:

- **Inventory/discovery:** finding out which objects exist on the platform and collecting their information.
- **Import:** linking an existing object to a resource address in Terraform state.
- **Architecture/configuration design:** designing HCL, dependency graphs, module boundaries, inputs/outputs, and lifecycle policies so Terraform manages the system toward the desired goal.

These three activities support one another, but cannot replace one another.

## 2. How does import change state?

Terraform state stores the mapping between a resource address and an actual object. When import succeeds, Terraform records the object's identifier in state so subsequent plan runs can manage it.

Before import:

~~~text
Configuration:
  aws_instance.web

State:
  (aws_instance.web not present)

Actual infrastructure:
  EC2 instance i-0123456789abcdef0
~~~

After import:

~~~text
Configuration:
  aws_instance.web

State:
  aws_instance.web -> i-0123456789abcdef0

Actual infrastructure:
  EC2 instance i-0123456789abcdef0
~~~

Import does not create an additional EC2 instance, nor does it automatically change the instance configuration on AWS. It establishes the management relationship in state. Infrastructure changes only happen when the team executes subsequent Terraform operations such as applying a reviewed plan.

A Terraform resource address must be bound to a single remote object. Do not import the same remote object into multiple resource addresses in the same state, as Terraform may propose conflicting operations on the same object.

## 3. Import is not architecture discovery

Suppose an application is running on AWS with the following components:

- One VPC.
- Multiple subnets.
- Route tables and route associations.
- Security groups.
- EC2 instances.
- IAM roles and instance profiles.
- Load balancer.
- DNS records.
- Database.

Importing an EC2 instance only puts that instance into state at the chosen address. Terraform does not automatically conclude that all remaining components belong to the same application, nor does it automatically create `network`, `compute`, or `database` modules or design dependencies between them.

The difference can be visualized as:

~~~mermaid
flowchart TD
    A["Existing infrastructure"] --> B["Inventory / discovery"]
    B --> C["Resource list and attributes"]
    C --> D["Design HCL and modules"]
    D --> E["Import each resource into state"]
    E --> F["Review plan and reconcile"]
    F --> G["Manage with Terraform"]
    A --> E
~~~

Inventory tells the team what exists. HCL expresses what the team wants Terraform to manage. Import connects a resource address to a remote object. The post-import plan helps determine how well the configuration and state match actual infrastructure.

Do not treat a resource list from a cloud API as a complete architectural design. APIs usually provide attributes and technical relationships, but do not necessarily indicate ownership, business purpose, environment boundaries, security policies, or how modules should be structured.

## 4. Two common ways to import

Terraform supports two main ways to import resources into state:

| Method | Mechanism | Characteristics |
|---|---|---|
| CLI `terraform import` | Performs import directly from the command line | Requires a corresponding resource configuration; state write occurs when the command runs |
| Import block | Declares import in HCL | Can be reviewed in plan and executed via apply; suitable for declarative workflows and CI/CD |

Both methods require provider import support and an identifier the provider understands. ID formats depend on the resource type; some resources use a single ID, while others use a composite string or specialized identifier.

Import does not automatically determine the resource type from the ID alone. Operators must read the provider documentation to learn the resource type, address, ID format, and import conditions.

## 5. Using terraform import from the CLI

Basic command:

~~~bash
terraform import aws_instance.web i-0123456789abcdef0
~~~

In this example:

- `aws_instance.web` is the resource address.
- `i-0123456789abcdef0` is the ID of the existing object.
- The AWS provider uses the ID to read the object and write the binding into state.

With traditional CLI import, the resource configuration must exist in the configuration so Terraform knows the target address and resource type to import.

Minimal HCL example:

~~~hcl
resource "aws_instance" "web" {
  ami           = "ami-0123456789abcdef0"
  instance_type = "t3.small"
}
~~~

Then run import:

~~~bash
terraform import aws_instance.web i-0123456789abcdef0
~~~

The `import` command does not create a new instance. However, the configuration above may not reflect all current attributes of the instance. After importing, read state and run plan to detect differences.

### Importing into a module

You can import into a resource address inside a module:

~~~bash
terraform import module.application.aws_instance.web i-0123456789abcdef0
~~~

The target module and resource must be properly declared in the configuration. If the address uses `count` or `for_each`, specify the exact instance:

~~~bash
terraform import 'aws_instance.worker[0]' i-0123456789abcdef0
terraform import 'aws_instance.service["api"]' i-0123456789abcdef0
~~~

Brackets and quotes must be passed intact to Terraform by the shell. Quoting syntax may differ between Bash, PowerShell, and other shells.

## 6. Using import blocks declaratively

Import blocks allow describing imports in HCL:

~~~hcl
import {
  to = aws_instance.web
  id = "i-0123456789abcdef0"
}
~~~

Corresponding resource configuration:

~~~hcl
resource "aws_instance" "web" {
  ami           = "ami-0123456789abcdef0"
  instance_type = "t3.small"
}
~~~

Then run:

~~~bash
terraform plan
~~~

The plan shows the import operation and related changes Terraform expects. Review the output before applying:

~~~bash
terraform apply
~~~

Import blocks fit review workflows well because the operation is represented in configuration and plan. It can be included in a pull request so reviewers can see the target address, ID, and expected changes before updating state.

After import succeeds, the team can keep the import block as part of the declarative history or remove it if no longer needed. Either way, ensure the resource configuration and state have been verified.

### Import blocks with multiple resources

Multiple import blocks can be declared in the same root module:

~~~hcl
import {
  to = aws_vpc.main
  id = "vpc-0123456789abcdef0"
}

import {
  to = aws_subnet.app
  id = "subnet-0123456789abcdef0"
}

import {
  to = aws_security_group.app
  id = "sg-0123456789abcdef0"
}
~~~

Each block maps one resource address to one remote object. Importing multiple resources at once does not mean Terraform has inferred the entire architectural relationship. The team still needs to write the resource configurations and expressions representing the relationships to manage.

## 7. Distinguishing import from generate-config-out

A common point of confusion is that Terraform can assist in generating configuration for imported resources in some cases. The `-generate-config-out` option of the plan command can help generate initial HCL for resources declared in import blocks that do not yet have a corresponding resource configuration.

Example import block:

~~~hcl
import {
  to = aws_instance.legacy
  id = "i-0123456789abcdef0"
}
~~~

You can instruct Terraform to generate configuration into a new file:

~~~bash
terraform plan -generate-config-out=generated.tf
~~~

The generated file is a starting point for the operator to inspect. It may contain many attributes returned by the provider, including values that are unnecessary or need adjustment for the desired configuration.

Keep in mind:

- `-generate-config-out` assists in generating resource configurations for eligible import targets; it does not design the entire system.
- It does not automatically split resources into modules by ownership or business domain.
- It does not automatically create complete outputs, input variables, naming conventions, or organizational policies.
- It does not guarantee all dependency relationships are expressed as HCL expressions.
- Generated configuration must be reviewed, cleaned up, and verified with plan.
- The output file must be chosen and managed carefully; do not overwrite configurations currently in use.

Therefore, Terraform supports generating initial resource configuration within the scope of an import, but does not automatically infer the entire infrastructure architecture.

## 8. The provider determines how resources are identified

Each provider defines how the resource types it manages are imported. The provider needs to know how to turn the input ID into an API query and how to read the attributes of the remote object.

Examples:

| Resource | Illustrative ID form | Note |
|---|---|---|
| AWS VPC | `vpc-...` | VPC ID |
| AWS subnet | `subnet-...` | Subnet ID |
| AWS EC2 instance | `i-...` | Instance ID |
| AWS security group | `sg-...` | Security group ID |
| Azure resource | Path-style Resource ID | Often contains subscription, resource group, and resource name |
| Google Cloud resource | Identifier per resource type | May require project, region/zone, and resource name |

These formats are illustrative only. Check the import documentation for the exact provider version and resource type you are using. Some resources support multiple ID forms or import identities; some have specialized rules.

If the wrong ID is passed, the provider may report that the object was not found or fail to read the resource. Do not guess the ID format from the display name in the console.

## 9. Resource addresses must be designed upfront

Import requires an exact target address. That address becomes part of state and affects how the configuration is organized going forward.

Examples:

~~~text
aws_instance.web
module.application.aws_instance.web
aws_instance.worker[0]
aws_instance.service["api"]
module.environments["prod"].aws_instance.web
~~~

Before importing, decide whether the resource belongs to the root module or a child module, what its logical name is, and whether `count` or `for_each` is used.

If the team imports into the root module and later refactors into child modules, address changes must be managed with `moved` blocks or an appropriate state migration procedure. Designing addresses upfront typically reduces migration steps.

Do not choose addresses solely based on resource names in the cloud console. Resource addresses should reflect Terraform's configuration structure and ownership.

## 10. Import does not automatically create the dependency graph

Terraform builds the dependency graph from attribute references and dependency declarations in HCL. Import only establishes the state binding for each resource address.

Suppose a system has a VPC and a subnet. After importing both, the configuration still needs to express the relationship:

~~~hcl
resource "aws_vpc" "main" {
  cidr_block = "10.220.0.0/16"
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.220.1.0/24"
}
~~~

The expression `aws_vpc.main.id` creates an implicit dependency from the subnet to the VPC. If you only import the two objects without declaring the resource reference, Terraform does not automatically write this expression into HCL.

Some relationships not directly expressed through data may require `depends_on`, though attribute references should be preferred. The dependency graph must reflect actual execution dependencies, not merely a list of imported resources.

Import also does not verify that the application is ready. An instance can be imported successfully yet still lack IAM permissions, DNS, secrets, routes, or external configuration needed to run the application.

## 11. What does inventory help with, and what does it not?

Before importing, teams typically need an inventory to know what resources exist. You can use:

- Official cloud APIs and CLIs.
- Cloud asset inventory or configuration inventory.
- Provider data sources.
- Reports from asset management tools.
- Third-party discovery or code generation tools.

Inventory helps answer:

- What resources exist?
- Which account, project, region, or subscription are they in?
- What are their IDs, tags, labels, and current attributes?
- Which resources may be related via IDs or references?
- Which resources are managed by other teams or tools?

However, inventory does not automatically decide:

- Which resources should be managed by Terraform.
- Which team owns a resource.
- Which root module or module a resource should belong to.
- Desired lifecycle behavior.
- Which inputs/outputs should be exposed.
- Which dependencies are operational requirements and which are just data links.
- Whether existing resources should be modified to conform to organizational standards.

Tools that generate HCL from inventory can save initial time, but the output must be reviewed like human-written code. Do not put auto-generated output straight into production without understanding its impact.

## 12. Import and resources managed by other tools

A resource may currently be managed by CloudFormation, ARM/Bicep, Deployment Manager, Pulumi, or another IaC system. Importing into Terraform does not automatically transfer ownership from the old tool.

If two tools manage the same resource, they can issue conflicting changes. One side may update an attribute that the other expects to stay unchanged, or one side may delete a resource that the other still considers required.

Before importing a resource managed by another tool:

1. Identify the current owner.
2. Check the scope of resources the old tool manages.
3. Clearly decide when ownership transfers.
4. Determine which tool will continue managing the resource after migration.
5. Back up the state and configuration of the existing system.
6. Avoid having two systems apply changes to the same resource simultaneously.
7. Run plan and verify behavior after the transfer.

Import only creates a mapping in Terraform state. It does not automatically remove the resource from the old tool's state, disable the old pipeline, or change organization-level ownership policies.

## 13. Controlled import process

A safe adoption process can be divided into phases:

### Phase A — Survey

1. Identify the account/project/subscription and environment.
2. Collect inventory along with resource IDs.
3. Identify current owners and managing tools.
4. Classify resources by domain such as network, compute, storage, identity.
5. Determine which resources are in scope for Terraform adoption.

### Phase B — Configuration design

1. Choose the root module and backend/workspace.
2. Choose the resource address for each object.
3. Define module boundaries and provider configurations.
4. Write resource configurations or import blocks.
5. Declare dependencies using references.
6. Define lifecycle rules and required inputs/outputs.

### Phase C — Import

1. Back up state per backend mechanism.
2. Confirm the right workspace and backend.
3. Confirm state locking is active if supported by the backend.
4. Run plan with import blocks or use CLI import per procedure.
5. Review resources brought into state.
6. Verify addresses and IDs are mapped accurately.

### Phase D — Reconcile

1. Use `terraform state list` to confirm resource addresses.
2. Use `terraform state show ADDRESS` to inspect attributes.
3. Run a full `terraform plan`.
4. Analyze updates, replacements, deletes, and unknown values.
5. Adjust HCL to describe the desired state.
6. Re-review the plan until changes are appropriate.
7. Apply only approved changes.

~~~mermaid
flowchart TD
    A["Inventory and identify owner"] --> B["Design resource address / HCL"]
    B --> C["Backup and verify backend"]
    C --> D["Import into Terraform state"]
    D --> E["State list / state show"]
    E --> F["Full terraform plan"]
    F --> G{"Does plan match target?"}
    G -->|Not yet| H["Adjust HCL and re-review"]
    H --> F
    G -->|Ready| I["Approval and apply needed changes"]
    I --> J["Monitor and operate with Terraform"]
~~~

## 14. Reading the plan after import

A successful import does not mean the configuration is complete. The next plan may propose:

- Update: HCL configuration differs from current attributes.
- Replace: an attribute forces the provider to recreate the resource.
- Delete: a resource in state is no longer requested by the configuration.
- Create: configuration has a resource not yet in state.
- No-op: configuration and state align according to what Terraform knows.

For example, the current instance has machine type `t3.medium`, but HCL declares `t3.small`. The plan may propose an update or replacement depending on the schema and provider behavior.

Do not apply merely to “make the plan clean” without understanding each change. For databases, network gateways, buckets, or data-storing resources, a replace/delete can cause outages or data loss.

When the plan shows unexpected changes:

1. Check the resource address.
2. Cross-check state with actual attributes on the platform.
3. Check the provider version and resource documentation.
4. Determine whether the configuration accurately describes the desired state.
5. Adjust HCL or ownership procedures.
6. Re-run plan and review from the start.

## 15. Importing multiple resources while keeping boundaries clear

When adopting a large system, do not import every resource in one go just because an inventory can export hundreds of objects.

Group them by clear relationships and owners:

| Group | Example | Question to resolve |
|---|---|---|
| Network foundation | VPC, subnet, route, security group | Who owns the network and access rules? |
| Compute | VM, instance profile, autoscaling group | Who is responsible for lifecycle and capacity? |
| Storage | Bucket, volume, file system | What are the retention, encryption, and backup policies? |
| Identity | IAM role, policy, service principal | Which permissions is Terraform allowed to change? |
| Application edge | Load balancer, DNS, certificate | Who owns endpoints and traffic switching procedures? |

Groups can be imported into the same root module or separate root modules, depending on state boundaries and ownership. Do not split states solely by resource type if doing so makes dependencies and management permissions hard to understand.

With multiple import blocks, `for_each` can be used when supported by the Terraform version and import block structure, but each instance's address and ID must be checked. Do not use loops to obscure the origin of IDs or skip inventory verification.

## 16. Importing with count and for_each

If a resource configuration uses `for_each`, the import must map the remote object to the exact key:

~~~hcl
resource "aws_instance" "service" {
  for_each = var.services

  ami           = each.value.ami
  instance_type = each.value.instance_type
}

import {
  to = aws_instance.service["api"]
  id = "i-0123456789abcdef0"
}
~~~

With `count`, the import address includes the index:

~~~hcl
import {
  to = aws_instance.worker[0]
  id = "i-0123456789abcdef1"
}
~~~

The key or index must match the configuration at plan time. When using `for_each`, choose stable logical keys like service name or environment instead of list positions.

For multiple resources, you can declare multiple import blocks or use `for_each` in an import block if supported by your Terraform version. Verify CLI version and current syntax before using this feature in shared modules.

## 17. Import does not replace data sources

Data sources are used to read information from the platform where Terraform does not own the lifecycle. Managed resources represent objects Terraform manages and can create, update, or delete.

If a team only needs to reference an existing VPC without being responsible for changing it, use a data source instead of importing the resource.

Example:

~~~hcl
data "aws_vpc" "shared" {
  id = "vpc-0123456789abcdef0"
}
~~~

The data source reads the VPC for other resources to use, without bringing the VPC into state as a managed resource whose lifecycle Terraform controls.

If the team wants Terraform to manage that VPC, declare a managed resource and import it into state using the appropriate procedure.

Choose between data source and import based on ownership:

- Use a data source when you only need to read and reference a resource managed by another team.
- Use import when the team accepts responsibility for managing the resource in Terraform.
- Do not import solely because you want to access attributes of an existing resource.

## 18. Limitations of auto-generated configuration

Configuration generated from import can help create initial resource blocks, but usually requires refinement.

Issues you may encounter:

- Many attributes are explicitly written even though defaults could be used.
- Current values are hardcoded as literals instead of input variables.
- Resource names do not yet reflect domain or ownership.
- Tags and naming conventions do not match organizational standards.
- Relationships between resources are not yet expressed as references.
- Some computed or provider-specific attributes must be understood before keeping them in HCL.
- Generated configuration may contain sensitive information that needs removal or protection.
- Resource blocks are not yet split into appropriate modules.

Configuration cleanup workflow:

1. Keep the arguments needed to describe the desired state.
2. Replace appropriate literals with input variables or locals.
3. Standardize resource names and tags.
4. Write references to express dependencies.
5. Review module boundaries according to ownership.
6. Check lifecycle and deletion protection.
7. Run validate and plan.
8. Review any replace/delete before applying.

Do not bulk-delete attributes just to make HCL shorter. A removed attribute can cause Terraform to propose unexpected changes if the provider's default differs from the current state.

## 19. State safety during import

Import is an operation that modifies Terraform state, so protect state just as you would for apply operations.

Before importing:

- Confirm the correct backend and workspace.
- Check whether another pipeline or person is running plan/apply.
- Use state locking if supported by the backend.
- Create a backup per backend mechanism.
- Confirm the resource is not already managed at another address.
- Verify the remote object belongs to the right account/project/region.

During and after import:

- Do not run concurrent imports on the same state if your workflow does not support it.
- Do not edit state JSON directly.
- Check `state list` and `state show`.
- Run a full plan after importing.
- Keep saved plans and state snapshots in protected storage.
- Do not print state or secrets into public logs.

If you import to the wrong address, stop and evaluate how to fix it using the appropriate state command. Do not create a second mapping for the same remote object to “retry”.

## 20. Common errors

| Error | Possible cause | Resolution |
|---|---|---|
| Import reports resource not found | Wrong ID, region, account, or provider | Verify identity and ID using API/provider docs |
| Resource address not found | Resource not declared or wrong module path/key | Check HCL and exact address |
| Post-import plan proposes replace | HCL does not match current attributes or provider forces replacement | Cross-check state, config, and provider behavior |
| Imported wrong object | Wrong inventory or environment | Stop, verify ID, and handle state in a controlled manner |
| Same object appears at two addresses | Duplicate mapping imported | Determine a single owning address and reconcile |
| Generated HCL is too long | Provider returns many attributes | Review each argument and simplify deliberately |
| No dependencies in graph | Only imported state without writing references | Add expressions or genuine dependencies |
| Imported resource managed by another system | Ownership not yet transferred | Agree on migration and avoid dual management |
| Imported one resource but missing related components | Mistaking import for full-system discovery | Inventory and plan adoption by group |
| Apply after import causes disruption | Replace/delete not reviewed | Analyze plan, lifecycle, and approvals before applying |

## 21. Checklist before taking over management of a resource

**Inventory and ownership**

- Have the object's ID and environment been verified?
- Which tool or team currently manages the resource?
- Is there agreement to transfer ownership to Terraform?
- Are there related resources that need to be brought into the same scope?

**Configuration**

- Has a stable resource address been chosen?
- Do the provider and version support import?
- Does the import ID match the format in the provider documentation?
- Does HCL describe the desired state accurately?
- Are dependencies expressed via references?
- Are lifecycle and deletion protection appropriate?

**State**

- Are the backend and workspace correct?
- Are appropriate backups and locking in place?
- Is the resource already in state under another address?
- Could the import conflict with another pipeline?

**Post-import review**

- Do `state list`/`state show` confirm the right ID?
- Does a full plan have unexpected replaces/deletes?
- Is drift understood and handled properly?
- Has generated HCL been reviewed?
- Is module splitting or moving addresses with `moved` blocks needed?
- Has a reviewer approved before applying?

## 22. Takeaways

Import brings an existing resource into Terraform state at a specified address. Both CLI `terraform import` and import blocks require a resource type, address, and ID matching the provider. Import does not recreate the remote object and does not automatically design the dependency graph.

Terraform can generate initial configuration for certain import targets using `terraform plan -generate-config-out`, but that configuration is only a starting point requiring review. Inventory/discovery tools can assist in collecting resource lists, but do not automatically decide ownership, module boundaries, lifecycles, or desired architecture.

Survey and establish ownership first, design resource addresses and HCL, back up state, import in controlled groups, then inspect state and run a full plan. Only after configuration, state, and actual infrastructure have been reconciled should the team bring the resource into the management workflow and apply approved changes.
