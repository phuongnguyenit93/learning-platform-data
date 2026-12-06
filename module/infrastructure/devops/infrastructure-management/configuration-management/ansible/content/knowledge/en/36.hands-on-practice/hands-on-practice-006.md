# Proving Idempotence and Detecting Configuration Drift

## 1. Objectives of This Hands-On Exercise

In Ansible configuration management, a good playbook does not merely succeed once. Once a system is in its desired state, **re-running the same playbook with identical inputs must not create further changes**. At the same time, if someone edits configuration outside the Ansible workflow, operations teams must **detect configuration drift**, assess its impact, and restore the system to the approved state once authorized.

For example, a playbook deploys `/etc/ansible-idempotence-lab/catalog.conf` with `log_level=info`. The first run creates the file; the second run must leave it untouched. If someone alters the file to `log_level=debug`, the next check must report **non-compliance** without modifying the system. Running the convergence playbook afterward restores `log_level=info`.

This lesson belongs to the **Hands-on Practice** chapter of module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. It integrates inventory, SSH connectivity, playbooks, `file`/`template` modules, Jinja2 variables, role organization, secret handling with Vault, and consistent multi-host Linux operations.

After completing this exercise, you will be able to:

1. Distinguish **idempotence**, **drift detection**, and **drift remediation**.
2. Write an Ansible role with a clear target state, deterministic inputs, and declarative modules.
3. Prove via a **real second run** that tasks report no additional `changed` states.
4. Use `check_mode`/`diff_mode` and assertions to detect drift **without automatically altering configuration**.
5. Verify file content and metadata independently rather than trusting only the `changed` flag.
6. Intentionally introduce two kinds of drift in a lab, verify detection, remediate, and re-test.
7. Design periodic/CI verification workflows and handle false positives and false negatives.

> **Safety boundary:** All examples write into `/etc/ansible-idempotence-lab/` on **authorized non-production Linux lab VMs/containers**. Never run drift-inducing playbooks against live production machines. IP addresses in this document belong to documentation ranges and must be replaced with your lab hosts.

## 2. Three Concepts Not to Conflate

| Concept | Question Answered | Expected Indicator | Modifies System? |
| --- | --- | --- | --- |
| **Idempotence** | Does repeating the same declaration on a compliant state keep changing things? | Initial convergence run may report `changed`; subsequent run reports `changed=0` with unchanged state | First run possibly yes; second run should not |
| **Drift detection** | Does current reality differ from the approved desired state? | Audit predicts differences and exits non-compliant | **No** when using an appropriate check method |
| **Drift remediation** | Can drifted reality be returned to the approved state? | Playbook fixes only drifted values, then audit PASSES | **Yes**, requiring proper authorization/change policy |

Conceptually, let `D` be the desired state, `S` the observed state, and `T(S, D)` the outcome of one Ansible convergence pass. When inputs and environment remain constant, idempotence means:

\[
T(T(S,D),D)=T(S,D)
\]

For an already-converged resource, a subsequent run should not alter system state. However, `changed: false` reported by Ansible is **information returned by a module**, not a mathematical proof of zero side effects. A `command` task marked `changed_when: false` can still modify data. Therefore, this exercise combines:

- **Orchestration evidence:** the second run reports no changes.
- **State evidence:** file content, permissions, and file type are read back from the host.
- **Detection evidence:** after intentional drift, audit detects it and fails without auto-fixing.
- **Remediation evidence:** re-running the role restores the standard value and audit returns to PASS.

### Changing the Desired State Is Not Necessarily Drift

If an administrator updates a variable in Git from `log_level: info` to `log_level: warning` via an approved change request, the next run reporting `changed: true` is **correct behavior**, not broken idempotence. Drift occurs when **actual state differs from the current desired state**; distinguishing intentional changes from out-of-band changes requires knowing which commit, inventory, variables, and runtime version constitute the source of truth.

## 3. Lab Lifecycle Diagram

```mermaid
flowchart TD
    A["Pin inventory + vars + role template"] --> B["Run 1: site.yml converges"]
    B --> C["Run 2: site.yml and assert-repeat.yml"]
    C --> D{"Any task changed?"}
    D -- Yes --> X["Investigate repeatability"]
    D -- No --> E["audit.yml + verify-state.yml PASS"]
    E --> F["drift.yml: alter 1 lab host out-of-band"]
    F --> G["audit.yml --check/diff"]
    G --> H{"Drift detected?"}
    H -- No --> Y["Review audit coverage"]
    H -- Yes --> I["Assess cause + approve remediation"]
    I --> J["site.yml --limit lab-01"]
    J --> K["audit and independent checks PASS"]
```

**Important:** The arrow from drift detection to remediation is an **operational decision**, not a default automatic action. In production this may require opening a ticket, approval, health checks, and rollback readiness before fixing.

## 4. Environment and Safety Conditions

The lab uses two hypothetical Linux hosts managed over SSH:

| Host | Documentation IP | Role | Test Scope |
| --- | --- | --- | --- |
| `lab-01` | `192.0.2.11` | Test Linux VM | Authorized for intentional drift and remediation |
| `lab-02` | `192.0.2.12` | Test Linux VM | Control host, not modified out-of-band |

Prerequisites:

- One **control node** with compatible `ansible-core`, SSH reachability to both VMs, and verified host keys.
- An `automation` account on the VMs with policy-compliant `become` rights. The example writes under `/etc`, so appropriate privileges are needed.
- An editable lab repository; never use production credentials or the organization's full inventory.
- No real service depends on `/etc/ansible-idempotence-lab`; the name `catalog` is purely illustrative.
- Consistent inputs: identical playbook, role, inventory, variables, and Ansible/collection versions across measurements.

No web application or HTTP port needs to be opened to practice this configuration file workflow. The lesson deliberately separates **file convergence** from **restart/availability** so evidence remains straightforward and verifiable.

### Accounts and Secrets

Use lab SSH keys or an SSH agent. If `become` requires a password, supply it via a secure mechanism such as `--ask-become-pass` or Controller/CI credential injection. **Never** store plaintext `ansible_password` or `ansible_become_password` in Git.

Ansible Vault can encrypt sensitive inventory variables, though this lab **needs no secrets to prove idempotence**. Avoid putting secrets into drift-test files, because `--diff` can display plaintext configuration differences in logs.

## 5. Practice Project Structure

So all playbooks share the **same role as the single source of desired state**, organize as follows:

```text
ansible-idempotence-lab/
├── ansible.cfg
├── inventories/
│   └── lab/
│       ├── hosts.yml
│       └── group_vars/
│           └── lab_linux.yml
├── roles/
│   └── catalog_lab/
│       ├── tasks/
│       │   └── main.yml
│       └── templates/
│           └── catalog.conf.j2
├── site.yml
├── assert-repeat.yml
├── audit.yml
├── verify-state.yml
└── drift.yml
```

These files are **files the learner creates in the lab project**, not edits to other module files. In real workflows, track the project in Git, review template and group-var changes, and pin the Ansible runtime in an Execution Environment if your team uses CI/AWX.

## 6. Inventory and Desired-State Variables

### 6.1. Inventory Scoped Strictly to the Lab

`inventories/lab/hosts.yml`:

```yaml
---
all:
  children:
    lab_linux:
      hosts:
        lab-01:
          ansible_host: 192.0.2.11
        lab-02:
          ansible_host: 192.0.2.12
```

Replace the IPs with Linux VMs you are **authorized to manage**. Before each execution, verify the host list and use `--limit` when needed. Never run drift-inducing operations against a default inventory on a shared management host.

### 6.2. Ansible Configuration

`ansible.cfg`:

```ini
[defaults]
inventory = inventories/lab/hosts.yml
host_key_checking = True
interpreter_python = auto
```

Keep host key verification enabled to avoid sending credentials to untrusted hosts. When running inside an execution environment, verify the effective `ansible.cfg` and inventory path **inside the container**.

### 6.3. Stable Group Vars Without Timestamps or Randomness

`inventories/lab/group_vars/lab_linux.yml`:

```yaml
---
app_environment: lab
app_log_level: info
app_port: 8080
app_feature_enabled: false
ansible_user: automation
```

This defines the **desired state**. Never put expressions like `lookup('pipe', 'date ...')`, `now()`, or `random` values into configuration content unless an update on every run is genuinely required. Dynamically changing values cause `template` to see different content and report `changed` even when business requirements never changed.

### 6.4. Deterministic Template

`roles/catalog_lab/templates/catalog.conf.j2`:

```jinja2
# Managed by Ansible; do not edit manually.
environment={{ app_environment }}
log_level={{ app_log_level }}
port={{ app_port | int }}
feature_enabled={{ 'true' if app_feature_enabled | bool else 'false' }}
```

With the variables above, the file created on the host contains:

```ini
# Managed by Ansible; do not edit manually.
environment=lab
log_level=info
port=8080
feature_enabled=false
```

Each line has deterministic inputs. Values such as port are explicitly cast; boolean flags render as lowercase `true`/`false` strings matching the lab format. This file holds no credentials.

## 7. Role Standardizing Directory and File

`roles/catalog_lab/tasks/main.yml`:

```yaml
---
- name: Ensure configuration directory exists with standard permissions
  ansible.builtin.file:
    path: /etc/ansible-idempotence-lab
    state: directory
    owner: root
    group: root
    mode: "0755"
  register: catalog_dir_result

- name: Ensure configuration file matches approved template
  ansible.builtin.template:
    src: catalog.conf.j2
    dest: /etc/ansible-idempotence-lab/catalog.conf
    owner: root
    group: root
    mode: "0644"
  register: catalog_config_result
```

Both modules declare **desired target state**, rather than issuing "recreate file every time" commands. `file` checks existence, owner, group, and mode; `template` compares rendered content and metadata, updating only when needed.

Key details:

- `state: directory` ensures the directory exists without recreating it when already compliant.
- `mode: "0755"` and `mode: "0644"` are quoted strings to avoid inconsistent octal parsing across YAML parsers.
- `src: catalog.conf.j2` resolves automatically inside the role's `templates/` directory.
- `register` captures `changed` results for verification playbooks; the variables stay in host context for the play.
- No `shell: echo ... > /etc/...` is used, as ad-hoc shell commands lack clear state checks, fail to simulate in check mode, and make idempotence fragile.

**Lab limitation:** file mode `0644` is appropriate because sample data is non-sensitive. If a file holds passwords or tokens, choose a stricter mode, consider Vault/secret manager, and disable diff display for secret content.

## 8. First Convergence Playbook

`site.yml`:

```yaml
---
- name: Bring lab configuration to desired state
  hosts: lab_linux
  become: true
  gather_facts: false
  strategy: linear
  serial: 1
  roles:
    - catalog_lab
```

`serial: 1` helps learners observe one host at a time and limits blast radius. It is **not a requirement for a role to be idempotent**. Play concurrency does not change the desired state definition, though it can impact performance and shared services.

### 8.1. Preflight

Run from the `ansible-idempotence-lab/` root:

```bash
ansible --version
ansible-inventory -i inventories/lab/hosts.yml --graph
ansible-playbook -i inventories/lab/hosts.yml site.yml --list-hosts
ansible-playbook -i inventories/lab/hosts.yml site.yml --syntax-check

# If VMs have Python and support the ping module:
ansible -i inventories/lab/hosts.yml lab_linux -m ansible.builtin.ping
```

`ansible.builtin.ping` tests Ansible's ability to execute a Python module over the connection, **not ICMP ping**. `--syntax-check` validates playbook syntax, not credentials, target paths, or `become` rights. If a VM lacks Python or access, fix the lab prerequisites first.

If the lab account requires typing a sudo password rather than using an approved credential injection mechanism, operators can append `--ask-become-pass`; never embed plaintext passwords in example commands.

### 8.2. First Run: Establish Standard State

```bash
ansible-playbook -i inventories/lab/hosts.yml site.yml
```

On clean VMs lacking the directory and file, expect **two changed tasks per host**:

```text
TASK [catalog_lab : Ensure configuration directory exists ...]
changed: [lab-01]

TASK [catalog_lab : Ensure configuration file matches approved template ...]
changed: [lab-01]

PLAY RECAP
lab-01 : ok=2 changed=2 unreachable=0 failed=0
lab-02 : ok=2 changed=2 unreachable=0 failed=0
```

This is **illustrative output**, not output captured from a live machine. If a VM already had the directory or file, `changed` may be lower. Any `failed` or `unreachable` means convergence is not proven.

### 8.3. Second Run: Prove Zero Changes

Immediately after the first successful run, **without editing Git, inventory, vars, Python, or VMs**, run again:

```bash
ansible-playbook -i inventories/lab/hosts.yml site.yml
```

Expected output:

```text
PLAY RECAP
lab-01 : ok=2 changed=0 unreachable=0 failed=0
lab-02 : ok=2 changed=0 unreachable=0 failed=0
```

This provides observational evidence that modules report no changes when state and inputs match. **Do not stop here**: also verify content/permissions independently and confirm drift detection works. `changed=0` can also occur if a task is `skipped` due to a wrong conditional or if someone deliberately sets `changed_when: false` on a mutating task.

## 9. A Third Check: Assertion on the Repeat Run

Instead of reading `PLAY RECAP` only by eye, create `assert-repeat.yml` to execute a **real repeat run** of the role and fail if the role updates anything:

```yaml
---
- name: Prove role makes no changes when state is already compliant
  hosts: lab_linux
  become: true
  gather_facts: false
  serial: 1
  roles:
    - catalog_lab
  tasks:
    - name: Assert neither directory nor file needed changes
      ansible.builtin.assert:
        that:
          - not catalog_dir_result.changed
          - not catalog_config_result.changed
        success_msg: "Idempotence PASS: zero changes across both resources"
        fail_msg: "Idempotence FAIL: a resource was modified again"
```

Command:

```bash
# Run only after site.yml has succeeded at least once.
ansible-playbook -i inventories/lab/hosts.yml assert-repeat.yml
```

When state is already compliant, the role runs again and both `catalog_dir_result.changed` and `catalog_config_result.changed` evaluate to `false`. The `assert` task passes, acting as an **automated idempotence gate**.

**Difference from audit:** if the target has drifted, `assert-repeat.yml` will **remediate the drift first**, and then fail the assertion because `changed` occurred. Therefore **never use this playbook as a non-mutating drift detector**. To detect without altering state, use `audit.yml` in the next section.

## 10. Non-Writing Drift Audit

One way to reuse the single source of truth is to **import the same role in check mode**, record whether any task predicts changes, and use an assertion to determine PASS/FAIL. In this lab the role uses only `file` and `template`, both of which support check mode.

`audit.yml`:

```yaml
---
- name: Compare reality against desired state without modifying
  hosts: lab_linux
  become: true
  gather_facts: false
  serial: 1
  tasks:
    - name: Check parent configuration directory exists
      ansible.builtin.stat:
        path: /etc/ansible-idempotence-lab
      register: audit_directory

    - name: Do not continue rendering if parent directory was deleted
      ansible.builtin.assert:
        that:
          - audit_directory.stat.isdir | default(false)
        fail_msg: "Drift: configuration directory no longer exists"

    - name: Compare using the same role in check mode
      ansible.builtin.import_role:
        name: catalog_lab
      check_mode: true
      diff: true

    - name: Report non-compliance if any resource drifted
      ansible.builtin.assert:
        that:
          - not catalog_dir_result.changed
          - not catalog_config_result.changed
        success_msg: "Audit PASS: content and metadata match standard"
        fail_msg: >-
          Audit FAIL: drift detected in directory or catalog.conf;
          inspect diff and obtain approval before remediation
```

In `audit.yml`, setting `check_mode: true` on `import_role` applies to the imported tasks. They **predict** changes without writing files. `diff: true` displays differences provided by `template`/`file`; use it only with **non-sensitive lab files**.

Checking `stat` and `assert` before importing makes errors clear if the parent directory was removed. Without that check, `template` predicting a file under a directory not actually created in check mode can trigger confusing errors.

Run audit on a compliant system:

```bash
ansible-playbook -i inventories/lab/hosts.yml audit.yml --diff
```

Expected: `Audit PASS`, `catalog_dir_result.changed=false`, and `catalog_config_result.changed=false`. When drift exists, `file`/`template` tasks show predicted `changed` and `assert` exits the play with failure. **`changed` in check mode does not mean any file was actually written**.

### Warning About Check Mode

`check_mode` is not a universal sandbox for every module or role. Some modules have partial or no check-mode support, tasks may be skipped, external APIs may return inaccurate simulations, and misused `command`/`shell` tasks can still cause side effects if forced to run. Before applying this audit pattern to another role, verify **each module's check-mode behavior** and never force mutating commands to bypass check mode inside an audit.

If a role creates a parent resource and immediately consumes it in the same `--check` run, the audit may fail because the parent was never created. The sample handles this by requiring the baseline to exist and verifying the directory first.

## 11. Direct State Readback: An Independent Verification Check

A role reporting `changed=false` could still violate business rules if the template itself has a bug. To avoid relying solely on the role's comparison logic, inspect the **actual host file** using `ansible.builtin.stat` and `ansible.builtin.slurp`.

`verify-state.yml`:

```yaml
---
- name: Verify actual file data and permissions on lab VMs
  hosts: lab_linux
  become: true
  gather_facts: false
  tasks:
    - name: Read file metadata and SHA-256 checksum
      ansible.builtin.stat:
        path: /etc/ansible-idempotence-lab/catalog.conf
        checksum_algorithm: sha256
      register: observed_file

    - name: Confirm regular file with expected owner and mode
      ansible.builtin.assert:
        that:
          - observed_file.stat.isreg | default(false)
          - observed_file.stat.pw_name == 'root'
          - observed_file.stat.gr_name == 'root'
          - observed_file.stat.mode == '0644'

    - name: Read actual file contents from host
      ansible.builtin.slurp:
        src: /etc/ansible-idempotence-lab/catalog.conf
      register: observed_content
      no_log: true

    - name: Verify key business configuration lines
      ansible.builtin.assert:
        that:
          - "'environment=lab' in (observed_content.content | b64decode).splitlines()"
          - "'log_level=info' in (observed_content.content | b64decode).splitlines()"
          - "'port=8080' in (observed_content.content | b64decode).splitlines()"
          - "'feature_enabled=false' in (observed_content.content | b64decode).splitlines()"
        success_msg: "Business state and permissions PASS"
        fail_msg: "Actual configuration values do not meet requirements"
      no_log: true

    - name: Print verification digest only, without file contents
      ansible.builtin.debug:
        msg: >-
          host={{ inventory_hostname }}
          file_sha256={{ observed_file.stat.checksum }}
          permissions={{ observed_file.stat.mode }}
```

This is a **read-only state check**: `stat` does not modify metadata, and `slurp` reads contents encoded in Base64. Even though lab data is non-sensitive, `no_log: true` on the read and comparison tasks illustrates avoiding pushing entire config files into logs.

The line assertions verify **key lines**, not the absence of extra stray lines. `audit.yml` compares the entire file against the rendered template, while `verify-state.yml` independently checks key requirements and metadata. Using both reduces blind spots.

### What Does a Checksum Prove — and Not Prove?

`observed_file.stat.checksum` is a fingerprint of file bytes, useful for before/after comparisons. If the checksum shifts between checks while the desired template has not changed, the content was modified. However, a checksum **does not measure** owner/mode or identify who changed it; combine `stat` metadata, template diffs, and audit logs.

Run:

```bash
ansible-playbook -i inventories/lab/hosts.yml verify-state.yml
```

## 12. Intentionally Create Content Drift on One Lab Host

After completing the second run and seeing `audit.yml` PASS, simulate an out-of-band edit. Do not edit Git source; instead modify the **target file on just one lab VM**.

`drift.yml`:

```yaml
---
- name: Intentionally create content drift on a single lab VM
  hosts: lab-01
  become: true
  gather_facts: false
  tasks:
    - name: Alter log_level outside desired state
      ansible.builtin.lineinfile:
        path: /etc/ansible-idempotence-lab/catalog.conf
        regexp: '^log_level='
        line: log_level=debug
        create: false
```

Here `lineinfile` is **not how desired state is deployed**; it simulates an out-of-band edit switching `info` to `debug`. It targets **`lab-01`**, leaving `lab-02` untouched.

### 12.1. Introduce Controlled Drift

```bash
# Always preview host scope first.
ansible-playbook -i inventories/lab/hosts.yml drift.yml --list-hosts

# Target only the specified lab host.
ansible-playbook -i inventories/lab/hosts.yml drift.yml
```

Desired state remains `app_log_level: info` in `group_vars`, while `lab-01` now has `log_level=debug`. On `lab-02` the file still has `log_level=info`. This is genuine **content drift** against the current desired state.

### 12.2. Detect Without Modifying

```bash
# Audit only the drifted host.
ansible-playbook -i inventories/lab/hosts.yml \
  audit.yml --limit lab-01 --diff

# Independent business content check, also read-only.
ansible-playbook -i inventories/lab/hosts.yml \
  verify-state.yml --limit lab-01
```

Expectations:

- The `file` task in the audit role reports no directory change needed.
- The `template` task in check mode **predicts a change** and `--diff` shows `log_level=debug` → `log_level=info`.
- The final assertion in `audit.yml` reports **FAIL**; `ansible-playbook` exits non-zero.
- `verify-state.yml` fails because the actual file lacks `log_level=info`.
- **Crucially:** after the audit, the file on `lab-01` **still contains `debug`** because no remediation ran.

If the audit passes while the file still has `debug`, investigate immediately: wrong inventory/host, wrong role/template, skipped task, unsupported check mode, or an unexpected change in variable sources.

### 12.3. Remediate Back to Standard After Confirming Root Cause

```bash
# This command MODIFIES the system: run only after authorization.
ansible-playbook -i inventories/lab/hosts.yml \
  site.yml --limit lab-01

# Prove return to standard state.
ansible-playbook -i inventories/lab/hosts.yml \
  audit.yml --limit lab-01 --diff
ansible-playbook -i inventories/lab/hosts.yml \
  verify-state.yml --limit lab-01
ansible-playbook -i inventories/lab/hosts.yml \
  assert-repeat.yml --limit lab-01
```

The first `site.yml` run after drift is **expected to report `changed=1` on the template task** on `lab-01`, as intentional remediation. Subsequent audit and verification runs must PASS, and `assert-repeat.yml` reports zero changes.

## 13. Create Metadata Drift and Detect Permission Deviations

Drift is not only file content. A file can contain exact lines yet have mode `0600` instead of `0644`, wrong ownership, or be replaced by a symlink. That is why the role explicitly declares `owner`, `group`, and `mode`.

### 13.1. Intentionally Change File Permissions in the Lab

No extra playbook is needed; use an ad-hoc module on `lab-01`:

```bash
# MODIFIES file mode on lab-01; never run against production.
ansible -i inventories/lab/hosts.yml lab-01 \
  -b -m ansible.builtin.file \
  -a 'path=/etc/ansible-idempotence-lab/catalog.conf mode=0600'
```

Now file content is still accurate, while `mode` metadata drifted. Run:

```bash
ansible-playbook -i inventories/lab/hosts.yml audit.yml \
  --limit lab-01 --diff

ansible-playbook -i inventories/lab/hosts.yml verify-state.yml \
  --limit lab-01
```

`audit.yml` reports that `template` needs to fix metadata even though Jinja2 content did not change; `verify-state.yml` fails at `observed_file.stat.mode == '0644'`. The file remains `0600` after the audit.

Remediate:

```bash
ansible-playbook -i inventories/lab/hosts.yml site.yml \
  --limit lab-01
ansible-playbook -i inventories/lab/hosts.yml audit.yml \
  --limit lab-01
```

**Note on severity:** Mode `0600` instead of `0644` in this example violates the declared baseline; for files holding secrets, `0600` is the safer permission. Never blindly "loosen permissions to match a template" when security policy or actual data requires stricter access. Design the desired state properly before broad rollout.

### 13.2. What If a Role Does Not Declare Metadata?

If `template` sets only `dest` and `src` without `mode`, `owner`, and `group`, the module may leave those attributes unmanaged. Permission drift can then **go undetected** because no baseline standard exists for comparison.

This is the difference between **"a playbook runs without reporting changes"** and **"state is thoroughly managed."** Define policy for all important attributes, not just repeatable execution.

## 14. Content Drift, Declarative Changes, and Out-of-Band Edits

| Scenario | Is It Drift? | Appropriate Action |
| --- | --- | --- |
| Admin changes `app_log_level` from `info` to `warning` in Git via approved PR | **Not necessarily**; desired state changed | Roll out per change plan, verify, and record version |
| Someone SSHes in and edits a role-managed file to `debug` without updating Git | **Yes** | Audit, find cause, consider remediation |
| Another tool is allowed to manage the same file and edits it hourly | Depends on ownership boundary; risks **management contention** | Clarify file/field ownership; avoid warring automation loops |
| Template uses `now()` generating a `generated_at` line on every run | Change from **non-deterministic input**, causing constant `changed` | Remove dynamic data or update only on business triggers |
| A `shell` task edits a file and sets `changed_when: false` | **Misleading** state reporting | Replace with declarative module or independent verification |
| Task skipped due to wrong `when`; recap shows `changed=0` | Does not prove desired state | Inspect skipped counts and conditions; run audit/readback |
| Inventory points to wrong host while audit PASSES | Does not prove target host complies | Verify inventory, host IDs, `--list-hosts`, and connectivity |
| Cloud/controller adds computed fields to a resource | May be valid controller-owned update | Define field ownership, pick right module/state, avoid fighting it |

### Single Source of Truth per Attribute

In this lab, role `catalog_lab` owns **both the full contents** of `catalog.conf` and its metadata. Avoid letting another tool patch lines inside that same file without coordination. In real infrastructure, delineate boundaries: Ansible manages packages and service files while the app manages dynamic runtime state; Kubernetes controllers manage `status`; cloud providers manage computed fields.

If two systems push conflicting values, audits constantly report drift and remediation repeats endlessly. That indicates **conflicting desired states**, not something to fix by scheduling Ansible more frequently.

## 15. Check Mode, Diff Mode, and Proof Limitations

### 15.1. `--check` vs Real Execution

`ansible-playbook --check` asks supporting modules to predict what would change without applying changes. It is useful to:

- Preview a planned change.
- Detect whether current files/metadata differ from templates.
- Assist CI review prior to real deployment.

However:

- Modules vary across full, partial, or zero check-mode support.
- Some workflows require resources created by earlier tasks, causing check mode to stall without real prior state.
- External APIs may not return accurate dry-run data, or module predictions may differ from actual execution.
- `--check` never replaces a **real second run** to prove stable convergence.

`audit.yml` sets `check_mode: true` directly on `import_role` so operators do not accidentally omit `--check` when running an audit; this design works **for the two tested modules in this lesson**, not as magic making arbitrary roles read-only.

### 15.2. `--diff` Can Expose Sensitive Data

`--diff` can display removed/added lines and file content. Never enable it by default on files containing passwords, tokens, private keys, keytabs, or PII. For sensitive tasks:

```yaml
- name: Apply sensitive config without exposing diff
  ansible.builtin.template:
    src: secret.conf.j2
    dest: /etc/example/secret.conf
    owner: root
    group: root
    mode: "0600"
  diff: false
  no_log: true
```

`secret.conf.j2` and `/etc/example/secret.conf` illustrate another system and **are not part of the current lab**. `no_log: true` reduces leakage in task output, though it cannot protect secrets from malicious code running on the controller.

When reporting drift on secret files, rely on compliance/metadata status, controlled digests, or a secret manager without printing plaintext to CI logs. Note: hashes of low-entropy secrets can still leak via guessing attacks, so do not publish secret checksums casually.

### 15.3. Causes of False Positives

- Templates emitting current date/time/timestamps/random values each run.
- Tasks using `force`, `update`, or parameters that rewrite resources unconditionally.
- Unstable whitespace, ordering, or line endings.
- A daemon rewriting an Ansible-managed file on every restart.
- Interpreter, module, or collection version shifts between runs.
- Multiple controllers managing one resource with conflicting desired states.

### 15.4. Causes of False Negatives

- Module reports `changed=false` despite executing mutating side effects.
- Role manages too few attributes, ignoring owner/mode, service health, or key API fields.
- A task is `skipped`, failing to check the expected resource.
- Audit targets the wrong host, namespace, account, or region.
- `check_mode` is unsupported or skips critical tasks.
- Checks look only at file hashes while missing permissions, symlinks, or service health.

Thus a **meaningful PASS requires right target, right source of truth, and right verification criteria**, not merely a recap number.

## 16. Idempotence with Handlers, Services, and Multiple Hosts

The example role does not restart services, keeping state isolation simple. In practice, `template` often uses `notify` to trigger handlers when config changes:

```yaml
- name: Update web configuration
  ansible.builtin.template:
    src: web.conf.j2
    dest: /etc/example-web/web.conf
    mode: "0644"
  notify: Restart web service

handlers:
  - name: Restart web service
    ansible.builtin.service:
      name: example-web
      state: restarted
```

This is a **conceptual snippet**, not a runnable playbook unless `example-web` service/files exist. If `template` reports no change, the handler is **not** triggered by that task. If a task always reports `changed`, the service restarts every run, disrupting users even when configuration never changed.

When applying across multiple hosts:

1. Select inventory and `--limit` carefully.
2. For availability-impacting updates, use `serial` sized to capacity.
3. Place health checks after handlers execute, using `meta: flush_handlers` if needed.
4. Distinguish **file idempotence** from **service stability**: an unchanged file does not prove HTTP readiness or backend capacity.
5. Ensure cluster-wide one-shot tasks, like database migrations, do not repeat **once per batch** when combining `run_once` with `serial`.

A role passing on two lab VMs does not prove every API, filesystem, package manager, or OS version in production is idempotent. Before production rollout, ensure staging tests, monitoring, and rollback plans are in place.

## 17. Integrating Checks into CI/CD and Operations Schedules

### 17.1. Separate Code Checks from State Checks

| Stage | Tool / Action | Connects to Target? | Modifies Target? |
| --- | --- | --- | --- |
| Untrusted pull request | `ansible-lint`, `--syntax-check` with test data | Not necessarily | No |
| Approved staging | Initial `site.yml` convergence | Yes | Potentially yes |
| Staging idempotence check | `assert-repeat.yml` | Yes | Potentially yes if drift found — and will FAIL |
| Scheduled audit | `audit.yml` using check mode | Yes | No within modules of this lesson |
| Independent verification | `verify-state.yml` | Yes | No |
| Approved drift remediation | `site.yml --limit ...` | Yes | Yes |

Never run **staging convergence** automatically on PRs from untrusted forks, because modified playbooks, templates, or plugins can execute arbitrary code on the controller or managed hosts. Grant SSH/Vault credentials only to reviewed code within appropriate permission bounds.

### 17.2. Manual Script Equivalent to a Staging CI Gate

The commands below illustrate a **workflow sequence**, not a pre-created repository script:

```bash
# 1. Verify source and scope.
ansible-playbook -i inventories/lab/hosts.yml site.yml --syntax-check
ansible-playbook -i inventories/lab/hosts.yml site.yml --list-hosts

# 2. Converge per approved change.
ansible-playbook -i inventories/lab/hosts.yml site.yml

# 3. Real subsequent run failing if anything still changes.
ansible-playbook -i inventories/lab/hosts.yml assert-repeat.yml

# 4. Non-writing audit and independent state check.
ansible-playbook -i inventories/lab/hosts.yml audit.yml
ansible-playbook -i inventories/lab/hosts.yml verify-state.yml
```

In real CI, jobs must **halt if any command returns an error** rather than continuing and marking the pipeline green. If splitting commands across CI steps, enforce fail-fast behavior. Demo commands do not provision credentials; ensure runners receive proper inventory, SSH identity, and `become` permissions only after approval.

### 17.3. Scheduled Audits Do Not Mean Blind Auto-Remediation

An automation controller can schedule `audit.yml` daily or after events. When an audit fails:

- Alert with host, desired-state commit, drift type, and timestamp.
- Identify cause: manual edit, package update, external agent, prior Ansible job, variable edit, or permission change.
- Classify severity: drift on secret files, firewall policies, or routing configs outweighs a comment difference.
- Remediate with approval, in small batches if services are impacted.
- Re-verify via audit, independent state checks, and health monitoring.

Keeping scheduled checks "audit-only" catches issues early without creating infinite change wars when multiple systems touch a resource.

## 18. Troubleshooting: When Results Defy Expectations

| Symptom | Possible Cause | How to Verify / Fix |
| --- | --- | --- |
| Second run still shows `changed=1` on `template` | Template uses dynamic values, changing metadata, unstable line endings, or another agent edits the file | Inspect diff in lab, identify dynamic input or editing process |
| `file` task flips mode every run | Permissions changed by another daemon/user or conflicting roles specify different modes | `stat` owner/group/mode, identify single owner |
| `assert-repeat.yml` fails after drift existed | Playbook fixed drift first and detected `changed` | Expected behavior; use `audit.yml` when you do not want to modify |
| `audit.yml` fails due to missing parent directory | Baseline never created or directory deleted out-of-band | Investigate; audit intentionally fails before check-mode template |
| Audit reports `changed` while file text looks identical | Owner/group/mode differs, or rendered whitespace differs | Use `stat` and `--diff` on non-sensitive scope |
| `verify-state.yml` fails while audit passes | Hardcoded assertions differ from desired vars, or role/template bug | Cross-check source of truth, desired values, and business criteria |
| Audit passes even after editing another key manually | Role does not manage that key or audit targeted wrong host/file | Verify ownership, render full template, and check path |
| `--check` fails after deleting lab directory | Check mode does not create directory for next task | Verify preconditions using `stat`/assert or separate audit |
| `Permission denied` writing under `/etc` | Missing `become` or directory/file blocked | Check user, sudo policy, SELinux/AppArmor, filesystem |
| SSH `UNREACHABLE` | Documentation IP unreplaced, SSH key, or network issue | Fix lab inventory and connectivity without lowering host key checks |
| `lab-02` changed when intending to test `lab-01` | Ran `site.yml` without `--limit` or wrong inventory | Use `--list-hosts` and `--limit lab-01` |
| Pipeline green while actual file is wrong | Check skipped counts, `changed_when: false`, weak asserts, or CI ignoring exit code | Add `verify-state` and fail properly on non-compliance |
| Diff exposes secrets in CI logs | Ran `--diff` on sensitive file | Stop job, restrict logs, rotate exposed secret, set `diff: false`/`no_log` |

### Fault Isolation Steps

1. Capture desired state: commit, inventory, `group_vars`, role/template, Ansible version.
2. Confirm real target hosts via `ansible-inventory --graph` and `--list-hosts`.
3. Inspect `PLAY RECAP`: `changed`, `failed`, `unreachable`, `skipped`.
4. Run read-only audit on **one** host with diff when no secrets are involved.
5. Read metadata and contents selectively via `stat`/`slurp`.
6. Check for other processes/tools capable of altering the resource.
7. If remediation is required, converge with `--limit` and re-verify; if services are affected, pair with rollback and health gates.

## 19. Extension Exercises

### Exercise 1 — Prove Repeat Run Stability

Create the project from sections 5–8 on two lab VMs. Record `changed` task counts on the first and second runs. Use `assert-repeat.yml` to turn `changed=0` into an automated PASS/FAIL gate. Do not alter `app_log_level` or templates between runs.

### Exercise 2 — Content Drift and Non-Mutating Verification

Run `drift.yml` on `lab-01`. Before remediating, run `audit.yml --limit lab-01 --diff` and `verify-state.yml --limit lab-01`. Confirm both detect the deviation and the file still holds `log_level=debug` afterward. Explain why the audit must exit with a failure code.

### Exercise 3 — Metadata Drift

Change the file mode to `0600` on `lab-01`. Predict what `template` in check mode and `stat` will report. Run the audit, then remediate with `site.yml` and verify `mode=0644`.

### Exercise 4 — Add a Managed Attribute

Extend the template and group vars with `max_connections: 150`, outputting `max_connections=150`. Against the old baseline, audit predicts a change; execute `site.yml` to apply it. Re-run twice and prove stability. Distinguish an **intentional desired-state change** from drift.

### Exercise 5 — Introduce a Non-Idempotent Bug

In a **copy of the lab role**, add `generated_at={{ now() }}` to the template. Run twice and observe `template` repeatedly reporting changes. Remove the dynamic timestamp, re-converge, and prove `changed=0`. Explain why continuously changing values do not belong in configuration files expecting steady state.

### Exercise 6 — Show How the `changed` Flag Can Mislead

In an isolated lab, create a `command` or `shell` task with side effects but set `changed_when: false`. Explain why `PLAY RECAP changed=0` fails to prove idempotence, and use `stat`/`slurp` to detect the actual change. Remove that anti-pattern afterward and never use it in production.

### Exercise 7 — Design a Secret-Safe Audit

Suppose a real file contains an API token or password. Propose adjustments using `diff: false`, `no_log: true`, credential injection, and log permissions. Specify what may appear in tickets (resource, compliant/noncompliant state, timestamp) and what must stay out (secret contents).

### Exercise 8 — Multi-Host Audit with Rollback

Suppose across 20 Linux backends, an audit finds drift on 3 hosts. Design a workflow to determine root cause, pick appropriate `--limit`, assess impact, and converge in batches with `serial`, health checks, and rollback. Never blindly fix the entire inventory at the first alert.

### Self-Assessment Questions

1. Why is `changed=0` on a single run **not enough** to prove idempotence?
2. What `changed` counts are expected on the first two runs against a clean VM?
3. How do `assert-repeat.yml` and `audit.yml` differ in whether they modify state?
4. Why does `check_mode: true` on `import_role` work for a `file`/`template` role without making every arbitrary role read-only?
5. `--diff` helps visualize drift, yet what risk does it carry?
6. Why must `stat` verify owner, group, and mode in addition to content?
7. If `app_log_level` is updated in Git via an approved change, does `changed=1` on the next run mean idempotence broke?
8. Another agent keeps overwriting the same file after Ansible runs. What is the underlying problem?
9. Why is `assert-repeat.yml` unsuitable as a read-only audit?
10. When can automated remediation be riskier than alerting?

## 20. Conclusion: What Evidence Actually Matters?

This lab built a **single source of configuration truth** in role `catalog_lab`, ran initial convergence, re-ran to prove zero changes, used a check-mode audit to detect drift **without writing**, and independently verified live content and metadata via `stat`/`slurp`. When intentional out-of-band drift was introduced on one VM, the audit failed as required; after deliberate remediation, both audit and repeat verification passed.

For multi-host operations, combine four criteria:

1. **Right source of truth:** Git commit, inventory, Jinja2 variables, role, and EE are pinned.
2. **Right state:** content, permissions, and managed attributes genuinely match the declaration.
3. **Right repeat behavior:** once converged, re-running produces no unintended changes.
4. **Right drift controls:** non-mutating detection, root-cause tracing, approved remediation, and independent verification.

That is how you turn a "working playbook" into a **reliable, provable, auditable configuration automation workflow**.

### Official References

- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible — `ansible.builtin.file` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/file_module.html)
- [Ansible — `ansible.builtin.template` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html)
- [Ansible — `ansible.builtin.lineinfile` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/lineinfile_module.html)
- [Ansible — `ansible.builtin.stat` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html)
- [Ansible — `ansible.builtin.slurp` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/slurp_module.html)
- [Ansible — `ansible.builtin.assert` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html)
- [Ansible — Roles and reuse](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse_roles.html)
- [Ansible — Handlers](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html)
- [Ansible — Error handling and fatal errors](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
- [Ansible — Inventory and variables](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html)
- [Ansible — Vault and protecting secrets](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html)
