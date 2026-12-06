# Structure of Namespace, Collection, Plugin, and FQCN

> **Chapter:** Collections  
> **Module Scope:** `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` — infrastructure configuration automation with Ansible, from inventory, connections, playbooks, modules, and Jinja2 variables to roles, collections, Ansible Vault, change verification, and consistent multi-host operations.

## 1. Why Understand Collections Before Reusing Ansible at Scale?

Initially, a DevOps team typically writes playbooks calling familiar modules such as `copy`, `template`, or `service`, and creates separate roles for individual applications. As multiple projects and teams share code, a new question emerges: **which team owns this role/module/plugin, where is it installed from, and what name should be used so it is not confused with another component?**

Ansible uses a **collection** as the unit for packaging and distributing automation content. A collection can contain roles, modules, other plugin types, playbooks, and documentation. A **namespace** identifies the organization or publisher; a **Fully Qualified Collection Name (FQCN)** is the full name that specifies exactly which collection a component belongs to.

For example, two teams might both create a module named `check_port`. Calling `check_port` alone can be ambiguous depending on context and search order. Calling `acme.infra_ops.check_port` explicitly specifies that the module belongs to the `acme` namespace and the `infra_ops` collection.

After this lesson, you will be able to:

- Distinguish namespace, collection, plugin, role, module, and FQCN.
- Read the standard directory structure of a collection and map file paths to logical names.
- Reference modules, roles, and filters using FQCNs in playbooks and Jinja2.
- Understand how to initialize, package, install, inspect, and verify collections.
- Spot common errors involving paths, names, versions, missing dependencies, and short-name collisions.
- Apply these concepts when maintaining Ansible automation across multiple machines and environments.

## 2. Distinguishing Core Concepts

| Concept | Role | Example |
|---|---|---|
| **Namespace** | Identifier scope for an organization/publisher in the collection ecosystem | `acme`, `community`, `ansible` |
| **Collection** | Ansible content package with a namespace and collection name, used for release and versioning | `acme.infra_ops`, `community.general` |
| **Plugin** | Component extending an Ansible capability: module, lookup, filter, inventory, connection, callback, action, etc. | Module plugin `check_port` |
| **Module** | Type of plugin that executes task work; most run on the managed node | `ansible.builtin.copy` |
| **Role** | Structure packaging tasks, defaults, handlers, templates, etc. for a deployment function | `acme.infra_ops.node_banner` |
| **FQCN** | Full name formatted as `namespace.collection.component` to identify exact logical location | `acme.infra_ops.check_port` |

Picture it as follows:

~~~text
acme.infra_ops.check_port
│    │         │
│    │         └── Module plugin name: check_port
│    └──────────── Collection name: infra_ops
└───────────────── Namespace: acme
~~~

A collection has a two-part FQCN (`acme.infra_ops`), while a plugin or role inside it typically has a **three-part** full name (`acme.infra_ops.check_port`). This is a logical naming convention; it is not an SSH address, an inventory hostname, or a directly importable Python path.

**Note on `ansible.builtin`:** core components bundled with `ansible-core` are referenced through the standard namespace, such as `ansible.builtin.copy` or `ansible.builtin.template`. You do not need to install `ansible.builtin` from Galaxy like a regular third-party collection.

### How Do Roles, Collections, and Plugins Relate?

A role can contain multiple tasks that invoke plugins/modules. A collection can contain **multiple roles**, while also providing custom modules or filters for roles and playbooks to use. A role is a way to **organize workflows**, whereas a collection is a way to **package, name, and distribute content**.

For example, a collection for Linux operations might include the `node_banner` role, the `check_port` module, and the `normalize_label` filter. These components share version management, but serve different roles. A collection does not automatically provide inventory, SSH connections, or root privileges: playbooks and execution configuration still determine which hosts to operate on and with what privileges.

## 3. Directory Structure: From Logical Name to Actual Content

An internal collection development project can be organized as follows:

~~~text
automation/
├── site.yml
├── inventory/
│   └── hosts.yml
└── collections/
    └── ansible_collections/
        └── acme/
            └── infra_ops/
                ├── galaxy.yml
                ├── README.md
                ├── meta/
                │   └── runtime.yml
                ├── plugins/
                │   ├── modules/
                │   │   └── check_port.py
                │   └── filter/
                │       └── normalize_label.py
                ├── roles/
                │   └── node_banner/
                │       ├── defaults/
                │       │   └── main.yml
                │       ├── tasks/
                │       │   └── main.yml
                │       └── meta/
                │           └── argument_specs.yml
                ├── docs/
                ├── tests/
                └── playbooks/
~~~

In this example:

- `automation/` is the project running playbooks; `site.yml` is a playbook using the collection.
- `collections/ansible_collections/` is the directory tree for collections that Ansible can discover when the appropriate path is configured. In this illustrative structure, `collections/` sits next to `site.yml`.
- `acme/` is the namespace directory; `infra_ops/` is the collection directory.
- `galaxy.yml` describes release metadata: namespace, name, version, authors, dependencies, etc.
- `plugins/` holds code for various plugin types; **the plugin type directory name** is significant to Ansible's loader.
- `roles/` holds roles; each subdirectory is a role.
- `meta/runtime.yml` can declare supported Ansible versions and plugin routing configuration.
- `docs/`, `tests/`, and `playbooks/` are common sections for documentation, testing, and usage examples/playbooks.

In a built and installed collection, you may see auto-generated metadata files like `MANIFEST.json`; do not confuse them with the development source file `galaxy.yml`.

### Common Plugin Directories

| Directory in Collection | Plugin Type | Typical Usage |
|---|---|---|
| `plugins/modules/` | Module | Tasks performing actions on target hosts or via APIs |
| `plugins/action/` | Action plugin | Coordinates how a task executes from the controller side |
| `plugins/filter/` | Filter plugin | Transforms data in Jinja2 expressions |
| `plugins/lookup/` | Lookup plugin | Reads/looks up data from the controller side |
| `plugins/inventory/` | Inventory plugin | Builds inventory, potentially from dynamic sources |
| `plugins/connection/` | Connection plugin | Defines how Ansible connects to targets |
| `plugins/callback/` | Callback plugin | Handles events/results during Ansible execution |
| `plugins/doc_fragments/` | Documentation fragments | Reuses plugin documentation blocks |

**Not every plugin is a module.** A typical module is called as a task key; a filter is called via the `|` filter operator in Jinja2; a lookup is called with a function like `lookup()`. They have different execution lifecycles and syntax even though they are packaged in the same collection.

### Naming Conventions

For collections distributed via Galaxy/Automation Hub, choose lowercase namespace and collection names using letters, digits, or underscores according to tooling rules, such as `acme.infra_ops`. Choose names reflecting a durable scope like `infra_ops` rather than a temporary project or version number. When adding a new plugin/role, avoid duplicate or overly generic names.

The physical path from the example:

~~~text
collections/ansible_collections/acme/infra_ops/plugins/modules/check_port.py
~~~

maps to the logical name:

~~~text
acme.infra_ops.check_port
~~~

The key point: **`ansible_collections` is a fixed directory name by path convention; `acme` and `infra_ops` are the two identifier components; `check_port` is the module name**.

## 4. How FQCNs Are Formed and Where They Are Used

### 4.1. Mapping Collection, Role, and Plugin Names

| Source Content | Name Used in Ansible | Usage Example |
|---|---|---|
| Collection with `galaxy.yml` declaring `acme`, `infra_ops` | `acme.infra_ops` | Installing or declaring a collection dependency |
| `plugins/modules/check_port.py` | `acme.infra_ops.check_port` | Task module |
| `plugins/filter/normalize_label.py` exporting filter `normalize_label` | `acme.infra_ops.normalize_label` | Jinja2 filter |
| `roles/node_banner/` | `acme.infra_ops.node_banner` | Calling a role from a play |
| Core module `copy` | `ansible.builtin.copy` | Copying/generating files |
| Module in community collection (e.g., `ini_file`) | `community.general.ini_file` | Editing INI files if the corresponding collection is installed |

For filter plugins, the final segment is **the filter name exported by the plugin**, so it does not necessarily match the Python filename if one file registers multiple filters. For roles, the final FQCN segment comes from the role directory name. Do not infer plugin names from Python package names installed via `pip`.

### 4.2. Calling Modules and Roles by FQCN

~~~yaml
# site.yml
---
- name: Configure banner and check port on edge group
  hosts: edge
  become: true

  roles:
    - role: acme.infra_ops.node_banner
      vars:
        infra_ops_banner_message: "Managed by Ansible"

  tasks:
    - name: Check expected service port
      acme.infra_ops.check_port:
        port: 8080

    - name: Normalize host label for display
      ansible.builtin.debug:
        msg: "{{ inventory_hostname | acme.infra_ops.normalize_label }}"
~~~

In this playbook there are three independent calls: the role `acme.infra_ops.node_banner`, the module `acme.infra_ops.check_port`, and the filter `acme.infra_ops.normalize_label`. `ansible.builtin.debug` is a built-in module provided by `ansible-core`.

### 4.3. Can Short Names Be Used?

In many contexts, Ansible can resolve short names like `copy` to the appropriate plugin. A play can also declare a collection search order to find modules/action plugins by short name:

~~~yaml
- name: Example resolving module from selected collection
  hosts: edge
  collections:
    - acme.infra_ops

  tasks:
    - name: Use short name in context
      check_port:
        port: 8080
~~~

However, `collections:` only adjusts the **lookup context** for certain plugin types; it **does not install collections**, does not replace `requirements.yml`, and does not guarantee that all plugin/role types resolve short names under the same rules. Roles have their own lookup context and behave differently depending on declaration and load time.

For playbooks shared across multiple repositories or running in production, **prefer FQCNs** so readers and systems know the exact component being invoked. This also reduces errors when two collections provide modules with the same short name.

## 5. Practical Example: A Small Collection with a Role, Module, and Filter

Suppose the Platform team publishes the `acme.infra_ops` collection to standardize Linux administration tasks. We will implement the three components from the structure in Section 3.

### 5.1. Collection Metadata

~~~yaml
# collections/ansible_collections/acme/infra_ops/galaxy.yml
---
namespace: acme
name: infra_ops
version: 1.0.0
readme: README.md
authors:
  - "Platform Engineering"
description: "Utilities for managing Linux infrastructure with Ansible"
license:
  - MIT
tags:
  - infrastructure
  - operations
dependencies: {}
~~~

This is example metadata for a team-owned collection. The `dependencies` field describes **other collections** required by the package, not arbitrary OS packages or Python libraries. Always choose metadata, license, and version values that reflect your actual project before publishing.

The optional file `meta/runtime.yml` can declare the minimum `ansible-core` version tested by the team:

~~~yaml
# collections/ansible_collections/acme/infra_ops/meta/runtime.yml
---
requires_ansible: ">=2.16.0"
~~~

The number `2.16.0` is only an example compatibility constraint. Teams must choose the version based on actual test results and collection requirements.

### 5.2. Module Plugin: `check_port`

The file `plugins/modules/check_port.py` illustrates a simple module that accepts a TCP port, validates its range, and does not modify machine state:

~~~python
#!/usr/bin/python
# plugins/modules/check_port.py
DOCUMENTATION = r'''
---
module: check_port
short_description: Validate a TCP port value
description:
  - Check whether the port is within the range 1 to 65535.
options:
  port:
    description:
      - TCP port number to check.
    required: true
    type: int
'''

EXAMPLES = r'''
- name: Validate API port
  acme.infra_ops.check_port:
    port: 8080
'''

RETURN = r'''
valid:
  description: Indicates the port is valid when the module succeeds.
  returned: success
  type: bool
  sample: true
'''

from ansible.module_utils.basic import AnsibleModule


def main():
    module = AnsibleModule(
        argument_spec={
            "port": {"type": "int", "required": True}
        },
        supports_check_mode=True,
    )
    port = module.params["port"]

    if port < 1 or port > 65535:
        module.fail_json(msg="port must be in range 1..65535")

    module.exit_json(changed=False, valid=True, port=port)


if __name__ == "__main__":
    main()
~~~

The FQCN derives from the location `plugins/modules/check_port.py` and the collection metadata; there is no need to put `namespace` or `collection` in Python function names. Tasks call `acme.infra_ops.check_port`; Ansible loads the module and passes `port` into `module.params`.

The example is intentionally narrow in scope: **validating a port value** is different from checking whether a port is open, accepting connections, or blocked by a firewall. A module should promise only the behavior it actually implements.

### 5.3. Filter Plugin: `normalize_label`

Filters run during Jinja2 expression evaluation, which is useful for normalizing data before inserting it into configurations or messages:

~~~python
# plugins/filter/normalize_label.py
def normalize_label(value):
    return str(value).strip().lower().replace(" ", "_")


class FilterModule:
    def filters(self):
        return {"normalize_label": normalize_label}
~~~

Calling via FQCN:

~~~yaml
- name: Test filter from collection
  ansible.builtin.debug:
    msg: "{{ 'EDGE PROD' | acme.infra_ops.normalize_label }}"
~~~

The result is `edge_prod`. This illustration only replaces plain spaces; for labels with special characters, Unicode, or strict slug rules, enhance and test the function accordingly.

The `check_port` module and the `normalize_label` filter are **two different plugin types**, even though they belong to the same namespace/collection. A module is invoked as a task; a filter is a Jinja2 operator executed when Ansible renders expressions.

### 5.4. Role: `node_banner`

This role writes an administrative message to `/etc/motd` on test Linux machines. Inputs have clear defaults:

~~~yaml
# roles/node_banner/defaults/main.yml
---
infra_ops_banner_message: "Managed by Ansible"
~~~

~~~yaml
# roles/node_banner/tasks/main.yml
---
- name: Write managed login banner
  ansible.builtin.copy:
    dest: /etc/motd
    content: "{{ infra_ops_banner_message }}\n"
    owner: root
    group: root
    mode: "0644"
~~~

The role can document its input contract in `roles/node_banner/meta/argument_specs.yml`:

~~~yaml
---
argument_specs:
  main:
    short_description: "Manage Linux login banner"
    options:
      infra_ops_banner_message:
        type: str
        required: false
        default: "Managed by Ansible"
        description:
          - "Content written to /etc/motd."
~~~

When calling a role that has `argument_specs`, Ansible can validate variable types and constraints before executing tasks. Keep default values in the specification aligned with `defaults/main.yml`. The role must be used on an appropriate machine, and the playbook must ensure permissions to write `/etc/motd`, such as via `become: true`.

Thus, the same collection `acme.infra_ops` provides:

~~~text
acme.infra_ops
├── acme.infra_ops.check_port        (module)
├── acme.infra_ops.normalize_label   (filter)
└── acme.infra_ops.node_banner       (role)
~~~

### 5.5. Inventory and Playbook Call Site

The inventory can contain target hosts:

~~~yaml
# inventory/hosts.yml
---
all:
  children:
    edge:
      hosts:
        edge01.example.net:
        edge02.example.net:
~~~

The `site.yml` at the beginning of Section 4 uses this inventory to select hosts; the role manages the banner and the module validates port data. Hostnames, transport, SSH users, and authentication keys belong to inventory/connection configuration and are not inferred from the FQCN.

When practicing on your own, use appropriate test hosts or containers. This role example overwrites `/etc/motd` completely; on real systems, the team must confirm that the file is owned by the role and not managed by another component.

## 6. Initializing, Packaging, Installing, and Referencing Collections

### 6.1. Initializing the Skeleton in the Proper Development Location

From the `automation/` project directory, one way to create the skeleton on a POSIX-compatible shell is:

~~~bash
mkdir -p collections/ansible_collections
cd collections/ansible_collections
ansible-galaxy collection init acme.infra_ops
~~~

The init command creates the source tree `acme/infra_ops/` with basic files. Then add plugins, roles, documentation, and metadata according to the project's contract. If the target directory already exists, do not initialize over existing code.

Returning to `automation/` and keeping `site.yml` next to `collections/` is convenient for local development and testing. For projects with different paths or running in a CI orchestration environment, check and configure the **collection search path** accordingly.

### 6.2. Building a Collection into a Distributable Package

~~~bash
# Run from automation/
ansible-galaxy collection build \
  collections/ansible_collections/acme/infra_ops \
  --output-path dist
~~~

With version `1.0.0` in the example, the typical artifact is named similarly to `dist/acme-infra_ops-1.0.0.tar.gz`. This package is how collection content is distributed to other Ansible control nodes; building does not automatically configure hosts in the inventory.

To test installing the artifact into an isolated path instead of writing into the source tree:

~~~bash
ansible-galaxy collection install \
  dist/acme-infra_ops-1.0.0.tar.gz \
  -p ./installed-collections

ansible-galaxy collection list -p ./installed-collections
~~~

The `-p` flag specifies the root directory containing collections, beneath which Ansible places the `ansible_collections/<namespace>/<collection>` tree. When running a playbook, **the loader must also be configured to search this path**; installing successfully into an arbitrary directory does not guarantee the playbook will automatically see it.

### 6.3. Using `requirements.yml` in a Consuming Project

Another project can declare the dependency with:

~~~yaml
# requirements.yml
---
collections:
  - name: acme.infra_ops
    version: "1.0.0"
~~~

Once the collection is published to Galaxy or Automation Hub/a private server that the environment is configured to access, install it with:

~~~bash
ansible-galaxy collection install \
  -r requirements.yml \
  -p ./collections
~~~

If `acme.infra_ops` only exists in a local workspace and has **not been published yet**, the name-based install command above will not find it on Galaxy. In that case, build and install the internal artifact or configure the appropriate distribution source.

Pinning a version or controlled version range helps staging and production pipelines avoid unintentionally pulling incompatible changes. Alongside collection versions, manage the `ansible-core` version and controller environment dependencies (Python, SDKs, CLIs), because `ansible-galaxy collection install` does not automatically install every Python library or OS package required by plugins.

### 6.4. Useful Inspection Commands

~~~bash
ansible --version

# List discovered collections
ansible-galaxy collection list

# View module documentation by FQCN
ansible-doc -t module ansible.builtin.copy
ansible-doc -t module acme.infra_ops.check_port

# View supported options for a filter plugin
ansible-doc -t filter acme.infra_ops.normalize_label

# Check syntax of a playbook using a collection
ansible-playbook -i inventory/hosts.yml site.yml --syntax-check
~~~

Looking up documentation for custom plugins depends on the collection being installed and having complete plugin documentation metadata. For newly written custom plugins, provide standard documentation and check it with appropriate lint/docs tools. If a command cannot find a plugin, check the FQCN, version, installation location, and collection search path before suspecting an internal task logic bug.

## 7. How Ansible Discovers Plugins and Common Confusions

### 7.1. Lookup Order Is Different from Installation

There are three independent questions:

1. **Is the collection present?** Has the package been installed or is it present in a source tree searched by the loader?
2. **Does Ansible find the right collection?** Does the path contain a valid `ansible_collections/acme/infra_ops` hierarchy? Which config/search path is the controller using?
3. **Is the internal name right?** Is the `node_banner` role actually under `roles/node_banner`? Is the `check_port` plugin in the right file under `plugins/modules`? Does the filter export the exact name `normalize_label`?

If any one of these is wrong, even using a full FQCN is not enough. An FQCN solves **identification**; it does not replace installation or compatibility checks.

### 7.2. Comparing Short Names and Full Names

~~~yaml
# May depend on search context / loaded collections
- name: Copy file
  copy:
    src: a.txt
    dest: /tmp/a.txt

# Explicitly specifies the implementation in ansible-core
- name: Copy file with full identifier
  ansible.builtin.copy:
    src: a.txt
    dest: /tmp/a.txt
~~~

When adding a new collection that provides a plugin with the same name, short-name resolution order can alter how a playbook is interpreted. In long-lived playbooks, FQCNs help reviewers clearly see which module is chosen and support looking up documentation from the right source.

### 7.3. Quick Diagnostics Table

| Symptom | Common Cause | Resolution |
|---|---|---|
| `couldn't resolve module/action` | Wrong FQCN, missing collection, or invalid path | Check `ansible-galaxy collection list`, path structure, and `ansible-doc` |
| `role ... was not found` | Role placed in wrong directory or referenced by wrong name | Check `roles/<name>/` and `namespace.collection.<role>` |
| Module discovered but fails with Python import error | Missing library on controller or managed node depending on plugin type | Read dependency requirements; install in the proper execution environment |
| Filter FQCN does not exist | Filter function is not exported by `FilterModule.filters()` under that name | Compare registered filter name and `plugins/filter/*.py` |
| Works locally but CI cannot find collection | Collection exists only on developer workstation or path configuration differs | Install via `requirements.yml`, pin version, and configure path in pipeline |
| Plugin changes behavior after upgrade | Collection/`ansible-core` version differs from what was tested | Pin versions, read changelog, and run compatibility tests |
| Module name is right but wrong plugin type is invoked | Confusing `modules/` with `filter/`, `lookup/`, etc. | Check plugin type and corresponding invocation syntax |
| Role modifies an unintended host | `hosts`/inventory/limit configuration in play | Check execution scope; FQCN does not control target hosts |

An easily overlooked error example: the package is installed into `./installed-collections`, but the playbook runs in an environment that only searches default collection paths. The package is on disk but not in the effective **collection search path**; configure the path properly or use the environment's standard installation path.

## 8. Safe Practices with Inventory, Versions, and Vault

A collection is a packaging layer for shared code. For consistent operations, it must work alongside other parts of the Ansible module:

- **Inventory:** defines hosts/groups and environment variables. A collection should not hardcode production hostnames inside a reusable plugin or role.
- **Connection and privilege escalation:** SSH, WinRM, network device or API connections, as well as `become`, are coordinated by the playbook/inventory and corresponding plugins. Roles must document execution requirements if they depend on a platform or privileges.
- **Variables and Jinja2:** role and plugin inputs need clear names, types, and rules. Filter FQCNs help distinguish which collection a data transformation comes from.
- **Ansible Vault and secrets management:** if a role requires tokens or passwords, read them from an appropriate secrets source; never put real values in `galaxy.yml`, `defaults/main.yml`, or build artifacts. Consider `no_log` when tasks handle secrets, while still managing log and repository access controls.
- **Check mode and diff:** test with `--check --diff` on a small host scope to preview supported changes, then verify in a test environment before multi-host rollout.
- **Version pinning:** use tested collection/`ansible-core` versions. An FQCN pins the component name, **not** the version or upgrade behavior.

Example step-by-step commands from `automation/`:

~~~bash
# Verify groups and hosts before applying
ansible-inventory -i inventory/hosts.yml --graph

# Check which hosts the playbook will affect
ansible-playbook -i inventory/hosts.yml \
  site.yml --list-hosts

# Preview on a selected host
ansible-playbook -i inventory/hosts.yml \
  site.yml --check --diff --limit edge01.example.net

# Run for real on a test host after verifying inputs
ansible-playbook -i inventory/hosts.yml \
  site.yml --limit edge01.example.net
~~~

`--check` is a simulation based on each module's capabilities and does not guarantee all operations will succeed in a live run. `--diff` can expose change contents; do not use it unconditionally with sensitive data. Once verified on a small group, `serial` can be used in the playbook for phased rollouts.

## 9. Consolidation Exercise: Designing Names and Structure for a Collection

**Scenario:** The infrastructure operations team has three utilities currently scattered across multiple repositories:

- Role `configure_time` to set up time synchronization services.
- Module `check_port` to validate service port values.
- Filter `normalize_label` to normalize label names used in templates.

The team decides to publish these shared utilities under namespace `ops_team` and collection `server_tools`.

**Tasks:**

1. Draw the collection directory tree starting from `ansible_collections/ops_team/server_tools/`; place the role, module, and filter in the right locations.
2. Write the FQCNs for all three components. Explain why the collection FQCN has two parts while the components inside have three parts.
3. Write a playbook for the `linux_servers` group that calls the role and module by FQCN, and uses the filter in a Jinja2 expression.
4. Suppose another collection also has a `check_port` module. Explain why calling `ops_team.server_tools.check_port` is safer when sharing playbooks across projects.
5. Write a `galaxy.yml` skeleton with namespace, collection name, version `1.0.0`, and a short description; distinguish release metadata from inventory variables.
6. Describe how to build the artifact, install it on another controller, and verify that Ansible recognizes the right collection.
7. Describe two errors: the collection is not installed, and the filter exports a different name than called in the playbook. Where would you inspect them?

**Suggested Answer for Identifiers:**

~~~text
ops_team.server_tools                 (collection)
ops_team.server_tools.configure_time  (role)
ops_team.server_tools.check_port      (module)
ops_team.server_tools.normalize_label (exported filter)
~~~

**Self-assessment criteria:** You can distinguish roles/plugins/modules, derive exact FQCNs from directory structure, choose installation paths and manage versions, and avoid confusing FQCNs with inventory, permissions, or package source URLs.

## 10. Key Takeaways

A call like `acme.infra_ops.check_port` lets you trace three layers of identification: **`acme` is the namespace, `infra_ops` is the collection, and `check_port` is the module plugin**. Likewise, `acme.infra_ops.node_banner` is a role inside that collection; `acme.infra_ops.normalize_label` is a filter exported by the collection.

When designing or using collections, simultaneously check **source structure**, **FQCN**, **version**, **installation path**, and **execution context**. Combining these elements with inventory, variable contracts, Vault, and change verification workflows gives you a solid foundation for transparently reusing automation across multiple teams and servers.
