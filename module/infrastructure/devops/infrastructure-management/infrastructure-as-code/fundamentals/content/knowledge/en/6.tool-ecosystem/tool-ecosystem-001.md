# Provisioning, Configuration, and Machine Image Building Tool Groups

The Infrastructure as Code (IaC) ecosystem includes multiple groups of tools with different responsibilities. Some tools create and manage resources on an infrastructure platform; some bring the operating system and software inside a machine to a desired configuration; and some build pre-prepared machine images for repeated deployment. These groups are often combined in a single workflow, but each group produces a distinct type of output and manages its own part of the lifecycle.

In the `DEVOPS_IAC_FUNDAMENTALS` module, understanding the tool ecosystem helps you choose the right mechanism to describe desired state, manage dependencies and state, reduce configuration drift, and integrate testing and security into CI/CD. No single product fits every infrastructure layer; decisions should be based on the resources to manage, operational practices, team skills, and control requirements.

## 1. Three Main Task Groups

A server deployment system typically has three layers of work:

1. **Infrastructure provisioning (provisioning):** creating, modifying, and destroying resources such as networks, subnets, virtual machines, disks, load balancers, databases, and access permissions.
2. **Configuration management:** installing software packages, creating users, managing configuration files, setting up services, and maintaining the desired state inside an operating system or server.
3. **Machine image building:** creating a machine image with the operating system, patches, foundational packages, and base configuration prepared, tested, and versioned so it can be deployed consistently across many machines.

| Tool Group | Key Question | Common Inputs | Primary Output |
|---|---|---|---|
| Infrastructure provisioning | What resources are needed and how are they connected? | IaC code, environment variables, credentials, current state | Created or updated infrastructure resources; change plan and state |
| Configuration management | What software and configuration does the server need? | Inventory, playbook/manifest, variables, secrets, and machine state | Operating system and services in the desired configuration |
| Machine image building | What standard server artifact needs to be built for deployment? | Base image, installation instructions, base configuration, software packages | Versioned machine image ready to launch machines |

All three groups can appear together in an automation platform. Distinguish them by their responsibilities and the artifacts they manage, rather than relying solely on product names.

## 2. Infrastructure Provisioning Tools

Infrastructure provisioning tools interact with the APIs of a cloud provider, virtualization platform, or infrastructure system to manage resources. Operators describe the desired state in code or configuration, and the tool determines the actions to take.

Common tasks include:

- creating networks, subnets, routes, firewall rules, and connections;
- creating virtual machines, disks, load balancers, and data services;
- configuring access permissions, roles, and policies;
- linking resources through references and dependency graphs;
- planning resource additions, updates, replacements, or deletions;
- storing state to reconcile definitions in code with actual resources.

### Common Choices

| Tool or Tool Group | Usage Characteristics |
|---|---|
| Terraform and OpenTofu | Use declarative configuration, providers, and state to manage resources across multiple platforms |
| Pulumi | Describes infrastructure using supported programming languages, organizing configuration into programs and reusable components |
| Cloud provider native IaC tools | For example, AWS CloudFormation or Azure Bicep; deeply integrated with the services and resource model of the corresponding platform |
| Automation tools with provisioning capabilities | Some configuration management or workflow tools can call APIs to create resources, depending on scope and design |

These tools differ in description language, state management, provider ecosystem, reuse mechanisms, and planning experience. When choosing, check actual management support for the platform in use, state storage mechanisms, support for importing existing resources, access control, and review workflows.

Simple example using HCL-like syntax:

```hcl
variable "network_cidr" {
  type = string
}

resource "example_network" "main" {
  cidr_block = var.network_cidr
  name       = "application-network"
}

resource "example_subnet" "app" {
  network_id = example_network.main.id
  cidr_block = "10.60.1.0/24"
}

output "network_id" {
  value = example_network.main.id
}
```

This is an illustrative example with fictional resource names, not a configuration that can be applied directly to a specific provider. The reference `example_network.main.id` allows the tool to recognize that the subnet depends on the network and order provisioning accordingly.

### Role of State and Change Plans

Provisioning tools usually need to know which resources are being managed and what attributes have been observed. State stores the mapping between resource addresses in code and real-world objects, allowing the tool to calculate differences when the configuration changes.

A change plan (plan/preview) shows operators in advance which resources will be created, updated, replaced, or deleted. This is an important control point before applying changes. State must be protected like sensitive data, using appropriate storage, access control, encryption, backups, and concurrent operation locking according to the tool's capabilities.

Provisioning typically manages the lifecycle of resources at the infrastructure layer. It is not necessarily responsible for maintaining every setting inside the operating system, such as application configuration file contents or service state. Those tasks usually belong to the configuration management layer or machine initialization mechanisms.

## 3. Configuration Management Tools

Configuration management tools establish and maintain the desired state inside a server or operating system. They typically run after a machine has been provisioned, though they can also be used during machine image building.

Common tasks include:

- installing, updating, or removing software packages;
- creating groups, users, directories, and access permissions;
- managing configuration files and templates;
- setting environment variables, certificates, and service configurations;
- starting, stopping, or enabling services at system boot;
- applying patches and security configurations;
- verifying whether a machine still meets the desired baseline.

### Common Choices

| Tool | Common Approach | Points to Consider |
|---|---|---|
| Ansible | Usually connects agentlessly over SSH or WinRM and executes playbooks | Easy to get started, suitable for task-based automation; requires clear organization of inventory, roles, and variables |
| Puppet | Usually uses an agent to apply manifests and maintain configuration | Suitable for environments needing continuous state management across many machines |
| Chef | Uses recipes/cookbooks to describe and apply configuration, typically via a client | Flexible; requires managing cookbook lifecycles and management infrastructure |
| Salt | Can operate in a master/minion model or other connection modes | Supports configuration management and command execution at scale; requires designing permissions and execution scope |

These are common deployment patterns, not absolute limits of each product. Versions, plugins, and deployment architectures can extend connection or operational modes.

### Idempotency and Convergence

A key principle of configuration management is **idempotency**: running the same configuration multiple times under the same conditions does not produce new changes once the machine has reached the desired state. For example, a task declaring that a package must be installed checks the current state and only installs it if the package is missing.

Configuration management usually aims for **convergence**: bringing a machine from its current state to the declared state. When a configuration file is edited manually, the next run can detect and restore the desired content, depending on team policy.

Example Ansible playbook illustrating how to ensure a package and service are installed, enabled, and running:

```yaml
---
- name: Configure application hosts
  hosts: app_servers
  become: true
  tasks:
    - name: Ensure web server package is installed
      ansible.builtin.package:
        name: nginx
        state: present

    - name: Ensure web server is enabled and running
      ansible.builtin.service:
        name: nginx
        enabled: true
        state: started
```

The modules declare the states `present`, `enabled`, and `started`; they express the desired outcome rather than requiring a fixed sequence of installation commands every time. The playbook is an illustrative example; package and service names must match the target operating system.

### Configuration Management and Drift

Servers can drift from the standard configuration due to manual actions, out-of-band updates, or operational errors. Configuration management tools can check state, report differences, and reapply the desired configuration.

Not every difference should be overwritten automatically. For intentional changes, the team needs to verify the source of the change and update the configuration code or corresponding process. For unauthorized or unintended changes, investigate the root cause and remediate according to policy. Accounts, keys, passwords, and certificates must be retrieved from an appropriate secret management system; never embed secrets directly into playbooks, manifests, or logs.

## 4. Machine Image Building Tools

A machine image is a template used to create virtual machines or servers with a pre-prepared operating system and set of software. A machine image can include OS patches, runtimes, monitoring agents, root certificates, base configurations, and shared application components.

Machine image building tools automate the process of creating this artifact from a base image or installation source. A standard workflow typically consists of:

1. Selecting the base image, OS version, and build configuration.
2. Launching a temporary build environment.
3. Installing patches, software packages, and base configurations.
4. Running tests, vulnerability scans, and configuration verification.
5. Removing temporary data, keys, tokens, and credentials from the image.
6. Creating the machine image, attaching metadata and a version.
7. Publishing the image for use by the provisioning pipeline.

### Common Tools

- **Packer:** automates machine image creation using builders and provisioners suited to the target platform. Can integrate scripts or configuration management tools during the build process.
- **Cloud provider image builder services:** provide workflows to build, test, and distribute machine images aligned with the provider's services and infrastructure.
- **Internal image management tools:** some organizations build custom pipelines to standardize images, sign or verify artifacts, test, and distribute across multiple environments.

Machine images should be treated as versioned artifacts. Each release should be traceable to its base image, build code, package versions, test results, and the person or pipeline that created it. When deploying, reference a specific image version so environments can reproduce the exact same foundation.

### Machine Images vs. Container Images

Machine images and container images serve two different layers:

| Criterion | Machine Image | Container Image |
|---|---|---|
| Deployment unit | Virtual machine or server | Container running on a container runtime |
| Typical contents | Operating system, foundational packages, agents, and machine configuration | Application, libraries, and user space needed for the container |
| Example build tools | Packer and image builder services | Docker BuildKit, Buildah, and similar tools |
| Where used | Hypervisor or cloud compute service | Container runtime or container orchestration platform |

Container images do not completely replace machine images. Servers or nodes running containers still need an appropriate operating system and base configuration; container images package applications and dependencies at the container layer.

## 5. How the Three Tool Groups Work Together

A deployment workflow can combine all three groups in the following order:

```mermaid
flowchart TD
    A[Application code or base configuration change] --> B[Build machine image]
    B --> C[Test and scan image]
    C --> D[Publish versioned image]
    D --> E[Provisioning tool creates network and machines]
    E --> F[Configuration management applies runtime settings]
    F --> G[Service testing and verification]
    G --> H[Put environment into operation]
```

In this workflow:

- The image builder tool creates a standard machine image and publishes a version.
- The provisioning tool creates networks, subnets, virtual machines, and related resources, passing in the image ID to use.
- The configuration management tool sets up the remaining items on the machine, such as environment configurations, service connections, or values that vary per environment.
- The pipeline orchestrates the steps, applying test gates, approvals, and error handling.

Not every system needs all three steps on every release. If the image already contains the full base configuration and application, post-creation configuration work may be minimal. If the environment changes frequently per machine, configuration management may handle more steps after provisioning. Choose clear boundaries so the same attribute is not managed simultaneously by multiple systems.

### Example: Deploying an Application Server Group

Suppose a team needs to deploy three application servers in a private network:

1. The image builder pipeline takes a base OS image, installs the runtime and monitoring agent, applies patches, runs tests, and publishes the image `app-server-2026.12.1`.
2. The provisioning tool creates the network, subnet, firewall rules, and three virtual machines using that exact published image version. State records the resources and platform-assigned attributes.
3. The configuration management tool connects to the machines, sets environment configurations, retrieves secrets from the secret manager, and ensures the application service is running.
4. The pipeline runs health checks, confirms the machines register with the load balancer, and records the deployment results.

If the environment needs to be reproduced, the team can use the same image version, provisioning code, and configuration version. If runtime values need to change per environment, those values are passed through managed inputs with access control.

## 6. Responsibility Boundaries and Avoiding Overlapping Management

An attribute or component should have one clearly defined primary management source. If a provisioning tool and a configuration management tool both try to manage the same file or attribute, they can continuously overwrite each other. If a machine was standardized during image build but installs a different version after booting, the actual result becomes unpredictable.

Boundaries can be defined as follows:

| Component | Common Appropriate Management Source |
|---|---|
| Networks, subnets, routes, firewalls, VMs, disks | IaC provisioning code |
| Base OS version, shared packages, foundational agents | Machine image build pipeline |
| Runtime configuration files, per-environment variables, services on the machine | Configuration management or application configuration mechanism |
| Secrets and credentials | Secret manager or identity management platform; referenced only in pipeline/configuration |
| Order of build, provisioning, configuration, testing, and approval | Pipeline or workflow orchestration |

This is a reference allocation. An organization may choose to bake more configuration into images for immutable deployment, or manage more configuration at runtime. What matters is documenting the source of truth for each part and how updates happen when changes are requested.

### Immutable Infrastructure and Runtime Configuration

With the **immutable infrastructure** approach, deployed machines are rarely modified directly. When changes to the OS, base packages, or foundational configuration are needed, the team builds a new versioned image and replaces old machines with new ones using an appropriate deployment strategy.

This approach reduces differences among machines created from the same image and clarifies artifact provenance. However, not all data should be baked into the image. Secrets, endpoints, per-environment details, and frequently changing data should be supplied via secure runtime mechanisms.

With runtime configuration, a configuration management tool applies or maintains state after a machine is provisioned. This is flexible when configuration changes independently of the image, but it requires controlling drift, convergence time, access permissions, and reproducibility.

Both approaches can be combined: the image contains the tested OS and foundational software; provisioning creates the machines; and configuration management supplies runtime values and environment-specific settings.

## 7. Tool Selection Criteria

Before selecting tools, the team should evaluate them against the following criteria:

1. **Target platform:** does the tool support the cloud, hypervisor, OS, and services in use?
2. **Management scope:** does the tool manage cloud resources, in-machine configuration, or image artifacts? Does it overlap with existing tools?
3. **Declarative model:** does the configuration express desired state or is it just a sequence of manual commands? Does it support idempotency and pre-apply checks?
4. **State and recoverability:** where is state stored, and can it be locked, backed up, access-controlled, and restored? Can existing resources be imported?
5. **Reusability:** are there modules, roles, templates, image versions, or shared components?
6. **Security:** how does it support identity management, least privilege, secret managers, audit logs, and vulnerability scanning?
7. **CI/CD integration:** can validation, plan, build, test, approval, and deployment be run in a pipeline?
8. **Operations and skills:** does the team have the skills, documentation, community support, or commercial support to maintain it long-term?
9. **Cost and complexity:** are licensing costs, tool-running infrastructure, maintenance time, and training costs reasonable?

Do not choose a tool just because it is popular or feature-rich. A small toolset with clear responsibility boundaries that the team operates well is usually easier to control than a system with many overlapping products.

## 8. Integrating into a Secure CI/CD Workflow

The tool groups need to be connected through a controlled pipeline. A reference pipeline can perform:

- **Code checks:** formatting, syntax checks, validation, linting, and IaC policy checks.
- **Image build:** building the image from version-pinned inputs, recording metadata, and producing a traceable artifact.
- **Image checks:** vulnerability scanning, patch checks, configuration verification, and removing secrets or temporary data.
- **Provisioning plan review:** displaying resources that will change, evaluating destroy/replace operations, and requiring approval when needed.
- **Configuration application:** connecting to the right inventory, using least privilege, and retrieving secrets from an approved system.
- **Post-deployment testing:** verifying services, permissions, connectivity, and resource state; storing logs and results.

Several controls should be maintained throughout:

- Pin versions of tools, providers, modules, collections, and base images to reduce unexpected changes.
- Never store access keys, passwords, or tokens directly in repositories or images.
- Use dedicated identities per pipeline and restrict permissions by environment.
- Never automatically apply plans with destructive changes without appropriate controls.
- Record code source, image version, deployment inputs, approvers, and test results.
- Protect state and artifacts; restrict who can read, modify, or publish them.

## 9. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Provisioning tools and configuration management tools are the same | Provisioning manages infrastructure resources; configuration management primarily manages state inside the OS and software |
| Running a one-time install script counts as configuration management | Configuration management requires describing state, checking current state, and having a way to handle configuration drift |
| A machine image is a container image | A machine image is used to create VMs/servers; a container image packages an application and user space for a container runtime |
| If everything is baked into the image, secret management is unnecessary | Secrets and per-environment data must be provisioned securely at runtime, not hardcoded into the image |
| Having more tools makes automation better | Tools with overlapping responsibilities can overwrite each other and hinder traceability; a primary management source must be defined |
| A new image always safely replaces running machines automatically | Replacing machines requires a deployment strategy, health checks, traffic shifting, and an appropriate rollback plan |

## 10. Self-Check

For a service running on virtual machines, try to identify:

- Which tool is responsible for creating networks, VMs, disks, and access permissions?
- Which foundational software and patches should go into the machine image?
- Which configurations vary by environment and need to be applied at runtime?
- If a machine is edited manually, which tool detects or restores the drift?
- How are images and state stored, versioned, access-controlled, and backed up?
- At which steps does the pipeline test, approve, and verify results?

By clearly separating these responsibilities, a team can select and combine the right tools, reproduce environments consistently, and control infrastructure changes throughout the deployment lifecycle.
