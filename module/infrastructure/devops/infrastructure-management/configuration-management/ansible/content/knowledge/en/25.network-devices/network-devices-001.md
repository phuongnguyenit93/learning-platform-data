# Differentiating Network Device Automation from Server Management with Ansible

Ansible can automate both Linux/Windows servers and routers, switches, and firewalls. However, these two target types are managed differently. Servers typically allow running modules on the operating system and modifying individual resources such as software packages, files, or services. Network devices usually expose **specialized control interfaces** such as CLI over SSH, NETCONF, or HTTP API; device configuration may also consist of multiple state layers such as running configuration and startup configuration. A single wrong network command can even sever the very connection that Ansible is using.

This lesson belongs to the **Network Devices** chapter of the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` module. After mastering inventory, connections, playbooks, modules, Jinja2, roles, and collections, you need to understand these differences in order to choose the right connection method, collection, verification mechanism, and change workflow when operating multiple devices.

By the end of this lesson, you will be able to:

- Explain the differences between the task execution model on servers and on network devices.
- Identify when to use `ansible.builtin.ssh`, `ansible.netcommon.network_cli`, `ansible.netcommon.netconf`, or `ansible.netcommon.httpapi`.
- Understand the role of `ansible_network_os`, vendor-specific collections, and specialized modules.
- Distinguish between state gathering, running configuration, saved configuration, and commit/rollback capabilities.
- Write a playbook that safely reads device information and design a configuration change workflow with pre-checks and post-checks.

## 1. Same Ansible, Different Managed Targets

Suppose an organization has 20 application servers, two load balancers, and 10 switches. Ansible can be used for all three groups, but the way modules are selected differs significantly:

| Criterion | Server Management | Network Device Automation |
| --- | --- | --- |
| Typical targets | Linux, Windows, Unix | Routers, switches, firewalls, virtual network appliances |
| Control interface | SSH and on-host modules, WinRM/PSRP for Windows | CLI over SSH, NETCONF, HTTP API, and vendor protocols |
| Where module logic executes | Many modules are transferred to and executed on the managed host | Most network modules run on the controller and communicate with the device via a connection plugin |
| Python requirement on target | Often requires Python for many Linux modules | Many network devices do not have Python installed or do not allow running it; Python is not assumed |
| Managed resources | Packages, users, files, services, processes | Interfaces, VLANs, routing, ACLs, BGP, port states, device configuration |
| Configuration | Files and service/OS state | Command lines, configuration trees, running/startup config, candidate datastore depending on platform |
| Dry-run capability | `--check`, `--diff` depending on module | Heavily dependent on the network module, device type, and configuration transaction capabilities |
| Critical failures | Broken services, misconfigured files, host loses access | Lost routes/SSH, traffic outage across multiple hosts, ACL/port changes affecting the entire network |

The similarity is that Ansible still uses inventory, YAML playbooks, variables, Jinja2, collections, and host/task selection mechanisms. The difference lies in the **control protocol, resource semantics, and blast radius of a change**.

### Execution Diagram

```mermaid
flowchart LR
    C["Ansible controller"] -->|SSH + Python/module| L["Linux Server"]
    C -->|WinRM/PSRP + module| W["Windows Server"]
    C -->|SSH CLI with network_cli| R["Router / Switch CLI"]
    C -->|NETCONF over SSH| N["NETCONF Device"]
    C -->|HTTPS API with httpapi| H["API-enabled Device"]
```

For Linux, the following playbook is typically appropriate:

```yaml
- name: Install package on Linux
  hosts: linux_servers
  become: true
  tasks:
    - name: Install connectivity check tool
      ansible.builtin.package:
        name: curl
        state: present
```

However, running `ansible.builtin.package` against a Cisco IOS switch over a standard SSH CLI makes no sense: a switch is not a Linux host with a package manager that the module can control in that way. You need **network modules** that interact with the network operating system's API/CLI.

## 2. Connections: SSH to a Server Shell vs. SSH to a Device CLI

### 2.1. Standard SSH Connection for Servers

For many Linux hosts, Ansible uses the `ansible.builtin.ssh` connection plugin or the short value `ssh`. The controller opens an SSH connection to the target host, transfers and executes the appropriate OS module, reads the result, and updates the task status.

Inventory example:

```ini
[linux_servers]
app01 ansible_host=192.0.2.10 ansible_user=automation

[linux_servers:vars]
ansible_connection=ansible.builtin.ssh
```

Servers may require Python on the managed node; some modules such as `raw` are exceptions. For Windows, `ansible.windows.win_*` and appropriate connection plugins (WinRM/PSRP) replace the traditional SSH + Python model.

### 2.2. `network_cli`: SSH into a Device CLI

On devices with a router/switch-style CLI, SSH typically opens a **device command-line session** instead of a Unix shell. Ansible must handle prompts, configuration modes, output pagination, privilege levels, and feedback messages from the device.

The `ansible.netcommon.network_cli` plugin provides this mechanism. It is commonly paired with `ansible_network_os` and platform-specific modules, such as `cisco.ios.ios_command` or `cisco.ios.ios_config`.

```yaml
ansible_connection: ansible.netcommon.network_cli
ansible_network_os: cisco.ios.ios
```

`ansible_network_os` tells Ansible which network operating system/terminal plugin to use; **it cannot be arbitrarily replaced with a Linux OS family name** such as `RedHat` or `Debian`. You must specify the value supported by the device's collection.

With network connection plugins, device control typically happens from the controller, and modules do not need to run Python on the router/switch like many Linux modules do. The controller must still have compatible versions of `ansible-core`, Python, and collections.

### 2.3. `netconf`: Structured Configuration Management Model

NETCONF is a network device management protocol that commonly runs over SSH. It uses structured operations and datastores instead of sending arbitrary CLI strings. On supported devices and collections, you can read state, edit candidate/running datastores, validate, or commit.

Inventory example for Junos (only applicable when NETCONF is enabled and configured):

```yaml
ansible_connection: ansible.netcommon.netconf
ansible_network_os: junipernetworks.junos.junos
```

Do not assume that all NETCONF devices support **candidate datastores, confirmed commit, or rollback identically**. Capabilities and configuration transaction workflows depend on the platform. Even when using the same connection plugin, modules and commit operations still need to be chosen from the appropriate collection.

### 2.4. `httpapi`: Device HTTP(S) API

Some devices provide a management API, usually over HTTPS; Ansible can use `ansible.netcommon.httpapi` and the corresponding collection's HTTP API plugin. This differs from the `ansible.builtin.uri` module used to call an arbitrary URL: the HTTPAPI connection plugin manages connection semantics and authentication specific to the network platform.

Devices may require enabling the API, selecting a port, validating TLS certificates, and declaring dedicated connection variables. Do not disable certificate validation in production just to "get it working quickly"; verifying target hosts and credentials is especially critical for network management interfaces.

### Connection Selection Table

| Scenario | Common Connection Plugin | Interaction Method |
| --- | --- | --- |
| Linux over SSH | `ansible.builtin.ssh` | OS modules, shell |
| Windows over WinRM | `ansible.windows.winrm` | Windows/PowerShell modules |
| Cisco IOS CLI over SSH | `ansible.netcommon.network_cli` | `cisco.ios.*` |
| Junos over NETCONF | `ansible.netcommon.netconf` | `junipernetworks.junos.*` |
| Device with a compatible HTTP API | `ansible.netcommon.httpapi` | Vendor-specific modules and HTTP API plugin |

**Choose the connection based on the device and collection**, not because "port 22 is open so let's use Linux SSH."

## 3. Network Inventory: Adding Platform and Privilege Information

A server inventory is often sufficient with `ansible_host`, `ansible_user`, and host groups. For network devices, in addition to the management address, you need to know the **connection plugin, network OS, authentication method, and configuration privileges**.

YAML inventory example for a hypothetical lab switch running Cisco IOS/IOS XE with a compatible CLI:

**`inventory.yml`**

```yaml
---
all:
  children:
    ios_switches:
      hosts:
        sw-lab-01:
          ansible_host: 192.0.2.40
        sw-lab-02:
          ansible_host: 192.0.2.41
      vars:
        ansible_connection: ansible.netcommon.network_cli
        ansible_network_os: cisco.ios.ios
        ansible_user: net_automation
```

Both IP addresses belong to the documentation range. Replace them only with addresses of devices you lawfully manage and are authorized to access; this example does not point to real network devices.

Each variable plays a distinct role:

- `ansible_host`: IP address or DNS name of the management interface.
- `ansible_user`: authorized login identity.
- `ansible_connection`: selects the transport/connection mechanism to the device.
- `ansible_network_os`: selects CLI/OS handling per collection.
- `ansible_password`, `ansible_become_password`: connection/privilege-escalation secrets if required by the device mechanism.
- `ansible_become` and `ansible_become_method`: can be used when entering privileged mode, such as `enable` on IOS; not all devices have a `sudo` concept like Linux.

Never put real passwords in plaintext inventory files or Git. You can use Ansible Vault to encrypt variables, or your automation platform's secret manager. Vault protects secrets **at rest**, while logs, decryption workflows, network channels, and device permissions still need to be controlled.

### Separating Inventory and Permissions by Environment

Lab, staging, and production devices should have separate inventories, administrative identities, and secrets. `--limit` only **selects hosts**—it is not an authorization control: someone with credentials to production devices can still cause changes if the wrong inventory is used. Enforce RBAC, AAA, TACACS+/RADIUS, or device/vendor privilege controls according to your deployment model.

## 4. Network Modules and Collections: Reading State vs. Modifying Configuration

Ansible operations fall into two categories:

1. **Operational/read-only**: viewing OS version, interface status, routing tables, hardware details, and device health.
2. **Configuration/change**: creating VLANs, configuring interfaces, updating ACLs, modifying routes, or saving configuration.

On servers, `ansible.builtin.service` or `ansible.builtin.template` can work across multiple distributions. For network devices, **platform-specific** modules are more important because commands, data models, and commit mechanisms vary.

| Task | Linux Server | Cisco IOS Device Example |
| --- | --- | --- |
| Read system info | `ansible.builtin.setup` | `cisco.ios.ios_facts` |
| Run observational command | `ansible.builtin.command` | `cisco.ios.ios_command` |
| Modify system configuration | `ansible.builtin.template` or resource module | `cisco.ios.ios_config` or network resource module |
| Manage interfaces | OS network files/modules | `cisco.ios.ios_interfaces` |
| Manage VLANs | OS/software dependent | `cisco.ios.ios_vlans` |
| Persist config across reboot | OS config/service mechanism | Device save running → startup workflow, if applicable |

Modules such as `cisco.ios.ios_interfaces` are provided by the **`cisco.ios` collection**. On the controller, you must install the appropriate collections:

```bash
ansible-galaxy collection install ansible.netcommon cisco.ios
```

In real operations, versions should be managed in `collections/requirements.yml`, and exact CI-tested versions should be installed. Most network modules live outside `ansible.builtin`, so `ansible-galaxy collection install` is an essential preparation step.

### Gathering Facts on Network Devices

Linux playbooks typically set `gather_facts: true`; Ansible runs `setup` to collect OS facts. For network devices, do not assume the Linux fact-gathering module will work. The common pattern is `gather_facts: false` paired with a dedicated facts module:

```yaml
- name: Gather IOS facts
  hosts: ios_switches
  gather_facts: false
  tasks:
    - name: Collect device facts
      cisco.ios.ios_facts:
        gather_subset:
          - min

    - name: Display device inventory hostname
      ansible.builtin.debug:
        var: inventory_hostname
```

Which subsets and fact fields are actually supported depends on the collection version and platform. CLI-style data such as routing tables, interface counters, or detailed inventory may require `ios_command` or dedicated resource facts.

## 5. Safety-First Example: Read-Only Switch Inspection

Before rolling out configuration automation, confirm that the controller can connect, has sufficient read permissions, and parses output properly. The following lab **does not modify device configuration**.

Create the directory structure:

```text
network-lab/
├── inventory.yml
├── vault.yml        # File encrypted with Ansible Vault
└── show.yml
```

Use `inventory.yml` from section 3, replacing hosts with actual lab switches. Create `vault.yml` via the Vault-managed editor:

```bash
ansible-vault create --vault-id netlab@prompt vault.yml
```

Enter the **lab account secret** in the editor; this illustrates the structure before encryption:

```yaml
ansible_password: "REPLACE_WITH_LAB_PASSWORD"
```

When saved, the file is encrypted. Do not commit plaintext, and do not use production passwords for practice. If you use only an SSH key supported by the device, `ansible_password` may not be needed.

**`show.yml`**

```yaml
---
- name: Inspect IOS switch state in read-only mode
  hosts: ios_switches
  gather_facts: false
  vars_files:
    - vault.yml

  tasks:
    - name: Read OS version and interface status
      cisco.ios.ios_command:
        commands:
          - show version
          - show interfaces status
      register: ios_show
      changed_when: false

    - name: Print version info from the first command
      ansible.builtin.debug:
        var: ios_show.stdout[0]
```

Before running, verify scope and syntax:

```bash
ansible-playbook -i inventory.yml show.yml --vault-id netlab@prompt --syntax-check
ansible-playbook -i inventory.yml show.yml --vault-id netlab@prompt --list-hosts
ansible-playbook -i inventory.yml show.yml --vault-id netlab@prompt --limit sw-lab-01
```

Returned output depends on the IOS/IOS XE version and user privileges. If `show interfaces status` is unavailable on the target device or network OS, replace it with the equivalent read command for that platform rather than applying a Cisco command to Junos or another vendor's firewall.

**Example limitations:** `changed_when: false` only marks the display/read task as unchanged in Ansible reporting. It does not make a configuration command safe. Therefore, use only truly read-only observational commands, with read-only account privileges whenever possible. `show` output may contain topology details or sensitive metadata; control logs and viewer access.

## 6. Configuration Changes: The Biggest Difference Is Configuration Lifecycle

### 6.1. Running Configuration and Startup Configuration

On many CLI-configured devices, such as Cisco IOS, two concepts exist:

- **Running configuration:** the configuration currently active on the device.
- **Startup configuration:** the saved configuration loaded upon reboot.

If you modify only the running config, the device may operate as expected right after the playbook runs but **lose the changes after a reboot** if not saved via the platform's mechanism. This is a notable difference from writing persistent configuration files on a Linux server.

Not every network OS uses an IOS-style running/startup model. Some platforms have a **candidate configuration**, **commit**, **confirmed commit**, transactional configuration, or API auto-save mechanisms. Playbook authors must identify the configuration lifecycle of the **target device**, rather than assuming one vendor's behavior applies universally.

```mermaid
flowchart LR
    A["Propose change"] --> B["Check syntax, diff, scope"]
    B --> C["Apply to running/candidate"]
    C --> D["Verify state and management path"]
    D --> E["Commit/save when required by platform"]
    E --> F["Post-change checks + store evidence"]
```

For platforms with candidate and commit mechanisms, the actual sequence may be **edit candidate → validate → commit → verify**, along with rollback/confirmed-commit options if supported by the device. The diagram illustrates a general workflow, not a fixed API sequence for every device.

### 6.2. Example: Configuring an Interface Description on IOS

After testing a read-only playbook and confirming the right interface, you can use an IOS configuration module. The small change example below should only be run on a **lab switch** you are authorized to control:

```yaml
---
- name: Change an interface description on a lab switch
  hosts: ios_switches
  gather_facts: false
  serial: 1
  become: true
  become_method: enable
  vars_files:
    - vault.yml

  tasks:
    - name: Set description on a pre-verified interface
      cisco.ios.ios_config:
        parents: "interface GigabitEthernet1/0/24"
        lines:
          - "description Managed-by-Ansible-lab"
        backup: true
      register: ios_change

    - name: Report configuration task status
      ansible.builtin.debug:
        msg: "changed={{ ios_change.changed }}"
```

`parents` specifies the interface context; `lines` defines the desired configuration lines. The `ios_config` module attempts to compare against relevant existing configuration and applies only necessary lines according to module/device behavior. `backup: true` saves a copy of the configuration per the module's mechanism; this backup may contain **sensitive information** and must be protected like production configuration data.

The interface name is an example; on a real device, `GigabitEthernet1/0/24` might not exist, have a different name, or serve as a critical uplink/management port. Never modify an interface merely because its name matches an example.

This sample modifies only the running config; **it does not save to the startup config by default**. If policy requires persistent saving, perform the appropriate save operation after verifying state and following the IOS/collection workflow. Persisting a broken configuration causes it to survive a reboot, so it requires appropriate approval.

With IOS, the account may need to enter privileged EXEC mode via `become_method: enable`. On routers/switches from other vendors, privilege escalation may use a completely different mechanism or not apply at all. If `ansible_become_password` is used, manage it with Vault or a secret manager; never write it directly in public YAML.

### 6.3. Resource Modules and Idempotency

Network resource modules aim to describe the **desired state** of a resource such as an interface, VLAN, or ACL rather than sending arbitrary CLI strings. Some modules support states such as `merged`, `replaced`, `overridden`, `deleted`, `gathered`, `rendered`, and `parsed` (the exact supported set varies by module).

For example, with `cisco.ios.ios_interfaces`, the typical approach is managing interface parameters as structured YAML data. The benefit is cleaner diff analysis and more consistent re-runs compared to manually concatenating command strings.

However, `overridden` can affect more configuration than expected, and `deleted` can remove existing resources. You must read **the exact state semantics in the specific module's documentation**, understand the managed resource scope, and test in a lab before using them.

**Idempotency is not guaranteed for arbitrary CLI commands.** An observational command usually reports `changed: false`, whereas an arbitrary configuration command might report a change on every run or depend on how the firmware normalizes syntax. Relying solely on `changed` in output is insufficient; verify actual device state and capture diffs where appropriate.

## 7. Check Mode, Diff, Backup, and Rollback on Network Devices

On Linux, we commonly use `--check --diff` to preview planned changes before writing files. With network devices, simulation capability depends on the module and protocol; some tasks may be skipped or fail to produce an accurate forecast.

| Tool or Technique | What Does It Provide? | Limitations to Remember |
| --- | --- | --- |
| `--syntax-check` | Checks playbook structure | Does not verify CLI commands match a real device. |
| `--list-hosts` / `--limit` | Views/selects target devices | Does not verify topology or change safety. |
| `--check` | Attempts to predict changes on supporting modules | Not all network modules support full simulation. |
| `--diff` | Displays some configuration differences | May expose secrets and only works if supported by the module. |
| `backup: true` on supporting modules | Saves configuration state as input for investigation/recovery | Backups must be protected; does not equal automatic rollback. |
| Platform commit confirmed/rollback | Can bound or revert changes using device mechanisms | Not supported by all devices; configuration and timers vary. |
| Post-deployment verification | Measures interface, route, adjacency, and reachability states | Requires multi-perspective checks to catch cascading failures. |

Example of preparing a change set:

```bash
# Confirm target group and scope
ansible-playbook -i inventory.yml change.yml --vault-id netlab@prompt --list-hosts

# Analyze syntax
ansible-playbook -i inventory.yml change.yml --vault-id netlab@prompt --syntax-check

# Use check mode only if the corresponding module supports it
ansible-playbook -i inventory.yml change.yml --vault-id netlab@prompt \
  --limit sw-lab-01 --check --diff
```

Because network modules vary by version and device, always check module documentation before trusting check-mode results. Backups from network devices may contain SNMP communities, keys, or passwords stored with varying levels of protection; treat their output as secrets.

### Rollback Must Be Designed Before Deployment

Changing a VLAN or ACL can lock out administrative access over the very path being used. Once SSH is severed, a playbook **cannot reliably execute `rescue` to revert**, because revert commands also need a working control path.

Before risky changes:

- Ensure an **out-of-band** path (console server or dedicated management network) exists if SSH is lost.
- Have configuration backups and a tested recovery runbook ready.
- If the platform supports confirmed commit or time-based auto-rollback, consider using it appropriately.
- Know which changes affect routes, management ACLs, trunks/uplinks, and management services.
- Establish a maintenance window, an accountable owner, and external network verification mechanisms.

Do not rely on Ansible's `block`/`rescue` as a guaranteed network infrastructure rollback mechanism.

## 8. Blast Radius and Impact: Network Devices vs. Servers

A misconfiguration on an application server typically breaks only the application on that host. A bad change on a core switch, router, or firewall can **cut traffic paths for many machines**, severing DNS, routing, or connectivity to the controller, monitoring, and recovery systems.

Change categories requiring special scrutiny:

| Change | Common Risk | Priority Checks |
| --- | --- | --- |
| Interface `shutdown` | Link, port-channel, or uplink outage | Topology, interface role, redundant paths |
| VLAN/trunk modification | Hosts moved to wrong broadcast domain or disconnected | Access/trunk mode, allowed VLANs, STP |
| Route/BGP changes | Blackholing, route leaks, lost management path | Routing table, peer state, multi-path reachability |
| ACL/firewall edits | Blocking services or Ansible itself | Rule order, source/destination, live flow test |
| SSH/AAA changes | Loss of admin access, locking out automation accounts | Console path, fallback credentials, login test |
| Saving bad config | Broken state persists across reboot | Approval and verification before save/commit |

### `serial: 1` Does Not Guarantee Absolute Safety

In network playbooks, `serial: 1` updates devices one batch at a time, but it does not know whether devices share redundant roles in the topology. If there are two redundant routers, you must determine **which router is currently active**, whether the peer is healthy and has enough capacity, and whether BGP/VRRP/HSRP is operating properly.

When both require updates, you often need to apply changes by role—**standby first, active second**—rather than by alphabetical inventory order. Grouping inventory by location and network role helps structure this strategy, but does not replace live state measured from the devices.

### Lost Controller Connection Does Not Tell You the Execution Outcome

If Ansible reports a timeout right after an ACL change, at least three possibilities exist: the command was never applied; it was applied and cut the control path; or the device is still running while the SSH session stopped responding properly. Never blindly retry the command. Verify via an independent management path before proceeding.

## 9. Playbook Design Mindset for Network Devices

A practical workflow should be divided into phases:

```mermaid
flowchart TD
    A["Define change + device scope"] --> B["Read state, topology, backup"]
    B --> C["Verify prerequisites and recovery path"]
    C --> D{"Safe to proceed?"}
    D -->|No| X["Stop and resolve missing prerequisites"]
    D -->|Yes| E["Apply on lab/canary"]
    E --> F["Verify interfaces, routes, reachability"]
    F --> G{"Meets criteria?"}
    G -->|No| R["Rollback/recover via platform mechanism"]
    G -->|Yes| H["Roll out in topology-aware batches"]
    H --> I["Multi-angle verification and save config if needed"]
```

### 9.1. Pre-Change Read Phase

Confirm OS version, hardware model, UP interfaces, neighbors, route states, latency, and HA status as appropriate. Use vendor facts modules or read-only commands. Timestamp and tag backups with a change ID, and store them securely.

### 9.2. Change Design Phase

Avoid raw command strings when a supported resource module exists for the task. Use clearly named variables in inventory/roles, for example:

```yaml
network_uplink_description: "Uplink-to-dist01"
```

Jinja2 can generate configuration from data, but **successful rendering does not mean valid configuration**; verify output formatting, firmware compatibility, command syntax, and configuration ordering.

### 9.3. Verification Phase

After making changes, check:

1. The device remains reachable over the management path.
2. The modified resource state matches expectations.
3. Live data paths still work: ping/traceroute or relevant application-flow tests.
4. Peers, routes, VLANs/trunks, failover, and operational metrics show no unexpected degradation.
5. Configuration is saved persistently when required by the platform and approved.

For user-impacting changes, "the playbook finished green" is not enough. Monitor **actual network impact** with external measurement tools and proceed to the next batch only after meeting defined criteria.

## 10. Common Mistakes When Transitioning from Server Automation to Network Automation

| Common Mistake | Problem | Better Approach |
| --- | --- | --- |
| Using `ansible.builtin.shell` to send switch commands | The device lacks a Linux shell or does not support that module invocation | Use `network_cli`/`netconf`/`httpapi` and platform-specific network modules |
| Forgetting `ansible_network_os` | Ansible does not know which driver/terminal behavior to load | Declare the value from the compatible collection |
| Assuming `setup` works because SSH connects | Network OS lacks a Linux-style Python/module runtime | Set `gather_facts: false`, use network facts modules |
| Using the same CLI playbook across all vendors | Syntax and config structure differ | Separate modules, data, and logic by OS/collection |
| Checking only that commands were sent | Device may reject or normalize configuration | Verify running state and operational data |
| Running `--check` and assuming complete safety | Network modules may have partial check-mode support | Verify module/version support and test in lab/canary |
| Forgetting to save running config | Changes may disappear after reboot on some platforms | Verify and save when required by procedure |
| Relying on `rescue` when editing a management ACL | The controller may have already lost its control path | Prepare console/OOB access and platform rollback mechanisms |
| Using `serial: 1` arbitrarily on redundant routers | Ignores active/standby roles and topology | Check HA state and sequence rollout by role |
| Printing `show running-config` to public logs | May expose configs, keys, and network details | Restrict log access, use `no_log` where appropriate, and protect backups |

## 11. Self-Check Exercises

**Scenario 1.** A Cisco IOS switch accepts SSH from the controller, yet `ansible.builtin.package` fails. Why?

> **Answer:** An SSH connection to a network device enters the network OS CLI, not a Linux host with a package manager or Python runtime to execute that module. You need a network connection plugin and IOS-specific modules.

**Scenario 2.** Why does `gather_facts: false` frequently appear in network playbooks?

> **Answer:** To avoid assuming the default server fact-gathering step works on a network device. Instead, call a specialized module such as `cisco.ios.ios_facts` when needed.

**Scenario 3.** You change an interface description in the running config, verify it looks right, yet it disappears after a reboot. What is the likely cause?

> **Answer:** On platforms with running/startup configurations, the change was not saved persistently to the startup config. Check the appropriate save mechanism and save only after verification.

**Scenario 4.** Why is `serial: 1` insufficient when changing configuration on an active/standby router pair?

> **Answer:** Because Ansible only knows how many hosts are in a batch—it does not know the topology, which router is active, or failover readiness. You must check HA status, capacity/routes, and choose the proper deployment order.

**Scenario 5.** A playbook modifies a management ACL and SSH drops. Should you rely on `rescue` to automatically revert the config?

> **Answer:** No. Once connectivity is lost, Ansible may be unable to send rollback commands. You must have out-of-band access or a device-supported rollback/confirmed-commit mechanism.

**Scenario 6.** Distinguish `network_cli` from `netconf`.

> **Answer:** `network_cli` interacts via the device CLI and handles prompts/command modes; `netconf` communicates using RPCs and structured configuration data. Datastore, validation, and commit capabilities depend on whether the device supports NETCONF.

**Scenario 7.** Why is reading `show version` on a lab switch usually a good starting point before changing VLANs?

> **Answer:** It verifies that the inventory, credentials, network plugin, and collection work with the device while providing OS version information for module/syntax selection. However, you must still add backups, VLAN/uplink checks, and topology verification before making real changes.

## 12. Key Takeaways

- **Servers and network devices share the Ansible orchestration platform, but not the same execution model.** On servers you typically run modules on the OS; on network devices you interact over CLI/NETCONF/API with matching modules.
- **Connection plugins and `ansible_network_os` are critical parts of a network inventory.** Choosing the wrong ones can prevent Ansible from understanding prompts, commands, or protocols.
- **Network configuration has its own lifecycle.** Distinguish running/startup, candidate/commit, and reboot persistence per platform.
- **Network automation requires topology verification and recovery paths.** `serial`, `--check`, and `rescue` are helpful, but do not replace checking real-world impact.
- **Start with read-only operations.** Verify connectivity and facts, test on lab/canary devices, and only then automate controlled changes across multiple devices.

References: [Ansible — Network automation](https://docs.ansible.com/ansible/latest/network/index.html), [Ansible — Network getting started](https://docs.ansible.com/ansible/latest/network/getting_started/index.html), [Ansible — Network platform options](https://docs.ansible.com/ansible/latest/network/user_guide/platform_index.html), [Ansible — Cisco IOS collection](https://docs.ansible.com/ansible/latest/collections/cisco/ios/index.html), [Ansible — Network resource modules](https://docs.ansible.com/ansible/latest/network/user_guide/network_resource_modules.html).
