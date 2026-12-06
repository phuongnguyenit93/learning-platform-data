# Managing Archives with `archive` or `unarchive` by Collection Source

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **creating archives** with `community.general.archive` from **extracting archives** with `ansible.builtin.unarchive`, and identify which module belongs to `ansible-core` versus an additional collection.
- Select the proper source and destination on the **control node** or **managed node**, particularly understanding how `remote_src` behaves during extraction.
- Distinguish multi-file archives like `.tar.gz`, `.tar.xz`, and `.zip` from single-file compression formats like `.gz`, avoiding passing incompatible formats to `unarchive`.
- Write a playbook that creates, verifies, and extracts an archive while preserving source data and distinguishing predicted changes from real runs.
- Manage collections, OS dependencies, file permissions, paths, checksums, and archive-handling policies across multi-host deployments.
- Diagnose errors involving missing collections, missing extraction utilities, wrong `src`/`dest`, wrong permissions, `creates`, or compression formats.

## 1. Two Directions of Archive Management

In infrastructure administration, an **archive** is a single file bundling multiple files/directories along with structure and metadata. **Compression** reduces data size; the two concepts may be combined or separate.

For example, you may need to package an application config directory, ship a tested artifact to target hosts, or unpack a software release. In Ansible, two similarly named operations come from two different sources:

| Task | FQCN to Use | Provider | Primary Behavior |
| --- | --- | --- | --- |
| Create an archive from files/directories | `community.general.archive` | `community.general` collection | Reads `path` and writes archive at `dest` on the **host executing the module** |
| Extract an existing archive | `ansible.builtin.unarchive` | `ansible-core`, built-in `ansible.builtin` collection | Can transfer archive from controller then extract on managed node, or extract an archive already present there |
| Download artifact over HTTP(S) before extracting | `ansible.builtin.get_url` | `ansible-core` | Downloads to target host, optionally verifies checksum, then handed to `unarchive` |
| Transfer an archive file from managed node to controller | `ansible.builtin.fetch` | `ansible-core` | Pulls archive from target host to control machine for central storage |

An FQCN (*Fully Qualified Collection Name*) has the form `namespace.collection.module`. Writing the full name helps readers identify module origin and avoids name collisions with short names in other collections.

```text
                 Project repository / source
                             |
                             v
                    Managed node A
                  /srv/app/config/
                             |
                community.general.archive
                             v
                  /var/backups/app.tar.gz
                             |
                 optionally fetched to controller
                             |
                or transferred via artifact store
                             |
                             v
                    Managed node B
                  /tmp/app.tar.gz
                             |
                 ansible.builtin.unarchive
                             v
                  /opt/app/ (pre-created directory)
```

**Note:** the diagram illustrates a workflow you can design—it does not mean `archive` automatically transfers artifacts from host A to host B. The `archive` module creates packages **on the host running the task**; moving them to another host requires a separate transfer/storage step.

## 2. Identifying Modules by Collection and Version

### 2.1. Why Can `archive` Report Not Found?

`ansible.builtin.unarchive` belongs to `ansible-core` and is included in installations built on that core. By contrast, `community.general.archive` **is not bundled inside `ansible-core`**; it lives in the `community.general` collection and may accompany the community `ansible` package.

A host with `ansible-core` installed without extra collections can run `unarchive` yet fail to find `archive`.

Check from the exact environment that will run the playbook:

```bash
ansible --version
ansible-galaxy collection list
ansible-doc -t module ansible.builtin.unarchive
ansible-doc -t module community.general.archive
```

If the last `ansible-doc` command cannot find the module, first check whether the collection is installed **in the execution environment**:

```bash
ansible-galaxy collection install community.general
ansible-galaxy collection list community.general
ansible-doc -t module community.general.archive
```

The `community.general` version must be compatible with your installed `ansible-core` version. Never infer compatibility solely from the collection name or documentation appearance. For example, the `community.general` 14.x branch requires a compatible `ansible-core` per collection metadata; review release notes for the chosen version.

### 2.2. Declaring Dependencies in the Project

Instead of only installing collections on a laptop, declare them in `requirements.yml`:

```yaml
---
collections:
  - name: community.general
    version: "14.0.1"
```

This is **an illustrative pinned version**, not a mandatory requirement for every project. Pick a tested release compatible with your environment's `ansible-core`.

Install:

```bash
ansible-galaxy collection install -r requirements.yml
```

In CI/CD and Ansible Automation Platform, collections and related libraries must exist inside the **execution environment** running the job. Installing a collection on a developer workstation does not install it inside an Automation Controller container.

### 2.3. Choosing Modules by Operating System

The hands-on exercises target Linux/Unix hosts over SSH or `localhost`; `ansible.builtin.unarchive` targets POSIX-compatible destinations. On Windows, evaluate appropriate Windows modules such as `community.windows.win_unzip` and Windows collections/dependencies rather than assuming Linux packages work identically.

| Scenario | Suitable Choice |
| --- | --- |
| Package logs/config files directly on a Linux server | `community.general.archive` |
| Extract `.tar.gz` or `.zip` on a Linux server | `ansible.builtin.unarchive` |
| Package on controller first, then extract on many Linux hosts | Create archive on controller; default `unarchive` transfers from controller to each host |
| Artifact already on server or downloaded with `get_url` | `unarchive` with `remote_src: true` |
| Windows with ZIP files | Use a Windows-specific extraction module such as `community.windows.win_unzip` |

## 3. Distinguishing Archives from Compression

File extensions alone do not always reveal internal structure. Note the differences:

| Format | Nature | Can Contain Multiple Files? | Directly Usable with `unarchive`? |
| --- | --- | --- | --- |
| `.tar` | Uncompressed archive | Yes | Yes, with suitable `tar` utility |
| `.tar.gz` / `.tgz` | Gzip-compressed tar archive | Yes | Yes |
| `.tar.bz2` | Bzip2-compressed tar archive | Yes | Yes |
| `.tar.xz` | Xz-compressed tar archive | Yes | Yes |
| `.tar.zst` | Zstd-compressed tar archive | Yes | Yes if versions and tools support it |
| `.zip` | ZIP archive, optionally compressing individual entries | Yes | Yes if suitable ZIP utilities exist |
| `.gz` holding a single data stream | Gzip compression **without archive structure** | Normally single file only | **No** |
| `.xz` / `.bz2` compressing a single file | Compressed file without tar archive | Normally single file only | **No** |

`unarchive` extracts **archives**, not arbitrary compressed single-stream files. If you intend to pass a single file compressed by `community.general.archive` to `unarchive`, ensure the output actually contains an archive structure, for instance using `force_archive: true`.

Example creating a compressed-only file vs. a single-file archive:

```yaml
# Compresses only a single file's data stream; NOT a tar archive
- name: Compress a single file into gzip
  community.general.archive:
    path: /tmp/example/config.ini
    dest: /tmp/example/config.ini.gz
    format: gz

# Creates a tar.gz archive, even with only one file
- name: Create a tar.gz archive with one file
  community.general.archive:
    path: /tmp/example/config.ini
    dest: /tmp/example/config.tar.gz
    format: gz
    force_archive: true
```

Both tasks illustrate syntax only; input paths and destination directories must already exist. In practice, verify output archives using archive inspection utilities or appropriate checks.

## 4. Creating Packages with `community.general.archive`

### 4.1. Commonly Used Parameters

| Parameter | Meaning | Notes |
| --- | --- | --- |
| `path` | File path, directory, glob, or list of paths to package on target host | Required; must exist and be readable |
| `dest` | Archive file path created on the module execution host | **Parent directory of `dest` must exist**; module does not create full directory trees |
| `format` | Archive/compression format, e.g., `gz`, `zip`, `bz2`, `xz`, `tar`, `zstd` | Support and dependencies vary by collection version |
| `exclude_path` | Excludes sources when expanding `path` or globs | Distinct from `exclusion_patterns` |
| `exclusion_patterns` | Excludes files/directories inside selected sources | Used to skip temp files, caches, or unneeded data |
| `remove` | Deletes source files/directories **after adding to archive** | Default `false`; risks data loss if enabled |
| `force_archive` | Forces archive creation when `path` is a single file | Important if extracting later with `unarchive` |
| `owner`, `group`, `mode` | Ownership and permissions of the archive file | Use quoted mode strings such as `"0640"` |

Both `path` and `dest` reside on the **managed host** during normal task execution. `archive` does not automatically send artifacts back to the control node. With `delegate_to: localhost`, it runs on the delegated host, so verify paths relative to that execution host.

### 4.2. Example Archiving a Config Directory

Suppose the target host already has `/etc/example-app` and `/var/backups/example-app`:

```yaml
- name: Back up the application configuration
  community.general.archive:
    path: /etc/example-app
    dest: /var/backups/example-app/config.tar.gz
    format: gz
    mode: "0640"
```

This task compresses `/etc/example-app` into `config.tar.gz` on the **same host**. It may need `become: true` if the connection user cannot read the config data or write to the backup path.

When archiving across multiple hosts, each host gets its own archive at that path on its **own filesystem**. No single combined archive is automatically created on the controller.

### 4.3. Using `zip` and Excluding Unwanted Files

```yaml
- name: Create a ZIP package without temporary files
  community.general.archive:
    path: /srv/example-app/config
    dest: /var/backups/example-app/config.zip
    format: zip
    exclusion_patterns:
      - "*.tmp"
      - "*.bak"
    mode: "0640"
```

`exclude_path` excludes source paths during `path` expansion; `exclusion_patterns` excludes files/directories within the selected sources. Consult module documentation and inspect archive member lists, especially with complex globs.

### 4.4. Caution Regarding `remove: true`

The following example **deletes source data** after adding it to the archive:

```yaml
# Use only after verifying storage and recovery procedures
- name: Move archived logs into an archive
  community.general.archive:
    path: /var/log/example-app/rotated
    dest: /var/backups/example-app/rotated.tar.gz
    format: gz
    remove: true
```

This illustrates the parameter, **not a recommended practice when learning on live machines**. Enable it only after verifying archive completeness, safe storage, and recoverability; for most operational tasks, keep the default `remove: false`.

### 4.5. Check Mode and Artifact Reproducibility

Per module documentation, `community.general.archive` supports `check_mode`; `changed` reported in check mode is **predictive**, meaning no archive is actually built. The module lacks full diff mode for compressed contents.

Note also that two archives created from identical content are **not guaranteed to be byte-for-byte identical**: metadata such as timestamps, owners, permissions, and member order can alter the output. Therefore, never assume checksums of two archive files prove whether logical contents changed. If workflows require byte-for-byte reproducible artifacts, engineer a packaging pipeline that normalizes metadata and ordering.

## 5. Extracting Archives with `ansible.builtin.unarchive`

### 5.1. Key Parameters

| Parameter | Meaning | Points to Note |
| --- | --- | --- |
| `src` | Source archive path | Defaults to a file on the controller unless `remote_src` is enabled |
| `dest` | Target extraction directory on managed node | **Directory must exist beforehand** when running `unarchive` |
| `remote_src` | `false`: transfer from controller; `true`: use archive already on managed node | Crucial when files were pre-downloaded on the server |
| `creates` | Skips extraction if this absolute path already exists | Path must lie **under `dest`**; does not track updated archive contents |
| `list_files` | Returns member file list from archive when supported | Helpful for verifying packages and extracted paths |
| `exclude` / `include` | Selectively omit or include archive entries | Cannot be used simultaneously |
| `keep_newer` | Keeps existing destination files newer than archive entries | Understand convergence impact during updates |
| `owner` / `group` / `mode` | Sets file metadata per module capabilities | Review permissions and metadata preserved inside archive |
| `extra_opts` | Passes extra flags to the extraction tool | Depends on archive type and underlying binary |

Avoid `copy: false` on `unarchive` in new playbooks; the `copy` parameter has been superseded by `remote_src`.

### 5.2. Archive Located on the Control Node

Suppose the project contains `files/release.tar.gz` and the target host has `/opt/example-app`:

```yaml
- name: Ensure extraction directory exists
  ansible.builtin.file:
    path: /opt/example-app
    state: directory
    mode: "0755"
  become: true

- name: Transfer and extract an archive from the controller
  ansible.builtin.unarchive:
    src: files/release.tar.gz
    dest: /opt/example-app
    remote_src: false
  become: true
```

With `remote_src: false` (default), Ansible reads the archive on the controller, transfers it to the target host, and extracts it. `src` follows playbook/role file-lookup paths; if missing, check how Ansible searches `files/` directories and active search paths.

When deploying the same package to 50 machines, Ansible handles transferring and extracting on each targeted host. That contrasts sharply with `archive`, which builds a file only on the host running the task.

### 5.3. Archive Already Present on the Managed Node

Suppose you downloaded an archive to `/var/cache/example-app/release.tar.gz` on each server:

```yaml
- name: Extract an archive already on the managed node
  ansible.builtin.unarchive:
    src: /var/cache/example-app/release.tar.gz
    dest: /opt/example-app
    remote_src: true
  become: true
```

Here `remote_src: true` tells Ansible to **read the source file on the managed node**. Forgetting this option causes Ansible to search for that path on the controller and fail with `Could not find or access`.

### 5.4. Downloading Artifacts with Checksum Verification Before Extracting

When artifacts come from a release server, separate the **download and verification step** from extraction:

```yaml
- name: Download a verified application archive
  ansible.builtin.get_url:
    url: "https://artifacts.example.internal/releases/app-1.2.3.tar.gz"
    dest: /var/cache/example-app/app-1.2.3.tar.gz
    checksum: "sha256:{{ release_sha256 }}"
    mode: "0640"

- name: Unpack the verified application archive
  ansible.builtin.unarchive:
    src: /var/cache/example-app/app-1.2.3.tar.gz
    dest: /opt/example-app/releases/1.2.3
    remote_src: true
```

This example assumes destination directories already exist, the URL points to real organizational infrastructure, and `release_sha256` is a trusted hash from an independent release channel. The URL is illustrative only, not a runnable endpoint.

`unarchive` can fetch URLs directly when `remote_src: true` in some cases, yet separating `get_url` gives explicit control over checksums, retries, and download conditions. Never disable TLS verification to bypass certificate errors without understanding the root cause.

### 5.5. `creates` and Versioned Release Strategies

To skip extraction if expected output already exists:

```yaml
- name: Extract a specific release only once
  ansible.builtin.unarchive:
    src: /var/cache/example-app/app-1.2.3.tar.gz
    dest: /opt/example-app/releases/1.2.3
    remote_src: true
    creates: /opt/example-app/releases/1.2.3/bin/example-app
```

The `creates` parameter requires an **absolute path inside `dest`**, typically a file created by the archive itself. If that file exists, the module skips extraction regardless of whether the source archive's content changed.

Consequently, `creates` is neither a checksum check nor a full-content check. If a new artifact reuses an old marker path, the playbook may skip the update. A more controllable design uses **versioned release directories**, verifying artifacts before switching a symlink/current release after deployment and testing succeed.

## 6. OS and Tooling Dependencies During Extraction

Unlike metadata-only modules, extraction can require **OS utilities** on the target host. The `ansible.builtin.unarchive` documentation lists tools such as `gtar`/`unzip`, `zipinfo`, and `zstd` depending on archive type.

| Input Package | Typical Dependency on Managed Node | What to Check |
| --- | --- | --- |
| `.tar` / `.tar.gz` / `.tar.xz` / `.tar.bz2` | GNU tar or compatible tar required by module | Handles compression type and file permissions properly |
| `.zip` | `unzip` and archive inspection tool like `zipinfo` | Whether tools are present on minimal images |
| `.tar.zst` | `zstd` and compatible tar tool | Module version and tool zstd support |
| `community.general.archive` with `format: zstd` | Python `zstandard` library on host running module | Check compatibility with active collection version |

`community.general.archive` creates archives using Python libraries like `tarfile`, `zipfile`, and corresponding codecs. Newer versions support `zstd`, though version constraints and dependencies must be verified before choosing that format.

Example manual checks on Linux:

```bash
command -v tar
command -v unzip
command -v zipinfo
command -v zstd
```

These are manual checks; a machine does not need all four tools if it only uses one format. On minimal images or execution environments, declare dependencies explicitly. Never assume installing `community.general` installs every OS binary required by `unarchive`.

## 7. Hands-On: Archiving and Extracting on `localhost`

This exercise uses `/tmp/ansible-archive-learning` on **Linux/macOS** with Python, Ansible, and a compatible `community.general` collection installed. Run only in a practice environment and verify that path holds no data you need to keep.

Steps:

1. Create two text files in a source directory.
2. Use `community.general.archive` to create a `.tar.gz` file in a separate package directory.
3. Confirm the archive file exists and is non-empty.
4. Use `ansible.builtin.unarchive` to extract into a pre-created destination directory.
5. Use `ansible.builtin.find` to verify restored files and inspect results from each module.

### 7.1. Preparation

If `ansible-core` is installed, install the collection in a compatible version:

```bash
ansible-galaxy collection install community.general
ansible-doc -t module community.general.archive
ansible-doc -t module ansible.builtin.unarchive
```

Create `archive-demo.yml` as follows.

### 7.2. Complete Playbook

```yaml
---
- name: Practice archiving and extracting on localhost
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    root_dir: /tmp/ansible-archive-learning
    source_dir: /tmp/ansible-archive-learning/source
    package_dir: /tmp/ansible-archive-learning/packages
    restore_dir: /tmp/ansible-archive-learning/restored
    archive_file: /tmp/ansible-archive-learning/packages/demo.tar.gz

  tasks:
    - name: Prepare directories for the exercise
      ansible.builtin.file:
        path: "{{ item }}"
        state: directory
        mode: "0755"
      loop:
        - "{{ source_dir }}"
        - "{{ package_dir }}"
        - "{{ restore_dir }}"

    - name: Create a sample configuration file
      ansible.builtin.copy:
        dest: "{{ source_dir }}/app.conf"
        content: |
          server_name=demo
          listen_port=8080
        mode: "0644"

    - name: Create another sample text file
      ansible.builtin.copy:
        dest: "{{ source_dir }}/README.txt"
        content: |
          This directory is a safe Ansible archive demonstration.
        mode: "0644"

    - name: Create a compressed archive on this host
      community.general.archive:
        path: "{{ source_dir }}"
        dest: "{{ archive_file }}"
        format: gz
        mode: "0640"
        remove: false
      register: archive_result

    - name: Check the generated archive file
      ansible.builtin.stat:
        path: "{{ archive_file }}"
      register: package_stat

    - name: Ensure the generated archive is not empty
      ansible.builtin.assert:
        that:
          - "package_stat.stat.exists"
          - "package_stat.stat.isreg"
          - "package_stat.stat.size > 0"
        fail_msg: "The archive file is missing or empty."

    - name: Extract an archive already on localhost
      ansible.builtin.unarchive:
        src: "{{ archive_file }}"
        dest: "{{ restore_dir }}"
        remote_src: true
        list_files: true
      register: extract_result

    - name: Find restored sample files recursively
      ansible.builtin.find:
        paths: "{{ restore_dir }}"
        patterns:
          - app.conf
          - README.txt
        file_type: file
        recurse: true
      register: restored_files

    - name: Ensure both sample files are present
      ansible.builtin.assert:
        that:
          - "restored_files.matched == 2"
        fail_msg: "Expected to find app.conf and README.txt after extraction."

    - name: Print the resulting archive and extraction details
      ansible.builtin.debug:
        msg:
          - "archive={{ archive_file }}"
          - "source_changed={{ archive_result.changed }}"
          - "extract_changed={{ extract_result.changed }}"
          - "restored_count={{ restored_files.matched }}"
          - "archive_members={{ extract_result.files | default([]) }}"
```

Because `community.general.archive` can preserve the root directory path inside the archive structure, the exercise uses `find` with `recurse: true` instead of assuming every archive unpacks the two files directly at the top level of `restore_dir`. Inspect `extract_result.files` to see the member names returned by the module.

### 7.3. Pre-Run Checks

```bash
ansible-playbook -i 'localhost,' archive-demo.yml --syntax-check
ansible-playbook -i 'localhost,' archive-demo.yml --list-hosts
ansible-playbook -i 'localhost,' archive-demo.yml --check --diff
```

`--syntax-check` verifies basic playbook structure; it does not replace checking read permissions, extraction tools, or archive contents. `--check --diff` previews changes **on supporting modules**.

Specifically, `ansible.builtin.unarchive` supports check mode **only partially**; for gzip-compressed tar archives, change prediction is limited and tasks may be skipped. Downstream tasks reading files created earlier may also fail or lack data in check mode on a fresh environment. Therefore, **do not require the entire exercise playbook to pass in check mode** before the archive and destination directory exist.

### 7.4. Real Run and Observation

```bash
ansible-playbook -i 'localhost,' archive-demo.yml
```

On the first run, Ansible creates the two source files, builds the archive, and extracts into the restore directory. If dependencies are met, the final task prints the archive path, `changed` flags, and verified file count.

Rerun:

```bash
ansible-playbook -i 'localhost,' archive-demo.yml
```

Observe `changed` per module. `file` and `copy` typically report `ok` once state matches, whereas `archive`/`unarchive` behavior depends on content, metadata, comparison capabilities, and module versions. **Do not demand `changed=0` across the entire run to prove syntax correctness.** For production, incorporate release versioning, checksums, and version-based idempotency strategies.

### 7.5. Inspecting Archive Structure with OS Utilities

On a lab host with GNU tar, inspect the package without extracting:

```bash
tar -tzf /tmp/ansible-archive-learning/packages/demo.tar.gz
```

Output shows the member names inside the archive and the preserved directory depth. This is helpful when writing `creates` or verifying restored paths. Since this exercise's archive is built from two known files, practicing is safer than unpacking an unverified download.

## 8. Combining with `fetch` for Centralized Archive Storage

A common scenario: each server creates its own log/config archive, and operations wants copies collected on the control node.

```yaml
- name: Archive configuration on each server
  community.general.archive:
    path: /etc/example-app
    dest: /var/tmp/example-app-config.tar.gz
    format: gz
    mode: "0640"
  become: true

- name: Fetch each archive to the controller
  ansible.builtin.fetch:
    src: /var/tmp/example-app-config.tar.gz
    dest: ./backups/
    flat: false
  become: true
```

This assumes the paths exist, the runner holds sufficient permissions, and `./backups/` is a protected storage location. With `flat: false`, `fetch` separates output paths per host to prevent machines from overwriting one another. Never use a single fixed filename on the controller for all hosts without an identification scheme.

Real backup workflows also require retention policies, encryption in transit/at rest, restricted read permissions, checksums, and **restoration testing**. Creating an archive does not automatically prove all needed data was backed up or can be restored.

## 9. Protecting File Permissions and Archive Sources

Archives may contain config files, private keys, tokens, or sensitive logs. Before creating or extracting one, clarify:

- Does the archive contain secrets? If so, choose secure storage, encryption, and access policies; keep contents out of Git and logs.
- Who owns the archive file and extraction directory? Set quoted `mode`, `owner`/`group`, and `become` purposefully.
- Where did the archive originate? Prefer artifacts with verified checksums/signatures from trusted release channels.
- Do member paths contain absolute paths, `..`, symlinks, or links to sensitive locations? Inspect contents before extracting untrusted packages.
- Could compressed or uncompressed sizes exhaust disk space? Never look solely at compressed file size, as archives can expand dramatically.

In particular, **never extract an untrusted archive as root** into system directories. Extraction can create or overwrite numerous files, preserving metadata, symlinks, or structures an operator did not anticipate. Inspect archives first and use trusted sources only.

In Ansible, `become: true` escalates privileges on the managed node; it does not authenticate artifact sources. If an artifact store requires passwords/tokens, use Vault or a credential store with `no_log` on appropriate tasks, keeping secrets out of URLs and debug output.

## 10. Reading Output and Troubleshooting Common Errors

| Error / Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `couldn't resolve module/action 'community.general.archive'` | `community.general` not installed, wrong version, or runtime uses wrong collection path | Check `ansible-galaxy collection list`, `ansible-doc`, and active EE |
| `unarchive` works while `archive` fails | `unarchive` is in core; `archive` is in an external collection | Install compatible collection; use FQCN |
| `archive` cannot create `dest` | Parent directory missing, lack write access, or invalid path | Create directory with `file` first; check `become`/permissions |
| `unarchive` cannot find `src` | Confused controller source with managed node source | Set `remote_src` to match context; check file with `stat` |
| `unarchive` reports `dest` directory does not exist | Module does not create base extraction directory | Create `dest` with `ansible.builtin.file` beforehand |
| Module rejects single-file `.gz` | File is compressed without an archive container | Build a real `tar.gz` with `force_archive: true`, or use appropriate decompression tool |
| Cannot extract `.zip` | Missing `unzip`/`zipinfo` or corrupt archive | Check utilities on target host and archive structure |
| Cannot process `.tar.zst` | Missing `zstd`, Python dependency, or unsupported version | Check tools on extraction host, libraries on creation host, and collection version |
| `--check` fails to predict extraction results | `unarchive` supports check mode only partially | Check module docs; test in isolated environment before rollout |
| `creates` causes task to always stay `skipped` despite updated archive | Marker path already exists | Use versioned release paths or an alternative check strategy |
| Files do not appear directly at top level of `dest` | Archive includes a root folder or nested directories | Inspect member list, search recursively, adjust package structure |
| Package created yet unseen on controller | `archive` writes on execution host | Use `fetch` or configure shared artifact storage |
| Archive checksum differs despite identical source data | Unstable archive metadata or member ordering | Standardize packaging pipeline if reproducible builds are needed |
| Archive overwrote unexpected files | Package contents, extraction path, or overly broad permissions | Inspect members before extracting; extract into isolated release dirs |

Logical troubleshooting sequence:

1. **Identify where the module runs:** control node, managed node, or `delegate_to` host.
2. **Verify FQCN and collection:** run `ansible-doc` and `ansible-galaxy collection list` in the same execution environment.
3. **Verify source and destination:** `stat` on source file, `file` for parent/destination directories, check permissions.
4. **Inspect archive structure:** distinguish tar/zip from single-file compression; list entries with appropriate tools.
5. **Verify OS dependencies and metadata:** tar/unzip/zipinfo/zstd, Python libraries, owner/group/mode.
6. **Test extraction in an isolated directory:** inspect per-task output before rolling out to production groups.

For verbose diagnostics, use `-vvv`. Never paste secrets or sensitive internal info into shared logs.

## 11. Designing Consistent Multi-Host Archive Management

An infrastructure release pipeline may both build and extract archives, yet should separate three phases:

| Phase | Activity | Key Checks |
| --- | --- | --- |
| **Build/package** | Create archive from approved source | Collection version, member list, permissions, checksum |
| **Distribute** | Deliver artifact to hosts or artifact store | Trusted source, integrity, credentials, bandwidth |
| **Extract/activate** | Unpack into release directory then activate | Target paths, OS dependencies, version, rollback, service health |

Across many hosts, you should:

- Store playbooks, roles, `requirements.yml`, and release config in Git; pin versions and use tested execution environments.
- Use versioned package and directory names for clear deployment audit trails; avoid `creates` pointing permanently to one shared marker across releases.
- Verify inventory and host patterns before running, then use `--limit`/`serial` or staging environments for phased rollouts.
- Preview changes with `--check --diff` within module support limits, and test actual extraction in an isolated environment.
- Separate extraction from service activation: restart or switch the `current` release symlink only after verifying contents and application health.
- Review per-host results in `PLAY RECAP`; recognize that archive/unarchive are not atomic transactions with automatic rollback.

In multi-team environments, Ansible Automation Platform can manage credentials, inventories, job templates, and execution history while playbooks rely on the same modules and collections. What matters is that the **job runtime/collections and target OS dependencies match the artifact**.

## 12. Exercises and Self-Check Questions

### Exercise 1: Choose the Right Module

Match each scenario with the suitable approach:

| Requirement | Solution |
| --- | --- |
| Compress `/etc/example-app` on each Linux server | `community.general.archive` |
| Extract a ZIP file already in `/tmp` on the server | `ansible.builtin.unarchive` with `remote_src: true` |
| Extract `files/app.tar.gz` from controller onto server | `ansible.builtin.unarchive` with `remote_src: false` |
| Download `tar.gz` from artifact store, verify hash, then extract | `get_url` with `checksum` then `unarchive remote_src: true` |
| Transfer an archive built on each host back to controller | `ansible.builtin.fetch` |

### Exercise 2: Identify the Configuration Mistake

Read the following snippet:

```yaml
- name: Extract a remote package
  ansible.builtin.unarchive:
    src: /var/cache/app.tar.gz
    dest: /opt/example-app
```

Suppose the package file exists only on the managed node. Identify two things to fix/verify.

**Answer:** add `remote_src: true`; ensure `/opt/example-app` already exists with appropriate write permissions. Also verify `app.tar.gz` is genuinely a valid archive and required extraction tools exist.

### Exercise 3: Compare Two File Types

Consider two files created from a single config file:

1. `config.ini.gz` created by ordinary gzip compression.
2. `config.tar.gz` created with `force_archive: true`.

**Question:** which file can be passed directly to `ansible.builtin.unarchive`?

**Answer:** the second file, provided it genuinely contains a tar archive. The `.gz` file holds only a compressed stream, not an archive format.

### Exercise 4: Practice Idempotence

Run `archive-demo.yml` twice and compare `archive_result.changed`, `extract_result.changed`, and `restored_files.matched`. Explain why the archive may show metadata differences even when the two source text files did not change. Then modify `app.conf`, rerun, and observe which modules report changes.

To experiment with `creates`, first list archive members and pick an **exact path inside `restore_dir`** produced by extraction. Observe how that marker causes subsequent runs to skip extraction even if the source archive changes.

### Short-Answer Questions

**1. Why can a host with `ansible-core` run `unarchive` yet fail to run `archive`?**  
Because `ansible.builtin.unarchive` is in core, whereas `community.general.archive` belongs to an external collection.

**2. Does `community.general.archive` automatically transfer archives back to the controller?**  
No. It operates with source and destination on the execution host; a separate `fetch` or artifact-transfer step is required.

**3. What does `remote_src: true` mean in `unarchive`?**  
The source archive already exists on the managed node; Ansible does not pull it from the controller by default.

**4. Does `creates` inspect whether the archive contains newer content?**  
No. It checks only for the existence of a path under `dest` to decide whether to skip.

**5. Why does `unarchive --check` sometimes not predict changes for `.tar.gz`?**  
Because `unarchive`'s check mode is only partially supported, with particular limitations for gzipped tar archives.

**6. Does successful extraction mean the system is recovered or the application works properly?**  
No. Verify files, permissions, configs, integrity, and application health after extraction.

**7. Should `remove: true` be enabled when first learning `archive`?**  
No. It deletes sources after packaging; use it only in thoroughly tested workflows.

**8. Should an unverified archive be extracted as root?**  
No. Verify source, checksum, and member paths before executing with elevated privileges.

## Official Documentation

- [community.general.archive module — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/collections/community/general/archive_module.html): module source, `path`, `dest`, `format`, `remove`, `force_archive`, and check mode capabilities.
- [ansible.builtin.unarchive module — Ansible Community Documentation](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/unarchive_module.html): `remote_src`, `creates`, `list_files`, supported formats, and extraction caveats.
- [Using Ansible collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/index.html): organizing and using content from collections.
- [Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html): `ansible-galaxy`, `requirements.yml`, and dependency management.
- [ansible.builtin.get_url module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/get_url_module.html): downloading artifacts and verifying checksums.
- [ansible.builtin.fetch module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/fetch_module.html): transferring files from managed nodes back to the controller.
- [Using check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): predicting changes and per-module check mode limits.
