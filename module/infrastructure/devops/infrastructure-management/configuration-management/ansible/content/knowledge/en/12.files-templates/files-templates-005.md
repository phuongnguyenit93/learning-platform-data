# Setting Owner, Group, Mode, and Explicit File Permissions in Ansible

## Learning Objectives

After this lesson, you will be able to:

- Explain **owner**, **group**, and **mode** in the UNIX/Linux permission model, including differences between permissions on files and directories.
- Read, convert, and choose common permission values such as `0644`, `0640`, `0600`, `0755`, and `0750`.
- Declare `owner`, `group`, and `mode` properly in `ansible.builtin.file`, `ansible.builtin.copy`, and `ansible.builtin.template`, avoiding YAML octal parsing pitfalls.
- Understand the impact of privilege escalation (`become`), required user/group existence, `umask`, parent directory permissions, and additional mechanisms such as ACLs/SELinux.
- Build an example role that manages configuration files under least privilege, then use `stat` and `assert` to verify actual state.
- Preview changes before mass execution, limit secret leakage, and avoid out-of-scope recursive permission changes.

## 1. Why Are File Permissions Part of Infrastructure Configuration?

In DevOps, a system does not just need the **right file content**—it also needs the **right owner and access permissions**. The exact same configuration file can work on a test machine yet fail in production if the service account cannot read it; conversely, a credential file given overly broad permissions can expose secrets to other accounts.

Examples:

- `/etc/myapp/config.json` must allow the application process to read configuration without allowing the application account to modify the file arbitrarily.
- `/etc/myapp/private.env` holds a token; if only the owner needs read access, `0600` may apply. If a process running under a dedicated service group needs to read a `root`-owned file, design the group and access permissions appropriately instead of picking `0600` by habit.
- `/var/lib/myapp` is a data directory: the process needs access and, where permitted to write, permission to create files inside.
- `/usr/local/bin/my-tool` is an executable program: its mode needs the `x` bit for authorized subjects, unlike ordinary JSON or YAML files.

Ansible lets you express these goals using desired-state modules instead of running `chown`/`chmod` manually on each host. When configuration drift occurs, a playbook can restore owner/group/mode to approved conventions even when file content has not changed.

The key question is not merely "does the file exist?" but:

> **Who owns it, who can read it, who can modify it, and which processes must traverse its parent directories to use it?**

## 2. The Owner, Group, Others Model and `rwx` Bits

On Linux/Unix with traditional POSIX permissions, a filesystem object has:

- **Owner (user):** the account owning the file/directory, represented internally by a UID.
- **Group:** the owning group, represented internally by a GID.
- **Mode:** permission bits for the **owning user**, **owning group**, and **others**, plus special bits in certain situations.

Example output from `ls -l`:

```text
-rw-r----- 1 root appsvc 1780 Nov 20 10:00 config.json
```

This is illustrative output. We can read:

| Part | Value | Meaning |
| --- | --- | --- |
| First character | `-` | Regular file; `d` indicates a directory |
| Three owner bits | `rw-` | `root` can read and modify |
| Three group bits | `r--` | Members of `appsvc` can read |
| Three others bits | `---` | All other accounts have no access under the three basic bits |
| Owner | `root` | Owning account |
| Group | `appsvc` | Owning group |

In octal mode, this example corresponds to `0640`.

### 2.1. Meaning of `r`, `w`, and `x` on Files

| Bit | On a **Regular File** |
| --- | --- |
| `r` (read) | Permits reading file content under file permission rules |
| `w` (write) | Permits modifying file content when reachable and allowed by other controls |
| `x` (execute) | Permits executing the file if format and environment support it |

A JSON configuration file generally **needs no execute permission**, so modes like `0644`, `0640`, or `0600` fit better than `0755`. Setting `0755` on every file just to "avoid permission errors" violates least privilege.

### 2.2. Meaning of `r`, `w`, and `x` on Directories

| Bit | On a **Directory** |
| --- | --- |
| `r` | Permits reading/listing entry names in the directory, subject to other permissions and controls |
| `w` | Permits modifying directory entries—creating, deleting, or renaming—when combined with required permissions |
| `x` | Permits **traversing/searching** paths through the directory |

A common misconception: **being able to read a file does not depend solely on the file's own mode**. A process needs `x` permission on **every parent directory** along the path. For example, if `/etc/myapp/config.json` has mode `0640` and group `appsvc`, yet `/etc/myapp` is `0700` owned by `root`, user `appsvc` generally cannot open the file via that path because it cannot traverse the directory.

Conversely, `r` on a directory is insufficient to access files inside if `x` is missing. Deleting or renaming a file also depends on permissions of the **containing directory**, not merely the `w` bit on the file itself; mechanisms such as the sticky bit can impose further limits.

## 3. Reading and Converting Octal Modes

Each `rwx` triad has three bits:

| Bit | Value |
| --- | --- |
| `r` | 4 |
| `w` | 2 |
| `x` | 1 |
| No permission | 0 |

Sum the values per triad, for example:

- `rw-` = 4 + 2 = **6**.
- `r--` = **4**.
- `r-x` = 4 + 1 = **5**.
- `---` = **0**.

Thus `rw-r-----` → owner `6`, group `4`, others `0` → `0640`. The leading `0` represents unset special bits in standard four-digit notation.

| Mode | Symbolic Notation | Common Usage |
| --- | --- | --- |
| `0644` | `rw-r--r--` | **Non-sensitive** config file; owner modifies, group/others read |
| `0640` | `rw-r-----` | Root-managed file; service group reads, others have no access |
| `0600` | `rw-------` | Owner-only read/write, often used for secrets needed only by owner |
| `0755` | `rwxr-xr-x` | Directory or program needing group/others traverse/execute access |
| `0750` | `rwxr-x---` | Directory traversable only by owner and group; others denied |
| `0700` | `rwx------` | Owner-only accessible directory |
| `0444` | `r--r--r--` | File without write bits for ordinary subjects; **does not protect against root** |

No single mode is "safest" for every object. `0600` protects a secret file yet prevents processes running as another user from reading it. `0755` fits public directories yet may expose filenames to more accounts than needed.

### 3.1. Why Write All Four Digits?

In Ansible, write:

```yaml
mode: "0640"
```

or:

```yaml
mode: '0750'
```

Using a **quoted string** explicitly marks an octal mode, avoiding dependence on how YAML, parsers, or input data interpret numeric values.

Avoid ambiguous examples:

```yaml
# Avoid: unquoted numbers easily cause type confusion
mode: 644

# Avoid relying on environment parsers to interpret leading-zero numbers correctly
mode: 0644

# Recommended for regular files
mode: "0644"

# Recommended for restricted service directories
mode: "0750"
```

If `644` is parsed as **decimal**, it does not match octal permission `0644`, resulting in unintended actual permissions. This discrepancy is especially treacherous when modes are computed in loops or passed via variables. Therefore, **quote modes consistently** in YAML, including in `group_vars` and `defaults`.

### 3.2. Symbolic Modes

Ansible also supports `chmod`-style symbolic notation:

```yaml
- name: Set config file permissions symbolically
  ansible.builtin.file:
    path: /etc/myapp/config.json
    owner: root
    group: appsvc
    mode: "u=rw,g=r,o="
```

Where:

- `u` is owner/user;
- `g` is group;
- `o` is others;
- `=` assigns the exact permission set for that class; `+` and `-` add/remove permissions respectively.

`u=rw,g=r,o=` is equivalent to `0640` for the three traditional bit classes. To achieve a **fixed, easily comparable state across hosts**, full declarations with `=` or octal strings are clearer than relative adjustments like `u+rw`, since `+` results depend on prior permissions.

## 4. Owner and Group: Account Names Matter More Than Arbitrary Numbers

In Ansible, file-management modules typically accept:

```yaml
owner: root
group: appsvc
mode: "0640"
```

Ansible requires the corresponding account/group to exist and be recognized by the target system when applying changes. If the `appsvc` group does not exist on the host, the task setting `group` can fail.

### 4.1. Declaring Users/Groups in Order

On a test Ubuntu/Debian host, you can prepare a dedicated service account:

```yaml
- name: Ensure appsvc system group exists
  ansible.builtin.group:
    name: appsvc
    system: true
    state: present

- name: Ensure appsvc service account exists
  ansible.builtin.user:
    name: appsvc
    group: appsvc
    system: true
    create_home: false
    shell: /usr/sbin/nologin
    state: present
```

`/usr/sbin/nologin` is an example for compatible Linux systems; confirm the path on your specific image. User/group creation tasks typically need `become: true`. Creating a user does not automatically create or re-own all application files; ownership must be declared on each managed file/directory.

If a service runs as user `appsvc`, it can access files owned by group `appsvc` via group permissions, **provided** the account actually holds that group, parent directories allow traversal, and no additional policy blocks access.

### 4.2. Use Names Instead of Numbers Whenever Possible

Owner/group can be written as UID/GID, yet numeric IDs are hard to govern when the same number maps to different accounts on two machines. Names like `root` and `appsvc` express **administrative intent** better, provided images standardize name-to-ID mapping.

Furthermore, when an **owner name string consists solely of digits**, some modules may interpret it as a UID rather than a username. Avoid account names that look like numbers or inconsistent UID assignments across environments.

### 4.3. Privilege Escalation with `become`

Tasks modifying system files may require elevated privileges:

```yaml
- name: Create configuration directory under /etc
  ansible.builtin.file:
    path: /etc/ansible-files-demo
    state: directory
    owner: root
    group: appsvc
    mode: "0750"
  become: true
```

`become: true` simply tells Ansible to use the configured escalation method; it **does not grant root by itself**. The connection user must have valid `sudo`/become authorization. In playbooks dedicated to system files, `become: true` can be set at the play level to avoid repetition while still controlling credentials and privilege scope.

**Never equate the user running Ansible with the destination file's owner.** The SSH user might be `deploy`, while the escalated task creates files owned by `root:appsvc`. Owner/group describe the resulting state on the managed node, not the account on the control node.

## 5. Three Core Modules and Their Responsibilities

| Module | Primary Purpose | Supports owner/group/mode? | Notes |
| --- | --- | --- | --- |
| `ansible.builtin.file` | Manage paths, object types, owner, group, mode, symlinks | Yes | Not for writing regular file contents |
| `ansible.builtin.copy` | Transfer content from control node (default) or host copy with `remote_src: true` | Yes | Specify mode explicitly, especially for sensitive configs |
| `ansible.builtin.template` | Render Jinja2 from source file and deliver content to host | Yes | Requires managing variables, templates, and safe content updates |
| `ansible.builtin.stat` | Read metadata of existing files/directories | Read-only | Used to verify actual owner/group/mode |
| `ansible.builtin.lineinfile` | Ensure a single line in a file | Yes in supported cases | Manage content/regexp and metadata intentionally |

### 5.1. `file`: Focused on Path State

Example for a directory:

```yaml
- name: Create directory for service configuration
  ansible.builtin.file:
    path: /etc/ansible-files-demo
    state: directory
    owner: root
    group: appsvc
    mode: "0750"
```

`state: directory` ensures the directory exists, and the module can create missing parent directories where appropriate. If parent directories require distinct permissions, manage them explicitly instead of assuming they inherit the same owner/group/mode.

For an **existing file**, `file` can enforce attributes:

```yaml
- name: Standardize permissions on existing config file
  ansible.builtin.file:
    path: /etc/ansible-files-demo/config.json
    state: file
    owner: root
    group: appsvc
    mode: "0640"
```

Note: `state: file` **does not create a new file if the path does not exist**. When the goal is creating a file with content, use `copy`/`template`; to intentionally create an empty file, `state: touch` works, though consider its timestamp updates and task idempotency.

### 5.2. `copy`: Static Files and Metadata

From `files/NOTICE.txt` on the control node:

```yaml
- name: Distribute operational notice file
  ansible.builtin.copy:
    src: NOTICE.txt
    dest: /etc/ansible-files-demo/NOTICE.txt
    owner: root
    group: appsvc
    mode: "0640"
    backup: true
```

Inside a role, `src` resolves within the role's `files/` directory; in a standalone playbook, path lookup relates to the playbook's location. `dest` is the path **on the managed node**.

`backup: true` preserves a copy of the destination file when applicable before updating. It is not a full version-control system or application rollback guarantee.

If `mode` is omitted, newly created file permissions can depend on `umask` or creation context; for existing files, Ansible may preserve the prior mode. **Never rely on these defaults** when permissions are a security requirement. Use `mode: "0640"` or `"0600"` matching actual access needs.

### 5.3. `template`: Dynamic Content, Permissions Independent of Data

Example of a Jinja2 file varying per host while enforcing uniform owner/group/mode:

```yaml
- name: Render application configuration
  ansible.builtin.template:
    src: config.json.j2
    dest: /etc/ansible-files-demo/config.json
    owner: root
    group: appsvc
    mode: "0640"
```

Templates draw data from inventory, `group_vars`, `host_vars`, and role defaults. Content is rendered per host, while access permissions are **controlled independently** by `owner`, `group`, and `mode`. Do not randomly vary permissions inside Jinja2 by environment name when access policy should remain uniform.

Both `copy` and `template` generally behave idempotently: if content and attributes already match, subsequent runs need not rewrite the file. A manual mode change can cause the module to report `changed` and restore compliant permissions.

## 6. Hands-On: A Role Managing Config Files with Least Privilege

We will build a project modeling an application running as `appsvc`. Goals:

- Create system group and account `appsvc`.
- Create config directory `/etc/ansible-files-demo` owned by `root:appsvc` with mode `0750`.
- Render `config.json` owned by `root:appsvc`, mode `0640`.
- Copy guide file `NOTICE.txt` with matching owner/group/mode.
- Verify metadata via `stat`/`assert`, rather than trusting `copy` or `template` output alone.
- Apply the same role across multiple hosts via inventory.

**Environment:** test Ubuntu/Debian machines with SSH, compatible Python 3, and configured `sudo`. Examples manage only demo files without launching a real application or storing real secrets.

### 6.1. Directory Structure

```text
ansible-files-demo/
├── ansible.cfg
├── inventories/
│   └── dev/
│       ├── hosts.yml
│       └── group_vars/
│           └── web.yml
├── playbooks/
│   └── site.yml
└── roles/
    └── app_files/
        ├── defaults/
        │   └── main.yml
        ├── tasks/
        │   └── main.yml
        ├── files/
        │   └── NOTICE.txt
        └── templates/
            └── config.json.j2
```

This layout separates inventory, playbooks, roles, static files, and Jinja2 templates. As an organization grows, roles can be packaged in collections without altering the meaning of `owner`, `group`, and `mode` on target hosts.

### 6.2. Inventory and Variables

`inventories/dev/hosts.yml`:

```yaml
---
all:
  children:
    web:
      hosts:
        web-dev-01:
          ansible_host: 192.0.2.71
          ansible_user: deploy
        web-dev-02:
          ansible_host: 192.0.2.72
          ansible_user: deploy
```

Addresses `192.0.2.71`/`192.0.2.72` are illustrative IPs and must be replaced with machines you are authorized to manage.

`inventories/dev/group_vars/web.yml`:

```yaml
---
app_name: example-web
app_port: 8080
```

`roles/app_files/defaults/main.yml`:

```yaml
---
app_config_dir: /etc/ansible-files-demo
app_service_user: appsvc
app_service_group: appsvc
app_config_dir_mode: "0750"
app_config_file_mode: "0640"
```

Keep modes as **quoted strings** even in defaults. Role variable names use the `app_` prefix to reduce collisions with other roles.

### 6.3. Static File and Template

`roles/app_files/files/NOTICE.txt`:

```text
This directory is managed by Ansible.
Do not change files manually; update the project and deploy again.
```

`roles/app_files/templates/config.json.j2`:

```jinja2
{
  "application": {{ app_name | to_json }},
  "node": {{ inventory_hostname | to_json }},
  "port": {{ app_port | to_json }},
  "environment": "dev"
}
```

The `to_json` filter keeps strings and numbers in valid JSON format when inputs are properly typed. When expanding the project, parameterize `environment` instead of hardcoding it; this lesson focuses on **permission metadata**, not complex application config design.

### 6.4. Role Tasks

`roles/app_files/tasks/main.yml`:

```yaml
---
- name: Ensure service group exists
  ansible.builtin.group:
    name: "{{ app_service_group }}"
    system: true
    state: present

- name: Ensure service account exists
  ansible.builtin.user:
    name: "{{ app_service_user }}"
    group: "{{ app_service_group }}"
    system: true
    create_home: false
    shell: /usr/sbin/nologin
    state: present

- name: Create configuration directory with restricted permissions
  ansible.builtin.file:
    path: "{{ app_config_dir }}"
    state: directory
    owner: root
    group: "{{ app_service_group }}"
    mode: "{{ app_config_dir_mode }}"

- name: Render JSON readable by service group
  ansible.builtin.template:
    src: config.json.j2
    dest: "{{ app_config_dir }}/config.json"
    owner: root
    group: "{{ app_service_group }}"
    mode: "{{ app_config_file_mode }}"
    validate: "/usr/bin/python3 -m json.tool %s"

- name: Copy notice file with matching permissions
  ansible.builtin.copy:
    src: NOTICE.txt
    dest: "{{ app_config_dir }}/NOTICE.txt"
    owner: root
    group: "{{ app_service_group }}"
    mode: "{{ app_config_file_mode }}"

- name: Read directory metadata
  ansible.builtin.stat:
    path: "{{ app_config_dir }}"
  register: app_dir_stat

- name: Read JSON file metadata
  ansible.builtin.stat:
    path: "{{ app_config_dir }}/config.json"
  register: app_file_stat

- name: Verify actual owner, group, and mode
  ansible.builtin.assert:
    that:
      - app_dir_stat.stat.exists
      - app_dir_stat.stat.isdir
      - app_dir_stat.stat.pw_name == 'root'
      - app_dir_stat.stat.gr_name == app_service_group
      - app_dir_stat.stat.mode == app_config_dir_mode
      - app_file_stat.stat.exists
      - app_file_stat.stat.isreg
      - app_file_stat.stat.pw_name == 'root'
      - app_file_stat.stat.gr_name == app_service_group
      - app_file_stat.stat.mode == app_config_file_mode
    fail_msg: "Owner/group/mode permissions do not match defined policy"
```

`validate` runs on the **managed node**, invoking Python 3 at `/usr/bin/python3` to parse the temporary JSON before promoting it to the destination. It confirms only valid JSON, not real application schema. On images where Python resides elsewhere, update the command to the available runtime; this example assumes Python is at that path.

`stat` tasks inspect metadata per host, verifying not just file creation but actual owner/group/mode. Attributes `pw_name` and `gr_name` reflect account/group names resolvable on the target host; in specialized identity environments, verify whether these fields resolve as expected.

### 6.5. Playbook and Role Lookup Configuration

`playbooks/site.yml`:

```yaml
---
- name: Deploy demo files with intentional permissions
  hosts: web
  gather_facts: false
  become: true
  roles:
    - app_files
```

`ansible.cfg` in the project root:

```ini
[defaults]
roles_path = ./roles
```

Run from the `ansible-files-demo` root directory so Ansible locates configuration and roles properly. Environment variables and Ansible config precedence can cause a different `ansible.cfg` to be loaded; CI runners should pin the working directory and inspect active configuration if behavior differs from expectations.

### 6.6. Expected State

After a successful run, expected metadata:

```text
drwxr-x--- root appsvc /etc/ansible-files-demo
-rw-r----- root appsvc /etc/ansible-files-demo/config.json
-rw-r----- root appsvc /etc/ansible-files-demo/NOTICE.txt
```

These lines are **abbreviated illustrative output**, not raw output captured from a live host.

- User `root` controls modification rights for the config files.
- Account `appsvc` is a member of group `appsvc`, able to read the files and traverse the directory.
- Accounts in `others` receive no directory access via the three basic POSIX bits.
- JSON and NOTICE files lack execute bits because they are data, not programs.

Permissions on **parent** directories (such as `/etc`) and other controls must still permit valid access. Modes do not replace SELinux policies, ACLs, or container privilege boundaries.

## 7. Checking Syntax, Target Hosts, and Permissions Before Real Runs

From the project root directory:

```bash
# 1. Inspect web group, host count, and names.
ansible-inventory -i inventories/dev/hosts.yml --graph

# 2. Check playbook syntax and related static content.
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/site.yml --syntax-check

# 3. Confirm hosts and tasks resolved before execution.
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/site.yml --list-hosts

ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/site.yml --list-tasks

# 4. Simulate changes on a test host.
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/site.yml --limit web-dev-01 --check --diff

# 5. After review, execute for real on one test host.
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/site.yml --limit web-dev-01

# 6. Once verified, apply to the web group.
ansible-playbook -i inventories/dev/hosts.yml \
  playbooks/site.yml
```

**Check mode limitation:** on a fresh machine, `group`/`user`/`file` may predict creating accounts, groups, or directories without actually creating them. Subsequent `template` tasks may fail because the target directory or group still does not exist. In such cases, check mode **cannot simulate the full dependency chain** and does not prove a real run would fail. Test on a representative, recoverable host or an environment with prerequisites prepared.

After a real run, verify `stat` and `assert` pass. You can also run `ls -ld` or OS `stat` independently if authorized, while avoiding confusing local checks on the control node with file state on the managed node.

### 7.1. When Permission Change Is the Only Change

Suppose `config.json` content stays identical, yet someone runs `chmod 666 /etc/ansible-files-demo/config.json` on the test machine. The next Ansible run restores the mode to `0640` if account/privileges permit and the task succeeds. The module reports `changed` because **metadata changed** even though JSON content remained unchanged.

This shows idempotence does not mean "always `ok`": tasks report `changed` when fixing configuration drift, then `ok` once state is compliant. If a task repeatedly reports `changed` across runs without reason, investigate competing tools modifying the file, unstable template output, or conflicting owner/mode assignments across roles.

## 8. Common Pitfalls When Managing owner/group/mode

### 8.1. Omitting `mode` and Relying on `umask`

Process `umask` and system defaults affect permissions assigned to newly created files/directories when no explicit `mode` is specified. For existing files, omitting `mode` can retain old permissions. Consequently, two hosts receiving identical content can end up with different modes if initial state or creation paths differed.

**Rule:** critical config files and directories should declare `mode` explicitly. Never assume the `deploy` user's `umask` matches between test hosts and production.

### 8.2. File `0640` Inside a `0700` Parent Directory

If `config.json` belongs to `root:appsvc` with mode `0640`, yet `/etc/ansible-files-demo` belongs to `root:root` with mode `0700`, user `appsvc` still cannot read the file through normal paths. Inspect the entire path and grant traverse permission to the right subject—for example, setting the directory to `root:appsvc` mode `0750`.

The fix is never blindly switching the directory to `0777`. Identify the exact group and permissions required.

### 8.3. Setting `0644` on Secrets

`0644` allows `others` to read under basic POSIX permissions. For files containing tokens or private keys, this is usually far too broad. Base policies on the **actual identity of the process needing read access**: `0600` for owner-only, `0640` if a dedicated service group needs read access, paired with restricted directory traversal and additional controls.

Ansible Vault protects files/variables **only while stored encrypted**. Once decrypted and rendered onto a host, file permissions, group memberships, logs, backups, and secret lifecycles must still be engineered properly.

### 8.4. Uncontrolled `recurse: true`

`ansible.builtin.file` allows managing owner/group/mode recursively on a directory with `recurse: true` where appropriate. The following example carries **high risk** and is shown only for awareness:

```yaml
# Do not apply blindly to a tree containing both scripts and data.
- name: Example requiring very careful evaluation
  ansible.builtin.file:
    path: /srv/application
    state: directory
    owner: root
    group: appsvc
    mode: "0640"
    recurse: true
```

Problem: `0640` lacks the `x` bit, so applying the same mode to **subdirectories** can lock everyone out of traversing them under ordinary permissions. If the tree contains executables, files with distinct permission requirements, or data with varied owners, recursion can cause severe outages.

Better approach: classify directories, config files, scripts, logs, and data, then manage **each path group with its own mode**. For complex layouts, splitting tasks cleanly in a role is far easier to review than recursively changing permissions across an entire tree.

### 8.5. Confusing File Permissions with Containing Directory Permissions

Write permission on a file permits modifying its content; write and traverse permissions on the containing directory can permit altering directory entries, including deleting or replacing the file under certain conditions. Sticky bits (commonly seen on `/tmp`) and special policies can restrict this behavior.

Thus, `0640` on a file alone does not prove "user appsvc cannot replace the file". Check owner/group/mode of the **containing directory** as well. In our example, the directory is owned by root and group `appsvc` has only `r-x`, limiting entry modifications by that group under the three basic POSIX bits.

### 8.6. Nonexistent Accounts or Groups

`owner: appsvc` or `group: appsvc` will fail if the user/group has not been created yet, is named differently across distributions, or has not synced from an identity service. In a role, create users/groups or verify them before setting metadata, and never assume UID/GID numbers match across hosts just because the same numeric value is specified.

### 8.7. Symlinks and Target Access Permissions

For symlinks, permissions and ownership of **the link path itself** differ from those of **the target object it points to**. On Linux, symlink mode bits generally do not carry the same meaning as target file modes. When using `ansible.builtin.file` with `state: link`, examine the `follow` parameter, permissions on the real target path, and how the module applies metadata; never assume setting a mode on a symlink restricts access to the target.

### 8.8. ACLs, SELinux, and Additional Control Layers

Owner/group/mode are only part of access decisions:

- **POSIX ACLs** can grant or restrict finer-grained permissions for specific users/groups; traditional modes do not express the entire policy.
- **SELinux** enforces contexts and policies that can deny operations even when the three mode triads appear permissive. Some Ansible modules accept parameters like `setype`, `seuser`, `serole`, and `selevel` to manage labels properly.
- **Mount options**, filesystem attributes, immutable flags, container isolation, and other system mechanisms can also affect access.

If you hit `Permission denied` despite matching modes, never "fix" it with `chmod 777`. Check actual process identity, group memberships, parent directories, ACLs, and SELinux/audit logs per operational policy.

### 8.9. Logs and Diff Mode Can Expose Content

`--diff` is helpful for comparing rendered files yet can print secret-bearing configuration content. On sensitive tasks, consider `no_log: true`, suppressing diff, enforcing proper permissions, and avoiding debugging entire variables. Using `no_log` does not replace policies protecting data once written on managed nodes.

## 9. Verifying Permissions with Ansible and Validation Conditions

### 9.1. `stat` Is Metadata Evidence, Not Just "changed" Status

Example inspecting an existing file:

```yaml
- name: Check configuration file metadata
  ansible.builtin.stat:
    path: /etc/ansible-files-demo/config.json
  register: config_stat

- name: Verify only root can write and appsvc can read
  ansible.builtin.assert:
    that:
      - config_stat.stat.exists
      - config_stat.stat.isreg
      - config_stat.stat.pw_name == 'root'
      - config_stat.stat.gr_name == 'appsvc'
      - config_stat.stat.mode == '0640'
```

This checks live state on the **managed node** during the run rather than inferring it from YAML. Still, results reflect only observable metadata at read time, without testing every ACL rule, SELinux policy, or running application process behavior.

### 9.2. Checking Permissions Across a List of Files

When managing many files with varying modes, describe them as data instead of duplicating near-identical tasks:

```yaml
vars:
  managed_files:
    - path: /etc/ansible-files-demo/config.json
      expected_mode: "0640"
    - path: /etc/ansible-files-demo/NOTICE.txt
      expected_mode: "0640"

tasks:
  - name: Read metadata of managed files
    ansible.builtin.stat:
      path: "{{ item.path }}"
    loop: "{{ managed_files }}"
    loop_control:
      label: "{{ item.path }}"
    register: file_scan

  - name: Verify mode of each file
    ansible.builtin.assert:
      that:
        - item.stat.exists
        - item.stat.isreg
        - item.stat.mode == item.item.expected_mode
      fail_msg: "Mode mismatch: {{ item.item.path }}"
    loop: "{{ file_scan.results }}"
    loop_control:
      label: "{{ item.item.path }}"
```

This snippet represents `vars`/`tasks` **inside a play**, not a standalone playbook. `register` stores per-item results in `file_scan.results`, while `item.item` in the assertion task points back to each file's source dictionary.

If a file does not exist, reading `item.stat.mode` may have no value; where clear error reporting is required, separate existence checks from metadata checks or use safe accessors. The example above is designed for files previously created by the role.

### 9.3. Testing Actual Readability When Necessary

Having the right mode does not guarantee a specific process can open the file. When access control is critical, add a test running **under the actual service account** in an authorized environment—for instance, reading a non-sensitive test file with `become_user: appsvc`. Never print secret file contents to prove readability; verify against a non-secret test file or run a check designed to return only pass/fail status.

If a service runs inside a container, systemd sandbox, or dedicated SELinux domain, testing via an interactive account shell may not match the service's effective privileges. In those cases, verify both the live process and corresponding policy.

## 10. Deciding Modes by Requirements, Not Habit

Ask these questions for every path:

1. **Is this a file or a directory?** Directories need `x` for traversal; data files usually do not need `x`.
2. **Which process must read the content?** Identify the process's actual user/group.
3. **Who may modify it?** For config files, typically restrict writes to the admin/owner role and avoid letting the service account self-modify unless needed.
4. **Does it hold secrets?** If so, deny others, scrutinize whether group read is truly needed, and protect logs/backups.
5. **Are there extra access controls?** Check all parent directories, ACLs, SELinux, mounts, and related policies.
6. **Can we prove it post-deploy?** Use `stat`, `assert`, and application behavior checks.

Examples:

| Object | Illustrative Owner/Group | Suggested Mode in Stated Context | Reason |
| --- | --- | --- | --- |
| Non-secret JSON file everyone may read | `root:root` | `0644` | Owner modifies, other accounts read |
| Config file needed only by appsvc service | `root:appsvc` | `0640` | Service group reads, others denied |
| Private key needed only by root | `root:root` | `0600` | Denies group and others |
| Public static assets directory | `root:root` | `0755` | Permits traversal and listing as required |
| Config directory needed only by service group | `root:appsvc` | `0750` | Group traverses/reads, others denied |
| App data directory appsvc must write to | `appsvc:appsvc` | `0750` | Owner appsvc gets `rwx`; control inner contents separately |

These are **illustrative policies**, not universal security defaults. If metadata itself must be hidden or the service reads data differently, evaluate further before applying modes.

## 11. Common Errors and Remedies

| Symptom | Possible Cause | Remedy |
| --- | --- | --- |
| Actual mode differs from intent | Unquoted numeric `mode` or wrongly typed variable | Use `"0640"`/`"0750"` and verify with `stat` |
| File exists yet service cannot read it | Wrong group, directory lacks `x`, ACL/SELinux, or process runs as another user | Check account, group membership, parent dirs, and additional policies |
| `chown failed` / `group not found` | User/group missing or mismatched name | Provision user/group before file/template tasks |
| `Permission denied` writing under `/etc` | SSH user lacks rights or `become` invalid | Configure `become` and least-privilege access without granting blanket root |
| File created with overly broad mode | Omitted `mode`, affected by `umask`, or existing destination kept loose mode | Declare owner/group/mode explicitly in module |
| `file state=file` fails to create new file | `state=file` only manages existing files | Use `copy`, `template`, or `state=touch` per intent |
| `--check` fails due to missing group/directory | Prior tasks in check mode did not create real state | Test on bootstrapped host or recoverable environment |
| `copy` cannot find `src` | Source file missing on control node or wrong role/playbook layout | Check file-search rules and directory structure |
| `template` writes file yet JSON is invalid | Broken Jinja2 serialization or missing validation | Use `to_json`/`validate`; verify schema and real app |
| Recursive `mode: 0640` blocks subdirectory access | Mixed file and directory modes with uncontrolled `recurse: true` | Separate tasks by path type; avoid tree-wide chmod |
| Symlink present yet metadata differs from expected | Symlink points elsewhere; `follow` and target differ | Check symlink/target and module settings |
| File keeps reporting `changed` every run | Another role modifies mode, unstable template, or out-of-band edits | Compare metadata/content carefully; trace change source |
| `--diff` exposes private key/password | Sensitive file contents logged | Disable diff for secrets, use `no_log`, and control logs |

## 12. Practice Exercises

**Exercise 1 — Reading modes.** Explain the meanings of `0644`, `0640`, `0600`, `0755`, and `0750`. Among them, which fits a root-managed JSON file that group `appsvc` may read while `others` may not?

**Exercise 2 — Files and directories.** File `/etc/app/config.yml` has `root:appsvc` and `0640`, yet directory `/etc/app` has `root:root` and `0700`. Can user `appsvc` read the file? Outline verification steps and how to redesign path permissions.

**Exercise 3 — YAML and octal.** Why is `mode: 644` not safely equivalent to `mode: "0644"`? Fix three tasks (`file`, `copy`, and `template`) so modes are declared consistently.

**Exercise 4 — Ownership.** A fresh host lacks group `appsvc`, yet a role attempts to create a file with `group: appsvc`. Why might the task fail? Propose an ordering for user/group, directory, and file tasks.

**Exercise 5 — Metadata verification.** Write `ansible.builtin.stat` and `ansible.builtin.assert` tasks to confirm `/etc/app/config.yml` exists, is a regular file, belongs to `root:appsvc`, and has mode `0640`. When might this check pass while the app process still cannot open the file?

**Exercise 6 — Recursion risks.** A colleague proposes running `file` with `path=/srv/app`, `state=directory`, `mode="0640"`, `recurse=true` to "secure the whole app". Name at least three risks and show how to replace it with separate tasks for directories, configs, executables, and data.

**Exercise 7 — Secrets and read permissions.** A token file is set to `root:root` mode `0600`, yet the application process running as `appsvc` needs to read it. Why does this break the app? Suggest better permission designs combined with Vault/secrets manager controls and logging safeguards.

**Exercise 8 — Check mode and drift.** During `--check --diff` on a fresh machine, a template task fails because the destination directory does not exist; on an already-configured host, the only change is the file mode. Explain both behaviors and how to verify safely before production rollout.

**Answer hints:** (1) `0640` fits a `root:appsvc` file where the group has read access. (2) No, the directory lacks traverse permission for `appsvc`; adjust parent group/mode per policy. (3) Unquoted numbers can be parsed wrongly; use `"0644"`. (4) Create group/user first, then directory, then copy/template. (5) `stat` returns `pw_name`/`gr_name`/`mode`; ACLs, SELinux, and parent paths can still block actual access. (6) Directories lose `x`, executables lose execute bits, files with distinct owners are overwritten; manage per object type. (7) `0600` grants read access only to `root` under basic bits; design dedicated group permissions or another secret-delivery method instead of falling back to `0644`. (8) Check mode skips creating intermediate state; fixing mode drift on an existing file is a metadata change detected by Ansible.

## Summary

**Owner, group, and mode** are core elements of desired configuration state, directly affecting service availability and information security. In Ansible, declare permissions **explicitly** in `file`, `copy`, and `template`, favoring four-digit quoted octal strings like `"0640"` or `"0750"` over unquoted numeric assumptions or `umask`. Distinguish files from directories, provision users/groups beforehand, check all parent directories, and bound recursive changes. Use `stat`/`assert` to verify metadata alongside functional testing and controlled `--check --diff` workflows. Doing so enables roles, templates, and playbooks to maintain consistent permissions across hosts, curb configuration drift, and protect data better in DevOps operations.
