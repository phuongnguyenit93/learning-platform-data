# Standardizing Bootstrap, Periodic Updates, and Ownership Handover with Ansible

## 1. Why Does Environment Management Require an End-to-End Workflow?

A newly provisioned server is rarely ready to receive application configuration out of the box. It may lack Python, lack operational accounts, have non-standard SSH settings, have out-of-sync OS packages, or lack clear incident ownership. Once in service, the environment continues to need patches, health checks, configuration updates, and handover to the next operations team.

In infrastructure configuration management with **Ansible**, these three activities form a continuous lifecycle:

1. **Bootstrap:** bring a fresh machine from its initial state to a defined, repeatable baseline configuration.
2. **Periodic updates:** apply changes, patches, and post-change verification across multiple hosts in controlled batches.
3. **Ownership handover:** clearly establish the responsible team, accounts/access rights, configuration sources, operating procedures, verification evidence, and incident contacts.

One successful playbook run is not enough to declare an environment production-ready. The receiving team also needs to know **which hosts are managed**, **which configuration version is applied**, **who approves changes**, **how failures are detected**, **how to roll back to a safe state**, and **who is authorized to use secrets**.

After this lesson, you will be able to build inventory/playbook/role structures to standardize Linux hosts, organize patch workflows by host group, distinguish dry-run predictions from live runs, and assemble verifiable handover documentation. Examples use Ubuntu/Debian; for RHEL, Windows, network devices, or other platforms, adapt modules and bootstrap policies accordingly.

## 2. Desired-State Thinking and the Environment Lifecycle

Ansible primarily describes **desired state** using modules such as `package`, `apt`, `user`, `file`, `template`, and `service`, comparing it against actual state. A well-written task is typically **idempotent**: re-running with the same inputs produces no unnecessary changes.

For instance, `ansible.builtin.user` with `state: present` creates an account only if it does not already exist; `ansible.builtin.apt` with `state: present` does not reinstall the same package on every run.

```mermaid
flowchart TD
    A["Newly provisioned host"] --> B["Verify connectivity, privileges, and Python"]
    B --> C["Bootstrap: accounts, base packages, standard config"]
    C --> D["Verify and record state"]
    D --> E["Day-to-day operations"]
    E --> F["Evaluate patches and obtain approval"]
    F --> G["Canary → batched rollout"]
    G --> H["Health checks and result verification"]
    H --> E
    E --> I["Ownership handover"]
    I --> J["Verify access permissions and handover package"]
    J --> E
```

Three concepts should be documented as explicit policies:

| Concept | Question Answered | Example |
| --- | --- | --- |
| **Baseline** | What must every host in this class have? | Python 3, time sync, standard packages, role-based access. |
| **Change policy** | When and in what batches are changes permitted? | Staging tests, maintenance window approval, single-host canary then expand. |
| **Ownership** | Who is responsible and who is allowed to do what? | Platform team manages OS; app team verifies functionality; on-call handles alerts. |

Use Git as the versioned source for playbooks/roles and **non-sensitive** configuration data. Passwords, tokens, and private keys must be protected with Ansible Vault or an approved secret management system. Live machine state still must be verified; Git only records the **intended** state, and does not guarantee every host has converged.

## 3. Designing a Multi-Environment Management Structure

An auditable layout separates inventories by environment, playbooks by purpose, and roles by responsibility:

```text
ansible-operations/
├── ansible.cfg
├── inventories/
│   ├── staging/
│   │   ├── hosts.yml
│   │   └── group_vars/
│   │       └── all.yml
│   └── production/
│       ├── hosts.yml
│       └── group_vars/
│           ├── all.yml
│           └── vault.yml            # Optional, encrypted with Ansible Vault
├── playbooks/
│   ├── 00_bootstrap.yml
│   ├── 10_baseline.yml
│   ├── 20_patch.yml
│   └── 30_handover_audit.yml
└── roles/
    └── os_baseline/
        ├── defaults/main.yml
        └── tasks/main.yml
```

Separating staging and production forces operators to explicitly specify the target via `-i`. Never infer the environment from hostnames or the current terminal working directory.

Example `inventories/staging/hosts.yml`:

```yaml
---
all:
  children:
    managed_nodes:
      hosts:
        app-stg-01:
          ansible_host: 192.0.2.11
        app-stg-02:
          ansible_host: 192.0.2.12
```

The `192.0.2.0/24` addresses belong to a documentation range and must be replaced with real lab IPs. Example `inventories/staging/group_vars/all.yml`:

```yaml
---
ansible_user: bootstrap_admin
ansible_python_interpreter: /usr/bin/python3

environment_name: staging
managed_owner_team: platform
managed_runbook_ref: "runbooks/staging-linux"
managed_service_account: svc_example
managed_service_group: svc_example

baseline_packages:
  - ca-certificates
  - curl
  - git

approved_patch_packages:
  - ca-certificates
  - curl
```

The `bootstrap_admin` account is assumed to be provisioned during server creation with SSH/sudo access. Do not use this example to default all hosts to one admin account or share the same password. Users can be supplied via inventory, connection configuration, or runtime parameters; prefer key-based authentication and centralized access management.

To ensure `roles/os_baseline` is found when playbooks reside in `playbooks/`, set the roles path in `ansible.cfg` at the project root:

```ini
[defaults]
roles_path = ./roles
```

Commands in this lesson assume your terminal is in `ansible-operations/`, Ansible picks up this project config, and the user has valid SSH keys/authorization. Never commit plaintext connection passwords or `ansible_become_password` into inventories.

## 4. Two-Phase Bootstrap: Before and After Python Is Present

### 4.1. Checking Prerequisites

For Ansible to manage a machine over SSH, the control node needs network reachability, an authenticated account, and permission to perform allowed changes. Most Ansible modules for Linux require Python on the target host. However, a minimal Ubuntu/Debian host may lack Python 3, causing modules like `apt`, `user`, or `setup` to fail.

Recommended workflow:

- Verify IP, inventory group, SSH host key, initial account, and `become` privileges per provisioning procedures.
- On hosts lacking Python, use `ansible.builtin.raw` to install Python with OS commands. `raw` does not require Python on the target host.
- Once Python is installed, gather facts and apply baseline configuration with proper modules rather than continuing with ad-hoc shell commands.

First inspect the inventory:

```bash
ansible-inventory -i inventories/staging/hosts.yml --graph
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/00_bootstrap.yml --list-hosts
```

### 4.2. Python Bootstrap Playbook on Ubuntu/Debian

`playbooks/00_bootstrap.yml`:

```yaml
---
- name: Phase 1 - Ensure Python 3 exists on Ubuntu/Debian hosts
  hosts: managed_nodes
  gather_facts: false
  become: true
  serial: 1

  tasks:
    - name: Install Python on minimal hosts if missing
      ansible.builtin.raw: |
        if ! command -v python3 >/dev/null 2>&1; then
          apt-get update -qq &&
          DEBIAN_FRONTEND=noninteractive apt-get install -y python3 &&
          echo ANSIBLE_BOOTSTRAP_PYTHON_INSTALLED
        fi
      register: bootstrap_python
      changed_when: "'ANSIBLE_BOOTSTRAP_PYTHON_INSTALLED' in bootstrap_python.stdout"
      when: not ansible_check_mode

- name: Phase 2 - Confirm Python modules work
  hosts: managed_nodes
  gather_facts: true
  become: true
  serial: 1

  tasks:
    - name: Verify supported operating system
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] == 'Debian'
        fail_msg: "Lab supports Debian/Ubuntu bootstrap only."

    - name: Verify Ansible executes modules on host
      ansible.builtin.ping:
```

On the first run, execute the bootstrap playbook **on a lab host with a verified OS**. The `raw` task assumes the host uses `apt-get`, has a POSIX shell, and the account has `become` privileges; do not run this verbatim on Windows, RHEL, or non-Debian hosts. The `raw` task reports `changed` only when it actually installs Python and prints the marker string.

When running with `--check`, the `raw` task is skipped due to its condition, yet the second play still needs Python to gather facts. Consequently, **a dry run cannot replace the initial bootstrap if Python is not yet installed**. Before the first run, verify permissions and target scope; once Python is present, subsequent configuration runs can use `--check --diff` as usual.

Single-host test command:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/00_bootstrap.yml --limit app-stg-01
```

After the canary succeeds, expand to the remaining hosts. `serial: 1` executes the play one host per batch, limiting blast radius while SSH authentication, privileges, and Python are still being verified.

## 5. Applying a Baseline via a Role Instead of Manual Steps

Bootstrapping Python clears the path; the baseline state itself should be declared in a role for reusability and consistency checks.

`roles/os_baseline/defaults/main.yml`:

```yaml
---
baseline_packages:
  - ca-certificates
  - curl

managed_service_group: svc_example
managed_service_account: svc_example
managed_app_dir: /srv/example
```

Defaults can be overridden from staging or production inventories, avoiding environment-specific edits inside the role code.

`roles/os_baseline/tasks/main.yml`:

```yaml
---
- name: Install standard OS packages
  ansible.builtin.apt:
    name: "{{ baseline_packages }}"
    state: present
    update_cache: true
    cache_valid_time: 3600

- name: Ensure service group exists
  ansible.builtin.group:
    name: "{{ managed_service_group }}"
    state: present

- name: Ensure service account exists
  ansible.builtin.user:
    name: "{{ managed_service_account }}"
    group: "{{ managed_service_group }}"
    shell: /usr/sbin/nologin
    create_home: false
    state: present

- name: Create application data directory with defined owner
  ansible.builtin.file:
    path: "{{ managed_app_dir }}"
    state: directory
    owner: "{{ managed_service_account }}"
    group: "{{ managed_service_group }}"
    mode: "0750"
```

`playbooks/10_baseline.yml`:

```yaml
---
- name: Bring Ubuntu/Debian hosts to baseline configuration
  hosts: managed_nodes
  gather_facts: true
  become: true
  serial: 1

  pre_tasks:
    - name: Run role only on verified operating system
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] == 'Debian'

  roles:
    - os_baseline
```

Unlike upgrading packages to the latest version, `state: present` only ensures packages are installed; it does not mean the machine has received all recent patches. Keeping them separate allows **baseline** and **periodic patching** to follow separate approval lifecycles.

The tasks creating the group, user account, and directory demonstrate **OS resource ownership**. This is only part of handing over ownership; on-call rotations, approvers, secret usage permissions, and repository rights must still be defined explicitly.

Verify before applying the baseline:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/10_baseline.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/10_baseline.yml --check --diff --limit app-stg-01
```

On a fresh host missing packages/accounts/directories, some tasks in check mode may simulate changes without actually creating prerequisites needed by subsequent tasks. Check mode results are **predictions governed by module support**, not proof the live run will succeed.

## 6. Periodic Updates: Choose Policy Before Choosing Modules

Not every system is allowed to upgrade all packages at once. Before writing a patch playbook, agree on scope:

| Policy | Approach | Risks to Control |
| --- | --- | --- |
| Approved package list | `apt` with `name: [...]` and `state: latest` | Dependency updates or unexpected repository versions may occur. |
| Full OS upgrade | Depending on OS: `apt upgrade`, `dist-upgrade`, or equivalent | Broad impact on kernel, services, and dependencies; needs clear test/rollback plans. |
| Golden image / immutable updates | Build new image, replace hosts in batches | Requires coordination with provisioning, persistent storage, and traffic shifting. |
| Emergency patching | Assess severity, impacted host set, expedited rollout | Even when urgent, still requires observation, approvers, and post-change checks. |

The example below uses an **approved package list**. Avoid putting `state: latest` across all packages inside the default baseline: those changes belong in a controlled patch schedule.

Prerequisites for a patch cycle:

1. Inventory, repository sources, and maintenance window are confirmed.
2. Backups/snapshots or recovery procedures appropriate to the host type exist; Ansible itself does not provide atomic rollback for package upgrades.
3. Service owners approve the disruption window and health check criteria.
4. Patches have been tested in staging or an equivalent canary group.
5. Monitoring watchers, incident escalation paths, and stop-rollout authority are assigned.

## 7. Batched Periodic Patching Playbook

`playbooks/20_patch.yml`:

```yaml
---
- name: Update approved packages on Ubuntu/Debian
  hosts: managed_nodes
  become: true
  gather_facts: true
  serial: 1
  any_errors_fatal: true

  pre_tasks:
    - name: Verify OS supports apt
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] == 'Debian'
        fail_msg: "Stop patch: host is not Debian/Ubuntu."

    - name: Verify at least one approved package is defined
      ansible.builtin.assert:
        that:
          - approved_patch_packages | default([]) | length > 0
        fail_msg: "approved_patch_packages must be declared in inventory."

  tasks:
    - name: Update packages from approved list
      ansible.builtin.apt:
        name: "{{ approved_patch_packages }}"
        state: latest
        update_cache: true
        cache_valid_time: 3600
      register: package_update_result

    - name: Check if system signals reboot required
      ansible.builtin.stat:
        path: /var/run/reboot-required
      register: reboot_marker

    - name: Reboot host if system indicates reboot required
      ansible.builtin.reboot:
        reboot_timeout: 600
        test_command: whoami
      when:
        - reboot_marker.stat.exists
        - not ansible_check_mode

    - name: Verify host continues accepting Ansible commands
      ansible.builtin.ping:
      when: not ansible_check_mode

    - name: Application health check if internal URL is configured
      ansible.builtin.uri:
        url: "{{ maintenance_health_url }}"
        status_code: 200
        return_content: false
      register: maintenance_health
      retries: 5
      delay: 5
      until: maintenance_health.status == 200
      when:
        - maintenance_health_url is defined
        - not ansible_check_mode
```

**Explanation of control points:**

- `serial: 1` rolls out one host at a time: suitable for small groups or canaries with adequate service redundancy, at the cost of longer total runtime. Larger fleets may use small batches, e.g., `serial: 10%`, if architecture permits.
- `any_errors_fatal: true` instructs Ansible to halt the entire execution when an unhandled error occurs, helping stop patching further hosts after a canary fails. It does not automatically roll back already updated hosts.
- `apt.state: latest` updates only **packages in the list**, not all installed packages. However, apt may still adjust related dependencies; always inspect actual changes.
- `/var/run/reboot-required` is a standard Ubuntu/Debian indicator for pending reboots; it is not universal across all distributions or all update types.
- `reboot` waits for connectivity to return and runs a verification command on the machine. In check mode, the reboot task is skipped conditionally to prevent restarting hosts.
- `ping` only tests whether Ansible can execute modules over the connection; it **does not** replace a service health check. `maintenance_health_url` is optional: define it only once a real service endpoint is confirmed.

`approved_patch_packages` is read from `inventories/staging/group_vars/all.yml` or `inventories/production/group_vars/all.yml` depending on the run's inventory. `default([])` in the `assert` step produces a clear error if the variable is undeclared. Avoid putting `vars: approved_patch_packages: []` in the play, because play-level variables take precedence over `group_vars` and would silently wipe out the approved list.

### Safe Execution Order

From the project directory:

```bash
# Inspect exact hosts in the inventory.
ansible-inventory -i inventories/staging/hosts.yml --graph

# Check syntax and target hosts.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/20_patch.yml --syntax-check
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/20_patch.yml --list-hosts

# Evaluate expected changes on one canary.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/20_patch.yml --check --diff --limit app-stg-01

# Once maintenance is approved: run canary and verify.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/20_patch.yml --limit app-stg-01

# After canary passes, run remaining hosts serially.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/20_patch.yml --limit app-stg-02
```

In larger environments, create a dedicated canary group in the inventory and target it with `--limit`. The commands illustrate two lab hosts and do not imply production has only two servers.

Never judge a patch solely by `changed=0` or `failed=0` in the recap. Verify package versions, post-reboot connectivity, application health checks, alerts, traffic, and post-change effects against approved criteria. If an error occurs, stop the rollout to investigate; Ansible does not automatically revert package dependencies or data side effects.

## 8. Periodic Does Not Mean Unconditional Auto-Update

Schedules in AWX/Ansible Automation Platform, CI/CD systems, or job schedulers can trigger playbooks. Yet scheduling only solves **when to start**; it does not replace approvals, permitted change scope, readiness checks, or stop conditions.

Example operational schedule:

| Timing | Activity | Output to Retain |
| --- | --- | --- |
| Start of cycle | Review security advisories and packages needing updates. | Affected hosts/packages list and priority. |
| Before maintenance window | Check inventory, syntax, check mode, backups/recovery readiness. | Verification evidence, package list, and approver. |
| Window start | Run one canary or small group. | Recap, sanitized logs, health checks. |
| After canary passes | Expand rollout via `serial` and monitor. | Per-batch results, alerts, and any incidents. |
| Post-change | Verify configuration, update runbooks, record exceptions. | Executed version, final state, and accountable owner. |

Never expose secrets in pipeline logs, custom callback plugins, or `debug` output. If a task passes passwords/tokens or renders sensitive config files, apply `no_log: true` and strict file permissions; these complement Vault rather than replacing it.

For systems prohibiting automatic reboots, split the `reboot` step into a separate approval workflow or guard it behind a validated control variable; do not leave example reboot logic enabled when organizational policy differs. Assess service dependencies before choosing host order: database leaders, load balancers, quorum nodes, and application tiers all have distinct constraints.

## 9. Ownership Handover: Two Distinct Layers of Responsibility

In environment management, **ownership** has two layers that must not be conflated:

**Host-level technical ownership.** Accounts, Unix groups, file/directory owners, read/write permissions, sudo rights, and SSH access. Ansible controls many of these attributes via `user`, `group`, `file`, `copy`, `template`, and specialized collections.

**Operational responsibility ownership.** The team/unit accountable for the service, on-call rotation, change approval authority, inventory and repository owners, secret issuance/revocation workflows, operational documentation, and outage response ownership. These must be agreed upon and documented outside playbooks, and can also be linked via inventory metadata.

Example responsibility matrix (tailor to your organization):

| Activity | Platform Team | Application Team | Security Team | On-Call Operations |
| --- | --- | --- | --- | --- |
| Manage inventory, connectivity, baseline roles | Primary owner | Supplies requirements | Policy advisor | Receives change notices |
| Assess OS patches and scheduling | Technical execution | Confirms service impact | Defines patch requirements | Coordinates monitoring |
| Post-patch functional testing | Infrastructure support | Primary owner | Joins if requested | Checks alerts |
| Access control and secret management | Manages infra permissions | Manages app secrets | Sets control requirements | Uses shift-scoped access |
| Incident and runbook handover | Hands over platform | Hands over application | Reviews risks | Assumes assigned operational duty |

This matrix is a discussion starter. In production systems, every critical decision should have **one clearly accountable person or team** with up-to-date contact channels. Changing on-call shifts does not automatically alter technical access; proper provisioning and revocation workflows are required.

## 10. Attaching Ownership Metadata to Inventory and Verifying with Ansible

You can declare non-sensitive metadata in the inventory, for example:

```yaml
# inventories/staging/group_vars/all.yml — excerpt
---
environment_name: staging
managed_owner_team: platform
managed_runbook_ref: "runbooks/staging-linux"
managed_service_account: svc_example
managed_service_group: svc_example
```

These variables let a playbook verify that handover metadata is recorded. `playbooks/30_handover_audit.yml`:

```yaml
---
- name: Verify minimum handover metadata on each host
  hosts: managed_nodes
  gather_facts: false
  become: true

  tasks:
    - name: Ensure accountability metadata is declared
      ansible.builtin.assert:
        that:
          - managed_owner_team | default('') | length > 0
          - managed_runbook_ref | default('') | length > 0
          - managed_service_account | default('') | length > 0
        fail_msg: "Missing owner team or service account metadata."

    - name: Verify service account exists
      ansible.builtin.getent:
        database: passwd
        key: "{{ managed_service_account }}"
        fail_key: true

    - name: Inspect application directory ownership
      ansible.builtin.stat:
        path: /srv/example
      register: app_dir

    - name: Confirm application directory is owned by the right user and group
      ansible.builtin.assert:
        that:
          - app_dir.stat.exists
          - app_dir.stat.isdir
          - app_dir.stat.pw_name == managed_service_account
          - app_dir.stat.gr_name == managed_service_group
        fail_msg: "Check actual owner/group of /srv/example."

    - name: Display non-sensitive metadata for cross-checking
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }}:
          owner={{ managed_owner_team }},
          runbook={{ managed_runbook_ref }}
```

This audit playbook genuinely verifies metadata, account existence, and directory ownership, yet **does not prove** on-call personnel accepted the handover or that Git/secret manager permissions were updated. Those items require confirmation in access-control systems, handover records, and from the receiving team.

If using `ansible.builtin.getent`, confirm the target OS supports the `getent` command and corresponding account lookup mechanism. Adjust checks for environments that do not use standard Linux NSS.

## 11. Handover Checklist Before Switching Responsible Teams

An operationally complete handover package typically includes:

| Information Category | Evidence / Deliverable | Verifier |
| --- | --- | --- |
| Asset scope | Host inventory, environment, application role, per-host owner. | Infrastructure team and receiving team. |
| Configuration source | Repository, deployed branch/tag or commit, role/collection versions, run instructions. | Ansible maintainer. |
| Permissions and keys | Access list to grant/revoke, repo, SSH, sudo, Vault/secret manager sources. | Access owner and recipient. |
| System state | Baseline/patch results, key packages, service configs, connectivity checks. | Executing engineer and service owner. |
| Maintenance | Patch schedule, change windows, canary rules, hosts that must not reboot simultaneously. | Operations team and service owner. |
| Monitoring & incidents | Dashboards, alerts, runbooks, on-call, incident filing, escalation paths. | On-call operations. |
| Recovery | Backups/snapshots, restore conditions, restore test steps, rollback approver. | Infra owner and app owner. |
| Exceptions & tech debt | Non-compliant hosts, pinned packages, temporary access, open alerts. | Outgoing and incoming teams. |

**Handover is complete only when the receiving team can execute verification tasks themselves**, not merely when documentation files are sent. A brief walkthrough might include: listing hosts with `ansible-inventory`, running `--syntax-check`, inspecting a `--check --diff` plan, locating recent logs, and identifying where to request access or recovery.

Revoke the previous person's or team's permissions according to organizational policy. If a secret was ever shared with someone no longer authorized, consider **rotating the actual secret** and Vault/secret manager keys; simply removing a user from the repository does not invalidate secrets they already know.

## 12. Controlling Drift and Multi-Host Consistency

Drift occurs when a host's state differs from declared state. For example, an engineer edits `/etc/...` directly on production without updating the role; later Ansible runs may overwrite that edit. Conversely, a host skipped across multiple patch cycles can fall behind its peers in package versions.

Mechanisms to reduce drift:

1. Centralize the source of truth for inventories, roles, and non-sensitive variables in a reviewed repository.
2. Inspect differences on a schedule with `ansible-playbook --check --diff`; protect output if sensitive data is involved.
3. Use idempotent tasks and handlers for necessary restart/reload actions.
4. Run live verification on hosts: package versions, service status, config files, file ownership, and application endpoints.
5. Track time-bound exceptions with an accountable owner; never silently disable all checks for an entire group because of one legacy host.
6. When mitigating an incident manually, promptly port valid changes back into playbooks/roles or explicitly revert them.

**Do not** treat `--check` as absolute proof that hosts are in the right state. Some modules simulate incompletely, shell commands behave differently, and runtime health checks measure something else entirely. Combining multiple signals yields safer rollout decisions.

## 13. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Bootstrap fails for missing Python before installing it | `gather_facts: true` or Python module runs before `raw` task. | Start with a `gather_facts: false` play, install Python with `raw`, then gather facts. |
| `raw` runs on the wrong distro | Playbook assumes `apt-get` while host runs another OS. | Group inventories cleanly at provisioning and use OS-specific bootstrap; never run broadly unverified. |
| Mass SSH/sudo failures | Wrong user, keys, host keys, or `become` rights. | Verify SSH and privileges on a canary with `--limit`, fix access policies first. |
| Role not found | Incorrect `roles_path` or mismatched project structure. | Check `ansible.cfg`, role location, and run `--syntax-check`. |
| Baseline updates packages unexpectedly | Uncontrolled `state: latest` or wrong inventory. | Separate baseline from patching; specify explicit package lists and inventories. |
| Patch ignores list from inventory | Same variable name in play `vars` overrides `group_vars`. | Remove default variable from play; use `default([])` only in validation expressions if needed. |
| Host reboots yet app does not recover | `reboot` checks connectivity, not business logic. | Add proper health checks, watch logs/monitoring, and define rollback criteria. |
| `--check` succeeds yet live run fails | Modules vary in dry-run support; dependencies appear only during live changes. | Test in staging, run canaries, and inspect actual outcomes and errors. |
| New team cannot operate despite right Unix user | Missing repo/Vault access, runbooks, or on-call assignment. | Hand over access, metadata, change history, dashboards, and named owners together. |
| Inventory updated yet host still shows drift | Playbook hasn't run or task was skipped by tag/limit. | Cross-check run logs, host scope, `changed`/health check outputs, and host state. |

## 14. Hands-On Practice Exercises

### Exercise A — Design Inventory and Bootstrap

Create a test Ubuntu VM with provisioned SSH/sudo access. Build an `inventory` containing only this VM, then run `ansible-inventory --graph` and `00_bootstrap.yml`. Observe the difference between the first run and a second run. Explain why `gather_facts: false` is required before Python exists and why you should not start with `--check` on a host lacking Python.

### Exercise B — Create a Repeatable Baseline

Create the `os_baseline` role per Section 5. Run `10_baseline.yml` twice on the lab VM and record which tasks report `changed` each time. Change `managed_app_dir` in the inventory to another lab path, run `--check --diff`, and explain the predicted changes.

### Exercise C — Practice Batched Patching

Run `20_patch.yml` only on a lab host, choosing low-risk packages in `approved_patch_packages` in the inventory and checking versions before/after. Practice `--syntax-check`, `--check --diff`, canary execution, and post-update verification. Describe what should happen if the health check fails. Do not intentionally induce failures on production hosts.

### Exercise D — Assemble a Handover Package

Run `30_handover_audit.yml` after baseline completes. Write a sample one-page runbook covering service owner, inventory, role source, patch schedule, health checks, secret storage location (name the system only, never record values), and recovery plan. Step into the receiving team's shoes: can you identify which hosts to inspect and whom to contact on failure without asking the role author?

### Self-Assessment Questions

1. When is `raw` needed, and why should `raw` not be used for all configuration management tasks?
2. What is the difference between `state: present` in the baseline and `state: latest` in a patch cycle?
3. Which risks do `serial: 1` and `any_errors_fatal: true` address, and what do they **not** replace?
4. Why are `--syntax-check`, `--check --diff`, `ansible.builtin.ping`, and application health checks four distinct checks?
5. Does Unix directory ownership equal ownership of a service? What additional evidence is needed during handover?
6. If a secret was previously visible to an outgoing team, why is revoking Git access alone unlikely to be enough?

## 15. References

- [Ansible — How to build your inventory](https://docs.ansible.com/ansible/latest/inventory_guide/intro_inventory.html): host groups, per-environment variables, and execution scope.
- [Ansible — Roles](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_reuse_roles.html): role structure and baseline reuse.
- [Ansible — Validating tasks: check mode and diff mode](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_checkmode.html): evaluating changes prior to execution.
- [Ansible — `ansible.builtin.raw`](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/raw_module.html): running commands before a host has Python.
- [Ansible — `ansible.builtin.apt`](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/apt_module.html): installing and updating Debian/Ubuntu packages.
- [Ansible — `ansible.builtin.reboot`](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/reboot_module.html): rebooting with post-boot connectivity checks.
- [Ansible — Managing Vault content](https://docs.ansible.com/ansible/latest/vault_guide/vault.html): protecting secret data in configurations.

**Key takeaway:** A well-managed environment needs a reproducible starting point, a controlled update cycle, and clear ownership. Ansible provides tools to describe and apply desired state; change approval, service health evaluation, and operational ownership handover must be designed as evidence-backed processes rather than a single successful playbook run.
