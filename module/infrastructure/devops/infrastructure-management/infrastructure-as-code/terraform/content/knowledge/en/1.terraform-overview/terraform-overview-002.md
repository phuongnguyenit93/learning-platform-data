# Distinguishing Declarative Infrastructure from Manual Provisioning

## 1. Why Distinguish Between These Two Approaches to Infrastructure Management?

A system typically needs many components to operate: servers, networks, load balancers, databases, access permissions, and data storage. These components can be created by interacting with a cloud provider's console, running CLI commands, or describing them in configuration code.

When infrastructure is small, one person can open the console, create each resource, and record the options chosen. This approach is easy to start with, but hard to sustain as the number of environments grows, multiple people modify infrastructure concurrently, or systems need to be rebuilt after an incident. A missed step, a different value selected than the previous time, or an undocumented change can cause environments to diverge.

**Declarative infrastructure** solves this problem by storing the desired state of infrastructure in configuration files that can be read, reviewed, version-controlled, and repeatedly executed. Terraform is an Infrastructure as Code (IaC) tool that uses this declarative approach: operators describe the resources needed, while Terraform analyzes the configuration and determines the actions required to bring managed infrastructure toward that state.

Within the scope of managing infrastructure with Terraform and HCL, it is essential to understand the difference between describing the desired outcome and manually executing provisioning steps one by one. This distinction is the foundation for using providers, resources, modules, `plan`, and `apply` in a controlled way.

## 2. Manual Infrastructure Provisioning

Manual provisioning is the approach where an operator directly instructs the system to create or modify resources. For example, to create a virtual machine, an operator might:

1. Log in to the cloud provider's web console.
2. Select the deployment region and virtual machine service.
3. Choose the operating system image, machine type, and storage configuration.
4. Select the subnet, security group, and access keys.
5. Assign a name, attach tags, and confirm machine creation.
6. Repeat the same steps for testing or staging environments.

Each action typically takes effect immediately on the system. The person performing it must remember or document the choices to repeat the process. If another team member follows the guide but selects the wrong image, machine size, or subnet, the result may differ from the original environment.

Manual provisioning has several characteristics:

- **Dependent on human execution:** outcomes are easily affected by the ordering, choices, and experience of the person performing the task.
- **Hard to reproduce accurately:** written instructions may fail to reflect changes made afterward.
- **Hard to review in advance:** when operating directly in the console, the team usually only sees changes after they have been confirmed.
- **Hard to trace completely:** provider activity logs may record some actions, but cannot replace an intentional configuration specification managed alongside source code.
- **Costly to scale:** the more resources and environments there are, the more steps must be executed and cross-checked.

That does not mean manual provisioning is always wrong. It can be appropriate for quick experiments, learning how a service works, handling urgent incidents, or creating a one-off resource. Risk increases when critical infrastructure is maintained long-term while its actual state exists only in the console and the operator's memory.

## 3. What Is Declarative Infrastructure?

With a declarative approach, operators describe **which resources the system should have and what their important attributes should be**. Configuration files focus on the target outcome rather than listing every console interaction.

For example, instead of writing instructions like "open the VM page, select image A, select machine type B, then name it C," a Terraform configuration describes a virtual machine resource with the corresponding image, machine type, and tags. Terraform reads the configuration, compares it against state and information from the provider, builds a dependency graph, and computes a change plan.

Terraform uses HCL (HashiCorp Configuration Language) to describe configurations. A configuration typically includes components such as:

- **Provider:** a plugin that enables Terraform to communicate with a platform or service, such as a cloud provider.
- **Resource:** describes an infrastructure object managed by Terraform, such as a virtual machine, network, or storage bucket.
- **Module:** groups related configurations into a reusable unit.
- **Input variables and outputs:** allow passing values into a configuration and exposing values needed elsewhere.

When the configuration changes, Terraform computes the difference between the desired configuration and the state it is tracking. The result is presented in a plan (`plan`) for operators to review before execution (`apply`).

### Example: Describing a Virtual Machine with HCL

The following configuration illustrates how to describe an AWS virtual machine. The `ami_id` value is supplied externally so the configuration can use an image valid for the deployment region.

```hcl
terraform {
  required_providers {
    aws = {
      source = "hashicorp/aws"
    }
  }
}

variable "ami_id" {
  type        = string
  description = "Valid virtual machine image ID in the deployment region"
}

provider "aws" {
  region = "ap-southeast-1"
}

resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.micro"

  tags = {
    Name = "web-demo"
  }
}
```

In this example, `aws` is the provider; `aws_instance.web` is the resource address in the configuration; `ami`, `instance_type`, and `tags` are attributes describing the desired virtual machine. Terraform uses the provider to communicate with AWS and determine how to create, read, update, or delete the corresponding object.

This is an example illustrating HCL structure, not a complete production-ready configuration for every account. In practice, you need valid credentials, a valid AMI in the chosen region, and the account's required network and access permissions.

## 4. How Does Terraform Turn Declarative Configuration into Changes?

A Terraform workflow typically follows these steps:

```mermaid
flowchart TD
    A[Write HCL configuration] --> B[terraform init]
    B --> C[terraform validate]
    C --> D[terraform plan]
    D --> E{Has the plan been reviewed?}
    E -- No --> A
    E -- Yes --> F[terraform apply]
    F --> G[Provider calls platform API]
    G --> H[Infrastructure and state are updated]
```

1. **Write configuration:** describe desired resources and attributes in HCL.
2. **Initialize (`terraform init`):** download required providers and prepare the working directory.
3. **Validate (`terraform validate`):** verify the structure and validity of the Terraform configuration.
4. **Plan (`terraform plan`):** compare configuration with state and infrastructure information read by the provider, then display proposed actions.
5. **Apply (`terraform apply`):** execute actions in the approved plan and update state.

The critical difference lies in the planning step. With manual operations, operators usually make changes directly and inspect results afterward. With Terraform, the team can preview which resources will be created, updated, or deleted, evaluate the impact, and decide whether to proceed.

Terraform also analyzes dependency relationships between resources to determine the right order of operations. For example, if a virtual machine references a subnet, Terraform can determine that the subnet must be ready before creating the virtual machine. Configuration authors should declare references that reflect real relationships rather than managing the entire order manually as a list of commands.

Declarative infrastructure does not mean no commands are run. Operators still execute `init`, `plan`, and `apply`, supply credentials, and decide when to deploy. The declarative aspect lies in how the desired state is described and how Terraform computes the necessary changes.

## 5. Comparing the Two Approaches

| Aspect | Manual Provisioning | Declarative Infrastructure with Terraform |
|---|---|---|
| How it is described | Operators perform individual actions or commands | HCL files describe desired resources and attributes |
| How changes happen | Modified directly in the console or via commands | Terraform computes a plan and executes via providers |
| Repeatability | Depends on documentation and accurately repeating steps | Can reuse the same configurations, variables, and modules |
| Pre-change review | Often requires manually checking every option | Can inspect `plan` to see proposed changes |
| Team collaboration | Prone to divergence across different operators | Configurations can be managed via version control and review workflows |
| Dependencies | Operators order steps manually | Terraform builds a dependency graph from configuration and references |
| Drift detection | Requires manual reconciliation or separate tools | Can detect drift by running the plan workflow and reading actual state |
| Initial setup cost | Usually low for a few resources | Requires designing configuration, state, access permissions, and operational workflows |

One distinction to keep in mind is that **IaC is not synonymous with declarative automation**. You can write a script calling CLI commands sequentially to automate manual operations; that reduces effort, but the script still typically describes procedural steps. By contrast, Terraform focuses on describing the desired resources and automatically calculating operations based on configuration, state, and provider capabilities.

## 6. The Role of State and Drift

To know which resources are being managed and to link resource addresses in configuration to real objects on the platform, Terraform uses **state**. State stores mappings and attributes that Terraform needs for subsequent planning runs. Consequently, state is a critical part of the IaC workflow; teams must protect access permissions, set up proper backups, and choose storage suitable for team collaboration.

Suppose Terraform manages a virtual machine with instance type `t3.micro`. Later, someone logs into the AWS console and directly changes the instance type to `t3.small`. The actual infrastructure no longer matches the Terraform configuration. This discrepancy between the described or tracked state and the actual state is called **drift**.

When re-running `terraform plan`, Terraform reads information from the provider, detects that the attribute changed, and presents a plan to return the resource to its desired configuration. Operators must review the plan to determine whether the external change was intentional or a discrepancy to fix. Do not blindly accept every plan, as some changes can cause service disruption or resource replacement.

Terraform does not run continuously to monitor and fix every discrepancy on its own. Drift detection and remediation occur when the team actively runs the Terraform workflow or integrates it into automation systems. Therefore, declarative infrastructure is only effective when configuration, state, and operational practices are kept consistent.

If multiple people operate on the same state, the team should use an appropriate backend and state locking where supported by the backend to avoid concurrent writes causing inconsistency. Do not treat state as a temporary file that can be freely deleted or manually edited.

## 7. When Should Each Approach Be Used?

Manual provisioning can make sense when quickly testing a feature, exploring a service's UI, or handling an incident that requires immediate action. However, if that resource becomes part of a shared environment or needs long-term maintenance, the team should document it and bring its configuration under a proper management workflow.

Terraform is well suited when infrastructure needs to be recreated across multiple environments, multiple people collaborate, changes require review before deployment, or configuration history needs to be tracked. Configurations and modules can be managed with Git, reviewed like source code, and integrated into CI/CD to inspect plans before applying.

When migrating existing infrastructure to Terraform, do not simply write configurations and run `apply` without understanding what resources exist and what Terraform will do. Inventory the resources, write configurations matching management goals, bring existing objects into state via the appropriate import workflow, and carefully read the resulting plan. Importing links existing resources to state; it does not replace writing and verifying the desired configuration.

If an emergency direct change in the console is unavoidable during operations, the team should record the reason, update the corresponding Terraform configuration if the change is kept, and run a plan to confirm both sides are in sync. If the change is only temporary, the team needs a clear decision on restoring the declared state.

## 8. Common Misconceptions

- **"Declarative means Terraform automatically maintains infrastructure at all times."** Incorrect. Terraform reconciles and applies changes when invoked; it is not itself a continuous background reconciliation controller.
- **"Having Terraform files means all resources in the account are managed."** Incorrect. Terraform only manages resources brought into the scope of its state and corresponding configuration.
- **"Running apply only creates new resources."** Incorrect. Depending on differences among configuration, state, and real infrastructure, a plan may create, update, or delete resources. Some changes may require replacing resources.
- **"Using the same configuration will always produce identical environments."** Not necessarily. Outcomes also depend on input variables, provider versions, permissions, regions, service availability, and other external conditions.
- **"You can delete state and let Terraform rediscover all infrastructure."** Do not do this. Losing state can leave Terraform without reliable mappings to existing objects; recovery or import must be handled through a controlled process.

## 9. Key Takeaways

Manual provisioning requires operators to perform step-by-step actions to create or change resources. Declarative infrastructure stores desired state in configuration, allowing tools like Terraform to compare configuration against state and real infrastructure, generate a plan, and execute changes through providers.

The primary value of the declarative approach is configuration reusability, pre-deployment change review, history tracking, and team collaboration. To achieve this, teams still need to manage state carefully, detect drift, and inspect plans before applying.

When evaluating a provisioning workflow, ask yourself: where is the desired state stored, who can review changes, how is an environment rebuilt, and how are deviations between real resources and configuration detected? If these questions have clear answers in your Terraform workflow, infrastructure will be much easier to govern and maintain.
