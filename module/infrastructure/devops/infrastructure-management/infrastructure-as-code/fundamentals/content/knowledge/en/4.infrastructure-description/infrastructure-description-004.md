# Distinguishing Structured Configuration from an Automation Script

When automating infrastructure, operations teams can write a script that invokes CLI commands sequentially, or describe resources using a structured configuration for a specialized tool to parse and execute. Both approaches can reduce manual work, but they express intent, track state, and handle changes in different ways.

In the **DEVOPS_IAC_FUNDAMENTALS** module, Infrastructure as Code (IaC) focuses on describing desired infrastructure state, managing dependencies, state, and configuration drift to reproduce consistent environments. Understanding the boundary between structured configuration and automation scripts helps choose the right representation, validation, and operational model for infrastructure.

## What Is Structured Configuration?

**Structured configuration** describes the objects to manage along with their attributes, relationships, and constraints using a model that a tool can analyze. Instead of listing individual commands to run, the author declares which resources must exist and what their desired attributes are.

An IaC configuration typically includes the following components:

- **Resources:** managed objects, such as virtual networks, subnets, virtual machines, databases, or access permissions.
- **Attributes:** parameters describing a resource, such as CIDR, machine size, deployment region, or tags.
- **References:** links between resources, such as a subnet belonging to a VPC or a virtual machine using a subnet.
- **Inputs and outputs:** configuration variables receiving values from the environment and values exported for use by other components.
- **Constraints and metadata:** provider versions, validation conditions, labels, policies, or governance information.

For example, Terraform uses HCL to declare a network and a subnet:

```hcl
variable "vpc_cidr" {
  type    = string
  default = "10.20.0.0/16"
}

variable "subnet_cidr" {
  type    = string
  default = "10.20.1.0/24"
}

resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr

  tags = {
    Name = "platform-network"
  }
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = var.subnet_cidr

  tags = {
    Name = "application-subnet"
  }
}

output "vpc_id" {
  value = aws_vpc.main.id
}
```

The configuration clearly specifies two resources and their required attributes. The expression `aws_vpc.main.id` creates a dependency relationship: the subnet requires the VPC to exist before it can be created. Terraform can infer the dependency graph from this reference and order operations accordingly. The author does not need to manually capture the VPC ID and pass it into a subnet creation command.

This representation aligns closely with the question **"what is the final state to achieve?"** The IaC tool parses the configuration, reads state and actual status, and determines what changes are needed to move toward the desired state.

## What Is an Automation Script?

An **automation script** typically describes a sequence of actions to execute. The author specifies which command runs first, which runs next, how outputs from an earlier step pass to the next step, and how errors should be handled.

For example, a shell script can invoke the AWS CLI to create a VPC and then create a subnet inside that VPC:

```bash
#!/usr/bin/env bash
set -euo pipefail

VPC_ID=$(aws ec2 create-vpc \
  --cidr-block 10.20.0.0/16 \
  --query 'Vpc.VpcId' \
  --output text)

aws ec2 create-tags \
  --resources "$VPC_ID" \
  --tags Key=Name,Value=platform-network

aws ec2 create-subnet \
  --vpc-id "$VPC_ID" \
  --cidr-block 10.20.1.0/24
```

The script expresses an explicit sequence: create the VPC, capture the ID from the output, attach tags, and then create the subnet. The author is responsible for passing data between steps and ensuring subsequent commands run only when prerequisites are met.

The script above merely illustrates an operational sequence. If run again, it may create another new VPC instead of recognizing and adjusting the existing VPC. A production script must add mechanisms to inspect existing resources, establish ownership, handle mid-run failures, and define safe rerun behavior.

## Comparing the Two Representations

| Aspect | Structured Configuration | Automation Script |
| --- | --- | --- |
| Expression style | Declares resources and desired state | Lists actions and execution order |
| Focus | Objects, attributes, relationships, and constraints | Commands, conditionals, loops, data, and control flow |
| Dependencies | Usually expressed via references so the tool builds a graph | Usually expressed through command ordering and author-designed logic |
| Comparison with actual state | IaC tool can read state and refresh resources to plan | Script must query and compare manually if current state is needed |
| Repeatability | Tool can converge to desired state under its management model | Rerun safety depends on idempotence logic built by the author |
| Change preview | Typically provides a dedicated plan or preview mechanism | Requires a dry-run mode or checks implemented by the script |
| Tracking | Has state or metadata managing resources | May require separate storage of IDs, checkpoints, logs, and execution status |
| Scope of use | Suited for long-term infrastructure lifecycle management | Suited for task sequences, orchestration, one-off processing, or specialized operations |

The primary difference lies in **the execution and state management model**, not merely the file extension. A YAML file can describe a sequential list of tasks; a Python program can use an IaC library to declare resources under a desired-state model. You need to inspect whether the content expresses resource state or instructs execution steps.

## How Do IaC Tools Process Configuration?

With a tool operating under a declarative model like Terraform, the general workflow consists of:

1. **Read and parse configuration:** check syntax, data types, variables, modules, and resource declarations.
2. **Resolve references and dependencies:** identify which resources need others and build an execution graph.
3. **Read state and actual status:** identify resources already managed by the tool and query the platform through providers when necessary.
4. **Compute plan:** compare the desired state with known state to propose creations, updates, replacements, or deletions.
5. **Apply changes:** call APIs via providers in the appropriate order and update state after operations complete.

For example, if a subnet references `aws_vpc.main.id`, Terraform knows the subnet depends on the VPC. When creating both from scratch, the tool can create the VPC first and then create the subnet. If the VPC has not changed and is already managed, the tool can leave the VPC unchanged while processing changes on the subnet.

State is a critical component of this model. It maps resource addresses in configuration to objects on the target system and stores information needed for planning. State must be stored in an appropriate backend with access controls and locking when multiple operators collaborate. Losing or overwriting state can prevent the tool from accurately mapping existing resources.

A standard shell script executes according to the steps specified by its author. If you want the script to know whether a VPC already exists, the script must call an API or CLI to query it; if you want to avoid duplicate creation, the script must compare results and decide what action to take. If you want recovery after the third step fails, the script must store checkpoints or implement compensating logic. These capabilities can certainly be built, but design responsibility rests with the script author or the libraries the script uses.

## Idempotence and Convergence

**Idempotence** means executing the same operation multiple times under the same conditions produces no unintended additional changes after the first run. This is an essential property in infrastructure automation because pipelines may rerun due to retries, network errors, or operational actions.

A command to create a new VPC is typically not business-idempotent: each execution can create a different VPC. A script that needs to rerun safely must check whether the resource exists and whether it is owned by the workflow before creating a new one.

For example, general logic for an idempotent script might look like:

```text
Look up resource by agreed identifying key
    If it does not exist:
        Create resource
    If it exists and configuration matches:
        No change
    If it exists but configuration differs:
        Update or report error according to policy
Verify state after operation
```

With an IaC tool that has state and reconciliation mechanisms, operators generally describe the desired state and run plan/apply for the tool to calculate changes. A subsequent apply when configuration and state align typically requires no changes. However, this does not mean all IaC configurations are automatically safe: providers, APIs, out-of-band data, and unmanaged operations can create differences. You must still read the plan and verify results after applying.

**Convergence** emphasizes the process of bringing a system to its desired state. A configuration management tool can continuously check and adjust toward declared state. A script can also perform convergence if written in a query-compare-adjust pattern; that is a design choice that must be explicitly implemented.

## When to Use Structured Configuration

Structured configuration is generally suitable when a team needs to manage the lifecycle of long-lived resources and multiple environments or contributors make changes. Typical cases include:

- Creating and managing networking, compute, storage, databases, identities, and access permissions.
- Maintaining consistent configurations across development, staging, and production.
- Tracking dependency relationships among resources.
- Previewing changes and reviewing replacements or deletions before applying.
- Detecting and resolving configuration drift among code, state, and actual systems.
- Organizing modules, reviewing via Git, and versioning configurations.

For these requirements, a resource model and state help teams understand what is being managed, what changes are upcoming, and which resources are affected.

## When to Use an Automation Script

Scripts are well suited for tasks with clear procedural business sequences, specialized operations, or coordination across multiple tools. Examples include:

- Checking preconditions before running a pipeline or maintenance window.
- Generating reports, querying APIs, and aggregating results from multiple systems.
- Transforming data, migrating data, or running maintenance tasks with a defined start and end.
- Orchestrating build, test, packaging, and artifact release steps.
- Performing an operation not yet directly supported by an IaC provider or tool.
- Invoking approval, notification, or post-deployment verification workflows.

Scripts can also support IaC, such as validating inputs before `terraform plan`, selecting a workspace according to approved rules, or summarizing outputs after deployment. Let the IaC tool own resource lifecycles and use scripts as an orchestration layer when needed.

## Combining Both Approaches in One Workflow

In CI/CD, structured configuration and scripts often complement each other. For example, an environment deployment pipeline can be structured as follows:

```mermaid
flowchart TD
    A[Commit IaC and application code] --> B[Script checks inputs and formatting]
    B --> C[Validate and test IaC configuration]
    C --> D[Generate plan]
    D --> E[Review and approve changes]
    E --> F[Apply infrastructure]
    F --> G[Build and test application]
    G --> H[Deploy application]
    H --> I[Health check and record results]
```

In this flow:

- IaC configuration describes required resources and their relationships.
- The IaC tool computes and applies infrastructure changes.
- Scripts or the CI/CD tool orchestrate steps, check conditions, and pass data between stages.
- The application deployment step releases software versions onto the prepared platform.

This separation gives each component clear responsibilities. If a script also creates a subnet while Terraform is managing that subnet, the two workflows can drive the resource to conflicting configurations. When transferring management ownership, perform an import or state migration through a controlled procedure so only one source owns the resource lifecycle.

## Essential Practices for Safe Operations

For structured configuration:

- Manage code in Git, review diffs, and pin tool/provider versions appropriately.
- Declare variables, data types, and input constraints; avoid hard-coding environment-specific values.
- Use modules and consistent naming conventions to clarify resource scope.
- Store state in an appropriate backend, enable locking where supported, and restrict read/write permissions.
- Generate plans and review create, update, replace, and delete operations before applying.
- Detect drift and define how out-of-band changes are handled.

For scripts:

- Enable strict error handling, check exit codes, and do not ignore subcommand failures.
- Validate inputs, verify target scope, and avoid unsafe string concatenation when invoking shells or APIs.
- Design bounded retries, timeouts, logging, and safe rerun handling.
- Provide a dry-run mode if operations can cause major changes.
- Handle partial runs, clean up temporary resources, and define recovery procedures.
- Test error branches, existing-resource cases, and unexpected API responses.

With both approaches, never write passwords, tokens, or access keys into configuration files, script code, or logs. Use a secrets manager or platform identity mechanisms, grant least privilege per stage, and audit access permissions in CI/CD.

## Common Misconceptions

- **A YAML file is not automatically declarative configuration.** A YAML playbook can be a list of tasks executed sequentially. Examine the model and how the tool interprets the content.
- **Scripts do not inherently lack idempotence.** Authors can build check and convergence logic, but must explicitly design and test rerun scenarios.
- **Declarative configuration does not eliminate all logic.** Configuration languages can include variables, expressions, loops, and conditionals. These features support describing resources; the tool still manages them under its resource model.
- **A pipeline is not a resource management model.** Pipelines orchestrate work; state and IaC configuration track resource lifecycles.
- **One successful run does not prove an environment is reproducible.** Verify state, permissions, dependencies, input data, and rerun capability in an equivalent environment.
- **Avoid letting multiple tools modify the same resource.** Clearly establish which tool owns desired configuration and how other tools reference the outcomes.

## Classification Exercise

Identify the primary approach for each activity and explain why:

| Activity | Appropriate Approach | Reason |
| --- | --- | --- |
| Declaring VPCs, subnets, and their relationships | Structured configuration | Describes resources and dependencies so the tool can plan changes |
| Running post-deployment endpoint checks and writing a report | Automation script | A sequence of verification actions and result processing |
| Managing virtual machine sizes across multiple environments | Structured configuration | Needs desired-state tracking and controlled updates |
| Transforming data before an upgrade | Script or migration tool | Sequential task with data processing logic |
| Generating a plan, requesting approval, and applying | Combined | IaC generates the resource plan; the pipeline orchestrates approval and execution |
| Detecting an existing resource before creating a new one | Either | IaC tool compares state; scripts can query APIs if implementing that logic |

Before choosing an approach, determine three things: which objects require long-term management, where object state and relationships are stored, and whether the workflow needs to describe desired state or orchestrate a sequence of actions. For long-lived infrastructure resources, structured configuration paired with state usually provides a clear management foundation. For orchestration or sequential operational tasks, scripts serve as an appropriate complement. Combining them with clear boundaries makes infrastructure easier to review, test, and reproduce.
