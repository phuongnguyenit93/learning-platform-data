# Patch Management, Change Auditing, and Revoking Automation Access

Infrastructure configuration automation with Ansible keeps many machines consistent, yet also concentrates operational impact: a single playbook running under a privileged account can install patches, restart services, or alter access rights across hundreds of hosts. Without security governance, that very automation can turn a small change into widespread downtime or allow stale access rights to persist long after someone leaves the team.

This lesson belongs to the **Security** chapter of the Ansible learning path. It connects inventories, connections, playbooks, modules, Jinja2 variables, roles/collections, Ansible Vault, pre-run change verification, and consistent multi-host operations. Its focus spans three complementary capabilities: **controlled patch management**, **change auditing and traceability**, and **revoking automation access when no longer needed**.

> **Core principle:** Having permission to run Ansible does not mean being permitted to change every host. Every patch rollout or access revocation must define **scope, approval, timing, accountable owners, execution evidence, and recovery steps**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Design a patching lifecycle from discovery and risk assessment through approval, phased rollout, and verification.
- Distinguish general package updates, security-marked updates, and category-based Windows patching.
- Write patching playbooks for Debian/Ubuntu, DNF-based systems, and Windows with scope controls, conditional checks, and appropriate reboots.
- Understand the limits of `--syntax-check`, `--check --diff`, `serial`, and relying solely on `changed` status.
- Collect an audit chain linking **Git/PR → playbook/EE version → AWX job → task/host → post-deployment state**.
- Protect logs, Vault secrets, and sensitive data during auditing.
- Inventory all access layers requiring revocation: AWX RBAC, API tokens, CI credentials, SSH keys, `sudo`, Vault passwords, and secret manager rights.
- Revoke a specific SSH key with Ansible without accidentally removing other administrative keys.
- Design an emergency workflow when an automation account is compromised or no longer authorized.

## 2. How Do the Three Pillars Connect?

```mermaid
flowchart LR
    A["Desired state source<br/>Git + PR + inventory"] --> B["Change approval"]
    B --> C["Ansible applies patches<br/>by scope/batch"]
    C --> D["Verify versions,<br/>services, and health"]
    D --> E["Audit evidence<br/>job ID + revision + results"]
    E --> F["Periodic access review<br/>and stale access removal"]
    F --> A
```

| Pillar | Central Question | Risk if Neglected |
| --- | --- | --- |
| **Patch management** | Which machines are vulnerable, which patches apply, when, and with what impact? | Lingering vulnerabilities or outages from simultaneous patching |
| **Change audit** | Who requested, who approved, what code version ran, and which hosts/tasks changed? | Unable to explain or investigate an incident |
| **Access revocation** | Which users or tools can still trigger and execute automation? | Former accounts or leaked tokens can still modify infrastructure |

The three processes are not interchangeable: **successful patching does not prove a system has zero vulnerabilities**; **logged jobs do not prove least privilege**; **deleting one API token does not guarantee SSH keys and other credentials are invalidated**.

## 3. Scoping and Assigning Accountability Before Patching

A patching plan needs a target asset sheet:

- **Assets:** hostname, inventory group, environment, OS and version, applications/services, and owner.
- **Exposure:** Internet-facing machines, critical services, sensitive data, load balancer/database dependencies.
- **Patches:** advisory/CVE or KB, severity, target packages, and expected post-patch versions.
- **Prerequisites:** repositories/WSUS, connectivity, upgrade privileges, disk space, snapshots/backups, maintenance window.
- **Governance:** requester, reviewer, approver, rollout monitor, and someone authorized to roll back.

Never assume that because a CVE is critical, **every host needs the exact same package version**. Impact depends on OS release, enabled features, vendor backports, and application environment. Cross-check vendor advisories and approved vulnerability scanner findings.

### Separating inventories by environment and OS type

```text
ansible-security/
├── inventories/
│   ├── staging/
│   │   ├── hosts.yml
│   │   └── group_vars/
│   │       ├── debian_patch.yml
│   │       ├── rhel_patch.yml
│   │       └── windows_patch.yml
│   └── production/
│       └── hosts.yml
├── playbooks/
│   ├── patch-debian.yml
│   ├── patch-rhel.yml
│   ├── patch-windows.yml
│   └── revoke-ssh-key.yml
└── collections/
    └── requirements.yml
```

This is an illustrative layout. Use a **real staging inventory controlled by your team** when practicing. If you define `debian_patch`, `rhel_patch`, and `windows_patch` groups in your inventory, make sure they reflect actual host OSes and have clear owners; group names alone do not make Ansible detect OS types.

Example `inventories/staging/hosts.yml`:

```yaml
---
all:
  children:
    debian_patch:
      hosts:
        ubuntu-lab-01:
          ansible_host: 192.0.2.10
    rhel_patch:
      hosts:
        rhel-lab-01:
          ansible_host: 192.0.2.20
    windows_patch:
      hosts:
        win-lab-01:
          ansible_host: 192.0.2.30
```

`192.0.2.x` addresses are documentation-only IPs, **not reachable real machines**. For Windows, you must also configure `ansible_connection: ansible.builtin.winrm` or `psrp` with appropriate protocols, accounts, and security settings; never blindly reuse Linux SSH settings for Windows.

## 4. Controlled Patch Management Lifecycle

A complete lifecycle consists of:

1. **Discover:** inventory machines, OS versions, and required packages/patches.
2. **Assess:** evaluate CVEs/KBs, priority, compatibility risks, and blast radius.
3. **Plan:** choose packages/patches, target versions, host lists, maintenance windows, stop conditions, and recovery steps.
4. **Review:** submit playbook, inventory, variables, and change plan via Git/PR; verify approval gates.
5. **Preflight:** run lint, syntax checks, confirm host lists, test connectivity, and use check mode where supported.
6. **Pilot:** patch a test/canary machine and inspect health checks, logs, and metrics.
7. **Rollout:** execute in batches using `serial` or host limits, monitoring every batch.
8. **Verify:** check package versions, reboot status, service health, and vulnerability scan results.
9. **Record:** store job ID, code/config revision, updated packages, hosts, timestamps, outcomes, and variances.
10. **Close:** update change tickets, handle failed hosts, track exceptions, and revoke temporary access.

**There is no universal "patch everything" command safe for every host.** Stateful services such as databases, firewalls, switches, or quorum-based clusters require platform-specific upgrade ordering and rollback procedures. A playbook with `serial: 1` only caps concurrent hosts; it does not understand load balancers, quorum, or application recovery.

## 5. Inventory Discovery and Pre-Patch Assessment

Before applying changes, gather package data using modules:

```yaml
---
- name: Inventory Linux packages and operating system
  hosts: linux_patch_candidates
  gather_facts: true
  tasks:
    - name: Collect installed package facts
      ansible.builtin.package_facts:
        manager: auto

    - name: Report OS type and discovered package count
      ansible.builtin.debug:
        msg:
          - "OS={{ ansible_facts.distribution }} {{ ansible_facts.distribution_version }}"
          - "Packages discovered={{ ansible_facts.packages | length }}"
```

Your test inventory must define `linux_patch_candidates` to run this example. `package_facts` collects **installed packages**; it does not automatically tell you which packages are vulnerable or which patches are mandatory. Package lists and versions are internal assets whose viewing access should be controlled.

Patch assessment must also incorporate:

- Distro/vendor security advisories and organization-approved scanners.
- Severity and exploitability, including whether hosts are Internet-exposed.
- Held/pinned packages and repository policies.
- Compatibility preflight results and post-update test plans.

Do not pass `security: true` to APT assuming it works like DNF: package managers and Ansible modules implement patch filtering differently.

## 6. Debian/Ubuntu: Updating Packages with `ansible.builtin.apt`

On Debian/Ubuntu, `ansible.builtin.apt` manages packages and repository caches. A **narrower** change than upgrading the entire OS is updating an approved package list:

```yaml
---
- name: Update approved packages on Debian/Ubuntu
  hosts: debian_patch
  become: true
  gather_facts: true
  serial: 1
  max_fail_percentage: 0

  vars:
    patch_approved: false
    patch_packages:
      - openssl
      - openssh-server

  pre_tasks:
    - name: Confirm Debian OS family and change approval
      ansible.builtin.assert:
        that:
          - ansible_facts.os_family == "Debian"
          - patch_approved | bool
        fail_msg: "Run only on Debian/Ubuntu after approval."

  tasks:
    - name: Update scoped packages
      ansible.builtin.apt:
        name: "{{ patch_packages }}"
        state: latest
        update_cache: true
        cache_valid_time: 3600
      register: apt_patch_result

    - name: Check whether system reboot marker exists
      ansible.builtin.stat:
        path: /var/run/reboot-required
      register: reboot_required_file

    - name: Print summary status without secrets
      ansible.builtin.debug:
        msg:
          - "Patch task changed={{ apt_patch_result.changed }}"
          - "Reboot marker exists={{ reboot_required_file.stat.exists }}"
```

### Reading the playbook

- `hosts: debian_patch` scopes the inventory group; `serial: 1` processes one host at a time.
- `max_fail_percentage: 0` halts the rollout if any host in a batch fails, though it does not replace runbooks for recovering a partially updated host.
- `patch_approved: false` **blocks execution by default**. Only authorized pipelines/change workflows supply the approval value; this is an illustrative safety guard, not a substitute for organizational RBAC or formal approvals.
- `state: latest` picks the newest version **available in configured repositories** for the named packages; their dependencies may also update.
- `update_cache` refreshes metadata; `cache_valid_time` avoids refreshing too frequently.
- `stat` checks a common Debian/Ubuntu reboot indicator; it is not universal across all Linux distros or patch types.

**Caution:** this example updates *named packages*; it neither guarantees only security patches are installed nor guarantees all CVEs are resolved. If you need `upgrade: safe`, `upgrade: full`, or `upgrade: dist`, understand their broader package/dependency impact and obtain separate change approval (see the `ansible.builtin.apt` docs at the end).

### When to reboot?

Do not reboot every host unconditionally just because `apt_patch_result.changed` is `true`. Base reboots on OS indicators/advisories and application requirements. Once reboots are separately approved, a typical task is:

```yaml
- name: Reboot Linux when policy permits and OS requires it
  ansible.builtin.reboot:
    reboot_timeout: 1800
    post_reboot_delay: 15
  when:
    - reboot_allowed | default(false) | bool
    - reboot_required_file.stat.exists
```

This is an **additional task snippet**, placed after the `stat` task in the Debian playbook; `reboot_allowed` defaults to false. `ansible.builtin.reboot` waits for the host to restart and respond, yet **does not prove the application is healthy**. Verify services, endpoints, or cluster state separately after rebooting.

## 7. DNF Systems: Filtering Security Updates

RHEL/Rocky/AlmaLinux/Fedora and other DNF-based distros use `ansible.builtin.dnf`. Unlike APT, DNF supports a `security` parameter to filter updates to advisories tagged as security-related.

```yaml
---
- name: Apply DNF security advisories
  hosts: rhel_patch
  become: true
  gather_facts: true
  serial: 1
  max_fail_percentage: 0

  vars:
    patch_approved: false

  pre_tasks:
    - name: Run only after approval on DNF-based OS
      ansible.builtin.assert:
        that:
          - ansible_facts.pkg_mgr in ['dnf', 'dnf5']
          - patch_approved | bool
        fail_msg: "Requires a DNF-based OS and patch approval."

  tasks:
    - name: Update installed packages with security advisories
      ansible.builtin.dnf:
        name: "*"
        state: latest
        security: true
        update_only: true
        update_cache: true
      register: dnf_patch_result

    - name: Summarize update transaction
      ansible.builtin.debug:
        msg: "Security patch transaction changed={{ dnf_patch_result.changed }}"
```

Notes:

- `security: true` applies with `state: latest` and relies on **repository advisory metadata**. If a repository lacks accurate advisory metadata, filtering may not reflect true security posture.
- `update_only: true` updates only already-installed packages without proactively adding unrelated packages; dependency resolution still follows package manager rules.
- `name: "*"` targets all installed packages before filtering by `security`. Never run it in production without understanding repository and patching policies.
- For DNF5 systems, ensure module support matches your `ansible-core` and distro version. Check `ansible-doc ansible.builtin.dnf` and test playbooks in a lab first.

`ansible.builtin.dnf` supports check/diff mode in documented scenarios, yet **a simulated result does not replace testing on a representative machine**; live transactions can still hit repository, dependency, disk space, or post-install script failures.

## 8. Windows: Searching and Installing Patches by Category

Windows uses `ansible.windows.win_updates` from the `ansible.windows` collection. Target machines need WinRM/PSRP, appropriate accounts, and the Windows Update service (including WSUS if your organization uses a patch management server).

### Search-only discovery step

```yaml
---
- name: Search Windows patches in lab
  hosts: windows_patch
  gather_facts: false
  tasks:
    - name: Search missing security and critical updates
      ansible.windows.win_updates:
        category_names:
          - SecurityUpdates
          - CriticalUpdates
        state: searched
      register: available_updates

    - name: Display count of found updates
      ansible.builtin.debug:
        msg: "Updates found={{ available_updates.found_update_count }}"
```

`state: searched` only searches for patches, making it ideal for planning. Target machines require accounts with appropriate permissions per module docs, and Windows Update/WSUS policies govern which updates are returned.

### Installing patches after approval

```yaml
---
- name: Patch Windows hosts one at a time
  hosts: windows_patch
  gather_facts: false
  serial: 1
  max_fail_percentage: 0

  vars:
    patch_approved: false

  pre_tasks:
    - name: Halt if change is not approved
      ansible.builtin.assert:
        that:
          - patch_approved | bool
        fail_msg: "Install Windows updates only after approval."

  tasks:
    - name: Install security and critical updates
      ansible.windows.win_updates:
        category_names:
          - SecurityUpdates
          - CriticalUpdates
        state: installed
        reboot: true
        reboot_timeout: 3600
      register: windows_patch_result

    - name: Re-verify Windows module responsiveness
      ansible.windows.win_ping:

    - name: Report count of installed updates
      ansible.builtin.debug:
        msg: "Updates installed={{ windows_patch_result.installed_update_count }}"
```

**Key difference from Linux:** `win_updates` can handle multiple reboots inside a single task when `reboot: true`. You do not automatically need an extra `win_reboot` for every update cycle. `reboot: true` is incompatible with running the module asynchronously; a patch run can take a long time. With `reboot: false`, the module can return `reboot_required` so your workflow handles reboots separately.

The module supports check mode, acting equivalently to `state: searched`, which **does not test real installation or rebooting**. Verify WSUS state, disk space, snapshots, maintenance windows, business impact, and reboot durations on staging before scaling out.

## 9. Batched Rollout, Health Checks, and Stop Conditions

`serial` limits how many hosts run concurrently:

```yaml
---
- name: Roll out changes one machine at a time
  hosts: staging_web
  serial: 1
  max_fail_percentage: 0
  gather_facts: false

  tasks:
    - name: Verify Ansible can reach machine
      ansible.builtin.ping:

    - name: Check application health endpoint on loopback
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health
        status_code: 200
        return_content: false
      register: health_result
      retries: 5
      delay: 5
      until: health_result.status == 200
      changed_when: false
```

This example **checks postconditions only** and contains no patching tasks. Integrate it into a patching workflow/role with appropriate host-level health checks. `http://127.0.0.1:8080/health` is a placeholder assuming the app listens locally; if health checks run via a load balancer or another network path, adjust accordingly.

For database clusters, control planes, or multi-replica applications:

- Size batches based on **quorum and fault tolerance**, not arbitrary host counts.
- Drain a host from load balancers before rebooting if required by procedure.
- Return a host to service only after application/replication checks pass.
- **Halt the rollout** on missed health thresholds, package failures, lost connectivity, or degraded metrics.
- Maintain snapshots/backups and realistic data-compatible rollback plans.

**A clean reboot does not prove vulnerabilities are fixed.** Verify installed package/kernel or KB versions, service state, and post-patch scanner/vendor results.

## 10. Preflight: Checking Changes Before Execution

For a proposed PR, run checks such as:

```bash
# Run in a repository with Ansible and a real inventory prepared.
git diff --check
ansible-lint playbooks/patch-debian.yml

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/patch-debian.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/patch-debian.yml --list-hosts

# Simulate on a test host only after verifying logic and authorization.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/patch-debian.yml --check --diff \
  --limit ubuntu-lab-01
```

Because the Debian example defaults `patch_approved: false`, check mode will **stop at the assertion** unless an approved value is passed. Never remove the assertion just to make CI green; build dedicated test workflows or pass a **simulation approval flag** scoped strictly to authorized labs, ensuring that flag can never auto-enable production.

| Tool | What It Checks | What It Does Not Guarantee |
| --- | --- | --- |
| `git diff --check` | Certain formatting issues in diffs | Patch safety or playbook logic correctness |
| `ansible-lint` | Quality rules and structural errors | Services stay healthy after patching |
| `--syntax-check` | Syntax and playbook parsing within supported scope | Runtime permissions and connectivity |
| `--list-hosts` | Host scope per inventory/limit | Hosts will actually respond at runtime |
| `--check` | Predicted changes from supporting modules | Real package installs, reboots, or health |
| `--diff` | Before/after details when modules support it | Not all modules emit diffs; may expose secrets |

**Warning:** tasks explicitly setting `check_mode: false` can still make live changes even when the playbook runs with `--check`. Review logic before simulating. With `register`, `when`, task dependencies, and dynamic includes, check mode predictions can diverge from live execution.

## 11. What Evidence Sources Are Needed for Change Auditing?

A trustworthy audit chain is more than a single trailing log file:

```mermaid
flowchart LR
    R["Change request / ticket"] --> P["Git PR<br/>review + approval"]
    P --> M["Commit SHA<br/>playbook + inventory"]
    M --> J["AWX/CI job ID<br/>actor + EE digest"]
    J --> E["Task/host events<br/>changed/failed"]
    E --> V["Package versions<br/>health + scanner"]
    V --> A["Reports and audit logs<br/>retained per policy"]
```

| Source | What It Supplies | Limitations |
| --- | --- | --- |
| Change ticket | Rationale, risk level, window, accountable owner | Does not verify actual commands executed |
| Git PR/commit | Diff of playbooks, inventories, desired config, reviewers | Merging does not equal deployment |
| CI/AWX Job | ID, launch type, timestamp, EE/runtime, outcome | A successful job may omit app-level verification |
| Task/host events | Which hosts/tasks changed, failed, or were unreachable | Not every module returns detailed package/CVE lists |
| Package manager/Windows Update | Transactions, package/KB install history | Depends on target host log retention |
| Monitoring/vulnerability scanner | Post-patch health and vulnerability state | Scanners can lag or lack credentials/coverage |
| Activity/audit stream | Who modified templates, credentials, schedules, or RBAC | Does not replace patch job events |

Example minimal fields for an audit record:

```json
{
  "change_id": "CHG-EXAMPLE-001",
  "environment": "staging",
  "scope": "debian_patch",
  "source_revision": "commit-sha-placeholder",
  "execution_environment": "ee-image-digest-placeholder",
  "job_id": "example-job-id",
  "requested_by": "authorized-requester",
  "approved_by": "authorized-reviewer",
  "started_at": "2030-01-15T02:00:00Z",
  "status": "example-completed",
  "verification": "post-patch-health-and-version-check"
}
```

This is an **illustrative record schema**, not an actual AWX API response. Never fabricate dummy records as patching proof. `source_revision`, `job_id`, and verification outputs must come from live systems per run.

## 12. Auditing with AWX / Automation Controller

In AWX, objects aiding change investigation include:

- **Job Template:** defines run settings, Project, Inventory, Credentials, Execution Environment, and variables.
- **Job instance:** a specific execution with ID, timestamps, status, revision, and launch metadata.
- **Job stdout/events:** detailed plays, tasks, hosts, and `ok`, `changed`, `failed`, `unreachable` statuses.
- **Activity Stream:** audit history of administrative object changes in AWX such as Job Templates, users, roles, schedules, or credentials (scope and view rights vary by version).
- **Notification records:** whether alerts were dispatched; distinct from job execution status.

Common **read-only** AWX API v2 endpoints:

```text
GET /api/v2/jobs/
GET /api/v2/jobs/{id}/
GET /api/v2/jobs/{id}/stdout/?format=txt
GET /api/v2/jobs/{id}/job_events/
GET /api/v2/jobs/{id}/job_host_summaries/
GET /api/v2/activity_stream/
```

To audit a patch rollout, answer:

1. **Which Job ID** corresponds to that rollout, and who/what launched it?
2. Which **SCM revision** and EE image/digest ran? Which inventory and variables applied?
3. **Which hosts** were targeted, and which reported changed, failed, or unreachable?
4. Were **post-job** health checks and package version or scanner checks recorded?
5. Did the AWX Activity Stream show edits to templates, permissions, or credentials right before execution?

Never treat `successful` as proof that the entire fleet is patched if hosts were missing from inventory or excluded by `--limit`. Check **coverage against the asset inventory** and track unpatched exceptions.

### Controlling logs and evidence

Never paste raw `--diff` output of secret-bearing configs into pull requests. Set `no_log: true` or `diff: false` as appropriate:

```yaml
- name: Write configuration containing secret
  ansible.builtin.template:
    src: secret.conf.j2
    dest: /etc/example-app/secret.conf
    owner: root
    group: root
    mode: "0600"
  no_log: true
  diff: false
```

These options reduce data leakage from Ansible, yet **do not replace** managing secrets in Vault/secret managers, securing artifacts, restricting log read access, and enforcing retention policies.

For centralized logging:

- Attach change ticket ID, commit SHA, job ID, environment, and EE version metadata.
- Log only fields necessary for auditing; omit tokens, keys, and sensitive outputs.
- Enforce RBAC, encryption in transit/at rest, retention, and backups per policy.
- Distinguish **job events**, **AWX admin activity**, **OS logs**, and **application logs**; no single source covers everything.

## 13. Tracing Automation Access: More Than One SSH Key

Access to run Ansible spans multiple layers:

| Layer | Example Privilege / Secret | Where to Revoke |
| --- | --- | --- |
| Human identity | SSO user, org/team membership, groups | Identity provider and AWX/Controller |
| AWX permissions | Execute on Job Template, Use on Credential, Admin on Inventory | RBAC/role assignments and inheritance |
| API access | OAuth tokens, integration tokens, application credentials | AWX token/application management |
| CI/CD | Runner identities, pipeline secrets, deploy keys, service connections | CI/CD platform and secret manager |
| Linux SSH | Public keys in `authorized_keys`, certificates, accounts | Managed hosts and CA/identity provider if used |
| Escalation rights | `sudo`/`become`, admin groups, PAM policies | OS / identity service |
| Windows | Local/domain accounts, WinRM/PSRP rights, certificates | Windows / AD / Entra / identity service |
| Vault | Vault passwords, key files, password clients | Secret manager, Vault ID/password lifecycle |
| Cloud/network | IAM roles, API keys, router accounts, tokens | Cloud IAM, network devices, or related platforms |
| Schedules/workflows | Job Template schedules, event triggers, webhooks | AWX, CI, event-driven automation |
| Execution environment | Registry pull rights, runtime service accounts | Registry / container runtime / automation platform |

Someone removed from a team may **still hold access via Organization-level roles**, or still have an active token. Likewise, deleting a credential from AWX does not remove its public key from `authorized_keys` across hundreds of hosts.

**Access revocation is a verified multi-step workflow**, not a single "Remove user" button.

## 14. Revocation Principles: Scope, Disable, and Prove

When personnel leave a project, a service account is compromised, or a CI platform changes, follow this sequence:

1. **Identify the principal:** user/service account, token IDs, SSH public key fingerprints, credential IDs, scopes.
2. **Map all permissions:** direct grants, inherited Team/Organization roles, OS, cloud, Git, and secret rights.
3. **Assess dependencies:** schedules, active jobs, pipelines, webhooks, applications relying on the credential.
4. **Stop new triggers:** disable/update schedules, tokens, and CI integrations as authorized.
5. **Revoke each access tier:** RBAC, OAuth tokens, SSH keys, sudo/WinRM, secret managers, cloud IAM.
6. **Rotate secrets:** if credentials may have been viewed or copied—never merely delete UI records.
7. **Verify:** confirm the old identity can no longer launch jobs or log in, while legitimate services still function.
8. **Record evidence:** approver, permission types, assets, timestamp, outcome, and exceptions.

**Timing matters:** deleting a token stops new requests, yet does not necessarily terminate an in-flight job or open SSH session. For severe exposure, apply incident procedures: terminate active sessions per policy, review logs, assess impact, and restore valid services.

Never begin revocation by deleting **the sole credential Ansible needs to connect and remove access on managed hosts**. Doing so can lock out your remediation channel. Prepare and verify an independent authorized administrative path first.

## 15. Revoking a Specific SSH Public Key with Ansible

`ansible.posix.authorized_key` from the `ansible.posix` collection adds or removes SSH keys for a user. It is particularly helpful when revoking automation access across many Linux hosts.

Example `playbooks/revoke-ssh-key.yml`:

```yaml
---
- name: Revoke one specific unauthorized SSH public key
  hosts: ssh_revoke_targets
  become: true
  gather_facts: false
  serial: 1

  vars:
    revoke_approved: false
    revoked_account: deploy_bot
    revoked_public_key: "ssh-ed25519 AAAA_PLACEHOLDER_PUBLIC_KEY revoked-example"

  pre_tasks:
    - name: Require approved revocation decision
      ansible.builtin.assert:
        that:
          - revoke_approved | bool
          - revoked_account | length > 0
          - revoked_public_key.startswith('ssh-ed25519 ')
        fail_msg: "Do not revoke keys without approval."

  tasks:
    - name: Remove the exact public key from user authorized_keys
      ansible.posix.authorized_key:
        user: "{{ revoked_account }}"
        key: "{{ revoked_public_key }}"
        state: absent
        exclusive: false
```

**Example cannot run verbatim:** `AAAA_PLACEHOLDER_PUBLIC_KEY` is not a valid SSH key. In an authorized environment, provide **the complete real public key with verified fingerprint** from an approved source—never guess from comments or usernames.

Why these settings matter:

- `state: absent` removes a single key, avoiding error-prone shell commands that wipe the entire file.
- `exclusive: false` prevents removing other keys managed outside this task. The default behavior of `exclusive` can vary across versions; **always state it explicitly** when revoking individual keys.
- `user: deploy_bot` specifies the Linux account owning `authorized_keys`, not an AWX username or approver.
- `serial: 1` limits blast radius and helps ensure management access is not lost fleet-wide.
- Requires **an independent administrative credential** with host access; if the playbook uses the same key it removes, subsequent Ansible runs may lose connectivity.

Before live execution:

```bash
ansible-galaxy collection list
ansible-doc ansible.posix.authorized_key

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/revoke-ssh-key.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/revoke-ssh-key.yml --list-hosts
```

After approval, test on a single staging host, confirm the key is gone from `authorized_keys`, and verify **remaining management access still works** before expanding. Removing a public key does not immediately terminate an **already open** SSH session.

### What if an entire account must be retired?

Do not delete an account immediately if files, cron jobs, systemd services, or tasks depend on it. Options include locking the account, expiring it, revoking sudo, transferring file ownership, updating services, and deleting only after dependencies are cleared. Each step requires dedicated playbooks/roles and verification.

## 16. Revoking Access in AWX / Automation Controller

AWX uses **Role-Based Access Control (RBAC)**. Users may hold direct permissions on Job Templates or inherit them through Teams and Organizations. To cut off automation launch capabilities completely:

1. List all resources and roles held by the user, including **Execute**, **Admin**, **Use credential**, and inherited roles.
2. Remove direct role assignments and stale team memberships.
3. Check for Organization-level roles or System Administrator/Auditor assignments.
4. Audit service accounts or machine identities launching jobs via API instead of the UI.
5. Verify using a low-privilege or revoked test identity under approved test procedures—never use production accounts for mock tests.

AWX RBAC models have evolved across versions; newer releases may use **DAB RBAC** with dedicated role-assignment endpoints, while older versions use API role associations. **Never hardcode role-removal endpoints from one AWX version onto another** without checking the running system's API browser or docs.

### Removing a role does not remove a credential

One credential may be shared by multiple legitimate Job Templates. Revoking **one user's** access does not necessarily mean deleting a shared credential; if the secret was exposed or that user could read it through another path, **rotate the secret** and update legitimate jobs. Conversely, changing only a credential's password while leaving broad Execute/Admin roles intact fails to complete revocation.

## 17. Revoking AWX API Tokens and CI Permissions

Tokens can launch jobs without interactive UI login. When a token is leaked, unowned, or no longer needed:

- Identify token ID, associated application, owner user, scope (`read`/`write`), and recently triggered jobs.
- Disable or delete the token via approved AWX administration mechanisms.
- Confirm the old token no longer authenticates to the API; never print real tokens in logs or screenshots.
- Rotate external credentials if the token operated alongside other secrets.
- Verify pipelines have migrated to a new least-privilege identity.

AWX API v2 supports **DELETE** on `/api/v2/tokens/{id}/` to revoke a token by ID when the caller is authorized, alongside corresponding OAuth revocation mechanisms. This is a **destructive access change**, so no live DELETE command is given here; operators must confirm exact token IDs and follow change procedures.

For CI/CD, revocation reaches beyond AWX:

| System | Example Changes Needed |
| --- | --- |
| Git provider | Revoke deploy keys, app installations/tokens, branch permissions |
| CI/CD | Delete or rotate secrets, replace service connections, block legacy runners/workflows |
| Secret manager | Revoke policies/roles, token leases, rotate shared passwords/keys |
| Container registry | Revoke pull/push rights for unauthorized EE images |
| Managed hosts | Remove public keys, restrict accounts and sudoers/WinRM |
| Cloud/Network | Revoke IAM roles, API tokens, device admin accounts |
| AWX | RBAC, OAuth/API tokens, schedules, credentials, webhooks |

**Disabling a schedule is not the same as revoking execute access.** Authorized users or API tokens can still trigger runs manually or via CI until RBAC and tokens are updated.

## 18. Ansible Vault: Rekeying Differs from Secret Rotation

Ansible Vault protects encrypted contents stored in Git. Distinguish clearly between:

| Action | Result | What It Does Not Do Automatically |
| --- | --- | --- |
| `ansible-vault rekey` | Changes the password/key encrypting the Vault file | Does not change SSH/DB/API passwords stored inside the file |
| Rotate actual password/API key | Replaces the secret accepted by the target system | Does not update every Vault file or CI credential automatically |
| Update Vault file and CI secrets | Syncs the new secret for legitimate jobs | Does not revoke users or other tokens |

Example rekey syntax in an authorized environment:

```bash
ansible-vault rekey \
  --vault-id old@prompt \
  --new-vault-id new@prompt \
  group_vars/all/vault.yml
```

**Example only showing how to re-encrypt an encrypted file.** Verify Ansible version, Vault ID delivery, and file paths before running. After rekeying, pipelines must be updated with the new Vault password; otherwise they lose access to read encrypted data. Never put Vault passwords in CLI arguments, Git, or stdout.

If a service account's SSH password leaked, change the **actual SSH password** in the identity system and update the secret Ansible reads. Rekeying Vault alone leaves the old SSH password valid on managed nodes.

## 19. Incident Response When Automation Credentials Are Compromised

Emergencies demand speed without losing auditability:

```mermaid
flowchart TD
    A["Suspected leak of token/key/credential"] --> B["Log incident<br/>and suspected scope"]
    B --> C["Block new triggers<br/>tokens, schedules, CI"]
    C --> D["Preserve evidence<br/>job logs, activity, access logs"]
    D --> E["Revoke access at source<br/>RBAC, SSH, IAM, secrets"]
    E --> F["Rotate secrets and issue<br/>controlled replacement identity"]
    F --> G["Verify old access fails<br/>valid services remain healthy"]
    G --> H["Monitor and update<br/>incident/change record"]
```

Actions requiring close coordination with security/incident response teams:

- When a token is actively exploited, **blocking new access immediately** may take priority over full log collection; follow your organization's order of operations.
- Preserve job history, API access logs, Git/CI audit logs, and permission-change logs before retention cleanup deletes them.
- Identify jobs executed during the exposure window and potentially impacted hosts; check for drift or IOCs with security tooling.
- Never delete accounts or images blindly in ways that destroy forensic evidence.
- Terminate active sessions, disable host accounts, or isolate runners alongside revoking tokens when warranted.

**Completing revocation does not mean the system is clean.** If compromised privileges altered host configurations, assess machine state and re-apply trusted configurations or recover per approved incident playbooks.

## 20. Practical Scenario: Patching 30 Machines and Retiring an Old Deploy Bot

Suppose an operations team must update critical packages on **30 Linux staging machines** while replacing a legacy CI bot `deploy_bot_old` with a new least-privilege bot.

### Before the change

- Open a change record with the exact inventory of 30 hosts and package/advisory list.
- Review Git/PRs: patching playbook, `patch_approved` variable, reboot/health logic, CI rights.
- Provision the new bot; verify it connects to staging and the AWX Job Template under least privilege.
- Inventory the legacy bot's public key fingerprint, AWX API token, CI secrets, Vault references, and schedules.

### During the change window

1. Run lint, syntax checks, and `--list-hosts`, confirming all 30 hostnames.
2. Patch one canary host using `--limit` and run post-reboot health checks.
3. Roll out in batches, stopping on health or package transaction failures.
4. Verify vulnerability posture and services; record any unpatched hosts.
5. Disable the legacy bot's schedules/tokens and cut pipelines over to the new bot.
6. Revoke the legacy bot's `authorized_keys` across hosts after confirming alternate access works.
7. Audit sudo, AWX RBAC, cloud IAM, registry, and secret manager rights; rotate any potentially exposed secrets.

### After the change

Minimum verification records:

| Verification Item | Expected Evidence |
| --- | --- |
| All 30 hosts covered? | Reconcile asset inventory against AWX job/host summaries |
| Patches actually installed? | Package/KB versions and scanner or vendor verification |
| Services recovered? | Health endpoints, metrics, alert status |
| Who approved? | Change record, PR reviewers, launch identity |
| Can old bot still launch jobs? | RBAC/token checks on legacy identity |
| Can old bot still SSH? | Authorized verification of key/account denial |
| Does new bot work? | Test job on staging under least privilege |
| Any host/secret exceptions? | Exception list, owner, and remediation deadline |

If the old bot can no longer launch AWX Job Templates yet still has an SSH key on 30 hosts, **revocation is incomplete**. If 28 hosts patched while 2 were unreachable, **patching has not reached 100% coverage** even if the playbook finished without failing the rest.

## 21. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "`state: latest` installs only security patches." | APT/DNF behave differently; `latest` normally selects the newest package version in repositories, not security advisories exclusively. |
| "`security: true` works with every package module." | It is a documented DNF option and does not translate directly to APT or Windows. |
| "`--check --diff` passing means rebooting is safe." | Check mode predicts only partially; live reboots and app health require real testing. |
| "`serial: 1` protects every cluster." | You must still account for quorum, dependencies, load balancers, and failure recovery. |
| "AWX job `successful` means all CVEs are patched." | Reconcile asset coverage, live versions, advisories, and scanner results. |
| "`git revert` rolls back a patch." | `git revert` only changes desired source code; package/OS rollback may be difficult or require backups/restores. |
| "Enabling `no_log` keeps all secrets safe." | Other logs, CI artifacts, secret managers, host files, and access controls still apply. |
| "Deleting an AWX user revokes all automation rights." | Check API tokens, SSH, CI, IAM, Vault, inherited RBAC, and active sessions. |
| "`ansible-vault rekey` invalidates old service passwords." | Rekey changes Vault encryption, not credentials accepted by target services. |
| "Disabling a schedule stops the bot from running playbooks." | Bots can still launch via API, UI, or CI while tokens and RBAC remain active. |

## 22. Exercises and Self-Check Questions

### Exercise A — Security patch planning

A team manages 12 Rocky Linux machines using DNF, 8 Ubuntu machines, and 5 Windows machines. Maintenance rules permit taking down at most one application host at a time.

**Task:** determine how to split playbooks and define change closure criteria.

**Hint:** Group by OS using `dnf` (optionally `security: true` if advisory metadata is available), `apt` (targeted packages per plan), and `win_updates` (by category). Use canary and application-aware batching, evaluate reboots, run health checks, and reconcile successful hosts against the asset list. Close the change only with version/KB and health evidence while tracking remaining exceptions.

### Exercise B — Job succeeded yet evidence is incomplete

AWX reports `successful` after running an apt playbook across 20 machines. Next-day CVE reports still flag 3 unpatched hosts.

**Question:** what should you check first?

**Hint:** Inspect inventory, `--limit`, host summaries, unreachable/skipped hosts, live package versions, repository state, scanner refresh timing, and whether the job ran the right commit/EE. Never assume the scanner is wrong or patching is 100% complete from job status alone.

### Exercise C — Bot revocation

The team deletes the AWX API token for `legacy_ci_bot`, yet the user still has an SSH public key in `authorized_keys` and secret manager permissions.

**Question:** can full access revocation be declared?

**Hint:** No. Audit every access layer, remove the specific SSH key using an alternate admin path, revoke secret manager policies/tokens, and inspect RBAC/team inheritance, CI integrations, and active sessions. Verify with before/after access inventories.

### Exercise D — Self-lockout risk during revocation

A playbook revoking `deploy_bot` currently uses **the exact SSH key being removed** to connect to 100 hosts.

**Question:** what is the risk and how do you handle it?

**Hint:** After removing the key on the initial hosts, later connections or verification steps may fail. Provision and test an independent admin account/credential first, revoke in batches, confirm admin access remains intact, and scale only after canary success.

### Quick questions

1. Why retain commit SHA, job ID, and post-patch package checks together?
2. Why can `win_updates` take much longer than typical Ansible tasks?
3. Which parameters should `ansible.posix.authorized_key` with `state: absent` specify explicitly to avoid deleting the wrong keys?
4. Does deleting a Vault password rotate database passwords automatically?
5. What should be done if a job is already running when the API token that launched it is revoked?

**Answers:** (1) Each proves a distinct layer: source code, execution instance, and live host state. (2) It downloads and installs multiple KBs and may perform multiple reboots. (3) `user`, the exact verified `key`, and `exclusive: false`, alongside accurate inventory/limit controls. (4) No; database credentials must be rotated separately. (5) Follow incident response: inspect active jobs/hosts and session state, cancel the job or isolate access; revoking a token does not automatically kill running jobs.

## 23. Checklist Before Closing a Patching and Revocation Cycle

- [ ] Verified asset inventory and exact staging/production scope.
- [ ] Documented advisory/CVE/KB, priority, deadline, and accountable owner.
- [ ] Completed PR/review, change approval, window scheduling, and stop conditions.
- [ ] Reviewed `hosts`, `--limit`, `serial`, `become`, and reboot-capable tasks.
- [ ] Ran lint/syntax checks, verified hosts, and used check/diff safely where appropriate.
- [ ] Patched canary, measured application health, and confirmed recovery readiness.
- [ ] Rolled out patches in batches with coverage and exceptions recorded.
- [ ] Captured post-change package/KB versions, reboot checks, and scanner results.
- [ ] Retained commit SHA, job ID, host/task events, approval records, and logs.
- [ ] Enforced access controls and retention on logs, Vault files, and sensitive data.
- [ ] Mapped RBAC, tokens, SSH keys, sudo/WinRM, CI, cloud IAM, and secret managers.
- [ ] Verified an alternate admin path before removing active keys or credentials.
- [ ] Disabled new triggers and revoked stale rights across every system.
- [ ] Rotated potentially exposed credentials without confusing Vault rekey with secret rotation.
- [ ] Verified the old identity can no longer launch jobs or log in within scope.
- [ ] Verified legitimate jobs/services still work and no unowned exceptions remain.

## Key Takeaways

- **Patch management** is a verified workflow: discover → assess → approve → canary → rollout → verify → record.
- **APT, DNF, and Windows Update behave differently.** Choose modules and update filters by OS, repository metadata, and organizational policy.
- **Auditing requires linking multiple evidence layers:** Git/PRs, AWX/CI jobs, host/task events, package history, health checks, and scanners.
- **Access revocation must cover both control plane and managed nodes:** AWX RBAC/tokens, CI, SSH, sudo, WinRM, Vault, and cloud IAM.
- **Rekeying Vault differs from rotating secrets**, disabling schedules differs from revoking execute rights, and reverting Git differs from rolling back OS patches on hosts.
- **Automation safety comes from scope limits, approvals, least privilege, and post-checks**, never from a single flag or module.

### References

- [Ansible — ansible.builtin.apt](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/apt_module.html): Debian/Ubuntu updates and upgrade modes.
- [Ansible — ansible.builtin.dnf](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/dnf_module.html): `security`, `update_only`, and package metadata.
- [Ansible — ansible.windows.win_updates](https://docs.ansible.com/projects/ansible/latest/collections/ansible/windows/win_updates_module.html): categories, search, reboot, permissions, and check-mode limits.
- [Ansible — ansible.builtin.reboot](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/reboot_module.html): rebooting and waiting for reconnection.
- [Ansible — ansible.posix.authorized_key](https://docs.ansible.com/projects/ansible/latest/collections/ansible/posix/authorized_key_module.html): revoking specific keys and `exclusive` warnings.
- [Ansible — Validating tasks with check and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): simulation capabilities and limits.
- [Ansible AWX — Role-Based Access Controls](https://docs.ansible.com/projects/awx/en/24.6.1/userguide/rbac.html): authorization and role assignment models.
- [Ansible AWX — Token-Based Authentication](https://docs.ansible.com/projects/awx/en/24.6.1/administration/oauth2_token_auth.html): API tokens, scopes, and revocation.
- [Ansible AWX — Activity Stream](https://docs.ansible.com/projects/awx/en/24.6.1/userguide/main_menu.html): administrative object change logs.
- [Ansible — Protecting sensitive data with Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html): encrypting and managing Vault passwords.
