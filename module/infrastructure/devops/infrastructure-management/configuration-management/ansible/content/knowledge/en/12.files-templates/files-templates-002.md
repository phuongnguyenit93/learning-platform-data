# Copying Content with copy and Distinguishing Local Sources from remote_src

## Lesson Objectives

In Ansible's **Files and Templates** chapter, you will often deliver a configuration file from a management project onto a target machine, copy a file that already exists on the target machine, or create a small file from text written inline in a playbook. After this lesson, you will be able to:

- Understand the direction of data movement in `ansible.builtin.copy` and the roles of the **control node** versus the **managed node**.
- Distinguish a default `src` read from the control node from a `src` with `remote_src: true` read on the managed node.
- Use `content` to create files from static strings, and understand when to switch to `ansible.builtin.template` for rendering Jinja2 variables.
- Configure `dest`, `owner`, `group`, `mode`, `backup`, `force`, `directory_mode`, and handle directory paths.
- Explain idempotence, verify results with `stat`, preview with `--check --diff`, and prevent secret exposure.
- Choose the right module when fetching files from a target host to the control node or synchronizing large numbers of files.

This is a foundational skill for organizing playbooks, roles, and collections that manage infrastructure configuration consistently. A playbook should only copy the right files to the right machines with appropriate permissions; when rerun, already-compliant state should not be rewritten unnecessarily.

## 1. Where Does copy Operate?

`ansible.builtin.copy` is responsible for **placing a file or directory structure at a path on the managed node**. The source can reside on the control node or directly on the managed node, depending on the `remote_src` parameter.

```text
            Default: remote_src: false
  Control node                          Managed node
  project/files/app.conf
          |                                    |
          +------------- copy ----------------> /etc/example/app.conf

            remote_src: true
  Control node                          Managed node
  playbook                              /opt/staging/app.conf
          |                                    |
          +--- execution request -------------> +--- internal copy ---> /etc/example/app.conf

            content: "..."
  Playbook on control node              Managed node
  static string                         /etc/example/banner.txt
          |                                    |
          +------------- copy ----------------> new file
```

**Three common forms:**

| Form | Where Is Content Read From? | Where Is the Destination Always Located? |
| --- | --- | --- |
| `src: files/app.conf`, default `remote_src: false` | Path on the **control node** (typically in the Ansible project) | Managed node |
| `src: /opt/staging/app.conf`, `remote_src: true` | Existing path on the **same managed node being managed** | Same managed node |
| `content: "hello"` | String content supplied to the task | Managed node |

Setting `remote_src: true` does **not** mean "copy a file from managed node A to managed node B". It means the `src` file already exists on the **current host**; the module performs a copy on that host.

This module belongs to `ansible-core`; its fully qualified name `ansible.builtin.copy` should be used to avoid confusion with modules from other collections.

Official documentation: [ansible.builtin.copy](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/copy_module.html).

## 2. Basic Syntax and Essential Parameters

Example of delivering a static file from the control node to a Linux host:

```yaml
- name: Deliver configuration file from repository to managed node
  ansible.builtin.copy:
    src: files/app.conf
    dest: /etc/example/app.conf
    owner: root
    group: root
    mode: "0644"
  become: true
```

Field meanings:

| Parameter | Meaning | Points to Note |
| --- | --- | --- |
| `src` | Source file/directory path | Looked up on the **control node** by default |
| `dest` | Target path on the managed node | Use an absolute path; destination must match source type |
| `remote_src` | Selects where to look for `src` | Default `false`: control; `true`: managed |
| `content` | Creates content directly from a string | Used instead of `src`; only valid when destination is a file |
| `owner` | Owner of the destination file/directory | Requires sufficient privileges, often `become` for `root` |
| `group` | Owning group of the destination | Do not assume a group exists across all OSes |
| `mode` | Permissions of the destination file/directory | Should be written as a string such as `"0644"` |
| `backup` | Backs up old destination file when replaced | Defaults to `false` |
| `force` | When `false`, does not replace existing destination content | Defaults to `true`: replaces if content differs |
| `directory_mode` | Permissions of **newly created directories** during recursive directory copy | Does not alter permissions of pre-existing directories |
| `validate` | Runs a validation command on a temporary file before replacing destination | Validation command runs on the managed node and must contain `%s` |

A common mistake is confusing `become` with `remote_src`. `become: true` lets Ansible run the task as an authorized user on the managed node; it does **not** switch `src` from the control node to the managed node. To use a source file already on the managed node, you must declare `remote_src: true`.

## 3. Copying Static Files from the Control Node (Default)

Suppose you have a project:

```text
ansible-project/
├── inventory.ini
├── deploy.yml
└── files/
    └── app.conf
```

Contents of `files/app.conf`:

```ini
# Sample configuration - no secrets
environment=staging
log_level=info
max_connections=100
```

Test inventory:

```ini
[lab]
lab01 ansible_host=192.0.2.10 ansible_user=deploy
```

IP `192.0.2.10` belongs to a documentation range and must be replaced with a real Linux host you are authorized to manage if running over SSH.

Create `deploy.yml`:

```yaml
---
- name: Deploy static file from control node
  hosts: lab
  gather_facts: false
  become: true

  tasks:
    - name: Create configuration directory
      ansible.builtin.file:
        path: /etc/example
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Copy application file
      ansible.builtin.copy:
        src: files/app.conf
        dest: /etc/example/app.conf
        owner: root
        group: root
        mode: "0644"
        backup: true
```

Command to run (after verifying inventory and SSH/sudo permissions):

```bash
ansible-playbook -i inventory.ini deploy.yml --limit lab01
```

Ansible reads `files/app.conf` **on the control node**, transfers the content via the connection plugin to `lab01`, and places the file at `/etc/example/app.conf` with the expected permissions. When resolving `src`, Ansible uses its playbook/role file-search paths; explicitly writing `files/app.conf` as shown helps learners locate the exact project file.

**Important prerequisite:** When `src` is a file and `dest` points to a file, Ansible **does not automatically create parent directories** if they do not exist yet. The preceding `ansible.builtin.file` step proactively creates `/etc/example`; omitting it can cause the copy task to fail.

### 3.1. What Happens If the File Already Exists?

If the destination file already has matching content and metadata, rerunning the task typically returns `ok` and `changed: false`. If content or permissions differ, Ansible may report `changed: true` and bring the destination to the declared state.

Setting `backup: true` instructs Ansible to create a backup of the destination file when it is replaced. Do not treat backups as your sole versioning strategy: restrict storage locations, clean up old backups per policy, and recognize that backups may hold sensitive configuration content.

## 4. Copying Locally on the Managed Node with remote_src: true

Suppose `/opt/staging/app.conf` already exists **on lab01**, and this file does not exist in the repository on the control node. You want to copy it to `/etc/example/app.conf`.

```yaml
---
- name: Copy file already existing on managed node
  hosts: lab
  gather_facts: false
  become: true

  tasks:
    - name: Create destination directory
      ansible.builtin.file:
        path: /etc/example
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Copy file locally on the managed host
      ansible.builtin.copy:
        src: /opt/staging/app.conf
        dest: /etc/example/app.conf
        remote_src: true
        mode: preserve
        backup: true
```

Data path:

```text
lab01:/opt/staging/app.conf
             |
             | ansible.builtin.copy (remote_src: true)
             v
lab01:/etc/example/app.conf
```

There is no step reading the source file from the control node to send over SSH. If `lab01` lacks `/opt/staging/app.conf`, the task will fail **even if the control node has a file at that same path**. Conversely, leaving `remote_src: false` makes Ansible look for `/opt/staging/app.conf` on the control node, which can likewise fail with `Could not find or access...`.

**Regarding access permissions:** With `remote_src: true`, the process running the module on the managed node must be able to **read the source** and **write the destination**. `become: true` only works if the connection account is authorized to escalate privileges; it does not bypass sudo/su policies.

### 4.1. Specific Notes on remote_src

The `ansible.builtin.copy` documentation highlights limitations to check:

- `remote_src: true` supports recursive directory copying starting in Ansible 2.8.
- When using `remote_src`, `mode: preserve` is explicitly documented as supported. This example uses that mode so the destination inherits the source permissions. For different permissions, follow up with an `ansible.builtin.file` task or prepare the source appropriately.
- **Automatic decryption of Vault-encrypted source files does not work with `remote_src: true`**. Do not assume `decrypt: true` will decrypt files sitting on the managed node.
- Do not use `remote_src: true` to mask an issue with transferring files from the control node. Verify where the source genuinely resides before choosing.

If the application needs specific destination permissions differing from the source, such as `0600`, you can combine tasks:

```yaml
- name: Copy file locally
  ansible.builtin.copy:
    src: /opt/staging/app.conf
    dest: /etc/example/app.conf
    remote_src: true
    mode: preserve
  become: true

- name: Set destination permissions per policy
  ansible.builtin.file:
    path: /etc/example/app.conf
    state: file
    owner: root
    group: root
    mode: "0600"
  become: true
```

When secrets are involved, inspect permissions on both the staging source and the copied destination file; copying creates an additional file holding the same sensitive data.

## 5. Creating Files from Inline Content with content

For a very short, completely static file, you can write the string directly:

```yaml
- name: Create static banner
  ansible.builtin.copy:
    content: |
      managed_by=ansible
      environment=lab
    dest: /tmp/ansible-banner.txt
    mode: "0644"
```

Here:

- `content` is a **content string**, so no separate `src` file is needed.
- The `|` indicator in YAML preserves newlines and includes a trailing newline by default for literal blocks.
- `dest` is still a file on the managed node.
- `src` and `content` are **mutually exclusive ways to provide content**; do not set both in the same task.

For a single-line string:

```yaml
- name: Create short notice
  ansible.builtin.copy:
    content: "System managed by Ansible\n"
    dest: /tmp/ansible-managed.txt
    mode: "0644"
```

If you need to embed multiple Jinja2 variables, `if`/`for` blocks, or build complex configuration formats, use **`ansible.builtin.template`**. The `copy` module documentation warns that using variables inside `content` can yield unpredictable results; the ideal use case for `content` is **static text**.

Comparison examples:

| Requirement | Suitable Module |
| --- | --- |
| Push `files/app.conf` as-is to target hosts | `copy` with default `src` |
| Copy `/opt/staging/app.conf` already on managed node | `copy` with `remote_src: true` |
| Create a static file of a few lines from a playbook | `copy` with `content` |
| Render `app_port`, `inventory_hostname`, Jinja2 `for`/`if` | `template` with `.j2` `src` |

## 6. Copying Directories: Trailing Slash on src Changes the Result

`copy` can recursively copy an entire directory. Given a source tree **on the control node**:

```text
files/
└── site/
    ├── index.html
    └── assets/
        └── logo.svg
```

Two ways of writing `src` produce different results:

### 6.1. src Ending with a /

```yaml
- name: Copy CONTENTS of site directory
  ansible.builtin.copy:
    src: files/site/
    dest: /srv/www/site/
    directory_mode: "0755"
    mode: "0644"
  become: true
```

The trailing `/` on `site/` causes **the items inside** the directory to be copied into the destination. Result:

```text
/srv/www/site/
├── index.html
└── assets/
    └── logo.svg
```

### 6.2. src Without a Trailing /

```yaml
- name: Copy INCLUDING the site directory itself
  ansible.builtin.copy:
    src: files/site
    dest: /srv/www/
    directory_mode: "0755"
    mode: "0644"
  become: true
```

Here, the `site` directory **along with its contents** is copied into `/srv/www/`, resulting in:

```text
/srv/www/
└── site/
    ├── index.html
    └── assets/
        └── logo.svg
```

Both examples assume write permission at the destination. When `src` is a directory, `dest` must represent a directory; if a parent directory needs specific permissions or ownership, create it beforehand with a `file` task.

**Distinguishing `mode` and `directory_mode`:** `mode` sets permissions on copied objects according to module rules; `directory_mode` applies to **newly created directories** during recursive copying and does not alter permissions of pre-existing destination directories. Since directories generally require the execute bit to traverse contents, choose an appropriate directory mode separately. When synchronizing large directory trees (hundreds of files or more), Ansible documentation notes that recursive `copy` is suboptimal; consider a synchronization tool such as `ansible.posix.synchronize` where supported.

## 7. Comparing Data Transfer Directions with Related Modules

Choose a module based on **source location, destination, and processing purpose**:

| Module | Source → Destination | When to Use |
| --- | --- | --- |
| `ansible.builtin.copy` (default) | Control node → Managed node | Pushing static files or sample configurations |
| `ansible.builtin.copy` with `remote_src: true` | Managed node → Same managed node | Creating a copy from a staging/existing file |
| `ansible.builtin.template` | `.j2` template on control → Rendered file on managed | Injecting variables, conditionals, and Jinja2 loops |
| `ansible.builtin.fetch` | Managed node → Control node | Collecting logs/output files back to the control machine |
| `ansible.builtin.slurp` | Read file on managed node → Base64-encoded variable | Reading file contents into a playbook for processing |
| `ansible.builtin.file` | Does not copy content | Creating directories, setting owner/mode, managing links, removing |
| `ansible.builtin.stat` | Does not copy content | Reading metadata, checking file existence, checksums |
| `ansible.posix.synchronize` | Syncs source and destination via rsync | Large file trees or specific performance requirements |

**Common point of confusion:** To pull `/etc/example/app.conf` from a target host back to the control node, do not use `copy` with `remote_src: true`. Look into `fetch`. If you need to transfer a file from server A to server B, design an explicit transfer flow (such as fetching to the control node then copying to B, or an appropriate synchronization mechanism), while controlling sensitive data and permissions across hosts.

## 8. Permissions, Checksums, and Idempotence

### 8.1. mode: Permissions Must Be Explicitly Formatted

Common Linux permission examples:

| `mode` | General Meaning | Illustrative Purpose |
| --- | --- | --- |
| `"0644"` | Owner read/write; group and others read | Non-secret configuration files |
| `"0600"` | Owner read/write only | Restricted-access files |
| `"0755"` | Owner read/write/execute; group/others read/execute | Directories, appropriate executables |
| `"0640"` | Owner read/write; group read | Files shared with an authorized group |
| `preserve` | Preserves permissions from source | Useful with `remote_src: true` |

Always **specify `mode` as a string with a leading zero**, such as `"0644"`. Writing `mode: 644` can cause YAML to parse it as a decimal number and Ansible to interpret permissions unexpectedly. If `mode` is omitted, newly created file permissions may depend on `umask`, while existing destination files may retain their current permissions. Never rely on defaults when creating sensitive files.

### 8.2. Does copy Rewrite the File on Every Run?

Normally, `copy` compares source and destination content (along with requested metadata) to decide whether an update is needed:

```text
Destination file exists?
      |
      +-- No -> Create file (changed)
      |
      +-- Yes -> Content / metadata match?
                       |
                       +-- Yes -> ok (unchanged)
                       |
                       +-- No -> Adjust per task (changed)
```

Thus, when rerunning the same playbook with the same configuration, you expect the file not to be rewritten if it is already in the desired state. This is the principle of **idempotency** in configuration automation.

You can use `stat` to inspect checksums and permissions on the managed node:

```yaml
- name: Inspect destination file metadata
  ansible.builtin.stat:
    path: /etc/example/app.conf
    get_checksum: true
  register: copied_file

- name: Print non-sensitive information
  ansible.builtin.debug:
    msg:
      - "exists={{ copied_file.stat.exists }}"
      - "mode={{ copied_file.stat.mode | default('missing') }}"
      - "checksum={{ copied_file.stat.checksum | default('missing') }}"
```

Checksums derived from content help verify whether files match, though checksums should not be relied on to conceal all sensitive data. In restricted environments, reading files or computing checksums may also require appropriate privileges.

### 8.3. force: false Is a Different Policy

`force: true` (the default) means that when content differs, Ansible can replace the file to reach the requested state. If you set:

```yaml
- name: Create file only on first run if not already present
  ansible.builtin.copy:
    src: files/app.conf
    dest: /etc/example/app.conf
    force: false
    mode: "0644"
```

the module **will not replace the existing destination file's content** simply because the source content changed. This is a "create if missing" policy, suitable for files modified locally on target hosts, yet dangerous if you expect Ansible to enforce exact configuration from the repository. Metadata settings must still be checked against module behavior; `force: false` is not a blanket guarantee disabling every change.

## 9. Backing Up and Validating Content Before Replacing Critical Files

For files where a syntax error can disrupt services, consider `backup: true` and `validate`.

Example for a sudoers configuration file **on Linux with visudo**, requiring administrative privileges:

```yaml
- name: Copy sudoers file with syntax validation
  ansible.builtin.copy:
    src: files/sudoers-demo
    dest: /etc/sudoers.d/ansible-demo
    owner: root
    group: root
    mode: "0440"
    backup: true
    validate: "/usr/sbin/visudo -cf %s"
  become: true
```

You must prepare a valid `files/sudoers-demo` file and verify sudoers policy before running this example. `validate` requires a check command containing the `%s` placeholder, which is replaced with the **temporary file path** on the managed node. When the validation command returns an error, the file is not moved to the destination.

The `validate` command **does not run through a regular shell**: pipes, redirections, or shell expansions do not work as they do in `ansible.builtin.shell`. For complex checks, provide a dedicated validation script already managed on the target host and invoke it in `validate`.

Another variation with `remote_src: true` can copy an existing configuration file into a working copy and validate it. Still, when touching critical files such as sudoers or sshd, prioritize testing on a lab host and previewing changes. Backups speed up recovery in some cases, but **never replace syntax validation and rollback procedures**.

## 10. Check Mode, Diff Mode, and Protecting Sensitive Data

`ansible.builtin.copy` supports both **check mode** and **diff mode**. Before rolling out configuration files across many hosts:

```bash
# Confirm targeted hosts before running
ansible-playbook -i inventory.ini deploy.yml --list-hosts

# Check playbook syntax
ansible-playbook -i inventory.ini deploy.yml --syntax-check

# Preview on an authorized host
ansible-playbook -i inventory.ini deploy.yml \
  --limit lab01 \
  --check --diff
```

`--check` predicts which files would change without writing target modifications, within module support limits. `--diff` shows differences between old and new content.

**One limitation to know:** When a playbook has a task to create a directory followed by a task copying into that directory, in check mode the directory-creation task does not actually create it. If the directory does not already exist, the subsequent copy task may fail or fail to reflect a real run. Prepare an appropriate lab environment and verify prerequisites before relying on results.

`--diff` is especially sensitive for configuration files containing tokens, passwords, or private keys. When content includes secrets, consider:

```yaml
- name: Copy sensitive file
  ansible.builtin.copy:
    src: files/secret.conf
    dest: /etc/example/secret.conf
    owner: root
    group: root
    mode: "0600"
  become: true
  no_log: true
  diff: false
```

`no_log: true` restricts logging of task results, while `diff: false` prevents printing diff contents for that task. Secret data in a repository should be protected with **Ansible Vault** or an organization-approved secrets manager, never stored in plaintext in Git.

### 10.1. Vault and remote_src Are Not the Same

For Vault-encrypted files inside an Ansible project, `copy` can automatically decrypt the content by default using the Vault key supplied to the run when `decrypt` allows. For example, when running:

```bash
ansible-playbook -i inventory.ini deploy.yml --ask-vault-pass
```

However, if `remote_src: true` is set, the source file is already on the managed node and **copy's automatic Vault decryption from source does not work**. Never copy an encrypted Vault file onto a target host assuming the application will read plaintext.

Managing decryption keys is also part of system security: never leak Vault passwords, tokens, or secret keys to logs, and never assume `--diff` is safe with sensitive content.

## 11. Self-Contained Lab to Clearly Demonstrate remote_src

To practice without SSH, you can run a playbook on **localhost**. With `connection: local`, the control node and logical managed node are the same host, so network transfer cannot be observed; however, how `src` is resolved based on `remote_src` is still clearly demonstrated in the playbook.

The example below actually creates a directory and test files under `/tmp` **on the control node**. Run it only in a POSIX lab environment where you are permitted to write there.

Create `copy-lab.yml`:

```yaml
---
- name: Test file copying with remote_src
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    lab_dir: /tmp/ansible-copy-lab-example

  tasks:
    - name: Create lab directory
      ansible.builtin.file:
        path: "{{ lab_dir }}"
        state: directory
        mode: "0755"

    - name: Create source file on logical managed node
      ansible.builtin.copy:
        content: |
          managed_by=ansible
          application=demo
        dest: "{{ lab_dir }}/source.conf"
        mode: "0640"

    - name: Copy file locally with remote_src
      ansible.builtin.copy:
        src: "{{ lab_dir }}/source.conf"
        dest: "{{ lab_dir }}/cloned.conf"
        remote_src: true
        mode: preserve

    - name: Read source metadata
      ansible.builtin.stat:
        path: "{{ lab_dir }}/source.conf"
        get_checksum: true
      register: source_info

    - name: Read clone metadata
      ansible.builtin.stat:
        path: "{{ lab_dir }}/cloned.conf"
        get_checksum: true
      register: clone_info

    - name: Verify copy succeeded
      ansible.builtin.assert:
        that:
          - source_info.stat.exists
          - clone_info.stat.exists
          - source_info.stat.checksum == clone_info.stat.checksum
          - source_info.stat.mode == clone_info.stat.mode
        fail_msg: "Copy does not match source content or permissions."
        success_msg: "Local copy and mode preservation succeeded."
```

Run:

```bash
ansible-playbook -i localhost, copy-lab.yml
```

Expected outcome: both `source.conf` and `cloned.conf` are created with matching checksums and permissions. Running the command a second time, the copy/file tasks typically report no changes once state is compliant. This lab creates files under `/tmp`, so remove them using an appropriate lab cleanup step when done.

### 11.1. Testing remote_src: false in a Two-Host Environment

To clearly observe the difference over the network, prepare:

- On the **control node**: `files/app.conf`.
- On the **managed node**: `/opt/staging/app.conf`.
- A valid SSH inventory and a user with sufficient permissions.

Then run the two tasks from Sections 3 and 4 in sequence. For the first task, the source only needs to exist on the control node. For the second task, the source must exist on the managed node being processed.

When managing **multiple hosts**, each managed node must have its own `src` file if you use `remote_src: true`. A file present only on `lab01` will not automatically exist on `lab02`.

## 12. Diagnosing Common Errors

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `Could not find or access 'files/app.conf'` | File missing where Ansible searches on control node or wrong relative path | Check project layout, `src` path, and playbook/role context |
| `Source ... not found` with `remote_src: true` | File missing on that managed node | Use `ansible.builtin.stat` to check the source on that host |
| Set `src: /opt/staging/file` but Ansible searches controller | Forgot `remote_src: true` | Identify which machine actually holds the file |
| `Permission denied` copying to `/etc` | Connection account lacks write permissions; `become` not permitted | Check `become` and sudo/su policy |
| Cannot read source file with `remote_src: true` | User executing module on managed node lacks read access | Check owner/mode and effective execution privileges |
| `Destination directory ... does not exist` | Destination file path has a missing parent directory | Create directory beforehand with `ansible.builtin.file` |
| Destination file has unexpected mode | Wrote `mode: 644` instead of an octal string | Use `mode: "0644"` or symbolic notation |
| File exists but content does not update | `force: false` or source data unchanged | Check `force`, checksums, and metadata |
| Directory copy adds an unwanted extra level | Missing or extra trailing `/` on `src` | Review rules for copying contents vs. including directory |
| Remote copy fails to decrypt Vault | `remote_src: true` does not auto-decrypt Vault files | Decrypt/deploy via supported Ansible mechanisms and protect secrets |
| `validate` reports error | Invalid content, validator missing on host, insufficient execute permission | Test with lab file, check command and `%s` |
| `--check` fails when destination directory does not exist | Prior directory creation task was only simulated | Prepare prerequisites first or evaluate check mode in context |
| Diff exposes secrets | Task contains secrets while `--diff` is enabled | Use `diff: false`, `no_log: true`, and control output |
| Large directory copy runs too slowly | Recursive copy is suboptimal for very many files | Consider `synchronize` or a proper packaging/distribution flow |

Diagnostic workflow:

1. Identify **which machine holds the source file**: control node or managed node.
2. Verify `src`, `remote_src`, and file lookup location.
3. Verify `dest` path, parent directories, and task execution privileges.
4. Compare content, checksum, and mode; check `force` and `backup`.
5. For tasks risking service disruption, preview with `--check --diff` in a lab with prerequisites in place; keep secrets out of logs.

## 13. Exercises and Self-Check Questions

### Exercise 1: Identifying Data Direction

For the following scenarios, choose `src` and `remote_src`:

| Scenario | Suggested Solution |
| --- | --- |
| `files/nginx.conf` in repository on control node needs to go to `/etc/nginx/nginx.conf` | `copy src: files/nginx.conf`, keep default `remote_src: false` |
| `/opt/staging/nginx.conf` already on each managed node needs to go to `/etc/nginx/nginx.conf` | `copy remote_src: true`, `src: /opt/staging/nginx.conf` |
| Need to create `/tmp/message.txt` with a few static lines | `copy content: ...` |
| Need to create a file containing `{{ inventory_hostname }}` and `{{ app_port }}` | `template` with a `.j2` file |
| Need to retrieve a log file from a managed node to the control node | `fetch` |

Explain in your own words why `remote_src: true` does not transfer files between two different managed nodes.

### Exercise 2: Verifying Idempotence

Run `copy-lab.yml` from Section 11 twice:

1. Record which tasks report `changed` on the first run.
2. Rerun without changing inputs; note `ok` and `changed: false` for steps already in the desired state.
3. Change `content` to `application=demo2`, rerun, and observe both source and copied files update accordingly.
4. Use `stat` to verify checksums of both files after running; check that the copy's `mode` was preserved from the source.
5. Explain the effect of `mode: preserve` for local copies.

### Exercise 3: Planning a Production File Rollout

Suppose you need to deploy `nginx.conf` across multiple web servers. Design a playbook that includes:

- Inventory and host patterns verified with `--list-hosts`.
- Destination directory and permissions explicitly declared.
- `copy` module with the right data direction.
- `backup: true` if retention of old files is policy.
- `validate` when a corresponding syntax checker exists.
- `--check --diff` on a test host before real changes, while disabling diff for files containing secrets.

Note that steps creating directories, changing ownership, or restarting services alter system state; run only on hosts you are authorized to manage.

### Self-Check Questions

1. Is `ansible.builtin.copy`'s default `src` read on the control node or the managed node?
2. What does `remote_src: true` change, and what does it **not** change?
3. Why is having a file on the control node insufficient for a `remote_src: true` task to succeed?
4. When using `content`, is a `src` file needed?
5. When inserting Jinja2 variables into a configuration file, why should `template` be preferred?
6. What is the difference between `src: files/site/` and `src: files/site` when copying a directory?
7. Why is `mode: "0644"` more reliable than `mode: 644`?
8. When is `force: false` appropriate, and when does it leave stale configuration un-updated?
9. In what ways do `backup: true` and `validate` protect file replacement?
10. Why should `--diff` not be enabled for files containing secrets? With `remote_src: true`, what happens to automatic Vault decryption?
11. To download a file from a managed node to the control node, which module should you use?
12. When rerunning the same playbook on an already-compliant file, what `changed` state do you typically expect?

**Completion criteria:** You select the right location to read `src`, place files with the intended path and permissions, explain rerun outcomes, and know when to use `template`, `fetch`, `stat`, or preview via check mode.

## References

- [Ansible — ansible.builtin.copy](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/copy_module.html)
- [Ansible — ansible.builtin.template](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html)
- [Ansible — ansible.builtin.file](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/file_module.html)
- [Ansible — ansible.builtin.stat](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html)
- [Ansible — ansible.builtin.fetch](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/fetch_module.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible — Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html)
