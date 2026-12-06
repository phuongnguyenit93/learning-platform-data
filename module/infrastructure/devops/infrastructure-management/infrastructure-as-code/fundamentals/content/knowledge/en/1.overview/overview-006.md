# Relationship Between Source Code, the IaC Tool, and the Target System

Infrastructure as Code (IaC) allows infrastructure to be described using configuration files that can be read, version-controlled, and executed by tools. When implementing IaC, it is important to distinguish three components: **IaC source code**, the **IaC tool**, and the **target system**. Source code describes the desired state; the tool interprets that description, determines what operations to perform, and invokes the platform's management interface; the target system is where resources are actually created, updated, or deleted.

These three components work together in a loop. Source code provides reviewable intent, the tool translates intent into concrete changes, and the target system reflects actual state. Understanding this relationship helps teams know where changes are declared, which component executes them, and where to verify results.

## 1. The Three Components and Their Responsibilities

### IaC Source Code: Describing the Desired State

IaC source code is the collection of configuration files, input variables, modules, and supporting artifacts used by a team to describe infrastructure. Depending on the tool, content may be written in HCL, YAML, JSON, a programming language, or a domain-specific format.

Source code can declare:

- Types of resources required, such as virtual networks, virtual machines, databases, storage buckets, or service accounts.
- Resource attributes such as size, deployment region, tags, access policies, and network settings.
- Dependency relationships—for example, a virtual machine requiring a network and subnet to exist beforehand.
- Environment-specific input values, such as region names, instance counts, or network identifiers.
- Configuration reuse via modules and output values.

Source code represents the **desired state**. Declaring a resource does not by itself create that resource on a cloud or server. Changes affect the system only when processed and executed by an IaC tool using credentials with appropriate permissions.

Storing source code in version control creates a traceable change history. Teams can see who changed a configuration, which changes were included in a release, and what content was reviewed before deployment.

### The IaC Tool: Interpreting and Executing the Description

The IaC tool reads source code along with required inputs and translates them into operations the target platform understands. The tool typically handles the following tasks:

1. **Initialize the execution environment:** download or prepare required providers, plugins, modules, and backends.
2. **Parse configuration:** read syntax, validate data types, variables, and references.
3. **Determine relationships:** build a dependency graph to know the order in which to create, update, or delete resources.
4. **Reconcile state:** use stored state and information read from the target system to determine differences.
5. **Plan:** compute proposed operations, such as creating new resources, updating in place, replacing, or deleting resources.
6. **Execute:** invoke APIs or management interfaces via the corresponding provider, driver, or connection mechanism.
7. **Record outcomes:** update state and expose outputs for downstream steps to use.

A provider or driver is the integration layer between the tool and the platform. For example, a tool might use a provider to call a cloud provider's API, or use an SSH/API connection to configure a server. The IaC tool does not necessarily manage every low-level detail of the infrastructure itself; it orchestrates the appropriate connectors.

Different tools follow different operating models. Terraform and OpenTofu typically describe resources declaratively, construct a dependency graph, and use state to track resources. Ansible typically organizes work into tasks and playbooks to configure machines or services. Pulumi lets teams describe infrastructure using general-purpose programming languages. Despite differences in expression, the common role remains turning the team's description into controlled operations on the target system.

### The Target System: Where Actual State Lives

The target system is the platform or environment that IaC manages. It can be a cloud account, Kubernetes cluster, data center, Linux server, network device, or API-provisioned service.

At the target system:

- Resources are created and assigned real-world identifiers.
- Configurations are enforced and operated by the platform.
- Access permissions, service limits, and platform policies govern which operations are accepted.
- Operators or other systems may continue modifying resources after IaC has deployed them.

The target system is the source of actual running state. Therefore, source code and the target system can fall out of sync if manual changes occur, another workflow modifies resources, or an IaC execution fails midway.

## 2. Flow from Source Code to Real Resources

A typical IaC flow can be represented as follows:

~~~mermaid
flowchart LR
    A["IaC Source Code<br/>Config files, variables, modules"] --> B["IaC Tool<br/>Parsing and validation"]
    B --> C["Dependency graph<br/>and change plan"]
    C --> D["Provider / Driver"]
    D --> E["API or control plane"]
    E --> F["Target System<br/>Actual resources"]
    B <--> G["State / Backend<br/>Resource mapping and attributes"]
    F -. "Read actual state" .-> B
~~~

This flow proceeds through the following main steps:

1. **Declare:** developers write or modify source code to describe desired resources.
2. **Prepare:** the tool loads configuration, variables, provider details, and the state backend.
3. **Validate:** the tool detects syntax errors, type mismatches, invalid references, or misconfigurations.
4. **Plan:** the tool compares the desired description against state and readable data from the target system, then presents proposed changes.
5. **Review:** responsible reviewers examine the plan, assess impact, and approve the change according to team policy.
6. **Apply:** the tool calls APIs or management mechanisms to execute operations in dependency order.
7. **Record:** the tool updates state and returns execution results. The team verifies actual resources to confirm the system reached the desired state.

In many workflows, Terraform commands clearly illustrate these stages: **terraform init** prepares the working directory and providers; **terraform validate** checks configuration validity; **terraform plan** generates a plan; **terraform apply** executes the plan. Command names and details may differ in other tools, yet separating validation, planning, and execution remains a valuable practice.

## 3. Example: Declaring a Storage Resource

Suppose a team needs to create a bucket to store application logs. With Terraform and the AWS provider, minimal source code might look like:

~~~hcl
variable "aws_region" {
  type = string
}

variable "bucket_name" {
  type = string
}

provider "aws" {
  region = var.aws_region
}

resource "aws_s3_bucket" "application_logs" {
  bucket = var.bucket_name

  tags = {
    Purpose = "application-logs"
    ManagedBy = "terraform"
  }
}
~~~

In this example:

- The **variable** blocks accept environment-specific values. Source code does not hardcode the bucket name or deployment region for every environment.
- The **provider** block tells the tool how to connect to AWS and which region to use.
- The **resource** block describes the desired bucket along with several attributes.
- Terraform reads the declarations, resolves the corresponding provider, and generates a plan based on state and information from AWS.
- When the plan is applied successfully, the provider sends requests through the AWS API. The bucket appears in the AWS account, and Terraform records resource metadata in state.

If you only change **bucket_name** in source code without running the apply step, the bucket on AWS will not automatically rename itself. If renaming requires replacing the resource, the plan may show one bucket being deleted and another created. Reviewers must inspect that impact carefully before execution, especially when the resource holds data.

## 4. Role of State in Connecting the Three Components

State is the record the IaC tool uses to track managed resources and link them to declarations in source code. In Terraform, state typically stores platform-assigned resource identifiers, selected attributes, and metadata required for subsequent planning runs.

State helps the tool answer questions such as:

- Which declaration corresponds to which actual resource?
- Which resources has the tool managed since previous runs?
- Which attributes are known and need comparison during planning?

State is neither source code nor a complete mirror of the target system. It does not replace data backups or operational health checks. Sensitive attributes may appear in state depending on the provider and configuration, so the state backend must be protected with appropriate access controls, encryption, and concurrency locking.

In team environments, state is usually stored in a shared backend so runs reference the same record. If multiple processes modify state concurrently without locking or coordination, they can overwrite one another or produce inconsistent results.

## 5. When Source Code, Tool, and Target System Diverge

The goal of IaC is to converge actual state toward the described state. During operations, the three components can fall out of alignment in several ways:

| Scenario | Symptom | Appropriate Handling |
|---|---|---|
| Source code changed but not applied | Repository configuration differs from running resources | Generate a plan, review, and apply once the change is approved |
| Target system modified manually | Actual values differ from latest configuration and state | Refresh/reconcile state, determine whether the change was intentional or out-of-band, then update source code or restore configuration |
| Missing state or broken mapping | Tool fails to recognize existing resources | Check backend and state history; use tool-supported import or state operations |
| Incompatible provider or plugin | Tool cannot read schema or invoke API properly | Check provider versions, download sources, and configuration; pin verified versions |
| Insufficient authentication permissions | Plan may succeed while API operations are denied | Identify least-privilege permissions required and grant them to the executing identity |
| API or target system failure | Execution halts midway or some resources fail to reach desired state | Read errors and actual state, inspect state, and re-plan before continuing |

A related concept is **configuration drift**: actual state has changed relative to the state described or tracked. The IaC tool can detect part of this drift when re-reading resources and generating a plan. Exact detection behavior depends on the tool, provider, attribute types, and state refresh settings.

When drift is detected, the team must identify the source of the change and decide which state is intended. If the manual change is valid, bring it into source code and review it as an IaC change. If the change is unauthorized, generate a plan to return the system to the declared configuration. Never apply a plan mechanically without understanding why drift appeared.

## 6. Organizing the Workflow So All Three Components Stay Traceable

A reliable IaC workflow maintains a clear link across source code versions, execution tools, and target environments:

- **Source code management:** store configurations in Git, organize modules by responsibility, use pull requests to review changes, and document rationale.
- **Tool versioning:** pin IaC tool, provider, and module versions appropriately; update in a controlled manner so results remain consistent between local machines and CI/CD.
- **Separate environment inputs:** use variables or environment config files for differing values; avoid duplicating entire codebases just to swap a few parameters.
- **Plan review:** save plan outputs or equivalent reports, pay close attention to resource replacements and deletions, and require approvals proportional to impact.
- **Credential protection:** grant least-privilege permissions to tool identities; retrieve secrets from a secret manager or CI/CD secret store instead of hardcoding them in repositories.
- **State protection:** use an appropriate backend with read/write access controls, encryption, and locking when supported.
- **Post-deployment checks:** verify resources on the target system, inspect outputs, and check required operational signals; do not treat command exit success as sole proof that the service works properly.

In CI/CD, pipelines can automatically validate source code and generate a plan for every change. The apply step typically runs with a dedicated identity, clearly defined environment, and appropriate approval controls. This structure creates a traceable path from a repository change to the plan, execution run, and updated resources on the target environment.

## 7. Key Takeaways

- **IaC source code** describes the desired state and serves as the place where teams manage change intent.
- **The IaC tool** parses source code, resolves dependencies, reconciles state, plans, and executes via providers or drivers.
- **The target system** holds actual resources and runtime state after operations are accepted by the platform.
- **State** helps the tool map declarations to managed resources; it does not replace source code, the target system, or backups.
- Reliable outcomes require version-controlled source code, pinned tool and provider versions, reviewed plans, protected state, and post-deployment verification.

When analyzing an IaC change, trace three questions: which file declares the change, which tool will interpret and execute it, and where on the target system to observe and confirm the outcome. These three questions form the foundation for understanding subsequent topics such as code organization, dependency graphs, state management, configuration drift, and integrating IaC into CI/CD.
