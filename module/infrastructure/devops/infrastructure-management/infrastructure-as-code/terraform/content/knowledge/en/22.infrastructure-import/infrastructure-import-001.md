# Assessing Existing Resource Scope Before Importing into Terraform

Bringing running infrastructure into Terraform is a process of taking over management ownership, not just creating a few HCL blocks and running an import. Before importing, the team needs to know which resources exist, who owns them, which systems they serve, which components they depend on, and whether they should be placed in the same state. If the assessment step is skipped, Terraform may mistakenly manage shared resources, create two states claiming the same resource, or propose unexpected changes immediately after import.

The goal of the assessment step is to define an intentional management scope. Some resources should be managed directly by Terraform; some only need to have their information read via a data source; some belong to another team or system and need to be left as-is; and some are deprecated or need to be replaced under a separate plan. This decision must be based on ownership, lifecycle, security boundaries, provider import capabilities, and operational risk.

This lesson covers how to inventory infrastructure, classify resources, map dependencies, choose root module/state boundaries, evaluate import capability, and prepare an onboarding plan that can be reviewed before modifying state.

## 1. Import means taking over management ownership

Terraform state binds a resource address in the configuration to an actual object on the platform. When importing a resource, Terraform records that binding in state so that subsequent plan/apply runs can manage the resource according to the configuration.

Import does not create a new resource, nor does it automatically turn every existing attribute into a complete HCL configuration. Operators still need to write or generate the configuration, inspect attributes, understand dependency relationships, and review the plan after importing.

High-level workflow:

~~~mermaid
flowchart TD
    A["Inventory existing infrastructure"] --> B["Identify ownership and scope"]
    B --> C["Classify: manage, reference, exclude"]
    C --> D["Map dependencies and state boundaries"]
    D --> E["Check provider import support"]
    E --> F["Design addresses and HCL configuration"]
    F --> G["Review onboarding plan"]
    G --> H["Import in batches"]
    H --> I["Plan and reconcile config with reality"]
    I --> J["Review and apply approved changes"]
~~~

The key point is that scope decisions happen before the import operation. If you do not yet know who owns a resource or which state it belongs to, do not record it into a new state.

### 1.1. Distinguishing import from creating new resources

| Activity | Result |
|---|---|
| Declaring a resource and running apply when no resource exists | Terraform instructs the provider to create a new object |
| Importing an existing resource | Terraform records the binding between the resource address and the existing object in state |
| Declaring a data source | Terraform reads object information without taking over lifecycle management |
| Removing a resource from state | Terraform stops managing the object via that state; the object itself usually continues to exist |
| Destroying a managed resource | Terraform instructs the provider to delete the object according to the configuration and state |

Import is only one part of the onboarding process. After importing, the plan may show that Terraform wants to modify, replace, or delete the resource if the configuration does not match the actual state.

### 1.2. Not every discovered resource needs to be imported

A cloud account can contain hundreds or thousands of resources. Bringing everything into Terraform simply because it exists creates a bloated state, ambiguous ownership, and change scopes that are hard to review.

Only import resources that have a clear management reason, an owner, a suitable lifecycle, and can be accurately described by a provider resource type.

## 2. Defining inventory boundaries

Before compiling the list, clearly define the scope that the onboarding effort will survey. An inventory without boundaries easily misses resources or mixes multiple environments.

The scope should explicitly specify:

- Organization, cloud account, subscription, or project.
- Region, zone, or deployment area.
- Environment: development, staging, production, or sandbox.
- Related system, product, or service.
- Group of resource types under review.
- Time range and inventory data sources.
- Requester and owner confirming the results.

For example, instead of writing “import AWS infrastructure”, specify “inventory VPCs, subnets, route tables, and security groups in the production account of the payment application in ap-southeast-1”.

### 2.1. Confirming the right account and environment

Before collecting the list, confirm the identity being used to query the cloud:

- Account ID or subscription/project ID.
- Role or principal being used.
- Default region and regions to survey.
- Permissions to read inventory and metadata.
- Tag filters or naming conventions.
- Whether service-created resources are included.

Account names such as production or shared are often insufficient to uniquely identify an environment. Use official identifiers and record them in the inventory so reviewers can verify them.

### 2.2. Choosing inventory sources

Resources can be collected from:

- Cloud console or provider APIs.
- Cloud asset inventory or resource graph tools.
- Resource lists in monitoring systems.
- CMDB or service catalog.
- Tags, labels, and naming conventions.
- Existing IaC repositories.
- Architecture documentation and runbooks.
- Confirmation from operations teams or service owners.

Each source has different limitations. Cloud inventory shows discovered objects, but may not explain who is responsible. A CMDB has ownership information but may be outdated. Old repositories may contain deleted resources or no longer reflect reality.

Cross-check multiple sources and record the query timestamp. Do not treat a single list as complete proof of every resource.

### 2.3. Recording data quality

For each source, record:

- Collection timestamp.
- Account/project/region scope.
- Filters used.
- Resource types not detected by that source.
- Missing or unverified data.
- Provider or confirmer of the data.

If an inventory does not include other regions or resources created by managed services, explicitly note the limitation. Do not infer that a resource absent from the results does not exist.

## 3. Building a resource inventory

An inventory is a structured list of existing resources and their context. It serves as the input for import decisions and as a reference document after onboarding.

At minimum, an inventory row should contain:

| Field | Meaning |
|---|---|
| Resource type | Object type on the platform |
| Resource ID | Unique identifier per the provider |
| Name/Tags | Identifying name and labels |
| Account/Project | Cloud ownership scope |
| Region/Zone | Deployment location |
| Environment | Environment served |
| Service | Service or system using the resource |
| Owner | Responsible team |
| Dependencies | Related resources |
| Lifecycle | Production, temporary, shared, deprecated |
| Current manager | Terraform, another tool, console, or unknown |
| Candidate action | Import, reference, exclude, or investigate |
| Evidence | Source and verification timestamp |

### 3.1. Abbreviated inventory example

| Resource | Illustrative ID | Owner | Relationship | Initial recommendation |
|---|---|---|---|---|
| VPC | vpc-0a12... | Platform Network | Contains subnets | Import into network state |
| Private subnet | subnet-0b23... | Platform Network | Belongs to VPC | Import after VPC is identified |
| Shared security group | sg-0c34... | Security Platform | Used by multiple apps | Verify owner and boundaries |
| Application IAM role | role/app-runtime | Application Team | Attached to workload | Import if team owns lifecycle |
| Central DNS zone | zone-0d45... | Core Infrastructure | Used by multiple systems | Can reference or manage separately |
| Temporary test instance | i-0e56... | Developer | No long-term lifecycle | Exclude from scope or handle separately |

The IDs in the table only illustrate the inventory structure. In real work, use IDs retrieved from inventory sources and verify them with the appropriate API/provider.

### 3.2. Standardizing identifiers

A resource can have the same name across multiple regions or accounts. Do not use display names as unique identifiers.

Prefer recording the provider ID, account/project, region, and resource type. For resources with composite identifiers, record all components required by the import command or import block.

### 3.3. Identifying duplicate or non-existent resources

Cross-check IDs against the current API and operational status. Old inventories may retain deleted resources; names may be reused for new objects.

Do not import based solely on a name in a CMDB or tag. Verify the resource ID and cloud scope before adding it to state.

## 4. Classifying resources before import

After inventorying, classify each resource according to management goals. Four main groups can be used.

### 4.1. Group A — Terraform will manage directly

Choose this group when:

- The team has the authority and responsibility to change the resource lifecycle.
- The resource falls within the scope of the defined root module/state.
- The provider has a resource type and supports import.
- The attributes to be managed can be described in HCL.
- Dependencies and change impacts can be controlled.
- There is an owner responsible for reviewing and operating it.

Example: an application-specific VPC owned by Platform Network, along with subnets and route tables within the same management scope.

### 4.2. Group B — Reference only via data source

Use a data source when the team needs to read information but does not own the resource lifecycle.

Examples:

- A central VPC managed by the Core Network team.
- An AMI published by the image platform team.
- A shared hosted zone owned by the DNS team.
- A KMS key managed by the security team.
- A subnet pre-provisioned for workloads that is outside the team's authority to modify.

A data source allows the configuration to read the required attributes. It does not bring the resource into state as a resource managed by the current module.

Do not import a resource just to get its ID or attributes if a data source meets the need. Importing creates management responsibility and can lead to plans proposing changes outside the team's authority.

### 4.3. Group C — Exclude from scope

Some resources should not be included in the onboarding batch:

- Resources belonging to another team without an ownership transfer agreement.
- Temporary resources or resources pending deletion.
- Resources automatically created by a managed service that do not support import in the intended way.
- High-risk resources without an owner or recovery plan.
- Resources outside the agreed account, region, or system.

Record the exclusion reason and current owner. “Do not import” must be an explainable decision, not a gap for which nobody is responsible.

### 4.4. Group D — Needs investigation or prerequisite handling

Place in a pending group when:

- The owner cannot be identified.
- It is unclear which service the resource serves.
- The ID or actual status is unverified.
- Provider import support is unclear.
- The resource has drifted or has unplanned changes.
- Resource dependencies are not yet understood.
- There are signs the resource overlaps with another Terraform state.

Do not try importing just to “see how Terraform reacts”. Complete the investigation, select an owner, and update the scope first.

### 4.5. Decision matrix

| Question | Yes | No |
|---|---|---|
| Does the team have ownership and lifecycle management authority? | Continue evaluation | Reference or exclude |
| Does the resource belong to the right account/environment/scope? | Continue | Stop and verify scope |
| Does the provider support import for this resource type? | Continue | Investigate alternative approaches |
| Is the exact ID/identity available? | Continue | Do not import yet |
| Is the target state defined and free of another owner? | Continue | Stop and resolve ownership |
| Can the configuration be described and the plan reviewed? | Plan the import | Defer or redesign |

An “unknown” answer is treated as an unready condition. Evidence is required before moving to the state-writing step.

## 5. Identifying ownership and management authority

Ownership is not just who created the resource. The team needs to determine who is responsible for configuration, changes, cost, security, and incidents for the resource.

Questions to clarify:

- Who is the technical owner?
- Who has permission to modify the resource?
- Who approves production changes?
- Is another team already managing the resource with Terraform or another IaC tool?
- Is the resource a shared asset?
- If imported, which team will handle incidents and drift?
- Who is responsible for backup, recovery, or decommissioning?

### 5.1. Do not let two states manage the same resource

An actual object should have one authoritative managed address in the chosen state. Importing the same resource into two independent states can cause two root modules to both believe they have the authority to modify or destroy that object.

Consequences may include:

- Two pipelines producing conflicting plans.
- One state updating the resource without the other state knowing.
- One team accidentally deleting a resource in use by another team.
- Drift and state reconciliation becoming hard to explain.
- Unclear authority during incident response.

Before importing, ask the owner whether the resource is already managed by Terraform in another state. Check relevant IaC repositories and systems according to internal procedures; if it cannot be verified, mark it as not ready.

### 5.2. Defining ownership handover

If a resource is currently managed by another team, a handover agreement is needed:

1. The current owner confirms the resource and its lifecycle.
2. Both teams agree on the target state and timing of the transfer.
3. Pause pipelines that could modify the resource during the handover window.
4. Execute the planned state transfer or remove the resource from the old state.
5. Import into the new state.
6. Verify the plan and apply permissions.
7. The new owner confirms acceptance of responsibility.

Do not import into the new state before handling the old ownership. Simply adding a resource to a new state does not automatically remove it from the old state.

## 6. Mapping dependencies

Infrastructure resources often depend on one another. An application may require a VPC, subnets, route tables, security groups, IAM roles, a load balancer, a database, and DNS. Importing with missing relationships makes the configuration hard to understand and may cause plans to unexpectedly alter foundational resources.

A dependency map helps determine:

- Which resources are foundational.
- Which resources depend on other resources.
- Which ID attributes need to be passed via outputs/inputs.
- Which components are shared.
- A sensible onboarding order.
- Appropriate state boundaries.

Example partial dependency graph:

~~~mermaid
flowchart TD
    VPC["VPC"] --> SUBNET["Subnets"]
    VPC --> ROUTE["Route tables"]
    SUBNET --> EC2["Application instances"]
    SG["Security groups"] --> EC2
    IAM["IAM role"] --> EC2
    SUBNET --> LB["Load balancer"]
    SG --> LB
    LB --> DNS["DNS record"]
    DB["Database"] --> APP["Application"]
    EC2 --> APP
~~~

The diagram must be adjusted to match the actual infrastructure. Not every operational relationship is a Terraform dependency; only include data or ordering relationships in the configuration when warranted.

### 6.1. Distinguishing data dependencies from usage relationships

An instance may use a security group, and the dependency in HCL should be expressed via ID references:

~~~hcl
resource "aws_instance" "application" {
  ami                    = var.ami_id
  instance_type          = var.instance_type
  subnet_id              = aws_subnet.application.id
  vpc_security_group_ids = [aws_security_group.application.id]
}
~~~

Resource references create the dependency graph. If a resource is managed in another module, pass the ID through module outputs/inputs.

Do not add `depends_on` just because two resources are related at a business level. Use data references whenever possible; only use `depends_on` for ordering relationships that cannot be expressed through data.

### 6.2. Identifying shared resources

Some resources have multiple consumers:

- Central VPCs or subnets.
- DNS zones.
- KMS keys.
- Shared IAM policies.
- Organization-standard security groups.
- Logging or monitoring workspaces.

If multiple systems use a resource, determine its owner and lifecycle. You can place shared resources in a separate root module, while application root modules only reference outputs or data sources.

### 6.3. Choosing import order based on dependencies

Foundational components should usually be onboarded before dependent workloads:

1. Network foundation.
2. Subnets, route tables, and security groups.
3. IAM roles/policies.
4. Load balancers, compute, and databases.
5. DNS, monitoring, and integrations.

This order is a suggestion. Base it on actual dependencies and the import capabilities of each resource type. Import does not strictly require creating resources in dependency order because the objects already exist, but the HCL configuration and reconciliation process need to accurately reflect relationships.

## 7. Choosing root module and state boundaries

A root module owns the state for all resources managed within that deployment. Before importing, decide which root module and state location a resource belongs to.

Boundaries can be chosen based on:

- Owning team.
- Deployment lifecycle.
- Degree of coupling.
- Blast radius.
- Backend read/write permissions.
- Change frequency.
- Approval workflows.
- Security and audit requirements.

### 7.1. Example of splitting state by lifecycle

A system might split:

| Root module | Scope | Owner |
|---|---|---|
| network-foundation | VPC, subnets, routes, shared network policy | Platform Network |
| identity-foundation | Foundational IAM roles and policies | Security Platform |
| application-runtime | Compute, load balancers, and scaling | Application Platform |
| data-platform | Databases, storage, and backup policy | Data Platform |

There is no need to create one state per resource. Splitting too finely increases the work of passing data between states and operating pipelines. Grouping too broadly creates a large blast radius and overlapping ownership. Choose boundaries according to actual lifecycles and responsibilities.

### 7.2. Distinguishing modules from state boundaries

Moving resources into a child module does not create a separate state. If all child modules are called from one root module, they still reside in the same state.

To split state, you need independent root modules and separate backend/state locations. When splitting, define how the root modules exchange data via outputs, remote state, parameter stores, or an organization-approved mechanism.

### 7.3. Do not import the same resource into multiple states

Before importing, cross-check the resource ID against the catalog of states and owners. If the resource is already in another state, do not create a second record. Perform ownership/state transfer through a separate process and verify the old state no longer manages that resource.

## 8. Evaluating provider import capability

Terraform Core provides the import mechanism, but importing a specific resource depends on the provider and resource type. Not every resource type supports import or uses the same identity format.

Before importing, check:

- The provider source and version used by the root module.
- Whether the resource type supports import in that provider version.
- The required ID or import identity format.
- Whether the resource has multiple identifier components.
- Whether import requires additional attributes or an identity block.
- Whether there are limitations or special notes in the provider documentation.

The provider documentation for the exact version is the primary reference for the import format. Do not guess the ID from the resource name or apply the syntax of another resource type.

### 8.1. Resource IDs may not be simple

Some resources use a single ID such as a VPC ID or bucket name. Other resources may require a composite string made up of multiple components such as account, region, parent ID, or policy name.

Illustrative format examples:

~~~text
resource A: single-id
resource B: parent-id/child-id
resource C: account-id:region:name
~~~

These strings only illustrate that import identities can have different structures; they are not the actual format of a specific provider. Always use the format specified in the import documentation for that resource type.

### 8.2. Distinguishing resource import from data sources

A resource represents an object whose lifecycle Terraform manages. A data source is used to read data about an existing object.

If the team does not own the lifecycle, or only needs to look up an ID/metadata, consider a data source instead of importing the resource. Import does not turn a data source into a managed resource and is unnecessary merely for querying information.

### 8.3. Checking provider limitations

A provider may support importing some resources while not supporting other resource types. Some resource types may be importable but lack the ability to read back certain attributes or exhibit special diff behavior.

Before expanding scope, run a controlled test in a non-critical environment, review the documentation, and inspect the plan. Do not attempt to directly import production resources without understanding the identity and provider behavior.

## 9. Evaluating current configuration and drift

Before importing, record the actual state and compare it with the desired configuration. A running resource may have been manually edited, have cloud-assigned defaults, or carry legacy attributes that are no longer appropriate.

Distinguish between:

- **Observed configuration:** the attributes currently present on the cloud.
- **Desired configuration:** the attributes the team wants to maintain with Terraform.
- **Provider schema:** the arguments and attributes supported by the resource type.
- **Terraform state:** the data Terraform currently stores, if the resource was previously managed.

### 9.1. Creating a current-state baseline

For each candidate resource, record:

- Key existing attributes.
- Tags/labels and owner.
- Network exposure and access permissions.
- Encryption, backup, and retention.
- Capacity, scaling, and availability.
- Dependencies and consumers.
- Attributes that cannot be read or are not managed by the provider.

A baseline helps the team identify what changes a post-import plan is proposing compared to the current state.

### 9.2. Do not confuse defaults with intentional configuration

A provider may apply defaults when an argument is omitted. If the value on the cloud differs from the default or has operational significance, declare it explicitly in HCL to avoid unexpected diffs.

Conversely, there is no need to copy every computed-only attribute into the configuration. Distinguish user-configurable arguments from attributes returned by the provider/cloud.

### 9.3. Drift must be decided before import

If a resource has already drifted from standards, the team must decide whether to:

- Accept the current state and write it into HCL.
- Bring the resource back to the standard configuration before importing.
- Import first, then create a plan to reconcile in a separate change.
- Defer the import until the owner resolves the issue.

Do not automatically use apply to “fix all drift” right after import. The plan may contain replacements or destroys; review it separately with the owner.

## 10. Checking risk and recoverability

Bringing a resource into state changes how the team manages it. Before doing so, evaluate the impact if the import or the first apply runs into trouble.

### 10.1. Assessing criticality

Classify resources by impact level:

| Level | Example | Pre-import requirements |
|---|---|---|
| Low | Experimental resources that can be recreated | Verify owner and ID |
| Medium | Shared services without critical data | Dependency map, plan review, and backup |
| High | Production network, IAM, databases | Owner approval, baseline, recovery plan, change window |
| Very High | Identity/control plane or state backend | Independent review, tested recovery procedure, and handover plan |

Risk levels must follow organizational policy and actual impact. A small security group opening administrative access may carry higher risk than a large compute instance in a test environment.

### 10.2. Backing up and protecting the target state

Before importing into an existing state:

- Confirm the correct backend and workspace.
- Check the current state and owner.
- Confirm backup/versioning per policy.
- Know how to recover and who is authorized to perform it.
- Do not store state or plan copies in public locations.
- Do not allow two pipelines to operate on the state simultaneously during the import.

State may contain sensitive data. Protect state, plan artifacts, and logs throughout the process.

### 10.3. Defining stop conditions

Stop the import batch if:

- The resource ID cannot be determined.
- Ownership is disputed.
- The resource exists in another state.
- The provider import identity is unclear.
- Critical dependencies have not been identified.
- The backend/workspace does not match.
- The post-import plan contains an unexplained destroy or replacement.
- High-risk changes lack approval.

Stop conditions should be agreed upon in advance so operators do not have to improvise during production operations.

## 11. Designing Terraform addresses before import

A resource address is the name Terraform uses to manage an object in configuration and state. Choose stable addresses before importing because renaming them later requires state migration or `moved` blocks.

Example:

~~~hcl
resource "aws_vpc" "shared" {
  cidr_block = "10.90.0.0/16"

  tags = {
    Name = "shared-network"
  }
}
~~~

The address is **aws_vpc.shared**. When importing, you must point directly to this address.

### 11.1. Choosing names by role and scope

Names should help readers understand the purpose:

- **main** for the primary resource when a module manages only one object of that type.
- **private** or **public** for subnet groups by function.
- **application** for resources serving a specific workload.
- **shared** for shared resources with a clear owner.

Avoid naming solely after cloud IDs or the creator's name. IDs can be used as inputs/identities; Terraform addresses should reflect their role in the configuration.

### 11.2. Choosing count or for_each

If resources have stable logical keys, **for_each** usually makes addresses easier to identify:

~~~hcl
resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id            = var.vpc_id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone
}
~~~

Addresses take the form:

~~~text
aws_subnet.private["app-a"]
aws_subnet.private["app-b"]
~~~

For existing resources, choose meaningful and stable keys. Do not use list indices that shift with ordering when a clear logical key can be used.

### 11.3. Pre-calculating import addresses

If a resource is inside a module or uses `for_each`, the import address must include the full module path and key.

Examples:

~~~text
module.network.aws_vpc.main
module.network.aws_subnet.private["app-a"]
module.application.aws_instance.web["blue"]
~~~

When passing addresses containing brackets and quotes through a shell, quote them properly for the shell in use. Verify that Terraform receives a single valid address before running the import command.

## 12. Preparing HCL before import

Before writing state, create a resource block matching the expected resource type and address. The configuration should describe the attributes the team wants Terraform to maintain.

Example of an existing VPC:

~~~hcl
resource "aws_vpc" "existing" {
  cidr_block           = "10.90.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name        = "legacy-network"
    Environment = "production"
  }
}
~~~

The values in the example must be replaced with values verified from the actual resource and team policy. Do not copy examples into production without verification.

### 12.1. Declaring sufficient meaningful attributes

An import configuration should:

- Describe important, manageable arguments.
- Use input variables for environment-specific values.
- Declare tags/labels according to policy.
- Preserve required attributes to avoid unwanted diffs.
- Avoid attempting to declare read-only or computed-only attributes.
- Use outputs/inputs to express dependencies.

You do not necessarily need to declare every attribute returned by the provider. The goal is a clear, maintainable configuration reflecting the desired state.

### 12.2. Do not put secrets into HCL or inventory

If a resource has passwords, tokens, or secrets, use a secret manager or protected variable delivery mechanism. Avoid writing sensitive values into Markdown, tickets, shell history, or uncontrolled plan reviews.

Marking variables/outputs as `sensitive` limits display in certain outputs, but state and plans still need to be protected.

## 13. Choosing an import method

Terraform supports two common approaches: the traditional CLI command and declarative `import` blocks in HCL.

### 13.1. The terraform import command

General syntax:

~~~bash
terraform import ADDRESS ID
~~~

Example:

~~~bash
terraform import aws_vpc.existing vpc-0a12bc34de56f7890
~~~

This command imports an object into the specified resource address in the current root module's state. The ID format depends on the resource type and provider.

With the traditional CLI approach, the corresponding resource block must exist in the configuration so Terraform knows the target address. The `import` command updates state; it does not automatically write a complete HCL configuration for the resource.

After importing, run plan to check whether the current configuration matches the state read by the provider.

### 13.2. Import block in HCL

Import blocks are supported from Terraform 1.5.0 onward. Example:

~~~hcl
resource "aws_vpc" "existing" {
  cidr_block           = "10.90.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name = "legacy-network"
  }
}

import {
  to = aws_vpc.existing
  id = "vpc-0a12bc34de56f7890"
}
~~~

The import block declares the target address and resource identity. When running plan, Terraform displays the import action along with any configuration changes that might occur. When applying the reviewed plan, Terraform records the resource into state.

The advantage of import blocks is that the operation is stored in the repository, can be reviewed via pull requests, and is applied through the standard plan/apply workflow. After import is complete, the team may remove the import block if it is no longer needed, while keeping the resource configuration.

### 13.3. Comparing the two approaches

| Criterion | terraform import | import block |
|---|---|---|
| Declaration method | CLI command | HCL in repository |
| Prior review | Usually requires a separate process around the CLI operation | Can be reviewed in plan and pull request |
| Multiple resources support | Run one command at a time | Multiple import blocks can be declared |
| State write | Directly during the import operation | When applying the plan containing the import |
| HCL configuration | Resource block must be prepared | Requires resource block or can be combined with config generation |
| Best suited for | Single imports, legacy workflows, or controlled manual operations | Reviewed, repeatable imports integrated with CI/CD |

Both approaches require an exact ID, valid address, provider support, and access permissions. Import blocks do not eliminate the requirement to review the plan.

### 13.4. Generating configuration with generate-config-out

In some cases, Terraform can assist in generating an initial configuration for resources declared in import blocks using the **-generate-config-out** option of the plan command:

~~~bash
terraform plan -generate-config-out=generated.tf
~~~

Exact usage depends on the Terraform version and import configuration. This is a helper tool for creating an HCL draft, not proof that the configuration is complete or complies with internal standards.

After generation, review:

- Generated arguments and default values.
- Provider attributes that cannot be managed.
- Resource names and structure.
- Tags/labels and naming conventions.
- Inputs/outputs that should become variables.
- Dependencies and module boundaries.
- Sensitive attributes.

Do not apply solely because Terraform was able to generate a configuration. Edit, review, and re-plan until the diff is intentional.

## 14. Process for onboarding a batch of resources

An import effort should be broken into small groups by domain or dependency. Do not import an entire account in one go.

### Step 1 — Lock down scope

Specify the account/project, region, environment, resource types, system, and participating owners. Mark out-of-scope items directly in the inventory.

### Step 2 — Verify ownership

Confirm which team is responsible, whether the resource is already managed by another IaC tool, and whether a handover is needed.

### Step 3 — Classify

Assign each resource to manage, reference, exclude, or investigate. Only ready resources proceed.

### Step 4 — Build the dependency map

Identify parent/child relationships, shared resources, ordering, and state boundaries. Verify that no two root modules claim the same resource.

### Step 5 — Verify provider import support

Check provider source/version, resource type, import identity, and provider limitations.

### Step 6 — Choose addresses and write HCL

Design stable addresses, inputs/outputs, tags, and dependencies. Prepare resource blocks or import blocks.

### Step 7 — Review the import plan

Review the resource list, identities, target state, risks, and plan. Ensure there are no unexpected creates, destroys, or replacements.

### Step 8 — Import in small groups

Start with a low-risk group or a verified foundational domain. After each group, inspect state and plan before expanding.

### Step 9 — Reconcile configuration

Adjust HCL to reflect the desired state. If infrastructure changes are needed, create a separate reviewed change rather than mixing them into the onboarding operation.

### Step 10 — Hand over ownership

Update READMEs, runbooks, owners, state locations, pipelines, and onboarding history. The new owner confirms readiness to operate the resources.

## 15. Reading the plan after import

After import, the plan is a critical check to confirm the configuration and state align with actual infrastructure.

Run:

~~~bash
terraform plan
~~~

Read each resource and classify changes:

| Common indicator | Meaning | Review question |
|---|---|---|
| No changes | Configuration matches the state Terraform observes | Are all critical attributes and the right owner present? |
| Create | Terraform wants to create a resource | Was the resource missed or imported to the wrong address? |
| Update in-place | Terraform wants to modify attributes | Is the change intentionally accepted? |
| Destroy | Terraform wants to delete a resource | Why is the resource no longer in the configuration? |
| Replace | Terraform wants to replace a resource | Is there a risk of downtime or data loss? |
| Unknown | Value is only known after apply | Does it affect the review decision? |

### 15.1. Plan shows create after import

If the plan proposes creating an already existing resource, possible causes include:

- The resource has not been imported.
- The import ID is wrong or belongs to another account/region.
- The HCL address does not match the address in state.
- The resource type or provider mapping is incorrect.
- State is being read from a different backend/workspace.

Stop and inspect the address, ID, backend, and workspace. Do not apply to “try it out” because Terraform may create a duplicate object.

### 15.2. Plan shows update in-place

Some actual attributes differ from the configuration or the provider has different defaults. Determine which changes are intentional and which stem from missing arguments or inaccurate inventory data.

If you want to keep the current state, update HCL with the verified values. If you want to standardize, create a separate change and assess its impact.

### 15.3. Plan shows replacement or destroy

Replacement/destroy is a signal to stop and review. Check which attribute forces replacement, whether the resource holds critical data or dependencies, and whether provider behavior changed between versions.

Do not apply just to make the plan clean. The goal is to properly manage infrastructure with approved changes, not to eliminate every diff at all costs.

## 16. Managing address changes after import

Once a resource is in state, renaming the resource or moving it across modules can make Terraform think the old address was deleted and a new address was created.

You can use a **moved block** to describe address transitions in the configuration:

~~~hcl
moved {
  from = aws_vpc.existing
  to   = module.network.aws_vpc.main
}
~~~

Terraform uses this information to transition the state address during plan/apply without recreating the resource, provided the move is valid. Review the plan to confirm Terraform recognizes it as a move rather than a destroy/create.

If refactoring modules or `for_each`, list old and new addresses, verify stable keys, and record the migration. Do not manually edit state JSON as a routine way to rename resources.

## 17. When to defer import

Do not proceed with import when:

- The resource is in an active incident or emergency production change.
- The owner has not agreed to take responsibility.
- Another pipeline is managing the same resource.
- The state/backend is not yet protected or defined.
- The provider import format has not been verified.
- Resource dependencies are not yet understood.
- The plan contains unexpected replacements or destroys.
- There is no suitable backup or recovery procedure.
- The resource is about to be decommissioned or replaced.
- Inventory data is stale or the ID cannot be determined.

Deferring import is a valid scope-management decision. Record the missing conditions, responsible owner, and review date.

## 18. Pre-import checklist

Use this checklist for each resource group:

- [ ] Account/project, region, and environment are verified.
- [ ] Resource ID is verified from a reliable source.
- [ ] Technical owner and responsible team are confirmed.
- [ ] Resource is not managed by another state, or a handover plan is in place.
- [ ] Decision (manage/reference/exclude/investigate) is recorded.
- [ ] Dependencies and consumers are mapped.
- [ ] Root module, backend, workspace, and state location are identified.
- [ ] Provider source/version and import support are checked.
- [ ] Import identity/ID format is confirmed per provider documentation.
- [ ] Terraform address is stable and non-overlapping.
- [ ] Resource configuration describes critical attributes.
- [ ] Current-state baseline and drift are evaluated.
- [ ] Backup/state recovery and access permissions are confirmed.
- [ ] Plan contains no unexpected creates/destroys/replacements.
- [ ] Owner/reviewer/approver and stop conditions are agreed upon.
- [ ] Runbook and handoff are updated after onboarding.

## 19. Takeaways

Before bringing existing resources into Terraform, inventory the right account, region, and environment; verify IDs, owners, status, and dependencies. Classify each resource as Terraform-managed, data-source reference only, excluded from scope, or needing further investigation. Do not import a resource if ownership is unclear or another state is managing it.

Choose root modules and states based on lifecycle, access permissions, and blast radius. Check provider import support, verify the identity format, design stable addresses, and write HCL reflecting the desired state. Both CLI import and import blocks require review; import blocks can bring the operation into a controllable plan/apply workflow.

After importing, read the plan to detect creates, updates, replacements, or destroys. Adjust the configuration and handle drift per approved decisions. Only when state, configuration, ownership, and operational procedures are all clear is a resource truly and safely onboarded into Terraform.
