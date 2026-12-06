# Testing Multiple Operating Systems or Dependency Versions with a Test Matrix

An Ansible playbook may work smoothly on an Ubuntu test box yet fail on Debian, Rocky Linux, or another Ansible version. Differences arise from package names, service names, target Python versions, collection schemas, file permissions, SELinux, or subtle shifts in Jinja2 and module behavior. A **test matrix** deliberately enumerates the environment combinations that must be verified before rolling configuration out broadly.

In the **Testing** chapter of the Ansible infrastructure automation track, this lesson shows how to choose test axes, build a representative matrix, write repeatable behavior verification, and configure CI/CD across multiple OSes or dependency versions. The emphasis goes beyond "the playbook exited cleanly" to proving **identical configuration requirements are met consistently** across all declared supported combinations.

## 1. What Is a Test Matrix and Why Do You Need One?

A **matrix cell** is a specific tuple of environment parameters, for example:

```text
Control node: Python 3.13 + ansible-core 2.21
Managed node: Ubuntu 22.04 + OS system Python
Collection:   version pinned in requirements.yml
Input:        lab environment inventory and variables
Test:         converge -> verify -> idempotency
```

Changing a single element—such as swapping `ansible-core` 2.21 for 2.22—produces **a different combination**. Testing only one combination leaves the team without evidence for the rest.

Typical bugs a matrix uncovers:

- A role calls `ansible.builtin.apt` while claiming support for Rocky Linux, where package managers and package names differ.
- A package or service is named `cron` on Debian/Ubuntu yet `cronie`/`crond` on RHEL derivatives.
- A collection requires a newer `ansible-core` than what runs on the control node.
- A custom module relies on a Python library absent on managed nodes.
- Jinja2 templates evaluate variable types slightly differently across Ansible releases, altering rendered output.
- A role succeeds on pass 1 yet keeps reporting `changed` on subsequent passes due to a non-idempotent task.
- Distributions differ in SELinux, AppArmor, systemd, or paths, causing permissions and runtime behavior to diverge from dev machines.

A matrix cannot guarantee catching every bug. It provides **bounded evidence** that acceptance criteria passed on the combinations actually executed.

## 2. Distinguishing Axes: Control Node, Managed Node, and Dependencies

Ansible involves at least two distinct execution environments:

| Test axis | Example values | What it affects |
|---|---|---|
| **Control node OS** | Ubuntu 22.04/24.04, macOS, a CI container | Where `ansible-playbook` runs, resolves collections, opens connections, and renders most templates. |
| **Control node Python** | 3.12, 3.13 | Runs `ansible-core` and controller-side plugins. |
| **`ansible-core`** | 2.21, 2.22 in examples | Syntax, engine, template behavior, plugins, built-in modules, compatibility. |
| **Managed node OS** | Ubuntu 22.04/24.04, Debian 12, Rocky Linux | Packages, init system, filesystem, permissions, SELinux, package managers. |
| **Managed node Python** | 3.10, 3.11, 3.12 or distro-matching Python | Runs Python modules on targets; need not match controller Python. |
| **Role/collection** | Versions of `community.general`, `ansible.posix` | Module, plugin, and role APIs and behavior. |
| **Ansible inputs** | Inventory, `group_vars`, `host_vars`, Vault IDs | Desired values and actual target hosts affected. |
| **Initial state type** | Clean host, already compliant, manually edited | Tests convergence, idempotency, and drift repair. |

**Never confuse the CI runner OS with the target managed node OS.** If a job runs on `ubuntu-24.04` and configures Debian 12 over SSH, the *managed node* OS is Debian 12. When testing with `connection: local` on the runner itself, the runner acts as both controller and managed node; that works for small tests, yet leaves SSH, `become`, and multi-host behaviors untested.

### Cross-Check Ansible and Python Support Upfront

As of late 2026, per the official support matrix:

- `ansible-core` **2.21** supports Python **3.12–3.14** on the control node.
- `ansible-core` **2.22** supports Python **3.13–3.15** on the control node.
- The intersection of both ranges is **Python 3.13 or 3.14**; this lab uses Python **3.13** to test both releases.
- Supported Python versions on managed nodes differ from control node ranges. Check support tables, collection requirements, and actual target OS Python builds.

These version numbers reflect the state when this lesson was written; **do not treat them as permanent defaults for future projects**. Before any upgrade, consult [Releases and maintenance](https://docs.ansible.com/projects/ansible/latest/reference_appendices/release_and_maintenance.html), porting guides, and collection `requires_ansible` constraints. Combinations outside official support should be marked **unsupported**, never misread as role bugs when tooling fails to install.

## 3. Choosing a Smart Matrix Instead of Multiplying Every Combination

Suppose a role supports:

- 3 operating systems: Ubuntu 22.04, Ubuntu 24.04, Debian 12.
- 2 `ansible-core` versions.
- 2 versions of a relevant collection.
- 2 initial states: fresh machine and already-configured machine.

The **full Cartesian product** is:

\[
3 \times 2 \times 2 \times 2 = 24
\]

Running 24 environments consumes substantial time and compute. Choose a risk-based strategy:

| Selection strategy | Meaning | When appropriate |
|---|---|---|
| **Full matrix** | Run every valid combination of axes. | Few axes, critical systems, low cost, or contractual support obligation. |
| **Representative matrix** | Pick heavily used versions, oldest supported version, and upcoming upgrade target. | PR pipelines needing fast feedback. |
| **Pairwise / covering array** | Select combinations so every pair of values across axes appears at least once via sampling tools/algorithms. | Many axes where defects are expected primarily in pairwise interactions. |
| **Risk-based additions** | Add high-risk cells: recent major bumps, differing distro families, SELinux enabled, minimum Python. | Historical incident areas and significant OS differences. |
| **Nightly / release matrix** | Broader coverage than PRs to catch long-tail compatibility issues. | CI with sufficient budget and structured release schedules. |

**Pairwise testing does not prove three- or four-way interactions are bug-free.** For high-risk areas like firewall rules, network interfaces, database schemas, or secrets, add real combinations matching operational requirements.

### Starter Matrix for the Lab

The initial exercise uses four cells across **two Ubuntu runner versions** and **two `ansible-core` releases**:

| Cell | Runner & local playbook OS | Control Python | `ansible-core` | Goal |
|---|---|---|---|---|
| M1 | Ubuntu 22.04 | 3.13 | 2.21 | Older OS + supported core. |
| M2 | Ubuntu 22.04 | 3.13 | 2.22 | Validate Ansible upgrade on older OS. |
| M3 | Ubuntu 24.04 | 3.13 | 2.21 | Validate newer OS with older Ansible. |
| M4 | Ubuntu 24.04 | 3.13 | 2.22 | Validate both newer OS and newer core. |

These version numbers form an **illustrative matrix**, not a permanent guarantee from every CI provider. CI runner images evolve over time; verify current support. To genuinely test **Debian** or **Rocky Linux**, add independent target VMs/containers as covered later.

## 4. Designing Verification Independent of Deployment

In this example, the desired state is minimal: every test environment must contain `/tmp/ansible-matrix-banner.txt` with exact content and mode `0644`. Playbooks use only `ansible.builtin` modules so no external collections are required, letting learners observe convergence clearly across each cell.

Structure:

```text
ansible-matrix-lab/
├── inventory/
│   └── ci.yml
├── deploy.yml
├── verify.yml
└── .github/
    └── workflows/
        └── matrix.yml
```

### 4.1. Local Inventory for the Lab

**`inventory/ci.yml`**:

```yaml
---
all:
  hosts:
    localhost:
      ansible_connection: local
      ansible_python_interpreter: "{{ ansible_playbook_python }}"
```

`ansible_connection: local` runs tasks directly on the CI runner, making the runner OS the target OS for this lab. `ansible_python_interpreter: "{{ ansible_playbook_python }}"` ensures localhost modules use the exact Python running Ansible rather than mixing up system Python and virtualenvs.

For real target VMs/hosts, **never use this localhost inventory**; use an inventory with real hostnames and connection plugins, verifying SSH, users, `become`, and target Python separately.

### 4.2. Playbook Converging Desired State

**`deploy.yml`**:

```yaml
---
- name: Converge banner state in CI matrix
  hosts: all
  gather_facts: true

  vars:
    matrix_banner_file: /tmp/ansible-matrix-banner.txt
    matrix_banner_text: "Managed by Ansible matrix"

  tasks:
    - name: Confirm actual OS matches matrix cell
      ansible.builtin.assert:
        that:
          - ansible_facts['distribution'] == 'Ubuntu'
          - ansible_facts['distribution_major_version'] == expected_ubuntu_major
        fail_msg: "Runner does not match expected Ubuntu version for this matrix cell"

    - name: Confirm actual ansible-core matches matrix cell
      ansible.builtin.assert:
        that:
          - >-
            (ansible_version.full.split('.')[0:2] | join('.'))
            == expected_core_minor
        fail_msg: "Installed ansible-core does not match version under test"

    - name: Ensure banner has required content and permissions
      ansible.builtin.copy:
        dest: "{{ matrix_banner_file }}"
        content: "{{ matrix_banner_text }}\n"
        mode: "0644"
```

`expected_ubuntu_major` and `expected_core_minor` are passed by CI. **Asserting environment identity** is vital: if a pipeline labels a job "Ubuntu 22.04" while actually running on another image, passing without validating the OS produces misleading conclusions.

Note that `expected_core_minor` must be a string `"2.21"` or `"2.22"`; avoid storing versions as YAML floats because values like `2.21` can behave unexpectedly in type comparisons.

### 4.3. Behavior Verification Playbook

**`verify.yml`**:

```yaml
---
- name: Independently verify deployment outcome in matrix
  hosts: all
  gather_facts: false

  tasks:
    - name: Read banner file metadata
      ansible.builtin.stat:
        path: /tmp/ansible-matrix-banner.txt
      register: banner_metadata

    - name: Confirm file exists, is a regular file, and has right mode
      ansible.builtin.assert:
        that:
          - banner_metadata.stat.exists | default(false)
          - banner_metadata.stat.isreg | default(false)
          - banner_metadata.stat.mode | default('') == '0644'
        fail_msg: "Banner is missing or has wrong mode"

    - name: Read actual content from target
      ansible.builtin.slurp:
        src: /tmp/ansible-matrix-banner.txt
      register: banner_actual

    - name: Compare against test specification
      ansible.builtin.assert:
        that:
          - (banner_actual.content | b64decode) == 'Managed by Ansible matrix\n'
        fail_msg: "Actual content differs from acceptance specification"

    - name: Simulate re-running banner creation module
      ansible.builtin.copy:
        dest: /tmp/ansible-matrix-banner.txt
        content: "Managed by Ansible matrix\n"
        mode: "0644"
      check_mode: true
      register: banner_idempotence

    - name: Reject repeated changes on banner
      ansible.builtin.assert:
        that:
          - not banner_idempotence.changed
        fail_msg: "Banner is not idempotent or was altered externally"
```

This verification spans three layers:

- `stat` confirms file type and permissions.
- `slurp` reads raw bytes from the target and compares them against a **fixed acceptance literal**. Whenever requirements change, update tests through review as well.
- `copy` with `check_mode: true` predicts whether converging again would make changes; `assert` requires **no further changes** for the verified component.

`verify.yml` does not rewrite the banner. Reporting `changed=false` in the prediction step gives idempotency evidence for `copy` in this environment, yet **does not prove every task in a complex role is idempotent**. For full roles, re-run the entire role, inspect changed tasks, and re-verify postconditions.

### 4.4. Manually Running One Matrix Cell

On an Ubuntu machine with compatible `ansible-core` and the local inventory:

```bash
ansible --version
ansible-inventory -i inventory/ci.yml --list

ansible-playbook -i inventory/ci.yml deploy.yml \
  --syntax-check

ansible-playbook -i inventory/ci.yml deploy.yml \
  -e expected_ubuntu_major=24 \
  -e expected_core_minor=2.22

ansible-playbook -i inventory/ci.yml verify.yml

# Re-run on the same host to verify behavior
ansible-playbook -i inventory/ci.yml deploy.yml \
  -e expected_ubuntu_major=24 \
  -e expected_core_minor=2.22

ansible-playbook -i inventory/ci.yml verify.yml
```

Do not pass `24` or `2.22` verbatim if your local host runs different versions. Pass the actual OS and core versions under test; an `assert` failure is useful feedback when the environment mismatches.

These examples are authored for learners to execute; **no claim is made that these commands have been run in the current repository**.

## 5. Automating the Matrix with GitHub Actions

GitHub Actions' `strategy.matrix` launches parallel jobs across parameter lists. Two pairs yield four cells. The workflow below uses **GitHub-hosted Ubuntu runners**, running Ansible **directly on each runner**, testing both **Ubuntu releases** and two `ansible-core` branches simultaneously.

**`.github/workflows/matrix.yml`**:

```yaml
---
name: Ansible compatibility matrix

on:
  push:
    branches: [main]
  pull_request:

jobs:
  test:
    name: "${{ matrix.runner }} / core ${{ matrix.core_minor }}"
    runs-on: ${{ matrix.runner }}

    strategy:
      fail-fast: false
      matrix:
        include:
          - runner: ubuntu-22.04
            ubuntu_major: "22"
            core_spec: "2.21.*"
            core_minor: "2.21"
          - runner: ubuntu-22.04
            ubuntu_major: "22"
            core_spec: "2.22.*"
            core_minor: "2.22"
          - runner: ubuntu-24.04
            ubuntu_major: "24"
            core_spec: "2.21.*"
            core_minor: "2.21"
          - runner: ubuntu-24.04
            ubuntu_major: "24"
            core_spec: "2.22.*"
            core_minor: "2.22"

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Prepare Python control node
        uses: actions/setup-python@v5
        with:
          python-version: "3.13"

      - name: Install selected ansible-core
        run: |
          python -m pip install --upgrade pip
          python -m pip install "ansible-core==${{ matrix.core_spec }}"
          ansible --version

      - name: Check playbook syntax
        run: |
          ansible-playbook -i inventory/ci.yml deploy.yml --syntax-check
          ansible-playbook -i inventory/ci.yml verify.yml --syntax-check

      - name: Converge target
        run: >-
          ansible-playbook -i inventory/ci.yml deploy.yml
          -e expected_ubuntu_major=${{ matrix.ubuntu_major }}
          -e expected_core_minor=${{ matrix.core_minor }}

      - name: Verify real state and idempotency
        run: ansible-playbook -i inventory/ci.yml verify.yml

      - name: Run same configuration twice
        run: >-
          ansible-playbook -i inventory/ci.yml deploy.yml
          -e expected_ubuntu_major=${{ matrix.ubuntu_major }}
          -e expected_core_minor=${{ matrix.core_minor }}

      - name: Verify again
        run: ansible-playbook -i inventory/ci.yml verify.yml
```

**Key details:**

- `strategy.matrix.include` lists **four explicit combinations**, making it easy to exclude unsupported pairs without CI generating invalid cross-products.
- `fail-fast: false` lets remaining cells finish if one cell fails, preserving full compatibility visibility.
- Python `3.13` lies within the supported control-node range for both `ansible-core` releases at the time of writing.
- Job names display the OS/core labels while `deploy.yml` **asserts actual OS facts and Ansible version** to prevent misreporting.
- Each runner is isolated per job, so lab files and local changes never collide across cells.
- `verify.yml` validates post-deploy state and predicts banner rewrites, though it **does not automatically verify every task change in a complex playbook**. For full roles, add structured callback reports or Molecule idempotency checks.
- Using `2.21.*`/`2.22.*` picks the latest available patch in each minor branch. **Production projects should pin exact patches or reviewed lockfiles** so CI results do not shift unpredictably over time.

**Limitations:** this workflow exercises GitHub Actions' Ubuntu 22.04 and 24.04 runners. It does not test Debian, RHEL, or network devices; does not exercise SSH/`become`; and does not cover roles needing systemd or external services. For simple file tasks it is a clean hands-on matrix; for production roles, add cells matching real target hosts.

## 6. Expanding the Matrix to Managed OSes with VMs or Molecule

If your stated goal is "role supports Ubuntu 22.04, Ubuntu 24.04, and Debian 12", running only on Ubuntu CI runners **is not enough**. The role must run against **real matching managed nodes**.

You can define three isolated targets:

```text
matrix:
  - id: ubuntu-2204
    target: Ubuntu 22.04 VM or container
  - id: ubuntu-2404
    target: Ubuntu 24.04 VM or container
  - id: debian-12
    target: Debian 12 VM or container
```

This is a design outline, **not a complete Molecule config**. Each target needs Python compatible with `ansible-core`, connectivity, privileges, and role prerequisites. For roles using systemd, kernel features, SELinux, firewalls, or network services, containers without init/system privileges can create false positives or fail to test real behavior—use VMs or lab hosts instead.

### Orchestrating Scenarios with Molecule

**Molecule** supports lifecycle phases like provisioning, converge, verify, idempotence, and cleanup depending on scenario/sequence configuration. Illustrative layout:

```text
roles/
└── app_baseline/
    ├── tasks/main.yml
    ├── defaults/main.yml
    └── molecule/
        ├── ubuntu_2204/
        │   ├── molecule.yml
        │   └── verify.yml
        ├── ubuntu_2404/
        │   ├── molecule.yml
        │   └── verify.yml
        └── debian_12/
            ├── molecule.yml
            └── verify.yml
```

Once **each scenario is fully configured** to spin up the target OS, install drivers/plugins, and provide dependencies:

```bash
molecule test ubuntu_2204
molecule test ubuntu_2404
molecule test debian_12
```

`molecule test` executes the configured sequence—typically creating the target, converging, checking idempotency, verifying, and tearing down. The commands above **will not work with placeholder directories alone**; they require valid `molecule.yml`, drivers/platforms, and instance creation permissions. Consult documentation matching your installed Molecule version.

For collections containing custom modules/plugins, `ansible-test` provides sanity, unit, and integration suites and must run from the collection root in standard layout across supported `ansible-core` releases. **Molecule and `ansible-test` serve different purposes** and complement each other well.

### Using Inventory for Real VMs

```yaml
---
all:
  children:
    lab:
      hosts:
        ubuntu2204-lab.example.internal:
          ansible_user: automation
        ubuntu2404-lab.example.internal:
          ansible_user: automation
        debian12-lab.example.internal:
          ansible_user: automation
```

These three hostnames are illustrative; provision real VMs with valid credentials. Validate facts and run tests per host. Use `become` where administrative rights are needed, and store credentials in a secret manager/Vault rather than embedding passwords in inventories.

**Never cram all three hosts into one matrix cell** if you want to pinpoint which OS failed. Use `--limit` per host/group in separate CI cells so failures map cleanly to a single combination. Also check `--list-hosts` and watch `unreachable` counts so skipped hosts are never mistaken for passing tests.

## 7. Matrix of Collection Versions and System Dependencies

Beyond `ansible-core`, real projects depend on collections and controller/target Python libraries. Upgrading `community.general` or `ansible.posix` can change parameter schemas, defaults, or behaviors.

### Pinning Dependencies and Recording Release Sources

Example **`requirements.yml`**:

```yaml
---
collections:
  - name: ansible.posix
    version: "2.1.0"
  - name: community.general
    version: "11.4.0"
```

These version numbers are **illustrative examples**, not universal recommendations; verify releases exist on your configured Galaxy server and **`requires_ansible` matches every cell**. Roles that do not use these collections should not list them just to pad dependencies.

Install exact selected versions:

```bash
ansible-galaxy collection install -r requirements.yml
ansible-galaxy collection list
ansible-doc ansible.posix.sysctl
```

To compare two collection versions, build two **isolated installation environments**, each installing its own requirement set. Because a standard collections path holds only one version of a given collection at a time, **never let two matrix cells write concurrently into the same collections directory** on a self-hosted runner. Give each cell its own virtualenv and collections path, or an isolated container/VM.

A matrix adding collection versions might look like:

| Test | Managed OS | `ansible-core` | Collection | Purpose |
|---|---|---|---|---|
| C1 | Ubuntu 24.04 | 2.21 | Current stable version set | Regression baseline for current environment. |
| C2 | Ubuntu 24.04 | 2.22 | Current stable version set | Evaluate `ansible-core` upgrade alone. |
| C3 | Ubuntu 24.04 | 2.22 | Proposed collection upgrade | Isolate impact of upgrading collections. |
| C4 | Debian 12 | 2.22 | Proposed collection upgrade | Check distro differences alongside upgrades. |

Upgrading core and collections simultaneously obscures root causes. Include **control cells** holding one axis constant so upgrade risks stay separable. Incompatible versions must be deliberately marked `unsupported` rather than attempting installation and treating setup errors as role bugs.

### Python and OS Dependencies

Check dependencies outside Galaxy as well: target Python packages, database drivers, CLI tools, interpreters, and OpenSSL versions. When using `ansible.builtin.pip`, `package`, `apt`, or `dnf`, preparation steps may branch on `ansible_facts['os_family']`, while application outcomes must still satisfy the same verification contract.

Example OS-mapped package variable:

```yaml
---
package_by_family:
  Debian: cron
  RedHat: cronie
```

Tasks using such maps should verify the key exists and verify the service afterward. **Never claim Rocky Linux support merely because a `RedHat` variable entry exists** unless you have actually executed tests against a Rocky Linux managed node.

## 8. Preserving Comparable Evidence Across Matrix Cells

A good matrix report answers: **which tests ran, on which exact versions, against what scope, and which conditions passed?**

Information to archive:

| Information group | Examples | Why it matters |
|---|---|---|
| Source code | Git commit SHA | Proves the exact playbook/role revision tested. |
| Toolchain | `ansible --version`, Python, collection versions | Explains discrepancies caused by dependencies. |
| Managed host | Distro, release, Python, CPU architecture, connection | Confirms the actual environment of the cell. |
| Inventory/variables | Inventory name and non-sensitive input set | Documents the test's actual desired state. |
| Test results | Syntax, lint, converge, verify, idempotency | Pinpoints which testing layer failed. |
| Incidents | Failed/unreachable/skipped hosts, task name, failure condition | Prevents missing data from passing silently. |
| Artifacts | Secret-redacted logs, structured test reports | Supports review, comparison, and auditing. |

When using Ansible Vault, **never archive passwords, tokens, or plaintext from `--diff`/`debug`** into CI artifacts. Supply secrets only to cells that need them, add `no_log: true` on sensitive tasks, and restrict log access. Untrusted pull requests should never receive production credentials automatically.

### Status Table to Track

| Cell | Syntax | Converge | Verify | Idempotency | Verdict |
|---|---|---|---|---|---|
| M1 | PASS | PASS | PASS | PASS | Supported under tested conditions. |
| M2 | PASS | PASS | FAIL | — | Behavioral failure; investigate. |
| M3 | PASS | UNREACHABLE | — | — | Not verified; cannot mark pass. |
| M4 | PASS | PASS | PASS | FAIL | Shows repeated changes. |

This is an **example classification table**, not live test output. A dash (`—`) means not run or no result—never a pass.

**Distinguish environment failures from product bugs:** CI runners losing registry access, lacking VM permissions, or missing credentials are test-infrastructure errors; tasks failing on a supported OS are potential regressions. Do not alter role logic before diagnosing root cause, yet never wave away environment errors to claim OS support either.

## 9. Optimizing Runtime Without Sacrificing Reliability

Matrices grow quickly with every axis. A sustainable cadence for DevOps teams:

1. **On every pull request:** syntax, lint, small unit/verify checks, and a representative matrix of supported OS/core pairs.
2. **Nightly or scheduled:** broader matrix adding extra distros, Python builds, initial states, and candidate collection upgrades.
3. **Pre-release:** full matrix across all committed supported combinations, including upgrades from prior versions, idempotency, failure paths, and rollbacks where relevant.
4. **On incidents:** add a reproducing matrix cell and keep it as a permanent regression test.

Speed up runs with dependency caching and controlled pre-built images, but **never share mutable state across cells**—collections, packages, and test files can contaminate neighboring runs. Key caches on OS, Python, Ansible, and lockfiles, refreshing them whenever security updates land.

### Canarying a New Dependency

When upgrading `ansible-core` or a collection, run a "current baseline" cell alongside a "candidate" cell. Execute identical deploy/verify steps and test data on both; if candidate fails while baseline passes, isolating the breaking change is straightforward. Afterward, promote the candidate to staging before declaring official support.

Every dependency bump requires reviewing porting guides, deprecation notices, argspec changes, and module/collection behavior changes. A passing matrix cell certifies only the **exact versions executed**, not future releases on that branch.

## 10. Negative Tests and Boundary Inputs

Version matrices cover only the **environment axis**; you must also test input states and failure paths. Within a given OS/core cell, test:

- Machine **lacking** the managed resource: does the role create it properly?
- Machine **already compliant**: do subsequent runs avoid unexpected changes?
- Machine **manually edited**: does the playbook detect and reconverge cleanly?
- **Insufficient privileges**: does it fail clearly without partial corruption?
- **Wrong types or missing inputs**: does `assert` block execution before mutating state?
- **Missing or incompatible dependencies**: does the job fail clearly rather than falsely passing?
- **Unreachable network devices or external systems**: are `unreachable`/timeouts caught and scoped?

Not every cell needs full fault injection. Target high-risk scenarios on disposable environments. For roles involving database migrations, network devices, or firewalls, design dedicated rollback and recovery tests.

## 11. Common Mistakes When Designing a Matrix

| Mistake | Consequence | Fix |
|---|---|---|
| Changing matrix labels while every job uses the same Docker image. | Report claims multi-OS coverage while testing only one OS. | Verify actual facts and images/hosts in every cell. |
| Testing Python 3.12 against a core requiring 3.13+. | Tooling install failure obscures role quality. | Check support matrices and include only valid combinations. |
| Testing on an Ubuntu runner and claiming Debian target support. | Zero real evidence on Debian. | Run against actual Debian VMs/containers with separate inventory. |
| Installing `latest` collections in every cell. | Results drift over time and resist reproduction. | Pin versions and record source metadata. |
| Letting parallel cells write to `~/.ansible/collections` on self-hosted runners. | Race conditions and cross-job dependency corruption. | Isolate venvs, collection paths, or instances per cell. |
| Running only `--syntax-check`. | Misses runtime, permissions, packages, and service behavior. | Add converge, verify, and idempotency checks. |
| Checking only `ansible-playbook` exit code. | Can exit 0 while mutating on pass 2 or failing postconditions. | Compare actual state, changed counts, and postconditions. |
| Counting `skipped`/`unreachable` cells as passing. | Overstates actual test coverage. | Record `NOT RUN`/`BLOCKED` and fix test infrastructure. |
| Using containers to certify all systemd/kernel features. | False positives or unrepresentative tests. | Pick VMs/lab machines matching operational requirements. |
| Passing production secrets to untrusted PR jobs. | Credential exposure and production risk. | Use test credentials, isolated environments, and least privilege. |

## 12. Test Matrix Acceptance Checklist

- [ ] Target OSes, Python versions, `ansible-core`, roles/collections, and committed support scope are documented.
- [ ] **Control node** and **managed node** OSes are clearly distinguished in every cell.
- [ ] Chosen combinations align with official component compatibility matrices.
- [ ] Matrix covers current baseline, upgrade candidates, and distros prone to differences.
- [ ] Dependency sources and versions are recorded; cells run in isolated environments.
- [ ] Each cell asserts actual OS/Ansible identity rather than trusting CI labels alone.
- [ ] Identical configuration requirements are tested via deploy, verify, and idempotency checks.
- [ ] `failed`, `unreachable`, `skipped`, and unexecuted tests are explicitly logged.
- [ ] Real Debian/RHEL/Windows/network OS tests are planned wherever support is claimed.
- [ ] CI archives comparable logs and metadata without decrypted secrets.
- [ ] Cadence balances fast PR runs, broader scheduled runs, and full pre-release runs.
- [ ] Compatibility bugs become regression tests to prevent recurrence.

A test matrix gives operations teams evidence to answer: "**Which operating systems and dependency versions does this Ansible automation actually work on?**" A strong matrix is grounded in real support contracts, distinguishes control from managed nodes, observes post-run state, and records tested conditions—enabling safer upgrades and consistent multi-host rollouts with compatibility risks caught early.

### Official Documentation and References

- [Ansible — Release and maintenance, Python and version support matrix](https://docs.ansible.com/projects/ansible/latest/reference_appendices/release_and_maintenance.html)
- [Ansible — Porting guides when upgrading ansible-core](https://docs.ansible.com/projects/ansible/latest/porting_guides/porting_guides.html)
- [Ansible — Testing collections with ansible-test](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_collections_testing.html)
- [Ansible — Installing collections and requirements.yml](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html)
- [Molecule — Testing framework and CI](https://docs.ansible.com/projects/molecule/ci/)
- [GitHub Actions — Running variations of jobs in a workflow](https://docs.github.com/en/actions/using-jobs/using-a-matrix-for-your-jobs)
- [Ansible — ansible.builtin.assert](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html)
- [Ansible — ansible.builtin.slurp](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/slurp_module.html)
