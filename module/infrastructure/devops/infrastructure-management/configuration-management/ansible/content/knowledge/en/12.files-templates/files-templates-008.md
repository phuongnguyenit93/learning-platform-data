# Reading Files from Target Hosts with slurp or fetch in Ansible

## 1. The Problem: Information Lives on the Managed Node

In systems administration, not all data resides on the **control node**. Active configuration files, application logs, status reports, public certificates, or program-generated outputs often live **on the managed node**. To inspect them and collect evidence before changing infrastructure, you sometimes need to pull their contents back to the control side.

Ansible provides two built-in modules for this:

- **`ansible.builtin.slurp`:** reads the content of **a file on the managed node** and returns it in the **task's registered result variable**, Base64-encoded by default.
- **`ansible.builtin.fetch`:** retrieves **a file from the managed node** and saves it as a **file on the control node** at `dest`.

This topic belongs to the **Files and Templates** chapter of the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` module. Understanding the data-transfer direction and characteristics of both modules helps you apply inventory, playbooks, Jinja2 variables, roles/collections, and Vault properly, while supporting pre-change verification and evidence collection consistently across multiple hosts.

After this lesson, you will be able to:

1. Distinguish `slurp`, `fetch`, and `copy` by **transfer direction** and **output form**.
2. Use `register` and the `b64decode` filter to read a **text file** inside a playbook.
3. Use `fetch` to collect files from multiple hosts without overwriting one another.
4. Handle missing files, access permissions, registered results, and sensitive data.
5. Choose a module based on file size, content type, and storage goal; understand `--check` limits and checksum verification.

## 2. Data Flow: Read Content or Save a Copy?

```mermaid
flowchart TB
    subgraph Managed["Managed node"]
        File["/etc/os-release<br/>Existing file"]
    end
    subgraph Controller["Control node"]
        Result["Registered variable<br/>remote_file.content"]
        Disk["File on disk<br/>collected/web01/etc/os-release"]
        Playbook["Playbook and Jinja2 expressions"]
    end
    File -->|"slurp: Base64 content"| Result
    Result -->|"b64decode: text processing"| Playbook
    File -->|"fetch: transfer copy"| Disk
```

Direct comparison:

| Criterion | `ansible.builtin.slurp` | `ansible.builtin.fetch` |
| --- | --- | --- |
| Input | `src`: **file** path on managed node | `src`: **file** path on managed node, `dest`: path on control node |
| Primary output | Dictionary in task result containing `content` and `encoding` | File written onto control node disk |
| Content format | Base64 string by default (decode if processing text) | File content transferred and stored verbatim |
| Best suited for | Small files read, checked in conditionals, or parsed directly in playbook | Collecting evidence, configs, reports, or binary files |
| Multiple hosts | `register` result scoped per host | By default organizes files by inventory hostname and source path |
| Main risks | RAM consumption and exposing content when logging variables | Storing sensitive copies on controller; filename collisions if `flat` misconfigured |
| Recursive directory read | No | No |

**Neither module automatically alters the source file** on the managed node. However, `fetch` **can write or overwrite** the destination file on the control node when content differs, so do not treat it as "read-only on every side".

### Distinguishing Commonly Confused Tools

| Module / Mechanism | Operation Direction | Purpose |
| --- | --- | --- |
| `ansible.builtin.copy` | Normally control node → managed node | Push files or content to target hosts |
| `ansible.builtin.template` | Render Jinja2 on control node → managed node | Create per-host config files from variables |
| `ansible.builtin.slurp` | Managed node → result variable on control node | Read file content within task flow |
| `ansible.builtin.fetch` | Managed node → file on control node | Collect and store file copies |
| `lookup('ansible.builtin.file', '...')` | Reads a file **already on the control node** | Read local resources for use in expressions |

`copy` has a `remote_src` option to read sources from the target host in some cases; that **does not turn `copy` into `fetch`**. Determine clearly *where the source file lives* and *where the destination file belongs* before choosing a module.

## 3. Reading Files with ansible.builtin.slurp

### 3.1. Basic Syntax

```yaml
- name: Read /etc/os-release content from managed node
  ansible.builtin.slurp:
    src: /etc/os-release
  register: os_release_raw
```

This is a **task** inside a play's `tasks` section. When executed, Ansible reads the file on the **current target host** and stores the result in that host's `os_release_raw` variable. Depending on version and options, the returned data looks like:

```yaml
os_release_raw:
  changed: false
  content: "TkFNRT0iRXhhbXBsZSBMaW51eCIK"
  encoding: base64
  source: /etc/os-release
```

The Base64 string in the example is purely illustrative and does not represent a real operating system.

Three key fields:

- `content`: file content read, **Base64-encoded by default**.
- `encoding`: describes how content is represented, normally `base64`.
- `source`: file path read on the managed node.

In versions supporting `armor` (starting in `ansible-core 2.21`), the default `armor: true` keeps Base64 output. `armor: false` can return UTF-8 text; avoid using it habitually on binary files or uncertain encodings, and verify your running version. The main examples in this lesson **keep the default Base64 behavior** for broad compatibility.

### 3.2. Decoding Base64 for Text Processing

To read plain text from `content`, apply the Jinja2 `b64decode` filter:

```yaml
- name: Display line count of os-release file
  ansible.builtin.debug:
    msg: >-
      Host {{ inventory_hostname }}:
      {{ (os_release_raw.content | b64decode).splitlines() | length }} lines
```

`b64decode` takes a Base64 string and returns a **text string**. For instance, if the file contains:

```text
NAME="Example Linux"
ID=example
```

then `os_release_raw.content | b64decode` yields that text content. Use `splitlines()` to count lines or apply appropriate Jinja2 filters to process the decoded text.

**Never print raw `debug: var=os_release_raw` in production environments.** That can dump a Base64 copy of a sensitive file. Base64 is an **encoding representation**, **not security encryption**; anyone able to read logs can decode it effortlessly.

### 3.3. Multi-Line Content and Character Encoding

Some files use character encodings other than UTF-8. The `b64decode` filter defaults to UTF-8 yet accepts an encoding parameter when the format is known, for example:

```yaml
msg: "{{ encoded_text | b64decode(encoding='utf-16-le') }}"
```

This snippet assumes `encoded_text` is Base64 of UTF-16 little-endian data. Choosing the wrong encoding can corrupt or render text unreadable. If the goal is **preserving exact binary bytes** (archives, images, binary certificates), use `fetch` instead of decoding Base64 into a string and trying to write it back via `copy.content`, as bytes-to-string conversion can corrupt binary data.

### 3.4. Memory Limits and File Size

`slurp` holds data **in memory** as Base64, inflating both transferred and processed payload sizes. Ansible documentation warns to budget at least **twice the original file size in RAM** for this operation; actual consumption also depends on implementation details, host counts, and concurrent tasks.

For small files like `/etc/os-release`, PID files, or multi-kilobyte text configs, `slurp` is convenient. For multi-gigabyte logs, VM images, backup archives, or large binaries, `slurp` is usually the wrong tool.

## 4. Collecting Files with ansible.builtin.fetch

`fetch` works much like `copy` in the **opposite direction**: the source file resides on the managed node, and a copy is saved on the control node.

### 4.1. Basic Syntax

```yaml
- name: Collect os-release file from target host
  ansible.builtin.fetch:
    src: /etc/os-release
    dest: ./collected/
```

Key parameters:

| Parameter | Required | Role |
| --- | :---: | --- |
| `src` | Yes | **File** path on the managed node; does not accept directories |
| `dest` | Yes | Save path on the **control node** |
| `flat` | No | Default `false`: preserves directory tree with hostname and source file path |
| `validate_checksum` | No | Default `true`: verifies checksums of source and destination after transfer |
| `fail_on_missing` | No | Default `true`: fails task if source file cannot be read |

If a previously collected file differs from the source, `fetch` can **overwrite the destination file** with the newer version. `validate_checksum` checks transfer integrity; it **does not replace digital signatures, immutable storage, or versioned backup systems**.

### 4.2. Default Save Path Across Multiple Hosts

Suppose inventory defines `web01` and `web02`, both having `/etc/os-release`. Task:

```yaml
- name: Fetch os-release per host without overwriting
  ansible.builtin.fetch:
    src: /etc/os-release
    dest: ./collected/
    flat: false
```

Illustrative directory layout **after a successful fetch** (assuming `./collected` resolves inside the active project directory):

```text
collected/
├── web01/
│   └── etc/
│       └── os-release
└── web02/
    └── etc/
        └── os-release
```

The host directory name derives from the **inventory hostname**, not necessarily `ansible_host`, IP address, or OS hostname. If inventory defines alias `web01` with `ansible_host: 192.0.2.11`, the folder is named `web01`.

This layout keeps one copy per host even when many machines share identical filenames. It fits collecting configs, inspecting pre- and post-deployment state, or assembling per-host evidence bundles.

### 4.3. flat: true — Simpler Layout, Easy Overwrites

With `flat: true`, `fetch` skips prepending the hostname + source path tree. If `dest` ends with `/`, the resulting filename uses the **basename of `src`**:

```yaml
- name: Fetch copy into a flat directory
  ansible.builtin.fetch:
    src: /etc/os-release
    dest: ./flat/
    flat: true
```

With both `web01` and `web02`, both tasks write to `./flat/os-release`. The later host overwrites the earlier one; under parallel execution, the winner becomes unpredictable. **Never use this configuration when collecting identically named files from multiple hosts.**

To preserve distinct host names explicitly:

```yaml
- name: Collect file into a per-host directory
  ansible.builtin.fetch:
    src: /etc/os-release
    dest: "./flat/{{ inventory_hostname }}/"
    flat: true
```

Result:

```text
flat/
├── web01/
│   └── os-release
└── web02/
    └── os-release
```

If `flat: true` and `dest` does not end with `/`, `dest` may be treated as the **exact destination file path**. In pipelines, establish clear conventions for trailing `/`, host names, and storage folders so files and directories are never confused. Never use a single static `dest` across hosts whose contents may differ.

## 5. Self-Contained Hands-On Example: Reading and Collecting the Same File

We will use `/etc/os-release`—a text file typically present on modern Linux distributions—to practice both modules without **altering the original file**.

### 5.1. Project Layout

```text
ansible-file-lab/
├── inventory.ini
├── inspect-files.yml
└── collected/         # Created when fetch saves files
```

`inventory.ini`:

```ini
[linux]
web01 ansible_host=192.0.2.11 ansible_user=deploy
web02 ansible_host=192.0.2.12 ansible_user=deploy
```

Both `192.0.2.x` addresses belong to documentation IP ranges. To run for real, substitute authorized Linux hosts with working SSH access; `/etc/os-release` must exist and be readable by the connection account.

### 5.2. Playbook inspect-files.yml

```yaml
---
- name: Read and record OS metadata from managed nodes
  hosts: linux
  gather_facts: false

  tasks:
    - name: Check that os-release is a regular file
      ansible.builtin.stat:
        path: /etc/os-release
        follow: true
      register: os_release_stat

    - name: Ensure os-release exists before reading
      ansible.builtin.assert:
        that:
          - os_release_stat.stat.exists | default(false)
          - os_release_stat.stat.isreg | default(false)
        fail_msg: "/etc/os-release does not exist or is not a regular file"

    - name: Read os-release content into variable
      ansible.builtin.slurp:
        src: /etc/os-release
      register: os_release_raw

    - name: Display only line count, not full file content
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }}:
          {{ (os_release_raw.content | b64decode).splitlines() | length }} lines

    - name: Collect copy of os-release to control node
      ansible.builtin.fetch:
        src: /etc/os-release
        dest: ./collected/
        flat: false
        validate_checksum: true
      register: os_release_fetch

    - name: Record that host file was processed
      ansible.builtin.debug:
        msg: "Collected os-release from {{ inventory_hostname }}"
```

**Notable details in this example:**

1. `stat` checks whether the file exists and is a regular file. `follow: true` helps because on some Linux systems `/etc/os-release` is a symlink, so you want to check the symlink's target.
2. `assert` fails clearly on a host if the file is unsuitable. If the file exists yet lacks read permissions, `slurp` or `fetch` can still fail afterward; `stat` does not guarantee read access.
3. `slurp` returns Base64 content; the decoded expression **counts lines** without printing full file contents.
4. `fetch` writes each host's copy into its own directory tree on the control node, needing no `become` for world-readable files.
5. `register: os_release_fetch` captures task metadata if needed, yet **the actual file copy lives on disk**, not inside `os_release_fetch.content` as with `slurp`.

Run steps:

```bash
# Check syntax before touching hosts
ansible-playbook -i inventory.ini inspect-files.yml --syntax-check

# Confirm target hosts
ansible-playbook -i inventory.ini inspect-files.yml --list-hosts

# Run against one authorized managed node
ansible-playbook -i inventory.ini inspect-files.yml --limit web01

# After verifying on one host, run across intended targets
ansible-playbook -i inventory.ini inspect-files.yml
```

On success, inspect `collected/web01/etc/os-release` and `collected/web02/etc/os-release` on the control node. Across environments or CI runners, verify the active working directory and artifact storage location beforehand; relative paths are not immutable absolute locations.

### If You Only Need to Process Data Without Saving a File

Omit the `fetch` task and keep `slurp`. For example, with a **small, trusted, readable** YAML config file, you can combine filters:

```yaml
- name: Read application YAML config from managed node
  ansible.builtin.slurp:
    src: /etc/myapp/app.yml
  register: app_config_raw
  no_log: true

- name: Verify desired configuration value
  ansible.builtin.assert:
    that:
      - (app_config_raw.content | b64decode | from_yaml).deployment_mode == 'safe'
    fail_msg: "deployment_mode does not satisfy policy"
  no_log: true
```

This excerpt assumes **`/etc/myapp/app.yml` exists** and its schema includes `deployment_mode`. If the file is missing, invalid YAML, or lacks that key, Ansible can fail. In real systems, separate file-existence and schema checks into clear tasks. `no_log: true` reduces output exposure in both tasks, though it does not replace secrets governance and access control.

## 6. When Files Do Not Exist or Cannot Be Read

Never assume every host has the same files. Handling depends on business policy.

### 6.1. Required Files

For mandatory files, **fail explicitly** rather than skipping and reporting apparent success:

```yaml
- name: Check whether mandatory audit file exists
  ansible.builtin.stat:
    path: /var/log/myapp/audit.log
  register: audit_log_stat

- name: Stop on hosts missing mandatory audit file
  ansible.builtin.assert:
    that:
      - audit_log_stat.stat.exists | default(false)
      - audit_log_stat.stat.isreg | default(false)
    fail_msg: "Missing mandatory audit file"

- name: Collect mandatory audit file
  ansible.builtin.fetch:
    src: /var/log/myapp/audit.log
    dest: "./evidence/{{ inventory_hostname }}/"
    flat: true
```

`fetch` has `fail_on_missing: true` by default, meaning unreadable or missing source files fail the task. Even so, a preceding `assert` yields a clearer message for missing files. If a file is large or actively modified during reading, also consider performance and data consistency.

### 6.2. Truly Optional Files

If some hosts do not yet run the application, a status file may legitimately be absent:

```yaml
- name: Check optional status file
  ansible.builtin.stat:
    path: /var/log/myapp/status.txt
  register: optional_status_stat

- name: Collect status file if present
  ansible.builtin.fetch:
    src: /var/log/myapp/status.txt
    dest: "./status/{{ inventory_hostname }}/"
    flat: true
  when:
    - optional_status_stat.stat.exists | default(false)
    - optional_status_stat.stat.isreg | default(false)

- name: Report when host lacks status file
  ansible.builtin.debug:
    msg: "No optional status file on {{ inventory_hostname }}"
  when: not (optional_status_stat.stat.exists | default(false))
```

When `fetch` is skipped by `when`, **no new file is created by that task**. However, old files from earlier runs **may remain** in the destination directory. Therefore, do not treat "a file exists on disk" as proof the host had a source file during the current run; maintain cleanup policies, timestamps, or per-run manifests.

Another option is `fail_on_missing: false`, yet it can mask **insufficient read permissions**. Use it only when business logic allows missing files and clear monitoring is in place.

## 7. Access Permissions, `become`, and Performance Impact

For root-only readable files, `become: true` may be necessary:

```yaml
- name: Read restricted file for internal check
  ansible.builtin.slurp:
    src: /etc/myapp/private-settings.conf
  register: private_settings
  become: true
  no_log: true
```

This only illustrates access policy; **never** print `private_settings.content` in subsequent tasks. The command requires valid sudo authorization and system-owner approval.

For `fetch`, Ansible documentation notes: when using **`become`**, fetch may internally invoke **`slurp` to retrieve content for checksum calculation**. This can roughly **double transferred data** and raise RAM usage on the target host or control node, which is especially hazardous for large files.

**Remediation:**

- Prefer reading via an account with appropriate read permissions **without `become`** when security policy allows.
- Never broaden sensitive file permissions arbitrarily just to avoid `become` on fetch.
- Account for file sizes and concurrent hosts; lower `forks` or use `serial` to cap concurrency if needed.
- For very large files or consistent snapshots, use a dedicated backup workflow and secure storage rather than relying solely on a `slurp`/`fetch` task.

Using `become` does not automatically encrypt output files on the control node. A root-readable file on a managed node can become a secret-bearing copy on the controller's disk; apply least-privilege permissions to the storage destination.

## 8. Checksums, Check Mode, and Idempotence

`fetch` verifies checksums during transfer (via `validate_checksum: true`). If the destination file already exists with identical content, Ansible can skip rewriting it; if the source changed, the destination updates. This is convenient for single-file syncing, **not a multi-version history mechanism**.

`slurp` only reads data and normally reports `changed: false`. `fetch` can report changes for **the local file on the control node** when saving a new copy. Therefore:

| Case | Actual Behavior to Understand |
| --- | --- |
| `slurp` on a small text file | Returns data in `register.content`; writes no destination copy |
| First `fetch` | Creates file copy on controller if writable |
| Subsequent `fetch`, unchanged content | Normally skips overwriting content |
| Subsequent `fetch`, changed content | May update/overwrite copy at same `dest` |
| `fetch` under `--check` | Supports check mode, yet only for behavior assessment; do not assume file was saved |
| `--diff` | May expose sensitive data or content changes depending on module/callback; never use indiscriminately with secrets |

Current documentation for both modules describes `check_mode` support; `slurp` provides no content diff, whereas `fetch` has specific diff support. Consult `ansible-doc` for your exact version and practice in an authorized environment. Never treat a passing `--check` run as proof that files were collected as artifacts.

For investigating changes over time rather than overwriting a fixed path, organize directories **per collection run** (such as CI build IDs) or store artifacts in versioned systems with retention policies. Avoid injecting unstable timestamps into variables when the goal is idempotent execution against the same snapshot.

## 9. Common Errors and Isolation Steps

| Symptom | Possible Cause | Check or Fix |
| --- | --- | --- |
| `slurp` returns unreadable string | Content is Base64, not plain text | For text files, apply `content \| b64decode` |
| `'dict object' has no attribute 'content'` | Used `register` from `fetch`, or task was skipped/failed | Confirm module and result keys; do not assume `fetch` has `content` |
| `slurp` runs out of memory on large file | Base64 encoding and in-memory buffering inflate RAM | Prefer `fetch` or dedicated backup; limit concurrency |
| `fetch` reports missing file/unreadable | Wrong `src`, deleted file, insufficient permissions, or filesystem change | Run `stat`; verify permissions and `become` policy |
| `fetch` reports source is a directory | Both modules require a **file**, not a directory | Collect individual files or use an appropriate directory backup flow |
| Two hosts with same filename overwrite each other | Used `flat: true` with shared `dest` | Use `flat: false` or separate `dest` per `inventory_hostname` |
| File exists on control node yet wasn't updated | `fetch` task skipped or failed; stale copy remained | Inspect run results, timestamps/manifests, and old-artifact cleanup |
| Binary file corrupted after reading | Used `b64decode` to create text string then wrote as text | Use `fetch` to preserve exact bytes for binary copies |
| `fetch` with `become` consumes high bandwidth/RAM | Checksum flow may read via `slurp` additionally | Avoid `become` if permitted; lower concurrency and pick right transfer method |
| Internal file or secret leaked | `debug` printed Base64, `--diff`/CI logged content, or destination file unprotected | Never print secrets; use `no_log` and lock down controller storage permissions |
| Unexpected `dest` path | Misunderstood `flat`, trailing `/`, working directory, or host alias | Check `--list-hosts`, use absolute paths or explicit folder layouts |

### Recommended Debugging Sequence

1. **Source:** does the file truly exist on the managed node?
2. **Type:** is it a regular file, symlink, directory, or special object?
3. **Permissions:** does the connection account have read access? Is `become` needed and authorized?
4. **Goal:** do you need **content in a variable** or **a file saved on the controller**?
5. **Size:** do file sizes and concurrent host counts fit available RAM and bandwidth?
6. **Destination path:** does `fetch` build distinct per-host paths, or are hosts overwriting one file?
7. **Security:** are file contents, `register` variables, and artifacts stored and shared per policy?

## 10. Combining with Inventory, Playbooks, and Operations

Across many hosts, patterns like `hosts: web`, `hosts: database`, or `--limit web_prod` constrain the collection scope. Before collecting, confirm target hosts with:

```bash
ansible-playbook -i inventory.ini inspect-files.yml --list-hosts
ansible-playbook -i inventory.ini inspect-files.yml --syntax-check
```

When config paths vary by environment, store the source path in inventory or `group_vars`:

```yaml
- name: Collect host application configuration file
  ansible.builtin.fetch:
    src: "{{ app_config_path }}"
    dest: "./evidence/{{ inventory_hostname }}/"
    flat: true
  when: app_config_path is defined
```

This assumes `app_config_path` is a **controlled source file path** on the host with read permissions. Never allow untrusted inputs to choose sensitive file paths for collection. For audit evidence, track **who collected it, from which host, in which run, with which checksum, and under what permissions**. A copy on the control node does not mean the application's config was validated.

To **push** a file back onto a managed node, that goes in the opposite direction and requires modules like `copy` or `template` with proper validation, checks, and rollout policy. `fetch` does not automatically turn collected files into a safe rollback step.

## 11. Criteria-Based Practice Exercises

Practice on a control node with Ansible and at least one authorized Linux managed node. Read/collection exercises must comply with your environment's data-handling policies.

1. **Reading with slurp:** use `/etc/os-release`, register `os_release_raw`, identify `content`, `encoding`, `source`, and decode text with `b64decode`.
2. **Reducing log leakage:** replace printing full content with a message showing only line count or a single non-sensitive field.
3. **Collecting with fetch:** save the same file to `./collected/` from two hosts and explain why hostname and source path are appended to the folder tree.
4. **Verifying flat:** use `flat: true` with `dest: "./flat/{{ inventory_hostname }}/"` so two hosts do not overwrite each other. Explain what happens if both write to `./flat/`.
5. **Optional files:** use `stat` and `when` to fetch `/var/log/myapp/status.txt` only if present, logging a clear message when absent.
6. **Mandatory files:** use `assert` so the play fails if `/etc/os-release` is missing; distinguish missing-file errors from read-permission failures.
7. **Performance:** compare a small text file against a large log file, choose `slurp` or `fetch`, and explain RAM overhead, Base64 expansion, and `become` impact.
8. **Security:** suppose the target file contains a token. Design storage location, permissions, `no_log`, host scope, and retention policy without printing the token to logs.

**Completion criteria:** you choose the right transfer direction, use `slurp` to decode text in registered variables, use `fetch` to collect per-host files without collisions, handle missing files deliberately, and articulate RAM, permission, and data-protection limits.

## 12. Official References

- [Ansible — ansible.builtin.slurp module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/slurp_module.html): `src` parameter, `content`/`encoding`/`source` outputs, Windows support, and memory notes.
- [Ansible — ansible.builtin.fetch module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/fetch_module.html): `dest`, `flat`, `validate_checksum`, `fail_on_missing`, and `become` performance.
- [Ansible — ansible.builtin.b64decode filter](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/b64decode_filter.html): decoding Base64 text and limits for binary data.
- [Ansible — ansible.builtin.stat module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html): checking existence, `isreg`, and symlink handling.
- [Ansible — Using variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html): `register`, task results, and per-host variable access.
- [Ansible — Check and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): limits and change simulation before execution.
