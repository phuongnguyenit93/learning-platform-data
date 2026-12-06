# Declarative and Imperative Approaches

Infrastructure as Code (IaC) allows infrastructure to be described and modified through code so that environments can be recreated, reviewed, and managed over time. When writing IaC code, there are two common approaches: **declarative** and **imperative**. They differ in how operators express requirements and how tools determine which actions to execute.

With the declarative approach, the author describes the desired final state; the tool compares that state against the current state and determines how to bring the system to the target state. With the imperative approach, the author describes a sequence of steps to modify the system. Both approaches are useful in IaC. Choosing between them depends on the level of step-by-step control required, state observability, repeatability, and the characteristics of the change.

## 1. What Is the Declarative Approach?

The declarative approach focuses on **the outcome to be achieved**. The author specifies which resources must exist, what their attributes are, and which dependencies must be maintained. The tool is responsible for determining the specific actions to bring the actual state closer to the desired state.

For example, requirements might be:

- A virtual network with CIDR 10.20.0.0/16.
- Two subnets located in different availability zones.
- A group of virtual machines using a specified machine type.
- A web service installed and running.
- Only HTTPS traffic allowed from approved sources.

The description does not necessarily specify the order of every API call to create the network, subnets, or virtual machines. The tool analyzes the declarations and dependencies to build a plan.

### Example with Terraform

The following HCL snippet describes a virtual network on AWS:

~~~hcl
resource "aws_vpc" "application" {
  cidr_block           = "10.20.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name        = "application-network"
    Environment = var.environment
  }
}
~~~

The code describes a VPC resource with desired attributes. When running terraform plan, Terraform uses the configuration, state, and data read from the provider to compute expected changes. If the VPC does not exist yet, the plan may propose creating it. If an attribute supports in-place updates and its actual value differs from the configuration, the plan may propose updating it. If an attribute requires replacing the resource, the plan will show a replacement action.

Operators review the plan before running terraform apply. The tool handles ordering based on the dependency graph and executes the required operations. The author focuses on the desired state rather than manually maintaining the entire sequence of API commands.

### Key Characteristics

- Describes **what**: what state the system needs to be in.
- The tool decides **how**: how to create, update, or replace resources.
- Can plan changes prior to application if supported by the tool.
- Can detect drift between configuration, state, and actual resources.
- Suitable for resources with clear attributes, defined lifecycles, and stable read/write APIs.

## 2. What Is the Imperative Approach?

The imperative approach focuses on **the actions to execute**. The author specifies the order and content of the steps to move the system from its current state to the desired state.

For example, to prepare a web server, an imperative procedure might require:

1. Updating the software package list.
2. Installing Nginx.
3. Creating the website content directory.
4. Copying the configuration file to the host.
5. Validating configuration syntax.
6. Restarting the Nginx service.

Each step may depend on the outcome of the previous step. The author specifies execution details, conditions, order, and error handling.

### Example with a Shell Script

~~~bash
#!/usr/bin/env bash
set -euo pipefail

sudo apt-get update
sudo apt-get install -y nginx

sudo install -d -o root -g root -m 0755 /var/www/example
sudo install -m 0644 ./site.conf /etc/nginx/sites-available/example

sudo ln -sfn /etc/nginx/sites-available/example \
  /etc/nginx/sites-enabled/example

sudo nginx -t
sudo systemctl enable nginx
sudo systemctl restart nginx
~~~

The script describes commands sequentially. The shell settings at the top of the script help detect certain errors early and stop the script in those cases. However, stopping on an error does not automatically roll back changes made by earlier steps.

If the script is run again, commands can execute again. Some commands such as installing packages or creating symbolic links may produce consistent results across runs, but that does not guarantee the entire workflow is always safe to repeat. The script must check state, handle cases where resources already exist, and have an appropriate recovery strategy.

### Key Characteristics

- Describes **how**: which steps to execute and in what order.
- The author explicitly controls the action sequence and branching conditions.
- Flexible for specialized tasks, migration workflows, or operations needing interaction with other systems.
- Can make the final state hard to predict if an earlier step fails or the initial state differs from assumptions.
- Requires proactively designing repeatability, result checks, and error handling.

## 3. Comparing the Two Approaches

| Aspect | Declarative | Imperative |
|---|---|---|
| Focus | Desired final state | Sequence of actions to modify the system |
| Primary question | What should the system have and what should it look like? | What steps need to be executed? |
| Who decides how to execute | The tool based on configuration, state, and provider | The workflow or script author |
| Execution order | Usually inferred by the tool from dependencies | Explicitly specified in code |
| Planning | Many tools can generate a plan or diff before applying | Usually requires building a preview or check step manually |
| Current state | Usually read and compared against desired state | Can be checked, but the author must design it explicitly |
| Repeatability | Can converge toward desired state if supported by the tool and resources | Depends on individual commands and how already-completed cases are handled |
| Configuration drift | Can be detected via refresh, plan, or reconciliation | Requires check and comparison steps written into the workflow |
| Handling complex branching | Can be expressed via variables, conditions, and modules with tool-specific limits | Flexible with loops, conditionals, and custom logic |
| Common examples | Terraform, OpenTofu, Kubernetes manifests | Shell scripts, sequential CLI commands, command/script playbooks |

The difference lies in how intent is described and how responsibilities are assigned. Declarative tools still execute specific commands underneath; imperative scripts can still inspect state and run in an idempotent manner. You should not judge solely by tool name: look at how a specific configuration or task is written and executed.

## 4. Desired State, Actual State, and Convergence

The declarative approach is typically tied to three concepts:

- **Desired state:** the state that code requires the system to achieve.
- **Actual state:** the state currently existing on the platform or host.
- **Reconciliation (convergence):** the process of comparing the two states and applying changes so actual state moves toward desired state.

For example, a declarative configuration requests three web instances. If only two instances currently exist, the tool or controller may create one more instance. If four instances exist and the tool owns that count, it may scale down to three. Exact behavior depends on the tool, management scope, and resource protection policies.

With Terraform, state stores the mapping between resource addresses in configuration and real objects on the platform. When planning, Terraform combines configuration, state, and provider data to determine required changes. State does not always reflect every latest platform attribute; terraform plan can refresh information from the provider during planning, depending on configuration and version.

With Kubernetes, a manifest declares the desired replica count of a Deployment. A controller continuously observes cluster state and creates or deletes Pods to adjust the actual count. This is a clear example of the reconciliation model: users declare the target state, and the controller monitors and takes necessary actions when deviations occur.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: nginx:1.27
          ports:
            - containerPort: 80
~~~

This declaration requests that the Deployment manage three Pods running the specified image. Operators do not need to write a separate command to create each Pod. If a Pod is deleted or a node encounters an issue, the controller can create a replacement Pod to maintain the desired count, provided the cluster has sufficient resources and scheduling constraints are met.

## 5. Idempotency and Repeatability

**Idempotency** is the property where applying the same operation multiple times yields the same final result as applying it once, under appropriate conditions. This is an important factor for both approaches.

In declarative configuration, a resource is described as needing to exist with specific attributes. If the current state is already correct, the tool typically does not need to recreate the resource. For example, Ansible can ensure a software package is in the present state:

~~~yaml
- name: Ensure Nginx is installed
  ansible.builtin.package:
    name: nginx
    state: present
~~~

This task expresses the state to achieve rather than requiring an unconditional install command on every run. Ansible checks the package state and makes changes only when necessary.

With the imperative approach, the author must design idempotency. Instead of always creating a new user, a script should check whether the user already exists. Instead of always appending a line to a configuration file, a script should manage file content in a way that avoids duplicate lines.

Illustrative example:

~~~bash
if ! id deploy >/dev/null 2>&1; then
  sudo useradd --create-home --shell /bin/bash deploy
fi
~~~

The script checks for the user before creating it. However, this is only one small step; for an entire workflow to be safe to rerun, all tasks, intermediate failure states, and side effects such as sending notifications, running migrations, or deleting data must be considered.

Idempotency also does not mean absolute safety. A declaration can be valid yet cause a tool to replace a virtual machine, delete a resource, or restart a service. Always review the plan, lifecycle impact, and recoverability before applying.

## 6. When to Choose the Declarative Approach

The declarative approach is typically well suited when managing resources that have a clear state and need to stay consistent across multiple runs.

Typical cases include:

- **Networking and cloud resources:** VPCs, subnets, routes, security groups, virtual machines, load balancers, storage, and database services.
- **Permissions and policies:** IAM roles, policies, encryption, region restrictions, and resource tags.
- **Clusters and workloads:** namespaces, Deployments, Services, ConfigMaps, and Kubernetes resources with clear desired states.
- **Server configuration:** software packages, accounts, configuration files, and service states via declarative configuration management modules.
- **Multi-tier environments:** dev, staging, and production environments needing similar structure with different parameters.
- **Change control:** needing to inspect diffs or plans, review code, and track drift.

For example, a team wants to create three environments with the same network architecture but different CIDRs and machine sizes. Using IaC modules with input variables enables reusing definitions and keeping environments consistent. Each environment has its own state by design, appropriate access permissions, and a controlled apply workflow.

## 7. When to Choose the Imperative Approach

The imperative approach is typically suitable when step execution order is an essential part of the requirement, or when custom logic must be orchestrated that declarative tools do not model well.

Typical cases include:

- **One-time bootstrapping:** preparing initial tools on a new machine, establishing connectivity, or installing components needed for configuration management tools to take over.
- **Migration procedures:** migrating data, shifting traffic in stages, or updating systems in a mandatory sequence.
- **Diagnostic tasks:** collecting logs, checking connectivity, comparing versions, or packaging information for investigation.
- **Specialized operational actions:** calling legacy system APIs, coordinating multiple services, or handling cases without an appropriate provider/module.
- **Conditional workflows:** executing the next step only after a business or technical check passes.

For example, migrating data from an old database to a new database may require a sequence of steps: checking capacity, creating a replica, running synchronization, verifying record counts, switching write traffic, monitoring, and only then decommissioning the old system. An orchestration script can fit this sequence, but each step needs clear verification, checkpoints, approvals, and recovery mechanisms.

For tasks affecting data, do not use an uncontrolled command sequence simply because it is easy to write. Define stop conditions, how to rerun after failure, how to verify results, and how to handle situations where rollback is not possible.

## 8. Combining Declarative and Imperative Approaches in the Same System

In practice, an IaC platform often combines both approaches. Declarative configurations describe resources and target state; imperative steps orchestrate work, invoke tools, or handle ordered tasks.

For example, deploying a web service can be organized as follows:

~~~mermaid
flowchart TD
    A["Commit IaC code"] --> B["Format, validate, and test"]
    B --> C["Generate plan"]
    C --> D{"Review and approve"}
    D -->|Passed| E["Apply declarative resources"]
    D -->|Failed| X["Adjust configuration"]
    E --> F["Verify servers are ready"]
    F --> G["Run server configuration"]
    G --> H["Deploy application artifact"]
    H --> I["Health check and smoke test"]
    I --> J["Monitor drift and service status"]
~~~

In this flow:

- Terraform declaratively manages networks, virtual machines, security groups, and load balancers.
- An orchestration step waits for servers to become ready and provides connection details to inventory.
- Ansible manages software packages, accounts, configuration files, and service states.
- An application deployment pipeline releases versioned artifacts.
- Check commands or scripts perform only specialized ordered tasks.

### An Important Principle: Define the Authoritative Source of Management

When combining multiple tools, you must define which tool owns each resource or attribute. For example, if both Terraform and a script edit the same security group, the two workflows can overwrite each other. If both cloud-init and Ansible manage the same configuration file, the outcome can vary depending on execution order.

Clearly document the boundaries:

| Object or Attribute | Recommended Management Source |
|---|---|
| VPC, subnet, route table | Terraform/OpenTofu |
| Desired replica count of a Deployment | Kubernetes manifest or Helm |
| Instance count based on load | Autoscaling controller within declared limits |
| Software packages and server configuration files | Ansible or configuration management tool |
| Application artifact version | Deployment pipeline |
| Database schema | Migration tool |
| Passwords and tokens | Secrets manager |
| Production exception approval decisions | Auditable approval workflow |

If an attribute is dynamically controlled by a controller, do not continuously force it back to a static value that conflicts with runtime policy. Code should declare policies or bounds; the controller is responsible for adjusting within allowed limits.

## 9. State, Drift, and Change Control

The declarative approach usually relies on state reconciliation. With Terraform, state records the resources managed by the configuration. State must be protected, stored centrally when working in teams, and locked appropriately to prevent concurrent apply runs from corrupting state data.

Drift occurs when actual resources differ from the configuration or state expected by the tool. It can be caused by manual operator edits, changes from other tools, or runtime controllers modifying resources. When drift is detected, identify the root cause and owner before applying a remediation plan.

The imperative approach can also detect drift, but the author must add steps to read state and compare values. For example, a script can query an API to inspect the current security group, compare it against an approved source list, and apply updates only when needed. If the check step is skipped, the script may reapply changes unsuitable for the actual state.

A safe CI/CD workflow should include:

1. Syntax checking, formatting, validation, and module testing.
2. Policy checks and secret scanning.
3. Generating a plan or diff report tied to the exact commit.
4. Reviewing create, update, replace, and delete operations.
5. Requiring approvals commensurate with risk level.
6. Applying with an appropriate state backend, permissions, and locking.
7. Checking readiness and post-deployment results.
8. Recording the commit, approver, check outputs, and actual state.

For imperative scripts, add step-by-step logging, explicit exit codes, timeouts, bounded retries, and checkpoints if the workflow is long-running. Retrying is safe only when the operation is repeatable or a mechanism already exists to recognize completed steps. Do not automatically retry a command that could create duplicate data, submit transactions, or delete data without understanding its impact.

## 10. Common Mistakes

**Assuming declarative means no execution order.** Declarative tools still must execute operations in an order. That order is usually inferred from a dependency graph and may run in parallel for independent parts. If declarations omit dependencies, the tool may not know one resource needs to wait for another.

**Assuming a script is always safe to run multiple times.** Commands that create resources, append configuration lines, run migrations, or send requests can repeat side effects. You must check state, store checkpoints, or use tools with idempotent mechanisms.

**Using the imperative approach for all long-lived resources.** Sequences of commands creating networks, virtual machines, and access permissions become difficult to track as environments evolve over time. If a declarative tool can manage the resource lifecycle, describe the desired state and use plans for review.

**Using the declarative approach for business workflows that need checkpoints.** Data migrations or traffic cutovers may require verification after each step. A single state declaration does not necessarily express the entire transition process. Use specialized tools or orchestration workflows.

**Failing to manage state and execution permissions.** State can contain sensitive data and must be protected. Overly broad permissions on scripts or pipelines can also cause unintended impacts. Apply least privilege and separate plan permissions from apply permissions when appropriate.

**Allowing multiple tools to own the same attribute simultaneously.** When Terraform, bootstrap scripts, and configuration tools all modify the same attribute, drift and overwrites become hard to resolve. Define a single authoritative source and establish handoff rules between steps.

## 11. Summary

Declarative describes the final state infrastructure needs to achieve; the tool determines the actions to converge toward that state. Imperative describes the steps to execute; the author controls order, conditions, and result handling.

Use the declarative approach for resources and configurations with clear target states that need to be reproduced, audited, and kept consistent. Use the imperative approach for bootstrapping, orchestration, migrations, and specialized tasks requiring sequence control. In many systems, both are combined: declarative manages long-lived state, while imperative workflows orchestrate deployment and operational steps.

Whichever approach you choose, verify repeatability, manage dependencies, protect state and secrets, track drift, review impacts, and prepare recovery plans. That is the foundation for making environments reproducible and changes safe with IaC.
