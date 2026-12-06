# Storing Run Evidence and Dependency Version Metadata

In an Ansible infrastructure configuration automation system, the post-deployment question is not merely **“did the pipeline turn green?”**. When a machine hits an incident days later, operations needs to know **which playbook ran, on which hosts, where variables came from, which Ansible/collection/role versions executed, which steps actually changed state, and what post-deployment checks reported**.

Keeping only a “job succeeded” notice makes it hard to reproduce bugs or distinguish failures caused by config edits, collection updates, inventory changes, OS package updates, or secret rotation. Every CI/CD run should therefore emit a **run evidence bundle** with clear scope and version traces, stored under appropriate access, retention, and security policies.

This lesson belongs to the **CI/CD Integration** chapter of the Ansible module, connecting inventory, SSH/WinRM, playbooks, modules, Jinja2, roles, collections, Vault, `--check`, and consistent multi-host management.

The objective is to establish an **record → verify → store → query → reuse evidence** workflow supporting audits, incident investigations, and upgrade/rollback decisions without leaking secrets.

## 1. Run Evidence Differs from Pipeline Success

A CI job can exit with code 0 without proving the system reached the right state:

- Ansible might have targeted the **wrong host group** due to an inventory or `--limit` mistake.
- A playbook can succeed even when a `when` condition skips critical tasks.
- A template task reports `ok`, yet the service never reloaded and the app endpoint is not ready.
- Packages installed, but the runner's collection version differed from the tested version.
- The job might have pulled secrets from another environment or loaded extra vars overriding defaults.
- `ignore_errors` or `rescue` might prevent a task failure from failing the overall job.

Evidence should therefore answer **who/what/where/when/which versions/what outcome**, rather than saving a pipeline screenshot alone.

| Evidence Group | Question Answered | Examples |
| --- | --- | --- |
| **Execution source** | Which source code? | Commit SHA, branch/tag, change request ID |
| **Execution context** | Which job, who approved, which environment? | CI run ID, staging, canary |
| **Tools and dependencies** | Which versions executed? | Ansible Core, Python, collections, roles, runner image |
| **Scope** | Which hosts were targeted? | Inventory source, `--list-hosts`, canary limit |
| **Impact** | Which tasks changed or failed? | Task results, `PLAY RECAP`, changed/failed/skipped |
| **Verification** | Is the system healthy post-run? | Health checks, smoke tests, idempotency check results |
| **Artifacts and integrity** | Can this exact evidence bundle be verified? | SHA-256 checksums, storage location, retention |

Do not confuse **observed evidence** with **absolute guarantees**. Logs report what tools observed; confirming the application works requires real state probes, and trusting artifacts requires controlling creation sources, write permissions, and authentication.

## 2. Diagram of the Evidence Chain in CI/CD

A reference flow:

```mermaid
flowchart TD
    A["Commit / Pull request"] --> B["Syntax, lint, and inventory checks"]
    B --> C["Install dependencies from pinned manifests"]
    C --> D["Record metadata and actual versions"]
    D --> E["Check mode and approved deployment"]
    E --> F["Save exit code, task results, recap"]
    F --> G["Run health / final state checks"]
    G --> H["Screen for sensitive data"]
    H --> I["Upload artifact with access control and retention"]
    I --> J["Query during audits, incidents, or rollbacks"]
```

Any stage can fail, so retain **minimal evidence even on job failure**. For example, if collection installation fails, that failure still needs the commit, version requirements file, and error message; never fake success merely because a final evidence-collection step ran cleanly.

### Minimum Data to Capture per Run

A practical evidence bundle typically includes:

1. **Identifiers:** CI run ID, UTC start/end timestamps, commit SHA, and environment.
2. **Execution inputs:** playbook name, inventory source, operation mode (syntax-check, check, or apply), host limits, and batch strategy.
3. **Controller versions:** `ansible --version`, Python runtime, and installed collections/roles.
4. **Dependency trace:** contents or checksums of reviewed requirements/lock files; approved artifact paths and sources.
5. **Results:** exit code, host reachability, changed/failed/skipped task counts, recap, and health outcomes.
6. **Storage policy:** artifact path, access permissions, retention period, and link to deployment/change request.

You do not necessarily need to store all facts or full inventory variables. Those often contain internal IPs, hostnames, usernames, or secrets while adding little value for proving the run.

## 3. Which Versions Must Be Recorded?

In Ansible, **playbook version and tool versions are not the same thing**.

| Component | Why It Matters | Suggested Capture Command |
| --- | --- | --- |
| Source commit | Identifies reviewed playbooks, internal roles, templates, inventory | `git rev-parse HEAD` |
| Ansible Core | Affects syntax and module/engine behavior | `ansible --version` |
| Python / controller runtime | Affects plugins, client libraries, execution behavior | `python3 --version`, runner/image info |
| Collections | Provide modules and plugins outside `ansible.builtin` | `ansible-galaxy collection list` |
| Standalone roles | Contain reusable logic from Galaxy/Git | `ansible-galaxy role list` and pinned requirements |
| Python dependencies | e.g., WinRM libs, cloud SDKs, Kubernetes clients | Lockfile/pinned requirements and installed environment |
| Inventory/source | Determines hosts and per-environment variables | Inventory file/plugin, commit, scope |
| Application artifact | Identifies the exact app deployed by Ansible | Image digest, package checksum, release ID |
| OS / runner image | Affects executables and controller environment | Image ID, runner VM, or base image version |

**Do not record only `ansible --version` and assume all dependencies are locked.** Ansible Core's version does not describe external collections; collections have independent lifecycles and versions.

A non-mutating collection script:

```bash
mkdir -p evidence

git rev-parse HEAD > evidence/commit.txt
git status --short > evidence/worktree-status.txt
ansible --version > evidence/ansible-version.txt
python3 --version > evidence/python-version.txt 2>&1
ansible-galaxy collection list > evidence/collections.txt
ansible-galaxy role list > evidence/roles.txt
```

These commands run **on the controller** without connecting to targets. `worktree-status.txt` reveals if the job ran with uncommitted changes. In CI, generally enforce a clean workspace or immutable source artifacts from the chosen commit.

**Path warning:** output from `ansible --version` and `ansible-galaxy collection list` may reveal runner install paths or internal details. Store only in authorized artifact stores and never publish raw outputs containing infrastructure-identifying data.

### 3.1. “Requested Version” vs. “Installed Version” Are Two Separate Pieces of Evidence

Requirements files answer **“what did the pipeline intend to use?”**. Post-install lists answer **“what does the runtime environment actually see?”**.

Example `requirements.yml`:

```yaml
---
collections:
  - name: ansible.posix
    version: "==2.0.0"
```

Example `ci/requirements-tools.txt`:

```text
ansible-core==2.19.0
```

These version numbers **only illustrate pinning syntax**; select versions tested and still covered by your organization's support policy. Pinning `ansible-core` directly does not automatically lock transitive Python packages; for high reproducibility, use hashed lockfiles or prebuilt, verified controller images.

Install collections into a project-local path:

```bash
ansible-galaxy collection install \
  -r requirements.yml \
  -p ./.ansible/collections
```

If a collection already exists on a higher-precedence path, playbooks may load the wrong version. Pin `ANSIBLE_COLLECTIONS_PATH` or your organization's configured path, then inspect `ansible-galaxy collection list` inside **the exact environment running the playbook**.

### 3.2. Standalone Roles vs. Roles Inside Collections

For roles packaged inside a collection, such as `acme.platform.os_baseline`, the `acme.platform` collection version defines the release containing that role.

For external roles installed from Galaxy/Git outside collections, use a dedicated requirements file and record pinned sources/versions. Never treat a role name alone as sufficient evidence if its version tracks a moving branch.

```yaml
# requirements-roles.yml — illustrates a separately managed role
---
roles:
  - name: os_baseline
    src: https://git.example.invalid/platform/os-baseline.git
    scm: git
    version: v1.4.2
```

`git.example.invalid` is an illustrative address. Tag `v1.4.2` is reliably reproducible only if the repository forbids moving tags; verifying the actual commit and pinning immutable commits is safer when needed. For private dependencies, provide credentials separately in CI rather than embedding tokens in URLs saved as evidence.

## 4. Designing an Artifact Directory for a Run

An evidence bundle should use a **consistent layout** for automated querying:

```text
evidence/
├── run-metadata.txt
├── commit.txt
├── worktree-status.txt
├── ansible-version.txt
├── python-version.txt
├── collections.txt
├── roles.txt
├── requirements-sha256.txt
├── target-scope.txt
├── syntax-check.log
├── execution.log
├── result.txt
└── health-result.txt
```

Not every job produces every file; if syntax-check fails, `execution.log` will not exist. That is why `result.txt` or CI metadata must distinguish **which stages ran and which did not**.

Filenames provide no security on their own. If artifacts list internal hosts/IPs, restrict viewers; if a secret leaks accidentally, treat it as a security incident rather than just shortening retention.

### How Should Metadata Be Structured?

A minimal logical record (values below are illustrative only):

```yaml
run_id: staging-1042
started_at_utc: "2026-11-20T03:45:00Z"
environment: staging
commit: 0123456789abcdef0123456789abcdef01234567
playbook: playbooks/deploy.yml
inventory_source: inventories/staging/hosts.yml
scope: staging-canary
mode: apply
ansible_core_version: "2.19.0"
collections_manifest: collections.txt
requirements_digest_file: requirements-sha256.txt
exit_code: 0
health_result: passed
```

Fields such as `exit_code` and `health_result` must come **from actual execution results**, never pre-filled as “passed” beforehand. Version numbers and dates are sample values and do not represent any real deployed infrastructure.

If your CI platform exposes a run ID, job link, approver, or deployment ID, link to them instead of duplicating sensitive details. Maintain a common correlation ID connecting **code change → run → artifacts → host state**.

## 5. Capturing Execution Logs While Preserving Exit Codes

To capture logs, redirect stdout/stderr to a file. Example on a **Linux runner authorized to reach staging**, with secrets securely provisioned:

```bash
mkdir -p evidence

set +e
ansible-playbook \
  -i inventories/staging/hosts.yml \
  playbooks/deploy.yml \
  --limit staging-canary \
  > evidence/execution.log 2>&1
rc=$?
set -e

printf 'exit_code=%s\n' "$rc" > evidence/result.txt
exit "$rc"
```

This keeps the log file even when the playbook fails, while **not turning a deployment error into a green CI result**. Never run `ansible-playbook ... || true` just to upload artifacts: doing so swallows the failure signal.

Note: redirecting logs does not strip secrets. Ansible can print task parameters, hosts, error messages, or diffs; sensitive tasks must be designed beforehand to avoid leaks. If a job writes secrets to logs, rotate/revoke the secret and handle the artifact under incident procedures.

### Reading `PLAY RECAP`

Example:

```text
PLAY RECAP ***************************************************************
staging-api-01 : ok=24 changed=3 unreachable=0 failed=0 skipped=2 rescued=0 ignored=0
staging-api-02 : ok=24 changed=0 unreachable=0 failed=0 skipped=2 rescued=0 ignored=0
```

These numbers are examples. They show **which hosts changed**, not a “guarantee” that every change was correct. `skipped` could mean a valid conditional or an accidentally bypassed step. `rescued` and `ignored` can mask handled/intentionally bypassed errors; inspect detailed task logs.

For automated reporting, configure structured callback/event output to get **structured data**. Parsing plain text logs with regex breaks easily across Ansible versions, callback plugins, or log formats. If using AWX/Automation Controller or runner event artifacts, understand event fields and platform retention policies.

## 6. Recording Host Scope Without Exposing Excess Data

Before running, inspect the target scope:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/deploy.yml --list-hosts \
  > evidence/target-scope.txt
```

This catches wrong inventories or `--limit` values. **If the real deployment command uses `--limit staging-canary`**, the scope-recording command must use **that exact same limit**:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/deploy.yml \
  --limit staging-canary --list-hosts \
  > evidence/target-scope.txt
```

Never record a broader host list and treat it as evidence of actual run scope. Alongside the inventory name, record inventory type (static vs. dynamic plugin), source commit/config, and snapshot timestamp.

**With dynamic inventories:** hosts can scale up/down between listing and execution. When strict auditing is needed, snapshot/freeze the host scope or extract actual execution event records rather than treating `--list-hosts` as sole proof.

Avoid saving full `ansible-inventory --list` output by default, as it can include host vars, internal configs, or sensitive data. Record filtered host lists and minimal metadata suited to viewer permissions.

## 7. Recording Checksums and Cross-Checking Artifacts

SHA-256 checksums detect if files changed after creation:

```bash
sha256sum requirements.yml ci/requirements-tools.txt \
  > evidence/requirements-sha256.txt
```

You can also hash the application artifact and tie it to the deployment:

```bash
sha256sum dist/demo-api-1.2.3.tar.gz \
  > evidence/application-sha256.txt
```

The second command assumes the real artifact exists and is used in the job. When deploying container images, record the resolved **image digest** rather than a mutable tag alone.

**Checksums alone do not prove authenticity.** If an attacker alters both the artifact and checksum in the same store, checks still match. For high-risk supply chains, combine checksums with digital signatures/provenance, immutable artifact storage, access policies, and links to approved builds.

### Never Put Secrets in Requirements Files

Lockfiles or dependency outputs can occasionally contain private registry URLs with embedded tokens if misconfigured. Supply credentials via secret stores rather than committing tokens in URLs. If capturing `pip freeze`, inspect outputs before upload because VCS/direct-URL dependencies can accidentally contain credentials or sensitive paths.

## 8. Sample CI Workflow: Retaining Evidence Even on Failure

The example below uses **GitHub Actions** to illustrate the concept. Adapt the same principles to GitLab CI, Jenkins, or other platforms.

### Example Prerequisites

- The repository contains `playbooks/deploy.yml`, `requirements.yml`, `ci/requirements-tools.txt`, and `inventories/staging/hosts.yml`.
- Staging has a valid `staging-canary` group and the playbook has been reviewed.
- The `self-hosted` runner can reach staging and has SSH/WinRM accounts provisioned **through a secure mechanism**. The example **omits SSH key provisioning**, as that depends on infrastructure setup.
- `ANSIBLE_VAULT_PASSWORD` is configured in CI secrets; the workflow never prints it.
- The runner is trusted, has Python 3, `sha256sum`, and `bash`. Repository permissions and staging environment approvals must be configured.
- The example triggers only manually (`workflow_dispatch`). Never let untrusted pull requests invoke runners holding deployment credentials.

**`.github/workflows/ansible-staging.yml`**

```yaml
name: ansible-staging-evidence

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  deploy-staging:
    runs-on: [self-hosted, linux, ansible-staging]
    environment: staging
    timeout-minutes: 45

    env:
      ANSIBLE_COLLECTIONS_PATH: ${{ github.workspace }}/.ansible/collections
      ANSIBLE_HOST_KEY_CHECKING: "True"

    steps:
      - name: Checkout selected source
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Install declared tool and collection versions
        shell: bash
        run: |
          python3 -m venv .venv
          . .venv/bin/activate
          python -m pip install -r ci/requirements-tools.txt
          ansible-galaxy collection install \
            -r requirements.yml -p ./.ansible/collections

      - name: Collect non-sensitive metadata
        shell: bash
        run: |
          . .venv/bin/activate
          mkdir -p evidence
          git rev-parse HEAD > evidence/commit.txt
          git status --short > evidence/worktree-status.txt
          ansible --version > evidence/ansible-version.txt
          python --version > evidence/python-version.txt 2>&1
          ansible-galaxy collection list \
            -p ./.ansible/collections > evidence/collections.txt
          sha256sum requirements.yml ci/requirements-tools.txt \
            > evidence/requirements-sha256.txt
          printf 'environment=staging\nlimit=staging-canary\n' \
            > evidence/run-metadata.txt

      - name: Create temporary Vault unlock file
        shell: bash
        env:
          VAULT_PASSWORD: ${{ secrets.ANSIBLE_VAULT_PASSWORD }}
        run: |
          test -n "$VAULT_PASSWORD"
          umask 077
          printf '%s' "$VAULT_PASSWORD" \
            > "$RUNNER_TEMP/ansible-vault-pass"

      - name: Check scope and syntax
        shell: bash
        run: |
          . .venv/bin/activate
          ansible-playbook -i inventories/staging/hosts.yml \
            playbooks/deploy.yml --limit staging-canary \
            --vault-password-file "$RUNNER_TEMP/ansible-vault-pass" \
            --list-hosts > evidence/target-scope.txt
          ansible-playbook -i inventories/staging/hosts.yml \
            playbooks/deploy.yml --limit staging-canary \
            --vault-password-file "$RUNNER_TEMP/ansible-vault-pass" \
            --syntax-check \
            > evidence/syntax-check.log 2>&1

      - name: Deploy canary and preserve exit code
        shell: bash
        run: |
          . .venv/bin/activate
          set +e
          ansible-playbook -i inventories/staging/hosts.yml \
            playbooks/deploy.yml --limit staging-canary \
            --vault-password-file "$RUNNER_TEMP/ansible-vault-pass" \
            > evidence/execution.log 2>&1
          rc=$?
          set -e
          printf 'exit_code=%s\n' "$rc" > evidence/result.txt
          exit "$rc"

      - name: Remove temporary Vault password
        if: always()
        shell: bash
        run: |
          if test -f "$RUNNER_TEMP/ansible-vault-pass"; then
            rm -f "$RUNNER_TEMP/ansible-vault-pass"
          fi

      - name: Upload evidence even if job fails
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: ansible-staging-${{ github.run_id }}
          path: evidence/
          retention-days: 14
          if-no-files-found: warn
```

The `@v4` tags here are **illustrative milestones** and must be verified/pinned by operations per active supply chain policy. For pipelines accessing sensitive infrastructure, pin actions by vetted commit SHA and manage periodic updates.

### Intentional Design Choices Explained

1. **Deterministic code source:** the job checks out the exact run commit; `commit.txt` provides the lookup key.
2. **Clear dependencies:** `requirements-tools.txt` and `requirements.yml` declare requested versions; `collections.txt` captures what was actually installed in the job's path.
3. **Matching scope:** both `--list-hosts` and the apply command use `--limit staging-canary`.
4. **Vault excluded from artifacts:** the password file sits in `RUNNER_TEMP` with restricted permissions and is deleted afterward; secrets are never committed to the repository.
5. **Failures reported accurately:** Ansible captures `rc` and runs `exit "$rc"`, never swallowing errors.
6. **Evidence preserved on failure:** the upload step uses `if: always()`; if execution stops before deploy, the artifact still holds files generated by earlier steps.
7. **Bounded retention:** `retention-days` limits how long CI keeps artifacts; read permissions must still be configured separately.

**Example limitations:** runners can retain residual files or logs in workspaces if cleanup policies are incomplete. For self-hosted runners, enforce inter-job workspace cleanup, ephemeral credentials, and job isolation. `rm` on a password file does not replace host hardening or guarantee erasure from underlying backups.

### A Crucial Security Precondition

The workflow intentionally saves `execution.log`. This is **only safe when playbooks and callbacks are engineered not to leak secrets**. For tasks handling passwords, tokens, or sensitive files, set `no_log: true` as appropriate, never pass secret-bearing `register` variables to `debug`, avoid `--diff` on sensitive deployments, and audit module error messages too.

If organizational policy forbids retaining raw logs, replace them with **filtered minimal summaries** or event records containing allowlisted fields. Never treat post-hoc regex redaction on written logs as your sole safeguard.

## 9. What Evidence to Save After Health Checks?

Ansible can report every task succeeded while the application remains unready. A sound workflow therefore includes an **independent post-check step**.

Example HTTP health task running on the application host:

```yaml
- name: Verify API readiness after deployment
  ansible.builtin.uri:
    url: "http://127.0.0.1:{{ api_port }}/health"
    status_code: 200
    return_content: false
  register: api_health
  retries: 8
  delay: 2
  until: api_health.status == 200
```

Place this task in `post_tasks` after roles and handlers so health probes run once configuration is active. Avoid saving raw response bodies if they contain sensitive headers/tokens. For apps reachable only via load balancers, consider adding **user-perspective health checks** in addition to host loopback probes.

Link health results to the deployment ID. For example:

```yaml
health_result:
  component: demo-api
  environment: staging
  scope: staging-canary
  expected_status: 200
  observed_status: 200
  result: passed
```

This is an **illustrative data schema**, not an execution output. Values for `observed_status` and `result` must come from actual probe runs. If health fails, report failure at the appropriate gate; never auto-label it as passed just because Ansible reported `failed=0`.

## 10. Sensitive Data: Not Everything Recordable Should Be Stored

Common leak sources:

- `ansible-inventory --list` can expose internal host/group variables.
- `-e password=...` exposes secrets in command lines, shell history, or logs.
- `--diff` can print configuration files containing tokens.
- `debug: var=...` can print `register` contents or facts containing secrets.
- Exception traces from cloud plugins, private registry URLs, or commands can contain credentials.
- Environment files, SSH keys, Vault password files, or token-bearing `ansible.cfg` files must never enter artifacts.

Practical rules:

| Data | Should It Be Stored? | Handling |
| --- | --- | --- |
| Commit SHA, CI run ID, timestamps | Yes | Store verbatim, linked to job |
| Ansible/collection versions | Yes, with proper access control | Audit paths and internal details |
| Host count, per-host change results | Usually yes | Restrict viewers; store only necessary hostnames |
| Full inventory with secrets | No | Store source/commit and minimal host scope |
| Vault passwords, tokens, SSH private keys | No | Secret manager, ephemeral temp files/identities |
| Diffs of files with secrets | No | `no_log`, disable diffs on sensitive tasks |
| Aggregated health status | Yes | Store outcome and correlation ID; omit sensitive responses |
| Raw logs | Per policy | Access controls, retention limits, leak incident response |

### What Does `no_log` Do?

`no_log: true` suppresses sensitive task outputs in normal Ansible results:

```yaml
- name: Write configuration containing credentials
  ansible.builtin.template:
    src: secret-config.j2
    dest: /etc/demo-api/secret.conf
    owner: root
    group: root
    mode: "0600"
  no_log: true
```

It does not protect secrets if you print them in **another task**, shell commands, application logs, or artifacts. Never treat `no_log` as an access control substitute for Vault and secret stores.

When auditing sensitive file state, record non-sensitive metadata such as “config updated” and policy-compliant checksums without recording file contents. Even checksums of low-entropy secrets can leak values via guessing, so evaluate specific data before logging.

## 11. Distinguishing Audit Evidence, Operational Logs, and Rollback Inputs

Three related but distinct record categories:

| Category | Purpose | Examples |
| --- | --- | --- |
| **Run evidence** | Proves versions, scope, actions, and outcomes of a specific run | Commit, versions, recap, health |
| **Operational logs** | Investigates process/service behavior post-deployment | Journald, Windows Event Log, application logs |
| **Rollback inputs/artifacts** | Restores a previously tested version | Release packages, image digests, managed configs, backups |

Having run evidence **does not guarantee rollback capability**. A playbook can alter database schemas, create users, format disks, or rotate secrets. Reverting to an old commit does not automatically restore data state.

To support rollback, link evidence to:

- Deployed application version and artifact checksum/digest.
- Playbook/role/collection versions compatible with that artifact.
- Environment variables and inventory, **without backing up plaintext secrets**.
- Health results and data maintenance/recovery plans.
- Change requests, approvals, or confirmed stable releases.

### Incident Investigation Example

Suppose at 10:20 a staging host starts returning HTTP 500. Operations can:

1. Locate the deployment ID nearest that timestamp.
2. Check commit and collection versions in the artifact bundle.
3. Inspect which hosts had `changed>0` and which tasks/templates ran.
4. Review health immediately post-deploy and operational logs afterward.
5. Compare against the prior successful deployment in the same environment.
6. Decide whether to roll back artifacts/configs or fix another root cause, capturing verification results post-remediation.

Never rely on a single “Deploy succeeded” line, since failures can originate from external dependencies, downstream services, or out-of-band changes outside Ansible.

## 12. Retention, Access Control, and Integrity

Run evidence has value only when authorized people can find **the right version at the right time**, while unauthorized parties cannot read or alter it.

A storage policy should answer:

- **Where** are artifacts stored? CI, object storage, audit systems, or Automation Controller?
- **Who can read them?** Do developers, SREs, security, auditors, and environment owners have distinct permissions?
- **Who can write/delete them?** Are those roles separated from deployers and system admins?
- **How long are they kept?** Do staging, production, and incident-related runs have different retention periods?
- Are **immutable artifacts, versioning, signatures, or legal/retention holds** required?
- Are rules defined to **redact internal hosts/IPs, secrets, and personal data** before forwarding to centralized stores?

Illustrative tiered policy:

| Environment | Priority Evidence | Illustrative Retention | Access Control |
| --- | --- | --- | --- |
| Development | Job summary, versions, errors | 7 days | Development team |
| Staging | Controlled logs and health checks | 14 days | Development + operations |
| Production | Metadata, approvals, task events, checksums, health | 90 days or per policy | Authorized teams with audit logging |

The 7/14/90-day figures merely illustrate tiering; actual periods must follow legal, compliance, and security policies. Incident-related data requires preservation holds per investigation procedures rather than expiring under normal retention schedules.

## 13. Common Pitfalls When Storing CI/CD Evidence

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Pipeline green despite Ansible failure | Using `|| true` or dropping exit codes | Capture `rc` and run `exit "$rc"` |
| Job fails with no logs | Upload runs only on success | Upload inside `always()` or equivalent finally step |
| Cannot reproduce failure | Recorded commit only, omitted collection/runner versions | Pin and record **both requested and actual installed versions** |
| Artifact lists wrong target hosts | `--list-hosts` omitted `--limit` | Match inventory and scope flags identically to apply |
| Task runs unexpected collection | Multiple collection paths; shadowed version | Enforce paths and run `ansible-galaxy collection list` on the runner |
| Logs contain tokens or passwords | `debug`/`--diff` or missing `no_log` on sensitive tasks | Fix playbooks/logging and rotate exposed secrets |
| Metadata says “passed” pre-run | Hardcoded status string | Populate from actual exit codes and health results |
| Logs vanish after job ends | Missing upload or overly short retention | Set artifact retention and link from deployments |
| Rollback attempted but old artifact gone | Saved logs only, omitted build/digest retention | Link evidence to approved artifact stores/versions |
| Job installs `latest` on every run | Dynamic dependencies alter behavior | Pin dependencies, lock, and record execution environment |
| `changed=0` yet app is broken | Relied solely on recap without verify | Add health probes and post-deployment checks |
| Unclear who deployed | Missing run ID/approval/change links | Link run metadata to CI and approval workflows |

## 14. Practice Exercises

**Exercise 1 — Minimum Evidence Bundle.** List the fields to store for an Ansible job deploying to staging: commit, inventory, host scope, controller version, collection versions, command run, exit code, recap, and health. Explain which fields help reproduce failures.

**Exercise 2 — Pinning Dependencies.** Create a `requirements.yml` for a test collection with a pinned version and `ci/requirements-tools.txt` for Ansible Core. Install into a lab environment, capture `ansible --version` and `ansible-galaxy collection list`, and compare requested vs. installed versions.

**Exercise 3 — Preserving Exit Codes.** On a test controller, use a safely failing playbook. Run it via the Section 5 script, verify `execution.log` and `result.txt` exist, and confirm the job exits non-zero.

**Exercise 4 — Host Scoping.** Using an inventory with mock staging and production groups, run `--list-hosts --limit staging-canary`, save the output, and explain why the scope snapshot must match the real deployment command.

**Exercise 5 — Auditing Secrets.** Examine a playbook using Vault and a template with a dummy token. Identify where `debug`, `register`, and `--diff` could leak values, and propose how to record secret-free evidence.

**Exercise 6 — Artifacts on Job Failure.** Run a CI pipeline in an authorized lab environment, intentionally break playbook syntax, and verify artifacts are still uploaded despite the failed status. Contrast which files are absent compared to a successful run.

**Exercise 7 — Investigation and Rollback.** Suppose a new deployment causes HTTP 500s. Using before/after evidence bundles, identify the commit, collection version, affected hosts, changed tasks, and health outcomes. Write a remediation decision explaining why reverting config code does not automatically restore data.

### Self-Assessment Questions

1. Why is a CI “success” notification insufficient as evidence of application state?
2. Why must both requested requirement versions and installed collection lists be saved?
3. Does `ansible --version` describe external collection modules?
4. Why must `--list-hosts` use the exact same `--limit` as the deployment command?
5. How do you preserve logs when a playbook fails while still returning a failed job status?
6. When can `--diff` or `debug` cause artifacts to violate security policies?
7. What does SHA-256 verify, and what does it fail to prove?
8. Do `changed=0` and `failed=0` prove an endpoint is ready?
9. What should be recorded to correlate a deployment with an artifact build?
10. Why does storing evidence not automatically enable safe rollback?

## Key Takeaways

- **Run evidence** must connect **commit, dependencies, inventory/scope, execution, outcomes, and health**, not just green/red pipeline status.
- **Pinning and recording actual installed versions** of Ansible Core, collections, roles, Python/runners, and artifacts grounds debugging, reproduction, and upgrades in facts.
- **Preserve Ansible exit codes** and upload artifacts even when jobs fail; never swallow errors to turn pipelines green.
- **Secure logs and artifacts:** keep secrets, sensitive inventories, tokens, and confidential diffs out of evidence via Vault, `no_log`, access controls, and retention rules.
- **Checksums, deployment IDs, health checks, and storage policies** provide traceability, though they do not replace real-state testing or data rollback plans.
