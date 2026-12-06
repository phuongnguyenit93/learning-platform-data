# Separating Lint, Syntax, Molecule, and Integration Testing in Ansible CI/CD

## 1. Goal: Testing the Right Problem at the Right Stage

A playbook can be valid YAML and still call the wrong module; it can run inside a test container and fail when accessing real machines; and it can configure one host fine while disrupting service when rolled out across dozens of hosts simultaneously. Therefore, an Ansible CI/CD pipeline should **separate check layers** so each layer answers a clear question, gives fast feedback, and only performs infrastructure-affecting operations after prior conditions pass.

This lesson belongs to the **CI/CD Integration** chapter in the Ansible infrastructure configuration automation track. Concepts from inventory, connections, playbooks, modules, Jinja2 variables, roles, collections, and Ansible Vault come together into a process for validating changes before consistent multi-host deployment.

After this lesson, you will be able to:

1. Distinguish the responsibilities of **lint**, **syntax check**, **Molecule**, and **integration testing**.
2. Structure checks as jobs with appropriate dependencies and trigger conditions.
3. Build a sample role, Molecule scenario, and test on a staging inventory.
4. Design how collections, dependencies, inventories, and credentials are supplied separately to each test layer.
5. Read failure causes and identify which layer needs fixing rather than blindly re-running the entire pipeline.
6. Protect production credentials and decide when Ansible is permitted to run against real infrastructure.

## 2. How Do the Four Test Layers Differ?

| Layer | Question to Answer | Tool / Execution Type | Real Target Machine Needed? |
|---|---|---|---|
| **Lint** | Does Ansible code follow conventions, structure, and quality rules? | `ansible-lint`, optionally combined with `yamllint` | No |
| **Syntax** | Can Ansible parse the playbook, roles, imports, and declared parameters? | `ansible-playbook --syntax-check` | Usually no host connection needed, though inventory, collections, plugins, and variables loaded at parse time may be required |
| **Molecule** | Does the role actually bring a test environment to the desired state and run repeatably? | `molecule test` with an appropriate driver/platform | Needs a test environment like a container or VM; no production hosts needed |
| **Integration** | Do all components work together in a near-real environment? | Dedicated playbook/tests run on staging, ephemeral VMs, or test cloud resources | Yes, or an integration environment providing the corresponding services and permissions |

**Key distinction:** lint catches rule violations; syntax validates parsing and partial configuration; Molecule tests role behavior in an isolated environment; integration tests connectivity and behavior across **inventory + credentials + collections + roles + real services**. Passing one layer does not guarantee subsequent layers will pass.

Example of a role configuring `/etc/demo-app/app.conf`:

- Lint can catch vague task names, module usage without FQCN, or declarations violating project rules.
- Syntax check can catch invalid YAML, missing module names, or role/import loading errors.
- Molecule can catch the role failing to create the file with expected content, or reporting `changed` on a repeat run.
- Integration can catch a staging SSH account lacking permission to write to `/etc`, an untrusted registry certificate, or the application failing to read the configuration post-deployment.

## 3. Gated Pipeline Architecture

```mermaid
flowchart TD
    A[Pull request or commit] --> L[Lint job]
    A --> S[Syntax job]
    A --> M[Molecule job in isolated environment]
    L --> G{All checks passed?}
    S --> G
    M --> G
    G -- No --> F[Block merge or deployment]
    G -- Yes --> R[Allowed to run integration when appropriate]
    R --> I[Staging: inventory + credentials + services]
    I --> V{Final state checks passed?}
    V -- No --> D[Block promotion and investigate]
    V -- Yes --> P[Approve production step per policy]
```

The lint, syntax, and Molecule jobs can run **in parallel** if using independent environments; they do not modify the same remote resources. Integration typically consumes more time, permissions, and resources, so it runs only after foundational layers pass, or on a scheduled/manual trigger against a prepared environment.

Never use production as the default test environment for every pull request. A pull request may contain untrusted code, while a job with production infrastructure access can execute arbitrary Ansible modules. Trigger permissions, code sources, and credentials must align with organizational policy.

## 4. Example Project: An Application Configuration Role

We use a small `demo_config` role as an illustration. This role only creates a directory and configuration file; it does not install a real service, so it runs in a test container with Python and write permissions. Testing connectivity and external services beyond the container is reserved for integration in an appropriate environment.

```text
ansible-project/
├── ci/
│   └── requirements.txt
├── inventories/
│   ├── ci.yml
│   └── staging/
│       └── hosts.yml
├── playbooks/
│   └── site.yml
├── tests/
│   └── integration.yml
├── roles/
│   └── demo_config/
│       ├── defaults/
│       │   └── main.yml
│       ├── tasks/
│       │   └── main.yml
│       ├── templates/
│       │   └── app.conf.j2
│       └── molecule/
│           └── default/
│               ├── molecule.yml
│               ├── converge.yml
│               └── verify.yml
└── .github/
    └── workflows/
        └── ansible-quality.yml
```

The paths in this tree are an **example structure presented in the lesson**, not extra files created in the learner's workspace.

### 4.1. Role and Template

```yaml
# roles/demo_config/defaults/main.yml
---
demo_app_port: 8080
demo_app_dir: /etc/demo-app
```

```yaml
# roles/demo_config/tasks/main.yml
---
- name: Create demo application configuration directory
  ansible.builtin.file:
    path: "{{ demo_app_dir }}"
    state: directory
    owner: root
    group: root
    mode: "0755"

- name: Render demo application configuration
  ansible.builtin.template:
    src: app.conf.j2
    dest: "{{ demo_app_dir }}/app.conf"
    owner: root
    group: root
    mode: "0644"
```

```jinja2
# roles/demo_config/templates/app.conf.j2
managed_by=ansible
port={{ demo_app_port }}
```

The example uses `ansible.builtin.file` and `ansible.builtin.template` to ensure desired state. If the directory and file content are already correct, subsequent runs typically report no changes. This is a critical requirement when testing **idempotency**.

### 4.2. Application Playbook

```yaml
# playbooks/site.yml
---
- name: Apply demo configuration
  hosts: appservers
  gather_facts: false
  become: true
  roles:
    - role: demo_config
```

A minimal inventory for parseability checks:

```yaml
# inventories/ci.yml
---
all:
  children:
    appservers:
      hosts:
        ci-placeholder:
          ansible_host: 192.0.2.10
```

The address `192.0.2.10` belongs to the documentation range. It **does not need to be reachable** to run syntax checks in the example, and it is not a target for running integration tests.

## 5. Lint Job: Catching Convention Violations Early

`ansible-lint` analyzes playbooks, tasks, roles, and related YAML files against configured Ansible rules. It can perform additional syntax checks when needed; that does not diminish the value of a standalone syntax job: separating jobs keeps results, test scope, and failure ownership clear.

Example run from the project root:

```bash
# Configure the toolchain first, then lint the target components.
ansible-lint playbooks/site.yml roles/demo_config
```

Issues lint can detect depending on version and ruleset:

- Using short module names like `file` instead of `ansible.builtin.file` when FQCN rules are enabled.
- Tasks missing clear names, or names violating the team's naming convention.
- Using `ansible.builtin.command`/`shell` without proper change conditions.
- Error-prone YAML practices like unquoted special values.
- Role structures or variable declarations not matching the project ruleset.

**Lint does not prove target hosts satisfy the desired state.** A role can pass all lint checks and still fail due to missing packages, filesystem permissions, or other services.

### Distinguishing `yamllint` and `ansible-lint`

`yamllint` primarily checks YAML formatting and structure. `ansible-lint` understands Ansible concepts like tasks, modules, roles, module names, and Ansible-specific rules. Both can be used if an organization needs standalone YAML rules. Avoid putting identical checks across multiple jobs just to inflate gate counts, as failures then make it harder to pinpoint the real issue.

Lint conventions should be versioned alongside the project when custom configuration is needed. Never disable an entire rule group just to silence one warning; if an exception is needed, document the reason and scope it strictly.

## 6. Syntax Job: Ansible Must Be Able to Parse the Playbook

`ansible-playbook --syntax-check` instructs Ansible to parse the playbook without executing deployment actions on managed hosts. It helps detect errors like malformed YAML, non-existent role or module references, and certain import or parse-time configuration errors.

```bash
# Run from the project root directory.
ansible-playbook \
  -i inventories/ci.yml \
  playbooks/site.yml \
  --syntax-check
```

Key characteristics to understand:

1. No connection to `192.0.2.10` is needed in the example when running syntax checks alone.
2. If the playbook uses modules from `community.general`, `ansible.windows`, or another collection, the corresponding collection must exist **in the job's execution environment** for Ansible to resolve module names.
3. If the playbook loads dynamic inventories, special plugins, or lookup variables during parsing, syntax check may still require corresponding configuration and access permissions. Therefore, design appropriate fixtures or test inventories.
4. Syntax check does not verify rendered template contents after module execution, does not verify permissions on real hosts, and does not guarantee SSH/WinRM connections will succeed.
5. Dynamically loaded `include_tasks` may only expose certain errors at runtime when execution takes that branch; use Molecule/integration to complement it.

Never replace `--syntax-check` with a generic YAML parser: valid YAML can still be invalid under Ansible's schema and semantics.

## 7. Molecule Job: Testing Roles in an Isolated Environment

**Molecule** supports role testing scenarios, typically including environment creation, converge (applying the role), idempotency checking, and verify (confirming final state). The environment can be a Docker container, VM, or another driver/platform depending on installed plugins and versions.

In the example, we use Docker to test **files and templates**, without systemd or installing services. The Docker engine/daemon and permission to run containers must be available on the runner. The Docker driver is provided via a plugin/dependency compatible with Molecule; do not assume installing `molecule` alone includes the Docker driver.

### 7.1. Scenario Declaration

```yaml
# roles/demo_config/molecule/default/molecule.yml
---
driver:
  name: docker
platforms:
  - name: instance
    image: python:3.12-slim
    pre_build_image: true
provisioner:
  name: ansible
verifier:
  name: ansible
```

This file illustrates a scenario using a prebuilt Python image so Ansible modules have an interpreter. In real projects, pin images by digest or use an approved test image; the `python:3.12-slim` tag may point to updated images over time. Depending on the Molecule and Docker driver versions, add platform/image options suitable for the runtime environment.

### 7.2. Converge: Applying the Role

```yaml
# roles/demo_config/molecule/default/converge.yml
---
- name: Converge demo_config role
  hosts: all
  gather_facts: false
  roles:
    - role: demo_config
```

The example container runs as root so the role can create `/etc/demo-app`. If using a non-root image, adjust permissions or configure privilege escalation. Converge demonstrates that **the role applies without error**, without verifying output content on its own.

### 7.3. Verify: Checking Meaningful Results

```yaml
# roles/demo_config/molecule/default/verify.yml
---
- name: Verify demo_config output
  hosts: all
  gather_facts: false
  tasks:
    - name: Read rendered configuration
      ansible.builtin.slurp:
        src: /etc/demo-app/app.conf
      register: rendered_config

    - name: Verify content from role defaults
      ansible.builtin.assert:
        that:
          - "'managed_by=ansible' in (rendered_config.content | b64decode)"
          - "'port=8080' in (rendered_config.content | b64decode)"
        fail_msg: The rendered configuration does not match the expected state
```

This is an **external state check outside the role**: it reads the file in the target environment and verifies rendered content, unlike merely checking that a task exists in source code. If you add a parameter to change the port, also add a case overriding `demo_app_port` and verify the corresponding output.

### 7.4. Running Molecule

```bash
# Run inside roles/demo_config.
molecule test -s default
```

Molecule phases may include dependency, syntax, create, prepare, converge, idempotence, verify, cleanup, and destroy; **the exact sequence depends on the installed version and configured `test_sequence`**. Inspect output to confirm idempotence actually executed in the current scenario rather than inferring it solely from a `molecule test` success message.

When testing individual steps during development, you can run:

```bash
molecule create -s default
molecule converge -s default
molecule verify -s default
molecule destroy -s default
```

These commands must match the CLI/driver of your installed version; if the process halts partway through, inspect and clean up test resources according to procedure. For idempotency checks, use the supported idempotence phase/test sequence of your Molecule version and observe `changed` on the repeat run. Do not write an `assert: changed == 0` check relying on output masked by `changed_when: false` to fake a pass.

### 7.5. Limitations of Molecule

- Docker containers generally do not behave identically to full VMs: systemd, kernel features, networking, privileges, and reboots can differ from production machines.
- An image having Python does not mean it has Nginx, systemd, Azure CLI, Docker daemon, or SDKs required by complex roles.
- Molecule catches role bugs, but does not inherently test production inventories, internal certificates, network routes, or real cloud RBAC.
- If tests depend on the Internet and unpinned image tags change over time, identical source code may produce different results; lock toolchains, images, and dependencies.

For roles managing real services, use test VMs or containers designed with proper init support. Never alter production roles to skip essential tasks just to make container tests pass.

## 8. Integration Testing: Using Real Staging Inventory and Permissions

Molecule answers whether a role works in a constructed test environment. **Integration** must test the role in a realistic deployment context: valid inventory, SSH/WinRM, `become`, network paths, collections/SDKs, OS dependencies, and interoperability with other roles or services.

For example, staging has two managed Linux VMs:

```yaml
# inventories/staging/hosts.yml
---
all:
  children:
    appservers:
      hosts:
        stage-app01.example.test:
          ansible_host: 192.0.2.21
        stage-app02.example.test:
          ansible_host: 192.0.2.22
      vars:
        ansible_user: ansible_deploy
```

Hostnames/addresses in the example are placeholders for a learning environment; replace them with real staging hosts and authorized SSH identities. The `ansible_deploy` user must have privilege escalation permissions via `become` approved by the organization. Never place sample private keys or passwords directly in inventory files.

### 8.1. Integration Playbook with Outcome Verification

```yaml
# tests/integration.yml
---
- name: Deploy and verify role on staging hosts
  hosts: appservers
  gather_facts: false
  become: true
  serial: 1
  roles:
    - role: demo_config
  post_tasks:
    - name: Read application configuration on staging
      ansible.builtin.slurp:
        src: /etc/demo-app/app.conf
      register: staging_config

    - name: Check rendered configuration on real hosts
      ansible.builtin.assert:
        that:
          - "'managed_by=ansible' in (staging_config.content | b64decode)"
          - "'port=8080' in (staging_config.content | b64decode)"
        fail_msg: Staging configuration is incorrect
```

Integration uses the same role as Molecule, but runs **on staging VMs using real protocols and credentials**. `serial: 1` verifies one machine at a time, making it easy to stop if a host encounters issues; this is only a blast-radius limit, not a substitute for application health checks.

```bash
# Run in an environment permitted to connect to staging.
ansible-playbook \
  -i inventories/staging/hosts.yml \
  tests/integration.yml

# Re-run to observe changes and test idempotency on staging.
ansible-playbook \
  -i inventories/staging/hosts.yml \
  tests/integration.yml
```

These two commands assume the control node/runner has been granted the SSH identity, trusts host keys, and has `become` privileges. In real systems, configure timeouts, concurrency levels, rollback plans, and proper application health checks. If the application calls databases, registries, or cloud APIs, integration tests must also verify those dependent services. **Checking that a file exists does not prove the service is ready to serve traffic.**

### 8.2. Reasonable Scope for Integration Testing

Integration tests should include a set of **end-state assertions**, rather than just running the playbook and checking exit codes. Depending on the application, verify:

- Configuration files are rendered accurately from `group_vars`/role defaults/Jinja2 and have proper read permissions.
- Services are `started`, listening ports or health endpoints return expected status.
- Packages, collections, or runtimes match selected versions.
- Ansible Vault decrypts required variables properly without printing secrets to stdout.
- Cloud/Kubernetes resources are created or updated properly and can be queried back.
- A second run produces no unexpected changes.

Run only assertions relevant to the role's requirements. A test making an HTTP request to an endpoint unreachable from the runner causes false failures; distinguish where checks execute: control node, delegated host, or the application on managed hosts.

## 9. Preparing the CI Environment and Tool Versions

The jobs in this lesson use the following tools:

```text
# ci/requirements.txt -- illustrative list for the lab
ansible-core
ansible-lint
molecule
molecule-plugins[docker]
```

This list illustrates dependencies and **has not pinned versions**. For operational pipelines, replace it with a lockfile or constraints with versions tested together for compatibility, including Python, `ansible-core`, `ansible-lint`, Molecule, Docker plugins, and required SDKs. If the role uses modules from collections beyond `ansible.builtin`, add `requirements.yml` and install with:

```bash
python -m pip install -r ci/requirements.txt
ansible-galaxy collection install -r requirements.yml
```

Only run `ansible-galaxy ... -r requirements.yml` when the project actually has that file. The `demo_config` role in the example uses only `ansible.builtin`, so **there is no need to create an empty `requirements.yml`**.

### Separating Execution Environments

| Job | Minimum Components | Needs Secrets? | Needs Staging Connectivity? |
|---|---|---|---|
| Lint | Python, `ansible-lint`, dependent libraries | Normally no | No |
| Syntax | `ansible-core`, collections/plugins to parse playbook | Normally no, if using static fixtures/inventories | No |
| Molecule | `molecule`, driver, platform such as Docker, Ansible | Only if lab truly needs them; avoid production secrets | No |
| Integration | Ansible runtime, staging inventory, network, SSH/WinRM, `become` privileges | May need staging credentials and Vault | Yes |

Separating environments keeps secrets out of PRs: Molecule jobs on unapproved sources run in isolated environments; integration runs only on sufficiently trusted code and runners. If a container runs with privileges capable of controlling the Docker daemon, treat that runner as a privileged resource and restrict untrusted code allowed to execute on it.

## 10. GitHub Actions Example with Four Independent Jobs

The workflow below illustrates how this applies in a real project:

- `lint`, `syntax`, and `molecule` run independently on pull requests, pushes to `main`, or manual dispatch.
- `integration` is only considered on `workflow_dispatch`, must wait for **all three preceding jobs to pass**, and uses the `staging` environment to allow approvals.
- The integration job runs on an organization-controlled runner with network access to staging; private keys and trusted host keys are provided via GitHub environment secrets.

```yaml
# .github/workflows/ansible-quality.yml
name: Ansible quality gates

on:
  pull_request:
  push:
    branches: [main]
  workflow_dispatch:

permissions:
  contents: read

jobs:
  lint:
    name: Lint
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Prepare Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install Ansible test tools
        run: python -m pip install -r ci/requirements.txt

      - name: Run ansible-lint
        run: ansible-lint playbooks/site.yml roles/demo_config

  syntax:
    name: Syntax
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Prepare Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install Ansible test tools
        run: python -m pip install -r ci/requirements.txt

      - name: Parse playbook
        run: |
          ansible-playbook \
            -i inventories/ci.yml \
            playbooks/site.yml \
            --syntax-check

  molecule:
    name: Molecule
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Prepare Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install Ansible and Molecule Docker driver
        run: python -m pip install -r ci/requirements.txt

      - name: Test demo_config role
        working-directory: roles/demo_config
        run: molecule test -s default

  integration:
    name: Staging integration
    if: github.event_name == 'workflow_dispatch'
    needs: [lint, syntax, molecule]
    environment: staging
    runs-on: [self-hosted, linux, staging]
    timeout-minutes: 45
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Prepare Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install Ansible test tools
        run: python -m pip install -r ci/requirements.txt

      - name: Apply and verify staging hosts
        shell: bash
        env:
          STAGING_SSH_KEY: ${{ secrets.STAGING_SSH_KEY }}
          STAGING_KNOWN_HOSTS: ${{ secrets.STAGING_KNOWN_HOSTS }}
        run: |
          set -euo pipefail
          test -n "$STAGING_SSH_KEY"
          test -n "$STAGING_KNOWN_HOSTS"
          umask 077
          private_dir="$(mktemp -d)"
          trap 'rm -rf "$private_dir"' EXIT
          printf '%s\n' "$STAGING_SSH_KEY" > "$private_dir/id_ed25519"
          printf '%s\n' "$STAGING_KNOWN_HOSTS" > "$private_dir/known_hosts"

          export ANSIBLE_PRIVATE_KEY_FILE="$private_dir/id_ed25519"
          export ANSIBLE_HOST_KEY_CHECKING=True
          export ANSIBLE_SSH_COMMON_ARGS="-o UserKnownHostsFile=$private_dir/known_hosts -o StrictHostKeyChecking=yes"

          ansible-playbook \
            -i inventories/staging/hosts.yml \
            tests/integration.yml
```

### 10.1. Prerequisites That Must Be Prepared

This workflow is only a **template**. To run it, the organization must have:

1. The example files from Section 4, Molecule from Section 7, and inventory/playbooks from Section 8.
2. `ci/requirements.txt` with pinned tool versions; if non-builtin collections are used, a step installing the exact collection versions.
3. A working Docker daemon on the Molecule runner with permission to pull approved images.
4. A runner labeled `self-hosted`, `linux`, `staging` with network access to staging and protected from untrusted code.
5. The `staging` environment configured with protection rules, approvers, branch restrictions, and corresponding secrets.
6. `STAGING_SSH_KEY` containing the private key of an appropriately scoped staging account, and `STAGING_KNOWN_HOSTS` containing host keys verified through trusted admin channels—**never blindly trusting keys via unauthenticated `ssh-keyscan` inside the job**.
7. The staging account possessing the `become` permissions required by the playbook. If an escalation password is needed, integrate a protected credential rather than printing it in commands.

In the integration step, `mktemp`, `umask 077`, and `trap` limit the private key's lifetime in the job shell. They do not guarantee physical disk wiping; on shared or persistent runners, enforce isolation, workspace cleanup, and credential management policies. Where supported by the organization, short-lived credentials via Controller or an SSH identity service may be preferable.

**Do not treat `workflow_dispatch` itself as a security barrier.** Anyone permitted to trigger the workflow can select refs/branches depending on configuration; protect the environment, restrict deployable branches, and review permissions for editing workflows. Never allow pull requests from forks to access staging secrets or internal runners.

### 10.2. Relationships Between Jobs

`needs: [lint, syntax, molecule]` ensures integration can only run after all three dependent jobs succeed. If lint or Molecule fails, integration never starts. With independent upstream jobs, developers receive fast lint/syntax feedback while Molecule is still provisioning test environments.

Splitting jobs also enables **branch protection** requiring `Lint`, `Syntax`, and `Molecule` status checks before merging. Choose stable check names in repository settings. Because the integration job is conditional for manual runs, avoid listing an always-`skipped` job as a required check for every pull request if it blocks merges.

In large projects with multiple roles, use a matrix to run Molecule per role/scenario or use reusable workflows. However, parallel jobs sharing a staging DB, registry, or cloud resource can collide; allocate separate namespaces/resources or control concurrency.

## 11. Secrets, Ansible Vault, and Access Controls per Stage

Splitting jobs only provides security value when **each job receives strictly the permissions it needs**. Lint, syntax, and pure container Molecule scenarios rarely need production passwords. If they only need required variables to parse, supply non-sensitive dummy values in fixtures instead of real secrets.

| Data Type | Lint/Syntax | Molecule | Staging Integration |
|---|---|---|---|
| Inventory | Fixtures or static files with no real hosts | Molecule-generated inventory | Managed staging inventory |
| SSH/WinRM Credentials | Not needed | Lab credentials only if driver requires | Least-privilege staging credentials |
| Ansible Vault password | Usually not needed; fixtures only if forced | Dedicated lab secret only | Staging Vault credential granted to approved jobs |
| Cloud/API tokens | Not needed | Mock/fake tokens or sandbox resources | Staging tokens or workload identity, tightly scoped |
| Production deploy info | Not needed | Not needed | Only provided in separate approved production workflows |

### Supplying Vault Passwords to Integration When Truly Needed

If the staging playbook references an Ansible Vault-encrypted file, supply the **protected Vault password** to the job step just like a private key. Inside a shell step granted secrets, create a temporary file with restricted permissions and pass its path:

```bash
# Assumes STAGING_VAULT_PASSWORD is injected into the environment by the CI secret store.
set -euo pipefail
test -n "$STAGING_VAULT_PASSWORD"
umask 077
vault_tmp_dir="$(mktemp -d)"
trap 'rm -rf "$vault_tmp_dir"' EXIT
printf '%s\n' "$STAGING_VAULT_PASSWORD" > "$vault_tmp_dir/vault-pass"

ansible-playbook \
  -i inventories/staging/hosts.yml \
  tests/integration.yml \
  --vault-id "staging@$vault_tmp_dir/vault-pass"
```

This snippet illustrates **how to supply a Vault password**, not a replacement for the SSH private key handling in the earlier workflow. If both are needed, place them in **the same secure shell step** or use standard credential injection from your CI platform/Controller. The Vault ID name must match the encrypted file. Never pass passwords via `--extra-vars` in plaintext or commit them to the repository.

If using Automation Controller/AWX, offload integration steps to a Job Template with its corresponding inventory, Execution Environment, Machine Credential, and Vault Credential; the CI workflow simply triggers the approved job via organizational mechanisms. Permission to **run** a Job Template grants indirect use of its credentials even without viewing plaintext values, so RBAC must still be enforced.

### Job Logs and Artifacts

- Keep `no_log: true` on tasks handling tokens, passwords, or sensitive template contents.
- Never enable `--diff` unconditionally on playbooks containing secrets; decrypted config files can appear in diffs if tasks are unprotected.
- Never upload workspaces containing private keys, Vault password files, or verbose logs with secret variables as CI artifacts.
- Output only information useful to reviewers: job status, changed task counts, failed test names, and sanitized logs.
- Do not rely solely on CI “secret masking”: transforming/encoding a value or printing output from another API can bypass log redaction.

## 12. Reading Failures and Knowing Which Step to Fix

| Failed Job | Common Symptoms | What to Check First |
|---|---|---|
| Lint | `fqcn`, naming, YAML style, or team rule violations | Reported file and rule; fix source or document a specific exception |
| Syntax | Role/module not found, invalid YAML, unloadable import | `ansible-core`, collections, paths, inventory fixtures, and error location |
| Molecule Create | Docker daemon, image, or driver errors | Runner permissions, Docker plugin, image tag/digest, pull network |
| Molecule Converge | Role errors while applying to instance | Modules, permissions inside container, packages, and prerequisites |
| Molecule Idempotence | Second run still reports `changed` tasks | Tasks using shell/command, templates with dynamic data, handlers, and change logic |
| Molecule Verify | Tasks ran but assertions mismatch | Actual state inside instance, default variables, and test expectations |
| Integration Connect | `UNREACHABLE`, SSH/WinRM error, host key, DNS | Network from runner, inventory, keys, known hosts, authentication |
| Integration Become | `sudo` denied or insufficient privileges | Staging account permissions and privilege escalation configuration |
| Integration Behavior | Service not running, HTTP health failed, API 403 | Dependencies, config, network services, credentials/RBAC, and final state |
| Fails in CI only, passes locally | Different runtime, image, Python, paths, or environment | Compare toolchain versions, collection paths, user, and CI environment |

Investigate at the **first layer where the real failure occurs**. If Molecule fails because the Docker daemon is down, editing the role won't help; if syntax passes but integration fails SSH, adding YAML lint rules won't fix it. Avoid disabling a job just because it is flaky: identify sources of nondeterminism such as `latest` images, unpinned packages, unstable APIs, or shared staging resources.

### Pipeline Feedback Quality

A useful pipeline should:

1. Report job failures clearly and preserve non-zero exit codes so protective gates work.
2. Grant only the minimum permissions needed for the job.
3. Enforce timeouts and bounded retries when depending on networks/registries.
4. Use the same verified toolchain across laptops and CI, or explicitly document differences.
5. Retain enough output for debugging without leaking credentials.
6. Halt promotion when integration fails, rather than using `continue-on-error` on a mandatory safeguard test.

Do not equate a **green pipeline** with a **release ready for every system**: test coverage depends on the chosen scenarios, inventories, and application conditions.

## 13. Common Mistakes When Splitting Pipelines

### 13.1. Using Syntax Check Instead of Molecule

A playbook that parses successfully does not guarantee modules execute properly. For instance, `ansible.builtin.template` referencing an undefined variable might only fail when the role runs along a specific branch. Molecule exercises the role and inspects generated files.

### 13.2. Running Molecule Without Meaningful Verification

If a role throws no errors, `converge` may pass even when the configuration does not match application expectations. A `verify.yml` that reads files, queries services, or hits health endpoints provides independent evidence. Never write tests that simply re-evaluate the exact same expression used in source code, as both can share the same bug.

### 13.3. Using Molecule Docker to Prove Production Compatibility

A container without systemd, SELinux policies, or dependent services behaves differently from production VMs. Molecule excels at verifying role logic and states within the chosen environment; integration on staging validates real dependencies.

### 13.4. Using Production Credentials Across Every Job

Static checks and lab scenarios do not require production privileges. Granting production secrets to every pull request raises risk significantly and makes it harder to separate environment errors from code bugs. Isolate inventories/credentials per layer and require approval for impactful jobs.

### 13.5. Faking Idempotence by Hiding Change Status

Adding `changed_when: false` to a task that actually modifies configuration just to pass Molecule idempotence masks the real issue. Use state-aware modules, check contents before writing, or declare `creates`/`removes` where supported. For operations that inherently change every run, document why and design separate scenarios rather than claiming the whole role is idempotent.

### 13.6. Running Parallel Integration Jobs Against the Same Staging

Two jobs modifying the same service or database simultaneously cause random test failures. If parallelism is needed, use isolated namespaces or ephemeral per-job environments. When sharing a staging server pool, restrict concurrency and control promotion order.

### 13.7. Forgetting the Limits of `--check`

`ansible-playbook --check` helps preview many changes, but modules may only partially support it—especially tasks involving shell commands, external APIs, or resources that do not yet exist. You can add a dry-run job if useful, but it **does not replace Molecule or integration**, and module check-mode limitations must be understood.

## 14. Self-Check Exercises

### Exercise A — Playbook Passes Lint but Fails Syntax

**Prompt:** CI reports `Lint: pass`, `Syntax: failed` because `community.general.ufw` cannot be found. Where do you fix this?

**Hint:** Check whether the collection is declared and installed at the right version inside the syntax job environment; check FQCN and `requirements.yml`. Passing lint does not prove the module exists in the syntax runtime.

### Exercise B — Molecule Converge Passes but Verify Fails

**Prompt:** A `win_template` or `template` task runs without error, but `verify` expects port 8080 and finds 9090. What does this indicate?

**Hint:** The role executed, but the outcome differs from expectations. Inspect variable overrides, defaults, scenario inventory, and template sources. Only change test expectations if the new value is an approved requirement.

### Exercise C — Molecule Reports Non-Idempotence

**Prompt:** A `command: date > /tmp/build-time` task reports `changed` on both converge runs. How do you handle this?

**Hint:** Determine whether the task truly needs to update the file on every run. If it should write once, use an appropriate state module or valid guard; if changing data is intentional, do not treat that task as idempotent and isolate its check conditions appropriately.

### Exercise D — Pull Request Requests Staging Integration Testing

**Prompt:** A contributor submits a PR from a fork. Lint/syntax/Molecule pass, and they ask for the job to automatically fetch the staging SSH key to run integration. Should it be granted?

**Hint:** Never grant staging credentials to untrusted code. Enforce review/approval steps and branch/environment rules before running jobs with infrastructure access; PRs can instead be tested in containers or ephemeral environments without sensitive secrets.

### Exercise E — Role of `needs`

**Prompt:** The integration job starts while Molecule is still running, modifying staging before role errors are caught. How do you fix the orchestration?

**Hint:** Set `needs: [lint, syntax, molecule]` on integration and ensure upstream jobs fail the pipeline properly. The integration job must only run after check gates succeed.

### Exercise F — Passes Locally, Fails in CI

**Prompt:** `molecule test` succeeds on a laptop, but the GitHub Actions job cannot find the Docker driver. What do you investigate?

**Hint:** Compare Molecule and `molecule-plugins[docker]` versions in the Python environment, Docker daemon status, and scenario configuration. Pin dependencies rather than relying on packages preinstalled on a personal machine.

### Exercise G — Integration Passes but Application Still Fails

**Prompt:** Ansible reports all tasks `ok` and the config file is correct, yet the application API returns `503`. What tests should be added?

**Hint:** Add application health checks, database dependencies, network routes, or service start checks with appropriate timeouts to integration. File verification is only one part of the final state.

## 15. Checklist for Implementing Four Test Layers in CI/CD

- [ ] Lint has a clear scope, managed ruleset, and jobs fail on mandatory violations.
- [ ] Syntax checks the right entrypoint playbooks, resolves roles/collections, and uses appropriate inventory fixtures.
- [ ] Molecule has proper drivers/platforms, `converge`, `verify`, and meaningful idempotency checks.
- [ ] Integration executes on staging/ephemeral environments with production-like connectivity, credentials, and dependencies.
- [ ] Assertions verify the **final state**, not merely Ansible exit codes.
- [ ] Static/lab jobs are never granted production credentials.
- [ ] Integration jobs are protected via `needs`, approvals, branch policies, and trusted runner restrictions.
- [ ] Toolchains, collections, Python dependencies, and test images are properly version-pinned.
- [ ] CI logs, artifacts, and `--diff` do not expose secrets; Ansible Vault decryption keys come from secure sources.
- [ ] Jobs enforce timeouts, handle staging contention, and classify failures by layer.
- [ ] Post-integration procedures define who approves production, batch rollout steps, and rollback when needed.

## 16. References

- [Ansible — `ansible-playbook` CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-playbook.html): `--syntax-check`, `--check`, and `--diff` syntax.
- [Ansible Lint documentation](https://ansible.readthedocs.io/projects/lint/): Ansible code quality rules and configuration.
- [Molecule documentation](https://ansible.readthedocs.io/projects/molecule/): scenarios, drivers, converge, verify, and test lifecycle.
- [Ansible — Playbook best practices](https://docs.ansible.com/projects/ansible/latest/tips_tricks/ansible_tips_tricks.html): structural and operational recommendations.
- [GitHub Actions — Workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax): jobs, `needs`, `if`, environments, and runners.
- [GitHub Actions — Secrets](https://docs.github.com/en/actions/security-for-github-actions/security-guides/using-secrets-in-github-actions): providing and managing workflow secrets.

Molecule, Docker plugin, and Ansible documentation may change across versions. When implementing, cross-check CLI flags, drivers, and Python dependencies against the exact versions installed in CI.

**Conclusion:** A reliable Ansible pipeline divides work into **lint to enforce code standards**, **syntax to confirm Ansible can parse it**, **Molecule to test role behavior in isolation**, and **integration to verify connectivity and application state in a realistic environment**. Connecting jobs via dependency gates, scoping permissions per stage, and verifying end states catch errors early, reduce secret exposure, and ensure consistent multi-host configuration rollout.
