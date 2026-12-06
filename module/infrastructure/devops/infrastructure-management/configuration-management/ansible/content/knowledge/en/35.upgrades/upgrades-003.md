# Checking collection and module compatibility requirements during Ansible upgrades

A playbook that works today is not guaranteed to work when the team upgrades `ansible-core`, swaps an Execution Environment (EE), or updates collections from Galaxy. A collection may download cleanly and appear in `ansible-galaxy collection list`, yet its module may have renamed a parameter, require a newer Python version, drop support for older devices, or depend on an SDK not packaged into the runtime environment.

When managing multiple hosts with Ansible, **a successful upgrade does not merely mean the install command returns exit code 0**. Verification is needed from plugin discovery, API inspection, code loading, connectivity, and state application through to actual results and safe re-execution.

This lesson belongs to the **Upgrades** chapter of the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` module. It builds on skills in inventory, playbooks, modules, Jinja2 variables, roles, collections, Vault, pre-run change checking, and consistent multi-host automation. The specific focus is **checking collection and module compatibility requirements before, during, and after an upgrade**.

After this lesson, you will be able to:

- Identify the compatibility layers between `ansible-core`, collections, plugins/modules, Python, SDKs, operating systems, and target APIs.
- Understand the role of `requires_ansible` metadata, module docs, plugin redirects, versioning, and deprecation warnings.
- Use `ansible --version`, `ansible-galaxy collection list`, `ansible-doc`, `ansible-config`, and `--syntax-check` to determine the **exact running versions**.
- Distinguish errors such as *module not found*, *parameter incompatibility*, *missing Python dependency*, and *unsupported target platform*.
- Design version manifests, EEs, test matrices, canaries, behavioral evaluation methods, and recovery workflows when upgrades fail.
- Build a read-only lab on `localhost` to verify module loading before touching real machines.

## 1. "Compatibility" has multiple layers

Suppose a role uses `community.general.ini_file` to configure an INI file and `ansible.builtin.service` to start an application. After upgrading a collection or EE, at least six layers must be confirmed:

| Layer | Question | Typical error |
| --- | --- | --- |
| **1. Name resolution** | Does the module FQCN exist in the current collection? | `couldn't resolve module/action` |
| **2. `ansible-core` ↔ collection** | Does the collection declare support for the running `ansible-core` version? | `requires_ansible` warning, plugin fails to load |
| **3. Module API** | Are parameter names, types, values, and return values unchanged? | `unsupported parameters`, invalid data type |
| **4. Runtime dependencies** | Are Python, SDKs, and libraries present where the plugin/module executes? | `Failed to import required Python library` |
| **5. Target platform** | Does the module still support the managed OS, package manager, network OS/API, or cloud service? | Wrong platform command, unsupported OS/API |
| **6. Operational behavior** | Are check mode, idempotency, diff, handlers, rollback, and actual effects still right? | Playbook turns "green" yet causes unexpected changes |

In other words, compatibility at layers 1–4 is the **technical prerequisite to run**, whereas layers 5–6 determine **whether the upgrade should go to production**.

```mermaid
flowchart TD
    A["Planned ansible-core and EE"] --> B["Collection + support metadata"]
    B --> C["Plugin/FQCN and module API"]
    C --> D["Python, SDK, runtime dependencies"]
    D --> E["Inventory, OS/API, and target permissions"]
    E --> F["Converge, idempotence, and verify"]
    F --> G{"All criteria met?"}
    G -->|No| X["Keep old version, investigate root cause"]
    G -->|Yes| H["Canary then phased rollout"]
```

**Rule:** never substitute `ansible-galaxy collection install` output for verification via `ansible-doc` and real testing in a representative environment.

## 2. Distinguishing three components often lumped together

### 2.1. `ansible-core`

`ansible-core` provides the Ansible execution engine, CLI tools like `ansible-playbook`, a set of `ansible.builtin` modules/plugins, inventory mechanisms, connections, and playbook processing. Upgrading `ansible-core` can change:

- Supported Python versions on the **controller/Execution Environment**.
- Compatibility with Python on **managed nodes**.
- Jinja2, variable, warning, plugin loader, or option handling.
- Underlying APIs relied upon by external collections.

Therefore, upgrading core has a broader scope than upgrading a single module.

### 2.2. The `ansible` package and Ansible collections

In Python environments, the community `ansible` package is a way of distributing `ansible-core` alongside a curated set of collections. Conversely, installing `ansible-core` alone does not mean modules in `community.general`, `amazon.aws`, `cisco.ios`, or `ansible.posix` are present.

A playbook using:

```yaml
- name: Ensure a directory exists
  ansible.builtin.file:
    path: /opt/example-app
    state: directory
```

typically does not require an external collection for the `file` module. However, the task:

```yaml
- name: Write INI parameter
  community.general.ini_file:
    path: /etc/example-app/app.ini
    section: main
    option: enabled
    value: "true"
```

needs a compatible `community.general` collection installed and discoverable. The two modules have different distribution lifecycles and dependency requirements.

### 2.3. Execution Environment

In AWX/Automation Controller or container-based pipelines, the **EE image** can determine the `ansible-core` version, collections, Python libraries, and controller OS. A developer installing a new collection on a laptop **does not change a published EE**.

Consequently, a production upgrade typically involves *a combination of versions*, not just a single version number:

```text
Controller / EE image digest
  ├── Python runtime on controller
  ├── ansible-core
  ├── community.general / amazon.aws / cisco.ios / ...
  ├── boto3, botocore, jmespath, requests, ...
  └── other plugins and dependencies

Managed nodes
  ├── Ubuntu / Debian / RHEL / Windows / network OS / ...
  └── Python or API where the module executes
```

## 3. Reading `requires_ansible`: a necessary condition, not the full contract

Many Ansible collections publish core version requirements in `meta/runtime.yml` using the **`requires_ansible`** key. Illustrative structure:

```yaml
---
requires_ansible: ">=2.16.0"
```

Meaning: the collection maintainer declares the supported core version range using corresponding version-constraint syntax. **The value above is only a format example**, not the requirement of a specific collection. A collection may publish a different version range or update its support policy per release.

### Procedure for checking requirements

1. Identify the name and **exact collection version in use**, not merely the name in the repository.
2. Check the `requires_ansible` metadata, release notes, and support documentation for that exact release.
3. Compare against the actual `ansible-core` in the CLI/EE.
4. Check other constraints as well: Python, operating system, SDK, cloud API/network OS.
5. Run tests for the actual modules the role invokes.

Some Ansible versions may print a warning when a collection declares it does not support the running core version. **Do not treat a completed installation or a playbook printing no warnings as absolute proof of compatibility.** Metadata check rules and enforcement levels can vary by version and configuration; cross-check the documentation of the toolchain you are using.

### Distinguishing declared support from real verification

| Evidence | Can conclude | Cannot yet conclude |
| --- | --- | --- |
| `requires_ansible` matches | Core/collection pair falls within maintainer-declared range | Every module works correctly on every managed OS |
| `ansible-galaxy collection list` shows version | Inspected environment has the collection in a search root | Plugin loads properly or matches job's EE |
| `ansible-doc` opens FQCN | Loader finds and reads documentation in current environment | Task will succeed when connecting to API/host |
| `--syntax-check` passes | Playbook parses the checked static sections | Service/app runs and is idempotent |
| Molecule/integration tests pass | Tested scenarios and platforms meet expectations | All host types or untested branches are safe |
| Canary succeeds | Runtime evidence within canary scope | Full-cluster rollout carries no remaining risk |

## 4. Capturing current state before changing versions

To compare before/after an upgrade, first determine **what is actually executing**, instead of relying on memory like "this machine has Ansible 2.x".

### 4.1. Inspection command set

```bash
# Run in the exact terminal/runner/EE being evaluated
ansible --version
ansible-playbook --version
ansible-galaxy --version

# Read settings changed from defaults
ansible-config dump --only-changed

# List collections detected by this environment
ansible-galaxy collection list

# View documentation for exact FQCN and plugin type
ansible-doc -t module ansible.builtin.copy
ansible-doc -t module community.general.ini_file
```

Save the **versions, installation sources, Python executable, config file, collections path, and image digest** into the change record. `ansible-playbook` could reside in a different virtual environment from the `ansible-galaxy` command an operator just used to install a collection.

If you want to inspect a specific search root:

```bash
ansible-galaxy collection list -p ./.ansible/collections
```

Results from `-p` only prove collections exist in that root; confirm that **`ansible-playbook` actually uses that same root** through configuration and environment.

### 4.2. What to record in a "baseline compatibility record"?

| Component | Value to record |
| --- | --- |
| Playbook/role source | Approved Git commit SHA |
| Controller Python runtime | Version and executable inside EE/venv |
| Ansible | `ansible-core` version and path |
| Collections | Namespace, collection name, pinned version |
| EE | Image registry and immutable digest |
| Python dependencies | SDKs/libs and versions used by plugins |
| Managed targets | OS/version, host Python, network OS/API |
| Playbook interface | Module FQCN + parameters/states used |
| Current results | Syntax, check, converge, idempotence, verify |
| Governance | Owner, environment, test timestamp, outcome |

The goal is a reference point when an upgrade alters behavior: "it worked yesterday" is insufficient evidence if you do not know which EE ran yesterday.

## 5. Module API: check parameters, not just names

After replacing a collection, a module may keep the same FQCN while **changing its API contract**, for example:

- An option is renamed, drops an old alias, or is deprecated.
- A default value changes, altering behavior for tasks that did not specify it explicitly.
- Option data types or `choices` values change.
- `state` adds/removes values or changes how resources are handled.
- The `register` return structure has different fields, breaking downstream tasks.
- How the module reports `changed`, handles check mode/diff mode, and reports API errors changes.

Playbook example:

```yaml
- name: Write INI configuration entry
  community.general.ini_file:
    path: /tmp/app.ini
    section: app
    option: mode
    value: production
    mode: "0600"
  register: ini_change
```

Before upgrading, look up the **exact module version that will be used**:

```bash
ansible-doc -t module community.general.ini_file

# Option summary if supported by this ansible-doc version
ansible-doc -t module -s community.general.ini_file
```

Cross-check `path`, `section`, `option`, `value`, `mode`, behavior when the entry already exists, and `ini_change.changed`. A recognized module name **does not mean the task's parameters are valid** in the new version.

### Distinguishing deprecation warnings from removed modules

| Observation | Interpretation | Action |
| --- | --- | --- |
| Deprecated option warning | Old syntax still runs but will be removed later | Update option, test on both current and new versions |
| Plugin redirect/alias | Loader may route old name to new name | Update to canonical FQCN per release docs |
| `couldn't resolve module/action` | Loader cannot find plugin under current name | Check FQCN, collection, search path, redirects |
| `Unsupported parameters` | Module found but API rejects parameter | Read `ansible-doc` for exact version, update playbook |
| Runs yet output differs | API or runtime behavior changed | Check release notes, assertions, idempotence |

In collection metadata, routing/redirect/plugin metadata may be declared via `plugin_routing` in `meta/runtime.yml`. Do not rely on an old redirect remaining forever: if a new release removes the redirect, code using the old name can fail.

### How does FQCN help during upgrades?

A task written as `community.general.ini_file` clearly shows the module depends on the `community.general` collection. Using only the short name `ini_file` forces reviewers to know the **collection search context** to determine which module gets loaded.

Using FQCNs is recommended to reduce ambiguity, though **it does not by itself verify provenance or code compatibility**. You must still pin and verify the actual collection loaded.

## 6. Python and SDKs: check where the module actually executes

This is a common failure point when upgrading core/collections and plugins suddenly raise import errors.

### 6.1. Controller/EE and managed host are two distinct environments

| Component | Where dependency is typically needed | Example |
| --- | --- | --- |
| Lookup/filter/action plugin | Controller or EE | Filter requiring a Python library outside core |
| Linux module running over SSH | Managed host | Python/interpreter and libraries used by the module on host |
| Cloud module delegated to localhost | Controller/EE | AWS SDKs such as `boto3`, `botocore` |
| Network connection/plugin | Controller/EE | `ansible.netcommon`, SDK/network transport |
| Specialized module/action | Per module documentation | May involve both controller and managed node |

**Do not install SDKs on every machine just to silence an import error.** Read the error message and confirm where the module/plugin actually runs.

Read-only cloud task executing on the controller:

```yaml
---
- name: Query cloud resources with tested module
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Fetch EC2 info using read-only cloud permissions
      amazon.aws.ec2_instance_info:
        region: ap-southeast-1
      register: ec2_info
      no_log: true
```

This snippet **is not a ready-to-run lab without preparation**: it requires the `amazon.aws` collection, a suitable SDK in the Python running the module, an AWS identity with read permissions, and region/network configuration. In production, restrict filters and IAM permissions; never use cloud admin APIs to verify an Ansible change if those privileges are unnecessary.

### 6.2. Controller Python when upgrading `ansible-core`

`ansible-core` releases can change the Python range supported by the **controller**. When building a new EE, verify both constraints:

```text
Python of EE/controller
          ↓
Compatible ansible-core
          ↓
Collection supporting that core version
          ↓
Python libraries required by the collection
```

If a collection only supports a different core range, upgrading Python alone will not fix the error; choose a **compatible version combination**.

### 6.3. Python on managed nodes

When roles manage Debian, RHEL, Ubuntu, or older Linux machines, Ansible may need to run modules on the **target host's** Python. Upgrading core/collections can make an older Python version incompatible.

```yaml
- name: Check Python on Linux managed hosts
  hosts: lab_linux
  gather_facts: true
  tasks:
    - name: Record interpreter in use
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }} uses
          {{ ansible_facts['python']['executable'] }}
```

The playbook above requires connectivity to lab machines and enough Python to gather facts. It does not modify hosts, though output may contain internal paths. `ansible_python_interpreter` can point to an appropriate interpreter, **but do not use an override to mask an OS/Python unsupported by core**; check the target machine's lifecycle.

### 6.4. Analyzing errors by layer

```text
ERROR! couldn't resolve module/action 'amazon.aws.ec2_instance_info'
```

Focus on collections, FQCN, and search path.

```text
Failed to import the required Python library (boto3 or botocore)
```

Focus on the **Python runtime where the module executes** and the corresponding package.

```text
Unsupported parameters for (...) module
```

Focus on the **parameter contract of the current module version**.

```text
UNREACHABLE! ...
```

Focus on inventory, connection, credentials, and network. This is not automatically a collection bug, though an upgrade may have changed transport plugins or connection defaults.

## 7. Checking target platform and API requirements

A collection that supports a new `ansible-core` does not necessarily support every version of:

- Ubuntu/Debian/RHEL/Windows and their accompanying package managers.
- Cisco IOS, Junos, firewall OS, or network device APIs.
- Kubernetes APIs and resources in use.
- AWS/Azure/GCP APIs, SDKs, and authentication policies.
- Container OSes, systemd, or Python-less environments.

For example, `cisco.ios.ios_interfaces` will not automatically work on Junos merely because both are network devices. You need the right network OS, collection, and connection plugin. Similarly, a Linux package management module may switch backends across distro versions, making package names or parameters incompatible.

### Sample compatibility matrix

| Target group | OS/API and Python to check | Ansible runtime environment | Mandatory tests |
| --- | --- | --- | --- |
| Ubuntu web servers | Supported Ubuntu LTS, Python, apt, systemd | EE with core + role collections | Packages, templates, services, idempotence |
| RHEL-based app servers | Supported RHEL/Rocky, Python, DNF | Core + required modules | Package names, service names, SELinux |
| Windows servers | Windows/PowerShell, WinRM or PSRP | `ansible.windows`, connection plugins | Credentials, Windows modules, reboot behavior |
| Cisco IOS switches | IOS/IOS XE and compatible devices | `cisco.ios`, `ansible.netcommon`, `network_cli` | Show/read-only first, canary change, management reachability |
| Cloud API automation | API, IAM, Python SDK | Cloud collection + SDK in EE | Read-only API, check/diff, changes on lab resources |
| Kubernetes workloads | K8s API, client library | k8s collection + compatible client | Apply in test namespace, readiness, rollback |

Each cell must be filled with the **organization's specific versions**, not just platform names. For instance, "Ubuntu LTS" is insufficient if a role supports 22.04 but has not been tested on 24.04.

## 8. Creating a reproducible dependency manifest

Uncontrolled upgrades often start with:

```bash
# Not a reproducible production process
ansible-galaxy collection install community.general
```

A command without a version may pick different releases at different times depending on sources and environment state. The proper approach is **specifying collections and versions** alongside a review workflow.

### 8.1. `collections/requirements.yml`

Example manifest structure:

```yaml
---
collections:
  - name: community.general
    version: "10.0.0"
  - name: ansible.posix
    version: "1.6.2"
```

These are **illustrative versions showing pinning syntax**, not recommendations for the latest release or a verified compatibility matrix. Before use, verify those releases still exist in your organization's sources, are approved, and match the target `ansible-core`.

Command to install into a project-specific root:

```bash
ansible-galaxy collection install \
  -r collections/requirements.yml \
  -p ./.ansible/collections

ansible-galaxy collection list -p ./.ansible/collections
```

The collection search root path must point to the **parent directory containing `ansible_collections`**. If installing into `.ansible/collections`, ensure `ansible.cfg` or `ANSIBLE_COLLECTIONS_PATH` is configured so `ansible-playbook` sees that exact root. Installing and listing in one root alone does not prove CI/EE jobs use it.

### 8.2. Pin both runtime and EE

For projects running AWX/Controller, record:

```text
release manifest:
  source_commit: <reviewed commit>
  execution_environment: <image>@sha256:<tested digest>
  ansible_core: <tested version>
  collections: <tested version set>
  python_libraries: <required versions>
  targets: <tested OS/API matrix>
```

The structure above is a **control checklist**, not default Ansible syntax. Enforcement can use an EE build pipeline, Python requirement constraints, manifest artifacts, and an organizational registry. Save digests/pinned versions to prevent mutable `latest` image tags from changing during deployment.

### 8.3. Version pinning alone is not complete supply chain protection

FQCNs and exact versions reduce unintended drift, yet you still need to:

- Download only from authorized registries/repositories.
- Verify artifact integrity and provenance per policy.
- Review dependency changes and release notes.
- Restrict permissions to update Execution Environments and plugin search paths.
- Never run unreviewed code in jobs granted production secrets.

A collection is **executable code**; upgrading it requires security governance similar to role/playbook changes.

## 9. Lab: safely testing collections and modules on localhost

This lab confirms **Ansible sees the module, the module accepts the parameters, and file behavior is idempotent**. It requires no SSH, privilege escalation, or cloud resources.

### 9.1. Prepare structure

```text
upgrade-compat-lab/
├── ansible.cfg
├── inventory.ini
├── collections/
│   └── requirements.yml
├── compat.yml
└── .compat-output/       # Created only when running the playbook
```

**`inventory.ini`**

```ini
[compat_lab]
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

The illustrative version must be replaced with one tested against your active core if incompatible in your environment.

### 9.2. Practice playbook `compat.yml`

```yaml
---
- name: Test external-to-core module on localhost
  hosts: compat_lab
  gather_facts: false
  connection: local

  vars:
    test_dir: "{{ playbook_dir }}/.compat-output"
    test_file: "{{ test_dir }}/app.ini"

  tasks:
    - name: Create directory containing lab artifacts only
      ansible.builtin.file:
        path: "{{ test_dir }}"
        state: directory
        mode: "0700"

    - name: Write INI key using community.general module
      community.general.ini_file:
        path: "{{ test_file }}"
        section: app
        option: log_level
        value: info
        mode: "0600"
      register: compat_result

    - name: Check created file and permissions
      ansible.builtin.stat:
        path: "{{ test_file }}"
      register: result_stat

    - name: Confirm desired state
      ansible.builtin.assert:
        that:
          - result_stat.stat.exists
          - result_stat.stat.isreg
          - result_stat.stat.mode == '0600'
        fail_msg: "Module did not create file per lab contract."

    - name: Record module changed status
      ansible.builtin.debug:
        msg: "ini_file.changed={{ compat_result.changed }}"
```

The playbook writes only `.compat-output/app.ini` inside the lab directory. It does not touch any other machines. For testing environments, use an isolated workspace and dummy data; never place the lab directory on a shared area holding secrets.

### 9.3. Run in sequence

Inside `upgrade-compat-lab`:

```bash
# Inspect loaded Ansible and config
ansible --version
ansible-config dump --only-changed

# Install pinned collection into the lab root
ansible-galaxy collection install \
  -r collections/requirements.yml \
  -p ./.ansible/collections

# Confirm version/module and API of the installed release
ansible-galaxy collection list -p ./.ansible/collections
ansible-doc -t module community.general.ini_file

# Check playbook and host scope
ansible-playbook -i inventory.ini compat.yml --syntax-check
ansible-playbook -i inventory.ini compat.yml --list-hosts

# Actual run on lab localhost only
ansible-playbook -i inventory.ini compat.yml
ansible-playbook -i inventory.ini compat.yml
```

The first run may report `changed: true` on the file/INI creation tasks. On the second run, if state is already correct and the module preserves idempotency for these inputs, the INI task is **expected** to report `changed: false`. Check actual output; do not assert every version behaves identically merely because the module name is unchanged.

### 9.4. What does the lab prove?

| Check | Evidence | Limitation |
| --- | --- | --- |
| `ansible-galaxy collection list` | Collection exists in lab root | Does not prove module API fits |
| `ansible-doc` | Plugin recognized, options docs accessible | Does not replace runtime testing |
| `--syntax-check` | Playbook parses | Does not read/write real files |
| First run | Module works on lab localhost | Does not prove production outcome |
| Second run | Observes idempotency for one config | Does not represent all options/modules |

If the upgrade target is `cisco.ios` or `amazon.aws` modules, this lab only demonstrates the **verification principle**; you need matching scenarios on test devices/cloud and specific dependencies.

## 10. Test matrix for upgrades

A new version must be tested against all combinations the system **commits to supporting**. However, you do not need to test every imaginable permutation; select the matrix based on actual inventory, roles, and risk level.

### 10.1. Example role-based matrix

| Role/workload | Old core + old collection | New core + old collection | New core + new collection |
| --- | --- | --- | --- |
| `baseline_linux` on Ubuntu | Working baseline | Check core compatibility | Full + runtime check |
| `baseline_linux` on RHEL | Working baseline | Check interpreter/DNF | Check packages/SELinux |
| `network_backup` on IOS | Read-only baseline | Check connection plugins | Check commands, facts, and backup |
| `cloud_inventory` on AWS | Discovery baseline | Check EE/Python SDK | Check plugin filters/grouping |

This is a *design matrix*; not every combination is guaranteed compatible. If new core + old collection **falls outside declared `requires_ansible`**, do not force it to "test your luck" in production; choose valid target versions or test in an isolated environment to plan the transition.

### 10.2. Test types and limitations

| Tool/method | Good at detecting | Insufficient to conclude |
| --- | --- | --- |
| `ansible-doc` | FQCN, parameters, docs, module resolution | Target platform and live API behavior |
| `ansible-playbook --syntax-check` | YAML/playbook syntax, some resolution errors | Full runtime, dynamic includes, real state |
| `ansible-lint` | Conventions, FQCN, anti-patterns, some static errors | OS/API compatibility or runtime secret leakage |
| `--check --diff` | Predicts changes on supported modules | Every task can be simulated, no secret exposure |
| Molecule | Converge, idempotence, verify on test platforms | Environments outside matrix are guaranteed |
| `ansible-test sanity` | Code/plugin checks per collection author standards | Operational impact when run over real inventory |
| Staging integration tests | Module + matching runtime + OS/API | Production topology, traffic, and real data |
| Canary | Impact on a small slice of real environment | Whole cluster or rare branches are safe |

For **collection authors**, `ansible-test` provides suitable sanity/unit/integration checks. For **third-party collection consumers**, testing the roles/playbooks invoking the modules against the exact EE and target platforms is usually preferred over running the maintainer's internal test suite.

### 10.3. Running parallel CI test environments

When evaluating core/collection candidates, CI can build two **isolated** environments and run shared scenarios:

```text
CI matrix:
  env A: current EE, pinned core and collections
  env B: candidate EE, target core and collections

Each env:
  1. ansible --version / collection list
  2. ansible-doc on used FQCNs
  3. lint + syntax
  4. Molecule or integration on test hosts
  5. check idempotence, assertions, logs
```

Do not share Python package directories or mutable collection directories between test jobs, as installing into the same root can make results depend on execution order.

## 11. When upgrading multiple things at once: avoid losing the root cause

If you simultaneously change:

- `ansible-core`,
- all collections to latest,
- Python runtime,
- EE base image,
- managed host OS,

then when a playbook fails it becomes very hard to pinpoint the cause. A more diagnosable plan **tests controlled change increments**, provided intermediate combinations remain within supported ranges.

### Controlled workflow model

1. **Baseline:** run tests with current EE and versions; record output.
2. **Metadata evaluation:** pick core and collection versions with overlapping support ranges; check Python and SDKs.
3. **Test individual variables in isolation:** change core or collections in an order consistent with the support matrix.
4. **Test target combination:** build complete EE, run lint, syntax, Molecule, and integration.
5. **Canary:** test on a host/group with observability and recovery.
6. **Batch rollout:** monitor health, `changed`, failures, and metrics before advancing batches.
7. **Close change:** save versions, digest, evidence, and rollback docs.

Some upgrades force changing multiple components together because old/new sets **have no compatible intermediate pair**. In that case, still use isolated EEs and test the full candidate before applying, rather than forcing production onto an unsupported combination.

```mermaid
flowchart TD
    A["Baseline with current EE"] --> B["Read release notes and requires_ansible"]
    B --> C{"Valid core/collection combination?"}
    C -->|No| D["Adjust plan or pick another compatible version"]
    C -->|Yes| E["Build pinned candidate EE"]
    E --> F["Static checks + Molecule + integration"]
    F --> G{"All quality gates passed?"}
    G -->|No| H["Keep old EE, investigate and fix"]
    G -->|Yes| I["Canary on representative hosts"]
    I --> J{"Health/idempotence/API acceptable?"}
    J -->|No| H
    J -->|Yes| K["Batch rollout + audit"]
```

## 12. Common upgrade errors and investigation steps

| Symptom | Potential cause | How to verify |
| --- | --- | --- |
| `couldn't resolve module/action` | Wrong FQCN, missing collection, wrong search path, removed plugin | `ansible-doc`, `collection list`, effective config |
| `requires_ansible` warning | Collection declares a different core range than running version | Release metadata and `ansible --version` |
| `Unsupported parameters` | Module API change, redirected to another plugin | `ansible-doc` for exact version, release notes |
| `Failed to import boto3/botocore` | Missing Python SDK where module runs | Inspect EE/interpreter and dependency manifest |
| Module fails on older Ubuntu/RHEL | Interpreter or package manager no longer compatible | Actual OS version/Python, platform matrix |
| Network task fails after upgrade | Network collection or connection plugin changed | `ansible_network_os`, EE, protocol, and lab device |
| Cloud dynamic inventory empty | Filter/API/IAM/plugin/SDK may have changed | `ansible-inventory`, sync logs, region, and permissions |
| `--syntax-check` passes yet runtime fails | Missing dependency, API version, or auth/host issue | Run test in right environment and read traceback |
| Idempotence fails on second run | Handling/default/`changed` reporting changed | Molecule, diff, and actual state |
| AWX job fails, laptop passes | Different EE image, project revision, or paths | Check Job Template, digest, EE manifest |
| `register` output changed | Collection/module returns different fields | Compare non-sensitive output between old/new |
| Production batch fails after canary | Different distro/role/topology or rare feature | Stop batch, compare compatibility matrix |

### One error can have multiple layers

For example, `community.general.ini_file` is not found after upgrading an EE. It might be because:

1. `community.general` is absent from the new image.
2. Collection was bundled, yet the job's search path differs.
3. Module was renamed/removed in the new version.
4. Job actually ran the old image digest, not the newly built one.

Investigate **name, version, install location, and execution location** before assuming you just need another `ansible-galaxy collection install` line.

## 13. Upgrading in AWX/Automation Controller

AWX/Controller separates **Project**, **Inventory**, **Credentials**, **Job Template**, and **Execution Environment**. A production job might pull a new playbook yet still run with an old EE; conversely, a new EE might contain a different module than the playbook was tested against.

### Verification steps

1. Record the approved **Project revision** and source repository.
2. Identify which **EE image/digest** the Job Template uses; do not check only the display name.
3. Compare candidate EE vs current EE: core, Python, collections, SDKs, and `ansible.cfg`.
4. For dynamic Inventory Sources, inspect the **EE used to sync inventory**, as it may differ from the Job Template EE.
5. Verify FQCN and plugin resolution inside the candidate EE itself.
6. Run lab/staging Job Templates with the same credential types but lower privileges.
7. Enable approvals/deployment locks when upgrading production jobs; keep rollback to the previous EE digest ready.
8. Monitor job history and host health, not only `successful` status.

Never fix issues by installing Python packages or collections directly into a running EE container. When a new job launches another container, temporary edits vanish. **Update the manifest, rebuild the EE, test, and publish an immutable image.**

### Two error sources with dynamic inventory

| Situation | Where to check |
| --- | --- |
| `amazon.aws.aws_ec2` unrecognized during Inventory Source Sync | Does the Source EE have `amazon.aws`? Is the inventory plugin supported by that core version? |
| Inventory Source Sync succeeds yet playbook using `amazon.aws.ec2_instance_info` fails import | Does the Job EE or Python where the module runs have `boto3` and required SDKs? |

Do not assume *one* succeeding job proves all related EEs are compatible.

## 14. Security during upgrade testing

Diagnostics often require detailed logs and version displays. However:

- Never print the entire runner environment; it may hold tokens/Vault passwords.
- Never share private SSH keys, cloud credentials, or state files just to "check dependencies".
- Never run unreviewed PRs with production secrets merely to see if syntax passes.
- Never use an unvetted new collection inside an EE holding prod credentials.
- Never enable `--diff` unconditionally for tasks rendering files containing secrets; use `diff: false`, `no_log: true` as needed.
- Never disable host-key checking or widen IAM permissions to mask post-upgrade runtime errors.
- Never continue rollout if inventory host counts change unexpectedly after upgrading a dynamic inventory plugin.

### Distinguishing Vault from compatibility

Ansible Vault encrypts data **at rest**. After upgrading core or a collection, decryption errors may relate to Vault IDs, secret sources, or how the job supplies credentials; swapping collections does not necessarily fix them. Nor should you decrypt all `group_vars` into plaintext so a new plugin can "read them". Investigate the right layer—version/credential/variable loader/role API—while keeping secrets within authorized bounds.

## 15. Reusable upgrade checklist

| Phase | Mandatory question | Pass criterion |
| --- | --- | --- |
| Survey | Captured core, Python, collections, EE, and host matrix? | Clear, reproducible baseline |
| Metadata review | Do `requires_ansible`, release notes, and API versions align? | No combinations outside support policy |
| Dependency check | Are SDKs/libraries where plugins actually run? | Imports/module runtime work |
| Name check | Are FQCNs/roles/plugin redirects valid? | `ansible-doc` recognizes plugins |
| Parse | Are playbooks/roles syntactically and option-valid? | `--syntax-check`, lint pass |
| Trial run | Are desired state and idempotence right? | Lab/Molecule tests pass |
| Environment | Are OS/API/devices within supported matrix? | Representative tests per tier |
| Canary | Are hosts and services healthy? | Readiness/version/metrics pass |
| Rollout | Are deploy locks, batch limits, monitoring in place? | No errors above threshold |
| Recovery | Are old EE, old manifest, and runbook ready? | Valid stop/revert path exists |
| Audit | Recorded versions, actor, scope, and results? | Secret-free evidence archived |

## 16. Case-study exercises

**Scenario 1 — `requires_ansible`.** A new collection has metadata requiring a higher `ansible-core` version than the current EE. Yet `ansible-galaxy collection install` finishes cleanly. Should you deploy?

> **Suggested answer:** Not yet. A successful install does not prove the collection falls within the supported core range. Select a compatible version combination, build the corresponding EE, and run tests before deploying.

**Scenario 2 — Module keeps name but changes option.** `ansible-doc` resolves the FQCN, yet `--syntax-check` or runtime reports `Unsupported parameters`. Identify the error layer.

> **Suggested answer:** The error belongs to the **module API**, not pure collection discovery. Read options/release notes for that exact version, update the task, or pin a compatible version.

**Scenario 3 — Missing SDK.** `amazon.aws.ec2_instance_info` is found by the loader yet fails at runtime missing `boto3`. Where should the library be installed?

> **Suggested answer:** In the **Python environment where the module actually executes**. If the task delegates to localhost inside the EE, the dependency must be in the EE, not automatically on the target EC2 instance.

**Scenario 4 — Laptop differs from AWX.** A developer upgrades a collection on a laptop and reports "tested, everything is fine"; the AWX Job Template still uses an old EE. What can be concluded?

> **Suggested answer:** There is only evidence from the laptop. Check the Project revision, EE image digest, collection versions/SDKs, and test inside the job's actual EE.

**Scenario 5 — New core drops old Python.** A host group runs a very old Python previously supported by Ansible. After upgrading core, remote modules fail. Should you just install `boto3` on the controller?

> **Suggested answer:** No. This may be a Python issue on the **managed node**; confirm the Python range supported by the new core, the actual interpreter, and plan OS/Python upgrades or keep a compatible toolchain.

**Scenario 6 — FQCN changed.** A module used to be called by short name; after upgrading, the loader picks a module from another collection. What should you do?

> **Suggested answer:** Write the approved FQCN, pin the collection, inspect plugin search paths, then retest API/semantics. Avoid ambiguous short names during upgrades.

**Scenario 7 — Idempotency.** After upgrading, the install task succeeds yet reports `changed` and restarts the service on the second run even though config did not change. Is the upgrade acceptable?

> **Suggested answer:** It does not yet meet expected idempotency criteria. Investigate handlers, `changed_when`, defaults, or new module behavior, measure actual impact, and adjust/test.

**Scenario 8 — Cloud inventory.** After upgrading `amazon.aws`, Inventory Source returns 0 hosts while AWS still has 30 running VMs. Should deployment proceed automatically on the old inventory?

> **Suggested answer:** No. Verify the plugin, filters, credentials, IAM, region, EE, and sync status. Abnormal host counts must block deployment.

**Scenario 9 — Changing everything at once.** The team upgrades core, all collections, EE Python, and OSes together. When CI fails, the root cause is unclear. What workflow do you propose?

> **Suggested answer:** Capture a baseline; verify support constraints; build and test supported combinations in isolation; deploy the complete candidate via canary then batches. Do not force unsupported intermediate combinations into production.

**Scenario 10 — EE rollback.** An upgrade only changed the EE and collections without altering DB schemas or data formats. Can you roll back by switching back to the previous EE digest?

> **Suggested answer:** It can be a viable recovery step, but **you must verify** whether changes already applied by the new playbook to hosts are compatible with the old EE/role. Swapping the EE does not automatically revert files/configs/services or irreversible changes.

## 17. Key takeaways

1. **Compatibility is a chain:** `ansible-core` → collection → module/plugin API → Python/SDK → target OS/API → operational state.
2. **`requires_ansible` metadata is an important signal but insufficient alone.** Read release notes and test the modules actually in use.
3. **Inspect versions from the actual execution environment:** laptops, venvs, CI runners, and AWX EEs can all differ.
4. **`ansible-doc` checks name/API resolution; runtime tests check behavior.** Never let one check substitute for all.
5. **Pin collections, Python dependencies, and EEs** so upgrades are reproducible, comparable, and recoverable.
6. **Verify Python/libraries where they are actually used.** Loading plugins in the controller/EE differs from running modules on managed hosts.
7. **Upgrade via matrices and canaries**; prioritize preserving final state, idempotency, health, and security boundaries.
8. **Tooling rollback does not automatically roll back altered data or configs.** Prepare an appropriate recovery runbook before pushing upgrades to production.

References: [Ansible — Collection installation](https://docs.ansible.com/ansible/latest/collections_guide/collections_installing.html), [Ansible — Using collections](https://docs.ansible.com/ansible/latest/collections_guide/collections_using_playbooks.html), [Ansible — Collection metadata structure](https://docs.ansible.com/ansible/latest/dev_guide/developing_collections_structure.html), [Ansible — ansible-doc CLI](https://docs.ansible.com/ansible/latest/cli/ansible-doc.html), [Ansible — Python 3 Support](https://docs.ansible.com/ansible/latest/reference_appendices/python_3_support.html), [Ansible — Testing strategies](https://docs.ansible.com/ansible/latest/reference_appendices/test_strategies.html), [Ansible — Interpreter discovery](https://docs.ansible.com/projects/ansible/latest/reference_appendices/interpreter_discovery.html).
