# Evaluating Broad Read-Permission Risks When Using terraform_remote_state

**Chapter: Environments and Workspaces**

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, learners practice managing infrastructure with Terraform and HCL—from providers, resources, and modules to plan/apply workflows and dependency graphs. When infrastructure is split into multiple root modules or separate states, one stack sometimes needs information created by another stack. The **terraform_remote_state** data source allows reading root outputs from another configuration's state, but the backend permissions needed to read that data can be far broader than the values the consuming HCL uses.

The key security boundary to evaluate is the state itself. A consumer may reference only **vpc_id**, yet the identity reading remote state typically must hold permission to access the full state snapshot. That snapshot can contain sensitive attributes of many other resources and outputs. Therefore, never treat **terraform_remote_state** as a per-output authorization mechanism.

This lesson analyzes how the data source works, what scope of data can be exposed, how to restrict read access by state key or workspace, how to split state along trust boundaries, and alternative options for sharing data across stacks.

## 1. Why Share Data Across States?

A Terraform system can be divided into multiple root modules to separate lifecycles, ownership, backends, or operations teams. For example:

~~~text
network stack
  ├── VPC
  ├── subnets
  └── route tables

application stack
  ├── compute
  ├── load balancer
  └── application security groups

data stack
  ├── database
  ├── storage
  └── backup configuration
~~~

The application stack may need the VPC ID and subnet IDs created by the network stack. The data stack may need security group IDs or subnet IDs. These references link stacks together even though their states are independent.

One way to pass data is to export outputs from the source stack and read them with **terraform_remote_state** in the target stack. This is convenient because the consumer receives values directly from the state updated by Terraform.

However, splitting state does not automatically establish a security boundary. If every stack is granted permission to read every other stack's full state, separating states achieves only organizational and lifecycle separation; the data inside remains broadly accessible.

## 2. How Does terraform_remote_state Work?

**terraform_remote_state** is a built-in Terraform data source that uses the specified backend to read a state snapshot from another configuration. In HCL expressions, the consumer accesses the snapshot's root outputs through the **outputs** attribute.

Example network stack publishing outputs:

~~~hcl
output "vpc_id" {
  description = "VPC ID used by application workloads"
  value       = aws_vpc.main.id
}

output "private_subnet_ids" {
  description = "Private subnet IDs keyed by logical name"
  value = {
    app_a = aws_subnet.private["app_a"].id
    app_b = aws_subnet.private["app_b"].id
  }
}
~~~

Application stack reading the network state:

~~~hcl
data "terraform_remote_state" "network" {
  backend = "s3"

  config = {
    bucket = "company-terraform-state"
    key    = "network/production/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

locals {
  vpc_id     = data.terraform_remote_state.network.outputs.vpc_id
  subnet_ids = data.terraform_remote_state.network.outputs.private_subnet_ids
}
~~~

In this example:

- **backend** specifies the backend type used to read state.
- **config** provides the parameters needed to locate the state.
- **outputs** is a map containing the root outputs of the state snapshot.
- **locals** aliases the data for use throughout the consumer's configuration.

This data source does not create an AWS provider configuration to read state. It uses the backend declared inside the data source itself and the credentials that backend receives from the Terraform runtime environment. Distinguish credentials used to access state from credentials of the AWS provider used to create resources.

## 3. Consuming Only Outputs Does Not Mean Only Outputs Are Readable

This is the single most important security point when using **terraform_remote_state**.

In HCL, the consumer is exposed only to the root outputs interface via **data.terraform_remote_state.network.outputs**. However, to retrieve those outputs, Terraform must fetch the state snapshot from the backend. Backend permissions granted to the identity running Terraform are typically permissions to read the state snapshot, not a fine-grained permission limited to one specific output.

A state snapshot can contain:

- Attributes of managed resources and data sources.
- Values returned by providers.
- Root module outputs.
- Sensitive values stored in state.
- Metadata needed by Terraform to track resources and providers.

Consequently, if a consumer is granted permission to read the network stack's state, anyone able to use those same credentials or identity can access far more state data than the VPC ID referenced in HCL.

Distinguish the two scopes:

| Scope | Meaning |
|---|---|
| HCL interface | Consumer references root outputs via the outputs attribute |
| Backend permission | Identity must have permission to read the state snapshot per backend mechanism |

Do not infer backend permissions from the attributes referenced in the consuming HCL. Reading a single output in a module does not cause the backend to restrict access to that output alone.

## 4. Why Can State Contain Sensitive Data?

State does not store only values declared in outputs. It also records many resource attributes returned by providers or needed by Terraform for lifecycle management.

For example, state can contain:

- Database endpoints, usernames, or connection configuration attributes.
- Connection strings or passwords managed by a resource/data source.
- Account, project, subscription, or internal network identifiers.
- Values marked sensitive in HCL.
- Detailed infrastructure topology and relationships between resources.

Some values are not secrets in the password sense yet are still operationally or security-sensitive, such as internal hostnames, private IPs, bucket names, network layouts, account IDs, or policies.

When evaluating state contents, consider both authentication secrets and metadata that could help someone map out the system.

## 5. The sensitive Attribute Is Not an Access Boundary

Declaring **sensitive = true** causes Terraform to mask values in certain displayed outputs, such as plan or CLI output. It does not mean the value is excluded from state or encrypted separately from anyone with state read access.

Example:

~~~hcl
output "database_password" {
  description = "Password used by the application"
  value       = var.database_password
  sensitive   = true
}
~~~

The password value can still be stored inside the state snapshot. Anyone with state read access should be assumed capable of reading that data, regardless of whether the CLI masks it.

Likewise, marking an output sensitive does not turn **terraform_remote_state** into a per-output authorization mechanism. Never use sensitive as a substitute for IAM, RBAC, backend permissions, or a dedicated secret store.

Safety principles:

- Never put passwords, tokens, private keys, or secrets into outputs just to share across stacks.
- Do not export sensitive data if consumers do not genuinely need it.
- Do not assume a value redacted in CLI output cannot be read from state.
- Protect state and state backups at the sensitivity level of the data inside them.

## 6. Threat Model When Granting Broad State Read Permissions

Risk arises when a consumer identity can read a stack's state beyond what its job requires.

Examples of risky scenarios:

1. An application pipeline needs only the VPC ID, yet its role can read every object in the state bucket.
2. A team is granted read access to an entire workspace even though it only needs one output from the network workspace.
3. Credentials used to read state leak in logs, runners, or developer machines; anyone holding those credentials can download the state snapshot.
4. A state containing database passwords and private endpoints is shared across multiple consumers with different trust levels.
5. A bucket policy grants wildcard read access across the entire production environment prefix.
6. Old state snapshots or backup versions still retain secrets removed from current configuration.

Impacts can include secret exposure, infrastructure topology disclosure, access to internal endpoints, easier resource enumeration, or widening the blast radius of a credential compromise.

Risk does not come only from malicious actors. A CI/CD job running with an overly broad role, logs shared with the wrong group, or unrevoked stale credentials can also expose state data.

## 7. Evaluating Permission Scope Before Using terraform_remote_state

Before granting state read permissions, answer:

- Exactly which values does the consumer need?
- Which sensitive attributes or outputs does the source state store?
- Who can use the consumer's credentials?
- Which state keys, prefixes, buckets, or workspaces can that identity read?
- Can permissions be restricted to a single object or single workspace?
- Does the backend require extra permissions such as list, decrypt, or metadata access?
- Do older state versions contain sensitive data?
- Does the consumer truly need to read state directly, or can it receive data through a narrower interface?

Evaluate based on the runtime identity, not just HCL code. The same terraform_remote_state block can carry vastly different access scopes depending on IAM roles, service accounts, Azure identities, workspace permissions, or runner credentials.

## 8. Least Privilege Principles for Remote State

An identity reading state should only be granted the permissions needed to read the exact state the consumer requires.

Principles:

1. Use separate identities per pipeline or consumer group sharing a trust level.
2. Scope read permissions by bucket, container, object key, prefix, or workspace when supported by the backend.
3. Never grant backend write, delete, or admin permissions to a read-only consumer.
4. Avoid wildcards spanning all environments when a consumer needs only one environment.
5. Separate state read permissions from permissions to create or delete cloud resources where appropriate.
6. Use short-lived credentials or workload identities instead of long-lived access keys.
7. Enable audit logs and monitor state read events.
8. Revoke access when a pipeline or consumer no longer needs the data.

Exact permissions vary by backend. For example, S3 may require object read permissions and decrypt permissions if SSE-KMS is used; GCS and AzureRM have their own IAM/RBAC models; HCP Terraform uses workspace and state permissions. Never copy a sample policy across backends without verifying the actual APIs Terraform calls.

## 9. Example: Restricting S3 State Read Permissions by Object Key

Suppose the production network state is stored at:

~~~text
s3://company-terraform-state/network/production/terraform.tfstate
~~~

The application pipeline only needs to read this state object. An IAM policy can be crafted to grant read access only to the designated object plus any additional permissions genuinely required by the backend configuration. Conceptual example:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "s3:GetObject"
      ],
      "Resource": "arn:aws:s3:::company-terraform-state/network/production/terraform.tfstate"
    }
  ]
}
~~~

This example illustrates object scoping, not a complete production policy for every setup. Backends, workspaces, lock files, KMS encryption, and bucket features may require extra permissions. Check the S3 backend documentation and CloudTrail/IAM Access Analyzer to determine exact required permissions.

Never grant **s3:GetObject** across the entire bucket when a consumer needs a single key. Also evaluate **s3:ListBucket**, object version read permissions, and KMS decrypt permissions; grant them only when actually required by the workflow.

## 10. Splitting State Along Trust Boundaries

Key-level IAM restrictions are one layer of control. A deeper way to reduce risk is designing state boundaries aligned with the people and systems authorized to read the data.

Example:

~~~text
state storage
├── network-public-contract/
│   └── production.tfstate
├── application-private/
│   └── production.tfstate
└── data-restricted/
    └── production.tfstate
~~~

In this model:

- The network contract holds only shared data and can be read more broadly.
- The application state holds internal workload attributes.
- The data state has restricted read access because it may hold more sensitive details.

Avoid creating one massive state holding every resource and then granting read access to every consumer just because some outputs are shared. Split state by ownership, lifecycle, and trust level.

Splitting state has costs: cross-stack dependencies, ordered apply workflows, drift handling, and interface coordination. Boundaries should reflect real needs without fragmenting so finely that every change requires coordinating multiple stacks.

## 11. Publishing a Separate Data Contract for Sharing

If multiple consumers only need a few infrastructure identifiers, create a dedicated data interface instead of granting read access to internal state.

Example network stack exporting non-secret data to a configuration store:

~~~hcl
resource "aws_ssm_parameter" "network_contract" {
  name  = "/platform/production/network/vpc-id"
  type  = "String"
  value = aws_vpc.main.id
}
~~~

Consumers read the value using an appropriate data source:

~~~hcl
data "aws_ssm_parameter" "network_vpc_id" {
  name = "/platform/production/network/vpc-id"
}

locals {
  vpc_id = data.aws_ssm_parameter.network_vpc_id.value
}
~~~

This example uses AWS Systems Manager Parameter Store to publish a specific value. IAM can grant read permission on that parameter rather than on the full Terraform state. Select parameter type, encryption, and policy according to data sensitivity.

For secrets, use a platform secret manager such as AWS Secrets Manager, Azure Key Vault, or Google Secret Manager. Never use Terraform outputs or state as a secret distribution channel to consumers.

## 12. Other Alternative Options

Depending on the data class, you can use:

| Need | Appropriate mechanism | Notes |
|---|---|---|
| IDs or endpoints published to multiple stacks | Parameter Store, config registry, or service catalog | Permissions scoped per parameter/key |
| Passwords, tokens, or private keys | Secrets Manager, Key Vault, or Secret Manager | Uses secret access controls and rotation |
| Dynamic service addresses | DNS or service discovery | Fits routing data |
| Non-sensitive deployment metadata | CI/CD artifacts or configuration systems | Control retention and read permissions |
| Sharing outputs in the HCP Terraform ecosystem | Remote state sharing/workspace permissions | Verify state permission scope on the platform |
| Safely recomputed or queryable values | Provider service API data sources | Can avoid depending on another state |

When using HCP Terraform or a similar platform, verify at what level workspace/state read permissions are granted. Never assume that displaying certain outputs in a UI means the system applies per-output ACLs underneath.

## 13. Keeping Outputs Small and Stable

If **terraform_remote_state** is still required, design outputs as a public contract between stacks.

A well-designed output typically:

- Contains no secrets.
- Has stable semantics for consumers.
- Exposes only the data needed for integration.
- Has clear descriptions.
- Has consistent data types.
- Does not depend deeply on internal resource names.

Example:

~~~hcl
output "network_contract" {
  description = "Non-sensitive identifiers required by application stacks"
  value = {
    vpc_id = aws_vpc.main.id
    private_subnet_ids = {
      app_a = aws_subnet.private["app_a"].id
      app_b = aws_subnet.private["app_b"].id
    }
  }
}
~~~

Consumer referencing the contract:

~~~hcl
locals {
  network = data.terraform_remote_state.network.outputs.network_contract
}
~~~

Grouping related values into an object makes contracts clearer. However, tidy outputs do not narrow backend permissions. If the snapshot still contains other sensitive data, state readers can still access it.

## 14. Backend Credentials and Provider Credentials Are Separate Permissions

Within a Terraform configuration, at least two permission groups exist:

- **Backend identity:** accesses state storage, lock objects, or workspace states.
- **Provider identity:** calls platform APIs to read or modify cloud resources.

For example, a pipeline can use one role to read network state in S3 and another role to create application resources in AWS. Separating these two identities scopes permissions tighter and makes auditing clearer.

Do not grant full cloud admin permissions just so a pipeline can read a state object. Conversely, do not grant state write/delete permissions to a consumer that only references outputs.

Inspect actual credentials used in CI/CD. A job may receive backend permissions from the environment or runner role and provider permissions from a separate role assumption. If both use the same broad role, separating them in HCL does not create a real permission boundary.

## 15. Risks from Shared Workspaces and State Keys

Workspaces separate state in a backend, yet do not automatically guarantee an independent permission boundary per workspace.

Risks include:

- A single role allowed to read every state in a bucket or workspace organization.
- Shared key/prefix conventions between staging and production.
- Consumers selecting the wrong workspace or state key.
- One workspace holding resources of mixed sensitivity levels.
- Backend admin rights allowing access to old state versions.

Separate workspaces, buckets, containers, accounts, or projects when clearer security boundaries are required. For production and sensitive environments, dedicated backends or accounts with dedicated roles can be used.

A workspace name is not an authorization control. Inspect backend policies and the executing identity.

## 16. Controlling terraform_remote_state in CI/CD

Pipelines regularly read remote state using service identities. Establish guardrails:

1. Each pipeline uses its own identity or an identity scoped to workloads sharing a trust level.
2. Grant read access only to specific source states.
3. Verify environment and backend key before planning.
4. Never print state JSON or credentials to logs.
5. Store plan artifacts privately with limited retention.
6. Enable audit logging for the backend and identity provider.
7. Validate cross-stack dependencies so consumers cannot target a state from the wrong environment.
8. Revoke credentials and read access when a pipeline is retired.

Policy checks can detect **terraform_remote_state** blocks pointing to overly broad or wrong-environment state keys. Policies should inspect both state sources and backend identity rules; scanning HCL alone cannot prove effective permissions.

Example key naming convention:

~~~text
network/production/terraform.tfstate
network/staging/terraform.tfstate
application/production/terraform.tfstate
application/staging/terraform.tfstate
~~~

Production consumers should read only approved production keys. Avoid wildcard keys unless there is an explicit need.

## 17. Managing Output Changes and Lifecycles

Outputs are a contract between producer and consumer. When a producer renames or deletes an output, consumers may fail to read the data and plans will break.

A change workflow should include:

1. Identifying which consumers use the output.
2. Adding the new output before removing the old output when a transition is needed.
3. Updating consumers and deploying in sequence.
4. Confirming consumers have moved to the new contract.
5. Only then deleting the old output.

Avoid using remote state to create undocumented implicit dependencies. Document producers, consumers, output contracts, environments, and owning teams.

When rolling back to an older state, check which outputs changed and which consumers rely on newer values. Restoring a snapshot does not automatically restore resources or sync dependent stacks.

## 18. Responding to Suspected Unauthorized State Access

If you discover an unauthorized identity has read state:

1. Identify the backend, state key/workspace, and time of access.
2. Inspect audit logs to determine identity, access source, and actions.
3. Revoke or rotate the implicated credentials.
4. Assess what secrets were present in the state snapshot and earlier versions.
5. Rotate potentially exposed secrets; do not merely delete the output from HCL.
6. Tighten IAM/RBAC and inspect other roles/pipelines holding similar permissions.
7. Check logs, artifacts, caches, and backups that might contain state.
8. Document the incident and revise state boundaries or data-sharing mechanisms.

Removing an output from configuration does not erase secrets from prior state versions, backups, or artifacts. If a secret may have been read, treat it as a credential exposure incident and rotate it per procedure.

## 19. Common Mistakes

| Mistake | Risk | Remediation |
|---|---|---|
| Thinking consumers only read outputs so only output access is granted | Backend permissions may allow reading the full snapshot | Evaluate full state read permissions |
| Using `sensitive` as state security | Values can still reside in the snapshot | Protect the backend and avoid unnecessary secrets in state |
| Granting read access to the entire bucket for one consumer | Exposes state across multiple environments or stacks | Restrict by key/prefix/workspace |
| Mixing multiple trust levels in one state | Less-trusted consumers can read internal data | Split state along trust boundaries |
| Using remote state as a secret store | Broadens secret read access to consumers | Use a dedicated secret management service |
| Sharing one backend and role across all pipelines | Hard to scope and audit | Separate identities and permissions per workload |
| Auditing only HCL without checking IAM | Config looks narrow while credentials remain broad | Verify policies and runtime identities |
| Ignoring old state versions | Old secrets remain readable | Manage retention, version read access, and rotation |
| Treating workspace names as security boundaries | Workspaces do not restrict permissions automatically | Configure separate RBAC/backend policies |
| Leaving output contracts undocumented | Consumers develop hidden dependencies and break on upgrades | Version outputs and follow a change process |

## 20. Pre-Approval Checklist for Granting Remote State Read Access

- [ ] Identified the exact outputs the consumer requires.
- [ ] Inventoried sensitive data in the source state.
- [ ] Understood the backend permissions needed to read the snapshot.
- [ ] Identified the actual runtime identity of local runs or CI/CD jobs.
- [ ] Read permissions are restricted by state key, prefix, or workspace where supported by the backend.
- [ ] Consumer lacks state write or delete permissions unless needed.
- [ ] Secrets are not distributed via remote state.
- [ ] `sensitive` is treated as display control, not access control.
- [ ] Reviewed state versions, backups, and audit logs.
- [ ] Considered alternatives if the consumer should not read the full state.
- [ ] Producer and consumer have clear contracts, owners, and upgrade procedures.
- [ ] Permissions are reviewed and revoked when no longer needed.

## 21. Conclusion

**terraform_remote_state** enables root modules to share root outputs from another state, yet backend read permissions are not automatically scoped to only the outputs referenced in consuming HCL. Anyone permitted to read a state snapshot can access far more data, including resource attributes and sensitive values stored in state.

Before using it, evaluate state contents, runtime identity, and actual backend permissions. Apply least privilege by key or workspace, split state along trust boundaries, keep outputs minimal, and never use state as a secret store. For data requiring broader sharing, consider Parameter Store, configuration registries, service discovery, or dedicated mechanisms capable of granting access at the exact data granularity needed.

Designing state boundaries properly allows stacks to integrate with one another without forcing every consumer to be trusted at the same level as the team owning the entire source infrastructure.
