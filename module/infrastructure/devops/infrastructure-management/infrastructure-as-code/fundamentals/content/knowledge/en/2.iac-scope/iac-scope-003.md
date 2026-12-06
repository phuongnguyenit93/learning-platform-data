# The Role of Orchestration, Automation, and Infrastructure as Code

When managing infrastructure as code, three capabilities often appear together: **Infrastructure as Code (IaC)** describes what infrastructure is needed, **automation** executes repetitive operations, and **orchestration** connects operations into a workflow with clear ordering and conditions. They work together to create, modify, and verify infrastructure consistently.

Understanding the role of each capability helps teams avoid two common problems: relying on scattered scripts that make it hard to know where the desired infrastructure state lives, or building an automated process that lacks verification and change control steps.

## 1. Three concepts and the questions they answer

### Infrastructure as Code: what state should the infrastructure be in?

IaC represents infrastructure resources and their configuration using code files or definitions that can be version-controlled. Instead of creating networks, servers, access permissions, or services via manual operations in an admin console, the team describes the desired state and uses an IaC tool to reconcile and bring the environment into that state.

An IaC definition typically expresses:

- **Resources:** networks, subnets, load balancers, virtual machines, databases, access policies, and related components.
- **Desired attributes:** sizing, deployment region, network configuration, tags, permissions, and operational parameters.
- **Dependencies:** which resources must exist first or need information from which other resources.
- **Inputs and outputs:** values that vary by environment and information exported for other components to consume.

Many IaC tools use a declarative approach: the author states the target state, and the tool determines the necessary operations. Some tools allow describing infrastructure programmatically or combining approaches. The core point remains that infrastructure definitions are stored, reviewed, and reused like source code.

IaC creates an auditable reference source for infrastructure configuration. When code is managed in version control, the team can see who changed what, why the change was proposed, and which version was applied.

### Automation: which operations can be executed consistently?

Automation uses programs, scripts, or tools to perform one or more operations that humans previously had to execute manually. Automation can be triggered by an event, a schedule, or an operator's request.

In an IaC workflow, automation can:

- format and check code syntax;
- validate configuration, check policies, and scan for security risks;
- generate a change plan to preview resources that will be added, modified, or deleted;
- invoke the IaC tool to apply an approved plan;
- run post-deployment checks and collect results;
- detect changes outside the code management workflow.

Automation makes operations repeatable, reduces input errors, and provides consistent results. However, automating an operation does not automatically guarantee that the operation is correct or safe. An automated resource deletion command can still cause an outage without proper checks, permission limits, and approval steps.

### Orchestration: in what order should operations occur?

Orchestration organizes multiple operations or systems into a unified workflow. It defines the execution order, transition conditions, error handling, wait points, and points where human decisions are required.

For example, a deployment workflow may require code checks to pass before generating a plan; the plan must be approved by an authorized person before applying; post-deployment checks must pass before marking the workflow complete. The orchestration tool manages these relationships and conditions.

Orchestration commonly appears in CI/CD pipelines, workflow engines, or multi-step operational systems. A single tool may provide both automation features and workflow orchestration; distinguish them by the responsibility each assumes.

| Capability | Core question | Typical responsibilities |
|---|---|---|
| IaC | How is the desired infrastructure described? | Declaring resources, attributes, dependencies, and configuration to manage |
| Automation | What operations need to be executed? | Running checks, generating plans, applying changes, and verifying results |
| Orchestration | When and under what conditions does each operation run? | Ordering steps, managing workflow logic, approvals, errors, and retries |

## 2. How the three capabilities work together

You can picture this relationship through three sequential questions:

1. **IaC defines the target state.** Code describes which resources are needed and how they connect to one another.
2. **Automation executes the work.** Tools validate code, compute changes, apply configuration, and verify the infrastructure.
3. **Orchestration manages the entire flow.** The workflow decides which step runs first, which step depends on another, when approval is needed, and when to stop.

The three roles complement each other. IaC can be applied manually if no pipeline exists yet; automation can run without IaC, such as sending periodic reports; orchestration can connect disparate systems. When combined, the team has an auditable workflow from initial definition to post-deployment results.

For example, a web application needs a private network, subnets, firewall rules, servers, and a load balancer. IaC code describes those components and their dependencies. Automated tasks validate the definition, create a plan, and deploy the resources. The pipeline orchestrates the tasks in sequence, requires approval before high-impact changes, and reports success only after service checks pass.

## 3. Example through the lifecycle of an infrastructure change

Suppose a team needs to increase the number of servers for a testing environment. A well-organized workflow can proceed as follows:

| Stage | Role of IaC | Role of automation | Role of orchestration |
|---|---|---|---|
| Propose change | Developer edits parameters in code | Tool formats and checks syntax | Triggers workflow when a change is pushed to source control |
| Validate | Provides the definition to check | Runs configuration, policy, and security checks | Allows plan generation only when checks pass |
| Preview | Serves as input to compute the target state | Generates plan showing resources that will change | Sends results to authorized reviewers and waits for decision if needed |
| Apply | Serves as basis for tool to create or update resources | Runs apply command using an identity with appropriate permissions | Runs only after approval conditions are met; halts flow on error |
| Verify | Describes desired state for comparison | Runs connectivity, service health, and configuration checks | Aggregates results, notifies completion, or transitions to error handling |

The overall flow can be represented as follows:

```mermaid
flowchart TD
    A[IaC code change] --> B[Check and validate]
    B --> C[Generate change plan]
    C --> D{Plan approved?}
    D -- No --> E[Adjust or reject change]
    D -- Yes --> F[Apply infrastructure]
    F --> G[Post-deployment checks]
    G --> H{Results meet requirements?}
    H -- No --> I[Stop and handle incident]
    H -- Yes --> J[Complete and continue monitoring]
```

Orchestration does not replace human review. For changes that could delete data, expand access permissions, or disrupt services, the workflow should require plan review and confirmation before execution. Control levels should match the change's impact scope.

## 4. Dependencies, state, and configuration drift in the workflow

These three capabilities must work together with how IaC manages dependencies and state.

**Dependency graphs** describe relationships between resources. For example, a server may need a subnet to exist first, while a load balancer needs to know its target server group. IaC tools typically rely on these relationships to determine the order for creating, updating, or deleting resources. Orchestration operates at a higher workflow level, such as requiring network checks to succeed before running application tests.

**State** is the data an IaC tool uses to link definitions in code with actual managed resources. State helps the tool identify existing resources and compute change plans. It does not replace the code describing the desired state, nor should it be treated as an ordinary file to edit arbitrarily.

Because state may contain sensitive information or critical data for managing resources, the team must protect access permissions, encrypt storage, back it up, and use locking mechanisms when multiple people or pipelines might operate concurrently. The orchestration workflow must prevent conflicting apply runs on the same state.

**Configuration drift** occurs when the actual infrastructure changes in ways not yet reflected in IaC code, such as an operator editing a firewall rule directly in the admin console. Automation can run periodic checks to detect drift and generate reports. The team must investigate the cause and decide whether to update the code to adopt a valid change or reapply the approved configuration. Drift should not be automatically overwritten without assessing the impact.

## 5. Defining the right scope for each capability

Not every operational task needs to be described as an IaC resource. You can use the following questions to determine the primary responsibility:

- **Use IaC** when you need to manage the lifecycle of infrastructure resources or foundational configurations in a reviewable, reproducible, and reconcilable way—such as networks, servers, access permissions, managed databases, and infrastructure policies.
- **Use automation** when you need to execute a repeatable or well-defined task—such as code linting, building artifacts, running tests, collecting metrics, or performing maintenance tasks.
- **Use orchestration** when work involves multiple steps, dependencies, conditional branches, wait times, approvals, or coordination across multiple systems and teams.

An operation may sit on the boundary between groups. For example, a configuration management tool can automatically install software packages on a server; a pipeline can call an IaC tool to provision a server and then call a configuration tool to prepare the operating system. Classify by goal and state management source, rather than by product name alone.

In particular, if a script directly modifies a resource managed by IaC, the IaC code may no longer reflect the actual infrastructure. When a change is permanent, update the IaC definition and send the change through the appropriate review workflow. For temporary operational actions, clearly define the time limit, owner, and how to return the environment to a managed state.

## 6. Design principles for a safe and repeatable workflow

A workflow combining IaC, automation, and orchestration should follow these principles:

1. **Version-control code and changes.** Store IaC definitions in version control, require descriptions of change intent, and enable history review.
2. **Preview before applying.** Generate a change plan clarifying which resources will be added, modified, or deleted. Add approval gates for high-impact changes.
3. **Restrict execution permissions.** Each pipeline or task should have only the permissions needed for its scope of work. Separate read, plan, and apply permissions when required by the workflow.
4. **Protect secrets.** Do not write access keys, passwords, or tokens directly into code, pipeline outputs, or logs. Use a secrets management system and short-lived credentials when possible; also control read access to state because state may contain sensitive data.
5. **Design operations for safe retries.** Determine which steps can be rerun, which steps need state checks before running, and how to handle partial completion when a later step fails.
6. **Control concurrent access to state.** Use appropriate state storage and operation locking to prevent two deployments from updating the same managed state simultaneously.
7. **Verify after changes.** Inspect actual resources and services, record results, and maintain ongoing drift detection.
8. **Clarify error handling.** Define stop conditions, notification recipients, recovery methods, or compensating actions. Do not assume all infrastructure changes can be automatically rolled back.

## 7. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| Having automation scripts means having IaC | Scripts can perform operations, but they do not necessarily describe target state, dependencies, and infrastructure state. |
| Having IaC code means no orchestration is needed | IaC describes infrastructure; the workflow still needs to decide when to check, approve, apply, and verify. |
| Orchestration and automation are the same concept | Automation executes operations; orchestration manages relationships and flows across multiple operations. One product may provide both. |
| A successful change plan means a safe deployment | A plan only shows expected changes based on currently known information. Permissions, impacts, environment conditions, and post-apply verification are still required. |
| Detecting drift always means overwriting real infrastructure | Drift must be investigated. You may need to update code to adopt valid changes or restore the agreed configuration. |

## 8. Self-check

For a specific infrastructure change, try answering:

- Where is the desired infrastructure state described and how is it version-controlled?
- Which operations can be automated, and what results prove they succeeded?
- How do the steps depend on each other, where are approvals needed, and when must the workflow stop?
- How is state stored, locked, backed up, and protected from unauthorized access?
- If the actual infrastructure differs from IaC code or a deployment step fails, how will the team investigate and recover?

When these questions are answered clearly, the team can design a workflow in which IaC describes and manages infrastructure, automation handles repetitive work, and orchestration ensures tasks execute in the proper order under defined conditions.
