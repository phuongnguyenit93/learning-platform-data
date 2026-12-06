# Distinguishing Standalone Roles and Collection Roles

In Ansible, a **role** is a reusable unit that groups components serving a single function: tasks, handlers, variables, default values, templates, and static files. A web server configuration role can be called from multiple playbooks and applied to multiple host groups without duplicating deployment logic.

Roles can be distributed as a **standalone role** or as a **role inside a collection** (collection role). Both forms generally share **similar task-writing syntax and execution behavior**; the main differences lie in **storage location, identification, installation mechanism, dependency management, and versioned releases**.

This is foundational knowledge in the **Collections** chapter, part of the infrastructure configuration management path with Ansible: after becoming familiar with inventory, connections, playbooks, modules, Jinja2 variables, and roles, learners need to choose an appropriate content packaging model to deploy consistently across multiple machines and within automation pipelines.

## 1. Objectives

After this lesson, you will be able to:

- Identify standalone roles and collection roles by their paths and directory structure.
- Call roles accurately using a short name or a Fully Qualified Collection Name (FQCN).
- Distinguish installing a standalone role via `ansible-galaxy role` from installing an entire collection via `ansible-galaxy collection`.
- Understand the versioning and dependency scope of each distribution format.
- Build a working example on `localhost`, troubleshoot common errors, and choose an organizational approach for a DevOps project.

## 2. What Is a Role and What Remains the Same?

A typical role has the following structure:

```text
webserver/
├── tasks/
│   └── main.yml
├── handlers/
│   └── main.yml
├── defaults/
│   └── main.yml
├── vars/
│   └── main.yml
├── templates/
├── files/
└── meta/
    └── main.yml
```

The directories serve the following purposes:

| Location | Purpose |
| --- | --- |
| `tasks/main.yml` | Main entry point for the role's tasks. |
| `handlers/main.yml` | Handlers triggered by `notify`, such as restarting a service. |
| `defaults/main.yml` | Default values with low variable precedence, typically used to allow external configuration. |
| `vars/main.yml` | Role variables, which have higher precedence than role defaults. |
| `templates/` | Jinja2 templates for generating configuration files. |
| `files/` | Static files for `copy` or other tasks. |
| `meta/main.yml` | Metadata and role dependencies when needed. |

Not every role is required to have all of the directories above. For a simple role, `tasks/main.yml` is the core entry point; Ansible ignores optional directories that do not exist.

**What remains unchanged when a role is placed inside a collection:** inside a collection's `roles/webserver/`, `tasks/main.yml` still contains standard Ansible tasks; the role still uses defaults, handlers, templates, and variables. Rules for role execution, variable precedence, `when`, tags, `import_role`, and `include_role` do not automatically change simply because the role belongs to a collection.

## 3. Standalone Roles: Separate Organization and Discovery via the Role Search Path

A **standalone role** is a role located in a project's roles directory or in a location on Ansible's *role search path*. For example:

```text
ansible-project/
├── inventory.ini
├── site.yml
└── roles/
    └── webserver/
        ├── defaults/main.yml
        ├── tasks/main.yml
        └── handlers/main.yml
```

If the `roles/` directory is alongside the playbook, the role can be called using its short name:

```yaml
---
- name: Configure web servers
  hosts: web
  become: true
  roles:
    - role: webserver
```

In addition to the `roles:` section, you can also use:

```yaml
tasks:
  - name: Load the web configuration role at runtime
    ansible.builtin.include_role:
      name: webserver
```

For roles distributed individually on Ansible Galaxy, the name may take a format like `author.role`, for example `geerlingguy.nginx`. This is a **Galaxy role name**, and does not automatically mean the role belongs to a collection. What needs to be checked is the mechanism used to install the role and where the actual directory resides.

Sources for discovering standalone roles typically include the `roles/` directory near the playbook, locations configured via `roles_path`/`ANSIBLE_ROLES_PATH`, and the default role directories of the Ansible environment. If multiple roles share the same name across search paths, which role is selected depends on the environment's lookup order.

### Creating and Managing Standalone Roles

```bash
# Create a standalone role skeleton in the project's roles directory.
ansible-galaxy role init webserver --init-path roles

# List installed roles in a specific path.
ansible-galaxy role list --roles-path ./roles

# Install Galaxy roles from a role requirements file.
ansible-galaxy role install -r requirements-roles.yml --roles-path ./roles
```

Example `requirements-roles.yml` (illustrative name and version):

```yaml
---
roles:
  - name: author_name.webserver
    version: "1.2.0"
```

Replace the name and version with an actually published role or a valid Git source when applying to a real project. Standalone roles typically have independent release schedules and versions; a project can update only the web role without having to update other roles.

## 4. Roles in a Collection: Located Under Namespace and Collection Name

A **collection** is an Ansible distribution package containing multiple types of content: roles, modules, plugins, playbooks, documentation, and metadata. The collection directory uses a `namespace.collection` identifier pair, such as `acme.platform`; this is an illustrative name for an organization's internal content.

```text
ansible-project/
├── site.yml
└── collections/
    └── ansible_collections/
        └── acme/
            └── platform/
                ├── galaxy.yml
                ├── roles/
                │   └── webserver/
                │       ├── defaults/main.yml
                │       ├── tasks/main.yml
                │       └── handlers/main.yml
                ├── plugins/
                │   └── modules/
                └── docs/
```

Where:

- `acme`: the collection namespace.
- `platform`: the collection name.
- `webserver`: the name of the role inside the collection.
- `galaxy.yml`: **collection** release metadata, including name, namespace, version, and related information.

The full name of the role follows the format **`namespace.collection.role`**:

```yaml
---
- name: Use a role packaged inside a collection
  hosts: web
  become: true
  roles:
    - role: acme.platform.webserver
```

Or use the same full name when loading the role inside a task list:

```yaml
tasks:
  - name: Load the collection role
    ansible.builtin.include_role:
      name: acme.platform.webserver
```

In some contexts, `collections:` at the play level helps Ansible resolve short names. However, the most readable and least error-prone way to use a collection role in a playbook is to **write the full `acme.platform.webserver`**. Simply declaring `collections: [acme.platform]` neither installs the collection nor guarantees that every environment has that exact content.

### Creating and Managing Collections

```bash
# Create a collection skeleton in the standard project path.
ansible-galaxy collection init acme.platform \
  --init-path collections/ansible_collections

# Create a role under the newly created collection.
ansible-galaxy role init webserver \
  --init-path collections/ansible_collections/acme/platform/roles

# Check available collections in the project path.
ansible-galaxy collection list --collections-path ./collections
```

The `galaxy.yml` file generated by the init command contains collection metadata; this metadata must be completed before building and publishing. Once completed, it can be packaged:

```bash
ansible-galaxy collection build \
  collections/ansible_collections/acme/platform \
  --output-path dist
```

The release artifact is a collection archive; users install the **entire collection**, rather than installing `acme.platform.webserver` individually using `ansible-galaxy role install`.

Example `requirements-collections.yml` using a published collection (name and version should be replaced according to actual needs):

```yaml
---
collections:
  - name: acme.platform
    version: "1.2.0"
```

```bash
ansible-galaxy collection install \
  -r requirements-collections.yml \
  --collections-path ./collections
```

This command succeeds only when the corresponding collection exists on the configured distribution source or when you point to a valid archive/Git source. The name `acme.platform` in this lesson is illustrative data only.

## 5. Direct Comparison Table

| Criterion | Standalone role | Role inside a collection |
| --- | --- | --- |
| Distribution unit | A single individual role | The entire collection, which can contain multiple roles and plugins |
| Common location | `roles/webserver/` | `collections/ansible_collections/acme/platform/roles/webserver/` |
| Typical reference name | `webserver` or Galaxy name `author.role` | `acme.platform.webserver` |
| Install from Galaxy | `ansible-galaxy role install` | `ansible-galaxy collection install` |
| List installed content | `ansible-galaxy role list` | `ansible-galaxy collection list` |
| Release metadata | Information for each role/role source | `galaxy.yml` at the collection root |
| Version scope | Per-role version | Version of the entire collection |
| Bundled components | Role structure | Multiple roles, modules, plugins, and documentation under the same namespace |
| Plugin/module references | Usually uses built-in plugins or FQCNs from separately installed collections | Can distribute plugins alongside the collection for roles to use |
| Task execution | Role tasks/handlers/defaults | Still role tasks/handlers/defaults |

**The core difference:** a collection helps manage **a set of related Ansible content** under the same namespace and release schedule, whereas a standalone role is suitable for distributing **a single, independent role**.

Do not assume that a role in a collection automatically runs faster, is more secure, or is no longer compatible with `include_role`. Performance, security, and compatibility still depend on how the role is written, the Ansible version, plugins, and the runtime environment.

## 6. Hands-on on localhost: Same Role, Two Packaging Formats

This experiment only prints messages using `ansible.builtin.debug` and does not modify the operating system. Assume Ansible is installed and you have created a working directory named `lab/`.

### Step 1 — Create the Two Role Structures

In the `lab/` directory:

```bash
ansible-galaxy role init webserver --init-path roles
ansible-galaxy collection init acme.platform \
  --init-path collections/ansible_collections
ansible-galaxy role init webserver \
  --init-path collections/ansible_collections/acme/platform/roles
```

Expected structure:

```text
lab/
├── roles/
│   └── webserver/
│       ├── defaults/main.yml
│       └── tasks/main.yml
├── collections/
│   └── ansible_collections/
│       └── acme/
│           └── platform/
│               ├── galaxy.yml
│               └── roles/
│                   └── webserver/
│                       ├── defaults/main.yml
│                       └── tasks/main.yml
├── standalone.yml
└── collection.yml
```

### Step 2 — Write Identical Content to Both Roles

In **both** `defaults/main.yml` files, write:

```yaml
---
web_listen_port: 8080
```

In **both** `tasks/main.yml` files, write:

```yaml
---
- name: Report application port
  ansible.builtin.debug:
    msg: "Configuring web on port {{ web_listen_port }}"
```

This is the same task logic. In practice, you might implement tasks with `ansible.builtin.template`, `ansible.builtin.package`, `ansible.builtin.service`, and use handlers to update configurations, but `debug` keeps the example safe and focused on how Ansible locates roles.

### Step 3 — Call the Standalone Role

Create `standalone.yml` directly under `lab/`:

```yaml
---
- name: Test standalone role
  hosts: localhost
  connection: local
  gather_facts: false
  roles:
    - role: webserver
      vars:
        web_listen_port: 8081
```

Run:

```bash
ansible-playbook -i localhost, standalone.yml
```

The task in `roles/webserver` will print the message with port `8081` because the playbook overrode the role's default value.

### Step 4 — Call the Role Inside the Collection

Create `collection.yml`:

```yaml
---
- name: Test role in collection
  hosts: localhost
  connection: local
  gather_facts: false
  roles:
    - role: acme.platform.webserver
      vars:
        web_listen_port: 9090
```

Run from the `lab/` directory:

```bash
ansible-playbook -i localhost, collection.yml
```

The task located at `collections/ansible_collections/acme/platform/roles/webserver/tasks/main.yml` will print the message with port `9090`. Placing `collections/ansible_collections/` alongside the playbook is one location Ansible supports for discovering collections. If a project uses a different location, configure the appropriate collection path, such as `ANSIBLE_COLLECTIONS_PATH` or `collections_path`.

**Key observation:** both use identical `tasks/main.yml` and `defaults/main.yml`, yet the two playbooks use different role names. The full name `acme.platform.webserver` points directly to the role inside the collection instead of relying on searching for `webserver` in the role search path.

## 7. Versioning, Dependencies, and Reusability

### At What Level Is Versioning Managed?

With standalone roles, a project can declare:

```yaml
---
roles:
  - name: example_author.webserver
    version: "2.1.0"
  - name: example_author.monitoring
    version: "1.4.0"
```

The two versions are independent (fictitious names used to illustrate the structure).

With a collection:

```yaml
---
collections:
  - name: acme.platform
    version: "2.1.0"
```

Version `2.1.0` is the version of the **entire `acme.platform`**, covering every role and plugin released in that package. There is no standard Galaxy mechanism to request `acme.platform.webserver` at one version and `acme.platform.monitoring` at a different version within **the same installed collection**.

When changing a collection version, read the changelog and verify components that depend on that collection; upgrading one package can affect multiple roles and plugins simultaneously.

### Role Dependencies vs. Collection Dependencies

A role can declare role dependencies in `meta/main.yml`:

```yaml
---
dependencies:
  - role: common
```

For a collection, `galaxy.yml` can declare dependencies at the **collection level** (for example, another collection that the package requires). This is a distribution-level dependency and does not mean that every role in the collection will execute tasks from the dependent roles on every run.

A role inside a collection can still have its own `meta/main.yml` and declare role dependencies like a standard role. Keep these distinct:

- **Package installation dependency:** one collection requires another collection to use related plugins or roles.
- **Role execution dependency:** one role requires another role in the execution flow.

Declare and pin dependency versions in the project or execution environment to prevent developer workstations and CI pipelines from using different versions.

### Distinguishing Galaxy Names and FQCNs

An identifier like `example_author.webserver` in the `roles:` section of a requirements file is how Galaxy commonly names standalone roles. An identifier like `acme.platform.webserver` is the FQCN of a role inside a collection, consisting of **three parts**. Do not choose an installation command solely based on whether a name contains a dot; check whether the published content is a role or a collection.

## 8. Do `import`, `include`, and Tags Behave Differently?

No. Both forms of roles can use `roles:`, `ansible.builtin.import_role` (static import), or `ansible.builtin.include_role` (dynamic include), as long as Ansible can find the role:

```yaml
---
- name: Example calling roles at different phases
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Import standalone role when parsing playbook
      ansible.builtin.import_role:
        name: webserver

    - name: Include collection role at runtime
      ansible.builtin.include_role:
        name: acme.platform.webserver
```

Between `import_role` and `include_role`, the rules for loading time and tag inheritance differ; that is the difference between **static import** and **dynamic include**, not a difference between standalone roles and collection roles. In particular, `--list-tasks` may not expand the tasks of `include_role` the way it does for `import_role`.

Roles use Jinja2 variables, Vault, and handlers in the same manner regardless of packaging format. Placing a role inside a collection does not automatically encrypt secrets or make them safer. Sensitive variables still need to be managed via Ansible Vault or an appropriate secrets management system and should not be hardcoded into tasks or defaults in source code.

## 9. Choosing a Standalone Role or a Collection for Your Project

| Scenario | Consideration |
| --- | --- |
| Need only a small service configuration role and want independent release management | A **standalone role** is usually simple enough. |
| One team owns multiple related roles (web, monitoring, firewall) plus internal plugins | A **collection** provides a shared namespace and unified release. |
| Developing custom module/filter/lookup plugins alongside roles that use them | A **collection** allows distributing them together with those plugins. |
| Mature project with stable standalone roles | Can continue using standalone roles; no need to migrate just to change directory structure. |
| Multiple teams use common role names like `common` or `webserver` | A **collection role FQCN** clarifies the source and reduces name collisions. |
| Want to update roles on independent release cadences | Multiple standalone roles or splitting into appropriate collections can be more flexible than one large collection. |

In practice, **a single playbook can use both types**. For example, an application-specific role lives in `roles/app`, while an internal collection `acme.platform` provides shared roles and plugins for multiple teams. Reuse is most valuable when a role's interface is clear: input variable names, default values, effects on target hosts, handlers, and supported versions.

## 10. Troubleshooting Common Errors

### `the role 'webserver' was not found`

Possible causes include `roles/webserver` not existing yet, the playbook being in a different location than intended, or `roles_path` not containing the role.

How to check: verify `roles/webserver/tasks/main.yml`, run `ansible-galaxy role list` with the appropriate path if the role was installed from Galaxy, and fix the path or role name. If the role belongs to a collection, call it by its FQCN.

### `the role 'acme.platform.webserver' was not found`

Possible causes include the collection not being installed, being installed in the wrong location, missing `roles/webserver` inside the collection, or a typo in the namespace/collection/role name.

How to check: run `ansible-galaxy collection list`, verify `collections/ansible_collections/acme/platform/roles/webserver/`, check how the playbook is invoked, and verify collection path variables/settings. For the illustrative name `acme.platform` in this lesson, create the collection skeleton first.

### Installed the collection, but `ansible-galaxy role list` does not show the role

The `role list` command checks standalone roles. A role inside a collection is content **within the collection package**, so check using `ansible-galaxy collection list` and the installed directory structure. Do not expect collection roles to appear as standalone roles.

### Two roles have the same name and the playbook runs the wrong one

Use the FQCN when calling a role in a collection; for standalone roles, inspect `roles_path` and project directories. Avoid reusing short names across lookup locations if the team does not strictly control search order.

### A role in a collection cannot find a plugin it calls

Ensure the module/plugin exists in the right collection version and is referenced with the exact namespace. When in doubt, use the module's FQCN such as `ansible.builtin.template` or `acme.platform.module_name`, and verify compatibility with the running `ansible-core` version.

## 11. Pre-Pipeline Verification

For projects deploying configurations across multiple machines, apply a standard verification workflow:

1. Verify that roles and collections actually exist in the paths used by CI/execution environments.
2. Pin versions in requirements files or execution environment images; keep in mind that role versions and collection versions do not share the same scope.
3. Run `ansible-playbook --syntax-check` with the appropriate inventory, variables, and playbook.
4. Run `--check --diff` where modules support it, against a test inventory or small subset of machines; check mode does not perfectly simulate every module or every logic branch.
5. Verify how the role handles defaults, Jinja2 variables, handlers, and Vault data to the same standard regardless of how the role is distributed.

Example:

```bash
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --check --diff --limit staging
```

## 12. Self-Check Questions

**Question 1.** Which directory path most clearly indicates a role inside a collection?

A. `roles/webserver/tasks/main.yml`  
B. `collections/ansible_collections/acme/platform/roles/webserver/tasks/main.yml`  
C. `tasks/webserver/main.yml`

**Answer:** B. The role belongs to namespace `acme` and collection `platform`.

**Question 2.** To use the `webserver` role at the path in Question 1B, which name should be used for an unambiguous reference in a playbook?

**Answer:** `acme.platform.webserver`.

**Question 3.** Two roles, `webserver` and `monitoring`, are in the same collection `acme.platform`. Can you install `webserver` version 1.0 and `monitoring` version 2.0 separately using `ansible-galaxy collection install` for the same collection installation?

**Answer:** No. The versioning and installation unit of a Galaxy collection is the **entire collection**. To manage versions separately, design them as separate distribution units as appropriate.

**Question 4.** When moving a standalone role into a collection's `roles/` directory, do you have to change every `ansible.builtin.debug` call to a different module syntax?

**Answer:** No. Ansible task logic continues to operate under normal role mechanics. You need to update the packaging path, metadata, installation method, and role references to use the FQCN.

**Question 5.** A playbook calls `acme.platform.webserver`, but Ansible reports it was not found. What should you check?

**Answer:** Check whether the `acme.platform` collection has been installed/created; whether `ansible_collections/acme/platform` is in the collection search path; whether `roles/webserver` and `tasks/main.yml` exist; and whether the FQCN is spelled accurately.

## Key Takeaways

- **Standalone role:** typically located at `roles/<role_name>/`, discovered via the role search path, and installed/managed as an individual role.
- **Collection role:** located at `ansible_collections/<namespace>/<collection>/roles/<role_name>/`, called explicitly as `namespace.collection.role`, and installed/released with the entire collection.
- **Role internals:** tasks, defaults, handlers, templates, Jinja2 variables, and execution behavior remain fundamentally the same.
- **Version management:** standalone roles have independent versions; collection roles follow the version of their containing collection.
- **Design decision:** choose the distribution unit based on reuse scope, owning team, plugin needs, and release cadence; playbooks can use both role types simultaneously.

### References

- [Ansible Documentation — Roles](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse_roles.html): role structure and using `roles`, `import_role`, `include_role`.
- [Ansible Documentation — Using collections](https://docs.ansible.com/ansible/latest/collections_guide/collections_using.html): installing, paths, and referencing collection content.
- [Ansible Documentation — Collection structure](https://docs.ansible.com/ansible/latest/dev_guide/developing_collections_structure.html): layout of namespace, collection, roles, and plugins.
- [Ansible Documentation — Galaxy user guide](https://docs.ansible.com/ansible/latest/galaxy/user_guide.html): installing and managing roles and collections with Ansible Galaxy.
