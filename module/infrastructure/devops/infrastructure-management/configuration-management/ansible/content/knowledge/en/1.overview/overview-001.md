# What is Ansible and the Configuration Management Problem in DevOps

## Learning Objectives

After this lesson, you will be able to:

- Explain why configuration management becomes a problem as the number of servers, environments, and deployments grows.
- Describe Ansible, its remote control model, and the concepts of `inventory`, `playbook`, `module`, and `task`.
- Distinguish between desired state, **idempotence**, and **configuration drift**.
- Read, check, and run a sample playbook to consistently configure multiple Ubuntu machines.
- Recognize when to combine Ansible with infrastructure provisioning tools, CI/CD, and secret management mechanisms.

## 1. Why Does DevOps Need Configuration Management?

Suppose a team operates 20 web servers across three environments: `dev`, `staging`, and `production`. Each machine needs the appropriate software package versions, correct directories and permissions, services enabled at boot, and environment-specific configuration files. If an engineer SSHs into each machine and runs commands manually, the work may seem simple at first, but problems quickly arise:

| Situation | Consequence of manual operations |
| --- | --- |
| A machine is edited directly to troubleshoot an incident, but the change is not recorded | Machines with the same role have different configurations, making root cause analysis difficult |
| The same package needs to be installed on dozens of machines | Repetitive tasks take time and are prone to omissions or wrong ordering |
| A machine needs to be rebuilt after an incident | Reliance on the operator's memory and notes |
| An update must go through `staging` before reaching `production` | Difficult to prove the exact same steps were applied in each environment |
| Need to know who changed which configuration | Shell history on individual machines lacks approval, testing, and versioning context |

**Configuration management** is the practice of defining, applying, and maintaining the desired configuration state for a system. That state may include software packages, services, users, permissions, configuration files, certificates, and operational parameters. When configuration is described as code, a DevOps team can store it in Git, review changes, re-run it, and reuse it.

Two foundational concepts are:

- **Desired state:** describes *what state* the system should be in, such as "the Nginx package is installed and the service is running."
- **Configuration drift:** the actual state of a machine gradually diverges from the agreed standard—for example, a machine has Nginx stopped or a configuration file edited outside the standard process.

With a mechanism to declare and apply configuration, the same definition can bring multiple machines into a unified state and recover new machines faster.

## 2. What is Ansible?

**Ansible** is an infrastructure automation tool commonly used for **configuration management**, **system provisioning and preparation**, **application deployment**, and **orchestrating multi-step operations**. Users describe work in YAML playbooks; Ansible determines which target machines to act on, connects to them, and executes the appropriate modules.

In typical usage with Linux/Unix:

1. The **Control node** is the machine where Ansible is installed and commands are launched; this can be an engineer's machine or a CI/CD runner.
2. The **Inventory** describes the list of target machines and how they are grouped, such as `webservers` or `databases`.
3. Ansible typically connects to **managed nodes** over **SSH**, executes tasks, and receives results.
4. A playbook groups **tasks** together, and each task typically invokes a **module** such as `ansible.builtin.apt`, `ansible.builtin.copy`, or `ansible.builtin.service`.

Ansible is often called **agentless** because in the common SSH model it does not require a persistent Ansible agent service running on each Linux machine. However, target machines must still meet the requirements of the connection method and modules in use; many Linux modules require Python. For Windows, Ansible can use WinRM or PSRP with appropriate modules, rather than applying the SSH/Linux workflow verbatim.

```mermaid
flowchart LR
    A["Git: playbooks and configuration"] --> B["Control node / CI runner"]
    I["Inventory: host groups and variables"] --> B
    B -->|"SSH"| L1["Linux machine web01"]
    B -->|"SSH"| L2["Linux machine web02"]
    B -->|"WinRM / PSRP"| W["Windows machine"]
    L1 --> R["Result: ok / changed / failed"]
    L2 --> R
    W --> R
```

The diagram illustrates a typical control flow: configuration and inventory are passed into an Ansible run; Ansible connects from the control node, executes tasks on the selected machines, and returns results. By default, Ansible does not run continuously to automatically detect every change on a machine. To inspect or bring machines back to standard periodically, you must actively schedule or trigger the appropriate runs.

## 3. Components to Know Before Writing a Playbook

| Component | Role | Example |
| --- | --- | --- |
| **Inventory** | Lists and groups machines to manage; can be static or fetched dynamically from external systems | Group `webservers` containing `web01`, `web02` |
| **Playbook** | YAML file describing one or more *plays* and the order of tasks | `site.yml` |
| **Play** | Maps a target host group to a list of tasks, variables, and execution privileges | `hosts: webservers` |
| **Task** | A named work step, usually invoking one module | "Ensure Nginx is installed" |
| **Module** | Unit that performs a specific action and returns a result | `ansible.builtin.apt` |
| **Variable / Jinja2** | Parameterizes configuration by host or environment and renders values into content | `{{ inventory_hostname }}` |
| **Role** | Packages tasks, handlers, templates, and variables for reuse | Role `webserver` |
| **Collection** | Distribution package of related Ansible modules, plugins, roles, and content | `ansible.builtin` |
| **Handler** | Task triggered only when another task notifies a change | Restart a service after changing a configuration file |
| **Vault** | Encrypts sensitive data stored alongside an Ansible project | Encrypted variable file containing passwords |

A full name such as `ansible.builtin.copy` is called a **Fully Qualified Collection Name (FQCN)**. Writing explicit FQCNs helps readers identify which module is used and reduces ambiguity when a project uses multiple collections.

A playbook typically has the following structure:

```yaml
---
- name: Describe the goal of the play
  hosts: inventory_group_name
  become: true
  tasks:
    - name: Describe a change
      ansible.builtin.module_name:
        option_name: option_value
```

Here, `hosts` selects machines from the inventory; `become: true` requests privilege escalation (typically via `sudo`) for tasks requiring system-level operations, provided the connecting account has the corresponding permissions. `module_name` is only an illustrative placeholder, not a runnable module.

## 4. Why Does Idempotence Matter?

An operation is **idempotent** when applying it repeatedly under the same conditions does not continue to produce unnecessary changes after the target state has been reached.

For example, on a machine with Nginx already installed:

```yaml
- name: Ensure Nginx package is present
  ansible.builtin.apt:
    name: nginx
    state: present
```

On the first run, the task may install the package and report `changed`. If the package is already present and there are no other related changes, subsequent runs typically report `ok`. The module expresses the **desired state** (`present`) rather than an unconditional sequence of installation commands.

This is beneficial because the same playbook can be used for new machines, long-running machines, and post-incident recovery. However, **not every task is automatically idempotent**: `shell`/`command` invocations, custom scripts, or tasks calling APIs with side effects may produce changes on every run. Idempotence also depends on how a module is used and the actual runtime conditions.

Ansible also distinguishes three common result states:

- `ok`: the task succeeded and reported no changes.
- `changed`: the task succeeded and reported that changes were made.
- `failed`: the task failed; you need to inspect the error message and its impact on subsequent steps.

These metrics help review changes across runs, but they do not replace verifying that the service actually works properly.

## 5. Practice: Configuring Two Ubuntu Web Servers

Scenario: you need two Ubuntu machines with Nginx installed, the service always enabled at boot, and a consistent test page. The example focuses on Ubuntu/Debian machines using the APT package manager; other operating systems will require different modules or parameters.

### 5.1. Preparation

Assume you have:

- A **control node** with Ansible installed that can run `ansible`/`ansible-playbook`.
- Two test Ubuntu machines with illustrative IPs `192.0.2.10` and `192.0.2.11`; replace them with real IPs or DNS names when practicing.
- An SSH account `deploy` on each machine capable of privilege escalation via `sudo` when needed; the machines have Python and access to appropriate APT repositories.

Create a working directory with the following two files:

```text
ansible-demo/
├── inventory.ini
└── site.yml
```

Contents of `inventory.ini`:

```ini
[webservers]
web01 ansible_host=192.0.2.10 ansible_user=deploy
web02 ansible_host=192.0.2.11 ansible_user=deploy
```

`web01` and `web02` are logical names in Ansible; `ansible_host` is the address used to connect. The `webservers` group allows running the same play against both machines. In real projects, inventory can be split by environment or pulled from a cloud/API to reduce manual updates.

Test connectivity and module execution:

```bash
ansible -i inventory.ini webservers -m ansible.builtin.ping
```

**Note:** `ansible.builtin.ping` tests whether Ansible can connect and execute a module; it is not a regular ICMP `ping` command. If it fails, check SSH, access keys, the user, Python on the target machine, and network configuration before running the playbook.

### 5.2. Writing the Playbook

Contents of `site.yml`:

```yaml
---
- name: Configure Ubuntu web servers to sample state
  hosts: webservers
  become: true

  vars:
    page_title: "Test page managed by Ansible"

  tasks:
    - name: Ensure Nginx is installed
      ansible.builtin.apt:
        name: nginx
        state: present
        update_cache: true
        cache_valid_time: 3600

    - name: Create test page independent of the main site
      ansible.builtin.copy:
        dest: /var/www/html/ansible-demo.html
        content: |
          <!doctype html>
          <html lang="en">
          <head>
            <meta charset="utf-8">
            <title>{{ page_title }}</title>
          </head>
          <body>
            <h1>{{ page_title }}</h1>
            <p>Host: {{ inventory_hostname }}</p>
          </body>
          </html>
        owner: root
        group: root
        mode: "0644"

    - name: Ensure Nginx is running and enabled at boot
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true
```

Key points to read in the example:

1. `hosts: webservers` applies the play to both machines in the group.
2. `become: true` uses elevated privileges to install packages, write system files, and manage services.
3. The `apt` module ensures the package is present; `update_cache` refreshes repository metadata when needed, while `cache_valid_time` limits repeated refreshes.
4. The `copy` module writes a file with the expected content. The expressions `{{ page_title }}` and `{{ inventory_hostname }}` are rendered by Jinja2; the hostname will differ on each host.
5. The `service` module ensures the service is started and enabled for the next system boot.

The example uses the filename `ansible-demo.html` for practice without replacing the existing home page. For a real website, virtual host configuration, TLS, access permissions, and application deployment lifecycles must be designed separately.

### 5.3. Preview, Run, and Verify

Run these commands inside the `ansible-demo/` directory:

```bash
# Check playbook syntax
ansible-playbook -i inventory.ini site.yml --syntax-check

# Estimate changes and view file diffs if modules support it
ansible-playbook -i inventory.ini site.yml --check --diff

# Apply actual configuration on the two machines
ansible-playbook -i inventory.ini site.yml

# Run again to verify repeatability
ansible-playbook -i inventory.ini site.yml
```

`--syntax-check` verifies that the playbook can be parsed; it does not confirm that all parameters, permissions, or connections are valid. `--check` tells Ansible to simulate changes on modules that support it; `--diff` shows certain differences, especially for managed files. **Do not treat check mode as an absolute guarantee**: some modules do not support full simulation, and a playbook on a brand-new machine may require resources created by an earlier task that check mode did not actually create.

After a real run, you can verify the service and access `http://<host-address>/ansible-demo.html` in the test network if the HTTP port is allowed. When re-running without changing inputs or system state, tasks managing packages, files, and services will normally report more `ok` than `changed`. This is a preliminary way to observe idempotence.

**On operational safety:** start in a test environment, use an account with appropriate privileges, review `--check --diff`, roll out in small batches, and prepare a recovery plan before applying to production. Check mode does not replace integration testing or a rollback plan.

## 6. From a Small Example to Real-World Infrastructure Management

When scaling up to hundreds of machines, keeping all logic in a single `site.yml` becomes hard to maintain. Ansible provides organizational mechanisms to control complexity:

| Need | How Ansible typically solves it |
| --- | --- |
| Separating `dev`/`staging`/`production` environments | Inventory, host groups, and group/host variables |
| Sharing configuration while varying ports or paths | Variables and Jinja2 templates |
| Reusing Nginx installation logic across projects | Roles, collections |
| Restarting a service only when configuration changes | `notify` and handlers |
| Avoiding plaintext passwords/tokens in Git | Ansible Vault or integrated secret manager |
| Fetching dynamic machine lists from the cloud | Dynamic inventory or inventory plugins |
| Checking changes before deployment | Git review, lint, tests, `--check`, `--diff`, phased rollouts |
| Having evidence that configuration was applied | Run logs, per-host/task results, pipeline and commit history |

For instance, instead of copying passwords into a playbook, a project can store secret variables encrypted with Ansible Vault and grant controlled decryption access at runtime. Vault protects data **at rest when encrypted**; it does not automatically protect secrets if a user prints values to logs or exposes the decryption key. When using modules or tasks that may output sensitive data, consider log masking mechanisms such as `no_log: true`.

Similarly, `roles` are commonly used to group tasks, templates, files, and handlers around a single responsibility. For example, a `webserver` role can accept `listen_port` and `document_root` variables and apply the same logic across multiple host groups. **Collections** extend the ecosystem of modules and plugins to automate cloud platforms, network devices, containers, and other platforms.

In practice, Ansible is often integrated into a pipeline:

```mermaid
flowchart LR
    A["Propose changes in Git"] --> B["Review and checks"]
    B --> C["Run on staging"]
    C --> D["Evaluate results"]
    D --> E["Controlled run on production"]
    E --> F["Collect logs and reconcile state"]
```

This workflow connects the *configuration definition*, the *approver*, the *run*, and the *result*. Operational quality also depends on testing, access control, monitoring, and failure response procedures; a playbook alone does not provide all those guarantees.

## 7. How Does Ansible Differ from Shell Scripts, Terraform, and Deployment Tools?

| Tool / approach | Primary strength | Relationship with Ansible |
| --- | --- | --- |
| **Shell script** | Convenient for short command sequences, quick checks, ad-hoc operations | Ansible adds inventory, state-based modules, and per-host reporting; scripts remain useful when no module fits |
| **Terraform / OpenTofu** | Declaring, creating, and managing the lifecycle of infrastructure resources such as VMs, networks, cloud services | Commonly used to provision resources; Ansible can configure the OS and services once machines are ready |
| **CI/CD** | Triggering, testing, approving, and recording release steps | Can invoke Ansible as a deployment or operational step |
| **Kubernetes** | Orchestrating container workloads and reconciling desired state in a cluster | Suited for container workloads; Ansible can assist with preparing machines, supporting configs, or related API operations |

The boundaries are not absolute: Ansible has modules for working with cloud platforms and Kubernetes; Terraform also has configuration integration mechanisms. Division of responsibilities should be based on the resources to manage, state characteristics, change control capabilities, and the operations team's expertise.

## 8. Common Limitations and Misconceptions

**"Having YAML means the system stays continuously synchronized."** False. Ansible generally acts when invoked. If someone modifies configuration after a run, the drift persists until the next check or apply run. You need to define run schedules, alerts, and direct machine modification permissions.

**"Every task is safe to re-run."** False. Tasks using state-based modules such as `apt`, `copy`, and `service` are generally easier to repeat safely than arbitrary shell commands. When a command is unavoidable, you must define its execution conditions, `changed` reporting, and error handling yourself.

**"If `--check` passes, production is guaranteed to be safe."** False. Check mode has limitations; network issues, privileges, packages, dependency ordering, and application impact may still appear only during a real run. Test in staging with monitoring and a recovery plan.

**"Agentless means there are no requirements on the target machine."** False. There must be network connectivity, authentication, permissions, and the runtime or plugins required by the modules; on many Linux machines, Python is still required.

**"All configuration should be written directly inside the playbook."** Not recommended. Environment-specific variables, templates, roles, and secret stores help avoid duplication, reduce exposure risk, and make reviews easier. At the same time, critical values such as file permissions should be declared explicitly to avoid depending on defaults that vary across machines.

## 9. Self-Check Exercises

1. Why can editing `/etc/nginx/` directly on a production machine cause *configuration drift*? What does the operations team need to do so that change is preserved and reproducible?
2. If `web01` already has Nginx installed while `web02` does not, what status might the `ansible.builtin.apt` task with `state: present` return on each machine? Why?
3. In the example playbook, if you want to change the message on the test page, which line should you edit? When re-running, which task is likely to report `changed`?
4. Why is it important to distinguish `--syntax-check`, `--check --diff`, and an actual run? What does each check miss?
5. If 100 new machines are added from the cloud, how would you change inventory management and the role of the pipeline to avoid manual work?

**Reference answers:** (1) Changes outside the standard definition cannot be reproduced; the configuration managed in Git must be updated and deployed through the standard workflow. (2) `web01` typically returns `ok` and `web02` typically returns `changed`, assuming no errors or other changes. (3) Edit the `page_title` variable; the `copy` task may report `changed`. (4) They check YAML parsing, a partial simulation of changes, and actual application respectively; all three are needed depending on the situation. (5) Consider dynamic inventory, host groups, reusable roles, and phased rollout workflows.

## Conclusion

Ansible turns repetitive configuration tasks into definitions that are readable, testable, version-controlled, and executable across many machines. Its core value in DevOps is helping teams describe the **desired state**, reduce **configuration drift**, apply changes consistently, and produce data for post-deployment verification. From this foundation, you can go deeper into inventory, connections, playbooks, modules, Jinja2 variables, roles, collections, Ansible Vault, and change-control workflows before operating at large scale.
