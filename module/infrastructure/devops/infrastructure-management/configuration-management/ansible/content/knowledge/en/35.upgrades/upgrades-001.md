# Inventorying ansible-core, Python, collections, and plugins in use

Before upgrading Ansible, the first question is not "what command installs the latest version?" but **"what components is the system currently running, from which sources, where are they located, and what are they used for?"**. The same playbook repository may succeed on a laptop yet fail in CI or AWX because Python has a different version, a collection resides in a different path, a connection plugin changed, or an execution environment (EE) lacks a required dependency. Without establishing an inventory first, an upgrade easily becomes trial-and-error directly on infrastructure.

This lesson belongs to the **Upgrades** chapter in the Ansible infrastructure configuration automation track. The content connects inventory, connections, playbooks, modules, Jinja2, roles, collections, Ansible Vault, pre-run change checking, and consistent multi-host operations. The focus is on creating a **verifiable baseline** for `ansible-core`, Python, collections, and the plugin types actually in use, and then using that baseline to evaluate upgrades and detect drift across environments.

> **Principle:** You must separate **"installed"**, **"discoverable by Ansible"**, **"referenced in source code"**, and **"actually loaded/executed in a job"**. These four states are not synonymous.

## 1. Learning objectives

After this lesson, you will be able to:

- Accurately identify `ansible-core`, Python executable, virtual environment, `ansible.cfg` file, and collection paths of the **actual execution environment**.
- Distinguish `ansible-core` from the community `ansible` package and from Ansible collections.
- List installed collections along with their **versions and installation locations**, then identify which collections are actually required for the project.
- Classify and look up **module/action, connection, inventory, callback, lookup, filter, test, strategy, cache, become, and vars** plugins.
- Use `ansible-doc` and `ansible-config` to verify plugin FQCNs, resolution sources, and related settings.
- Check Python on the **control node/EE** separately from Python on **Linux managed nodes**; understand differences for Windows or network devices.
- Write a secret-free baseline manifest recording dependencies and a pre-upgrade compatibility matrix.
- Run safe verification steps, compare before-and-after results, identify errors, and plan rollbacks.

## 2. Why inventory before upgrading?

Upgrading `ansible-core` or a collection can affect multiple layers:

```mermaid
flowchart LR
    G["Git: Playbooks / Roles / Inventory"] --> R["Ansible Runtime<br/>Python + ansible-core"]
    R --> C["Collections + Plugins"]
    C --> D["Controller-side dependencies<br/>Python libraries + OS tools"]
    D --> N["Managed nodes / APIs<br/>Linux, Windows, Network, Cloud"]
    R --> N
```

| Changed component | Common risk |
| --- | --- |
| `ansible-core` | Changes in Python support, plugin API, builtin module behavior, deprecations |
| Python on controller | Incompatible package or extension, different interpreter in virtualenv |
| Collections | Module/plugin renamed, moved to another namespace, removed parameters, added dependencies |
| Connection plugins | SSH, WinRM, NETCONF, or API authentication behaves differently |
| Inventory plugins | Hosts/groups created differently, cache or connection variables change |
| Filter/lookup plugins | Jinja2 expression or Python dependency fails at runtime |
| Callback/strategy plugins | Logs, events, host/task execution loop, or CI output change |
| Python on managed node | Remote module fails to run even though controller still starts |
| EE image or AWX job | Job uses a different image from the environment tested on a laptop |

For example, a role uses `community.general.json_query`. On a laptop, the filter runs because `community.general` and `jmespath` are present. In a new EE, the collection might be installed, but Python lacks `jmespath`; the playbook only fails at the task that actually uses the filter. If the inventory only looks at the `ansible --version` line, the operations team will miss the root cause.

## 3. Distinguishing the layers to record

| Layer | What to inventory? | How to observe? |
| --- | --- | --- |
| **Controller runtime** | `ansible-core`, Python executable/version, venv, config file | `ansible --version`, Python, `ansible-config` |
| **Ansible distribution** | `ansible` package if present, `ansible-core` package, install source | `python -m pip show`, package metadata |
| **Collections** | `namespace.name`, version, install path, invoked FQCNs | `ansible-galaxy collection list`, `ansible-doc`, Git search |
| **Plugins** | Type, FQCN, source file, activation conditions | `ansible-doc -t ...`, `-F`, config/playbook |
| **Python dependencies** | Packages such as `jmespath`, `boto3`, `pywinrm`, `ncclient` | `python -m pip show` inside runtime |
| **System dependencies** | SSH client, Kerberos tools, system libraries | Package manager / check executable inside EE |
| **Inventory and connections** | Inventory source/plugin, host groups, connection vars | `ansible-inventory`, `ansible-config` |
| **Managed nodes** | OS, Python/PowerShell, connection and host runtime version | `setup`, `raw`, OS tools |
| **Job orchestration** | AWX/Controller job, EE image digest, SCM revision, credentials | AWX Job Details/API and deployment metadata |

`ansible-core` is the Ansible engine. The community `ansible` package may distribute the engine along with a set of collections, but **not every `ansible-core` installation includes collections outside `ansible.builtin`**. Collections have independent release lifecycles; do not infer a collection version from the `ansible-core` version.

## 4. Which environment is actually in use?

When an organization has laptops, CI, and AWX, running `ansible --version` on a laptop only proves **what the laptop is using**.

```mermaid
flowchart TD
    A["Playbook code in Git"] --> L["Developer laptop<br/>venv A"]
    A --> C["CI runner<br/>EE image B"]
    A --> W["AWX Controller<br/>EE image C"]
    L --> H["Managed hosts"]
    C --> H
    W --> H
```

Before inventorying, determine:

1. **Where the playbook is executed**: local shell, Python virtualenv, CI container, AWX execution node, or EE image?
2. Which Python process is running Ansible?
3. Which commit is the repo checked out at, and which inventory is loaded?
4. Which paths are searched for collections; is there a project collection directory overriding the system-wide one?
5. Does the module run directly on the controller or remotely on the managed node?

### Note on `delegate_to: localhost`

A task delegated to `localhost` may execute **inside the EE container** if the job is running with an EE. Installing a Python package on the physical host outside the container will not automatically provide the dependency to that task. Conversely, a Python module running over SSH on a Linux managed node may require Python on the **managed node** even if the controller already has all packages.

For Windows managed nodes, common Windows modules use PowerShell and WinRM/PSRP connections; do not apply Linux remote Python requirements to all Windows hosts. For network devices, many modules/plugins run logic on the controller and communicate via CLI, NETCONF, or HTTP API. **The dependency inventory must clearly record where each dependency is used.**

## 5. Inventorying `ansible-core` and Python on the controller

On the **exact execution environment**, start with read-only commands:

```bash
ansible --version
ansible-playbook --version
python3 --version
python3 -m pip --version
```

Part of the `ansible --version` output typically contains:

```text
ansible [core <VERSION>]
  config file = <PATH_TO_CONFIG>
  configured module search path = [...]
  ansible python module location = <PATH_TO_PACKAGE>
  ansible collection location = <COLLECTION_PATHS>
  executable location = <PATH_TO_EXECUTABLE>
  python version = <VERSION> (<PYTHON_EXECUTABLE>)
```

The strings inside angle brackets are **placeholders**, not results from a real environment. Field names/formats may change depending on the Ansible version.

**Record at minimum:** `ansible-core` version, `ansible` executable, the Python path Ansible uses, config file, module/collection search paths, and runtime type (venv, container, EE). If `python3` in the shell points to a different interpreter than `python version` in Ansible's output, you must use Ansible's exact interpreter to investigate dependencies.

### Checking actual Python inside a virtualenv

```bash
python3 -c 'import sys; print(sys.version); print(sys.executable)'
python3 -m pip show ansible-core ansible
```

In a virtualenv environment where `ansible` uses its own Python, activate the right virtualenv **before** running the commands above. `pip show` only tells you packages present in the invoked interpreter; it does not confirm that Ansible in another EE is using it.

On a system with multiple Python versions, you can check through the corresponding Python binary:

```bash
# Example only if the environment has python3.12:
python3.12 -m pip show ansible-core
```

Do not install or upgrade `ansible-core` during **inventorying**. Any `pip install --upgrade` commands must belong to a separate reviewed upgrade step.

## 6. Distinguishing controller Python and managed node Python

| Location | What is Python used for? | What to record |
| --- | --- | --- |
| Controller/EE | Running Ansible, filter/lookup/action/connection plugins, API clients | Interpreter, version, packages required by plugins |
| Linux managed node | Running many Ansible modules over SSH | `ansible_python_interpreter`, Python version, OS |
| Windows managed node | Windows modules via PowerShell/WinRM/PSRP | Windows/PowerShell version and remoting requirements |
| Network device | CLI/NETCONF/API per collection and plugin | Network OS, firmware, and controller-side dependencies |

On a reachable **Linux lab host** with a suitable Python:

```bash
ansible -i inventories/lab/hosts.yml linux_lab \
  -m ansible.builtin.setup \
  -a 'filter=ansible_python*'
```

The data typically indicates the Python executable/version on the managed host. If you want to check the distribution as well, use `ansible.builtin.setup` with an appropriate filter or a playbook reading `ansible_facts.distribution`. Running `setup` requires a connection, credentials, and a sufficiently compatible remote Python.

If **missing Python** itself causes the `setup` module to fail, an `ansible.builtin.raw` command can assist initial diagnostics on a **Linux/Unix host over SSH**:

```bash
ansible -i inventories/lab/hosts.yml linux_lab \
  -m ansible.builtin.raw \
  -a 'command -v python3; python3 --version' \
  -b
```

`raw` does not depend on the Python module subsystem on the target in the way regular modules do. However, this command still needs a shell/connection and appropriate privileges; `-b` is only used when privilege escalation is genuinely needed, not as a mandatory requirement. **Do not apply this verbatim to Windows/network devices.**

In inventory, you may set:

```yaml
---
ansible_python_interpreter: /usr/bin/python3
```

This is a **path on the managed node**, not the Python path inside the EE. Hardcoding a nonexistent interpreter will cause remote modules to fail even when the controller has a new Python. When there is no special reason, letting Ansible auto-discover the interpreter is an option, though it still needs verification on older OSes and after upgrades.

## 7. Reading the effective Ansible configuration

The same machine may contain multiple `ansible.cfg` files; Ansible chooses the configuration file according to a search order and can be influenced by `ANSIBLE_CONFIG` or other environment variables. Therefore, before concluding on plugin paths or inventory sources:

```bash
ansible --version
ansible-config view
ansible-config dump --only-changed
```

- `ansible-config view` displays the contents of the config file selected by the current runtime.
- `ansible-config dump --only-changed` shows settings not at defaults and usually provides information about the configuration source.
- `ansible --version` helps check config path/collection paths and the Python Ansible is using.

**Security note:** configuration files or output may contain internal URLs, secret paths, or sensitive values if an organization configured them in the wrong place. Do not post raw output to public issues; inspect and redact sensitive information before saving artifacts.

Settings worth reviewing include:

| Group | What to verify |
| --- | --- |
| Config selection | `ANSIBLE_CONFIG`, current working directory, config file being loaded |
| Inventory | Default `inventory`, `enable_plugins`, inventory plugin options and cache |
| Collections | Collection search paths, custom collections in project/EE |
| Plugin paths | Module, callback, filter, lookup, action, vars plugin paths |
| Runtime behavior | `stdout_callback`, `strategy`, `forks`, timeout, fact caching |
| Security | Host key checking, privilege escalation, Vault identity sources |

Do not rely on **word-of-mouth configuration key names** when versions differ; `ansible-config list` helps look up options accepted by that version.

## 8. Inventorying installed collections

On the controller or **inside the EE executing the job**:

```bash
ansible-galaxy collection list
```

The output is typically grouped by **install path**, followed by the collection and version. Illustrative example:

```text
# /home/runner/.ansible/collections/ansible_collections
Collection         Version
-----------------  -------
ansible.posix       <INSTALLED_VERSION>
community.general   <INSTALLED_VERSION>
community.docker    <INSTALLED_VERSION>
```

**Do not copy placeholders into reports as real version numbers.** Only fill in versions confirmed by commands run in the corresponding environment.

Questions to answer:

1. Which `namespace.name` collections are installed?
2. Which path are they in: system-wide, user profile, project-local, EE image?
3. Are there **multiple copies of the same name across different collection paths**?
4. Is the current `ansible-core` engine within the collection's supported range?
5. Does the collection depend on other collections or Python/system packages?
6. Does the repository actually reference modules/plugins from that collection?

Ansible searches for collections along configured paths. **A collection appearing in the list but not on the job's actual search path** may not be used. If multiple copies exist across paths, resolution order may cause the job to load a different version than the operator thought was upgraded.

### Checking a specific collection

```bash
ansible-galaxy collection list community.general
ansible-galaxy collection list ansible.posix
```

To know whether a module from a collection can be resolved by Ansible:

```bash
ansible-doc community.general.json_query
ansible-doc ansible.posix.authorized_key
```

**Note:** `community.general.json_query` is a **filter plugin**, not a module. Therefore you must specify the right plugin type:

```bash
ansible-doc -t filter community.general.json_query
ansible-doc -t module ansible.posix.authorized_key
```

If `ansible-doc -t filter ...` finds the plugin, you can only conclude that Ansible in that environment can resolve the filter FQCN; it still **does not prove Python `jmespath` is ready** or that the filter has executed in a real job.

## 9. What is a plugin, and how does it differ from a module and collection?

A **collection** is a distribution package for Ansible content. A **plugin** is a component that extends a specific Ansible behavior. A **module** is the task unit Ansible can invoke in a playbook; several plugin types (such as action, connection, filter) cooperate with modules to execute.

| Type | What is it used for? | Example FQCN or name |
| --- | --- | --- |
| **Module** | Manage file, package, service, API state | `ansible.builtin.copy`, `ansible.builtin.apt` |
| **Action** | Handle controller-side task orchestration logic | `ansible.builtin.copy` has a corresponding action plugin |
| **Connection** | Choose how to connect to a host | `ansible.builtin.ssh`, `ansible.builtin.local`, `ansible.builtin.winrm` |
| **Inventory** | Read/generate hosts and groups | `ansible.builtin.ini`, `ansible.builtin.yaml`, `ansible.builtin.auto` |
| **Callback** | Format/record Ansible events | `ansible.builtin.default` |
| **Strategy** | Decide how tasks and hosts are coordinated | `ansible.builtin.linear`, `ansible.builtin.free` |
| **Lookup** | Read data on controller inside Jinja2 | `ansible.builtin.env`, `ansible.builtin.file` |
| **Filter** | Transform data in Jinja2 | `ansible.builtin.combine`, `community.general.json_query` |
| **Test** | Evaluate conditions in Jinja2 | `ansible.builtin.defined`, `ansible.builtin.match` |
| **Become** | Perform privilege escalation | `ansible.builtin.sudo` |
| **Cache** | Store facts or plugin data via caching | `ansible.builtin.jsonfile` |
| **Vars** | Load/transform variable sources | `ansible.builtin.host_group_vars` |

Every plugin has a **type** and a name. Therefore, knowing only the string `default` or `file` is not enough: there can be multiple plugins with the same name belonging to different types. **Recording the FQCN plus the plugin type**, rather than only a short name, helps cross-reference during upgrades.

A playbook writes:

```yaml
- name: Check Linux connectivity
  hosts: linux
  tasks:
    - name: Verify Python module execution
      ansible.builtin.ping:
```

`ansible.builtin.ping` is a **module**, not a connection plugin. It runs over the connection plugin chosen by the inventory/play, usually SSH for Linux. Changing the connection plugin can break the module even when the module itself did not change.

## 10. Listing and inspecting plugin sources with `ansible-doc`

The `ansible-doc` tool lets you look up **modules and many plugin types** within the exact Ansible environment in use.

```bash
# List modules (the list can be very long).
ansible-doc -t module -l

# List connection and inventory plugins.
ansible-doc -t connection -l
ansible-doc -t inventory -l

# List filter, lookup, and callback plugins.
ansible-doc -t filter -l
ansible-doc -t lookup -l
ansible-doc -t callback -l

# List strategy, become, and cache plugins.
ansible-doc -t strategy -l
ansible-doc -t become -l
ansible-doc -t cache -l
```

To look up **a specific plugin**:

```bash
ansible-doc -t connection ansible.builtin.ssh
ansible-doc -t inventory ansible.builtin.yaml
ansible-doc -t filter ansible.builtin.combine
ansible-doc -t lookup ansible.builtin.env
ansible-doc -t strategy ansible.builtin.linear
```

To view plugin names and source files:

```bash
ansible-doc -t connection -F
ansible-doc -t filter -F
ansible-doc -t inventory -F
```

The `-F` (or `--list_files`) option locates plugin files found in current search paths. It is useful when there are custom plugins with the same name in a project or across multiple collection paths. **Being able to find a file does not mean it has been loaded or executed**; to prove usage, you need to observe tasks and runtime configuration.

If Ansible reports a plugin is not found, check:

- Is the `-t` type correct (module vs filter)?
- Does the FQCN have the right namespace and plugin name?
- Is the collection installed in this runtime/EE?
- Was the plugin renamed/deprecated/redirected according to release notes?
- Do the search path or `enable_plugins` settings allow that plugin?

## 11. Listing available plugins is not enough to know which plugins are used

For example, an EE has 250 modules and 15 connection plugins, yet playbooks invoke only a small subset. When upgrading, build the inventory by **evidence level**:

| Level | Evidence | What can be concluded |
| --- | --- | --- |
| A | `ansible-doc -l` lists the plugin | Plugin **can be found** |
| B | `git grep` finds FQCN/plugin configuration | Project **references** the plugin in source code |
| C | `--syntax-check` or `--list-tasks` resolves structure | Part of the structure **can be parsed** |
| D | Staging job executes the task/connection/filter and passes | Plugin **was used in a real scenario** |
| E | AWX/CI production job has revision, inventory, EE digest, and events | Evidence that plugin belongs to a **specific execution flow** |

Important limitations:

- `--list-tasks` does not necessarily list all tasks dynamically loaded via `include_tasks`/`include_role`.
- `when`, tags, host groups, and runtime variables can cause a plugin to be called only on a rare branch.
- FQCNs can live inside roles, inventory plugin YAML, collection metadata, Jinja2 templates, or another plugin.
- Custom plugins may be called by **short name**, so `git grep` by FQCN will miss them.
- A plugin may be selected **implicitly** from Ansible defaults or `ansible.cfg`.

Therefore, the baseline should have two separate columns: **"installed/resolved"** and **"referenced/executed"**.

## 12. Tracing plugin and module sources from the repository

Within the **project repository you are authorized to inspect**:

```bash
# Search for common namespaces and FQCNs.
git grep -n 'ansible.builtin\|ansible.posix\|community.general' -- .

# Search for connection/strategy/callback/inventory settings.
git grep -n 'ansible_connection\|ansible_network_os\|strategy:\|plugin:' -- .

# Search for templates/filters/lookups and dynamic role calls.
git grep -n 'lookup(\|query(\|include_role:\|include_tasks:' -- .
```

**Limitation:** `git grep` only searches content tracked by Git. It does not see secrets or extra vars from AWX, dynamic inventory fetched from APIs, dynamically loaded tasks outside the repository, untracked files, or runtime configuration outside the project. Furthermore, it is a string search, not a parser that understands all YAML/Jinja2 constructs.

For an existing playbook in the repo, run preliminary checks:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-tasks
```

The files `inventories/staging/hosts.yml` and `playbooks/site.yml` here **are illustrative names**, runnable only if your project actually has them. Verify that the inventory does not accidentally target production. These commands are not a complete test for plugins loaded dynamically at runtime.

### Reading logs to cross-reference resolution sources

When diagnostics on **lab/staging** are needed:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --limit lab-host-01 -vv
```

Higher verbosity can provide clues about plugins, connections, tasks, and module paths. However, **logs are not a complete plugin inventory** and may contain internal paths, hostnames, tokens, or sensitive data. Do not make `-vvvv` the CI default to "collect everything".

## 13. Inventorying inventory plugins and connection plugins

These two plugin types are especially easy to miss because a project may **not invoke them in the task list**.

### Inventory plugin

A dynamic inventory file might contain:

```yaml
---
plugin: amazon.aws.aws_ec2
regions:
  - ap-southeast-1
keyed_groups:
  - key: tags.Environment
    prefix: env
```

This is an example AWS EC2 inventory configuration; **it does not access the cloud on its own without credentials, the collection, and API access**. It requires `amazon.aws` and Python/API dependencies per the plugin version. A `plugin: ...` style inventory shows the **plugin type being configured**.

Check:

```bash
ansible-doc -t inventory amazon.aws.aws_ec2
ansible-inventory -i inventories/staging/aws_ec2.yml --graph
```

Because `ansible-inventory` can actually call cloud APIs / read dynamic inventory, only use authorized credentials and scope. `--list` or `--host` may print hostnames, network addresses, and sensitive variables, so avoid storing uncontrolled dumps.

### Connection plugin

Hosts can use different connections:

```yaml
---
all:
  children:
    linux:
      hosts:
        linux-01:
          ansible_host: 192.0.2.10
      vars:
        ansible_connection: ansible.builtin.ssh

    windows:
      hosts:
        win-01:
          ansible_host: 192.0.2.20
      vars:
        ansible_connection: ansible.builtin.winrm
        ansible_port: 5986
        ansible_winrm_scheme: https
```

The IPs are **documentation example addresses**, not reachable targets. Windows also requires remoting, TLS/certs, and proper authentication.

Check plugin metadata:

```bash
ansible-doc -t connection ansible.builtin.ssh
ansible-doc -t connection ansible.builtin.winrm
```

**Important:** in practice `ansible_connection` can come from `group_vars`/`host_vars`, play vars, extra vars, or an inventory plugin. Reading the initial inventory file does not guarantee you know the **effective value at the task**; when investigating, inspect precedence and the corresponding job launch variables.

## 14. Inventorying filter, lookup, and action plugins

### Filter plugin

Example task:

```yaml
- name: Read host names from structured data
  ansible.builtin.set_fact:
    names: "{{ servers | community.general.json_query('[].name') }}"
```

Involved components include:

- `ansible.builtin.set_fact`: module/action invoked by the task.
- `community.general.json_query`: filter plugin.
- `jmespath`: Python library the filter may require on the **controller/EE**.

Checking only `ansible-doc -t module ansible.builtin.set_fact` will not detect the `jmespath` dependency; you must inspect the full Jinja expression and `ansible-doc -t filter community.general.json_query`.

### Lookup plugin

```yaml
- name: Illustrate reading a non-secret environment variable only
  ansible.builtin.debug:
    msg: "{{ lookup('ansible.builtin.env', 'LANG', default='unset') }}"
```

`ansible.builtin.env` is a lookup in the Ansible controller/EE environment. It does not automatically read environment variables of a remote Linux host. In environments with secrets, **do not use debug to print the entire environment**.

### Action plugin

Action plugins can orchestrate work on the **controller side**, even when the module has effects on the managed node. For example, `ansible.builtin.copy` handles transferring files from the controller to the remote host. When changing collection versions or custom plugins, errors may occur at the action/connection layer rather than in the remote Python module.

In the inventory, clearly note the **module FQCN**, related action plugin (if needed), connection, and dependencies/paths. For a complex task, the dependency graph might look like:

```text
playbook task
    ├── action/module: ansible.builtin.copy
    ├── connection: ansible.builtin.ssh
    ├── privilege escalation: ansible.builtin.sudo
    ├── controller runtime: ansible-core + Python
    └── target: Linux + Python + filesystem permissions
```

## 15. Building a safe and reproducible inventory lab

Organize an illustrative project:

```text
ansible-upgrade-audit/
├── ansible.cfg
├── collections/
│   └── requirements.yml
├── inventories/
│   └── lab/
│       └── hosts.yml
└── playbooks/
    └── smoke-local.yml
```

This lab runs only against **localhost**, helping learners inspect the controller runtime and plugins without opening connections to production.

### `ansible.cfg`

```ini
[defaults]
inventory = ./inventories/lab/hosts.yml
stdout_callback = ansible.builtin.default
```

### `inventories/lab/hosts.yml`

```yaml
---
all:
  children:
    local_test:
      hosts:
        localhost:
          ansible_connection: ansible.builtin.local
```

### `playbooks/smoke-local.yml`

```yaml
---
- name: Check basic controller-side plugins
  hosts: local_test
  gather_facts: false

  vars:
    base_config:
      port: 8080
      logging:
        level: info
        format: json
    overrides:
      logging:
        level: debug

  tasks:
    - name: Merge dictionary using builtin filter
      ansible.builtin.set_fact:
        effective_config: >-
          {{
            base_config
            | ansible.builtin.combine(overrides, recursive=True)
          }}

    - name: Verify filter returns expected data
      ansible.builtin.assert:
        that:
          - effective_config.port == 8080
          - effective_config.logging.level == 'debug'
          - effective_config.logging.format == 'json'

    - name: View non-sensitive environment variable
      ansible.builtin.debug:
        msg: "LANG={{ lookup('ansible.builtin.env', 'LANG', default='unset') }}"
```

This smoke test confirms that builtin plugins and the Ansible runtime can process a simple playbook. **It does not test SSH to managed nodes, WinRM, network device plugins, external collections, secrets, or all project roles.**

### Running the lab

```bash
ansible --version
ansible-doc -t connection ansible.builtin.local
ansible-doc -t filter ansible.builtin.combine
ansible-doc -t lookup ansible.builtin.env

ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/smoke-local.yml --syntax-check

ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/smoke-local.yml
```

Run from the **project root directory** so the paths in `ansible.cfg` and inventory match. If a different `ansible.cfg` takes precedence via `ANSIBLE_CONFIG`, verify the runtime first. This is an educational example, not a claim that the playbook has already been executed in the reader's workspace.

## 16. From "installed" to "in use": building a dependency map

After scanning source code and representative jobs, build a matrix:

| Need in playbook | Module/plugin | Where is it? | Additional dependencies | Evidence |
| --- | --- | --- | --- | --- |
| Linux file management | `ansible.builtin.copy` | `ansible-core` | Suitable remote Python | Role + staging job |
| SSH operations | `ansible.builtin.ssh` | `ansible-core` | SSH client, credentials | Inventory/config + connection logs |
| Firewall management | `ansible.posix.firewalld` | `ansible.posix` | Module dependencies on remote OS | Role + test host |
| JSON filtering with JMESPath | `community.general.json_query` | `community.general` | `jmespath` in controller/EE | Jinja expression + runtime task |
| Dynamic AWS inventory | `amazon.aws.aws_ec2` | `amazon.aws` | Suitable AWS SDK/credentials | Inventory config + inventory sync |
| Windows management | `ansible.windows.win_service` | `ansible.windows` | PowerShell/WinRM and client deps | Windows play + AWX job |
| Network CLI | `ansible.netcommon.network_cli` | `ansible.netcommon` | SSH/terminal plugin per platform | Inventory + network job |

The rows are **illustrative samples**, not proof that a specific project has installed or uses them. For each actual row, confirm the exact version and dependency type against the **module/plugin documentation of the collection in use**.

### How to record confidence levels

An `evidence_level` field can take:

- `installed`: collection/plugin exists in the environment.
- `resolved`: `ansible-doc` finds it with the right FQCN/path.
- `referenced`: project source code/config references it.
- `executed_staging`: executed on lab/staging.
- `executed_production`: has Job ID/revision/EE image and runtime evidence.

Do not promote the level from `installed` to `executed_production` merely because a plugin name appears in a plugin listing report.

## 17. Saving the baseline as a structured record

An inventory sufficient for upgrade review can be written in YAML:

```yaml
---
baseline:
  captured_at: "2030-01-15T02:00:00Z"
  environment: staging
  runtime: execution_environment
  source_revision: "REPLACE_WITH_REAL_COMMIT_SHA"
  execution_environment_image: "REPLACE_WITH_REAL_IMAGE_DIGEST"

  controller:
    ansible_core: "REPLACE_WITH_OBSERVED_VERSION"
    python_version: "REPLACE_WITH_OBSERVED_VERSION"
    python_executable: "REPLACE_WITH_OBSERVED_PATH"
    config_file: "REPLACE_WITH_OBSERVED_PATH"

  collections:
    - fqcn: ansible.posix
      version: "REPLACE_WITH_INSTALLED_VERSION"
      location: "REPLACE_WITH_COLLECTION_PATH"
      evidence: referenced

  plugins:
    - type: connection
      fqcn: ansible.builtin.ssh
      source: "REPLACE_WITH_RESOLVED_PLUGIN_PATH"
      evidence: executed_staging
    - type: filter
      fqcn: ansible.builtin.combine
      source: "REPLACE_WITH_RESOLVED_PLUGIN_PATH"
      evidence: executed_staging

  targets:
    - inventory_hostname: "linux-lab-01"
      os: "REPLACE_WITH_OBSERVED_OS"
      remote_python: "REPLACE_WITH_OBSERVED_REMOTE_PYTHON"
      evidence: "REPLACE_WITH_JOB_ID"
```

**Note:** all `REPLACE_WITH_...` strings are placeholders. Do not copy them into records and call it a real baseline. The date `2030-01-15` is example data only; use the actual timestamp of the collection capture. If not using an EE, record `runtime: virtualenv` or the real environment rather than filling in a nonexistent image digest.

Keep **manifest metadata** separate from sensitive artifacts. In the manifest, avoid storing passwords, raw inventory dumps, SSH private keys, Vault passwords, tokens, or full environment variables. If target machine results must be saved, record only minimal technical data per security policy.

## 18. Locking versions and managing dependency sources

Once you know the exact components **in use**, create or update a `collections/requirements.yml` file:

```yaml
---
collections:
  - name: ansible.posix
    version: "==X.Y.Z"
  - name: community.general
    version: "==A.B.C"
```

`X.Y.Z` and `A.B.C` are **placeholder symbols**: replace them with real versions compatible with `ansible-core` and already tested. You cannot install a manifest that still contains placeholders. In a real environment, you can use:

```bash
ansible-galaxy collection install -r collections/requirements.yml
ansible-galaxy collection list
```

**However, this is an installation/environment-modifying action**, not a read-only inventory step. Only run it when preparing a new environment or during an approved upgrade phase.

Other components to lock separately:

| Dependency | Where managed |
| --- | --- |
| `ansible-core` and `ansible-runner` | Python requirements or EE definition |
| Collections | `collections/requirements.yml` |
| Python libraries | `requirements.txt`, project/collection metadata, appropriate lockfile |
| System packages | Dockerfile/Containerfile, `bindep.txt`, or OS package policy |
| Base image | EE/Containerfile, tag/digest per registry |
| Roles outside collections | Roles requirements, approved version/tag/commit |
| Host OS/Python | Asset inventory, golden image, OS lifecycle policy |
| Custom plugins | Git revision/artifact and the plugin's own path |

**Pinning collection names alone is not enough.** Consider transitive dependencies, base image, Python interpreter, and package repositories as well. A new collection release may require a newer `ansible-core`; a new Python may no longer be supported by an older `ansible-core`.

## 19. Cross-checking the compatibility matrix before upgrading

Ansible's official **Releases and maintenance** page provides the `ansible-core` lifecycle and Python support tables for the **control node and target node**. Numbers change per release, so consult the exact documentation for the **source version** and **target upgrade version**.

Mandatory questions include:

1. Is the target `ansible-core` version still maintained?
2. Is the Python currently in the EE or virtualenv supported by the target engine?
3. Is Python on **Linux managed nodes** within the supported target Python range?
4. Do the project's collections declare support for the new `ansible-core` version?
5. Do modules/connection plugins have deprecations, parameter changes, or removed features?
6. Are Network OS/Windows/Cloud APIs still compatible with the collection and authentication methods?
7. Do Execution Environment Builder/Runner or the AWX platform have specific EE image requirements?

### Sample compatibility table

| Component | Baseline | Candidate | Evidence to verify |
| --- | --- | --- | --- |
| `ansible-core` | Observed version | Target version | Release notes, porting guide |
| Controller Python | Actual interpreter/version | New interpreter/version | Official support matrix |
| Target Python | Per OS/host group | Kept or upgraded | Target support matrix |
| `community.general` | Current version | Planned version | Collection documentation/changelog |
| `ansible.posix` | Current version | Planned version | Module compatibility and requirements |
| Connection plugin | Current SSH/WinRM/NETCONF | New version/plugin | Plugin docs and staging execution |
| EE/CI | Current image digest | Candidate image digest | Build log, smoke test, job ID |

Do not upgrade all layers at once if isolating root causes would be hard. One way to reduce risk is to keep the inventory and playbooks unchanged, build a **candidate EE image** with the new versions, run the same test suite, and compare results before replacing the EE serving production.

## 20. Inventorying custom plugins and redirected/deprecated plugins

Many projects have custom plugin directories such as:

```text
project/
├── filter_plugins/
├── lookup_plugins/
├── callback_plugins/
├── action_plugins/
├── library/
└── collections/
```

These are **common** locations, not an exhaustive or mandatory list for every project. Plugins can reside inside roles or collections and be distributed via separate artifacts.

Before upgrading, record:

- Source file and Git revision of the custom plugin.
- Plugin type, name/FQCN, and where it is called.
- Python imports, Ansible plugin APIs, or configurations the plugin relies on.
- Whether a builtin/collection plugin shares the same name and competes on the search path.
- Whether alias/redirect/deprecation entries are declared in collection metadata.

`ansible-doc -F` and `ansible-doc -t ...` help locate plugins in the installed runtime; combine them with reading project configuration and real testing to confirm which plugin gets selected. A custom plugin that works in an older `ansible-core` may fail in a newer version if internal APIs change.

**Do not replace an FQCN in YAML merely because the new plugin name looks similar**. Read the porting guide and documentation to check semantic changes, especially for network, cloud, security, and custom callbacks.

## 21. Inventorying AWX/Controller and Execution Environments

In AWX/Automation Controller, **Job Details** is where you see which project, inventory, credentials, and EE a specific execution used. The Ansible installation on a developer workstation does not represent this environment.

For each important job, collect:

- **Job ID**, timestamp, Job Template/Workflow.
- **SCM revision** and Project sync state; avoid confusing it with a laptop commit.
- **Inventory** and the host groups actually targeted; identify `--limit`/launch variables if authorized.
- **Execution Environment image/tag/digest** or runtime assigned by Controller.
- **`ansible-core` and Python inside the image**, collections, and plugin sources.
- **Credentials** by type/scope, without capturing secret values.
- **Task/host events**, module errors, deprecation warnings, and health results.

An EE image may contain many collections unused by the job. Conversely, a job can automatically use a plugin via inventory configuration without any FQCN appearing in the playbook. Therefore, keep **actual job information** alongside the image manifest.

### Inspecting directly inside an EE image

If the machine has Podman and running the image is permitted:

```bash
podman run --rm --entrypoint /bin/sh \
  localhost/ansible-ee-lab:0.1 \
  -c 'ansible --version && ansible-galaxy collection list'
```

The image `localhost/ansible-ee-lab:0.1` is an example; replace it with the real tag/digest of the runtime under inspection. This command **only checks the image you specify**; it does not prove a Controller job used that exact image. You must also inspect runtime env/volume mounts/collection paths when the job launches.

Do not mount SSH private keys, Vault passwords, or production credentials into a container merely to check versions.

## 22. Before-and-after upgrade checks

A verification suite should escalate in impact level:

| Level | Action | Goal |
| --- | --- | --- |
| 1 | `ansible --version`, Python, collection list | Is the runtime using the exact candidate versions? |
| 2 | `ansible-config dump --only-changed` | Did config/plugin paths change unexpectedly? |
| 3 | `ansible-doc -t ...` for key FQCNs | Are modules/plugins still resolved? |
| 4 | `ansible-playbook --syntax-check` | Are there clear parsing/syntax/deprecation errors in playbooks? |
| 5 | `--list-hosts` and `--list-tasks` | Did expected host/task scope change? |
| 6 | Localhost smoke test | Do minimal builtin filters/lookups/actions still work? |
| 7 | Molecule/unit/integration tests | Do roles and plugins behave as expected? |
| 8 | `--check --diff` when safe | Predict changes on staging |
| 9 | Real canary/staging run | Do connections, packages, services, and APIs work? |
| 10 | Limited rollout, health checks | Is the candidate safe in a broader environment? |

**Limitations of `--check`:** not every module supports check mode, and tasks with `check_mode: false` can execute for real even during `--check`. `--diff` can expose sensitive configuration content. Do not use those options in production as a "risk-free" test without reading the playbook and organizational policy.

### Saving comparison evidence

A record should contain:

```text
Change ID / PR:
Commit SHA:
Source EE digest / candidate EE digest:
Source ansible-core / candidate ansible-core:
Source Python / candidate Python:
Collection version differences:
Plugin changed/redirected/removed:
Inventory and targeted hosts:
Syntax + smoke + role test results:
Staging Job ID / outcome:
Rollback image/version:
Reviewer and approval:
```

Record only **what was actually observed**. If staging has not been run yet, mark the status as "unverified" rather than filling in "PASS" by assumption.

## 23. Diagnostic scenario: failure after switching EE

Suppose the team replaces the old EE with a new image. Normal Linux playbooks still run, but a job using `community.general.json_query` fails while processing API data.

### Recommended investigation path

1. Retrieve the AWX Job ID, SCM revision, and **EE digest of the failed job**.
2. In both the **old image and new image**, record `ansible --version`, `python --version`, and the collection list.
3. Use `ansible-doc -t filter community.general.json_query` to confirm the filter resolves in the new image.
4. Check the Python interpreter in the image and the `jmespath` dependency by importing it in that exact Python.
5. If the package is missing or incompatible, update `requirements.txt`/EE definition and build a new candidate image; do not run `pip install` directly inside a production job container.
6. Run a smoke test containing the Jinja filter and assertions in staging.
7. Roll out the candidate in a controlled manner, keeping the ability to revert to the previous digest.

### Evidence distinction table

| Observation | Valid conclusion |
| --- | --- |
| Collection appears in `ansible-galaxy collection list` | Collection is installed/found on a path |
| `ansible-doc -t filter ...` succeeds | Filter FQCN resolves and has documentation |
| `import jmespath` succeeds in EE Python | Python dependency exists in the tested interpreter |
| Smoke test with `json_query` passes | Filter works with test data |
| Real staging job passes | Plugin worked in the staging scenario |
| Production job passes with health checks | Stronger evidence for that specific operational flow |

Do not infer that "all collections are compatible" from a single smoke test; verify the branches and platforms actually within the upgrade scope.

## 24. Common inventorying pitfalls

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Laptop reports new Ansible, AWX job still uses old | AWX runs a different EE | Check image/tag/digest in Job Details |
| `python3 -m pip show ansible-core` finds nothing yet `ansible` runs | `ansible` uses a different interpreter/venv | Check `ansible --version`, executable, and Python path |
| `ansible-galaxy collection list` shows collection but `ansible-doc` cannot resolve | Different search path, namespace/version, or runtime | Check the exact environment and paths |
| `ansible-doc community.general.json_query` reports no such module | Filter queried under the wrong plugin type | Use `ansible-doc -t filter ...` |
| Plugin found but task fails Python import | Missing package or wrong Python interpreter | Check dependencies in the exact runtime |
| Collection version differs between two CI runners | Unpinned requirements, different cache/EE | Use identical artifacts/versions/digests |
| `ansible-inventory` returns different host groups | Inventory plugin, cache, source order, credentials | Compare sources/plugins and configuration |
| `ansible_user`/connection differs from expected | Inventory/extra vars have higher precedence | Check effective variables and launch inputs |
| Remote module fails with Python syntax error | Target Python too old for supported range | Read target Python support matrix, prepare host |
| Jinja filter works on laptop but fails in EE | Different Python/filter collections | Run smoke test inside the EE |
| Callback output differs after upgrade | Callback plugin/deprecation/config changed | Record version and `stdout_callback` |
| High verbosity exposes secrets | Logs contain sensitive vars/module output | Redact data, protect logs, and use `no_log` |

## 25. Security and scope when establishing a baseline

A technical inventory may contain hostnames, IP addresses, accounts, key paths, internal endpoints, and connection logs. You must:

- Only inventory **authorized environments** and scope commands to lab/approved inventory.
- Never run `pip install --upgrade`, `ansible-galaxy collection install`, or modify `ansible.cfg` during the observation step.
- Never record Vault passwords, SSH keys, API tokens, extra vars containing secrets, or full inventory contents in artifacts.
- Use `no_log: true` for sensitive tasks; avoid printing `hostvars[inventory_hostname]` or the entire environment.
- Store manifests in access-controlled locations, separating metadata from evidence that contains sensitive data.
- When running `-vvv`/`-vvvv`, review credential exposure risks beforehand and restrict artifact logs.
- Verify collection and image sources/publishers, especially when upgrading connection plugins or cloud APIs.

**You do not need production credentials to find the `ansible-core` or collection versions of an EE image.** Use read-only commands inside the image. To prove a plugin works in production, select evidence sources according to RBAC and organizational policy.

## 26. Practice exercises

### Exercise A — Two different Pythons

A CI runner shows:

```text
python3 --version            → Python A
ansible --version            → ansible-core X; Python B
python3 -m pip show jmespath → package exists
```

Yet the task `community.general.json_query` reports `jmespath` cannot be found.

**Question:** Can you conclude the filter is broken?

**Suggested answer:** Not yet. Python A and B are different; a dependency present in Python A is not guaranteed to be visible to Python B. Check Ansible's interpreter in the EE/venv, import `jmespath` in that exact interpreter, and verify the filter FQCN with `ansible-doc -t filter`.

### Exercise B — Installed but unused collection

`ansible-galaxy collection list` shows `community.docker`, yet the repository currently manages only Linux configurations via `ansible.builtin.copy` and `ansible.builtin.service`.

**Question:** Can you list `community.docker` under "in use"?

**Suggested answer:** You can only record it as **installed**. Check whether source code/roles/CI jobs reference or use `community.docker`, and if so, record the corresponding evidence level. An installed collection does not prove the project needs it.

### Exercise C — Plugin found in two paths

A machine has two copies of `ansible.posix` across two collection paths; after an upgrade, `ansible-galaxy collection list` shows the new version, yet jobs behave like the old version.

**Question:** What should you check?

**Suggested answer:** Verify the **actual runtime** (EE/laptop), collection path order, resolved FQCN, and source file via `ansible-doc -F` if applicable; record the actual version/path and retest in the job's exact environment. Do not rely solely on the new version appearing in one install path.

### Exercise D — Managed host Python too old

The controller upgrades `ansible-core` successfully and syntax-check passes. Some older Linux hosts fail to run `ansible.builtin.setup`.

**Question:** Why wasn't upgrading controller Python enough?

**Suggested answer:** Remote Linux modules need compatible Python **on the managed node**. Check the target Python support matrix for the new `ansible-core` version, use `raw` in the lab if appropriate to observe available Python, then plan interpreter/OS remediation. Syntax-check does not execute remote modules.

### Exercise E — Callback and inventory plugin

After switching EE, AWX displays different output and cloud inventory is missing a host group.

**Question:** What additional items should be inventoried?

**Suggested answer:** Callback plugin and `stdout_callback`, inventory plugin FQCN/version, inventory plugin configuration, cache and Python/cloud SDK dependencies, plus the job's EE digest/SCM revision. Inspect real inventory sync and events; do not jump to blaming `ansible-core`.

## 27. Pre-upgrade approval inventory checklist

- [ ] Identified the **exact job execution runtime**: laptop/venv/CI/EE/AWX.
- [ ] Recorded `ansible-core` version, Python executable, and Python version in the runtime.
- [ ] Recorded effective `ansible.cfg`, config/collection/plugin paths, and environment overrides.
- [ ] Distinguished the `ansible` package from `ansible-core`, and identified the distribution source.
- [ ] Listed collections with **name, version, path** from the real environment.
- [ ] Listed FQCNs actually referenced by the project, without equating them with available plugins.
- [ ] Used `ansible-doc` to verify modules and exact plugin types.
- [ ] Reviewed connection, inventory, filter, lookup, callback, strategy, become, and custom plugins.
- [ ] Identified Python/system dependencies of critical modules/plugins.
- [ ] Inventoried Python/OS on **Linux managed nodes** and PowerShell/network OS requirements on other platforms.
- [ ] Recorded inventory sources, host groups, config/vars plugins, and AWX/CI extra var sources.
- [ ] Captured SCM revision, EE image digest, Job ID, and representative smoke/integration test results.
- [ ] Cross-checked source/candidate versions against official support matrices and porting guides.
- [ ] Pinned appropriate versions in requirements/EE definitions, distinguishing baseline from candidate.
- [ ] Checked syntax, host lists, smoke tests, and critical branches on staging.
- [ ] Prepared an image/version rollback plan and remediation for incompatible hosts/plugins.
- [ ] Avoided collecting or publishing secrets, inventory dumps, or unprotected verbose logs.
- [ ] Report reflects **real evidence**, explicitly marking unverified fields rather than guessing.

## Key takeaways

- **Pre-upgrade inventory** must cover `ansible-core`, Python, collections, and **plugins in use**, not just `ansible --version`.
- **Execution location determines dependencies**: Python/collections in the controller/EE differ from Python on remote Linux or PowerShell on Windows.
- **Installed, resolved, referenced, and executed are four distinct levels of evidence**.
- `ansible-galaxy collection list` shows names/versions/paths, `ansible-doc -t` looks up the exact plugin type, and `-F` locates source files.
- **Connection, inventory, filter, and callback plugins can operate without appearing as module tasks**; review configuration, inventory, and Jinja2 expressions.
- **A baseline with revision/digest/Job ID and manifest** enables before-and-after comparison; pinning versions and testing on staging reduce risk.
- **Do not confuse syntax-check with runtime verification**, and do not include secrets in inventory reports.

### References

- [Ansible — ansible command-line tool](https://docs.ansible.com/projects/ansible/latest/cli/ansible.html): version, config file, Python, and module search path.
- [Ansible — ansible-doc](https://docs.ansible.com/projects/ansible/latest/cli/ansible-doc.html): look up modules/plugins by type, `--list`, and `--list_files`.
- [Ansible — ansible-galaxy](https://docs.ansible.com/projects/ansible/latest/cli/ansible-galaxy.html): `collection list`, installing collections, and CLI options.
- [Ansible — Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html): `requirements.yml`, version constraints, and collection paths.
- [Ansible — ansible-config](https://docs.ansible.com/projects/ansible/latest/cli/ansible-config.html): reading active configuration and settings.
- [Ansible — Releases and maintenance](https://docs.ansible.com/projects/ansible/latest/reference_appendices/release_and_maintenance.html): Python support matrix for controller/target and `ansible-core` lifecycle.
- [Ansible — Connection plugins](https://docs.ansible.com/projects/ansible/latest/plugins/connection.html): plugin selection and `ansible-doc -t connection`.
- [Ansible — Inventory plugins](https://docs.ansible.com/projects/ansible/latest/plugins/inventory.html): inventory plugin types, caching, and `ansible-doc -t inventory`.
- [Ansible — Plugin overview](https://docs.ansible.com/projects/ansible/latest/plugins/plugins.html): plugin types, naming, and usage.
- [Ansible — Execution Environments](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/): runtime dependencies and EE images.
- [Ansible — Validating tasks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): check/diff mode limitations.
