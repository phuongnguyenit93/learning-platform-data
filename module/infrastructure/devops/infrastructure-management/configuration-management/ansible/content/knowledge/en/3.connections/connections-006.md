# Configuring become, become_user, and Privilege Escalation

## Lesson Objectives

After completing this lesson, you will be able to:

- Explain Ansible's privilege escalation mechanism and distinguish the **connection account** from the **task execution account**.
- Correctly use `become`, `become_user`, and `become_method` at the play, block, task, and command-line levels.
- Set up suitable `sudo` permissions on Linux machines and verify them with diagnostic commands before running playbooks.
- Configure escalation parameters per host/group in the inventory and understand precedence across keywords, CLI options, and variables.
- Handle escalation passwords via prompts or Ansible Vault, and recognize errors involving `sudoers`, permissions, and temporary files.
- Choose platform-specific privilege escalation mechanisms for Linux, Windows, or network devices when automating configuration across multiple hosts.

In the **Ansible** module, inventory tells Ansible which machines to manage, SSH or another connection plugin establishes the transport, and **become** determines whose privileges Ansible uses to execute tasks. This is essential when automating package management, services, configuration files, roles, collections, and application deployments: operations requiring administrative rights must have appropriate privileges, while not every step in a playbook needs to run as `root`.

## 1. What Problem Does Become Solve?

A `deploy` account is often permitted to SSH into a managed node, yet lacks permission to edit files under `/etc` or install packages. Linux provides `sudo`, `su`, or equivalent tools to switch privilege contexts. Ansible integrates with these tools through **become plugins**.

```text
Control node                              Linux managed node
ansible-playbook
      |
      | SSH connection as deploy account
      v
  SSH session -------------------------> deploy
                                            |
                                            | become: true
                                            | become_method: sudo
                                            | become_user: root
                                            v
                                      Run module as root
                                            |
                                            v
                                      Return result to Ansible
```

Ansible **does not need to SSH directly as root** to perform administrative tasks, as long as the logged-in account is authorized by the system to switch privileges. Enabling `become` does not grant new permissions by itself: the managed node still enforces `sudoers` policies, PAM, and OS authentication rules.

Distinguish three key identities:

| Concept | Common Configuration | Role |
| --- | --- | --- |
| Connection account | `ansible_user=deploy` in inventory or `remote_user: deploy` | Logs into the managed node over SSH |
| Escalated account | `become_user: root` or `become_user: appsvc` | Identity that executes the module/task after privilege switch |
| Ansible operator account | User running `ansible-playbook` on the control node | Runs Ansible locally; does not automatically determine target privileges |

For example, `ansible_user=deploy`, `become: true`, and `become_user: root` mean **SSH as `deploy`, then use privilege escalation to run tasks with `root` identity**. If `become_user: appsvc`, tasks run as `appsvc`, provided that account exists and the escalation policy permits switching to it.

## 2. Become Parameters to Remember

| Parameter | Meaning | Default / Notes |
| --- | --- | --- |
| `become: true` | Enables privilege switching for a play, block, or task scope | Typically disabled unless configured |
| `become: false` | Disables privilege switching at the corresponding keyword scope | Can be overridden by higher-precedence connection variable `ansible_become` |
| `become_user: root` | Selects the target user | Defaults to `root` on Linux-compatible plugins; **does not enable become by itself** |
| `become_method: sudo` | Selects the privilege-switching mechanism | `sudo` is the common default on Linux |
| `become_flags` | Passes extra flags to the escalation tool | Use only when genuinely needed, plugin-dependent |
| `ansible_become` | Connection variable enabling/disabling escalation per host or group | Can override the `become` keyword |
| `ansible_become_user` | Connection variable selecting the target identity | Can override the `become_user` keyword |
| `ansible_become_method` | Connection variable selecting the escalation method | Can override the `become_method` keyword |
| `ansible_become_password` | Variable holding the escalation password when required by the method | Never store plaintext passwords in Git or inventories |

**Two easiest points to confuse:**

1. `become_user: root` **has no escalation effect unless `become` is enabled**.
2. `--ask-become-pass` or `-K` only prompts for the escalation password; **it does not automatically enable `become`**.

On Linux, `become_user: root` can be omitted when relying on the `root` default, though writing it explicitly helps newcomers see clearly which account runs the task.

## 3. Preparing Permissions on a Linux Managed Node

Example inventory for hands-on practice:

```ini
# inventory.ini
[web]
web01 ansible_host=192.0.2.10 ansible_user=deploy
web02 ansible_host=192.0.2.11 ansible_user=deploy
```

The addresses above belong to the documentation IP range. Replace them with test machines you are authorized to manage.

On the managed node, ensure:

- The `deploy` account can log in via the chosen connection method, such as SSH with public-key authentication.
- The escalation tool to be used (e.g., `sudo`) is installed.
- `sudoers` rules allow `deploy` to run modules as the target user.
- If policy requires a password, a mechanism is available to supply it while Ansible runs.
- For tasks switching to `appsvc`, the `appsvc` user exists and `deploy` is authorized to switch to it.

You can check manually over SSH:

```bash
ssh deploy@192.0.2.10 'id -un'
ssh deploy@192.0.2.10 'command -v sudo'
ssh -t deploy@192.0.2.10 'sudo -l'
```

`sudo -l` displays the `sudo` policy currently applying to the account. Depending on the system, it may prompt for a password. Even if using SSH keys, when `sudo` requires a password Ansible may still need the escalation password: **SSH authentication and sudo authentication are two independent steps**.

When `NOPASSWD` has been intentionally granted, you can test non-interactive escalation:

```bash
ssh deploy@192.0.2.10 'sudo -n id -un'
```

If the output is `root`, this command can switch to root without a password prompt; otherwise, check the error message and `sudoers` policy. `sudo -n` intentionally disables prompting and will fail when sudo requires a password; that **alone does not prove** the user lacks sudo rights.

**Note on sudoers:** Ansible typically executes modules from temporary file paths that vary on every run. A sudo policy permitting only a few fixed binaries such as `/bin/chmod` or `/usr/bin/systemctl` may cause Ansible modules to fail even when running those commands manually with sudo works. Privilege design for automation accounts must account for how Ansible executes modules and be governed by your organization's security policy; avoid granting blanket `NOPASSWD: ALL` merely to bypass authentication prompts.

## 4. Testing Privilege Escalation from the Command Line

First, check which account executes commands on the remote machines:

```bash
ansible -i inventory.ini web \
  -m ansible.builtin.command \
  -a 'id -un'
```

With `become` disabled and no overriding variables, the result is typically `deploy`.

Next, run the same check with escalation to `root` enabled:

```bash
ansible -i inventory.ini web \
  -m ansible.builtin.command \
  -a 'id -un' \
  --become \
  --become-user root \
  --ask-become-pass
```

In this example:

- `--become` (short flag `-b`) enables privilege escalation.
- `--become-user root` selects the target user, which defaults to root on Linux.
- `--ask-become-pass` (short flag `-K`) prompts for the escalation password if required; with passwordless sudo, omit this flag.

To test an existing application account:

```bash
ansible -i inventory.ini web \
  -m ansible.builtin.command \
  -a 'id -un' \
  -b --become-user appsvc -K
```

Expected output is `appsvc`, provided `sudoers` permits switching to `appsvc`. If SSH cannot connect yet, resolve connectivity before verifying privileges.

`-k`/`--ask-pass` (SSH connection password) and `-K`/`--ask-become-pass` (privilege escalation password) **do not substitute for each other**. In SSH key-only environments, `-k` is typically unnecessary.

## 5. Using become at the Task, Block, and Play Levels

### 5.1. Enabling Only on Tasks That Need Elevated Privileges

Example playbook to observe identities before and after `sudo`:

```yaml
---
- name: Observe execution privileges on managed nodes
  hosts: web
  gather_facts: false

  tasks:
    - name: Confirm SSH account
      ansible.builtin.command: id -un
      register: login_identity
      changed_when: false

    - name: Confirm account after sudo
      ansible.builtin.command: id -un
      become: true
      become_user: root
      register: root_identity
      changed_when: false

    - name: Print both observed identities
      ansible.builtin.debug:
        msg:
          - "SSH user: {{ login_identity.stdout }}"
          - "Become user: {{ root_identity.stdout }}"
```

Run:

```bash
ansible-playbook -i inventory.ini check-become.yml -K
```

When permissions are configured properly, the first check typically returns `deploy` and the second returns `root`. `changed_when: false` is used because `id -un` only reads information without modifying the system.

In real configuration playbooks, enable `become: true` only on tasks managing packages, services, or system files when they require elevated privileges. Example:

```yaml
- name: Ensure sample configuration directory exists
  ansible.builtin.file:
    path: /etc/ansible-learning-example
    state: directory
    owner: root
    group: root
    mode: "0755"
  become: true
```

This task illustrates an idempotent module: repeated runs converge to the same state. It creates a directory on the target machine when run for real; use only on test machines you are authorized to manage.

### 5.2. Enabling for an Entire Play and Disabling on Specific Tasks

When most tasks in a play need administrative rights, you can declare `become: true` at the play level:

```yaml
---
- name: Manage Linux machines
  hosts: web
  become: true
  gather_facts: false

  tasks:
    - name: Task running as root by default
      ansible.builtin.command: id -un
      changed_when: false

    - name: This task runs as the SSH user
      ansible.builtin.command: id -un
      become: false
      changed_when: false
```

When **only keywords** control become, the task-level `become: false` overrides the play-level setting. However, if the inventory or `group_vars` sets `ansible_become: true`, that variable has higher precedence than the keyword and the task may still be escalated. This rule is detailed in section 7.

One note when using `gather_facts: true`: fact gathering happens at the beginning of the play, before tasks. If the play enables become and sudo has an issue, the failure may appear immediately during fact gathering. Use `gather_facts: false` in diagnostic playbooks to inspect each step clearly.

### 5.3. Enabling for a Group of Tasks with block

```yaml
- name: Group of operations requiring root privileges
  become: true
  become_user: root
  block:
    - name: Verify identity inside block
      ansible.builtin.command: id -un
      changed_when: false

    - name: Verify identity a second time
      ansible.builtin.command: id -un
      changed_when: false
```

Tasks inside the block inherit the `become` keywords unless overridden by higher-precedence settings or task-level overrides. This reduces repetition when organizing consecutive configuration tasks, including tasks invoked from roles.

### 5.4. Running as an Application Account

Many systems avoid running application operations as root. When an `appsvc` account already exists:

```yaml
- name: Test task under appsvc identity
  ansible.builtin.command: id -un
  become: true
  become_user: appsvc
  register: service_identity
  changed_when: false

- name: Display execution account
  ansible.builtin.debug:
    var: service_identity.stdout
```

`become_user` **is not synonymous with escalating to root**. It simply selects the target account for the privilege-switching mechanism, which can be a less privileged account. When switching from one unprivileged user to another unprivileged user, Ansible must also handle read permissions on temporary module files; see section 9.

## 6. Configuring via Inventory, group_vars, and ansible.cfg

Managing many hosts is cleaner when you avoid repeating parameters across playbooks. For example, if the entire `web` group has sudo rights:

```yaml
# group_vars/web.yml
ansible_become: true
ansible_become_method: sudo
```

These two variables apply to hosts in the `web` group when Ansible loads `group_vars`. If individual hosts differ, configure the corresponding `host_vars`:

```yaml
# host_vars/web02.yml
ansible_become_user: root
```

Setting `ansible_become_user: root` on this host **takes precedence over** a task-level `become_user: appsvc` keyword for that host. Thus, when a playbook needs to dynamically switch to multiple application accounts, consider **not pinning `ansible_become_user` at the host/group level**, or intentionally place variables at scopes with appropriate precedence.

Another approach is setting defaults in the project's `ansible.cfg`:

```ini
[privilege_escalation]
become = False
become_method = sudo
become_user = root
become_ask_pass = False
```

This is an example **default configuration** and does not require enabling `become` across all hosts. Verify which configuration file Ansible is actually reading with `ansible --version`; Ansible does not necessarily use an `ansible.cfg` next to the playbook if environment variables or another config file take precedence.

Distinguishing declaration locations:

| Configuration Location | Example | Effective Scope |
| --- | --- | --- |
| `ansible.cfg` | `become_method = sudo` | Default for the Ansible execution environment |
| Inventory, `group_vars`, `host_vars` | `ansible_become: true` | Host or host group |
| Play | `become: true` | Tasks in the play, unless overridden |
| Block | `become_user: root` | Tasks inside the block |
| Task | `become: true` | Specific task |
| CLI | `-b`, `--become-user`, `-K` | Current invocation, per precedence rules |

## 7. Precedence Order: Why Might a Task Declaration Have No Effect?

Ansible has a precedence order across **configuration source categories**. For standard privilege escalation settings, from lowest to highest:

1. `ansible.cfg` settings (and config-group environment settings).
2. CLI options such as `-b` and `--become-user`.
3. Playbook keywords, with a specific task taking precedence over block and play.
4. Ansible variables such as `ansible_become`, `ansible_become_user` in inventory, `group_vars`, `host_vars`, and `vars`; the detailed order among variables follows variable precedence rules.

Suppose the inventory has:

```ini
[web]
web01 ansible_host=192.0.2.10 ansible_user=deploy ansible_become_user=root
```

But the task declares:

```yaml
- name: Intend to run as appsvc
  ansible.builtin.command: id -un
  become: true
  become_user: appsvc
  changed_when: false
```

Because `ansible_become_user` is a **connection variable**, it can override the `become_user: appsvc` keyword. The output on `web01` may still be `root`. When troubleshooting, search for both naming styles: `become_user` and `ansible_become_user`.

Similarly, if `ansible_become: false` is set in the inventory, running with `-b` or setting `become: true` in a task may still fail to enable escalation. Fix this by unifying configuration sources and variable scopes rather than piling on CLI flags without checking which variable is overriding them.

**When you need to override a variable on the command line:** `-e`/`--extra-vars` creates variables with very high precedence. Use it only intentionally, such as testing `-e ansible_become=true`; do not pass plaintext passwords via `-e` because they easily leak in command history and process lists.

Reference: [Ansible — Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html).

## 8. Escalation Passwords and Ansible Vault

### 8.1. Using a Prompt for Manual Runs

When sudo requires a password, run:

```bash
ansible-playbook -i inventory.ini manage.yml --ask-become-pass
```

Ansible prompts for the escalation password at the start. This option supplies **one password for the run**, so it may not work if managed nodes use different passwords. It does not enable become by itself: the playbook, variables, or flags must still request escalation.

If SSH also requires a password:

```bash
ansible-playbook -i inventory.ini manage.yml \
  --ask-pass \
  --ask-become-pass
```

These are two separate prompts. Not every combination of connection plugin and become plugin authenticates the same way; when moving from Linux SSH to Windows or network devices, read the corresponding plugin documentation.

### 8.2. Using Encrypted Variables for Automated Environments

In CI/CD runs or multi-host deployments, passwords can be stored with Ansible Vault. Reference configuration example:

```yaml
# group_vars/web/vars.yml
ansible_become: true
ansible_become_method: sudo
ansible_become_password: "{{ vault_become_password }}"
```

The `vault_become_password` variable must be defined in a file **encrypted with Ansible Vault** (such as `group_vars/web/vault.yml`). You can use:

```bash
ansible-vault encrypt_string --ask-vault-pass \
  --stdin-name vault_become_password
```

The command prompts for the Vault password and reads the secret to encrypt from standard input; place the generated encrypted YAML block into the appropriate variable location. When running the playbook, supply the Vault password or a protected password source:

```bash
ansible-playbook -i inventory.ini manage.yml --ask-vault-pass
```

**Do not** place plaintext sudo passwords in inventories (such as `ansible_become_password: "real-password"`), and do not push Vault decryption keys alongside the source repository. Avoid printing secret variables with `debug`; use `no_log: true` on tasks that could expose sensitive data. Vault protects secrets **at rest**, but you must continue controlling read permissions, logs, and execution environments.

Vault can be integrated with an appropriate secret management system to avoid manual password entry in pipelines. Whether to use `NOPASSWD` is a privilege design decision on the managed node that must weigh organizational policy and access controls.

## 9. Escalation Methods and Important Limitations

### 9.1. Sudo, su, doas, and Other Plugins

`sudo` is typically the first choice on Linux. In environments using `su`, specify it explicitly:

```yaml
- name: Check privilege using su
  ansible.builtin.command: id -un
  become: true
  become_method: su
  become_user: root
  changed_when: false
```

Unlike sudo, `su` usually authenticates against the target account and may require a different password. Ansible also supports other become plugins such as `doas`, `pfexec`, `runas`, and `machinectl`; availability depends on the operating system and connection plugin in use.

Key limitations to remember:

- **Only one escalation method per host at a time; do not chain `sudo su` inside become settings.**
- Not every connection plugin supports every escalation method.
- `sudoers` rules restricted to a few fixed binaries may be incompatible with how Ansible executes temporary modules.
- Switching privileges does not necessarily create a full systemd/PAM login session, so `systemctl --user` tasks may lack `XDG_RUNTIME_DIR`. If a task requires a fresh systemd session, examine the `machinectl` plugin in official documentation.

### 9.2. Switching Between Two Unprivileged Accounts

Suppose SSH logs in as `deploy` and `become_user: appsvc` is used, where neither is root. Ansible transfers the module to the target machine and must ensure `appsvc` can read the temporary module file created by `deploy`. This can raise temporary file permission errors even when sudo itself succeeds in switching users.

Solutions depending on the environment:

- Install the package providing `setfacl` (commonly `acl`) to support POSIX ACL permissions on the target machine.
- Consider `pipelining` for compatible Python modules: Ansible passes module code over stdin instead of writing a temporary module file. This does not apply to every module, especially file-transferring modules like `copy`/`template`.
- If switching between two regular accounts is not needed, reorganize execution under an appropriate account to avoid this case.
- **Do not carelessly enable world-readable temporary files to work around the error**, as doing so can expose module code or parameters to other local accounts.

### 9.3. Windows and Network Devices Differ from Linux

On **Windows**, the common mechanism is `become_method: runas`; you must determine `become_user`, connection account permissions, UAC, and Windows tokens. Linux `sudo` settings cannot be applied verbatim. With Windows WinRM, the connection account typically already requires administrative privileges for `runas` to operate under Ansible's model.

On **network devices**, `become_method: enable` can elevate a CLI session into privileged EXEC/enable mode, paired with an appropriate connection plugin such as `ansible.netcommon.network_cli`. Enable mode is a network-device-specific mechanism, not running `sudo` on Linux. Before applying, read the vendor/OS collection documentation for your device version.

## 10. Diagnosing Common Become Errors

| Symptom | Likely Cause | Verification Step |
| --- | --- | --- |
| `UNREACHABLE` before reaching tasks | SSH/WinRM or connection plugin error | Check IP/DNS, keys, account, and connectivity; do not blame sudo yet |
| `Missing sudo password`, `sudo: a password is required` | Sudo policy requires a password but Ansible was not given one | Try `-K` or configure an encrypted `ansible_become_password` |
| `Incorrect sudo password` | Supplied password is wrong or the wrong kind | Distinguish SSH password from become password; check account and Vault |
| `user is not in the sudoers file` or `not allowed to execute` | Connection account has not been granted the needed privilege | Check `sudo -l`, sudoers policy, and target user |
| `sudo: command not found` | Managed node lacks `sudo` or it is not in PATH | Identify installed escalation tool; adjust `become_method` |
| `unknown user appsvc` or `user appsvc does not exist` | Target user does not exist yet | Check accounts on the host; create via appropriate admin step if needed |
| `Failed to set permissions on the temporary files...` | Switching between two unprivileged accounts without proper temp module read access | Check ACL/`setfacl`, pipelining, and temp directory settings |
| `Timeout waiting for privilege escalation prompt` or TTY error | Escalation prompt, sudoers, or terminal environment mismatch | Check `sudo -l`, password, TTY requirements; test directly on host |
| `systemctl --user` reports bus error or missing `XDG_RUNTIME_DIR` | Become does not create an interactive-style systemd/PAM session | Check session context, `machinectl` docs, or reorganize how user services run |

Debugging should proceed from connection to permissions:

1. Verify SSH/connection works with a task that does not use become, unless inventory variables already enable become.
2. Run `id -un` without escalation and record the actual connection account.
3. Check `sudo -l` on the managed node under that account.
4. Run `id -un` with `-b`, `--become-user`, and `-K` as needed.
5. If errors persist, inspect `ansible_become*` variables, the selected method, and verbose output from `ansible-playbook -vvv`; avoid leaking logs containing secrets.

When using `--check` or `--diff` to preview configuration changes, Ansible may still need privileges to read system state. **Check mode does not bypass sudo requirements.** For files with sensitive content, weigh data-exposure risks when using `--diff`.

## 11. Practice Lab: Separating Login and Administrative Privileges

**Context:** The `web` group has two Linux machines accessible via SSH as `deploy`, which is permitted to use sudo. You need to prove that a playbook reads state as `deploy` while performing administrative work as `root`.

Using the inventory from section 3 and the playbook from section 5.1:

1. Run without global become enabled, verifying the connection account with `id -un`.
2. Run the `become: true` task and record the execution identity.
3. Try replacing `become_user: root` with an existing service account permitted by sudoers, and compare the outputs.
4. In an isolated test environment, set `ansible_become_user: root` in the inventory and observe why the task keyword `become_user: appsvc` can be overridden; remove the conflict and retry.
5. Finally, run `--check --diff` on an idempotent configuration task suitable for the test machine; verify required privileges before running for real.

Record your observations in the table:

| Case | `ansible_user` | `become` | `become_user` | Expected from `id -un` |
| --- | --- | --- | --- | --- |
| No privilege switch | `deploy` | `false` | Not applicable | `deploy` |
| Administrative escalation | `deploy` | `true` | `root` | `root` |
| Switch to service user | `deploy` | `true` | `appsvc` | `appsvc`, if authorized |

The lab is successful when you can distinguish **who logs in**, **who executes the module**, **which mechanism permits the identity switch**, and **which configuration source actually takes effect**. This forms the foundation for organizing playbooks, roles, collections, Vault, and change verification workflows consistently across fleets.

## Self-Check Questions

1. Why does declaring `become_user: root` without `become: true` typically fail to escalate privileges?
2. What is the difference between `ansible_user` and `ansible_become_user`?
3. Why is `--ask-become-pass` not equivalent to `--ask-pass`?
4. When the inventory sets `ansible_become_user: root` but a task sets `become_user: appsvc`, which setting is likely to apply, and why?
5. When temporary file permission errors occur while switching from `deploy` to `appsvc`, which component should you inspect first?
6. Why cannot `become_method: sudo` be applied verbatim to Windows machines and network devices?

## References

- [Ansible — Understanding privilege escalation: become](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_privilege_escalation.html)
- [Ansible — Controlling how Ansible behaves: precedence rules](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html)
- [Ansible — Become plugins](https://docs.ansible.com/projects/ansible/latest/plugins/become.html)
- [Ansible — Encrypting content with Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_encrypting_content.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
