# Managing Configuration Changes Through Git and Pull Request Reviews

When Ansible manages dozens or hundreds of machines, a single line change in an inventory, variable, template, or role can alter the configuration of an entire fleet. If edits are made directly on a control node and immediately executed against production, the operations team struggles to answer basic questions: **who made the change, why was it made, which machines were affected, who reviewed it, and how can the previous state be restored?**

Git and a **pull request (PR)** workflow preserve history, enable impact discussion, run automated checks, and require responsible approval before merging a new configuration version into the main branch. In the **Environment Management** chapter of the Ansible infrastructure configuration automation track, this lesson connects inventories, playbooks, roles, collections, Jinja2 variables, Vault, and pre-change validation checks before applying updates.

The focus is treating **Ansible source code as a desired-state specification**, organizing small, verifiable changes, and using PRs as a control gate before deploying consistently across multiple hosts.

## 1. Learning Objectives

After this lesson, you will be able to:

- Describe the distinct roles of **Git**, **pull requests**, **CI**, and the **Ansible runtime** in configuration management.
- Organize playbooks, roles, inventories, and variables for different environments while still reusing logic.
- Create a branch, commit a well-scoped change, open a PR, and prepare information for reviewers.
- Choose appropriate verification steps: `git diff --check`, `ansible-lint`, `--syntax-check`, `--check --diff`, and staging runs.
- Review impacts on inventories, variables, handlers, services, secrets, access permissions, and rollback capability.
- Distinguish **reverting a change in Git** from **restoring actual configuration on target machines**.

## 2. Where Does Git Fit in the Ansible Operations Workflow?

A common workflow:

```mermaid
flowchart LR
    A["Author edits Ansible<br/>on a feature branch"] --> B["Commit and open PR"]
    B --> C["CI static checks<br/>lint / syntax"]
    C --> D["Impact checks<br/>check mode / staging"]
    D --> E["Review and approval"]
    E --> F["Merge into main branch"]
    F --> G["Authorized pipeline<br/>runs Ansible"]
    G --> H["Target hosts reach<br/>desired configuration"]
    H --> I["Monitoring and drift detection"]
    I --> A
```

In this model:

| Component | Responsibility | Limitation |
| --- | --- | --- |
| **Git repository** | Stores source code, change history, and desired state versions | Does not automatically know the live state of target hosts |
| **Branch + commit** | Packages a diffable, traceable change | A valid commit can still contain logic bugs |
| **Pull request** | Discussion, checks, and approval before merge | Review does not replace testing on an appropriate environment |
| **CI checks** | Linting, syntax checks, policy checks, tests in a prepared environment | May not share production permissions or conditions |
| **Ansible execution** | Reads inventory, variables, playbook and applies state to machines | Can fail partway through; depends on connectivity and current state |
| **Monitoring / drift detection** | Detects when live configuration differs from desired state | Requires procedures to record, remediate drift, and re-apply safely |

**Key distinction:** merging a PR only updates the content version in Git. **Configuration on machines changes only when an authorized deployment process executes Ansible** (or another configuration consumer). Never assume merging equates to a successful deployment.

## 3. Organizing a Repository to Separate Environments and Reuse Logic

A simple project structure:

```text
ansible-infra/
├── ansible.cfg
├── requirements.yml
├── inventories/
│   ├── staging/
│   │   ├── hosts.yml
│   │   └── group_vars/
│   │       └── app.yml
│   └── production/
│       ├── hosts.yml
│       └── group_vars/
│           └── app.yml
├── playbooks/
│   └── site.yml
├── roles/
│   └── app_config/
│       ├── defaults/main.yml
│       ├── tasks/main.yml
│       └── templates/app.ini.j2
└── .github/
    └── CODEOWNERS
```

This is an **illustrative** layout, not a mandatory Ansible template. You can use dynamic inventories, collections, or a dedicated repository per environment depending on scale and organizational policy.

Because `playbooks/site.yml` sits in a subdirectory while `roles/` is at the repository root, configure `ansible.cfg` at the project root so Ansible resolves roles when running the example commands from the root directory:

```ini
[defaults]
roles_path = ./roles
```

When practicing, run `ansible-playbook` commands inside `ansible-infra/` to pick up the project's `ansible.cfg`. Relative paths and config file locations affect role resolution.

Design intent:

- **Playbooks and roles** describe *how* to configure the application.
- **Inventories** define *which machines* belong to staging and production.
- **`group_vars`, `host_vars`, and role defaults** describe values that vary by host group or environment.
- **`requirements.yml`** pins role/collection dependencies needed to reproduce the execution environment.
- **Git and PRs** are where changes to all of these inputs are reviewed.

Thanks to this separation, the same role can deploy to both environments with different values, reducing the risk of copying two playbook versions and letting them diverge over time.

### Example Per-Environment Inventory and Variables

`inventories/staging/hosts.yml`:

```yaml
---
all:
  children:
    app:
      hosts:
        staging-app-01:
          ansible_host: 192.0.2.10
```

`inventories/staging/group_vars/app.yml`:

```yaml
---
app_port: 8080
app_config_path: /etc/example-app/app.ini
```

`inventories/production/hosts.yml`:

```yaml
---
all:
  children:
    app:
      hosts:
        prod-app-01:
          ansible_host: 192.0.2.20
```

`inventories/production/group_vars/app.yml`:

```yaml
---
app_port: 8080
app_config_path: /etc/example-app/app.ini
```

The `192.0.2.x` addresses belong to a documentation block, **not reachable live hosts**. When applying, replace them with real inventories and proper connection settings.

The role consuming these variables:

`roles/app_config/tasks/main.yml`:

```yaml
---
- name: Validate application port
  ansible.builtin.assert:
    that:
      - app_port | int > 0
      - app_port | int <= 65535
    fail_msg: "app_port must be between 1 and 65535"

- name: Write application configuration
  ansible.builtin.template:
    src: app.ini.j2
    dest: "{{ app_config_path }}"
    owner: root
    group: root
    mode: "0644"
```

`roles/app_config/templates/app.ini.j2`:

```ini
[server]
listen_port={{ app_port }}
```

`playbooks/site.yml`:

```yaml
---
- name: Apply application configuration
  hosts: app
  become: true
  gather_facts: false
  roles:
    - app_config
```

In a live environment, you must also add logic to restart/reload the service when the file changes, verify the service after updates, and handle rollback. The examples above focus on the **Git-managed configuration inputs**.

## 4. A Concrete Change: Changing the Application Port in Staging

Suppose the team needs to test the application on port `8081` in staging while production stays on `8080`. The proper scope of the change might be just:

```diff
--- a/inventories/staging/group_vars/app.yml
+++ b/inventories/staging/group_vars/app.yml
@@
-app_port: 8080
+app_port: 8081
 app_config_path: /etc/example-app/app.ini
```

What to document in the PR:

1. **Reason** for changing the port, e.g., avoiding a conflict with an existing service during testing.
2. **Affected hosts** are the `app` group in the staging inventory, not production — provided pipelines use the right inventory and variables.
3. **Dependencies** may include load balancers, firewalls, health checks, monitoring, and upstream callers targeting this port.
4. **Impact assessment:** how the role renders the configuration file, whether the service needs a restart, and whether any downtime is acceptable.
5. **Verification and recovery:** before/after test plan and how to revert to `8080` if validation fails.

A PR changing a single line can still cause a major outage if the variable is referenced in multiple places. Therefore, reviews must trace the **variable flow through inventory → playbook → role/template → service**, not judge solely by diff line count.

## 5. Git Workflow from Branch to Pull Request

The following commands illustrate operations in a repository with `origin` and a main branch named `main`. They are intended for learners practicing on their own project copy; they do not execute host configuration changes.

### Step 1 — Sync Main Branch and Create a Feature Branch

```bash
git switch main
git pull --ff-only origin main
git switch -c change/staging-app-port-8081
```

The branch name helps reviewers infer the topic; issue-based naming such as `infra/1234-staging-port` also works well. Never include secrets or sensitive information in branch names.

### Step 2 — Edit a Narrowly Scoped Set of Files

Edit `inventories/staging/group_vars/app.yml` to update `app_port`. Then check:

```bash
git status --short
git diff --check
git diff -- inventories/staging/group_vars/app.yml
```

- `git status --short` shows which files are modified.
- `git diff --check` catches whitespace errors and conflict markers in the diff.
- `git diff` displays the exact changed lines; also check for **files outside the expected scope**.

**Never commit Vault password files, SSH keys, tokens, log dumps, temporary files, or outputs containing secrets.** Having `.gitignore` reduces accidental additions, but does not replace inspecting staged content and secret controls.

### Step 3 — Commit the Change

```bash
git add inventories/staging/group_vars/app.yml
git diff --cached --check
git diff --cached
git commit -m "ansible: set staging app port to 8081"
```

Use a commit message with a clear verb and scope. `git diff --cached` matters because **commit captures staged content**, which can differ from unstaged edits in the working tree.

### Step 4 — Push and Open a PR

```bash
git push -u origin change/staging-app-port-8081
```

Open a pull request on your Git platform (GitHub, GitLab, or equivalent) from this branch into `main`. Give it an impact-oriented title, e.g., **"Ansible: change staging app port to 8081"**. The PR should state the reason, scope, and verification evidence; do not force reviewers to infer everything from the diff.

### Step 5 — Address Review Feedback

If reviewers request variable adjustments or additional checks, update **the same PR branch**, add commits, and push. Reviewers must re-examine the updated diff and corresponding CI results for the new commit.

Once repository policies are satisfied, an authorized maintainer merges the PR. After merge, the updated Git revision becomes the **desired configuration source**; deploying to machines happens through the authorized release/deployment process.

## 6. Pull Request Description Template for Ansible Changes

A PR description helps others understand intent without digging back through commit history:

```markdown
## Purpose
Change the staging application port from 8080 to 8081
to test the new service.

## Scope of Change
- File: inventories/staging/group_vars/app.yml
- Host group: app in staging
- Production: no production variables modified
- Expected impact: application config file will be re-rendered

## Checks
- [ ] git diff --check
- [ ] ansible-lint
- [ ] ansible-playbook --syntax-check
- [ ] ansible-playbook --check --diff in staging
- [ ] Verify connectivity and health check after staging deploy

## Risks and Dependencies
- Check firewall, load balancer, monitoring, and services calling the old port
- Update restart/reload procedure if needed

## Rollback
Revert app_port to 8080 via a revert PR;
re-run the staging deployment pipeline and verify the service.
```

In real PRs, check off only steps that **were actually executed with evidence**. Never claim "tested in production" if you only ran lint locally. Attach sanitized logs (secrets stripped), test environment details, commit SHA, and concrete outcomes.

## 7. Automated Checks Before Requesting Reviewer Approval

A solid set of checks can start with:

```bash
# Run inside the repository containing playbooks/inventories.
git diff --check

# Linter must be installed separately with required dependencies.
ansible-lint playbooks/site.yml

# Syntax check without executing tasks on target hosts.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --syntax-check
```

**Different layers of checks:**

| Check | What Issues Does It Catch? | What Does It NOT Guarantee? |
| --- | --- | --- |
| `git diff --check` | Basic whitespace/conflict marker issues in changes | YAML validity, Ansible logic, secret leaks |
| `ansible-lint` | Quality rules, best practices, and certain playbook/role bugs | Live operation, all runtime logic cases |
| `--syntax-check` | Playbook/syntax errors detectable during parsing | Successful execution across all inventories, variables, and dynamic includes |
| `--list-hosts` | Shows hosts targeted by playbook given inventory and filters | Does not verify connection permissions or run outcome |
| `--check` | Predicts changes for modules supporting check mode | Does not perfectly simulate every module or dependent state |
| `--diff` | Shows before/after diffs for supported modules | No diff for all changes; can expose secrets |

Example host-scope confirmation:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-hosts
```

This command is especially helpful when a PR modifies inventories, group names, `hosts:`, or `--limit`. Do not guess how many hosts will be affected solely by glancing at the modified file.

### Using Check Mode and Diff Mode Conditionally

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --check --diff --limit staging-app-01
```

`--check` tells Ansible to **simulate changes**, while `--diff` asks supporting modules to show differences; `--limit` narrows the host set. In the inventory example above, `staging-app-01` is an illustrative hostname and must be replaced with a real host when practicing.

Limitations to remember:

- Not every module supports check mode or diff mode; unsupported tasks may be skipped or lack complete output.
- Tasks relying on `register` results from earlier steps may evaluate differently under check mode.
- If a playbook explicitly sets `check_mode: false` on a task, **that task can make real changes even when `--check` is passed**. Inspect code before testing on live infrastructure.
- `--diff` can display passwords or sensitive template content; use `no_log: true` and/or `diff: false` on appropriate tasks, and control CI logs and artifacts.
- A clean `--check --diff` run does not replace connectivity tests, application validation, or live canary/staging deployments.

Example task that may hold sensitive data:

```yaml
- name: Write configuration containing token
  ansible.builtin.template:
    src: secret-app.conf.j2
    dest: /etc/example-app/secret.conf
    owner: root
    group: root
    mode: "0600"
  no_log: true
  diff: false
```

Never paste decrypted Vault output or plaintext secret file contents into a PR to prove checks ran.

## 8. Integrating Checks into Pull Request CI

A good PR runs reproducible checks on every new commit. Below is an **illustrative** GitHub Actions workflow; adapt Ansible versions, runners, permissions, and dependencies for your actual repository.

```yaml
name: Ansible PR checks

on:
  pull_request:
    paths:
      - "playbooks/**"
      - "roles/**"
      - "inventories/**"
      - "requirements.yml"
      - ".github/workflows/ansible-pr.yml"

jobs:
  validate:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install Ansible tools
        run: python -m pip install ansible-core ansible-lint

      - name: Lint playbook
        run: ansible-lint playbooks/site.yml

      - name: Syntax check staging
        run: |
          ansible-playbook -i inventories/staging/hosts.yml \
            playbooks/site.yml --syntax-check

      - name: Syntax check production
        run: |
          ansible-playbook -i inventories/production/hosts.yml \
            playbooks/site.yml --syntax-check
```

To use this illustrative workflow:

- If the project uses external collections/roles, install the pinned versions before lint/syntax steps, e.g., from `requirements.yml` with the appropriate `ansible-galaxy` command.
- If Ansible Vault is used, CI should supply passwords from a secret backend **only when truly needed**; prefer restricting permissions and avoiding exposing untrusted PRs to production credentials.
- If custom modules/collections exist, install them or configure paths before running checks.
- Pin tool and action versions according to your CI environment policy for reproducible results. The sample above does not pin `ansible-core`/`ansible-lint`; production pipelines should specify exact versions and an upgrade schedule.
- The workflow above **does not run check mode against production machines**. Testing with live connectivity should take place in a dedicated job/environment authorized to use credentials under appropriate safety policies.

**Note on configuring required checks:** if branch protection requires a CI job, ensure that job triggers on every relevant PR. Overly narrow path filters can prevent required checks from reporting on some PRs; avoid blocking merges on a job that never runs or runs with the wrong scope.

## 9. What Should Reviewers Check in the Diff?

Reviewers do not just verify valid YAML. They must ask questions about **real-world impact** and observability/blast-radius isolation.

| Perspective | Review Questions |
| --- | --- |
| **Purpose** | What problem is solved? What are the issue/request and expected post-change state? |
| **Scope** | Which inventory, `hosts:`, and `--limit` apply? Could production be modified unintentionally? |
| **Variables & precedence** | Are variables in `defaults`, `group_vars`, `host_vars`, or `extra-vars`? Could higher-precedence sources override them? |
| **Task logic** | Do tasks use the right modules, appropriate `when` conditions, and `notify` handlers? |
| **Idempotence** | Will re-running the playbook against an already converged state unnecessarily keep reporting `changed`? |
| **Dependencies** | Are collection/role versions, OS, Python, and service dependencies compatible? |
| **Service impact** | Are there restarts, reloads, port changes, firewall changes, downtime, or multi-host config drift? |
| **Security** | Could secrets or sensitive output leak into Git, logs, or diffs? Are file permissions, Vault, and CI rights appropriate? |
| **Evidence** | Which lint, syntax, inventory scope, staging/check mode, and test results are provided? |
| **Rollback** | If deployment fails, what changes need reverting, and how are services and data verified? |

### A Review Example That Looks Beyond the Diff

The author changes:

```yaml
app_port: 8081
```

Yet the role generating Nginx config, the app template, and the health check reference three different variables. The reviewer must verify whether changing `app_port` **actually updates the entire request path**. If load balancer or firewall updates are missing, ask the author to update the PR or explain why no change is needed.

A helpful review comment **calls out the concrete scenario and impact**, for example:

> Changing staging to port 8081 leaves the health check still querying port 8080. Can we update the health check in this PR and attach post-deploy verification results?

This style of feedback gives the author actionable next steps and gives the reviewer clear criteria to re-verify.

## 10. Branch Protection, CODEOWNERS, and Approval Permissions

For shared repositories, configuring branch protection rules or rulesets protects the main branch. Depending on the platform and permissions, you can require:

- Merging via pull requests instead of direct pushes to protected branches.
- Approval from one or more authorized reviewers.
- Required CI checks passing in an acceptable state.
- Resolving review conversations before merging.
- Reviewer/code owner sign-off for sensitive paths such as production inventories, Vault files, and deployment pipelines.

Example `.github/CODEOWNERS` content for GitHub (**`@example-org/infra-team` is an illustrative identifier; replace it with an existing team holding appropriate permissions**):

```text
/inventories/production/ @example-org/infra-team
/roles/                  @example-org/infra-team
/.github/workflows/      @example-org/infra-team
```

CODEOWNERS requests review from the right owners for sensitive paths, but **does not enforce mandatory approval on its own** unless matching repository rules are enabled. Reviewer counts, code-owner review requirements, and bypass permissions depend on actual platform settings.

### PRs Modifying Production Should Have Stricter Controls

If a change alters production configuration, require the author to clearly document:

- How many machines and services are affected; whether rollout can proceed via `serial`/canary.
- Whether a maintenance window or off-peak execution applies.
- Who monitors health checks/logs/metrics after deployment.
- **Stop-rollout criteria** if error rates rise, services fail to start, or the new config breaks connectivity.
- Recovery plan for application version, configuration, and data if the change is incompatible.

PR approval accepts the **source code and plan**; production deployment still requires proper permissions and operational controls per organizational policy.

## 11. Secrets, Ansible Vault, and What May Be Committed

Ansible Vault encrypts files or variable values before storing them in the repository. However, encryption does not replace review or key management policies.

| File / Data Type | Allowed in Git? | Notes |
| --- | --- | --- |
| Playbooks, roles, templates without plaintext secrets | Yes | Review impact and target file permissions |
| Inventory hostnames, groups, non-sensitive variables | Per org policy | Internal infrastructure metadata can be sensitive |
| Secret content encrypted with Ansible Vault | Allowed if policy permits | Protect password sources and restrict repository read access |
| Vault passwords, SSH private keys, plaintext tokens | No | Use secret managers, password clients, or approved security mechanisms |
| Decrypted temporary files, outputs containing secrets | No | Avoid commits, caches, and CI artifacts |

For PRs modifying encrypted Vault files, reviewers may **not see a readable plaintext diff**. The verification method is using a separate authorized workflow to validate that the decrypted file parses cleanly, uses valid keys, and contains no out-of-scope secrets; record only verification results on the PR, **never paste decrypted values into comments**.

Remember that `ansible-vault view` and `ansible-vault decrypt` can expose plaintext in terminals or on disk. Decide where they run, who is allowed to view them, and how temporary data is deleted or retained per policy.

When a PR changes `no_log`, `diff`, templates containing passwords, or pipeline logging, reviewers should treat it as a security-impacting change rather than minor formatting.

## 12. Merge, Deployment, and Configuration Verification

Once a PR is approved, a deployment workflow can execute:

1. Check out the exact **merged commit** or approved release.
2. Prepare the Ansible runtime, pinned dependencies, and credentials from a secure source.
3. Explicitly specify the target inventory and deployment scope.
4. Apply the change to a test/canary group first where appropriate.
5. Run the playbook across the rest of the environment according to the rollout policy.
6. Verify service status, health checks, and metrics post-deployment.
7. Record version, timestamp, inventory, outcome, and responsible operator for traceability.

Illustrative commands for an operator with proper authorization, real inventory, and deployment plan:

```bash
# Preview scope first.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-hosts

# Preview differences on one staging host.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --check --diff --limit staging-app-01

# Run live only when approved in the workflow.
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --limit staging-app-01
```

Hostnames and paths are illustrative. For live deployment, substitute your real infrastructure, verify credentials, privilege escalation, and connectivity. Ansible execution commands do not run automatically when opening or reviewing a PR.

## 13. Reverting in Git Differs from Restoring Target Hosts

Suppose a PR changing `app_port` from `8080` to `8081` merged and deployed, and health checks failed. The team can:

1. Halt rollout to remaining machines.
2. Restore the desired configuration commit in Git, e.g., by creating a **revert commit** for the merged deployment commit. For repositories using squash merge, `git revert <commit-sha>` can be an option; for merge commits, syntax and parent selection must be handled carefully.
3. Open/review the revert PR per policy, or follow an approved emergency change process.
4. Run the pipeline to **re-apply** the desired configuration down to target hosts.
5. Verify the application, port, health checks, logs, and metrics have returned to a healthy state.

**`git revert` only creates a Git history change; it does not directly modify files on target machines.** Furthermore, side effects such as data migrations, lost sessions, or API changes cannot be undone merely by re-rendering a template. Rollback plans must account for real application and data compatibility.

### What If Configuration Drift Exists?

*Configuration drift* occurs when a target machine's state diverges from what the repository and playbook specify — for example, someone edits `/etc/example-app/app.ini` directly over SSH without committing.

Git only shows the **version-controlled desired state**. To detect drift, inspect live state via Ansible (such as check mode for supported modules), configuration/monitoring comparisons, or appropriate inventory/audit tools. When drift is discovered, investigate the cause before blindly overwriting — the host might be in an intentional incident-mitigation state.

## 14. Practice Exercise: Designing a Safe PR Yourself

Suppose the repository uses the staging and production inventories from Section 3. You receive a request: **increase `app_port` in staging from `8080` to `8081` for testing, leaving production unchanged**.

Perform these steps on a test repository or authorized branch:

1. Create a feature branch from the main branch.
2. Edit only `inventories/staging/group_vars/app.yml` and inspect `git diff`.
3. Check every place `app_port` is used across roles, templates, and health check configuration.
4. Run `git diff --check`, `ansible-lint` (if installed), and `--syntax-check` for both staging and production.
5. Check `--list-hosts` for staging; test `--check --diff` if an authorized lab environment is available.
6. Write a PR description following the Section 6 template, noting network risks, verification methods, and rollback.
7. Include at least one review question for someone who did not author the change: **"What besides the `app_port` variable needs to be updated or verified?"**

### Evaluation Criteria

A practice solution meets expectations when:

- **Scope is accurate:** diff does not accidentally touch production inventory or plaintext secrets.
- **Intent is clear:** reviewers understand why the port is changing and which hosts/services are impacted.
- **Evidence is honest:** distinguishes checks actually run from expected checks.
- **Impact is assessed:** considers templates, service reloads, firewalls, load balancers, and health checks.
- **Recovery path exists:** states how to revert in Git, re-run the playbook, and verify live state.

## 15. Common Misconceptions

| Misconception | Correct Understanding |
| --- | --- |
| "Merging a PR means production configuration has changed." | Merging updates Git source; Ansible still needs to be executed by an authorized deployment workflow. |
| "The PR only changes one variable line, so we can skip review." | One variable can impact multiple templates, host groups, and downstream dependencies. |
| "Passing `--syntax-check` proves the playbook will run cleanly." | Valid syntax does not verify runtime variables, connectivity, privileges, or service state. |
| "`--check` guarantees nothing on the host is touched." | Unsupported modules or tasks with `check_mode: false` can behave unexpectedly; read the logic before running. |
| "`--diff` output is always safe to paste verbatim into a PR." | Diffs can contain secrets or sensitive metadata. |
| "Using Vault makes every secret automatically safe." | Vault passwords, CI permissions, and post-decryption output still require controls. |
| "`git revert` automatically restores production." | You still need to redeploy the reverted configuration and verify application/data state. |
| "Reviewers only need to check YAML and formatting." | Reviewers must check infrastructure impact, operations, safety, verifiability, and rollback. |

## 16. Self-Check Questions

**Q1.** Why edit `inventories/staging/group_vars/app.yml` instead of changing the port directly inside `roles/app_config/templates/app.ini.j2` when only staging needs the new value?

**Answer:** Because the template is shared logic across environments, whereas variables in the staging inventory represent staging-specific values. Editing the template directly would affect production and break reusability.

**Q2.** A PR passes `--syntax-check`, yet deployment fails because the target host lacks write permissions for `/etc/example-app/app.ini`. Was CI "wrong"?

**Answer:** Not necessarily. Syntax check only validates parseable syntax; target host permissions are runtime conditions that must be verified or tested in an appropriate environment.

**Q3.** A reviewer notices `--diff` output contains an application token. What should be done?

**Answer:** Do not distribute that output; follow security incident procedures since the secret may be exposed, review permissions, and rotate it if needed. Update the task with `no_log: true` or `diff: false` as appropriate, and audit how CI stores logs/artifacts.

**Q4.** A PR modifies both `staging` and `production`, while the description only mentions staging. What should the review require?

**Answer:** Clarify and narrow the scope, or add explicit justification, test plan, approval, and separate rollout plan for production. Always cross-check the diff against the stated goal.

**Q5.** A PR has been reverted in Git, yet production hosts still run the broken PR's configuration. Why?

**Answer:** Because reverting only changed source in Git; Ansible or the corresponding deployment workflow has not yet run to apply the restored state to the hosts. Additionally, changes that already affected services or data may require separate recovery steps.

## Key Takeaways

- **Git** versions the desired configuration; **PRs** are where change scope is discussed, verified, and approved.
- Keep **shared logic** in playbooks/roles/collections, and place environment differences into scoped inventories and variables.
- Review changes along the chain **inventory → variables → tasks/templates → impacted hosts/services**.
- Combine **linting, syntax checks, host verification, check/diff mode, and staging tests**, while understanding each tool's limits.
- Protect **secrets and sensitive infrastructure data** in Git, logs, and CI outputs.
- **Merge ≠ deploy; revert ≠ system rollback.** Use verified deployment/recovery workflows and monitor for drift.

### References

- [Ansible Documentation — Validating tasks: check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): mechanics and limits of check/diff mode and sensitive data exposure risks.
- [Ansible Documentation — ansible-playbook](https://docs.ansible.com/projects/ansible/latest/ansible-playbook.html): `--syntax-check`, `--list-hosts`, `--check`, `--diff`, and `--limit`.
- [Ansible Documentation — Inventory basics](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html): organizing inventories, host groups, and environment variables.
- [ansible-lint Documentation](https://ansible.readthedocs.io/projects/lint/): playbook/role quality check rules.
- [GitHub Docs — About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches): required checks and review requirements.
- [GitHub Docs — About code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners): role of `CODEOWNERS` in review requests.
