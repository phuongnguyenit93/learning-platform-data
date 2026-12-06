# Distinguishing Terraform from Configuration Management and Deployment Orchestration Tools

## Context: Three Layers of Work in Infrastructure Management

In the practice of managing infrastructure with Terraform and HCL, it is necessary to distinguish three types of work that frequently appear together: provisioning and managing infrastructure resources, configuring operating systems or software on machines, and orchestrating application deployments and runtime operations. Tools across these three groups can integrate with each other, but they solve different problems.

Terraform is an **Infrastructure as Code (IaC)** tool. You describe the desired state of infrastructure using HCL, declare providers and resources, and use the `plan` and `apply` workflow to review and execute changes. Terraform maintains state to link resources in configuration with real-world objects managed by providers. As a result, infrastructure changes can be reviewed, repeated, and brought into version control workflows.

Within the scope of the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, Terraform is the focal point for managing the infrastructure lifecycle: from providers, resources, and modules to the dependency graph, state, backends, state locking, drift detection, change testing, and CI/CD integration. To use Terraform in the right place, you must understand how it differs from configuration management tools and deployment orchestration tools.

## Terraform: Declaring and Managing Infrastructure Resource Lifecycles

Terraform focuses on answering the question: **Which infrastructure resources need to exist, with what attributes, and in what dependency relationships?** Resources can be virtual networks, subnets, firewall rules, virtual machines, storage buckets, managed databases, Kubernetes clusters, DNS records, or access permissions on a platform.

A Terraform configuration typically includes the following components:

- **Provider** connects Terraform to a platform's API, such as a cloud provider, DNS service, or another system.
- **Resource** describes an object that a provider can create, read, update, or delete.
- **Module** groups related resources and inputs into a reusable unit, such as a network module or database module.
- **State** records mappings between resource addresses in configuration and real objects, along with attributes Terraform needs to plan changes.
- **Dependency graph** represents the ordering Terraform must follow when executing operations. Terraform infers most relationships from references between resources; `depends_on` should only be used when there is a real dependency that references cannot express.

For example, a small configuration declaring a storage bucket on AWS:

```hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

variable "aws_region" {
  type = string
}

variable "bucket_name" {
  type = string
}

provider "aws" {
  region = var.aws_region
}

resource "aws_s3_bucket" "logs" {
  bucket = var.bucket_name

  tags = {
    Purpose = "centralized-logs"
  }
}
```

The address `aws_s3_bucket.logs` is the resource name in configuration. The AWS provider translates Terraform's request into AWS API operations. When another resource references an attribute of the bucket, Terraform can infer the dependency relationship from that reference and arrange execution order accordingly.

The common workflow consists of:

1. `terraform init` initializes the working directory, downloads providers, and prepares the configured backend.
2. `terraform fmt` standardizes HCL formatting; `terraform fmt -check` can be used in CI to verify formatting.
3. `terraform validate` validates configuration structure and correctness within the context of installed providers.
4. `terraform plan` compares configuration against state and information read from the platform, then presents proposed changes.
5. `terraform apply` executes the change plan after approval following team procedures.

In automated environments, you can save a plan using `terraform plan -out=tfplan` and then apply the exact reviewed plan with `terraform apply tfplan`. This helps reduce the risk of the plan changing between review and execution. Teams still need to control pipeline execution permissions, credentials, and deployment timing.

Terraform also supports detecting **drift**: when actual resource state differs from configuration or state due to changes outside the Terraform workflow. When running a plan, Terraform refreshes information from providers within its operational scope and highlights changes to handle. The team must determine whether the out-of-band change was intentional or an incident, then update configuration or restore the resource to desired state via a reviewed plan.

State is critical operational data. It may contain sensitive values, so you must protect access permissions, encrypt at rest and in transit, and implement appropriate backup or versioning mechanisms. For teams or shared pipelines, use a remote backend supporting state locking to avoid multiple processes writing state concurrently. Locking capabilities depend on the chosen backend; do not assume every backend provides the same mechanism. Never place state or secrets in public repositories.

## Configuration Management Tools: Standardizing In-Machine State

Configuration management tools focus on answering the question: **Does a machine or environment have the right software, settings, and policies installed and configured?** Tasks often include installing packages, creating users, managing configuration files, configuring services, applying patches, and ensuring a group of machines stays consistently configured.

Common tools include Ansible, Puppet, Chef, and Salt. Depending on the tool, descriptions can lean toward imperative tasks, declarative state, or a hybrid model. Their common ground is managing configuration inside machines or on managed nodes. They are often used after virtual machines or servers have been created, though they can also support some resource provisioning operations via modules or plugins.

For example, after Terraform creates a Linux virtual machine, Ansible can:

- install Nginx and required system packages;
- create service accounts and set directory permissions;
- deploy Nginx configuration files from templates;
- enable the service and verify it is running.

This is distinct from creating the virtual machine, subnet, or security group. Terraform manages the lifecycle of those resources through the platform's API; Ansible manages software and OS state on the machine, typically over SSH or an equivalent connection mechanism.

The boundary is not absolute. Ansible can call APIs to create virtual machines or orchestrate multi-step automation; Terraform also has providers that manage some platform-level configurations. However, using Terraform to run sequences of in-machine installation commands typically makes configurations harder to predict and manage. Terraform provisioners have narrow applicability; for initializing new machines, consider pre-built images, cloud-init, or a dedicated configuration management tool.

## Deployment Orchestration Tools: Coordinating Steps and Application Runtime State

Deployment orchestration tools answer the question: **In what order should components be deployed, where should they run, how should they scale, and how is service continuity maintained during changes?** Depending on the system layer, this work can be handled by CI/CD pipelines, container orchestration platforms, or GitOps tools.

Representative examples include:

- **CI/CD pipelines** such as GitHub Actions or GitLab CI coordinate testing, packaging, approval, and deployment steps. A pipeline might run Terraform to change infrastructure and then trigger the application release workflow.
- **Kubernetes** orchestrates container workloads at runtime: scheduling Pods onto nodes, maintaining desired replica counts, restarting workloads per policy, and supporting application updates.
- **Helm** packages and configures Kubernetes manifests for versioned application deployments.
- **Argo CD** enables GitOps by watching declarative state in Git and synchronizing Kubernetes resources to that state.

Terraform can create a Kubernetes cluster, node pools, networking, access permissions, and certain Kubernetes resources via providers. However, keeping enough application Pods running, replacing failed Pods, or distributing traffic is Kubernetes' responsibility at runtime. Terraform's dependency graph only coordinates operation order during a single plan execution; it does not replace Kubernetes' continuous reconciliation loop or application release workflows.

## Comparison by Goal and Management Scope

| Criterion | Terraform | Configuration Management | Deployment Orchestration |
|---|---|---|---|
| Primary question | Which infrastructure resources must exist and with what attributes? | What needs to be installed and configured on machines? | How are components released, run, and coordinated? |
| Typically managed objects | Networks, virtual machines, permissions, storage, databases, platform clusters | Software packages, files, accounts, services, OS settings | Pipelines, workloads, Pods, releases, rollouts, application state |
| Common interaction method | Providers calling platform APIs | Agents, SSH, WinRM, or node APIs | Control-plane APIs, pipelines, continuous controllers, or GitOps |
| State of interest | Terraform state and resource status from providers | Actual configuration on each machine or node | Deployment status, workload health, and release progress |
| Example tools | Terraform | Ansible, Puppet, Chef, Salt | Kubernetes, Helm, Argo CD, GitHub Actions, GitLab CI |
| Typical outcome | Infrastructure created or updated according to a plan | Machines have consistent software configurations | Applications released and maintained per operational policy |

The table above describes common focal areas, not strict boundaries of each product. One tool may play multiple roles. For instance, Ansible can both manage configuration and orchestrate task sequences; a CI/CD pipeline can invoke both Terraform and Ansible; Terraform can manage resources across many platforms through providers. When choosing a tool, examine the object to be managed, the object's lifecycle, and where the team wants the source of truth to reside.

## Example of Collaboration in a Deployment Workflow

Suppose a team needs to deploy a web service on Kubernetes running in the cloud. Responsibilities can be divided as follows:

1. **Terraform provisions the foundation:** declares networks, subnets, access permissions, the Kubernetes cluster, and node pools. Configuration is reviewed via `plan`, applied under control, and state is stored in a suitable remote backend.
2. **Configuration management prepares machines when needed:** if the team has self-managed virtual machines outside node pools, Ansible can install packages, configure the OS, set up monitoring, and ensure base services operate. For new machines or images, cloud-init or image-building pipelines can also handle initialization.
3. **Pipeline builds and tests the application:** the pipeline runs unit tests, security checks, builds container images, and pushes images to a registry.
4. **Deployment tool updates workloads:** Helm or Argo CD updates manifests; Kubernetes schedules Pods, maintains replica counts, and executes rollouts as configured.
5. **Monitoring and change handling:** the team observes application health, checks infrastructure drift using Terraform plans, and handles each change through its owning workflow.

In this workflow, Terraform creates and updates the foundation so the application has a place to run. Configuration management standardizes machines within its scope. Pipelines and deployment orchestrators deliver application versions to the runtime environment and sustain workloads. The steps connect together, yet each step has its own objects and state to control.

## Choosing Tools by Type of Change

When receiving a change request, start by identifying the object directly being modified:

- If you need to add subnets, adjust network rules, create buckets, or change platform cluster settings, consider Terraform and the appropriate provider.
- If you need to install extra packages, swap configuration files, create accounts, or modify services on a server, consider a configuration management tool.
- If you need to release an application version, increase replica counts, update workloads, control rollouts, or coordinate tests and approvals, consider a CI/CD pipeline and an appropriate deployment orchestrator.
- If a request spans multiple layers, split it into changes with clear owners and sources of truth, then connect them using pipelines or automation interfaces.

For example, a request to "increase service load capacity" might include increasing node size or adding a node pool (infrastructure change via Terraform), tuning OS parameters on self-managed machines (configuration management), and increasing application replicas (workload orchestration via Kubernetes). Identify the right layer for each change to avoid having two tools trying to manage the same attribute or making actual state difficult to explain.

## Common Misconceptions

**Treating Terraform as a tool to install and configure everything.** Terraform can invoke commands through certain mechanisms, but its primary goal is managing resources through providers and state. In-machine configuration tasks are usually better suited for cloud-init, pre-built images, or configuration management tools.

**Treating `depends_on` as a full deployment orchestrator.** `depends_on` adds dependency edges between resources in Terraform's graph. It does not check application health, wait for rollout stability, self-heal workloads, or orchestrate multi-stage release workflows.

**Using Terraform to manage short-lived workload changes.** Objects with dynamic lifecycles like Pods are usually managed by Kubernetes. Terraform is better suited for foundational platforms and resources with infrastructure lifecycles; if using a provider to manage Kubernetes resources, clearly define which parts Terraform owns and which parts GitOps tools or application controllers own.

**Assuming running `apply` completes application deployment.** `apply` finishes the changes in a Terraform plan when operations succeed. That alone does not prove the application started properly, passed health checks, or is serving traffic. Post-deployment verification belongs in the CI/CD pipeline and appropriate observability systems.

**Ignoring state and out-of-band changes.** When multiple people operate concurrently or someone edits resources directly in a provider console, state and reality can diverge. Remote backends, state locking, proper access controls, and plan checks help reduce conflicts; drift must be investigated and handled intentionally.

## Conclusion

Terraform manages the lifecycle of infrastructure resources using HCL configuration, providers, resources, modules, and state. Configuration management tools standardize software and settings inside machines. Deployment orchestration tools coordinate releasing and maintaining applications at runtime. Understanding the objects and state of each layer helps teams design IaC and CI/CD workflows that can validate changes, enforce controls, detect drift, and operate consistently.
