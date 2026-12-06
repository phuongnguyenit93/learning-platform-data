# Calling Modules Using Fully Qualified Collection Names (FQCN)

When writing Ansible playbooks, each task typically invokes a **module** to inspect or modify the state of managed machines. Rather than writing short names like `copy`, `service`, or `ping`, you can call a module by its **Fully Qualified Collection Name** (**FQCN**), such as `ansible.builtin.copy`.

An FQCN indicates which **namespace** and **collection** a module belongs to. This tells readers exactly which component is being used, reduces confusion between modules with identical short names, and makes playbooks and roles easier to share across projects or environments.

This lesson belongs to the **Playbook** chapter of the Ansible infrastructure configuration automation module. Once you understand host selection in inventory and SSH connections, you will use FQCNs to invoke modules explicitly; this serves as the foundation for working with collections, roles, Jinja2 variables, Vault, and pre-change verification.

**Objective:** You will be able to read the `namespace.collection.module` structure, write playbooks using FQCNs for built-in and external collection modules, verify module resolution, diagnose errors, and understand why FQCNs must be paired with collection version management.

## 1. What Is an FQCN?

In the Ansible ecosystem, modules are organized into **collections**. A module FQCN typically has three parts:

```text
ansible.builtin.copy
   |      |     |
   |      |     +-- module name
   |      +-------- collection name
   +--------------- namespace
```

**Formula:** `namespace.collection.module_name`.

Common examples:

| FQCN | Source | Typical Purpose |
| --- | --- | --- |
| `ansible.builtin.ping` | Built-in collection in `ansible-core` | Test connectivity and ability to run modules on a host |
| `ansible.builtin.copy` | `ansible-core` | Copy content or files from control node to target machine |
| `ansible.builtin.template` | `ansible-core` | Render a Jinja2 template and deploy the output to target machine |
| `ansible.builtin.file` | `ansible-core` | Manage state and permissions of files, directories, and symlinks |
| `ansible.builtin.package` | `ansible-core` | Manage packages via the appropriate package manager |
| `ansible.builtin.service` | `ansible-core` | Manage service state |
| `ansible.builtin.debug` | `ansible-core` | Display information when testing playbooks |
| `ansible.posix.authorized_key` | `ansible.posix` collection | Manage public keys in `authorized_keys` |
| `community.general.ufw` | `community.general` collection | Manage UFW rules on supported systems |

The last two entries come from **collections outside `ansible-core`**; they are not guaranteed to be present in every Ansible environment by default. Before using them, confirm the collection and its dependencies are installed at the right version.

### 1.1. Three Parts of a Name

- **Namespace** is the identifier of the organization or publisher, such as `ansible` or `community`. Do not confuse it with an inventory host group or an OS namespace.
- **Collection** is the packaging unit for Ansible content, capable of holding modules, plugins, roles, and documentation—for example `builtin`, `posix`, or `general`.
- **Module name** is the specific module name, such as `copy`, `ping`, or `authorized_key`.

The parts are joined by dots, not `/` or `:`. In a YAML task, the `:` is placed **after the entire FQCN** because the FQCN is the mapping key.

### 1.2. How Does an FQCN Differ from a Short Name?

Both forms below can invoke the same built-in module in a typical Ansible environment:

```yaml
# Short-name syntax
- name: Check connectivity
  ping:

# FQCN syntax
- name: Check connectivity
  ansible.builtin.ping:
```

The short name `ping` must be resolved by Ansible through plugin/collection search paths. `ansible.builtin.ping` explicitly identifies the module from `ansible.builtin`. Reading the playbook immediately tells you it comes from the built-in module set.

**What an FQCN does not do:** It does not select hosts, configure SSH, escalate privileges, or automatically make a module idempotent. Those behaviors remain governed by inventory, plays, connection configuration, and the characteristics of the module itself.

## 2. Syntax for Calling Modules with FQCN in a Playbook

Here is a minimal playbook:

```yaml
---
- name: Check connectivity and system file
  hosts: web
  gather_facts: false

  tasks:
    - name: Verify host can run Ansible modules
      ansible.builtin.ping:

    - name: Read status of /etc/os-release file
      ansible.builtin.stat:
        path: /etc/os-release
      register: os_release_info

    - name: Print check result
      ansible.builtin.debug:
        msg:
          inventory_host: "{{ inventory_hostname }}"
          os_release_exists: "{{ os_release_info.stat.exists }}"
```

Identify the structure:

```text
Play (hosts: web)
  |
  +-- tasks
       |
       +-- Task 1: ansible.builtin.ping
       |           (no parameters needed)
       |
       +-- Task 2: ansible.builtin.stat
       |           path: /etc/os-release
       |           register: os_release_info
       |
       +-- Task 3: ansible.builtin.debug
                   msg: ...
```

`tasks` is a **list** of tasks. Within each task, `name` is the description, while `ansible.builtin.ping`, `ansible.builtin.stat`, and `ansible.builtin.debug` are **module invocation keys**. Parameters are indented beneath their corresponding module key.

`register` is an Ansible **task keyword** that saves module output into `os_release_info`; it is not a parameter of `stat`. Likewise, `when`, `become`, `tags`, and `changed_when` are task keywords and must not be placed inside module parameters.

For a module with no required parameters such as `ansible.builtin.ping`, you can write:

```yaml
- name: Check connectivity
  ansible.builtin.ping:
```

There is no need to wrap the name in `module:`. Putting a `:` after the full name declares that the task invokes that module.

### 2.1. Module and Parameters Are Two Different Layers

A task creating a lab directory:

```yaml
- name: Create lab directory
  ansible.builtin.file:
    path: /tmp/ansible-fqcn-demo
    state: directory
    mode: "0755"
```

Here:

| Component | Role |
| --- | --- |
| `ansible.builtin.file` | **Module FQCN** |
| `path` | Parameter of `file` module: resource path |
| `state` | Parameter of `file` module: desired state |
| `mode` | Parameter of `file` module: file/directory permissions |
| Task `name` | Descriptive label, not a module name |

Using an FQCN **does not change parameter names or meanings**. For example, `ansible.builtin.copy` still uses `src`, `dest`, `content`, `owner`, `group`, and `mode` per the module's documentation. Do not guess parameters from the FQCN alone; consult the module's own documentation.

### 2.2. Multiple Tasks with Multiple FQCNs

```yaml
---
- name: Configure lab files on Linux
  hosts: web
  gather_facts: false

  tasks:
    - name: Ensure lab directory exists
      ansible.builtin.file:
        path: /tmp/ansible-fqcn-demo
        state: directory
        mode: "0755"

    - name: Write sample configuration file
      ansible.builtin.copy:
        dest: /tmp/ansible-fqcn-demo/app.conf
        content: |
          app_name=demo
          environment=lab
        mode: "0644"

    - name: Inspect configured file attributes
      ansible.builtin.stat:
        path: /tmp/ansible-fqcn-demo/app.conf
      register: demo_config

    - name: Print file status
      ansible.builtin.debug:
        msg: "File exists: {{ demo_config.stat.exists }}"
```

Running this playbook twice on a test VM lets you observe the difference between **state-changing** tasks (`file`, `copy`) and **read-only/display** tasks (`stat`, `debug`). Once the file and directory are in the desired state, state-managing modules generally report `changed: false` on subsequent runs.

### 2.3. Not Every YAML Key in a Task Uses an FQCN

Example:

```yaml
- name: Report status
  become: false
  when: inventory_hostname in groups['web']
  ansible.builtin.debug:
    msg: "Checking {{ inventory_hostname }}"
```

`become` and `when` are task keywords; they have no forms like `ansible.builtin.become` or `ansible.builtin.when` in a task. A common mistake is trying to add namespaces to **every** YAML key instead of only the module/plugin names Ansible identifies by FQCN.

## 3. Why Prefer FQCNs When Writing Playbooks?

### 3.1. Avoid Ambiguity When Multiple Collections Share Module Names

An environment can have many collections installed. Different collections may define modules or plugins with identical short names. Writing only `copy:` does not tell readers exactly which implementation you intend to call if the resolution context changes.

Writing `ansible.builtin.copy:` clarifies the module comes from `ansible.builtin`. Writing `ansible.posix.authorized_key:` shows a dependency on the `ansible.posix` collection.

### 3.2. Easier Reading and Documentation Lookup

When a task reports an error in `community.general.ufw`, maintainers can immediately look up documentation for the `community.general` collection and `ufw` module. With a short name, they first have to figure out where the module was resolved from.

### 3.3. Reduce Dependence on Short-Name Search Mechanisms

In some playbooks or roles, the `collections:` keyword can influence how Ansible resolves plugins **when short names are used**. FQCNs directly specify the intended collection and avoid many implicit search-path changes.

### 3.4. Convenient for Sharing Roles and Automated Checks

A role may be reused across projects with different inventories or installed collections. Using FQCNs makes task dependencies explicit in code. Linters and code reviews can also easily flag non-explicit module calls.

**Important limitation:** An FQCN specifies the **name of the Ansible content**, not a pinned **version** of that content. If two control machines have different versions of `ansible.posix` or `community.general` installed, the same FQCN can still run with different behavior or compatibility requirements. Reproducibility requires managing versions of `ansible-core` and collections.

## 4. Built-in Modules vs. External Collections

### 4.1. Modules in `ansible.builtin`

Modules in the `ansible.builtin` namespace/collection ship alongside a compatible `ansible-core`. Example:

```yaml
- name: Check connectivity
  ansible.builtin.ping:

- name: Inspect variable
  ansible.builtin.debug:
    var: inventory_hostname
```

For these modules, you normally do not need to run `ansible-galaxy collection install ansible.builtin`. They are included with the `ansible-core` environment.

However, having a module in `ansible-core` does not mean the target host meets all prerequisites. For example, `ansible.builtin.ping` normally requires compatible Python on a Linux target. Package or service modules require the right OS, system tools, and privileges.

### 4.2. Modules in External Collections

Suppose you need to manage SSH public keys using `ansible.posix.authorized_key`:

```yaml
---
- name: Grant public key to lab account
  hosts: web
  become: true

  tasks:
    - name: Ensure public key is authorized for login
      ansible.posix.authorized_key:
        user: deploy
        state: present
        key: "{{ deploy_public_key }}"
```

In this example:

- The module's FQCN is **`ansible.posix.authorized_key`**.
- The **`ansible.posix`** collection must be available on the control node or execution environment running Ansible.
- The `deploy_public_key` variable must be defined and hold a valid public key according to your lab access policy.
- The `deploy` account must exist on the target host, and `become` privilege escalation must be properly authorized.

Do not run this playbook in a live environment without authorization to modify access controls. This example illustrates an FQCN outside `ansible.builtin` and does not require modifying SSH keys in the main exercise.

You can install `ansible.posix` with:

```bash
ansible-galaxy collection install ansible.posix
```

Verify:

```bash
ansible-galaxy collection list
ansible-doc -t module ansible.posix.authorized_key
```

The install and list commands operate on the **active Ansible environment**; they do not install Python or OS packages on managed nodes.

### 4.3. `ansible` and `ansible-core` Are Not Identical

`ansible-core` provides the core engine and built-in modules/plugins. The community `ansible` package typically bundles `ansible-core` together with many additional collections per release. Do not assume an environment with `ansible-core` installed automatically includes `community.general` or `ansible.posix`.

Therefore, rather than only asking "Is Ansible installed?", when a playbook calls external FQCNs you must also ask: "**Is the corresponding collection installed at the right version?**"

## 5. Module Resolution and the `collections` Keyword

### 5.1. When Using Short Names

Ansible has plugin resolution rules based on context, collection search paths, and installed content. Example:

```yaml
---
- name: Example with short name
  hosts: web
  collections:
    - ansible.posix

  tasks:
    - name: Manage public key
      authorized_key:
        user: deploy
        key: "{{ deploy_public_key }}"
        state: present
```

In this play, `collections:` supplies a search context for short plugin/module names. However, that keyword **does not install collections**, does not create `deploy_public_key`, and does not guarantee all roles called from the play share the same search path.

For the same goal, writing explicitly:

```yaml
- name: Manage public key
  ansible.posix.authorized_key:
    user: deploy
    key: "{{ deploy_public_key }}"
    state: present
```

is usually easier to read and audit. In projects with multiple collections or maintainers, prefer FQCNs instead of inferring short-name resolution context.

### 5.2. FQCN Does Not Bypass Collection Loading Rules

Suppose a task specifies `community.general.ufw` while the environment lacks `community.general`. Writing the full name **does not download the module from the network automatically**. Ansible must still locate a compatible collection in the configured collection paths of the running environment.

A task can also fail even after the module is found: missing Python libraries or OS tools on the target machine, invalid parameters, missing sudo rights, or an unsupported OS. Thus you must distinguish **module resolution errors** from **module execution errors**.

### 5.3. FQCNs Also Apply to Other Plugin Types

Collections can contain not just modules, but also filters, lookups, connection plugins, callbacks, and other plugin types. They follow their own naming rules, and many support full qualification.

Example with a task module:

```yaml
- name: Create file on target machine
  ansible.builtin.copy:
    dest: /tmp/example.txt
    content: "hello\n"
```

Here, `ansible.builtin.copy` is the **module name invoked as the task action**. Not every dotted expression in Jinja2 is a module. When looking up documentation with `ansible-doc`, specify the right plugin type (`-t module`, `-t lookup`, etc.) as needed.

## 6. Using FQCNs with Roles, Tasks, and Jinja2

### 6.1. Modules Still Use FQCNs When Tasks Are Moved into Roles

A role named `web` might have `roles/web/tasks/main.yml`:

```yaml
---
- name: Ensure web configuration directory exists
  ansible.builtin.file:
    path: /tmp/ansible-fqcn-web
    state: directory
    mode: "0755"

- name: Write notice from Jinja2 variable
  ansible.builtin.copy:
    dest: /tmp/ansible-fqcn-web/notice.txt
    content: "Application: {{ app_name }}\n"
    mode: "0644"
```

The first task manages the directory; the second uses the Jinja2 variable `{{ app_name }}` to generate content. The FQCN **identifies the module**, whereas `app_name` may come from role defaults, `group_vars`, `host_vars`, or another variable source.

To invoke the role from a playbook, that uses its own syntax:

```yaml
---
- name: Configure web hosts
  hosts: web
  roles:
    - role: web
```

Role names under `roles:` and module FQCNs inside `tasks` are distinct concepts. A role packaged inside a collection can also have its own fully qualified name, though this lesson focuses on **module FQCNs**.

### 6.2. Using the `template` Module with Jinja2

```yaml
- name: Generate configuration file from Jinja2
  ansible.builtin.template:
    src: templates/app.conf.j2
    dest: /tmp/ansible-fqcn-demo/app.conf
    mode: "0644"
```

Here, `ansible.builtin.template` is the module, while `templates/app.conf.j2` is a template that must exist on the control node per Ansible's file lookup rules. Using an FQCN does not create the template file or its required variables. In real deployments, ensure templates, destination directories, and permissions are properly configured.

### 6.3. FQCNs Aid Traceability When Multiple Roles Use Similar Modules

For example, several roles may create files, manage services, or check configurations. Having tasks explicitly specify `ansible.builtin.copy`, `ansible.builtin.service`, and `ansible.builtin.stat` brings consistency during reviews. When upgrading Ansible or adding collections, you can search by FQCN string to assess impact and check compatibility docs.

## 7. Verifying Modules and Documentation Before Running

Before writing or editing tasks, verify that the module exists in your active Ansible environment and review its parameters.

### 7.1. Checking the Tooling

```bash
ansible --version
ansible-galaxy collection list
```

`ansible --version` shows the `ansible-core` version, active configuration file, and module/collection search paths. `ansible-galaxy collection list` displays collections visible to the tool at runtime.

### 7.2. Looking Up Documentation by FQCN

```bash
ansible-doc -t module ansible.builtin.copy
ansible-doc -t module ansible.builtin.stat
ansible-doc -t module ansible.posix.authorized_key
```

Module documentation details usage, parameters, defaults, system requirements, check/diff mode support, and examples. If `ansible-doc` reports it cannot find `ansible.posix.authorized_key`, check `ansible.posix` installation, the active environment, and collection paths.

To list modules visible to `ansible-doc`:

```bash
ansible-doc -t module -l
```

The list can be long; in large projects, querying a specific FQCN is usually faster.

### 7.3. Checking Playbook Syntax

```bash
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --list-hosts
```

`--syntax-check` catches many YAML errors, task formatting issues, and module/collection resolution problems at parse time. However, it **does not guarantee** SSH connectivity, execution privileges, or module success on target machines. `--list-hosts` confirms the host set selected from inventory.

When previewing configuration changes and supported by the modules:

```bash
ansible-playbook -i inventory.ini site.yml \
  --limit web01 --check --diff
```

`--check` only simulates according to each module's capabilities; `--diff` shows diffs for supported modules. Neither guarantees complete simulation of every change. Run for real only after verifying scope and task suitability.

## 8. Managing Collection Versions for Reproducible FQCN Behavior

Using an FQCN identifies a module by name, but **the name does not pin a fixed version**. For instance, `ansible.posix.authorized_key` in two different environments could come from two different collection versions.

For projects requiring dependency control, declare collections in `collections/requirements.yml`:

```yaml
---
collections:
  - name: ansible.posix
    version: "==2.1.0"
  - name: community.general
    version: "==9.5.0"
```

The version numbers above are **examples illustrating version-pinning syntax**, not universal recommendations for every project. Choose versions that **actually exist and are compatible** with your `ansible-core` version, following your project's testing policy.

After selecting appropriate versions, install them with:

```bash
ansible-galaxy collection install -r collections/requirements.yml
```

Re-verify:

```bash
ansible-galaxy collection list
ansible-doc -t module ansible.posix.authorized_key
```

Some environments run Ansible inside an **Execution Environment (EE)** or container; collections must be packaged **inside that execution environment itself**. Installing on a personal workstation will not automatically make a collection appear in another EE.

Factors to control for reproducibility:

| Component | Risk If Uncontrolled |
| --- | --- |
| `ansible-core` version | Built-in modules, parameters, and behaviors can change across versions |
| Collection version | Identical FQCNs can still resolve to different implementations |
| Collection path / EE | Execution host cannot find collections installed elsewhere |
| Module dependencies | Modules may require additional tools, libraries, or compatible OSes |
| Inventory and variables | Same module with different hosts/parameter values yields different states |

You do not need to list a collection in `requirements.yml` merely because a playbook uses `ansible.builtin.ping` or `ansible.builtin.copy`; those modules belong to `ansible-core`, controlled by your Ansible installation version.

## 9. Common Errors When Calling FQCNs

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| `couldn't resolve module/action 'ansible.posix.authorized_key'` | Collection not installed, misspelled FQCN, or Ansible searching another collection path | `ansible-galaxy collection list`, `ansible-doc -t module ansible.posix.authorized_key` |
| `couldn't resolve module/action` for built-in module | Misspelled FQCN, wrong Ansible environment, or malformed task syntax | Compare name with `ansible-doc`, check `ansible --version` |
| `conflicting action statements` | One task declares two modules/actions directly | Each task invokes one primary action; split into separate tasks |
| `unsupported parameters` | Misspelled parameter or passing a parameter unsupported by that module | Look up parameters for the exact FQCN and module version |
| `UNREACHABLE!` | Host connection failed, unrelated to FQCN | Check inventory, IP/DNS, SSH, user, key, port |
| `FAILED!` due to permissions | Module resolved, but account lacks privileges | Check `become`, sudo, file/service permissions |
| Works on one machine, missing module on another | Different collections/EE/`ansible-core` | Compare versions and collection paths across execution environments |
| Task `SKIPPED` under `--check` | Module lacks or only partially supports check mode | Consult module docs; do not infer a real run will succeed |
| Short-name command invokes wrong implementation | Search path or installed collections changed | Switch to explicit FQCN; check which module code actually resolves |
| `ansible-doc` finds it, yet task still fails | Missing managed-node dependency, undefined variable, wrong path, or permissions | Read actual module error output; check target host prerequisites |

Example troubleshooting flow:

```text
Reports couldn't resolve module/action
               |
               v
Verify exact namespace.collection.module?
               |
               v
Run ansible-doc -t module <FQCN>
               |
        +------+------+
        |             |
   Not found        Found
        |             |
        v             v
Check installed      Check parameters,
collection/paths     variables, privileges,
and versions         connections, and target deps
```

Start from the **specific error message** rather than arbitrarily replacing full names with short names. Short names can mask collection lookup issues or cause Ansible to resolve a different implementation.

## 10. Hands-On Exercise: Migrating from Short Names to FQCNs

**Context:** You have a control node running Ansible and an authorized Linux lab machine. SSH and Python are working on the target host. To illustrate the syntax, create `inventory.ini`:

```ini
[web]
web01 ansible_host=192.0.2.11 ansible_user=deploy
```

This IP is illustrative only; replace it with the **real IP or DNS name of your lab VM** when connecting.

### Step 1 — Identify short-name modules

Suppose the initial playbook is written as:

```yaml
---
- name: Check web hosts
  hosts: web
  gather_facts: false
  tasks:
    - name: Ping Ansible
      ping:

    - name: Check configuration file
      stat:
        path: /etc/os-release
      register: file_status

    - name: Print result
      debug:
        msg: "{{ file_status.stat.exists }}"
```

Locate the three modules: `ping`, `stat`, and `debug`. These are short names for built-in modules with corresponding FQCNs.

### Step 2 — Rewrite using FQCNs

Save as `site.yml`:

```yaml
---
- name: Check web hosts using FQCN
  hosts: web
  gather_facts: false

  tasks:
    - name: Verify Ansible can run modules
      ansible.builtin.ping:

    - name: Check /etc/os-release file
      ansible.builtin.stat:
        path: /etc/os-release
      register: file_status

    - name: Print result per inventory host
      ansible.builtin.debug:
        msg:
          host: "{{ inventory_hostname }}"
          file_exists: "{{ file_status.stat.exists }}"
```

In this version, you only changed **how modules are identified** and formatted the output more clearly; the work remains checking connectivity, inspecting the file, and printing information.

### Step 3 — Check environment and syntax

```bash
ansible --version
ansible-doc -t module ansible.builtin.ping
ansible-doc -t module ansible.builtin.stat
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --list-hosts
```

Inspect the `--list-hosts` output to confirm only `web01` is selected. If the inventory has extra hosts or mismatches the group, fix the lab inventory before running.

### Step 4 — Run against the lab machine

```bash
ansible-playbook -i inventory.ini site.yml --limit web01
```

If using a dedicated SSH key, add `--private-key <key-path>` per your environment's policy. A successful run typically yields `ping: pong` and `file_exists: true` if the target has `/etc/os-release`. The `stat` and `debug` tasks make no file changes.

**Do not skip verification just because syntax passes:** You still need a lab VM with valid connectivity. If no target machine is available yet, `ansible-doc` and `--syntax-check` remain useful checks on the control node.

### Step 5 — Inspect a module from an external collection

Open the documentation for `ansible.posix.authorized_key`:

```bash
ansible-doc -t module ansible.posix.authorized_key
```

If the tool cannot find the module, check `ansible.posix` and install a compatible version following your project's workflow. You do not need to edit `authorized_keys` to complete this lab; the objective here is to **distinguish built-in modules from modules requiring a separate collection**.

## 11. Self-Check Questions

**Question 1.** In `community.general.ufw`, which parts are the namespace, collection, and module?

**Question 2.** When writing a task calling `ansible.builtin.copy`, where does the `:` go?

**Question 3.** Can you write `ansible.builtin.when:` instead of `when:` in a task?

**Question 4.** Why might `ansible.posix.authorized_key` fail to run on a control node that only has `ansible-core` installed?

**Question 5.** If the same FQCN behaves differently in two environments, which factors should you check first?

**Question 6.** Does a passing `ansible-playbook --syntax-check` prove SSH to all hosts will succeed?

**Question 7.** Does using the `collections:` keyword in a play automatically install missing collections?

**Answers:**

1. Namespace = `community`; collection = `general`; module = `ufw`.
2. After the **entire name**: `ansible.builtin.copy:`, with parameters indented underneath.
3. **No**; `when` is a task keyword, not a module.
4. Because `ansible.posix` is an external collection outside `ansible-core` and may not be installed in the execution environment.
5. `ansible-core` version, collection version, collection path/EE, parameters, and target host dependencies.
6. **No.** It validates many syntax and module-resolution checks without executing tasks across hosts.
7. **No.** `collections:` affects short-name resolution, not package installation.

## 12. Checklist When Reviewing a Playbook Using FQCNs

- [ ] Every task invokes modules using exact `namespace.collection.module` format where supported.
- [ ] `name`, `when`, `register`, `become`, and `tags` remain placed at the task level.
- [ ] Parameters like `path`, `src`, `dest`, `state`, and `mode` are verified against the **exact module and version**.
- [ ] `ansible.builtin` modules are distinguished from modules in external collections.
- [ ] External collections are installed in the **actual execution environment** and version-managed per project requirements.
- [ ] FQCNs are not assumed to guarantee that hosts, SSH, sudo rights, variables, or target dependencies are valid.
- [ ] `ansible-doc`, `--syntax-check`, and `--list-hosts` have been run to confirm module availability and scope.
- [ ] For state-changing tasks, changes have been tested on a lab host using `--check --diff` when supported, and verified before broad rollout.
- [ ] No passwords/tokens are exposed in output or diffs; when modules require secrets, they are managed with Vault/secrets manager and log controls.

**Key Takeaway:** In a playbook, writing `ansible.builtin.copy` or `ansible.posix.authorized_key` explicitly states **which module and which collection** will handle the task. FQCNs make playbooks readable, searchable, and extensible across roles and collections; consistent multi-host deployment still requires controlling inventory, variables, dependency versions, privileges, and pre-change verification results.
