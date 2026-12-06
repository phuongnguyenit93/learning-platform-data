# Managing Accounts, Groups, and SSH Authorized Keys

## Lesson Objectives

In the **Operating Systems** chapter of the Ansible module, creating service accounts, assigning groups, and granting SSH login access are foundational operations for consistent server management. After this lesson, you will be able to:

- Manage accounts on managed nodes using `ansible.builtin.user`: create, modify attributes, lock, or delete accounts as required.
- Create and manage groups with `ansible.builtin.group`, understanding the relationship between primary and supplementary groups.
- Provision, update, and revoke SSH public keys using `ansible.posix.authorized_key`.
- Distinguish `groups`, `append`, `primary` (`group`), `remove`, `state`, and `exclusive` to avoid unintended permission changes.
- Manage home directories, shells, UID/GID, file permissions, and SSH keys following the principle of least privilege.
- Verify state using `id`, `getent`, `stat`, and `sshd`, and test idempotence before fleet-wide rollout.
- Handle differences across Linux/Unix operating systems and establish a controlled access-revocation workflow.

In infrastructure configuration automation, Ansible must ensure machines have accounts, groups, and login methods compliant with policy. These settings directly affect system access; a mistake in the primary group or `authorized_keys` list can lock users out or allow an unauthorized account to log in.

## 1. Account, Group, and SSH Key Model

On Linux/Unix, a user account typically has these attributes:

- **Username**: login identifier, e.g., `deploy`, `appsvc`.
- **UID**: numeric user identifier; the OS uses UID to assign file and process ownership.
- **Primary group**: the account's main group, usually identified by GID in the account database.
- **Supplementary groups**: additional groups granting access to resources.
- **Home directory**: personal directory, typically `/home/deploy`.
- **Login shell**: shell used on interactive login, e.g., `/bin/bash`; service accounts may use `/usr/sbin/nologin`.
- **Authentication**: authentication mechanism, such as password, SSH public key, certificate, or external identity integration.

SSH public key authentication uses a key pair:

```text
User machine / CI (SSH client)
  Private key: kept secret, never sent to the server
          |
          | SSH public-key authentication
          v
Managed node (SSH server)
  ~/.ssh/authorized_keys
  Public key allowed to log in
```

The private key must remain on the client side or in an approved secret manager. Ansible only needs to install the **public key** into the target account's `authorized_keys` file. Never send private keys to managed nodes or store plaintext private keys in repositories.

| Component | Where usually managed | Purpose |
| --- | --- | --- |
| User account | Managed node, via `user` module | Identity for processes and login sessions |
| Primary group | Managed node, via `group` module and user's `group` attribute | Account's primary group |
| Supplementary groups | Managed node, via user's `groups` attribute | Additional permissions for resources |
| Public key | `~/.ssh/authorized_keys` on managed node | Allows corresponding client to authenticate over SSH |
| Private key | Client/agent/secret manager | Proves client possesses the key; kept secret |

Ansible manages **desired state**. If an account already exists, the module can adjust attributes to match the declared configuration; if the configuration already matches, the next run typically reports no changes.

## 2. Preparing Inventory and Administrative Privileges

Example inventory for two Linux machines in a lab:

```ini
[linux]
app01 ansible_host=192.0.2.10 ansible_user=automation
app02 ansible_host=192.0.2.11 ansible_user=automation
```

These IPs belong to the documentation range. When practicing on real machines, substitute hosts you are authorized to manage and configure appropriate SSH connectivity.

Creating users, groups, home directories, and authorized keys usually requires administrative privileges. If the connecting account has sudo privileges, the play can use:

```yaml
---
- name: Manage accounts on Linux
  hosts: linux
  become: true
  gather_facts: true
  tasks:
    - name: Check operating system
      ansible.builtin.debug:
        msg: "{{ ansible_facts['distribution'] }} {{ ansible_facts['distribution_version'] }}"
```

Test on a single host first:

```bash
ansible -i inventory.ini linux --list-hosts
ansible -i inventory.ini linux --limit app01 -m ansible.builtin.ping
```

`--list-hosts` only confirms the selected host set; Ansible's `ping` checks connectivity and ability to run Python modules, not ICMP ping.

Do not enable `become` merely by flipping a flag without verifying privileges on the managed node. The connecting account must be authorized under sudoers policy; SSH private keys and become passwords are managed separately.

## 3. Managing Groups with `ansible.builtin.group`

The `ansible.builtin.group` module creates, modifies, or deletes a group on a managed node.

Example creating an application group and an operations group:

```yaml
- name: Create application group
  ansible.builtin.group:
    name: appteam
    state: present
    system: false

- name: Create operations group
  ansible.builtin.group:
    name: ops
    state: present
```

Commonly used parameters:

| Parameter | Meaning | Notes |
| --- | --- | --- |
| `name` | Group name | Required |
| `state: present` | Ensure the group exists | Most common choice |
| `state: absent` | Delete the group | Use only when certain no dependencies remain |
| `gid` | Desired GID | Control when cross-host consistency is needed |
| `system: true` | Create a system group | For system accounts/services |
| `force` | Allow removing group per OS conditions | Has consequences; do not enable arbitrarily |

If an application needs a fixed GID across multiple hosts, choose the value according to organization-wide UID/GID allocation and check before applying. A GID colliding with another group can cause unexpected file ownership or permissions.

Verify groups after creation:

```bash
getent group appteam
getent group ops
```

Output looks like `group_name:x:GID:member1,member2`. The supplementary member list may omit users who only have that group as their primary group.

Documentation: [ansible.builtin.group](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/group_module.html).

## 4. Creating Accounts with `ansible.builtin.user`

Example creating the `appsvc` service account:

```yaml
- name: Create service account
  ansible.builtin.user:
    name: appsvc
    comment: "Service account for orders application"
    group: appteam
    groups: ops
    append: true
    home: /var/lib/appsvc
    create_home: true
    shell: /usr/sbin/nologin
    system: true
    state: present
```

Parameter meanings:

| Parameter | Meaning | Notes |
| --- | --- | --- |
| `name` | Account name | Required |
| `comment` | Description/GECOS | Should describe role, never embed secrets |
| `uid` | Desired UID | Check for UID conflicts |
| `group` | Primary group | Group must exist or be managed beforehand |
| `groups` | List of supplementary groups | May affect existing groups |
| `append` | Keep existing supplementary groups and add requested ones | Not append behavior by default |
| `home` | Home directory path | Depends on OS and directory policy |
| `create_home` | Create home directory when creating user | Does not mean every custom parent path already has proper permissions |
| `shell` | Login shell | Service accounts should use a policy-compliant non-login shell |
| `system` | Create a system account | Not every OS handles system UID ranges identically |
| `state` | `present` or `absent` | Deleting accounts requires assessing associated data and processes |
| `expires` | Account expiration timestamp on supported platforms | Representation/support depends on OS |
| `password_lock` | Lock the login password field on supported platforms | Does not automatically disable all SSH/public-key mechanisms |
| `remove` | Remove home/mail spool when deleting user on supported platforms | May lose data; consider carefully before using |

`group` sets the **primary group**, whereas `groups` sets **supplementary groups**. These are two separate configurations. The example above sets primary group `appteam` and appends `ops`.

### 4.1. Be Careful with `append` and `groups`

If you write:

```yaml
groups:
  - ops
append: false
```

Ansible may overwrite the user's supplementary group list so only the declared group remains, stripping other supplementary groups the account previously belonged to. This can revoke access to directories or services.

When you want to **add** a group while keeping existing ones, use:

```yaml
groups:
  - ops
append: true
```

If the goal is to enforce the entire group list strictly by policy, `append: false` may be appropriate, but identify which groups will be removed and verify before deploying. Never use `append: false` when you merely intend to add one new group.

### 4.2. Creating an Operator Account with Home and Shell

```yaml
- name: Create deploy account
  ansible.builtin.user:
    name: deploy
    comment: "Automation deployment user"
    group: deploy
    groups:
      - appteam
      - ops
    append: true
    home: /home/deploy
    create_home: true
    shell: /bin/bash
    state: present
```

The primary group `deploy` must be created beforehand or handled by an appropriate step. For interactive users, login shell and home directory must conform to organizational policy. Do not assign `/bin/bash` to service accounts unless actually required.

### 4.3. Locking and Unlocking Accounts

`password_lock` can lock the password field on supported platforms:

```yaml
- name: Lock account password
  ansible.builtin.user:
    name: deploy
    password_lock: true
    state: present
```

Unlock when approved:

```yaml
- name: Unlock account password
  ansible.builtin.user:
    name: deploy
    password_lock: false
    state: present
```

**Locking a password does not necessarily block SSH public-key logins or every authentication mechanism.** Login behavior also depends on the SSH daemon, PAM, shell, account state, and OS policy. To revoke SSH public-key login access, handle `authorized_keys` separately.

### 4.4. Deleting Users

```yaml
- name: Delete account when approved
  ansible.builtin.user:
    name: olddeploy
    state: absent
    remove: false
```

The example sets `remove: false` to avoid removing the home directory/mail spool via this parameter. If `remove: true` is set, the module may delete the home directory/mail spool on supported platforms. Application data or files owned by the user may exist outside home; deleting an account does not replace archiving, ownership transfer, and audit retention plans.

Before deleting a user:

1. Verify identity, host, and approval.
2. Check processes, cron jobs, services, and files owned by the user.
3. Revoke keys and access from related systems.
4. Determine data retention rules per policy.
5. Only then execute the deletion.

Documentation: [ansible.builtin.user](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/user_module.html).

## 5. Provisioning SSH Public Keys with `ansible.posix.authorized_key`

The authorized key management module belongs to the **`ansible.posix`** collection, not `ansible-core`'s `builtin` namespace. Before using it, install the collection in your managed environment:

```bash
ansible-galaxy collection install ansible.posix
```

Example configuring a key for user `deploy`:

```yaml
- name: Install public key for deploy
  ansible.posix.authorized_key:
    user: deploy
    state: present
    key: "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAA... deploy@laptop"
    path: /home/deploy/.ssh/authorized_keys
    manage_dir: true
```

Parameters:

| Parameter | Meaning | Notes |
| --- | --- | --- |
| `user` | Account owning `authorized_keys` | Account must exist |
| `key` | Public key or key content to manage | Never a private key |
| `state: present` | Ensure the key is present | Idempotent if key already exists |
| `state: absent` | Revoke the matching key | Must supply the exact key to remove |
| `path` | Path to the `authorized_keys` file | Defaults to the user's home if omitted |
| `manage_dir` | Allow module to manage `.ssh` directory | Defaults to true; check permissions and ownership |
| `key_options` | Restriction options prepended to the public key | Used to restrict source/command/forwarding |
| `exclusive` | Keep only the keys specified in this task | Replaces the list rather than appending |
| `validate_certs` | Validate TLS when fetching keys via URL in supported scenarios | Do not disable certificate validation arbitrarily |

The example public key above is a truncated placeholder, not a usable login key. When deploying, replace it with a **valid, verified public key**.

### 5.1. Reading Public Keys from Files on the Control Node

A clean way to manage public keys is storing files in the project:

```text
files/
└── ssh/
    └── deploy_ed25519.pub
```

In the playbook, use `lookup` to read the public key:

```yaml
- name: Install public key from repository
  ansible.posix.authorized_key:
    user: deploy
    state: present
    key: "{{ lookup('ansible.builtin.file', 'files/ssh/deploy_ed25519.pub') }}"
    manage_dir: true
```

`.pub` files contain public keys; never place private keys in this directory. To help reviewers verify keys, manage public files alongside owner/team/comment metadata and revocation procedures.

### 5.2. Restricting Public Key Capabilities with `key_options`

Options can be prepended to the key—for example, restricting source IPs or disabling forwarding where appropriate:

```yaml
- name: Install key restricted to office network
  ansible.posix.authorized_key:
    user: deploy
    state: present
    key: "{{ lookup('ansible.builtin.file', 'files/ssh/deploy_ed25519.pub') }}"
    key_options: 'from="192.0.2.0/24",no-agent-forwarding,no-port-forwarding'
    manage_dir: true
```

The IP range in the example is for syntax illustration only. The `from` option is enforced by the SSH server and must match the source address the server actually sees. Options like `no-agent-forwarding` and `no-port-forwarding` can break workflows that depend on forwarding; enable only after confirming requirements.

Another restriction policy uses `command="..."` to force a specific command, though forced commands must be safely designed, check environment variables, and avoid offering an escape hatch to an arbitrary shell.

### 5.3. Revoking Keys

Use the same public key with `state: absent`:

```yaml
- name: Revoke old public key
  ansible.posix.authorized_key:
    user: deploy
    state: absent
    key: "{{ lookup('ansible.builtin.file', 'files/ssh/old_deploy_ed25519.pub') }}"
```

The module matches the key in `authorized_keys` to remove the corresponding entry. Ensure the file contains the exact public key previously provisioned; do not use a similar-looking key or a file whose content has been altered.

Documentation: [ansible.posix.authorized_key](https://docs.ansible.com/projects/ansible/latest/collections/ansible/posix/authorized_key_module.html).

## 6. `exclusive`: Managing One vs. Multiple Authorized Keys

This is the option most likely to cause accidental loss of access.

By default, the module adds keys without deleting others. However, if you set:

```yaml
- name: Keep only the declared key
  ansible.posix.authorized_key:
    user: deploy
    state: present
    key: "{{ lookup('ansible.builtin.file', 'files/ssh/deploy_ed25519.pub') }}"
    exclusive: true
```

the module may remove other keys from the file and retain only the key passed in that task. That can wipe out break-glass keys or another team's keys, locking users out.

**Important: `exclusive: true` does not accumulate across loop items.** Each loop iteration can replace the file with only that iteration's key. To manage multiple keys as a set, pass all key contents in a single multiline `key` parameter rather than looping per key with `exclusive: true`.

Example:

```yaml
- name: Manage approved key set
  ansible.posix.authorized_key:
    user: deploy
    state: present
    key: "{{ lookup('ansible.builtin.file', 'files/ssh/deploy_authorized_keys') }}"
    exclusive: true
    manage_dir: true
```

The `deploy_authorized_keys` file contains organization-approved public keys, one per line. The task above intentionally declares that **the list in the file is the complete allowed set** for the account. Only use this when you own the entire key inventory and have fallback access; never use it on the sole administrative account before confirming an alternate access path.

If you only want to add a new key while preserving others, leave the default `exclusive: false`.

## 7. `.ssh` Directory and `authorized_keys` Permissions

SSH typically refuses to honor `authorized_keys` if permissions or ownership violate the SSH daemon's `StrictModes` policy.

Example standardizing permissions for `deploy`'s home:

```yaml
- name: Create .ssh directory
  ansible.builtin.file:
    path: /home/deploy/.ssh
    state: directory
    owner: deploy
    group: deploy
    mode: "0700"

- name: Ensure authorized_keys permissions
  ansible.builtin.file:
    path: /home/deploy/.ssh/authorized_keys
    state: touch
    owner: deploy
    group: deploy
    mode: "0600"
```

However, the second `file` task using `state: touch` can create an empty file if one does not exist; when managing authorized keys, `ansible.posix.authorized_key` can usually create and manage the required file itself. You are not required to pre-create an empty file with the task above. If you use a `file` task to enforce permissions, make sure it does not accidentally wipe content or run out of order.

A combined playbook:

```yaml
- name: Manage SSH key for deploy
  hosts: linux
  become: true
  gather_facts: false

  tasks:
    - name: Ensure home and .ssh have correct permissions
      ansible.builtin.file:
        path: /home/deploy/.ssh
        state: directory
        owner: deploy
        group: deploy
        mode: "0700"

    - name: Install public key
      ansible.posix.authorized_key:
        user: deploy
        key: "{{ lookup('ansible.builtin.file', 'files/ssh/deploy_ed25519.pub') }}"
        state: present
        manage_dir: true
```

After installing the key, verify ownership/mode and test SSH from the corresponding client machine. Do not conclude the public key works merely because the module reported `ok`: the SSH daemon may use a different `AuthorizedKeysFile`, the user shell may be locked, the account may be expired, or PAM/`AllowUsers`/`AllowGroups` policies may block login.

## 8. Combined Playbook Example: Group, User, and Authorized Key

Suppose lab policy requires:

- Group `appteam` exists.
- Service account `appsvc`, primary group `appteam`, no interactive shell.
- Operator account `deploy`, primary group `deploy` and supplementary group `appteam`, keeping existing supplementary groups.
- Install a public key from the repository into `deploy`'s account.

Example playbook:

```yaml
---
- name: Create accounts and keys for lab system
  hosts: linux
  become: true
  gather_facts: false

  tasks:
    - name: Create primary group
      ansible.builtin.group:
        name: deploy
        state: present

    - name: Create application group
      ansible.builtin.group:
        name: appteam
        state: present

    - name: Create application account
      ansible.builtin.user:
        name: appsvc
        comment: "Orders application service"
        group: appteam
        home: /var/lib/appsvc
        create_home: true
        shell: /usr/sbin/nologin
        system: true
        state: present

    - name: Create operator account
      ansible.builtin.user:
        name: deploy
        comment: "Automation operator"
        group: deploy
        groups:
          - appteam
        append: true
        home: /home/deploy
        create_home: true
        shell: /bin/bash
        state: present

    - name: Set SSH directory permissions
      ansible.builtin.file:
        path: /home/deploy/.ssh
        state: directory
        owner: deploy
        group: deploy
        mode: "0700"

    - name: Install authorized public key
      ansible.posix.authorized_key:
        user: deploy
        state: present
        key: "{{ lookup('ansible.builtin.file', 'files/ssh/deploy_ed25519.pub') }}"
        manage_dir: true
```

Run syntax check and preview hosts first:

```bash
ansible-playbook -i inventory.ini accounts.yml --syntax-check
ansible-playbook -i inventory.ini accounts.yml --list-hosts
ansible-playbook -i inventory.ini accounts.yml --limit app01 --check --diff
```

This playbook **modifies system state** when run for real. `--check` has limitations: some modules cannot simulate every effect or lack information about accounts/groups that would be created earlier in the same run. Test on a lab host and keep a backup SSH session open when modifying administrative accounts.

## 9. Verifying Accounts, Groups, and Authorized Keys After Execution

You can use read-only commands on the managed node to inspect the results:

```bash
id deploy
id appsvc
getent passwd deploy
getent passwd appsvc
getent group deploy
getent group appteam
stat -c '%U %G %a %n' /home/deploy/.ssh
stat -c '%U %G %a %n' /home/deploy/.ssh/authorized_keys
```

The `stat -c` commands are GNU/Linux examples; on BSD/macOS syntax may differ. You can replace them with `ansible.builtin.stat` to collect metadata in a shell-independent way.

Verify authorized keys by checking metadata or comparing specific public keys. Avoid printing the entire `authorized_keys` file to logs if the file contains comments, content, or options your organization considers sensitive.

Ansible facts can record some current account info, though system facts do not necessarily provide a complete list of authorized keys. For key auditing, use modules and key management data in a controlled manner.

### 9.1. Verifying with the `stat` Module

```yaml
- name: Check authorized_keys metadata
  ansible.builtin.stat:
    path: /home/deploy/.ssh/authorized_keys
  register: authorized_keys_info

- name: Confirm file exists with proper permissions
  ansible.builtin.assert:
    that:
      - authorized_keys_info.stat.exists
      - authorized_keys_info.stat.isreg
      - authorized_keys_info.stat.mode == '0600'
    fail_msg: "authorized_keys is missing or has incorrect mode."
```

This example assumes a fixed home path `/home/deploy` and a policy requiring mode `0600`. If home paths vary by host or OS, derive the path from managed variables instead of hardcoding.

### 9.2. Verifying Idempotence

Run the same playbook a second time:

- Groups/users/keys that already match should report `ok`.
- If Ansible continually reports `changed`, check whether inputs are stable, `append`/groups conflict, key content has differing newlines/formatting, or another process is modifying file permissions.
- Never use `changed_when: false` to mask changes on user/group/key modules. State modules know how to report changes; investigate the cause rather than suppressing the output.

Idempotence checks are vital across multiple hosts: the same policy must produce the same result without generating spurious changes on every run.

## 10. Operating System Differences and Compatibility

Built-in modules aim to standardize the interface, but specific behavior depends on the operating system and system utilities.

| Operating system | Points to note |
| --- | --- |
| Debian/Ubuntu | Users/groups are typically managed via system databases; shell, home, and groups must exist properly |
| RHEL/Rocky/AlmaLinux | Uses `useradd`/`usermod`/`groupadd` utilities; UID/GID policies and additional SELinux considerations apply |
| SUSE | Some account utility behaviors and default groups differ from other distributions |
| Alpine Linux | BusyBox and account configuration may differ; verify shell, home, and related packages |
| FreeBSD | User/group layout and home paths may differ; modules support several platforms, but check specific parameters |
| Windows | Do not use `ansible.builtin.user`/POSIX `authorized_key` as on Linux; use Windows account modules and appropriate OpenSSH/Windows mechanisms |

For SSH, never assume every system stores keys at `~/.ssh/authorized_keys`. OpenSSH server has `AuthorizedKeysFile`, account home, directory permissions, and separate policy settings. Check daemon configuration and OS standards before deploying.

For service accounts, system UIDs can be chosen per organizational planning. Do not hardcode shared UIDs/GIDs across hosts with differing user layouts without checking for collisions.

## 11. Managing the SSH Key and Access Lifecycle

A public key is typically tied to an individual, CI runner, or service principal. An operational workflow should track:

| Information | Example | Purpose |
| --- | --- | --- |
| Owner / key owner | Platform team or CI account | Know who is responsible |
| Fingerprint | SHA256 fingerprint of the public key | Cross-check keys without exposing private keys |
| Public key comment | `deploy@runner` | Hint at origin, not proof of identity |
| Host/user scope | `deploy@app01,app02` | Limit where the key is installed |
| Validity / revocation dates | Per internal policy | Planned key rotation |
| Revocation | `authorized_key` task with `state: absent` | Remove key from target accounts |

Key rotation can follow these steps:

1. Generate a new key pair on the client or key management system; the private key never leaves authorized storage.
2. Verify the fingerprint and owner of the new public key.
3. Install the new key on target hosts, keeping the old key during a time-bounded transition window.
4. Test login with the new key from the proper client and authorized scope.
5. Revoke the old key with `state: absent`; if managing the entire key set, use `exclusive` after agreeing on the complete list.
6. Record the result and retire old secret copies in the secret manager per policy.

Do not remove the old key before verifying the new key and keeping backup administrative access. When revoking a user's access, check keys, groups, sudoers, tokens, external identity system accounts, and active SSH sessions. Removing a line from `authorized_keys` does not automatically terminate already logged-in sessions.

## 12. Common Errors and Troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `Group ... does not exist` | Creating user before primary group | Create group first or order tasks appropriately |
| User loses directory access after playbook runs | `groups` replaced old supplementary groups due to `append: false` | Check group list, add `append: true` when goal is appending |
| SSH reports permission denied even though key was added | Home, `.ssh`, or `authorized_keys` has wrong owner/mode; `sshd` policy blocks | Check `StrictModes`, `AuthorizedKeysFile`, permissions, and `sshd` logs |
| Key is right yet user cannot log in | `nologin` shell, locked/expired account, `AllowUsers`/`AllowGroups`, PAM | Check account status and global SSH policy |
| Account still logs in with key after password lock | `password_lock` does not necessarily disable public keys | Revoke authorized key and check `sshd` policy if needed |
| Running `authorized_key` in a loop deletes previous keys | `exclusive: true` applied per loop item | Pass all keys in one call or keep `exclusive: false` |
| `authorized_key` reports collection/module not found | `ansible.posix` collection not installed or wrong environment path | Install collection into the active execution environment |
| Key added twice or task always `changed` | Key content/comment/format unstable or file modified by another agent | Check exact public key and file state |
| User deleted but data remains | `remove: false` or data located outside home | Check data policy; backup/migrate before deletion |
| UID/GID conflict | ID already assigned to another account/group | Check `getent passwd`, `getent group`, and ID allocation plan |
| SSH ignores key at default path | `sshd` configures a different `AuthorizedKeysFile` or different home | Read `sshd` config and set `path` accurately on `authorized_key` |
| Running with `become` fails | SSH user lacks sudo permission, needs password, or restricted sudoers | Check sudo policy and use protected become credentials |

A concise diagnostic sequence:

1. Verify inventory and target hosts with `--list-hosts`.
2. Verify user/group via `getent` or an equivalent check task.
3. Verify home, `.ssh`, and `authorized_keys` exist with exact owner/mode.
4. Compare the provisioned public key/fingerprint against the managed key.
5. Check SSH daemon logs, account shell, expiry, PAM, and `AllowUsers`/`AllowGroups` policies.
6. Test real SSH login from the client instead of inferring only from Ansible task results.

## 13. Capstone Lab Exercise

**Scenario:** You need to standardize two Linux lab machines for an internal application. Requirements:

- Group `appteam` exists.
- Account `appsvc` is a system account, primary group `appteam`, no interactive shell.
- Account `deploy` exists with home `/home/deploy`, shell `/bin/bash`, primary group `deploy`.
- Account `deploy` is added to group `appteam` while preserving existing supplementary groups.
- An organization-approved public key is installed into `authorized_keys`.
- Subsequent runs produce no changes if the system already matches the target state.

Steps:

1. Check host list and sudo permissions.
2. Create required groups before creating users.
3. Create both accounts with appropriate primary group, home, shell, and system flags.
4. Use `append: true` when adding a group without removing existing ones.
5. Install the public key from a `.pub` file in the repository using the `file` lookup.
6. Standardize `.ssh` permissions and inspect `authorized_keys`.
7. Re-run the playbook and record which tasks report `ok` vs. `changed`.
8. On a separate lab host, revoke an old key using `state: absent`; do not test revocation on the sole administrative account.
9. Test logging in with the new key from the right client.

Verification checklist to record:

| Check | Expected value |
| --- | --- |
| `getent group appteam` | Group exists |
| `id appsvc` | Primary group is `appteam`; shell is `nologin` per OS |
| `id deploy` | Primary group `deploy`; supplementary groups include `appteam` |
| `deploy` home | `/home/deploy`, owner `deploy` |
| `.ssh` | Owner `deploy`, mode `0700` |
| `authorized_keys` | Owner `deploy`, mode per policy (e.g., `0600`) |
| SSH test | Public-key login succeeds with corresponding key |
| Second run | No unexpected changes reported |

### Self-Check Questions

1. How does a primary group differ from supplementary groups?
2. If you set `groups: [ops]` without `append: true`, what can happen to existing groups?
3. What does `system: true` indicate? Why should you not assume system UIDs are identical across distributions?
4. Does `password_lock: true` guarantee blocking SSH public keys?
5. Which collection contains `authorized_key`?
6. Is `remote_src` relevant to the `authorized_key` module? Where is the key source usually read from when using the `file` lookup?
7. Why is `exclusive: true` dangerous inside a loop?
8. When revoking a public key, what value must you provide and which `state` do you use?
9. Why must you check owner/mode on home, `.ssh`, and `authorized_keys`?
10. After removing a key from `authorized_keys`, are open SSH sessions automatically terminated?
11. Before deleting an account, what data, services, and permissions should be reviewed?
12. Why must you test SSH from a real client after Ansible reports the `authorized_key` task succeeded?

**Completion criteria:** You can write a playbook creating groups, users, and authorized keys with least privilege; explain the impact of `append` and `exclusive`; verify results on lab machines; and design key provisioning/revocation workflows without inadvertently losing administrative access.

## References

- [Ansible — ansible.builtin.user](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/user_module.html)
- [Ansible — ansible.builtin.group](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/group_module.html)
- [Ansible — ansible.posix.authorized_key](https://docs.ansible.com/projects/ansible/latest/collections/ansible/posix/authorized_key_module.html)
- [Ansible — Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [OpenSSH — sshd authorized_keys file format](https://man.openbsd.org/sshd)
