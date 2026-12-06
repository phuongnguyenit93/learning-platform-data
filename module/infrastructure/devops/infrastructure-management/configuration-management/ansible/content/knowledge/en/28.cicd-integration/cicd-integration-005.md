# Preventing Untrusted Pull Request Code from Accessing Production Secrets in Ansible CI/CD

When integrating Ansible into CI/CD, a pull request (PR) typically needs to run `ansible-lint`, YAML validation, and playbook, role, and collection checks before reviewers merge the code. However, **unapproved PR content must be treated as untrusted data or code**: a submitter can modify playbooks, Jinja2 templates, lookup/filter plugins, dependencies, or even CI configuration files.

If the PR validation job also has access to Vault passwords, production SSH keys, cloud tokens, or internal management networks, code inside the PR can abuse the job's privileges to **exfiltrate or use those secrets**. With Ansible, risk does not come only from obvious `shell` tasks: plugins, lookups, tasks, collections, dependency installation scripts, and tools invoked in the pipeline can also execute code.

The goal of this lesson is to establish a **clear trust boundary**:

- **PR validation:** runs in an isolated environment with minimal tokens, no production secrets, and no network paths required to administer production.
- **Production deployment:** runs strictly from reviewed and policy-merged sources, on trusted runners, behind environment protections; only then are production permissions and credentials granted.

This lesson belongs to the **CI/CD Integration** chapter of the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` module. Concepts covering inventories, connections, playbooks, modules, Jinja2, roles, collections, and Ansible Vault are applied to automate configuration consistently across hosts, preview changes before applying, and keep operational secrets secure.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why PR contents must be treated as **untrusted** until they pass review and merge controls.
2. Distinguish **code execution rights**, **secret read access**, **production network access**, and **repository write permissions** within a CI job.
3. Recognize risky patterns involving `pull_request_target`, `workflow_run`, privileged workflows, shared runners, caches, and PR artifacts.
4. Design a PR validation Ansible workflow that **does not** decrypt production Vault data or connect to production hosts.
5. Design a separate deployment workflow triggered from a protected branch with gated production credential access.
6. Apply least-privilege `permissions`, protected environments, runner isolation, short-lived credentials, and source code governance.
7. Understand why `no_log`, secret masking, or Vault encryption **cannot protect credentials if an attacker can execute code inside the job holding the secret**.
8. Build checklists and tests to detect CI/CD changes that could cross trust boundaries.

## 2. Threat Model: Where Do PRs Come From?

Not all PRs share the same origin. Nevertheless, **permission to open a PR does not equal permission to deploy to production**.

| Change Source | Example | Initial Trust Level to Assume |
|---|---|---|
| PR from an external fork | Contributor edits a role, playbook, or workflow | Untrusted |
| PR from a branch in the same repository | Team member with branch push rights but no production rights | Still must pass review/gate policies |
| PR from a dependency bot | Bot bumping action/collection/Python dependency versions | Must verify package sources, workflow diffs, and supply chain |
| PR from someone with production access | Operator proposing a configuration update | PR contents still require review, testing, and merge governance |
| Commit on a protected release/main branch | Code that passed review policies and required checks | Eligible for deployment permissions per policy, **not inherently guaranteed safe** |

In particular, **PRs from same-repository branches should not automatically receive secrets merely because the author is a team member**. On many CI platforms, secret policies differ between internal PRs and fork PRs. Design workflows so no PR job ever requires production secrets regardless of origin.

### Assets to Protect

- `ansible_password`, `ansible_become_password`, vault passwords, and SSH keys used to access production hosts.
- Cloud/IAM tokens, kubeconfigs, network device credentials, Windows WinRM credentials, private registries, and artifact storage.
- OIDC permissions exchangeable for cloud credentials, even when static tokens are absent from configuration.
- CI access tokens (such as `GITHUB_TOKEN`) with repository read/write, release creation, workflow modification, or artifact write rights.
- **Network paths** from runners to production hosts via SSH, WinRM, NETCONF, APIs, or management networks; sometimes network reachability alone suffices to cause impact.
- Encrypted config files, logs, and artifacts that could contain decrypted values, inventories, and sensitive topology details.

A production secret can be abused in **two ways**: exfiltrated for later use, or exercised immediately inside a job that has connectivity to production. Therefore, “not printing passwords to logs” is necessary but insufficient.

## 3. Trust Boundary Between PR CI and Production CD

~~~mermaid
flowchart LR
    A["Unreviewed PR<br/>playbooks, plugins, requirements"] --> B["PR CI<br/>isolated runner"]
    B --> C["Lint / syntax / tests<br/>no prod secrets"]
    C --> D["Review + required checks<br/>protected branch"]
    D --> E["Merged commit<br/>main/release"]
    E --> F["Deployment job<br/>protected environment"]
    F --> G["Scoped credentials<br/>+ prod network path"]
    G --> H["Ansible apply<br/>production inventory"]
    B -. "Blocked" .-> G
~~~

**Four independent boundaries** to verify:

| Boundary | Allowed in PR CI? | Allowed in Production CD? |
|---|---|---|
| Executing code from PR | Yes, **only inside an isolated environment** | Never re-pull unreviewed PR code into privileged runs |
| Reading/decrypting production secrets | No | Yes, after satisfying protection conditions |
| Administrative connections to production | No | Yes, from dedicated authorized runners |
| Writing trusted repos/releases/artifacts | Minimal or none | Only when genuinely required by the job |

Even if PR CI holds only a read-only repository token, running the job on a **self-hosted runner that has production SSH keys or internal network access** violates the boundary. Access control must evaluate **identity, secrets, execution host, and network**, not just a single environment variable.

## 4. Why Can Ansible Code in a PR Execute Arbitrary Code?

In Ansible, many files commonly viewed as “configuration” can cause the controller to execute code or access resources when run:

| Component a PR Can Modify | Risk When Run with Production Privileges |
|---|---|
| Playbook/role tasks | Invoking `command`, `shell`, `script`, `uri`, or other modules to exfiltrate data or alter targets |
| Jinja2 templates and lookups/filters | Lookups and filters execute during rendering on the **control node**; custom plugins run Python |
| `library/`, `filter_plugins/`, `lookup_plugins/`, `action_plugins/` | Project-supplied plugin code can be loaded and executed by Ansible |
| `ansible.cfg` | Can alter plugin paths, callbacks, inventories, or how Ansible behaves |
| Dynamic inventory / inventory plugins | Can execute programs or call endpoints while resolving host lists |
| `requirements.yml`, `ci/requirements.txt` | Can swap dependency sources or versions, introducing external code during installation |
| Workflow YAML, scripts, Makefiles | Can change step order, commands executed, or credential handling |
| Artifacts, caches, reports from PRs | Can contain malicious files reused by privileged jobs if unverified |

**Implication:** `ansible-playbook --syntax-check`, `ansible-lint`, and `ansible-playbook --check` are useful validation steps, yet **they are not security sandboxes** for PR code. Depending on plugins, dependencies, and configuration, these tools can still load or execute code on the controller. Check mode also does not guarantee zero side effects across all modules when inputs are untrusted.

Therefore, PR CI must run on runners **with zero credentials and zero reachability to production**, even when the stated goal is “just linting.”

## 5. Two CI/CD Designs: Flawed vs. Correct

### Flawed Design: One Job for Both PR Testing and Deployment

~~~mermaid
flowchart TD
    A["PR from fork or internal branch"] --> B["Runner with prod SSH/Vault secrets"]
    B --> C["Checkout PR content"]
    C --> D["ansible-lint / syntax-check / playbook"]
    D --> E["PR code can use runner privileges"]
    E --> F["Exfiltrate secrets or alter production"]
~~~

The risk arises **the moment PR code executes** inside an environment holding production privileges—without waiting for the final deploy command. An `if` condition blocking the deploy step is insufficient if earlier test steps execute PR code on the privileged runner.

### Correct Design: Two Workflow Types Separating the Boundary

~~~text
PR event
  |
  +-- validate-pr.yml
      - GitHub-hosted / isolated runner
      - Read-only GITHUB_TOKEN
      - No vault passwords, SSH keys, or prod inventory secrets
      - No production management network access
      - Lint/syntax/unit tests on dummy data
      - Results act strictly as signals for review

Protected main branch (push after merge)
  |
  +-- deploy-prod.yml
      - Protected environment, approvals, and branch restrictions
      - Trusted deployment runner / identity, least privilege
      - Production credentials provisioned at runtime
      - Runs Ansible against approved inventory and artifacts
      - Canary, postconditions, audit, and rollback
~~~

This example uses **GitHub Actions**. In GitLab CI or Jenkins, the same principle separates **untrusted merge request/build agents** from **protected deployment stages/agents/credentials**.

## 6. GitHub Actions: Understanding PR-Related Triggers Properly

| Trigger | Where Does the Workflow Usually Come From? | Secret / Permission Risks |
|---|---|---|
| `pull_request` | Workflow/code in the PR merge ref context; tests PR content | Fork PRs do not receive repository secrets by default (except a restricted `GITHUB_TOKEN`); **still avoid granting secrets to internal PRs** |
| `pull_request_target` | Workflow from the base/default branch, potentially with elevated privileges | **Very dangerous if checking out and executing PR head/merge code** in a job with secrets |
| `workflow_run` | Workflow triggered after another workflow; can have elevated context | **Dangerous if downloading and executing untrusted PR artifacts/caches/code** |
| `push` on protected branch | Commit just pushed/merged into a protected branch | Safe for deployment when branch protection and workflows are governed |
| `workflow_dispatch` | Manually triggered workflow on a user-selectable ref | Must validate ref/permissions; prevent production jobs from checking out unreviewed branches |
| `issue_comment` | Triggered by comments; workflow may hold elevated permissions | Never treat comment text as authorization or a safe code source |

**Well-known danger pattern:** a `pull_request_target` workflow with secret access uses `actions/checkout` specifying the PR's `ref` SHA, then runs `make test`, `pip install`, `ansible-lint`, or `ansible-playbook` on the checked-out contents. The PR author controls the programs executed next.

**`pull_request_target` does not inherently run PR code by itself.** Under defaults, the workflow checks out the base branch. The core risk is **pulling PR code/artifacts into a privileged workflow and executing or interpreting them as code**. The defensive rule is: prefer `pull_request` for PR validation; use privileged triggers only for analyzed needs without executing untrusted PR code.

GitHub may update or restrict certain PR checkout patterns in privileged workflows under Actions policies. Always consult official documentation and organizational policy rather than assuming a risky workflow is safe just because it “worked before.”

## 7. Workflow 1: PR Validation Without Production Secrets

Example `.github/workflows/validate-pr.yml` committed to the repository for Ansible changes:

~~~yaml
name: Validate untrusted Ansible PR

on:
  pull_request:
    branches: [main]

# Grant read-only permissions; do not allow PR workflows to write to the repository
permissions:
  contents: read

jobs:
  validate:
    name: Lint and syntax checks
    runs-on: ubuntu-latest
    timeout-minutes: 20

    steps:
      - name: Checkout PR merge commit
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Create disposable Python environment
        shell: bash
        run: |
          set -euo pipefail
          python3 -m venv .venv
          source .venv/bin/activate

          # ci/requirements.txt must describe a managed toolchain.
          python -m pip install -r ci/requirements.txt
          ansible-galaxy collection install -r requirements.yml

          ansible-lint .
          ansible-playbook \
            -i inventories/lab/hosts.yml \
            playbooks/site.yml \
            --syntax-check
~~~

**Example prerequisites:** the repository contains `ci/requirements.txt`, `requirements.yml`, `inventories/lab/hosts.yml`, and `playbooks/site.yml`; adapt paths to your project. In practice, pin tested toolchain/collection versions and **pin third-party actions by full commit SHA** after verifying provenance. `actions/checkout@v4` here illustrates usage, not a claim that it is the latest version.

### Security Properties to Maintain

1. `pull_request` receives PR contents and **does not target the production environment**.
2. `permissions: contents: read` restricts `GITHUB_TOKEN`; `persist-credentials: false` prevents leaving tokens in the workspace Git config after checkout.
3. PR runners belong to an isolated pool, detached from production management networks and free of pre-seeded disk secrets, privileged Docker sockets, or high-privilege cloud instance metadata.
4. **Never reference** `secrets.PROD_*`, SSH private keys, vault passwords, decrypted production inventories, or production-privileged OIDC roles in PR workflows.
5. `ansible-lint`/`--syntax-check` still process potentially untrusted inputs. They are allowed to run **only because the environment is locked down**, not because the tools cannot execute code.
6. Never download PR caches or artifacts into privileged deployment jobs without proper verification and trust boundaries.

In the PR pipeline, validate structure and non-secret logic using dummy/lab inventories and non-sensitive inputs. If a playbook needs variables to parse, supply **dummy values** matching the schema or decouple unit/role tests from production logic. Never supply production Vault passwords just to “make syntax check work.”

### What If a PR Needs Integration Testing?

Provision a **completely separated** test environment: short-lived lab credentials, dummy data, mock services, or a lab network isolated from management networks. Even then, account for the fact that the PR author controls the code using the lab credentials; therefore, tolerate potential lab credential compromise by bounding permissions, lifetimes, and resources.

## 8. Workflow 2: Deploying from a Trusted Branch with a Protected Production Environment

The deployment workflow should trigger from commits merged into a protected branch, accessing production credentials **only inside the deployment job**. Example `.github/workflows/deploy-prod.yml`:

~~~yaml
name: Deploy Ansible to production

on:
  push:
    branches: [main]

permissions:
  contents: read

concurrency:
  group: ansible-production
  cancel-in-progress: false

jobs:
  deploy:
    if: github.ref == 'refs/heads/main'
    # Configure the production Environment in Settings before use.
    environment: production

    # Only controlled deployment runners carrying these labels.
    runs-on: [self-hosted, prod-deploy]
    timeout-minutes: 30

    steps:
      - name: Checkout reviewed main commit
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Deploy approved playbook
        shell: bash
        env:
          PROD_VAULT_PASSWORD: ${{ secrets.PROD_VAULT_PASSWORD }}
        run: |
          set -euo pipefail
          test -n "$PROD_VAULT_PASSWORD"

          # Only this job holds credentials. Never print plaintext to logs.
          umask 077
          vault_file="$(mktemp)"
          trap 'rm -f "$vault_file"' EXIT
          printf '%s\n' "$PROD_VAULT_PASSWORD" > "$vault_file"

          ansible-playbook \
            -i inventories/production/hosts.yml \
            playbooks/site.yml \
            --syntax-check \
            --vault-password-file "$vault_file"

          # Canary stage; expand only after appropriate health gates.
          ansible-playbook \
            -i inventories/production/hosts.yml \
            playbooks/site.yml \
            --vault-password-file "$vault_file" \
            --limit prod_canary
~~~

**Mandatory assumptions of the example:**

- Branch `main` has branch protection/rulesets: required reviews, required CI checks, push restrictions, and CODEOWNERS for playbooks, workflows, and sensitive inventories.
- A GitHub Environment named `production` is configured with deployment branch restrictions and approvals matching your plan and organizational policy. Verify availability of each protection rule for your plan.
- `PROD_VAULT_PASSWORD` is an **environment secret** scoped to `production`; only jobs passing environment gates receive it.
- Self-hosted runners labeled `prod-deploy` are **dedicated to trusted deployments**, ideally ephemeral per job and destroyed afterward, never running PR jobs. They have controlled `ansible-core`, collections, SSH/WinRM access, and dependencies.
- `prod_canary` is a real group in the production inventory. The example deploys only the canary and does not auto-expand fleet-wide; expansion requires health gates and separate procedures.
- Use this file only after adapting paths, variables, and security policies; **it is not a turnkey workflow you can copy straight into any production environment**.

### How Should Secrets Be Supplied to Ansible?

The example writes a temporary Vault password file via `mktemp` under `umask 077`, passes `--vault-password-file` to Ansible, and deletes the file on shell exit. This avoids passing passwords on the command line or committing files.

However, **the password still resides in the job environment and temporary file** during execution. `0600` permissions and exit cleanup are only risk-reduction measures. If the runner is compromised, an attacker can read the credential while the job runs. For stricter environments:

- Prefer secret managers and short-lived credentials issued to a tightly scoped **deployment identity**.
- On clouds supporting OIDC, exchange OIDC tokens for short-lived credentials, locking trust policies to the exact repository/workflow/environment/branch supported by the provider. Never grant production OIDC roles to PR jobs.
- Limit TTLs, log viewers, workflow creation rights, runner access, and inventory access.
- Never put Vault passwords in `ansible.cfg` or in logs/artifacts shared between PRs and deployments.
- Protect **post-decryption** data as well with `no_log: true`, `diff: false` on sensitive tasks, and appropriate file permissions.

**Safety assessment of the workflow:** PR code **never runs directly in this job**. It reaches this stage **only after review and merging into a protected branch**. This implements trust promotion—not proof that a merged commit is bug-free or malware-free; thorough code review and dependency verification remain essential.

## 9. Branch and Environment Policies Matter Just as Much as YAML

Putting `if: github.ref == 'refs/heads/main'` inside a job is not enough. A poorly reviewed workflow merge, a user with direct push access, or a leaked privileged token can still execute unintended code.

To preserve the trust boundary:

| Control | Purpose |
|---|---|
| **Branch protection / rulesets** | Restrict direct pushes, enforce PR reviews and required checks |
| **CODEOWNERS** | Require designated owners to approve changes to `.github/workflows/`, `ansible.cfg`, `requirements.yml`, `inventories/production/`, roles, and plugins |
| **Production Environment** | Release environment secrets only after the job satisfies deployment protection rules |
| **Required reviewers / prevent self-review** | Prevent a single individual from shipping unreviewed changes where supported |
| **Deployment branch restrictions** | Allow only approved branches/tags to deploy |
| **Least-privilege `GITHUB_TOKEN`** | Reduce unneeded write rights to repos, releases, or workflows |
| **Dedicated production runners** | Keep PR credentials/networks isolated; minimize persistence risk from untrusted code |
| **Artifact provenance and digests** | Ensure deployments run the exact tested/approved content |
| **Dependency pins** | Prevent pulling unvetted action, collection, and Python package versions at deploy time |
| **Audit + revoke/rotate** | Trace approvers, versions, and jobs, and respond if credentials leak |

**Product note:** Availability of required reviewers and deployment protection rules varies by repository visibility and plan. Check your organization's GitHub documentation before assuming `environment: production` enables full protections.

### Reviewing Changes to the CI System Itself

Files requiring strict code review:

~~~text
.github/workflows/*.yml
ci/*.sh
ci/requirements.txt
requirements.yml
ansible.cfg
inventories/production/*
roles/*/tasks/*
roles/*/defaults/*
filter_plugins/*
lookup_plugins/*
action_plugins/*
library/*
playbooks/*.yml
~~~

A PR might leave workflows untouched while modifying `ansible.cfg` to load an unexpected callback or plugin. Reviewers must evaluate the **actual execution path** of playbooks and dependencies, not just seemingly harmless tasks.

## 10. The `pull_request_target` Trap: Privileged Workflows Checking Out PR Code

An **unsafe pattern, shown strictly for recognition during reviews**:

~~~yaml
# DANGEROUS PATTERN - DO NOT PUT IN A REAL REPOSITORY
on:
  pull_request_target:

jobs:
  unsafe:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.head.sha }}
      - run: make test
~~~

Suppose the job can access repository secrets or a privileged `GITHUB_TOKEN`. Here `checkout` fetches PR content, and `make test` executes a `Makefile` controlled by the PR author. Replacing `make test` with `ansible-playbook --syntax-check` or `ansible-lint` **does not make the privileged environment safe**, because the tools can process PR-supplied plugins or dependencies.

**Mitigation:** use read-only `pull_request` jobs for validation CI. If a privileged workflow genuinely must react to PRs (such as applying labels), treat PR metadata **strictly as data**, never check out or execute PR code, and never interpolate PR strings unescaped into shell expressions.

### Script Injection from PR Metadata

Beyond Git contents, fields like **PR title, branch name, issue comment, or file path** can contain attacker-crafted strings. Avoid interpolating them directly into shell scripts:

~~~yaml
# RISK: PR title content is interpolated directly into shell syntax
- run: echo "${{ github.event.pull_request.title }}"
~~~

Instead, pass metadata through environment variables and treat it as data, while still validating/escaping before forwarding to shells or other tools:

~~~yaml
- name: Record title safely as data
  env:
    PR_TITLE: ${{ github.event.pull_request.title }}
  run: |
    printf '%s\n' "$PR_TITLE"
~~~

The goal is **preventing user-supplied data from becoming executable syntax**. Even when escaped, avoid printing sensitive or arbitrarily long strings to logs.

## 11. The `workflow_run`, Artifact, and Cache Poisoning Trap

Teams sometimes build two workflows:

1. `pull_request`: builds/tests on a secret-free runner and uploads an artifact.
2. `workflow_run`: triggers when the PR workflow succeeds, downloads the artifact, and runs scripts/Ansible with production secrets.

**This is not automatically a safe trust boundary.** The second workflow runs in a different context with potentially higher privileges. If it downloads PR-controlled artifacts or code and **executes them**, an attacker can still compromise production. The same applies when a privileged job restores a cache holding PR-written dependencies or binaries.

~~~mermaid
flowchart TD
    A["Untrusted PR"] --> B["Secret-free CI"]
    B --> C["PR-produced artifact/cache"]
    C --> D["Privileged workflow_run"]
    D --> E["Unpack and run artifact as code"]
    E --> F["Risk of prod credential misuse"]
~~~

To enforce proper separation:

- **Never execute** shell scripts, plugins, binaries, code-capable templates, or Ansible commands taken directly from PR artifacts in production-privileged jobs.
- Rebuild deployable artifacts **from the protected post-merge commit** in a trusted environment, recording digests and provenance.
- If a privileged workflow must inspect PR results, restrict it to **strictly parsed and validated data** such as status codes or metrics incapable of invoking commands. Never treat filenames or strings from artifacts as trusted shell arguments.
- Never share PR-writable caches with privileged runners or workflows; review GitHub Actions cache scoping policies and avoid giving low-trust jobs cache-write access just for speed.
- If prebuilt binaries must be promoted, enforce a trusted promotion pipeline verifying source SHA, signatures/provenance, digests, build origin, and review status—never trust artifact names or a green PR check alone.

**Thought experiment:** `ansible-lint` passing does not inspect a script pushed into a PR artifact. If the deployment job later downloads that script and runs `bash`, the PR author controls a privileged execution step. That breaches the trust boundary even across two separate YAML files.

## 12. Runner Isolation: Secrets Aren't Only in `secrets` Variables

### GitHub-Hosted Runners for PRs

GitHub-hosted runners generally provide a fresh environment per job. They are convenient for running untrusted PR code **when no secrets, powerful tokens, or production network access are granted**. Still, they can reach the Internet, make outbound requests, and pull dependencies; restrict `GITHUB_TOKEN`, forbid production credentials, and scrutinize dependency sources.

### Self-Hosted Runners for Production

Self-hosted runners often reach internal systems inaccessible from GitHub-hosted runners, making them part of the production attack surface:

- Never register production runners to accept `pull_request` jobs or fork code.
- Never share workspaces, home directories, caches, Docker daemons/sockets, SSH agents, or credentials between production and PR runners.
- Prefer **ephemeral runners** created fresh and destroyed after each job; long-lived runners require extra evaluation for persistence, cleanup, and isolation.
- Allow production runners to reach only necessary hosts/ports via firewalls/ACLs (e.g., SSH to bastions or WinRM to managed Windows hosts).
- Avoid overly broad default IAM roles attached to runner VM metadata services.
- Keep runners, OSes, Ansible, and collections patched; record exact versions per deployment run.

### Is “No Secrets in Environment Variables” Enough?

No. If a runner holds `~/.ssh/id_rsa` for production, `~/.aws/credentials`, a Kubernetes service account token, a Vault password file, or a socket to a privileged process, PR code can read or use them **even if GitHub Actions injects no `secrets.PROD_PASSWORD`**.

The security principle is: PR jobs must run on compute where **deliberate PR code execution yields no path to production secrets or privileges**.

## 13. Protecting Ansible Vault and Credentials During Deployment

### Vault Protects Data at Rest, Not Against Code Authorized to Decrypt

Vault lets you commit ciphertext to Git, such as `group_vars/production/vault.yml`. Yet if a PR job receives the production Vault password, **PR code can run `ansible-vault view` or invoke Ansible to extract plaintext**.

No `no_log`, callback masking, or `diff: false` setting can stop an attacker **with code execution and the password** from exfiltrating secrets or immediately exercising connection rights.

| Control | What It Protects | Limitation |
|---|---|---|
| **Ansible Vault** | Ciphertext stored in Git/on disk | Cannot keep plaintext encrypted at runtime |
| **`no_log: true`** | Masks Ansible-managed task output | Does not prevent arbitrary code in the job from using secrets |
| **`diff: false`** | Suppresses task diff output | Does not mask stdout/external app logs |
| **GitHub secret masking** | Redacts recognized strings in logs | Does not block network exfiltration or secret encoding/transforms |
| **Environment approvals** | Delays/gates when environment secrets are released | Ineffective if post-approval workflows execute unreviewed PR code |
| **Short-lived OIDC tokens** | Reduces reliance on long-lived credentials | If misissued to a PR, attackers still exercise granted rights until expiry |
| **Network isolation** | Blocks untrusted jobs from reaching production directly | Must pair with secret/privilege controls to protect other systems |

### Secrets in Arguments, Logs, and Diffs

Never pass passwords via CLI arguments or literal extra-vars:

~~~bash
# NOT RECOMMENDED: exposed in process lists, shell history, and logs
ansible-playbook -i inventories/production/hosts.yml playbooks/site.yml \
  -e 'ansible_password=REAL_PASSWORD'
~~~

Instead, supply secrets through Vault/secret managers with narrow scope; set `no_log: true` and `diff: false` on sensitive tasks. `--check --diff` on playbooks containing secret configurations can leak contents when modules support diffing, so avoid printing production diffs indiscriminately to CI logs.

**Starting with `ansible-core 2.22`, Ansible Vault includes mechanisms to register and mask certain secrets in Ansible-controlled output**, yet this does not alter the trust boundary: code allowed to decrypt can access plaintext. Never rely on masking to justify passing Vault passwords to PR jobs.

### OIDC: Short-Lived Permissions Must Lock to Trusted Identities

When cloud and CI platforms support OIDC, deployment jobs can receive short-lived tokens instead of storing long-lived cloud keys. Configure **trust policies** in your cloud/secret manager allowing only approved repositories, branches/workflows/environments.

In GitHub Actions, jobs requesting ID tokens typically need `permissions: id-token: write` plus a cloud login step. **Grant that permission only to jobs requiring OIDC**, paired with strict cloud-side trust policies—never treat having `id-token: write` alone as sufficient security.

OIDC claims and subject formats vary by repository settings and GitHub policies; verify the [OIDC reference](https://docs.github.com/en/actions/reference/security/oidc) and your organization's actual claims before writing trust policies. Never copy a sample `sub` string into production untested.

## 14. Supply Chain Controls for Ansible in Pipelines

PR code can alter dependencies to pull malicious collection or Python package versions. Even after merge, deployment workflows must govern dependency sources:

| Component | Recommended Control |
|---|---|
| `ansible-core` | Pin tested versions inside deployment images/toolchains |
| Collections | Pin exact versions in `requirements.yml`; audit transitive deps and Galaxy/Automation Hub sources |
| External roles | Pin appropriate versions/tags/commits and audit imported contents |
| Python packages | Use lockfiles/hashes or vetted images rather than resolving latest at deploy time |
| GitHub Actions | Pin third-party actions by **full commit SHA**; constrain `GITHUB_TOKEN` permissions |
| Containers / Execution Environments | Use immutable digests; scan and rebuild under controlled workflows |
| Artifacts | Record SHA-256/digests, verify provenance/signatures where available; never trust PR artifacts as prod artifacts |
| Plugins | Review lookup/filter/callback/action plugins supplied by repos or collections |

Example pinned `requirements.yml`:

~~~yaml
---
collections:
  - name: ansible.posix
    version: "==1.5.4"
  - name: community.general
    version: "==8.5.0"
~~~

These version numbers are **syntax illustrations**, not current production recommendations. Verify compatibility against your `ansible-core` version and target environment before use.

**Never run `ansible-galaxy collection install -r requirements.yml --upgrade` inside production deployment steps as an ad-hoc updater.** When upgrading dependencies, update reviewed manifests, run tests, and rebuild verified deployment environments.

## 15. Never Treat Approval as a Blank Check for PR Code

There are at least three distinct types of “approval”:

1. **Fork CI run approval:** a maintainer lets the PR job execute. This should unlock only *restricted compute*, **never turning the job into an environment holding production secrets**.
2. **PR code review + merge:** changes enter a protected branch after checks and reviews.
3. **Deployment environment approval:** authorized approvers let an **identified deployment job** access production.

A common mistake is relying solely on step 3 while running `pull_request.head.sha` after approval. **Approval does not make unreviewed code safe** if a privileged workflow pulls attacker-controlled contents. Enforce deployments from **identified, recorded, and reviewed trusted sources**.

### Who Can Modify the Workflow Itself?

If someone can edit `.github/workflows/deploy-prod.yml` and merge without review, they can alter how secrets are received and executed. Protecting workflow directories, CI scripts, and deployment-related Ansible configs is therefore fundamental—not just protecting application files.

## 16. Testing Security Boundaries Without Real Secrets

Good boundary tests do not attempt to “steal” real credentials. Use **dummy values** and permission checks to verify PR jobs receive no production access:

| Test Case in Staging/Lab Environment | Expected Outcome |
|---|---|
| PR workflow declares no production environment | PR CI still runs lint/syntax normally |
| PR workflow references no `secrets.PROD_*` | No step accesses production variables |
| PR runner has no route to production management IPs | Cannot SSH/WinRM/NETCONF into production |
| `GITHUB_TOKEN` has `contents: read` | Repository write operations are rejected |
| PR edits `ansible.cfg`/plugins arbitrarily | Affects only isolated runner; no production privileges |
| PR alters `requirements.yml` | CI installs deps inside a secret-free environment |
| PR produces an artifact/script | Deployment workflow never executes that artifact |
| Merge to main passes required reviews | Deployment job uses merged commit and approved release artifact |
| Production environment blocks disallowed refs | Jobs outside allowed branches/tags receive no credentials |
| Production runner hygiene enforced | Zero leftover workspaces/secrets/caches from PRs |

**Never test with real production tokens, allow printing credentials to logs, or intentionally leak secrets to test masking.** To verify masking or logging, use dummy strings inside isolated environments and inspect logs.

### Workflow Audit Checklist

During code review, verify:

- Which events can trigger the job?
- Which branch is the workflow definition loaded from?
- Which `ref` does the job check out?
- Which steps actually execute checked-out content or artifacts?
- What are the token `permissions`?
- Which secrets or OIDC roles are available to each job?
- Which runner executes the job, and what networks can it reach?
- Which workflow/actor produced any consumed artifacts or caches?
- Who can edit workflows and who can merge into trusted branches?
- If the production job fails or loses Ansible connectivity, is there a rollout halt/rollback plan?

Never judge whether a job can execute code or needs protection solely from names like “lint” or “dry run.”

## 17. Applying These Principles to GitLab CI and Jenkins

GitHub Actions is only one example. On other platforms, maintain the same **boundary between merge request jobs and protected deployment jobs**.

| Requirement | GitHub Actions | GitLab CI/CD | Jenkins |
|---|---|---|---|
| Test unreviewed code | Secret-free `pull_request` jobs | Merge request pipelines with restricted runners/variables | Multibranch/PR jobs on isolated agents |
| Protect production secrets | Environment secrets + rules | Protected variables/environments + approvals | Dedicated credential store bindings for deploy jobs |
| Deploy approved sources only | Protected branches + push workflows | Protected branches/tags and deployment rules | Trusted branch/release pipelines after approval |
| Separate runners/agents | Distinct PR and prod runner pools | Runner tags/protection and network segmentation | Dedicated labels/nodes; never share workspaces/credentials |
| Short-lived / scoped access | Environment gates / OIDC | Environment-scoped credentials / workload identity where available | Scoped credential bindings, short-lived identities where available |
| Prevent artifact poisoning | Never run PR artifacts in privileged workflows | Never treat MR artifacts as trusted code | Never load PR scripts/plugins into credentialed jobs |

**Note:** GitLab's protected variable behavior on merge requests has exceptions depending on project settings and protected status of source/target branches. Likewise, Jenkins plugins handle PR credentials differently. Inspect your actual configuration rather than assuming “protected” means no MR can ever receive secrets.

## 18. Common Design Mistakes

| Design or Symptom | Why It Is Dangerous | Remediation |
|---|---|---|
| PR runs on self-hosted runner with prod SSH keys | PR code can use keys preinstalled on the host | Move PRs to isolated runners; separate networks and credentials |
| PR workflow needs Vault password for syntax check | Grants secrets to unreviewed code | Use dummy vars, schema tests, and lab inventories |
| `pull_request_target` checks out PR head and runs tests | Privileged context runs attacker code | Switch to secret-free `pull_request` jobs |
| `workflow_run` downloads and runs PR artifact scripts | Crosses trust boundary via artifacts | Use merged code; rebuild/verify from trusted sources |
| Repo-level prod secrets available to all jobs | Easily leaked to unrelated workflows | Use environment secrets/dedicated vaults with policies |
| PR and prod runners share Docker socket/cache | Can leak credentials or poison subsequent jobs | Use ephemeral runners/separate pools, isolate caches/artifacts |
| Enabling `id-token: write` across all workflows | PRs can request tokens and assume cloud roles if trust policy is weak | Grant only to OIDC jobs and tighten cloud trust policies |
| Prod job accepts `workflow_dispatch` on arbitrary refs | Can check out unreviewed branches | Restrict refs/sources and protect environments |
| Treating log masking as total protection | Attackers can use or exfiltrate secrets over other channels | Keep untrusted code away from secrets in the first place |
| Unreviewed dependency pinning | Pulls malicious plugins/actions or drifts at deploy time | Review manifests, pin commits/digests, verify sources |
| Granting deploy rights to any lint-passing PR | Lint does not establish code trustworthiness | Require reviews, branch protection, and deployment gates |
| Deploying many hosts in parallel with no canary | Misconfiguration spreads fleet-wide | Limit scope, test, and roll out in batches |

## 19. Recommended Operational Workflow

~~~mermaid
flowchart TD
    A["PR submitted"] --> B["PR CI without prod secrets/network"]
    B --> C["Lint, syntax, dummy-data tests"]
    C --> D{"Checks passed?"}
    D -- No --> A
    D -- Yes --> E["Review code, workflows, dependencies"]
    E --> F["Merge into protected main"]
    F --> G["Trusted build + digest/provenance"]
    G --> H["Production environment gate"]
    H --> I["Dedicated prod runner; short-lived credentials"]
    I --> J["Ansible syntax/preflight, canary apply"]
    J --> K{"Postconditions / health passed?"}
    K -- No --> L["Halt rollout; respond and rollback"]
    K -- Yes --> M["Continue controlled rollout"]
    M --> N["Audit, monitor, revoke/rotate per policy"]
~~~

Four questions the team must align on:

1. **Who can propose changes?** Nearly any contributor can open a PR; this is a low-trust privilege.
2. **Who can approve code bound for production?** Code owners, platform/DevOps engineers, and designated reviewers per policy.
3. **Who can grant a job a production identity?** Deployment environments/secret managers and issuance policies.
4. **Which job can actually connect to and modify production?** Only trusted deployment jobs on clearly defined runners and networks.

Multi-host consistency comes from an approved artifact/commit, controlled Ansible/collection versions, accurate inventories, preflight checks, and outcome verification. A secure pipeline not only prevents secret leaks, but ensures every change is recorded, pre-validated, and recoverable upon failure.

## 20. Practice Exercises

### Exercise 1 — Classifying Job Privileges

You have three jobs:

- `lint-pr`: runs on `pull_request`, GitHub-hosted runner, `contents: read`, no secrets.
- `dry-run-pr`: runs on PR, has `PROD_VAULT_PASSWORD` and SSH access to production, runs only `ansible-playbook --check`.
- `deploy-prod`: runs after merge on protected `main`, `production` environment, and dedicated prod runner.

Identify which job **violates** the trust boundary and explain why `--check` does not make it safe.

### Exercise 2 — Identifying a Dangerous Workflow

In a `pull_request_target` workflow, one task checks out `github.event.pull_request.head.sha` and the next runs `ansible-lint .`. Determine where the executed code comes from, what privileges the job might hold, and how to redesign it so PRs are still checked safely.

### Exercise 3 — Reviewing a PR That Modifies Plugins

A contributor only adds a file to `filter_plugins/` and updates `playbooks/site.yml` to use that filter. PR CI runs lint on a secret-free GitHub-hosted runner. The deployment workflow runs from protected `main` after merge. Describe **two remaining layers of protection** required before that filter executes in production.

Hint: code/plugin and dependency review before merge; deployment gates/trusted runners with least privilege after merge.

### Exercise 4 — Designing an Integration Test Environment

You want to run integration tests for an Nginx configuration role from PRs. Design the inventory, secrets, and runner for the test environment so contributors can test functionality without **reading production secrets** or reaching production networks.

### Exercise 5 — Analyzing Artifact Poisoning

A PR workflow produces `deploy-bundle.tar.gz`. A `workflow_run` workflow downloads, extracts, and runs `./install.sh` with production credentials. Explain the attack path and propose a trustworthy post-merge artifact promotion design.

### Exercise 6 — Designing a Secret-Safe Rollback

A deployment from `main` passes approval and fails on the canary host. Identify the rollout halt condition, safe log inspection methods, reuse of verified prior artifacts, and credential revocation steps if logs contain sensitive data. Why shouldn't `-vvvv` and `--diff` be enabled carelessly in production?

### Review Questions

1. Why must `ansible-lint` on PR code still run on an isolated runner?
2. How does an environment secret differ from a repo secret in access control?
3. Why is `pull_request_target` + checking out PR head + running commands a dangerous pattern?
4. Does `workflow_run` automatically make PR artifacts trustworthy?
5. Is a read-only `GITHUB_TOKEN` safe enough if the runner holds production SSH keys?
6. Does Vault encryption in Git prevent someone with the vault password and command execution from decrypting secrets?
7. When should `id-token: write` be granted, and what cloud-side conditions are required?
8. Why should deployment jobs consume commits merged into protected `main`?
9. Which files besides `.github/workflows/` require protection?
10. What is the difference between approving a PR CI run and approving production credential issuance?

**Answer hints:** (1) lint can load/evaluate plugins and dependencies; (2) environment secrets are released only to jobs referencing the environment after protection rules pass; (3) high privileges run attacker-controlled code; (4) no; (5) no, runner credentials and network access remain exposed; (6) no; (7) only on trusted jobs needing OIDC, paired with cloud trust policies constraining repo/ref/environment; (8) because the commit passed review and merge governance; (9) inventories, `ansible.cfg`, requirements, scripts, plugins, and roles; (10) one merely lets unreviewed code run in a constrained sandbox, while the other grants trusted deployments access to production resources.

## 21. Summary and Operational Principles

**Never grant production privileges to untrusted PR code.** This includes secrets, vault passwords, SSH keys, cloud roles, repository write rights, and **network paths from runners to production**.

A sound architecture typically uses two pipeline tiers: **unprivileged PR validation**, and **deployments strictly from commits merged into protected branches** with environment gates, dedicated runners, least privilege, controlled dependencies, and canary verification. Never turn `pull_request_target`, `workflow_run`, artifacts, or caches into bridges that execute PR code with production rights.

Ansible Vault protects ciphertext at rest; `no_log` and masking partially protect output. The most critical boundary remains **what code is permitted to run inside a credentialed context**. Good design starts by keeping credentials out of untrusted contexts rather than hoping to redact leaks after untrusted code executes.

## Official References

- [GitHub Actions — Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use): handling untrusted code, token restrictions, runners, dependencies, caches, and artifacts.
- [GitHub Actions — Securely using pull_request_target](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target): differences between `pull_request` and `pull_request_target`, dangerous checkout patterns, and default protections.
- [GitHub Actions — Using secrets in workflows](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets): supplying secrets, fork PR restrictions, OIDC, and masking.
- [GitHub Actions — Managing environments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments): environment secrets, protection rules, approvals, and deployment branch restrictions.
- [GitHub Actions — Compromised runners](https://docs.github.com/en/actions/concepts/security/compromised-runners): risks when untrusted jobs access runners or networks.
- [GitHub Actions — OpenID Connect reference](https://docs.github.com/en/actions/reference/security/oidc): claims, subject format, and cloud identity issuance conditions.
- [Ansible — Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault.html): encryption at rest and limitations once decrypted.
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): simulation scope and secret-leak risks in diffs.
- [Ansible — Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html): declaring `requirements.yml`, pinning versions, and dependency control.
