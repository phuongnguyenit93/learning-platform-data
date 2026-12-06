# Promoting Verified Configuration Through Staging Before Production

When using Ansible in CI/CD, the goal is not merely running `ansible-playbook` automatically on every commit. Far more important is **promoting the exact change verified in staging to production**, backed by test evidence, approval controls, clear blast-radius limits, and a recovery path when incidents occur. A playbook succeeding on a laptop does not prove the new configuration fits production.

This lesson belongs to the **CI/CD Integration** chapter of the Ansible infrastructure configuration management module. Skills in inventory, connections, playbooks, modules, Jinja2 variables, roles, collections, Ansible Vault, and pre-apply checks combine into a consistent multi-host configuration release process, from static validation through staging to production.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain what **promotion** means and how it differs from arbitrarily re-running a playbook against production.
- Distinguish **what must stay immutable** (Git commit, playbook/role code, tool versions, artifacts) from **what may differ by environment** (inventory, hostnames, endpoints, secrets).
- Design a pipeline covering static checks, predicted-change previews, staging apply, real-world verification, approval, and batched production rollout.
- Establish **evidence and gates** so production deployment proceeds only after staging meets predefined criteria.
- Write Ansible playbooks with input validation, post-checks, and stop conditions, while understanding the limits of `--check`, `--diff`, and task statuses.
- Prepare plans for drift detection, rollback, and secret management across environments.

## 2. Promotion Is Not Copying Staging Verbatim to Production

**Promotion** advances **the exact same validated source change** from one environment to the next under a controlled process. With Infrastructure as Code and Ansible, what gets promoted is primarily **playbook/role/template code**, collection/Execution Environment versions, and release metadata—not staging's rendered files or secrets.

| Component | Keep Identical When Promoting? | Reason |
| --- | --- | --- |
| Git commit of playbooks/roles/templates | **Yes** | Ensures the exact reviewed and tested code runs |
| Collection/`ansible-core` and EE image versions | **Yes, per release contract** | Minimizes execution-environment differences |
| Application artifacts or package versions/digests tied to the change | **Yes, if deployed with the change** | Avoids rebuilding different contents for production |
| Staging vs. production host inventories | **No** | Environments have distinct machines, networks, and host counts |
| Environment-specific parameters | **May differ, but must be controlled** | Hostnames, URLs, sizing, ports, or operational settings differ |
| Staging vs. production passwords/tokens | **Must be separate** | Bounds privileges and blast radius if a secret leaks |
| Approval rights and change windows | **Differ per policy** | Production typically requires stricter governance |

Example of the same Jinja2 template producing two different files:

~~~jinja2
# templates/widget.ini.j2
[service]
environment={{ deploy_environment }}
port={{ widget_port }}
upstream={{ widget_upstream }}
~~~

In staging, `widget_upstream` may point to a test endpoint; in production, it points to the live service. What remains invariant is the **template, Ansible logic, and variable contract**, not staging's endpoint value. A passing staging run proves the source works **with the staging data and conditions used**; it does not automatically prove every production-specific parameter is correct.

## 3. A Reliable Configuration Release Identity

Establish a **configuration release identity** for every change:

~~~text
Configuration release
  ├── Git commit SHA          : playbook/role/template version
  ├── Execution Environment   : verified image digest/version
  ├── ansible-core            : version inside the EE
  ├── collections/roles       : locked versions or contents
  ├── input schema            : required variables and valid ranges
  ├── environment             : staging / production
  ├── inventory reference     : approved target host set
  ├── test evidence           : static + staging + post-check
  └── approval/change ID      : who approved promotion and when
~~~

**A Git SHA alone is not a complete snapshot of an execution.** If CI pulls the latest collection version, runs an updated tool image, or reads templates from a moving branch, the same SHA can still behave differently. Lock or record **every runtime factor that affects execution**.

For example:

~~~bash
git rev-parse HEAD
ansible --version
ansible-galaxy collection list
~~~

In real CI, use the exact commit SHA confirmed by job checkout (never a branch name like `main` in place of a commit), and record the EE image digest and dependency versions. If the process consumes artifacts outside Git, reference them by **immutable digest or version**; never use `latest` as a promise that staging and production run identical contents.

## 4. Repository Structure Supporting Promotion

~~~text
ansible-config/
├── ansible.cfg
├── execution-environment.yml
├── requirements.yml
├── inventories/
│   ├── staging/
│   │   ├── hosts.yml
│   │   └── group_vars/
│   │       └── web.yml
│   └── production/
│       ├── hosts.yml
│       └── group_vars/
│           └── web.yml
├── playbooks/
│   ├── configure-web.yml
│   ├── verify-web.yml
│   └── templates/
│       └── health.conf.j2
└── ci/
    └── pipeline-definition       # Illustrative name: CI config per platform
~~~

Each inventory contains **strictly the hosts of that environment**. When sharing code with production, never place production secrets directly in Git or in the same password source as staging. With multiple roles/collections, `requirements.yml` and EE definitions become part of the pinned inputs for promotion.

### 4.1. Staging Inventory

~~~yaml
# inventories/staging/hosts.yml
---
all:
  children:
    web:
      hosts:
        stage-web01.example.invalid:
          ansible_host: 192.0.2.21
        stage-web02.example.invalid:
          ansible_host: 192.0.2.22
~~~

~~~yaml
# inventories/staging/group_vars/web.yml
---
deploy_environment: staging
widget_port: 18080
widget_upstream: https://api.staging.example.invalid
~~~

### 4.2. Production Inventory

~~~yaml
# inventories/production/hosts.yml
---
all:
  children:
    web:
      hosts:
        prod-web01.example.invalid:
          ansible_host: 198.51.100.21
        prod-web02.example.invalid:
          ansible_host: 198.51.100.22
        prod-web03.example.invalid:
          ansible_host: 198.51.100.23
~~~

~~~yaml
# inventories/production/group_vars/web.yml
---
deploy_environment: production
widget_port: 18080
widget_upstream: https://api.example.invalid
~~~

Addresses and domains here are for documentation only and do not point to real infrastructure. Real inventories must use authorized hosts with valid connectivity and recovery paths. Differences between staging and production hostnames, upstreams, or scale are intentional, yet every difference must be reviewed as a **controlled environment input**.

## 5. Required Gates Before Production

A promotion pipeline typically passes through these control gates:

| Gate | Action | Required Output |
| --- | --- | --- |
| **G1 – Source review** | Pull request, review playbooks/templates/vars, check permissions | Approved commit, no leaked secrets |
| **G2 – Static checks** | YAML parsing, `ansible-lint`, `--syntax-check`, inventory inspection | Zero deployment-blocking errors |
| **G3 – Change preview** | `--check --diff` on staging where suitable | Expected change scope understood |
| **G4 – Staging apply** | Execute exact commit/EE on staging | Playbook succeeds with no critical failures |
| **G5 – Staging post-check** | Check services, ports, TLS/APIs, functional behavior | Technical and business criteria met |
| **G6 – Approval** | Review evidence, host scope, change window, rollback plan | Auditable decision authorizing production |
| **G7 – Production pre-check** | Check hosts, drift, dependencies, backups, plan | Real conditions confirmed safe to apply |
| **G8 – Production canary/rollout** | Apply in batches with health gates | Zero failed batches; post-check evidence captured |
| **G9 – Closure** | Summarize status, archive evidence, update source of truth | Traceable change with clear ownership |

**Never use `--check` output alone to satisfy G4/G5.** Check mode does not perform full host modifications or prove services reloaded the new config. Staging must include **real apply and real post-checks** in an authorized environment.

## 6. Static Checks and Change Previews Before Staging

After checking out the exact commit in a dependency-locked Ansible environment:

~~~bash
# Inspect target hosts to be affected
ansible-inventory -i inventories/staging/hosts.yml --graph

# Validate playbooks against pinned lint rules
ansible-lint playbooks/configure-web.yml playbooks/verify-web.yml

# Parse playbook syntax
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --syntax-check

# Preview changes before apply (where modules support it)
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --check --diff
~~~

`ansible-lint` must be installed and configured per project policy. Commands succeed only when playbooks/templates exist, dependencies are installed in the EE/runner, and inventories can connect where host interaction is needed.

Read diffs **for business impact**: changing one port, one ACL, or one Jinja2 variable in a template can affect multiple applications despite a single-line diff. Watch for out-of-scope edits, unexpected hosts, or invalid variable values.

**Protecting diffs:** `--diff` can display file and template contents, including sensitive data. Tasks touching secrets need `no_log: true`, restricted CI log viewing, and must avoid uploading raw outputs as public artifacts.

## 7. Example: Verifying Web Configuration in Staging Before Production

Consider a lab example using Linux with Nginx and `systemd`, with SSH access ready. The goal is configuring **a sample health endpoint on port 18080**, not deploying a full business app. It shows how to tie a playbook revision to a configuration apply and verify behavior after reload.

### 7.1. Shared Template for Both Environments

Create `playbooks/templates/health.conf.j2`:

~~~nginx
server {
    listen {{ widget_port }};
    server_name _;

    location = /health {
        default_type text/plain;
        add_header Cache-Control "no-store";
        return 200 "ready";
    }
}
~~~

This sample endpoint returns a static string to illustrate **Nginx configuration readiness**; it does not prove `widget_upstream` or a real application works. For real systems, add true readiness/health probes and end-to-end checks.

### 7.2. Apply Playbook with Validation and Local Post-Checks

Create `playbooks/configure-web.yml`:

~~~yaml
---
- name: Configure web and verify changes on each host
  hosts: web
  become: true
  gather_facts: false
  serial: 1
  any_errors_fatal: true

  vars:
    config_revision: "{{ lookup('ansible.builtin.env', 'CONFIG_REVISION') }}"

  pre_tasks:
    - name: Ensure promotion inputs are valid
      ansible.builtin.assert:
        that:
          - config_revision is match('^[0-9a-fA-F]{40}$')
          - deploy_environment in ['staging', 'production']
          - (widget_port | int) >= 1024
          - (widget_port | int) <= 65535
        fail_msg: "Missing revision or invalid environment variables"

  tasks:
    - name: Ensure nginx is installed
      ansible.builtin.package:
        name: nginx
        state: present

    - name: Ensure nginx is running
      ansible.builtin.systemd_service:
        name: nginx
        enabled: true
        state: started

    - name: Render configuration from approved commit
      ansible.builtin.template:
        src: templates/health.conf.j2
        dest: /etc/nginx/conf.d/widget-health.conf
        owner: root
        group: root
        mode: "0644"
        backup: true
      notify: Reload nginx

    - name: Validate nginx config syntax before reload
      ansible.builtin.command: nginx -t
      changed_when: false

    - name: Flush handlers before testing the service
      ansible.builtin.meta: flush_handlers

    - name: Wait for HTTP port on host
      ansible.builtin.wait_for:
        host: 127.0.0.1
        port: "{{ widget_port }}"
        timeout: 30

    - name: Verify response from applied configuration
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ widget_port }}/health"
        status_code: 200
        return_content: true
        timeout: 5
      register: local_health
      changed_when: false
      retries: 6
      delay: 5
      until: >-
        (local_health.status | default(0)) == 200 and
        (local_health.content | default('') | trim) == 'ready'

    - name: Record configuration revision after post-check succeeds
      ansible.builtin.copy:
        dest: /etc/nginx/widget-config-revision
        content: "{{ config_revision }}\n"
        owner: root
        group: root
        mode: "0644"

  handlers:
    - name: Reload nginx
      ansible.builtin.systemd_service:
        name: nginx
        state: reloaded
~~~

**Analysis:**

1. `CONFIG_REVISION` must be a 40-character commit SHA confirmed by CI after checkout, not a string guessed manually.
2. The inventory determines which hosts and environment variables load; templates and playbooks remain identical between staging and production.
3. Configuration is written, then `nginx -t` checks syntax prior to reload; the handler fires only if the template changed.
4. `meta: flush_handlers` ensures Nginx applies the config **before** `wait_for` and `uri` probe it.
5. Once health passes, the revision file records **the commit this playbook successfully applied under current checks**.
6. `serial: 1` bounds per-host impact; a failure on one host halts continuation via `any_errors_fatal`, though it does not automatically revert old files.

**Important template caveat:** `widget-config-revision` is an operational marker written by Ansible, **not cryptographic proof**, and does not replace real application version checks. If Nginx does not include `/etc/nginx/conf.d/*.conf`, or port 18080 is already occupied, adjust and verify beforehand. If `nginx -t` fails after the template was written, the on-disk file may have changed even though the running process keeps the old config; production playbooks should use candidate validation, restorable backups, and tested rollback runbooks.

### 7.3. Passing the Revision During Staging

Bash shell example:

~~~bash
# Run after CI checks out the exact release commit
export CONFIG_REVISION="$(git rev-parse HEAD)"

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --syntax-check

# Staging stage: real apply after diff review/approval
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml
~~~

Running a second time with the same revision and variables helps verify idempotency: when state already matches, most tasks return `ok`. Still inspect individual module outputs and note any tasks that remain `changed` due to metadata or runtime conditions.

## 8. Verify-Only Playbook: Evidence to Authorize Promotion

A standalone verification playbook should never modify configuration itself. It can run post-apply, while awaiting production approval, or during incident investigation.

Create `playbooks/verify-web.yml`:

~~~yaml
---
- name: Verify web configuration for a tested revision
  hosts: web
  gather_facts: false
  serial: 1

  vars:
    config_revision: "{{ lookup('ansible.builtin.env', 'CONFIG_REVISION') }}"

  tasks:
    - name: Read revision written by apply playbook
      ansible.builtin.slurp:
        src: /etc/nginx/widget-config-revision
      register: revision_file

    - name: Confirm exact commit applied
      ansible.builtin.assert:
        that:
          - (revision_file.content | b64decode | trim) == config_revision
        fail_msg: "Host has not recorded the expected promotion revision"

    - name: Check health from the host itself
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ widget_port }}/health"
        status_code: 200
        return_content: true
        timeout: 5
      register: health
      changed_when: false
      retries: 6
      delay: 5
      until: >-
        (health.status | default(0)) == 200 and
        (health.content | default('') | trim) == 'ready'
~~~

Run against staging:

~~~bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/verify-web.yml
~~~

**Limitation note:** the revision marker only proves the file saved by automation once the **example's** health check passed; it does not verify every dependency or the integrity of every config file. Real playbooks should verify rendered config data, service versions, applications, and critical connectivity paths—optionally adding config checksums/hashes or release-system signatures.

### 8.1. Checking from a User-Like Path

Passing on localhost does not prove TLS, DNS, firewalls, or load balancers work. Add external probes from outside the host or from a test runner with appropriate network reachability:

~~~yaml
# Task running in a play targeting localhost / CI test runner
- name: Probe HTTPS endpoint from authorized runner
  ansible.builtin.uri:
    url: "{{ public_health_url }}"
    method: GET
    status_code: 200
    validate_certs: true
    timeout: 10
    return_content: true
  register: public_health
  changed_when: false
  retries: 3
  delay: 5
  until: (public_health.status | default(0)) == 200
~~~

`public_health_url` is supplied by the environment, such as a real staging HTTPS URL with a trusted certificate. This task does not replace TLS/LB configuration checks; it verifies reachability from the runner's vantage point. If the URL hits a load balancer serving multiple backends, HTTP 200 does not prove every backend updated; combine per-host probes, version/config markers, and telemetry.

## 9. Designing a Staged CI/CD Pipeline

Overall flow:

~~~text
Reviewed Git commit
        |
        v
Static: YAML, lint, syntax, inventory preview
        |
        v
Staging pre-check + --check/--diff
        |
        v
Staging apply with exact commit/EE
        |
        v
Staging post-check: service, API, version, smoke tests
        |
      Gate PASS? ---- No ---> Halt, report error, fix on new branch/commit
        |
       Yes
        |
        v
Save evidence + production approval + change window
        |
        v
Prod pre-check: drift, permissions, backups, plan, inventory
        |
        v
Prod canary -> post-check -> subsequent batches
        |
      Gate PASS? ---- No ---> Halt rollout + recover per runbook
        |
       Yes
        |
        v
Record release/config revision and close change
~~~

A **vendor-neutral pseudocode** pipeline declaration:

~~~yaml
# Pseudocode - not directly executable GitHub Actions/GitLab syntax
pipeline:
  source_commit: "<approved-git-sha>"
  execution_environment: "<locked-image-digest>"
  stages:
    - name: validate
      commands: [lint, syntax_check, preview_inventory]
    - name: staging
      commands: [precheck, check_diff, apply, verify, save_evidence]
      require_all_pass: true
    - name: production_approval
      requires: [staging_passed, authorized_approver, change_window]
    - name: production
      commands: [precheck, canary_apply, canary_verify, rollout, verify]
      stop_on_failure: true
~~~

When implementing in GitHub Actions, GitLab CI, Jenkins, or another platform, use job dependencies/`needs` so production starts **only after** staging finishes successfully; configure environment protection/manual approvals per organizational policy. Store revisions, EE checksums, host scope, sanitized check outputs, and approval decisions as immutable records/artifacts.

**Important for multi-runner CI:** if staging and production execute on different runners, ensure both check out the **exact same commit** and use the exact same verified EE image digest. Never re-run `git pull main` post-approval and accidentally ship a different commit; never let package managers auto-upgrade dependencies mid-promotion.

## 10. Locking Permissions and Secrets per Environment

A pipeline can share the same playbook while enforcing **separate secret sources**:

| Scope | What Runner/Job Receives | What It Should Not Receive |
| --- | --- | --- |
| Validate/lint | Repository read access, toolchain | Production host passwords |
| Staging apply | Staging inventory, staging credentials | Production Vault/SSH passwords |
| Production approval | Permission to inspect evidence and approve change | Raw secrets if unneeded |
| Production apply | Runtime production credentials, production inventory | Rights to alter systems outside change scope |
| Verify-only | Minimal read/test permissions | Broad admin privileges if unneeded |

Ansible Vault can encrypt per-environment variables using distinct Vault IDs such as `staging` and `production`. CI injects the right environment's password source via secret manager or protected runners; never store plaintext passwords in repos, requirements files, or `--diff` output.

**Key security note:** `--extra-vars`/`-e` arguments easily appear in command history or job metadata. Pass only **non-sensitive** values like revisions or rollout sizes on the CLI; obtain passwords/tokens from trusted secret stores, apply `no_log: true`, and restrict log access where tasks could expose sensitive data.

When using an Ansible Execution Environment, password file paths on the runner **do not automatically appear inside the container**. The pipeline must mount/inject secrets securely while ensuring Python and collections run inside the EE; never bake production secrets into images.

## 11. Approving Production Based on Concrete Evidence

A meaningful approval decision attaches to a **reviewable change**, rather than a blind “Run” button:

- **Identity:** commit SHA, Ansible/collection versions, EE digest, and artifact checksums (if any).
- **Scope:** production inventory, host count, batch size, service groups, and target configuration objects.
- **Diff:** expected changes rendered with production variables, with sensitive values redacted.
- **Staging evidence:** apply logs, post-checks, smoke/integration test results, error/latency metrics, and run timestamp.
- **Production readiness:** baseline, drift status, backups, capacity, canary plan, on-call responder, and change schedule.
- **Recovery:** prior configuration version, revert procedure, stop conditions, and rollback limits.

“Staging passed last week” is invalid if it tested a different commit, a different EE image, or omitted the current change. Every approval must bind to the **exact release identity** bound for production.

If code changes after staging, the pipeline must treat it as **a new candidate** rather than carrying over test results from an old commit. Unplanned edits to production inventory/variables also require fresh review and pre-checks.

## 12. Production Pre-Checks: Detecting Drift Before Applying

Even with identical source code, production can diverge from staging due to manual hotfixes, package versions, host counts, network policies, or prior failed deploys. Always run a pre-check phase:

1. **Exact scope:** verify inventory, `--list-hosts`, host counts, and HA/load balancer relationships.
2. **Valid baseline:** OS, runtimes, services, key files, and running software/schema versions.
3. **Drift:** out-of-band modifications outside the source of truth are surfaced and reconciled rather than blindly overwritten.
4. **Connectivity and privileges:** SSH/WinRM/PSRP or network APIs work, and out-of-band rescue paths exist.
5. **Dependencies:** databases, DNS, APIs, disk space, capacity, and monitoring are healthy.
6. **Recovery:** platform-appropriate backups/snapshots are restorable, responders are ready, and stop thresholds are clear.

Scope and preview commands:

~~~bash
ansible-playbook -i inventories/production/hosts.yml \
  playbooks/configure-web.yml --list-hosts

ansible-playbook -i inventories/production/hosts.yml \
  playbooks/configure-web.yml --syntax-check

# Preview expected changes against production config, per module support
ansible-playbook -i inventories/production/hosts.yml \
  playbooks/configure-web.yml --check --diff
~~~

Because the sample playbook reads `CONFIG_REVISION` from the CI environment, the runner must provide it across these steps as well. Its value must match the exact approved commit.

**Never blindly override drift with `force` or file-deletion tasks just to “bring hosts back to standard.”** If production contains unapproved manual edits, halt, compare against the change request, and decide explicitly whether to preserve, revert, or adopt them into the source of truth.

## 13. Controlled Production Apply: Canary, Batches, and Post-Checks

After approval, run on a suitable canary host/device first instead of updating all machines simultaneously. Example for a Linux web host:

~~~bash
export CONFIG_REVISION="$(git rev-parse HEAD)"

# Run on the canary designated in the change plan
ansible-playbook -i inventories/production/hosts.yml \
  playbooks/configure-web.yml --limit prod-web01.example.invalid

ansible-playbook -i inventories/production/hosts.yml \
  playbooks/verify-web.yml --limit prod-web01.example.invalid
~~~

Once the canary passes both host-level checks **and** user/LB path checks, roll out to the remaining hosts per plan. For instance, `serial: 1` controls per-host apply cadence, yet **does not automatically drain or rejoin traffic**; integrate load balancer APIs, readiness probes, or orchestrators if uptime is required.

To parameterize batch size, declare `rollout_serial` explicitly and use it in the playbook:

~~~yaml
# Example replacing serial: 1 in the apply playbook
serial: "{{ rollout_serial | default(1) }}"
~~~

With larger fleets, use `serial: 1`, `serial: 2`, or percentages suited to topology and capacity. **Never update active/standby pairs simultaneously** if sequential failover is required; `serial` alone is topology-unaware.

Production post-checks should cover:

- Services/processes, ports, config markers, and actual application versions where available.
- Readiness and core functionality, including critical dependencies.
- DNS, TLS, and API checks from a user-representative vantage point.
- Error rates, latency, capacity metrics, and new alerts compared against baseline.
- Confirmation that no hosts were skipped or left on an unexpected revision.

Close the promotion only when predefined acceptance criteria are met—never simply because all Ansible tasks turned green.

## 14. When Staging Succeeds but Production Fails

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| Same commit yields unexpected prod diff | Different host/group vars or baseline | Compare inputs and detect drift before applying |
| Staging fine, production cannot load collection | Different runner/EE version or missing deps | Compare EE digests and `collection list` |
| Playbook succeeds but Nginx fails reload | Conflicting config, service manager, or handler/check command | Inspect `nginx -t`, logs, processes, and config paths |
| HTTP 200 locally, user routes failing | LB, DNS, TLS, firewall, or upstream issues | Probe externally and check individual backends |
| Canary passes, next batch fails | Host-group drift, capacity limits, or HA coupling | Halt rollout, isolate batch, and investigate root cause |
| CI job lacks secret variable | Secret store, environment policy, or EE mount error | Verify environment secret bindings without printing secrets |
| Staging passes, prod hits DB schema mismatch | Data differences or incompatible migration state | Run schema pre-checks and enforce compatibility contracts |
| Re-running pipeline post-approval picks up new code | Checked out branch instead of SHA | Pin commit/digest and bind approvals to release identity |
| `--check` passes but real deploy fails | Check mode does not simulate full runtime behavior | Rely on real staging apply/tests and production canary |
| All hosts report `ok` yet config has wrong revision | Missing revision marker or version verification | Use verify-only checks and cross-check release manifest |

On failure, classify whether the fault belongs to **configuration source**, **environment variables**, **runner environment**, **specific hosts**, **external dependencies**, or **rollout policy**. Proper classification fixes the source of truth rather than creating further drift via manual SSH edits.

## 15. Recovery and Rollback During Promotion

Reverting a commit or running an old playbook is **not always enough** to restore a system. Separate three dimensions:

1. **Revert managed config:** apply the known-good template/role; verify service reload/restart and behavior.
2. **Restore host state:** if the playbook changed packages, firewalls, users, OS/runtime settings, or services, plan how to undo those changes.
3. **Data/dependencies:** database migrations, external APIs, queues, or rotated secrets may require dedicated runbooks and business decisions.

A controlled rollback workflow:

~~~text
Production post-check FAIL
          |
          v
Halt subsequent hosts/batches
          |
          v
Assess scope, state, and root cause
          |
          v
Connectivity/privileges intact for recovery?
      /                 \
    Yes                  No
     |                    |
     v                    v
Apply known-good      Use OOB/console/
version or restore    rescue access and
backup                incident runbook
     |
     v
Verify config + service + functionality + traffic
     |
     v
Save evidence/incident; do not expand rollout
~~~

Using `block/rescue` handles only failures where Ansible can still execute; lost connectivity or broken admin privileges lie beyond task-level rescue. Ansible also does not understand cross-host transactional semantics of external services.

In the Nginx example, backups created by `template backup: true` can assist file recovery. However, you must **locate the exact backup path**, verify contents, restore it, and run `nginx -t`/reload plus health checks. File backups do not undo package upgrades, firewall changes, or database operations.

**Never turn rollback into an unmonitored automatic deployment.** In production, triggering rollback should weigh severity, data risk, compatibility, and defined approvals; when rollback itself is unsafe, prioritize halting, isolating, and following incident runbooks.

## 16. Common Promotion Design Mistakes

**Mistake 1 – “Staging is green, so push `main` to production.”** The branch may have moved in the meantime. Promote the **exact Git SHA** with locked EE/dependencies.

**Mistake 2 – “Copy staging's rendered files to production.”** They may contain staging URLs, hosts, ports, or secrets. Render **the exact same template/commit** using approved production variables.

**Mistake 3 – “`--syntax-check` and `--check --diff` are enough.”** They do not prove service restarts, API connectivity, or real service quality. Real staging apply and post-checks remain mandatory.

**Mistake 4 – “If it works on one production host, every host is identical.”** Drift, OS versions, permissions, dependencies, and topology can vary. Use canaries/batches, per-group checks, and failure thresholds.

**Mistake 5 – “Share staging and production secrets for convenience.”** This expands the blast radius if a runner or password leaks. Isolate secret stores and access controls.

**Mistake 6 – “CI having production network access means it is approved.”** Technical connectivity is not change approval. Enforce gates, audits, approvers, and maintenance windows.

**Mistake 7 – “Just flip a symlink or re-run the old playbook to roll back.”** Data, package, API, and schema changes may not reverse cleanly. Verify services after recovery.

**Mistake 8 – “All green tasks mean a good release.”** HTTP status codes, response bodies, versions, TLS, downstream dependencies, and user-path error rates provide real functional proof.

## 17. Real-World Scenario

An operations team manages 24 web hosts split across staging and production. Previously, whenever configs changed, operators edited templates on laptops and ran playbooks directly against production. One upstream edit caused HTTP 502s because production service names differed from staging; even though the playbook reported success, monitoring caught a user-facing outage.

The team improved their process:

1. All changes flow through pull requests, reviews, static validation, and immutable commit SHAs.
2. CI builds/selects a digest-controlled Execution Environment, runs lint and syntax checks, and reviews diffs.
3. The exact commit deploys to staging, verifying Nginx, readiness, TLS endpoints, and an application smoke test against a test database.
4. Evidence is saved: commit, EE digest, inventory, artifact versions, and post-check results.
5. The production job unlocks only after authorized approval; the pipeline validates production variables and runs separate pre-checks.
6. A canary host updates first, verified via LB and telemetry, before rolling out remaining hosts in batches.
7. If any host fails, subsequent batches stop, operators recover via runbook and log an incident; nobody edits commits mid-flight to “hotfix” while bypassing staging.

Crucially, the team stopped treating staging as a “throwaway dry run” and began treating it as **verifiable evidence tied directly to the change promoted to production**.

## 18. Practice Exercises

1. **Identify invariants:** build a table covering Git commit, EE digest, collection versions, inventory, upstream URL, Vault ID, and passwords. Classify each as kept identical, varied by environment, or provisioned independently.
2. **Design a pipeline:** diagram gates from commit to production; specify saved outputs and failure conditions at each gate.
3. **Write inventories:** create two lab inventories sharing the same playbook/template but differing in hostnames and `widget_upstream`; explain why staging's rendered file must never be copied.
4. **Practice staging:** spin up a lab VM/container with Nginx, run `--syntax-check`, `--check --diff`, apply, and `verify-web.yml` using the same `CONFIG_REVISION`. Document check-mode limitations.
5. **Test drift:** manually edit a parameter on a lab host and design a pre-check that catches divergence before production. Propose how to reconcile without surprising overwrites.
6. **Controlled failure drill:** force a post-check failure and verify the pipeline blocks production from starting. List the evidence needed for debugging.
7. **Plan a canary:** given two web groups behind a load balancer with uptime requirements, design the drain/verify/rejoin order, batch size, stop criteria, and rollback plan.
8. **Security audit:** verify the pipeline never exposes Vault passwords, tokens, secret-bearing templates, or sensitive `--diff` outputs; propose runner permissions for staging vs. production.

## 19. Self-Check Questions

**Q:** If staging passes on commit A, and then `main` receives commit B, can `main` be deployed to production under A's approval?

**A:** No. Approvals and test evidence must bind to the **exact commit**. Commit B is a new change and must pass the required gates.

**Q:** Why does the same template render different files in staging and production?

**A:** Because inventories and environment variables intentionally differ. Promotion preserves logic and templates, while environment-specific data is controlled and verified separately.

**Q:** Does passing `--check --diff` prove a configuration will work cleanly in production?

**A:** No. It is only a change preview bounded by module support. Real staging apply, post-checks, and production canaries remain essential.

**Q:** Can production Vault passwords be baked into an EE image so any runner can deploy?

**A:** No. Production secrets should be provisioned dynamically at runtime under strict access control—never baked into shared images or committed to Git.

**Q:** Why does production need pre-checks if staging already passed?

**A:** Because baselines, hosts, DNS, dependent services, data, and permissions in production can differ; staging only proves the change against measured staging conditions.

**Q:** Why isn't a completed task enough to confirm promotion?

**A:** Task success does not prove the running service picked up the config, user routes work, or the right version is active. Technical and functional post-checks at appropriate vantage points are required.

**Key takeaway:** Safe **staging → production** promotion is not re-running a script on a bigger environment—it is **promoting the exact same immutable source change and controlled execution environment**, backed by passing staging apply/post-checks, evidence-based approvals, production pre-checks, batched rollouts, and practical recovery procedures. That is how Ansible becomes a consistent infrastructure configuration management tool rather than a mere CI command launcher.
