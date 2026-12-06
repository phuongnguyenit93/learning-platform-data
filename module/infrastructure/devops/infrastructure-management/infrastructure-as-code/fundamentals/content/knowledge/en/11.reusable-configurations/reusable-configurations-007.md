# Checking Contract Changes Before Upgrading a Component

IaC modules help teams package infrastructure configurations into reusable components. A module can create a network, servers, a service cluster, or an entire application platform. When multiple environments and teams share a module, changes inside the module can impact places that the module developer does not directly operate.

To upgrade safely, you must understand the **contract** the component offers to its users: what inputs are accepted, what outputs are guaranteed, what behavior is preserved, and what conditions must hold when using it. Contract changes can invalidate a caller's configuration, cause resources to be replaced, or cause an application to receive different values even though the calling code did not change.

In the `DEVOPS_IAC_FUNDAMENTALS` module, checking contract changes is a crucial step when reusing configurations, managing dependencies, and reviewing plans. It helps teams detect consumer impact before releasing a new version or applying changes to a running environment.

## 1. What Does an IaC Component Contract Include?

A contract is the set of commitments a component makes to its consumers. For a Terraform module, the contract is more than a list of input variables. It also includes:

- **Inputs:** variable names, data types, default values, validation rules, semantics, and usage conditions.
- **Outputs:** output names, value types and structures, semantics, stability, and sensitivity level.
- **Behavior:** which resources are created, updated, or deleted; naming conventions; dependency relationships; networking, security, backup, and storage policies.
- **Compatibility requirements:** supported Terraform versions, providers, dependent modules, and platforms.
- **Resource lifecycle:** resource addresses, physical identifiers, replacement rules, and how state transitions when structure changes.
- **Operational requirements:** required permissions, required secrets, idempotency/re-runnability, error handling, and post-deployment verification signals.

For example, a network module may expose variables **cidr_block**, **subnet_count**, and **enable_nat**, while exporting **network_id** and a list of **subnet_ids**. Callers may rely on those output names, types, and meanings. If the module changes **subnet_ids** from a list of IDs to a list of objects containing IDs and zones, caller configurations referencing it directly may break.

Contracts also exist at other layers. Providers have resource and data source schemas; platform APIs have requests, responses, statuses, and error rules; scripts or pipelines have parameters and exit codes. When a module wraps these layers, a change in a lower layer can become a contract change for the module.

## 2. Why Check the Contract Before Upgrading?

An internal change does not necessarily alter the contract. For instance, a module can reorganize files or extract local values while keeping inputs, outputs, and observable behavior unchanged. Conversely, even a single-line change can break consumers if it renames an output or alters a resource address.

Common risks include:

1. **Callers become incompatible:** variables are removed, renamed, or retyped, causing calling configurations to fail validation.
2. **Effective values change:** new defaults give servers different sizes, networks different scopes, or altered security policies.
3. **Resources are replaced:** changing immutable attributes or resource addresses can trigger destroy/create.
4. **Output structure changes:** downstream modules can no longer read values along the old path.
5. **Provider behavior changes:** with identical configuration, a newer provider normalizes values differently or handles attributes differently.
6. **Unexpected blast radius:** the module is used across environments or repositories that the module developer is not fully aware of.

Checking the contract helps catch these risks before updating dependencies or applying. A plan shows which resources the tool intends to change; a contract review explains why those changes might impact consumers of the component.

## 3. Distinguishing Compatible Changes from Breaking Changes

A helpful classification is to evaluate changes from the perspective of existing callers.

| Change type | Example | Typical impact |
| --- | --- | --- |
| Compatible optional addition | Adding an input with a sensible default; adding a new output without altering existing ones | Existing callers generally continue working |
| Bug fix without altering commitments | Fixing a calculation error so results match the documented contract | Actual values may shift from previous buggy behavior; requires evaluation |
| Default behavior change | Changing default replica count, region, encryption, or access policy | Caller configuration stays unchanged yet deployment outcomes differ |
| Breaking change | Removing/renaming inputs or outputs; changing types; adding required inputs | Existing callers may fail validation or fail to function |
| Resource lifecycle change | Changing resource addresses or attributes forcing replacement | May require state migration or resource recreation |
| Dependency change | Upgrading provider or dependent module versions | Can change schemas, plans, and state interpretation |

Do not rely solely on code compiling or passing validation to conclude a change is compatible. A new default may not cause caller errors yet still introduce major shifts in cost, security, or availability.

### 3.1. Input Changes

Suppose the first version of a module defines:

~~~hcl
variable "instance_type" {
  type        = string
  description = "Instance type"
  default     = "small"
}
~~~

If the variable is renamed to **machine_type**, every caller passing **instance_type** must be updated. If the default is removed and the variable becomes required, callers that previously omitted it will become invalid.

Changing data types can also break the contract:

~~~hcl
# Previously
variable "subnet_ids" {
  type = list(string)
}

# New version changes to an object structure
variable "subnets" {
  type = list(object({
    id   = string
    zone = string
  }))
}
~~~

This may be a cleaner data model for the new version, but callers must transform their data and update references. For a smooth transition, you can retain the old input for a deprecation window, mark it deprecated in documentation, and state when it will be removed.

### 3.2. Output Changes

Outputs are typically used by callers to wire modules together or configure applications. Removing an output, renaming it, or altering its structure can break downstream modules.

For example, a caller currently uses:

~~~hcl
module "network" {
  source = "../modules/network"
}

module "application" {
  source    = "../modules/application"
  subnet_id = module.network.subnet_ids[0]
}
~~~

If the new version replaces **subnet_ids** with **subnets** where each element is an object, callers must update their references. Whenever possible, add the new output first, keep the old output during a transition window, and publish a deprecation schedule.

### 3.3. Default Value Changes

Changing a default is typically syntactically compatible yet can alter behavior. Examples:

- Default encryption switches from off to on.
- Default replica count increases from one to three.
- Default instance type shifts to a larger sizing tier.
- Default access rules narrow or widen.
- Data retention policies change.

These changes can impact cost, accessibility, capacity, or resource replacement. Release notes must explicitly list the old and new defaults, applicability conditions, and how callers can preserve previous behavior if needed.

## 4. Resource Address and State Changes

A module's contract also includes the identity of resources managed by Terraform. Resource addresses can change when teams rename resources, move resources into child modules, or change **for_each/count** structures.

For example, an old resource:

~~~hcl
resource "example_network" "main" {
  name = var.name
}
~~~

is refactored into:

~~~hcl
module "network_core" {
  source = "./network-core"
  name   = var.name
}
~~~

Even though the underlying resource remains the same network, its managed address in state has changed. Unless Terraform is instructed to map the old address to the new one, the plan may propose deleting the old resource and creating a new one.

Where supported, you can use a **moved block** to declare the address transition:

~~~hcl
moved {
  from = example_network.main
  to   = module.network_core.example_network.main
}
~~~

A **moved block** lets Terraform transfer the state mapping for the corresponding resource. It does not make every change safe: if resource attributes also change in a way that forces replacement, the plan may still propose replacement. Verify exact old and new addresses, supported Terraform versions, and plan results.

Do not treat a **moved block** as a fix for every state discrepancy. If a resource was created outside Terraform or state lacks the old mapping, a separate import or recovery workflow is required. Before migrating, back up the state and ensure no other process writes to state concurrently.

## 5. Contracts of Providers and Dependent APIs

A reusable module typically invokes providers to manage platform resources. Therefore, contract reviews must examine dependencies as well:

- Does the provider still support the resources and data sources being used?
- Have attribute types, valid values, or defaults changed?
- Which attributes have been deprecated or removed?
- Do schema changes require a state upgrade?
- Has the platform API changed behaviors, limits, states, or error rules?
- Does the new provider version require a different Terraform version?

For example, a module may declare **enable_encryption = true**, yet a newer provider changes how encryption policies are represented or adds a required attribute. The old configuration may no longer be sufficient to create the resource. In other cases, the provider still accepts the configuration yet reads back a new default from the API, causing plans to show drift.

Not every API change appears immediately in the provider schema. The target service may update server-side policies or behavior. For critical attributes, verify effective values via the API or independent policy checks after deployment.

## 6. Finding All Consumers Before Making Changes

A shared module may be called across many environments, repositories, or teams. Whoever modifies the module must determine its usage scope before releasing.

A workflow for finding consumers may include:

1. Search for references to the module source across configurations managed by the team.
2. Identify the version or Git ref each caller currently uses.
3. Record which inputs are passed and which outputs are referenced.
4. Classify callers by environment and criticality.
5. Determine which consumers can upgrade immediately, need migration, or must remain on the older version.

Do not assume that only callers in the same repository depend on the module. If the module is published to an internal registry or consumed via Git, inspect usage lists and release records across projects.

A simple compatibility table helps track impact:

| Consumer | Current version | Affected inputs/outputs | Action |
| --- | --- | --- | --- |
| staging | 1.4.0 | Uses `subnet_ids` output | Test upgrade and run integration tests |
| production | 1.3.2 | Passes `instance_type` | Hold current version until migration completes |
| sandbox | Git tag v1.4.0 | Does not use changed output | Verify plan before upgrading |

Specific details must come from the organization's repositories and release systems. The table above only illustrates how to track impact.

## 7. Testing the Module Contract

Contract testing verifies that the component continues to meet its published commitments. Test configuration validity, outputs, resource behavior, and consumer integration.

### 7.1. Testing the Input Interface

- Do public variables match the documented names and data types?
- Are defaults appropriate and free of unintended changes?
- Does validation accept valid values and reject invalid ones?
- Do required variables produce clear error messages when omitted?
- How are `null` values, empty lists, and objects with missing attributes handled?

### 7.2. Testing Outputs

- Do outputs exist and keep their exact names?
- Are data types, structures, and semantics stable?
- Do outputs return the correct IDs or endpoints of created resources?
- Are sensitive values marked appropriately, and should they be exported at all?
- Can downstream modules consume outputs without accessing module internals?

### 7.3. Testing Behavior and Plans

For each module version, verify:

- Does the initial plan create the expected set of resources?
- Does the first apply provision infrastructure as required?
- Is a second plan stable (no-op) when inputs have not changed?
- Do input changes trigger updates or replacements as documented?
- Does disabling a feature delete resources or widen permissions unexpectedly?
- Do resource address migrations preserve physical resources?

A clean second plan with no unexpected changes is a useful signal of safe repeatability. Still, verify side effects of scripts and external systems that the plan cannot observe.

### 7.4. Testing Realistic Consumers

A module may pass internal tests yet break a caller because the caller combines inputs and outputs in a way the module author did not anticipate. Therefore, test at least one representative consumer configuration alongside the new version.

For example, if the network module exports **subnet_ids** for the application module to consume, tests should call both modules and verify that networking or referencing configurations remain valid. This proves the contract between the two components in realistic usage.

## 8. Safe Component Upgrade Workflow

An upgrade workflow can be structured into the following steps:

~~~mermaid
flowchart TD
    A["Propose module/provider change"] --> B["Compare old and new contracts"]
    B --> C["Classify compatibility and breaking changes"]
    C --> D["Find consumers and dependencies"]
    D --> E["Test module and consumers"]
    E --> F["Generate plan, review state and impact"]
    F --> G{"Ready for release?"}
    G -->|No| H["Revise or create migration plan"]
    H --> B
    G -->|Yes| I["Release version and upgrade guide"]
    I --> J["Upgrade environment by environment"]
    J --> K["Verify and monitor"]
~~~

Detailed execution steps:

1. **Record the current contract.** Document inputs, outputs, defaults, validations, dependencies, and resource behavior.
2. **Describe the change.** Specify which fields are added, modified, or removed; what behavior changes; and which resources may be replaced.
3. **Classify compatibility.** Determine whether the change breaks callers or alters default behavior.
4. **Find consumers.** Inventory callers and identify which versions they use.
5. **Design a transition path.** For breaking changes, consider keeping old inputs/outputs in a transitional release, providing a migration guide, or releasing a major version.
6. **Run contract tests.** Test the module, representative consumers, plans, and edge cases.
7. **Review state and plan.** Back up state per procedure; inspect create, update, replace, destroy, and migration operations closely.
8. **Release with records.** Tag an immutable version or tag, and update docs and release notes.
9. **Upgrade environment by environment.** Validate in lower-risk environments first before expanding.
10. **Verify post-upgrade.** Check resource state, policies, connectivity, service health, and drift.

Do not bundle multiple major contract changes into a single upgrade if they can be separated. When a plan proposes replacing critical resources, evaluate downtime, data, backups, DNS, connectivity, and rollback options before applying.

## 9. Versioning and Deprecation Policy

Semantic Versioning (SemVer) is a common convention for communicating the magnitude of changes in versioned components:

- **PATCH:** backward-compatible bug fixes without intentionally changing the public contract.
- **MINOR:** adding functionality in a backward-compatible way.
- **MAJOR:** changes that break the contract or require callers to migrate.

SemVer is only effective when the team clearly defines the public contract boundary and follows release discipline. A default change may not cause syntax errors for callers yet still have major impact; teams must clearly announce behavior changes and assess impact rather than looking solely at version numbers.

Deprecation is the process of announcing that an input, output, or behavior will stop being supported in the future. A good deprecation policy should:

- Clearly state the deprecated item and its replacement.
- Explain the reason and impact.
- Maintain support during a published transition period whenever possible.
- Provide warnings or checks so callers detect legacy usage.
- Announce the planned removal version and migration instructions.

Do not immediately remove an output or input still in use without assessing consumers. When removal is urgent due to security or a critical bug, state the deadline and emergency handling steps clearly.

## 10. Example: Upgrading a Network Module That Changes Output Structure

Suppose version 1.x of the network module exports:

~~~hcl
output "subnet_ids" {
  value = [for subnet in example_subnet.private : subnet.id]
}
~~~

The application module uses the first element:

~~~hcl
subnet_id = module.network.subnet_ids[0]
~~~

In version 2.x, the team wants to include availability zone details and change the output to a list of objects:

~~~hcl
output "subnets" {
  value = [
    for subnet in example_subnet.private : {
      id   = subnet.id
      zone = subnet.availability_zone
    }
  ]
}
~~~

This is an output structure change and can break callers relying on `subnet_ids`. A safe transition path can be:

1. Add the new `subnets` output in a transitional version.
2. Retain the old `subnet_ids` output so existing callers continue working.
3. Update documentation, examples, and deprecation warnings.
4. Migrate callers to `module.network.subnets[0].id`.
5. Run validate, plan, and integration tests for each consumer.
6. Remove `subnet_ids` only in the announced major version.

If the output change accompanies moving resources into a child module, check state addresses and use `moved` blocks where appropriate. Keeping the old output does not automatically solve resource address migration.

## 11. Pre-Upgrade Review Checklist

- Have all inputs, outputs, defaults, validations, and public behaviors of the component been identified?
- Which changes are strictly internal, and which affect callers?
- Were any inputs or outputs removed, renamed, retyped, or restructured?
- Do new defaults change security, cost, performance, or availability?
- Can any resource address or attribute change trigger resource replacement?
- Have providers, dependent modules, or tool versions changed?
- Have all consumers and their currently pinned versions been identified?
- Have contract tests and representative consumer tests passed?
- Does the plan contain any unexpected create, replace, or destroy actions?
- Has state been backed up and have migrations been verified?
- Do release notes list breaking changes, deprecations, and migration steps?
- Is there a plan for environment-by-environment rollout, post-apply verification, and rollback?

## Conclusion

An IaC component's contract encompasses inputs, outputs, defaults, validations, resource behavior, dependencies, and operational commitments. Changes can be syntactically compatible yet alter infrastructure outcomes; changing resource addresses or schemas can affect state and lead to resource replacement.

Before upgrading a module or provider, compare the old and new contracts, classify breaking changes, locate consumers, run integration tests, and review both the plan and state. Versioning, release notes, and deprecation policies enable callers to migrate intentionally. When changes are verified from both the component and consumer perspectives, reusable configurations can evolve without surprising running environments.
