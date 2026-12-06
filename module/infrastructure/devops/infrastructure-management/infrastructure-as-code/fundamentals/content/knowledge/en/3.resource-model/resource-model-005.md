# Input Attributes, Computed Attributes, and Runtime-Only Values

In Infrastructure as Code (IaC), a resource is described through attributes. Some attributes are supplied by the configuration author to express the desired state; some are generated and returned by the tool or infrastructure provider; and some values can only be determined when the resource is actually created or updated. Properly distinguishing these categories helps you read change plans, declare relationships between resources, and design reliable outputs.

In the `DEVOPS_IAC_FUNDAMENTALS` module, the attribute model is part of how desired infrastructure state, dependencies, and state are described and managed. When operators understand which data must be supplied, which data is computed by the system, and which data cannot yet be known at plan time, they can build reproducible configurations validated through CI/CD pipelines.

## 1. Resources and Attributes

A **resource** represents an infrastructure component or object managed by an IaC tool, such as a network, subnet, virtual machine, database, firewall rule, or DNS record. A resource typically has:

- **Resource type:** specifies which tool or provider is responsible for managing that object.
- **Identifier in code:** a logical name for referencing the resource from other parts of the configuration.
- **Attributes:** describe the configuration, status, or information provided by the resource.

For example, a virtual machine resource may have attributes such as machine type, deployment region, disk size, subnet, ID, IP address, and operational status. Some attributes are choices made by the declarer; some are determined by the platform after provisioning.

Attribute naming and classification depend on the IaC tool and provider schema. Even though syntax varies, you can start with three questions:

1. Must this value be provided by the declarer to describe the desired configuration?
2. Is this value computed, allocated, or returned by the provider or platform?
3. Can the tool know this value during planning, or only after interacting with the infrastructure?

## 2. Input Attributes: Values Supplied by the Declarer

**Input attributes** (input/configurable attributes, often called arguments in some tools) are configured values requesting that a resource have a certain behavior or state. They represent the operator's intent.

Examples of input attributes:

- CIDR of a network or subnet;
- deployment region;
- virtual machine type and disk capacity;
- replica count;
- allowed ports and protocols in firewall rules;
- names, labels, and other configuration options.

Input values can be written directly in the resource block or pulled from input variables, environment-specific configuration files, or outputs of other resources. Using variables separates environment-varying values from the resource structure. For instance, the same definition can receive different CIDRs in testing and production environments.

A resource schema may designate an input attribute as:

- **Required:** the declarer must supply a valid value.
- **Optional:** the declarer may omit it; the provider or tool may apply a default value.
- **Optional with a default value:** if omitted, the system uses a defined value per the schema or provider policy.

Do not confuse default values with values computed after resource creation. Default values can usually be determined from the schema or configuration prior to applying; allocated values typically depend on results returned by the platform.

Illustrative example in HCL-like syntax:

```hcl
variable "network_cidr" {
  type = string
}

resource "example_network" "main" {
  cidr_block  = var.network_cidr # Input attribute
  environment = "test"           # Input attribute
}
```

In this example, `cidr_block` and `environment` are configuration values actively supplied by the author. `var.network_cidr` takes its value from an input variable, while the string `"test"` is declared inline. Specific resource names and syntax depend on the tool and provider in use.

### Input Validation

Inputs should be validated before applying to avoid creating invalid or insecure infrastructure. Common checks include:

- data types and formats;
- value ranges, quantity limits, and size constraints;
- ensuring CIDRs do not overlap unexpectedly;
- whether the deployment region is supported;
- whether resource names follow naming conventions;
- whether values match the target environment.

Type and range checks can be enforced at the variable or schema level. Rules that depend on environment, organizational policies, or cross-resource relationships may require additional validation steps in the pipeline.

## 3. Computed Attributes: Values Returned by the Provider or Platform

**Computed attributes** are pieces of information that the IaC tool receives from the provider or platform while reading, creating, or updating a resource. The declarer typically cannot directly dictate the exact final value of such an attribute.

Examples:

- Unique ID of a network or virtual machine;
- dynamically allocated public IP address;
- platform-generated DNS name;
- database endpoint;
- creation timestamp or status information returned by the API;
- identifier of a resource version.

Computed values reflect the actual outcome of platform operations. For instance, a declarer can request creating a virtual machine in a chosen subnet, but the specific ID and IP address are usually available only after the platform provisions the VM.

In some tools' schemas, attributes can be classified as:

| Attribute classification | Meaning | Usage |
|---|---|---|
| Required | Must have a configured value | Declarer provides the value |
| Optional | Can be configured or omitted | Provider may use a default if supported |
| Computed | Provider supplies the value | Read and reference the result returned by the provider |
| Optional + Computed | Declarer may set a value; if omitted, provider can choose or compute a value | Check schema documentation for precedence rules and defaults |

These are common labels in Terraform-style provider schemas. Other tools may use slightly different terminology or rules; rely on the documentation of the actual tool and provider.

### Computed Attributes Are Not Necessarily Always Unknown

The word "computed" describes the source or how an attribute is determined, not an assertion that the value always appears only after apply. Some values can be derived by the provider during planning; some are only available after the resource creation API returns; others change depending on the object's current state.

Therefore, distinguish between **attribute classification** and **when a value becomes known**. A computed attribute may already be known at plan time if the provider has enough information, or it may remain unknown until the operation completes.

## 4. Runtime-Only Values

A runtime-only value (value known after apply/run) is a value that the tool cannot determine concretely during planning, but expects to receive when executing operations on the resource or querying the platform. Many values such as IDs, dynamic IPs, and endpoints fall into this group.

For example, when creating a new network, the tool knows the requested CIDR upfront, but does not yet know the platform-assigned ID. If a subnet resource references that ID, the plan can still represent the dependency relationship even though the concrete ID value is not displayed yet.

```hcl
resource "example_network" "main" {
  cidr_block = "10.20.0.0/16"
}

resource "example_subnet" "app" {
  network_id = example_network.main.id # Unknown concretely before network creation
  cidr_block = "10.20.1.0/24"
}

output "network_id" {
  value = example_network.main.id
}
```

In this illustrative example:

- `cidr_block` is an input known immediately from the configuration;
- `example_network.main.id` is an attribute returned by the provider and may only be known after creating the network;
- `network_id` is an output referencing that attribute, so it may also lack a concrete value during planning;
- referencing the ID creates a dependency relationship: the network must be created before the subnet can use its ID.

### Distinguishing Unknown, Null, and Empty String

The following three states have different meanings:

| State | Meaning | Example scenario |
|---|---|---|
| Unknown | The tool cannot determine the value at the current moment | ID to be assigned by the API upon resource creation |
| `null` | No value is provided or the value is represented as absent, per tool rules | User omits an optional attribute |
| Empty string (`""`) | A string value of zero length | Name configuration intentionally passes an empty string, if allowed by schema |

Never replace an unknown value with `null`, an empty string, or a placeholder value just to make a plan look complete. Doing so can alter configuration semantics, hide dependency relationships, or pass incorrect inputs to the provider.

## 5. How Values Flow Through IaC Lifecycle Stages

Attribute values are processed across multiple stages. Stage names vary across tools, but a typical flow includes:

1. **Reading configuration and inputs:** the tool loads code, variables, defaults, and environment info.
2. **Validation and planning:** the tool validates schemas, evaluates expressions, builds the dependency graph, and calculates expected changes. Values determinable from configuration are shown; values depending on future operations are marked unknown.
3. **Applying:** the tool invokes providers in dependency order. Providers create or update resources and return platform-determined attributes.
4. **Recording state:** the tool saves the link between resources in code and actual objects, along with observed attribute values.
5. **Re-reading or subsequent planning:** the tool compares configuration against state and provider data to determine if any changes need to be made.

| Stage | Input attributes | Computed attributes |
|---|---|---|
| Configuration | Declared directly or pulled from variables | Usually referenced, no need to assign a value |
| Planning | Validated and typically already have values | May be known or marked unknown |
| Apply | Sent to the provider per schema | Returned by provider once sufficient info is available |
| State | Stores information about managed resources per tool mechanism; configuration remains the comparison baseline | Stores actual observed values for future reference |

State is crucial because it helps the tool link logical definitions in code with real resources and provider-returned values. State can contain sensitive information; store, restrict access, encrypt, and lock concurrent operations according to tool guidelines. Do not manually edit computed values in state to force deployment outcomes.

## 6. Unknown Values and the Dependency Graph

When one resource uses an attribute of another resource, the tool can infer a dependency relationship from that reference. For example, a subnet uses a network ID; a virtual machine uses a subnet ID; a load balancer references a server pool.

Unknown values do not break dependency relationships. The tool knows resource B needs a result from resource A even before knowing the concrete value to be returned. During apply, the tool executes A first, receives the output value, and passes that value to B.

A simple dependency chain:

```mermaid
flowchart TD
    A[Network definition] --> B[Provider creates network and returns network ID]
    B --> C[Create subnet using network ID]
    C --> D[Create virtual machine in subnet]
    D --> E[Provider returns VM ID and address]
    E --> F[Outputs or service configuration use address]
```

Declaring direct references usually lets the tool establish implicit dependencies. Declare explicit dependencies only when there is a real ordering requirement not expressed through a referenced value. Adding unnecessary dependencies reduces parallel execution and makes plans harder to interpret.

If an unknown value is passed to a required attribute of another resource, the tool can typically keep that value unknown and resolve it during apply. However, some operations or providers require a concrete value during planning—for example, to determine a set of objects to create or query. In such cases, the plan may require additional inputs or need to be split into stages. Read error messages and provider documentation instead of filling in guessed values.

## 7. Outputs and Reusing Attributes

Outputs publish a value from an IaC configuration for use by operators, pipelines, or other modules. Outputs typically reference resource attributes or expressions computed from multiple attributes.

For example, after creating a service, a configuration might output an endpoint for an integration test step to use. If the endpoint only exists after deployment, the corresponding output will likewise only have a concrete value after the operation completes.

When using outputs, keep in mind:

- expose only information genuinely needed by users or downstream steps;
- mark and handle sensitive values according to tool capabilities;
- do not assume all outputs are available prior to apply;
- do not leak secrets into logs, CI/CD notifications, or public outputs;
- define clear contracts if other modules or external systems depend on outputs.

Outputs are not a replacement for state. Outputs are an interface publishing a subset of results; state serves the tool in tracking and managing resources. Access to both outputs and state must be controlled according to the sensitivity of the data they contain.

## 8. Best Practices for Designing Attributes

When writing IaC configurations, apply the following principles:

1. **Separate configuration from platform-assigned values.** Supply only input attributes that operators have the authority and need to decide; reference computed attributes per schema.
2. **Name variables and outputs meaningfully.** Clear names help readers recognize whether a value is a desired CIDR, a resource ID, or an actual endpoint.
3. **Validate inputs early.** Check types, formats, value ranges, and environment constraints before applying.
4. **Understand when values can be known.** When reading plans, distinguish known values from values the provider will return after execution.
5. **Use references to express dependencies.** Let the tool infer execution order from data relationships; avoid hard-coding platform-assigned IDs.
6. **Do not mock runtime values.** Do not insert fake IDs or IP addresses just to pass planning.
7. **Protect state and outputs.** Control access permissions, encrypt stored data, and keep sensitive info out of logs.
8. **Inspect changes before applying.** Read plans to catch unexpected changes, especially when modifying input attributes that may trigger resource replacement or deletion under provider rules.
9. **Verify after applying.** Confirm provider-returned values are valid and services operate as expected; record results in CI/CD workflows.

## 9. Common Mistakes and Fixes

| Mistake or misconception | Consequence | Fix |
|---|---|---|
| Manually assigning provider-allocated IDs | Values may be wrong, stale, or mismatch actual resources | Reference computed attributes from the source resource |
| Treating unknown values as `null` | Distorts configuration semantics or conditional logic | Keep unknown state and let the tool resolve it at apply time |
| Assuming computed values are always available at plan time | Pipelines or expressions can fail when values are not yet created | Design downstream steps to accept runtime values or split workflows as needed |
| Hard-coding environment-specific values | Configuration is hard to reuse and prone to drift across environments | Use input variables, environment files, or controlled configuration mechanisms |
| Exposing all attributes as outputs | Increases data exposure risk and creates hard-to-maintain interfaces | Output only necessary values and apply sensitivity classification |
| Editing state to alter computed attributes | State may fall out of sync with live infrastructure | Modify configuration via code and IaC workflows; manipulate state only via official guidelines |

## 10. Self-Check

For any infrastructure resource, pick a few attributes and answer:

- Which attributes must the declarer supply? Which can be omitted or use defaults?
- Which attributes are returned by the provider after reading, creating, or updating the resource?
- Which values are already known at plan time and which are only known after apply?
- If another resource needs an unknown value, what dependency relationship does that reference create?
- Which values need to be published via outputs, and which must be protected as sensitive data?
- How must state be protected and managed so observed values remain trustworthy?

Once you can answer these questions, you can read resource schemas and IaC plans more accurately, design cleaner cross-resource references, and build pipelines capable of handling values that only emerge at deployment time.
