# Declaring `requirements.yml` and Pinning Dependency Versions in Ansible Collections

In Ansible, a **collection** is a content package named in the form `namespace.collection` that can contain modules, plugins, roles, and playbooks. When a playbook relies on content outside `ansible-core`, working on a developer workstation does not guarantee identical execution in CI or production. Each *control node* may have different collection versions installed.

The **`requirements.yml`** file declares the collections (and, if needed, standalone roles) that a project needs to install. Combining this file with a **version pinning** strategy is the fundamental way to deploy infrastructure configuration consistently across inventory, playbooks, and multiple machines. This belongs to the **Collections** chapter of module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`: learning Ansible from connections, modules, Jinja2 variables, and roles to dependency management, Vault, and pre-deployment change verification.

## 1. Learning Objectives

After this lesson, you will be able to:

- Write a properly structured `requirements.yml` for multiple collections.
- Distinguish omitting versions, specifying version ranges, and pinning exact versions.
- Install, list, and inspect collections using `ansible-galaxy`.
- Manage collection install locations so development and CI environments use the exact expected versions.
- Distinguish collections, standalone roles, `ansible-core`, and runtime Python libraries.
- Recognize the limits of pinning direct dependencies and how to control transitive dependencies.
- Establish a tested upgrade workflow instead of letting every run pick new versions automatically.

## 2. Why Is `requirements.yml` Needed?

Suppose a playbook uses the `ansible.posix.sysctl` module to configure a kernel parameter on Linux hosts:

~~~yaml
---
- name: Configure Linux hosts
  hosts: linux_servers
  become: true
  tasks:
    - name: Set vm.swappiness
      ansible.posix.sysctl:
        name: vm.swappiness
        value: "10"
        state: present
        reload: true
~~~

The `ansible.posix.sysctl` module belongs to the `ansible.posix` collection. Installing only `ansible-core` does not guarantee this collection is present; the community `ansible` package may include a set of collections, but its contents and versions vary by release.

If machine A has `ansible.posix` version 1.x while machine B has 2.x, modules or parameter handling may behave differently. When a project declares its dependencies, others can prepare environments from a single unified manifest:

~~~text
Ansible Project
  ├── requirements.yml (which collections, which versions)
  ├── ansible.cfg      (where to find collections)
  ├── inventory.ini    (which hosts to manage)
  └── site.yml         (what to do on those hosts)
             |
             v
ansible-galaxy collection install -r requirements.yml
             |
             v
Collections installed on the control node
             |
             v
ansible-playbook -i inventory.ini site.yml
~~~

`requirements.yml` is an **installation requirements manifest** read by `ansible-galaxy`. It is not a playbook and does not automatically install anything when `ansible-playbook` is called: installation must still occur during machine provisioning or pipeline preparation.

## 3. Basic Syntax of `requirements.yml`

For collections, the minimal structure is a top-level `collections` key containing a list of package names:

~~~yaml
---
collections:
  - ansible.posix
  - community.general
~~~

This structure is valid, but **does not pin versions**. When versions must be specified, use the mapping/object form:

~~~yaml
---
collections:
  - name: ansible.posix
    version: "==1.5.4"
  - name: community.general
    version: "==8.5.0"
~~~

The two version numbers above are **examples of existing releases**, used to illustrate pinning syntax. They are not recommendations for current production use; verify compatibility with `ansible-core` and your environment before choosing versions.

Key attributes in each `collections` entry:

| Field | Meaning | Example |
|---|---|---|
| `name` | Full collection name `namespace.collection`, or path/URI for special sources | `ansible.posix` |
| `version` | Exact version or version constraint; defaults for Galaxy to the latest compatible release | `"==1.5.4"` |
| `source` | Galaxy/Automation Hub server providing the collection | `https://galaxy.ansible.com` |
| `type` | Source type such as `galaxy`, `git`, `file`, `url`, `dir`, `subdirs` | `galaxy` |
| `signatures` | Additional signature URIs to verify collections distributed via a Galaxy server | List of URIs |

Example specifying the download source explicitly:

~~~yaml
---
collections:
  - name: ansible.posix
    version: "==1.5.4"
    type: galaxy
    source: https://galaxy.ansible.com
~~~

Usually only `name` and `version` are needed; `source` is optional if the system uses default Galaxy or already configures a private server. When using an internal Automation Hub, configure the server and credentials in the appropriate place; avoid embedding tokens or passwords in files committed to Git.

### Distinguishing from Commonly Confused Files

| File | What Content Does It Manage? |
|---|---|
| `requirements.yml` | Collections and standalone roles installed by `ansible-galaxy` |
| `requirements.txt` / `pyproject.toml` | Python libraries on the control node or inside an execution environment |
| `galaxy.yml` | Metadata of **a collection you publish**, which can declare collection dependencies |
| Role `meta/main.yml` | Metadata and optional role dependencies of **a single role** |
| `ansible.cfg` | Configuration for how Ansible runs, discovers plugins, and accesses Galaxy |

`requirements.yml` alone cannot pin versions of Python, `ansible-core`, or OS libraries such as `rsync`. Those require separate environment management mechanisms.

## 4. Three Version Pinning Strategies

### 4.1. Unpinned: Always Open to Newer Releases

~~~yaml
collections:
  - name: ansible.posix
~~~

Omitting `version` is equivalent to requesting `*`. When installing in a fresh environment, the tool can pick the latest compatible published release. This is convenient for short-lived tests, but uncontrolled changes can cause pipelines run at two different times to install different versions.

### 4.2. Version-Range Pinning: Balancing Updates and Compatibility Bounds

~~~yaml
collections:
  - name: ansible.posix
    version: ">=1.5.0,<2.0.0"
~~~

The install command picks the **latest version satisfying all constraints** in the range. This is useful if a project accepts updates within the 1.x line, though behavior changes between installs remain possible.

Operators supported for collections fetched from Galaxy:

| Operator | Example | Meaning |
|---|---|---|
| `==` | `"==1.5.4"` | Exact version |
| `>=` | `">=1.5.0"` | Greater than or equal to version |
| `>` | `">1.5.0"` | Greater than version |
| `<=` | `"<=1.6.0"` | Less than or equal to version |
| `<` | `"<2.0.0"` | Less than version |
| `!=` | `"!=1.5.2"` | Exclude version |
| `*` | `"*"` | Allow latest version |

Constraints can be combined with commas:

~~~yaml
collections:
  - name: ansible.posix
    version: ">=1.5.0,!=1.5.2,<2.0.0"
~~~

**Always quote version expressions** so YAML and shells do not misinterpret characters like `>`, `<`, or commas. Ansible ignores *pre-release* versions by default when resolving constraints; if you intentionally want a release like `2.0.0-beta.1`, request it explicitly with `"==2.0.0-beta.1"`.

### 4.3. Exact Pinning: More Stable for CI and Production

~~~yaml
collections:
  - name: ansible.posix
    version: "==1.5.4"
  - name: community.general
    version: "==8.5.0"
~~~

When building a new environment, the **direct** dependencies above are requested at the exact specified versions. This turns dependency updates into reviewable commits.

Important note: **pinning direct collections does not mean the entire environment is completely locked**. A collection may declare dependencies on other collections using version ranges; if transitive dependencies resolve differently, environment builds can still vary. `ansible-core`, Python, the OS, and external libraries must also be controlled.

### Which Strategy Should You Choose?

| Scenario | Recommended Approach | Trade-off |
|---|---|---|
| Experimental lab | Unpinned or broad range | Easy to get newest versions, hard to reproduce bugs |
| Active development with continuous testing | Bounded version range with compatibility CI | Can still pull newer versions on fresh installs |
| Production deployment, audited environments, reproducible CI | Exact pinning of verified versions | Requires proactive periodic upgrades |
| Fully offline environment | Pinned versions + stored artifacts and required dependencies | Extra artifact management effort |

For systems requiring consistent multi-host operations, a practical workflow is to **test new versions in staging**, then update exact pins in a pull request and run checks before release.

## 5. Installing Collections from `requirements.yml`

Assume you are in the project directory containing `requirements.yml`:

~~~bash
# Check the Ansible version available on the control node
ansible --version

# Install collections according to requirements.yml
ansible-galaxy collection install -r requirements.yml

# List installed collections and versions
ansible-galaxy collection list

# Read documentation for a module in a specific collection
ansible-doc -t module ansible.posix.sysctl
~~~

By default, Ansible installs collections into a path on the configured collection search path, typically `~/.ansible/collections/ansible_collections/`. `ansible-galaxy collection list` may show **multiple install locations**. Inspect which path and version the playbook actually resolves, especially on machines with pre-existing Ansible installations.

When an exact version is specified and already installed, the tool may skip reinstalling. Avoid routinely using `--upgrade` or `--force` in stable pipelines because they alter install behavior; first control versions in the requirements file and build in clean environments when verifying reproducibility.

### Installing into a Project-Specific Directory

Installing collections alongside the playbook reduces interference from globally installed collections:

~~~bash
# Run from the project root directory
ansible-galaxy collection install -r requirements.yml -p ./collections

# Check versions in the project-specific path
ansible-galaxy collection list -p ./collections
~~~

The `-p ./collections` option specifies the **parent directory**, inside which the tool creates `ansible_collections`. Expected layout:

~~~text
infra-ansible/
├── ansible.cfg
├── inventory.ini
├── requirements.yml
├── site.yml
└── collections/
    └── ansible_collections/
        ├── ansible/
        │   └── posix/
        └── community/
            └── general/
~~~

To keep download location and Ansible's plugin lookup location aligned, configure `ansible.cfg` in the project:

~~~ini
[defaults]
collections_path = ./collections
~~~

The `collections_path` value points to the **parent directory** of `ansible_collections`, not directly to `.../ansible_collections`. Run commands in a context that loads the right `ansible.cfg` and use `ansible-config dump --only-changed` to verify active settings. Without proper path configuration, installation can succeed while playbooks still fail to locate modules.

**Should `collections/ansible_collections` be committed?** Typically teams commit `requirements.yml` and `ansible.cfg`, and CI/build steps fetch artifacts from managed sources. In offline or audited environments, artifacts can be stored in an internal repository with recorded checksums and sources. Committing all dependency source code into the project repository is not mandatory.

## 6. Using Installed Collections in Playbooks

Prefer calling modules by **Fully Qualified Collection Name (FQCN)** to make provenance clear and reduce name ambiguity:

~~~yaml
---
- name: Manage kernel settings on Linux
  hosts: linux_servers
  become: true
  tasks:
    - name: Tune swappiness behavior
      ansible.posix.sysctl:
        name: vm.swappiness
        value: "10"
        state: present
        reload: true
~~~

Where:

- `ansible.posix` is the collection declared in `requirements.yml`.
- `sysctl` is the module name.
- `name`, `value`, and `state` are module parameters, **not** version management fields.

Using FQCNs lets readers inspect the exact module via `ansible-doc ansible.posix.sysctl`. This command checks the installed environment before running tasks; reading documentation itself makes no changes to target hosts.

## 7. Managing Both Roles and Collections in One File

In addition to `collections:`, the requirements file can contain `roles:` for standalone roles installed via the legacy Ansible Galaxy role mechanism:

~~~yaml
---
roles:
  - name: geerlingguy.java
    version: "1.9.6"

collections:
  - name: ansible.posix
    version: "==1.5.4"
  - name: community.general
    version: "==8.5.0"
~~~

Distinguish the three commands:

~~~bash
# Install both standalone roles and collections in the file above
ansible-galaxy install -r requirements.yml

# Process only the collections section
ansible-galaxy collection install -r requirements.yml

# Process only the roles section
ansible-galaxy role install -r requirements.yml
~~~

**Note:** Collection **version range** constraints do not apply in the same way to standalone roles. For roles, specify the exact desired version/tag (e.g., `"1.9.6"`). Ansible also has a limitation when installing **both roles and collections in a single command with custom install paths**: collections may be skipped in some cases. When custom paths are needed, run separate `collection install` and `role install` commands with their respective paths.

A **role inside a collection** (for example `vendor.platform.web`) is distributed with the collection; do not add it to `roles:` to install separately. `roles:` above is for standalone Galaxy roles.

## 8. Transitive Dependencies and True Reproducibility

A collection A can declare a dependency on collection B in A's own `galaxy.yml`. When installing A from Galaxy, `ansible-galaxy` can resolve and download B according to constraints declared by A.

~~~mermaid
flowchart LR
    R["requirements.yml<br/>A == 2.3.0"] --> A["Collection A<br/>2.3.0"]
    A --> B["Collection B<br/>>=1.0.0,<2.0.0"]
    B --> C["Version selected at install<br/>may vary over time"]
~~~

Even when A is pinned to an exact version, a new release of B can appear and satisfy A's range. For highly reproducible deployments:

1. **Pin tested direct dependencies** in `requirements.yml`.
2. **Inspect transitive dependencies**, adding explicit constraints for them if needed and if compatible with other collections' metadata.
3. **Fix `ansible-core` and Python versions** on the control node/execution environment; check `requires_ansible` and compatibility docs for each collection.
4. **Use immutable artifacts or execution environments** for a given release when exact reproducibility is required.
5. **Record actual resolved versions after environment builds** via `ansible-galaxy collection list` alongside build metadata for incident investigation.

`requirements.yml` **is not a full lockfile** storing the entire dependency tree with checksums for every artifact. That is why pinning only direct inputs does not solve reproducibility completely.

### Checking Version Conflicts

For example, A requires `B>=2.0.0` while the project pins `B==1.9.0`. No single version of B can satisfy both constraints simultaneously. Resolve this by selecting compatible versions of A and B, then testing in a clean environment. Do not force-skip dependency resolution just to make installation succeed, as errors may surface later during playbook execution.

### Compatibility with Ansible Core

Collections can declare supported Ansible version requirements. You can check:

~~~bash
ansible --version
ansible-galaxy collection list
ansible-doc -t module ansible.posix.sysctl
~~~

A successful install does not prove every module is compatible with the current `ansible-core` version or target host OS. Inspect collection metadata/docs and run playbook test suites against realistic environments.

## 9. Collections from Git, Tarball Artifacts, and Private Sources

When a collection is not on Galaxy or requires an internal fix, other sources can be specified.

### From a Git Repository

~~~yaml
---
collections:
  - name: https://github.com/example-org/ansible-collection-platform.git
    type: git
    version: "v1.2.0"
~~~

The example above uses an **illustrative URL** and references a Git tag. Unlike Galaxy's `version`, `version` with `type: git` is a **branch, tag, or commit-ish**. A branch like `main` can move forward; tags can be altered if repository governance does not protect them. For better reproducibility, point to a specific commit hash and control the source.

Never embed tokens or passwords into Git URLs inside `requirements.yml`. Use SSH keys, credential managers, or secure CI platform authentication.

### From a Packaged Collection File

~~~yaml
---
collections:
  - name: /opt/artifacts/ansible/ansible-posix-1.5.4.tar.gz
    type: file
~~~

The path above is illustrative and must be replaced with an actual artifact. When specifying a relative path in the requirements file, Ansible resolves it **relative to the working directory where the command runs**, not automatically relative to `requirements.yml`'s location. In CI, therefore, use a well-defined working directory.

### From an Internal Galaxy / Automation Hub

~~~yaml
---
collections:
  - name: company.platform
    version: "==2.4.1"
    type: galaxy
    source: https://automation-hub.example.org/
~~~

The names and URL above are fictitious examples. In practice, configure Galaxy/Automation Hub endpoints and credentials, preferably via `ansible.cfg` combined with environment variables or a CI secret manager. Specifying a trusted source prevents accidentally pulling a same-named package from a different registry.

## 10. Offline Environments and Integrity Verification

You can pre-download collections and their dependencies to transfer into air-gapped networks without Galaxy access:

~~~bash
# On a machine with network access
ansible-galaxy collection download -r requirements.yml -p ./offline-collections
~~~

The `download` command creates collection packages and a generated `requirements.yml` for offline installation. After transferring **the entire directory** to the target machine, run from inside that artifact directory:

~~~bash
cd offline-collections
ansible-galaxy collection install -r requirements.yml -p ../collections
~~~

The `requirements.yml` generated for this offline step plays a different role from the original file in Git: it typically references downloaded tarballs and resolved dependencies. Track versions, sources, and checksums per team policy to ensure the right artifacts are deployed.

For collections signed by a distribution server, `ansible-galaxy` supports signature verification (requiring an appropriate keyring and configuration). Illustrative example showing additional signature declarations:

~~~yaml
---
collections:
  - name: namespace.collection
    version: "==1.0.0"
    signatures:
      - https://example.org/signatures/namespace.collection-1.0.0.asc
~~~

The URL is fictitious and cannot be used directly. This mechanism applies to **distribution servers** supporting signatures; it does not apply similarly to packages installed directly from Git, source directories, or tarball URLs/files. Never replace source, version, and checksum checks with blind trust in a collection name.

## 11. Recommended Workflow for DevOps Teams and CI/CD

A clear workflow prevents laptops, staging, and production from drifting onto different versions.

~~~mermaid
flowchart TD
    A["Propose collection version bump"] --> B["Update requirements.yml"]
    B --> C["Build clean control node / execution environment"]
    C --> D["Install collections and record versions"]
    D --> E["Syntax check, lint, impact check"]
    E --> F{"Tests pass?"}
    F -- "No" --> B
    F -- "Yes" --> G["Review and approve change"]
    G --> H["Promote same artifact to production"]
~~~

Typical verification commands from the project directory:

~~~bash
# 1. Build project dependency directory from approved list
ansible-galaxy collection install -r requirements.yml -p ./collections

# 2. Record actually installed versions
ansible-galaxy collection list -p ./collections

# 3. Verify plugin resolution
ansible-doc -t module ansible.posix.sysctl

# 4. Check playbook syntax
ansible-playbook -i inventory.ini site.yml --syntax-check

# 5. Preview changes on appropriate hosts
ansible-playbook -i inventory.ini site.yml --check --diff
~~~

`--syntax-check` does not install dependencies, and `--check --diff` does not guarantee full simulation of all modules or interactions across tasks. For secret contents (Vault, tokens, passwords, keys), use diff only where it will not expose sensitive data; configure `no_log` or disable diff for sensitive tasks.

In CI, use versioned images or execution environments, rebuild in a clean environment to catch missing dependencies, run appropriate lint/tests, and promote the same tested image/artifact to release stages. If re-downloading from the network on every deployment is permitted, understand that registries and transitive dependencies remain potential sources of drift.

## 12. Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| `couldn't resolve module/action` | Collection not installed, installed to wrong path, or wrong FQCN | Check `ansible-galaxy collection list`, `collections_path`, and module name |
| Install succeeds but playbook uses another version | Multiple collection paths exist; Ansible uses another higher-priority path | Check `ansible-config dump --only-changed` and install consistently in project path |
| Two CI builds get different versions | `version` omitted or version range used | Pin exact tested versions and manage transitive dependencies |
| Dependency resolution fails | Conflicting version constraints in dependency graph | Inspect metadata and select compatible version set |
| Module reports incompatibility with `ansible-core` | Collection is newer or requires a different core version | Choose a compatible version or upgrade core via tested workflow |
| Roles installed but collections not | Used role-only install command, or mixed install with custom path | Run `collection install` and `role install` separately |
| Git dependency changes unexpectedly | Non-fixed branch used | Switch to specific commit hash and govern Git source |
| Installed with `-p` but Ansible cannot find it | Collection search path does not match install directory | Set `collections_path` to the **parent directory** of `ansible_collections` |

## 13. Practice Exercises

**Exercise 1 — Verify a requirements file.** Create a `requirements.yml` pinning `ansible.posix` to `"==1.5.4"` and `community.general` to `"==8.5.0"`; install into `./collections`, then run `ansible-galaxy collection list -p ./collections` to record the versions and path. Only perform this on machines or environments permitted to download collections.

**Exercise 2 — Compare exact versions and version ranges.** In an isolated test environment, change `ansible.posix` from `"==1.5.4"` to `">=1.5.0,<2.0.0"`. Predict the outcome before building a clean environment and observing which version is selected. Why should that setting not be used by default in production pipelines?

**Exercise 3 — Troubleshoot missing module errors.** Suppose `ansible-galaxy collection list -p ./collections` shows `ansible.posix`, yet `ansible-doc ansible.posix.sysctl` fails to find the plugin. Inspect `ansible.cfg`, `collections_path`, and the current working directory; explain which path Ansible is actually using.

**Exercise 4 — Evaluate reproducibility.** A project pins collection A to version `2.3.0`, but A depends on B in the range `>=1.0.0,<2.0.0`. Three months later, B releases a new version. Identify what else must be controlled if the team requires exact reproduction of a deployment: collection B, `ansible-core` version, Python, artifacts, and runtime environment.

### Self-Check Questions

1. What is the difference between `version: "==1.5.4"` and `version: ">=1.5.0,<2.0.0"`?
2. Does `ansible-galaxy collection install -r requirements.yml` install roles listed under `roles:`?
3. When using `-p ./collections`, inside which directory are collections placed?
4. Why is pinning direct collection versions not a complete dependency lock?
5. When fetching a collection from Git, what should `version` specify for better reproducibility than a branch name?
6. Does `requirements.yml` replace `requirements.txt` and `ansible-core` pinning?

**Suggested Answers:** (1) One specific version vs. the latest version matching the range; (2) no, the command only installs collections; (3) `./collections/ansible_collections/<namespace>/<collection>`; (4) transitive dependencies and other runtime components exist; (5) a specific commit hash; (6) no.

## 14. Summary of Key Takeaways

- `requirements.yml` is the manifest declaring Ansible packages to install. Each collection typically has `name` and `version`.
- Pinning with `==` controls change; range constraints allow newer versions to be selected on reinstall.
- Install into a project directory with `ansible-galaxy collection install -r requirements.yml -p ./collections` and configure `collections_path` accordingly.
- Distinguish commands for installing collections vs. roles, and use FQCNs in playbooks to clearly specify module sources.
- Reproducibility depends on `ansible-core` versions, the Python environment, transitive dependencies, and artifacts—not just a single YAML file.
- Every upgrade should be recorded, tested, and promoted across environments using the same verified dependency set.

## Official Documentation for Further Reading

- [Ansible — Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html): `requirements.yml` syntax, installing from Galaxy/Git/file, version pinning, and paths.
- [Ansible — Downloading collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_downloading.html): packaging collections and dependencies for offline environments.
- [Ansible — Verifying collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_verifying.html): verifying installed collections and limits of verification.
- [Ansible — Configuration Settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html): `collections_path`, `ANSIBLE_COLLECTIONS_PATH`, and configuration options.
