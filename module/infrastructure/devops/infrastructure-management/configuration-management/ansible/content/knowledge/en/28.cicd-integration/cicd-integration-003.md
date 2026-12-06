# Preparing Reproducible Dependencies and Test Inventories in CI/CD

## 1. Goal: Same Code, Same Execution Environment, Same Test Host Set

When integrating Ansible into CI/CD, a playbook working on an engineer's workstation is not enough to prove it will work on a CI runner. The two environments may have different versions of `ansible-core`, collections, Python, roles, and inventories. Even a single discrepancy can cause the same task to produce different outcomes.

Consider two runs of the same commit:

- On the developer's laptop, Ansible already has an older `ansible.posix` collection installed and reads a development inventory from a personal directory.
- On a fresh CI runner, `ansible-galaxy` pulls the latest collection, and a command omitting `-i` accidentally falls back to a different default inventory.

In that case, the failure does not necessarily lie in the playbook. The cause may be an **uncontrolled execution environment** or the **wrong target machine set**. For multi-host configuration automation with Ansible, the two things that must be reproduced together are:

1. **Dependencies:** Ansible engine version, Python, required libraries, collections, roles, and testing tools.
2. **Test inventory:** host set, groups, configuration variables, connection plugins, and secret scope permitted for CI.

After this lesson, you will be able to build a relatively self-contained Ansible CI environment, install dependencies from explicit manifests, design a `ci` inventory that runs strictly on the controller, validate input preconditions, and distinguish static tests from integration tests on real targets.

> **Principle:** Reproducible means being able to rebuild *the selected environment and input data* via a controlled process. It does not mean runs against real hosts will always return identical outcomes: service state, networks, time, and OS state can still vary.

## 2. Identifying Dependency Layers to Manage

Saying “we pinned Ansible” is usually only the first step. Ansible has multiple dependency layers:

| Layer | Examples | Management Approach | Consequence if Ignored |
|---|---|---|---|
| Runtime and Python | Python interpreter, `ansible-core` | Virtual environment, pinned pip file, container image | Modules or YAML/Jinja2 syntax behave differently |
| Testing tools | `yamllint`, `ansible-lint` | CI dependency file, lint config in Git | CI pass/fail differs from local workstation |
| Collections | `ansible.posix`, `community.general`, `cisco.ios` | Ansible Galaxy `requirements.yml` | FQCN not found, plugin/module behavior changes |
| External roles | Roles from Galaxy or Git | Galaxy requirements pinned by version/commit | Tasks, handlers, defaults change without playbook edits |
| Python SDKs | `boto3`, `pywinrm`, plugin libraries | Pip/Execution Environment; verify which side needs SDK | Modules or inventory plugins fail despite installed collection |
| System | SSH client, `git`, OS packages, CA certificates | Base image/Execution Environment, system deps manifest | TLS, connectivity, or system API discrepancies |
| Inventory and secrets | Hosts, groups, vars, Vault ID, credentials | Isolated CI inventory, per-environment permissions | Wrong target hosts, missing vars, or data leaks |

A collection contains **Ansible code and metadata**, and does not automatically ensure every Python library required by its modules is present. Furthermore, some modules require libraries on the **managed node**, while lookup and inventory plugins often require libraries on the **controller**. Always read the specific module's `Requirements` section to install dependencies in the right place.

For production systems, record both **requested versions** and **actually installed versions**. Pinning a top-level dependency does not necessarily pin all transitive dependencies selected by the package resolver.

## 3. Repository Template Rebuildable from a Clean Checkout

We construct a minimal test example that runs safely on a Linux controller. These files are a **template for learners to create in a test repository**; the example requires no production hosts or real passwords.

```text
ansible-demo/
├── ansible.cfg
├── requirements-ci.txt
├── collections/
│   └── requirements.yml
├── inventories/
│   ├── ci/
│   │   ├── hosts.yml
│   │   └── group_vars/
│   │       └── all.yml
│   ├── staging/
│   │   └── hosts.yml                 # real inventory with separate permissions
│   └── production/
│       └── hosts.yml                 # not accessible to CI test jobs
├── playbooks/
│   └── verify.yml
├── templates/
│   └── app.yml.j2
└── .gitignore
```

This template stores the following in Git: dependency manifests, Ansible config, CI inventory with dummy data, verification playbook, and shared templates. **Do not commit** virtual environments, downloaded collections inside installation directories, test outputs, or decrypted secrets.

In real deployments, you can add `roles/`, `group_vars` for other environments, and integration tests against authorized lab machines. Here, we focus first on building dependencies and running deterministic CI inventory checks.

## 4. Pinning Python and `ansible-core` via Controller Manifests

A `requirements-ci.txt` file can declare the tool versions needed for the CI job:

```text
# requirements-ci.txt — illustrative version set existing on PyPI
ansible-core==2.18.8
yamllint==1.35.1
ansible-lint==25.2.1
```

The numbers above **only illustrate pinning syntax** and are not a recommendation to use those specific older versions in production in 2026. For real projects, select supported versions, verify compatibility across Python, `ansible-core`, collections, linters, and security update policies, then commit the tested versions.

Example initializing a virtual environment on Linux/macOS with Python 3.11+ (compatible with `ansible-core` 2.18.8 in the example):

```bash
# Run at the root of repository ansible-demo/
python3 -m venv .venv
. .venv/bin/activate

python -m pip install -r requirements-ci.txt

python --version
ansible --version
ansible-lint --version
yamllint --version
```

**Limitation of this pinning approach:** only directly listed packages have fixed versions; transitive libraries may be resolved differently by pip on another run. Where strict reproducibility is required, use a **lockfile covering transitive dependencies** generated/verified by a package manager, optionally with artifact checksums/hashes, or use a prebuilt and tested immutable image.

To compare environments between two runners, save the installed package list via `python -m pip freeze` in a **controlled test artifact**, or record the image SBOM. `pip freeze` reflects the installed environment, though it does not replace lock management or trusted package provenance evidence.

Never run `pip install --upgrade ansible-core` opportunistically inside a production job: the next run might pull a different release. Upgrades should happen through manifest/lock update commits, testing, and review.

## 5. Declaring Collections with `requirements.yml`

Ansible Galaxy uses a separate manifest from pip. Place the file at `collections/requirements.yml`:

```yaml
# collections/requirements.yml
---
collections:
  - name: ansible.posix
    version: '==2.1.0'
```

Here `ansible.posix` illustrates version pinning. The test playbook in this lesson uses only `ansible.builtin.*`, so **installing this collection is not strictly required to run the demo tasks**; the install step demonstrates managing dependencies for projects with non-core modules. In production, retain only collections actually used and select versions confirmed compatible with `ansible-core`.

From the repository root, run:

```bash
# Install collections into a PROJECT-SPECIFIC root
ansible-galaxy collection install \
  -r collections/requirements.yml \
  -p ./collections

# Inspect versions actually installed at this root
ansible-galaxy collection list -p ./collections

# Verify the controller recognizes a module in the installed collection
ansible-doc -t module ansible.posix.sysctl
```

The `-p ./collections` argument is the **root path**. Galaxy automatically creates `./collections/ansible_collections/<namespace>/<collection>`. Do not point the path to an individual collection's source directory. Installed directories are regenerated from manifests and should not be treated as repository source code.

An `ansible.cfg` configuration so the controller locates collections in the same root:

```ini
# ansible.cfg
[defaults]
collections_path = ./collections
roles_path = ./roles
retry_files_enabled = False
```

Relative values of `collections_path` in `ansible.cfg` are resolved relative to the active configuration file's location. If a pipeline runs from another directory or is overridden by `ANSIBLE_CONFIG`, collection resolution may differ. Explicitly enforce job environment settings with:

```bash
export ANSIBLE_CONFIG="$PWD/ansible.cfg"
export ANSIBLE_COLLECTIONS_PATH="$PWD/collections"
ansible-config dump --only-changed
```

`ANSIBLE_COLLECTIONS_PATH` overrides `collections_path` in config, so use the same root to avoid confusion. Do not automatically include `~/.ansible/collections` in CI's search path if the goal is to catch missing dependencies rather than silently falling back to globally installed copies.

### 5.1. Collections Are Not the Only Dependencies

If the project uses Galaxy roles, roles can be managed with a separate manifest:

```yaml
# roles/requirements.yml — syntax example; create when project uses external roles
---
roles:
  - name: organization.sample_role
    version: '1.0.0'
```

`organization.sample_role` is an **illustrative name** and must be replaced with a real role. When role requirements exist, install via `ansible-galaxy role install -r roles/requirements.yml -p ./roles`; roles and collections share similar manifest syntax, but do not assume both can always be installed in one command across all `-p` options.

If a collection/role is sourced from Git, pin a **tested tag or commit SHA** rather than a moving branch. Also govern provisioning sources (Galaxy/Automation Hub/internal repository) and package verification metadata per organizational policy.

### 5.2. Avoiding Drift When Installing Into an Existing Directory

Changing `version` in a manifest **does not prove** an existing installation directory has switched to the new version. Depending on current state and `--upgrade`/`--force` flags, `ansible-galaxy` may keep already installed packages. CI should start from a fresh workspace, install into a clean isolated root, and always run `ansible-galaxy collection list -p ./collections` to cross-check results. If caching is used, key caches on manifest contents, tool versions, and platform to avoid sharing caches across different dependency sets.

## 6. Designing a CI Inventory Isolated from Staging/Production

The goal of the **test inventory** in this lesson is to validate playbooks, variables, and templates using a logical host executing on the controller itself, without SSHing to real machines. This yields a highly deterministic test suitable for single-use runners.

```yaml
# inventories/ci/hosts.yml
---
all:
  children:
    app:
      hosts:
        ci-app-01:
          ansible_connection: local
```

`ci-app-01` is an **inventory alias**. `ansible_connection: local` instructs tasks to run on the controller; it needs no DNS record for `ci-app-01`, no SSH key, and touches no production hosts. **Never set `ansible_host` pointing to a real address** in this CI inventory.

Variables for all hosts in the CI inventory:

```yaml
# inventories/ci/group_vars/all.yml
---
app_environment: ci
app_port: 18080
app_log_level: INFO
app_feature_flag: true
```

These values are **dummy data**, containing no passwords, internal URLs, or real database addresses. The `app` group and `app_*` variables mirror a real playbook's interface; when running against staging/production, simply swap to the authorized inventory and variable sources.

Characteristics of a reproducible CI inventory:

| Element | Convention | Reason |
|---|---|---|
| Host | Only `ci-app-01` | Small and deterministic target set |
| Connection | `local` | No network/SSH needed to external devices |
| Group | `app` | Mirrors the target group used by the application playbook |
| Variables | Dummy values with explicit types | Enables testing templates and conditionals without secrets |
| Privileges | No `become` | Root access unnecessary for validating configs on controller |
| Output | Temporary directory, uncommitted | Keeps source clean and is discarded with the CI workspace |

**Caution:** `ansible_connection: local` is an intentional choice strictly for the CI inventory. Never copy it verbatim into a production inventory: doing so causes production playbook tasks to execute on the controller instead of target machines.

### 6.1. Why Not Use the Production Inventory with `--check`?

`--check` predicts changes on real systems and **can still open connections** to target hosts; many modules do not fully support check mode. A pull request validation job has no reason to carry production SSH keys or read production secrets. Separate them as follows:

- **Fast CI:** mock/local inventory, dummy data, syntax, and rendered output checks.
- **Integration test:** lab hosts/VMs/containers close to real environments, using lab credentials only.
- **Pre-production:** dedicated staging inventory testing connectivity, roles, behavior, and rollout steps.
- **Production:** dedicated job with proper permissions, approvals, monitoring, and rollback mechanisms.

A localhost test does not replace service, filesystem, or network testing on real managed nodes. It only verifies **logic designed to be testable independently**.

## 7. Writing a Jinja2 Configuration Template for Testing

Suppose the application reads YAML containing environment values. The template uses variables only and embeds no secrets:

```jinja2
# templates/app.yml.j2
application:
  environment: {{ app_environment | to_json }}
  listen_port: {{ app_port | int }}
  log_level: {{ app_log_level | to_json }}
  feature_enabled: {{ (app_feature_flag | bool) | to_json }}
```

`to_json` ensures strings are properly quoted and escaped when outputting YAML, since JSON strings are valid in YAML; for booleans, the filter yields explicit `true`/`false`. `app_port | int` ensures the port renders as a number, while port range validity is asserted separately in the playbook.

Never place password variables into this test template. In real environments, configurations with secrets must pull from Vault/secret managers, enable log protection when rendering, and restrict permissions on the resulting files.

## 8. Self-Contained Test Playbook: Verifying Inventory, Rendering, and Output Comparison

Example `playbooks/verify.yml` executes strictly on the controller via the CI inventory. It asserts host-set determinism, renders the configuration into `.ci-output/`, and verifies the generated YAML contents.

```yaml
# playbooks/verify.yml
---
- name: Verify dependencies and application config in CI
  hosts: app
  gather_facts: false
  become: false

  vars:
    test_output_dir: "{{ playbook_dir }}/../.ci-output"

  pre_tasks:
    - name: Allow only CI inventory and one defined local host
      ansible.builtin.assert:
        that:
          - inventory_hostname == 'ci-app-01'
          - ansible_connection == 'local'
          - groups['all'] | length == 1
          - app_environment == 'ci'
          - app_port | int >= 1024
          - app_port | int <= 65535
          - app_log_level is defined
          - app_feature_flag is defined
        fail_msg: 'Invalid CI inventory or test inputs'

  tasks:
    - name: Create output directory accessible only to runner account
      ansible.builtin.file:
        path: "{{ test_output_dir }}"
        state: directory
        mode: '0700'

    - name: Render test application configuration
      ansible.builtin.template:
        src: ../templates/app.yml.j2
        dest: "{{ test_output_dir }}/{{ inventory_hostname }}.yml"
        mode: '0600'

    - name: Read back non-secret output
      ansible.builtin.slurp:
        src: "{{ test_output_dir }}/{{ inventory_hostname }}.yml"
      register: rendered_artifact

    - name: Compare generated YAML against expected CI data
      ansible.builtin.assert:
        that:
          - (rendered_artifact.content | b64decode | from_yaml).application.environment == 'ci'
          - (rendered_artifact.content | b64decode | from_yaml).application.listen_port == 18080
          - (rendered_artifact.content | b64decode | from_yaml).application.log_level == 'INFO'
          - (rendered_artifact.content | b64decode | from_yaml).application.feature_enabled == true
        success_msg: 'CI configuration rendering and schema check passed'
```

With the declared inputs, the rendered output corresponds to:

```yaml
application:
  environment: "ci"
  listen_port: 18080
  log_level: "INFO"
  feature_enabled: true
```

`from_yaml` parses the output and checks **both values and data types**, rather than performing simple string matching. That allows the test to catch cases where a template accidentally turns `listen_port` into a string or outputs the wrong environment value. `slurp` only reads a **non-secret** file; never apply this pattern to read or log configuration files containing real passwords.

This pattern assumes the Ansible controller and workspace have write permission for `.ci-output`. Output files exist only inside the job workspace and should be ignored in Git:

```gitignore
# .gitignore
.venv/
.ci-output/
.ansible/
collections/ansible_collections/
```

This list illustrates the current layout. Do not ignore `collections/requirements.yml`, as it is a manifest that must be committed. Likewise, do not ignore all of `inventories/ci`: it is test data that must be reviewed.

## 9. Running a Test from a Clean Checkout

Recommended check sequence for the CI job:

```bash
# Step 1: create an isolated Python environment in a fresh workspace
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-ci.txt

# Step 2: pin Ansible config source and collection root
export ANSIBLE_CONFIG="$PWD/ansible.cfg"
export ANSIBLE_COLLECTIONS_PATH="$PWD/collections"

# Step 3: install collections from manifest
ansible-galaxy collection install \
  -r collections/requirements.yml -p ./collections

# Step 4: verify installed versions
ansible --version
ansible-galaxy collection list -p ./collections
ansible-config dump --only-changed

# Step 5: inspect hosts CI is actually permitted to target
ansible-inventory -i inventories/ci/hosts.yml --graph
ansible-playbook -i inventories/ci/hosts.yml playbooks/verify.yml --list-hosts

# Step 6: syntax check and run local verification playbook
ansible-playbook -i inventories/ci/hosts.yml playbooks/verify.yml --syntax-check
ansible-playbook -i inventories/ci/hosts.yml playbooks/verify.yml
```

In the `--graph` output, you must see the `app` group containing **only the `ci-app-01` alias**. Under `--list-hosts`, the playbook targets only this host. If any other host appears, halt the job to inspect inventories and passed arguments.

The tasks creating directories, rendering, and reading files run on the **CI controller**, requiring neither SSH credentials nor `become`. The `ansible_connection: local` variable and `pre_tasks` guard add an extra layer of verification, though **CI privileges and inventory isolation must still be enforced by runner configuration**, since someone with permission to edit pipelines/playbooks could remove a guard.

### 9.1. Testing Repeat Execution and Idempotency

After the first run passes, re-run the same command without modifying inputs:

```bash
ansible-playbook -i inventories/ci/hosts.yml playbooks/verify.yml
```

With unchanged filesystem and inputs, `file` and `template` tasks typically report `ok` instead of `changed` on the second run. This tests idempotency **within the scope of file rendering on the controller**. It does not prove that roles installing packages, configuring services, or invoking network modules on real hosts are idempotent.

If you change `app_log_level` from `INFO` to `DEBUG` in the CI inventory without updating the assertion expecting `INFO`, the test must fail. If you intentionally update the requirement to `DEBUG`, update both test data and assertions in the same commit and review the change.

### 9.2. Distinguishing Normal Runs from Check Mode

The first run in the example **must create the directory before rendering the file**. On a clean workspace, running immediately with `--check` causes Ansible only to simulate directory creation, so the subsequent template task cannot find the destination directory and fails. This is a practical limitation when check mode is applied to flows with state dependencies.

Accordingly, the local CI job here runs for real **against a temporary workspace** producing harmless outputs; you can optionally run `--check --diff` afterward once outputs exist to inspect module predictions. Do not treat `--check` as the sole way to test every workflow.

## 10. What Does Reproducible Mean? Assurance Levels

| Level | What Is Controlled | What May Still Differ |
|---|---|---|
| A. Versioned manifests | `ansible-core==...`, `collection ==...`, CI inventory in Git | Transitive dependencies, OS/Python, external service data |
| B. Locks and clean environment | Entire Python dependency graph locked, Galaxy deps verified, clean workspace | Base image, CPU architecture, OS, artifact sources |
| C. Immutable Execution Environment | Runtime, collections, Python, and system packages baked into a tested image, pinned by digest | Dynamic inventories, secrets, external endpoints, managed node state |
| D. Deterministic test fixtures | Dummy inventory/vars, local host or lab rebuilt per scenario | Kernel differences, network/timing, external factors if tests depend on them |

For syntax and template checks, level A or B is usually sufficient. When running integration tests with network plugins, cloud APIs, system libraries, or complex role suites, level C combined with controlled fixtures provides stronger reproducibility.

**Distinguish three test outcomes:**

- **Pass syntax:** Ansible reads and parses contents against loaded dependencies.
- **Pass offline/local:** test data and render/assert logic yield expected output on the controller.
- **Pass integration:** modules actually produce the expected state on test machines/devices with valid access and compatible OS.

Never infer from the first or second outcome that a production deployment playbook is safe.

## 11. Real Environment Inventories and Preventing Scope Mix-ups

In a project, `inventories/staging/hosts.yml` and `inventories/production/hosts.yml` may share the `app` group name, yet must differ in **host sources, permissions, and credentials**. Example structure:

```text
inventories/
├── ci/hosts.yml             # local alias, no real hosts
├── staging/hosts.yml        # integration test hosts, staging credentials
└── production/hosts.yml     # production hosts, separately protected credentials
```

If you run:

```bash
ansible-playbook -i inventories/production/hosts.yml \
  playbooks/site.yml --limit app --check
```

then **`--limit app` does not switch the environment to CI**: it merely filters the `app` group within the selected production inventory. Check mode can still reach real hosts. Therefore, pull request lint or test steps must never be granted access to the production inventory and must explicitly pass `-i inventories/ci/hosts.yml`.

In a pipeline parameterized by `TARGET_ENV`, validate the value against an allowlist and construct the inventory path from controlled options. Never directly interpolate an arbitrary path string supplied by a pull request author. Brief example:

```bash
case "${TARGET_ENV:?TARGET_ENV is required}" in
  ci)         INVENTORY='inventories/ci/hosts.yml' ;;
  staging)    INVENTORY='inventories/staging/hosts.yml' ;;
  production) INVENTORY='inventories/production/hosts.yml' ;;
  *) echo 'Invalid TARGET_ENV' >&2; exit 2 ;;
esac

ansible-inventory -i "$INVENTORY" --graph
```

This is strictly an environment-mapping example. In real CI, **jobs using staging/production must have separate approval policies and credentials**; a shell `case` statement is not an authorization control.

## 12. Reproducing Dynamic Inventories and Integration Environments

Environments using cloud inventory plugins (such as AWS, Azure, or vSphere) change continuously as VMs are added or removed. Consequently, the same inventory plugin configuration file does not guarantee the same host list at two different times.

An appropriate testing strategy:

1. **CI unit/offline:** use static `inventories/ci/hosts.yml` and dummy data as in Section 6.
2. **Integration:** provision lab VMs/containers/devices from a version-controlled manifest; wait for readiness, then generate the lab inventory from actual provisioning outputs.
3. **Pre-run verification:** use `ansible-inventory --graph`/`--list` and `ansible-playbook --list-hosts` to confirm groups/host sets; store sanitized snapshots if needed for debugging.
4. **Cleanup:** tear down temporary resources per procedure, revoke credentials, and purge workspace secrets/outputs per CI policy.

To inspect data from an inventory plugin without running a playbook, use:

```bash
ansible-inventory -i inventories/staging/hosts.yml --graph
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-hosts
```

While these commands are **inventory reads**, inventory plugins can still call provider APIs and load sensitive data. Never run them with production credentials in untrusted pull request pipelines. `ansible-inventory --list` may print host variables containing secrets; protect logs and avoid exposing raw inventory outputs publicly.

To improve reproducibility with dynamic inventories, bound **fixture creation timing**, test-environment queries/tags/accounts, cache lifecycles, and host-list generation rules. Even then, JSON snapshots from dynamic inventories are only appropriate once data is vetted, sanitized, and protected; never commit snapshots containing passwords, tokens, or restricted information.

## 13. Execution Environments: Packaging Dependencies So CI Matches Deployment Runners

For complex pipelines, package `ansible-core`, collections, Python SDKs, and system dependencies into an **Ansible Execution Environment (EE)**. `ansible-builder` reads an environment definition file and builds a container image.

Example dependency definition structure (illustrative sample, not recommended production versions):

```yaml
# execution-environment.yml — example for studying Ansible Builder
---
version: 3
dependencies:
  ansible_core:
    package_pip: ansible-core==2.18.8
  ansible_runner:
    package_pip: ansible-runner
  galaxy: collections/requirements.yml
  python:
    - jmespath
```

This file shows that an EE can declare the Ansible engine, Ansible Runner, Galaxy collections, and Python libraries. It is only a **declaration** and does not automatically guarantee full reproducibility: `ansible-runner` and `jmespath` in the example are unpinned, and base images plus system packages must also be managed. For production, replace everything with approved versions, build on trusted base images, and pin deployed images by verified **digest**.

Conceptual workflow example:

```text
Commit dependency manifest
    ↓
Build Execution Environment image
    ↓
Verify ansible --version and collection list inside image
    ↓
Run CI inventory + test playbook using the newly built image
    ↓
Mark approved image digest
    ↓
Use the exact same digest for appropriate integration/deployment jobs
```

If a CI job uses image A while the production runner uses image B, CI results reflect only A. An image digest provides an immutable identifier for the built image, though external dependencies like vault credentials, inventories, and API endpoints still require pinning and monitoring.

## 14. Recommended Pipeline Model

```mermaid
flowchart TD
  A[Checkout commit] --> B[Provision pinned controller or EE]
  B --> C[Install collections and roles from manifest]
  C --> D[Verify versions and collection paths]
  D --> E[Load CI inventory containing local host only]
  E --> F[Lint and syntax check]
  F --> G[Run verify playbook on localhost]
  G --> H{Assertions passed?}
  H -->|No| I[Fail job and fix source or fixture]
  H -->|Yes| J[Permit integration test in lab]
  J --> K[Review and stage deployments per environment permissions]
```

At every step, if dependencies are missing or the inventory is wrong, **fail early** before any task touches a real host. Avoid enabling auto-upgrades of dependencies inside test jobs: upgrades should occur intentionally in separate commits that can be reviewed and rolled back.

An example shell script running **the local test portion** on Linux (assuming the repository contains the illustrated files):

```bash
#!/usr/bin/env bash
set -euo pipefail

# Job must start at repository root inside a clean workspace.
export ANSIBLE_CONFIG="$PWD/ansible.cfg"
export ANSIBLE_COLLECTIONS_PATH="$PWD/collections"

python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements-ci.txt

ansible-galaxy collection install \
  -r collections/requirements.yml -p ./collections

ansible --version
ansible-galaxy collection list -p ./collections

# Check YAML on selected files (if the project configures yamllint).
yamllint inventories/ci/hosts.yml inventories/ci/group_vars/all.yml playbooks/verify.yml

ansible-inventory -i inventories/ci/hosts.yml --graph
ansible-playbook -i inventories/ci/hosts.yml playbooks/verify.yml --list-hosts
ansible-playbook -i inventories/ci/hosts.yml playbooks/verify.yml --syntax-check
ansible-playbook -i inventories/ci/hosts.yml playbooks/verify.yml
```

This is a **vendor-neutral CI sample**; it carries no notification logic or production deployment privileges. Before using directly, verify compatibility of sample versions, create all required files, and prepare a suitable Linux runner. On projects with `.ansible-lint`, add an `ansible-lint -c .ansible-lint` step for playbooks/roles; otherwise, do not assume `ansible-lint` scans and understands all YAML file types in a single command.

### Recording Reproducibility Evidence

In logs or access-controlled artifacts, store **non-secret** metadata:

- Commit/revision under test and image ID/digest (if using an EE).
- Python/Ansible/linter versions, effective path configuration, and installed collection versions.
- Inventory name, **host count, and permitted aliases** of the test environment; never output hostvars containing secrets.
- Results of syntax checks, assertions, idempotency runs, or selected integration checks.

If CI caches virtual environments or collections, key caches on manifest contents and runtime versions. Caches are a speed optimization, not the source of truth for dependencies.

## 15. Common Errors and Diagnostics

| Symptom | Likely Cause | Resolution |
|---|---|---|
| Same commit runs differently in CI vs. laptop | Different Ansible/collection/Python versions or config | Pin dependencies, print versions and `ansible-config dump --only-changed` in a cleanly built environment |
| `couldn't resolve module/action` | Collection missing, wrong root path, or wrong FQCN | Check `ansible-galaxy collection list -p`, `collections_path`, `ANSIBLE_COLLECTIONS_PATH`, and `ansible-doc` |
| `requirements.yml` exists but module uses old version | Pre-existing install directory or search path pointing to shared root | Use a clean workspace, dedicated root, and verify actual installed versions |
| `ansible-inventory` lists production hosts in CI | Wrong `-i`, merged inventory sources, overriding env var | Explicitly pass `inventories/ci/hosts.yml`, run `--graph`/`--list-hosts`, remove prod credentials from job |
| `ansible_connection: local` yet tasks behave unexpectedly | Playbook overrides connection, wrong alias, or swapped inventory | Inspect source, add `pre_tasks` guards, review Ansible output; use runners without access to real hosts |
| Template reports undefined variable | Missing variable in `group_vars/all.yml` or wrong inventory path | Check `inventories/ci` layout and variable names; never backfill with production vars |
| Syntax check passes, test execution fails | Error surfaces only when evaluating variables or touching filesystem | Add assertions and inspect actual outputs; syntax check is only the first layer |
| Running `--check` on a fresh workspace fails | Output directory was never created for real | For safe local tests, run directory creation for real in a temp workspace; use check mode selectively |
| Re-running playbook still reports `changed` | Template contains timestamps/randomness, changing inputs, or mode drift | Remove nondeterministic values; inspect `changed` per task and environment versions |
| Dynamic CI inventory returns different host counts | Cloud APIs, tags, timing, or caches changed | Build dedicated fixtures, pin query sources, and verify host snapshots before running |
| Passes locally, fails in production | Local env does not represent real network, service accounts, OS, or devices | Add integration tests in production-like environments prior to rollout |
| Sensitive data leaked in artifacts | Printing `hostvars`, saving rendered files with secrets, misusing `--diff` | Use dummy data in CI, Vault/secret managers for real envs, `no_log`, and restrict log access |

## 16. Practice Exercises

### Exercise 1 — Rebuild the Entire Test from Scratch

Create the repository matching the directory tree in Section 3. Add `requirements-ci.txt`, `collections/requirements.yml`, `ansible.cfg`, inventories, and `playbooks/verify.yml` as shown. Create a new virtual environment, install packages/collections, and run `--graph`, `--list-hosts`, syntax check, and the playbook. Record installed versions and confirm **only `ci-app-01`** is targeted.

### Exercise 2 — Catch Input Drift

Change `app_port: 18080` to `19090` in the CI inventory without updating the assertion. Predict the test outcome. Re-run and explain why the assertion should fail. Then update both the expectation and configuration specification, and re-run until the test passes.

### Exercise 3 — Verify Idempotency

Run `playbooks/verify.yml` twice with identical inputs and the output directory intact. Record which tasks report `changed` on the first vs. second run. If the `template` task still reports `changed`, inspect the template, file permissions, content, and any nondeterministic variables.

### Exercise 4 — Analyze Missing Dependency Risk

Suppose a playbook uses `ansible.posix.sysctl`, yet CI installs only `ansible-core` without running `ansible-galaxy collection install`. Explain why syntax check can fail. Propose the required manifest, appropriate collection path, and commands to verify installed versions.

### Exercise 5 — Design a Real Integration Test

Design a dedicated staging job for a Linux app configuration role: provision an ephemeral VM, generate a staging inventory containing only that VM, provide staging credentials, run the role, verify the service, run a second time to evaluate idempotency, and tear down the test environment. Identify which components can be reproduced via manifests and which still depend on actual OS/network state.

**Self-check question:** If the same playbook specifies `hosts: app`, why is passing `--limit app` insufficient to guarantee CI does not touch production?

**Answer:** `--limit` only filters hosts **within the selected inventory**. If `-i` points to production, `app` refers to the production app group. To keep CI jobs safe, explicitly select the CI inventory, protect the pipeline, and withhold production credentials from test jobs.

## 17. Checklist Before Considering Ansible CI Reproducible

- [ ] Python/`ansible-core`/linter runtimes are chosen and version-managed via reviewed manifests or locks.
- [ ] Collections/roles are declared, pinned by version or commit, compatibility-tested, and installed into a project-specific root.
- [ ] `ANSIBLE_CONFIG`, `collections_path`, and active Galaxy paths are verified for consistency.
- [ ] Jobs create clean workspaces/virtual environments or use EEs pinned by tested image digests.
- [ ] CI uses a dedicated inventory with local or simulated lab hosts, never mixed with staging/production.
- [ ] Test inventories contain internally shareable dummy data with no production credentials.
- [ ] `ansible-inventory --graph` and `ansible-playbook --list-hosts` display the exact expected host set before testing.
- [ ] Both syntax checks and an actual verification run validate variable values and rendered configs.
- [ ] Boundaries between local tests, integration tests, and production deployment are well understood.
- [ ] Secrets, outputs, credentials, and caches are managed with proper access controls; no decrypted secrets appear in logs/artifacts.
- [ ] Dependency upgrades follow a commit, test, and rollback process instead of pulling latest automatically.

## Official References

- [Ansible — Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html): `ansible_collections` structure, `-p`, requirements, versions, and sources.
- [Ansible — Inventory guide](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html): groups, hosts, `group_vars`, multiple inventory sources, and precedence.
- [Ansible — `ansible-inventory`](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html): reading/inspecting inventories, `--graph`, `--list`, and warnings about displayed data.
- [Ansible — Inventory plugins](https://docs.ansible.com/projects/ansible/latest/plugins/inventory.html): organizing dynamic inventories and plugin data sources.
- [Ansible — Configuration settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html): `collections_path` and configuration precedence.
- [Ansible — Using check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): capabilities and limitations of change simulation.
- [Ansible Builder — Execution environment definition](https://docs.ansible.com/projects/builder/en/stable/definition/): declaring `ansible_core`, collections, Python, and system dependencies in an EE.
- [Ansible — Template module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html): Jinja2 templates, `mode`, check mode, and idempotency.
