# Resources, Configuration, Environments, and the Change Lifecycle

Infrastructure as Code (IaC) is a way of describing and managing infrastructure using files that can be read, reviewed, tested, and version-controlled. Instead of creating servers, networks, or access permissions through fragmented manual actions, development teams describe the desired infrastructure state in code. The IaC tool compares that description against known state and actual infrastructure, then proposes or executes the necessary changes.

To understand an IaC system, it helps to distinguish four closely connected concepts: **resources** are the infrastructure components under management; **configuration** describes their attributes and relationships; an **environment** defines where configuration is applied along with corresponding input values; and the **change lifecycle** governs how a change moves from source code to running infrastructure and is monitored afterward.

## 1. Resources: The Building Blocks of Infrastructure

A resource is an infrastructure object that a provider or platform can create, read, update, or delete through an API. Depending on the system, resources can include:

| Category | Examples | Role |
|---|---|---|
| Compute | Virtual machines, instance groups, Kubernetes clusters, serverless functions | Run applications and workloads |
| Networking | Private networks, subnets, route tables, load balancers, DNS | Connect and control traffic flow |
| Storage | Disks, object buckets, file systems, backups | Store and recover data |
| Identity and security | Service users, roles, policies, security groups, encryption keys | Define permissions and security boundaries |
| Platform services | Managed databases, queues, registries, secret stores | Provide shared capabilities for applications |

A resource typically has an identifier, configuration attributes, and lifecycle state. For example, a virtual machine may have a size, OS image, subnet, security group, tags, and operational status. Each attribute can affect system cost, performance, reachability, or security posture.

Resources also relate to one another. A virtual machine may need a subnet; a subnet belongs to a network; a load balancer forwards requests to an instance group; a role grants a service access to a bucket. The IaC model needs to represent these relationships so the tool understands the ordering and impact of changes.

## 2. Configuration: Describing Desired State

An IaC configuration is a collection of declarations covering resources, attributes, parameters, and dependencies. In a declarative approach, the author describes the desired outcome—for example, "a subnet belonging to this network"—and the tool determines the operations needed to reach that outcome.

This differs from an imperative script that sequentially lists commands to create, modify, or delete objects. Declarative configuration keeps the reader focused on the target state and enables the tool to compute a change plan. Even so, order still matters when resources depend on one another. Many tools infer dependencies automatically from references between resources; declare explicit dependencies only when a relationship cannot be expressed through normal references.

A simplified Terraform configuration can describe a network, subnet, and virtual machine as follows:

```hcl
variable "environment" {
  type = string
}

variable "vpc_cidr" {
  type = string
}

variable "subnet_cidr" {
  type = string
}

variable "ami_id" {
  type = string
}

variable "instance_type" {
  type    = string
  default = "t3.micro"
}

resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr

  tags = {
    Name        = "${var.environment}-vpc"
    Environment = var.environment
  }
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = var.subnet_cidr

  tags = {
    Name        = "${var.environment}-app-subnet"
    Environment = var.environment
  }
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = aws_subnet.app.id

  tags = {
    Name        = "${var.environment}-app"
    Environment = var.environment
  }
}
```

The example above uses Terraform syntax and AWS resources for illustration. Provider setup, credentials, and detailed network rules are omitted. The reference `aws_vpc.main.id` establishes a dependency between the subnet and the network; `aws_subnet.app.id` establishes a dependency between the virtual machine and the subnet. The tool can use this dependency graph to determine resource creation order.

An IaC configuration is typically organized from the following components:

- **Provider:** connects the tool to the platform or API to manage, such as a cloud provider.
- **Resource:** declares an infrastructure object whose lifecycle the configuration owns.
- **Input variable:** accepts values that vary by environment, such as deployment region, machine size, or network address range.
- **Local value:** names an expression computed from other values, helping avoid repeated logic.
- **Data source:** reads information about an existing object so the configuration can reference it.
- **Output:** exposes selected values after applying, such as a service address or network identifier.
- **Module:** packages a group of resources and an input/output interface for reuse across multiple places.

Shared configuration should be separated from values that vary by environment. This organization allows the same module to be applied consistently across multiple environments while making intentional differences explicit.

## 3. Environments: One Configuration, Different Deployment Contexts

An environment is a deployment context with its own purpose, data, access permissions, and criticality. A typical workflow has the following environments:

| Environment | Purpose | Typical Characteristics |
|---|---|---|
| Development (dev) | Feature development and rapid experimentation | Test data, low cost, frequent changes |
| Test or staging | Integration testing and pre-production simulation | Configuration close to production, pre-release verification steps |
| Production (prod) | Serving real users | Strict permissions, approved changes, high availability and backup requirements |

Environments can share module structures while receiving different input values. For example, `dev` uses smaller instances and a test network; `production` uses higher-capacity configurations, segmented networks, and stricter backup policies. These differences should be expressed clearly in input variables or environment-specific configs rather than editing source code directly for each deployment.

Environment isolation should match risk. Critical environments are often separated by dedicated accounts, subscriptions, or projects, with separate deployment identities, permissions, networks, and state stores. Separating state prevents a run in `dev` from accidentally affecting `production` resources. Terraform workspaces can be useful when multiple deployments share the same configuration and permission model, but workspaces should not be treated as a security boundary replacing account and access isolation.

A good release workflow promotes the same module version across environments, changing only the managed set of input values. This makes test results in staging more meaningful for production deployments. If each environment has a separately edited copy of the source code, differences accumulate and it becomes hard to tell which environment reflects the canonical design.

## 4. State: Information for Tracking Managed Resources

In tools like Terraform, state stores the mapping between resource addresses in the configuration and actual objects on the platform, along with metadata needed to plan the next run. State helps the tool know which resources fall under the configuration's management, track platform-assigned identifiers, and compute changes.

State plays an important role, yet must be understood accurately:

- Configuration expresses the state the team wants to achieve.
- The platform provides the actual state of resources at the time they are queried.
- State records the associations and management data the tool needs to compare and update.

State is not a perfect, instantaneous mirror of the entire infrastructure. People or other systems can modify resources after the last run. Therefore, the tool must re-read information from the provider during planning to detect discrepancies.

In team workflows, state should be stored in a shared backend with access control, encryption, backups, and locking support for concurrent operations. Never put state in public source repositories. State can contain sensitive attributes returned by providers even if those values do not appear directly in configuration files. The `sensitive` attribute in Terraform primarily controls how values are displayed; it does not automatically remove values from state. Consequently, protect the backend and restrict read access to state like a critical data store.

## 5. Lifecycle of an IaC Change

An infrastructure change should go through a reviewable and traceable process. Exact steps vary by tool and organization, but typically include:

1. **Define the need.** Clarify the reason for the change, affected resources, target environment, expected impact, and how outcomes will be verified.
2. **Edit source code.** Update configurations, modules, or input values in a working branch. Each change should have a clear, explainable scope.
3. **Static checks.** Format code, check syntax, and validate configurations. With Terraform, `terraform fmt -check` and `terraform validate` are common checks after initializing the working directory.
4. **Generate a plan.** Run `terraform plan` or an equivalent command to see which resources will be created, updated, replaced, or deleted. Pay special attention to resource replacements, data deletions, permission expansions, and network changes.
5. **Review and approve.** Responsible reviewers inspect the plan, confirming the target environment, scope, impact, cost, and recovery plan. Production generally requires stricter approval rules than `dev`.
6. **Apply.** Execute the approved plan using a deployment identity with the minimum necessary permissions. With Terraform, you can save a plan using `terraform plan -out=change.plan` and apply that exact file with `terraform apply change.plan` to reduce the risk of applying something different from what was reviewed.
7. **Verify.** Check resources, connectivity, permissions, logs, metrics, and application behavior. A completed `apply` command alone is not enough to conclude the service is operating properly.
8. **Monitor and update.** Watch for configuration drift, incidents, and new requirements; feed subsequent changes back into source code and the review workflow.

```mermaid
flowchart TD
    A[Change requirement] --> B[Edit IaC code]
    B --> C[Format and validate]
    C --> D[Generate plan]
    D --> E[Review and approve]
    E --> F[Apply to environment]
    F --> G[Verify and monitor]
    G --> H[Detect drift or new requirements]
    H --> B
```

The change plan is a critical control point. It lets reviewers see the impact before the tool alters infrastructure. A plan with many deletions or replacements needs careful inspection, especially for databases, disks, networks, and identities. Mechanisms such as deletion protection, environment approvals, least-privilege permissions, and audit logging help reduce the chance of an unintended change causing disruption.

## 6. Configuration Drift and Out-of-Band Changes

Configuration drift occurs when actual infrastructure differs from the state described in IaC code. For example, an engineer alters a firewall rule directly in the management console during an incident while the source code retains the old rule. The next plan run may detect that difference.

When drift is detected, the team needs to determine whether the manual change is a valid requirement:

- If the manual change is intentional and should be kept, update the IaC code to describe the new state, then review and apply through the workflow.
- If the manual change is unauthorized or no longer needed, use a plan to return the resource to the declared state after confirming the impact.
- If a resource already exists but is not yet managed by configuration, evaluate how to import the resource into state and add an appropriate description before applying further changes.

Do not edit state by hand as a routine way to handle drift. Use tool-supported operations and record the rationale for changes to preserve traceability. In emergencies, direct intervention may be necessary to restore service; afterward, the team must document it, update the code, and return the environment to the managed workflow.

## 7. Code Organization, Secrets, and Safe Automation

IaC code should be managed in version control with change history, authors, and review records. Directory and module structures should help readers recognize shared components, deployment environments, and input configuration points. Modules should have small interfaces, clear variable names, sensible defaults, and descriptions for key parameters.

Credentials, passwords, tokens, and private keys should not be written directly into source code or committed variable files. Fetch secrets from a secret manager or the deployment platform's secret injection mechanism. Use short-lived identities and least privilege whenever possible; avoid sharing a single admin account across all pipelines. Also remember that secrets can appear in state, logs, or tool outputs, so access permissions and retention of those artifacts must be controlled.

In CI/CD, a common flow is: when a pull request is opened, the pipeline checks formatting, validates, and generates a plan; reviewers examine the plan alongside the code changes; once approved and branch conditions are met, the pipeline applies to a protected environment. The pipeline should record the code version, executing identity, plan, and result. Production apply permissions should be restricted and tied to appropriate approval gates.

## 8. End-to-End Example

Suppose a team needs to deploy a web service across `dev`, `staging`, and `production`. The team creates a module containing a network, subnet, application instances, access permissions, and an output for the service address. Values such as network ranges, instance sizes, replica counts, and backup settings are passed from each environment's inputs.

When needing to scale up instance sizes in `staging`, an engineer updates the input value in a working branch. The pipeline validates the configuration and generates a plan. Reviewers verify the plan updates only the intended instance group without replacing the network or deleting disks. Once approved, the pipeline applies the change and the team checks the application, metrics, and logs. If results are satisfactory, the same module version and corresponding input update move through the `production` release workflow.

A few days later, a network rule is edited directly in the management console. The next planning run detects drift. The team determines whether the change is needed, updates the code if it should be kept, and routes the change through review and apply. As a result, source code continues to reflect managed infrastructure, and the team can explain who changed what, why, and in which environment.

## 9. Principles to Remember

- Describe resources and dependencies explicitly so the tool can generate consistent plans.
- Use shared configurations and modules, passing environment differences through managed inputs.
- Treat state as critical operational data: use a secure backend, backups, locking where needed, and restricted access.
- Always inspect the plan before applying, especially when deletions, replacements, permission changes, or network changes are involved.
- Verify services after applying and monitor for drift to catch out-of-band changes.
- Manage secrets outside source code, protect state, and grant least privilege to both users and pipelines.
- Route changes through version control, review, and CI/CD so infrastructure history can be audited and reproduced.

IaC establishes a systematic way to describe, deploy, and maintain infrastructure. When resources, configuration, environments, state, and change workflows are organized consistently, teams can reproduce environments more reliably, understand change impacts ahead of time, and reduce divergence between source code and running infrastructure.
