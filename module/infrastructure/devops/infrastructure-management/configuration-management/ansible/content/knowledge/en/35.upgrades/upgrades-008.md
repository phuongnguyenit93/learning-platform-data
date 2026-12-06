# Pinning new versions, archiving test evidence, and preparing rollback

Upgrading Ansible does not end with swapping `ansible-core` or installing a new collection version. For a system configuring dozens or hundreds of machines, operators must also answer three questions: **Exactly which versions were released? What evidence proves that combination was tested? If an incident occurs, how do we roll back without making infrastructure state worse?**

For example, a team upgrades the AWX/Automation Controller Execution Environment (EE) and an Nginx management collection. Test jobs pass, yet a production host fails to restart the service due to an incompatible new config. Switching the EE back to the old version lets you re-run the legacy playbook, yet **does not automatically revert the file written by the new template on the host**. If the upgrade also ran a database migration, rolling back the tooling may not handle the altered schema or data.

This lesson belongs to the **Upgrades** chapter of the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` module. We apply skills from inventory, playbooks, modules, Jinja2, roles, collections, Ansible Vault, and change checking to build a workflow of **pin versions → build candidate → gather evidence → approve → canary/rollout → decide keep or roll back**. The focus is reproducibility and recoverability, not blindly auto-updating everything to latest.

After this lesson, you will be able to:

- Pin versions of `ansible-core`, collections, Python SDKs, EE image, and playbook/role revisions into a **well-defined release bundle**.
- Distinguish **tag**, **version**, **commit SHA**, and **artifact digest**, and explain the role of each identifier.
- Archive evidence for lint, syntax, Molecule/integration tests, inventory scope, idempotency, canary, and application verification.
- Design upgrade records traceable from change request to running artifacts.
- Write rollback runbooks covering both the **execution environment** and **modified configs on managed hosts**.
- Recognize cases that cannot be rolled back by re-running an old role: migrations, written data, rotated credentials, replaced cloud resources.
- Apply decision gates, deployment locks, staging validation, and mid-run failure handling.

## 1. Why must "pinned" and "tested" go hand in hand?

A configuration can be tightly pinned to an **incompatible** set of versions. Conversely, a test suite may pass in an environment containing `latest`, only for `latest` to point to a different artifact by release time. You must link **immutable identifiers** to **evidence from those exact identifiers**.

```mermaid
flowchart TD
    A["Playbook/role code at approved commit"] --> M["Release manifest"]
    B["Pinned ansible-core + collections + Python SDK"] --> M
    C["EE image by immutable digest"] --> M
    D["Environment-specific inventory + config vars"] --> M
    M --> T["Lint, syntax, Molecule, integration"]
    T --> E["Evidence package: versions, outcomes, timestamps"]
    E --> G{"Meets criteria and approved?"}
    G -->|No| R["Keep currently running version"]
    G -->|Yes| K["Monitored canary and rollout"]
    K --> H{"Health, idempotency, drift acceptable?"}
    H -->|Yes| S["Record running version"]
    H -->|No| X["Stop rollout, assess rollback"]
```

| Concept | Meaning | Limitation |
| --- | --- | --- |
| **Pin version** | Requests a specific package/collection version | Registry or distribution source must be secured; version alone does not prove artifact trustworthiness |
| **Commit SHA** | Binds source code to a specific Git commit | Does not automatically lock EE or runtime-fetched dependencies |
| **Image digest** | Identifies exact contents of an OCI/container image | Does not prove playbooks, inventory, and secrets supplied at runtime are identical |
| **Evidence** | Verification proof for a defined combination | Valid only for the scenarios, environment, and time actually tested |
| **Rollback plan** | Remediation steps when an upgrade fails | Cannot automatically reverse every side effect or altered data |

**Critical control point:** the build tested in staging should be the **exact same artifact digest** run in production. If each environment rebuilds from the same tag at different times, two runs may end up with different dependencies.

## 2. Components that must be pinned

### 2.1. Version bundle of an upgrade

Suppose an organization is releasing a set of web-server configuration roles. A candidate release record might include:

```text
Release: config-web-r27
Source revision: reviewed Git commit
Controller runtime: defined Python + ansible-core
Collections: community.general, ansible.posix, ...
Python SDK: packages required by plugins in use
Execution Environment: OCI image by digest
Role vars: application profile, package list, service config
Inventory: environment name, host set, and sync timestamp
Target matrix: Ubuntu 22.04/24.04 or supported OSes
Evidence: CI, staging, canary results and test timestamps
Rollback reference: verified previous release still available
```

These items have **different owners**: Git holds playbooks and roles; manifests manage dependencies; registries store EEs; inventory/sources may live in SCM or cloud; secrets are issued through Ansible Vault/secret managers. They do not all have to live in one file, yet a **release record must link them together**.

### 2.2. Pinning `ansible-core` and Python tooling

Example dependency file for **controller/CI testing**:

**`requirements-test.txt`**

```text
ansible-core==2.18.6
ansible-lint==25.4.0
molecule==25.3.1
```

Version numbers only illustrate **exact-pin syntax**, **not** current recommendations or a claim that these three packages are mutually compatible. In real deployments, choose real, supported versions tested together in the same Python runtime.

Key points:

- `==` specifies an exact Python package version, unlike leaving versions unpinned or using a `>=` range.
- A file pinning only **top-level packages** may not lock all transitive dependencies. Where strict reproducibility is required, use controlled lock/constraint files and verify artifact integrity per your organization's Python tooling.
- If the EE builds from a different dependency file than CI tests, CI outcomes do not accurately reflect production runtime.
- Never run `pip install --upgrade ...` directly on a production controller to see if it breaks; build an isolated candidate environment first.

### 2.3. Pinning collections in `requirements.yml`

Example:

**`collections/requirements.yml`**

```yaml
---
collections:
  - name: community.general
    version: "10.4.0"
  - name: ansible.posix
    version: "2.0.0"
```

These are likewise **format-illustrative values**. Never copy them into production without verifying availability, `requires_ansible`, module docs, and support scope.

Install into a dedicated root:

```bash
ansible-galaxy collection install \
  -r collections/requirements.yml \
  -p ./.ansible/collections

ansible-galaxy collection list -p ./.ansible/collections
```

In Ansible, collections must appear under `ansible_collections/<namespace>/<collection>` within a collection search root. After installing, verify `collections_path`, `ANSIBLE_COLLECTIONS_PATH`, and the effective `ansible.cfg`; **succeeding in installing into one path does not prove Job Templates or CI use that path**.

For production, store organization-vetted collection artifacts in controlled sources. Exact versions in manifests reduce variability, yet **do not by themselves mitigate compromised registries or untrusted artifact substitution**.

### 2.4. Pinning Python SDKs for modules and plugins

Collections may require Python libraries external to Ansible:

| Module/plugin | Potential dependencies | Where to check |
| --- | --- | --- |
| AWS cloud modules or inventory plugins | `boto3`, `botocore`, and related deps | Controller/EE Python when executing there |
| `json_query` filter or similar plugins | `jmespath` per plugin docs | Controller/EE |
| Linux modules executing over SSH | Python/interpreter and libraries on managed host | Target machine |
| Network connection plugins | Collections and platform transport SDKs | Controller/EE |

If a library is needed on a managed node, pinning it in the EE **does not install it onto the managed node**. Clearly record **where each module executes** and pick compatible packages per environment.

### 2.5. Pinning EEs by digest, not mutable tags

Conceptual reference example:

```text
registry.example.org/platform/ansible-ee:release-r27
registry.example.org/platform/ansible-ee@sha256:<64_hex_char_digest>
```

The first line is a human-readable tag that **can point to a different image if the registry allows tag overwrites**. The second line represents a **content-addressable digest** reference. In real operations, replace the placeholder with the valid SHA-256 digest returned by the registry and verify image pull permissions.

In AWX/Automation Controller, Job Templates are bound to specific EEs. Verify the tag/digest of the **EE actually used by jobs**, covering both staging and production; pushing a new image to a registry does not automatically update every Job Template.

### 2.6. Pinning source code and inventory

At release time, record:

```bash
# From the repository checked out for the release
git rev-parse HEAD
git status --porcelain
```

`git rev-parse HEAD` retrieves the current commit; `git status --porcelain` verifies there are no uncommitted changes. Ideally, artifacts are built from a **reviewed commit and clean workspace**. Never use a moving branch like `main` as the sole identifier for rollback.

Inventory can be dynamic, especially when autoscaling creates hosts outside deployments. You do not need to save a full copy containing sensitive metadata into public artifacts. Record at least **inventory source/version, sync timestamp, environment, approved host scope, and actual host count** to trace what the deployment targeted.

## 3. Creating an auditable release manifest

A release manifest is a record describing exactly *what is requested for deployment*. It can live alongside the pipeline or inside a protected release-management system.

**Illustrative example `release-record.yml`:**

```yaml
---
release_id: config-web-r27
environment: staging
change_id: CHG-EXAMPLE-127

source:
  repository: git.example.org/platform/ansible-config
  commit: "0123456789abcdef0123456789abcdef01234567"

runtime:
  ansible_core: "2.18.6"
  ee_image: "registry.example.org/platform/ansible-ee"
  ee_digest: "sha256:REPLACE_WITH_ACTUAL_DIGEST"

collections:
  community.general: "10.4.0"
  ansible.posix: "2.0.0"

targets:
  inventory_source: "staging-app-from-scm"
  host_group: "app"
  approved_limit: "app-staging"
  expected_host_count: 3

evidence:
  suite: "ci-upgrade-compat"
  run_id: "CI-EXAMPLE-902"
  status: "pending"

rollback:
  previous_release: "config-web-r26"
  runbook: "RUNBOOK-UPGRADE-ROLLBACK"
```

This manifest is a **team-defined contract example**, not a default schema recognized natively by Ansible, AWX, or GitHub Actions. Replace `example` values, dummy digests, and host counts with real system data; never mark `passed` or `successful` before real checks run.

**Keep secrets out of the manifest**: never store Vault passwords, private keys, bearer tokens, cloud API keys, or sensitive `hostvars` contents. If a specific secret must be referenced, store the **secret's name or version in a secret manager** and enforce read access controls where issued.

### Candidate vs. approved release

Distinguish:

| State | Meaning |
| --- | --- |
| **Candidate** | New version bundle built, lacking full evidence |
| **Tested** | Passed defined checks within a specific scope |
| **Approved** | Cleared for deployment in an approved environment/scope/window |
| **Canary passed** | Small slice of real environment met observation criteria |
| **Rolled out** | Full scope deployed and verified |
| **Rolled back / Partially recovered** | Restored or still has remaining state to remediate |

Changing only a `status` label in a manifest does not make a workflow safe. Pipelines must block when evidence, approvals, or release identities do not match. Approvals must bind to a **specific artifact/digest, revision, and scope**, not a mutable tag name whose contents can shift.

## 4. Pinning versions inside Execution Environments

For controllers or AWX running via EEs, the execution environment must be built under change control. `ansible-builder` provides a way to describe dependencies in `execution-environment.yml` and produce an OCI image.

**Example `execution-environment.yml` following EE definition version 3:**

```yaml
---
version: 3

images:
  base_image:
    name: "registry.example.org/platform/ee-base@sha256:REPLACE_WITH_VALID_DIGEST"

dependencies:
  ansible_core:
    package_pip: "ansible-core==2.18.6"
  ansible_runner:
    package_pip: "ansible-runner==2.4.0"
  galaxy: "collections/requirements.yml"
  python: "requirements-runtime.txt"
```

**Example `requirements-runtime.txt`:**

```text
boto3==1.35.25
botocore==1.35.25
jmespath==1.0.1
```

All versions and the base image in this example merely illustrate pinning syntax, **not a verified compatible set**. Replace `REPLACE_WITH_VALID_DIGEST` with a valid digest, ensure pull access to the base image, and verify dependencies satisfy the chosen collections/modules. Never build production images verbatim from examples.

Across different builder/EE versions, YAML parameters or filenames may vary: consult `ansible-builder` docs for your organization's version.

Conceptual workflow:

```bash
# Build in an approved build environment
ansible-builder build \
  -f execution-environment.yml \
  -t registry.example.org/platform/ansible-ee:release-r27

# Verify versions inside the candidate image itself
# Exact command depends on container runtime and runner policy
podman run --rm registry.example.org/platform/ansible-ee:release-r27 \
  ansible --version

podman run --rm registry.example.org/platform/ansible-ee:release-r27 \
  ansible-galaxy collection list
```

Whether `podman run ... ansible --version` executes directly depends on the **EE's configured entrypoint/command**; some images require overriding the entrypoint or using pipeline-supported inspection methods. The key idea is **inspecting inside the exact image planned for deployment**, not only on the build host.

After pushing the image, capture the real digest from the registry/container runtime via approved mechanisms, **record it in the manifest**, and reference that exact digest when launching staging and production jobs. If any dependency changes, build a new candidate requiring fresh evidence; never overwrite an approved build under an old tag.

### Exact-pinning top-level items alone may not lock every byte

Even with `==` in the files above, consider:

- Unlocked Python transitive dependencies.
- Base image changes if referenced only by tag.
- OS packages or repositories fetched at build time.
- Galaxy sources lacking mirror/provenance controls.
- Libraries downloaded **at job runtime** if playbooks invoke `pip`/`apt` with `latest`.
- Inventory, `extra_vars`, APIs, or secrets differing between staging and production.

Thus "reproducible enough" should be defined via artifact digests, lock/constraints, source controls, and execution evidence. Pinning **reduces variance**, rather than guaranteeing every external factor stays immutable.

## 5. Archiving test evidence: from a log line to a release decision

A change should only be considered tested if you can trace **which tests ran, on which versions, where, when, who was accountable, and what actually happened**.

### 5.1. Categories of evidence to retain

| Verification layer | Evidence | Meaning |
| --- | --- | --- |
| **Build/provenance** | Commit, dependency manifest, EE digest, builder version | Identifies code and execution environment |
| **Static checks** | YAML/syntax, `ansible-lint`, policy checks | Catches syntax and convention issues before touching hosts |
| **Collection/API** | `ansible-doc`, collection versions, approved requirements | Confirms plugins resolve and options exist |
| **Functional lab** | Molecule converge/idempotence/verify, per-OS tests | Validates roles on representative platforms |
| **Staging** | Playbook results, controlled diffs, health checks, app version | Observes real effects in test environment |
| **Canary** | Host scope, timestamps, readiness/metrics, actual release | Safety signal prior to rollout |
| **Production rollout** | Batch outcomes, final host state, failures/rollbacks | Captures real state rather than exit codes alone |
| **Approval** | Reviewer, decision, approved changes, timestamp | Proves authorization and approved scope |

Not every organization needs to archive full raw stdout. For sensitive data, **verifiable summaries and access-controlled artifacts** can be safer than raw logs containing tokens, internal paths, IPs, or module outputs.

### 5.2. Minimum data for each test run

Example **secret-free record**:

```yaml
---
test_run: "CI-EXAMPLE-902"
release_id: "config-web-r27"
source_commit: "0123456789abcdef0123456789abcdef01234567"
ee_digest: "sha256:REPLACE_WITH_VALID_DIGEST"
started_at_utc: "2026-12-01T01:00:00Z"
finished_at_utc: "2026-12-01T01:05:00Z"
suite: "molecule-web-ubuntu"
platform: "ubuntu-24.04-test-vm"
result: "passed"
checks:
  - "converge"
  - "idempotence"
  - "verify-http"
artifact_sha256: "REPLACE_WITH_TEST_LOG_DIGEST"
```

Timestamps/results here **only illustrate schema structure**, not executed tests. In real pipelines, populate values from actual jobs and verify exit status and real outputs before marking `passed`.

`artifact_sha256` identifies a specific evidence file, yet **does not by itself verify who generated it or that its contents are trustworthy**. Pair it with access-controlled storage, retention periods, audit logs, and provenance/signatures where policy requires.

### 5.3. Keep enough logs without leaking credentials

Logs can contain:

- Module `stdout`/`stderr` or variables from `debug`.
- Diffs of Jinja2-rendered files, including secret-bearing files.
- Internal addresses, hostnames, usernames, or CMDB data.
- Responses from cloud APIs or secret managers.

Before archiving artifacts, classify data and set read permissions. Use `no_log: true` on secret-handling tasks and `diff: false` on sensitive config files. **Ansible Vault encrypts data at rest only**; it does not prevent decrypted secrets from printing to logs. Never dump full `hostvars` or runner environment variables as evidence.

Archive at minimum: exit codes, passing/failing tasks, timestamps, commit/EE digest, host group, and sanitized summaries. When deep logs are needed for debugging, store them in restricted internal channels with appropriate retention limits.

## 6. What evidence actually proves an upgrade is safe?

No single check suffices for every upgrade. Each testing layer has boundaries:

| Tool/method | What it verifies | What it does NOT prove alone |
| --- | --- | --- |
| `ansible --version` | Core, Python, and config of running session | Collection/role business correctness |
| `ansible-galaxy collection list` | Collection present in a search root | APIs, runtime, and production EE match |
| `ansible-doc -t module` | Module FQCN and options resolve | Module runs properly against host/API |
| `--syntax-check` | Syntax, some parse/resolution errors | Runtime behavior and all dynamic includes |
| `ansible-lint` | Static rules/anti-patterns | Comprehensive security or correctness |
| `--check --diff` | Predicted changes on supporting modules | Full simulation without secret leakage |
| Molecule | Scenario results on selected platforms | All OSes, production topology, and real data |
| Staging integration | Behavior in suitable test environment | Impact under production traffic and data |
| Canary | Behavior on part of the live system | All batches or rare edge cases |
| Production health gate | Actual post-deployment state | Long-term impacts or irreversible data |

**Example:** `molecule test` for a web role on Ubuntu 24.04 may pass, yet if production inventory also includes Ubuntu 20.04 or Rocky Linux 9, you need matching evidence or **a narrowed release scope**. Never claim "supports all Linux" after testing only one image.

### Two especially important tests

**Idempotency:** run the role twice with identical inputs and environment; verify the second run makes no changes outside the defined contract. A `shell` task embedding timestamps can report `changed` on every run, complicating reruns and rollbacks.

**Business equivalence:** final state must satisfy service health, version, file permissions, connectivity, data, and application metrics. `changed: false` does not prove the application works; a no-op playbook can also be idempotent.

## 7. Building evidence pipelines in CI

Depending on the CI platform, split into phases:

```mermaid
flowchart TD
    A["Candidate manifest + commit"] --> B["Build EE with pinned dependencies"]
    B --> C["Record actual digest and versions"]
    C --> D["Lint / ansible-doc / syntax"]
    D --> E["Molecule / test matrix"]
    E --> F["Staging integration"]
    F --> G{"All quality gates passed?"}
    G -->|No| X["Archive failed evidence, do not release"]
    G -->|Yes| H["Bind evidence to artifact digest"]
    H --> I["Review + production approval"]
    I --> J["Canary with exact artifact"]
    J --> K{"Canary passes?"}
    K -->|No| R["Stop and run recovery runbook"]
    K -->|Yes| L["Batch rollout + audit"]
```

Example commands in a CI test job properly configured with dependencies:

```bash
# Print non-sensitive info about running versions
ansible --version
ansible-galaxy collection list

# Verify actual modules used by the role
ansible-doc -t module community.general.ini_file

# Verify syntax and lab scope
ansible-playbook -i inventories/lab/hosts.yml site.yml --syntax-check
ansible-playbook -i inventories/lab/hosts.yml site.yml --list-hosts

# Test role on prepared lab platform
molecule test -s default
```

These commands outline a workflow. They run only when the repository contains the matching playbooks, inventories, Molecule scenarios, and required collections/drivers. **Never assume a green outcome without running them.** CI should fail immediately if any mandatory command fails, and never auto-promote to `approved` when a test is skipped.

### Lock the tested artifact

In a real pipeline:

1. **Build once** from the approved commit.
2. **Record the digest** of the EE and related source/artifacts.
3. **Test that exact artifact** in staging.
4. **Promote the artifact by digest** to authorized environments rather than rebuilding from tags.
5. **Verify the digest before launching** production.

If someone updates `requirements.yml` or the Docker base image between testing and deployment, that creates **a new candidate**. Never reuse the old candidate's evidence to approve the new candidate.

## 8. Managing evidence across reruns

When a failed job is rerun, retain both the **initial run** and the **rerun**, rather than overwriting history to show only the final `passed` status.

Example timeline:

| Run | Release/digest | Outcome | Interpretation |
| --- | --- | --- | --- |
| `CI-902`, attempt 1 | `config-web-r27`, digest D | Failed on HTTP verify | Insufficient evidence |
| `CI-902`, attempt 2 | `config-web-r27`, digest D | Passed after fixing test network | Must document reason and environment change |
| `CI-903`, attempt 1 | `config-web-r27b`, digest E | Passed | Distinct artifact; requires its own evidence |

Do not record two different digests as a single test pass. Similarly, if a job reruns yet fetches updated secrets/dynamic inventory or a mutable image tag, **runtime inputs may differ** even if the workflow commit did not change.

### Rollback evidence must also be prepared in advance

Before promoting `r27` to production, prove:

- Artifact **`r26` still exists** and can be pulled/executed.
- Playbooks/roles in `r26` can read the current environment's inventory and secrets.
- Configs/files written by `r27` can be recreated by `r26` or have verified backups.
- No incompatible migrations occurred, or a dedicated data-recovery runbook exists.
- Rollback authorization, approval gates, and deployment locking mechanisms are clear.

Without verifying these prerequisites, "rolling back by switching back to the old tag" is merely an **assumption**, not a verified recovery plan.

## 9. Two rollback layers that must stay separate

This is the core insight of the lesson.

### Layer A — Rolling back execution tooling

Actions may include:

- Switching the Job Template from the candidate EE digest back to the old EE digest.
- Re-running the prior Project revision/collection manifest.
- Restoring compatible controller/CI workflow settings.
- Preserving validated credential, inventory, and network paths.

This **restores the ability to run the old Ansible tooling**, yet does not erase changes the new tooling already made.

### Layer B — Rolling back state on managed hosts or APIs

Actions may include:

- Re-deploying old templates/configs, then validating syntax and safely restarting/reloading.
- Switching application symlinks back to the previous release if artifacts remain available.
- Restoring verifiable backups of files or databases if needed.
- Reverting cloud resources/cluster workloads via assigned owners and IaC.
- Restoring load balancer membership/node health per actual state.

An `r26` playbook **does not automatically know** what `r27` changed if those settings lie outside the state `r26` manages. Therefore confirm **whether the old tooling can bring actual state back to the approved target**.

```mermaid
flowchart TD
    A["Upgrade r27 hits incident"] --> B["Lock deployments, halt new rollouts"]
    B --> C["Determine actual host/app/schema state"]
    C --> D{"Irreversible data or API changes?"}
    D -->|Yes| E["Dedicated data-recovery incident/runbook"]
    D -->|No| F["Restore appropriate r26 artifacts/configs"]
    E --> G["Verify data and compatibility"]
    F --> G
    G --> H["Run compatible EE/playbook under approval"]
    H --> I["Health + version + inventory verification"]
    I --> J{"Full scope stable?"}
    J -->|No| K["Keep incident open, do not auto-close change"]
    J -->|Yes| L["Record rollback and restore traffic safely"]
```

**Never roll back blindly** before understanding the system's current state. For example, if some hosts received the new config, some still hold the old one, and some are draining, verify every host and load-balancer member before issuing a blanket "restore all".

## 10. Classifying impacts: reversible, conditional, and hard to reverse

| Upgrade operation | Recoverability | Prerequisites before deployment |
| --- | --- | --- |
| Replace role-owned config file | Usually rewritable with old version | Old template, backup, syntax/service checks |
| Switch symlink to versioned artifact | Usually switchable back | Old artifact still on host/registry, data compatible |
| Install new package version | Depends on package manager/repo | Old package still available, downgradable without breaking deps |
| Restart/reload service | Not a content rollback | Health checks and config restoration path |
| Modify firewall/routing/network | Can sever management channel | OOB access, auto-rollback timers where supported |
| Rotate SSH keys/credentials | Requires re-provisioning plan | Backup access path, verify old/new keys |
| Replace VM/container | Can lose local state | Images, artifacts, persistent volumes, updated inventory |
| Database schema migration | May be difficult or irreversible | Backups, restore drills, expand-contract strategy |
| Delete data/resources | May be unrecoverable without backups | Approval workflow and dedicated recovery |

Never extrapolate "Ansible is idempotent, therefore it can roll back." **Idempotency** means reapplying the same desired state causes no unintended changes; **reversibility** means you can return to a prior state. They are distinct properties.

## 11. Writing a practical rollback runbook

A good runbook must be readable and executable by someone other than the playbook author during an active incident.

### 11.1. Runbook template

**Name:** `Rollback Ansible configuration release r27 → r26`.

**Trigger conditions:** canary fails, health drops below threshold, error rate exceeds limit, or incompatible config is detected. Specific thresholds are pre-agreed by the service team.

**Inputs to verify:** current release, target release `r26`, approved image digest, Git commit, exact inventory/group, per-host state, backups/old configs, CI/AWX permissions, and decision maker.

**Sequence:**

1. Halt **new rollout waves** and acquire/hold the deployment lock per incident procedure.
2. Inspect job history, affected hosts, service health, LB members, and data state.
3. Classify the failure: EE-only, config/role, data, or infrastructure outside Ansible scope.
4. Confirm `r26` artifacts and execution paths are accessible, without using `latest` or ambiguous paths.
5. Confirm rollback will not destroy data/migrations or impact sibling systems; if it would, switch to a dedicated recovery runbook.
6. Obtain emergency change approval per policy; constrain **inventory and `--limit`**.
7. Restore configs/artifacts host by host or in small batches, verifying services and release version after each batch.
8. Verify the whole group and user access paths, not just exit codes.
9. Document which hosts recovered, which still fail, artifacts used, and owners.
10. Close the incident/upgrade **only when real post-conditions hold**.

Runbooks must specify fallback management channels when SSH/WinRM/network access breaks. If an upgrade task modifies firewalls or network devices, never assume you can reconnect with the very playbook that severed access.

### 11.2. Example playbook verifying the restored release

**`verify-release.yml`** — example for a demo application exposing two HTTP endpoints:

```yaml
---
- name: Verify release and readiness on selected hosts
  hosts: app
  gather_facts: false
  serial: 1

  vars:
    expected_release: "{{ lookup('ansible.builtin.env', 'EXPECTED_RELEASE') }}"

  pre_tasks:
    - name: Allow only release IDs matching approved format
      ansible.builtin.assert:
        that:
          - expected_release is match('^config-web-r[0-9]+$')
        fail_msg: "EXPECTED_RELEASE does not match approved format."

  tasks:
    - name: Check HTTP readiness on host
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/ready
        status_code: 200
        timeout: 5
      register: readiness
      retries: 10
      delay: 3
      until: readiness.status | default(0) == 200

    - name: Read application release ID
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/version
        return_content: true
        status_code: 200
      register: version_response

    - name: Confirm host actually serves requested release
      ansible.builtin.assert:
        that:
          - version_response.json.release == expected_release
        fail_msg: "Host is not running the requested release."
```

This example assumes `GET /version` returns JSON like `{"release":"config-web-r26"}` and `GET /ready` returns 200 when healthy. That is a **demo interface**, not a built-in endpoint of Ansible or every app. The verification playbook assumes `uri` runs on a Linux managed host with Python and port 8080 reachable on loopback. Where real apps lack these endpoints, substitute system-native checks.

Illustrative command via an authorized runner/EE:

```bash
# Illustrative example; do not run outside an approved rollback procedure
EXPECTED_RELEASE=config-web-r26 \
ansible-playbook \
  -i inventories/prod/hosts.yml \
  verify-release.yml \
  --limit app-canary
```

**Important:** this is a **verification** playbook; it performs no rollback. Rollback requires its own tested playbook/role or runbook with preconditions and approvals. Never mask complex restoration behind a mock `ansible-playbook rollback.yml` command without designing its logic, permissions, and state safety.

### 11.3. When rollback must restore files

Suppose a role uses `ansible.builtin.template` for `/etc/example-app/app.conf`. Rollback might look like:

```yaml
---
- name: Restore approved template version on lab hosts
  hosts: app_lab
  become: true
  serial: 1

  tasks:
    - name: Place app config from r26 template in pinned repository
      ansible.builtin.template:
        src: app-r26.conf.j2
        dest: /etc/example-app/app.conf
        owner: root
        group: root
        mode: "0640"
        validate: "/usr/local/bin/check-example-config %s"
      notify: Reload example-app

  handlers:
    - name: Reload example-app
      ansible.builtin.service:
        name: example-app
        state: reloaded
```

This snippet is a **hypothetical lab pattern**: `/usr/local/bin/check-example-config` and service `example-app` must genuinely exist and support checking/reloading. In production, use your service's real syntax validator; if none exists, do not copy this `validate` command verbatim. The `app-r26.conf.j2` template must be **approved code**, unmodified during rollback.

`validate` checks the temporary file before replacing the target per module capability, yet **does not prove the service or whole cluster works**. Add health/version checks, data checks, and load balancer verification.

## 12. What happens when rollback is blocked by a migration?

Suppose an upgrade changes config file formats while migrating the database schema from `schema-1` to `schema-2`. Post-upgrade:

```text
app01: release r27, schema-2
app02: release r27, schema-2
app03: release r26, schema-2
```

If release `r26` **cannot read `schema-2`**, simply switching EE/playbooks back to `r26` can bring the service down across all hosts. At that point, assess:

- Is there an **expand-contract** schema strategy allowing both releases to operate during transition?
- Is there a backup tested for restoration?
- Does the migration support reversal without losing newly written data?
- How will data written while `r27` was live be handled?
- Should you roll **forward** with a compatible patch fix instead of rolling back?

For large stateful systems, the safer option may be **fix forward** via a controlled patch, or data recovery evaluated against RPO/RTO. Ansible cannot turn an irreversible migration into an idempotent/rollbackable step.

## 13. Rolling back after an interrupted run

Mid-run failures often leave inconsistent state:

| Host | Before upgrade | When `r27` job failed |
| --- | --- | --- |
| `app01` | r26 | r27, healthy |
| `app02` | r26 | r27, healthy |
| `app03` | r26 | r27, service failed |
| `app04` | r26 | Unprocessed, still r26 |

You cannot rely solely on job status `failed` to assume all hosts remained on `r26`. Gather **per-host versions** and health, accounting for side effects already executed.

### Remediation options

| Actual situation | Options to consider |
| --- | --- |
| Transient network glitch, idempotent role, `r27` still approved | Rerun with locking/state checks and targeted host limits |
| `r27` broke config yet `r26` remains compatible | Roll back files/artifacts and verify in batches |
| `r27` altered schema incompatibly with `r26` | Switch to data runbook or fix forward |
| `r27` rotated credentials and old keys were revoked | Verify emergency access path before running old role |
| `r27` replaced VMs/cloud resources | Involve IaC/backup/updated inventory owners, not just swapping collections |

**Never delete job history and rerun just to clean up logs.** Preserve evidence of the failure and recovery process so you know which hosts received changes and avoid re-running non-idempotent steps blindly.

## 14. Approvals, deployment locks, and execution permissions

A rollback runbook helps only if during an incident the team **actually has permission** to run the right artifact without another rollout overwriting it.

### Minimum requirements

1. Only one workflow may mutate **the same host/resource group** at a time, enforced via deployment locks or shared orchestration.
2. Clear owner/team authorized to trigger rollback; any break-glass rules must be controlled and logged.
3. Rollback jobs pin **specific project revisions and EE digests**, never pulling `latest` or advancing branches.
4. Machine credentials, Vault credentials, and inventories are properly scoped per environment; never pass passwords via extra vars/logs.
5. `--limit` and inventory scope are verified before execution, prioritizing canaries or failing hosts per runbook.
6. If an upgrade job is aborted mid-flight, inspect actual state before permitting another job; a released lock **does not prove** system health.

### What must the approval gate see?

| Field | Expected value |
| --- | --- |
| Change ID | Upgrade/rollback request trace |
| Candidate release + digest | Artifact planned for deployment, not a mutable tag |
| Previous release + digest | Recoverable artifact |
| Test evidence | Suite, platforms, outcomes, artifact IDs |
| Host scope | Groups, host count, canary, environment |
| Runtime risk | Package changes, service reloads, network, migrations |
| Recovery criteria | Conditions triggering rollback/fix forward |
| Approver + timestamp | Authority and change window |

Approval should not just be an "OK" comment on Git that jobs can bypass. CI/AWX must enforce technical controls blocking production jobs until valid approval exists, and restrict runners/credentials so gates cannot be circumvented.

## 15. An upgrade plan with tested rollback

### Phase A — Preparation

1. **Survey running versions**: EE digest, Git commit, `ansible-core`, collections, Python SDK, target OS/API, inventory source.
2. **Assess compatibility**: `requires_ansible` metadata, module APIs, Python versions, OS/device support; document uncertainties.
3. **Preserve old release**: confirm pinned old artifacts/EE/playbooks/roles remain fetchable, plus config/data backups and restore procedures.
4. **Define health criteria**: actual release version, endpoints, service state, error rates, healthy host counts, matching SLAs.
5. **Build candidate** from new manifest, pin base image/dependencies; record digest.
6. **Run CI and test matrix**; store sanitized logs, versions, results, and approvers.

### Phase B — Execution

1. Confirm no active incident or competing deployment targets the same scope.
2. Lock approved artifact digest, host scope, and versions.
3. Deploy candidate to **staging** and verify, without rebuilding from tags afterward.
4. Obtain production approval; acquire deployment lock.
5. Deploy **canary**, verify app version, readiness, metrics, and actual state.
6. Expand via `serial`/batches; halt if health gates fail.
7. Record outcomes for every host and actual version, including skipped/unreachable hosts.

### Phase C — Close change or recover

- **If successful:** mark release deployed, archive evidence, metadata, and rollback references.
- **If failed:** halt rollout; assess side effects, choose rollback or fix forward, run approved runbook.
- **If partially recovered:** status remains **partial/incident open**; never close merely because a rollback playbook returned exit code 0.

```mermaid
flowchart TD
    A["Baseline + backup r26"] --> B["Candidate + manifest r27"]
    B --> C["CI / staging evidence"]
    C --> D{"Approve?"}
    D -->|No| X["Continue using r26"]
    D -->|Yes| E["Lock + canary"]
    E --> F{"Health acceptable?"}
    F -->|No| R["Classify impact, rollback/fix forward"]
    F -->|Yes| G["Batch rollout"]
    G --> H{"Full scope healthy?"}
    H -->|No| R
    H -->|Yes| I["Archive release record and audit"]
    R --> J["Re-verify version, data, and health"]
    J --> K{"Recovered?"}
    K -->|No| L["Keep incident open, continue investigation"]
    K -->|Yes| M["Record recovery outcome"]
```

## 16. Testing recoverability without touching production

A **rollback drill** in lab/staging exposes flawed assumptions before you rely on them during a real incident.

### Drill exercise across two hypothetical releases

Suppose a role creates a config file for a demo service. Release `r26` writes:

```ini
[app]
mode=stable
```

Release `r27` writes:

```ini
[app]
mode=optimized
```

Drill steps:

1. Provision an isolated test VM or container matching target OS and permissions.
2. Run **EE/playbook `r26`** to configure the file; record checksum, mode, and simulated health.
3. Run **EE/playbook `r27`** to upgrade; verify the file updated per contract.
4. Trigger a simulated rollback condition; block other jobs on the test host.
5. Run **pinned EE/playbook `r26`** to restore the file; verify mode/content.
6. Re-run playbook `r26` to observe idempotency.
7. Verify the service meets all post-conditions; archive evidence that the return path was exercised.

You do not need to create real roles/EEs right inside this reading exercise. These steps describe the **drill design**, not already-executed results. For real services, correct file contents are just one check; also verify service reloads, live versions, dependencies, and data.

### Rollback drill evidence

| Checkpoint | Data to record |
| --- | --- |
| Baseline `r26` | Git revision, EE digest, file/service state |
| Candidate `r27` | Revision/digest, expected changes |
| Post-upgrade | Actual state and check results |
| Post-rollback | `r26` state, health, and idempotency |
| Issues found | Failed tasks, permissions, dependencies, or recovery time |
| Drill limitations | Single OS tested? No traffic? No DB? |

A rollback drill on a **static file** does not prove a production database migration can roll back. Rehearse side effects matching your system's real nature separately.

## 17. Common mistakes

| Mistake | Consequence | Appropriate practice |
| --- | --- | --- |
| Installing latest `ansible-core` and collections at runtime | Two jobs from the same source use different versions | Pin versions and lock dependencies inside the EE |
| Pinning Git branch `main` instead of a commit | Branch advances, hindering reproducible rollback | Record the approved commit SHA |
| Recording only the EE tag without digest | Tag can be overwritten with a different image | Use digests when identifying execution artifacts |
| CI tests on laptop while production uses a different EE | Evidence does not represent production | Test inside the exact candidate EE |
| Saving only `"passed"` status | Unknown which tests ran or what scope | Save run ID, revisions, environment, checks, timestamps |
| Archiving full unredacted stdout | Risks exposing secrets/host metadata | Store minimal sanitized artifacts and restrict access |
| Deleting old EE and packages | No artifacts left to revert to | Verify retention and pull access before rollout |
| Assuming reverting EE undoes new configs | Files/DB/services retain new state | Maintain dedicated state-rollback runbooks |
| Ignoring migrations | Old release may fail to read new data | Expand-contract, backups, restore drills, or fix forward |
| Rerunning old job after newer version deployed | Can accidentally downgrade systems | Check active release and require explicit approval |
| Ignoring mid-flight job failures | Hosts remain in mixed state | Verify per-host state, audit, handle partial rollouts |
| Skipping canary because `--check` passed | Check mode does not simulate all modules | Require real integration and canary runs |
| Closing change despite `UNREACHABLE` hosts | Full scope not confirmed healthy | Review host scope and live health |
| Enabling `--diff` on secret configs | Can write plaintext into logs | Set `diff: false`, `no_log`, protect artifacts |
| Not locking deployments during rollback | Competing job overwrites recovery | Use mutexes/shared orchestration and incident gates |
| Using `latest` for packages on managed hosts | Config drifts between runs | Pin package/artifact versions when contract demands |

## 18. Practice scenarios

**Scenario 1 — Versions pinned yet build non-reproducible.** A team pins `ansible-core==...` and exact `community.general`, yet the EE base uses tag `latest`. Can you guarantee two builds produce identical environments?

> **Hint:** No. Base images can change; transitive dependencies and OS packages can also differ. Pin the base digest, control dependency sources/locks, and use the exact tested image digest.

**Scenario 2 — Evidence unlinked from artifact.** Staging tested EE digest A, while production ran EE digest B under the same tag name. Is staging approval sufficient?

> **Hint:** No. These are two distinct artifacts; either verify B's equivalence via controlled artifact promotion or retest B through organizational quality gates.

**Scenario 3 — Rollback changed only EE.** The new release wrote an incompatible Nginx config and failed. The Job Template reverted to the old EE, yet Nginx still fails to start. Why?

> **Hint:** Switching the EE changes only Ansible's execution runtime, without restoring host files. Run the old role/template or restore backups, validate config, restart the service, and verify health.

**Scenario 4 — Database migration.** Release `r27` migrated the DB schema such that `r26` cannot read it. Should you immediately roll back code and roles first?

> **Hint:** Not by default. Assess the migration, post-upgrade writes, backup/restore options, and fix-forward or expand-contract strategies; avoid reverting blindly without a safe recovery path.

**Scenario 5 — Rerun after network failure.** A canary job failed with an SSH timeout after completing several tasks. Is clicking rerun sufficient?

> **Hint:** No. Check actual release/file/service state, non-idempotent tasks, and locks; only then rerun with the same artifact or recover per approved runbook.

**Scenario 6 — Evidence contains secrets.** CI archives full `ansible-playbook --diff` output as evidence, including a task rendering a DB password file. What must change?

> **Hint:** Never store plaintext secrets. Restrict `--diff` or set `diff: false` and `no_log: true` on sensitive tasks, tighten log permissions, and keep secret-free evidence instead.

**Scenario 7 — Old collection missing from registry.** A runbook states "reinstall collection 9.x", yet the registry deleted that artifact. Is rollback adequately prepared?

> **Hint:** No. Ensure approved exact artifacts remain retrievable via retention/mirrors or keep the tested old EE digest before deploying.

**Scenario 8 — Ubuntu canary passes, Rocky fails.** CI tested only Ubuntu, while production inventory includes Rocky Linux. Should the Rocky batch proceed?

> **Hint:** Not without compatibility evidence. Test on the matching target OS or narrow upgrade scope, checking package names, Python, and service handling.

**Scenario 9 — Overwritten EE tag in AWX.** The team pushes a new image under an old tag; Job Templates reference only that tag. How do you know which artifact a job ran?

> **Hint:** Check the actual image digest resolved at job execution, registry resolution, and job records. Better yet, bind immutable artifact digests and store them in release manifests to remove ambiguity.

**Scenario 10 — Canary rollback succeeds.** Rollback was tested on one VM lacking a DB or load balancer. Can production rollback be declared fully proven?

> **Hint:** No. That only proves single-VM/role scope. Test or prepare dedicated runbooks for migrations, multi-host clusters, LBs, credentials, and production dependencies.

## 19. Final checklist before approving an upgrade

| Item | Pass criterion |
| --- | --- |
| Source revision | Reviewed playbook/role commit, clean workspace |
| `ansible-core` | Exact version verified inside the target EE |
| Collections | FQCNs, exact versions, compatible metadata, trusted sources |
| Python/SDK | Dependencies complete and located where plugins/modules run |
| EE | Immutable image digest, verified pull access and retention |
| Inventory | Environment/source/host scope confirmed, no wrong hosts targeted |
| Test evidence | Lint/syntax/Molecule/integration have run IDs and real outcomes |
| Test matrix | Target OSes/APIs and versions within supported ranges |
| Security | Zero secrets in manifests, diffs, logs, or artifacts |
| Staging | Tested on exact candidate artifact and real state verified |
| Approval | Approver sees candidate/digest, scope, and risks |
| Deploy lock | No competing job modifies the same resources during rollout/rollback |
| Canary | Readiness, release version, errors, and metrics pass |
| Previous release | Prior EE/playbooks/configs/backups remain usable |
| Rollback drill | Recovery evidence covers critical impact types |
| Side effects | Plans exist for migrations, credential rotations, deletions |
| Audit | Batch outcomes, per-host states, partial states, and recovery recorded |

## 20. Key takeaways

1. **Pin a version bundle, not just one package.** `ansible-core`, collections, SDKs, EE, Git revision, and target matrix all shape outcomes.
2. **What gets tested must be what gets released.** Commits and image digests tie evidence directly to exact code/artifacts.
3. **Archive test evidence with context:** what ran, where, on which versions, results, and limitations; never mark `passed` without running.
4. **Protect data in evidence:** Ansible Vault does not automatically guard runtime logs; handle `no_log`, `--diff`, artifact permissions, and secrets properly.
5. **Separate runtime rollback from state rollback.** Switching back to the old EE does not automatically undo altered files, services, DBs, cloud resources, or credentials.
6. **Idempotency does not imply reversibility.** Hard-to-reverse changes require backups, runbooks, fix-forward strategies, or deciding not to upgrade.
7. **Rehearse the return path before production.** Retain exact old artifacts, run relevant rollback drills, and confirm operators hold execution rights.
8. **Never close an incident while state remains partial.** Judge by health, versions, host scope, and audits—not job exit code alone.

References: [Ansible — Installing collections](https://docs.ansible.com/ansible/latest/collections_guide/collections_installing.html), [Ansible — Using collections](https://docs.ansible.com/ansible/latest/collections_guide/collections_using_playbooks.html), [Ansible Builder — Execution environment definition](https://ansible.readthedocs.io/projects/builder/en/stable/definition/), [Ansible — Playbook check and diff mode](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_checkmode.html), [Ansible — Error handling](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_error_handling.html), [Ansible — Testing strategies](https://docs.ansible.com/ansible/latest/reference_appendices/test_strategies.html), [Ansible Vault](https://docs.ansible.com/ansible/latest/vault_guide/index.html).
