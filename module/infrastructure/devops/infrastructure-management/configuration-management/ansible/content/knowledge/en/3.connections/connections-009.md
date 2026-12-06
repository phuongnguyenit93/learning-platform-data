# Distinguishing SSH, Local Connection, and Platform-Specific Connection Plugins

## Lesson Objectives

Ansible orchestrates infrastructure configuration from the **control node**, yet not every target machine is managed in the same way. Linux machines typically receive commands over SSH; a task calling a cloud API can execute directly on the control node; Windows hosts or network devices require appropriate protocols and **connection plugins**. Choosing the wrong connection can prevent playbooks from running—or worse, modify the wrong machine.

After this lesson, you will be able to:

- Distinguish **connection plugin**, **module/action**, **become**, and **task execution location**.
- Explain when to use `ansible.builtin.ssh`, `ansible.builtin.local`, and plugins for Windows or network devices.
- Declare `ansible_connection` in the inventory or `connection:` in a playbook and verify that selection.
- Recognize common errors when using `local` for remote hosts, picking the wrong plugin, choosing the wrong interpreter, or missing collections.

## 1. What Problem Does a Connection Plugin Solve?

Basic processing flow of an Ansible task:

```text
Control node (ansible-playbook)
   │
   ├─ Reads inventory and selects hosts
   │
   ├─ Resolves the connection plugin to use for the host/task
   │
   └─ Executes the task
        ├─ SSH ──────────────> Linux/Unix managed node
        ├─ local ────────────> Directly on control node
        ├─ WinRM / PSRP ────> Windows managed node
        └─ network_cli / NETCONF / httpapi
                              > Network device or management API
```

The **connection plugin** determines *how Ansible communicates with and executes work for a host*. The **module** determines *what work is performed* (managing packages, modifying files, calling APIs, running commands, etc.). **Privilege escalation** such as `become: true` determines whether higher privileges are needed during execution; it does not change the connection type itself.

For instance, in the same playbook, `ansible.builtin.command` can send a command to a Linux machine over SSH, or execute on the control node when using `local`. The `ansible.windows.win_ping` module requires a proper Windows context; `ansible.builtin.ping` normally checks Python module execution on Linux/Unix hosts, not ICMP packets.

The plugin names below are **FQCNs** (Fully Qualified Collection Names). This notation helps readers identify whether a plugin lives in `ansible.builtin` or an external collection.

## 2. Comparing Common Connection Types

| Connection Plugin | Typical Target and Mechanism | Where Work Runs | When to Use |
| --- | --- | --- | --- |
| `ansible.builtin.ssh` | OpenSSH client to Linux/Unix; supports SSH config, ProxyJump, SSH keys | On the managed node | Managing Linux/Unix machines over SSH |
| `ansible.builtin.local` | Opens no network connection to the inventory host | On the control node | Local operations, testing localhost, modules calling APIs from the controller |
| `ansible.builtin.paramiko_ssh` | Python-based Paramiko SSH library | On the managed node | Cases requiring SSH via Paramiko instead of OpenSSH |
| `ansible.builtin.winrm` | Windows Remote Management (WinRM/WS-Man) | On the Windows managed node | Managing Windows via WinRM with compatible controller libraries |
| `ansible.builtin.psrp` | PowerShell Remoting Protocol (PSRP), typically over WinRM | On the Windows managed node | Managing Windows via PowerShell Remoting |
| `ansible.netcommon.network_cli` | Persistent CLI session over SSH to network devices | On the network device, via CLI commands | Routers/switches that do not run standard Python modules |
| `ansible.netcommon.netconf` | NETCONF, typically over SSH | On the network device via NETCONF protocol | Devices exposing a NETCONF server |
| `ansible.netcommon.httpapi` | Management platform HTTP(S) API | Against the target system/API called from controller | Devices/systems managed via HTTP API |

Note: `ansible-core` provides core plugins; plugins under `ansible.netcommon` require the appropriate **`ansible.netcommon` collection**. Each platform may require additional collections, modules, and Python libraries on the controller. Your Ansible and collection versions determine the actual available plugins and options.

To inspect plugins on your current machine:

```bash
ansible-doc -t connection -l
ansible-doc -t connection ansible.builtin.ssh
ansible-doc -t connection ansible.builtin.local
ansible --version
```

The list from `ansible-doc` reflects the plugins actually installed in your environment. Do not assume from an OS name alone that Ansible picks the right plugin automatically in every situation: inspect the inventory and connection settings.

## 3. SSH: The Standard Choice for Linux Machines

`ansible.builtin.ssh` uses OpenSSH from the control node. It is the standard connection for Linux and Unix; depending on configuration, Ansible transfers modules or required data to the target machine and executes remotely. Standard Python modules require compatible Python on the managed node; `ansible.builtin.raw` can run raw commands when Python is not yet installed on the target.

Example file `inventory-linux.yml`:

```yaml
---
all:
  children:
    linux:
      hosts:
        app01:
          ansible_host: 192.0.2.10
          ansible_user: deploy
          ansible_connection: ansible.builtin.ssh
          ansible_ssh_private_key_file: ~/.ssh/id_ed25519_ansible
```

The address `192.0.2.10` belongs to the documentation IP range. Replace it with the address of a machine you are authorized to manage.

Verify:

```bash
ansible-inventory -i inventory-linux.yml --host app01
ansible -i inventory-linux.yml linux -m ansible.builtin.ping
```

On success, the module returns `pong`. This result confirms the connection mechanism and the Python used for modules work; it does **not** test ICMP ping.

Points to remember with SSH:

- OpenSSH uses `~/.ssh/config`, including aliases, `IdentityFile`, `ProxyJump`, or bastions; this is still the **SSH plugin**, only with a different network path.
- Configure the right user, keys, and host key verification from a trusted source. Never disable `StrictHostKeyChecking` to work around connection errors.
- When administrative privileges are needed, add `become: true` per task requirement. `become` does not replace SSH and does not grant root privileges unless the account is authorized to escalate.
- When the target machine lacks suitable Python, inspect interpreter errors and configure `ansible_python_interpreter` if needed; avoid setting the control node's Python path as the interpreter for remote machines.

### SSH Playbook Example

```yaml
---
- name: Verify Linux machines over SSH
  hosts: linux
  gather_facts: false

  tasks:
    - name: Verify Python module can execute
      ansible.builtin.ping:

    - name: Retrieve target hostname
      ansible.builtin.command: hostname
      register: remote_hostname
      changed_when: false

    - name: Print hostname
      ansible.builtin.debug:
        var: remote_hostname.stdout
```

Save the file as `verify-linux.yml` and run with an inventory updated with real addresses, users, and properly permissioned keys:

```bash
ansible-playbook -i inventory-linux.yml verify-linux.yml --syntax-check
ansible-playbook -i inventory-linux.yml verify-linux.yml
```

The `hostname` command inside the `command` task runs on **app01**, whereas `debug` is an action that prints information in Ansible's controller output. That is why you must distinguish *which connection a task uses* from *where Ansible prints results*.

## 4. Local Connection: Running on the Control Node Itself

`ansible.builtin.local` does not open an SSH session to a host. When a task uses this connection plugin, module execution occurs on the **Ansible control node**.

Appropriate use cases include:

- Testing playbooks or manipulating files/directories on localhost.
- Running commands to prepare data on the controller before deployment.
- Certain modules using Python libraries and credentials on the controller to call cloud APIs or management systems.

**Critical pitfall:** `ansible_connection: local` does not turn a remote machine into localhost. It preserves the inventory host name for Ansible's task targeting while executing locally. For example, if you assign `ansible_connection: local` to `app01` and run the `file` module with `path: /etc/example.conf`, the change targets the **control node's filesystem** (subject to permissions), not `app01`. Therefore, avoid setting a local connection on remote machine groups merely to bypass SSH issues.

### Self-Contained Local Smoke Test

Create `smoke-local.yml`:

```yaml
---
- name: Test local connection
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false

  vars:
    # Ensure local Python modules use the same Python running Ansible
    ansible_python_interpreter: "{{ ansible_playbook_python }}"

  tasks:
    - name: Print controller Python path
      ansible.builtin.debug:
        var: ansible_playbook_python

    - name: Retrieve local hostname
      ansible.builtin.command: hostname
      register: local_hostname
      changed_when: false

    - name: Print local hostname
      ansible.builtin.debug:
        var: local_hostname.stdout
```

Run:

```bash
ansible-playbook smoke-local.yml --syntax-check
ansible-playbook smoke-local.yml
```

No remote inventory or SSH key is needed for this test. Ansible's implicit `localhost` follows special rules; when declaring `localhost` explicitly in an inventory, pay attention to the Python path chosen by interpreter discovery. Using `ansible_python_interpreter: "{{ ansible_playbook_python }}"` in the example ensures local Python modules use the same Python running `ansible-playbook`, especially when the controller is installed in a virtual environment.

### Distinguishing `connection: local` from `delegate_to: localhost`

These two approaches differ in scope:

```yaml
---
- name: Compare SSH and delegating one task to controller
  hosts: linux
  gather_facts: false

  tasks:
    - name: Read hostname on target Linux machine
      ansible.builtin.command: hostname
      register: remote_result
      changed_when: false

    - name: Read hostname on control node
      ansible.builtin.command: hostname
      delegate_to: localhost
      register: local_result
      changed_when: false

    - name: Print both results
      ansible.builtin.debug:
        msg:
          - "Remote: {{ remote_result.stdout }}"
          - "Controller: {{ local_result.stdout }}"
```

In this example, SSH remains active for hosts in the `linux` group; only the task with `delegate_to: localhost` executes on the controller. If the play targets multiple hosts, the delegated task may run **once per host**, unless you intentionally design it to run once. Registered results (`register`) still belong to the task's original host.

When the entire play needs to run locally, `hosts: localhost` and `connection: local` are clearer. When you need to perform one action on the controller amidst remote operations, `delegate_to: localhost` is usually better suited.

## 5. Windows: WinRM or PSRP

Windows machines are typically managed by Ansible from the controller via **WinRM** (Windows Remote Management) or **PSRP** (PowerShell Remoting Protocol) instead of the SSH connection used for Linux. The two common connection plugins are:

- `ansible.builtin.winrm`: communicates over WinRM, requiring a compatible `pywinrm` library on the controller.
- `ansible.builtin.psrp`: communicates over PowerShell Remoting, requiring a compatible `pypsrp` library on the controller.

Example inventory for WinRM over HTTPS:

```yaml
---
all:
  children:
    windows:
      hosts:
        win01:
          ansible_host: 192.0.2.20
          ansible_user: automation_user
          ansible_connection: ansible.builtin.winrm
          ansible_port: 5986
          ansible_winrm_scheme: https
          ansible_winrm_transport: ntlm
```

This assumes the server has WinRM HTTPS enabled and the account is authorized. Authentication settings (NTLM, Kerberos, certificate, CredSSP, etc.) depend on system policy and compatibility. Do not put real passwords in inventories; use Ansible Vault or a proper secret management system.

On the controller, to use WinRM you may need:

```bash
python -m pip install pywinrm
ansible-galaxy collection install ansible.windows
```

Once configured and authorized, test connectivity:

```bash
ansible -i inventory-windows.yml windows -m ansible.windows.win_ping
```

`ansible.windows.win_ping` belongs to the `ansible.windows` collection and is the appropriate test for Windows. Do not use `ansible.builtin.ping` to evaluate Windows, as that module targets Python on Unix/Linux managed nodes. If choosing PSRP, configure `ansible_connection: ansible.builtin.psrp` with appropriate PSRP options, install `pypsrp`, and verify authentication/transport requirements per the plugin documentation.

In specialized deployments, Windows can also support OpenSSH and Ansible over SSH if configured accordingly; that requires additional platform-specific shell/interpreter settings. Identify **which protocol the target machine supports and match the plugin to that protocol**, rather than assuming every Windows host uses only one method.

**Security:** prefer WinRM over HTTPS with valid certificates and certificate verification. Do not disable TLS verification as a long-term workaround for connection failures; fix the certificate, CA, hostname, or authentication configuration instead.

## 6. Network Devices: network_cli, NETCONF, and httpapi

Routers, switches, and firewalls usually do not run standard Python modules like Linux servers. Ansible provides network connection plugins packaged in collections such as `ansible.netcommon`:

| Plugin | Communication Style | Suitable Task Example |
| --- | --- | --- |
| `ansible.netcommon.network_cli` | Sends CLI commands over a persistent SSH session | Running `show version` or CLI configuration on a switch |
| `ansible.netcommon.netconf` | Communicates via RPC over the NETCONF protocol | Reading/editing structured configuration on NETCONF-enabled devices |
| `ansible.netcommon.httpapi` | Calls HTTP(S) APIs per platform plugin specifications | Configuring devices providing a REST/HTTP API |

Vendor/platform collections, `ansible_network_os`, and matching modules are also required. For example, when managing Cisco IOS devices via CLI:

```bash
ansible-galaxy collection install ansible.netcommon cisco.ios
```

Example inventory `inventory-network.yml`:

```yaml
---
all:
  children:
    switches:
      hosts:
        sw01:
          ansible_host: 192.0.2.30
      vars:
        ansible_connection: ansible.netcommon.network_cli
        ansible_network_os: cisco.ios.ios
        ansible_user: netops
```

Example playbook `verify-network.yml`:

```yaml
---
- name: Read network device status via CLI
  hosts: switches
  gather_facts: false

  tasks:
    - name: Read version information
      cisco.ios.ios_command:
        commands:
          - show version
      register: device_version

    - name: Display result
      ansible.builtin.debug:
        var: device_version.stdout_lines
```

After configuring access and authentication for your real environment:

```bash
ansible-inventory -i inventory-network.yml --host sw01
ansible-playbook -i inventory-network.yml verify-network.yml
```

In this example, `show version` is processed by the device over CLI. Installing Python on the switch is not required, unlike many Linux Ansible modules. Standard `ansible_connection: ansible.builtin.ssh` **is not sufficient** to replace `network_cli` in playbooks using device-specific modules; the two plugins have different execution and interaction models even though both use SSH underneath.

Not every Cisco device behaves identically, and each device family may need specific collections, `ansible_network_os` values, authentication methods, or modules. Verify the platform's plugin/collection specifications before applying.

## 7. Where to Choose the Connection: Inventory, Playbook, or Command Line?

Ansible lets you specify connection plugins in multiple places depending on scope:

| Scope | Example | Application |
| --- | --- | --- |
| Host/group vars in inventory | `ansible_connection: ansible.builtin.ssh` | Explicitly states the method per machine group; convenient for multi-host management |
| In a playbook | `connection: ansible.builtin.local` | Selects the method for a specific play |
| Command line | `ansible -c local ...` | Quick tests when targeting a controlled scope |
| Individual task | `delegate_to: localhost` | Changes execution location for a single task without changing the entire play |

In particular, **connection variables** such as `ansible_connection` in the inventory carry Ansible variable precedence and can override the playbook's `connection:` keyword and CLI options. Therefore, when diagnosing unexpected behavior, inspect the *resolved effective value* for the host, not just a single line in the playbook.

Example group vars in an inventory:

```yaml
all:
  children:
    linux:
      vars:
        ansible_connection: ansible.builtin.ssh
      hosts:
        web01:
          ansible_host: 192.0.2.11
        web02:
          ansible_host: 192.0.2.12
```

In large projects, you can place platform settings in `group_vars/linux.yml`, `group_vars/windows.yml`, and `group_vars/switches.yml`, leaving only exceptions in host vars. A host belonging to multiple groups can receive conflicting variables; always inspect merged output before running.

Two commands to inspect configuration:

```bash
ansible-inventory -i inventory.yml --graph
ansible-inventory -i inventory.yml --host web01
```

To see which connection command Ansible actually invokes:

```bash
ansible -i inventory.yml web01 -m ansible.builtin.ping -vvv
```

For SSH, `-vvv` output typically shows the OpenSSH command and arguments used. For WinRM/PSRP or network CLI, diagnostic details vary by plugin. **Verbose logs can contain hostnames, accounts, or sensitive environment details**, so never post raw logs on public channels.

### Criteria for Choosing a Plugin

Selection workflow:

1. **What is the target?** Linux, localhost, Windows, router/switch, or an API service.
2. **Which management protocol is enabled and allowed?** SSH, WinRM/PSRP, NETCONF, HTTP API, or no remote connection needed.
3. **What runtime do the intended modules require?** Python on target Linux, PowerShell on Windows, CLI on a switch, or SDK/API on the controller.
4. **Are the plugin and collection installed at compatible versions?** Check `ansible-doc -t connection -l` and collection documentation.
5. **Have the connection path and access permissions been tested?** Verify network reachability, keys/certificates, and permissions before operating at scale.

## 8. Troubleshooting Common Errors

| Symptom | Likely Cause | Check and Resolution |
| --- | --- | --- |
| Playbook with `connection: local` modifies controller files instead of the server | `local` was assigned to a remote host | Inspect resolved `ansible_connection`, switch back to the target's plugin, and test in a safe environment |
| Linux SSH succeeds, but `ansible.builtin.ping` fails on interpreter | Python on Linux host is missing/incompatible or wrong interpreter selected | Check Python on the managed node, use `raw` to inspect if needed, set `ansible_python_interpreter` accurately |
| `UNREACHABLE` or SSH `Permission denied` | Wrong user/key, network, firewall, host key, or bastion | Test manual SSH, inspect inventory and SSH config, use `-vvv` |
| Running `win_ping` reports module not found | `ansible.windows` not installed or wrong FQCN | Install the right collection and verify with `ansible-doc ansible.windows.win_ping` |
| Cannot connect over WinRM or auth/TLS error | WinRM service, port 5986, certificate, user, or controller library not ready | Check HTTPS/certificate/port, permissions, and `pywinrm` library; keep TLS verification enabled |
| Device reports missing `network_cli` or `ios_command` | Missing `ansible.netcommon`/`cisco.ios` collection or incompatible version | Check `ansible-galaxy collection list`, `ansible-doc`, and platform docs |
| Network module fails even though SSH to switch works | Plain `ssh` selected instead of `network_cli`, wrong `ansible_network_os`, wrong privilege mode | Use the right plugin and platform OS, inspect connection logs and device permissions |
| No network error, yet API task returns `403` | API received the request, but account lacks permissions | Check API token/permissions and module execution location; do not switch to SSH arbitrarily |
| Changing `connection:` in playbook has no effect | `ansible_connection` from host/group vars has higher precedence | Inspect `ansible-inventory --host` and configuration variable sources |

**Distinguish connection errors from task errors:** `UNREACHABLE` generally points to transport/authentication, whereas a task reporting `FAILED` after connecting may stem from module behavior, permissions, configuration, or input data. Not every `FAILED` error requires changing the connection plugin.

## 9. Comprehensive Practice Exercise

You are automating four targets: `web01` (Linux over SSH), `localhost` (control node), `win01` (Windows over WinRM), and `sw01` (network device over CLI). Identify the plugin before writing playbooks.

| Target | Recommended Connection | Verification Check |
| --- | --- | --- |
| `web01` | `ansible.builtin.ssh` | `ansible.builtin.ping` |
| `localhost` | `ansible.builtin.local` | `ansible.builtin.command: hostname` |
| `win01` | `ansible.builtin.winrm` | `ansible.windows.win_ping` |
| `sw01` | `ansible.netcommon.network_cli` and matching network OS | Platform module running `show version` |

Proceed according to the access level you have available:

1. **Without remote machines:** run `smoke-local.yml`, and record the hostname and Python path used on the control node.
2. **With a test Linux machine:** create an inventory for `web01`, run `ansible.builtin.ping`, then retrieve its hostname via a playbook.
3. **With an authorized Windows host or switch:** verify collections and libraries, pick the right plugin, and run the corresponding check task.
4. Explain the consequence of setting `ansible_connection: local` for `web01`, and why succeeding with plain SSH to a switch does not guarantee network modules will run properly.
5. Verify before any real change: validate hosts, connectivity, inventory scope, and `--syntax-check`; for supported modules, use `--check --diff` and evaluate dry-run limitations.

**Completion criteria:** you can choose a plugin based on the target's protocol/environment, state where tasks execute, configure the inventory properly, verify plugins with appropriate commands, and separate connection errors from module errors.

## References

- [Ansible — Connection plugins](https://docs.ansible.com/ansible/latest/plugins/connection.html): mechanism for selecting and configuring connection plugins.
- [Ansible — Using variables / connection variables](https://docs.ansible.com/ansible/latest/reference_appendices/general_precedence.html): precedence across keywords, CLI options, and connection variables.
- [Ansible — Windows connection options](https://docs.ansible.com/ansible/latest/os_guide/windows_winrm.html): Windows/WinRM requirements.
- [Ansible — Network Getting Started](https://docs.ansible.com/ansible/latest/network/getting_started/index.html): network CLI, NETCONF, and platform plugins.
- [Ansible — Delegation](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_delegation.html): distinguishing `delegate_to` from per-host execution.
