# Declaring Desired State and Describing Operational Sequences

Infrastructure as Code (IaC) allows operations teams to describe infrastructure as code so it can be reviewed, tested, version-controlled, and reproduced. When writing infrastructure definitions, two common approaches exist: **declaring desired state** and **describing the sequence of operations to execute**. The declarative approach focuses on the final outcome the system needs to achieve; the operational-sequence approach focuses on the steps to produce that outcome.

These two approaches address different needs and can be combined. Declarative IaC tools typically compute operations automatically based on the desired state and the current state. Sequential scripts or automation tools are often useful when work requires an explicit order, conditions, result handling, or coordination with other systems. Understanding the difference helps choose an appropriate way to describe infrastructure and control infrastructure changes more safely.

## 1. What Is Desired State?

Desired state is a description of how infrastructure should exist at a given point in time or during an operational phase. This description can include:

- Which resources must exist, such as networks, subnets, virtual machines, databases, and load balancers.
- Attributes of each resource, such as machine size, operating system version, deployment region, tags/labels, and storage configuration.
- Relationships between resources, such as which subnet a virtual machine resides in or which service is allowed to access a database.
- Quantity and operating conditions, such as always having three application replicas or ensuring a service is enabled at boot.
- Constraints regarding security, availability, backup, cost, and compliance.

Desired state serves as the baseline for evaluating whether infrastructure meets requirements. It must be clear enough for tools or operators to determine the target outcome, while avoiding unnecessary implementation details in the definition.

For example, a requirement to "deploy a web service" is too generic. A more verifiable description is: the service runs on two virtual machines in a private subnet; only the public load balancer is allowed to receive connections from the Internet; application servers only accept traffic from the load balancer; data is backed up daily. These requirements specify resources, quantities, network relationships, and certain operating conditions.

## 2. Declaring Desired State

In the declarative approach, the author describes **what state the system needs to be in**. The tool reads the definition, compares it against information about existing infrastructure, and determines the operations needed to bring the system to that state.

The author does not necessarily have to specify every API command or the order of every provisioning operation. Instead, the definition states resources, attributes, and dependency relationships. The tool can calculate execution order based on a dependency graph and provider rules.

The following condensed Terraform example declares a network and a subnet:

```hcl
variable "network_cidr" {
  type = string
}

variable "subnet_cidr" {
  type = string
}

resource "aws_vpc" "application" {
  cidr_block = var.network_cidr

  tags = {
    Name = "application-network"
  }
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.application.id
  cidr_block = var.subnet_cidr

  tags = {
    Name = "application-subnet"
  }
}
```

The definition states that a VPC and a subnet belonging to that VPC must exist. The reference `aws_vpc.application.id` expresses a dependency: the subnet needs the VPC's identifier. Terraform can rely on this relationship to create the VPC first and then create the subnet. If the resource already exists and matches the definition, the tool may not need to create a new one.

A typical workflow with a declarative tool consists of:

1. Writing or updating the desired state definition.
2. Checking configuration syntax and validity.
3. Reading current resource information and generating a change plan.
4. Reviewing the plan, confirming the target environment and impact.
5. Applying the approved plan.
6. Verifying the infrastructure after the change.

With Terraform, `terraform plan` shows the planned operations; `terraform apply` executes the approved changes. These are commands in the workflow, yet the Terraform configuration still describes the target state rather than directly listing individual commands to create a VPC, subnet, or virtual machine.

### Advantages and Limitations

Declaring desired state makes infrastructure definitions readable, reusable, and convenient for comparing across environments. The tool can calculate changes based on the current state, assist with drift detection, and reduce the need for authors to manually maintain the order of individual commands.

However, the declarative approach does not automatically guarantee that every change is safe. Changing an attribute can cause a tool to replace a resource or delete data. Plans still need to be reviewed, especially when involving storage, networking, identity, and production resources. In addition, not every operational process can be expressed concisely as a final state; some tasks require sequential or conditional operations.

## 3. Describing Operational Sequences

In the imperative or procedural approach, the author describes **the steps to run and their execution order**. Each step typically invokes a command, API, program, or tool to create or modify the system.

For example, a shell script can perform server preparation operations in sequence:

```bash
#!/usr/bin/env bash
set -euo pipefail

sudo apt-get update
sudo apt-get install -y nginx
sudo systemctl enable nginx
sudo systemctl start nginx
```

The script above sequentially updates the package list, installs Nginx, enables the service at boot, and starts the service. The author directly describes the operations. `set -euo pipefail` helps the script stop when certain errors occur, but it does not automatically resolve every situation where part of the work has already completed.

An operational sequence typically needs to clearly specify:

- **Order:** which operation must complete before another.
- **Conditions:** when a step is allowed to run or must be skipped.
- **Inputs and outputs:** what data a preceding step provides to a subsequent step.
- **Error handling:** stopping, retrying, rolling back, or executing compensating actions when an error occurs.
- **Repeatability:** what happens if the entire sequence is run a second time.

Sequential descriptions fit work with multi-step dependencies, maintenance procedures, data migrations, API coordination, or operations that need to react to intermediate results. In return, the author must carefully manage state and error cases. If a script always runs creation commands without checking whether resources already exist, subsequent runs may fail or create duplicate resources.

## 4. Comparing the Two Approaches

| Aspect | Declaring Desired State | Describing Operational Sequences |
|---|---|---|
| Focus | The outcome the system needs to achieve | The steps to produce the outcome |
| Primary question | What must the infrastructure contain and in what state? | Which commands or operations must run, and in what order? |
| Execution order | Usually inferred by the tool from dependencies | Explicitly defined by the author or workflow |
| State reconciliation | Usually a core capability of the tool | Must be built manually or use additional verification tools |
| Repeated execution | Generally straightforward if the tool and provider manage state properly | Depends on how commands are written, condition checks, and existing-state handling |
| Examples | Terraform, Kubernetes definitions | Shell scripts, sequential API calls |
| Suitable when | Managing resource lifecycles and infrastructure state | Orchestrating operations, multi-step workflows, and conditional tasks |

This is a difference in how definitions are expressed and how responsibilities are divided, not an absolute boundary between products. A single tool can support both approaches. A script can invoke a declarative tool to manage resources; a declarative tool can also run provisioner steps or integrate with external workflows in certain cases.

## 5. Repeatability and Convergence

An important property when describing infrastructure is the ability to rerun a process without causing unintended changes.

**Idempotency** means that performing the same operation multiple times produces an outcome equivalent to performing it once, when relevant conditions remain unchanged. For example, the operation "ensure the Nginx package is installed" can be run multiple times without installing an additional copy. Conversely, the operation "create a new virtual machine" can create another machine on each run if there is no mechanism to recognize existing resources.

**Convergence** is the process of bringing a system closer to or reaching the desired state. A configuration management tool can inspect individual attributes and fix non-compliant items. A Kubernetes controller continuously observes the actual replica count and creates or removes pods so the count matches the declaration.

The Ansible example below uses state-declaring modules for each task, even though the playbook still organizes tasks sequentially:

```yaml
- name: Ensure web service is ready
  hosts: web_servers
  become: true
  tasks:
    - name: Ensure nginx package is installed
      ansible.builtin.package:
        name: nginx
        state: present

    - name: Ensure nginx starts at boot and is running
      ansible.builtin.service:
        name: nginx
        enabled: true
        state: started
```

Ansible runs the package installation task first and then the service management task. The modules accept target states (`present`, `enabled`, `started`) and typically modify the system only when differences are detected. This example shows that an operational-sequence description can still contain declarative state steps.

Idempotency does not mean every operation is safe to rerun. Sending emails, creating new backups, rotating keys, or incrementing record counts can create new side effects each time. For these operations, request idempotency keys, state checks, deduplication mechanisms, or appropriate compensating steps are required.

## 6. Dependencies and Execution Order

When describing infrastructure, it is important to distinguish dependencies between resources from the order of operational workflows.

**Resource dependencies** express that one object requires information from or the existence of another object. For example, a subnet requires a VPC; a virtual machine requires a subnet; a DNS record may require the address of a load balancer. Declarative IaC tools usually build a dependency graph from references and use that graph to determine operation order.

**Workflow order** expresses that a work step may only run when another step satisfies a condition. For example, network connectivity must be checked before running integration tests; a plan must be approved before applying; a service must be verified before completing a release. This responsibility typically belongs to a pipeline or orchestration tool.

```mermaid
flowchart TD
    A[Define network] --> B[Create VPC]
    B --> C[Create subnet]
    C --> D[Create application servers]
    D --> E[Check connectivity]
    E --> F{Check passed?}
    F -- Yes --> G[Continue release]
    F -- No --> H[Stop and handle error]
```

In the diagram, the VPC -> subnet -> application server relationships are resource dependencies. The connectivity check and release continuation condition belong to the workflow. Mixing these two types of relationships can make configurations hard to understand or cause important operational conditions to be missed.

## 7. Combining Declarative Definitions and Operational Sequences

In practice, IaC workflows often combine both approaches:

1. Use declarative definitions to describe networks, servers, permissions, storage, and foundational resources.
2. Use an IaC tool to compute the change plan and apply resources according to dependency relationships.
3. Use a pipeline to organize validation, approval, application, and verification under the right conditions.
4. Use a configuration management tool or script to prepare the operating system, install software, and perform post-provisioning tasks when needed.
5. Collect results and bring long-term changes back into IaC source code or managed configuration.

For example, an application deployment pipeline might run formatting and validation checks on IaC code, generate a plan, wait for approval, apply infrastructure, configure servers, and then test the application endpoint. IaC manages resource state; configuration management prepares software; the pipeline orchestrates order and conditions between steps.

Ad-hoc scripts should not be used to make long-term changes to resources managed by IaC without updating the corresponding definitions. Doing so creates configuration drift: the actual state no longer matches the code. When direct action is needed in an emergency, the team should record the reason, operator, and deadline, then update the code or restore the agreed state through a controlled process.

## 8. Choosing the Right Approach

The following questions can guide workflow design:

- **Can the final state be clearly described?** If yes, prioritize declaring resources and attributes so the tool can reconcile state.
- **Are there resource dependencies?** Express them using references or tool-supported dependency mechanisms, avoiding unnecessary manual ordering.
- **Are there steps requiring intermediate results or decisions?** Use an operational sequence or workflow to express conditions, approvals, waits, and error handling.
- **Is rerunning safe?** Determine the impact of a second run, adding state checks or deduplication mechanisms when needed.
- **Can it fail midway?** Identify which resources or steps have completed and how to resume, roll back, or execute compensating actions.
- **Who is permitted to execute it?** Grant least-privilege permissions to humans and pipelines, manage secrets securely, and retain logs for traceability.

For high-impact infrastructure changes, always generate a plan and review resources being added, updated, replaced, or deleted before applying. After deployment, verify resource state and actual service behavior. A command exiting successfully is not sufficient proof that the entire system meets requirements.

## 9. Practical Scenario

A team needs to create a testing environment for a web application. The team declares a private network, two subnets, two application servers, and a load balancer. References between resources allow the tool to determine provisioning order. The team generates a plan and confirms there are no deletions of data-bearing resources before applying.

After the servers are created, the pipeline runs an Ansible playbook to install Nginx and ensure the service is running. Next, the pipeline checks the endpoint through the load balancer. If the check fails, the workflow stops and saves the results for the team to handle; if it succeeds, the environment is marked ready for application testing.

In this example, the Terraform definition describes infrastructure state; the playbook describes configuration tasks in sequence; and the pipeline orchestrates stages and conditions. Each part has a clear responsibility, helping the team identify where to make updates when requirements change.

## 10. Key Takeaways

- Declaring desired state describes the target outcome; the tool determines the operations to bring infrastructure to that state.
- Describing operational sequences specifies commands, order, conditions, and error handling.
- Both approaches can be combined within the same IaC workflow.
- Repeatability, idempotency, and convergence keep workflows stable across multiple runs.
- Dependencies between resources differ from workflow conditions and ordering.
- Change plans, access control, secret management, and post-deployment verification are essential parts of a safe workflow.

When describing infrastructure, start from the state the system needs to reach, then identify which steps genuinely need orchestration. This organization keeps infrastructure definitions understandable, workflows repeatable, and changes reviewable before affecting live environments.
