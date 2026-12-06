# Installing Roles and Collections via ansible-galaxy

When automating infrastructure configuration with Ansible, we frequently reuse existing content: **roles** to package a single configuration responsibility, and **collections** to distribute modules, plugins, roles, and playbooks under a namespace. The `ansible-galaxy` command-line tool downloads, versions, and inspects these components.

This lesson belongs to the **Collections** chapter, focusing on **installing roles and collections via `ansible-galaxy`**, and then using them in playbooks for consistent multi-host deployments. The practical output is a project with `requirements.yml`, clear installation paths, verification of installed content, and a risk-reduction workflow before running against real servers.

> **Distinguishing operations:** `ansible-galaxy install` downloads Ansible content onto the **control node**; it **does not run playbooks** and does not configure target hosts on its own. To configure hosts, you still run `ansible-playbook` with an inventory, SSH connections, and necessary privileges.

## 1. How Do Roles and Collections Differ?

| Criterion | Standalone role | Collection |
| --- | --- | --- |
| Purpose | Organizes tasks, variables, templates, and handlers for a single configuration responsibility. | Distributes multiple types of Ansible content under one namespace. |
| Typical name | `geerlingguy.apache` on Galaxy, or `nginx_static_site` inside a project. | `community.general`, `ansible.posix`. |
| Install command | `ansible-galaxy role install` | `ansible-galaxy collection install` |
| Common default path | `~/.ansible/roles/` | `~/.ansible/collections/ansible_collections/` |
| Playbook reference | `roles: [geerlingguy.apache]` | FQCN such as `community.general.timezone` or `namespace.collection.role_name` for roles inside a collection. |

**Roles inside a collection** differ from **standalone roles downloaded with `role install`**. When you install a collection, any roles belonging to that collection are included in the collection package; you do not install them separately via `role install`. Typical structure:

```text
# Standalone role
~/.ansible/roles/geerlingguy.apache/

# Collection containing modules, plugins, roles...
~/.ansible/collections/ansible_collections/community/general/
```

An FQCN (*fully qualified collection name*) has three parts when calling a module: `namespace.collection.module`, such as `community.general.timezone`. A role inside a collection is typically called with `namespace.collection.role_name`. Using FQCNs prevents name collisions when multiple collections contain modules or roles with the same name.

## 2. Checking the Environment Before Installing

`ansible-galaxy` is provided alongside Ansible. Run on the **control node** (Ansible management machine):

```bash
ansible --version
ansible-galaxy --version
ansible-galaxy role install --help
ansible-galaxy collection install --help
```

Before pulling content from Galaxy or external sources, determine:

1. **Distribution source:** public Ansible Galaxy (`https://galaxy.ansible.com`) or an internal Galaxy/Automation Hub server.
2. **Name and version:** check the release version, update date, license, and compatibility notes for your `ansible-core` version.
3. **Installation path:** shared under the user account or kept alongside the project repository dependencies.
4. **Execution prerequisites:** roles/collections may require `become` privileges, OS packages, or additional Python libraries on the control node or managed nodes. Installing via Galaxy does not guarantee external non-Ansible dependencies are present.

**Do not blindly trust every public package.** For real infrastructure, choose vetted sources, pin versions, review role tasks, and test in staging before granting elevated privileges.

## 3. Installing a Role from Ansible Galaxy

Syntax:

```bash
ansible-galaxy role install <namespace.role_name>
```

Example using the Apache role illustrated in Ansible documentation:

```bash
# Install the latest version offered by Galaxy at runtime
ansible-galaxy role install geerlingguy.apache

# Install a specific version (e.g., version shown in official docs)
ansible-galaxy role install geerlingguy.apache,3.2.0

# List roles discovered by Ansible
ansible-galaxy role list
```

The part after the comma in the second command is the **role version**; for roles installed from Galaxy, this is usually a published release tag. Roles do not support version-range expressions like `>=1.0.0,<2.0.0` the way collections do.

You can install roles directly inside a project:

```bash
mkdir -p roles
ansible-galaxy role install geerlingguy.apache,3.2.0 --roles-path ./roles
ansible-galaxy role list --roles-path ./roles
```

Depending on the OS and configuration, Ansible searches for roles by default in directories such as `~/.ansible/roles`, `/usr/share/ansible/roles`, and `/etc/ansible/roles`. The `--roles-path` (short `-p`) option lets operators control where roles are installed. Playbooks must use the same role search path, via a `roles/` directory next to the playbook, `roles_path` in `ansible.cfg`, or equivalent configuration.

### Roles from Git

For roles not published on Galaxy, you can specify a Git source:

```bash
ansible-galaxy role install \
  git+https://github.com/geerlingguy/ansible-role-apache.git,3.2.0 \
  --roles-path ./roles
```

For SCM sources, the version part can be a valid tag, branch, or commit. Use a **fixed commit** when exact reproducibility is needed; a moving branch like `main` may fetch different code across runs. For private repositories, prefer SSH authentication or an appropriate credential manager; never embed tokens or passwords in URLs committed to Git or left in shell history.

## 4. Installing a Collection from Galaxy

Syntax:

```bash
ansible-galaxy collection install <namespace.collection>
```

Example:

```bash
ansible-galaxy collection install community.general
ansible-galaxy collection list
ansible-doc community.general.timezone
```

`collection list` displays installed content and versions across the paths recognized by Ansible. `ansible-doc` confirms the expected module is available and shows its parameters.

**Specifying a collection version** uses different syntax from roles: append a colon and a version expression.

```bash
# Specific version; e.g., use only when compatible with current ansible-core
ansible-galaxy collection install 'community.general:==10.0.0'

# Version range; quote to prevent the shell from interpreting < or >
ansible-galaxy collection install 'community.general:>=10.0.0,<11.0.0'

# Install into a project directory
mkdir -p collections
ansible-galaxy collection install 'community.general:==10.0.0' -p ./collections
ansible-galaxy collection list -p ./collections
```

With `-p ./collections`, the resulting structure is `./collections/ansible_collections/community/general/`. Ansible automatically creates the `ansible_collections` level if the target path does not already end with it.

**Choose compatible versions.** The number `10.0.0` here is an illustrative version demonstrating dependency pinning, not a recommended version for every project. Check the collection's `requires_ansible` notes and your deployed Ansible version. Manually installed collections **do not automatically update** when upgrading `ansible` or `ansible-core`.

To upgrade a collection after evaluating impact:

```bash
ansible-galaxy collection install community.general --upgrade
```

Do not use `--upgrade` casually in production pipelines because newer versions may change APIs or Ansible requirements. In controlled environments, prefer updating the version in `requirements.yml`, reviewing changes, and reinstalling from the file.

## 5. Managing Dependencies with requirements.yml

Running individual install commands manually easily leads to workstations, CI, and staging using different versions. `requirements.yml` is a dependency manifest that can be version-controlled. A single file can declare **both roles and collections**.

Create `requirements.yml` at the project root:

```yaml
---
roles:
  - name: geerlingguy.apache
    version: "3.2.0"

collections:
  - name: community.general
    version: "10.0.0"
```

These are example versions; when using them in a real project, verify they are available and compatible with `ansible-core`, the OS, and the planned modules.

When using **default install paths**, you can install both groups at once:

```bash
ansible-galaxy install -r requirements.yml
```

If you want to **place roles and collections into two separate project directories**, run two explicit commands:

```bash
mkdir -p roles collections

ansible-galaxy role install \
  -r requirements.yml \
  --roles-path ./roles

ansible-galaxy collection install \
  -r requirements.yml \
  --collections-path ./collections
```

Each command processes **only one content type**:

- `ansible-galaxy role install -r ...` reads the `roles` section.
- `ansible-galaxy collection install -r ...` reads the `collections` section.
- `ansible-galaxy install -r ...` can handle **both** when using default paths.

**Note:** Official documentation warns that when installing both roles and collections from a single `requirements.yml` with a custom install path, the collections section may be skipped. Therefore, for projects needing two separate paths, use the **two dedicated commands** above rather than relying on a combined install command.

### Version Differences in requirements.yml

| Factor | Role | Collection |
| --- | --- | --- |
| Example name | `geerlingguy.apache` | `community.general` |
| Key in file | `roles` | `collections` |
| Version key | `version: "3.2.0"` | `version: "10.0.0"` |
| Version range | Version ranges are not supported. | Supports expressions such as `">=10.0.0,<11.0.0"`. |
| Source | Galaxy or Git/SCM; can use `src`. | Galaxy, artifact, source directory, Git, depending on `name`/`type`/`source`. |

In environments requiring reproducibility, **pin exact versions**, store the requirements file in Git, and upgrade through a testing process. Avoid `version: "*"` or leaving versions blank when consistent infrastructure configuration over time is the goal.

### Example Project

```text
ansible-project/
├── ansible.cfg
├── inventory.ini
├── requirements.yml
├── site.yml
├── roles/
│   └── geerlingguy.apache/
└── collections/
    └── ansible_collections/
        └── community/
            └── general/
```

**`ansible.cfg`** at the project root:

```ini
[defaults]
roles_path = ./roles
collections_path = ./collections
inventory = ./inventory.ini
```

`--roles-path ./roles` and `--collections-path ./collections` control **installation**; `roles_path` and `collections_path` in `ansible.cfg` control where **Ansible looks for content at runtime**. Both sides must align. Relative paths in Ansible configuration are resolved relative to the config file's location, making the repository portable across machines.

In some project layouts, Ansible automatically detects `roles/` and `collections/ansible_collections/` next to the playbook; declaring them explicitly in configuration makes the team less dependent on the working directory from which commands are run. Verify the loaded config file with `ansible --version` and the effective configuration with `ansible-config dump --only-changed`.

## 6. Using Content After Installation

Suppose the inventory has a `web` group containing test Linux hosts you administer, with Python and appropriate privilege escalation:

**`inventory.ini`**

```ini
[web]
web01.example.net ansible_user=deploy
web02.example.net ansible_user=deploy
```

**`site.yml`**

```yaml
---
- name: Configure web servers and timezone
  hosts: web
  become: true

  roles:
    - geerlingguy.apache

  tasks:
    - name: Set timezone on Linux hosts
      community.general.timezone:
        name: Asia/Ho_Chi_Minh
```

`roles:` loads the installed standalone role `geerlingguy.apache`. `community.general.timezone` is a module in the `community.general` collection, invoked by **FQCN**, so the module name does not depend on the playbook's `collections:` setting. The timezone task requires appropriate privileges and system utilities depending on the Linux distribution; check `ansible-doc community.general.timezone` for prerequisites before running.

**If you need to call a role inside a collection**, the name has three parts:

```yaml
---
- name: Example syntax for a role inside a collection
  hosts: all
  tasks:
    - name: Load role from organization collection
      ansible.builtin.import_role:
        name: my_namespace.my_collection.my_role
```

The second snippet only illustrates syntax. `my_namespace.my_collection.my_role` is a **fictitious name**, not a role installed in this example. When practicing, replace it with an actual role present in a collection you have selected.

## 7. Verifying Results Before Multi-Host Rollout

Run from the project directory:

```bash
# Confirm both dependency groups are installed where expected
ansible-galaxy role list -p ./roles
ansible-galaxy collection list -p ./collections

# View module documentation from the installed collection
ansible-doc community.general.timezone

# Ensure Ansible reads the expected configuration and inventory
ansible --version
ansible-inventory -i inventory.ini --graph

# Check playbook syntax and role/module names
ansible-playbook site.yml --syntax-check

# Limit hosts and preview changes
ansible-playbook site.yml --list-hosts
ansible-playbook site.yml --check --diff --limit web01.example.net

# Run on a single test host after review
ansible-playbook site.yml --limit web01.example.net

# Only then roll out to the appropriate host group
ansible-playbook site.yml --limit web
```

`--check --diff` previews changes for modules that support it; some tasks or dynamic role behaviors may not be fully simulated. `--syntax-check` does not guarantee SSH connectivity, `sudo` privileges, system dependency installation, or live host success. Test on at least one machine and review the output before expanding scope.

Ansible provides a collection verification command:

```bash
ansible-galaxy collection verify community.general
```

This command compares installed collection content against the release on the configured Galaxy server, provided the collection is in a discoverable path and still exists on the source. This is a **content integrity check**, not a replacement for vulnerability scanning or runtime compatibility testing; the command also **does not verify collection dependencies**. If using a custom install path, configure `collections_path` so Ansible finds the installed version.

## 8. Common Errors and Resolutions

| Symptom | Causes to Check | Resolution |
| --- | --- | --- |
| `the role '...' was not found` | Role not installed, wrong name, or `roles_path` misconfigured. | Run `ansible-galaxy role list -p ./roles` and check `ansible.cfg`. |
| `couldn't resolve module/action 'community.general...'` | Missing collection, wrong FQCN, or mismatched collection search path. | Use `collection list`, `ansible-doc`, and check `collections_path`. |
| Installing requirements loads only roles or only collections | Used a single-type command or custom path with combined install. | Install each type separately with `role install -r` and `collection install -r`. |
| Requested version not found | Typo in version, version yanked, or unavailable on Galaxy source. | Check release page, update `requirements.yml`, verify the source. |
| Connection, proxy, certificate, or private Galaxy access error | DNS/proxy/TLS/credentials or internal server settings. | Verify network, trusted CA certificates, and secure authentication. |
| Install succeeded but task fails on target host | Missing package, Python library, privileges, or OS support. | Read README/module docs, prepare dependencies, test on staging. |
| CI runs differently from developer machine | Implicit latest version used, or CI uses different `ansible.cfg`/paths. | Pin versions, use identical install commands, and check effective config. |

Do not fix TLS errors by adding `--ignore-certs` as a permanent configuration; fix the certificate chain or trusted CA configuration instead. Avoid overusing `--force` because it overwrites installed content; to change versions, update requirements, test, and reinstall in a controlled manner.

## 9. Remembering the Standard Operational Workflow

A reproducible installation flow for DevOps teams:

```mermaid
flowchart TD
    A["Select source, role/collection, version"] --> B["Commit requirements.yml to Git"]
    B --> C["Install roles into roles/"]
    B --> D["Install collections into collections/"]
    C --> E["Verify with list and ansible-doc"]
    D --> E
    E --> F["syntax-check / list-hosts / check --diff"]
    F --> G["Test on one staging host"]
    G --> H["Controlled rollout by host group"]
```

**Practice checklist:**

- [ ] Clearly identify the content type to install: standalone role or collection.
- [ ] Check package name, release source, license, version, and `ansible-core` compatibility.
- [ ] Record project dependencies in `requirements.yml` and pin appropriate versions.
- [ ] Install `roles` and `collections` properly, especially when using separate custom install paths.
- [ ] Verify `roles_path`, `collections_path`, and module/role FQCNs.
- [ ] Verify installation with `ansible-galaxy ... list`, `ansible-doc`, and syntax checking.
- [ ] Review expected changes with `--check --diff`, and pilot on a small number of hosts before broad rollout.
- [ ] Never commit tokens, keys, or secrets to Git; manage them with appropriate mechanisms such as Ansible Vault and your organization's secrets infrastructure.

Once you master installing roles and collections via `ansible-galaxy`, operators can reuse vetted components, synchronize content across workstations and CI/CD, and reduce configuration drift across servers.

### Official Documentation

- [Ansible — Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html)
- [Ansible — Galaxy User Guide: installing roles](https://docs.ansible.com/projects/ansible/latest/galaxy/user_guide.html)
- [Ansible — ansible-galaxy CLI reference](https://docs.ansible.com/projects/ansible/latest/cli/ansible-galaxy.html)
- [Ansible — Using collections in a playbook](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_using_playbooks.html)
- [Ansible — Configuration settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html)
