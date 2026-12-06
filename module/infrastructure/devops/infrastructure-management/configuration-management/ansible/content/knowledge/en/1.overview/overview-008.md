# Prerequisite Linux, Networking, SSH, Python, and YAML Knowledge

Ansible helps manage configuration across many machines by describing the desired state in inventory and playbooks, then connecting to those machines to execute modules. Before diving deeply into roles, collections, Jinja2, Vault, or multi-environment deployments, you need to grasp five foundational areas: **Linux, networking, SSH, Python, and YAML**. They determine whether Ansible can connect, read state, modify configuration, and report results consistently.

This lesson focuses on **preparing Linux environments managed by Ansible over SSH**. For network devices, Windows, or cloud platforms, connection mechanisms and target-machine requirements may differ.

## 1. Understanding Each Component's Role

In a common setup, Ansible runs on a **control node**. This machine reads inventory and playbooks, connects to **managed nodes** over SSH, and executes modules. Ansible usually does not require installing a separate background agent on target Linux machines.

```text
                    Control node (Linux / WSL / macOS)
                    - Ansible, Python
                    - Inventory, playbooks, SSH client
                                   |
                        SSH + auth + permissions
                                   |
                    +--------------+--------------+
                    |                             |
              Linux web-01                  Linux db-01
              - SSH server                 - SSH server
              - Python for modules         - Python for modules
              - Execution account          - Execution account
              - sudo if needed             - sudo if needed
```

For an Ansible command to run, all prerequisites must align:

| Knowledge area | Questions to answer | Impact on Ansible |
| --- | --- | --- |
| Linux | Which account logs in? Where are files and services? What permissions are needed? | Modules operate on files, packages, users, and services; some tasks require privilege escalation. |
| Networking | How does the control node locate and reach target machines? | DNS/IP, routing, and firewalls determine whether SSH connections reach the target. |
| SSH | How does the target verify the user, and how does the control node verify the target? | Ansible usually reuses SSH to authenticate and transmit commands. |
| Python | How is Python set up on the control node and target machines? | Ansible runs on Python; most Linux modules require compatible Python on target machines. |
| YAML | How are host lists, variables, and configuration steps represented? | Playbooks use YAML; wrong indentation or data types can cause wrong behavior or parse failures. |

**Goal after this lesson:** You can verify the network path, log in with an SSH key, determine account permissions, check Python, read/write basic YAML, and run a non-mutating connectivity check playbook.

## 2. Linux: Operating System, Shell, Files, and Permissions

### 2.1. Getting Familiar with the Terminal and Directory Structure

You do not need to be a senior Linux administrator before learning Ansible, but you must understand common commands because Ansible modules act on the exact same resources.

| Command / concept | What to understand or check |
| --- | --- |
| `pwd`, `cd`, `ls -la` | Current directory, absolute/relative paths, hidden files, and permission info. |
| `whoami`, `id` | Account name, UID, GID, and groups used by the process. |
| `cat`, `less`, `grep` | View and search information in configuration files or logs. |
| `stat <path>` | Owner, permissions, size, and timestamps of a file. |
| `ps`, `systemctl status <service>` | Processes or service status on systemd-based systems. |
| `journalctl -u <service>` | Service logs on systemd-based systems. |
| `sudo -l` | Inspect which commands the current account is allowed to run via sudo, if sudo access exists. |

Common paths:

- `/etc`: system and service configuration files.
- `/var/log`: location of many logs, depending on how logging is configured.
- `/home/<user>`: home directory of a regular user.
- `/usr/bin`: many programs and interpreters, such as `/usr/bin/python3` on some systems.
- `/tmp`: temporary files; do not use it to store secrets or data that must persist long-term.

Try the **read-only** commands below on a practice Linux machine:

```bash
whoami
id
pwd
ls -ld /etc /var/log "$HOME"
cat /etc/os-release
command -v python3
```

When reading output, note the login username, account groups, actual paths, and Linux distribution. Never assume every machine has the same user, shell, or binary locations.

### 2.2. File Permissions and Privilege Escalation

Linux controls access by **user**, **group**, and **other**, with read (`r`), write (`w`), and execute (`x`) permissions. Example:

```text
-rw-r----- 1 root app 2048 ... /etc/example.conf
 ^^^ ^^^ ^^^
 user group other
```

In this example, `root` has read/write; group `app` has read; other users have no access. For directories, the `x` permission also relates to traversing the path.

Ansible typically logs in using a dedicated account, such as `deploy`, and escalates privileges only when a task requires it. In a playbook, `become: true` typically uses sudo on Linux:

```yaml
- name: Illustrate task requiring administrative privileges
  hosts: linux
  become: true
  tasks:
    - name: Read system identity info
      ansible.builtin.command: id
      changed_when: false
```

The snippet above only illustrates privilege escalation; it is not the main practice playbook of this lesson. `become: true` does not grant sudo rights by itself: the account on the target machine must already have appropriate permissions. If sudo requires a password, use `ansible-playbook --ask-become-pass` (short form `-K`). Grant least privilege to automation accounts and avoid putting passwords inside playbooks.

### 2.3. Distribution-Dependent Packages and Services

Some machines use `apt` (such as Debian/Ubuntu); others use `dnf` (such as many Fedora/RHEL systems). Similarly, the SSH service may be named `ssh` or `sshd`.

```bash
cat /etc/os-release
command -v apt
command -v dnf
systemctl status sshd
```

If `systemctl status sshd` reports unit not found, check the service name and service manager for your distribution; do not immediately assume SSH is broken. Later when writing playbooks, prefer appropriate modules such as `ansible.builtin.package`, `ansible.builtin.apt`, `ansible.builtin.dnf`, or `ansible.builtin.service` instead of stringing together manual shell commands.

**Key concept: desired state and idempotence.** If a playbook specifies that a package is installed or a service is running, the next run should preserve that outcome once the state is already right. That is why you need to understand how the OS manages packages, files, and services; a shell command succeeding does not by itself guarantee idempotence.

## 3. Networking: Addresses, DNS, Routing, and Ports

For SSH to work, the control node must resolve the target machine's address, have a network route to it, and be permitted to connect to the SSH port. The default port is **TCP/22**, though it may be configured differently.

### 3.1. Distinguishing Check Layers

| Layer | Question | Example check on Linux |
| --- | --- | --- |
| Hostname / DNS | Does `web01.example.com` resolve to the right IP? | `getent hosts web01.example.com` |
| Interface / IP | Which addresses is the machine using? | `ip -br addr` |
| Routing | Where do packets go to reach the target? | `ip route get 192.0.2.10` |
| TCP / firewall | Can a connection open to the SSH port? | `nc -vz -w 3 192.0.2.10 22` |
| SSH | Does the server accept a login session? | `ssh deploy@web01.example.com` |

`192.0.2.10` is a documentation-reserved address; replace it with the real IP of your VM/lab when practicing. The `nc` utility may not be pre-installed. If ICMP ping does not respond, you cannot conclude SSH is down: ICMP and TCP/22 can be filtered differently.

Network conditions that usually must align include the right IP address, accurate DNS, forward and return routes, host-based firewalls, cloud/infrastructure firewalls, NAT/VPN if applicable, and the SSH server listening on the right port.

### 3.2. Mapping Corresponding Parameters in Inventory

An inventory entry can specify which IP the logical host `web01` uses, which account to log in with, and which port to connect to over SSH:

```ini
[linux]
web01 ansible_host=192.0.2.10 ansible_user=deploy ansible_port=22
web02 ansible_host=192.0.2.11 ansible_user=deploy ansible_port=22
```

Here:

- `web01`, `web02`: logical names used in inventory/playbooks.
- `ansible_host`: actual IP or hostname to connect to.
- `ansible_user`: SSH account on the target machine.
- `ansible_port`: SSH port, normally defaulting to 22 if omitted.
- `[linux]`: host group selected by playbooks via `hosts: linux`.

If even one of these values is wrong, errors can appear before Ansible executes any module.

## 4. SSH: User Authentication and Host Verification

SSH provides an encrypted connection channel. When managing Linux with Ansible, you should be able to log in from the control node to each managed node using the exact user specified in the inventory.

### 4.1. Preparing SSH Keys

On a Linux/macOS/WSL control node, you can generate a dedicated key pair for the lab:

```bash
ssh-keygen -t ed25519 -f ~/.ssh/id_ed25519_ansible -C "ansible-lab"
```

This creates:

- `~/.ssh/id_ed25519_ansible`: **private key**, kept strictly on the control node.
- `~/.ssh/id_ed25519_ansible.pub`: **public key**, which can be installed on target machines.

Use a passphrase for the private key and an SSH agent if you need to automate passphrase entry. On supported operating systems, copy the public key to an existing account on the target machine with:

```bash
ssh-copy-id -i ~/.ssh/id_ed25519_ansible.pub deploy@web01.example.com
```

This command requires an already-permitted login method; `ssh-copy-id` is not available in every environment. You can configure `authorized_keys` via your existing SSH administration process if the tool is unavailable. Typically, `~/.ssh` on the target machine should have `700` permissions, `authorized_keys` should have `600` permissions, and both must belong to the right account. The private key on the control node must also have restricted permissions.

**Do not** copy private keys onto managed nodes, commit keys into Git, store plaintext passwords, or disable host key checking to bypass connection errors. On your first SSH login, verify the fingerprint/host key against a trusted source before accepting.

### 4.2. Testing the Right Account, Right Key, and Right Port

```bash
ssh -i ~/.ssh/id_ed25519_ansible -p 22 deploy@web01.example.com
```

After logging in, verify:

```bash
whoami
id
python3 --version
```

You can test a single remote command without entering an interactive shell:

```bash
ssh -i ~/.ssh/id_ed25519_ansible deploy@web01.example.com 'whoami; python3 --version'
```

If the SSH session fails, use `ssh -v` or `ssh -vv` to inspect connection details and key selection. Distinguish three cases:

1. **Connection timed out / No route to host**: typically check IP, route, firewall, VPN, or port.
2. **Connection refused**: the SSH server may not be listening on the chosen port or the connection is actively rejected.
3. **Permission denied (publickey)**: reached the SSH server, but user/key authentication failed.

A "host key changed" error requires verifying the real cause (such as a reinstalled machine or potential spoofing); never blindly delete trusted host entries to silence the warning.

### 4.3. Relating SSH to Ansible

When manual SSH with the user and key declared in inventory still fails to reach the machine, usually do not edit the playbook yet. Verify connectivity first; Ansible cannot fix broken network routes or non-working SSH permissions.

When privilege escalation is required, a successful SSH login does not guarantee the account has sudo privileges. Check separately with `sudo -l` on the target machine and ensure the sudo policy matches the task requirements.

## 5. Python: Requirements on Control Node and Managed Nodes

### 5.1. Control Node

Ansible runs on Python. On Linux/macOS/WSL environments, clean practice is installing `ansible-core` in a dedicated **virtual environment** to avoid conflicts with system Python libraries:

```bash
python3 --version
python3 -m venv ~/.venvs/ansible
source ~/.venvs/ansible/bin/activate
python -m pip install --upgrade pip
python -m pip install ansible-core
ansible --version
ansible-playbook --version
```

If `python3 -m venv` does not work, check the distribution's venv support package. Ansible versions have specific Python compatibility requirements; before installing in a real environment, check the control node and managed node versions against the documentation for your **chosen `ansible-core` version**. Do not assume every Python version is compatible.

`ansible-core` provides the CLI tools and core components. Some modules/collections used later may require additional Python packages or platform-specific collections.

### 5.2. Managed Nodes

Most standard Ansible modules for Linux require Python on the target machine. Check from the control node:

```bash
ssh -i ~/.ssh/id_ed25519_ansible deploy@web01.example.com 'command -v python3; python3 --version'
```

Some minimal OS images do not include Python. When bootstrapping Python is needed, the `ansible.builtin.raw` module can execute commands over SSH without Python on the target machine; once Python is installed, run Python-based modules. Installation steps depend on the OS and account privileges.

Ansible has **automatic Python interpreter discovery** on target machines. Specify it explicitly when needed, after verifying the actual path:

```ini
[linux]
web01 ansible_host=192.0.2.10 ansible_user=deploy ansible_python_interpreter=/usr/bin/python3
```

Do not hardcode `/usr/bin/python3` for every machine because paths can differ. Network devices, Windows, or specialized connections may not run modules using this Python-on-Linux model.

### 5.3. Distinguishing Verification Commands

- `python3 --version` on the control node checks Python installed **on the control node**.
- `ansible --version` shows the Ansible version and the Python interpreter Ansible uses **on the control node**.
- `ssh ... 'python3 --version'` checks Python **on the target machine**.
- `ansible.builtin.ping` tests whether Ansible can connect and execute a module, typically requiring compatible Python on the target machine. This module **does not send ICMP ping packets** like the OS `ping` command.

## 6. YAML: Minimal Syntax to Read and Write Playbooks

Ansible playbooks are YAML files, typically ending in `.yml` or `.yaml`. YAML uses **space indentation** to represent structure. Tab characters must not be used for indentation.

### 6.1. Mappings, Sequences, and Scalars

```yaml
---
app_name: "web-demo"         # String
replicas: 2                  # Integer
enable_monitoring: true      # Boolean
service_port: 8080           # Integer

hosts_list:                  # List
  - web01
  - web02

resources:                   # Mapping
  cpu: 2
  memory: "4GiB"
```

Essential rules:

- Use a consistent **2 spaces per level** (common convention; YAML requires consistency rather than strictly 2).
- `key: value` is a key–value pair; `-` starts a list item.
- `#` begins a comment unless inside a quoted string.
- `true`/`false` are booleans; `"true"` is a string. Choose the type the module expects.
- Quote strings containing special characters or values easily misinterpreted, especially file modes like `mode: "0644"`.
- When a Jinja2 expression starts a value, quote the entire value, e.g., `content: "{{ app_name }}"`.
- `|` preserves newlines in multiline strings; `>` folds lines according to YAML rules.

Multiline string example:

```yaml
notice: |
  Application has been configured.
  Please check the service and logs.
```

### 6.2. Structure of a Playbook

```yaml
---
- name: Check Linux environment
  hosts: linux
  gather_facts: false

  tasks:
    - name: Verify SSH and Python via Ansible
      ansible.builtin.ping:

    - name: Print hostname being checked
      ansible.builtin.debug:
        msg: "Connected to {{ inventory_hostname }}"
```

How to read each field:

| Field | Meaning |
| --- | --- |
| First `-` | A **play** in the list of plays. |
| `name` | Description for readers and logs to explain purpose. |
| `hosts: linux` | Selects machines in the `linux` group from inventory. |
| `gather_facts: false` | Skips automatic fact gathering for this minimal check. |
| `tasks` | List of tasks to run on the selected machines. |
| `ansible.builtin.ping` | Module verifying Ansible can execute on the target machine. |
| `ansible.builtin.debug` | Prints a message; `inventory_hostname` is the host's name in inventory. |

The `name` key is purely descriptive; `hosts`, `tasks`, and module names carry structural meaning in the playbook. In later lessons you will encounter variables, conditionals, loops, handlers, and roles; here, focus on accurate nesting of lists, mappings, and scalars.

### 6.3. Common YAML Errors

**Incorrect indentation:**

```yaml
# WRONG: tasks and its elements are misaligned
- name: Check
  hosts: linux
 tasks:
   - name: Ping
     ansible.builtin.ping:
```

**Correct indentation:**

```yaml
- name: Check
  hosts: linux
  tasks:
    - name: Ping
      ansible.builtin.ping:
```

**Wrong value type:** `mode: 0644` may be parsed by YAML as a number in an unintended way; use `mode: "0644"` to pass the permission string cleanly. **Wrong Jinja2 variable quoting:** `msg: {{ inventory_hostname }}` can cause a YAML parse error; use `msg: "{{ inventory_hostname }}"`.

Before running any playbook, validate syntax with `ansible-playbook --syntax-check`. This catches many YAML/Ansible structural errors, though it **does not prove** the playbook will succeed on target machines.

## 7. Lab Exercise: Verifying All Five Prerequisite Areas

**Context:** You have a Linux/WSL control node with Ansible installed and a test Linux VM. The VM has an IP reachable from the control node, an active SSH server, a `deploy` account permitted to log in, and Python 3 compatible with Ansible. In the examples, replace `192.0.2.10` and hostnames with your lab details; documentation addresses are not usable hosts on the public Internet.

### Step 1 — Confirm Linux, Networking, and SSH

On the control node:

```bash
ansible --version
getent hosts web01.example.com
ip route get 192.0.2.10
ssh -i ~/.ssh/id_ed25519_ansible deploy@192.0.2.10 'whoami; python3 --version'
```

If your lab lacks internal DNS, skip `getent hosts` or use your configured hostname. The minimum requirement is an SSH session logging in with the right key and user and displaying the account name and Python version on the VM.

### Step 2 — Create Inventory

Create an `inventory.ini` file in your lab directory:

```ini
[linux]
web01 ansible_host=192.0.2.10 ansible_user=deploy ansible_port=22
```

Keep private keys outside the project directory. You can pass the key path when invoking Ansible via `--private-key`.

### Step 3 — Verify Inventory and Run the Ping Module

```bash
ansible-inventory -i inventory.ini --graph
ansible -i inventory.ini linux \
  -m ansible.builtin.ping \
  --private-key ~/.ssh/id_ed25519_ansible
```

Successful ping module output typically shows `"ping": "pong"` for each host. This proves basic connectivity and module execution; it does not prove the user has sudo or that every module's dependencies are ready.

### Step 4 — Create and Test a Playbook

Save the following to `check.yml`:

```yaml
---
- name: Check initial prerequisites for Ansible
  hosts: linux
  gather_facts: false
  tasks:
    - name: Verify Ansible connectivity
      ansible.builtin.ping:

    - name: Print hostname from inventory
      ansible.builtin.debug:
        msg: "Ready to manage {{ inventory_hostname }}"
```

Check structure and run:

```bash
ansible-playbook -i inventory.ini check.yml --syntax-check
ansible-playbook -i inventory.ini check.yml \
  --private-key ~/.ssh/id_ed25519_ansible
```

This playbook only pings at the Ansible layer and prints a message. On a successful run, `PLAY RECAP` typically shows `unreachable=0`, `failed=0`, `changed=0` for each host.

### Step 5 — Try Checking Changes Before Applying

When moving to playbooks with real configuration, know these two flags:

```bash
ansible-playbook -i inventory.ini check.yml \
  --private-key ~/.ssh/id_ed25519_ansible \
  --check --diff
```

`--check` requests simulation mode when supported by modules; `--diff` displays differences if provided by the module. Some modules/tasks do not support full simulation, so **check mode does not replace** testing in an appropriate environment and reviewing risky changes. With `check.yml` above, there are no configuration changes to compare.

## 8. Layer-by-Layer Troubleshooting

When a playbook fails to run, identify **which layer** failed before making edits.

| Symptom | Common cause | First check |
| --- | --- | --- |
| `UNREACHABLE`, `Connection timed out` | Wrong IP, routing, VPN, firewall, or SSH port. | `ip route get <IP>`, `nc -vz <IP> 22`, test SSH from the control node. |
| `Connection refused` | No SSH server listening on the specified address/port, or connection rejected. | Check configured SSH port and SSH service on the target machine. |
| `Permission denied (publickey)` | Wrong user, missing public key, wrong private key selected, or improper `.ssh` permissions. | `ssh -vv -i <key> <user>@<host>` and inspect `authorized_keys`. |
| `Host key verification failed` | Host key is untrusted or has changed. | Verify host key against a trusted source; handle updates per SSH policy. |
| Python not found or module failed to start | Python on target is missing, incompatible, or interpreter path is wrong. | SSH into target, run `command -v python3`, `python3 --version`; check `ansible_python_interpreter` if set. |
| `Missing sudo password` / `become` failed | Account lacks necessary privileges or sudo requires a password. | Check `sudo -l`, privilege policy, and `-K` option if allowed. |
| YAML parser error / mapping values are not allowed | Bad indentation, `:`, quotes, or mapping/list structure. | Inspect the reported line and run `ansible-playbook --syntax-check`. |
| Some hosts succeed, others fail | Differences in distribution, Python, user, SSH, firewall, or permissions across machines. | Compare inventory variables and test each host individually with SSH/Ansible. |

An effective check sequence is **inventory → DNS/IP → TCP/SSH → auth & host key → Python → sudo privileges → YAML and task logic**. `ansible -vvv` can provide extra detail when needed, but be cautious when sharing logs containing paths, hostnames, or environment details.

## 9. Self-Assessment Checklist Before Moving On

You are ready to learn advanced inventory, playbooks, Jinja2 variables, roles, and multi-machine operations once you can independently:

- [ ] Read `whoami`, `id`, `rwx` file permissions; know when sudo is required.
- [ ] Explain hostname, IP, route, TCP/22, and the difference between ICMP ping and Ansible ping.
- [ ] Log in with an SSH key, verify the right user/port, and understand host key verification.
- [ ] Verify Ansible/Python versions on the control node and Python on managed nodes.
- [ ] Write YAML mappings, lists, booleans, quoted strings, and a playbook with `hosts` and `tasks`.
- [ ] Create a minimal inventory and run `ansible-inventory --graph`, `ansible.builtin.ping`, and `ansible-playbook --syntax-check`.
- [ ] Recognize whether an error belongs to networking, SSH, Python, permissions, or syntax; know the limits of `--check`/`--diff`.

**Remember:** To automate infrastructure configuration reliably with Ansible, understand the OS and permissions being changed, the network and SSH carrying connections, the Python executing modules, and the YAML describing intent. Mastering this chain helps you troubleshoot quickly and scale the same playbook across many machines under control.
