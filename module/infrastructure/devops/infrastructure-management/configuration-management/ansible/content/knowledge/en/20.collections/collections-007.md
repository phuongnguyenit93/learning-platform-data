# Managing Installation Paths and Avoiding Version Conflicts in Ansible Collections

## 1. Why Are Path and Version Management Part of Configuration Management?

In infrastructure automation with Ansible, the same playbook may run on a personal workstation, a CI/CD control node, or an **Execution Environment** (EE) used by an automation platform. If each environment loads a different collection version, modules, plugins, roles, and default behaviors can change even when the playbook has not changed. A newer collection may also require a newer `ansible-core` than the running environment provides.

For example, Project A is tested against `ansible.posix` version `2.1.0`, while Project B uses a different version. When both share collections installed under a system account, upgrading for Project B can cause Project A's next run to execute untested code. For consistent multi-host operations, a team must determine **where collections are installed, where Ansible searches for them, which version is chosen, and whether that exact version is used in CI and production**.

After this lesson, you will be able to:

- Distinguish **collection install paths** from **Ansible collection search paths**, and distinguish both from `roles_path`.
- Configure `collections_path` / `ANSIBLE_COLLECTIONS_PATH`, install collections alongside a playbook, and verify lookup order.
- Declare collection versions in `requirements.yml`, rebuild reproducible environments, and identify version conflicts.
- Use FQCNs, verification commands, and isolated environments to reduce risk in multi-host operations.

> **Version context:** Examples use modern `ansible-core` syntax, where the recommended setting is `collections_path` (singular) and the environment variable is `ANSIBLE_COLLECTIONS_PATH`. The plural forms `collections_paths` / `ANSIBLE_COLLECTIONS_PATHS` appear in older documentation but have been removed in newer releases. Check `ansible --version` and `ansible-config` in your actual environment before applying.

## 2. Understanding the Proper Structure and Location of a Collection

A collection is a distribution unit named in the format **`namespace.collection`**, such as `ansible.posix`. Inside, it can contain `plugins/modules`, `plugins/lookup`, `roles`, `playbooks`, `meta`, and other content types.

A collection named `ansible.posix` follows this layout:

```text
<collection-root>/
└── ansible_collections/
    └── ansible/
        └── posix/
            ├── MANIFEST.json
            ├── meta/
            └── plugins/
                └── modules/
                    └── sysctl.py
```

`<collection-root>` is the **root path** configured for the installer and loader, such as `~/.ansible/collections` or `./collections`. Ansible looks down into `ansible_collections/<namespace>/<collection>`. When installing with `ansible-galaxy collection install -p ./collections`, the command creates the `ansible_collections` directory inside `./collections` if needed. **Do not point `collections_path` directly at `ansible_collections/ansible/posix`.**

Examples distinguishing key concepts:

| Concept | Used For | Example |
|---|---|---|
| Collection root | Directory where namespaces and collections are searched | `./collections` |
| Actual collection directory | Code of a specific collection | `./collections/ansible_collections/ansible/posix` |
| Module FQCN (Fully Qualified Collection Name) | Identifying a plugin in a playbook | `ansible.posix.sysctl` |
| `roles_path` | Finding standalone roles, not collection roots | `./roles` |
| `collections:` in a play | Declaring search order for certain short plugin/role names | `collections: [ansible.posix]` |

`collections:` in a playbook **does not install collections** and **does not select versions**. It only affects resolving unqualified short names. For roles inside a collection, you can call them by the full `namespace.collection.role_name`; for modules, use `namespace.collection.module_name`.

## 3. Common Installation Locations and Search Order

Ansible typically searches for collections in default roots such as:

```text
~/.ansible/collections
/usr/share/ansible/collections
```

Actual defaults depend on the Ansible version and control node configuration. Collections installed with `ansible-galaxy collection install` without `-p` normally go into the first default root, following Ansible's internal `COLLECTIONS_PATHS` setting.

In practice, four deployment strategies are common:

| Layout | Advantages | Risks / Conditions |
|---|---|---|
| User's `~/.ansible/collections` | Quick to use, requires no system privileges | Multiple projects under the same account can share collections; hard to reproduce versions |
| System `/usr/share/ansible/collections` | Convenient on shared control nodes | Upgrades can affect multiple projects; requires permission and release governance |
| `./collections` alongside the playbook | Isolates projects, easy to test and reproduce | Must install cleanly from `requirements.yml`; must align with search configuration |
| Execution Environment | Packages Ansible, collections, and dependent libraries | Must build, test, and pin environment image/digest |

### Search Priority Is Not a Version Dependency Resolver

If the same collection FQCN exists in **multiple roots**, which one gets loaded depends on Ansible's active paths and search order. Ansible **does not read a project's version requirement and pick a matching version at playbook runtime**. Within a single install root, `ansible-galaxy` also does not maintain multiple versions of the same collection side by side like package managers creating separate virtual environments.

For example, both directories below contain `ansible.posix`:

```text
/opt/project-a/collections/ansible_collections/ansible/posix
~/.ansible/collections/ansible_collections/ansible/posix
```

If Project A expects to use its local copy, but Ansible is configured to search the shared root first, the playbook may execute an unintended version. Seeing that `ansible-galaxy collection install` succeeded is **not enough**: verify both the install location and the runtime search configuration.

## 4. Configuring `collections_path` to Specify Exact Paths

Place an `ansible.cfg` file in the project directory:

```ini
# ansible.cfg
[defaults]
collections_path = ./collections
```

For path options in `ansible.cfg`, relative values like `./collections` are generally resolved relative to the location of **the configuration file being used**. In this example, Ansible searches under `./collections/ansible_collections/`. This is a simple way to reduce reliance on collections pre-installed in the operator's user account.

You can also use an environment variable:

```bash
# Example in a Linux/macOS shell, run from the project directory
export ANSIBLE_COLLECTIONS_PATH="$PWD/collections"
ansible-playbook -i inventory.ini deploy.yml --syntax-check
```

When specifying **multiple roots**, separate paths with `:` on Linux/macOS; order matters:

```bash
export ANSIBLE_COLLECTIONS_PATH="$PWD/collections:$HOME/.ansible/collections"
```

Typically, you should use **a single project-specific root** so missing collections fail early rather than silently falling back to an uncontrolled version in a shared root. If you intentionally use multiple roots, document the reason and priority order.

### Verifying Which Configuration File Is Active

Ansible searches for `ansible.cfg` in the standard order: `ANSIBLE_CONFIG` (if set) → `ansible.cfg` in the current working directory → `~/.ansible.cfg` → `/etc/ansible/ansible.cfg`, and uses **the first file found**. Running commands from a different directory, or having `ANSIBLE_CONFIG` set in CI, can therefore alter collection search paths.

```bash
ansible --version
ansible-config dump --only-changed
ansible-config dump | grep '^COLLECTIONS_PATHS'
```

`ansible --version` shows the active config file and `ansible-core` version. `ansible-config dump --only-changed` reveals overridden settings; the last command inspects the effective collection path setting directly. Note that the **internal key name** shown in `dump` output may still appear as `COLLECTIONS_PATHS`, whereas **the key written in `ansible.cfg`** is `collections_path`.

> **Configuration note:** Environment variables can override settings in `ansible.cfg`. If project configuration looks right yet the wrong collection is loaded, check `ANSIBLE_CONFIG`, `ANSIBLE_COLLECTIONS_PATH`, your current directory, and `ansible-config dump` first.

## 5. Installing Collections Alongside the Playbook: A Reproducible Example

Suppose a team has a Linux configuration management project:

```text
infra-web/
├── ansible.cfg
├── requirements.yml
├── inventory.ini
├── deploy.yml
└── collections/
    └── ansible_collections/
        └── ansible/
            └── posix/
                └── ...
```

`requirements.yml` is the input contract ensuring the entire team uses the same collection version:

```yaml
# requirements.yml
---
collections:
  - name: ansible.posix
    version: "==2.1.0"
```

Version `2.1.0` is an actual `ansible.posix` release chosen **as a version-pinning example**; do not assume it fits every project. In real deployments, select a tested version and check its `requires_ansible` constraint against your `ansible-core` version.

Project `ansible.cfg`:

```ini
[defaults]
collections_path = ./collections
```

From inside `infra-web/`, install from the dependency manifest:

```bash
ansible-galaxy collection install -r requirements.yml -p ./collections
```

`-p` / `--collections-path` is the **install destination**, distinct from `collections_path` used when Ansible **searches at runtime**. The two values must match. If `-p` points somewhere absent from the search configuration, Ansible may warn and fail to find the collection during execution. Create this structure via the install command rather than manually placing files at the wrong directory depth.

Verify:

```bash
# View versions present in the project root
ansible-galaxy collection list -p ./collections

# View help for a module by its full collection name
ansible-doc -t module ansible.posix.sysctl
```

When `ansible-doc` resolves the module in the same Ansible environment that runs playbooks, it indicates the collection search path is aligned. However, this command **does not replace version verification** via `ansible-galaxy collection list` and install source checks; if two versions exist in two paths, inspect lists per root.

Example of using a plugin by FQCN in a playbook (run only on suitable Linux hosts after understanding the impact of sysctl settings):

```yaml
# deploy.yml
---
- name: Example using a module from a pinned collection
  hosts: linux
  become: true
  gather_facts: false
  tasks:
    - name: Configure connection backlog limit
      ansible.posix.sysctl:
        name: net.core.somaxconn
        value: '1024'
        state: present
        reload: true
```

```bash
# Check syntax first
ansible-playbook -i inventory.ini deploy.yml --syntax-check

# Preview expected changes on selected host scope
ansible-playbook -i inventory.ini deploy.yml --check --diff --limit linux
```

`ansible.posix.sysctl` is an FQCN, preventing confusion with identically named modules from other collections. Keep `--limit` narrow in test environments; `--check` results depend on each module's check mode support and do not replace testing on real systems.

## 6. Managing Versions with `requirements.yml`

### Version Syntax and Impact

Ansible Galaxy allows specifying exact versions or version ranges:

```yaml
---
collections:
  - name: ansible.posix
    version: "==2.1.0"      # Select exact tested version
  # General syntax example for another collection:
  # - name: example.namespace
  #   version: ">=1.2.0,<2.0.0"
```

| Constraint | Meaning | Best Suited For |
|---|---|---|
| `==2.1.0` | Install only `2.1.0` | Reproducing environments in CI / production |
| `>=1.2.0,<2.0.0` | Install latest matching version at install time | Testing upgrades within an accepted compatibility range |
| `version` omitted | Use latest version satisfying dependency solver | Short-term testing without reproducibility requirements |

For multi-host deployment workflows requiring consistent outcomes, **pin exact versions** in `requirements.yml` and also control the `ansible-core` version. Using version ranges during development helps discover new releases, but two installs on two different days can pick different versions. Once a new version is tested and accepted, explicitly update the pinned number.

Equivalent direct install command:

```bash
ansible-galaxy collection install 'ansible.posix:==2.1.0' -p ./collections
```

Collections can have **dependencies** on other collections. Pinning a top-level collection does not implicitly pin all transitive dependency versions for every future build. Therefore, inspect actual install outputs, review dependency resolution, and standardize the runtime environment. When strict reproducibility is required, record all resolved versions, add necessary constraints, and test them together.

### Pinning a Version Does Not Guarantee an Upgrade Succeeded

Suppose `./collections` already contains an older version of `ansible.posix`. Simply editing `requirements.yml` and re-running install **should not be taken as proof** that the on-disk version was replaced properly. Whether an existing version is kept, skipped, or replaced depends on install flags and current state. The most reliable check in CI is to build in a **clean target directory**, install from requirements, and inspect the installed list before running.

If you need an intentional update in a long-lived environment, consult `ansible-galaxy collection install --help` for `--upgrade`, `--force`, and dependency handling flags. Avoid silently updating a collection directory shared across multiple projects.

## 7. Version Conflicts: Three Scenarios and Resolutions

### Scenario A — Two Projects Need Different Versions of the Same Collection

```text
project-a/
├── ansible.cfg            # collections_path = ./collections
├── requirements.yml       # ansible.posix == 2.1.0
└── collections/ansible_collections/ansible/posix/

project-b/
├── ansible.cfg            # collections_path = ./collections
├── requirements.yml       # Different version, tested by project B
└── collections/ansible_collections/ansible/posix/
```

These are two **isolated** environments: each project installs its own collections, uses its own config, and runs from its own directory/configuration. If both pipelines run on the same control node, make sure each pipeline loads its own `ansible.cfg` and does not inherit a shared `ANSIBLE_COLLECTIONS_PATH` pointing to another project's version.

When stricter isolation is needed, give each project a version-pinned container/Execution Environment. This is ideal when the two projects also require different `ansible-core` or Python library versions.

### Scenario B — Two Collections Depend on Incompatible Versions

Hypothetical example: collection X requires `shared.utils` in the `1.x` branch, while collection Y only supports `shared.utils` from `2.x`. Installing both X and Y into a single root cannot satisfy both constraints unless a common compatible version exists.

Step-by-step resolution:

1. Inspect the dependency resolver's error message and each collection's dependency metadata.
2. Look for a pair of X/Y versions sharing a valid dependency intersection; read release notes before changing versions.
3. If no common intersection exists, separate the two workflows into independent environments rather than forcing one version to mask the conflict.
4. Install into a clean environment, record final versions, and re-run playbooks with `--check` or suitable integration tests.

Forcing a dependency override may let installation finish yet cause failures at module, plugin, or role runtime. Reproducibility requires controlling the **entire dependency graph**, not just the top-level versions in requirements.

### Scenario C — Short-Name Module Collision Between Collections

Suppose two collections both provide a plugin named `manage_config`. Calling the plugin simply as `manage_config` makes the outcome depend on the active search path and `collections:` list. Call it directly by FQCN instead:

```yaml
- name: Call specific plugin to avoid ambiguity
  example_namespace.example_collection.manage_config:
    path: /tmp/example.conf
```

This is **illustrative syntax**, not a plugin guaranteed to exist. In real playbooks, replace it with the exact FQCN and parameters confirmed in the installed collection's documentation. For built-in modules, use explicit forms such as `ansible.builtin.copy` and `ansible.builtin.template`.

**Distinguishing two conflict types:** FQCNs distinguish **two plugins from two different namespaces/collections**. They **do not select between two versions** of **the same** `namespace.collection` across two roots. That latter case must be resolved via installation layout and environment configuration.

## 8. Pitfalls of `collections:` and Roles in Playbooks

A commonly seen shorthand pattern:

```yaml
- name: Example short search path declaration
  hosts: linux
  collections:
    - ansible.posix
  tasks:
    - name: Use sysctl with short module name
      sysctl:
        name: net.core.somaxconn
        value: '1024'
        state: present
```

The syntax above can resolve `sysctl` from the collection list, but in long-lived code prefer **`ansible.posix.sysctl`** so the plugin source is explicit right on the task. More importantly, a role called by a playbook **does not automatically inherit** the play-level `collections:` list when resolving plugins inside the role. A role can set its own search order in `meta/main.yml` or use FQCNs in its own tasks.

Thus, there are two separate layers to manage:

- **Installation layer:** `requirements.yml`, `ansible-galaxy collection install`, root paths, and versions.
- **Reference layer:** FQCNs in playbooks, roles, and Jinja2 plugins to explicitly specify the intended implementation.

Neither layer replaces the other.

## 9. Recommended Workflow for DevOps Teams and CI/CD

A workflow suitable for multiple hosts and team members:

```mermaid
flowchart TD
    A[Select compatible ansible-core and collections] --> B[Pin versions in requirements.yml]
    B --> C[Create fresh environment and isolated collection root]
    C --> D[Install via ansible-galaxy]
    D --> E[Verify paths and installed versions]
    E --> F[Run syntax check and --check on test group]
    F --> G[Approve and roll out in batches]
    G --> H[Record deployed environment versions]
```

Example verification commands in a job running from a project directory with an inventory and Ansible available:

```bash
# 1. Check engine version and config load location
ansible --version
ansible-config dump --only-changed

# 2. Install into project-specific path (clean environment)
ansible-galaxy collection install -r requirements.yml -p ./collections

# 3. Verify collection versions actually present on disk
ansible-galaxy collection list -p ./collections

# 4. Verify Ansible resolves the required module
ansible-doc -t module ansible.posix.sysctl

# 5. Check playbook before deployment
ansible-playbook -i inventory.ini deploy.yml --syntax-check
ansible-playbook -i inventory.ini deploy.yml --check --diff --limit linux
```

`--check` and `--diff` may need secret protection: tasks rendering files with passwords, tokens, or sensitive data should not leak them in CI output. Use Ansible Vault or approved secrets mechanisms, and set `no_log: true` on appropriate tasks; note that `no_log` also reduces visibility when debugging.

In stricter pipelines, standardize the entire **Execution Environment**, including `ansible-core` version, collections, Python libraries needed by plugins, and image digest. `requirements.yml` only manages collections; it **does not replace pinning** the Ansible engine version or controller Python dependencies. Dependencies running on managed nodes must also be prepared in their actual execution locations.

## 10. Diagnosing Path and Version Issues

| Symptom | Common Likelihood | Check / Resolution |
|---|---|---|
| `couldn't resolve module/action` | Collection not installed or install root missing from search path | Check `ansible-galaxy collection list -p`, `collections_path`, `ANSIBLE_COLLECTIONS_PATH`, FQCN, and `ansible-doc` |
| Install succeeded yet runtime loads old version | Another copy exists on search path; different config used; installed to unintended root | Check `ansible --version`, `ansible-config dump`, list collections per root; isolate root |
| Works for person A, fails in CI | Different `requirements.yml`/root/version or CI uses a different `ansible-core` | Install in fresh environment from identical dependencies and pin engine properly |
| Install reports unsatisfied dependency | Conflicting version constraints in dependency graph | Find compatible version set; if none exists, separate environments |
| `requires_ansible` warning | Collection requires an `ansible-core` version outside supported range | Check metadata/release notes and pick compatible pair; do not ignore warning |
| Short-named module runs wrong plugin | `collections:` search order or colliding plugin name | Use module FQCN; especially use explicit FQCNs for Jinja2 lookup/filter plugins |
| `ansible.cfg` appears ignored | Running from another CWD, `ANSIBLE_CONFIG` override, or world-writable CWD | Check loaded config path via `ansible --version` and environment variables |
| Installed with `-p` but Ansible warns about path | Install target root is not in configured search paths | Align `-p ./collections` with `[defaults] collections_path = ./collections` |

### Checklist Before Accepting a Version Change

- [ ] Selected an `ansible-core` version matching `requires_ansible` of the collection and its dependent collections.
- [ ] `requirements.yml` specifies main collections, trusted sources, and tested versions.
- [ ] Installation occurs in an isolated root or reproducible Execution Environment.
- [ ] `ansible-config dump` and `ansible-galaxy collection list` reflect the expected root and version.
- [ ] Playbooks/roles reference modules via FQCN to avoid name collisions.
- [ ] Ran syntax check, appropriate check mode/diff, and tested on a limited host subset.
- [ ] Recorded environment versions to allow reverting to the previous version if rollout hits issues.

## 11. Practice Exercises

**Exercise 1 — Create an isolated collection project**

Create a test directory containing `ansible.cfg` with `collections_path = ./collections` and `requirements.yml` pinning `ansible.posix` `2.1.0`. Run `ansible-galaxy collection install -r requirements.yml -p ./collections`, then verify the `collections/ansible_collections/ansible/posix` structure and `ansible-galaxy collection list -p ./collections` output.

**Exercise 2 — Discover plugin load sources**

Inside the project directory, run `ansible --version`, `ansible-config dump --only-changed`, and `ansible-doc -t module ansible.posix.sysctl`. Explain the purpose of all three commands: checking engine/config, effective install path, and module resolution. Try setting `ANSIBLE_COLLECTIONS_PATH` to a **different** isolated root in a test shell and observe the difference. Revert the environment variable afterward.

**Exercise 3 — Simulate a conflict between two projects**

Create `project-a` and `project-b`, each with its own `ansible.cfg`, `requirements.yml`, and `collections/` directory. Choose two different `ansible.posix` versions compatible with the test machine's `ansible-core`. Install each project, compare `ansible-galaxy collection list -p`, and explain why each pipeline must load its own configuration. You do not need to run host-modifying playbooks to observe the versioning behavior.

**Self-check question:** `requirements.yml` specifies `ansible.posix == 2.1.0`, yet running the playbook uses a different version. Name three possible causes.

*Hint:* The new version was not actually installed into the target root; Ansible is searching a different root than the one installed into; or effective configuration is overridden by `ANSIBLE_CONFIG`/`ANSIBLE_COLLECTIONS_PATH`. Using an FQCN alone will not fix these three causes.

## Official References

- [Ansible — Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html): installing with Galaxy, `-p`, directory next to playbook, requirements, and version constraints.
- [Ansible — Configuration settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html): `collections_path`, `ANSIBLE_COLLECTIONS_PATH`, configuration precedence, and `requires_ansible` mismatch.
- [Ansible — Using collections in a playbook](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_using_playbooks.html): FQCN, `collections:`, and lookup scope inside roles.
- [Ansible — ansible.posix repository](https://github.com/ansible-collections/ansible.posix): collection releases, compatibility requirements, and plugin examples.
