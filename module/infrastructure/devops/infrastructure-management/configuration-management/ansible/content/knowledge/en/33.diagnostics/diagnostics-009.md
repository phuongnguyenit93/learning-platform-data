# Fixing Collection, FQCN, and Search Path Errors in Ansible

An Ansible playbook can run cleanly on a laptop yet fail in CI or AWX/Automation Controller with `couldn't resolve module/action`. A role can exist in Git yet Ansible reports `the role was not found`. Or a collection is installed, yet a plugin still fails to load because it runs under a different `ansible-core` version, Python environment, or **Execution Environment (EE)**.

These failures share a common root: **the name requested by the playbook, the actual plugin code, and the paths Ansible searches do not match**. Fixing them by blindly reinstalling random packages often hides the issue on one machine only for the next environment to fail.

This lesson belongs to the **Diagnostics** chapter of module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. We combine inventory, playbooks, modules, Jinja2, roles, collections, Vault, and multi-host operations to build a workflow answering precisely: **where is Ansible running, where is it searching for plugins, which name is it looking up, and why did the discovered code fail to load?**

After this lesson, you will be able to:

- Distinguish collections, roles, modules, actions, lookups, filters, connection plugins, and inventory plugins.
- Write valid FQCNs (*Fully Qualified Collection Names*) in `namespace.collection.plugin` form.
- Read error messages to distinguish **plugin not found**, **wrong search path**, **version incompatibility**, and **missing runtime dependencies**.
- Use `ansible --version`, `ansible-galaxy collection list`, `ansible-doc`, `ansible-config`, and `--syntax-check` to gather evidence.
- Understand `ansible_collections/<namespace>/<collection>` layout, `collections_path`, `ANSIBLE_COLLECTIONS_PATH`, and `ansible.cfg`.
- Resolve discrepancies between personal terminals, virtual environments, CI runners, and AWX/Controller EEs.
- Standardize dependencies and verify prior to rollout without ad-hoc installs or loosening system permissions.

## 1. Three Layers to Separate During Diagnostics

Before running commands, identify which layer is failing:

| Layer | Question | Example Causes |
| --- | --- | --- |
| **Identification** | Are the plugin type, namespace, collection, and plugin name right in the playbook? | Typo `community.general.ini_fle`; invoking a role name like a module |
| **Discovery** | Can the active Ansible process see the collection/role in its search paths? | Collection installed under another user, wrong `collections_path`, different EE |
| **Load and Runtime** | Once found, are versions, Python dependencies, plugin redirects, and APIs compatible? | SDK missing in EE, collection requires newer `ansible-core` |

These are three separate gates. Seeing a collection in an install list **does not prove** the module you call exists in that version; finding a module via `ansible-doc` **does not prove** it can run on a host with the available Python or permissions.

```mermaid
flowchart TD
    A["Playbook references plugin name"] --> B{"Name/FQCN and plugin type valid?"}
    B -->|No| N["Fix namespace, collection, name, and plugin type"]
    B -->|Yes| C{"Collection/role visible?"}
    C -->|No| P["Check install, path, config, EE"]
    C -->|Yes| D{"Plugin and dependencies load?"}
    D -->|No| V["Check version, redirects, Python/SDK"]
    D -->|Yes| E["Check module args, host, permissions, network, state"]
```

**Principle:** "module not found" should never be treated by editing SSH permissions on a managed host; "controller missing Python package" will not vanish by installing that package on a remote target.

## 2. Understanding Collections and FQCNs Accurately

A collection is a distribution bundle that can contain modules, roles, plugins, documentation, and metadata. A collection name takes the form **`namespace.collection`**; the full name of a module or plugin inside it is typically:

```text
namespace.collection.plugin_name
```

Examples:

| Component | FQCN | Notes |
| --- | --- | --- |
| Built-in Ansible module | `ansible.builtin.copy` | Part of the `ansible.builtin` namespace |
| Community collection module | `community.general.ini_file` | Requires compatible `community.general` collection |
| Cisco IOS module | `cisco.ios.ios_command` | Requires `cisco.ios` and suitable network connection |
| Built-in lookup plugin | `ansible.builtin.file` | Used inside `lookup(...)` |
| AWS inventory plugin | `amazon.aws.aws_ec2` | Used in inventory sources via `plugin:` |
| Collection-packaged role | `acme.platform.web` | Role name, not a module by default |

Do not confuse **`ansible.builtin`** with an external collection installed separately from Galaxy. Built-in plugins ship with the active `ansible-core` release; their features and availability depend on `ansible-core` version.

### 2.1. Valid FQCNs Do Not Share One Invocation Syntax Everywhere

In a task list:

```yaml
- name: Set file attributes
  ansible.builtin.file:
    path: /tmp/example-app
    state: directory
    mode: "0755"
```

This is a **module/action at task position**. By contrast, a lookup is invoked inside an expression:

```yaml
- name: Read value from controller environment variable
  ansible.builtin.debug:
    msg: "{{ lookup('ansible.builtin.env', 'BUILD_LABEL', default='lab') }}"
```

`ansible.builtin.env` is a **lookup plugin**, not a module invoked directly like `ansible.builtin.file`. Query docs with the right plugin type so you do not mistake "asked for wrong type" for "missing."

```bash
# Module
ansible-doc -t module ansible.builtin.file

# Lookup
ansible-doc -t lookup ansible.builtin.env

# Plugin types supported by current Ansible version
ansible-doc --help
```

Some plugin types and `ansible-doc` options change across Ansible releases; **the running version** is authoritative for supported options.

### 2.2. When Short Module Names Become Ambiguous

A playbook can use short names like `copy` or `ini_file`, yet short-name resolution depends on search scope, declared `collections`, and redirects.

```yaml
- name: Readable and unambiguous origin
  community.general.ini_file:
    path: /tmp/app.ini
    section: app
    option: enabled
    value: "true"
    mode: "0644"
```

Compare with:

```yaml
- name: Depends on name-resolution context
  ini_file:
    path: /tmp/app.ini
    section: app
    option: enabled
    value: "true"
```

Short `ini_file` works only when the Ansible session's resolution context leads to the right plugin. In reusable code, **prefer FQCNs** to remove ambiguity and make dependency reviews clear.

However, **an FQCN does not install a collection** or make its code trusted; it simply specifies the exact plugin requested.

## 3. Search Path Layout Map

Collections follow a specific directory structure:

```text
<collection-search-root>/
└── ansible_collections/
    └── community/
        └── general/
            ├── galaxy.yml
            ├── plugins/
            │   └── modules/
            │       └── ini_file.py
            └── ...
```

**Most common mistake:** `collections_path` or `ANSIBLE_COLLECTIONS_PATH` must point to **the parent directory containing `ansible_collections`**, not directly into `ansible_collections/community/general` or `plugins/modules`.

For example, in a project storing dependencies at:

```text
project/
├── ansible.cfg
├── collections/
│   └── requirements.yml
└── .ansible/
    └── collections/
        └── ansible_collections/
            └── community/
                └── general/
```

The search root path is:

```text
project/.ansible/collections
```

and **not**:

```text
project/.ansible/collections/ansible_collections/community/general
```

### 3.1. Where Ansible Typically Searches for Collections

Common locations include collection paths under the Ansible user's home directory and configured system-wide paths, plus project- or EE-bundled locations. **Do not rely on a fixed hardcoded default list**: paths vary by `ansible-core` version, container environment, and organizational config.

Inspect your active session:

```bash
ansible --version
ansible-config dump --only-changed
ansible-config list
ansible-galaxy collection list
```

`ansible --version` prints the Ansible version, active config file, module search path, and related directories; never read just the first line and ignore the config source.

`ansible-config dump --only-changed` displays non-default settings for the current environment; if expected paths are missing, check environment variables and which `ansible.cfg` was loaded. `ansible-config list` lists setting names supported by your `ansible-core` release.

### 3.2. `collections_path` and Environment Variables

In modern `ansible-core` releases, the collection search path setting is `collections_path` under `[defaults]`, with corresponding environment variable `ANSIBLE_COLLECTIONS_PATH`. **The plural `ANSIBLE_COLLECTIONS_PATHS` appeared in older versions and may be deprecated or removed**; verify your version before copying old snippets.

Example `ansible.cfg` at project root:

```ini
[defaults]
collections_path = ./.ansible/collections
```

In a Unix shell, you can set it temporarily for a run:

```bash
ANSIBLE_COLLECTIONS_PATH="$PWD/.ansible/collections" \
  ansible-playbook -i inventory.ini site.yml --syntax-check
```

Do not define conflicting config values in two places and wonder why Ansible picks one: environment variables can override config files under config precedence. For multiple roots, use the platform's path-list separator (`:` on Unix, typically `;` on Windows) and verify with `ansible-config dump` for your version.

Relative paths in config resolve relative to the config file and version rules; in CI, prefer explicit absolute paths or check effective config before running. **Never point `ANSIBLE_COLLECTIONS_PATH` at the `community.general` package folder itself**; it is the search root above `ansible_collections/<namespace>/<collection>`.

### 3.3. Discovery Failures Caused by Running as a Different User

For example, a developer installs a collection in their personal home directory, yet CI runs as `runner` or AWX uses an EE container. `ansible-galaxy collection list` finds it on the laptop, while the job finds nothing.

Typical causes:

- Collection installed under `~/.ansible/collections` of **user A**, while Ansible runs as **user B**.
- Running `sudo ansible-playbook` on the controller, shifting home/paths and environment. Never use `sudo` on the controller as a default fix; use `become` for tasks needing privileges on target hosts.
- Collection installed outside a container while the job runs inside a container without mounting that directory.
- Creating a new Python virtual environment yet still invoking `ansible-playbook` from another installation.
- Running from a different working directory that loads a different `ansible.cfg`.

Never treat symptoms with `chmod -R 777` or reinstalling everything as root. Verify **the exact user identity and filesystem seen by the running process**.

## 4. Check Sequence for `couldn't resolve module/action`

Example message:

```text
ERROR! couldn't resolve module/action 'community.general.ini_file'
```

This can mean the collection is uninstalled, installed at the wrong path, misspelled, altered across versions, or running in the wrong environment. Narrow it down in order:

### Step 1 — Identify the Exact Ansible Runtime

```bash
ansible --version
ansible-playbook --version
ansible-galaxy --version
```

Record:

- `ansible-core` / Ansible package version.
- Active executable and Python interpreter.
- Which `config file` is being read.
- Displayed collection/module locations.
- Whether running inside a virtual environment, container, or runner.

If `ansible-playbook` belongs to a different installation than the `ansible-galaxy` used to install collections, installations land in the wrong environment. Invoke executables by explicit path or activate the exact virtual environment so both commands align.

### Step 2 — Verify the Collection/Module Name

```bash
ansible-doc -t module community.general.ini_file
```

If docs display the module, **name resolution** works in the environment you are inspecting. If not, continue checking collection installation and paths.

To verify `ini_file` is a module rather than a role or lookup, check the module docs and FQCN; compare with built-in `ansible.builtin.copy`:

```bash
ansible-doc -t module ansible.builtin.copy
```

If built-ins resolve while community modules do not, focus on collection discovery rather than reinstalling `ansible-core`.

### Step 3 — Is the Collection Present in the Active Path?

```bash
ansible-galaxy collection list

# Scope to the project's expected root
ansible-galaxy collection list -p ./.ansible/collections
```

If `community.general` is missing from the required root, install it into the right root or fix the search path. If present, check its **actual version** and whether that version provides the module—plugins can be renamed, redirected, or removed across upgrades.

**Note:** `collection list -p` inspects a specified root; it does not prove `ansible-playbook` uses that same search path. Cross-check with `ansible --version` and effective config.

### Step 4 — Inspect Effective Config

```bash
ansible-config dump --only-changed
ansible-config list
```

Inspect collection paths, plugin paths, and loaded config file. If `ANSIBLE_CONFIG` is set, it may point to another config file. Running from another working directory can also select a different `ansible.cfg`.

### Step 5 — Check Playbook Parsing

```bash
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --list-tasks
```

`--syntax-check` catches misspelled module/role names or syntax issues without executing host changes. However, it still needs **the right environment and dependencies** for parse/load steps and does not replace runtime tests. `--list-tasks` shows statically discoverable tasks, not necessarily dynamic runtime includes.

### Step 6 — If the Module Resolves Yet Fails at Runtime

When `ansible-doc` and `--syntax-check` succeed yet runtime fails, read **the actual runtime error**:

- `No module named ...`: missing Python library where the plugin/module runs.
- `unsupported parameter`: module resolved, yet parameters mismatch the installed version.
- `unreachable`: host/connection/auth/network issue, not module search path.
- `permission denied`: filesystem or resource permissions.
- Collection runtime metadata error: version, redirect, or compatibility mismatch between collection and `ansible-core`.

Further diagnosis belongs to the **execution layer**, not collection discovery.

## 5. How `ansible.cfg` Is Located

Installing a collection into the right directory yet still missing it often means the intended config file was never loaded. Ansible searches for config in a defined precedence order, typically:

1. File specified by `ANSIBLE_CONFIG`.
2. `ansible.cfg` in the current working directory if it meets Ansible's security rules.
3. User home config file.
4. System config file.

Verify exact behavior for your Ansible version, as Ansible intentionally **ignores `ansible.cfg` in a current working directory deemed insecure (e.g., world-writable)**. Never fix that by opening directory write permissions, which would allow untrusted users to swap loaded code/plugins.

Project layout example:

```text
ansible-project/
├── ansible.cfg
├── inventory.ini
├── site.yml
├── collections/
│   └── requirements.yml
└── .ansible/
    └── collections/
```

Run from project root:

```bash
ansible --version
ansible-config dump --only-changed
```

If `config file` in output **differs** from `ansible-project/ansible.cfg`, find out why rather than continuing to edit an ignored file.

### Do Not Confuse Collection Paths with Role/Module Paths

| Path Setting | Purpose | Replaces Collection Path? |
| --- | --- | --- |
| `collections_path` / `ANSIBLE_COLLECTIONS_PATH` | Locate collections by `namespace.collection` | **Yes**, this is what collections use |
| `roles_path` / `ANSIBLE_ROLES_PATH` | Locate standalone roles by plain name | **No**, does not replace collection search root |
| `library` / `ANSIBLE_LIBRARY` | Locate loose legacy module plugins | **No**, not where full collections are installed |
| `lookup_plugins`, `filter_plugins`, etc. | Locate standalone plugins by type | **No**, does not replace collection structure |
| `ANSIBLE_CONFIG` | Select Ansible config file | Not a collection path |
| `PYTHONPATH` | Locate Python modules/packages | Not Galaxy collection layout |

Never try to fix `community.general.ini_file` by putting `.../community/general/plugins/modules` into `ANSIBLE_ROLES_PATH` or `PYTHONPATH`. Collection discovery and Python package imports are **two separate mechanisms**.

## 6. Installing Collections at the Right Place and Version

Reproducible projects declare dependencies in `collections/requirements.yml` instead of having everyone install "latest" manually.

Example:

**`collections/requirements.yml`**

```yaml
---
collections:
  - name: community.general
    version: "10.0.0"
```

This version is purely an **example of pinning**, not a guarantee of compatibility across all `ansible-core` versions or projects. In real projects, pick tested, approved versions and check compatibility metadata.

In a Unix shell from project root:

```bash
# Install into the project's dedicated root
ansible-galaxy collection install \
  -r collections/requirements.yml \
  -p ./.ansible/collections

# Inspect installed collections at that root
ansible-galaxy collection list -p ./.ansible/collections

# Point Ansible explicitly to this root
ANSIBLE_COLLECTIONS_PATH="$PWD/.ansible/collections" \
  ansible-doc -t module community.general.ini_file
```

Installing with `-p` builds the layout managed by `ansible-galaxy`; never manually copy `ini_file.py` into `library/` and treat the collection as installed. When using multiple roots, configure them explicitly and verify with `ansible-doc` in **the same environment**.

### Installed Does Not Automatically Mean Runnable

`ansible-galaxy collection list` shows names and versions found in search roots, yet does not verify every prerequisite:

- Does the plugin actually exist in that collection version?
- Does `ansible-core` meet the collection's minimum version?
- Are Python libraries/SDKs present inside the EE or on managed nodes?
- Do target devices, OSes, APIs, and credentials align?
- Is the job actually running the exact EE/project you just tested?

After installing, **verify the FQCN with `ansible-doc` and run a small test playbook in the target environment**. For production, pin both `ansible-core` and EEs to avoid drift.

## 7. Standalone Roles vs Collection-Packaged Roles

A common error is:

```text
ERROR! the role 'baseline' was not found
```

Do not immediately conclude `community.general` is missing. The role may be standalone or inside another collection.

### 7.1. Standalone Role

Example:

```text
project/
├── roles/
│   └── baseline/
│       └── tasks/main.yml
└── site.yml
```

Invocation:

```yaml
- name: Apply baseline configuration
  hosts: app
  roles:
    - baseline
```

Ansible locates `baseline` via the role search path. If placed outside default paths, configure `roles_path` or install via `ansible-galaxy role install`. Check `ansible.cfg`, working directory, and actual paths.

### 7.2. Collection-Packaged Role

Example:

```text
collections-root/
└── ansible_collections/
    └── acme/
        └── platform/
            └── roles/
                └── baseline/
                    └── tasks/main.yml
```

Proper invocation:

```yaml
- name: Configure from collection role
  hosts: app
  roles:
    - acme.platform.baseline
```

To resolve this role, Ansible must find collection `acme.platform` in a collection search root. **Do not** point `ANSIBLE_ROLES_PATH` directly at `acme/platform/roles` as the primary way of using collection roles; that breaks collection layout and can break internal FQCN references or dependencies.

### 7.3. `include_role` and Modules/Actions Are Not Interchangeable

Valid:

```yaml
- name: Invoke role inside collection
  ansible.builtin.include_role:
    name: acme.platform.baseline
```

Invalid if `baseline` is actually a role:

```yaml
# Wrong semantics: valid only if a module of this name actually exists
- name: Mistakenly invoking a role like a module
  acme.platform.baseline:
    state: present
```

When debugging, always ask: **is this a role, module, lookup, filter, or inventory plugin?** Each type has its own invocation syntax and resolution path.

### 7.4. Purpose and Limits of the `collections:` Keyword

Ansible allows declaring a collection search list in play contexts, e.g.:

```yaml
- name: Play with short-name search context
  hosts: app
  collections:
    - community.general
  tasks:
    - name: Module using short name via context
      ini_file:
        path: /tmp/app.ini
        section: app
        option: enabled
        value: "true"
```

This specifies **short-name search order**, does not auto-install `community.general`, and is not a general loader for arbitrary plugins. In reusable code or security-reviewed projects, **prefer explicit FQCNs in tasks**; if the collection is missing, short names will not save it.

Note that play-level `collections` does not automatically apply across every role invocation, plugin type, or Ansible version. When a role inside a collection defines its own collection context, consult docs and use FQCNs wherever clarity matters.

## 8. Difference Between Missing Collection and Missing Python Dependency

This is one of the most frequent sources of confusion.

### Case A: Module Name Cannot Be Resolved

```text
ERROR! couldn't resolve module/action 'amazon.aws.ec2_instance_info'
```

Inspect the `amazon.aws` collection, verify the FQCN, where it is installed, and loaded paths. **Do not troubleshoot `boto3` on managed hosts** when Ansible cannot even resolve the module name.

### Case B: Module Resolved Yet SDK Import Fails

```text
Failed to import the required Python library (boto3 or botocore) ...
```

For cloud modules, the SDK is typically needed **where Python executes the module** (many cloud tasks run on the controller/EE via `delegate_to: localhost`, though not all automatically do so). Read the error and task execution location before installing dependencies. Installing `boto3` on a laptop will not fix a job running inside another EE.

For Linux modules run over SSH, dependencies may be needed on the **managed host** inside the Python interpreter Ansible selects there. For lookup/filter/action plugins, dependencies are typically needed on the **controller/EE**.

| Component | Where It Typically Runs | Common Failure |
| --- | --- | --- |
| Lookup/filter plugin | Controller / Execution Environment | Missing Python library in EE |
| Action plugin | Controller / Execution Environment | Plugin search path, `ansible-core` API, dependencies |
| Linux module over SSH | Managed host | Target Python/interpreter/library |
| Cloud module with `delegate_to: localhost` | Controller / Execution Environment | Cloud SDK, credentials, network egress in EE |
| Network module/connection | Controller/EE talking to device via connection plugin | Drivers/collections/network OS, related libraries |

### Python Interpreter Is Part of the Environment Too

When a Python package appears installed yet the plugin still reports it missing:

```bash
# Check active Python, which may differ from Ansible's Python
python3 -c "import sys; print(sys.executable)"

# Check dependency in the exact environment running the plugin
python3 -c "import jmespath; print(jmespath.__version__)"
```

These commands are diagnostic examples **inside the failing environment**. Checking from a different Python than Ansible's produces misleading conclusions. Never run `pip` ad hoc into system Python or live production environments; update dependency manifests and rebuild the EE/virtualenv once root cause is confirmed.

### Version Compatibility and Plugin Redirects

Collections declare metadata for `ansible-core` requirements; some plugins also have redirect paths or were renamed over time. A module name found in an older blog post may no longer exist in newer versions.

When this happens:

1. Record the exact `ansible-core` and collection versions in use.
2. Consult docs for **that exact collection version**, not only `latest`.
3. Check whether the module/plugin still exists, was renamed, or redirected.
4. Upgrade/downgrade dependencies per compatibility matrix and test before touching production.
5. Pin versions in `requirements.yml` and EEs instead of tracking `latest`.

Never work around incompatibilities by creating dummy modules with the same name or copying Python files outside collection trees just to "make Ansible find it"—that breaks reproducibility and hides real plugin bugs.

## 9. AWX/Automation Controller: Works Locally Yet Fails in Jobs

In AWX/Automation Controller, a Job Template typically runs playbooks inside an **Execution Environment container image**. Project source code, inventory, and credentials are injected by the Controller. Collections and SDKs required by the job must live **inside the EE or configured paths actually used by the job**.

```mermaid
flowchart LR
    LAP["Laptop: community.general installed"] --> WORK["Playbook in Git"]
    WORK --> PROJ["AWX Project"]
    PROJ --> JOB["Job Template"]
    EE["EE image: ansible-core + collections + SDK"] --> JOB
    JOB --> HOST["Managed hosts"]
```

Crucially, collections installed on a laptop **are not automatically copied** into an EE image just because the Project syncs the same Git repository.

### AWX Job Diagnostic Workflow

1. Check which Project, revision, Inventory, and **Execution Environment** the **Job Template** selects.
2. Record the exact EE image/digest rather than relying on a mutable `latest` tag.
3. Verify which dependencies were baked into the EE at build time (`ansible-core`, collections, Python/SDK packages).
4. Check whether Project Update pulled the latest commit/branch; if `requirements.yml` changed without rebuilding the EE, the job still lacks the code.
5. Check collection paths and effective config **inside the job/EE**, not merely on the AWX host OS.
6. Run `ansible-doc` or a minimal diagnostic job inside the **same EE** where Controller access/policy allows.
7. For Inventory Sources using cloud plugins, inspect the **EE used for source sync**, which can differ from the Job Template's EE.
8. Record whether the error is `couldn't resolve`, `No module named`, `unreachable`, or `unsupported parameters` to pick the right layer.

Never `pip`/`ansible-galaxy` install collections directly into a running container and treat it as permanent. Changes vanish when containers are replaced. **Update dependency manifests, build and publish a new EE**, and update the Job Template/Inventory Source cleanly.

### Two EEs Can Have Different States

| Activity | What the EE Needs | Sample Failure |
| --- | --- | --- |
| Inventory Source syncing EC2 | `amazon.aws` + SDK + read-only cloud credential | Sync reports inventory plugin not found |
| Job Template configuring Linux | Role modules and dependent collections | Playbook fails to resolve `community.general.ini_file` |
| Job Template configuring network devices | `ansible.netcommon`, platform collection, connection plugin | Cannot resolve network module or network OS |

A passing Project sync **does not prove** either the Inventory Source EE or Job EE has all required dependencies.

## 10. Lab: Reproducing and Fixing a Collection Path Error

This lab writes a single INI file inside an isolated working directory—no SSH, no `become`, and no production edits. It demonstrates search paths concretely rather than purely in theory.

### 10.1. Create the Structure

```text
collection-path-lab/
├── ansible.cfg
├── inventory.ini
├── site.yml
├── collections/
│   └── requirements.yml
└── .ansible/
    └── collections/          # Created after install step
```

**`inventory.ini`**

```ini
[lab]
localhost ansible_connection=local
```

**`ansible.cfg`**

```ini
[defaults]
inventory = ./inventory.ini
collections_path = ./.ansible/collections
```

**`collections/requirements.yml`**

```yaml
---
collections:
  - name: community.general
    version: "10.0.0"
```

**`site.yml`**

```yaml
---
- name: Test invoking a module from community.general
  hosts: lab
  gather_facts: false

  vars:
    output_dir: "{{ playbook_dir }}/.diag-work"

  tasks:
    - name: Create check directory
      ansible.builtin.file:
        path: "{{ output_dir }}"
        state: directory
        mode: "0700"

    - name: Write INI value using non-builtin module
      community.general.ini_file:
        path: "{{ output_dir }}/app.ini"
        section: app
        option: enabled
        value: "true"
        mode: "0600"

    - name: Verify file was created
      ansible.builtin.stat:
        path: "{{ output_dir }}/app.ini"
      register: ini_stat

    - name: Assert proper file permissions
      ansible.builtin.assert:
        that:
          - ini_stat.stat.exists
          - ini_stat.stat.isreg
          - ini_stat.stat.mode == '0600'
```

If your version of `ini_file` behaves slightly differently, check docs for that version. This is an illustrative lab, not a guarantee across every Ansible and OS release.

### 10.2. Diagnose Before and After Installing

Run from `collection-path-lab`:

```bash
# Confirm Ansible version and config file
ansible --version
ansible-config dump --only-changed

# Check module before install; may already exist from another environment
ansible-doc -t module community.general.ini_file

# Install into dedicated project root from manifest
ansible-galaxy collection install \
  -r collections/requirements.yml \
  -p ./.ansible/collections

# Verify installed collection at this root
ansible-galaxy collection list -p ./.ansible/collections

# Test resolution and parsing in the same environment
ansible-doc -t module community.general.ini_file
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --list-hosts

# Run strictly on localhost defined in lab
ansible-playbook -i inventory.ini site.yml
```

Expected outcomes:

- Before installing, the module may fail to resolve unless `community.general` exists in another active search path.
- After installing properly, `ansible-galaxy collection list -p` lists the collection.
- `ansible-doc` resolves the module.
- `--syntax-check` and the playbook resolve `community.general.ini_file`.
- `.diag-work/app.ini` is created inside the lab directory with mode `0600`.

**Note:** You only truly reproduce a "missing collection" error if the baseline environment lacks the plugin. If the machine already has `community.general` in another root, the pre-install check may succeed. To test cleanly, use an isolated virtualenv or test EE and inspect effective search paths rather than deleting shared global collections.

### 10.3. Path Error Exercise

Compare these two configurations conceptually (without touching production):

```text
RIGHT: collections_path = /workspace/lab/.ansible/collections
       /workspace/lab/.ansible/collections/ansible_collections/community/general/

WRONG: collections_path = /workspace/lab/.ansible/collections/ansible_collections/community/general
       (points into the collection directory itself, not the search root)
```

If you accidentally set the wrong path in `ansible.cfg`, `ansible-doc` will fail to locate the module. Restore the parent root, re-run `ansible-config dump --only-changed`, `ansible-doc`, and `--syntax-check`.

**No need to delete or reinstall collections** when files already sit in the right tree and only the path setting was wrong.

## 11. Case Studies: Four Similar-Looking Failures with Different Fixes

### Case 1 — Misspelled FQCN

**Symptom:**

```yaml
- name: Manage INI
  community.general.ini_fle:
    path: /tmp/demo.ini
    section: app
    option: enabled
    value: "true"
```

Ansible reports it cannot resolve `community.general.ini_fle`, even when the collection is installed properly.

**Diagnosis:** Compare against `ansible-doc -t module community.general.ini_file`. The real module name is `ini_file`, not `ini_fle`.

**Fix:** Fix the typo in the FQCN. Do not alter search paths or reinstall collections once confirmed to be a spelling mistake.

### Case 2 — Right Collection Installed, Wrong Root

**Symptom:** `ansible-galaxy collection list -p /opt/ansible/collections` displays the collection, yet the job fails to find the module.

**Diagnosis:** `ansible --version` and `ansible-config dump --only-changed` show the job searches a different root—perhaps the CI user's `~/.ansible/collections` or an env-overridden path.

**Fix:** Configure the collection search root to point to **the parent of `ansible_collections`**, or install via manifest into the root the job actually searches. Never point to `plugins/modules` or open system-wide permissions.

### Case 3 — Laptop Passes, AWX Job Fails

**Symptom:** `ansible-doc -t module community.general.ini_file` works on the laptop, yet the AWX Job Template fails to find the module.

**Diagnosis:** Laptop and EE are separate environments. Inspect EE digest, Job Template, dependencies baked into the EE, `ansible-core`/collection versions, and job search paths.

**Fix:** Add the dependency to the EE build, release a tested EE image, and attach it to the Job Template or source. Do not try to fix it by installing the collection on your laptop again.

### Case 4 — Plugin Found, Missing SDK

**Symptom:** `ansible-doc` and `--syntax-check` pass, yet runtime reports missing `boto3`/`jmespath` or another Python dependency.

**Diagnosis:** Determine whether the plugin/module runs on the controller or managed node, and locate the Python interpreter and environment where the dependency belongs. For example, a filter needs `jmespath` in the EE, whereas a remote module may need a library on the target host.

**Fix:** Pin and install the required library into **the right environment** via manifest/rebuild instead of running test `pip` installs on unrelated hosts.

## 12. When Module Name Resolves Yet Parameters Are Incompatible

Suppose a module loads cleanly yet reports:

```text
Unsupported parameters for (some.collection.module) module: ...
```

This is not a basic discovery failure. Ansible resolved the module/action far enough to validate arguments, and the task passed a parameter incompatible with the installed version.

Resolution steps:

1. Record the FQCN and exact collection version.
2. Run `ansible-doc -t module <FQCN>` inside the exact job environment.
3. Inspect supported **options**, types, defaults, and version-specific behavior.
4. Compare the playbook against docs for that exact version; older blog posts often use renamed options.
5. If a short name was used before, switch to an FQCN to avoid resolving to a homonymous module in another collection.
6. Verify with `--syntax-check`, then test safely against an authorized host or fixture.

**Never work around this by ignoring parameter errors** or trying to force values via `extra_vars` when a module rejects them. Use the right module or update and test the playbook.

## 13. Specifics for Lookup, Filter, and Inventory Plugins

### 13.1. Lookup and Filter Plugins Are Not Under Plugin Type `module`

Lookup example:

```yaml
- name: Read file on controller
  ansible.builtin.debug:
    msg: "{{ lookup('ansible.builtin.file', playbook_dir ~ '/data.txt') }}"
```

Check with:

```bash
ansible-doc -t lookup ansible.builtin.file
```

Querying `ansible.builtin.file` with `-t module` returns documentation for the **`file` module**, a completely different component sharing the final name segment; that does not tell you whether the lookup works.

For collection filters, check plugin type `filter` if supported by your `ansible-doc` version and check the filter's Python dependencies.

### 13.2. Inventory Plugins Are Not Invoked Like Modules

A dynamic inventory file might use:

```yaml
---
plugin: amazon.aws.aws_ec2
regions:
  - ap-southeast-1
filters:
  instance-state-name: running
```

This is an **inventory source**, not a task calling `amazon.aws.aws_ec2:`. Diagnose using:

```bash
ansible-doc -t inventory amazon.aws.aws_ec2
ansible-inventory -i inventory.aws_ec2.yml --graph
```

The filename in the command is illustrative; in practice it must exist and match the naming/format required by the AWS inventory plugin. It also requires `amazon.aws`, matching SDKs, read-only cloud permissions, and network access. `ansible-inventory` failures can stem from credentials/API or source filenames rather than missing collections.

### 13.3. Filters Requiring External Python Libraries

Some filters require libraries like `jmespath` in the controller/EE Python. Do not confuse these with remote target modules. On import errors, check the plugin docs for exact dependencies and inspect **the environment executing the filter**.

Likewise, a plugin under `ansible.builtin` does not guarantee all third-party Python libraries beyond `ansible-core` are installed if that plugin has optional external dependencies.

## 14. Methodical Diagnostics: Capturing Minimal Evidence

When filing a bug report with a platform team or maintainer, avoid sending just a screenshot of one `couldn't resolve` line. Include details needed to reproduce:

| Information | Example or How to Retrieve |
| --- | --- |
| Job / environment | Laptop, CI runner, AWX EE name/digest |
| `ansible-core` version | `ansible --version` |
| Loaded config | `config file` line from `ansible --version` |
| Collections paths | `ansible-config dump --only-changed` and relevant config |
| Installed collections/versions | `ansible-galaxy collection list` |
| Plugin FQCN and type | `community.general.ini_file` / module |
| Whether docs resolve | `ansible-doc -t module community.general.ini_file` |
| Failing stage | parse/syntax, collection discovery, import, remote execution |
| Source paths | Project root, `collections/requirements.yml`, job CWD |
| Minimal check result | `--syntax-check` on minimal playbook |

Never send **Vault passwords, private SSH keys, cloud tokens, raw state files, or sensitive inventories** just for debugging. Replace hostnames/IPs with placeholders, redact tokens, and share only needed directory structures.

### Concise Diagnostic Command Set

```bash
# Run in the EXACT environment experiencing the error
ansible --version
ansible-config dump --only-changed
ansible-galaxy collection list

# Substitute the exact FQCN and plugin type
ansible-doc -t module community.general.ini_file

# Run with the specified project and inventory
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --list-hosts
```

In CI/EE environments, run these via a **non-mutating diagnostic job**. Some organizations forbid interactive shells inside EEs; use EE build logs, manifests, job logs, or approved diagnostic workflows instead of bypassing isolation controls.

## 15. Quick Decision Flow

```mermaid
flowchart TD
    A["Plugin / collection / role error"] --> B["Record FQCN, plugin type, ansible --version"]
    B --> C{"Does ansible-doc recognize plugin?"}
    C -->|No| D["Check name + plugin type"]
    D --> E{"Collection/role on search path?"}
    E -->|No| F["Install right dependency and fix path"]
    E -->|Yes| G["Check config, redirects, and version"]
    C -->|Yes| H{"Runtime/import error?"}
    H -->|Yes| I["Check SDK/Python/EE and execution location"]
    H -->|No| J["Check args, inventory, connectivity, permissions"]
    F --> K["Re-run ansible-doc + syntax-check"]
    G --> K
    I --> K
    J --> K
```

Not every failure requires upgrading versions. An **evidence-based** workflow scopes fixes to what is actually broken, preventing a simple path mistake from turning into an unreviewed controller upgrade that breaks other playbooks.

## 16. Anti-Patterns to Avoid

| Habit | Why Risky or Ineffective | Right Practice |
| --- | --- | --- |
| Running `ansible-galaxy collection install ...` latest on any error | Introduces version drift and repeats failure in CI | Pin dependencies; diagnose first |
| Installing collections as one user and running CI as another | Job cannot see the other user's home/paths | Install into root/EE used by the job |
| Pointing `ANSIBLE_COLLECTIONS_PATH` at `plugins/modules` | Breaks collection directory structure | Point to parent of `ansible_collections` |
| Changing `ANSIBLE_ROLES_PATH` to fix collection module errors | Two separate lookup mechanisms | Use collections path for FQCNs |
| Treating `ansible-galaxy collection list` as final proof | Plugin may still be missing or incompatible | Combine `ansible-doc`, syntax, and runtime checks |
| Thinking `collections:` auto-installs dependencies | It only defines short-name search scope | Install/bundle collections via manifest |
| Installing SDK on managed host for EE lookup errors | Wrong Python execution location | Check plugin execution context |
| Editing dependencies inside a live AWX container | Ephemeral change; other jobs fail | Rebuild and pin EE image |
| Invoking a role like a module | Wrong object type | Use `roles:` or `include_role` |
| Relying on ambiguous short names | Can resolve to wrong module | Use FQCNs |
| Editing `ansible.cfg` without checking which file loaded | Edits may be ignored | Check `config file` and effective config |
| Opening root/777 permissions "just to test" | Introduces security risks without fixing root cause | Fix exact paths/owners/dependencies |
| Passing syntax check and declaring everything healthy | Ignores imports/SDKs/runtime/target state | Add appropriate runtime verification |
| Printing entire `env` or config containing tokens | Leaks secrets to CI logs | Record only non-sensitive evidence |

## 17. Scenario Exercises

**Scenario 1.** `ansible-doc -t module ansible.builtin.copy` succeeds, yet `community.general.ini_file` is unrecognized. What should you check next?

> **Hint:** Record the Ansible version, locate where `community.general` is installed via `ansible-galaxy collection list`, and compare that root against `collections_path` in effective config. Do not blame SSH or Python on the managed host yet.

**Scenario 2.** A collection resides at `/workspace/.ansible/collections/ansible_collections/community/general`. What must `ANSIBLE_COLLECTIONS_PATH` be set to?

> **Hint:** `/workspace/.ansible/collections` — the parent directory containing `ansible_collections`, not the `general` collection directory.

**Scenario 3.** A standalone role `roles/baseline` reports "role not found," and the team edits `ANSIBLE_COLLECTIONS_PATH`. Why is that likely wrong?

> **Hint:** Standalone roles use the role search path. Check `roles_path`, project layout, and working directory. Collection search roots apply to roles packaged under `ansible_collections/<namespace>/<collection>/roles`.

**Scenario 4.** A playbook uses `lookup('ansible.builtin.file', path)` yet someone runs `ansible-doc -t module ansible.builtin.file` to check it. Why is that insufficient?

> **Hint:** The `file` module and `file` lookup are two distinct plugins. Run `ansible-doc -t lookup ansible.builtin.file`.

**Scenario 5.** A developer has `community.general` on their laptop and committed `requirements.yml`, yet AWX reports the module cannot be found. What should be inspected?

> **Hint:** Which EE the job runs in, whether that EE bundles the collection, `ansible-core` version, Project update status, and job search paths. Committing requirements does not mean the EE was rebuilt with them.

**Scenario 6.** `ansible-doc` finds a cloud module yet runtime reports missing `boto3`. Is this still an FQCN resolution error?

> **Hint:** Not necessarily. This is a missing dependency in the module's execution environment. Determine whether it runs on the controller/EE or managed host and install the SDK in the proper manifest/environment.

**Scenario 7.** The team installed collections into the right root, yet `ansible --version` prints an unexpected `config file`. What should you do?

> **Hint:** Check `ANSIBLE_CONFIG`, working directory, config search precedence, and effective settings; stop editing an `ansible.cfg` that is not being loaded.

**Scenario 8.** A task using `community.general.ini_file` reports `unsupported parameter` after a collection upgrade. How do you fix it?

> **Hint:** Check the version, read `ansible-doc` for that module inside the exact job environment, and either update parameters to the new API or pin back to the tested version. Do not treat this as a search-path error once the module resolves.

**Scenario 9.** An AWX Project uses the AWS inventory plugin; the Job Template EE has `amazon.aws`, yet inventory source sync reports the plugin is missing. Why?

> **Hint:** Inventory Sources can use a different EE than the Job Template. Inspect the source-sync EE, plugin, SDK, and cloud permissions.

**Scenario 10.** A colleague suggests `chmod -R 777 ~/.ansible` to bypass permission errors when installing collections. How do you respond?

> **Hint:** Never open permissions that broadly. Identify the executing user, owner, and target install root, apply minimal permissions or install into an appropriate workspace/EE, and re-test.

## 18. Checklist Before Concluding the Issue Is Resolved

| Item | Pass Criterion |
| --- | --- |
| FQCN | Correct namespace, collection, plugin name, and plugin type |
| Installation | Collection/role present in the exact root/job |
| Versions | `ansible-core`, collection, and SDKs compatible |
| Configuration | Intended `ansible.cfg` actually loaded; effective paths right |
| Directory Layout | Root contains `ansible_collections`, not pointing directly at a package |
| CLI/CI/EE | Every target environment shares the same dependency contract |
| `ansible-doc` | Resolves the plugin inside the target environment |
| `--syntax-check` | Playbook/role parses with zero resolution errors |
| Runtime Test | Task runs cleanly on a test host, beyond static parsing |
| Role/Module API | Parameters and invocation match object type and version |
| Security | No overly broad permissions; no exposed credentials |
| Reproducibility | Manifest and EE/build pipeline capture all required pins |

## 19. Key Takeaways

1. **Start with plugin identity and active runtime.** Wrong FQCN, missing collection, and failed SDK import are three distinct failures.
2. **The collection search root is the parent of `ansible_collections`.** This is one of the most common mistakes with `-p` installs or copying dependencies between environments.
3. **`ansible.cfg` works only when actually loaded.** Verify with `ansible --version` and `ansible-config dump --only-changed`.
4. **FQCNs clarify plugin origin, yet do not install or vet collections.** Use manifests and pinned versions for reproducible environments.
5. **Roles and modules follow different invocation paths.** Never troubleshoot roles with module paths or invoke collection roles like action plugins.
6. **Separate controller/EE from managed nodes.** Install Python dependencies where the code executes, not simply where running `pip` is easiest.
7. **AWX/Controller runs inside its configured EE and Job Template.** Passing on a laptop does not guarantee passing inside the image.
8. **Diagnose with evidence, not random installs.** `ansible-doc` → collection paths → config → versions/SDK → syntax/runtime tests form a reliable verification chain.

References: [Ansible — Using collections](https://docs.ansible.com/ansible/latest/collections_guide/collections_using_playbooks.html), [Ansible — Installing collections](https://docs.ansible.com/ansible/latest/collections_guide/collections_installing.html), [Ansible Galaxy collection CLI](https://docs.ansible.com/ansible/latest/cli/ansible-galaxy.html), [Ansible — Configuration settings](https://docs.ansible.com/ansible/latest/reference_appendices/config.html), [Ansible — ansible-doc](https://docs.ansible.com/ansible/latest/cli/ansible-doc.html), [Ansible — Configuring Ansible](https://docs.ansible.com/ansible/latest/installation_guide/intro_configuration.html), [Ansible — Roles](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse_roles.html).
