# What Is Infrastructure as Code

When a development team needs to create a new environment, they typically have to prepare servers, networks, storage, access permissions, and many related services. If configured manually through an administration console every time, results easily diverge: a testing environment might miss a network rule, production might run a different version, or a small change might go unrecorded. When the environment needs to be recreated after an incident, the team has to trace back the actions that were taken.

**Infrastructure as Code (IaC) is a way of describing and managing infrastructure using structured files that can be stored, tested, and executed like source code.** Instead of memorizing a sequence of manual steps, the team defines the desired infrastructure state in code. The IaC tool reads that description, compares it against existing infrastructure, and performs the changes needed to bring the system to the target state.

IaC applies to many types of resources: virtual networks, virtual machines, compute clusters, load balancers, databases, storage, DNS, service accounts, roles, and access policies. The exact scope depends on the tool and infrastructure provider. Some tools focus on provisioning resources; others also manage configuration inside servers or deploy applications.

## Why Do We Need Infrastructure as Code?

Infrastructure is part of a software system. If application code is managed with Git, reviewed, and rebuildable, then infrastructure configuration needs a similar approach. IaC helps turn operational decisions into artifacts that can be read, discussed, and verified.

Key benefits include:

- **Consistency across environments:** the same definition can create development, testing, and production environments with different parameters but the same underlying structure. This reduces errors caused by inconsistent manual steps or memory.
- **History and traceability:** infrastructure code is stored in version control. The team can see who changed what, when they changed it, the rationale recorded in pull requests, and which version is currently deployed.
- **Faster reproduction and recovery:** resources can be recreated from controlled definitions when scaling out, spinning up new environments, or recovering from incidents. Recovery time still depends on data, external services, and operational procedures.
- **Review before making changes:** a change plan can be generated and inspected before execution. Reviewers have the opportunity to catch overly permissive network ports, unexpected resource sizing changes, or accidental deletion of critical components.
- **Process automation:** IaC can integrate into CI/CD to validate code, generate plans, require approvals, and deploy following a consistent workflow.
- **Controlled scaling:** shared configuration templates and modules help multiple teams apply the same standards for networking, permissions, tagging, and monitoring.

IaC does not automatically make infrastructure secure or reliable. A misconfiguration deployed automatically can cause widespread impact. The benefits materialize only when code is reviewed, tested, governed by proper permissions, and operated with appropriate controls.

## Core Operating Model

IaC revolves around three concepts: **desired state**, **actual state**, and **reconciliation**.

- Desired state is the configuration the team defines in code: which resources are needed, what their attributes are, and how they relate to one another.
- Actual state is what currently exists at the infrastructure provider or platform.
- The IaC tool reads the definition, gathers the necessary information about the infrastructure, and identifies the differences. Depending on the tool, these differences are presented as a plan for operators to review before applying.

The high-level workflow can be represented as follows:

```mermaid
flowchart TD
    A[Define infrastructure in code] --> B[Validate syntax and rules]
    B --> C[Generate change plan]
    C --> D{Is the plan approved?}
    D -- No --> E[Adjust code or stop]
    E --> A
    D -- Yes --> F[Apply changes]
    F --> G[Actual infrastructure]
    G --> H[Verify and monitor]
    H --> I[Reconcile drift when changes occur]
    I --> A
```

This loop makes infrastructure changes intentional. Operators can preview proposed actions, understand the impact, and decide whether to proceed. For high-risk changes, approval must be granted by someone with the appropriate authority.

## Declarative vs. Imperative Approaches

There are two common approaches to describing infrastructure:

| Approach | What is described | How the tool handles it |
|---|---|---|
| Declarative | Describes the desired end result, such as a network with a specific address range and a server belonging to that network | The tool determines the operations required to reach the desired state |
| Imperative | Describes a sequence of actions, such as creating a network, then creating a server, and attaching the server to the network | The system executes the commands in the specified order |

With the declarative approach, the author focuses on **what state the system should be in**. The tool decides how to transition from the current state to that state. This approach fits well when managing resource lifecycles and reconciling drift.

With the imperative approach, the author specifies **which steps need to be executed**. This is useful for sequential tasks or operations that declarative tools do not express conveniently. However, the author often has to handle cases such as re-running commands, checking state before acting, and recovering when a step fails.

The boundary between the two approaches is not always absolute. A platform may provide a declarative model at the resource level while still allowing programmatic code or custom commands. What matters is understanding how the tool manages state and where responsibility for error handling lies.

## Example: Describing a Network and Subnet

The example below uses familiar HCL syntax in Terraform to illustrate how resources and dependencies are described. This is a simplified configuration; provider setup, authentication, and other network rules are omitted to focus on the core idea.

```hcl
resource "aws_vpc" "application" {
  cidr_block = "10.20.0.0/16"

  tags = {
    Name = "application-network"
  }
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.application.id
  cidr_block = "10.20.1.0/24"

  tags = {
    Name = "application-subnet"
  }
}
```

The first definition requests a virtual network with the address range `10.20.0.0/16`. The second requests a subnet belonging to that virtual network. The expression `aws_vpc.application.id` references the identifier of the virtual network, so the tool can infer that the virtual network must exist before creating the subnet.

When the configuration enters a Terraform workflow, a common sequence is:

```bash
terraform init
terraform validate
terraform plan
terraform apply
```

`init` prepares the working directory and required providers; `validate` checks configuration structure; `plan` generates a change plan; `apply` executes the plan. Specific command names and behaviors depend on the tool. In shared or production environments, the plan should be reviewed and applied through an agreed-upon control process rather than allowing any change to automatically affect critical infrastructure.

## Organizing Code and Managing Dependencies

An infrastructure system typically consists of many interdependent resources. Servers need networks; load balancers need target groups; applications need service identities and access permissions; databases may need subnets, encryption keys, and backup policies. IaC represents these relationships so the tool can determine the order to create, update, or delete resources.

When organizing code, it is important to clarify:

- **Responsibility boundaries:** which team owns shared networking, which team owns the application platform, and which team manages resources for each service.
- **Inputs and outputs:** which parameters a module requires, what information it provides to dependent components, and which values should not be exposed externally.
- **Resource dependencies:** prefer expressing relationships via explicit references. Implicit dependencies or reliance on manual execution order make code hard to understand and reproduce.
- **Reusability:** package repeated configurations into modules with clear input/output interfaces. Shared modules should have versioning and change notes to avoid unexpected updates for consuming teams.
- **Environment differences:** use variables, configuration files, or appropriate parameterization mechanisms to represent intentional differences. Avoid copying entire codebases for each environment, as copies easily diverge over time.
- **Conventions:** agree on naming, tagging, directory structure, provider and module versioning, code formatting, and documentation practices.

Avoid lumping all of an organization's resources into a single configuration if doing so makes change scope, access permissions, and ownership hard to control. Conversely, splitting things too finely creates many integration points and increases operational overhead. Reasonable boundaries usually follow resource lifecycles, ownership, and coupling.

## State: Tracking Managed Resources

For many IaC tools, **state** is the data recording the mapping between declarations in code and the actual resources managed by the tool. State may store resource identifiers, known attributes, and information needed to determine what the next run should create, update, or delete.

State serves a different role from configuration code:

- Configuration code describes the state the team wants to achieve.
- State helps the tool know which resources fall under its management scope and maps them to declarations in code.
- Actual infrastructure is the state currently existing on the deployment platform.

These three parts must stay synchronized. If state is lost, the tool may no longer know which existing resource corresponds to which declaration. If multiple people modify state concurrently without coordination, runs can overwrite or corrupt each other's data.

In a team environment, state is typically stored in a shared backend with access control, encryption, backups, and locking during updates. Locking helps prevent two processes from modifying the same state simultaneously. Each environment or management scope needs appropriate state boundaries to reduce blast radius across teams and resource lifecycles.

State can contain sensitive information, including values marked as sensitive in the tool's UI or output. Therefore, state must be treated as critical data: restrict read access, encrypt in transit and at rest, protect backups, audit access, and never commit state to public source repositories.

## Configuration Drift: Divergence Between Code and Actual Infrastructure

**Configuration drift** is the condition where actual configuration differs from the state described or expected in IaC code. Drift can occur when someone edits a resource directly in the administration console, another automated system alters an attribute, or an external update affects the resource.

For example, the code defines a firewall rule allowing access only from the internal network, but a manual change opens that port to all addresses. Without detection, the team might believe the system still complies with the secure definition in Git while the actual infrastructure has diverged.

When drift is detected, do not immediately apply every proposed change without investigating the cause. First determine:

1. What is the actual change and which services does it affect?
2. Who or which system made the change, and was that change approved?
3. Is the IaC code out of date, or was the manual change unintended?
4. Should the code be updated to accept the new state, or should the infrastructure be restored to the approved state?

After determining the right decision, update the code or restore the resource through the IaC workflow. For resources created beforehand that are not yet managed by the tool, use the tool's import process or corresponding adoption mechanism if supported. Do not create a new resource simply because the tool is unaware of the existing one.

Drift detection can be run periodically or within a pipeline. Check frequency should reflect resource criticality, rate of change, and operational requirements. Drift detection also needs sufficient read permissions to observe infrastructure, while write permissions should be controlled separately.

## Testing and Reviewing Changes

IaC code can cause real-world impacts such as expanding permissions, altering routing, replacing servers, or deleting data. Therefore, multi-layered checks before and after applying changes are essential:

| Verification Layer | Purpose | Examples |
|---|---|---|
| Formatting and static analysis | Keep code readable, catch basic mistakes | Formatting, linting, syntax and type checking |
| Configuration validation | Confirm configuration is valid according to the tool | Validating providers, resources, and parameters |
| Module testing | Verify module inputs, outputs, and behavior | Checking defaults, resource names, required tags |
| Policy checking | Detect configurations violating organizational standards | Disallowing public storage or overly broad permissions |
| Plan review | Assess impact before execution | Detecting deletions, replacements, or critical network changes |
| Post-deployment verification | Confirm the service works properly | Connectivity checks, health checks, logs, and metrics |

The change plan should be read as part of code review. Pay close attention to actions that destroy or replace resources, alter access permissions, open network ports, change routing, shift deployment regions, or affect data. A syntactically valid plan can still cause undesirable operational changes.

For large changes, break them down into small, controllable, verifiable steps. Prepare rollback or data migration plans when operations risk disruption. Not every change can be rolled back simply by re-running an older version of the code; some operations that delete data or replace resources may be irreversible.

## Secrets and Access Management

IaC code often requires credentials to create or modify resources. Information such as passwords, access keys, tokens, private keys, and connection strings must be treated as secrets.

Principles to follow:

- Never hardcode secrets in source code, example files, committed variable files, or Git history.
- Retrieve secrets from a secret manager or the CI/CD platform's secret injection mechanism at runtime.
- Prefer workload identities, roles, or short-lived credentials over long-lived keys when the platform supports them.
- Grant least-privilege permissions for each pipeline and environment; separate permissions to read plans from permissions to apply changes where appropriate.
- Restrict outputs and logs that could expose secrets. Marking values as sensitive in the tool is only one layer of protection and does not replace protecting state and logs.
- Rotate and revoke credentials on personnel changes, suspected leaks, or according to organizational policy.

Permissions to apply IaC often carry the ability to alter or delete many resources. Therefore, pipeline identities, production approvals, state backend permissions, and audit logging must be managed as part of security design.

## Integrating IaC into CI/CD

CI/CD helps execute validation and deployment steps through the same consistent workflow whenever code changes. An IaC pipeline typically includes:

1. **On pull request creation:** run formatting, syntax, configuration, and policy checks, and generate a change plan.
2. **During review:** display the plan alongside the code diff so reviewers can assess impact and request edits if needed.
3. **Upon approval:** apply the exact reviewed code version and plan using an identity with appropriate permissions.
4. **After apply:** verify service status, record results, and raise alerts if verification fails.
5. **On schedule:** check for drift and report discrepancies requiring investigation.

The pipeline should protect the following areas:

- **Trusted code sources:** run write permissions only on protected branches and workflows; never allow untrusted pull request code to access production secrets.
- **Meaningful approvals:** approvers must see the specific plan, target environment, and scope of affected resources.
- **Locking and coordination:** prevent multiple pipelines from applying to the same state or resource scope concurrently.
- **Environment separation:** separate credentials, state, and permissions across development, testing, and production environments.
- **Plan consistency:** ensure the reviewed plan matches the exact code version and expected state at apply time; if conditions have changed, generate and review a new plan.
- **Auditability:** record code versions, approvers, plans, deployment results, and incident-related metadata.

Do not automatically apply every change to production solely because the pipeline passed. The level of automation should match the risk, testability, service criticality, and organizational approval policies.

## Common IaC Tools

Tools differ in models, languages, and scope. Some examples include:

| Tool | High-Level Characteristics |
|---|---|
| Terraform and OpenTofu | Use declarative configuration to manage resources via providers; support multiple platforms and use state to track resources |
| AWS CloudFormation | Describes and manages resources within the AWS ecosystem using templates |
| Azure Bicep | Declarative language for deploying Azure resources, compiling to ARM templates |
| Pulumi | Allows describing infrastructure using general-purpose programming languages, combining code structure and libraries |
| Ansible | Automates configuration and tasks across systems; can participate in IaC workflows, especially at the server configuration layer |
| Chef and Puppet | Focus on configuration management and maintaining desired system state |

Tool selection depends on the infrastructure platform, team skills, state management requirements, policy control capabilities, provider ecosystem, and operational overhead. No single tool fits every organization. Evaluate the entire lifecycle: module development, review, testing, deployment, drift handling, version upgrades, and failure recovery.

## Common Pitfalls

- **Assuming code alone is enough:** code may be valid while actual infrastructure has drifted, state is corrupted, or pipeline permissions are overly broad. Verify code, state, permissions, and deployment outcomes together.
- **Running apply without reading the plan:** a plan may contain resource replacements or deletions. Understand the impact before approving.
- **Sharing state without controls:** multiple people or pipelines editing the same state can cause conflicts. Use a secure shared backend, locking, and sensible scope partitioning.
- **Committing secrets to Git:** deleting a secret from current files does not remove it from commit history. If exposed, revoke or rotate the secret and remediate history following security procedures.
- **Copying configurations across environments:** copies easily diverge and make consistent bug fixes difficult. Reuse parameterized modules instead.
- **Automating too early:** automatically applying untested changes can amplify mistakes. Establish checks, observability, and approval mechanisms before expanding automation.
- **Unclear ownership:** when multiple teams edit the same resource, changes can overwrite one another or cause repeated drift. Every infrastructure scope needs a clear owner or team.

## When Should You Adopt IaC?

IaC is especially valuable when infrastructure must be provisioned repeatedly, spans multiple environments, is managed by multiple people, or requires change auditing. Suitable scenarios include building on-demand development environments, standardizing networks and access permissions, deploying shared platforms, creating ephemeral testing environments, and recovering infrastructure after incidents.

For a small system that rarely changes, putting every operation into a complex IaC platform may add unnecessary overhead. You can start with parts of the infrastructure that change frequently or carry high risk, then expand once the team has established code conventions, state management, testing, and approval workflows.

IaC also does not completely replace operations. Teams still need to monitor performance, cost, availability, security, backups, and resilience. IaC provides a repeatable and controlled way to manage infrastructure configuration; operational quality still depends on how the system is designed, tested, and monitored.

## Conclusion

Infrastructure as Code brings infrastructure configuration into the software development lifecycle: describing desired state in code, versioning code, reviewing change plans, applying changes with controls, and continuously reconciling against actual infrastructure. For IaC to deliver value, teams must organize code and dependencies clearly, protect state and secrets, test configurations, restrict deployment permissions, and integrate CI/CD workflows with appropriate approvals.

When these principles are applied consistently, infrastructure can be reproduced and changed more transparently, reducing divergence across environments and helping teams operate systems more safely and reliably.
