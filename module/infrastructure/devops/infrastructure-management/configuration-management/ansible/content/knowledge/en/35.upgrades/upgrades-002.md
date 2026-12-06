# Reading changelogs, porting guides, and support lifecycles before upgrading

Upgrading Ansible is not simply running `pip install --upgrade ansible-core` or updating an image in AWX/Automation Controller. A new version can fix security vulnerabilities, add modules, and improve performance, but it can also **change how task results are interpreted, remove deprecated parameters, raise Python requirements, or alter collection versions**. Upgrading without understanding these changes can leave playbooks valid in YAML while infrastructure configurations no longer converge as before.

The three documentation sources to read before approving an upgrade are:

1. **Changelog / release notes:** record bug fixes, features, changes, and deprecations introduced in each release.
2. **Porting guide:** identifies behavior changes, breaking changes, parameters, or APIs that must be updated when moving from one version to another.
3. **Support lifecycle (*release and maintenance lifecycle*):** indicates whether a version receives regular patches, critical/security fixes, or has reached end of life; it also states supported Python, PowerShell, and platform ranges.

This lesson belongs to the **Upgrades** chapter of the Ansible infrastructure configuration automation track. It explains how to analyze `ansible-core`, the community `ansible` package, collections/roles, Python runtimes, execution environments (EE), and target systems, then turn documentation into **a change list, compatibility matrix, tests, rollout plan, and rollback plan**.

> **Reference point:** version/lifecycle examples in this lesson were cross-checked against official documentation on **01/12/2026**. Release schedules may be adjusted; always recheck official links immediately before each upgrade. Never infer support status from version numbers alone.

## 1. First, know which component you are upgrading

Modern Ansible is not a single package. A deployment system may combine multiple components with separate release schedules.

| Component | Example | Why read separate documentation? |
| --- | --- | --- |
| **`ansible-core`** | `2.21.x` → `2.22.x` | Engine, builtin modules/plugins, Python support, task and callback handling. |
| **Community `ansible` package** | `14.x` → `15.x` | Includes `ansible-core` plus curated collections; each major release can bump collections. |
| **Collections** | `community.general`, `ansible.posix`, `cisco.ios` | Modules/plugins, schemas, FQCNs, Python dependencies, `requires_ansible`, and per-collection deprecations. |
| **Roles** | Internal roles or from Galaxy/Git | Variables, defaults, handlers, OS conditions, configuration tasks, and role contract. |
| **Execution Environment** | Registry image by digest | Python, `ansible-core`, collections, OS libraries, and SSH client packaged into the image. |
| **Controller dependencies** | Python, `jinja2`, `cryptography`, `pywinrm` | Template rendering, connections, plugins, and controller-side APIs. |
| **Managed nodes** | Ubuntu/Debian, Rocky, Windows, routers | Python/PowerShell, APIs, package managers, services, privilege escalation, and module compatibility. |

For example, a job might use **AWX** with an EE containing `ansible-core` 2.21, a project-installed `cisco.ios` collection, and connect to routers via `network_cli`. Upgrading core to 2.22 **does not automatically upgrade independently installed collections**, nor does it **install a new Python on the router or target Linux machines**.

### How does `ansible` differ from `ansible-core`?

- `ansible-core` contains the execution engine, playbook language, builtin modules, and foundational plugins; users select and install additional collections.
- The community `ansible` package bundles `ansible-core` with a curated set of collections. It uses a **different versioning scheme** from `ansible-core`.

For example, at the reference point, **Ansible 15** is the community package based on **ansible-core 2.22**. Do not confuse "Ansible 15" with "ansible-core 2.15"; they are not the same branch or shorthand for each other.

```mermaid
flowchart TD
    A["Ansible upgrade proposal"] --> B{"Which component is changing?"}
    B --> C["ansible-core / engine"]
    B --> D["ansible community package"]
    B --> E["Collection / role"]
    B --> F["EE image / Python / OS"]
    C --> G["Core changelog + core porting guide"]
    D --> H["Community changelog + package porting guide"]
    E --> I["Collection changelog + requires_ansible"]
    F --> J["Image manifest + OS/Python support"]
    G --> K["Compatibility matrix and regression tests"]
    H --> K
    I --> K
    J --> K
    K --> L["Staging, canary, verification, rollout"]
```

## 2. Three information sources answer three different questions

| Source | Question to answer | Output to record |
| --- | --- | --- |
| **Changelog** | What features, bugfixes, behavior changes, and deprecations occurred between two versions? | List of changes affecting playbooks/modules/plugins in use. |
| **Porting guide** | What code, parameters, variables, or workflows must change for compatibility with the new version? | Action items with owners, test evidence, and fix priority. |
| **Release/maintenance lifecycle** | Are the old/new versions still supported? Are Python and platforms valid? | Decisions on upgrade deadlines and permitted combinations. |

No single source fully replaces the others.

- **Reading only the changelog and skipping the porting guide:** you may miss a required code change fully explained in the version transition guide.
- **Reading only the porting guide without the changelog:** you may not know an important bug/module/plugin issue was fixed in a later patch release.
- **Checking only the "latest" version:** you may pick a version incompatible with the control node's Python or collections in use.
- **Running only syntax check:** does not prove modules deploy resources properly, services stay healthy, or callbacks avoid leaking data.

**Reading about a change does not mean it has been handled.** Record it as an item in an impact table and a concrete test for the project.

## 3. Understanding Ansible's support lifecycle

### 3.1. `ansible-core` maintenance phases

Per community policy, `ansible-core` maintains a support model across **three release branches** with decreasing levels of bug fixing:

1. **Latest phase:** receives general bug fixes, critical fixes, and security patches per policy.
2. **Next phase:** focuses on critical and security fixes.
3. **Final phase:** focuses on security patches.
4. **EOL (*end of life*):** no longer receives maintenance from the project for that branch.

Distinguish between:

- **General availability (GA):** officially released version.
- **Critical fixes:** maintenance phase with narrower scope compared to the latest branch.
- **Security-only:** security fixes only per published policy.
- **EOL:** old versions can still run, but there is no commitment to receive patches; CVE risk increases.

Phase names in the support table represent **state transition milestones**, not a promise that every specific issue will receive a patch.

### 3.2. Lifecycle example as of 01/12/2026

According to the official **Releases and maintenance** table:

| `ansible-core` | Phase at reference date | Published EOL | Control node Python |
| --- | --- | --- | --- |
| **2.22** | New GA branch (released 11/2026). | **05/2028** | **3.13–3.15** |
| **2.21** | Entered critical maintenance phase as of 11/2026. | **11/2027** | **3.12–3.14** |
| **2.20** | Security phase as of 11/2026. | **05/2027** | **3.12–3.14** |
| **2.19** | EOL in 11/2026. | **11/2026** | **3.11–3.13** |

This is a **dated snapshot**, not a table to rely on indefinitely. Before upgrading, confirm the latest dates in the [official lifecycle table](https://docs.ansible.com/projects/ansible/latest/reference_appendices/release_and_maintenance.html).

**Two key conclusions:**

- "2.19 still executes" **does not mean** "2.19 continues to be maintained and receive patches."
- "2.22 is newer than 2.21" **does not mean** you can keep Python **3.12** on the controller. The table shows core 2.22 **does not support Python 3.12 on the control node**. You must upgrade the controller/EE runtime or choose another plan before changing core.

### 3.3. Control node Python differs from target node Python

Read the two support columns separately:

| Check item | `ansible-core` 2.21 | `ansible-core` 2.22 |
| --- | --- | --- |
| **Control node Python** | 3.12–3.14 | 3.13–3.15 |
| **Managed Linux target Python** | 3.9–3.14 | 3.9–3.15 |

For example, **Python 3.13** on the control node is a common intersection to test both core versions in a lab. However, a managed node running Python **3.8** is unsupported by both 2.21 and 2.22 according to the table above. Do not try to fix missing Python on a target merely by upgrading Python inside the EE: Python modules on target Linux still require a valid interpreter **on the target**.

For Windows, check Windows Server/PowerShell versions, connection plugins, and official OS support status. For routers/switches, check the collection and network OS; do not assume network devices have Linux-like Python.

### 3.4. Community package has its own lifecycle

The community `ansible` package **does not follow the exact same three-branch maintenance cycle** as core. At the example date, documentation states:

- **Ansible 15.x:** current community branch, based on core **2.22**.
- **Ansible 14.x:** based on core **2.21**, published EOL **12/2026**.
- Older community package branches may already be unsupported.

When upgrading from community package `ansible` 14 to 15, read **both the package porting guide** and the **core 2.22 porting guide**, plus changes in **updated collections**. A plan to upgrade core alone differs from replacing the entire community package.

## 4. How to read changelogs systematically

Changelogs are often long and contain many lines irrelevant to your project. Instead of reading sequentially and forgetting details, filter by **upgrade path** and **components in use**.

### 4.1. Define the exact version span

Example:

```text
Current state: ansible-core 2.21.x
Planned:       ansible-core 2.22.x
Not used:      ansible community package, only selected collections installed
Controller Python: 3.13
EE:            image with recorded tag/digest
Targets:       Ubuntu 22.04/24.04 and selected network devices
```

Writing "upgrade Ansible" is insufficient. You must know the running patch version, target patch version, controller platform, and collections. When upgrading across multiple branches (e.g., 2.19 → 2.22), read the **porting guides/changelogs of every intermediate step**, not just the final version's docs.

### 4.2. Find high-impact items

Prioritize reading in this order:

1. **Breaking changes/behavior changes:** logic may yield different results even though syntax remains valid.
2. **Removed/deprecated APIs:** modules, parameters, callbacks, filters, or connection settings changed/removed.
3. **Security fixes:** changes related to permissions, secret masking, logging, TLS, or connections.
4. **Requirements:** controller/target Python, PowerShell, Galaxy collections, and system libraries.
5. **Bug fixes:** fixes matching a workaround your project uses; old workarounds may no longer be needed.
6. **New features:** helpful new capabilities that do not have to be adopted immediately.

Focus on the exact modules/FQCNs and features your project uses: `ansible.builtin.template`, `ansible.builtin.copy`, `community.general.*`, `cisco.ios.*`, `network_cli`, `Vault`, callbacks, Jinja2, or custom plugins.

### 4.3. Keep an impact table instead of general notes

| Release item | Affected code path | Risk | Test/action needed |
| --- | --- | --- | --- |
| Secret masking behavior changed in callbacks. | Plugin exporting JSON logs from task results. | Old parser misreads placeholders; logs leak sensitive data. | Test callback with dummy tokens, data schema, and masked results. |
| Control node minimum Python raised. | EE/venv running Python 3.12. | Cannot install/run new version. | Prepare Python 3.13 EE and test all plugins. |
| Collection resource module changed. | Interface/router management role. | `merged`/`replaced` may produce different diffs. | `rendered`, `gathered`, and isolated network lab. |
| Deprecated module/parameter changed. | Tasks calling old options. | Warnings or failure on future upgrades. | Locate FQCN/parameter, update code, lint, and integration test. |

The table above is an **analysis method**, not an assertion that every row occurred in core 2.22. Only record a row as a **fact of a release** after verifying the corresponding release source.

### 4.4. Do not skip patch releases

Porting guides typically describe changes across **branches**; individual patch changelogs add bug fixes, regressions, plugin-specific changes, and sometimes extra notices. If you test with `2.22.0` but plan to deploy a newer `2.22.z` to production, read the changelog across that span and run regression tests on the **exact patch to be deployed**.

Real-world example: the `ansible-core 2.22.1` changelog records a **release date of 30/11/2026**, and includes a security fix validating collection names before using them as installation paths in `ansible-galaxy collection install` (CVE-2026-130644). This is the kind of information **branch-level porting guides cannot replace**. Details and patch scope must be checked in the [official 2.22 changelog](https://github.com/ansible/ansible/blob/stable-2.22/changelogs/CHANGELOG-v2.22.rst), without assuming every 2.22 release includes the fix.

Additionally, version ranges like `ansible-core>=2.22,<2.23` can pull a newer patch during EE creation, making two builds from the same source yield different environments. If reproducibility is required, pin the patch version and image digest in the release pipeline.

## 5. How to read a porting guide: from "warning" to verifiable change

Porting guides help answer: **"What must I change to make the same playbook run with the new version?"**

### 5.1. Check the right guide type

- **Core Porting Guides:** for `ansible-core`, runtime, builtins, callbacks, plugin APIs, connections.
- **Ansible Community Package Porting Guides:** for the community package, covering bundled collections and the corresponding core.
- **Collection release notes/CHANGELOG:** for `cisco.ios`, `community.general`, `ansible.posix`, `ansible.windows`, etc.
- **Vendor/product guides:** for AWX, Automation Controller, Galaxy, Automation Hub, EE builder, and job-execution products if those themselves are upgraded.

Do not assume the core guide is enough to guarantee compatibility of external collections.

### 5.2. Real-world example: core 2.21 → 2.22 changes masking behavior

The **ansible-core 2.22** porting guide describes redacting registered secrets in Ansible output. For example, data decrypted from Vault and sensitive options may display as:

```text
$REDACTED$
```

This is a notable change because:

- Real values are still used by tasks; **masking output does not encrypt runtime variables**.
- Custom callbacks or scripts expecting the string `VALUE_SPECIFIED_IN_NO_LOG_PARAMETER` must be reviewed.
- Result fields that were previously numeric can become **strings** in output when matching a registered secret, affecting JSON or log parsers.
- Custom callbacks forwarding data to files/HTTP must additionally sanitize fields **outside `result.result`** when writing through channels that bypass `Display`.
- `ANSIBLE_DEBUG=1` or persistent connection logging on network devices can still expose data; masking does not guarantee all logs are safe.

**Turning guide details into tests:**

1. Identify callbacks, log forwarders, and job wrappers reading Ansible task results.
2. Run old core and new core with **dummy secrets**, never production credentials.
3. Compare schemas and values of masked fields; do not diff raw JSON wholesale since timestamps/task IDs vary.
4. Ensure callbacks do not suffer type errors and do not write plaintext tokens back to files.
5. Keep `no_log: true` and `diff: false` on sensitive tasks, even when the new core masks additional secrets.

Such a guide shows **an upgrade can affect observability/logging systems**, even while file-configuration tasks continue to succeed.

### 5.3. Distinguishing deprecated, removed, and behavior changed

| Term | Meaning | Action |
| --- | --- | --- |
| **Deprecated** | Feature still works but is scheduled for removal/change in a later release. | Record deadline, fix early, test before removal release. |
| **Removed** | API/module/parameter name is no longer supported. | Find replacement and update before running the new version. |
| **Behavior changed** | Syntax remains valid but calculation or output may differ. | Regression test based on **post-conditions**, not just syntax. |
| **New requirement** | Raised Python, collection, backend, or system dependency. | Confirm compatibility matrix, prepare runtime and targets. |
| **Bug fix** | Fixes previously buggy behavior. | Check if old workarounds need removal; test to avoid double-fixes. |

**Never assume a deprecation warning is "harmless".** It is usually a valuable window to update playbooks before a breaking release. At the same time, **do not arbitrarily change logic merely to silence a warning** before understanding the new behavior.

## 6. Building a pre-upgrade compatibility matrix

A minimum matrix should cover:

| Axis | Question |
| --- | --- |
| **`ansible-core`** | Are the old/new versions officially supported and maintained? |
| **Python on controller/EE** | Does the interpreter fall within the new core's supported range? |
| **Python on Linux target** | Do Python modules run on existing Debian/Ubuntu/RHEL hosts? |
| **Collection** | Do `requires_ansible`, changelog, module versions, and Python deps fit? |
| **Network OS/Windows** | Are plugins and PowerShell, firmware/APIs supported by the collection? |
| **Custom plugins** | Do callbacks, lookups/filters, actions, or inventory plugins rely on changed APIs? |
| **Credential/Vault** | Do secret loading, callbacks, masking, and Vault IDs work as expected? |
| **AWX/Controller & EE** | Does the platform support the new image? Does the runtime have all interpreters, collections, and credential mounts? |
| **Inventory and scope** | Do `--limit`, group/host vars, and dynamic inventory yield the same results? |

### 6.1. Example matrix for core 2.21 → 2.22

| Test cell | Core | Controller Python | Target | Purpose |
| --- | --- | --- | --- | --- |
| B1 — baseline | 2.21.x | 3.13 | Ubuntu lab with supported Python | Measure established behavior. |
| C1 — candidate | 2.22.x | 3.13 | Same Ubuntu lab snapshot | Compare core changes. |
| B2 — baseline | 2.21.x | 3.13 | Network lab + pinned collection | Compare `rendered`/`gathered` configs and connectivity. |
| C2 — candidate | 2.22.x | 3.13 | Same network lab, same collection | Detect plugin/module regressions. |
| C3 — callback | 2.22.x | 3.13 | Lab host with dummy secrets | Check masking, callbacks, and logging. |

This is a **test plan**, not executed test results. Add the real OS/collection combinations your project commits to supporting.

**Key point:** increasing matrix cells adds no value if they use the same image/host and only change labels. Each cell must verify the **real versions** of Ansible, Python, collections, and OS.

### 6.2. Collection dependencies do not auto-upgrade with core

A collection installed manually via `ansible-galaxy collection install` **is not automatically upgraded** merely because `ansible-core` was upgraded. Depending on installation method, it may also sit at a different path across venvs, EEs, and CI accounts.

Example project pin file:

```yaml
---
collections:
  - name: ansible.posix
    version: "2.1.0"
```

The version in the example only illustrates how to pin; **verify that version exists, is supported, and has a matching `requires_ansible`** before using it. When moving to a new collection version, read the **collection's own changelog**, rather than lumping changes into "core upgrade" and ignoring them.

```bash
ansible-galaxy collection list
ansible-doc ansible.posix.sysctl
ansible-galaxy collection install -r requirements.yml
```

In CI/EE environments, pin in a single source of truth and rebuild images from reviewed configuration. Record the image digest after build; a mutable tag like `latest` is insufficient for traceability.

## 7. Lab practice: comparing two `ansible-core` branches without overwriting the environment

To test playbook loading and behavior with **core 2.21** and **2.22**, use two separate virtual environments on Linux/WSL with **Python 3.13**. The lab uses only `ansible.builtin` and creates a file in `/tmp` on the **lab localhost**, requiring no production credentials.

Structure:

```text
ansible-upgrade-lab/
├── inventory.ini
├── configure.yml
├── verify.yml
├── .venv-core-221/
└── .venv-core-222/
```

The `.venv-*` directories are locally created environments; **do not commit them to Git**. Keep the playbook and inventory files identical across both runs; call the explicit relative/absolute path to each venv's binary instead of letting `PATH` pick the wrong Ansible.

### 7.1. Create two separate runtimes

```bash
python3.13 -m venv .venv-core-221
python3.13 -m venv .venv-core-222

.venv-core-221/bin/python -m pip install 'ansible-core==2.21.0'
.venv-core-222/bin/python -m pip install 'ansible-core==2.22.0'

.venv-core-221/bin/ansible --version
.venv-core-222/bin/ansible --version
```

This example picks `.0` releases so learners can see differences between **two branches**. In practice, use the **specific patch evaluated and published in the upgrade plan**, without assuming `.0` is the best release to deploy. If an internal package repository lacks the chosen version, select a verified patch and record it in the test matrix.

**Do not overwrite core 2.22 onto a venv used for production.** Two separate venvs prevent cross-contamination from upgrading/downgrading dependencies in-place between runs. When using EEs, keep **two images with distinct digests** instead of two venvs.

### 7.2. Local lab inventory

**`inventory.ini`**:

```ini
[lab]
localhost ansible_connection=local
```

With `connection=local`, tasks run on the lab machine invoking Ansible. If invoked from an EE container, localhost is **inside the container**, not the host running Docker/Podman. This example tests the engine and builtin modules in a reproducible environment; it does not replace testing SSH, `become`, or collections in a production-like environment.

### 7.3. Playbook configuring a simple resource

**`configure.yml`**:

```yaml
---
- name: Test core behavior when managing a lab file
  hosts: lab
  gather_facts: false

  vars:
    banner_path: /tmp/ansible-upgrade-banner.txt
    banner_text: "Managed by Ansible upgrade lab"

  tasks:
    - name: Create banner file and declared permissions
      ansible.builtin.copy:
        dest: "{{ banner_path }}"
        content: "{{ banner_text }}\n"
        mode: "0644"
```

If the host already has the banner with exact content, subsequent runs must report no changes needed; if the file is modified manually, Ansible will re-converge it. This behavior must be verified, rather than trusting `changed` on the first run alone.

### 7.4. Independent verification playbook

**`verify.yml`**:

```yaml
---
- name: Verify output of both core branches
  hosts: lab
  gather_facts: false

  tasks:
    - name: Read banner metadata
      ansible.builtin.stat:
        path: /tmp/ansible-upgrade-banner.txt
      register: banner_stat

    - name: Confirm banner is a regular file with mode 0644
      ansible.builtin.assert:
        that:
          - banner_stat.stat.exists | default(false)
          - banner_stat.stat.isreg | default(false)
          - banner_stat.stat.mode | default('') == '0644'
        fail_msg: "Banner does not exist or has wrong type/mode"

    - name: Read banner content at execution target
      ansible.builtin.slurp:
        src: /tmp/ansible-upgrade-banner.txt
      register: banner_content

    - name: Check content matches contract
      ansible.builtin.assert:
        that:
          - (banner_content.content | b64decode) == 'Managed by Ansible upgrade lab\n'
        fail_msg: "File content does not meet requirements"

    - name: Predict repeated run
      ansible.builtin.copy:
        dest: /tmp/ansible-upgrade-banner.txt
        content: "Managed by Ansible upgrade lab\n"
        mode: "0644"
      check_mode: true
      register: banner_idempotence

    - name: No unnecessary changes on rerun
      ansible.builtin.assert:
        that:
          - not banner_idempotence.changed
        fail_msg: "File has not fully converged"
```

`stat`/`slurp` read the real file; `assert` confirms defined acceptance conditions. Expected test data in `verify.yml` is written independently from the `banner_text` variable of `configure.yml`, reducing the risk of both deploy and verify reading the same wrong value and still passing.

### 7.5. Run baseline then candidate

```bash
# Old branch - syntax
.venv-core-221/bin/ansible-playbook -i inventory.ini configure.yml --syntax-check
.venv-core-221/bin/ansible-playbook -i inventory.ini verify.yml --syntax-check

# Confirm host scope, do not infer from playbook name
.venv-core-221/bin/ansible-playbook -i inventory.ini configure.yml --list-hosts

# Old branch - actual run and verification
.venv-core-221/bin/ansible-playbook -i inventory.ini configure.yml
.venv-core-221/bin/ansible-playbook -i inventory.ini verify.yml

# New branch - syntax and actual run
.venv-core-222/bin/ansible-playbook -i inventory.ini configure.yml --syntax-check
.venv-core-222/bin/ansible-playbook -i inventory.ini verify.yml --syntax-check
.venv-core-222/bin/ansible-playbook -i inventory.ini configure.yml --list-hosts

.venv-core-222/bin/ansible-playbook -i inventory.ini configure.yml
.venv-core-222/bin/ansible-playbook -i inventory.ini verify.yml

# Repeat with new branch, verify no unexpected changes
.venv-core-222/bin/ansible-playbook -i inventory.ini configure.yml
.venv-core-222/bin/ansible-playbook -i inventory.ini verify.yml
```

**Important lab limitation:** the baseline run may create the file while the candidate only sees the file already in the right state; therefore these commands mainly verify **compatibility and idempotency of an already-converged state**, **not a fair deployment speed benchmark**, nor do they compare the "fresh install" path of the two cores.

If you want to test both branches from the **same initial state**, create two independent lab VMs/containers or restore the **same snapshot** before each run. When evaluating a real upgrade, run roles/collections against a staging inventory and check all post-conditions rather than just one sample file.

### 7.6. Meaningful result comparison

| Aspect to compare | Considered passing when… |
| --- | --- |
| Syntax | Both runtimes load required playbooks/collections. |
| Host selection | Same host count, same inventory, no leakage into production. |
| Correctness | After deploy, files/modules/services satisfy acceptance criteria. |
| Idempotency | Subsequent run produces no unnecessary changes. |
| Secrets | Only dummy data used in lab; callbacks/logs do not leak sensitive data. |
| Warnings | Every new deprecation is triaged; has an owner and fix deadline. |
| Stability | No increase in `failed`/`unreachable`/timeouts in equivalent environments. |

For real playbooks, add `ansible-lint` and appropriate Molecule/`ansible-test` suites; test multiple OSes, packages, services, APIs, and network devices. `--check --diff` helps predict changes, yet **cannot simulate all effects**, especially with migrations, handlers, APIs, or async jobs.

## 8. Phased real-world upgrade workflow

A safe workflow clearly separates **preparation**, **verification**, **runtime swap**, and **rollback**:

```mermaid
flowchart TD
    A["Inventory versions / hosts / collections / EE"] --> B["Read lifecycle + changelog + porting guide"]
    B --> C{"Compatibility matrix satisfied?"}
    C -->|No| D["Resolve Python / collection / OS first"]
    D --> C
    C -->|Yes| E["Build candidate in separate venv/EE"]
    E --> F["Syntax, lint, unit, integration, security tests"]
    F --> G{"Post-conditions and idempotency satisfied?"}
    G -->|No| H["Fix / keep baseline"]
    G -->|Yes| I["Staging: full inventory, health and rollback rehearsal"]
    I --> J{"Staging meets criteria?"}
    J -->|No| H
    J -->|Yes| K["Approved production canary / batches"]
    K --> L{"Health and drift acceptable?"}
    L -->|No| M["Stop rollout, restore approved runtime"]
    L -->|Yes| N["Record versions, digest, results, and maintenance schedule"]
```

### Step 1 — Capture current state

On the **control node or inside the actual running EE**:

```bash
ansible --version
python3 --version
ansible-galaxy collection list
ansible-config dump --only-changed
```

These commands show the runtime, but are accurate only when executed in the **job's exact environment**. If AWX runs inside an EE, `ansible --version` on a laptop does not prove which version AWX jobs use. For EEs, record the image digest; for Python venvs, record package inventory, pins, and OS platform.

Record details in an upgrade plan:

```yaml
---
upgrade_plan:
  component: ansible-core
  baseline: "2.21.x"
  candidate: "2.22.x"
  controller_python: "3.13"
  ee_image_digest: "REPLACE_WITH_ACTUAL_SHA256_DIGEST"
  target_inventory: "staging"
  owner: "platform-team"
  rollback_asset: "baseline EE image retained in registry"
```

This is a **plan record template**, not a real Ansible config or image. Keep this record in an appropriate change management/CI system; never put credentials in the record.

### Step 2 — Document compatibility matrix before building

Check core's Python range, Python/OS dependencies of collections, runtimes on managed nodes, SSH/WinRM/network_cli paths, dependent APIs/systems, and Controller policies. **Do not try to "force through" an unsupported combination by suppressing warnings.**

### Step 3 — Build a separate runtime and keep baseline

- For venv: create a new venv with pinned Python and core; do not modify the production venv in-place.
- For EE: build a new candidate image, save the SBOM/manifest and image digest; do not overwrite a tag currently used by running jobs before testing.
- For community package: record both the `ansible` version and actual core/collection versions.
- For Galaxy collections: record `requirements.yml` and verify `requires_ansible` for selected collections.

### Step 4 — Functional and behavioral testing

Execute at minimum:

1. `--syntax-check` on playbooks used in production.
2. `ansible-lint` under an approved rules/profile.
3. Unit/integration tests for custom plugins and roles.
4. Converge on staging; verify files/packages/services/APIs after the run.
5. Idempotency upon rerunning with identical inputs.
6. Test Vault passwords, callback logs, secret masking, and `no_log` with dummy data.
7. Test SSH/WinRM/network_cli connections, `become` privileges, dynamic inventory, and older/different OS hosts.
8. Test failure/rollback: an unreachable host, a failed task, an incompatible collection version.

**Never use exit code 0 as the sole proof.** A job can succeed while configuring the wrong thing or skipping essential tasks. Verification tests must independently inspect real state.

### Step 5 — Scoped rollout

In staging, run against an inventory equivalent to production using controlled `--limit`/`serial` and forks, measuring EE memory/CPU and throughput. In production, start with a canary and proceed only after health/SLOs hold during a defined observation window.

Avoid changing core, all collections, base OS, and major playbooks simultaneously when steps can be separated. If support constraints force upgrading multiple pieces together, expand test coverage and retain a synchronized, recoverable release.

### Step 6 — Conditional rollback

Rolling back the Ansible runtime can mean pointing jobs back to the **old EE digest**, reselecting the old venv/automation worker, or restoring pinned package versions. However:

- **Reverting to the old engine does not automatically undo** configuration changes applied by the new engine to managed nodes.
- New collections may have created data/schemas/resources the old collection no longer understands.
- Altered secrets, API tokens, fact caches, host inventories, and configs do not revert automatically.
- Upgrades involving AWX/Controller or database migrations may not be backward compatible; follow product documentation and separate backup/restore procedures.

Therefore, prepare two paths: **runtime rollback** (returning the Ansible controller to the old version) and **configuration/service recovery** (restoring target or application state) if playbooks already changed real infrastructure.

## 9. Reading lifecycles through a security risk management lens

Version numbers do not just reflect features. An EOL branch can contain unpatched vulnerabilities; with Ansible, consequences affect credential storage, SSH connections, WinRM/API access, and mass host configuration.

Use a tracking table:

| Item | Example to record | Owner |
| --- | --- | --- |
| Core/community EOL milestone | Version and published month/date in support matrix. | Platform/DevOps. |
| CVE exposure | Is the patch available in a newer release? | Security + Platform. |
| Affected scope | Which EEs, projects, job templates, and how many targets. | Automation owner. |
| Compatibility blockers | Python, collections, host OS, callbacks, custom plugins. | Dependency owners. |
| Test date | Syntax/integration/idempotency/security results. | QA/DevOps. |
| Deployment plan | Staging, canary, maintenance window, approval. | Operations. |
| Recovery | Old EE image, snapshots, and verification method. | Incident/Operations. |

**Do not delay upgrades indefinitely** just because the old version still runs. At the same time, **do not rush to upgrade** to a new branch if controller Python, collections, and permissions do not yet meet requirements. Pick a supported version **that** fits reality, with a deadline to resolve incompatibilities.

A patch upgrade aimed at fixing a CVE still requires reading the patch changelog, confirming dependencies, running regression tests, and preparing a rollback path. During critical security incidents, testing timelines may be adjusted per incident response policy; never bypass credential controls or multi-host blast-radius checks.

## 10. Common upgrade failure scenarios

| Symptom | Where to look first | How to handle |
| --- | --- | --- |
| Cannot pip-install new core | Controller Python outside supported range or dependency conflict. | Check support matrix and Python requirements; build valid venv/EE. |
| `couldn't resolve module/action` | Missing collection, changed FQCN, different path. | `ansible-galaxy collection list`, collection changelog/porting guide. |
| Syntax passes yet task returns different result | Behavior change, module arg, or new collection version. | Compare `before`/`after`, post-conditions, module docs, and changelog. |
| Callback JSON parser breaks on core 2.22 | Masked values changed to `$REDACTED$` or callback schema changed. | Read porting guide, fix callback/parser, test with dummy secrets. |
| Controller runs yet remote module fails | Target Python, `become`, package, or unsupported OS. | Check controller-vs-target support, inspect interpreter on managed node. |
| Network playbook changes diff/commands | Collection/network OS or resource model changed. | `rendered`/`gathered`, backup, and test in matching lab. |
| CI passes yet AWX job fails | Different EE image, mounts, credentials, or runtime version. | Compare exact image digest, inventory, project revision, and job logs. |
| Same version label yet different behavior | Overwritten EE tag, dependency version range, or different Galaxy path. | Record image digest and actual dependencies; build reproducibly. |
| Lingering deprecation warnings | No owner or deadline before removal release. | Turn warnings into backlog/tests and block releases near removal. |
| Engine rolled back yet service still broken | Target config/data already altered by new version. | Inspect infrastructure changes, run recovery playbook/snapshot per policy. |

## 11. Misconceptions to avoid

**"Changelogs only list new features; no need to read if old playbooks still run."** False. Changelogs also document bug fixes, security fixes, deprecations, API changes, and dependency requirements.

**"The core porting guide covers every collection."** False. Collections have separate lifecycles, changelogs, and `requires_ansible`; the community package bundles many collections.

**"Installing package `ansible` 15 is the same as installing `ansible-core` 15."** False. Ansible 15 is based on core 2.22 at the reference date.

**"Upgrading Python in the new EE is enough; managed nodes don't need checking."** False. Modules running over SSH on Linux targets usually require compatible Python on the target.

**"If an old version still runs, it still receives patches."** False. After EOL, software may keep running without community maintenance.

**"Upgrading core automatically upgrades manually installed collections."** False. Manage Galaxy requirements and verify actual versions in the exact runtime.

**"Only `--syntax-check` is needed before rollout."** False. Syntax checking does not verify connectivity, idempotency, post-conditions, service health, or callbacks.

**"Rolling back the EE image reverts all changes on hosts."** False. That rolls back the control environment, not data/configurations already written.

**"The newest version is always safer just because it is newest."** Insufficient basis. Consider security maintenance and full-stack compatibility; when a new release requires Python/OS upgrades, phased transitions may be needed.

## 12. Checklist before approving an upgrade

- [ ] Clearly know whether you are upgrading **`ansible-core`**, the `ansible` package, a collection, role, Python, EE, or platform.
- [ ] Recorded exact baseline and candidate versions, including patch, Git revision, and EE image digest.
- [ ] Read changelogs across the **entire version span** traversed, not only the final release.
- [ ] Read the right core/package/collection **porting guide** and listed breaking changes.
- [ ] Checked deprecations, removal dates, FQCN/module/parameter changes, and custom plugin APIs.
- [ ] Reviewed **GA/critical/security/EOL** lifecycle phases of branches before deciding.
- [ ] Verified that **control node** Python and **managed node** Python are separate requirements.
- [ ] Checked collection `requires_ansible`, system libs, network OS/PowerShell, and target dependencies.
- [ ] Avoided uncontrolled version ranges/mutable tags where reproducibility is required.
- [ ] Prepared syntax, lint, integration, converge, verify, idempotency, and failure/rollback tests.
- [ ] For core 2.22+, tested callbacks/logs/parsers/secret masking with dummy data.
- [ ] Kept inventory, Vault IDs, credentials, permissions, and network routes properly scoped.
- [ ] Maintained representative staging and canary environments, including key OSes/hosts.
- [ ] Retained the baseline runtime along with a target-state recovery procedure if needed.
- [ ] Assigned owners for incompatibilities and clear GO/HOLD/REJECT criteria.
- [ ] Recorded test results, secret-redacted artifacts, and actual deployed version info.

**Conclusion:** safe Ansible upgrades begin with **reading the right documentation for the right component**. The changelog tells you what changed; the porting guide shows what must be fixed; the support lifecycle tells you when you must upgrade and which environments remain maintained. When these sources are translated into a **compatibility matrix, behavioral verification tests, phased rollout plan, and recovery procedure**, the DevOps team has a solid foundation to upgrade the engine, collections, and execution environments without compromising infrastructure consistency.

### Official documentation

- [Ansible — Releases and maintenance: core/community lifecycle, support matrix](https://docs.ansible.com/projects/ansible/latest/reference_appendices/release_and_maintenance.html)
- [Ansible — ansible-core 2.22 changelog, including patch releases](https://github.com/ansible/ansible/blob/stable-2.22/changelogs/CHANGELOG-v2.22.rst)
- [Ansible — Community Ansible 15 changelog](https://github.com/ansible-community/ansible-build-data/blob/main/15/CHANGELOG-v15.md)
- [Ansible — Ansible Core Porting Guides](https://docs.ansible.com/projects/ansible/latest/porting_guides/core_porting_guides.html)
- [Ansible — ansible-core 2.22 Porting Guide](https://docs.ansible.com/projects/ansible-core/2.22/porting_guides/porting_guide_core_2.22.html)
- [Ansible — Community Package Porting Guides](https://docs.ansible.com/projects/ansible/latest/porting_guides/porting_guides.html)
- [Ansible — Ansible 15 Porting Guide](https://docs.ansible.com/projects/ansible/latest/porting_guides/porting_guide_15.html)
- [Ansible — Installing collections and requirements.yml](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible — Variable precedence](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html)
- [Ansible — Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html)
