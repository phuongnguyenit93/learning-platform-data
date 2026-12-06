# Managing Directories, Files, Links, and Permissions with ansible.builtin.file

## 1. The Problem: Bringing a Filesystem Structure to a Desired State

In infrastructure operations with Ansible, before deploying an application you often need to create configuration directories, standardize ownership, set access permissions, create a link to the current release, and remove paths that are no longer needed. If performed using a manual sequence of shell commands, results easily differ across machines, rerunning can cause errors, and it is hard to know exactly what changed.

The **`ansible.builtin.file`** module is used to manage the **state and attributes of paths on a managed host**: directories, existing files, empty files, symbolic links, hard links, and path removal. It supports attributes such as `owner`, `group`, and `mode`.

Example:

~~~yaml
- name: Ensure configuration directory exists with appropriate permissions
  ansible.builtin.file:
    path: /etc/example-app
    state: directory
    owner: root
    group: root
    mode: '0750'
  become: true
~~~

This task expresses a **desired state**. When run on a Linux machine with appropriate permissions, Ansible creates the directory if it does not exist; if it already exists, the module compares and adjusts the declared attributes. If everything is already right, subsequent runs typically report `ok` rather than `changed`.

However, `file` **is not a module for writing arbitrary content to a file**. When you need to copy a file from the control node, use `ansible.builtin.copy`; when you need to render content from Jinja2 variables, use `ansible.builtin.template`. This is the foundational distinction of the "Files and Templates" chapter.

| Need | Typically Suitable Module |
|---|---|
| Create directories, adjust permissions, create/remove links, delete paths | `ansible.builtin.file` |
| Deliver static files or inline content to target hosts | `ansible.builtin.copy` |
| Render configuration files from Jinja2 templates | `ansible.builtin.template` |
| Inspect a path, metadata, and file type | `ansible.builtin.stat` |
| Manage content line by line in a controlled way | `ansible.builtin.lineinfile` or `ansible.builtin.blockinfile` |
| Collect files from target hosts back to the control node | `ansible.builtin.fetch` |

`ansible.builtin.file` operates on the **filesystem of the host executing the task**. By default, that is the managed host selected by `hosts`; if a play uses `connection: local` or a task has `delegate_to`, the execution location may differ. A `path` value is not interpreted as a path inside the repository on the control node simply because the playbook was launched from there.

## 2. Understanding `file` States

The `state` parameter is central to the module. Commonly used states:

| `state` | Primary Behavior | Key Thing to Remember |
|---|---|---|
| `directory` | Ensures the path is a directory | Can create necessary intermediate directories |
| `file` | Manages attributes of an **existing file** | **Does not create a new file** if the path does not yet exist |
| `touch` | Creates an empty file if missing; updates timestamps when present | By default, typically modifies access/modify times on subsequent runs |
| `link` | Ensures the destination path is a **symbolic link** to `src` | The link stores a reference path, not a copy of the content |
| `hard` | Ensures the destination path is a **hard link** to `src` | Shares an inode; usually must be on the same filesystem |
| `absent` | Ensures the path does not exist | If it is a directory, can delete **all contents inside** |

State selection diagram:

~~~mermaid
flowchart TD
    A["Goal for a path"] --> B{"Type of change?"}
    B -->|"Need a directory"| D["state: directory"]
    B -->|"File exists, adjust owner/mode"| F["state: file"]
    B -->|"Need an empty file"| T["state: touch"]
    B -->|"Create a symbolic link"| L["state: link"]
    B -->|"Create a hard link"| H["state: hard"]
    B -->|"Remove a path"| X["state: absent"]
    D --> C["Check owner/group/mode"]
    F --> C
    T --> C
    L --> V["Check src and dest"]
    H --> V
    X --> R["Verify scope before running"]
~~~

**Note on idempotence:** "Ansible reruns safely" is the goal, but each state must be examined individually. By default, `state: touch` updates access/modification times and may report `changed` on every run. `state: absent` may be idempotent with respect to the final state, yet still dangerous if the wrong path is chosen.

## 3. Common Parameters: `path`, `owner`, `group`, and `mode`

### 3.1. `path` and `dest`

`path` is the path on the host where the module is executed. `dest` or `name` are aliases supported by the module in corresponding contexts; for playbook readability, consistently use `path` for path-management tasks.

~~~yaml
- name: Set permissions on an existing configuration file
  ansible.builtin.file:
    path: /etc/example-app/app.conf
    state: file
    owner: root
    group: example
    mode: '0640'
  become: true
~~~

This task **does not write content** into `app.conf` and **does not create** the file if it does not already exist. If configuration content is needed, it must be created first using `copy` or `template`.

### 3.2. `owner` and `group`

These two parameters specify the owner and group of the path according to the target host's operating system:

~~~yaml
owner: appuser
group: appgroup
~~~

The user and group must already exist or have been managed earlier with an appropriate module, such as `ansible.builtin.user` and `ansible.builtin.group`. Setting `owner: appuser` does not automatically create the `appuser` user.

Pay special attention to values consisting solely of digits: Ansible may interpret them as numeric IDs rather than account names. In long-term configurations, use explicit user and group names; avoid account names composed only of digits.

Changing ownership on Linux typically requires appropriate privileges. In real playbooks, system paths such as `/etc` or `/opt` usually require `become: true` along with a pre-authorized `sudo` policy.

### 3.3. `mode` and Unix Permissions

`mode` sets the permission bits of a file or directory. The standard convention is read in order of **owner / group / others**:

| Mode | Owner | Group | Others | Illustrative Scenario |
|---|---|---|---|---|
| `'0644'` | read, write | read | read | Public configuration file |
| `'0640'` | read, write | read | no permissions | Restricted configuration file |
| `'0600'` | read, write | no permissions | no permissions | Sensitive file accessible only to owner |
| `'0755'` | read, write, execute | read, execute | read, execute | Public directory or appropriate script |
| `'0750'` | read, write, execute | read, execute | no permissions | Directory for operations group |
| `'0700'` | read, write, execute | no permissions | no permissions | Private directory |

Octal mode values must be written properly in YAML. The least error-prone approach is a **quoted string**, for example:

~~~yaml
mode: '0644'
~~~

Avoid writing unquoted numbers like `mode: 644`: numeric values can be interpreted differently from the intended octal permissions. Depending on the YAML parser and context, an unquoted integer with a leading zero can also easily cause confusion.

Ansible also supports symbolic notation:

~~~yaml
mode: 'u=rw,g=r,o='
~~~

This form expresses permissions equivalent to `0640`. When many files share the same rules, using consistent octal strings is usually easier to compare and audit.

**Directory permissions differ from file permissions:** on a directory, the `x` bit allows traversing/accessing entries inside when other required permissions are present. A `0644` directory generally cannot be used as intended because it lacks traverse permission. Do not blindly apply a configuration file's mode to a directory.

## 4. Creating and Managing Directories with `state: directory`

An application deployment role might require a structure like:

~~~text
/opt/example-app/
├── releases/
├── shared/
│   └── config/
└── current -> releases/release-v1
~~~

To create a directory:

~~~yaml
- name: Create shared directory for the application
  ansible.builtin.file:
    path: /opt/example-app/shared/config
    state: directory
    owner: appuser
    group: appgroup
    mode: '0750'
  become: true
~~~

If intermediate directories do not yet exist, the module can create the necessary parts of the path. However, **do not assume every parent directory should share the same owner and permissions as the child**: in real environments, define critical paths in separate tasks for precise management.

Example of multiple directories with `loop`:

~~~yaml
- name: Prepare main directories
  ansible.builtin.file:
    path: "{{ item.path }}"
    state: directory
    owner: appuser
    group: appgroup
    mode: "{{ item.mode }}"
  loop:
    - {path: /opt/example-app/releases, mode: '0755'}
    - {path: /opt/example-app/shared, mode: '0750'}
    - {path: /opt/example-app/shared/config, mode: '0750'}
  become: true
~~~

A looped task checks each path. The variables `item.path` and `item.mode` are simply Jinja2 data for each iteration; combining with `loop` does not change the semantics of the `file` module.

### `recurse: true` and the Risk of Mass Permission Changes

With `state: directory`, you can request that attributes be applied down to existing files and subdirectories inside:

~~~yaml
- name: Synchronize owner/group for the application data tree
  ansible.builtin.file:
    path: /opt/example-app/shared
    state: directory
    owner: appuser
    group: appgroup
    recurse: true
  become: true
~~~

This is a powerful operation: it can change ownership of many child items, take significant time, and have a broad impact on access permissions. Only use it when the role genuinely owns the entire directory tree.

**Avoid arbitrarily combining `recurse: true` with a single `mode` across an entire tree.** A sensible directory mode typically includes the `x` bit, whereas many data files should not be executable. Applying `'0755'` to everything can grant unnecessary execute permissions to non-executable files. A better strategy is to create directories with the right mode, manage critical files with their own modes, and only recurse when necessary.

## 5. Managing Existing Files and Creating Empty Files

### 5.1. `state: file` Only Standardizes Attributes

For example, if a `template` task already created `/etc/example-app/app.conf` and you want to ensure ownership and permissions:

~~~yaml
- name: Ensure metadata of existing configuration file
  ansible.builtin.file:
    path: /etc/example-app/app.conf
    state: file
    owner: root
    group: example
    mode: '0640'
  become: true
~~~

If the file **does not yet exist**, `state: file` does not create empty content automatically. Depending on the state and parameters, Ansible will report it not found or fail to make the desired change. Therefore, create the file first using an appropriate module.

### 5.2. `state: touch` to Create an Empty File

~~~yaml
- name: Initialize marker file if not present
  ansible.builtin.file:
    path: /var/lib/example-app/initialized.flag
    state: touch
    owner: appuser
    group: appgroup
    mode: '0640'
  become: true
~~~

`touch` can create an empty file when the path does not exist. However, by default it also updates the **access time** and **modification time** if the file already exists. Consequently, rerunning this task may report `changed` even though the file content has not changed.

When the goal is simply to create a file once, you can check first with `stat`:

~~~yaml
- name: Check marker file
  ansible.builtin.stat:
    path: /var/lib/example-app/initialized.flag
  register: flag_info

- name: Create marker file only if it does not exist
  ansible.builtin.file:
    path: /var/lib/example-app/initialized.flag
    state: touch
    mode: '0640'
  when: not flag_info.stat.exists
~~~

If the file might already exist with the wrong permissions, a separate `state: file` task is needed to standardize permissions on subsequent runs. This scenario also requires ensuring the parent directory exists beforehand.

The `file` module also supports timestamp-related options such as `access_time` and `modification_time` when modification times need control. Avoid overusing `"now"` in a task expected to produce stable results across multiple runs.

### 5.3. When Content Is Needed, Use `copy` or `template`

Example of a static configuration file:

~~~yaml
- name: Create static configuration file
  ansible.builtin.copy:
    dest: /etc/example-app/app.conf
    content: |
      mode=production
      enabled=true
    owner: root
    group: example
    mode: '0640'
  become: true
~~~

Example of a per-host variable file:

~~~yaml
- name: Render configuration from Jinja2
  ansible.builtin.template:
    src: app.conf.j2
    dest: /etc/example-app/app.conf
    owner: root
    group: example
    mode: '0640'
  become: true
~~~

Both modules can set owner/group/mode themselves, so adding a `file` task immediately afterward is unnecessary if the same target is already fully managed. The `src` of `template` and `copy` normally points to a source on the **control node**, unlike `src` of `file` when creating a link, which is a path **on the managed host**.

## 6. Symbolic Links with `state: link`

A symbolic link (symlink) is a filesystem entry containing a **reference path** to another file or directory. A common deployment pattern keeps releases under `releases/` and points `current` to the active release.

~~~text
/opt/example-app/
├── releases/
│   ├── release-v1/
│   └── release-v2/
└── current -> /opt/example-app/releases/release-v2
~~~

Task to create a symlink:

~~~yaml
- name: Select current release using a symbolic link
  ansible.builtin.file:
    src: /opt/example-app/releases/release-v2
    dest: /opt/example-app/current
    state: link
  become: true
~~~

For `state: link`:

- `src` is the **path the link will point to** on the host executing the task.
- `dest`/`path` is **where the link is placed**.
- The module does not copy the contents of the `release-v2` directory to `current`.
- Changing `src` from `release-v1` to `release-v2` changes the link's target reference without deploying release contents itself.

### Relative Links

A symlink can use a relative `src`. Relative paths are resolved from the **directory containing the symlink**, not the control node's current working directory:

~~~yaml
- name: Create a relative link to release-v2
  ansible.builtin.file:
    src: releases/release-v2
    dest: /opt/example-app/current
    state: link
  become: true
~~~

With `dest: /opt/example-app/current`, the link `releases/release-v2` is resolved relative to `/opt/example-app/`. If the entire directory tree is later moved to another location, relative links can remain valid as long as the internal tree structure stays unchanged.

### Broken Links and `force`

If `src` does not yet exist, creating a symlink typically requires explicit intent. The `force: true` parameter can allow creating a symlink pointing to a not-yet-present source, or replacing an existing destination file blocking link creation where supported by the module.

~~~yaml
- name: Intentional example creating a link to a future target
  ansible.builtin.file:
    src: /opt/example-app/releases/future-release
    dest: /opt/example-app/current
    state: link
    force: true
  become: true
~~~

The snippet above **only illustrates an intentional scenario**. In production deployments, verify that the release exists with the right permissions and content before switching `current`; avoid using `force: true` as a "fix for every link error".

When manipulating owner, group, and mode on a symlink, distinguish between **the link itself** and **the path the link points to**. The `follow` parameter and OS capabilities affect which object metadata is applied to; do not assume setting `mode` on a symlink changes the link's permissions in the same way as a regular file. The safe practice is to manage permissions of the **actual target file/directory** with explicit tasks.

## 7. Hard Links with `state: hard`

A hard link is an additional path name referencing the **same inode/data content** in the filesystem. Unlike a symlink, a hard link does not merely store a path string pointing to another file.

~~~yaml
- name: Create hard link to an existing file
  ansible.builtin.file:
    src: /srv/example-app/config/app.conf
    dest: /srv/example-app/config/app-backup-link.conf
    state: hard
  become: true
~~~

| Characteristic | Symbolic Link | Hard Link |
|---|---|---|
| Points by | Path to target | Same file inode |
| Can cross filesystems | Typically yes | Typically **no** |
| Target deleted/renamed | Link may break | Remaining hard link name still references the content |
| Linking to directories | Typically supported | Typically disallowed for ordinary directories |
| Best suited for | Release pointers, file/directory shortcuts | Two names for the same data on a filesystem |

**A hard link is not an independent backup.** Writing content changes through one of the names can alter the data observed through the other because they reference the same inode. Operations that replace a file by creating a new inode can also cause content relationships to diverge; do not design backup workflows around hard links without understanding the application's write mechanics.

Before choosing a hard link, confirm the source exists, the file type is appropriate, and both paths reside on the same filesystem. For selecting the current release, a symlink is usually much clearer than a hard link.

## 8. Removing Files, Directories, or Links with `state: absent`

`state: absent` ensures the path **no longer exists**:

~~~yaml
- name: Remove old symbolic link
  ansible.builtin.file:
    path: /opt/example-app/old-current
    state: absent
  become: true
~~~

If the path is a symlink, the operation removes the link and should not be interpreted as deleting the target directory tree it points to. However, for a **real directory**, `state: absent` can delete **all contents underneath**:

~~~yaml
- name: Remove unused test directory
  ansible.builtin.file:
    path: /var/tmp/example-app-obsolete
    state: absent
  become: true
~~~

**This operation carries a risk of data loss.** Use it only on controlled paths that do not contain critical user data and whose scope has been verified. Before adding it to a production role, review retention and backup policies.

Precautions:

1. Specify the deletion path via a clearly named variable, without blindly trusting externally passed data.
2. Validate input variables with `ansible.builtin.assert`; disallow empty paths, `/`, critical parent directories, or paths outside approved areas.
3. Verify which hosts the play selects using `--list-hosts` and test on a single host with `--limit`.
4. Use `--check --diff` to preview the plan within module support limits; **do not treat check mode as an absolute safety guarantee**.
5. Delete files or directories only when resource lifecycle and role ownership are clearly defined.

Do not habitually add `force: true` or `recurse: true` to "make deletion certain": `state: absent` already has its own semantics; what matters is **the right path on the right host**.

## 9. Complete Hands-On Example on Localhost

The exercise below creates **only items inside a learning directory** on the control node, requiring neither SSH nor root privileges. It demonstrates the differences between creating a directory, touching, managing a file, symlinks, and hard links, while illustrating how to check before linking.

### 9.1. Exercise Directory and Playbook

Create `file-lab.yml`:

~~~yaml
---
- name: Practice file module on localhost
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    lab_root: "{{ playbook_dir }}/file-lab"
    config_path: "{{ lab_root }}/config/app.conf"

  tasks:
    - name: Create lab root directory
      ansible.builtin.file:
        path: "{{ lab_root }}"
        state: directory
        mode: '0750'

    - name: Create config directory
      ansible.builtin.file:
        path: "{{ lab_root }}/config"
        state: directory
        mode: '0750'

    - name: Check whether config file already exists
      ansible.builtin.stat:
        path: "{{ config_path }}"
      register: config_before

    - name: Create empty config file only on first run
      ansible.builtin.file:
        path: "{{ config_path }}"
        state: touch
        mode: '0640'
      when: not config_before.stat.exists

    - name: Standardize config file permissions
      ansible.builtin.file:
        path: "{{ config_path }}"
        state: file
        mode: '0640'

    - name: Create symbolic link to config file
      ansible.builtin.file:
        src: "{{ config_path }}"
        dest: "{{ lab_root }}/current.conf"
        state: link

    - name: Create hard link inside the same lab directory
      ansible.builtin.file:
        src: "{{ config_path }}"
        dest: "{{ lab_root }}/alias.conf"
        state: hard

    - name: Inspect path type of current.conf
      ansible.builtin.stat:
        path: "{{ lab_root }}/current.conf"
        follow: false
      register: current_info

    - name: Report symlink check result
      ansible.builtin.debug:
        msg: "current.conf is symlink: {{ current_info.stat.islnk | default(false) }}"
~~~

Here `playbook_dir` points to the directory containing the playbook on the control node. Because the play uses `connection: local` and `hosts: localhost`, all paths are created **on the machine running Ansible**, under the exercise's `file-lab/` directory.

The tasks are ordered by dependency:

1. Create the root directory and `config` directory.
2. Use `stat` to determine whether the configuration file already exists.
3. Use `touch` **only when creation is needed**, avoiding timestamp updates on every run.
4. Use `state: file` to standardize permissions for both new and existing files.
5. Create a symbolic link and hard link to an existing file.
6. Check the symlink using `stat` with `follow: false`; do not follow the link automatically when determining path type.

### 9.2. Commands to Run and Observe

From the directory containing `file-lab.yml`:

~~~bash
# Check syntax first
ansible-playbook -i 'localhost,' file-lab.yml --syntax-check

# Execute the exercise safely inside file-lab/
ansible-playbook -i 'localhost,' -c local file-lab.yml

# Inspect results on the local filesystem
ls -la file-lab
ls -la file-lab/config

# Run again to compare changed/ok
ansible-playbook -i 'localhost,' -c local file-lab.yml
~~~

Resulting directory conceptually:

~~~text
file-lab/
├── config/
│   └── app.conf
├── current.conf -> .../file-lab/config/app.conf
└── alias.conf
~~~

`current.conf` is a symlink; `alias.conf` is a hard link to the same data as `config/app.conf`. The full path displayed by `ls` depends on the actual location of `playbook_dir`.

If the structure is already correct, the next run typically reports `ok` for the state-management tasks, while the creation `touch` task is skipped because `stat.exists` is true. The outputs of `stat` and `debug` are observational data, not file modifications.

### 9.3. `--check --diff` and Caveats for Dependent Tasks

After the exercise structure has been created:

~~~bash
ansible-playbook -i 'localhost,' -c local file-lab.yml --check --diff
~~~

The `file` module supports predictive checking appropriately; `--diff` can display attribute changes. However, if you run **check mode on a directory that does not yet exist**, the directory-creation task only simulates the change without creating it for real; subsequent tasks requiring an actual directory or file may fail or produce different results. Therefore, do not treat "`--check` succeeded on a playbook with dependent tasks" as proof that all tasks will succeed in a real run.

### 9.4. Controlled Lab Cleanup

When the test directory is no longer needed, you can use a dedicated cleanup playbook targeting only the lab directory:

~~~yaml
---
- name: Clean up local lab data
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Remove only the project file-lab directory
      ansible.builtin.file:
        path: "{{ playbook_dir }}/file-lab"
        state: absent
~~~

Run cleanup only after confirming that the `file-lab` path genuinely belongs to the practice area and contains no data to keep. Never change `path` to a system directory or shared data directory.

## 10. Managing Permissions by Environment, Role, and Jinja2 Variables

When moving the exercise to a multi-machine environment, place customizable parameters in role defaults or inventory vars instead of hardcoding every path:

~~~yaml
# roles/example_app/defaults/main.yml
example_app_root: /opt/example-app
example_app_owner: example
example_app_group: example
example_app_dir_mode: '0750'
example_app_config_mode: '0640'
~~~

Task inside the role:

~~~yaml
- name: Create application configuration directory
  ansible.builtin.file:
    path: "{{ example_app_root }}/config"
    state: directory
    owner: "{{ example_app_owner }}"
    group: "{{ example_app_group }}"
    mode: "{{ example_app_dir_mode }}"
  become: true
~~~

Different values can be set for staging or production via `group_vars` or role parameters. For example, staging might use `/srv/staging/example-app`, while production uses `/opt/example-app`. That way, **the same role** can run across multiple hosts and preserve consistent intent, provided variables are controlled and permissions are properly prepared.

**Do not pass unvalidated path variables to a `state: absent` task.** Flexible variables make roles more reusable, yet also increase risk if an incorrect value is used as a deletion path or symlink replacement.

For passwords, keys, or files containing secrets, combine with Ansible Vault or an appropriate secrets store; setting `mode: '0600'` is only an OS-level file access layer, not a substitute for encryption at rest.

## 11. Advanced Options to Understand Properly

### 11.1. `follow` When Paths Traverse Symlinks

`follow` affects how the module handles symlink references in cases involving paths and metadata. When the goal is to change permissions on the **real file**, manage the path to that file explicitly. When the goal is to modify the **symlink itself**, verify the exact state and filesystem/OS support; do not assume link and target permissions are equivalent.

### 11.2. `attributes` and Filesystem Flags

On supported systems, `attributes` can manage certain additional file attributes (such as immutable). These flags differ from `mode`; some flags can make a file difficult to modify or delete in later deployment steps. Use them only when you understand filesystem mechanics, required privileges, and the task order for restoring attributes.

### 11.3. SELinux Attributes

Some Linux environments enable SELinux and require additional context such as `seuser`, `serole`, `setype`, and `selevel`. Having the right Unix mode is **not necessarily** enough for a process to access a file if SELinux policy blocks it. Do not set the same `setype` across all directories just to "stop permission errors"; choose contexts matching the policy and how the application is deployed.

### 11.4. Checking Permissions After Changes

`ansible.builtin.stat` helps inspect file or symlink attributes:

~~~yaml
- name: Read state of a configuration file
  ansible.builtin.stat:
    path: /etc/example-app/app.conf
  register: app_config_stat

- name: Display information when the file exists
  ansible.builtin.debug:
    msg:
      owner: "{{ app_config_stat.stat.pw_name | default('unknown') }}"
      group: "{{ app_config_stat.stat.gr_name | default('unknown') }}"
      mode: "{{ app_config_stat.stat.mode | default('unknown') }}"
  when: app_config_stat.stat.exists
~~~

Available attributes may depend on the operating system, access permissions, and path type. The `stat` module only **observes**; it does not change file permissions.

## 12. Common Troubleshooting

| Symptom | Possible Cause | Remediation |
|---|---|---|
| `state: file` does not create a new file | `file` only adjusts attributes of an existing file | Use `touch` for an empty file; use `copy`/`template` when content is needed |
| Directory creation task reports `Permission denied` | Connection account lacks write permission to parent directory | Review `become`, permissions, and filesystem policies |
| Invalid `owner` or `group` | User/group does not exist on target host | Create beforehand and verify names on the right host |
| Files accidentally get execute permissions | Applied `0755` to files instead of directories | Use `0644`/`0640` for files as needed, review `recurse` |
| Every `touch` run reports `changed` | Timestamps are updated | Touch only when absent or redesign file creation |
| Symlink points to the wrong place | Confused relative `src` with a path from the control node | Compute relative paths from the directory containing the link |
| Broken symlink | Target does not exist yet or was moved | Verify release before switching link; avoid overusing `force` |
| Hard link fails | Cross-filesystem, missing source, or unsupported object type | Check `src` and locations of both paths |
| Configuration file is empty after task | Used only `file`/`touch`, without a content-writing module | Use `copy` or `template` |
| Accidentally deleted an entire directory | `state: absent` pointed at too broad a real directory | Review paths, limit hosts, validate variables, and maintain backups |
| Unix permissions look right, yet app is still denied | SELinux, ACLs, or application policy | Check contexts and related authorization mechanisms |
| Check mode errors due to missing directory | Prior task only simulated creating the path | Understand task dependencies; test in an appropriate sandbox |

### Pre-Flight Verification Workflow Before Multi-Host Runs

~~~bash
# Inspect groups/hosts provided by inventory
ansible-inventory -i inventory.yml --graph

# Check playbook syntax
ansible-playbook -i inventory.yml site.yml --syntax-check

# Confirm hosts actually targeted by the play
ansible-playbook -i inventory.yml site.yml --list-hosts

# Preview changes on a host that already meets data/precondition requirements
ansible-playbook -i inventory.yml site.yml \
  --limit web01 --check --diff

# Execute for real after verifying scope and permissions
ansible-playbook -i inventory.yml site.yml --limit web01
~~~

`--check` and `--diff` are helpful but have limits; verifying hostnames, absolute paths, `owner`/`group`/`mode` variables, and `absent` impact remains the operator's responsibility. For sensitive files, consider securing diff output and logs.

## 13. Self-Practice Exercises and Self-Explanation

Use the `file-lab.yml` playbook in Section 9 to verify each behavior:

1. On the first run, confirm `file-lab/config` has mode `0750` and `app.conf` has mode `0640`.
2. On the second run, observe that the `touch` task is skipped while the file still exists; explain why this reports `changed` less often than unconditional touch.
3. Inspect `current.conf` with `ls -l`; confirm it is a symbolic link to the configuration file.
4. Compare the inodes of `config/app.conf` and `alias.conf` using `ls -li` on a supported filesystem; explain why a hard link is not an independent content copy.
5. Change the mode of `app.conf` in a controlled way, rerun the playbook, and confirm Ansible restores permissions to `0640`.
6. Temporarily change the symlink `src` to a nonexistent path and observe the behavior; restore the link before continuing. Do not use `force` just to ignore errors.
7. Run `--check --diff` against the already-created directory tree and compare with a real run.
8. Try deleting only `current.conf` with `state: absent`, verify `config/app.conf` still exists; then rerun the playbook to restore the symlink.
9. When finished, run the dedicated cleanup playbook in Section 9.4 and confirm the deleted path is strictly inside the practice directory.

Remember the essence of `ansible.builtin.file`: **it manages the state and metadata of paths on the host executing the task**, not configuration content authoring. Choosing the right `state`, setting least-privilege permissions, distinguishing symlinks from hard links, and carefully checking recursive/deletion impacts help keep playbooks and roles consistent, repeatable, and safer when deploying across multiple hosts.
