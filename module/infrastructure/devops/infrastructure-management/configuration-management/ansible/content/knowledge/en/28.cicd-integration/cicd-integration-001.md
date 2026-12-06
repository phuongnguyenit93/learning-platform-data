# Designing a Validation Chain from Pull Request to Configuration Enforcement

When infrastructure configuration is managed with Ansible and Git, a small change in **inventory**, **group_vars**, a **Jinja2 template**, or a **role** can affect dozens of servers simultaneously. A playbook running successfully on a local workstation is not enough to decide on a production deployment: execution environments, access permissions, collection versions, variable sources, and target host sets can all differ.

In the **CI/CD Integration** chapter, the goal is to design a control chain from **pull request (PR)** creation to **configuration enforcement**, where each step provides clear evidence, has PASS/FAIL criteria, and has the authority to halt the process. This lesson belongs to the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE** module, combining inventory, connections, playbooks, modules, Jinja2 variables, roles/collections, Ansible Vault, and consistent multi-host operations.

A reliable pipeline must answer:

- Is the configuration **valid** in terms of structure, syntax, conventions, and dependencies?
- Do the tasks **behave correctly** according to test scenarios, and which variables will take effect on the target hosts?
- Has the PR been **reviewed and approved** by the responsible owners?
- Is the deployment runner using the **exact allowed commit, inventory, artifact, module/collection versions, and identity**?
- Can changes be **previewed**, deployed on a small scope, and verified against the actual post-deployment state?
- If a failure occurs, can the pipeline **stop the rollout**, preserve evidence, and provide a recovery plan?

## 1. Designing the Pipeline as a Chain of Quality Gates

A reference flow:

~~~mermaid
flowchart TD
    A[Developer opens PR] --> B[YAML and Ansible lint]
    B --> C[Syntax check and dependency validation]
    C --> D[Variable, inventory, and lab testing]
    D --> E{All PR checks passed?}
    E -- No --> X[Fix PR and re-check]
    E -- Yes --> F[Review and merge into protected branch]
    F --> G[Apply to staging]
    G --> H[Staging health, version, and config checks]
    H --> I{Staging passed?}
    I -- No --> Y[Halt, investigate, and recover]
    I -- Yes --> J[Production approval]
    J --> K[Preflight, check mode, host verification]
    K --> L[Apply to canary]
    L --> M{Canary passed post-check?}
    M -- No --> Y
    M -- Yes --> N[Expand in batches]
    N --> O[Post-check across all hosts]
    O --> P[Record commit, inventory, and result audit trail]
~~~

**PR checks** should be safe to run against untrusted code and must not require production credentials. **Deployment checks** are the ones that use real environment access on controlled runners, with review gates, host scope restrictions, and post-change verification.

Recommended decision table:

| Stage | Mandatory Gate | Output to Retain | If FAIL |
| --- | --- | --- | --- |
| PR: YAML/lint | Files are parseable; comply with project rules | Lint errors and file/line | Block merge |
| PR: syntax/dependency | Modules and roles resolve; playbook parses validly | Toolchain versions, syntax results | Block merge |
| PR: test | Role logic, templates, variables, and idempotency pass in test environment | Test results per commit | Block merge |
| Review | Sufficient reviews/required checks obtained | PR, approvers, commit SHA | Do not merge |
| Staging | Preflight, apply, and post-checks pass | Hosts, versions, health, checksum | Do not open production |
| Production preflight | Correct account/hosts/vars/permissions/keys, approved change plan | Scope snapshot and check results | Do not apply |
| Canary | Applied strictly to a small group, service state confirmed | Host results, release, configuration | Halt rollout |
| Subsequent batches | Verify each batch before proceeding | Report per host and batch | Stop next batch |
| Completion | No failed hosts remain; manifest and evidence present | Commit, pipeline ID, release, results | Do not record success status |

Check depth should be proportional to impact: a README change may only need PR checks, whereas changing ACLs, sudo, SSH, databases, or production network configuration requires stricter review and recovery planning.

## 2. Defining Trust Boundaries Between PRs and Deployment Environments

A PR may come from an untrusted branch or fork. A contributor can modify playbooks, actions, scripts, or dependencies. Therefore, **never grant production SSH keys, Vault passwords, or cloud tokens** to jobs running code from a PR.

| Runner/Job Type | Allowed Actions | Should Not Be Allowed |
| --- | --- | --- |
| PR on isolated runner | Lint, syntax, static analysis, unit/inventory tests, mock lab | Reading production Vault, SSHing into production hosts, modifying production cloud |
| Staging deploy after merge | Running playbooks with staging identity, post-deployment verification | Accessing production credentials or switching source branches outside policy |
| Production deploy after approval | Applying with restricted production permissions and pinned commit | Running unmerged PR code, broad out-of-scope deletions, granting unnecessary administrator privileges |

**Do not use a workflow with write permissions and secrets to directly check out and execute code from an untrusted PR.** In particular, GitHub Actions' **pull_request_target** mechanism runs in a different permission context than **pull_request**; if used to execute PR code with secrets, the security boundary can be broken.

To control merges, enable **protected branches**, required status checks, required reviewers/CODEOWNERS, and workflow modification policies. These settings must be governed at the repository level; simply having a YAML file named “production” does not automatically create an approval gate.

**Mandatory requirement:** production must deploy **an immutable revision that has passed review/test gates**, rather than dynamically checking out a mutable branch or tag while the workflow is running.

## 3. Organizing the Repository So Every Step Uses the Same Source of Truth

An illustrative structure:

~~~text
repository/
├── .github/
│   └── workflows/
│       ├── ansible-pr.yml
│       └── ansible-release.yml
└── ansible/
    ├── ansible.cfg
    ├── requirements-ci.txt
    ├── requirements.yml
    ├── inventories/
    │   ├── test/
    │   │   └── hosts.yml
    │   ├── staging/
    │   │   └── hosts.yml
    │   └── prod/
    │       └── hosts.yml
    ├── group_vars/
    ├── roles/
    │   └── web_app/
    ├── playbooks/
    │   ├── site.yml
    │   ├── preflight.yml
    │   └── verify.yml
    └── tests/
        └── ...
~~~

Clearly separate three groups of data:

1. **Configuration source and code**: playbooks, roles, templates, collection lists, and appropriate inventory files stored in Git.
2. **Environment-specific inputs**: staging/prod inventories, host limits, regular variables, Vault ciphertext, and secret source IDs.
3. **Execution evidence**: commit SHA, CI job ID, dependency versions, check timestamps, per-host results, and rendered configuration checksums.

**Do not commit Vault passwords, SSH keys, cloud access keys, or kubeconfigs containing tokens.** If the repository contains encrypted Vault data, the ciphertext still requires proper access control, and decryption must only occur on authorized runners.

A well-maintained set of conventions helps reduce “works on my laptop, fails in CI”: use **FQCNs** such as **ansible.builtin.template**, keep role structures consistent, pin dependencies, and avoid hidden conditions dependent on local workstation environment variables.

## 4. Controlling the Toolchain Before Evaluating Playbook Logic

Ansible is not a single executable. Behavior can differ when component versions change:

- **ansible-core** controls playbook execution, inventories, plugins, and built-in modules.
- **Collections** provide modules/connections/lookups/roles outside core.
- **Python SDKs** are needed where modules execute, especially for cloud APIs or Kubernetes.
- **ansible-lint, yamllint**, and test tools have their own versions and rule sets.
- **SSH client, Python interpreter, and runner OS** affect connectivity and dependencies.

Version requirements should live in reviewed files. For example, **requirements.yml**:

~~~yaml
---
collections:
  - name: community.general
    version: "REPLACE_WITH_APPROVED_VERSION"
~~~

**REPLACE_WITH_APPROVED_VERSION** is a placeholder, not a valid version to install. Replace it with an actual version from a trusted registry/source tested alongside ansible-core. If the playbook only uses **ansible.builtin** and requires no external collections, do not add unnecessary collections.

Similarly, **requirements-ci.txt** must pin the pipeline's Python packages, such as **ansible-core**, **ansible-lint**, **yamllint**, and required SDKs. In real deployments, you can use lockfiles, hashed requirements, or an **Ansible Execution Environment** with an immutable image digest. Do not assume the production runner already has the exact versions tested on the PR.

Inspect environment information before running checks:

~~~bash
ansible-playbook --version
ansible-galaxy collection list
ansible-doc -t module ansible.builtin.template
python -m pip show ansible-core ansible-lint yamllint
~~~

In CI, preserve version details and the commit SHA alongside job logs. Third-party **GitHub Actions** should also be pinned to vetted commit SHAs in real workflows; version tags in the examples below are used for readability.

## 5. First PR Gate: Static Checks, Syntax, and Test Inventory

From the **ansible/** directory:

~~~bash
# YAML files and Ansible conventions
yamllint .
ansible-lint playbooks/site.yml

# Playbook syntax check using a test inventory with no production secrets
ansible-playbook -i inventories/test/hosts.yml \
  playbooks/site.yml --syntax-check

# Preview sample target hosts (without applying changes)
ansible-playbook -i inventories/test/hosts.yml \
  playbooks/site.yml --list-hosts
~~~

Each inspection tool has a different scope:

| Check | What It Detects | What It Does Not Prove |
| --- | --- | --- |
| **yamllint** | YAML syntax/formatting errors and certain style rules | Correctness of module logic or runtime behavior |
| **ansible-lint** | Certain anti-patterns and Ansible rule violations | That the role runs correctly on all OSes and host types |
| **--syntax-check** | Playbook parseability, some action/module resolution errors | That access permissions exist, APIs are up, or dynamic variables are always valid |
| **--list-hosts** | Hosts selected by inventory/play pattern | That each host actually exists, has SSH access, or is properly configured |

The test inventory file should allow resolving the necessary hosts/groups without **connecting to production**. For example:

~~~yaml
# inventories/test/hosts.yml
---
all:
  children:
    web:
      hosts:
        web-test-01:
          ansible_connection: local
~~~

Ensure tasks with side effects only run inside prepared test environments. **--syntax-check** and **--list-hosts** only verify structure and scope; they cannot replace testing in staging.

### Checking Roles and Jinja2

If a role has required variables, add **meta/argument_specs.yml** to catch missing variables or wrong types on supported Ansible versions. Tests can verify:

- Rendering templates with multiple dev/staging/prod variable sets and validating the syntax of output files.
- Default values from **defaults/main.yml** and permitted overrides.
- Handlers only reloading/restarting when configuration actually changes.
- Re-running the playbook twice in a test environment and confirming **idempotency** per policy.
- **when** conditions, **tags**, and **include/import role** statements not accidentally skipping critical tasks.
- External dependencies such as collections or Python SDKs being present in the execution image.

Test data must use dummy values. If secrets are needed to exercise business paths, use dedicated test-environment credentials with least privilege—never use production credentials in PRs.

## 6. Sample GitHub Actions Workflow for the PR Gate

This is a **reference** workflow placed at **.github/workflows/ansible-pr.yml**. It assumes the repository matches the structure in Section 3 and both requirements files have valid pinned versions filled in. The workflow only runs static checks and uses no production credentials.

~~~yaml
name: Ansible pull request checks

on:
  pull_request:
    paths:
      - "ansible/**"
      - ".github/workflows/ansible-pr.yml"

permissions:
  contents: read

jobs:
  validate:
    runs-on: ubuntu-latest

    defaults:
      run:
        working-directory: ansible

    steps:
      - name: Checkout revision under review
        uses: actions/checkout@v4

      - name: Prepare Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install pinned dependencies
        run: |
          python -m pip install -r requirements-ci.txt
          ansible-galaxy collection install -r requirements.yml

      - name: Report toolchain
        run: |
          ansible-playbook --version
          ansible-galaxy collection list

      - name: YAML and Ansible lint
        run: |
          yamllint .
          ansible-lint playbooks/site.yml

      - name: Syntax and test inventory
        run: |
          ansible-playbook -i inventories/test/hosts.yml \
            playbooks/site.yml --syntax-check
          ansible-playbook -i inventories/test/hosts.yml \
            playbooks/site.yml --list-hosts
~~~

**Notes when adapting this sample to a real repository:**

- Configure **required status checks** and branch protection so PRs that have not PASSED cannot be merged. A running workflow alone does not enforce a merge-blocking policy.
- In production, pin **actions/checkout**, **actions/setup-python**, and other actions to **vetted commit SHAs**; version tags in the example are only for learning clarity.
- When using **pull_request**, prefer isolated runners and read-only permissions. Do not grant network routes to production infrastructure to this job.
- If playbooks contain Vault-encrypted vars or require special runtime environments, design **mock/test inventories** and test fixtures that do not require secrets. Do not supply production Vault passwords just to make syntax-check pass.
- If the repository contains multiple playbooks/roles, expand test commands selectively or run a matrix rather than checking only **site.yml**.
- Use a Python version compatible with the chosen ansible-core/SDK stack; **3.12** here is just an example and does not guarantee compatibility across all collections.

A PR completing this stage is **not yet authorized for production deployment**. It requires review, merging into a protected revision, and dynamic testing in an appropriate environment.

## 7. Second Gate: Validating Effective Values and Host Scope

The actual values Ansible uses may come from **group_vars**, **host_vars**, play vars, role defaults, **vars_files**, or **-e/--extra-vars**. A variable overridden at the host level can affect one machine and not another. Therefore, PRs and deployments must validate **environment + host + variables + baseline**.

Example **playbooks/preflight.yml**:

~~~yaml
---
- name: Validate effective variables before applying
  hosts: web
  gather_facts: false

  tasks:
    - name: Verify environment and value domains
      ansible.builtin.assert:
        that:
          - expected_environment is defined
          - deploy_environment is defined
          - deploy_environment == expected_environment
          - app_port is integer
          - app_port >= 1
          - app_port <= 65535
          - app_tls_enabled is boolean
          - app_log_level in ['info', 'warn', 'error']
        fail_msg: >-
          Host {{ inventory_hostname }} has effective variables
          that do not match deployment requirements.

    - name: Confirm approved configuration profile
      ansible.builtin.assert:
        that:
          - app_config_profile in ['standard', 'hardened']
        fail_msg: Configuration profile is not approved.
~~~

With a fully configured production inventory:

~~~bash
ansible-playbook -i inventories/prod/hosts.yml \
  playbooks/preflight.yml \
  --extra-vars expected_environment=production
~~~

**expected_environment** is the target set by the pipeline, while **deploy_environment** must come from the reviewed inventory/environment variables. Never derive expected from deploy_environment itself or from the same source that might be unintentionally altered, as that renders the check meaningless.

The check above only inspects variables present in the preflight context. If **site.yml** or a role uses its own **include_vars, set_fact, or vars_files**, run assertions at the exact point where tasks consume the variables, or ensure preflight shares the exact same variable sources, order, and scope. **ansible-inventory --host** helps inspect the merged inventory, but it does not guarantee visibility into all play/role variables.

For secrets, only verify that the variable is loaded and usable; **never put Vault plaintext** into comparison assertions or **debug** output.

## 8. Third Gate: Staging, Check Mode, and Post-Deployment Verification

Once a PR PASSES, is reviewed, and is merged into a protected branch, the pipeline can deploy the **selected revision** to staging. That is where the actual impact of the playbook is verified:

1. **Re-verify hosts, inventory, and revision**: ensure the staging job is using the exact merged commit.
2. **Run preflight**: validate effective variables, profiles, connection permissions, dependencies, secret sources, and host limits.
3. **Preview changes** using **--check** and, where permitted, **--diff** on tasks containing no sensitive information.
4. **Apply for real on staging** using the exact validated role/collection versions and variable set.
5. **Post-check**: confirm services are running, health/readiness succeeds, application/config versions match, checksums match, and critical functions pass.
6. **Preserve evidence** so production approval is based on concrete results.

~~~bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/preflight.yml \
  -e expected_environment=staging

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/verify.yml
~~~

**Check mode is not an exact replica of apply.** Some modules do not fully support simulation; a task that depends on a file an earlier task would have created may fail in check mode; and lookups, custom plugins, and commands must be evaluated carefully. **--diff** can expose configuration contents or secrets, requiring **no_log** rules and output restrictions.

### Post-Deployment Verification with Ansible Modules

Example **playbooks/verify.yml** for a Linux application with **example-app.service** and a JSON endpoint:

~~~yaml
---
- name: Verify post-configuration state
  hosts: web
  become: true
  gather_facts: false

  tasks:
    - name: Read service status
      ansible.builtin.service_facts:

    - name: Require service to be running
      ansible.builtin.assert:
        that:
          - "'example-app.service' in ansible_facts.services"
          - "ansible_facts.services['example-app.service'].state == 'running'"
        fail_msg: Application service is not running.

    - name: Check readiness via host localhost
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ app_port }}/ready"
        status_code: 200
        method: GET
        return_content: true
        timeout: 5
      register: readiness
      until: readiness.status | default(0) == 200
      retries: 8
      delay: 3
      changed_when: false

    - name: Confirm expected release after deployment
      ansible.builtin.assert:
        that:
          - readiness.json is defined
          - readiness.json.status | default('') == 'ok'
          - readiness.json.version | default('') == expected_app_release
        fail_msg: Runtime health or version does not meet requirements.
~~~

**expected_app_release** must come from trusted release metadata; do not take the version returned by the endpoint itself as the expectation. If the application has no version endpoint, use package checksums, image digests, or another release identification mechanism.

This snippet is a template for systems with a JSON endpoint returning **status=ok** and **version**. Adapt it to your actual application; an HTTP 200 returned from a shared load balancer does not prove that each individual host is running the correct version.

## 9. Production Gate: Approvals, Runner Permissions, and Canary Rollout

When staging succeeds, the production job can proceed after an approval step. Mandatory conditions should include:

- **Branch/revision:** deploy only commits that passed PR checks and merged into a protected branch.
- **Approval:** responsible reviewers assess risk, scope, staging results, and the recovery plan.
- **Runner:** dedicated to production, isolated from PRs, with properly scoped connectivity and controlled logging.
- **Identity:** least-privilege SSH/cloud credentials; Vault keys provisioned specifically for production.
- **Host scope:** verify with **--list-hosts**, apply to the canary group first, and do not conflate inventory names with connection addresses.
- **Rollback:** a known-good previous configuration/release and a tested recovery procedure.
- **Concurrency:** prevent two concurrent deployments from modifying the same host group.

### Sample GitHub Actions Staging → Production Workflow

The **.github/workflows/ansible-release.yml** workflow below only illustrates structure. It assumes the repository has **site.yml**, **preflight.yml**, and **verify.yml** playbooks, staging/prod inventories, pinned requirements, and runners provisioned with credentials according to policy. Runner labels **ansible-staging** and **ansible-prod** must exist in the organization.

~~~yaml
name: Ansible staging and production rollout

on:
  push:
    branches: [main]
    paths:
      - "ansible/**"
      - ".github/workflows/ansible-release.yml"

permissions:
  contents: read

concurrency:
  group: ansible-environment-rollout
  cancel-in-progress: false

jobs:
  staging:
    runs-on: [self-hosted, ansible-staging]
    environment: staging

    defaults:
      run:
        working-directory: ansible

    steps:
      - uses: actions/checkout@v4

      - name: Install approved dependencies
        run: |
          python -m pip install -r requirements-ci.txt
          ansible-galaxy collection install -r requirements.yml

      - name: Staging preflight and rollout
        run: |
          ansible-playbook -i inventories/staging/hosts.yml \
            playbooks/site.yml --syntax-check

          ansible-playbook -i inventories/staging/hosts.yml \
            playbooks/preflight.yml -e expected_environment=staging

          ansible-playbook -i inventories/staging/hosts.yml \
            playbooks/site.yml --check

          ansible-playbook -i inventories/staging/hosts.yml \
            playbooks/site.yml

          ansible-playbook -i inventories/staging/hosts.yml \
            playbooks/verify.yml

  production:
    needs: staging
    runs-on: [self-hosted, ansible-prod]
    environment: production

    defaults:
      run:
        working-directory: ansible

    steps:
      - uses: actions/checkout@v4

      - name: Install approved dependencies
        run: |
          python -m pip install -r requirements-ci.txt
          ansible-galaxy collection install -r requirements.yml

      - name: Confirm production scope and inputs
        run: |
          ansible-playbook -i inventories/prod/hosts.yml \
            playbooks/site.yml --list-hosts

          ansible-playbook -i inventories/prod/hosts.yml \
            playbooks/preflight.yml -e expected_environment=production

      - name: Preview changes on canary
        run: |
          ansible-playbook -i inventories/prod/hosts.yml \
            playbooks/site.yml --limit web_canary --check

      - name: Apply and verify canary
        run: |
          ansible-playbook -i inventories/prod/hosts.yml \
            playbooks/site.yml --limit web_canary

          ansible-playbook -i inventories/prod/hosts.yml \
            playbooks/verify.yml --limit web_canary

      - name: Apply and verify remaining hosts
        run: |
          ansible-playbook -i inventories/prod/hosts.yml \
            playbooks/site.yml --limit web_regular

          ansible-playbook -i inventories/prod/hosts.yml \
            playbooks/verify.yml --limit web_regular
~~~

### Settings Not Included in the Sample File

**`environment: production` does not automatically enable approvals.** The repository/organization must configure **environment protection rules**, such as **required reviewers**, allowed deployment branches/tags, and appropriate secret scoping. Without protection rules, the production job can start immediately after staging PASSES.

A real deployment also requires:

- The **ansible-prod** runner must be able to SSH to production hosts or connect to appropriate APIs; never grant this network path to PR runners.
- Vault passwords, SSH keys, and API tokens must be supplied to the production job from a secret manager or GitHub environment secrets after the job is authorized; never hardcode them in the workflow.
- Groups **web_canary** and **web_regular** must exist in the production inventory as children of the **web** group targeted by the playbooks.
- Deploy and verify steps must share the same **release metadata**; the sample does not specify a concrete application API/version source.
- The pipeline must ensure toolchain compatibility across PR, staging, and production; installing the latest package dynamically each run does not guarantee reproducibility.
- CI evidence must be retained under proper access controls without secrets; if a persistent audit manifest is needed, add a controlled artifact-storage step.
- Jobs need **timeout** policies, locking, and cancellation/failure handling so configuration changes are not left half-applied.
- Third-party actions should be pinned by trusted full commit SHA; version tags are used in the example for syntax readability.

### Production Inventory Splitting Canary and Remaining Hosts

Example:

~~~yaml
# inventories/prod/hosts.yml
---
all:
  children:
    web:
      children:
        web_canary:
          hosts:
            web-prod-01:
              ansible_host: 192.0.2.21
        web_regular:
          hosts:
            web-prod-02:
              ansible_host: 192.0.2.22
            web-prod-03:
              ansible_host: 192.0.2.23
~~~

Addresses in 192.0.2.x are for documentation only. **--limit web_canary** selects only canary hosts; **--limit web_regular** selects only the remaining group. Run **--list-hosts** with both limits before applying in a real environment to confirm no hosts are omitted or accidentally included in both groups.

When deploying to dozens or hundreds of hosts, use **serial**, **max_fail_percentage**, health checks, and appropriate batch sizes. Do not proceed to the next batch merely because the previous playbook returned exit code 0; verify post-deployment results for the group just updated.

## 10. Ensuring the Same Commit and Configuration Values Flow Through the Pipeline

A classic CI/CD risk is **time-of-check/time-of-use**: the PR was tested at commit A, but deployment pulls a newer commit B from the branch, or a role/collection was upgraded after the staging step.

Key mitigations:

1. **Bind all results to the exact commit SHA**, not just a branch name or PR number.
2. **Check out the exact workflow/release revision** in every job; never freely check out another branch.
3. **Pin dependencies** via version/lockfile or execution environment digest.
4. **Use approved inventories, variable groups, secret versions, and extra vars**; when any source changes, re-run the required gates.
5. **Record in the manifest** the configuration Git commit, app artifact/version, toolchain versions, and post-check results.
6. **Maintain rollout ordering** by environment/batch; never allow two production pipelines to write concurrently.

Example non-secret manifest data:

~~~yaml
---
deployment_id: "ci-run-1042"
environment: "production"
config_commit: "0123456789abcdef0123456789abcdef01234567"
ansible_core_version: "REPLACE_WITH_ACTUAL"
collection_lock_revision: "REPLACE_WITH_LOCKFILE_HASH"
inventory_revision: "REPLACE_WITH_ACTUAL"
app_release: "1.8.3"
canary_hosts:
  - web-prod-01
verification:
  staging: passed
  canary: passed
  production: passed
~~~

Values like **REPLACE_WITH...**, hashes, and releases in the example are unverified placeholders illustrating structure only. In a real pipeline, capture the commit from checkout, versions from the toolchain, the release from signed/approved artifacts, and verification data from actual job execution. Never record **passed** before post-checks complete.

A single playbook Git commit can render different files on different hosts due to **group_vars**, **host_vars**, Vault, and facts. If you need to trace the actual configuration content on machines, add **per-host managed file checksums**, rather than equating the Git commit with the rendered file checksum.

## 11. Managing Vault, Secrets, and Access Permissions in CI

Secrets typically include Vault passwords, SSH private keys, cloud credentials, kubeconfigs, application passwords, and API tokens. Separate them clearly:

| Data | Can It Appear in a PR Job? | Where Should It Be Provided? |
| --- | --- | --- |
| Reviewed YAML/playbook/role | Yes | Repository |
| Ansible Vault ciphertext | Potentially, per repo permissions | Appropriately scoped repository |
| Production Vault password | No | Production runner/secret manager after approval |
| Production SSH key | No | Runner/job with restricted access |
| Dummy test password | Yes, if harmless data | Test fixture |
| Staging token | Only authorized staging jobs | Staging secret source |
| Non-sensitive release metadata | Yes | Controlled manifest |

When using **ansible-vault**, supply the key source via **--vault-id** pointing to a securely managed file/script, or integrate a secret manager:

~~~bash
ansible-playbook -i inventories/prod/hosts.yml \
  playbooks/site.yml \
  --vault-id prod@/run/secrets/ansible-vault-prod
~~~

The path **/run/secrets/ansible-vault-prod** merely illustrates a key source prepared by the runner with restricted permissions; it is not a file that exists automatically on every system. Avoid putting real passwords in command-line arguments, logs, unprotected variables, or the repository.

Use **no_log: true** on tasks handling secrets; do not print **hostvars**, module stdout, or full JSON results containing passwords/tokens. **--diff** can expose sensitive template content, so only enable it when data and tasks have been properly classified. Vault only encrypts data at rest; a rendered target config file may still contain plaintext passwords required by the application.

**Least privilege** applies to CI as well: the production runner needs permissions to run the modules the playbook actually requires, not administrative privileges across every host/account. Tasks using **become: true** must be reviewed and scoped to the appropriate tasks/hosts.

## 12. Fail-Fast, Retries, Rollback, and Failure Evidence

### Fail-Fast and Retries

When a gate fails, the pipeline must stop in a **FAILED** state:

- **Lint/syntax FAIL:** fix the PR.
- **Staging FAIL:** do not request production approval.
- **Abnormal check mode or preflight:** investigate before applying; never ignore errors as “just a check.”
- **Canary FAIL:** do not expand to the remaining group.
- **A batch FAILs:** halt subsequent batches and preserve evidence.
- **Test lab cleanup FAIL:** keep the error state and report resources requiring manual cleanup.

For health checks, **until/retries/delay** can wait for application warm-up, but with clear bounds. Do not add **ignore_errors: true** to mandatory checks to fake pipeline success. Also watch **rescue/always**: a **rescue** block can log an error report, but must still preserve the failure signal for the pipeline if a rollback or rollout halt is required.

### Rollback Is Not Simply Re-Running the Playbook on an Old Commit

Before production, save:

- The previous known-good app release/artifact.
- The corresponding config commit, inventory revision, non-secret variables, and secret version source.
- Backups or checksums of files about to be modified.
- A plan for stateful resources such as database migrations, certificates, and network policies.
- Emergency access paths if the playbook modifies SSH, sudo, firewall, or routing.
- Post-rollback verification criteria.

An older application version may **no longer be compatible with a new database schema**. Therefore, rollbacks must be prepared and tested in staging; never assume a Git revert can always restore the system.

### Minimum Evidence for a Run

| Item | Information to Retain |
| --- | --- |
| Reason | PR/issue/change request |
| Revision | Git SHA, artifact version/digest, role/collection versions |
| Scope | Environment, inventory, hosts, and batches |
| Permissions | Runner ID, principal or credential source, without recording secrets |
| Preflight | Vars/inventory/schema results, check mode where supported |
| Apply | Exit code, per-task changes, failed hosts |
| Verify | Health, readiness, version, checksum/drift |
| Conclusion | Passed, failed, rolled-back, or needs-manual-action |

For audit value, store artifacts in a system with access control, retention, and lookup by deployment ID. A manifest on a host only reflects the point in time it was checked: if manual changes happen afterward, re-run drift detection or post-checks to confirm the current state.

## 13. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| PR job granted production credentials | Untrusted code can steal secrets or modify infrastructure | Run PRs on isolated, read-only runners with no prod secrets |
| CI runs only **yamllint** | YAML is valid but playbook/modules are wrong | Add ansible-lint, syntax, dependency, and functional tests |
| Collections and SDKs unpinned | PR PASSES but production runner behaves differently | Use lockfiles/execution environments and compatibility matrices |
| Inspecting only inventory, ignoring play/extra vars | Wrong effective values on real hosts | Assert inside the exact deployment task context |
| Treating **--check** as an absolute dry run | Side effects or unsimulated tasks are missed | Test in staging and verify module check-mode support |
| **environment: production** without required reviewers configured | Production job runs immediately after staging | Configure protection rules and branch restrictions |
| Calling a shared health URL after canary | Proxy may return 200 from another host | Post-check each host directly and test the path via isolated LB checks |
| Deploying a mutable branch instead of a tested commit | Applied code differs from reviewed code | Pin SHA, deps, and metadata across all gates |
| Two workflows modifying production concurrently | Contention and inconsistent state | Locking/concurrency controls, rollout tracking |
| Diff output or stdout exposes passwords | Credential leak via CI artifacts | Vault, no_log, diff restrictions, and access controls |
| Masking errors with **ignore_errors** | Rollout continues on a broken system | Preserve failure exit codes and post-check gates |
| Rollback lacks previous data or config versions | Cannot restore proper state | Save manifest/baseline and test rollback beforehand |
| Treating playbook success as deployment success | Service may run wrong version or be unready | Run health, version, checksum, and smoke tests after apply |

## 14. Practice Exercises

**Exercise 1 – Gate Classification.** A PR modifies **roles/web_app/templates/app.conf.j2**. List at least five checks that should happen before merge and three checks that only make sense when applied to staging or production.

**Exercise 2 – Secure Workflow Design.** A GitHub Actions PR workflow runs on a self-hosted runner with SSH access to all of production. Explain the risks and redesign the runners, permissions, and secrets so PRs can still be linted and syntax-checked.

**Exercise 3 – Precedence Analysis.** The prod inventory sets **app_port: 8443**, but the pipeline passes **--extra-vars '{"app_port": 8080}'**. Predict the value tasks will use, how preflight should detect it, and why **ansible-inventory --host** is not complete evidence.

**Exercise 4 – Check Mode Limitations.** A playbook creates a file and then runs a command depending on that file. **--check** fails, yet applying on staging succeeds. Analyze the cause and propose reliable validation, test, and post-check task designs.

**Exercise 5 – Production Gate.** Build a workflow with two jobs, staging and production; production depends on staging and requires a required reviewer. Explain why writing **environment: production** in YAML alone is insufficient.

**Exercise 6 – Canary and Batching.** An inventory has two canary hosts and 20 remaining hosts. Propose host limits, a **serial** value, and stop conditions after each batch. State the verifications to run on each host before expanding.

**Exercise 7 – Version Traceability.** A pipeline records the Git config commit but omits role/collection versions and rendered file checksums. Describe two scenarios where the same commit produces different configurations, then design a more complete manifest.

**Exercise 8 – Incident and Rollback.** After canary apply, the playbook returns exit code 0, but readiness returns HTTP 503. Determine what the job status should be, how to store the failure report, the appropriate timing for rollback, and why rollout must not continue.

**Exercise 9 – Secrets.** A developer adds **debug: var=hostvars[inventory_hostname]** to the verify playbook to troubleshoot production. Propose an alternative using assertions/health checks with **no_log** and sanitized diagnostic data.

## 15. Operational Principles

- **PRs validate untrusted code:** lint, syntax, tests, dependencies, and mock inventory—never using production credentials.
- **Merging is a governance gate:** required checks and reviews on protected branches ensure the deployed revision is approved.
- **Staging verifies real behavior:** preflight, check mode where supported, apply, and post-checks.
- **Production requires approval and least-privilege runners:** use the exact verified commit, toolchain, inventory, secret source, and configuration.
- **Canary first, expand later:** post-check each host/group directly, stopping if service, version, or configuration fails.
- **Keep evidence and a rollback plan:** commit SHA, versions, host scope, manifest, health, checksums, failure state, and recovery procedures.
- **Never equate PLAY RECAP with business success:** only declare success when all post-deployment acceptance criteria pass.

A solid Ansible CI/CD chain transforms configuration changes from untraceable manual operations into a process with validation, approval, phased rollout, and clear evidence. The more hosts and environments involved, the more critical privilege separation, effective-value checks, and post-apply verification become for consistent operations.
