# Running a test matrix and canary before switching shared execution environments

An operations team uses a shared Ansible Execution Environment (EE) across many Job Templates. When updating that image to patch Python libraries or upgrade collection versions, Linux management playbooks may keep running cleanly, yet Windows jobs fail on WinRM, network device jobs fail to resolve modules, or production workflows start failing due to incompatible dependencies. **Replacing a shared execution environment is a platform-level change with a wide blast radius**, even without modifying a single line of playbook code.

This lesson belongs to the **Upgrades** chapter of the Ansible infrastructure configuration automation module. You will combine inventory, connections, playbooks, modules, Jinja2 variables, roles, collections, Ansible Vault, pre-run change checking, and consistent multi-host procedures to design a **representative test matrix, controlled canary deployment, and go/no-go criteria before switching a default or shared EE**.

## 1. Learning objectives

After this lesson, you will be able to:

- Explain why upgrading a **shared EE** can simultaneously impact multiple automation types and environments.
- List the components to lock when comparing a **baseline EE** against a **candidate EE**: base image, `ansible-core`, collections, Python packages, system packages, plugins, and registry digest.
- Build a **workload-based test matrix** covering Linux/SSH, Windows/WinRM or PSRP, network CLI/API, Vault, roles/collections, delegated tasks, workflows, and schedules.
- Design layered checks from static validation and smoke tests to staging integration/post-checks, along with before-and-after comparison criteria.
- Run a **canary across a truly representative set of Job Templates and hosts**, gather evidence, and decide whether to expand or stop.
- Switch a shared EE in an auditable, rollback-ready manner without disrupting running jobs or automated schedules.
- Spot "false greens" such as checking only version numbers, running only `--syntax-check`, or testing only one Linux host.

## 2. What is a "shared execution environment"?

In Ansible, an **Execution Environment** is typically a container image containing the automation runtime. Depending on the deployment model, the image can contain:

- An **`ansible-core`** version and related execution tools.
- **Collections** and the plugins/modules/connection plugins used by playbooks.
- A **Python interpreter** inside the image and Python libraries needed by controller/EE-side modules or API clients.
- **System libraries, CLI utilities, and CA certificates** for specialized tasks.
- Controlled base configuration and dependencies baked during the build.

In AWX or Automation Controller, an EE can be assigned at the Job Template, Project, Organization, or via inheritance/defaults depending on the product version. **"Shared EE"** in this lesson refers to an image or EE definition that **multiple jobs depend on**, not necessarily a single running container.

~~~text
                EE: automation-standard:v1
                           |
            +--------------+---------------+
            |              |               |
            v              v               v
       Linux Jobs      Windows Jobs      Network Jobs
       SSH/sudo        WinRM/PSRP         network_cli
            |              |               |
            +--------------+---------------+
                           |
                       Workflows
                   Staging / Production

             Proposed swap v1 -> v2
                           |
                  Must test impact
              across affected workload types
~~~

Changing tag `automation-standard:v1` to `v2` does not guarantee either image's contents are uniquely identified or stored immutably. Whenever possible, **record the image digest** alongside repository/tag to pinpoint the exact verified build. Support for image digests, image pull behavior, and EE configuration depends on your runner/Controller/registry.

### 2.1. Do not equate the EE with the entire Ansible platform

| Component | Replaced directly when swapping EE? | Note |
| --- | --- | --- |
| `ansible-core` inside container | Usually yes | Can change module/plugin behavior |
| Collections inside container | Yes if packaged in image | FQCNs and dependencies must align |
| Python and Python packages in EE | Yes | Affects controller-side lookups/filters/API clients |
| System packages/CLI tools in EE | Yes | E.g., SSH client, git, auth libraries |
| Python on managed Linux host | **Not automatically** | Host-side modules still rely on host interpreter |
| Windows PowerShell/WinRM service | **Not automatically** | EE-side transport and modules may change |
| Firmware/router OS | **Not automatically** | New collections may alter support and behavior |
| Inventory/host vars | **Not automatically** | Inputs to keep constant during comparisons |
| Credentials/Vault IDs | **Not automatically** | New EE must still work with secret injection |
| Git playbooks/roles | **Not automatically** | Do not alter code between baseline and candidate benchmarks |
| Controller/AWX server version | **Not automatically** | EE compatibility with platform must be verified |

When a job fails after switching EEs, do not immediately conclude "new `ansible-core` is broken". The change could lie in a collection, Python library, OpenSSH version, CA certificate, image policy, or how the runner starts the new EE.

## 3. Why not switch the default EE immediately?

Swapping a shared EE carries a wide **blast radius** because it indirectly affects jobs outside the current change's direct goal.

| Situation | Potential consequence |
| --- | --- |
| Network collection receives a major upgrade | Module/resource behavior, CLI connection, or facts differ |
| Python library changed | Cloud/API lookups and custom plugins fail to import |
| Newer Python breaks custom filters | Jinja2 templates return wrong output or fail |
| SSH client/ciphers/CAs in image changed | Host-key/authentication or HTTPS requests fail |
| EE lacks a previously present system package | A CLI task inside EE fails with `command not found` |
| New image set as default EE for many jobs | Production schedules unexpectedly shift runtime |
| Registry blocks execution nodes from pulling image | Jobs fail before playbook execution even starts |
| Multiple automations canary the same target system | Creates load, locks, race conditions, or drift |

The objective is not merely **whether the new image boots**. You must prove **critical behaviors across affected automation remain valid** under conditions representative of real operations.

## 4. Locking and recording the baseline before upgrading

Before building a candidate, record the **known-good version** of the current EE and job inputs.

~~~yaml
# Example change record; illustrative data, not AWX/AAP import syntax
upgrade_release:
  change_id: CHG-EXAMPLE-204
  source_commit: "<approved-git-commit>"
  baseline:
    ee_image: "registry.example.invalid/ansible/standard@sha256:<old-digest>"
    ansible_core: "<old-version>"
    collections_lock: "<old-dependency-lock-checksum>"
  candidate:
    ee_image: "registry.example.invalid/ansible/standard@sha256:<new-digest>"
    ansible_core: "<new-version>"
    collections_lock: "<new-dependency-lock-checksum>"
  target_scope:
    environment: staging
    job_templates:
      - "Configure Linux - Staging"
      - "Verify Windows - Staging"
      - "Network Audit - Staging"
~~~

Image paths with `<old-digest>` and `<new-digest>` are **placeholders**; use real digests verified from your registry. Never use literal example strings in production runs. The record must include owner, test date, go/no-go criteria, and recovery plan.

### 4.1. Capturing versions from inside the EE itself

Read-only command set run inside the authorized EE/runner:

~~~bash
ansible --version
ansible-galaxy collection list
python -V
python -m pip list --format=freeze
~~~

For images using a Python binary named differently from `python`, choose the verified interpreter inside the EE. A package list only reflects **current container state**, not proof of a fully reproducible build. Combine it with build manifests, registry digests, and dependency lock/test evidence.

### 4.2. Identifying jobs currently using the old EE

Inventory within AWX/Automation Controller or your job runner:

- Which **Job Templates** point directly to the old EE?
- Do any Projects/Organizations/templates **inherit** a default EE from another setting?
- Which **Workflow Job Templates** chain those jobs together?
- Can any **Schedules**, webhooks, CI triggers, or rulebooks fire automatically during the EE swap window?
- Do any **execution nodes/instance groups** sit in different network zones, OSes, or registry pull policies?
- Which jobs require **Secret/Vault IDs**, custom plugins, certificates, or proxies?
- Are any jobs **currently running** or queued when changing the shared configuration?

A dependency table prevents blind spots:

| Job/Workflow | Environment | Current EE | Connection | Permissions & secrets | Risk level |
| --- | --- | --- | --- | --- | --- |
| Configure Linux | Staging/Prod | Shared EE | SSH + `become` | Machine Credential, Vault | High when changing prod |
| Patch Windows | Staging/Prod | Shared EE | WinRM/PSRP | Windows Credential | High |
| Network Audit | Staging/Prod | Shared EE | `network_cli`/API | Network Credential | Medium/high |
| Cloud Inventory Sync | Shared | Shared EE or separate process | Cloud API | Cloud Credential | Can alter host scope |
| Daily Read-only Verify | Shared | Shared EE | SSH/HTTPS | Read permissions | Affects monitoring |

**Do not assume inventory sync uses the same EE as playbooks**, as internal job or plugin execution mechanics vary across Controller/AWX versions. Verify the actual job execution path.

## 5. Building a workload-based test matrix

A *test matrix* is not running the same ping command across many hosts. It must select **representative combinations of workload type, transport, dependencies, permissions, and execution paths**.

### 5.1. Minimum test matrix

| Test group | Representative condition | Core test | PASS criterion |
| --- | --- | --- | --- |
| **Linux SSH** | At least one typical distro/OS version, sudo/no-sudo | Ansible `ping`, required facts, `become`, template/copy | Connectivity and modules compatible, post-checks pass |
| **Windows** | WinRM or PSRP, realistic account/rights | `win_ping`, relevant facts/registry/services | No transport/PowerShell/module failures |
| **Network** | Operated platforms, `network_cli`/HTTPAPI/NETCONF | `show` commands and read-only structured facts | Stable connection, data parsed cleanly |
| **Cloud/API** | Representative credentials/region/API version | One read-only API call and lookup/inventory plugin | No TLS/import/rate-limit errors, valid schema |
| **Jinja2/filters/lookups** | Critical templates and custom plugins | Render with fixed variable fixtures and diff output | No unapproved differences |
| **Roles/Collections** | Roles with dependencies, FQCN modules | Role load, module resolution, functional run | No blocking import/parameter/deprecation errors |
| **Vault/Secrets** | Vault IDs and real credentials in test env | Decrypt vars and execute tasks without leaking secrets | Proper permissions, no secret exposure in logs |
| **Delegated tasks** | `delegate_to: localhost`, HTTP/API from EE | Probe via proper CA/proxy/registry | API/TLS succeeds from the exact execution node |
| **Workflow & approvals** | Staging apply → verify → approval | Exercise PASS/FAIL branches and permissions | Stops properly on failure; never bypasses gates |
| **Schedules & API launch** | One lab schedule or CI trigger | Launch, poll Job ID, compare outcome | No regressions in permissions/API behavior |
| **Concurrency/scale** | Representative host count, forks/serial/strategy | Small controlled benchmark | No error spike; duration within threshold |
| **Failure/rollback** | Controlled failing job in lab | Confirm fail/stop/recovery | Does not continue into production unintentionally |

**At minimum cover every high-risk branch**, without necessarily taking a Cartesian product of every combination. For hundreds of jobs, group by **runtime/connection/plugin type and business impact** to choose a representative set, plus exceptions carrying rare dependencies.

### 5.2. Dimensions to combine

~~~text
Test cases
  = Connection type / platform
  × Representative host / API version
  × Workload type and specialized modules
  × Runtime / EE and credential path
  × Environment and risk level
~~~

In practice, use **risk-based coverage** instead of testing every permutation. For instance, a read-only network config job may need fewer operations than a playbook modifying ACLs or routing, yet still must verify transport, collection, and parser against the right platform.

## 6. Layering tests: from static to functional

Run the matrix in tiers so cheap defects are caught before touching high-risk environments.

| Tier | Goal | Examples | What it does NOT prove |
| --- | --- | --- | --- |
| **T0 – Build & provenance** | Image builds cleanly and is traceable; deps identified | Digest, scans, collection listing | Playbook runtime compatibility |
| **T1 – Static** | Valid parsing/imports/structure | YAML lint, `ansible-lint`, `--syntax-check` | SSH/WinRM/network and business logic |
| **T2 – Unit-like / render** | Custom filters/lookups and templates render properly | Render with fixture vars, `assert` | Target hosts function properly |
| **T3 – Connectivity & smoke** | Transport and core modules operate | `ping`, `win_ping`, `ios_command` | Real config changes and healthy services |
| **T4 – Staging apply** | Configurations applied in test environment | Real roles/playbooks, handlers, controlled restarts | Production lacks drift/differences |
| **T5 – Post-check** | Service/network behavior is healthy | Services, ports, APIs, TLS, versions, routes | Untested workloads are safe |
| **T6 – Production canary** | Verification in bounded production scope | Single approved template/host/batch | All templates/environments are safe |
| **T7 – Gradual rollout** | Expand by group while monitoring | Add templates/teams/sites, compare dashboards | Zero future defects |

Tiers T4–T7 **must execute for real within authorized scope**; they cannot be replaced by `--check`. Check mode cannot reliably predict modules altering packages, starting services, network utilities, or custom plugins.

### 6.1. T1: static checks inside candidate EE

Example commands run **inside the candidate EE** or a runner attached to the candidate image:

~~~bash
ansible --version
ansible-galaxy collection list
ansible-doc -t module ansible.builtin.ping
ansible-doc -t module ansible.windows.win_ping
ansible-doc -t module cisco.ios.ios_command

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --syntax-check
~~~

If using `ansible-lint`, ensure it is installed in a locked test environment or run a separate lint job with controlled versions and dependencies. `ansible-doc` finding a module only proves it **resolves**, not that it works against live targets.

### 6.2. T2: template/Jinja2 compatibility tests

When an EE bumps Python/Jinja2 or a collection updates custom filters, templates can render differently without raising syntax errors.

~~~jinja2
# templates/widget.ini.j2
[service]
port={{ widget_port | int }}
upstream={{ widget_upstream }}
environment={{ deploy_environment }}
~~~

In tests, supply the **exact same fixture variables** to baseline and candidate, then compare:

- Do rendered outputs match expected keys and values?
- Did config ordering or whitespace shift unexpectedly?
- Do custom lookups/filters load on the new Python?
- Are secret values masked in logs/diffs?

Never plug production variables into templates and dump the entire output to public artifacts. If output contains secrets, compare controlled checksums/properties or test inside protected log boundaries.

## 7. Smoke test playbook examples across three platform groups

The examples below are **read-only/verification**, intended for authorized labs or staging. Never run them against example hostnames, as those are not real machines.

### 7.1. Sample inventory

~~~yaml
# inventories/staging/hosts.yml
---
all:
  children:
    ee_linux_probe:
      hosts:
        linux01.example.invalid:
          ansible_host: 192.0.2.61
      vars:
        ansible_connection: ansible.builtin.ssh
        ansible_user: automation

    ee_windows_probe:
      hosts:
        win01.example.invalid:
          ansible_host: 192.0.2.62
      vars:
        ansible_connection: ansible.builtin.psrp
        ansible_user: test_automation
        ansible_psrp_protocol: https
        # TLS, credentials, and cert validation per lab policy.

    ee_network_probe:
      hosts:
        ios01.example.invalid:
          ansible_host: 192.0.2.63
      vars:
        ansible_connection: ansible.netcommon.network_cli
        ansible_network_os: cisco.ios.ios
        ansible_user: network_audit
~~~

`192.0.2.0/24` addresses and `.invalid` domains are documentation placeholders only. `psrp` requires configured PowerShell Remoting/PSRP and appropriate controller libraries; if your organization uses `winrm`, test that exact transport instead of assuming `psrp` is interchangeable.

**Never store** `ansible_password`, `ansible_become_password`, or plaintext Vault tokens in the repo. In AWX/Controller, attach platform-managed staging credentials; in CLI, pull secrets from Vault or an appropriate secret manager.

### 7.2. Linux playbook: SSH and Python

~~~yaml
# playbooks/ee-smoke-linux.yml
---
- name: EE Linux smoke test
  hosts: ee_linux_probe
  gather_facts: false

  tasks:
    - name: Confirm Ansible module runs over SSH
      ansible.builtin.ping:
      changed_when: false

    - name: Read minimal required facts
      ansible.builtin.setup:
        gather_subset:
          - min

    - name: Verify OS info is present
      ansible.builtin.assert:
        that:
          - ansible_facts.distribution is defined
          - (ansible_facts.distribution | length) > 0
~~~

`ansible.builtin.ping` is not ICMP; it checks Python module execution on the managed Linux host over the connection. If Python in the EE is upgraded while Linux hosts lack a compatible interpreter, diagnose the failure at the proper controller vs. managed-node boundary.

### 7.3. Windows playbook: PSRP/WinRM and Windows modules

~~~yaml
# playbooks/ee-smoke-windows.yml
---
- name: EE Windows smoke test
  hosts: ee_windows_probe
  gather_facts: false

  tasks:
    - name: Check Windows module execution
      ansible.windows.win_ping:

    - name: Read WinRM service status
      ansible.windows.win_service_info:
        name: WinRM
      register: winrm_info

    - name: Confirm WinRM service exists
      ansible.builtin.assert:
        that:
          - winrm_info.exists | bool
        fail_msg: "Could not verify WinRM service"
~~~

Do not run Linux Python `ansible.builtin.ping` to evaluate Windows. This job tests connection plugins and `ansible.windows` modules; production likely also uses registry, package, or DSC tasks, requiring corresponding functional tests.

### 7.4. Network playbook: read-only CLI

~~~yaml
# playbooks/ee-smoke-network.yml
---
- name: EE Network smoke test - Cisco IOS lab
  hosts: ee_network_probe
  gather_facts: false

  tasks:
    - name: Read IOS version via device-supported CLI
      cisco.ios.ios_command:
        commands:
          - show version
      register: version_output

    - name: Confirm CLI returned data
      ansible.builtin.assert:
        that:
          - (version_output.stdout | length) > 0
          - (version_output.stdout[0] | length) > 0
~~~

This sample targets Cisco IOS/IOS XE with `cisco.ios` and configured transport. It **does not** verify every resource module, routing protocol, or config-writing task; real network workloads need representative tests per vendor and OS version in use.

### 7.5. Why three smoke tests are not enough

They verify part of the **critical execution paths**, yet leave untested:

- `become`/sudo or privileges on hosts truly needing privilege escalation.
- Windows authentication using certificates/Kerberos/NTLM in the real environment.
- Linux playbooks needing package managers and service-restarting handlers.
- Network resource modules writing config, commit/rollback, and vendor-specific parsers/facts.
- Cloud plugins, secret integrations, external APIs, and custom filters/callbacks.
- Workflows and schedules running through AWX/Controller from site-specific execution nodes.

Therefore expand T3/T4 from your **actual workload inventory**, never treating three sample playbooks as sign-off for the entire system.

## 8. Checking roles, collections, and dependencies before swapping runtimes

### 8.1. Lock collection versions

~~~yaml
# requirements.yml - illustrative version constraints for a lab project
---
collections:
  - name: ansible.posix
    version: ">=1.5.0,<3.0.0"
  - name: ansible.windows
    version: ">=2.0.0,<4.0.0"
  - name: ansible.netcommon
    version: ">=5.0.0,<9.0.0"
  - name: cisco.ios
    version: ">=6.0.0,<11.0.0"
~~~

These are **range-constraint examples**, not a set of versions verified compatible with one another or current releases. For shared EEs, **choose exact tested versions** and record the actual version/digest list. Version ranges can resolve to newer releases between builds and do not provide an absolute lock.

Items to verify when upgrading:

1. **`ansible-core` ↔ collection** compatibility per each collection's documentation.
2. Python version and dependent libraries on the **controller/EE**; Python on Linux hosts must also meet module requirements.
3. Deprecated/removed module parameters, plugin names, and changed output fields.
4. Whether internal roles, filters, lookups, connection plugins, or callbacks rely on unstable internal APIs.
5. Return schema changes that could alter `when`, `until`, or `assert` evaluation.

### 8.2. Do not rely only on warnings

Not every behavioral change emits a warning, and warnings may only trigger along specific task branches. Therefore:

- Read changelogs/porting guides for the **exact chosen versions**.
- Run tests with inputs and conditions exercising critical code branches, not just syntax.
- Compare baseline/candidate outputs across **meaningful fields**, rather than byte-for-byte full log diffs (timestamps and ordering can vary).

## 9. Building a candidate EE without altering the active shared EE

Minimal **`ansible-builder` 3** `execution-environment.yml` template:

~~~yaml
# execution-environment.yml - illustrative; choose a supported base image
---
version: 3
images:
  base_image:
    name: registry.example.invalid/ee/base:<version-or-digest>
dependencies:
  galaxy: requirements.yml
  python: requirements.txt
  system: bindep.txt
~~~

The dependency files above are **required inputs of a real build workflow**, not files created in this lesson. The base image path is a placeholder. This sample illustrates bundling dependencies; for reproducible builds, lock the base image/digest, `ansible-builder` version, resolved collections, and packages. Some organizations use base images with `ansible-core` preinstalled while others install it explicitly; verify the **final `ansible-core` version inside the image** rather than inferring from the base tag name.

~~~bash
# Build example on an authorized runner/lab with all dependency files present
ansible-builder build -f execution-environment.yml \
  -t registry.example.invalid/ee/automation-candidate:test
~~~

After building:

1. Inspect `ansible --version`, collections, and Python dependencies **inside the new image**.
2. Scan for vulnerabilities, provenance, and signing/registry policy compliance per organizational standards.
3. Push the image to an approved test registry; confirm execution nodes can pull it.
4. Record the candidate's **image digest** as the test identifier.
5. **Do not overwrite tags/digests currently serving production**, and do not swap the default EE at this step.

**Important:** replacing an image is not equivalent to hot-swapping an in-memory process. New jobs may run with a different image; running jobs, queued jobs, and scheduled jobs behave according to the platform. Never assume active jobs immediately switch to the new EE or automatically roll back.

## 10. Comparing baseline and candidate fairly

To conclude the new EE is compatible, both runs must use **identical automation content and controlled test state**.

~~~text
              Git SHA / Inventories / Fixtures
                          |
                  +-------+-------+
                  |               |
                  v               v
             Baseline EE     Candidate EE
                  |               |
           Same test matrix / authorized env
                  |               |
                  v               v
              Outcome A       Outcome B
                  |               |
                  +-------+-------+
                          |
              Compare status / output / duration
                          |
                PASS / FAIL / INVESTIGATE
~~~

### 10.1. Constants to keep unchanged

- **Same Git commit** of playbooks/roles/templates and identical test definitions.
- **Same inventory and host scope**; avoid comparing a Linux host against a Windows host.
- **Same credential types and privileges**; never swap sudo/Admin accounts between runs.
- **Same targets and test data**, or reset snapshots before every config-writing apply.
- **Same concurrency, serial, and timeouts** unless those are the variables under test.
- **Same observation vantage point** for HTTP/API calls, as runners in different subnets can observe different results.

If both image and playbook change between runs, you cannot isolate the cause of discrepancies. If you only run idempotent reruns on hosts already configured by baseline, the candidate may return `ok` without exercising the package/service branches that truly need testing; include **fresh staging/snapshot resets** or controlled lab mutations.

### 10.2. Illustrative results table

| Test case | Baseline EE | Candidate EE | Decision |
| --- | --- | --- | --- |
| Linux SSH smoke | PASS | PASS | Proceed |
| Linux template/handler | PASS | PASS | Proceed |
| Windows PSRP smoke | PASS | FAIL: import dependency | **No-go** |
| Cisco IOS read-only | PASS | PASS | Proceed |
| Vault ID staging | PASS | PASS | Proceed |
| Production-like workflow staging | PASS | Not yet run | Insufficient evidence |

All entries are **hypothetical**. In this scenario, **do not switch the shared EE** despite most tests passing: a Windows execution path failed and a critical workflow remains unverified.

## 11. Canary scope must match the change scope

An **EE canary** assigns the **candidate EE** to a **small yet representative** set of jobs/workflows/hosts, monitors results, and expands only if criteria hold.

Unlike an application canary on one server, a shared EE affects **many types of Job Templates**. Therefore the canary needs two dimensions:

1. **Canary by job/workload:** include Linux, Windows, network, cloud/API, and templates with custom dependencies.
2. **Canary by host/site:** pick one or a few representative hosts, sites, or subnets/connection methods before broad rollout.

~~~text
Baseline EE (active service)
          |
          +--------------------------------+
          |                                |
          v                                v
Candidate EE for staging jobs        Production jobs stay on baseline
          |
          v
Staging test matrix + post-check
          |
       PASS?
       /   \
     No     Yes
     |       |
     v       v
   Stop   Candidate on selected canary Job Templates
             |
             v
      Approved production canary
             |
             v
      Compare logs, services, metrics
             |
           PASS?
          /    \
        No      Yes
        |        |
        v        v
    Rollback   Expand by Template /
    template    Team / Site groups; no mass switch
                   |
                   v
            Switch shared/default EE
            once all gates pass
~~~

### 11.1. How to choose canaries?

| Criterion | Selection method |
| --- | --- |
| Technical representativeness | At least one job per critical connection/plugin/dependency type |
| Low risk | Start with verify-only or lab/staging |
| Observability | Logs, metrics, traces, post-checks, and active monitors in place |
| Recoverability | Can revert Job Template to old EE and restore host state if modified |
| Scope | Limited templates and hosts; never touch the whole cluster at once |
| Maintenance window | Avoid peak production batches or critical schedules |
| Approval authority | Clear template owner and go/no-go decision maker |

**A canary is inadequate** if it only runs a `debug` task on localhost. It must cover the **execution paths and dependencies the shared EE actually serves**.

## 12. Canary workflow in AWX/Automation Controller

The steps below are **conceptual**, as menu placement, EE assignment scopes, and APIs differ across AWX/AAP versions.

### 12.1. Preparation phase

1. **Register the candidate EE** in the test environment pointing to the pushed image and record its digest.
2. Identify which execution nodes/instance groups can pull the candidate image; verify registry auth, CAs, and policies.
3. Choose representative staging Job Templates, ensuring project revision, inventory, and credentials stay unchanged outside test scope.
4. Back up or export **current EE assignments** of in-scope templates using product-supported mechanisms.
5. Attach owner, change ID, test case list, rollback plan, and observation window.

### 12.2. Staging canary execution

1. Switch **only the selected staging Job Templates** to the candidate EE, or clone test templates where appropriate.
2. Run the test matrix from read-only through real applies in staging with snapshots/recovery ready.
3. Record Job ID, image/EE, Git SHA, inventory, credential **types** (never secret values), status, sanitized stdout, and duration.
4. Compare baseline vs. candidate on successes, critical warnings, module outputs, and post-checks.
5. If any gate fails, **stop**, revert the assignment to the baseline EE per plan, and investigate before expanding.

### 12.3. Approved production canary

Only after staging passes, choose low-risk yet representative production jobs/hosts:

- Prefer read-only verification and changes with tested rollbacks.
- Validate real production network zones, credentials, collections, and dependencies.
- Constrain hosts via reviewed inventory/limits and topology-appropriate batches/canaries.
- Assign operators to watch metrics, logs, error rates, runtime, and functional outcomes.
- Never apply the candidate automatically to **all templates inheriting the shared EE** at the start of a canary.

**In many models, a dedicated EE can be attached to a canary Job Template without altering the default EE**; verify assignment precedence and inheritance in your Controller/AWX version. Never attach a candidate image to a system-wide default when the goal is merely testing one template.

## 13. Go/no-go gates: decision thresholds before proceeding

A solid gate defines clear criteria, an approver, and supporting evidence.

| Gate | Suggested PASS condition | NO-GO when |
| --- | --- | --- |
| **G1 – Build provenance** | Immutable candidate digest, image source/scans meet policy | Image unverified or blocking security risk |
| **G2 – Dependency** | Essential modules/collections/lookups resolve | Missing or incompatible dependency |
| **G3 – Matrix** | All mandatory test cases PASS per platform | Any mandatory test FAILS or was skipped |
| **G4 – Staging apply** | Real changes applied in lab/staging, post-checks pass | Playbook fails or service unavailable |
| **G5 – Vault/RBAC** | Secrets work without leaking to logs; proper permissions | Decryption fails or wrong permissions granted |
| **G6 – Production canary** | No new incidents above threshold; valid hosts/jobs pass | Functional, auth, or dependency failure, or wrong image pulled |
| **G7 – Operational readiness** | Old EE still pullable, rollback rehearsed | No verified path back to baseline |

Example hypothetical policy:

~~~yaml
# Pseudocode acceptance criteria, not AWX/AAP API schema
ee_upgrade_gates:
  required_test_pass_rate: "100% for mandatory cases"
  critical_secrets_exposed: 0
  unexpected_failed_or_unreachable_hosts: 0
  allowed_regression:
    execution_time_percent: 15
  production_canary_requires:
    - approved_change
    - staging_matrix_passed
    - verified_baseline_digest
    - working_rollback_procedure
~~~

Thresholds like **15%** here are examples illustrating how to set standards. In real systems, agree on SLOs per workload profile—such as using median/p95 of comparable runs with tolerance for jitter. Never let a faster run excuse auth/host-key failures or skipped post-checks.

## 14. Benchmarking performance and results consistently

A new EE can succeed functionally yet run noticeably slower due to OpenSSH, Python, log callbacks, execution engine changes, or network paths; conversely, a "fast" job caused by skipped tasks is a failure.

Metrics to record:

- **Queue/EE pull wait time** and playbook execution time.
- **Wall-clock time**, slow tasks/roles, and number of hosts processed.
- **Job success, failed, unreachable, retry**, and timeout rates.
- **Readiness/post-checks**, version/config markers, routes/APIs, and application logs.
- **New error counts** and execution-node/registry resource usage.
- **Skipped jobs in workflows/schedules** or altered inputs when switching EEs.

Example benchmark table:

| Run | EE digest | Workload | Host count | Wall time | Failed | Post-check |
| --- | --- | --- | ---: | ---: | ---: | --- |
| Baseline 1 | digest A | Linux verify | 20 | 65 s | 0 | PASS |
| Baseline 2 | digest A | Linux verify | 20 | 63 s | 0 | PASS |
| Candidate 1 | digest B | Linux verify | 20 | 68 s | 0 | PASS |
| Candidate 2 | digest B | Linux verify | 20 | 69 s | 0 | PASS |

Numbers are **hypothetical**. Preliminary conclusion: candidate is slower on this workload though potentially within acceptable limits; more runs and tests across other workloads are needed. Never compare **total CI duration** for playbook speed if one run waited on an image pull while the other hit a cached image without separating phases.

## 15. Preventing canaries from causing unintended changes

A canary is a live test; it can still alter systems if the Job Template holds powerful credentials and the playbook contains mutating tasks.

### 15.1. Layered scope restrictions

1. Use **reviewed Job Templates/Workflows**, disallowing arbitrary playbooks/extra vars.
2. Lock the Git SHA and candidate digest; avoid mutable branches or `latest` images.
3. Use staging inventory and verified **host limits**; production canaries target only approved hosts.
4. Check credential privileges on targets; avoid shared root/domain admin when unnecessary.
5. Apply topology-aware `serial`/`throttle`; never update active/standby peers simultaneously.
6. Run `--check --diff` when modules support it to review changes, yet still verify real applies in staging.
7. Retain baseline/backups/config snapshots and test rollback prior to production.

### 15.2. Protecting Vault and logs

Upgrading an EE can expose issues in custom callbacks, new plugins, or debug modes. Therefore:

- Supply Vault secrets scoped to the proper environment and Vault ID; never store plaintext in Git.
- Test jobs must never print tokens/passwords/secrets to stdout or CI artifacts.
- Set `no_log: true` on sensitive tasks and restrict debugging, without relying on that alone.
- Never substitute staging secrets or accounts for production just to "make tests pass".
- Verify TLS/CA certificates inside the EE against real HTTPS endpoints; never disable `validate_certs` to hide errors.

## 16. EE rollback: reverting the runtime does not automatically restore hosts

EE upgrade rollback has **two layers**:

| Layer | What to restore | Key caveat |
| --- | --- | --- |
| **Control/Execution plane** | Point Job Template/default EE back to baseline image digest | Baseline image must still exist, be pullable by runners, with unchanged external deps |
| **Managed systems** | Restore configs/packages/state altered by the candidate job | Swapping the EE does not undo already-executed tasks |

Procedure when a candidate fails:

~~~text
Candidate job FAIL / threshold breach
                |
                v
       Halt canary/rollout expansion
                |
                v
   Identify job, hosts, template, and image digest
                |
                v
  Revert scoped EE assignment back to baseline
                |
                v
   If candidate modified hosts:
      restore per verified runbook
                |
                v
     Run verify-only with baseline EE
                |
                v
        Check services/routes/APIs and incident
                |
                v
     Proceed only after a new decision
~~~

**Never assume an EE rollback affects already-started jobs**, or that switching the default EE immediately updates every worker/job. Understand how your platform version resolves EE at job launch; inspect queued/running jobs and schedules before making changes.

**Do not delete the baseline image immediately after promotion.** Retain it in the registry with valid pull permissions and sufficient retention to recover critical jobs. For data/DB/secret rotations, reverting to an old runtime may be **incompatible** with the new state; maintain separate runbooks and assess beforehand.

## 17. Phased rollout workflow for a shared EE

Full workflow:

~~~text
 1. Inventory jobs, workflows, sites, credentials, EE inheritance
 2. Capture baseline runtime and representative job outputs
 3. Build candidate EE with locked dependencies/versions
 4. Verify provenance, registry permissions, image security
 5. Static tests + render/lookup/filter tests
 6. Connectivity smoke tests for Linux/Windows/Network/API
 7. Real staging apply + post-checks and intentional failure tests
 8. Evaluate mandatory matrix + performance + security
 9. Production approval and canary Job Template selection
10. Run canary, monitor, keep baseline EE available
11. Expand by workload/team/site; verify each wave
12. Only then update shared/default EE if needed
13. Monitor schedules, CI jobs, workflows, and post-change performance
14. Archive artifacts/evidence and path back to baseline
~~~

Each wave must define owners, approvers, job/host lists, change windows, stop conditions, and communication channels. Monitor jobs after an EE switch until **all critical schedule cycles** have run, rather than declaring victory after a single green canary.

### 17.1. Rollout plan template

~~~yaml
# Illustrative plan data; not AWX/AAP role syntax
rollout:
  old_image_digest: "<baseline-digest>"
  new_image_digest: "<candidate-digest>"
  waves:
    - stage: staging
      job_groups: [linux, windows, network, api, workflow]
      approval: automation_platform_owner
    - stage: production_canary
      job_groups: [read_only, low_risk_apply]
      approval: change_manager
    - stage: production_expand
      job_groups: [regional_batches, high_risk_after_review]
      approval: service_owners
  stop_conditions:
    - mandatory_test_failure
    - unexpected_host_unreachable
    - credential_or_secret_issue
    - functional_postcheck_failure
~~~

The template illustrates **reviewable planning**, not something Ansible/AWX executes directly without implementing corresponding workflows, CI/CD jobs, permissions, and real checks.

## 18. Diagnosing when the candidate fails only one job group

| Symptom | Possible cause | Investigation step |
| --- | --- | --- |
| Linux passes, Windows fails | Missing `ansible.windows`, PSRP/WinRM Python deps, TLS/Kerberos | Plugin docs, EE dependencies, Windows credentials/transport |
| Windows passes, Network fails | `ansible.netcommon`/`cisco.ios` incompatibility, network CLI/SSH | FQCN, module version, network OS plugin, auth, CLI output |
| Only cloud/API jobs fail | Missing SDK, CA/proxy, API schema | Python libs in EE, delegated tasks, TLS, rate limits |
| Wrong template output yet task green | Jinja2/filter behavior or input variables changed | Diff structured outputs and test fixtures |
| Vault fails | Missing right Vault ID/credential, runner policy | Secret injection path, RBAC, never print passwords |
| EE image pull fails | Registry auth, tag/digest, CA, or egress | Registry/execution-node logs, image availability |
| Same job passes on laptop, fails in Controller | Different EE/credentials/DNS/SSH config | Compare runtime, execution node, inventory, and secret paths |
| `--syntax-check` passes yet task fails | Runtime/module/execution dependency changed | Real integration test, controlled stack trace |
| Canary fast yet production batch slow | Concurrency, cache, remote API, host scale | Profile per host/batch and resource usage |
| Job succeeds yet functionality broken | Missing post-checks, altered app data/routes | Readiness/version/traffic/API checks, rollback if needed |
| Schedule fails after changing default EE | Template inherited new EE or image cannot pull | Inventory schedules/EE assignment, job events |
| Rolled back EE yet host still broken | Candidate modified files/packages/DB | Restore target state, post-check, and incident response |

Never tweak EE, inventory, playbooks, credentials, and connection plugins all at once just to turn a job "green". Reproduce the failure with the **same Git SHA and inputs**, vary one factor, and re-measure to isolate the cause.

## 19. Real-world scenario: upgrading runtime for Linux, Windows, and network

An organization uses one EE across 70 Job Templates. Automation manages:

- 150 Linux hosts over SSH, some using `become` and custom Jinja2 filters.
- 80 Windows servers via WinRM/PSRP with `ansible.windows` modules.
- 45 switches/routers via `ansible.netcommon` and vendor collections.
- Several CI/CD-triggered workflows calling HTTPS APIs and Vault secrets.

The team wants to upgrade `ansible-core` and update dependencies for security patches. Switching the default EE right away would push 70 templates onto the new runtime at staggered times, making root-cause analysis hard when nightly schedules start failing.

Proper workflow:

1. **Inventory** templates, projects, inventories, credential types, dependencies, and site impacts.
2. **Lock baseline** EE digest, representative run results, registry pull access, and rollback path.
3. **Build separate candidate** using explicitly versioned dependencies.
4. **Run matrix** in lab/staging: SSH, PSRP/WinRM, network CLI, Vault, custom filters, delegated HTTPS/APIs, service restarts/post-checks.
5. **Catch** a Windows test failing on a library import. Because this is a mandatory test, mark **NO-GO** instead of dropping the test to hit a pass percentage.
6. **Fix the dependency**, build a new candidate image digest, and re-run the matrix; results from the old digest do not count as sufficient evidence for the new digest.
7. **Canary in staging then production** across representative templates/hosts per group while keeping remaining jobs on the baseline EE.
8. **Expand in waves**, monitoring schedules, dashboards, post-checks, and registry/execution-node health.
9. **Switch the shared EE only** after all mandatory gates pass and approvers sign off.

Key principle: an image update must be treated as **an automation runtime release**, with the same rigor as OS/package changes on managed systems.

## 20. Mistakes to avoid

1. **Testing only one Linux Job Template:** misses Windows, network, API, and custom plugins.
2. **Checking only `ansible --version`:** misses incompatible collections/SDKs or transports.
3. **Treating `--syntax-check` as sufficient testing:** does not prove module execution, credentials, or real post-checks.
4. **Testing candidate EE with different code/vars than baseline:** cannot separate EE defects from source/config changes.
5. **Failing to reset staging state between mutating runs:** candidate may skip the actual change branches.
6. **Using overwritable image tags:** uncertain whether jobs ran the exact verified bytes.
7. **Changing default EE immediately to "canary":** pulls uninvolved templates/schedules into scope.
8. **Canarying only one host, not by template/dependency:** leaves affected workload types untested.
9. **Ignoring queued/running jobs and schedules:** creates hard-to-diagnose mixed state.
10. **Disabling TLS checks, host-key checks, or exposing secrets to fix runtime errors:** masks serious security flaws.
11. **Deleting the baseline image right after candidate turns green:** destroys the rollback path.
12. **Declaring rollback complete after reverting EE:** changes already pushed to managed hosts remain.
13. **Accepting high overall pass rate while one mandatory test FAILS:** production will hit that exact failing path.
14. **Not testing from real execution nodes:** laptops, lab runners, and production EEs can differ in DNS, CAs, registries, and network routes.

## 21. Practice exercises

1. **Draw dependency graph:** simulate an AWX/Controller setup with 12 Linux, 4 Windows, and 3 network Job Templates plus two workflows; identify which templates directly reference or inherit the shared EE.
2. **Create test matrix:** design at least 10 test cases listing test ID, platform, connection, collection, credential type, expected result, and mandatory status.
3. **Inspect versions inside EE:** from a lab environment, record `ansible --version`, `ansible-galaxy collection list`, Python, and dependency versions; explain why the image digest is also needed.
4. **Keep source revision identical:** run the same `--syntax-check` and smoke tests on hypothetical baseline/candidate EEs, ensuring identical Git SHA and inventory.
5. **Test Jinja2:** render a template with fixed variable inputs across two EEs, compare outputs, and identify filter/lookup differences if any.
6. **Test Linux/Windows/network:** in an authorized lab, run the smoke playbooks from Section 7 over their real transports; explicitly document what each test does **not** prove.
7. **Rehearse rollback:** simulate a failing canary on one Job Template; describe reverting EE assignment to the old digest, handling modified host configs, and verifying post-rollback.
8. **Design approvals:** write a go/no-go matrix covering missing/FAILED tests, performance regressions, secret exposures, and absent baseline images.
9. **Evaluate schedules:** suppose a Job Template did not run during the canary because it runs on a monthly schedule. Explain how to ensure that workload is tested before switching the shared EE.
10. **Write upgrade report:** compile Git SHA, baseline/candidate digests, test IDs, execution nodes, host scope, results, warnings, timestamps, approval, and links to secret-redacted evidence.

## 22. Self-check questions

**Q:** Why is a passing Linux SSH test insufficient to upgrade a shared EE?

**A:** Because the same image may serve WinRM/PSRP, `network_cli`, cloud APIs, custom filters, Vault, and workflows. Each path has distinct dependencies/transports requiring representative tests.

**Q:** Why are `latest` or overwritable image tags insufficient as release identifiers?

**A:** Because a tag can point to different images over time. A registry digest identifies the exact bytes used for testing and rollback, paired with source and build metadata.

**Q:** Can you run only `ansible-playbook --check --diff` before switching an EE?

**A:** No. Check mode does not fully prove runtime, connections, module execution, or real apply behavior; staging integration/post-checks and canaries remain mandatory.

**Q:** Should an EE canary target a single production host or a Job Template?

**A:** Consider **both**: a representative set of Job Templates covering connections/dependencies and a bounded host/site scope. A Linux host does not represent Windows or network jobs.

**Q:** If 11/12 tests pass yet the production-like Vault ID test fails, can you proceed?

**A:** Not if that test is **mandatory**. Stop, find the root cause, fix the candidate, and retest before swapping runtimes serving secret-bearing jobs.

**Q:** Does switching a template back to the old EE automatically restore host configs after a candidate failure?

**A:** No. It only changes the runtime for subsequent job runs per platform mechanics; target systems must be assessed and restored separately if modified.

**Q:** Why might identical code fail on only one execution node under the candidate EE?

**A:** Registry access, CA/proxy settings, network/DNS, resource limits, secret injection, or image caches can differ per node. Compare the actual execution environment at the point of execution.

**Q:** Why monitor schedules even after a shared EE switch succeeds?

**A:** Templates running daily/weekly/monthly may not have run during the canary or immediately after the switch. Ensure coverage for them prior to switching and observe their subsequent key runs.

**Key takeaway:** Replacing a **shared Ansible Execution Environment** is a foundational change capable of affecting many jobs, platforms, credentials, and workflows simultaneously. The safe workflow is **record baseline → build candidate with immutable digest → run workload-based test matrix → staging apply/post-check → canary by template and host → gated expansion → switch shared EE once evidence is complete**, keeping the old image available and recovery plans ready for both runtime and target systems.
