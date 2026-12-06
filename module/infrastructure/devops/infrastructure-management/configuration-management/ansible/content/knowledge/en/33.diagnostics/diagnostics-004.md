# Troubleshooting `become`, `sudo`, and Temporary File Permission Errors

## 1. Real-World Problem and Diagnostic Goal

An Ansible playbook can SSH into a Linux machine successfully and immediately fail on a task requiring `become`. For instance, connecting as `opslab` works, yet a task with `become_user: root` reports `sudo: a password is required`; or a task running as application user `appsvc` reports it cannot set permissions on Ansible's temporary files. Both involve permissions, yet **their root causes and fixes are completely different**.

In Ansible infrastructure configuration management—especially with roles, multi-environment inventories, Vault, and CI/CD—errors must be diagnosed **at the right layer** before changing configuration. Quick hacks such as disabling host-key checking, granting unrestricted sudo, or running `chmod 777` on a temp directory can turn an operational bug into a security vulnerability.

This lesson focuses on Linux/Unix over `ansible.builtin.ssh` using the `ansible.builtin.sudo` become method. After this lesson, you will be able to:

- Distinguish the **connection user**, **`become` target user**, and **Ansible controller account**.
- Identify SSH, sudo authentication, sudoers policy, shell, Python, and temporary module file errors.
- Diagnose the classic failure when connecting as one unprivileged user and becoming **another unprivileged user**.
- Understand the order in which Ansible tries `setfacl`, `chown`, macOS-style ACLs, `chgrp`, and world-readable temp options.
- Inspect `remote_tmp`, `ansible_common_remote_group`, `pipelining`, and `keep_remote_files` without leaking secrets.
- Build read-only verification playbooks scoped to a single lab host before rolling fixes out across multiple machines.

> **Scope:** Examples use **authorized Linux lab hosts only**. `192.0.2.40` is a documentation address, not a real host. Windows uses `runas`, network devices may use `enable`, and container/local connections have distinct privilege models; do not blindly apply these `sudo` commands to those platforms.

## 2. Distinguishing Three Identities and Two Permission Layers

To understand the failure, first identify **where Ansible is running and under which account**:

| Identity / Context | Example | Role |
|---|---|---|
| **Controller user** | `ci-runner` | Runs `ansible-playbook`, reads inventory, Vault, SSH keys, collections, and `ansible.cfg` on the control machine |
| **Connection user (`ansible_user`)** | `opslab` | Connects via SSH to the managed node and usually creates temporary module files in its own home directory |
| **Become user (`become_user`)** | `root` or `appsvc` | Identity used to execute the task after Ansible invokes the privilege escalation/switching mechanism |
| **Managed node** | `linux-lab-01` | Linux host where modules actually run |
| **Filesystem security context** | User/group, ACLs, SELinux/AppArmor | Determines whether a process can read/write/execute modules or target files |

Two common misconceptions:

1. **`become_user` is not `ansible_user`.** Setting `become_user: appsvc` does not make SSH connect as `appsvc`; SSH still uses the configured connection user.
2. **Setting `become_user` does not enable become.** You must specify `become: true` at the play/task/block level or `ansible_become: true` via effective variables. By default on Linux, `sudo` targets `root` if no target user is declared.

```mermaid
flowchart TD
  A[Controller runs ansible-playbook] --> B[SSH as ansible_user = opslab]
  B --> C{Task has become: true?}
  C -->|No| D[Run module as opslab]
  C -->|Yes| E[sudo plugin switches to become_user]
  E --> F{Target account is root?}
  F -->|Yes| G[Module runs as root if sudo policy allows]
  F -->|No, appsvc| H[Module must be readable and executable by appsvc]
  H --> I[Check ACLs / shared group / temp files]
```

`become` uses **OS-granted permissions**; it cannot bypass policy on its own. Being in an admin group, holding a valid SSH key, or having sudo rights for one specific command does **not automatically** allow becoming every account.

## 3. Classifying Errors by Execution Stage

Before adding debug flags or editing `sudoers`, read **the first meaningful error message** and pinpoint the stage in the flow:

| Error Category | Illustrative Symptom | What to Investigate First |
|---|---|---|
| SSH / transport | `UNREACHABLE!`, `Permission denied (publickey)`, `Connection timed out` | Inventory, IP, DNS, SSH user, SSH key, firewall, `known_hosts` |
| Become authentication | `Missing sudo password`, `sudo: a password is required` | Is become enabled? Is the right sudo password supplied for this host? |
| Sudoers / logon policy | `opslab is not in the sudoers file`, `user is not allowed to execute ...` | Sudo rules for connection user, target user, and module command execution |
| Sudo / TTY | `sudo: sorry, you must have a tty to run sudo` | `requiretty`, pipelining, SSH TTY, and environment policy |
| Module staging | `Failed to create temporary directory`, cannot create/write `~/.ansible/tmp` | Remote user's home, read-only/full filesystem, ACLs, path permissions, `remote_tmp` |
| Sharing temp files between two unprivileged users | `Failed to set permissions on the temporary files Ansible needs to create when becoming an unprivileged user` | `setfacl`, POSIX ACLs, `ansible_common_remote_group`, become user access rights |
| Python / shell | `/usr/bin/python3: not found`, unsupported shell, `Permission denied` on execute | `ansible_python_interpreter`, shell plugin, execute/`noexec` permissions, module type |
| Target file / service | Module runs yet fails with `Permission denied` on `/etc/...` | File mode/owner/group, SELinux/AppArmor, application-specific privileges |

**`UNREACHABLE` is not `FAILED`:** `UNREACHABLE` typically happens before the task can run properly, whereas sudo, temp file, or module errors occur after transport succeeds. Still, connection plugins format errors differently; read the full context rather than relying on a single keyword.

A safe diagnostic approach moves **from least privilege to higher privilege**, using read-only commands and stopping at the first failing step.

## 4. Preparing a Lab Inventory Without Hardcoded Passwords

A minimal directory structure:

```text
ansible-diagnostics/
├── ansible.cfg
├── inventories/
│   └── lab/
│       ├── hosts.yml
│       └── group_vars/
│           └── linux_lab.yml
└── playbooks/
    ├── verify-sudo.yml
    └── verify-appsvc.yml
```

The inventory defines **one Linux host** to keep scope tight:

```yaml
# inventories/lab/hosts.yml
---
all:
  children:
    linux_lab:
      hosts:
        linux-lab-01:
          ansible_host: 192.0.2.40
```

Connection variables are kept separate from playbooks:

```yaml
# inventories/lab/group_vars/linux_lab.yml
---
ansible_connection: ansible.builtin.ssh
ansible_user: opslab
ansible_become_method: sudo
ansible_python_interpreter: /usr/bin/python3
```

`/usr/bin/python3` is a common Linux example; if the managed node uses another interpreter, adjust after verifying. **Do not set `ansible_become: true` globally in this lab**: the goal is enabling become deliberately per test to isolate connection errors from privilege escalation errors.

The Ansible configuration starts with secure defaults:

```ini
# ansible.cfg
[defaults]
inventory = inventories/lab/hosts.yml
host_key_checking = True

[ssh_connection]
pipelining = False
```

Setting `pipelining = False` in the initial verification lets us observe temporary module file creation clearly; this is **not a recommendation to disable pipelining permanently**. In multi-host deployments, review this config per environment and never point defaults at production inventory during development.

If sudo requires a password, use **`--ask-become-pass` (`-K`)** in an interactive lab session or provide `ansible_become_password` via **Ansible Vault/secret manager** in CI. Never store passwords in plaintext YAML, `-e ...` arguments, pipeline logs, or shell scripts captured in history.

## 5. Five-Step Error Isolation Workflow

### Step 1 — Identify Config File, Host, and Connection Method

```bash
# Run from the ansible-diagnostics/ root directory
ansible --version
ansible-config dump --only-changed
ansible-inventory -i inventories/lab/hosts.yml --graph
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/verify-sudo.yml --list-hosts
```

Check `ansible --version` to see which `ansible.cfg`, `ansible-core` version, and controller Python are active. `ansible-config dump --only-changed` shows settings differing from defaults; **inventory host/group vars can override config** and will not necessarily appear in this dump.

Ensure `--graph` lists only `linux-lab-01` under `linux_lab`. If any non-lab host appears, **stop diagnostics** before running any real tasks.

### Step 2 — Test SSH and Shell Without Python or Sudo

```bash
# ansible.builtin.raw runs commands directly over SSH without staging a Python module
ansible -i inventories/lab/hosts.yml linux_lab \
  -m ansible.builtin.raw -a 'id -un' --limit linux-lab-01
```

Expected output is `opslab` (when inventory uses your real lab account). `raw` is useful for separating **working SSH/shell** from **broken Python/module staging**, yet it still runs remotely: run only approved read-only commands. If this step fails to connect, there is no basis yet for editing sudoers or Ansible ACLs.

### Step 3 — Test a Python Module Without Become

```bash
ansible -i inventories/lab/hosts.yml linux_lab \
  -m ansible.builtin.ping --limit linux-lab-01
```

`ansible.builtin.ping` **is not ICMP ping**; it confirms the controller can invoke an Ansible module and run Python on the managed node. If `raw id -un` succeeds while `ping` fails, check the Python interpreter, `remote_tmp`, temp file creation permissions, transfer method, or shell. Do not investigate sudo yet, because this test **does not use become**.

### Step 4 — Test Sudo to Root with a Harmless Task

```bash
# -b enables become; -K prompts for password when sudo policy requires it
ansible -i inventories/lab/hosts.yml linux_lab \
  -m ansible.builtin.command -a 'id -u' \
  -b -K --limit linux-lab-01
```

If the account is allowed to sudo to root, expected `stdout` is `0`. `-K` **only prompts for a password**—it does not enable become on its own, which is why `-b` is also passed. For accounts with approved `NOPASSWD` rules, `-K` can be omitted during testing; never change sudoers to `NOPASSWD: ALL` merely to avoid typing a password.

If it returns `Missing sudo password`/`a password is required`, check credentials. If it returns `not allowed to execute` or a sudoers error, that is a permissions/policy issue—supplying the right password still will not grant unpermitted rights.

### Step 5 — Test Switching to Another Unprivileged User

```bash
# Use only if sudo policy ALLOWS opslab to become appsvc.
ansible -i inventories/lab/hosts.yml linux_lab \
  -m ansible.builtin.command -a 'id -un' \
  -b -K --become-user appsvc --limit linux-lab-01
```

If Step 4 succeeds yet Step 5 reports a **temporary module file permissions** error, this is typically the case where `remote_user` and `become_user` **are both non-root**. Before adjusting ACLs or groups, confirm that `appsvc` actually exists and sudo policy allows switching to it.

## 6. Read-Only Diagnostic Playbooks Suitable for Git

### 6.1. Checking Sudo to Root

```yaml
# playbooks/verify-sudo.yml
---
- name: Verify SSH and sudo identity on Linux lab
  hosts: linux_lab
  gather_facts: false

  tasks:
    - name: Read connection username without become
      ansible.builtin.command: id -un
      changed_when: false
      register: ssh_identity

    - name: Read UID after sudo to root
      ansible.builtin.command: id -u
      become: true
      become_method: sudo
      become_user: root
      changed_when: false
      register: root_identity

    - name: Assert expected identities
      ansible.builtin.assert:
        that:
          - ssh_identity.stdout == 'opslab'
          - root_identity.stdout == '0'
        fail_msg: 'Connection or sudo did not use the expected accounts'
```

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/verify-sudo.yml --syntax-check

# Once target host and sudo policy are verified
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/verify-sudo.yml --ask-become-pass --limit linux-lab-01
```

The `command` tasks set `changed_when: false` because `id` only reads identity and does not alter host state. **Do not rely on `--check` alone here**: command/action modules may be skipped in check mode, preventing actual diagnosis of sudo behavior.

### 6.2. Checking Privilege Escalation to an Application User

```yaml
# playbooks/verify-appsvc.yml
---
- name: Verify sudo to unprivileged service account
  hosts: linux_lab
  gather_facts: false

  tasks:
    - name: Read identity when becoming appsvc
      ansible.builtin.command: id -un
      become: true
      become_method: sudo
      become_user: appsvc
      changed_when: false
      register: app_identity

    - name: Assert become identity
      ansible.builtin.assert:
        that:
          - app_identity.stdout == 'appsvc'
```

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/verify-appsvc.yml --ask-become-pass --limit linux-lab-01
```

Success proves this module ran as `appsvc` under lab conditions; it does not prove `appsvc` can read every application file or access every secret. If the task fails before reaching `register`, inspect the **module staging/temp file sharing** error rather than modifying the `assert` logic.

## 7. Identifying Root Causes of `sudo` Errors

`ansible.builtin.sudo` is a **become plugin** that invokes the host's `sudo` utility; Ansible does not grant OS privileges itself. Behavior is governed by `/etc/sudoers`, files under `/etc/sudoers.d/`, LDAP/SSSD, or equivalent policy engines.

### 7.1. Missing or Incorrect Password

Example errors:

```text
Missing sudo password
sudo: a password is required
```

This indicates `sudo` requires authentication. Run `-K` in an authorized interactive session. In CI/CD, store the password in a secret manager or Ansible Vault, e.g., **inside an encrypted Vault file**:

```yaml
# Value entered in Ansible Vault editor, NEVER committed in plaintext
vault_sudo_password: '<actual password issued by administration>'
```

Then map via variable reference in controlled `group_vars`:

```yaml
# Illustrative reference without real secrets
ansible_become_password: '{{ vault_sudo_password }}'
```

When using environment-specific Vaults, ensure CI provides the matching Vault ID/credential per environment. If the password is wrong or the account is locked, `-K` alone will not fix it. **The sudo password and SSH password are two separate secrets**, even if an organization intentionally aligns them in a lab.

### 7.2. Not Permitted to Sudo to Target User

If the error looks like:

```text
opslab is not in the sudoers file
Sorry, user opslab is not allowed to execute ... as appsvc
```

Administrators can inspect granted rules on the host **under the account being diagnosed**:

```bash
# Over an authorized SSH shell or via raw when appropriate
sudo -n -l
```

`sudo -n -l` lists sudo privileges viewable **without prompting for authentication**. If policy requires a password, the command may fail even though the user has rights once authenticated; in that case inspect per admin-approved procedures. Sudo rule lists can also reveal internal privilege models; do not paste raw output into public logs.

Never add `opslab ALL=(ALL) NOPASSWD: ALL` to `sudoers` just to make a playbook pass. Ansible executes modules from changing temporary paths; **sudoers rules restricted to one fixed command** like `/bin/mkdir` are often insufficient for Python Ansible modules, yet that does not justify granting unlimited root to every job. Use approved accounts/roles, separate environments, and orchestrate credentials via AWX/Controller when appropriate.

### 7.3. Wrong Become Method or Sudo Flags

```yaml
---
- name: Run an approved administrative command
  hosts: linux_lab
  gather_facts: false
  tasks:
    - name: Check root UID
      ansible.builtin.command: id -u
      become: true
      become_method: sudo
      become_user: root
      changed_when: false
```

In `ansible.builtin.sudo`, `become_user` defaults to `root` and the default flags are typically `-H -S -n`, per current plugin documentation. If a repository or CI overrides `ansible_become_flags`/`ansible_sudo_flags`, inspect the **effective value** before arbitrarily adding `-i`, `-s`, or TTY requirements. Some organizations configure `nologin` shells for service accounts; switching to such accounts requires compatible policy and execution configuration, not necessarily indicating an Ansible bug.

## 8. Understanding Temporary Module File Creation

Many Ansible tasks on Unix run by **preparing the module** on the controller, placing it in a temporary directory on the host, and invoking Python/shell there to execute it. The default path managed by the POSIX shell plugin is typically:

```text
~/.ansible/tmp
```

Customizable via `ansible_remote_tmp` or `remote_tmp` under `[defaults]`:

```ini
# ansible.cfg — change only with a concrete reason
[defaults]
remote_tmp = ~/.ansible/tmp
```

```yaml
# Inventory variable can override config per host/group
ansible_remote_tmp: ~/.ansible/tmp
```

In that path, `~` resolves in the context of the user/shell on the managed node, **not the operator's home directory on the controller**. When connecting as `opslab`, the temp directory generally belongs under a location where `opslab` has create/write rights. Never point it at `/root` and expect an unprivileged user to create files there.

Common reasons creating/writing temporary files fails:

- The home directory or parent directories do not exist or lack traverse (`x`) or write (`w`) permissions for the connection user.
- Filesystem is read-only, full, or out of inodes/quota.
- Mount options or security policies block the operation; hardened environments may use `noexec` or MAC policies.
- A custom temp path in config/inventory does not match connection user permissions.
- Transfer method (SFTP/SCP) is blocked; Ansible cannot stage the module onto the host as expected.
- Another user created the temp directory as root, preventing the normal SSH user from managing it in later runs.

### Safe Read-Only Checks

Run over SSH on **the exact lab host** after confirming owner and access rights:

```bash
# On managed node as connection user opslab
id -un
printf 'HOME=%s\n' "$HOME"
ls -ld "$HOME" "$HOME/.ansible" "$HOME/.ansible/tmp"
df -h "$HOME"
df -i "$HOME"
```

`ls` will report missing files if Ansible has not created that directory yet; mere absence is not automatically a bug. Verify whether the user **can create it when needed** under granted permissions; never immediately run `sudo chmod -R 777 ~/.ansible` or change ownership of an entire home directory, which weakens security and causes other errors.

To inspect permissions along each parent directory when available:

```bash
# These utilities may not be preinstalled on all distributions
namei -l "$HOME/.ansible/tmp"
stat -c '%A %U:%G %n' "$HOME" "$HOME/.ansible"
```

On systems with SELinux/AppArmor, POSIX permissions shown by `ls -l` are only **one layer**. Even if mode looks permissive, MAC policy can deny access. Check audit logs or SELinux contexts with authorized privileges; **never disable SELinux/AppArmor to bypass errors**.

## 9. Hardest Case: SSH as Unprivileged User, `become` as Another Unprivileged User

With two unprivileged accounts `opslab` and `appsvc`:

```text
SSH connection user: opslab
  └── creates temp module file owned by opslab
        └── task must execute as appsvc
              └── appsvc may NOT be able to read opslab's temp module file
```

When becoming `root`, root can usually read files created by `opslab`, avoiding this sharing issue. When neither account is root, Ansible must find a way **for the target user to read the temporary module file** with minimal exposure.

Per Ansible documentation, on POSIX the fallback order can include:

1. Try **`setfacl`** if the tool exists and the filesystem supports POSIX.1e ACLs to grant read access to the target user.
2. Otherwise, try **`chown`** on systems allowing an unprivileged connection user to transfer ownership this way.
3. On macOS, Ansible can try **`chmod +a`** for macOS-style ACLs.
4. If **`ansible_common_remote_group`** is configured, try `chgrp` on the file to a group both users genuinely belong to, with appropriate group permissions.
5. If no targeted protection works, some settings allow **world-readable temp** as a last resort, though this is disabled by default for security reasons.

Notably, when `chgrp` succeeds, Ansible may **assume** the target user can read the file and skip subsequent fallbacks **without verifying** whether the user actually belongs to that group. Consequently, setting `ansible_common_remote_group` to a group they do not actually share can turn a "cannot set temp permissions" error into a confusing `Permission denied` error afterward.

### 9.1. `setfacl` and ACLs Are the Preferred Path

On Linux, check ACL utilities and group membership:

```bash
# Read-only checks, no permission changes
command -v setfacl
command -v getfacl
id -nG opslab
id -nG appsvc
```

If `setfacl` is missing, an administrator can install the package (often named `acl`, exact name depends on distribution) once approved. However, **installing the tool is not enough** if the filesystem or mount does not support POSIX ACLs. Check with the filesystem administrator and test permissions in an isolated lab directory rather than on sensitive production files.

The example below is a **permission test on a harmless file**, only when permitted by the admin and both accounts exist. It changes no policies on application files:

```bash
# Run on managed node as opslab, strictly inside an isolated lab directory
mkdir -p "$HOME/ansible-acl-lab"
chmod 700 "$HOME/ansible-acl-lab"
printf 'acl test\n' > "$HOME/ansible-acl-lab/probe.txt"
chmod 600 "$HOME/ansible-acl-lab/probe.txt"

# Only when lab admin permits setfacl and policy supports it.
setfacl -m u:appsvc:rx "$HOME/ansible-acl-lab"
setfacl -m u:appsvc:r "$HOME/ansible-acl-lab/probe.txt"
getfacl "$HOME/ansible-acl-lab/probe.txt"
```

If `setfacl` reports `Operation not supported`, `Invalid argument`, or `Permission denied`, check filesystem/mount options, ownership, `setfacl` capability, and account permissions before running Ansible. **Do not switch to `chmod 644` on module files** just to test readability: module arguments may contain sensitive data.

This experiment works when the user owns the file and the filesystem supports ACLs. `appsvc` also needs traverse (`x`) permission along parent directories; if `opslab`'s home has mode `0700`, `appsvc` still cannot reach `probe.txt` even if ACLs on `ansible-acl-lab` are set. In a lab, adjust parent-path ACLs **only when genuinely required and approved**, or pick a dedicated test directory designed for both accounts. Never broadly open production user home directories.

### 9.2. Using `ansible_common_remote_group` When a Shared Group Exists

Another fallback is a shared POSIX group such as `appshared`. Before using it, verify:

```bash
id -nG opslab
id -nG appsvc
getent group appshared
```

Only when both users **genuinely have membership** in the same group and policy allows it, consider:

```yaml
# inventories/lab/group_vars/linux_lab.yml — optional, not enabled by default
ansible_common_remote_group: appshared
```

This option **does not create the group** or grant membership. When `chgrp` returns success, Ansible does not separately confirm `appsvc` can access the file; therefore run `verify-appsvc.yml` afterward. Before relying on a shared group, evaluate the impact of sharing temp modules with **any other users in that group** against system security policy. When POSIX ACLs work, they usually grant finer per-user control.

### 9.3. Why `world_readable_temp` Is Usually the Wrong Fix

Shell plugin docs allow a last-resort setting:

```ini
# Secure default to keep; do not set true as a 'quick fix'.
[defaults]
allow_world_readable_tmpfiles = false
```

A corresponding variable is `ansible_shell_allow_world_readable_temp`, defaulting to `false`. Setting `true` can cause Ansible to create temp module files **readable by every user on the managed node**, risking exposure of sensitive module parameters. `no_log: true` **only restricts Ansible output/logs**; it does not prevent local system users from reading world-readable temp files.

Therefore, `world_readable_temp` is **not** recommended on multi-user systems, production, or tasks handling secrets. First prefer ACLs, proper account permissions, an approved connection model, or pipelining for supported modules. If an unavoidable system forces world-readable fallback, it must be an explicit risk-accepted organizational decision, not standard project config.

## 10. Pipelining Can Help but Does Not Solve Every Temp Error

SSH pipelining sends **supported Python modules** over stdin rather than writing temporary module files on the host. This avoids part of the temp-file sharing issue between two unprivileged users and reduces connection overhead. However:

- Pipelining does not apply to **every module**; file-transfer modules or actions such as `copy`, `fetch`, and `template` still handle files/data.
- Pipelining can conflict with `sudo requiretty` and certain privilege escalation policies.
- When `ANSIBLE_KEEP_REMOTE_FILES`/`keep_remote_files` is enabled, Ansible **disables pipelining**.
- Target files, application permissions, SELinux/AppArmor, working directories, and task commands still must be valid.

Lab example enabling it temporarily for a read-only test:

```bash
# Override for a single test run on one Linux lab host
ANSIBLE_SSH_PIPELINING=true \
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/verify-appsvc.yml --ask-become-pass --limit linux-lab-01
```

If inventory defines `ansible_ssh_pipelining` or `ansible_pipelining`, variables can **override** environment config depending on precedence. Use `ansible-config dump`, host/group vars, and controlled verbose logs to verify actual state; never assume pipelining is active just because an env var was set.

To test `requiretty` interaction, compare the same playbook with pipelining off and on **against the same host and account**. If only pipelining fails, inspect sudoers; do not disable `requiretty` system-wide on your own. Changes to sudo policy must be approved by administration and scoped to needed accounts/hosts.

## 11. `remote_tmp`, Filesystem, Execution Permissions, and Python Interpreter

Some `Permission denied` errors are **not directly caused by sudo**:

| Scenario | Check Signal | Reasonable Resolution |
|---|---|---|
| Remote home owned incorrectly | `ls -ld ~` shows connection user lacks write/traverse | Admin fixes ownership/path properly; no `chmod 777` |
| `remote_tmp` points to root-owned dir | `ansible-config dump`/inventory vars point to wrong path | Set path suited to remote user with private permissions |
| Filesystem full or out of inodes | `df -h`, `df -i`, quota | Free/expand storage via procedure; do not blindly change perms |
| Read-only filesystem | `mount`, `Read-only file system` message | Resolve mount/storage state before re-running |
| `noexec` on temp volume | File can be created but not executed | Verify mount/policy; pick approved temp path if module needs exec |
| SELinux/AppArmor denial | POSIX modes look right yet audit shows MAC denial | Analyze contexts and policy; do not disable protection |
| Wrong Python interpreter | `raw id` works, `ping` reports missing Python | Check `command -v python3`, set matching `ansible_python_interpreter` |
| SFTP/SCP restricted | `raw` works yet module staging/transfer fails | Inspect SSH transfer logs and `ansible_ssh_transfer_method`; coordinate with server admin |

**`system_tmpdirs` is not an arbitrary list for adding broad-permission paths.** The POSIX shell plugin defaults to `/var/tmp`, `/tmp` and may use them when a system-level temp directory is required. Docs note these paths must exist with proper permissions and ownership set by an administrator; never add a world-writable directory lacking the sticky bit to the list. Distinguish **shared parent directory permissions** from **private permissions on module files inside**.

When temp files are left behind after an aborted run, leftover artifacts may exist. **Never bulk-delete `~/.ansible/tmp` while other Ansible jobs are running**, especially on a shared controller/host. Clean up only files or directories confirmed to belong to your run and no longer in use.

## 12. Using Verbose Logs to Confirm Hypotheses Without Leaking Secrets

If basic checks are inconclusive, run against a single lab host with moderate verbosity:

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/verify-appsvc.yml --ask-become-pass \
  --limit linux-lab-01 -vvv
```

In the output, look for **the final step before the error**: the SSH command, sudo invocation, remote temp creation messages, `setfacl`, `chown`, `chmod`, `chgrp`, transfer result, or Python traceback. **There is no need to paste the full log** to resolve the issue; extract only sanitized excerpts with hostnames, key paths, and sensitive data redacted.

Key precautions:

- `-vvv` can reveal temp paths, usernames, module arguments, and controller paths. Never enable it by default in CI handling production data.
- `no_log: true` suppresses sensitive task results, yet must not be treated as encryption for logs or filesystems.
- `ansible_become_password`, `ansible_password`, and Vault keys must never appear in `-e ...` commands or debug variables.
- `ansible-inventory --list` or `--host` can expose secrets in hostvars; use `--graph` when only confirming groups/hosts.
- Never enable `keep_remote_files` in production just to inspect temp modules; it increases risk of leaving module payloads behind and disables pipelining.

When organizational policy requires retaining logs for audit, store only sanitized excerpts in access-controlled storage with defined retention. Even read-only checks against staging/production require valid authorization.

## 13. Three Diagnostic Scenarios with Walkthroughs

### Scenario A — SSH Succeeds, Sudo to Root Reports Missing Password

```text
raw: id -un          -> opslab
ansible.builtin.ping -> pong
command id -u -b     -> Missing sudo password
```

**Reasoning:** SSH, Python, and module staging are not the bottleneck. The task fails only after enabling become. Inspect sudo rules and matching credentials, and test with `-K` in lab if permitted. If `-K` still returns `not allowed to execute`, it is a sudo policy issue rather than a password issue. Never switch the inventory user to root just to bypass policy.

### Scenario B — Root Works, `appsvc` Fails on Temp Files

```text
raw: id -un                  -> opslab
ping without become          -> pong
command id -u -b             -> 0
command id -un -b -U appsvc  -> Failed to set permissions on temporary files ...
```

**Reasoning:** The connection user has root sudo access, yet module files created by `opslab` are not being shared safely with `appsvc`. Check `setfacl`, filesystem POSIX ACL support, an actual shared group and `ansible_common_remote_group`, or test pipelining for Python modules if sudo policy allows. Never set `world_readable_temp: true` as a quick fix.

### Scenario C — `raw` Works, Non-Become `ping` Fails on Temp Dir

```text
raw: id -un             -> opslab
ping without become     -> Failed to create temporary directory
```

**Reasoning:** Sudo is not involved yet. Inspect `HOME`, write/traverse permissions, `remote_tmp`, filesystem space, Python, and transfer method. A custom temp path in `ansible.cfg` may point to a missing or root-owned directory. Fix the path/permissions before testing `-b`.

## 14. Error Lookup Table and First Actions

| Message / Symptom | Likely Root Causes | First Action to Take |
|---|---|---|
| `UNREACHABLE` | SSH user/key, DNS, firewall, host key | Test `raw id -un` and check `-i`, `ansible_user`, connectivity |
| `Missing sudo password` | Sudo secret not supplied or config requires password | Test `-K` in lab, verify `ansible_become_password` source |
| `sudo: a password is required` | Sudo requires authentication | Verify credentials; never add unconditional `NOPASSWD ALL` |
| `not in sudoers` | User lacks sudo rights | Ask admin to review policy; do not self-escalate |
| `Sorry, user ... not allowed ... as appsvc` | Sudoers disallows target user | Verify `become_user` target and approved policy |
| `sudo: sorry, you must have a tty` | `requiretty`/TTY, possibly interacting with pipelining | Try disabling pipelining in lab, review sudoers with admin |
| `Failed to create temporary directory` | `remote_tmp`, wrong home permissions, full/RO storage | Check path permissions, `df`, mounts, `ansible_remote_tmp` |
| `Failed to set permissions on the temporary files...` | Two unprivileged users cannot share temp module files | Check `setfacl`, POSIX ACLs, shared group; do not enable world-readable |
| `Operation not supported` on `setfacl` | Filesystem/mount lacks required ACL support | Coordinate with filesystem admin, test compatible temp location |
| `Permission denied` running module | Execute/path permissions, MAC, target user cannot read file | Inspect owner/group/ACLs along full path and security context |
| `python3: not found` | Wrong interpreter or Python missing on managed node | Use `raw` and `command -v python3`; set matching interpreter |
| SFTP transfer failure | SSH server/transport policy, SFTP subsystem | Read transfer logs; check plugin and `ansible_ssh_transfer_method` |
| Fails only with pipelining enabled | Sudo `requiretty` or incompatible plugin | Compare on same host; do not weaken policy arbitrarily |
| Fails only in CI, not on laptop | Different config, inventory vars, keys, EE, sudo account | Compare `ansible --version`, config, hosts, and credentials |

## 15. Workflow Across Multiple Hosts or Environments

```mermaid
flowchart TD
  A[Receive error from CI or playbook] --> B[Select exact inventory and one failing host]
  B --> C[Test raw SSH / shell]
  C --> D{SSH/shell OK?}
  D -->|No| E[Fix connectivity or SSH permissions]
  D -->|Yes| F[Test ping without become]
  F --> G{Python module OK?}
  G -->|No| H[Check Python, remote_tmp, and transfer]
  G -->|Yes| I[Test sudo to root]
  I --> J{Sudo root OK?}
  J -->|No| K[Check password, sudoers, TTY]
  J -->|Yes| L[Test required become_user]
  L --> M{Target user is root or appsvc?}
  M -->|appsvc and temp error| N[Check ACLs, common group, pipelining]
  M -->|OK| O[Verify application tasks and target files]
  N --> O
  O --> P[Test staging, batched rollout, and post-checks]
```

Apply this workflow **independently per host group**, since sudo policy, ACLs, filesystems, container base images, and service accounts can differ across development, staging, and production. Across multiple hosts, fix only the verified cause rather than applying a global `ansible_remote_tmp` or `ansible_common_remote_group` when machines do not share identical policies.

**Environment scoping example:** if only the `linux_appsvc` group needs to switch to `appsvc` and its filesystem supports ACLs, place those hosts in that group, test `verify-appsvc.yml` on one staging host, and then gradually expand `--limit` or `serial`. If one host has a distinct SELinux policy, document the exception and review with security before rollout.

## 16. Hands-On Exercises

### Exercise 1 — Read and Classify Errors

Given three messages:

```text
1. Permission denied (publickey)
2. sudo: a password is required
3. Failed to set permissions on the temporary files Ansible needs to create
   when becoming an unprivileged user
```

Identify whether each belongs to SSH, sudo, or temporary module sharing. Propose one **read-only** check for each without escalating unapproved privileges.

**Answer:** (1) SSH authentication: check `ansible_user`, keys/agent, `known_hosts`; (2) sudo authentication: `-K`/Vault and sudo policy; (3) two unprivileged users: check `setfacl`, POSIX ACLs, shared group, and temp permissions.

### Exercise 2 — Test Two Independent Identities

In a lab with `opslab` and `appsvc`, run `verify-sudo.yml` and `verify-appsvc.yml` when authorized by the admin. Explain why `verify-sudo.yml` passing **does not prove** becoming `appsvc` will succeed. If `verify-appsvc.yml` fails on temp files, list at least three hypotheses to check before modifying sudoers.

### Exercise 3 — Evaluate an Unsafe Proposal

A colleague proposes:

```ini
[defaults]
allow_world_readable_tmpfiles = true
```

because a `become_user: appsvc` task failed. Explain the risk and propose an alternative sequence: check ACLs, test `setfacl`, use a shared group **once verified**, consider pipelining for Python tasks, and review sudo policy.

### Exercise 4 — Diagnose Failures When Enabling Pipelining

A host allows `sudo` normally yet reports `must have a tty` when `ANSIBLE_SSH_PIPELINING=true`. Which command should be run to confirm the failure is specific to pipelining? Why should you not edit `/etc/sudoers` across production without approval?

### Exercise 5 — Multi-Host Diagnostics

You have 30 Linux hosts, yet only 4 report temp file creation failures during a service configuration playbook. Design an investigation sequence: `--list-hosts`, `--limit` one failing host, `raw id -un`, `ping`, inspect home/tmp permissions and filesystem, compare `group_vars`/`host_vars` against healthy hosts, verify the fix in staging, and roll out in batches.

**Self-check question:** Why is `chmod -R 777 ~/.ansible` not a proper solution?

**Answer:** It allows other users to access or tamper with temp data that may contain sensitive module parameters, fails to fix sudoers/ACL/SELinux issues, and breaks baseline permission policies. Fix exact ownership/ACLs, paths, and target accounts using least privilege instead.

## 17. Checklist Before Concluding the Error Is Resolved

- [ ] Confirmed exact inventory, host, connection plugin, and SSH user.
- [ ] Used read-only commands to isolate SSH connectivity, Python modules, sudo root, and target become user.
- [ ] Did not substitute `-K` for `-b`, and did not assume `become_user` enables become automatically.
- [ ] Verified sudoers/policy for the exact connection user, target user, and TTY requirements.
- [ ] Verified `remote_tmp`, parent directory permissions, filesystem space/inodes, Python interpreter, and transfer method as needed.
- [ ] For two unprivileged users, checked `setfacl`/POSIX ACLs and actual shared group membership before using `ansible_common_remote_group`.
- [ ] Did not enable `world_readable_temp` or `chmod 777` on module files to bypass errors.
- [ ] If using pipelining, checked compatibility with `sudo requiretty`, task types, and `keep_remote_files`.
- [ ] Did not disable SELinux/AppArmor or SSH host-key verification just to make errors vanish.
- [ ] Vault/secret manager protects passwords; verbose/debug and inventory outputs do not leak data.
- [ ] Verified the fix on a lab/staging host, tested idempotent re-runs, and rolled out in batches across multiple hosts.
- [ ] Recorded root cause, approved fix, change scope, and rollback plan.

## Official References

- [Ansible — Understanding privilege escalation: become](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_privilege_escalation.html): `become`, `become_user`, sudo limits, risks when becoming an unprivileged user, and options for granting temporary module file access.
- [Ansible — `ansible.builtin.sudo` become plugin](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/sudo_become.html): target user, flags, password, and sudo configuration.
- [Ansible — `ansible.builtin.sh` shell plugin](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/sh_shell.html): `remote_tmp`, `system_tmpdirs`, `common_remote_group`, `world_readable_temp`, and variable overrides.
- [Ansible — `ansible.builtin.ssh` connection plugin](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/ssh_connection.html): SSH args, transfer method, pipelining, and host-key checking.
- [Ansible — Configuration settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html): precedence, `ANSIBLE_PIPELINING`, `ANSIBLE_KEEP_REMOTE_FILES`, `allow_world_readable_tmpfiles`, and debugging.
- [Ansible — Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html): managing SSH/become passwords and sensitive variables.
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): limits of simulation when diagnosing modules and differences from real runs.
