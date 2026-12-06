# Controlling Concurrency, Approval Gates, and Safe Reruns in Ansible CI/CD

Ansible helps operations teams deploy applications and synchronize configurations across fleets with a single playbook. Once playbooks enter CI/CD, the question is no longer “did the command succeed?” but **which deployment is allowed to run, who approved it, whether another process is modifying the same machines, and how far a rerun can safely proceed after a failure**.

Imagine two production pipelines starting nearly at once: pipeline A deploys version `A`, pipeline B deploys version `B`. Both use `serial: 1` and idempotent tasks, yet the two runs can still interleave across the same backend. The result could be half the fleet on A and half on B, or pipeline A overwriting B's newer config. If a pipeline fails halfway through the fleet, a **rerun** must also verify actual state before continuing.

This lesson belongs to the **CI/CD Integration** chapter of the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` module. It combines inventory, connections, playbooks, modules, Jinja2 variables, roles/collections, Ansible Vault, and change-validation workflows for consistent, controlled multi-host deployment. The focus is on three capabilities: **concurrency control**, **approval gates**, and **safe reruns**.

After this lesson, you will be able to:

- Identify conflict scopes across deployments and design appropriate *deployment locks/mutexes*.
- Distinguish Ansible's `serial`, `throttle`, and `forks` from locking across **multiple pipelines**.
- Design production approval gates, protecting workflows, runners, secrets, and connection rights.
- Apply a `preflight → approve → acquire lock → canary → verify → rollout → audit` flow.
- Assess rerun safety when a playbook stops mid-flight, preventing accidental downgrades and verifying idempotency.
- Read a GitHub Actions example and compare it to the equivalent mechanism in GitLab CI/CD.

## 1. Three Distinct Problems in a Deployment System

| Problem | Question to Answer | Primary Mechanism |
| --- | --- | --- |
| **Concurrency** | Is another process modifying the same environment, hosts, or resources? | Scoped locks, queues, rollout orchestration |
| **Approvals** | Who is authorized to apply which version to production? | Protected environments, reviewers, branch protection, CI permissions |
| **Reruns** | How far did the previous run get, and what is safe to repeat? | Idempotency, real state inspection, immutable artifacts, health gates, audits |

These three mechanisms reinforce each other without replacing one another. Approvals do not stop two approved jobs from running concurrently. Locks do not guarantee a release passed testing. Idempotent tasks do not automatically coordinate two pipelines deploying **two different target versions**.

```mermaid
flowchart TD
    A["Deployment request + release ID"] --> B["Preflight: code, inventory, scope, policy"]
    B --> C{"Approved?"}
    C -->|No| X["Stop or await decision"]
    C -->|Yes| D["Acquire exclusive deployment lock"]
    D --> E["Verify current release + health"]
    E --> F{"Safe to start?"}
    F -->|No| R["Halt, investigate/recover"]
    F -->|Yes| G["Canary via Ansible"]
    G --> H{"Canary passed?"}
    H -->|No| R
    H -->|Yes| I["Batched rollout"]
    I --> J{"Post-deployment checks passed?"}
    J -->|No| R
    J -->|Yes| K["Record outcome and release lock"]
```

The exact ordering between “await approval” and “acquire lock” can vary across CI platforms; the diagram shows **the conditions that must hold before writing to production**, not an assertion that every engine schedules governance steps in identical order.

## 2. Why Doesn't `serial: 1` Prevent Two Pipelines from Colliding?

Inside a playbook:

```yaml
---
- name: Update application one host at a time
  hosts: app
  serial: 1
  strategy: linear
  become: true
  roles:
    - example_app
```

`serial: 1` limits each **host batch within a single playbook run** to one machine. It helps preserve serving capacity or observe impact before moving to the next host. However, two independent `ansible-playbook` processes are unaware of each other. Each process can start on a host, or both can connect to the exact same host simultaneously.

Example:

| Time | Pipeline A Deploying Release A | Pipeline B Deploying Release B |
| --- | --- | --- |
| 10:00 | Updates `app01` to A | Not started |
| 10:01 | Verifies A on `app01` | Updates `app01` to B |
| 10:02 | Advances `app02` to A | Verifies B on `app01` |
| 10:03 | Advances `app03` to A | Updates `app02` to B |

The final state depends on timing and task design. If pipeline A runs a verification check right after B modifies `app01`, verification can fail or attribute success to the wrong version.

### Execution Scope Controls

| Mechanism | Scope | What It Does **Not** Guarantee |
| --- | --- | --- |
| `serial` | Host count per batch in one play | Does not prevent another process from editing the same host |
| `throttle` | Concurrent workers on a specific task/block | Not a shared lock across pipelines |
| `forks` | Max workers in a single Ansible run | Does not constrain external pipelines |
| `--limit` | Target host set for a single run | Not an authorization boundary or mutex |
| CI job concurrency / resource groups | Jobs managed by the same engine under one key | Does not protect against external processes or locks in other systems |
| Distributed/external deployment lock | Actors honoring a shared lock resource | Ineffective if any actor bypasses the lock convention |

**Design conclusion:** assign a **single deployment-ownership scope** for any set of machines or resources that could be modified concurrently. In simple setups, `production-app` is one lock. In complex infrastructure, scope by Kubernetes cluster, load balancer backend, or host group sharing state. Too coarse a lock causes needless waiting; too narrow a lock lets conflicts slip through.

## 3. Choosing Deployment Locks by Conflict Scope

### 3.1. Lock Scope Is More Than Job Names

Suppose two workflows named `deploy-web` and `deploy-config` both modify the `app` host group. If they declare different concurrency groups, each workflow serializes with itself yet **still collides on the same hosts**.

List every resource that might be altered:

- Hosts selected by inventory and `--limit`.
- Shared files, services, release symlinks, or database migrations.
- Load balancer backends, service meshes, or deployment slots.
- Potential edits from workflows in other repositories or manual operator runs.

If `web-deploy` and `web-config` touch files/services in the same cluster, they must share **the same lock scope** or divide resource ownership cleanly. Using a fixed string like `ansible-prod-web` across all related workflows works well when all live in the same repository.

### 3.2. GitHub Actions: `concurrency`

In GitHub Actions, set `concurrency` at workflow or job level:

```yaml
concurrency:
  group: ansible-prod-web
  cancel-in-progress: false
```

`group` is the lock key, and `cancel-in-progress: false` ensures **an active job is not canceled** just because another run arrives under the same key. For deployments, never auto-cancel mid-configuration, as it can leave partial releases or undrained load balancer states behind.

However, GitHub Actions concurrency **is not a FIFO queue preserving every request**. By default, a group allows at most one running and one pending run/job; a newer pending request can **supersede an older pending one**. Start ordering is not strictly guaranteed by creation time either. If every release must execute strictly in sequence, use an external orchestrator/queue or design workflows accordingly.

Concurrency groups also apply strictly within their GitHub repository. Another repository or an operator running `ansible-playbook` from a laptop will not participate in that lock. If production has multiple change entrypoints, route all through one orchestrator or a shared locking service honored by all actors.

### 3.3. Lock by Environment, Not Run Number

Avoid:

```yaml
# Fails as a mutex: every run creates a unique group
concurrency:
  group: deploy-prod-${{ github.run_id }}
  cancel-in-progress: false
```

`github.run_id` changes on every run, so it never blocks concurrent production deployments. If multiple genuinely independent environments exist, derive the group from a **constrained environment input**, such as `deploy-${{ inputs.target_environment }}`. For dedicated production workflows, a static name like `ansible-prod-web` is easier to verify.

### 3.4. GitLab: `resource_group`

In GitLab CI/CD, jobs sharing a `resource_group` serialize when contending for the same resource:

```yaml
deploy_production:
  stage: deploy
  resource_group: production-web
  environment:
    name: production
  script:
    - ansible-playbook -i inventories/prod/hosts.yml site.yml
```

This illustrates **locking only**, not a full production workflow: the job still needs approvals, secrets, branch rules, runners, and verification steps. GitLab offers configurable processing modes for resource groups; never assume every setup defaults to FIFO or protects against pipelines outside GitLab.

## 4. Production Approval Gates: What Is Being Approved?

An effective approval gate ties the decision to **specific change contents and deployment scope**. At minimum, approvers should see:

| Information | Verification Question |
| --- | --- |
| Release/artifact | Which version, and is there an immutable digest or commit? |
| Playbook and role code | Which tested, reviewed revision is running? |
| Inventory/host scope | Which host group, machine count, canary, and environment? |
| Test outcomes | Did lint, syntax, Molecule, staging tests, and readiness pass? |
| Expected changes | Packages/files/services/schemas affected and disruption risks? |
| Failure plan | How to halt and roll back if readiness fails or connections drop? |
| Requester | Who initiated it, why deploy now, and which change ticket? |

Approval gates belong **before the job accesses production privileges and starts mutating state**, governed by policies covering both automated triggers and manual runs.

### 4.1. GitHub Actions: `environment: production`

Example:

```yaml
jobs:
  deploy:
    runs-on: [self-hosted, linux, ansible-prod]
    environment:
      name: production
    steps:
      - name: Deploy
        run: ansible-playbook -i inventories/prod/hosts.yml site.yml
```

Declaring `environment: production` binds the job to that environment. **This line alone does not guarantee human approval.** Configure repository/organization environment protection rules—such as *required reviewers*, deployment branch/tag restrictions, and secret scoping policies. Rule availability depends on plan, repository visibility, and org policy.

When an environment enforces required reviewers, the job pauses at the gate before receiving environment secrets or executing deployment steps. However, permissions to edit workflows, bypass approvals, modify environment settings, and administer runners must also be restricted; otherwise, an overly privileged user can bypass the gate without touching the playbook.

### 4.2. Execution Rights Differ from Code Read Rights

| Permission | Example | Not Equivalent To |
| --- | --- | --- |
| Read repository | View playbooks and inventories | Does not grant prod Vault passwords |
| Edit code and open PR | Propose changes | Does not grant merge or deploy rights |
| Approve production | Advance a specific job past the gate | Does not grant direct SSH access |
| Read environment secret | Runner/job receives token | Should not grant reading logs/artifacts of unrelated jobs |
| Connect to prod hosts | SSH key, certificate, or login account | Does not specify which code is approved to deploy |

A well-protected pipeline simultaneously governs **workflow sources**, environments, vault/secret managers, runners, SSH/WinRM, and `become` privileges. Ansible Vault encrypts data at rest; it does not enforce who may use the decryption password or prevent runtime leaks.

### 4.3. Approvals Are Not Rubber Stamps

If a job pulls a mutable tag like `latest` *after* approval, the code that runs can **differ from what the reviewer approved**. Use immutable release identifiers such as full commit SHAs or artifact digests, and verify the deployed artifact matches that identifier.

Similarly, if a job can swap inventories or host lists post-approval without re-review, approved scope becomes inaccurate. Validation steps must verify actual targets before mutating state; major scope changes should require fresh approval.

## 5. Sample Scenario: GitHub Actions Running Ansible Against Production

The example below focuses on **orchestration**, without provisioning infrastructure or production identities itself. Assume:

- Workflows and playbooks reside on a protected `main` branch.
- GitHub environment `production` has required reviewers and branch restrictions configured.
- An approved Linux runner labeled `ansible-prod` holds `ansible-core`, required collections/roles, and SSH access to the right production hosts. Runners must be isolated, manage secrets safely, and block untrusted code.
- `PROD_VAULT_PASSWORD` is exposed solely via the `production` environment.
- `inventories/prod/hosts.yml` defines group `app`, canary host `app-canary`, and remaining `app` hosts for the rollout.
- Role `example_app` deploys an immutable artifact keyed by `app_release_sha`, exposes `GET /ready`, and allows verifying the active release.
- A 40-character Git SHA-1 commit serves as the **lesson identifier**; in real systems, verify artifact checksums/digests, signatures, and release provenance rather than assuming an input SHA string alone proves valid content.

### 5.1. Ansible Playbook Enforcing Preconditions and Version Checks

**`site.yml`**

```yaml
---
- name: Deploy example-app one host at a time
  hosts: app
  gather_facts: true
  become: true
  serial: 1
  strategy: linear
  any_errors_fatal: true

  vars:
    app_release_sha: "{{ lookup('ansible.builtin.env', 'DEPLOY_RELEASE_SHA') }}"

  pre_tasks:
    - name: Validate release identifier
      ansible.builtin.assert:
        that:
          - app_release_sha is match('^[0-9a-f]{40}$')
        fail_msg: "DEPLOY_RELEASE_SHA must be a valid 40-character commit SHA."

  roles:
    - example_app

  post_tasks:
    - name: Wait for application readiness on updated host
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/ready
        status_code: 200
        timeout: 5
      register: app_ready
      retries: 15
      delay: 4
      until: app_ready.status | default(0) == 200

    - name: Read active served release
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/version
        status_code: 200
        return_content: true
      register: app_version

    - name: Proceed only if active release matches
      ansible.builtin.assert:
        that:
          - app_version.json.release == app_release_sha
        fail_msg: "Host is not running the requested release."
```

In this example, `/version` must return JSON like:

```json
{"release": "0123456789abcdef0123456789abcdef01234567"}
```

The `example_app` role and endpoints are **assumed prerequisites**, not files created by this lesson. Implement your real role so artifact retrieval, digest verification, symlink switching, service restarts, and rollback satisfy your app contract. If no `/version` endpoint exists, substitute another reliable release check.

`serial: 1` and `post_tasks` verify each host before advancing; however, **if another pipeline runs concurrently, this playbook can still collide**. Preventing that is the CI lock's job.

### 5.2. Workflow with Approval and Concurrency Lock

**`.github/workflows/deploy-production.yml`**

```yaml
name: Deploy Ansible production

on:
  workflow_dispatch:
    inputs:
      release_sha:
        description: "40-character commit SHA of approved release"
        required: true
        type: string

permissions:
  contents: read

jobs:
  deploy_production:
    if: github.ref == 'refs/heads/main'
    runs-on: [self-hosted, linux, ansible-prod]
    environment:
      name: production

    concurrency:
      group: ansible-prod-web
      cancel-in-progress: false

    timeout-minutes: 90

    steps:
      - name: Checkout workflow revision
        uses: actions/checkout@v4

      - name: Validate and deploy canary then remaining app hosts
        shell: bash
        env:
          DEPLOY_RELEASE_SHA: ${{ inputs.release_sha }}
          VAULT_PASSWORD: ${{ secrets.PROD_VAULT_PASSWORD }}
        run: |
          set -euo pipefail
          umask 077
          vault_file="$(mktemp)"
          trap 'rm -f "$vault_file"' EXIT
          printf '%s' "$VAULT_PASSWORD" > "$vault_file"

          ansible-playbook \
            -i inventories/prod/hosts.yml \
            site.yml \
            --vault-id "prod@$vault_file" \
            --syntax-check

          ansible-playbook \
            -i inventories/prod/hosts.yml \
            site.yml \
            --vault-id "prod@$vault_file" \
            --list-hosts

          ansible-playbook \
            -i inventories/prod/hosts.yml \
            site.yml \
            --vault-id "prod@$vault_file" \
            --limit app-canary

          ansible-playbook \
            -i inventories/prod/hosts.yml \
            site.yml \
            --vault-id "prod@$vault_file" \
            --limit 'app:!app-canary'
```

**Explanation of the safeguards:**

1. `workflow_dispatch` requires an authorized user to supply `release_sha`. Branch `main` is checked in the job and must be protected by repository rules.
2. `environment: production` subjects the job to environment protection rules **configured outside YAML**; `PROD_VAULT_PASSWORD` is an environment secret absent from Git.
3. `concurrency.group: ansible-prod-web` uses a stable lock key. Every workflow in the **same repository** capable of modifying production web backends must share this exact key.
4. `cancel-in-progress: false` avoids aborting an in-flight rollout when a new request arrives.
5. `--list-hosts` prints expected inventory scope before deploying, catching misconfigured groups.
6. The first apply targets `--limit app-canary`. If canary fails, `set -e` halts the script before the remaining rollout runs.
7. The next step uses `'app:!app-canary'` to select all `app` hosts **excluding** the canary. Single quotes protect `!` from shell expansion.

`VAULT_PASSWORD` is written to a restricted temp file (`umask 077`) and removed by `trap` on normal shell exit. This is only an example of supplying passwords on runners: secrets still exist in process environments/memory, and temp files may linger if runners crash abruptly. Production should prefer ephemeral/isolated runners, secret managers, or dedicated credential providers rather than relying solely on temp files and `trap`.

The workflow assumes the runner **already holds SSH connectivity and Ansible permissions**, so it omits arbitrary SSH key setup. Never allow a self-hosted runner holding production rights to run untrusted pull request code or unprotected workflows.

`actions/checkout@v4` keeps the snippet brief; production should pin actions by vetted commit SHAs, pin Ansible/collection versions, and enforce supply chain controls. Likewise, a syntactically valid `release_sha` does not prove it was released and approved; the role or pipeline must verify it against approved artifacts.

### 5.3. What the Workflow Does Not Solve Automatically

This template **does not** verify load balancer capacity before draining, run user-path canary smoke tests, lock across multiple repositories, or detect if a prior rollout failed partway. Add those checks for real production infrastructure.

Notably, `--syntax-check` and `--list-hosts` may require Vault passwords if inventories or `vars_files` contain encrypted data. That is why the example runs both **inside the gated environment job after secrets are available**. You can add pre-approval preflight jobs for secret-free checks like lint, dummy-inventory tests, and artifact format checks. Never strip encryption just to let syntax checks run.

`--check` also cannot guarantee full deployment simulation: tasks creating files, installing packages, restarting services, or calling APIs behave differently in check mode. Use dry runs where modules support them, yet base release decisions on real staging and canary validation.

## 6. Rerun Process: Distinguishing Retry, Rerun, and Rollback

When a pipeline stops, three actions are often confused:

| Action | Purpose | When Appropriate |
| --- | --- | --- |
| **Retry/rerun** | Re-run the same release and logic | Transient error resolved; actual state verified |
| **Host-scoped resume** | Continue on hosts not yet updated | Evidence shows which hosts succeeded, version is pinned, preconditions checked |
| **Rollback** | Return the system to a prior version or configuration | New release failed; clear recovery plan required |

Rerun does not automatically mean rollback. Re-running release A **after another pipeline already deployed B** is effectively a **downgrade**. Always check “what is currently deployed, what is the latest approved release, and is another deployment pending or active?” before permitting a rerun.

### 6.1. Mid-Rollout Failure Scenario

Suppose group `app` has four hosts:

| Host | Before Deploy | After Pipeline Fails on Third Host |
| --- | --- | --- |
| `app01` | Release A | Release B, healthy |
| `app02` | Release A | Release B, healthy |
| `app03` | Release A | Possibly partial B, unhealthy |
| `app04` | Release A | Untouched, still A |

After failure, you cannot infer from “pipeline failed” that all hosts remain on A, nor assume restarting the job resumes from the point of failure. By default, a fresh playbook run targets **the entire scope again** unless constrained with `--limit`.

Before rerunning:

1. **Retain or re-acquire the exclusive deployment lock** and block new rollouts while unresolved incidents remain.
2. **Record the active release on each host**, health/LB states, and user impact.
3. **Target the exact same artifact/revision** and verify it remains intact, never relying on a mutated tag.
4. **Assess non-idempotent side effects**, such as database migrations, notifications, key rotations, restarts, schema edits, or `shell` tasks.
5. **Choose resume vs. rollback** based on service health; never mark a rerun successful merely because it started.

### 6.2. Full Rerun vs. Per-Host Rerun

If the role is idempotent and re-applying release B on `app01` and `app02` is harmless, re-running the full scope can be simplest:

```bash
# Illustrative example; run only after verifying release B is still intended
DEPLOY_RELEASE_SHA=0123456789abcdef0123456789abcdef01234567 \
ansible-playbook -i inventories/prod/hosts.yml site.yml \
  --limit app
```

This shows Unix shell syntax. In practice, supply Vault passwords, SSH identities, and deploy rights properly through approved runners—never run outside CI locks for a “quick fix.”

If targeting only `app03` after fixing prerequisites:

```bash
DEPLOY_RELEASE_SHA=0123456789abcdef0123456789abcdef01234567 \
ansible-playbook -i inventories/prod/hosts.yml site.yml \
  --limit app03
```

`--limit` changes only **the target list of that run** without confirming sibling hosts are healthy. After fixing `app03`, still verify `app04` and overall cluster health. Never rely on `.retry` files always existing: retry file creation depends on configuration/versions and is rarely a trustworthy source of deployment state.

### 6.3. Why Idempotency Is Necessary but Not Sufficient

An idempotent role given **identical inputs** avoids altering already compliant configs on repeat runs. However:

- `ansible.builtin.command` or `shell` running a data-move command may not be idempotent without guards.
- `systemd_service: state: restarted` always restarts on every run even with zero changes.
- An applied database migration may fail on a second run or be irreversible.
- A mutable `latest` artifact can change between runs.
- An SSH drop mid-file-write can leave logs uncertain whether the task completed.

Solid design combines **declarative state modules**, `creates`/`removes` or guards on command tasks, host version checks, handler discipline, and dedicated transactional handling for non-repeatable actions.

## 7. Pre-Rerun Gate: Deciding Whether Rerun Is Safe

Before rerunning after a failure, the pipeline can perform a **reconcile** stage:

```mermaid
flowchart TD
    A["Request rerun of release B"] --> B["Read audit/logs + actual host state"]
    B --> C{"Newer release than B already deployed?"}
    C -->|Yes| X["Reject rerun as retry;<br/>create new change/rollback if needed"]
    C -->|No| D{"Non-idempotent steps or<br/>unclear migration state?"}
    D -->|Yes| Y["Investigate and run dedicated runbook"]
    D -->|No| E{"Hosts/health/capacity healthy?"}
    E -->|No| Z["Halt, restore prerequisites"]
    E -->|Yes| F["Rerun through same approval + lock"]
    F --> G["Verify all hosts and service state"]
```

Encode these checks as evidence-backed validations rather than mental checklists:

| Pre-Rerun Check | Data to Cross-Check |
| --- | --- |
| Workflow and playbook revision | Commit SHA executed, any subsequent workflow changes |
| Artifact | Build digest/ID, storage location, immutability, signatures if any |
| Inventory | Current hosts, replacement hosts, groups/regions, canary |
| App state | Active served version, readiness, errors/latency |
| DB state | Migration ID/schema, repeatability and compatibility |
| Load balancer state | Any members still drained/in maintenance, healthy backend count |
| Deployment lock | Any active jobs, manual changes, or incident freezes |
| Approval | Still valid for the **scope and version** being rerun |

On some CI platforms, clicking *re-run job* replays the original workflow commit; yet external systems like artifact registries, secrets, hosts/IPs, and cloud state **may have changed**. Never assume “rerunning the same job” reproduces the exact same environment.

### When Should a Rerun Require Re-Approval?

Retrying a transient network error within the same scope and change window may be permitted under approved policy. Changing the artifact, inventory, or security policy, exceeding the change window, or rolling back after a newer release shipped requires fresh approval matching the new change. Enforce this via **CI/IAM**; a comment saying “approved” in logs is not a technical control.

## 8. Never Assume Job Exit Means the System Is Healthy

A failure after `drain`, `copy`, or `restart` can leave a mixed state:

```text
app01: B, healthy
app02: B, healthy
app03: B, not ready / still drained
app04: A, healthy
```

If the failed job releases its lock, a subsequent release B job can acquire the lock and mutate an already degraded cluster. **A mutex only bounds concurrency**—it does not judge whether infrastructure is healthy enough for a new deployment.

Add external **health/incident gates**:

- Before starting, verify healthy host ratios, active releases, and migration status.
- If a partial rollout is detected, reject new releases and require incident resolution first.
- Mark incidents resolved based on verified cluster state, not merely a green CI job.
- Maintain runbooks for abrupt runner termination where cleanup steps never ran.

Never put “enable member” unconditionally inside `always` or `finally` cleanup blocks, as that can push an unready machine back into live traffic. Recovery actions depend on change type and health checks.

## 9. Integrating Testing, Auditing, and Deployment Telemetry

To evaluate runs, store **useful operational metadata** without leaking secrets:

| Audit Field | Example |
| --- | --- |
| Change/deployment ID | `prod-web-2026-12-01-01` |
| Workflow run ID and attempt | Run ID plus execution attempt number |
| Actor and approval | Requester, reviewer, approval timestamp |
| Source revision | Playbook/role commit SHA and collection versions |
| Release artifact | Digest or immutable identifier |
| Inventory scope | Environment, host groups, canary, actual host count |
| Start/end | Per-phase timestamps and outcomes |
| Per-host results | Active release, health status, batch |
| Final status | Completed, partial, rolled back, needs investigation |

Never dump plaintext Vault passwords, SSH private keys, tokens, or secret-bearing `--diff` outputs into artifacts just for “complete logs.” Use `no_log: true` on sensitive tasks, and restrict log/artifact read access and retention.

### What Belongs in Preflight?

In practice, checks are ordered by cost and privilege level:

1. **No production privileges needed:** YAML syntax, `ansible-lint`, unit tests, Molecule in test environments, artifact checks, workflow and policy checks.
2. **Before mutating production:** verify inventory/host scope, approved release, connection permissions, healthy backend counts, and prior rollout state.
3. **Canary:** deploy to minimal hosts, verify version/readiness directly, and run serving-path smoke tests.
4. **Subsequent batches:** deploy using `serial`/`--limit`, watch metrics, and halt if thresholds fail.
5. **Post-deployment:** compare desired vs. actual state, record status, and catch partial rollouts.

`--check`/`--diff` aid visibility but reflect only what modules support. On fresh hosts, a simulated package install will not create directories needed by later tasks. For secrets, `--diff` can also leak plaintext; never enable it indiscriminately pipeline-wide.

## 10. Common Anti-Patterns

| Practice | Consequence | Fix |
| --- | --- | --- |
| Using `serial: 1` alone to “prevent concurrency” | Two independent playbooks still edit the same hosts | Use CI deployment locks or a shared orchestrator |
| Setting concurrency group to `github.run_id` | Each run gets its own group; zero locking | Use a stable group keyed on the shared resource |
| `cancel-in-progress: true` on all deploys | Can kill a job mid-rollout after partial host edits | Never auto-cancel active deployments; use safe stop procedures |
| Assuming GitHub concurrency is a FIFO queue | Pending requests can be superseded | Use a dedicated queue if every run must execute in order |
| Different lock names per workflow sharing a backend | Fails to exclude concurrent edits | Standardize lock keys by resource across workflows |
| Setting `environment: production` with no reviewers | No actual approval gate | Configure environment protection rules outside YAML |
| Running untrusted PRs on prod runners | Untrusted code reaches high privileges/secrets | Isolate runners and protect branches/workflows |
| Rerunning old release after a newer release shipped | Accidental downgrade or state overwrite | Check active release and follow formal change/rollback processes |
| Using `latest` or mutable artifacts | Reruns can deploy different code | Use immutable versions/digests and verify provenance |
| Permitting reruns while a prior rollout is partial | Stacks changes onto an unstable fleet | Enforce incident/health gates before new deploys |
| Silencing failing tasks with `ignore_errors: true` | False green pipelines despite unready hosts | Distinguish expected errors and propagate real failures |
| Checking job exit code alone | Unknown which release each machine serves | Verify readiness, versions, and metrics |
| Printing secrets in CI to debug | Leaks credentials in logs/artifacts | Use `no_log`, artifact ACLs, and dummy test data |
| Out-of-sync SSH/Vault vs. deploy permissions | Operators bypass CI locks directly | Align IAM/SSH/runners/secret managers behind one policy |

## 11. Scenario Exercises

**Scenario 1.** Two workflows `deploy-app` and `update-config` both modify production group `app`, each with its own distinct `concurrency.group`. Can they still collide?

> **Answer:** Yes. Within the same repository, distinct groups do not exclude each other. Share a resource-based lock key or strictly partition the resources each workflow owns.

**Scenario 2.** A workflow uses `group: deploy-${{ github.run_id }}`. Why does it fail to lock production across runs?

> **Answer:** Every run has a unique ID and therefore its own group, allowing all runs concurrently. Use a stable key such as `ansible-prod-web`.

**Scenario 3.** A GitHub environment is named `production`, yet no required reviewers are configured. Does that job have an approval gate?

> **Answer:** Not necessarily. Naming an environment alone creates no approval step; configure protection rules and restrict bypass/branch rights.

**Scenario 4.** While Pipeline A is deploying, B and C are triggered with `cancel-in-progress: false`. Can we guarantee A, B, and C will all run in sequence?

> **Answer:** No. Running job A is not canceled, yet a newer pending request can replace an older pending one, and strict FIFO ordering is not guaranteed. Use an external queue/orchestrator if every request must run in order.

**Scenario 5.** A job deploying B fails on the third machine; the first two are on B and the fourth remains on A. Why can't you just click rerun and assume it resumes from machine three?

> **Answer:** Reruns typically restart the job/playbook scope from the beginning. You must check actual versions on each host, repeatability, partial failures, and select a verified scope.

**Scenario 6.** Release C replaced B this morning. Someone plans to rerun B's old job to retry a network glitch. What is the risk?

> **Answer:** It could roll machines back to B, contradicting the newer approved release. Check the current release and treat downgrades as formal changes/rollbacks with their own process.

**Scenario 7.** A role uses `systemd_service: state: restarted` unconditionally, restarting the service on every rerun. Is this idempotent?

> **Answer:** Not in the sense of avoiding unnecessary changes. If restarts are only needed when config/artifacts change, use `notify`/handlers or proper conditions with timed readiness checks.

**Scenario 8.** All workflows in a GitHub repository share the right concurrency group, yet operators can SSH to hosts and run `ansible-playbook` from laptops. Is locking complete?

> **Answer:** No. Out-of-band SSH runs bypass GitHub locks. Enforce CI-only deployment paths or distributed locks alongside strict host access controls.

**Scenario 9.** Deployment B failed and released the CI lock, yet the LB still shows one host drained. Should release C automatically run next?

> **Answer:** No. Releasing a mutex does not prove cluster health. Verify host/LB/health status and resolve the incomplete rollout before introducing another change.

## 12. Operational Checklist

Before moving an Ansible playbook into production pipelines, verify:

| Check | Passing Criterion |
| --- | --- |
| Change ownership | Shared resources have clear single-source orchestration |
| Lock scope | Covers all workflows editing the same hosts/backends |
| Queuing/concurrency behavior | Cancellation, pending replacement, and queue rules understood |
| Approval gate | Required reviewers/policies enabled and bypass permissions restricted |
| Runner/secret security | Zero prod rights granted to untrusted code |
| Artifacts | Immutable IDs/digests approved and verified |
| Inventory | Scope checked pre-mutation; canary clearly defined |
| Convergence/idempotency | Roles tested; non-idempotent tasks understood |
| Health gates | Verified before, during, and after rollout |
| Rerun policy | Knows how to inspect active releases and handle partial failures |
| Recovery | Rollback runbooks, manual fallback, and out-of-band access ready |
| Audit | Records commits, artifacts, approvers, and host outcomes without leaking secrets |

## 13. Key Takeaways

1. **`serial`, `throttle`, and `forks` govern only a single Ansible run**; blocking concurrent pipelines requires a shared deployment lock.
2. **Key locks on conflicting resources**, never on run IDs; understand your CI platform's queuing and cancellation semantics.
3. **Tie approvals to a concrete version and scope.** YAML environments need real protection rules enforced at the CI/IAM level.
4. **Reruns must start from actual state**, never assuming failed jobs rolled back or resume mid-task.
5. **Idempotency, immutable artifacts, and health/version checks** enable safe reruns; non-repeatable tasks need explicit contracts.
6. **A mutex is not a health gate.** An incomplete deployment still requires investigation even after its lock is released.
7. **Ansible Vault, runner privileges, and audits** must be designed alongside workflows so secrets never leak through logs or untrusted branches.

References: [Ansible — Strategies and execution](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_strategies.html), [Ansible — Error handling in playbooks](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_error_handling.html), [Ansible — Check mode](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_checkmode.html), [GitHub Actions — Control workflow concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency), [GitHub Actions — Manage environments for deployment](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments), [GitLab CI/CD — Resource groups](https://docs.gitlab.com/ci/resource_groups/).
