# Detecting Drift Between Declared Configuration and Actual State

In environment management with Ansible, a playbook, role, or collection represents the **desired state**: which packages must exist, which services must run, what content and permissions configuration files should have, and which settings vary per environment. Meanwhile, servers have an **observed/actual state** that can change due to manual edits, updates, other processes, or incomplete deployments.

**Configuration drift** occurs when a managed component has an actual state that does not match the approved desired configuration. Ansible helps detect differences using declarative state modules, `--check` dry-run mode, `--diff` difference output, and read-only inspection tasks. When appropriate, the same playbook can be run live to converge hosts back to the declared state.

This lesson belongs to the **Environment Management** chapter of the Ansible infrastructure automation track. The focus is on **detecting, interpreting, confirming, and remediating drift** across multiple hosts or staging/production environments in a controlled way.

## 1. Understanding the Three States in a Single Check

| Concept | Question to Answer | Example |
| --- | --- | --- |
| **Desired state** | What do the repository, inventory, and Ansible variables specify for the host? | `/etc/motd` must contain a standard operations banner, owned by `root`, mode `0644`. |
| **Actual state** | What value is currently on the target host? | `/etc/motd` was manually edited to another message, mode changed to `0666`. |
| **Drift** | Does anything on the target host differ from what was declared? | File content or permissions differ from the declaration in the `ansible.builtin.copy` task. |

This can be illustrated simply:

```text
Desired state (Git + role/playbook + vars + inventory)
                       |
                       v
             Ansible compares against host
                       |
                       v
           Actual state on target host
                       |
         [differs in managed attributes]
                       |
                       v
           Drift / needs state convergence
```

Crucially, **Ansible only evaluates components managed by its tasks**. A playbook that only configures `/etc/motd` cannot conclude the entire operating system is free of drift in firewalls, services, package versions, or user accounts.

Furthermore, `changed=1` in a `--check` run only means the module **predicts a change is needed** to bring the component to the declared configuration; it **does not prove the root cause** was someone modifying the host out of band. If Git was recently updated with a new desired value that has not yet been deployed, the difference may be a **planned pending change**, not unintended drift. Accurate classification requires cross-checking the currently deployed configuration revision and change logs.

### Common Causes

- An operator edits a configuration file directly on a host and forgets to update Git.
- Another tool modifies a file, service, or package that Ansible also manages.
- A host was skipped in a previous deployment due to lost connectivity, `--limit`, tags, or a `when` condition.
- Inventory, `group_vars`, `host_vars`, or high-precedence variables changed, causing two machines thought to be in the same group to receive different configurations.
- OS patches or newer packages alter state compared to expected versions.
- Non-idempotent command tasks, templates containing data that changes on every run, or randomly generated configs.
- Roles/collections were updated without version pinning and re-testing.

## 2. How Does Ansible Detect Drift?

Ansible provides many **declarative state** modules. Instead of issuing an unconditional "edit file" command, a task states what content and attributes a file should have. The module inspects actual state, compares it with the declaration, and reports `ok` or `changed`; in normal mode, the module also applies the change when needed.

Example:

```yaml
- name: Ensure standard operations banner file
  ansible.builtin.copy:
    dest: /etc/motd
    content: |
      Managed by Ansible
      Contact: operations@example.invalid
    owner: root
    group: root
    mode: "0644"
  become: true
```

If the file already matches the content and metadata, the task normally returns `ok`. If it differs, a normal run rewrites the file and returns `changed`. With `--check`, the `copy` module predicts the change **without overwriting the file**. With `--diff`, Ansible can display before-and-after content for supporting modules.

Not all modules fully support `check_mode` and `diff_mode`. `command`/`shell` tasks or third-party modules may require special conditions, be skipped in check mode, or report unreliable results. Therefore, **never treat a `changed=0` recap as certification that the entire system has no drift** when tasks were skipped, hosts were unreachable, or state is unmanaged.

## 3. Hands-On Example: Detecting Config File Drift in Staging

This exercise uses an **Ubuntu/Debian test host** with SSH, Python, `sudo` privileges, and `/etc/motd`; the control node has Ansible installed. The goal is keeping the operations banner consistent per environment. No secrets are used in this example, so content can be inspected with `--diff`.

### Step 1. Project Structure

```text
ansible-project/
├── baseline.yml
└── inventories/
    ├── staging/
    │   ├── hosts.yml
    │   └── group_vars/
    │       └── managed_linux.yml
    └── production/
        ├── hosts.yml
        └── group_vars/
            └── managed_linux.yml
```

**`inventories/staging/hosts.yml`**:

```yaml
---
all:
  children:
    managed_linux:
      hosts:
        app-stg-01.example.internal:
          ansible_user: automation
```

**`inventories/staging/group_vars/managed_linux.yml`**:

```yaml
---
deployment_environment: staging
operations_contact: ops-staging@example.invalid
```

**`inventories/production/hosts.yml`**:

```yaml
---
all:
  children:
    managed_linux:
      hosts:
        app-prod-01.example.internal:
          ansible_user: automation
```

**`inventories/production/group_vars/managed_linux.yml`**:

```yaml
---
deployment_environment: production
operations_contact: ops@example.invalid
```

Host addresses and emails use illustrative domain names and must be replaced with an environment you manage. Both inventories share **the same playbook** while swapping data per environment. The `group_vars/managed_linux.yml` files are loaded by Ansible per inventory whenever the `managed_linux` group is present.

### Step 2. Declare Desired State in the Playbook

**`baseline.yml`**:

```yaml
---
- name: Ensure operations banner configuration
  hosts: managed_linux
  become: true
  gather_facts: false

  tasks:
    - name: Ensure /etc/motd content and permissions
      ansible.builtin.copy:
        dest: /etc/motd
        content: |
          Managed by Ansible
          Environment: {{ deployment_environment }}
          Contact: {{ operations_contact }}
        owner: root
        group: root
        mode: "0644"
      register: motd_result

    - name: Display MOTD comparison result
      ansible.builtin.debug:
        msg: "MOTD needs change or was changed: {{ motd_result.changed | bool }}"
```

The playbook specifies **content, owner, group, and mode**. Ansible evaluates all of those attributes on each host in the `managed_linux` group. `register` captures the task result; `debug` prints only the `changed` boolean, containing no secrets.

In `--check` mode, "needs change" is a prediction. In a live run, the same `changed` variable means the task **made a change**. Interpret results in the proper context to avoid confusion.

### Step 3. Verify Syntax, Scope, and Connectivity

From `ansible-project/`:

```bash
# View hosts Ansible will recognize
ansible-inventory \
  -i inventories/staging/hosts.yml \
  --graph

# Validate playbook syntax
ansible-playbook \
  -i inventories/staging/hosts.yml \
  baseline.yml --syntax-check

# Confirm actual target scope
ansible-playbook \
  -i inventories/staging/hosts.yml \
  baseline.yml --list-hosts

# Verify connectivity to the right hosts
ansible \
  -i inventories/staging/hosts.yml \
  managed_linux -m ansible.builtin.ping
```

`ansible.builtin.ping` tests Ansible connectivity and Python execution capability on the target host, not ICMP ping. When this connectivity check fails, never conclude the host "has no drift"; it simply means **no observational data was collected**.

### Step 4. Run Drift Detection Without Modifying the Host

```bash
ansible-playbook \
  -i inventories/staging/hosts.yml \
  baseline.yml \
  --check --diff \
  --limit app-stg-01.example.internal
```

Flag meanings:

| Flag | Purpose | Limitation |
| --- | --- | --- |
| `--check` (`-C`) | Asks supporting modules to **predict** changes without applying them. | Some modules lack support or simulate incompletely. |
| `--diff` (`-D`) | Prints content/attribute changes when supported by the module. | Can expose secrets; unsuitable for every file. |
| `--limit` | Restricts targeted hosts for safe narrow-scope checks. | Does not verify access permissions or prove all hosts were checked. |
| `--syntax-check` | Checks playbook syntax and structure. | Does not verify live state is accurate. |
| `--list-hosts` | Displays targets expected to be affected. | Does not connect to inspect live host configurations. |

When `/etc/motd` already matches, the `copy` task normally returns `ok` and `motd_result.changed` is `false`. If the file differs, Ansible predicts `changed` and `--diff` shows before/after lines. **No changes are applied to the host in check mode** for this `copy` task.

### Step 5. Introduce Intentional Drift on a Lab Host

On an **authorized test host**, an administrator might modify the MOTD content to simulate an out-of-band change outside the repository:

```bash
# Run ONLY on a LAB host, never in production
sudo cp /etc/motd /tmp/motd.lab.backup
printf 'Modified manually on lab host\n' | sudo tee /etc/motd
```

These commands run **on the lab host**, not the Ansible control node. They modify the managed file; re-run `ansible-playbook ... --check --diff` from the **control node** to observe.

Abbreviated example of expected output (illustrative only, not live command output):

```text
TASK [Ensure /etc/motd content and permissions]
--- before: /etc/motd
+++ after: /etc/motd
@@
-Modified manually on lab host
+Managed by Ansible
+Environment: staging
+Contact: ops-staging@example.invalid
changed: [app-stg-01.example.internal]

PLAY RECAP
app-stg-01.example.internal : ok=2 changed=1 unreachable=0 failed=0
```

In this case, the file was edited manually so the discrepancy is **real drift**. If the operations team had just updated content in Git without deploying yet, `changed=1` would still appear even though nobody touched the host: that would be a **pending configuration change**. A single recap line alone cannot distinguish the two cases.

### Step 6. Remediate Controlledly and Re-Verify

After confirming the desired configuration commit, host scope, and proper operational approval:

```bash
# Live run: converge state on one staging host
ansible-playbook \
  -i inventories/staging/hosts.yml \
  baseline.yml \
  --limit app-stg-01.example.internal

# Re-check prediction: expect changed=0 if state has converged
ansible-playbook \
  -i inventories/staging/hosts.yml \
  baseline.yml \
  --check --diff \
  --limit app-stg-01.example.internal
```

Once the `copy` task brings the MOTD back to the right state, the second check normally reports `changed=0`. This demonstrates **idempotence**: running the same configuration against a machine already in the desired state makes no further changes to managed resources. Once verified in staging, evaluate rollout scope for production.

The `/tmp/motd.lab.backup` copy is for the lab exercise only. Do not treat copying files like this as a production backup or rollback system; if changes must be restored in a real environment, use organization-approved backup and recovery workflows.

## 4. Distinguishing Drift from Intentional Changes

Seeing Ansible return `changed` has at least four possible interpretations:

| Observation | Possible Interpretation | Verification Step |
| --- | --- | --- |
| Approved Git state has not changed, yet file on host changed out of band. | **Unintended configuration drift.** | Compare against deployed commit; inspect host administration logs. |
| New commit updated template or variables, not yet rolled out. | **Pending desired change.** | Check pull requests, releases, and deployment schedules. |
| Every check predicts changed even though nobody edited the host. | **False positive or unstable task.** | Inspect dynamic data, check-mode support, templates with random timestamps. |
| Task was skipped or host unreachable, so recap does not report changed for it. | **Missing observational data.** | Check connectivity, `when`, tags, permissions, and module support. |

Classification should compare **the same configuration snapshot**: Git revision, role/collection versions, active inventory, effective variables, and target environment. If an auditor checks using a newer revision while hosts still run an older deployed revision, the check will show a discrepancy that does not yet indicate an incident.

### Why Can Software Package Versions Be Misleading?

Example task:

```yaml
- name: Ensure Nginx is installed
  ansible.builtin.apt:
    name: nginx
    state: present
  become: true
```

This task only requires **the `nginx` package to exist**, not a specific version. If machines A and B have different Nginx versions installed, `state: present` will not flag that as drift because **the declaration does not require an identical version**.

If policy mandates an exact version, specify that exact version from each OS package repository and encode the policy in configuration or dedicated audits. Never auto-upgrade or downgrade packages in production solely so two machines have matching version numbers; assess compatibility, security, and maintenance windows first.

## 5. Detecting Drift with Read-Only Checks

`--check` fits well when state-management modules support simulation. When you need to **audit a specific attribute** without a playbook directly managing it via a stateful module, combine read-only modules with `assert`.

Example: detect whether `/etc/motd` is missing or has an incorrect mode **without modifying the file**.

```yaml
---
- name: Audit MOTD file attributes
  hosts: managed_linux
  gather_facts: false
  become: true

  tasks:
    - name: Read file information
      ansible.builtin.stat:
        path: /etc/motd
      register: motd_stat

    - name: Verify expected file and permissions
      ansible.builtin.assert:
        that:
          - motd_stat.stat.exists
          - motd_stat.stat.isreg
          - motd_stat.stat.mode == "0644"
        fail_msg: "MOTD is missing, not a regular file, or has wrong mode"
        success_msg: "MOTD exists and has mode 0644"
```

You can save this as `audit-motd.yml` in the sample project and run:

```bash
ansible-playbook \
  -i inventories/staging/hosts.yml \
  audit-motd.yml \
  --limit app-stg-01.example.internal
```

`stat` reads file metadata; `assert` checks conditions. The task deploys no configuration. However, this check **does not verify content**: a file with the right mode whose text was altered will still pass. If content verification is required, use checksum/content comparison in an explicitly designed workflow, or use a `copy`/`template` task under check mode as in the main example.

Be careful with `stat.checksum`: checksums can only be compared against a reference value for the **exact content and hash algorithm**, whereas Jinja2-rendered data can vary by environment variables. Computing checksums from strings missing a trailing newline or using the wrong encoding easily causes false drift alerts.

## 6. Scaling to Multi-Host, Multi-Environment Drift Checks

With dozens or hundreds of hosts, checks must run regularly while preserving configuration traceability and limiting blast radius.

```mermaid
flowchart TD
    A["Approved Git revision<br/>Playbook + roles + vars"] --> B["Select inventory and limit hosts"]
    B --> C["syntax-check / list-hosts / connectivity check"]
    C --> D["Run check mode on eligible hosts"]
    D --> E{"Predicted changes,<br/>failures, or unreachable hosts?"}
    E -->|No| F["Record compliant for managed attributes"]
    E -->|Yes| G["Cross-check deployed commit / change ticket"]
    G --> H{"Unintended drift?"}
    H -->|Yes| I["Investigate root cause, review fix"]
    H -->|No| J["Planned change / improve audit"]
    I --> K["Apply controlledly, re-verify"]
    J --> K
```

A practical operational workflow:

1. **Pin the baseline configuration.** Record the Git revision, Ansible and collection/role versions, inventory, and input parameters. Never mix unapproved configuration with the deployed baseline.
2. **Confirm host groups.** Use `ansible-inventory --graph` and `--list-hosts` to avoid targeting production when intending to check staging.
3. **Evaluate checkability.** Review tasks with `check_mode: false`, `shell`, third-party modules, and tasks needing state from prior runs; add read-only audits where necessary.
4. **Run change predictions.** For non-sensitive data, run `--check --diff` on staging or a subset of hosts. For secrets, use `--check` and mask sensitive info, **never outputting secret diffs**.
5. **Classify findings.** Record `changed`, `failed`, and `unreachable` hosts, skipped tasks, and meaningful diffs; correlate with approved changes.
6. **Address root causes.** If the baseline is wrong, fix Git through review; if a host was modified out of band, fix the underlying cause and converge back to standard. Avoid manual fixes across hosts followed by trying to sync afterward.
7. **Re-run to verify.** After rollout, check idempotence and verify the host scope reached the desired state across managed attributes.

### Using CI/CD for Drift Detection

A scheduled or pre-deployment job can run `--check` using the same controlled inventory and Git revision. The job needs target host accounts with sufficient **read/inspection** privileges, `become` configured where needed, and a secure way to supply secrets (e.g., Ansible Vault combined with a secret manager). Store audit-grade reports while keeping secrets out of outputs.

Do not build alerting rules solely on **exit code 0**: `ansible-playbook --check` normally exits successfully **even when predicting `changed > 0`**. A job meant to alert on drift must parse task/recap output in a structured format or explicit evaluation step, and treat `unreachable` and `failed` as failed/incomplete checks. Avoid fragile regex parsing over plain text logs since callback formatting and multi-result tasks can vary.

Likewise, `changed > 0` alone does not prove unintended drift; pipelines need the deployed baseline and classification rules tied to rollout schedules.

## 7. Roles of Inventory, Variables, Roles, Collections, and Vault

Drift detection is more than diffing files. From Ansible's architecture, the following sources directly affect **the desired state that modules actually receive**:

| Source | Drift Risk | Mitigation |
| --- | --- | --- |
| **Inventory** | Wrong group, newly added unmanaged host, or host excluded by `--limit`. | Review host lists, manage inventory changes via PR review, check coverage. |
| **Variables and Jinja2** | Environment vars, extra vars, or templates producing unstable content. | Pin desired values, name variables clearly, avoid unnecessary timestamps/randomness. |
| **Roles** | Partial role execution via tags/`when`, or role behavior changing across versions. | Pin versions, audit tasks/handlers and check-mode support. |
| **Collections** | Plugin/module behavior shifting between releases. | Pin dependencies in `requirements.yml`, test before upgrading. |
| **Ansible Vault** | Missing passwords cause task failure, or `--diff`/logs leak decrypted secrets. | Scope secret access properly, use `no_log`, and restrict diffs on sensitive data. |
| **Connectivity & privileges** | Unreachable hosts or missing `become` prevent reading actual state. | Verify SSH, Python, and required privileges; clearly report unchecked hosts. |

An important note on variables: baseline configuration does not live solely in `baseline.yml`. Final values come from `group_vars`, `host_vars`, role defaults/vars, play vars, and `--extra-vars` at different precedence levels. If a check pipeline runs with different `--extra-vars` than deployment, the drift report may evaluate a **different configuration target**. Always log non-secret input parameters and keep secrets out of reports.

## 8. Limitations and Mistakes to Avoid

### Do Not Equate `changed=0` with "Host Is Fully Compliant"

A `changed=0` result is a positive signal **only for the tasks that actually ran and observed state**. However:

- A task with `when: false` is skipped and checks nothing.
- A module lacking check-mode support may be skipped.
- A playbook that does not manage firewalls or user accounts cannot assert they are correct.
- An unreachable host produces no state observation.
- A task requiring only package `present` does not verify exact versions.
- A `command` task specifying `changed_when: false` can mask state changes unless covered by another audit.

For higher assurance, maintain an inventory of **managed attributes**, track check coverage, and supplement with `stat`, `assert`, `package_facts`, `service_facts`, or dedicated configuration compliance tools where appropriate. Fact-gathering modules observe state, yet do not turn attributes into policy on their own; you still must compare them against a baseline.

### Do Not Treat Check Mode as a Substitute for Live Testing

A package-install task under `--check` may predict success, while subsequent service-configuration tasks fail because the package is not actually installed yet. Modules calling remote APIs, shell operations, runtime-dependent steps, or handlers can behave differently between check mode and live runs. Test on staging hosts closely matching production, then roll out in batches.

### Do Not Use Diff for Secrets

`--diff` can print file or variable contents before and after. When managing certificates, private keys, tokens, or passwords in templates, assess the output and set `no_log: true` on appropriate tasks; emit only sanitized status reports. **Ansible Vault encrypts data at rest, but does not prevent decrypted data from appearing in logs.**

### Do Not Auto-Remediate Every Drift Before Investigating

A discrepancy may reflect an emergency fix keeping a service alive, an outdated baseline, or a second tool owning the resource. Blindly re-running playbooks repeatedly can cause outages or tug-of-war conflicts between tools. When drift appears in production, confirm the cause and configuration ownership before deciding whether to converge to the baseline or update the desired configuration.

## 9. Drift Detection Acceptance Checklist

- [ ] Every critical attribute has a clearly defined **desired state** in playbooks, roles, or supplemental policies.
- [ ] Inventory, variables, role/collection versions, and Git revision for the check are identified.
- [ ] Commands exist to verify `--syntax-check`, `--list-hosts`, connectivity, and host privileges.
- [ ] Modules have been audited for `--check`/`--diff` support, skipped tasks, or dedicated read-only checks.
- [ ] For non-sensitive files, predictions show differing content or attributes.
- [ ] For secrets, reports include only necessary status, exposing no Vault/template plaintext.
- [ ] Results distinguish **planned changes**, **unintended drift**, **false positives**, and **unobserved hosts**.
- [ ] Drift remediation flows through reviewed changes, staging tests, and scoped rollouts.
- [ ] Re-running the same desired state confirms idempotence across managed resources.
- [ ] A regular check schedule and clear owner exist to investigate production alerts.

Effective drift detection combines **clear state declarations**, **properly scoped host observation**, **comparison against approved configuration revisions**, and **controlled change remediation**. Applied consistently, Ansible reduces configuration divergence across servers and prevents environments that only work thanks to undocumented manual tweaks.

### References

- [Ansible — Validating tasks: check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible — ansible-playbook CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-playbook.html)
- [Ansible — Patterns: targeting hosts and groups](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_patterns.html)
- [Ansible — Variable precedence](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html)
- [Ansible — Managing sensitive data with Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html)
