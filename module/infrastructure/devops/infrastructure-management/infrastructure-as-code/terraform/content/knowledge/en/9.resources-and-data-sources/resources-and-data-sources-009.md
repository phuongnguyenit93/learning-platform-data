# Controlling Ownership Boundaries When Resources Are Managed by Multiple Tools

## Objectives

In a real-world system, infrastructure may be operated by multiple tools: Terraform creates networks and servers, Ansible configures the operating system, Kubernetes controllers manage workloads, while a cloud platform or operations team might manage DNS and security policies. Coordinating multiple tools is normal, but each resource needs a clear ownership boundary. If two tools both believe they own a resource, they can continually overwrite each other's changes, or one deployment may delete a resource that another tool depends on.

This lesson belongs to the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM` module. The module guides hands-on infrastructure management with Terraform and HCL, from providers, resources, and modules to the `plan`/`apply` workflow and the dependency graph; it also covers protecting state, using backends and locking, detecting drift, testing changes, and integrating CI/CD for controlled infrastructure delivery. This lesson focuses on determining which tool owns a resource, when to use `resource` versus `data source`, how to adopt existing resources with import, and how to coordinate ownership transfers.

After completing this lesson, you will be able to:

- Identify which tool or Terraform state currently manages a resource.
- Explain why one object must not be managed concurrently by multiple Terraform states or multiple write controllers.
- Use `data source` to read information about resources owned by other systems.
- Use import to bring existing resources under Terraform management.
- Distinguish `terraform state rm` from actually deleting a real resource.
- Use `ignore_changes` intentionally when specific attributes are controlled by another tool.
- Design a controlled ownership handover workflow reviewable via `terraform plan`.

## What do ownership boundaries mean?

Terraform manages resources through resource blocks and state. A resource block describes the desired state; state stores the mapping between resource addresses in configuration and real objects managed by the provider. When running a plan, Terraform compares configuration, state, and information read by the provider to propose changes.

One resource can be consumed by many systems, yet it should have a single authoritative writer for its lifecycle. The owner is responsible for creating, updating, and deleting the resource. Other tools can read information or manage a distinct layer with clear boundaries.

Examples of responsibility splits:

| Object or configuration layer | Owning tool | What other tools can do |
|---|---|---|
| VPC, subnets, route tables | Terraform network state | Application modules read VPC/subnet IDs to deploy workloads |
| OS configuration inside a VM | Ansible | Terraform creates the VM and provides connection addresses |
| Deployments, Services in Kubernetes | Kubernetes controller or GitOps controller | Terraform creates the cluster and exposes endpoints/credentials securely |
| DNS zone managed by the DNS team | DNS system or dedicated Terraform state | Application Terraform reads zone IDs or required hostnames |
| Cloud resources created manually | Current owner until handover | Terraform reads via data source or adopts via import once agreed |

These boundaries must be defined at both the object and attribute levels. For example, Terraform can own the virtual machine lifecycle while Ansible manages packages and configuration files inside the machine. The two tools operate on different layers, so they do not fight over creating or deleting the same cloud object.

## Risks of multiple owners

If two Terraform states both declare the same VPC using a resource block, each state maintains a separate mapping to the same real object. Terraform has no built-in awareness that the other state also manages that object. One state may propose updating or deleting a VPC that the other state still considers its own.

When two tools write to the same object, issues like these can occur:

- Tool A sets the `tags` attribute, and then Tool B overwrites the entire tag set according to its own configuration.
- `terraform plan` continually proposes reverting a value actively modified by another controller.
- One state is lost or its resource address changes, causing Terraform to propose creating a new object while the old object still exists.
- One pipeline runs destroy and deletes a resource that another application or system relies on.
- Operators do not know which tool holds the source of truth, leading to recurring drift.

State locking prevents multiple concurrent processes from writing to the same state when the backend supports locking. It does not coordinate across different Terraform states, nor does it lock operations from Ansible, CloudFormation, the cloud console, or Kubernetes controllers. Therefore, locking does not replace ownership rules.

## Using resource vs. data source?

`resource` declares an object whose lifecycle Terraform is responsible for managing. `data` declares a read-only query to fetch information about an object managed elsewhere or provided by the provider.

| HCL block | Purpose | Impact on ownership |
|---|---|---|
| `resource` | Create, update, or delete an object per configuration | The current Terraform state assumes lifecycle management |
| `data` | Look up and read object attributes | Does not assume lifecycle management of the object |

Suppose the network team created a VPC and is responsible for managing it. The application module only needs the VPC ID to create security groups or additional subnets within granted permissions. If the module only needs to read the VPC, use a data source:

```hcl
variable "shared_vpc_id" {
  description = "ID of the VPC managed by the network team."
  type        = string
}

data "aws_vpc" "shared" {
  id = var.shared_vpc_id
}

output "shared_vpc_cidr" {
  description = "CIDR of the shared VPC."
  value       = data.aws_vpc.shared.cidr_block
}
```

The `aws_vpc.shared` data source looks up the VPC by ID and lets the configuration use attributes like `cidr_block`. It does not create the VPC and does not record that VPC as a managed resource in state. The AWS provider still needs to be configured with appropriate read permissions.

If a resource is created by another resource block in the same configuration, reference that resource directly rather than re-querying it with a data source. Direct references are clearer and build dependencies in the Terraform graph.

## Reading data from Terraform state or publishing systems

When one Terraform root module owns a VPC and another root module needs the network details, there are several ways to exchange data:

1. A module exposes outputs and the calling module passes those outputs as inputs when both reside in the same root module.
2. A root module publishes outputs for another system to read via `terraform_remote_state`.
3. The owning system publishes IDs or endpoints via Parameter Store, a service catalog, DNS, or a controlled registry; consuming modules use an appropriate data source to read them.

Example reading outputs from a remote state:

```hcl
data "terraform_remote_state" "network" {
  backend = "s3"
  config = {
    bucket = "company-terraform-state"
    key    = "network/prod/terraform.tfstate"
    region = "ap-southeast-1"
  }
}

locals {
  shared_vpc_id             = data.terraform_remote_state.network.outputs.vpc_id
  shared_private_subnet_ids = data.terraform_remote_state.network.outputs.private_subnet_ids
}
```

This example assumes the network state is stored in S3 and the network root module publishes two outputs with those names. The author needs to supply backend access permissions and pick the right key for the environment. Do not copy credentials into configuration; use roles or the execution environment's authentication mechanism.

`terraform_remote_state` provides root module outputs, yet backend read access often grants access to read the entire stored state object. Because state can contain many more sensitive attributes than the outputs being consumed, evaluate access permissions carefully. If consumers only need a few internal public IDs, a Parameter Store or registry with scoped permissions can provide a better security boundary.

## Adopting existing resources with import

Sometimes Terraform needs to become the owner of an existing resource, such as a VPC created manually before the project adopted Infrastructure as Code. Do not declare a resource and apply to create a duplicate VPC. Use import to bind the real object to a resource address in Terraform state.

In Terraform versions supporting import blocks (Terraform 1.5 and later), you can describe adoption right in configuration:

```hcl
resource "aws_vpc" "shared" {
  cidr_block           = "10.30.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name      = "shared-prod"
    ManagedBy = "Terraform"
  }
}

import {
  to = aws_vpc.shared
  id = "vpc-0123456789abcdef0"
}
```

`to` is the target resource address in the configuration; `id` is the identifier the provider uses to locate the existing resource. The ID in the example is a placeholder value. Retrieve the ID from an authoritative system and verify the right account, region, VPC, and ownership before importing.

Safe adoption workflow:

1. Identify who owns the VPC and whether the legacy tool still automatically updates it.
2. Agree on a handover window; pause pipelines or controllers that might write to the same object during the ownership transfer.
3. Write a resource block accurately describing the attributes Terraform will manage.
4. Add an import block or run `terraform import` with the verified address and ID.
5. Run `terraform plan` and carefully review differences between the configuration and actual state.
6. Only apply when the plan proposes no changes outside the handover scope.
7. Update ownership documentation and disable the legacy write path after confirming Terraform has taken over management.

Importing only brings the object into state; it does not guarantee the resource block describes everything completely or matches actual state. After import, Terraform may propose changes if the configuration does not match. In particular, check attributes that could cause replacement or deletion before applying.

The traditional CLI command can also be used:

```shell
terraform import aws_vpc.shared vpc-0123456789abcdef0
```

This command updates state so Terraform manages the object at the specified address. You still need the corresponding resource block in configuration and must review the plan after import.

## Moving resources between two Terraform states

A more sensitive scenario is moving a resource from state A to state B, such as splitting networking out of a large root module into its own state. The goal is to maintain a single owner throughout the process and avoid having both states manage the same object simultaneously.

Before moving:

- Identify the exact resource address in the source state and the real object ID.
- Back up the source state per backend procedures and verify recoverability.
- Pause apply runs on both pipelines so no concurrent changes occur.
- Prepare the target configuration and import block with accurate attributes.
- Agree on the order for removing the resource from source config/state and adopting it into target state.

`terraform state rm` can remove an address from state without deleting the real object:

```shell
terraform state rm aws_vpc.shared
```

This command only removes the management binding in the current state. The VPC continues to exist in the cloud account. If the resource block remains in the source state's configuration, the next plan run will propose creating a new VPC to satisfy that configuration. Therefore, synchronize removing the resource block from the source configuration with detaching it from state while relevant pipelines are paused.

Once the object is no longer managed by the source state, import it into the target state using the workflow in the previous section. Verify the target state contains exactly one resource address for the object, then run plan on both sides: the source state must not propose recreating or deleting the handed-over object; the target state must not propose creating duplicates or unexpected replacements.

Do not confuse `terraform state rm` with `terraform destroy`. `state rm` stops tracking; `destroy` instructs the provider to delete the real resource. For remote backends or multi-team environments, perform handovers through a peer-reviewed change workflow and save state backups before operating.

## When another tool only manages certain attributes

Sometimes Terraform owns a resource's lifecycle, yet another tool is authorized to update a specific attribute. For example, an automated inventory system adds a `LastScannedAt` tag to instances, while Terraform manages identifying tags and server configuration.

Terraform provides the `ignore_changes` lifecycle meta-argument to ignore differences in attributes delegated to another tool:

```hcl
resource "example_instance" "app" {
  image_id      = var.image_id
  instance_type = var.instance_type

  tags = {
    Service     = "orders-api"
    Environment = var.environment
  }

  lifecycle {
    ignore_changes = [tags]
  }
}
```

The example above illustrates syntax, though ignoring all `tags` is usually too broad if Terraform still needs to enforce critical tags. In practice, ignore only the specific attribute or element another tool is allowed to change, if the provider and schema permit referencing that part. Document which tool has write authority and why.

`ignore_changes` affects how Terraform handles differences during updates; it does not transfer create or delete authority to another tool. Terraform still owns the resource lifecycle and can still delete it if configuration demands. Do not use `ignore_changes = all` to paper over an unresolved ownership conflict.

Whenever possible, split resources into independent objects rather than sharing write access on a single resource. For example, one Terraform module manages the VPC and subnets; a DNS system manages records in its own zone. When objects have independent lifecycles, ownership boundaries are clearer and there is less need to ignore drift.

## Tagging and documenting owners

Tags help operators discover who is responsible for a resource. You can standardize tags like:

```hcl
locals {
  ownership_tags = {
    ManagedBy   = "Terraform"
    OwnerTeam   = "platform-network"
    Service     = "shared-network"
    Environment = var.environment
  }
}
```

Not every provider or resource type supports tags, but wherever applicable, follow a consistent convention. Tags are a traceability signal, not an ownership locking mechanism. Project documentation should still record:

- The resource address in Terraform state or stack name of the owning tool.
- The team and pipeline authorized to modify the resource.
- Which other tools are read-only versus permitted to manage specific attributes.
- Outputs, parameters, or registries consumers use to discover IDs.
- Import, handover, rollback, and incident response procedures.

For shared resources, identify change approvers clearly and notify consumers before changing outputs or IDs. This prevents changing a foundational resource from unexpectedly impacting multiple application modules.

## Reviewing plans to detect ownership conflicts

Before applying, use plan to verify whether Terraform is trying to claim ownership or overwrite changes made by another tool:

```shell
terraform init
terraform validate
terraform plan
```

When reading the plan, pay attention to:

- Which resources are slated for creation even though a similar object already exists outside state?
- Which resources have attributes repeatedly changing after another controller reconciles?
- Are there any `-/+` or destroy actions affecting shared resources?
- Are data sources reading the right IDs, accounts, regions, and environments?
- After importing, does the configuration match the existing state?
- Is any `ignore_changes` masking a broader scope than agreed upon?
- Do the backend and workspace point to the exact state owning the resource?

If two tools appear to be writing simultaneously, stop the apply and determine the authoritative owner. A clean plan alone does not prove ownership boundaries are right; tools outside Terraform may alter the resource after plan time. Inspect pipelines, controllers, and operational processes around the object.

## Common issues and troubleshooting

| Symptom | Common cause | Resolution |
|---|---|---|
| Terraform proposes creating an existing resource | Resource has not been imported into state or lives in another state | Verify owner and ID; use a data source if read-only or import if handing over to Terraform |
| Two states both show the same object | Same ID was imported or declared in multiple states | Pick one owning state, pause applies, and remove the duplicate binding per handover workflow |
| Plan repeatedly changes tags or attributes | Another tool writes different values than Terraform configuration | Identify attribute owner; unify on one writer or use narrowly scoped `ignore_changes` |
| Plan proposes creating a new resource after `terraform state rm` | Resource block still exists in the source configuration | Remove the resource block from source configuration alongside the state move before the next plan |
| Plan proposes replacement right after import | Configuration does not match actual attributes or has ForceNew attributes | Inspect diff, provider schema, and ID; adjust configuration before apply |
| Data source cannot find resource | Wrong ID, region, account, filter, or missing read permissions | Verify provider config, filters, and access permissions; do not switch to a resource and create duplicates |
| State locking does not prevent other tools from writing | Locking only applies to the state/backend supporting that lock | Coordinate pipelines and controllers; enforce ownership rules outside state locks |

## Self-assessment

1. Why should a resource have only one authoritative writer for its lifecycle?
2. When a module only needs to read a VPC managed by the network team, why is a data source more suitable than a resource block?
3. How does importing differ from creating a new resource with `terraform apply`?
4. Does `terraform state rm` delete the real resource? What happens if the resource block stays in the configuration?
5. Does state locking prevent Ansible or another Terraform state from modifying the same resource?
6. When is `ignore_changes` appropriate and why shouldn't it be used to mask all drift?

You have completed this lesson when you can identify which tool owns a resource, choose between reading via data source and adopting via import, explain the effects of `state rm`, and propose a handover process that avoids creating two simultaneous owners.

In the Terraform module, clear ownership ensures `plan` accurately reflects changes your team is responsible for. Design modules, states, outputs, and CI/CD pipelines around resource boundaries; use data sources for read-only consumers, import during formal handovers, and review every change that can impact resources shared across systems.
