# Control Node, Managed Node Architecture, and the Remote Control Model in Ansible

Ansible is an infrastructure configuration automation tool built on a model of **controlling many target machines from a single execution point**. Operators describe the desired state using inventory, playbooks, modules, and variables; Ansible connects to each matching machine, executes tasks, and returns results. In most cases, managed machines **do not need a persistent Ansible agent installed**.

This lesson belongs to module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`, aimed at mastering configuration automation with inventory, connections, playbooks, modules, Jinja2, roles, collections, Ansible Vault, and pre-deployment change validation. The focus here is understanding **which component runs where, where data and commands travel, and what conditions must be met for remote control**.

## 1. Three Foundational Concepts

| Component | Nature | Primary responsibilities |
| --- | --- | --- |
| **Control node** | Machine or environment running Ansible—for example, a Linux machine, admin workstation, CI runner, or Execution Environment container | Reads inventory and playbooks; processes variables, templates, and plugins; selects target machines; establishes connections; orchestrates tasks; collects results |
| **Managed node** | Linux/Unix server, Windows host, network device, or other target system | Allows Ansible to connect using an appropriate protocol and apply changes within granted permissions |
| **Inventory** | Data source describing target machines and host groups, typically in INI, YAML, or dynamic inventory plugins | Maps logical names to addresses, groups, and connection variables; helps playbooks select the right set of machines |

**An inventory does not have to be a separate server.** It is input processed by Ansible on the control node. An inventory can be a file in Git, data fetched from a cloud platform, or data aggregated by a plugin.

In a typical deployment, Ansible is installed on the **control node**. Managed nodes do not need to run `ansible-playbook`, do not need to download playbooks themselves, and do not need to maintain an Ansible daemon to receive commands.

### Overall Diagram

```mermaid
flowchart TB
    source["Configuration source<br/>inventory, playbooks, roles, collections,<br/>variables, and protected secret data"]
    control["CONTROL NODE<br/>ansible-core, Python, connection plugins,<br/>Jinja2, orchestrator, and CLI"]
    linux["MANAGED NODE<br/>Linux / Unix"]
    windows["MANAGED NODE<br/>Windows"]
    network["MANAGED NODE<br/>Router / switch / network device"]

    source -->|"Reads and builds execution plan"| control
    control -->|"SSH"| linux
    control -->|"WinRM / PSRP"| windows
    control -->|"network_cli / httpapi / netconf"| network
    linux -.->|"Results and status"| control
    windows -.->|"Results and status"| control
    network -.->|"Results and status"| control
```

The arrows represent **logical control flow**; connections are established according to each host's and plugin's configuration. Not every type of managed node executes modules via the same mechanism.

## 2. What Does the Control Node Actually Do?

The control node is where operators run commands such as `ansible`, `ansible-playbook`, `ansible-inventory`, and `ansible-vault`. It typically handles:

1. **Loading configuration and selecting target machines:** reads `ansible.cfg`, inventory, and host patterns in `hosts:`; merges variables from inventory, playbooks, and valid sources.
2. **Preparing tasks:** reads playbooks/roles/collections, resolves Jinja2 expressions, and determines which module or action plugin is called along with parameters for each host.
3. **Opening connections:** selects a connection plugin based on `ansible_connection` and host settings; authenticates via SSH keys, Kerberos, WinRM credentials, or other supported mechanisms.
4. **Distributing work:** uses parallel worker processes (forks), controls task ordering, evaluates conditions, triggers handlers, and limits the number of hosts deployed to at once.
5. **Collecting feedback:** receives success/failure data, `changed` statuses, facts, or `register` values; prints the recap and returns an exit code to the calling system.

**Plugins** such as inventory, connection, lookup, filter, and callback typically run on the control node. Many Linux **modules** are temporarily transferred to the target machine and executed there, whereas certain action plugins or specialized modules (especially in network device automation) handle their work on the control node. Therefore, saying "all Ansible code runs on the target machine" is inaccurate.

The control node does not have to be a fixed server. You can use a personal machine for learning, a CI/CD runner for deployments, or an Execution Environment containing Ansible and required libraries. When using multiple control nodes, you must coordinate inventory sources, content versions, access permissions, and run scheduling to avoid conflicts.

## 3. What Does a Managed Node Need?

A managed node only needs to meet the requirements **of the connection protocol and the modules that will be used**. This is an important point when designing a system that simultaneously manages Linux, Windows, and network devices.

| Managed node type | Common protocol | Typical requirements | Notes |
| --- | --- | --- | --- |
| **Linux/Unix** | SSH (`ansible.builtin.ssh`) | Login account, SSH server, appropriate permissions; compatible Python for most Python modules | Some bootstrap tasks can use `raw` before Python is present |
| **Windows** | WinRM or PSRP | Configured Windows remoting, appropriate account and authentication mechanism; required PowerShell environment | Typically uses Windows modules, e.g., from the `ansible.windows` collection; do not assume Windows machines need Python like Linux |
| **Network device** | `network_cli`, `httpapi`, `netconf`, or collection-provided connection | Network CLI/API enabled, configuration privileges, and vendor-appropriate collection | Network modules or plugins may run their logic on the control node; Python is not required on routers/switches |
| **The control node itself** | `local` | Ansible installed and local command permissions | Can execute tasks with `hosts: localhost` and `connection: local` |

**No agent installed** does not mean "no preparation needed on the target machine": there must be network routing, management services, authentication, authorization, and the module's runtime if required by the module. Specifically, the control node normally requires a Unix-like operating system with Python and a compatible `ansible-core` version; running directly on Windows is not a supported control node platform under standard installation, though WSL can be used.

For Linux, depending on system policy, the SSH account may only have unprivileged user permissions; tasks requiring privileged operations use `become: true` (typically via `sudo`). Clearly distinguish between **successful connection** and **sufficient privileges to modify configuration**.

## 4. The Remote Control Model: Push, Agentless, and On-Demand Connections

In the common Ansible model, the control node **actively pushes tasks** to managed nodes:

1. An operator or pipeline requests a playbook run on the control node.
2. Ansible identifies matching hosts in the inventory.
3. For each host to process, Ansible opens or reuses a management connection from the control node to the host.
4. Ansible executes the module or calls the API/CLI through the appropriate plugin.
5. The managed node returns results; Ansible evaluates status, proceeds to the next task, or handles errors.

For many Linux modules, Ansible prepares module code and parameters, transfers them to the managed node over SSH, executes them with Python, reads the output, and cleans up temporary artifacts when appropriate. For Windows, Ansible communicates via Windows remoting and uses Windows-compatible mechanisms/modules. For network devices, many operations are sent via commands or APIs rather than transferring Python to the device.

**Agentless** means most systems do not have to maintain a dedicated Ansible service on each machine waiting for commands. Built-in services such as SSH server or WinRM must still be running. `ansible-pull` is an exceptional model where the target machine actively fetches content and runs Ansible locally; this is not the standard `ansible-playbook` push workflow.

### Execution Boundaries to Remember

| Work item | Where it typically happens |
| --- | --- |
| Reading playbook files, inventory, roles, and selecting hosts | Control node |
| Data lookups, evaluating many Jinja2 expressions, and rendering `template` sources | Control node |
| Reading source files for `copy` | Control node; content is transferred to the target |
| Writing config files, installing packages, controlling services on Linux | Managed node, via remotely executed modules |
| Calling management APIs of network devices | Depends on connection/plugin/module; often includes logic running on the control node |
| Executing tasks with `delegate_to: localhost` or `connection: local` | Control node, if localhost is the machine running Ansible |

Consult the documentation for each module when you need to know its exact runtime, permissions, Python/PowerShell requirements, and `check mode` support.

## 5. Example: One Control Node Configuring Two Web Servers

Suppose there is one management machine with Ansible installed, two Ubuntu machines with an SSH server, compatible Python, a `deploy` account with `sudo` privileges, and open network connectivity. The two IP addresses below belong to the documentation example range; replace them with real environment addresses.

**File `inventory.ini`** on the control node:

```ini
[web]
web01 ansible_host=192.0.2.11 ansible_user=deploy
web02 ansible_host=192.0.2.12 ansible_user=deploy

[web:vars]
ansible_connection=ssh
```

Here, `web01` and `web02` are **inventory names**, `ansible_host` is the actual address used for connection, and `web` is a logical group. When a playbook targets `hosts: web`, Ansible targets both hosts. The `ansible_user` variable specifies the SSH login account; SSH keys should be managed outside the inventory file, such as via an SSH agent or controlled SSH configuration.

**File `site.yml`** also on the control node:

```yaml
---
- name: Install and maintain Nginx on Ubuntu hosts
  hosts: web
  become: true
  tasks:
    - name: Ensure Nginx package is installed
      ansible.builtin.apt:
        name: nginx
        state: present
        update_cache: true

    - name: Ensure Nginx service is running and enabled at boot
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true
```

Tracing the task path:

1. The control node reads the inventory and selects the `web` group.
2. The control node authenticates via SSH to `web01` and `web02`; uses `become` for operations requiring administrative privileges.
3. On each Ubuntu machine, `ansible.builtin.apt` ensures the `nginx` package is installed, and then `ansible.builtin.service` ensures the service is running and enabled at boot.
4. Each host returns per-task results. When the system is already in the desired state, re-running typically returns `ok` without changes; that is the **idempotence** aimed for by desired-state modules.

> The example uses `apt`, so it is intended for Debian/Ubuntu. For other operating systems, choose the appropriate module and package manager. Ansible does not automatically guarantee that arbitrary commands are idempotent.

### Observe Before Making Changes

Run the following commands **on the control node** after substituting the proper addresses, SSH keys, permissions, and content:

```bash
# View groups and members according to the inventory
ansible-inventory -i inventory.ini --graph

# Verify Ansible can connect and run a Python module on each host
ansible -i inventory.ini web -m ansible.builtin.ping

# Check playbook syntax without deploying
ansible-playbook -i inventory.ini site.yml --syntax-check

# Simulate changes and view diffs when modules support it
ansible-playbook -i inventory.ini site.yml --check --diff

# Apply for real on one host in the group first
ansible-playbook -i inventory.ini site.yml --limit web01
```

`ansible.builtin.ping` **does not send an ICMP ping** like the OS command; it tests Ansible's ability to connect, execute a Python module, and receive response data. If a host lacks compatible Python, this check can fail even if SSH works. Conversely, `--syntax-check` only checks structure and does not prove that connections or actual tasks will succeed.

`--check` is a change-prediction mode based on each module's level of support, not a guaranteed replica of a real deployment. `--diff` may display sensitive configuration content; only enable it in sufficiently secure environments and logging channels.

## 6. Scaling From Two Machines to Hundreds of Machines

Ansible can operate on many hosts in a single invocation. Under the default execution strategy, tasks are processed in play order while multiple hosts can run the same task stage in parallel depending on **forks** and other limits.

- **`forks`:** controls the number of parallel worker processes from the control node; setting it too high can overload the control node, network, or target management services.
- **`serial`:** splits the host set into batches, useful for rolling updates so the entire cluster is not modified at once.
- **`--limit`:** narrows the host scope of a single run, such as only `web01` or a test group.
- **`strategy`:** affects how Ansible advances through tasks across hosts; the default strategy is typically `linear`.

For example, adding `serial: 1` to the play when updating two web servers causes each batch to contain only one host. This reduces simultaneous impact, though you still need health checks and dedicated recovery mechanisms if the application requires high availability.

The control node must have network access **to all managed nodes in the run scope**; managed nodes typically do not need direct connectivity to one another for Ansible to run independent tasks. In segmented networks, you can use a bastion/jump host configured in SSH or position runners appropriately. A large number of hosts increases demands on inventory management, credentials, connection speed, and result observability.

## 7. Access and Security Architecture

Because the control node can affect many systems, it is a sensitive component in terms of administrative privileges. At a minimum, design for:

1. **Identity and authentication:** use service accounts/SSH keys or equivalent administrative mechanisms; never hardcode passwords or private keys in playbooks, inventory, or repositories.
2. **Least privilege:** the connecting account should have only necessary permissions; use `become` for tasks requiring privilege escalation, with approved `sudo` rules or equivalent policies.
3. **Target host verification:** maintain SSH host key checking and manage `known_hosts` to reduce the risk of misconnection or spoofing.
4. **Secret management:** encrypt sensitive data stored at rest using Ansible Vault or integrate a secret management system. Vault protects data at rest; you still must control access during decryption, transit, and logging. Use `no_log: true` for tasks with data that must be masked.
5. **Change control:** manage playbooks, inventory, and roles with version control, review before running; use `--check`, `--diff`, canary runs with `--limit`, and monitor recaps/logs appropriately.

An SSH account being able to log in does not mean it has permission to edit `/etc` or manage services. Conversely, overly broad `sudo` privileges across hundreds of machines mean a playbook bug can cause widespread impact. Protecting the control node and privilege boundaries is part of the architecture, not just an installation step.

## 8. Reading Results and Isolating Errors

An `ansible-playbook` run typically produces a per-host recap with metrics such as `ok`, `changed`, `unreachable`, and `failed`:

| Symptom | Interpretation | First check |
| --- | --- | --- |
| `UNREACHABLE` | Could not establish control channel to the host | Inventory/address/DNS, network route, SSH/WinRM port, account, SSH host key, or credentials |
| `FAILED` | Attempted to run the task, but the task failed | `become` privileges, Python/runtime, missing module/collection, invalid parameters, package manager or service error |
| `CHANGED` | Module reported applying a change | Verify whether the change matches the desired state and meets deployment criteria |
| `OK` (no change) | Task succeeded and reported no changes | With desired-state modules, usually means state already meets requirements; still check application functionality if needed |

**Example distinction:** SSH from the control node to `web01` connects, but `ansible.builtin.ping` reports a Python error—that is a **module execution capability** issue; whereas a timeout on the SSH port is a **connectivity** issue. Fixing issues at the right layer is faster than editing the playbook at random.

## 9. Common Misconceptions

**"Every managed node must have Ansible installed."** Not true in the standard push model. Install Ansible on the control node; target machines provide the management protocol and dependencies required by modules.

**"If SSH works, any module can run."** False. The connection protocol, module runtime, and OS permissions are independent conditions. Many Linux modules require compatible Python, and some tasks require `sudo`.

**"Inventory is a fixed list of IPs."** Not necessarily. Inventory contains hostnames, groups, and variables; its source can be dynamic, such as plugins querying cloud platforms.

**"A playbook only runs on one server."** A single play can target many machines via host patterns. Settings like `forks`, `serial`, and `--limit` govern scope and rollout cadence.

**"Re-running a playbook never makes changes."** Only true when each task/module is designed to be idempotent and actual state is already correct. Arbitrary shell commands or event-driven operations may yield different results.

## 10. Knowledge Self-Check

1. A playbook has `hosts: web`, while the inventory contains `web01` and `web02` in group `web`. Which component determines which hosts are selected, and which component establishes the connection?
2. Why might `ansible.builtin.ping` fail on a Linux host even when manual SSH login succeeds?
3. When managing Windows and routers alongside Linux, why can't you assume every managed node needs Python and an SSH connection?
4. If you are about to update 100 web servers, how should you combine `--limit`, `serial`, and `--check` to reduce blast radius?
5. When a module reports `UNREACHABLE`, which check makes more sense: editing the package install task, or checking connectivity and authentication to the host?

**Key takeaway:** the control node holds orchestration logic, the inventory determines the host list and host data, and managed nodes provide where changes are executed. Connection protocols and runtimes differ across Linux, Windows, and network devices; playbooks, roles, collections, Jinja2, and Vault operate within this architecture to automate many machines consistently.

## References

- [Ansible: Getting started](https://docs.ansible.com/projects/ansible/latest/getting_started/index.html) — control node, inventory, and managed node components.
- [Ansible: Basic concepts](https://docs.ansible.com/projects/ansible/latest/network/getting_started/basic_concepts.html) — play, task, module, plugin, role, and collection.
- [Ansible: Installing Ansible](https://docs.ansible.com/projects/ansible/latest/installation_guide/intro_installation.html) — control node and managed node requirements.
- [Ansible: Architecture](https://docs.ansible.com/projects/ansible/latest/dev_guide/overview_architecture.html) — distinguishing modules and plugins in the execution flow.
