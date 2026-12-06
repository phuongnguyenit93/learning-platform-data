# Separating the Connection Account from the Task Execution Account in Ansible

In infrastructure configuration automation with Ansible, the **account that logs into the managed machine** and the **account that executes each task** can be two distinct identities. For example, Ansible logs in over SSH as `deploy`, yet only uses `root` privileges when installing system packages, managing services, or editing system configuration files.

Separating these two accounts helps control how servers are accessed, reduces the habit of logging in directly as `root`, clarifies exactly when privilege escalation is required, and supports auditing of automation activity. In Ansible, this is typically handled by **`remote_user`/`ansible_user`** for the connection step and **`become`/`become_user`** for switching identities during task execution.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish the SSH login account from the module execution identity on the target machine.
- Configure `ansible_user`, `remote_user`, `become`, `become_user`, and `become_method` for their intended purposes.
- Choose play-level or task-level privilege escalation, avoiding granting broader privileges than necessary.
- Use SSH keys, escalation passwords, and Ansible Vault appropriately per scenario.
- Verify effective identities, understand precedence order, and diagnose permission errors.

## 1. Two Stages: Connect First, Execute Second

Consider a Linux machine `web01` to be managed. First, the control node opens an SSH connection to `web01` as the `deploy` account. When needing to modify `/etc` files or manage packages, Ansible can use `sudo` to run modules with the `root` identity. Tasks that do not need administrative privileges can continue running as `deploy`.

```text
Ansible control node
         |
         | SSH: log in as deploy
         v
web01: deploy connection session
         |
         +--> Regular task: runs as deploy
         |
         +--> become: true, become_user: root
                         |
                         v
                  sudo -> task runs as root
```

**`become` does not open a new SSH login as `root`.** It invokes a privilege escalation/switching mechanism on the target machine after the connection is established. On Linux, the common default method is `sudo`; other systems may use other plugins such as `su` or `doas`.

| Concept | Meaning | Example |
| --- | --- | --- |
| Connection user | Identity used by SSH or the connection plugin to enter the target machine. | `deploy` |
| Effective user | Identity under which the task/module process actually runs. | `deploy` or `root` |
| `remote_user` | Playbook keyword selecting the connection account. | `remote_user: deploy` |
| `ansible_user` | Connection variable usually set in inventory / group vars / host vars. | `ansible_user: deploy` |
| `become` | Enables or disables privilege switching for tasks. | `become: true` |
| `become_user` | Target account after switching privileges, typically defaulting to `root` on POSIX. | `become_user: root` |
| `become_method` | Plugin performing the privilege switch. | `become_method: sudo` |

Two points to remember:

1. **`become_user: root` does not automatically enable `become`.** To switch privileges, you must enable `become: true` (or `ansible_become: true`).
2. **`become: true` does not determine the SSH account.** If neither `remote_user` nor `ansible_user` is declared, the connection account is determined by the remaining connection settings in the environment.

## 2. Selecting the Connection Account

In an inventory, you can specify accounts per machine or group. The example below assumes Linux, SSH connectivity, and a `deploy` account already created on the target machines.

```ini
# inventory/hosts.ini
[web]
web01 ansible_host=192.0.2.10 ansible_user=deploy
web02 ansible_host=192.0.2.11 ansible_user=deploy

[web:vars]
ansible_ssh_private_key_file=~/.ssh/ansible_deploy
```

These IPs belong to the `192.0.2.0/24` documentation range; replace them with real test machine addresses. The private key `~/.ssh/ansible_deploy` resides on the control node and must be protected with proper access permissions. The corresponding public key must be configured for the `deploy` user on the target machines.

To set the account at the play level, you can write:

```yaml
- name: Run work using connection account
  hosts: web
  remote_user: deploy
  gather_facts: false
  tasks:
    - name: Confirm account running task
      ansible.builtin.command: id -un
      register: current_user
      changed_when: false

    - name: Print account
      ansible.builtin.debug:
        var: current_user.stdout
```

In this example, `become` is not enabled, so `id -un` on the Linux machines is expected to return `deploy`.

You can also specify the connection account on the command line:

```bash
ansible -i inventory/hosts.ini web -m ansible.builtin.ping -u deploy
```

The `-u` (or `--user`) flag is the connection user CLI option. However, `ansible_user` is an **Ansible variable** and can take higher precedence than `-u`. When investigating unexpected connection identities, check variables in the inventory and playbooks, not just CLI flags.

**Note:** The `ansible.builtin.ping` module tests whether Ansible can connect and execute a Python module on the target machine; it is not the ICMP `ping` command.

## 3. Selecting the Execution Account with `become`

### 3.1. Escalating Only on Tasks That Require It

This is the easiest approach to audit when most tasks can run under the connection account:

```yaml
# playbooks/accounts-demo.yml
- name: Separate login and execution identities
  hosts: web
  gather_facts: false
  tasks:
    - name: Confirm user without privilege escalation
      ansible.builtin.command: id -un
      become: false
      register: login_identity
      changed_when: false

    - name: Confirm user after privilege escalation
      ansible.builtin.command: id -un
      become: true
      become_method: sudo
      become_user: root
      register: elevated_identity
      changed_when: false

    - name: Compare both identities
      ansible.builtin.debug:
        msg: "Connection={{ login_identity.stdout }}, escalated execution={{ elevated_identity.stdout }}"
```

With SSH succeeding as `deploy` and `sudo` properly permitted, the expected output is:

```text
Connection=deploy, escalated execution=root
```

`changed_when: false` marks the `id -un` tasks as read-only. The `debug` task displays the collected variables; printing output on the control node is not proof that `debug` itself ran remotely on the target machine.

In production deployments, apply `become: true` only to tasks that genuinely require elevated rights:

```yaml
- name: Ensure nginx is installed
  ansible.builtin.package:
    name: nginx
    state: present
  become: true
  become_user: root
```

The `package` module requires an environment with a compatible package manager; this example illustrates escalation scope and will modify target machines if run for real.

### 3.2. Escalating at the Play Level

When most tasks require another identity, you can enable `become` for the entire play and turn it off on individual tasks:

```yaml
- name: Manage system services
  hosts: web
  become: true
  become_user: root
  tasks:
    - name: Ensure nginx is running
      ansible.builtin.service:
        name: nginx
        state: started

    - name: Check unescalated SSH identity
      ansible.builtin.command: id -un
      become: false
      changed_when: false
```

The task-level `become` keyword overrides the corresponding play-level keyword. **Important exception:** if the inventory or `vars` defines `ansible_become: true`, that variable can override even a task's `become: false` due to Ansible's variable precedence rules. Therefore, when you need clear separation between regular and escalated tasks, avoid setting `ansible_become: true` broadly across a group unintentionally.

### 3.3. Running Under a Service Account, Not Necessarily Root

`become_user` can be a service account such as `appsvc` if the escalation mechanism allows it:

```yaml
- name: Read application directory as appsvc
  ansible.builtin.command: id -un
  become: true
  become_method: sudo
  become_user: appsvc
  register: app_identity
  changed_when: false
```

The requirement is that the SSH account has permission to switch to `appsvc`. When both the connection account and `become_user` are non-`root`, Ansible may need ACLs so the target account can read temporary module files; errors like "Failed to set permissions on the temporary files" often stem from this scenario. Verify system support for `setfacl`/ACLs and avoid workarounds that make temporary files world-readable due to data-exposure risks.

## 4. Three Common Places to Configure These Settings

You can pick one consistent configuration pattern or combine them as needed. Names belonging to **playbook keywords** and **connection variables** do not share the same precedence level.

| Declaration Location | Connection Account | Enable Escalation | Target Execution Account |
| --- | --- | --- | --- |
| Play/task YAML (keywords) | `remote_user: deploy` | `become: true` | `become_user: root` |
| Inventory / host vars / group vars (variables) | `ansible_user: deploy` | `ansible_become: true` | `ansible_become_user: root` |
| `ansible-playbook` CLI | `-u deploy` | `-b` or `--become` | `--become-user root` |

Example setting escalation per machine in the inventory:

```ini
[web]
web01 ansible_host=192.0.2.10 ansible_user=deploy ansible_become=true ansible_become_user=root
```

With `ansible_become=true`, tasks on this host receive escalation enabled from the variable, even if certain tasks specify `become: false` at lower precedence. This style fits when **all** operations follow the same privilege policy; task-level escalation fits better when separating unprivileged and privileged steps.

The precedence order *across configuration source groups*, from lowest to highest, is:

```text
ansible.cfg / environment
        <
command-line options (e.g., -u, -b)
        <
playbook keywords (remote_user, become, become_user)
        <
Ansible variables (ansible_user, ansible_become, ansible_become_user)
```

Among variables themselves, there is also an internal precedence order (group vars, host vars, play vars, task vars, `-e`, etc.). **Do not assume `-u` or `-b` always beats the inventory.** For instance, `-u admin` may not override `ansible_user=deploy` set in host vars. To resolve an overridden value, check declaration sources and variable scopes first.

## 5. SSH Authentication Differs from Escalation Authentication

| Component | Where Used? | Common Declaration |
| --- | --- | --- |
| SSH private key | Control node authenticating the connection account. | `ansible_ssh_private_key_file` or `--private-key` |
| SSH password | Authentication on connect if the machine does not use SSH keys. | `--ask-pass` (`-k`) or `ansible_password` variable |
| Become password | Authentication for `sudo`/`su`/escalation plugin if required. | `--ask-become-pass` (`-K`) or `ansible_become_password` |

Example running a playbook with SSH key authentication and prompting for the `sudo` password:

```bash
ansible-playbook -i inventory/hosts.ini playbooks/accounts-demo.yml --ask-become-pass
```

With `sudo`, the password prompted is normally the password of the **account invoking sudo** (e.g., `deploy`), depending on sudo/PAM policy. `become_user: root` **does not mean** entering the `root` login password.

In addition:

- `-K` only prompts for the escalation password; **it does not enable `become` by itself**.
- `-b` enables escalation; **it does not supply a password by itself**.
- `-k` is the SSH connection password, distinct in purpose from `-K`.
- The `-K` flag supplies **one password per command invocation**, which may be unsuitable if different machines require different sudo passwords.

In non-interactive environments such as CI/CD, if `ansible_become_password` is required, do not write plaintext passwords in inventories or commit them to Git. Manage secret variables using Ansible Vault or your organization's secret provider and decrypt them only within authorized job scopes.

Example referencing a variable stored in a separately managed Vault file:

```yaml
# group_vars/web.yml
ansible_user: deploy
ansible_become_user: root
ansible_become_password: "{{ vault_web_become_password }}"
```

`vault_web_become_password` must be provided securely from a Vault file or an authorized secret source. The snippet above only illustrates **referencing** a variable and contains no password. Avoid enabling `debug` or `-vvv` and sharing logs when handling sensitive login credentials.

## 6. Operating Safely with Required Privileges

Separating accounts delivers the clearest value when SSH policy, `sudo` configuration, and playbook structure reinforce each other:

1. **Use a dedicated connection account for automation.** Manage SSH keys per job role, enforce permissions on `~/.ssh`, and rotate or revoke keys as needed.
2. **Manage identity-switching permissions on target machines.** The `deploy` account must be permitted to `sudo` (or use the chosen method) to the target user; Ansible cannot grant itself privileges merely with `become: true`.
3. **Escalate per task scope.** Read-only status checks that do not need administrative privileges should run as a regular user. Only system-modifying tasks should enable `become` when needed.
4. **Control accounts capable of becoming root.** Switching to `root` still grants broad power to executed modules; restrict target machines, playbook editors, secrets, and operational approval flows.
5. **Audit and verify.** Maintain SSH/`sudo` logs per system policy, and clearly document the roles of connection accounts and execution accounts in operational runbooks.

Note a practical constraint: Ansible typically uploads and executes modules using temporary filenames that vary across runs, so allowing `sudo` on only a few fixed system binaries may prevent Ansible from working. Privilege policies should be designed and tested in managed environments rather than granting `NOPASSWD: ALL` by default for every account and machine.

## 7. Verification and Troubleshooting

Before modifying system configurations, verify three things: SSH can log in, the account is permitted to switch privileges, and modules actually run under the intended identity.

**Step 1 — Test connectivity without escalation:**

```bash
ansible -i inventory/hosts.ini web -m ansible.builtin.ping
```

If this step fails, check DNS/IP, SSH key, `ansible_user`, SSH port, and Python on the target machine. SSH authentication errors must be resolved before investigating `sudo`.

**Step 2 — Check the execution identity without escalation:**

```bash
ansible -i inventory/hosts.ini web -m ansible.builtin.command -a 'id -un'
```

**Step 3 — Check the execution identity after escalation:**

```bash
ansible -i inventory/hosts.ini web -m ansible.builtin.command -a 'id -un' --become --become-user root --ask-become-pass
```

These commands are *ad hoc* and do not alter target system state. However, if the inventory sets `ansible_become: true`, even Steps 1 and 2 may be affected by the escalation configuration. In that case, test against a dedicated inventory or an explicit diagnostic playbook, and review variable sources before drawing conclusions.

| Symptom | Common Causes | Verification Step |
| --- | --- | --- |
| `Permission denied (publickey)` | Wrong SSH key, connection account, or SSH policy. | Verify `ansible_user`, private key, `authorized_keys`, and SSH connection. |
| `Missing sudo password` | Task requires sudo password but none was supplied. | Use `-K` for interactive tests; for automation, supply the secret via Vault. |
| `user is not in the sudoers file` / `not allowed to run sudo` | Connection account is not permitted by the target machine to switch privileges. | Review `sudo` policy with an administrator; do not attempt to fix just by editing `become_user`. |
| Output remains `deploy` when expecting `root` | `become` not enabled, task disabled escalation, or another setting overrides it. | Inspect `become`, `ansible_become`, `become_user`, and run `id -un`. |
| `-u admin` still logs in as `deploy` | Connection variable `ansible_user` has higher precedence than the CLI option. | Check inventory, host/group vars, and extra vars. |
| Temporary module file permission error switching from `deploy` to `appsvc` | Both accounts are unprivileged, missing ACLs, or temp dir policy mismatch. | Check `setfacl` and temp file access; avoid world-readable temp files. |
| `sudo: a password is required` or command hangs | Escalation mechanism requires a password or lacks a usable input channel. | Verify sudo rights and use `--ask-become-pass` during interactive runs. |

When deeper investigation is needed, run `ansible-playbook ... -v` and inspect `ansible-inventory -i inventory/hosts.ini --host web01` to see merged inventory variables. Do not share inventory or log output before reviewing fields that might contain secrets; high verbosity can expose sensitive information in certain tasks.

## 8. Practice Lab: Proving Two Distinct Identities

**Context:** A test Linux machine has a `deploy` account that logs in with an SSH key. An administrator has permitted this account to use `sudo` under lab policy. You want to manage services with Ansible without logging in directly as `root` over SSH.

1. Create `inventory/hosts.ini` as in section 2 and substitute the IP and private key path for your test machine.
2. Create `playbooks/accounts-demo.yml` as in section 3.1.
3. Run the playbook:

   ```bash
   ansible-playbook -i inventory/hosts.ini playbooks/accounts-demo.yml --ask-become-pass
   ```

4. Confirm the output `Connection=deploy, escalated execution=root`. If it does not match, inspect `ansible_user`, `ansible_become`, and the `sudo` policy on the target machine.
5. Try removing `become: true` in the **second task** (or changing it to `false` when no higher-precedence `ansible_become` variable is set). Both tasks' `id -un` outputs should now return `deploy`.
6. Restore `become: true`. Try setting only `become_user: root` without enabling `become`, and observe why specifying the target user alone is insufficient.

If your test machine allows passwordless `sudo`, you can omit `--ask-become-pass`. Conversely, the operation will fail if `deploy` lacks the required rights; that is a valid policy verification result, not an Ansible syntax error.

### Self-Check Questions

1. How do `ansible_user: deploy` and `become_user: root` serve different roles?
2. Why does `become_user: root` not escalate a task by itself?
3. Which two kinds of credentials do `-k` and `-K` prompt for?
4. When an inventory contains `ansible_become: true`, why can a task with `become: false` still run with elevated privileges?
5. When both `deploy` and `appsvc` are unprivileged users, what issue can appear when Ansible needs to switch to `appsvc`?

**Hints:** (1) Login account vs. task execution identity; (2) `become` must be enabled; (3) SSH connection password vs. privilege escalation password; (4) connection variables take precedence over playbook keywords; (5) temporary module file permissions and ACL requirements.

## References

- [Ansible — Understanding privilege escalation: become](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_privilege_escalation.html)
- [Ansible — Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html)
- [Ansible — How to build your inventory](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html)
- [Ansible — Special variables](https://docs.ansible.com/projects/ansible/latest/reference_appendices/special_variables.html)
