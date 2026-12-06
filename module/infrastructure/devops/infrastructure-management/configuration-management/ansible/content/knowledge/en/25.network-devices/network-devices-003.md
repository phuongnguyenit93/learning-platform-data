# Configuring `network_cli`, `httpapi`, or `netconf` Based on Supported Modules

## 1. Why Do Network Devices Need Different Connection Methods Than Linux Hosts?

In Ansible infrastructure management, standard Linux hosts can run modules over SSH using Python on the target machine. Routers, switches, firewalls, and other network appliances instead expose an **administrative CLI**, **HTTP API**, or **NETCONF**. Many devices do not allow running Python the way Ansible manages servers, so simply swapping `hosts` in a Linux playbook to a switch name will not work.

With network devices, you must select three components together:

1. **Collection and module** performing the operation, such as `cisco.ios.ios_command`, `arista.eos.eos_config`, or `junipernetworks.junos.junos_config`.
2. **Connection plugin** carrying requests to the device: `ansible.netcommon.network_cli`, `ansible.netcommon.httpapi`, or `ansible.netcommon.netconf`.
3. **`ansible_network_os`** identifying the platform so Ansible loads compatible plugins, such as `cisco.ios.ios`, `arista.eos.eos`, or `junipernetworks.junos.junos`.

Misconfiguring any one of these three components can prevent tasks from connecting, send invalid syntax, or misparse output—even when credentials are correct.

Within the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` module, this lesson applies inventory, Jinja2 variables, playbooks, and collections to connect consistently across multiple network devices, protect secrets with Vault, and validate changes before applying them.

After this lesson, you will be able to:

- Explain accurately the differences between SSH CLI, HTTP(S) API, and NETCONF over SSH.
- Look up **which connections a module supports** before configuring inventory.
- Organize `group_vars` per network OS and store credentials separately using Ansible Vault.
- Write a playbook that verifies connectivity using read-only commands before using configuration modules.
- Diagnose protocol, certificate, authorization, collection version, and timeout errors.

> **Selection rule:** Do not pick `network_cli`, `httpapi`, or `netconf` merely because a device has an SSH or HTTPS port open. You must confirm that the **specific module**, installed collection version, and **API enabled on the device** all support that connection type.

## 2. Three Connection Types and Their Prerequisites

| Connection Type | Communication Channel | Device Prerequisites | Common Examples | Key Considerations |
| --- | --- | --- | --- | --- |
| `ansible.netcommon.network_cli` | Persistent CLI session over SSH | SSH CLI and compatible platform plugin | Cisco IOS/IOS XE; Arista EOS over CLI | Handles prompts, enable mode, text output; command syntax depends on OS |
| `ansible.netcommon.httpapi` | API over HTTP/HTTPS, persistent connection | Compatible API enabled plus platform HTTPAPI plugin | Arista EOS eAPI over HTTPS | Requires correct API path, TLS, auth, and supporting modules; not every REST API is compatible |
| `ansible.netcommon.netconf` | NETCONF RPC/XML over SSH subsystem | Device runs NETCONF server; controller has `ncclient` | Junos, or other NETCONF-capable devices | Uses datastores, RPCs, commit/candidate depending on platform; distinct from SSH CLI |

Do not treat these three connection types as interchangeable. A single device may support two connection methods, while **a given module** might support only one of them. For example:

| Platform and Module | `network_cli` | `httpapi` | `netconf` |
| --- | :---: | :---: | :---: |
| Cisco IOS with `cisco.ios.ios_command` or `cisco.ios.ios_config` | Yes | Not an option for these modules | Not an option for these modules |
| Arista EOS with `arista.eos.eos_command` or `arista.eos.eos_config` | Yes | Yes, via eAPI | Not an option for these modules |
| Junos with `junipernetworks.junos.junos_config` | Not the recommended config path | Not an option for this module | Yes, recommended connection path |
| NETCONF-compliant device with `ansible.netcommon.netconf_get` | No | No | Yes, with NETCONF server and matching plugin |

The matrix above provides **specific examples**, not an exhaustive list of all network OSes or modules. Collections may add or change support across releases. To be certain, inspect the documentation for the **exact installed module and version** using `ansible-doc`.

### Connection Path Selection Flowchart

```mermaid
flowchart TD
    A["Choose module and target operation"] --> B{"Which protocols does the module support?"}
    B -->|CLI over SSH| C["network_cli"]
    B -->|HTTP/HTTPS API| D["httpapi"]
    B -->|NETCONF RPC| E["netconf"]
    C --> F["Set ansible_network_os and configure SSH"]
    D --> G["Enable API, HTTPS, and check certificates"]
    E --> H["Enable NETCONF, install ncclient, check port"]
    F --> I["Test read-only status on one device"]
    G --> I
    H --> I
    I --> J{"Read task succeeded?"}
    J -->|No| K["Fix connection / privileges / version"]
    K --> I
    J -->|Yes| L["Proceed to test config task in lab"]
```

## 3. Distinguishing `ansible_connection`, `ansible_network_os`, and FQCN

Consider the Cisco IOS example:

```yaml
ansible_connection: ansible.netcommon.network_cli
ansible_network_os: cisco.ios.ios
```

- `ansible_connection` specifies the **transport method**—here, SSH to a CLI.
- `ansible_network_os` identifies the **device platform**, allowing Ansible to load the matching CLI/NETCONF/HTTPAPI plugins.
- The module name in a task, such as `cisco.ios.ios_command`, is its **FQCN** (`Fully Qualified Collection Name`): it identifies which module receives the commands.

Never confuse `cisco.ios.ios` (the platform value) with `cisco.ios.ios_command` (the module name). Also never set `ansible_connection: ssh` and expect `show version` to run like a Linux module.

With persistent network connections, many network modules and action plugins execute in the controller/execution environment instead of running Python scripts on the router. This explains why network playbooks routinely set `gather_facts: false` and use specialized modules like `ios_command`, `eos_command`, `netconf_get`, etc.

**Do not use `ansible.builtin.ping` to prove a network device is ready**: that module tests whether the connection method can execute Python on the managed node—it is neither an ICMP ping nor a CLI/API/NETCONF check. Likewise, do not assume `ansible.builtin.command`, `ansible.builtin.shell`, or `ansible.builtin.copy` will behave as they do on Linux.

## 4. Preparing Collections and the Control Environment

In your learning environment, inspect the Ansible version and collections first:

```bash
ansible --version
ansible-galaxy collection list
ansible-doc -t connection ansible.netcommon.network_cli
ansible-doc -t connection ansible.netcommon.httpapi
ansible-doc -t connection ansible.netcommon.netconf
```

If the environment lacks the required collections, for example:

```bash
ansible-galaxy collection install ansible.netcommon
ansible-galaxy collection install cisco.ios
ansible-galaxy collection install arista.eos
ansible-galaxy collection install junipernetworks.junos
```

For production, **pin tested versions** in `requirements.yml` and build an image/execution environment with the required dependencies; the commands above only illustrate adding collections for a lab.

NETCONF specifically requires `ncclient` inside the **exact Python environment** used by the Ansible controller or execution environment:

```bash
# Example for the virtualenv running Ansible
python -m pip install ncclient
```

If using a containerized execution environment, install `ncclient` during the **image build step**, not on the router. Beyond `ncclient`, some modules or output formats require additional Python dependencies; always read `Requirements` in the module documentation.

To check which connection types a module supports, run:

```bash
ansible-doc -t module cisco.ios.ios_command
ansible-doc -t module cisco.ios.ios_config
ansible-doc -t module arista.eos.eos_command
ansible-doc -t module arista.eos.eos_config
ansible-doc -t module junipernetworks.junos.junos_config
ansible-doc -t module ansible.netcommon.netconf_get
```

Module documentation and each vendor's **Platform Options** page usually include a `Connections available` table along with specific prerequisites such as `enable`, NETCONF ports, or eAPI settings.

## 5. Organizing Inventory for Multi-Platform Devices

Suppose a lab contains one Cisco IOS router, one Arista EOS switch, and one Junos device. Separate variables by device group instead of repeating parameters on every host:

```text
network-automation/
├── inventories/
│   └── lab/
│       ├── hosts.yml
│       └── group_vars/
│           ├── ios.yml
│           ├── eos.yml
│           ├── junos.yml
│           ├── ios/
│           │   └── vault.yml
│           ├── eos/
│           │   └── vault.yml
│           └── junos/
│               └── vault.yml
├── read-only.yml
└── change-lab.yml
```

The three `vault.yml` files are **encrypted with Ansible Vault**; never write plaintext passwords into documentation, logs, or Git. Their internal keys align with the variable references in `group_vars`.

`inventories/lab/hosts.yml`:

```yaml
---
all:
  children:
    ios:
      hosts:
        ios-rtr-01:
          ansible_host: 192.0.2.11
    eos:
      hosts:
        eos-sw-01:
          ansible_host: 192.0.2.21
    junos:
      hosts:
        junos-rtr-01:
          ansible_host: 192.0.2.31
```

Addresses in `192.0.2.0/24` are reserved for documentation and **are not real devices**. Replace them with valid lab management addresses. In this inventory, `ios`, `eos`, and `junos` are groups whose names match the `group_vars` files; hosts inherit variables from their assigned groups.

### 5.1. Cisco IOS: `network_cli`

`inventories/lab/group_vars/ios.yml`:

```yaml
---
ansible_connection: ansible.netcommon.network_cli
ansible_network_os: cisco.ios.ios
ansible_port: 22
ansible_user: automation
ansible_password: "{{ vault_ios_login_password }}"

# Cisco IOS may require enable mode for privileged commands.
ansible_become: true
ansible_become_method: enable
ansible_become_password: "{{ vault_ios_enable_password }}"
```

The device must have administrative SSH enabled, an appropriately authorized account, and matching authentication. `become_method: enable` **differs from Linux `sudo`**: it transitions the device session into privileged mode. Only enable `ansible_become` and configure `ansible_become_password` when the OS and authorization policy actually require it. If key-based SSH or an SSH agent is supported, storing a login password may be unnecessary.

### 5.2. Arista EOS: `httpapi` over eAPI

`inventories/lab/group_vars/eos.yml`:

```yaml
---
ansible_connection: ansible.netcommon.httpapi
ansible_network_os: arista.eos.eos
ansible_user: automation
ansible_password: "{{ vault_eos_api_password }}"

# eAPI must be enabled on the device and exposed over HTTPS.
ansible_httpapi_use_ssl: true
ansible_httpapi_validate_certs: true
ansible_httpapi_port: 443
```

Here `httpapi` is the connection plugin tailored for network device APIs, paired with the **`arista.eos.eos` HTTPAPI plugin** to speak eAPI. You do not manually craft HTTP `POST` calls per task because `arista.eos.eos_command`/`eos_config` handle that automatically.

**Prerequisites before running:** eAPI is enabled on EOS, firewalls allow the controller to reach the configured HTTPS port, the account has API privileges, and certificates validate cleanly. For an internal CA, configure `ansible_httpapi_ca_path` pointing to a trusted CA bundle if supported by your `ansible.netcommon` version. Never bypass errors by setting `ansible_httpapi_validate_certs: false` and carrying that into production.

If EOS does not yet have eAPI enabled, you can bootstrap it over SSH CLI using `network_cli` and `arista.eos.eos_eapi` (per collection documentation), or enable eAPI through device operations first, then switch the EOS group to `httpapi`.

### 5.3. Junos: `netconf` over the SSH Subsystem

`inventories/lab/group_vars/junos.yml`:

```yaml
---
ansible_connection: ansible.netcommon.netconf
ansible_network_os: junipernetworks.junos.junos
ansible_port: 830
ansible_user: automation
ansible_password: "{{ vault_junos_netconf_password }}"
```

NETCONF typically uses the SSH subsystem on port **830**, though devices may use another port; verify against the actual configuration. NETCONF must be enabled on Junos, management ACLs must permit it, and `ncclient` must be installed on the controller. On Junos, IOS-style `ansible_become: true`/`enable` is not an appropriate default.

If Junos does not yet have NETCONF enabled but CLI access is available, official documentation describes using `network_cli` with `junipernetworks.junos.junos_netconf` to enable the service, or configuring it manually first. You cannot switch `ansible_connection` straight to `netconf` while the SSH NETCONF subsystem remains disabled.

## 6. Why Use Vault for Connection Credentials?

Variables like `ansible_password` and `ansible_become_password` are **authentication secrets**. Storing them in plaintext inside `group_vars` and committing them risks exposure through repositories, CI logs, or control hosts.

Create each secret file with Ansible Vault, for example:

```bash
ansible-vault create inventories/lab/group_vars/ios/vault.yml
ansible-vault create inventories/lab/group_vars/eos/vault.yml
ansible-vault create inventories/lab/group_vars/junos/vault.yml
```

Inside the Vault editor, define the corresponding keys. Example of the **pre-encryption structure**, using placeholders for illustration rather than valid secrets:

```yaml
---
vault_ios_login_password: "<fetch-from-secret-store>"
vault_ios_enable_password: "<fetch-from-secret-store>"
```

For EOS/Junos, place `vault_eos_api_password` and `vault_junos_netconf_password` in their respective group Vault files. Once created, these files must remain **Ansible Vault encrypted files**. Instead of hardcoding real secrets in examples or committing plaintext, enter them into Vault or a secret manager through a secure channel.

Run Vault-protected playbooks with `--ask-vault-pass` in the lab or `--vault-id` backed by an organization-managed key source in CI:

```bash
ansible-playbook -i inventories/lab/hosts.yml read-only.yml \
  --ask-vault-pass --limit ios-rtr-01
```

Vault protects secrets **at rest**, but does not automatically protect all runtime logs, outputs, or sessions. Never set `no_log: false` on tasks that might print credentials; limit connection-level debug logging and restrict read permissions on device configuration backups.

## 7. Playbook to Verify Connectivity by Device Type

The first goal is **reading state**, without changing configuration. `read-only.yml` below contains three separate plays, each targeting a single device group:

```yaml
---
- name: Read Cisco IOS state via network_cli
  hosts: ios
  gather_facts: false
  tasks:
    - name: Run show version on IOS
      cisco.ios.ios_command:
        commands:
          - show version
      register: ios_show

    - name: Verify response received from IOS device
      ansible.builtin.assert:
        that:
          - ios_show.stdout | length > 0
        fail_msg: "No show version response received from IOS"

- name: Read Arista EOS state via httpapi eAPI
  hosts: eos
  gather_facts: false
  tasks:
    - name: Run show version on EOS
      arista.eos.eos_command:
        commands:
          - show version
      register: eos_show

    - name: Verify response received from eAPI
      ansible.builtin.assert:
        that:
          - eos_show.stdout | length > 0
        fail_msg: "No show version response received from EOS"

- name: Read Junos running datastore via NETCONF
  hosts: junos
  gather_facts: false
  tasks:
    - name: Read part of Junos system configuration
      ansible.netcommon.netconf_get:
        source: running
        filter: "<configuration><system/></configuration>"
      register: junos_system
      no_log: true

    - name: Verify NETCONF returned data
      ansible.builtin.assert:
        that:
          - junos_system.stdout is defined
          - junos_system.stdout | length > 0
        fail_msg: "NETCONF did not return data"
      no_log: true
```

These tasks are read-only, yet `show version` or Junos configuration snippets may contain internal details (hostnames, versions, addresses, or configuration data). The sample **only asserts non-empty output** rather than dumping everything to the terminal. Depending on monitoring needs, add targeted filters or save backups to a secure store instead of indiscriminately calling `debug: var=...`.

### Which Read Module Should You Choose?

- `cisco.ios.ios_command`: executes **EXEC mode** commands such as `show version` and `show interfaces`. To alter IOS configuration, use `cisco.ios.ios_config` or the appropriate resource module; `ios_command` is not meant for configuration-mode commands.
- `arista.eos.eos_command`: reads EOS state over CLI or eAPI depending on the group's `ansible_connection`. To configure, use `arista.eos.eos_config` or a resource module.
- `ansible.netcommon.netconf_get`: retrieves configuration/state over NETCONF. Note that XML filter structures and capabilities vary by device and YANG model. For Junos, dedicated modules in `junipernetworks.junos` can be used when appropriate.

Because `gather_facts: false` is set, the playbook skips Linux-style `ansible.builtin.setup`. If network device facts are required, use **dedicated facts modules** such as `cisco.ios.ios_facts`, `arista.eos.eos_facts`, or `junipernetworks.junos.junos_facts` according to collection documentation and supported connection types.

## 8. Configuration Changes: Modules Must Match Connections

Once the read-only playbook works, test small changes **on authorized lab devices**, prioritizing resources that cannot disrupt the management path.

### 8.1. IOS: `ios_config` over SSH CLI

Task configuring a description on a hypothetical loopback:

```yaml
- name: Set Loopback123 description on IOS in lab
  cisco.ios.ios_config:
    parents: interface Loopback123
    lines:
      - description Managed by Ansible lab
    backup: true
    save_when: changed
```

`parents` identifies the section to modify, and `lines` specifies the desired configuration lines. The module compares against running config to avoid resending unchanged lines where supported. `save_when: changed` persists to startup config **if the module made changes**, while `backup: true` saves a copy of the current configuration on the controller, which may contain sensitive details. Protect the backup directory and test your recovery path before applying.

### 8.2. EOS: `eos_config` over eAPI

Equivalent operation on Arista EOS:

```yaml
- name: Set Loopback123 description on EOS in lab
  arista.eos.eos_config:
    parents: interface Loopback123
    lines:
      - description Managed by Ansible lab
    backup: true
    save_when: changed
```

`eos_config` supports both CLI and eAPI connections; **`ansible_connection` in inventory** determines which transport is used. Never substitute an IOS module for an EOS module simply because the two OSes share similar CLI syntax.

### 8.3. Junos: `junos_config` over NETCONF

Example using valid `set` syntax on lab Junos to configure a loopback description:

```yaml
- name: Set lo0.123 description on Junos in lab
  junipernetworks.junos.junos_config:
    lines:
      - set interfaces lo0 unit 123 description "Managed by Ansible lab"
    backup: true
    confirm: 5
```

With `confirm: 5`, the configuration is committed using **commit confirmed** and can automatically roll back if not confirmed within the specified window, depending on device features/version. After verifying connectivity and service health, confirm the commit in a separate task:

```yaml
- name: Confirm Junos commit after verification
  junipernetworks.junos.junos_config:
    confirm_commit: true
```

Never run the commit confirmation task unconditionally if verification failed. Structure `block`/`rescue` or operational gates appropriately to avoid confirming a change that broke management access. NETCONF configuration may involve candidate datastores, locking/commits, and transaction semantics different from CLI; read the platform module documentation carefully before production use.

### Module Selection Table by Task

| Need | IOS via `network_cli` | EOS via `httpapi`/`network_cli` | Junos via `netconf` |
| --- | --- | --- | --- |
| Read version/operational info | `cisco.ios.ios_command` | `arista.eos.eos_command` | NETCONF-capable Junos modules or matching NETCONF RPCs |
| Read current configuration | `ios_command`/`ios_config` with appropriate options | `eos_command`/`eos_config` | `ansible.netcommon.netconf_get` or `junipernetworks.junos.junos_config` for backup |
| Edit configuration | `cisco.ios.ios_config` | `arista.eos.eos_config` | `junipernetworks.junos.junos_config` |
| Manage structured resources | `cisco.ios` resource modules | `arista.eos` resource modules | Supported Junos/NETCONF modules |

For larger changes requiring strong idempotency, consider structured **resource modules** (e.g., interfaces, VLANs, L3 interfaces) instead of assembling CLI strings manually. However, resource modules still have constraints around OS version, data model, and `state`; verify them accurately beforehand.

## 9. Verifying Connectivity Before Running Changes

### Checking Inventory and Versions

```bash
ansible-inventory -i inventories/lab/hosts.yml --graph
ansible-galaxy collection list

# Read plugin and module docs from the installed versions.
ansible-doc -t connection ansible.netcommon.network_cli
ansible-doc -t connection ansible.netcommon.httpapi
ansible-doc -t connection ansible.netcommon.netconf
ansible-doc -t module arista.eos.eos_command
```

`ansible-inventory --graph` confirms targeted groups and hosts. Note that `ansible-inventory --host` can display decrypted secret variables; never paste such output into logs or tickets when credentials are present.

### Syntax Checks and Single-Device Scoping

```bash
# Check playbook before connecting.
ansible-playbook -i inventories/lab/hosts.yml \
  read-only.yml --syntax-check

# Inspect which hosts fall within scope.
ansible-playbook -i inventories/lab/hosts.yml \
  read-only.yml --list-hosts

# Test against one IOS router.
ansible-playbook -i inventories/lab/hosts.yml \
  read-only.yml --ask-vault-pass --limit ios-rtr-01

# Test against one EOS device.
ansible-playbook -i inventories/lab/hosts.yml \
  read-only.yml --ask-vault-pass --limit eos-sw-01

# Test against Junos over NETCONF.
ansible-playbook -i inventories/lab/hosts.yml \
  read-only.yml --ask-vault-pass --limit junos-rtr-01
```

In these commands, `--limit` restricts execution to one inventory host. This is an effective way to catch connection failures or wrong plugin settings on a single device before running across many devices. The example playbook modifies nothing, but still requires real credentials and a lab device with the corresponding protocol enabled.

### When to Use `--check` and `--diff`?

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  change-lab.yml --ask-vault-pass --limit ios-rtr-01 --check --diff
```

`--check` and `--diff` are useful with `ios_config`, `eos_config`, and supporting modules; **not every network module simulates changes completely**. Some modifications require live device state to determine exact outcomes, and some APIs lack check or diff mode support. When production impact is involved, run acceptance tests in lab/staging and prepare backups/rollback rather than treating `--syntax-check` or `--check` as complete proof.

## 10. Persistent Connections, Timeouts, and Performance

`network_cli`, `httpapi`, and `netconf` all use Ansible's persistent connection mechanism when appropriate. The controller maintains an open session or socket manager to avoid re-authenticating on every task. Common variables include:

```yaml
# Group-level customization example when devices/APIs are slow
ansible_connect_timeout: 30
ansible_command_timeout: 60
```

- `ansible_connect_timeout`: timeout for establishing the persistent connection.
- `ansible_command_timeout`: timeout waiting for a single operation/command to return.
- `ansible_port`: network port for `network_cli` or `netconf` (e.g., 22 or 830 depending on device).
- `ansible_httpapi_port`: HTTPAPI port (commonly 443 for HTTPS), separate from the CLI SSH port.

Setting timeouts too low can break tasks reading large configurations; setting them too high delays pipelines when a device is genuinely unreachable. Tune values using measured connection and command execution times rather than raising limits blindly without investigating root causes.

### Role of Parallelism

When modifying network device configurations, concurrent sessions and simultaneous updates can impact the system. Use `serial` and `throttle` to pace batches, for example:

```yaml
---
- name: Update lab devices sequentially
  hosts: ios
  gather_facts: false
  serial: 1
  tasks:
    - name: Verify status before next operation
      cisco.ios.ios_command:
        commands: show version
```

`serial: 1` only limits how many hosts are processed per batch—it **does not** automatically make routing, ACL, or interface changes safe. Separate redundant devices by role, verify management reachability, and run post-change health checks before advancing to the next batch.

## 11. Troubleshooting Workflow by Error Symptom

| Symptom | Common Cause | Right Diagnostic Step |
| --- | --- | --- |
| Cannot open SSH CLI connection | SSH disabled, ACL/firewall, wrong port, routing, or bad credentials | Verify reachability from controller to management port, port number, and SSH policy |
| Unrecognized `ansible_network_os` error | Incorrect FQCN or missing collection/plugin for platform | Run `ansible-galaxy collection list` and `ansible-doc`; fix `ansible_network_os` |
| IOS command requires enable privilege | Account lacks privilege or missing `ansible_become_method: enable` | Check authorization policy and become credentials; do not use `sudo` |
| HTTPAPI returns HTTP 401/403 | Wrong token/password, account lacks API permissions, or API disabled | Verify eAPI status and account permissions without printing credentials |
| HTTPAPI TLS certificate error | Untrusted CA, certificate hostname mismatch, expired cert | Fix certificate or CA bundle; keep `validate_certs: true` |
| HTTPAPI returns 404/unrecognized API | Wrong platform plugin or incompatible REST endpoint | Read HTTPAPI plugin docs and confirm eAPI is enabled on the device |
| NETCONF times out on port 830 | NETCONF service disabled, non-standard port, ACL, or SSH subsystem unavailable | Verify NETCONF service on device and management network |
| NETCONF reports missing `ncclient` | Dependency missing in controller's Python environment | Install `ncclient` in the exact virtualenv/execution environment |
| IOS module fails when `httpapi` is selected | Module only supports `network_cli` | Select the connection documented by the module instead of guessing |
| CLI command times out despite SSH connecting | Unrecognized prompt, slow device, interactive prompt, or timeout exceeded | Simplify command, check privilege, timeout, and prompts; check interactive prompt options |
| `--syntax-check` passes yet live run fails | Syntax checking neither opens sessions nor tests live APIs | Run a read-only task with `--limit` in lab first |

For deeper diagnostics, increase verbosity carefully (e.g., `-vvv`) **only in appropriate environments** and avoid enabling persistent logging that records commands/configs/secrets to shared logs. Ansible's troubleshooting guide warns that `persistent_log_messages` can write sensitive data to logs in plaintext.

### Least-Disruptive Diagnostic Sequence

1. Confirm target hosts and groups with `ansible-inventory --graph`.
2. Verify `ansible_connection` and `ansible_network_os` on the host, then check the installed collection and module docs.
3. Verify SSH/HTTPS/NETCONF ports are reachable from the controller and enabled on the device.
4. Check account and privilege settings (SSH CLI/enable, API permissions, NETCONF credentials).
5. Execute a **read-only** task matching the protocol, limited to a single device.
6. Once the connection path is stable, validate change logic, diff/backups, idempotency, and post-change verification.

## 12. Safety Principles for Network Configuration

Changing a router, switch, or firewall can disrupt **the very management path Ansible uses**. Always account for potential loss of connectivity after applying configuration.

**Before making changes:**

- Maintain a valid management network/OOB or recovery path, and verify operators have rollback access.
- Use least-privilege accounts sufficient for the modules; use SSH keys or Vault/secret managers per policy.
- Save current configuration backups in a secure location tagged with version, timestamp, and target device.
- Review HA state, routing adjacencies, management addresses, ACLs, and impact on redundant peers.
- Pin `ansible-core`/collection versions along with Python dependencies in execution environments.

**During execution:**

- Use FQCNs for modules and connection plugins; scope runs with `--limit` to a single host or `serial` batches.
- Run post-change verification instead of relying solely on `changed: true` or `ok`.
- Never disable TLS or SSH host key verification just to "bypass an error quickly"; fix certificates and trust chains properly.
- Do not print running-config or credentials with `debug` unless justified and stored securely.

**After making changes:**

- Verify interfaces, routes, and connectivity from an independent monitoring vantage point.
- For IOS/EOS modules with `save_when`, explicitly determine when running config should be saved to startup config.
- For NETCONF/Junos, distinguish candidate/running and commit/commit confirmed; confirm only after checks pass.
- Archive change logs, commits/artifacts, target inventory, and the rollback plan for auditability.

## 13. Practice Exercises

### Exercise 1 — Choose the Right Connection

Given three devices: IOS with SSH CLI, EOS with HTTPS eAPI enabled, and Junos with NETCONF enabled on port 830. Choose `ansible_connection`, `ansible_network_os`, and one appropriate **read-only** module for each device. Explain why standard Linux `ansible_connection: ssh` cannot be shared across them.

### Exercise 2 — Inspect Module Metadata and Documentation

Run `ansible-doc` on `cisco.ios.ios_command`, `arista.eos.eos_config`, and `ansible.netcommon.netconf_get`. Record two mandatory requirements for each module, supported connection types, and return fields useful for verification.

### Exercise 3 — Diagnose API and TLS Failures

Suppose EOS returns a TLS certificate error when `ansible_httpapi_validate_certs: true`. Outline the steps to check the CA bundle, certificate hostname, expiration date, and port configuration. Explain why disabling validation is not a production solution.

### Exercise 4 — Closed NETCONF Port

Junos accepts SSH CLI on port 22 but NETCONF times out on port 830. Distinguish this from a missing `ncclient` error on the controller and describe an approved workflow to enable NETCONF. Then use `netconf_get` to read a configuration snippet without printing secrets.

### Exercise 5 — Reduce Change Risk

In a lab, update a loopback description on IOS using `ios_config` or on EOS using `eos_config`. Inspect the backup, first-run change, idempotency on re-run, running/startup config status, and recovery method. Do not apply to production management interfaces.

### Self-Assessment Questions

1. Why are `ansible_network_os` and the module name not the same concept?
2. If EOS supports both CLI and eAPI, which transport should `eos_config` use, and what determines it?
3. How does `netconf` differ from SSH CLI in request structure and configuration state?
4. Why does installing a collection successfully not prove the connection is configured correctly?
5. In which example do `ansible_httpapi_port` and `ansible_port` differ?
6. Why is `ansible.builtin.ping` not a reliable test for network appliances?
7. When a playbook reports `changed: true`, what additional steps are needed to verify safety?

## 14. Conclusion

With network devices, always start from the **required module and actually supported protocol**. `network_cli` suits CLI over SSH; `httpapi` suits supported platform HTTP(S) APIs; `netconf` suits NETCONF RPCs over SSH when NETCONF is enabled on the device and `ncclient` is present on the controller. Only then organize `ansible_connection`, `ansible_network_os`, credentials, and timeouts in `group_vars`. Run a read-only task against a single host to confirm the connection path before sending configuration, then combine backups, check/diff where supported, and post-change verification to operate multiple devices consistently.

### Official References

- [Ansible: How Network Automation is Different](https://docs.ansible.com/projects/ansible/latest/network/getting_started/network_differences.html)
- [Ansible: Working with Network Connection Options](https://docs.ansible.com/projects/ansible/latest/network/getting_started/network_connection_options.html)
- [Ansible: Network Platform Options — `network_cli`/`httpapi`/`netconf` table](https://docs.ansible.com/projects/ansible/latest/network/user_guide/platform_index.html)
- [Ansible: Cisco IOS Platform Options](https://docs.ansible.com/projects/ansible/latest/network/user_guide/platform_ios.html)
- [Ansible: Arista EOS Platform Options](https://docs.ansible.com/projects/ansible/latest/network/user_guide/platform_eos.html)
- [Ansible: Junos OS Platform Options](https://docs.ansible.com/projects/ansible/latest/network/user_guide/platform_junos.html)
- [`ansible.netcommon.network_cli` connection](https://docs.ansible.com/projects/ansible/latest/collections/ansible/netcommon/network_cli_connection.html)
- [`ansible.netcommon.httpapi` connection](https://docs.ansible.com/projects/ansible/latest/collections/ansible/netcommon/httpapi_connection.html)
- [`ansible.netcommon.netconf` connection](https://docs.ansible.com/projects/ansible/latest/collections/ansible/netcommon/netconf_connection.html)
- [`cisco.ios.ios_command` module](https://docs.ansible.com/projects/ansible/latest/collections/cisco/ios/ios_command_module.html)
- [`arista.eos.eos_config` module](https://docs.ansible.com/projects/ansible/latest/collections/arista/eos/eos_config_module.html)
- [`ansible.netcommon.netconf_get` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/netcommon/netconf_get_module.html)
- [Ansible: Network Debug and Troubleshooting Guide](https://docs.ansible.com/projects/ansible/latest/network/user_guide/network_debug_troubleshooting.html)
