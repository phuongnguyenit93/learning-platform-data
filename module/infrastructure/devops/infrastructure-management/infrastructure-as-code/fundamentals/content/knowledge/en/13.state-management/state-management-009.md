# Cross-Component State Reading and Tight Coupling Risks

When infrastructure is split across multiple independent root modules or states, components still need to exchange information to connect with one another. For example, a network module creates a VPC and subnets; an application module needs subnet IDs to deploy servers. A common pattern is publishing outputs from a foundational component's state and reading those outputs inside a dependent component's configuration.

Cross-component state reading enables reusing existing resources and dividing ownership. However, if one component depends directly on the state structure of another, both sides can become tightly coupled to backends, output names, access permissions, and deployment order. It is essential to distinguish between data that belongs in a published interface and data that is merely an internal detail of state.

## 1. Why do states need to exchange data?

A system may be divided into multiple root modules to separate lifecycles, ownership, backends, or operating teams. Splitting state establishes management boundaries, yet resources remain connected in the architecture.

For example:

- A network state manages VPCs, subnets, and routes.
- A security state manages shared policies or identities.
- An application state manages servers, load balancers, and deployment settings.
- A DNS state manages public zones or records.

The application needs to know subnet IDs managed by the network state; DNS records need to know the hostname or address output from a load balancer; workloads need the ARN of a role managed in another component.

Data exchange lets each state manage the resources under its responsibility while dependent components receive the values they need. Shared data typically consists of identifiers, endpoints, resource names, network ranges, or non-sensitive configuration parameters.

## 2. Distinguishing module outputs from cross-state outputs

In Terraform, a child module can publish outputs for a parent module or another module within the same root module to consume. Example:

~~~hcl
module "network" {
  source     = "./modules/network"
  cidr_block = var.network_cidr
}

module "application" {
  source    = "./modules/application"
  subnet_id = module.network.private_subnet_ids[0]
}
~~~

The reference `module.network.private_subnet_ids[0]` creates a dependency within the same configuration. Terraform can build the graph and determine operation order. Both child modules belong to one root module and are tracked in the same state.

When two components live in independent root modules, a root module's outputs can be read across a shared interface. One mechanism Terraform supports is the `terraform_remote_state` data source. Example:

~~~hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "company-iac-state"
    key    = "production/network/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

module "application" {
  source    = "./modules/application"
  subnet_id = data.terraform_remote_state.network.outputs.private_subnet_ids[0]
}
~~~

The network root module must publish the output:

~~~hcl
output "private_subnet_ids" {
  description = "IDs of private subnets for workload deployment"
  value       = aws_subnet.private[*].id
}
~~~

In this example, the application configuration reads the network state's output from the S3 backend. The network state and application state remain independent; referencing an output does not transfer ownership of the subnets to the application state.

`terraform_remote_state` provides access to the root outputs of another state. Even though the configuration references only `outputs`, the executing identity typically needs permission to read the state object in the backend. Therefore, do not treat this data source as a mechanism that grants read access solely to a few outputs. Anyone who can read the state may be able to access other sensitive data in that state depending on the backend and protections.

## 3. Outputs as a contract between components

When a state publishes an output for another state, that output becomes part of an integration interface. Producer and consumer must agree on:

- Output name and its meaning.
- Data type and structure, such as `string`, `list(string)`, or `object`.
- Under what conditions values may be empty or not yet ready.
- Units, formatting, and environment scope of the value.
- When the output is updated and when consumers should re-read it.
- Compatibility policy when renaming or changing output types.

For example, the output `private_subnet_ids` should always mean the list of private subnet IDs intended for workloads. If a later version changes the output to a single string, or reorders elements without notice, consumer configurations may fail or deploy into unintended subnets.

A stable output interface should expose only the exact values needed by other parties, avoiding dumping all internal resource attributes. Descriptions and an interface version can be included:

~~~hcl
output "network_interface" {
  description = "Stable non-secret interface for workload consumers"
  value = {
    interface_version = 1
    vpc_id             = aws_vpc.main.id
    private_subnet_ids = aws_subnet.private[*].id
  }
}
~~~

An interface version does not replace module or state versioning, but it helps consumers detect contract changes. When breaking changes are necessary, the old output can be maintained during a transition period while the new output is published and consumers migrate on schedule.

## 4. Tight coupling risks toward other states

Reading outputs from another state creates a link between two configurations. This link can turn into tight coupling if the consumer must know too many internal details of the producer.

Common forms of coupling:

| Coupling type | Symptom | Consequence |
|---|---|---|
| Backend coupling | Consumer must know the other state's bucket, key, region, or workspace | Changing backends or moving state can break consumer reads |
| Output-name coupling | Consumer references specific outputs directly | Renaming or removing an output can break consumer configuration |
| Data-structure coupling | Consumer assumes an output always has a fixed type or order | Changing type, structure, or ordering can cause errors or pick wrong resources |
| Access-permission coupling | Consumer needs read access to producer's state | Hard to scope access to one output and increases potential data exposure |
| Timing coupling | Consumer runs before producer creates or updates outputs | Plan may fail, use stale values, or require re-running |
| Lifecycle coupling | Producer cannot change until consumers update | Deployments and refactors require coordinating multiple teams |
| Transitive coupling | State A reads B, B reads C, and C reads many other states | Incidents or changes cascade across multiple systems |

For instance, if an application state directly reads 15 outputs from a network state, the application configuration depends on many networking internals. Simply reorganizing subnets may force the network team to coordinate edits across multiple consumers.

A small, stable interface reduces the number of links. Consumers should receive only the information required for their own responsibilities, without needing to know the producer's entire resource graph or internal state structure.

## 5. Access permissions and security risks when reading remote state

State can store sensitive attributes returned by providers, even when some values are marked `sensitive` in configuration. Marking `sensitive` primarily controls how values appear in certain Terraform outputs; it does not automatically exclude values from state.

Consequently, when using `terraform_remote_state`, keep in mind that state read permission can be broader than permission to read the outputs referenced in source code. A consumer needing only a subnet ID might have to be granted read access to a state object containing much more information.

Protection principles:

- Publish only non-sensitive outputs that consumers genuinely need.
- Never use remote state to distribute passwords, private keys, tokens, or secrets.
- Restrict backend read permissions by identity and environment.
- Enable encryption, access control, and audit logging on the backend.
- Protect backups and state versions as sensitive data.
- Avoid printing all outputs or state into pipeline logs.

If a consumer only needs a public value or identifier, consider publishing that value through a system capable of granting narrower access permissions.

## 6. Ways to share data outside remote state

Not every link between root modules requires reading state directly. Choose an exchange channel based on data type, access permissions, and lifecycle requirements.

### Querying resources via data sources

If a consumer knows a stable identifier, it can use a provider data source to query the real resource. Example:

~~~hcl
data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}

output "shared_vpc_cidr" {
  value = data.aws_vpc.shared.cidr_block
}
~~~

This approach lets the consumer read attributes from the platform API without needing read permission on the producer's state. However, the consumer still depends on resource type, ID, and API query permissions. A data source does not automatically guarantee the discovered resource belongs to the right environment; identifiers and selection filters must be validated.

### Publishing values via parameter store or shared configuration

A root module can publish non-sensitive integration values to a parameter store, registry, or configuration system with separate authorization. For example, AWS Systems Manager Parameter Store can store a VPC ID or subnet IDs under an environment path.

~~~hcl
resource "aws_ssm_parameter" "private_subnet_ids" {
  name  = "/platform/production/network/private-subnet-ids"
  type  = "String"
  value = jsonencode(aws_subnet.private[*].id)
}
~~~

Consumers can read the parameter using a provider data source:

~~~hcl
data "aws_ssm_parameter" "private_subnet_ids" {
  name = "/platform/production/network/private-subnet-ids"
}

locals {
  private_subnet_ids = jsondecode(data.aws_ssm_parameter.private_subnet_ids.value)
}
~~~

This publishing channel allows granting read permissions per parameter or path instead of granting read access to an entire state. Define who is responsible for updating values, how stale values are handled, and the process for format changes.

### Passing inputs through pipelines

A pipeline can take outputs from a foundational deployment step and pass required values into an application deployment step as verified inputs or artifacts. This makes ordering explicit in release workflows, though artifacts must have defined provenance, commit, environment, and expiration.

Never pass secrets through ordinary artifacts or overly broad pipeline variables. Sensitive values must flow through a secret manager and least-privilege identities.

## 7. Comparing integration methods

| Method | Advantages | Constraints to manage |
|---|---|---|
| Module outputs in the same root module | Dependency graph tracked directly by Terraform; minimal handoff | Same root module and same state; changes affect the same apply scope |
| `terraform_remote_state` | Access root outputs from another state; straightforward in Terraform | Requires reading backend state; coupled to backend, key, and output contract |
| Provider data sources | Reads resource state via API; no producer state read access needed | Depends on provider, IDs, API permissions, and queryability |
| Parameter store/config registry | Permissions can be scoped per value or namespace; interface decoupled from state | Requires managing publishing, updates, schemas, and stale data |
| Pipeline inputs/artifacts | Expresses step ordering and binds data to a run | Requires ensuring integrity, provenance, expiration, and artifact security |

No single method fits every kind of data. Choose based on least privilege, interface stability, number of consumers, and how components are deployed.

## 8. Managing deployment order across states

Terraform builds a dependency graph only within the configuration scope managed by a single run. When an application state reads outputs from a network state, the tool can read that data during plan, but it does not automatically orchestrate the full deployment lifecycle of two independent root modules.

Therefore, workflows must establish ordering:

1. Deploy or update the foundational state.
2. Verify outputs are updated and hold valid values.
3. Pass or publish the interface to consumers.
4. Run plan on the application state with the new data.
5. Review and apply the consumer per procedure.
6. If the producer makes a breaking output change, pause consumers and execute a migration plan first.

Steps can be coordinated using multi-stage pipelines or workflow orchestration. Avoid letting a consumer pipeline run automatically before the producer finishes or while outputs are not yet ready.

## 9. Handling changes and breakage in output contracts

When a producer changes an output, evaluate all consumers using it. Different changes carry different impact levels:

| Change | Potential impact | How to handle |
|---|---|---|
| Adding a new output | Usually low impact if old outputs remain unchanged | Publish and let consumers upgrade when needed |
| Renaming an output | Can break existing consumers | Maintain old output during transition or update in sync |
| Changing data type | Can invalidate consumer expressions | Publish a newly versioned interface and migrate with control |
| Changing output semantics | Can cause consumers to target wrong resources | Rename or version to reflect the new semantics |
| Removing an output | Referencing consumers will fail | Identify consumers, update them, and remove only once unused |
| Output temporarily unavailable | Consumers may fail plan/apply | Define readiness checks and retry policies |

A change can be valid in the producer yet still break consumers. Outputs should therefore be treated like APIs: documented, governed by compatibility conventions, assigned an owner, and backed by change notifications.

## 10. Avoiding transitive and circular dependencies

A state dependency graph can become difficult to operate if components read from each other in multiple directions:

~~~mermaid
flowchart TD
    A["Network state"] --> B["Application state"]
    A --> C["Security state"]
    C --> B
    B --> D["DNS state"]
    D -. "unnecessary reverse reference" .-> A
~~~

If the DNS state needs outputs from the application, that may make sense. But if the network state needs outputs from DNS just to provision foundational networking, the system can form circular dependencies or force confusing deployment sequences.

To reduce coupling:

- Design dependency direction unidirectionally from foundation to workloads.
- Place shared information in a foundational component with a stable interface.
- Never let a foundational state depend on outputs of an application it provides infrastructure for.
- Minimize the number of published outputs and required consumer reads.
- Avoid having consumers depend directly on multiple intermediate state layers.
- When many consumers exist, consider a registry or parameter store as a shared publishing point.

If two components genuinely need bidirectional data exchange, re-examine ownership boundaries or split the workflow into phases. Do not solve it by adding circular references or explicit dependencies to force ordering.

## 11. Example integration between network and application

Suppose a platform team manages production networking in a dedicated state, while an application team manages servers in another state.

**Network root module** creates the VPC and subnets, then publishes a secret-free interface:

~~~hcl
output "workload_network" {
  description = "Network identifiers for production workloads"
  value = {
    interface_version = 1
    vpc_id             = aws_vpc.main.id
    private_subnet_ids = aws_subnet.private[*].id
  }
}
~~~

**Application root module** receives subnet IDs from a source chosen by the organization. If using `terraform_remote_state`, the consumer can read the output as follows:

~~~hcl
data "terraform_remote_state" "network" {
  backend = "s3"
  config = {
    bucket = "company-iac-state"
    key    = "production/network/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

module "application" {
  source    = "./modules/application"
  subnet_id = data.terraform_remote_state.network.outputs.workload_network.private_subnet_ids[0]
}
~~~

Before running the application deployment, the pipeline should verify that the network state is deployed, the output carries an `interface_version` supported by the consumer, and the subnet ID belongs to the right environment. The consumer uses only the values needed to provision servers; it does not re-manage the VPC or subnets.

If security policy prohibits the application pipeline from reading the entire network state, the team can publish subnet IDs through a parameter store or controlled artifact. That decision should be documented along with read permissions, owner, and update workflow.

## 12. Checklist for reviewing a state integration

Before allowing a consumer to read state or data from another component, check:

- Which exact values does the consumer need, and can they be fetched via API or parameter store?
- Are the outputs non-sensitive, with stable names and types?
- What permissions does the consumer identity need on the backend or datastore?
- Do those permissions allow reading additional sensitive data?
- In what order are the producer and consumer deployed?
- What happens if the producer has not run yet, or an output is stale or removed?
- Are interface changes versioned and communicated?
- Can all consumers using an output be discovered before making a change?
- Is there a risk of creating transitive chains or circular dependencies?
- Are logs sufficient to trace producer version, consumer, and data used?

A healthy integration has owners on both the providing and consuming sides. When an interface changes, both sides must have a way to coordinate testing and rollout.

## 13. Design principles

- Treat cross-state outputs as integration contracts with owners and compatibility rules.
- Publish only non-sensitive values that consumers genuinely need.
- Understand that `terraform_remote_state` may require read access to the entire state in the backend, not just referenced outputs.
- Prefer small, stable interfaces with minimal coupling to internal structure.
- Consider data sources or a parameter store when narrower read permissions are required.
- Orchestrate deployment ordering across root modules using clear pipelines or workflows.
- Avoid bidirectional dependencies, long chains, and multiple states managing the same resource.
- Validate validity, environment, and interface version before consumers use data.
- Protect state, outputs, artifacts, and logs according to data sensitivity.

Cross-component state reading is a useful integration mechanism when infrastructure is split across multiple root modules. However, state should be treated as internal management data; values that must be shared should be published through small, stable interfaces with appropriate access controls. This design allows components to collaborate without becoming overly coupled to one another's backends, state structures, or deployment lifecycles.
