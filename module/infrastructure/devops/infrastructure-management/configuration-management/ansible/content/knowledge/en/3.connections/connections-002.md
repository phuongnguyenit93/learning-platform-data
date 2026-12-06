# Configuring `ansible_host`, `ansible_user`, and Connection Ports

## Learning Objectives

After this lesson, you will be able to:

- Distinguish between the **inventory host name** and the **actual address Ansible connects to**.
- Properly configure `ansible_host`, `ansible_user`, and `ansible_port` when managing Linux machines over SSH.
- Declare connection variables in INI inventories, YAML inventories, `group_vars`, and `host_vars` while keeping them maintainable at scale.
- Explain the precedence order among inventory variables, `remote_user`, the `-u` option, and `--extra-vars`.
- Inspect effective configuration, recognize connection errors, and handle credentials securely.

## 1. Three Parameters That Determine Where and As Whom Ansible Connects

In connection lessons, four questions need to be separated:

1. **Which machine in the inventory is being targeted?** That is the identifier such as `web01`; Ansible uses this name to select hosts and display results.
2. **Which address is actually contacted?** `ansible_host` is the hostname or IP address of the connection target.
3. **Which account is used to log in?** `ansible_user` specifies the username connecting to the target machine.
4. **Which service port is used?** `ansible_port` specifies the port of the connection protocol.

For example, a Linux machine has the friendly name `web01` in the inventory, but SSH actually runs on `192.0.2.21:2222` and only allows the `deploy` account to log in:

```ini
[web]
web01 ansible_host=192.0.2.21 ansible_user=deploy ansible_port=2222
```

How to read it:

```text
Inventory name: web01
            │
            ├── ansible_host = 192.0.2.21  → target address
            ├── ansible_port = 2222        → SSH port on target
            └── ansible_user = deploy      → login account
                                              │
                                              ▼
                                  SSH → deploy@192.0.2.21:2222
```

Equivalent in connection meaning to the manual SSH command:

```bash
ssh -p 2222 deploy@192.0.2.21
```

Prerequisites: the control node must have network reachability to the target, the target must have an SSH service listening on that port, and the account must be authorized to authenticate. **Setting `ansible_port: 2222` only changes the port Ansible uses to connect; it does not automatically reconfigure `sshd` or open ports on the firewall.**

Addresses in the `192.0.2.0/24`, `198.51.100.0/24`, and `203.0.113.0/24` ranges in this lesson are for documentation illustration only. Replace them with real addresses in your practice environment.

## 2. Exact Meaning of Each Variable

| Component | Function | Example | Value When Undeclared |
| --- | --- | --- | --- |
| `inventory_hostname` | Identifier of the host in the inventory (a special variable, not a connection setting) | `web01` | The exact host name you defined in the inventory |
| `ansible_host` | IP address or DNS name used by the connection plugin to connect | `192.0.2.21` | Usually defaults to the host name in the inventory |
| `ansible_user` | Login username per connection plugin | `deploy` | Usually the user running Ansible or a value determined by configuration/plugin |
| `ansible_port` | Target port per connection plugin | `2222` | For standard SSH, `22` |
| `ansible_connection` | Selects the connection mechanism | `ssh`, `winrm`, `network_cli`, `local` | For Unix-like machines, typically `ssh` |

### `ansible_host`: Target Address, Not Necessarily the Inventory Name

Example:

```yaml
all:
  hosts:
    app_blue:
      ansible_host: app01.internal.example
    app_green:
      ansible_host: 192.0.2.31
```

Here, `app_blue` and `app_green` are the names used to select hosts (e.g., `ansible -i inventory.yml app_blue ...`). Ansible resolves `app01.internal.example` or connects to `192.0.2.31` during execution.

This separation is useful when you want to maintain stable inventory names in playbooks even if target IPs or DNS names change, or when using dynamic inventory. Avoid creating two different names pointing to the same machine and running both simultaneously if concurrent runs could cause conflicting changes.

### `ansible_user`: Connection Account

With SSH, `ansible_user: deploy` means Ansible attempts to log into the `deploy` account on the target machine. It does **not** mean all tasks run with `root` privileges.

- `ansible_user` or `remote_user` relates to the **login account**.
- `become: true` with `become_user: root` relates to **privilege escalation after connecting**.
- The SSH key must be accepted by the target for the right account. A key valid for `admin` is not necessarily valid for `deploy`.

Example separating login and privilege escalation:

```yaml
---
- name: Manage configuration with sudo privileges
  hosts: web
  remote_user: deploy
  become: true
  become_user: root
  tasks:
    - name: Ensure application directory exists
      ansible.builtin.file:
        path: /opt/demo-app
        state: directory
        mode: "0755"
```

If a host defines `ansible_user` in the inventory, that variable can override `remote_user` in the playbook according to Ansible precedence rules. The `deploy` account must still have permission to use the appropriate escalation mechanism on the target machine.

### `ansible_port`: Connection Protocol Port

Example:

```yaml
web01:
  ansible_host: 192.0.2.21
  ansible_user: deploy
  ansible_port: 2222
```

Port `2222` is used by Ansible instead of the default SSH port `22`. In practice, a machine may listen for SSH on `22`, `2222`, or another port configured by an administrator. Do not use `ansible_port` to represent an application's HTTP port (such as 8080) when Ansible still manages the host via SSH on port 22.

All three variables `ansible_host`, `ansible_user`, and `ansible_port` are **connection variables**. Specific values and defaults must be understood in the context of the connection plugin in use. For example, Windows over WinRM does not share the same protocol and port assumptions as Linux over SSH.

## 3. Declaring in INI or YAML Inventory

Ansible supports multiple inventory formats. The following two approaches produce an equivalent configuration.

### INI Example

Create `inventory.ini`:

```ini
[web]
web01 ansible_host=192.0.2.21 ansible_user=deploy ansible_port=2222
web02 ansible_host=192.0.2.22 ansible_user=deploy ansible_port=22

[db]
db01 ansible_host=db01.internal.example ansible_user=dba ansible_port=22
```

In INI syntax, values immediately following each host are host variables. If multiple machines share common settings, you can move them to the `[web:vars]` group section:

```ini
[web]
web01 ansible_host=192.0.2.21
web02 ansible_host=192.0.2.22 ansible_port=22

[web:vars]
ansible_connection=ssh
ansible_user=deploy
ansible_port=2222
```

Here `web01` inherits port 2222 from the `web` group, while `web02` has its own value of 22. **Host variables take precedence over variables assigned directly to a group in the inventory** when there is a conflict.

### YAML Example

Create `inventory.yml` with an equivalent effective configuration:

```yaml
---
all:
  children:
    web:
      vars:
        ansible_connection: ssh
        ansible_user: deploy
        ansible_port: 2222
      hosts:
        web01:
          ansible_host: 192.0.2.21
        web02:
          ansible_host: 192.0.2.22
          ansible_port: 22
    db:
      hosts:
        db01:
          ansible_host: db01.internal.example
          ansible_user: dba
          ansible_port: 22
```

Reading the YAML tree:

- `all.children` contains the `web` and `db` groups.
- `web.vars` defines shared configuration for the `web` group.
- `web.hosts.web01` and `web.hosts.web02` are the machines in the group.
- `web.hosts.web02.ansible_port: 22` overrides the port value 2222 inherited from `web.vars`.

YAML is more convenient when configurations have many variables and nested structures. With INI, values on the host line may be interpreted into different data types compared to `:vars` sections. Therefore, for complex configurations, prefer YAML and keep value types consistent.

## 4. Separating Shared Configuration into `group_vars` and `host_vars`

When operating dozens or hundreds of machines, repeating `ansible_user` and `ansible_port` on every line is error-prone. Ansible lets you separate group variables and host variables into files named after the corresponding group/host.

Example layout:

```text
inventory/
├── hosts.yml
├── group_vars/
│   └── web.yml
└── host_vars/
    └── web02.yml
```

`inventory/hosts.yml`:

```yaml
---
all:
  children:
    web:
      hosts:
        web01:
          ansible_host: 192.0.2.21
        web02:
          ansible_host: 192.0.2.22
```

`inventory/group_vars/web.yml`:

```yaml
---
ansible_connection: ssh
ansible_user: deploy
ansible_port: 2222
```

`inventory/host_vars/web02.yml`:

```yaml
---
ansible_port: 22
```

When using `inventory/hosts.yml` as the inventory source, Ansible can load the `group_vars` and `host_vars` files placed alongside the inventory as shown above. The filenames `web.yml` and `web02.yml` must match the group name or host name.

**Best practice:** set `ansible_user` and common ports at the group level; record only exceptions at the host level. Keep `ansible_host` on the host or retrieve it from dynamic inventory, because each machine typically has its own address. With multiple environments such as dev/staging/production, design clear inventories and override rules to avoid running against the wrong target.

## 5. Verifying Configuration Before Connecting

After creating `inventory.yml`, follow the sequence below. The example commands are run from the directory containing the inventory.

### Step 1: List Groups and Inspect Effective Variables

```bash
ansible-inventory -i inventory.yml --graph
ansible-inventory -i inventory.yml --host web01
ansible-inventory -i inventory.yml --host web02
```

`--graph` shows which group each host belongs to. `--host` displays the variables Ansible has merged for that host. For the example, you should see:

| Host | `ansible_host` | `ansible_user` | `ansible_port` |
| --- | --- | --- | --- |
| `web01` | `192.0.2.21` | `deploy` | `2222` |
| `web02` | `192.0.2.22` | `deploy` | `22` |
| `db01` | `db01.internal.example` | `dba` | `22` |

`ansible-inventory` only parses and displays the inventory; **it does not prove the target machine is reachable**. If the inventory contains variables with secrets, this output can expose values to terminal/log viewers; avoid printing the full inventory in CI or log aggregation systems.

### Step 2: Test Direct SSH Connection

On the control node:

```bash
ssh -p 2222 deploy@192.0.2.21
```

If the machine requires a specific private key:

```bash
ssh -i ~/.ssh/id_ed25519 -p 2222 deploy@192.0.2.21
```

Testing direct SSH helps isolate network/SSH issues from Ansible configuration. Successful login only confirms the SSH layer and authentication; Ansible tasks may also require Python or appropriate dependencies on the target machine.

### Step 3: Run the `ansible.builtin.ping` Module

```bash
ansible -i inventory.yml web01 -m ansible.builtin.ping
ansible -i inventory.yml web -m ansible.builtin.ping
```

For Linux over SSH, a successful output typically contains `"ping": "pong"`. This is **a module that tests Ansible's ability to connect and execute Python commands**, not an OS ICMP ping.

When deeper diagnostics are needed:

```bash
ansible -i inventory.yml web01 -m ansible.builtin.ping -vvv
```

The `-vvv` option displays extensive connection details. Use it only in appropriate environments and logs, since infrastructure details or connection parameters may appear in the output.

### Step 4: Verify with a Short Playbook

Create `check-connection.yml`:

```yaml
---
- name: Check connection to web group
  hosts: web
  gather_facts: false
  tasks:
    - name: Check Python module on target machine
      ansible.builtin.ping:

    - name: Display identifier and inventory parameters
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }} ->
          {{ ansible_host | default(inventory_hostname) }}:
          {{ ansible_port | default(22) }},
          user={{ ansible_user | default('from SSH config') }}
```

Run:

```bash
ansible-playbook -i inventory.yml check-connection.yml
```

In this example, the `default(22)` filter is only meant to illustrate **the SSH default**, not the default of all connection plugins. `inventory_hostname` always represents the selected logical name; `ansible_host` indicates the address Ansible attempts to connect to if declared.

## 6. Accompanying Authentication and Privilege Escalation Settings

The three main variables are not enough if the target machine requires SSH keys, passwords, or privilege escalation.

| Scenario | Configuration or Approach | Notes |
| --- | --- | --- |
| Logging in with a default key loaded into SSH agent | Keep `ansible_user`; SSH selects the key per config | Suitable when the organization already manages keys/agent |
| Selecting a dedicated key file for a host | `ansible_ssh_private_key_file` | Key file resides **on the control node / job execution environment** |
| Interactive SSH password prompt needed | `--ask-pass` or `-k` | Useful for practice; do not embed passwords in source |
| Privilege escalation password needed | `--ask-become-pass` or `-K` | Different from the SSH login password |
| Running tasks with elevated privileges | `become: true`, `become_user` | Does not change the username used for the initial connection |
| Storing reusable secrets in automation | Ansible Vault or a protected credential store | Do not commit plaintext passwords to Git |

Example adding a key path:

```yaml
web01:
  ansible_host: 192.0.2.21
  ansible_user: deploy
  ansible_port: 2222
  ansible_ssh_private_key_file: ~/.ssh/id_ed25519
```

Private keys must not be placed inside the inventory as raw strings. In containerized orchestration environments, key paths and credential injection must match the **execution environment actually running Ansible**; a path present on a laptop might not exist inside a container.

In addition, SSH host key checking helps prevent connecting to the wrong or spoofed target machine. Manage `known_hosts` and valid host keys rather than disabling host key checks just to bypass connection errors.

## 7. Precedence Order: Why Might `-u` Fail to Override `ansible_user`?

Ansible accepts connection parameters from multiple sources. In **general order from lowest to highest precedence** for settings that can be declared in multiple ways:

1. Configuration in `ansible.cfg` or environment variables.
2. Standard command-line options, such as `-u`.
3. Playbook keywords such as `remote_user`.
4. Ansible variables such as `ansible_user`, `ansible_host`, `ansible_port`.
5. Among variables, values passed with `-e`/`--extra-vars` generally have the highest precedence.

**Do not assume all variables always share the same precedence:** within Ansible variables, there is an internal order among `group_vars`, `host_vars`, play/task variables, and `extra-vars`.

For example, suppose the inventory has:

```yaml
all:
  hosts:
    web01:
      ansible_host: 192.0.2.21
      ansible_user: deploy
      ansible_port: 2222
```

Run:

```bash
ansible -i inventory.yml web01 -u admin -m ansible.builtin.ping
```

Ansible may still connect as `deploy`, because `ansible_user` is a **connection variable** with higher precedence than the standard `-u admin` CLI option.

When you genuinely need to override a variable for a single run, you can use:

```bash
ansible -i inventory.yml web01 \
  -e 'ansible_user=admin ansible_port=22' \
  -m ansible.builtin.ping
```

The command above fits Linux/macOS shells; on PowerShell, adjust line continuation accordingly. Only use this kind of override when you know `admin` has login permission and SSH is actually listening on port 22. Avoid passing passwords or secrets in plaintext via `-e`, as they can be recorded in shell history or process logs.

For hosts and groups within the same inventory, a general rule of thumb is: `all` → parent group → child group → host (specific host beats group). When a host belongs to multiple sibling groups, check the full group rules, merge order, and higher-precedence variables. `ansible-inventory --host` helps inspect the merged values.

## 8. Cases Not Using Standard SSH

The three variables `ansible_host`, `ansible_user`, and `ansible_port` are not exclusively for SSH; the connection plugin determines how they are used.

| Machine Type / Execution Mode | `ansible_connection` | Meaning of Port |
| --- | --- | --- |
| Standard Linux/Unix via OpenSSH | `ssh` | Usually defaults to 22, can be changed with `ansible_port` |
| Windows via WinRM | `winrm` | Depends on WinRM config, usually 5986 for HTTPS or 5985 for HTTP |
| Network device via SSH CLI | `ansible.netcommon.network_cli` | Depends on device type, plugin, and protocol |
| Running on the control node itself | `local` | Does not establish a remote SSH session, so SSH port has no equivalent meaning |

Example WinRM connection declaration:

```yaml
windows:
  hosts:
    win01:
      ansible_host: win01.internal.example
      ansible_connection: winrm
      ansible_user: automation-user
      ansible_port: 5986
      ansible_winrm_scheme: https
```

These are only **illustrative connection parameters**: to run real WinRM, you need an HTTPS listener, certificates, a compatible authentication mechanism, and Python dependencies for the connection plugin on the control node. Windows uses appropriate modules such as `ansible.windows.win_ping` instead of the Linux `ansible.builtin.ping` example.

For network devices, the `network_cli` plugin may require collections, a network OS, and additional variables. Therefore, do not mechanically copy Linux SSH port defaults across all device types.

## 9. Diagnosing Connection Failures

| Symptom | Common Causes | Checks to Perform |
| --- | --- | --- |
| `UNREACHABLE`, `Connection timed out` | Wrong IP/DNS, routing, ACL, firewall blocking port, server unresponsive | Print effective `ansible_host`/`ansible_port`; test DNS resolution and SSH from the control node; check network/firewall |
| `Connection refused` | Target is reachable but no service is listening on the requested port | Confirm the SSH daemon is running and listening on the right port on the server |
| `Permission denied (publickey)` | Wrong `ansible_user`, wrong key, public key missing on target account, wrong file permissions | Try `ssh -i ... -p ... user@host`; verify authorized keys |
| `Host key verification failed` | Host key is not yet trusted or has changed | Verify server identity with an administrator and update `known_hosts` properly |
| SSH succeeds but `ansible.builtin.ping` fails on Python | Missing compatible Python on target or wrong interpreter selected | Check Python on target and configure `ansible_python_interpreter` if needed |
| SSH succeeds but root-required task is rejected | Connection account lacks sudo privileges, missing escalation password | Distinguish `ansible_user` from `become_user`; check `become` and sudo policy |
| `-u admin` passed but logs still use `deploy` | `ansible_user` in inventory/variables has higher precedence | Inspect `ansible-inventory --host` and precedence rules; only use `-e` intentionally |
| Playbook targets wrong machine | Alias `inventory_hostname` differs from `ansible_host` address or variables merged incorrectly | Inspect selected host info, groups, and inventory sources |

A clear diagnostic sequence:

1. **Inspect effective inventory** with `ansible-inventory -i inventory.yml --host web01`.
2. **Test direct connection** to the exact address, port, and account via SSH.
3. **Run the Ansible ping module** to separate authentication/transport errors from module execution errors.
4. **Inspect controlled verbose output** with `-vvv` and check versions/plugins, Python, or privilege escalation if needed.

In environments with a bastion/jump host, `ansible_host` remains the final destination; path routing can use SSH config or `ansible_ssh_common_args`. Test the connection to the bastion and from the bastion to the target separately. The bastion's port and the target's `ansible_port` do not have to be the same.

## 10. Practice Exercise

Suppose three Linux machines have the following parameters:

| Logical Machine | SSH Address | Account | SSH Port |
| --- | --- | --- | --- |
| `api01` | `198.51.100.11` | `ops` | `2222` |
| `api02` | `198.51.100.12` | `ops` | `2222` |
| `db01` | `198.51.100.21` | `dba` | `22` |

**Requirement:** define two groups `api` and `db`; use group variables to reduce repetition; verify each machine's parameters without running tasks on the servers yet.

Reference solution:

```yaml
---
all:
  children:
    api:
      vars:
        ansible_user: ops
        ansible_port: 2222
      hosts:
        api01:
          ansible_host: 198.51.100.11
        api02:
          ansible_host: 198.51.100.12
    db:
      hosts:
        db01:
          ansible_host: 198.51.100.21
          ansible_user: dba
          ansible_port: 22
```

Verification:

```bash
ansible-inventory -i inventory.yml --graph
ansible-inventory -i inventory.yml --host api01
ansible-inventory -i inventory.yml --host db01
```

Once real infrastructure and appropriate credentials are available, test connectivity using `ansible -i inventory.yml api -m ansible.builtin.ping`.

**Self-check:**

1. If `api01` sets `ansible_port: 22` at the host level, while the `api` group sets `2222`, which port does Ansible use?  
   **Answer:** 22, because host variables override group variables in the inventory.
2. If the inventory name is `api01` but `ansible_host: 198.51.100.11`, which name are output messages usually associated with?  
   **Answer:** `api01`; the address 198.51.100.11 is the connection target.
3. If the login user is `ops` and tasks require sudo to `root`, which variables should be set?  
   **Answer:** `ansible_user: ops` for login; `become: true` and `become_user: root` when privilege escalation is needed.
4. If changing `ansible_port` from 22 to 2222 causes connections to fail, what is the first thing to verify?  
   **Answer:** That the SSH server is actually listening on port 2222 and the network/firewall allows traffic to that port.
5. Can `-u root` always override `ansible_user: ops` in the inventory?  
   **Answer:** No; an inventory connection variable can beat the CLI `-u` option. Understand the precedence order properly and verify effective configuration.

## Official References

- [How to build your inventory — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html): inventory aliases, `ansible_host`, host/group variables, and YAML/INI formats.
- [Connection methods and details](https://docs.ansible.com/projects/ansible/latest/inventory_guide/connection_details.html): remote users, SSH keys, and connection options.
- [Connection plugins](https://docs.ansible.com/projects/ansible/latest/plugins/connection.html): `ansible_connection`, `ansible_host`, `ansible_user`, `ansible_port`, and plugin defaults.
- [Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html): precedence across config, CLI, playbook keywords, and variables.
- [Protecting sensitive data with Ansible vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html): managing sensitive data in automation.
