# Distinguishing Ansible from Shell Scripts, Terraform, and Container Orchestrators

## 1. Why Distinguish Between Tools?

When deploying an application across dozens or hundreds of machines, operations teams typically have to solve several different tasks: provisioning servers and networks, installing software packages, writing configuration files, starting services, deploying application versions, and keeping application replicas running. These tasks are related, yet they address different problems.

**Ansible** focuses on configuration automation and infrastructure operational tasks. With *inventory*, *playbooks*, *modules*, and variables combinable with Jinja2, Ansible helps manage many machines via a repeatable workflow. *Roles* and *collections* enable content reuse; Ansible Vault helps encrypt sensitive data at rest. Ansible also supports previewing part of the intended changes before a real run.

To decide when to use Ansible, compare it with three common tool categories:

- **Shell script**: executes a sequence of commands controlled by the author.
- **Terraform**: declares and manages the lifecycle of infrastructure resources through providers and state.
- **Container orchestration tools**, typically Kubernetes: schedules, deploys, and continuously reconciles container workload state inside a cluster.

The goal of this lesson is to identify the right scope for each tool, understand the difference between *running a one-off task* and *maintaining desired state*, and know how to combine them in a real system.

## 2. Four Tools Solving Four Layers of Work

Suppose you need to operate a web service with three replicas running on virtual machines in a cloud environment:

1. **Provisioning infrastructure**: creating virtual machines, subnets, security groups, load balancers. Terraform typically fits this layer.
2. **Configuring machines**: installing packages, creating service accounts, setting OS configuration, configuring software, and handling maintenance tasks. This is Ansible's strength.
3. **Executing small operations**: checking logs, running an administrative command, or executing a short, well-scoped script. A shell script is often the fastest choice.
4. **Operating containers**: distributing application replicas across nodes, monitoring Pods, recreating failed replicas, and rolling out new versions. Kubernetes typically handles this.

These boundaries reflect **primary responsibility**, not rigid technical limits. Ansible has modules that call cloud APIs, Terraform has providers that manage certain Kubernetes resources, and Ansible can deploy Kubernetes objects. Just because a tool *can* perform a task does not mean it is always the *best* tool to own that task's lifecycle.

| Criterion | Shell script | Ansible | Terraform | Kubernetes (example of container orchestration) |
|---|---|---|---|---|
| Primary problem | Automating command execution and system operations | Configuring machines, apps, multi-target operational tasks | Provisioning, modifying, and destroying infrastructure resources | Deploying and maintaining container workloads in a cluster |
| Typical inputs | `.sh` files, environment variables, arguments | Inventory, YAML playbooks, roles, variables, modules | HCL configs, providers, state | YAML manifests, API server, controllers |
| How work is described | Usually sequential steps | Tasks using modules and desired state; also supports running commands | Declaring resources and desired attributes | Declaring desired workload state |
| State tracking | Implemented manually by script author if needed | Checks target state at execution; normally does not use a centralized Terraform-style state | Stores state mapping configuration to real resources | Stores object state in control plane; controllers continuously reconcile |
| When is drift detected? | When the script runs a corresponding check step | When re-running a playbook or triggered by another system | When running plan/apply and refreshing state per provider capabilities | Continuously via controllers' reconciliation loops |
| Common interaction method | Shell on the executing machine | SSH/WinRM, API, or plugin-specific connections | Cloud/service APIs via providers | Kubernetes API and control plane components |
| Example | Filtering logs and generating a report | Ensuring Nginx is installed, configured, and enabled on 200 machines | Creating 200 VMs and configuring their networking | Maintaining three Pods of a Deployment |

**Key distinction:** *declaring desired state* and *continuously maintaining that state* are not the same property. Ansible can describe the desired state of a package, yet typically must be re-run to detect drift. Terraform compares configuration and state during plan/apply. Kubernetes has controllers that actively reconcile workload state while the cluster runs.

## 3. Ansible and Shell Scripts: From Command Sequences to Structured Configuration Management

### 3.1. Where Do Shell Scripts Shine?

A Bash script can install Nginx on an Ubuntu or Debian machine:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

sudo apt-get update
sudo apt-get install -y nginx
sudo systemctl enable --now nginx
~~~

This script is easy to read, easy to run, and useful for a single machine or a short task. Some commands inside it, such as `apt-get install`, already avoid reinstalling packages unnecessarily. Therefore, it is **incorrect** to say every shell script lacks safe repeatability (*idempotence*).

However, when needing to run across 200 machines with varying operating systems, configuration variables, and access permissions, the script author must usually handle host loops, connections, per-host failures, pre/post conditions, host grouping, and result reporting manually. Operations such as appending a line with `>>` can also create duplicate entries on re-runs without explicit checks.

### 3.2. How Does Ansible Express the Same Goal?

Create an inventory (e.g., `inventory.ini`):

~~~ini
[web]
web-01.example.internal
web-02.example.internal
~~~

Playbook (e.g., `site.yml`):

~~~yaml
---
- name: Ensure web hosts have Nginx
  hosts: web
  become: true
  tasks:
    - name: Install Nginx
      ansible.builtin.apt:
        name: nginx
        state: present
        update_cache: true
        cache_valid_time: 3600

    - name: Enable service and ensure Nginx is running
      ansible.builtin.service:
        name: nginx
        enabled: true
        state: started
~~~

Command to run:

~~~bash
ansible-playbook -i inventory.ini site.yml
~~~

The example assumes target machines run Ubuntu/Debian, Ansible can connect to them, and the control account can escalate to `root` via `become`. In practice, SSH/WinRM details, authentication, and target OS dependencies must be configured.

Here, `state: present` requires the package to exist; `state: started` requires the service to be running; `enabled: true` requires starting at boot. On re-runs, modules check current state and normally report `changed` only when action is actually needed. Ansible reports results per host and per task, making it easy to locate where configuration failed.

This yields three practical benefits:

- **Target group management**: inventory defines hosts, host groups, and corresponding variables.
- **Reuse and organization**: playbooks separate into tasks, handlers, and roles; collections package modules and plugins.
- **Conditional configuration**: variables and Jinja2 templates let a single definition serve multiple environments while controlling differences.

Ansible does not automatically make every task idempotent. If you use `ansible.builtin.shell` or `ansible.builtin.command` to run commands with side effects, the author must still control run conditions—for instance with `creates`, `removes`, `changed_when`, or switching to a dedicated module. Even modules supporting check mode have limits; you cannot assume every task simulates changes accurately in all cases.

### 3.3. Which Tool to Choose?

Use a shell script for small, narrowly scoped tasks where direct CLI tools or an already-verified script fit best. Use Ansible when you need consistent configuration across many hosts, access management, environment grouping, reusable logic, visibility into which targets changed, and a repeatable run workflow.

Within Ansible, you can still invoke scripts when needed. When doing so, the script is **one step in the configuration management workflow**, and that step itself must still be designed to be safe to re-run.

## 4. Ansible and Terraform: Machine Configuration or Infrastructure Lifecycle Management?

Terraform is an Infrastructure as Code tool commonly used to declare resources such as VMs, VPCs, networks, load balancers, service accounts, and API-managed resources. Abbreviated example:

~~~hcl
resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.micro"

  tags = {
    Name = "web-01"
  }
}
~~~

This is only an illustrative snippet; a working configuration still requires providers, region, the `ami_id` variable, credentials, and appropriate networking settings. Terraform uses providers to interact with APIs, creates a change plan via `terraform plan`, and applies it with `terraform apply`. It maintains **state** to map declared resources to managed real resources. State must be stored and protected carefully because it can contain sensitive data.

Ansible does not require a central Terraform-style state file for standard configuration modules. At runtime, it inspects state on the target machine or service and performs the needed work. Consequently:

| Requirement | Typically suitable choice | Reason |
|---|---|---|
| Creating new VMs, subnets, security groups | Terraform | Manages resource lifecycles and dependencies via APIs |
| Installing Nginx, configuring SSH, creating accounts on existing VMs | Ansible | Manages OS and service state inside the machine |
| Changing VM count according to infrastructure config | Terraform | Plans resource creation/deletion/replacement based on config and state |
| Updating config files and restarting a service across many hosts | Ansible | Per-host configuration tasks, using handlers to restart only when needed |
| A single diagnostic operation | Shell | Low setup overhead, easy to observe the exact command run |

**Combined example:** Terraform creates machines, networks, and access addresses; Terraform outputs or dynamic inventory help Ansible discover the new machines; Ansible installs packages, deploys configuration templates, and starts the application. Both tools appear in the same pipeline but have clear **resource ownership** to avoid having two tools overwrite each other's settings.

Do not interpret "Terraform only creates VMs" or "Ansible cannot create cloud resources" strictly. Ansible has collections/modules for cloud services; Terraform has providers managing many objects beyond VMs, including Kubernetes. The choice depends on the resources to manage, lifecycle tracking needs, pre-change review capabilities, and operational handoff patterns.

**Note on drift:** Terraform can detect differences between configuration, state, and actual resources during plan/refresh depending on the provider; it does not monitor and self-heal continuously by default. Nor does Ansible automatically fix a machine edited manually until the next playbook run.

## 5. Ansible and Container Orchestrators: Hosts vs. Workloads

A **container runtime** such as Docker Engine runs containers on a machine. Docker Compose describes and runs multiple containers, networks, and volumes for an application, typically on a single host. **Kubernetes** is a cluster orchestrator: operators declare workloads via the API, the scheduler chooses suitable nodes, and controllers monitor and reconcile the declared replica count and state.

Example Kubernetes Deployment:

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

The manifest requests three Pod replicas running containers from a declared image. If a Pod is lost, Kubernetes' controller attempts to create a replacement Pod to converge toward the desired state. Achieving all three replicas still depends on node resources, image access permissions, and cluster health. In production, pin images with immutable versions or digests to control releases precisely.

This differs from an Ansible playbook: if a playbook ensured Nginx was running on a VM and the service later stops, Ansible normally **does not automatically detect and restart it** until the next run or another monitoring/orchestration system triggers the task. Conversely, Kubernetes does not replace configuring every underlying physical machine or VM; operations teams still need tools to manage nodes, OS configuration, patches, and systems outside the cluster.

| Situation | Ansible | Kubernetes |
|---|---|---|
| Installing system tools on VMs | Very well suited when hosts are in management scope | Not the primary job of a Deployment |
| Distributing three container app replicas across multiple nodes | Can interact via modules/APIs, but does not natively provide a cluster reconciliation loop | Core feature |
| Recovering a workload replica after a Pod fails | Only when a playbook or other mechanism is triggered | Controller actively handles according to desired state |
| Configuring accounts, SSH, packages on non-Kubernetes machines | Well suited | Outside primary scope |
| Updating a Deployment | Can invoke Kubernetes API via an appropriate collection | Accepts changes and reconciles rollout per manifest |

**Do not equate containers with container orchestration.** A Dockerfile describes how to build an image; Docker Engine runs containers; Compose organizes multi-container apps within a specific scope; Kubernetes manages workloads across a cluster. They serve different layers of responsibility.

## 6. Coordinating Tools in a Deployment Workflow

A practical workflow might be divided as follows:

~~~mermaid
flowchart TD
    A["Declare networks, VMs, and cloud resources<br/>Terraform"] --> B["Configure OS, accounts, packages<br/>Ansible"]
    B --> C["Prepare nodes or application runtime platform"]
    D["Build, test, and publish images<br/>CI/CD + container tooling"] --> E["Update workload declarations"]
    C --> E
    E --> F["Kubernetes reconciles Pods<br/>and rolls out new version"]
    G["Small shell scripts: checks, data processing,<br/>auxiliary tasks"] -.-> B
    G -.-> D
~~~

This is a **reference** architecture, not a mandatory sequence. For example, if an application runs directly on VMs, Ansible can deploy configurations and services without Kubernetes. If the cloud provides a managed Kubernetes service, Terraform can manage cluster resources while Ansible only participates in host-side or other operational tasks.

To prevent tools from competing over the same attribute, define the **canonical configuration source** and **responsible tool** for each resource group. For instance: Terraform manages VMs; Ansible manages packages and files on VMs; Kubernetes manages application replica counts and rollouts. If an attribute is modified from multiple places simultaneously, a later run may revert an earlier change.

## 7. Validating Changes and Safe Operations

A practical difference lies in how impact is previewed:

| Tool | Reference command/capability | What to understand accurately |
|---|---|---|
| Shell/Bash | `bash -n script.sh` | Checks syntax; does **not** simulate script side effects |
| Ansible | `ansible-playbook -i inventory.ini site.yml --syntax-check` | Checks playbook syntax, does not verify real config will succeed |
| Ansible | `ansible-playbook -i inventory.ini site.yml --check --diff --limit staging` | Estimates changes on the staging group; check/diff support depends on modules and tasks |
| Terraform | `terraform plan` | Shows planned actions for resources managed by config/state/providers; carefully review replace/destroy operations |
| Kubernetes | `kubectl diff -f deployment.yaml` and `kubectl apply --dry-run=server -f deployment.yaml` | Compares/validates resources via API; does not guarantee all runtime scenarios will succeed |

When managing secrets, Ansible Vault encrypts data in stored files or variables, but **does not automatically prevent** secrets from appearing in task logs. Enforce appropriate permissions, avoid printing secrets in output, and consider `no_log: true` for sensitive tasks. Similarly, Terraform state and Kubernetes credentials must be protected, access-controlled, and handled per system policies.

For broad changes, test against a staging group or a small subset of hosts, verify results, then expand scope. With Ansible specifically, use `--limit` to restrict targets, separate inventories per environment, and use handlers so services restart only when configuration changes actually occur.

## 8. Choosing by Scenario

**Scenario A:** Every morning you need to summarize disk usage from logs on one machine. A short script with a schedule and clear error reporting is usually enough. If you must collect across hundreds of machines with unified inventory and authentication, Ansible can serve as the task orchestration layer.

**Scenario B:** An enterprise has 150 VMs needing consistent SSH policy configuration, package patches, and a monitoring service. Ansible fits well because it can group hosts, manage templates/variables, organize roles, and re-run to fix drift.

**Scenario C:** You need to create three subnets, a load balancer, and 20 cloud VMs per environment. Terraform fits because it provides change plans, state, and clear resource lifecycles. Once created, the host list can be handed off to Ansible for configuration.

**Scenario D:** A containerized application must maintain six replicas, replace failed Pods, and roll out new versions across a multi-node cluster. Kubernetes fits for workload state; Ansible can still manage host components outside Kubernetes' reconciliation loop.

**Scenario E:** You need to update Nginx on VMs and then run an HTTP health check command. Ansible can manage the configuration and run the check step; a shell command can be called in the playbook when no dedicated module meets the requirement. Define explicit success conditions and accurate change status, especially if the command is not idempotent.

### Self-Check

1. Why is re-running a playbook with `state: present` generally safer than appending lines to a file with `>>`? Under what circumstances can both approaches still be safe?
2. Terraform created a VM successfully, yet Nginx on the VM stopped. Why won't `terraform plan` necessarily restart Nginx?
3. When a Pod is deleted, how do a Kubernetes controller and an Ansible playbook differ in reaction timing?
4. If you want to create VMs with Terraform and install Nginx with Ansible, where will you get the host list and how will you divide ownership of managed attributes?

**Reference answers:** (1) Modules inspect state before making changes; a shell command can also be safe if it explicitly checks conditions first. (2) Terraform typically manages VM resources via APIs and does not own the Nginx process state inside the VM. (3) Kubernetes continuously reconciles workloads; Ansible generally reacts when a playbook is run. (4) You can use Terraform outputs or dynamic inventory; Terraform owns the VM resources, while Ansible owns OS configuration and services inside the VM.
