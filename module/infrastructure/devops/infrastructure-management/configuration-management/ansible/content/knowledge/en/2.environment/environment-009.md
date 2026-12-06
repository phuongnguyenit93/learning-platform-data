# Pinning Tool Versions and Dependencies for a Reproducible Ansible Environment

## 1. Why Must an Ansible Environment Be Reproducible?

In infrastructure management, a playbook often runs in multiple places: developer laptops, CI runners, operations control nodes, and disaster-recovery environments. If these places run different versions of Ansible, Python, collections, or libraries, the exact same playbook commit can behave differently. For instance, a module might change parameters between two collection versions, a filter might rely on a Python library missing in CI, or a newer Ansible version might drop support for the Python installed on target hosts.

**Version pinning** means recording the exact release or immutable identifier of a component so subsequent installations use identical inputs. **Reproducibility** is the ability to rebuild an environment with the same components, configurations, and prerequisites, achieving predictable and verifiable behavior.

The two concepts are related but distinct: pinning `ansible-core` alone is not enough to reproduce playbook execution if collections, Python libraries, connection configs, and operating systems still drift.

After this lesson, learners will be able to:

- Identify the dependency layers affecting an `ansible-playbook` run.
- Distinguish `ansible-core` releases from the `ansible` package, collections, roles, and Python packages.
- Organize manifest and lock files, install into isolated environments, and verify actually running versions.
- Understand limits of direct pinning: transitive dependencies, Git tags, image tags, operating systems, and registries can still introduce drift.
- Apply a controlled upgrade workflow, check before altering infrastructure, and keep audit trails.

## 2. Version Layers to Manage

An Ansible run traverses multiple layers. Identify which layers belong to the control node and which belong to target machines before deciding how to pin:

```mermaid
flowchart TD
    A["Source code: playbook, inventory, vars, templates, ansible.cfg"]
    B["Control node environment: OS/container + Python + ansible-core"]
    C["Content dependencies: collections + roles + plugins"]
    D["Python libraries: Jinja2, PyYAML, SDK/API, transitive dependencies"]
    E["Connectivity: SSH/WinRM, become, access keys and config"]
    F["Target machine: OS, Python/interpreter, package manager, services"]
    G["Outcome: tasks, changed, failed, actual state"]
    A --> B --> C --> D --> E --> F --> G
```

| Layer | Examples | How to Control |
| --- | --- | --- |
| **Source code version** | Playbooks, inventories, `ansible.cfg`, templates | Git commits/tags and review workflows. |
| **Control node Python** | Python 3.11, `venv` environment | Select an exact Python version; use digest-pinned images when high reproducibility is needed. |
| **Ansible engine** | `ansible-core` | Pin Python package and dependency versions with a lockfile. |
| **Collections** | `ansible.posix`, `community.general` | Declare explicit versions in Galaxy requirements; check transitive dependencies too. |
| **Roles** | Roles from Galaxy or Git | Pin exact release versions or Git commits; control download sources. |
| **Python SDKs and plugins** | `boto3`, `requests`, libraries required by modules/filters | Pin inside the exact Python environment where code runs; lock transitive dependencies if present. |
| **Target machines** | Python interpreter, OS packages, service versions | Define OS baselines, repo/snapshots, and package versions when required by operations. |
| **Artifact sources** | PyPI, Galaxy, Git repositories, container registries | Control availability, checksums/digests, mirrors, and offline capability. |

### Distinguishing `ansible` and `ansible-core`

- **`ansible-core`** provides the control CLI (`ansible-playbook`, `ansible-galaxy`, etc.) and plugins/modules under `ansible.builtin`.
- **`ansible`** is the community package bundling `ansible-core` with a curated set of collections per release. The `ansible` package version and `ansible-core` version do not share the same version numbering.
- **Collection** is a distribution unit for modules, plugins, roles, and documentation under a namespace, such as `ansible.posix`. A collection has its own release lifecycle.
- **Role** is a reusable package of tasks, handlers, defaults, templates, and files; it can come from Galaxy, Git, or internal source code.

Two common strategies are pinning a specific version of `ansible`, or using **`ansible-core` plus an explicit list of collections**. This lesson illustrates the second strategy so active dependencies stay transparent. Do not mix the two approaches casually without justification and compatibility checks.

## 3. Building a Reproducible File Set for a Project

Assume a project managing Linux hosts using `ansible.builtin` modules and the `ansible.posix` collection. The project stores declarations under Git:

```text
ansible-project/
├── requirements.in
├── requirements.lock.txt       # Generated from requirements.in; commit to Git
├── galaxy-requirements.yml
├── ansible.cfg
├── inventory.ini
├── site.yml
├── collections/                # Downloaded dependencies, reproducible
└── roles/                      # Downloaded dependencies, reproducible
```

Versions in the examples below illustrate **pinning syntax** only. For real projects, pick supported releases and check the compatibility matrix for Ansible, Python, collections, and target hosts at deployment time.

### 3.1. Pinning `ansible-core` and Locking Python Dependencies

**`requirements.in`** declares direct Python dependencies:

```text
# Illustrative example: replace with a team-verified version
ansible-core==2.18.6
```

`==` requires the exact chosen version. However, `ansible-core` pulls in other packages such as Jinja2 or PyYAML. If you only pin direct dependencies while letting transitive dependencies float, future installs may yield a different package set. You can generate a **requirements lockfile** recording transitive dependencies and release hashes.

On Linux/macOS with Python 3.11 already available, here is an example using `pip-tools` to generate the lockfile:

```bash
# Separate environment for the lockfile generator tool
python3.11 -m venv .venv-lock
. .venv-lock/bin/activate
python -m pip install "pip-tools==7.4.1"
pip-compile --generate-hashes --output-file requirements.lock.txt requirements.in
deactivate
```

`requirements.lock.txt` is a **tool-generated file** listing resolved versions and their hashes; do not hand-write a fake lockfile containing only a few direct lines. Commit this file to Git so everyone builds the exact same Python package set. On Windows, use `py -3.11 -m venv` and the appropriate activation script for PowerShell/CMD.

When building the runtime environment, create a fresh `venv` and install from the lockfile:

```bash
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install --require-hashes -r requirements.lock.txt
python -m pip check
ansible-playbook --version
```

`--require-hashes` forces `pip` to verify declared hashes, catching artifacts that do not match the locked build. A hashed lockfile must cover **every** dependency to install; if a package/wheel is unavailable on a new platform, installation may fail and require controlled re-resolution. A Python lockfile does not pin the OS, `pip`, or Python build itself, so CI environments must standardize those too.

> **Practical note:** `pip freeze` can record package versions in a clean `venv`, but its output lacks checksums by default and does not address modified artifacts or cross-platform differences. Lockfiles compiled from small input manifests are easier to review.

### 3.2. Pinning Collections and Roles

**`galaxy-requirements.yml`** declares dependencies installed via Ansible Galaxy:

```yaml
---
collections:
  - name: ansible.posix
    version: "1.6.2"

roles:
  - src: geerlingguy.nginx
    name: nginx_role
    version: "3.2.0"
```

Keep `collections` and `roles` clearly separated: they are two distinct Ansible content types with different installation and reference mechanisms. Quoting version strings helps YAML parse consistently, especially for version numbers or ranges. This example picks an **exact** version rather than a range like `>=1.0.0` to avoid installing different releases over time.

Install dependencies into project-local directories:

```bash
ansible-galaxy collection install -r galaxy-requirements.yml -p ./collections
ansible-galaxy role install -r galaxy-requirements.yml -p ./roles
```

`./collections` holds the `ansible_collections/<namespace>/<name>` structure created by Galaxy. `./roles` holds installed roles. These directories isolate dependencies across projects when runtime configs and playbooks point to them.

**`ansible.cfg`** illustrates project-scoped configuration:

```ini
[defaults]
inventory = ./inventory.ini
roles_path = ./roles
collections_path = ./collections
```

Run commands from the project root and confirm **which config file is actually active**, as Ansible has its own `ansible.cfg` search order and precedence rules. When using a custom image/Execution Environment, copy the right files, mount the right paths, and verify search paths inside that environment.

**Limitations to understand:** pinning a direct collection in `galaxy-requirements.yml` does not automatically freeze every collection it depends on. A transitive dependency declared as a version range can resolve differently on re-install. Where strict reproducibility is required, identify, verify, and pin transitive dependencies as well, or host vetted artifacts with checksums in an internal repository. For roles fetched from Git, pinning an **immutable commit hash** is generally more reliable than a branch name; tags can also be moved upstream if a publisher's workflow permits it.

## 4. Controlling the Right Execution Environment

Pinning versions only matters if every run uses **the exact location where dependencies were installed**.

### 4.1. Do Not Mix Control Node Python with Managed Node Python

`ansible-playbook` runs under Python on the control node. However, a Python module transferred to a managed node normally runs under the interpreter on the **target machine**. For example:

```ini
[web]
web01 ansible_host=192.0.2.10 ansible_user=deployer ansible_python_interpreter=/usr/bin/python3
```

`ansible_python_interpreter` only specifies the interpreter **path**; it does not guarantee that Python at that path is the exact same version across every machine. For a true baseline, you must also control the OS-installed Python version, patching policy, and compatibility with your `ansible-core` and modules.

Additionally, a cloud-integration module may need a Python SDK on the control node, the managed node, or a `delegate_to` host. For example, `boto3` must be installed in **the exact interpreter the module requires**, not blindly assumed to work simply because it is in the control node's `venv`. Always check each module/collection's own requirements documentation.

### 4.2. Pinning Platforms and Package Sources

High-reproducibility setups also define:

- **Operating system and architecture**: Linux distribution, CPU architecture, and system libraries such as OpenSSL.
- **OS package sources**: APT/YUM repositories and snapshot timestamps; `state: present` only ensures a package exists, not always its exact version.
- **Runtimes and images**: for Execution Environments or containers, pin images by **`sha256` digest** of a vetted artifact; tags can be reassigned to newer images.
- **Artifact sources**: registries, mirrors, artifact repositories, and checksums; mirror artifacts internally for offline runs or incident recovery.
- **Execution configuration**: SSH/WinRM, `become`, proxies, environment variables, `ansible.cfg`, inventories, and active plugins.

An Ansible Automation Execution Environment is one option for packaging `ansible-core`, collections, and system/Python dependencies into a consistent runtime image. You can use `ansible-builder` to describe and build images from version-controlled definitions, though you must still control base image versions and artifact sources to achieve desired reproducibility.

## 5. Step-by-Step Rebuild and Verification Workflow

Assuming the right Git commit is checked out and Python 3.11 is present, a provisioning workflow on a fresh control node might look like:

```bash
# 1. Build a clean Python environment
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install --require-hashes -r requirements.lock.txt
python -m pip check

# 2. Install Ansible content from reviewed manifests
ansible-galaxy collection install -r galaxy-requirements.yml -p ./collections
ansible-galaxy role install -r galaxy-requirements.yml -p ./roles

# 3. Record actually active Ansible versions and configuration
ansible-playbook --version
ansible-config dump --only-changed
ansible-galaxy collection list
ansible-galaxy role list -p ./roles

# 4. Verify inventory and check playbook before execution
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --list-hosts
```

In practice, if `collections/` and `roles/` already hold prior installs, outcomes may depend on leftover state. To **verify reproducibility**, run the workflow in a clean workspace or image built from scratch using the commit and manifest/lockfile under test. You do not need to wipe or overwrite dependencies in an active working project just to run a test.

After static checks pass, pick a test host or limit to one host:

```bash
ansible-playbook -i inventory.ini site.yml --limit web01 --check --diff
```

`--check` attempts to predict changes without applying them for supported modules; `--diff` shows diffs for diff-capable modules. **This is not proof that a real run will succeed**: a module might lack check-mode support, and a simulated package install will not satisfy prerequisites for subsequent tasks. Run controlled real tests in a representative environment and verify service state afterward.

### Confirming the Environment Truly Matches Pinned Versions

| What to Verify | Command or Signal | Issues Caught |
| --- | --- | --- |
| Interpreter and `ansible-core` | `ansible-playbook --version` | Whether Ansible runs from `venv` or global install, and which Python version |
| Python package set | `python -m pip check`, compare lockfile | Missing or conflicting Python dependencies |
| Installed collections | `ansible-galaxy collection list` | Missing collections, wrong versions, or unexpected install paths |
| Installed roles | `ansible-galaxy role list -p ./roles` | Missing roles, wrong paths, or wrong versions |
| Effective configuration | `ansible-config dump --only-changed` | Overridden inventory, collection, role paths, and config settings |
| Target host scope | `ansible-inventory --graph`, `--list-hosts` | Wrong groups/hosts or targeting the wrong environment |
| Playbook syntax | `--syntax-check` | Basic structural errors before connecting or modifying machines |

**Measure reproducibility with evidence:** record the Git commit, Python version, image checksum or digest, lockfile, resolved collections/roles, and key verification logs. Never put passwords, private keys, Vault passwords, or tokens in logs.

## 6. Common Causes of Lost Reproducibility

| Scenario | Why Drift Occurs | Resolution |
| --- | --- | --- |
| Unpinned `pip install ansible-core` | Install timing determines which version is picked. | Pin exact versions and use lockfiles for Python dependencies. |
| Pinning only top-level dependencies | Transitive libraries/collections can still upgrade. | Lock all required dependencies or distribute vetted artifacts. |
| Using `latest` for images or Git branches | Identifier can move to newer content. | Pin digests/commits; document update policies. |
| Running global `ansible-playbook` | Bypasses versions installed in `venv`. | Activate the right `venv`, check paths and `--version` output. |
| Multiple collection versions coexist | Ansible may load a version from an unexpected search path. | Control `collections_path`, build in clean environments, and verify versions. |
| Control node Python matches, target hosts differ | Modules require different Python/SDKs missing on hosts. | Separate controller/managed node baselines and verify each required interpreter. |
| Pinning Ansible without pinning OS packages | OS repo updates can change Nginx, Python, or OpenSSL versions. | Pin packages/snapshots where required and test on specific OS baselines. |
| Running only `--syntax-check` | Valid syntax can still fail on variables, permissions, or runtime behavior. | Combine static checks, test environments, `--check` where supported, and real acceptance checks. |

A frequent mistake is **upgrading a collection without upgrading `ansible-core` to a compatible version**, or vice versa. Newer releases may require newer Python/controllers, change module behavior, deprecate options, or alter plugins. Before updating pins, read release notes, check support docs, and test playbooks that actually invoke those components.

## 7. Controlled Upgrades Instead of Dependency Drift

A sound upgrade workflow for a DevOps team:

1. **Propose a targeted change:** for example, bump a single `ansible-core` or collection version; document rationale, security patches, features, and impact scope.
2. **Verify compatibility:** check control node Python, target node Python, collection/role requirements, OS versions, and invoked plugins.
3. **Update manifests and lockfiles:** edit source declarations, regenerate `requirements.lock.txt` using the standard process; update Galaxy manifests and locked artifacts if needed.
4. **Rebuild in a clean environment:** verify `pip check`, collection/role lists, Ansible configuration, playbook syntax, and project tests.
5. **Test changes in a representative environment:** try `--check --diff` where modules support it, then run for real on test hosts; monitor service status and unexpected `changed` tasks.
6. **Review and roll out in batches:** record Git commits, lockfiles, test results, and image digests; apply host limits or `serial` where appropriate, monitor, and keep a fallback path to the previously verified artifact/commit.

If a new release introduces bugs, rolling back to **the saved tools, manifests, and images from the prior good deployment** restores the old controller environment. That does not automatically roll back changes already applied on managed nodes; recovering host configs, data, or services requires its own rollback plan.

### Secrets and Dependency Management

Reproducibility does not require putting secrets into Git or lockfiles. Store managed secrets encrypted with **Ansible Vault**, and supply Vault passwords and artifact-download tokens via secure runtime channels. When using `--diff` or saving CI logs, consider `no_log: true` / `diff: false` on tasks handling secrets. Pinning versions controls change, but **does not prove components are vulnerability-free**; continue monitoring advisories and performing verified upgrades.

## 8. Self-Check Practice Exercise

**Scenario:** Team A runs a playbook successfully on a laptop, but CI fails with `couldn't resolve module/action 'ansible.posix.mount'`. The laptop already had `ansible.posix` installed previously; CI only ran `pip install ansible-core`.

Answer:

1. Which layers did the team pin or install, and which layer is missing?
2. Which file should the declaration be added to, and which command should CI run to install that dependency?
3. Why could results still differ if two installs point to different `collections_path` directories?
4. Why is writing `ansible.posix: >=1.0.0` insufficient to guarantee every install picks the same version?
5. When very strict reproducibility is required, beyond `requirements.lock.txt` and `galaxy-requirements.yml`, what other inputs must be controlled?

**Suggested answers:** (1) CI only installed the Ansible engine and missed the collection providing the module. (2) Declare `ansible.posix` with an exact version in `galaxy-requirements.yml` and run `ansible-galaxy collection install -r galaxy-requirements.yml -p ./collections`. (3) Ansible could resolve the module from a different collection version or fail to find the collection. (4) Version ranges let the dependency resolver pick different versions at different times. (5) Control Python/OS versions, digest-pinned images, transitive dependencies, artifact sources and checksums, runtime configuration, interpreters, and target host baselines.

## References

- [Ansible — Installation guide](https://docs.ansible.com/projects/ansible/latest/installation_guide/index.html)
- [Ansible — Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html)
- [Ansible — Installing roles](https://docs.ansible.com/projects/ansible/latest/galaxy/user_guide.html)
- [Ansible — Interpreter discovery](https://docs.ansible.com/projects/ansible/latest/reference_appendices/interpreter_discovery.html)
- [Ansible — Using execution environments](https://docs.ansible.com/projects/ansible-builder/latest/)
- [pip — Secure installs and hash-checking mode](https://pip.pypa.io/en/stable/topics/secure-installs/)
