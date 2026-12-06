# Default Values from Tools, Providers, and Target Services

When describing infrastructure with Infrastructure as Code (IaC), not every attribute appears explicitly in source code. Some values are declared in modules, some are filled in automatically by the tool or provider, and some are decided by the target platform only when receiving the resource creation request. As a result, two configurations that look identical can still produce different infrastructure if they run with different tool versions, providers, environments, or service policies.

Default values reduce repetitive configuration and make modules more convenient to use. However, a default value is still a configuration decision. If the author does not know where it comes from, the effective value can be obscured, change over time, or differ from what the operations team expects.

In the `DEVOPS_IAC_FUNDAMENTALS` module, understanding the origin of default values helps teams describe desired state clearly, manage dependencies and state accurately, review change plans, and reproduce environments consistently through CI/CD.

## 1. What Is a Default Value?

A default value is the value used when the caller does not provide a specific value for a parameter or attribute. This value may be defined in source code, in the tool, in the provider, or by the target service.

For example, a module that creates a virtual machine may allow users to omit the machine size. The module selects a default size. If the module does not select one, the provider may use its own default value. If the provider also omits that attribute when sending the API request, the target service may apply its own service rule.

Key distinctions to make:

- **Declared value:** explicitly specified by the author in code or inputs.
- **Module default value:** chosen by the module on behalf of the caller when the input is omitted.
- **Tool or provider default value:** filled in or derived by the tool or provider while processing the configuration.
- **Target service default value:** applied by the API or platform when the request does not specify the attribute.
- **Effective value:** the final value actually used for the resource in a specific environment.

Do not treat these concepts as synonymous. A value written in code can differ from the value the provider sends to the API; the value received by the API can differ from the value stored or displayed after the resource is created.

## 2. Three Layers That Commonly Provide Default Values

### 2.1. Defaults Defined by Source Code and IaC Modules

The first layer resides in the team's own code. A module can set a default value for an input variable, or define a shared value using a local. When the caller does not pass an input, the module uses the defined value.

Example in HCL:

~~~hcl
variable "instance_size" {
  description = "Machine size for the web service"
  type        = string
  default     = "small"
}

resource "example_instance" "web" {
  size = var.instance_size
}
~~~

In this example, `small` is the module default. Module consumers can pass a different value to override it. This default lives in the source repository, so the team can review changes, test, and version it alongside the module.

Module-layer defaults work well for intentional, stable choices that make sense for most use cases. However, if a module is used across multiple environment types, a value suitable for testing may be too small for production. The module should clearly document the meaning, scope of applicability, and how to override each input.

A well-designed module should also validate inputs. For instance, if only a fixed set of sizes is allowed, validation can reject unsupported values. If a value depends on the environment or deployment region, require the caller to pass it explicitly rather than silently choosing a potentially inappropriate value.

### 2.2. Defaults Supplied by the Tool or Provider

The provider is the integration layer between the IaC resource model and the target platform's API. The provider defines supported attributes, data type conversions, how state is read, and how create or update requests are sent.

Depending on its design, a provider may:

- Set a default value for an attribute if the configuration leaves it blank.
- Read values from environment variables, configuration files, or session credentials.
- Derive a value from another attribute or from provider configuration.
- Omit an unspecified attribute so the target service decides.
- Read the actual value back from the API after resource creation and record it in state.

For example, a provider may pick up the deployment region from a pipeline's environment configuration. The module code does not hard-code a specific region, yet the VM is still created in a region because the provider obtained the value from the runtime environment. If staging and production pipelines have different environment variables, the exact same code may deploy into two different regions.

Providers can also change default handling across versions. One version might not choose an attribute automatically, while a newer version adds a default value or changes value normalization. When upgrading a provider, a plan may report changes even though the resource source code has not changed.

Therefore, pin provider versions, read documentation and release notes, and run plans in a test environment before rolling out a version update broadly.

### 2.3. Defaults Decided by the Target Service or API

If a request sent to the API lacks an attribute, the target service may choose a value automatically. This decision can depend on resource type, region, account, organization policies, API version, or current service state.

For example, a storage service might choose an initial storage class if the request does not specify one; a database service might use the account's default backup setting; or a compute platform might select a default for a networking option.

Service defaults are typically documented in API references or product documentation. They can change over time as the provider updates the service. Some values also depend on account-level or region-level policies. Consequently, the same request omitting an attribute can produce different results at two different times or in two different environments.

Unlike defaults written in a module, service-side defaults may not appear fully in source code or pre-apply plans. The tool may only read the effective value after the resource has been created and state is refreshed.

## 3. How the Effective Value Is Formed

The processing flow can be visualized as follows:

~~~mermaid
flowchart TD
    A["Module caller"] --> B["Inputs and module defaults"]
    B --> C["IaC tool processes configuration"]
    C --> D["Provider applies rules and environment config"]
    D --> E["Request sent to API"]
    E --> F["Target service applies platform defaults"]
    F --> G["Resource with effective value"]
    G --> H["Provider reads back status"]
    H --> I["State and refresh result"]
~~~

This is a conceptual model. Exact ordering and precedence depend on the IaC language, provider schema, and service API. In some cases, the provider fills in a value before sending the request; in other cases, the provider omits the attribute and lets the target service decide. There is no single universal precedence rule across all tools.

A common rule is that a value explicitly specified by the caller takes precedence over a module default. However, when an attribute is omitted, you cannot simply guess which layer will supply the next value. Check the module contract, provider schema and documentation, and the service API documentation.

| Value source | Who controls it? | When can it change? | How to verify |
| --- | --- | --- | --- |
| Declared input | Module caller or code-owning team | When code or input variables are edited | Code review, input variables, and plan |
| Module default | Module development team | When a new module version is released | Read module code, docs, and tests |
| Tool/provider default | IaC project and provider maintainers | When upgrading tool/provider or changing runtime environment | Version pinning, schema, release notes, and plan |
| Service/API default | Service vendor and account policies | When service, region, or policy changes | API docs, querying live config, and state after refresh |
| Effective value | Combined from the above layers and live environment | When any contributing source changes | Read resource status, policy checks, and runtime tests |

## 4. What Risks Do Hidden Defaults Create?

### 4.1. Same Source Code, Different Environments

If region, machine type, storage class, or network options are pulled from the runtime environment, two pipelines can deploy the same module with different results. This may be intentional, but if undocumented it makes reproducing environments difficult.

For example, one pipeline has a default region variable set to `region-a` while another pulls `region-b` from agent configuration. Someone reading the source code sees no difference because the value is not passed directly in the module. When an incident happens, the team may struggle to determine where resources were created and why.

The solution is to explicitly declare high-impact inputs such as region, account, network, machine type, and storage class. Pipelines should record the inputs used alongside artifacts and deployment results.

### 4.2. Defaults Changing Across Versions

Suppose a provider changes the default of a storage attribute in a new version. When a project upgrades the provider, new resources may receive a different value. Depending on how the provider models that attribute, the plan may also propose updating existing resources.

Similarly, a target service may change its default for new resources without altering existing ones. In that case, two resources created from the exact same code at different times may no longer match.

To reduce risk, pin tool and provider versions, commit lock files to source control, record module versions, and read release notes. For changes impacting data, security, cost, or availability, test in a representative environment and inspect actual values after creating resources.

### 4.3. Default Values May Be Insecure or Unsuitable

Default values are usually optimized for convenience or general service behavior, not necessarily an organization's requirements. For example:

- An access option might default to being broader than the desired security policy.
- A data retention policy might be shorter than compliance requirements or longer than needed, increasing cost.
- A default machine type might lack resources for real workloads or overprovision beyond actual needs.
- A default backup mechanism might fail to meet RPO and RTO targets.
- A default network option might create access paths incompatible with the architecture.

Never assume a vendor default is the safest choice. For attributes affecting access control, encryption, data retention, network connectivity, backups, availability, and cost, the team should define clear requirements and declare values explicitly.

### 4.4. Harder-to-Interpret Change Plans

Plans are an important tool for previewing impact. However, some attributes are only known after apply or after the provider re-reads the resource. A plan might show unknown values, inferred values, or omit highlighting a default applied by the target service.

Therefore, a plan does not always reveal every effective value. Reviewers must recognize which attributes are omitted, which are computed by the provider, and which are decided by the API. After applying, verify critical attributes via state, API queries, or policy verification tools.

### 4.5. Drift and Differences Between State and Reality

State records information that the provider reads and manages. When a provider supports reading back an attribute, the live value can be written into state even if the source code does not declare that attribute directly. If the target service alters the value or an administrator edits it manually, the next refresh can reveal divergence.

However, not every default value is read back or stored in state by the provider. If the provider does not track an attribute, plans may fail to detect drift. For critical attributes, verify independently via APIs or policy checks, and define which source is authoritative when discrepancies arise.

## 5. Example: One Resource with Multiple Default Sources

Suppose a team has a module that creates a virtual machine. The module accepts machine size and deployment region. If the caller omits machine size, the module picks `small`. If region is omitted, the provider might read region from environment variables. Several other optional attributes are omitted so the target service chooses values.

~~~hcl
variable "instance_size" {
  type        = string
  description = "Virtual machine size"
  default     = "small"
}

variable "region" {
  type        = string
  description = "Deployment region"
}

provider "example" {
  region = var.region
}

resource "example_instance" "web" {
  size = var.instance_size
  # Other optional attributes may be handled by the provider
  # or target service according to their defaults.
}
~~~

In this example:

- `small` is a module-defined default.
- `region` is a required input; the pipeline must supply it explicitly.
- The provider receives the declared region and uses it when calling the API.
- Omitted optional attributes may receive provider or target service defaults depending on the schema and provider implementation.

Suppose the team deploys staging with size `small` and production with size `medium`. This is an intentional difference if the pipeline supplies the corresponding inputs and records them. If production accidentally omits the size variable and falls back to the `small` default, the code may still be valid while the resource fails to handle expected load.

One improvement is to require callers to supply values that must be decided per environment, while keeping defaults for low-risk choices:

~~~hcl
variable "instance_size" {
  type        = string
  description = "Environment virtual machine size"

  validation {
    condition     = contains(["small", "medium", "large"], var.instance_size)
    error_message = "instance_size must be small, medium, or large."
  }
}
~~~

Without a default, the caller must pass a value. This makes the decision explicit in environment configuration or pipeline inputs. This pattern fits high-impact attributes where no single choice is safe for every case.

## 6. When to Declare Explicitly vs. When Defaults Are Acceptable

There is no need to re-declare every attribute if the default is stable, documented, and suitable for all environments in use. Repeating too many values makes code verbose, harder to update, and unnecessarily cluttered.

However, declare explicitly when a value:

- Affects security, access control, encryption, or network boundaries.
- Determines storage location, retention period, or data recovery capability.
- Significantly impacts cost, performance, scalability, or availability.
- Must remain consistent across multiple accounts, regions, projects, or environments.
- May change during provider upgrades or target service updates.
- Is part of business requirements, internal policies, or compliance criteria.

Defaults are acceptable when the value is low-risk, its behavior is documented, changes to it do not cause major impact, and the team has mechanisms to detect when effective values change.

| Attribute category | Recommended handling | Reason |
| --- | --- | --- |
| Deployment region and target account | Declare explicitly | Avoids creating resources in the wrong environment or scope |
| Access permissions and encryption | Declare policy explicitly | Defaults may not satisfy security requirements |
| Data retention, backup, and deletion | Declare explicitly | Affects recovery, compliance, and cost |
| Machine size or service tier | Choose per environment and load | Generic defaults may fail to meet capacity needs |
| Optional descriptive tags | Can use module defaults | Operational impact is usually low if conventions are aligned |
| Low-impact internal settings | Can keep documented defaults | Reduces repetitive configuration |

Decisions to rely on defaults should be documented in module docs: where the value comes from, when it applies, how to override it, and associated risks.

## 7. Managing Defaults in Modules and CI/CD

### 7.1. Design Clear Module Interfaces

Modules should clearly separate required inputs from inputs with defaults. Variable names should convey meaning, data type, and units where applicable. Descriptions should clarify applicability and whether the default is intended for production use.

If an input has a valid set of values, add validation. If two inputs have a dependency relationship, validate their combined conditions. Avoid using hidden defaults to mask missing information—especially for regions, accounts, permissions, and data policies.

### 7.2. Pin and Control Versions

A deployment can depend on many versions: IaC tool version, provider, module, plugin, and API. Teams should:

- Pin provider versions in configuration and commit the corresponding lock file.
- Pin module versions or released commits/tags.
- Record the tool version running in the pipeline.
- Read release notes before upgrading.
- Run plans and tests in staging/test environments before updating production.

Version pinning does not make target service defaults immutable. It controls only part of the sources of change. Vendors can still update APIs or service policies, so check effective values after deployment.

### 7.3. Inspect Plans and Post-Apply Values

A pipeline can deploy in the following sequence:

1. Run formatting, validation, linting, and required-input checks.
2. Confirm tool, provider, and module versions match the lock file.
3. Generate a plan and store it with metadata on environment, inputs, and source commit.
4. Run policy checks to flag omitted critical attributes or non-compliant values.
5. Require review for changes affecting permissions, networking, data, cost, and availability.
6. Apply after approval.
7. Re-read resource state, verify effective values, and run post-deployment tests.

An approved plan can become stale if inputs, state, or resources change before apply. Pipelines should regenerate or verify plan validity using the tool's supported mechanisms. Never apply an outdated plan just because it was previously approved.

### 7.4. Monitor Changes to Defaults

Teams should maintain a list of critical attributes currently relying on provider or target service defaults. When upgrading providers or receiving service change notices, review those specific attributes instead of looking only for diffs in source code.

For attributes queryable via API, automatically validate live values against desired policies. For example, a policy may require encryption to be enabled, public access to be disabled, and retention periods to fall within a defined range. These checks catch cases where service defaults change even when IaC code stays untouched.

## 8. Thought Exercise: Tracing the Source of a Value

Suppose a team deploys a storage resource without explicitly declaring storage class, encryption policy, or retention period. After deployment, the team sees values populated for these settings in the vendor console.

To understand why, answer sequentially:

1. Does the module define defaults for the related variables?
2. Does the provider declare defaults in its schema or pull values from environment variables?
3. Did the provider send those attributes in the API request?
4. If the request omitted the attributes, what value does the API documentation state the service applies?
5. Did the provider read back and store those effective values in state?
6. Is there an independent policy checking encryption and data retention?
7. If the provider or service changes its default, how will the team detect it?

After answering, the team can decide which attributes need explicit declarations, which can remain defaulted, and which checks to add to the pipeline.

## 9. Pre-Release Review Checklist

- Have the default sources for critical attributes been identified?
- Which inputs are required and which are permitted to use defaults?
- Are module defaults appropriate for all supported environments?
- Are provider and tool versions pinned, with an upgrade plan in place?
- Are target service defaults documented and re-verified?
- Are effective values verified via state or API after apply?
- Are security, data retention, backup, networking, and cost policies independently checked?
- Does the pipeline archive inputs, versions, and plan outputs for traceability?
- Is there a procedure for handling default changes or detected drift?

## Conclusion

Default values can originate from module source code, the IaC tool, the provider, or the target service. Each layer has different handling and lifecycles; final values also depend on versions, environments, and enforced policies. Therefore, omitting an attribute in code does not mean that the attribute has no value or will always receive the same value.

To reproduce infrastructure reliably, teams must know where critical defaults originate, explicitly declare choices impacting security, data, cost, and availability, pin tool/provider versions, review plans, and verify actual post-apply state. When these decisions are captured in modules and pipelines, effective values become easier to understand, validate, and trace.
