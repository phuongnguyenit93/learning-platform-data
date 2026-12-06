# Exchanging Data Between States Using Outputs or Appropriate Publishing Mechanisms

When infrastructure is split into multiple Terraform root modules and states, teams need to exchange information across independent management scopes. For example, a network state manages VPCs and subnets; an application state needs the VPC ID and subnet IDs to provision workloads. A platform state may publish endpoints, role ARNs, or secret identifiers for other stacks to consume.

Terraform supports reading outputs from another state via the `terraform_remote_state` data source. This is convenient when stacks share a management system and have appropriate access controls. However, permission to read remote state typically grants access to the entire state snapshot, not just the published outputs. For broadly shared data, sensitive data, or contracts that need to exist independently of Terraform, consider dedicated publishing mechanisms such as Parameter Store, service discovery, DNS, a secret manager, or versioned artifacts.

Good design clearly establishes who owns the data, who is permitted to read it, whether the data is stable, when it gets updated, and how consumers behave when data is not yet available. Splitting state reduces management scope and blast radius, yet introduces coordination boundaries: dependencies between two states do not automatically appear in a single Terraform plan's dependency graph.

After this lesson, learners can:

- Explain how to exchange data across independent root modules/states.
- Publish outputs in a root module and read them using `terraform_remote_state`.
- Recognize the risk of granting state read permissions just to retrieve a few outputs.
- Choose appropriate publishing mechanisms such as Parameter Store, DNS, service discovery, secret managers, or versioned artifacts.
- Design stable, typed, versioned data contracts with clear access permissions.
- Coordinate deployment order and handle stale data between producers and consumers.
- Avoid dependency cycles, duplicate ownership, and unnecessary storage of secrets in state.
- Test and operate data-exchange workflows in CI/CD.

## 1. Why Exchange Data Between States?

A state typically manages an infrastructure scope with a relatively independent owner and lifecycle. For example:

- The network state manages shared VPCs, subnets, route tables, and security groups.
- The database state manages databases, subnet groups, and access policies.
- The application state manages workloads, load balancers, and autoscaling.
- The observability state manages log destinations, metrics, dashboards, and alerts.

These scopes have data relationships. Applications need subnet IDs from networking; monitoring needs endpoints or log destinations from applications; databases may need network IDs and security groups from networking.

```mermaid
flowchart TD
    N[Network state<br/>VPC, subnets, routes]
    D[Database state<br/>Database, subnet group]
    A[Application state<br/>Workload, load balancer]
    O[Observability state<br/>Logs, metrics, alerts]
    N -->|VPC ID, subnet IDs| D
    N -->|VPC ID, subnet IDs| A
    A -->|Endpoint, service name| O
    D -->|Database endpoint/secret ARN| A
```

Each state retains management ownership of its own resources. Other states receive only the data required to configure their own resources. This pattern prevents multiple states from declaring the same remote resource, while requiring clear publishing and consumption mechanisms.

### Examples of shared data

| Producer state | Published data | Consumer state | Purpose |
| --- | --- | --- | --- |
| Network | VPC ID, subnet IDs, route table IDs | Application | Attach workloads to the network. |
| Identity | Role ARN, policy references | Application | Assign permissions to workloads. |
| Database | Endpoint, port, secret ARN | Application | Configure database connectivity. |
| Application | Service endpoint, DNS name | Observability | Set up health checks and monitoring. |
| Security baseline | KMS key ARN, log destination | Database, Application | Use shared encryption and logging policies. |

Not every value should be passed directly from one state to another. Choose a mechanism based on sensitivity, lifecycle, update cadence, and required access permissions.

## 2. Producers, Consumers, and Data Contracts

When exchanging data between states, distinguish two roles:

- **Producer:** the state or system owning the data, responsible for creating, updating, and publishing it.
- **Consumer:** the state or application reading published data to configure its own resources or behavior.

The producer is the authoritative source. A consumer should never redeclare a resource owned by the producer merely to obtain one of its attributes.

For example, the network state creates a VPC and exports `network_id`. The application state reads that ID to launch instances inside the VPC. The application state must not redeclare `aws_vpc` with the same ID for Terraform to "co-manage" that VPC.

### What should a data contract describe?

A minimal contract should specify:

- Names and meanings of each value.
- Data types, formats, and naming conventions.
- Applicable environment, account/project, and region.
- Contract or schema version.
- Producer owning and updating the data.
- Consumers permitted to read it and their intended use.
- When the data becomes valid and how to handle missing data.
- Change, deprecation, and backward-compatibility processes.

Example network contract:

```hcl
output "network_contract" {
  description = "Network details published for workloads in the same environment"
  value = {
    contract_version = 1
    environment      = var.environment
    region           = var.aws_region
    vpc_id           = aws_vpc.this.id
    private_subnet_ids = {
      for key, subnet in aws_subnet.private : key => subnet.id
    }
  }
}
```

Consumers rely on public fields such as `vpc_id` and `private_subnet_ids`, not internal resource names like `aws_vpc.this`. The producer can refactor internal implementation as long as the contract stays intact.

### Do not export more data than necessary

If consumers only need the VPC ID, there is no reason to export the entire VPC object or entire state. The broader the published data, the easier it becomes for consumers to depend on internal details and the wider the exposure when granting read access.

Prefer meaningful outputs with stable types. For related values, use objects or maps with stable logical keys. Avoid using list indices as identifiers unless ordering is explicitly part of the contract.

## 3. Method 1: Publishing Root Outputs and Reading via `terraform_remote_state`

`terraform_remote_state` is a data source that allows a root module to read root outputs from a state stored in another backend or state location. The producer must declare outputs in the root module. Outputs defined only inside a child module do not appear at the root level automatically; the root module must re-export them for consumers to read.

### Producer: declaring outputs in the root module

Suppose the network root module calls a child module:

```hcl
module "network" {
  source = "../../modules/network"

  environment = var.environment
  vpc_cidr    = var.vpc_cidr
}
```

In the `environments/production/network` root module, create `outputs.tf`:

```hcl
output "network_id" {
  description = "VPC ID used by stacks in the same environment"
  value       = module.network.network_id
}

output "private_subnet_ids" {
  description = "Subnet IDs keyed by logical name"
  value       = module.network.private_subnet_ids
}

output "network_contract_version" {
  description = "Version of the network data contract"
  value       = 1
}
```

These outputs belong to the root module and are written into state after a successful producer apply. `terraform_remote_state` reads that state's root outputs.

### Consumer: configuring the remote state data source

In the application root module:

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "company-terraform-state"
    key    = "platform/production/network/terraform.tfstate"
    region = "ap-southeast-1"
  }
}
```

The consumer uses the outputs:

```hcl
module "application" {
  source = "../../modules/application"

  network_id = data.terraform_remote_state.network.outputs.network_id
  subnet_ids = data.terraform_remote_state.network.outputs.private_subnet_ids
}
```

`config` must match the backend used by the producer. The example above illustrates only the S3 backend; other backends have their own configuration structure. Credentials to read state must be provided by the runtime environment per security policy.

### Reading a contract object

If the producer exports a single object:

```hcl
output "network_contract" {
  value = {
    contract_version = 1
    environment      = var.environment
    vpc_id           = module.network.network_id
    subnet_ids       = module.network.private_subnet_ids
  }
}
```

The consumer can reference it:

```hcl
locals {
  network_contract = data.terraform_remote_state.network.outputs.network_contract
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = local.network_contract.subnet_ids["app_a"]
}
```

Grouping related fields into an object keeps contracts clear, yet schemas still require management. Renaming fields, changing types, or altering semantics can break consumers.

## 4. Security Limitations of `terraform_remote_state`

This is the most critical point when choosing remote state as a sharing channel: the data source only exposes root outputs in Terraform, whereas backend access permissions typically allow reading the entire state snapshot.

State can contain:

- Resource and data source attributes.
- Sensitive variable or output values.
- IDs, ARNs, endpoints, and internal details.
- Secret values stored in state by providers/resources.
- Metadata and other attributes not published as outputs.

Marking an output `sensitive = true` masks the value in certain CLI outputs. It does not encrypt state and does not remove the value from state. Therefore, never treat `terraform_remote_state` as a per-output authorization mechanism.

### When is remote state appropriate?

Consider it when:

- Producer and consumer share an organization or trust boundary.
- Consumers are permitted by policy to read the full state snapshot.
- State does not contain data exceeding what consumers are authorized to access.
- Stacks need to share a small set of relatively stable outputs.
- Deployment workflows guarantee the producer is applied before the consumer.

### When should another mechanism be chosen?

Avoid using remote state merely to share a value when:

- Consumers should read only a few public details without access to the full state.
- State holds secrets or sensitive data for unrelated resources.
- Producer and consumer belong to teams or accounts with different security boundaries.
- Data must be consumed by runtime applications or non-Terraform systems.
- Data requires an independent lifecycle, ACLs, auditing, or versioning separate from state.

In those scenarios, publish the required values via a service purpose-built for data sharing.

## 5. Method 2: Publishing Data via Parameter Store or a Configuration Store

Parameter Store suits configuration values with stable names such as VPC IDs, subnet IDs, endpoints, feature settings, or resource names. Producers create or update parameters; consumers read them via data sources, or applications read them at runtime.

AWS Systems Manager Parameter Store example:

### Producer: publishing the VPC ID

```hcl
resource "aws_ssm_parameter" "network_vpc_id" {
  name        = "/platform/production/network/vpc-id"
  description = "VPC ID published by the network stack"
  type        = "String"
  value       = module.network.network_id
}
```

The producer owns this parameter. Create/update permissions belong to the producer role; consumers only need read permissions for that parameter.

### Consumer: reading the VPC ID

```hcl
data "aws_ssm_parameter" "network_vpc_id" {
  name = "/platform/production/network/vpc-id"
}

module "application" {
  source = "../../modules/application"

  network_id = data.aws_ssm_parameter.network_vpc_id.value
}
```

The consumer does not need read access to the network stack's Terraform state. IAM can restrict `ssm:GetParameter` to the exact parameter path.

### Organizing parameter names

Names should reflect environment, system, capability, and attribute:

```text
/platform/dev/network/vpc-id
/platform/staging/network/vpc-id
/platform/production/network/vpc-id
/platform/production/application/service-endpoint
```

The naming convention is part of the contract. If changing a path, allow a transition period so consumers can update before removing the old parameter.

### Consistency notes

Parameter Store reflects only values successfully written by the producer. If a VPC was replaced but the parameter has not yet updated, consumers may read an old ID. Ensure parameters update within the same producer release flow before allowing consumers to plan/apply.

If parameters are managed by Terraform, parameter resources belong to the producer state. Consumers only use data sources to read them. Never declare the same parameter resource in both states.

## 6. Method 3: Using DNS or Service Discovery for Endpoints

When the shared data is a service endpoint, DNS or service discovery is usually better suited than passing IP addresses or internal hostnames via remote state.

Example producer managing a DNS record:

```hcl
resource "aws_route53_record" "application" {
  zone_id = var.private_zone_id
  name    = "application.internal.example.com"
  type    = "CNAME"
  ttl     = 60
  records = [aws_lb.application.dns_name]
}
```

Consumers can use the published hostname in configuration:

```hcl
variable "application_hostname" {
  type    = string
  default = "application.internal.example.com"
}
```

Or use an appropriate provider DNS data source to query values when needed during plan. Runtime applications typically need only the hostname and can resolve DNS dynamically as endpoints update, without accessing the producer's Terraform state.

### When is DNS appropriate?

- The endpoint must remain stable while backing IP addresses can change.
- Multiple applications or systems need to reach the same service.
- Endpoint resolution should happen at runtime.
- Teams want to manage routing, failover, or health-based discovery in a dedicated layer.

DNS is not a general-purpose store for arbitrary metadata. Never place secrets, tokens, or complex configurations in record names. Specify TTLs, private/public zones, record update permissions, and how to handle services not yet ready.

## 7. Method 4: Using a Secret Manager for Secret Data

Never share passwords, tokens, or private keys through ordinary outputs or `terraform_remote_state`. State and saved plans can retain sensitive data, and backend read permissions are generally broader than permissions to read one specific secret.

With AWS Secrets Manager, a producer can create secret metadata and publish the ARN:

```hcl
resource "aws_secretsmanager_secret" "database" {
  name        = "/platform/production/database/application"
  description = "Runtime secret for the application database"
}

output "database_secret_arn" {
  description = "ARN of the database secret"
  value       = aws_secretsmanager_secret.database.arn
}
```

A consumer can read metadata to retrieve the ARN:

```hcl
data "aws_secretsmanager_secret" "database" {
  name = "/platform/production/database/application"
}

output "database_secret_arn" {
  value = data.aws_secretsmanager_secret.database.arn
}
```

Applications should fetch secret values at runtime using a dedicated identity authorized to read that specific secret. If Terraform reads a secret value via a data source and passes it into a resource argument, the value may appear in state or plans depending on provider and resource schemas. Avoid pulling secrets through Terraform when applications can fetch them directly from the secret manager.

### Secret permissions

- Producers create secrets and manage rotation and policies.
- Consumers receive the ARN or secret name.
- Runtime identities only have permission to read specific secrets.
- Plan reviewers do not need permission to read secret values unless required for review.
- Audit logs track read, update, and rotation activity.

`sensitive = true` only restricts display in Terraform; it does not replace a secret manager, IAM policies, or encryption.

## 8. Method 5: Publishing Versioned Artifacts or Manifests

For data that must be promoted across pipelines or multiple tools, a JSON/YAML manifest can be published to an artifact store or access-controlled object storage. The manifest describes the contract and non-sensitive values consumers need.

Example manifest:

```json
{
  "schema_version": 1,
  "environment": "production",
  "network": {
    "vpc_id": "vpc-0123456789abcdef0",
    "private_subnet_ids": {
      "app_a": "subnet-0123456789abcdef0",
      "app_b": "subnet-0abcdef0123456789"
    }
  },
  "published_by": "network-stack",
  "release": "network-2026.11.30.3"
}
```

The manifest should be generated after a successful producer apply and verification check. Consumers download the exact approved manifest version. Never include secrets or raw state in manifests.

### Advantages

- Decouples published data from state internals.
- Supports versioning and release history.
- Consumers can read data without backend state access.
- Fits pipelines needing immutable artifacts bound to a release.
- Enables schema validation before consumers use the data.

### Controls needed

- Who has permission to write and read manifests?
- Which environment, commit, and release is the manifest tied to?
- How do you prevent consumers from using a stale manifest by mistake?
- When the schema changes, how do consumers handle new versions?
- Do artifacts have retention policies and audit logs?
- Is artifact integrity or signature verification enforced as required?

An artifact store is not automatically a configuration registry. Clearly define paths, versions, schemas, retention, and authoritative publishers.

## 9. Comparing Data-Exchange Mechanisms

| Mechanism | Suitable data | Access control | Key considerations |
| --- | --- | --- | --- |
| `terraform_remote_state` | Root outputs between Terraform stacks sharing a trust boundary | Typically requires reading the full state snapshot | No per-output permissions; can expose sensitive data in state. |
| Parameter Store/config store | IDs, endpoints, names, small configs with stable paths | Read permissions can be scoped per parameter/path | Needs synchronized updates and version/path management. |
| DNS/service discovery | Hostnames, service endpoints | DNS or discovery registry read access | Good for runtime discovery; needs TTL and health/failover semantics. |
| Secret manager | Passwords, tokens, keys, and runtime secrets | Per-secret read permissions by identity | Avoid placing secret values into state/plans where possible. |
| Versioned artifact/manifest | Multi-field contracts, release metadata | Per-artifact/version permissions | Needs schemas, versioning, integrity, and retention. |
| Internal API/registry | Metadata with complex lifecycles or queries | API identity and policy | Requires managing availability, schemas, and compatibility. |

No single mechanism fits all data. Choose based on the principle: share as little as possible, use the right system for the right data class, and restrict permissions to what is necessary.

## 10. Cross-State Dependencies Do Not Live in One Terraform Graph

Terraform builds a dependency graph within the scope of one root module execution. If the application state reads `network_id` from the network state, Terraform knows the application depends on the value it reads, yet does not automatically know the network pipeline must apply before the application pipeline.

Relationships across states must be orchestrated at the system level:

```mermaid
flowchart TD
    A[Network pipeline] --> B[Apply network state]
    B --> C[Publish network contract]
    C --> D[Application pipeline reads contract]
    D --> E[Plan application state]
    E --> F[Review and approval]
    F --> G[Apply application state]
```

If the producer has not applied yet, consumers may read old outputs, stale parameters, or missing data. Therefore, pipelines should make dependency ordering and readiness conditions explicit.

### Do not use `depends_on` to link two Terraform states

`depends_on` only describes dependencies between resources/modules within the same configuration graph. It cannot instruct another root module to apply first. Cross-state relationships must be coordinated via pipelines, orchestration tools, release processes, or a stateful publishing system.

### Deployment ordering

A typical order:

1. Apply the network producer.
2. Verify VPC/subnets are ready and publish the contract.
3. Consumer reads the updated contract and creates a plan.
4. Review the consumer plan.
5. Apply the consumer.
6. Verify the service and record the release dependency.

If consumers can operate against the previous contract version, clearly define compatibility. If a producer change breaks consumers, coordinate a phased migration rather than applying the producer first and discovering consumer breakage afterward.

## 11. Avoiding Circular Dependencies Between States

A dangerous design arises when state A requires outputs from state B while state B requires outputs from state A. In that case, no clean linear deployment order exists.

Example:

- The network state needs an application endpoint to create a route or policy.
- The application state needs a subnet ID from the network state.

If both depend on each other, pipelines can hit a deadlock: unable to apply A first because B is missing, and unable to apply B first because A is missing.

### How to resolve

- Extract the low-dependency foundation into its own state, such as network base.
- Move shared values into an intermediate contract with an independent lifecycle.
- Replace bidirectional dependencies with unidirectional ones wherever possible.
- Use DNS/service discovery for exchanging runtime endpoints instead of cross-state references.
- Split resources along true ownership boundaries rather than splitting solely by team if resources are tightly coupled.

Draw dependencies across states before splitting root modules. The goal is reducing blast radius while maintaining a clear directed deployment graph.

## 12. Stale Data and Contract Updates

Consumers typically read values published by the producer's latest apply. That value can be stale if the producer modified infrastructure without updating the contract, or if the consumer planned before a new producer release.

For example, the producer replaces an old subnet with a new one while Parameter Store still holds the old subnet ID. A consumer plan might propose provisioning workloads into a deleted or invalid subnet.

### Verifying freshness

Contracts can include metadata:

```hcl
output "network_contract" {
  value = {
    schema_version = 1
    environment    = var.environment
    vpc_id         = module.network.network_id
    published_at   = timestamp()
  }
}
```

In practice, timestamps generated inside Terraform can change on every evaluation and trigger diffs depending on usage. For release metadata, it is usually better for the pipeline to inject an immutable commit SHA, release ID, or post-apply release timestamp. Avoid using `timestamp()` in outputs as a freshness indicator if it causes every plan to show changes.

Consumers can check:

- Does the environment in the contract match?
- Is the schema version supported?
- Is the producer release approved?
- Does the resource ID still exist and belong to the right account/region?
- Is the contract within required freshness bounds?

### Publish after a successful producer apply

Never publish predicted IDs before resources are created successfully. Terraform outputs can be unknown prior to apply; parameters or manifests should be updated only after the producer state records the result. Pipelines must stop if apply fails or post-checks fail.

### Handling breaking changes

When a contract needs field renames or type changes:

1. Increment the schema version or add the new field while keeping the old field.
2. Update consumers to understand the transitional version if needed.
3. Deploy compatible consumers.
4. Promote the producer publishing the new field.
5. Verify all consumers have migrated.
6. Stop publishing the old field following a deprecation timeline.

Never immediately delete an output or parameter currently used by production consumers.

## 13. Managing Access Permissions by Producer and Consumer

Data read permissions should accurately reflect the data class and intended use.

### With `terraform_remote_state`

Consumers require backend state read permissions. Because that permission can expose the full state snapshot, use it only when consumers share a trust boundary and are permitted to view everything in the state. Never grant broad production state read access just to retrieve a VPC ID if that VPC ID can be published via a parameter or registry.

### With Parameter Store

- Producers have permission to create/update parameters under their namespace.
- Consumers have permission to read only the required parameter paths.
- Write and delete permissions are separated from read permissions.
- Audit logs and policies protect the production namespace.

### With DNS/service discovery

- Only the owning service or pipeline can update records/registrations.
- Consumers have query access for the required service names.
- Never allow arbitrary consumers to modify records of other services.

### With a secret manager

- Producers/secret owners manage secrets and rotation.
- Consumer runtime identities read only the necessary secrets.
- Plan reviewers do not need secret read access.
- Never publish secret values in outputs or manifests.

### With artifacts/manifests

- Producer pipelines have permission to publish new versions.
- Consumer pipelines read only approved releases.
- Artifacts have integrity checks, versions, and retention.
- Never allow consumers to overwrite a producer's manifest.

## 14. End-to-End Example: Network State Publishing Subnets to an Application State

Suppose the network state creates a VPC and private subnets. The application state needs the VPC ID and subnet ID to provision workloads.

### Network producer side

```hcl
resource "aws_vpc" "this" {
  cidr_block = var.vpc_cidr
}

resource "aws_subnet" "private" {
  for_each = var.private_subnets

  vpc_id            = aws_vpc.this.id
  cidr_block        = each.value.cidr_block
  availability_zone = each.value.availability_zone
}

output "network_contract" {
  value = {
    schema_version = 1
    environment    = var.environment
    vpc_id         = aws_vpc.this.id
    private_subnet_ids = {
      for key, subnet in aws_subnet.private : key => subnet.id
    }
  }
}
```

### Application consumer side using remote state

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "company-terraform-state"
    key    = "platform/production/network/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

locals {
  network = data.terraform_remote_state.network.outputs.network_contract
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = local.network.private_subnet_ids["app_a"]

  tags = {
    Environment = local.network.environment
  }
}
```

Before using the values, the consumer should check contract version and environment. Across multiple environments, the backend key must be configured per environment—never hardcode production into a staging root module by mistake.

### Pipeline ordering

1. The network pipeline runs plan, review, and apply.
2. The pipeline verifies the VPC and subnets exist.
3. The network state is updated; root outputs reflect current IDs.
4. The application pipeline reads the updated state, generates a plan, and reviews it.
5. The application applies after approval.
6. Post-checks confirm instances sit in the right subnet and the service is healthy.

If a network apply replaces a subnet or changes backend keys, the application needs a fresh plan. Never use an application saved plan created before the producer change.

## 15. Example: Replacing Remote State with Parameter Store

If consumers should not be allowed to read the entire network state, the producer can publish the required values into Parameter Store.

Producer:

```hcl
resource "aws_ssm_parameter" "network_vpc_id" {
  name  = "/platform/production/network/vpc-id"
  type  = "String"
  value = aws_vpc.this.id
}

resource "aws_ssm_parameter" "application_subnet_a" {
  name  = "/platform/production/network/subnets/app-a"
  type  = "String"
  value = aws_subnet.private["app_a"].id
}
```

Consumer:

```hcl
data "aws_ssm_parameter" "network_vpc_id" {
  name = "/platform/production/network/vpc-id"
}

data "aws_ssm_parameter" "application_subnet_a" {
  name = "/platform/production/network/subnets/app-a"
}

resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = data.aws_ssm_parameter.application_subnet_a.value
}
```

The consumer can be granted read permissions on just those two specific parameters instead of read access to the full state snapshot. If the VPC ID is needed to create a security group or check policies, the corresponding parameter can be read.

Parameters still must be published and updated after producer applies. If the producer deletes a subnet, the pipeline must clean up the old parameter and consumer dependencies in order. Never leave an old parameter around where it could be mistaken for a valid subnet.

## 16. Testing Data-Exchange Contracts

Cross-state contracts should be tested on both producer and consumer sides.

### Producer-side checks

- Do outputs or parameters match the contract's names and types?
- Do values belong to the right environment/account/region?
- Do outputs expose only required data?
- Are there any secrets or unnecessary sensitive attributes?
- Does publishing occur only after resources are ready?
- Are schema versions and release metadata valid?

### Consumer-side checks

- Does the consumer read the right backend key, parameter path, or artifact version?
- Is the contract version within the supported range?
- Do required fields exist with the expected types?
- Are resource IDs accessible using the consumer's provider identity?
- When data is missing or stale, does the pipeline fail with a clear error?
- Does the consumer accidentally redeclare resources owned by the producer?

### Integration testing

Fixtures or test environments can be used to:

1. Apply the producer stack in a test account/environment.
2. Verify outputs or publication records.
3. Run the consumer plan with read-only contract permissions.
4. Check that the consumer uses the right IDs and dependencies.
5. Change the contract under a new version to verify compatibility.
6. Tear down fixtures cleanly and verify no orphaned resources or publication records remain.

There is no need to use production state to test contracts. Prefer isolated fixtures and synthetic data.

## 17. Common Issues and Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `terraform_remote_state` cannot find output | Producer did not declare a root output or only declared it in a child module. | Re-export the output at the root module and apply the producer. |
| Consumer cannot read remote state | Wrong backend config, key, workspace, or credentials. | Verify backend location and state read permissions. |
| Consumer can read state it should not access | Remote state grants broader permissions than data needs. | Publish values via Parameter Store, registry, or API with narrower ACLs. |
| Consumer uses an old ID | Producer changed resources without publishing the updated contract. | Coordinate publish after apply and generate a fresh consumer plan. |
| Consumer plans before producer | Pipeline does not model the dependency order between states. | Add pipeline dependencies or release orchestration. |
| Renaming contract fields breaks consumers | Breaking change without a deprecation period. | Add new fields, migrate consumers, then remove old fields. |
| Two states manage the same resource | Unclear ownership. | Pick one producer/state owner and have consumers only read data. |
| Dependency cycle between stacks | Two states depend on each other's data. | Extract an intermediate contract or redesign as unidirectional dependencies. |
| Secret appears in state or plan | Secret value was read/passed into Terraform resources or outputs. | Use secret manager at runtime, share only ARNs/references, and protect state. |
| Stale parameter/manifest remains after resource deletion | Publishing lifecycle is detached from producer teardown. | Define owner, cleanup order, and consumer checks before deletion. |

## 18. Operational Workflow for Cross-State Data Exchange

1. **Identify producer:** which state or service owns the data and is responsible for updating it?
2. **Identify consumers:** which stacks or applications need the data?
3. **Classify data:** public metadata, internal configuration, or secret?
4. **Select publishing channel:** remote state, parameter store, DNS, secret manager, API, or artifact.
5. **Define contract:** names, types, schema version, environment, permissions, and lifecycle.
6. **Configure permissions:** producer can write, consumers only read the required scope.
7. **Coordinate releases:** producer applies and publishes before consumers plan.
8. **Verify freshness:** check version/release and verify resource IDs are still valid.
9. **Plan consumers:** generate fresh plans after contract updates.
10. **Review and apply:** execute under consumer approvals and state locking.
11. **Monitor:** audit publications, read errors, contract versions, and consumer adoption.
12. **Deprecate:** migrate consumers before removing old fields, paths, or versions.

## 19. Design Checklist

**Ownership and contracts**

- Has the data-owning producer been identified?
- Do consumers only read data without re-managing producer resources?
- Does the contract clearly specify names, types, meanings, version, and environment?
- Do outputs expose only what consumers genuinely need?

**Security**

- Do consumers truly need permission to read the entire remote state?
- Can remote state be replaced with parameters, a registry, or an API with narrower ACLs?
- Are secret values kept in a secret manager and fetched at runtime?
- Do backends, parameters, artifacts, and logs have appropriate access controls?

**Coordination and freshness**

- Does the producer apply and publish before consumers run?
- Does the contract carry release/version metadata?
- Do consumers validate schema version and environment?
- Are consumer saved plans regenerated after producer changes?
- Are there any circular dependencies between states?

**Lifecycle**

- Who updates and deletes outputs/parameters/records?
- How are consumers notified when contracts change?
- Are there deprecation windows and migration plans?
- Are publication records cleaned up when resources are deleted?

## Conclusion

Independent Terraform states can exchange data through root outputs and `terraform_remote_state`, or through publishing mechanisms suited to the data class such as Parameter Store, DNS/service discovery, secret managers, and versioned manifests. Remote state is convenient, yet backend read permissions are typically broader than a handful of outputs; never use it to share secrets or cross security boundaries. Define producers and consumers, publish minimal versioned contracts, restrict read access, coordinate producers ahead of consumers, and regenerate plans when data changes. This keeps state ownership clear while allowing stacks to integrate through stable interfaces.
