# Distinguishing the Control Node from Managed Windows Hosts

In Ansible, the **control node** is where the operator runs Ansible commands, reads playbooks and inventories, and orchestrates work. A **managed node** is a machine that Ansible connects to in order to read state or change configuration. When the managed node is **Windows**, these two roles differ especially clearly: the control node typically runs Ansible in a Linux/macOS environment, while Windows executes the tasks sent to it over a remote connection, usually **WinRM** or **PSRP**.

Part of the **Windows** chapter in the infrastructure configuration automation learning path, this lesson helps you avoid confusing the machine running the Ansible tool with the machine affected by the playbook. Properly distinguishing the two sides helps you design inventories, configure connections, choose modules, manage variables and Vault, test changes before running, and consistently operate multiple Linux and Windows hosts.

## 1. Learning Objectives

After this lesson, you will be able to:

- State the responsibilities of the **control node** and the **Windows managed node**.
- Explain why Ansible does not need a full installation on every managed Windows host.
- Identify the roles of Python on the control node, PowerShell on Windows, and the WinRM/PSRP protocols.
- Distinguish Windows modules from Linux/Unix modules.
- Read a Windows inventory and identify the connection and authentication sections.
- Run a safe connectivity test example using `ansible.windows.win_ping`.
- Troubleshoot basic networking, authentication, certificate, and module errors.

## 2. The Two Core Roles in Ansible Architecture

Ansible operates primarily on an **agentless** model: the control node orchestrates, while target machines typically do not need to run a persistent Ansible agent process.

```mermaid
flowchart LR
    U["Operator / CI"] --> C["Control node<br/>Ansible + Python<br/>playbook, inventory, Vault"]
    C -->|"WinRM / PSRP<br/>typically HTTPS 5986"| W1["Windows managed node 01<br/>WinRM + PowerShell"]
    C -->|"WinRM / PSRP"| W2["Windows managed node 02<br/>WinRM + PowerShell"]
    C -->|"SSH (example)"| L["Linux managed node<br/>SSH + Python"]
    W1 --> R1["Services, registry,<br/>files, and packages"]
    W2 --> R2["Services, registry,<br/>files, and packages"]
```

The control node and managed nodes may reside on two different operating systems, in two different network zones, or belong to different environments. Ansible uses the **inventory** to know which hosts to connect to and uses the appropriate **connection plugin** for each group of hosts.

| Criterion | Control node | Windows managed node |
| --- | --- | --- |
| Role | Orchestrates automation | Receives and executes tasks on Windows |
| Common operating system | Linux/macOS or a supported POSIX environment | Windows Server or Windows client compatible with the Ansible version |
| Key components | `ansible-core`, Python, collections, and connection tools | PowerShell, remoting mechanism, and OS privileges |
| Contains playbooks/inventory? | Typically yes, or pulled from Git/CI | Typically not needed |
| Initiates connections | Yes | Accepts connections according to policy |
| Directly affects which files/services? | Local files or actions delegated to the controller | Files, registry, services, and configuration of the target Windows host |
| Needs an Ansible agent installed? | Not applicable; this is where Ansible runs | Typically **no** |
| Needs Python installed to run Windows modules? | **Requires Python** for Ansible and dependencies | Most Windows modules run via PowerShell and **do not require Python on the target Windows host** |

### What does the control node actually do?

The control node performs tasks such as:

1. Reading `ansible.cfg`, inventory, `group_vars`, `host_vars`, and passed-in variables.
2. Loading playbooks, roles, collections, plugins, Jinja2 templates, and Vault data.
3. Deciding which tasks apply to which hosts based on `hosts`, `when`, tags, `serial`, and other rules.
4. Selecting the connection plugin and connecting to target machines.
5. Sending the data and logic required for Windows to execute the task, collecting results, displaying `ok`/`changed`/`failed`, and summarizing reports.

For tasks that need to encrypt/decrypt Ansible Vault variables, **Ansible processes Vault data on the controller side**, then supplies the required values to the task. Therefore, repository read permissions, Vault password clients, and the CI system on the control node are all important parts of the security model.

### What does the Windows managed node actually do?

The target Windows machine provides remote connectivity and executes tasks, such as:

- Creating directories and copying files with `ansible.windows.win_file` and `ansible.windows.win_copy`.
- Rendering configuration templates to Windows with `ansible.windows.win_template`.
- Managing services via `ansible.windows.win_service`.
- Modifying the registry with `ansible.windows.win_regedit`.
- Installing compatible packages via `ansible.windows.win_package`.
- Running Windows commands with `ansible.windows.win_command`, `ansible.windows.win_shell`, or handling PowerShell with `ansible.windows.win_powershell`.

The permissions available to tasks depend on the connection account, authentication method, remoting policy, and appropriate privilege escalation mechanism. **The control node does not automatically gain Windows administrative privileges** simply because Ansible is installed.

## 3. Where Does Ansible Run When Managing Windows?

A common misconception is thinking that because the target is Windows, Ansible must be installed on Windows and `ansible-playbook` run there.

In reality:

- The **Ansible control node** should be an environment supported by your `ansible-core` version, usually Linux or macOS. Ansible does not run **natively** on Windows as an application installed and used like a standard Windows program.
- A physical Windows machine can provide a **Linux environment**, such as WSL, to practice with Ansible. In that case, Ansible actually runs **inside Linux**, which does not turn Windows into a native Ansible control node. You must check WSL support levels and limitations for the Ansible version in use; for production, use an officially documented controller environment.
- A **Windows managed node** is a separate Windows machine with remoting, PowerShell, and appropriate permissions; it is not the Ansible orchestration host.
- The control node can run inside a VM, container, or CI runner, as long as that environment meets Ansible requirements and can connect to the managed nodes.

Real-world example: an operations team uses a Linux CI runner to execute playbooks from Git, managing 20 Windows Servers over WinRM and 40 Linux servers over SSH. There is **one orchestration point**, while hosts use **different connection plugins and modules**.

## 4. Protocols: WinRM, PSRP, and SSH

Ansible needs a way to communicate with Windows. Two common choices are **WinRM** and **PSRP**:

| Connection method | Role | Dependency typically needed on control node | Notes |
| --- | --- | --- | --- |
| `ansible.builtin.winrm` | WinRM connection to execute Windows modules | Python library `pywinrm` | Widely used, with many authentication options |
| `ansible.builtin.psrp` | Connection based on PowerShell Remoting Protocol | Python library `pypsrp` | Authentication and options configured according to the PSRP plugin |
| `ansible.builtin.ssh` | SSH to Windows with a configured OpenSSH Server | SSH client and an Ansible version supporting this connection path | Differences in shell, host configuration, and requirements; do not blindly switch a Windows host to SSH |

In this lesson, we use **WinRM over HTTPS** because it makes the boundary between both sides clear. Some common parameters:

| Parameter | Meaning |
| --- | --- |
| TCP **5985** | Commonly used WinRM HTTP port; only use if security design and organizational policy allow |
| TCP **5986** | Commonly used WinRM HTTPS port |
| `ansible_connection` | Selects the connection plugin for the host |
| `ansible_winrm_transport` | Selects the authentication mechanism for WinRM, such as `ntlm` or `kerberos` when supported |
| `ansible_winrm_scheme` | Selects `http` or `https` |
| `ansible_winrm_server_cert_validation` | Configures TLS certificate validation when using HTTPS |

**HTTPS protects the transport channel** and requires a verifiable server certificate; authentication mechanisms such as NTLM, Kerberos, or client certificates have their own requirements. Do not choose Basic over HTTP or disable TLS verification just to make an example work. In real HTTPS usage, configure a certificate matching the hostname and a proper trust chain.

### Separating the connection layer and the execution layer

An invocation such as:

```bash
ansible -i inventories/windows/hosts.yml windows -m ansible.windows.win_ping
```

is understood in sequence as:

1. **The controller** reads the inventory and selects the `windows` group.
2. **The controller** uses the connection plugin configured for the group (for example, `winrm`) and the corresponding credentials.
3. **The Windows machine** receives the task via the remoting service; PowerShell executes the module.
4. **The controller** receives the module result and aggregates the status.

The `ansible.windows.win_ping` command **does not send ICMP ping packets** like the OS `ping` command. It is a test of Ansible's ability to connect and run a module on Windows.

## 5. Minimum Requirements on Each Side

### On the control node

Prepare:

- Python and `ansible-core` or a compatible Ansible distribution.
- The `ansible.windows` collection when using `ansible.windows.*` modules; if installing bare `ansible-core`, this collection usually must be installed separately.
- The Python dependency for the connection plugin: `pywinrm` for WinRM, `pypsrp` for PSRP.
- Network access to the Windows remoting endpoint and an allowed authentication mechanism.
- Securely accessible playbooks, inventory, credentials, and appropriate role/collection versions.

Example commands on a **Linux/macOS control node** (illustrating a learning environment):

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install ansible-core pywinrm
ansible-galaxy collection install ansible.windows

ansible --version
ansible-galaxy collection list
```

In real-world projects, pin dependency versions and use an appropriate execution environment so CI and operators' machines produce consistent results. This example focuses on the architectural flow and therefore does not pin a single Ansible version.

### On the Windows managed node

The target machine needs:

- A Windows and PowerShell version listed as supported by Ansible/the collection.
- WinRM/PowerShell Remoting or Windows OpenSSH properly configured for the chosen connection plugin.
- Network listener, firewall, and routing allowing access from the controller.
- An account with remote logon rights and permissions to perform the requested changes.
- A valid server certificate and TLS configuration if using WinRM HTTPS.

**Windows does not need `ansible-playbook`, `ansible-galaxy`, or a persistent Ansible agent installed** to receive normal Windows tasks. Python does not need to be installed on Windows just to use `win_ping`, `win_service`, or `win_copy`.

An administrator can check the readiness of Windows Remoting on the target machine itself using PowerShell:

```powershell
Get-Service -Name WinRM
winrm enumerate winrm/config/listener
```

These two commands **only view status**. They do not automatically create an HTTPS listener. If there is no HTTPS listener, appropriate certificate, or suitable firewall rule, you must configure them according to your organization's Windows administration guidelines before using the port 5986 example. The `Enable-PSRemoting -Force` command typically sets up basic remoting and **does not automatically create a standard HTTPS listener with a trusted certificate**.

## 6. Sample Inventory: Windows as Target, Linux as Controller

Suppose the repository on the control node has:

```text
windows-lab/
├── ansible.cfg
├── inventories/
│   └── windows/
│       ├── hosts.yml
│       └── group_vars/
│           └── windows/
│               └── vault.yml    # encrypted with Ansible Vault
└── playbooks/
    └── windows-check.yml
```

File `inventories/windows/hosts.yml`:

```yaml
---
all:
  children:
    windows:
      hosts:
        win-lab.example.test:
          ansible_host: win-lab.example.test
      vars:
        ansible_connection: ansible.builtin.winrm
        ansible_port: 5986
        ansible_winrm_scheme: https
        ansible_winrm_transport: ntlm
        ansible_winrm_server_cert_validation: validate
        ansible_user: 'LAB\ansible_runner'
```

**Explanation of fields:**

- `windows` is an **inventory group name** we chose, not a special setting that automatically enables Windows mode.
- `win-lab.example.test` is an **illustrative** hostname; replace it with a resolvable DNS name matching the HTTPS certificate in a real system.
- `ansible_connection: ansible.builtin.winrm` tells the **controller** how to connect to this host.
- `ansible_port: 5986` and `ansible_winrm_scheme: https` specify the HTTPS endpoint; the endpoint must exist on Windows and be allowed by the firewall.
- `ansible_winrm_transport: ntlm` illustrates one authentication method; systems using a domain and Kerberos can choose another method when properly prepared.
- `ansible_winrm_server_cert_validation: validate` requires certificate validation; do not disable it just to bypass trust errors.
- `ansible_user` is the target Windows account. The example uses `LAB\ansible_runner`, assuming a corresponding domain account.

**Do not put Windows passwords in plaintext in the inventory.** The next example uses Ansible Vault to provide `ansible_password`.

### Separating passwords from the inventory file

On the controller, create the `inventories/windows/group_vars/windows/` directory first, then create the Vault file:

```bash
ansible-vault create --vault-id lab@prompt \
  inventories/windows/group_vars/windows/vault.yml
```

In the Vault editor, enter YAML containing the **actual Windows password for your test environment**, for example:

```yaml
---
ansible_password: "MAT_KHAU_WINDOWS_CUA_BAN"
```

The string above is only a **placeholder**, not a valid password. When you save and exit the editor, Ansible Vault encrypts the file contents; do not commit a Vault password file, and do not store plaintext passwords in playbooks, terminal logs, or CI artifacts.

There are **two types of passwords** here:

1. The **Vault** password entered at `lab@prompt` so Ansible can read the encrypted variable file on the controller.
2. The **`ansible_password`** value inside the decrypted file used to log in to Windows over WinRM.

These two passwords have completely different roles; knowing the Vault password does not create a Windows account.

If you do not want to enter it manually in CI, you can retrieve the Vault password from an authorized password client/secret manager; at the same time, protect the Windows credentials and restrict the scope of machines CI is permitted to manage.

## 7. Windows Check Playbook: Runs on Controller, Acts on Windows Host

Create `playbooks/windows-check.yml` on the controller:

```yaml
---
- name: Check Windows connection and info
  hosts: windows
  gather_facts: false

  tasks:
    - name: Verify an Ansible module can run on Windows
      ansible.windows.win_ping:

    - name: Read hostname using a Windows command
      ansible.windows.win_command: hostname
      register: windows_hostname
      changed_when: false

    - name: Display hostname without printing password
      ansible.builtin.debug:
        msg: "Windows machine returned: {{ windows_hostname.stdout | trim }}"
```

On the **control node**, from the repository root directory:

```bash
ansible-inventory -i inventories/windows/hosts.yml --graph
ansible-playbook -i inventories/windows/hosts.yml \
  playbooks/windows-check.yml --syntax-check

ansible-playbook -i inventories/windows/hosts.yml \
  playbooks/windows-check.yml --vault-id lab@prompt
```

Expected results when networking, remoting, credentials, and modules are all properly configured:

- `win_ping` returns success (typically with `ping: pong`), proving connectivity and Windows module execution.
- `win_command: hostname` runs **on the target Windows machine**, not on the controller.
- The `debug` task displays the machine name to the operator and does not print login secrets.

**The example cannot run by itself in an empty lab**: you need a working Windows host, an HTTPS listener, a trusted certificate, the right account, and connection permissions. This is an example to read and apply in a prepared environment, not a script that sets up WinRM automatically.

### Note on where tasks execute

The name `ansible.builtin.debug` has the `ansible.builtin` prefix, but that does **not** mean the task is sent to Windows like a Linux Python module. It is an action that processes messages on the Ansible side; it can read the output of a Windows task and display it on the controller.

Conversely, `ansible.windows.win_command: hostname` executes the command on the Windows machine. If you write `ansible.builtin.command: hostname` and expect it to run as it does on Linux, you may encounter errors because that module is not an execution module designed for Windows.

## 8. Comparing Modules and Paths: Linux vs. Windows

| Task | Linux/Unix managed node (typical) | Windows managed node (typical) |
| --- | --- | --- |
| Test module execution | `ansible.builtin.ping` | `ansible.windows.win_ping` |
| Execute command | `ansible.builtin.command` | `ansible.windows.win_command` |
| Execute shell script | `ansible.builtin.shell` | `ansible.windows.win_shell` or `win_powershell` |
| Create directory/file | `ansible.builtin.file` | `ansible.windows.win_file` |
| Copy file | `ansible.builtin.copy` | `ansible.windows.win_copy` |
| Use template | `ansible.builtin.template` | `ansible.windows.win_template` |
| Manage service | `ansible.builtin.service` | `ansible.windows.win_service` |
| Manage package | `ansible.builtin.package` | `ansible.windows.win_package` or appropriate Windows toolset |
| Common target path | `/etc/example/app.conf` | `C:\ProgramData\ExampleApp\app.ini` |

Example task creating a directory on Windows:

```yaml
- name: Create data directory on Windows
  ansible.windows.win_file:
    path: 'C:\ProgramData\ExampleApp'
    state: directory
```

The value after `path:` is a path **on the target Windows machine**, not a path on the control node.

### Where do templates run?

The example below typically lives inside a role:

```yaml
- name: Render application config onto Windows
  ansible.windows.win_template:
    src: app.ini.j2
    dest: 'C:\ProgramData\ExampleApp\app.ini'
```

- `src: app.ini.j2` is the template looked up from the **project/role on the controller**.
- Jinja2 and Ansible variables are processed within Ansible's orchestration flow.
- `dest: 'C:\ProgramData\ExampleApp\app.ini'` is the **output file path on Windows**.
- If the template contains tokens, design target file permissions and use `no_log: true`/`diff: false` where appropriate to avoid exposing data.

Distinguishing **source on the controller** from **destination on the managed node** also applies to many other modules. However, some modules have a `remote_src` option that allows the source to reside on the target machine; always read the specific module's parameters instead of assuming every `src` is on the controller.

## 9. One Control Node Managing Both Linux and Windows

Ansible does not require creating a separate controller for each operating system. You can group the inventory and split plays by host type:

```yaml
---
- name: Check Linux machines
  hosts: linux
  gather_facts: false
  tasks:
    - name: Verify SSH and Python on Linux
      ansible.builtin.ping:

- name: Check Windows machines
  hosts: windows
  gather_facts: false
  tasks:
    - name: Verify WinRM and PowerShell on Windows
      ansible.windows.win_ping:
```

The prerequisite is that the inventory already defines `linux` and `windows` groups, each with the proper connection/authentication settings. For example, Linux hosts typically use `ansible_connection: ansible.builtin.ssh` (often the default), while Windows hosts in this lesson use `ansible_connection: ansible.builtin.winrm`.

When managing multiple environments, layer your parameters cleanly:

- Inventory/`group_vars`: protocol, host, port, account, and related variables.
- Roles/collections: task content tailored to the operating system.
- Vault/secret manager: WinRM passwords, SSH keys, tokens; do not commit plaintext passwords.
- Playbooks: selection of host groups and tasks to apply.
- Pipeline: execution tooling on the controller, deployment permissions, logs, and approval workflows.

A playbook can reuse high-level business logic, but you should not force the same service or file module across both operating systems when their behavior is incompatible.

## 10. Security Responsibilities Exist on Both Sides

### Controller-side security

- Restrict read permissions on inventories, Vault files, and secret backends; prefer dedicated CI accounts.
- Pin versions of `ansible-core`, collections, and connection plugin Python dependencies.
- Use Git/PRs to review logic changes; audit tasks with `delegate_to: localhost` or `connection: local` because they can act directly on the controller.
- Avoid outputting `ansible_password`, decrypted Vault values, or diffs containing secrets to logs, tickets, or artifacts.

### Windows-side security

- Use HTTPS properly or a remoting method secured according to policy; manage certificates, firewalls, and authenticated identities.
- Grant only the Windows permissions needed to complete the job, separating lab, staging, and production permissions.
- Restrict which machines are permitted to connect to the WinRM listener, and review audit logs and remoting events.
- Understand that `become: true` on Windows has different behavior and requirements than on Unix; do not assume every Windows account has privileges like `sudo` on Linux.
- For registry, service, or package changes, test first and evaluate recovery options before rolling out widely.

Because this is an agentless model, **having no agent installed** does not mean **having no attack surface**. WinRM/PSRP, connection accounts, and controller permissions must still be governed.

## 11. Checking Before Modifying Windows Configuration

Before running tasks that can modify machines, verify in layers:

1. **Check inventory:** use `ansible-inventory --graph` and `--list-hosts` to see which hosts will be selected.
2. **Check structure:** use `--syntax-check` with the right playbook and collection versions; verify Windows module requirements separately.
3. **Check connectivity:** run `ansible.windows.win_ping` on a test host with the proper credentials.
4. **Dry run:** apply `--check --diff` for modules that support it, on staging or a narrow scope; read each module's check-mode documentation.
5. **Limit rollout:** use `--limit` and consider `serial` when updating multiple Windows servers.
6. **Post-run verification:** check service status, registry, configuration files, and applications on the target machine; record the deployed playbook version.

Example:

```bash
ansible-playbook -i inventories/windows/hosts.yml \
  playbooks/windows-check.yml --list-hosts

ansible-playbook -i inventories/windows/hosts.yml \
  playbooks/windows-check.yml --check --diff --limit win-lab.example.test \
  --vault-id lab@prompt
```

**Note:** `--check` is not a perfect simulation of all Windows modules; unsupported modules may be skipped or fail to provide enough predictive data. A task with `check_mode: false` can execute for real even when `--check` is passed. `--diff` can also expose secrets if the playbook renders sensitive data. Read the playbook logic before using these options on critical machines.

## 12. Common Errors and How to Identify Which Side Is at Fault

| Symptom | Side to check first | Common cause |
| --- | --- | --- |
| `ansible-playbook` not found | **Control node** | Ansible not installed, virtualenv not activated, wrong PATH |
| `No module named winrm` or Python dependency error | **Control node** | `pywinrm` not installed in the right Python environment |
| `couldn't resolve module/action 'ansible.windows.win_ping'` | **Control node** | `ansible.windows` collection not installed or wrong FQCN/collection path |
| Cannot resolve Windows hostname | Controller / DNS / inventory | Wrong `ansible_host` or unreachable DNS |
| `Connection timeout` to 5986 | Network and **Windows managed node** | WinRM listener not running, blocked by firewall, wrong port, or no route |
| TLS certificate verify failed | Windows TLS and controller trust store | Untrusted self-signed certificate, wrong hostname, or CA issue |
| HTTP 401 / authentication failed | Windows identity and WinRM | Wrong username/password, missing permissions, or incompatible transport |
| `win_ping` succeeds but `win_service` fails | **Windows managed node** | Insufficient permissions, service does not exist, policy, or invalid parameters |
| `ansible.builtin.command` module fails on Windows | Playbook/module selection | Mistakenly using a Unix module instead of `ansible.windows.win_command` |
| `--syntax-check` passes but real run fails | Windows runtime or runtime data | Valid syntax does not guarantee listener, permissions, paths, and services |

An effective root-cause method is to identify **the step where the failure occurs**:

1. Ansible fails to start → check the controller and Python environment.
2. Module not found → check collections and FQCN usage.
3. Cannot connect to host → check inventory, hostname, port, firewall, and listener.
4. Connected but authentication fails → check credentials, transport, TLS, and policy.
5. `win_ping` works but configuration task fails → check module, permissions, variable values, and Windows state.

During diagnosis, you can increase verbosity with `-v`/`-vv` when needed, but avoid logging or sharing output containing sensitive information. Do not post passwords, Vault secrets, or full authentication logs to public issues.

## 13. Practice Exercise: Reading a Setup and Predicting Where Execution Happens

Suppose the operator is on a Linux machine named `automation-runner`, with Ansible and an inventory configured for the Windows host `win-lab.example.test`. For each step, determine whether the **controller** or the **Windows managed node** is responsible.

| Step | Where does it run? | Explanation |
| --- | --- | --- |
| Run `ansible-playbook -i ...` | Controller | Operator/CI starts Ansible |
| Read `inventories/windows/hosts.yml` | Controller | Ansible determines target host and transport |
| Read/decrypt Vault variable file | Controller | Supplies required data to the task |
| Use `pywinrm` to establish connection | Controller | Python library provides WinRM communication |
| Receive WinRM request | Target Windows | Remoting service processes the request |
| Run `win_command: hostname` | Target Windows | Module executes the Windows command |
| Create `C:\ProgramData\ExampleApp` | Target Windows | Filesystem change on the target host |
| Aggregate `ok`/`changed`/`failed` results | Controller | Ansible displays results for the whole play |

### Extension exercises

1. Which command checks Ansible and the Python environment on the controller?
2. When `ansible.windows.win_ping` fails due to a TLS certificate error, should you switch to `ansible.builtin.ping`? Why or why not?
3. Why can the same control node manage both Windows and Linux?
4. In a playbook using `ansible.windows.win_template`, on which two sides do `src` and `dest` typically reside?
5. When `win_ping` succeeds but a Windows Service management task returns Access Denied, where should you investigate?
6. A Windows laptop has WSL installed and runs Ansible inside Ubuntu. Which operating system is executing `ansible-playbook`?

**Suggested answers:**

1. On the controller, run `ansible --version` and inspect the Python environment/collections in use.
2. No. `ansible.builtin.ping` is a test module for Unix-style managed nodes; a TLS error is a connection-channel/CA/hostname issue, not a ping module selection error.
3. The controller chooses the connection plugin and modules per host/play; Windows can use WinRM/PSRP and Linux can use SSH.
4. Typically `src` is a template file on the controller; `dest` is a path on the target Windows machine.
5. Check the Windows account's privileges and policies, permissions required for the service, and `win_service` module behavior on the target machine.
6. **Linux inside WSL** runs Ansible. Having a physical host running Windows does not mean the Ansible process runs as a native Windows control node.

## 14. Key Takeaways

- **The control node** runs Ansible, holds playbooks/inventory, processes variables, and orchestrates connections; it typically uses a supported Linux/macOS environment.
- **The Windows managed node** receives tasks over WinRM/PSRP or an appropriate connection, executes PowerShell, and modifies Windows configuration; it typically **needs no Ansible agent or Python**.
- **WinRM/PSRP is the connection layer**, and **`ansible.windows.*` is the module/task layer**. The `win_ping` module tests module execution, not ICMP ping.
- **Paths and secrets have clear locations:** templates usually live on the controller, `C:\...` paths in `dest` live on Windows, and authentication passwords must be protected.
- **One controller can manage multiple host types** if inventories, collections, connection plugins, and permissions are properly configured.
- **Verify in layers:** Ansible/Python → collections → network/remoting → authentication → Windows permissions/tasks, then test changes on a narrow scope before rolling out.

### References

- [Ansible Documentation — Using Ansible and Windows](https://docs.ansible.com/ansible/latest/os_guide/intro_windows.html): overview of Windows management capabilities and architectural requirements.
- [Ansible Documentation — Setting up a Windows host](https://docs.ansible.com/ansible/latest/os_guide/windows_setup.html): Windows prerequisites, PowerShell, and remoting.
- [Ansible Documentation — Windows Remote Management](https://docs.ansible.com/ansible/latest/os_guide/windows_winrm.html): WinRM, authentication, HTTPS, and connection options.
- [Ansible Documentation — Windows SSH](https://docs.ansible.com/ansible/latest/os_guide/windows_ssh.html): SSH connection option for Windows.
- [Ansible Documentation — ansible.windows collection](https://docs.ansible.com/ansible/latest/collections/ansible/windows/index.html): dedicated modules for Windows.
- [Ansible Documentation — Control node and managed nodes](https://docs.ansible.com/ansible/latest/getting_started/basic_concepts.html): foundational concepts on control nodes, managed nodes, and inventories.
