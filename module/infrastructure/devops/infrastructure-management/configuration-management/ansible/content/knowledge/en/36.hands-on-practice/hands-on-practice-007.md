# Testing Roles with Molecule and Integrating into CI

An Ansible role can pass YAML and syntax checks and still deploy broken state: overly broad file permissions, misrendered Jinja2 values, misfired handlers, or a task reporting changed on every run. When a role runs across dozens or hundreds of hosts, such defects cause real disruption. You need to test **actual behavior** in an ephemeral environment before promoting changes to staging and production.

**Molecule** tests Ansible roles and collections through **scenarios**. A scenario creates a test instance, applies the role (*converge*), checks repeatability (*idempotence*), verifies post-run state (*verify*), and cleans up the instance. Integrating Molecule into CI gives pull requests automated evidence of role correctness.

This lesson belongs to the **Hands-on Practice** chapter of module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**. It draws on inventory, connections, playbooks, modules, Jinja2, roles, collections, Vault, pre-change checks, and multi-host rollout practices.

**Learning outcome:** you will build a sample role managing a config file, design a Molecule scenario with the Docker driver, write Ansible-based verification, catch idempotence bugs, and construct an isolated CI workflow with zero access to production.

> **Scope:** The example uses a test container managing only files, requiring no systemd, privileged mode, or real credentials. Molecule CLI flags and driver plugins can evolve across versions; pin a tested toolchain and cross-check CLI help in your projects.

## 1. Molecule's Role in the Testing Pipeline

Each verification layer addresses a distinct class of risk:

| Verification Layer | Purpose | What It Does Not Prove Alone |
| --- | --- | --- |
| **yamllint** | Checks YAML syntax and style | Role produces valid configuration |
| **ansible-lint** | Catches many Ansible anti-patterns | Tasks succeed on target OS |
| **--syntax-check** | Parses playbooks, checks structure and basic module resolution | Actual files/configs change properly |
| **Molecule converge** | Runs role on test instance | File content meets contract |
| **Molecule idempotence** | Catches redundant changes on re-run | Role converges to valid business state |
| **Molecule verify** | Reads post-deploy state and asserts independent conditions | Test environment matches all production traits |
| **Staging/canary** | Validates app, OS, network, and live integration | Eliminates every possible runtime risk |

A solid pipeline never treats **converge PASS** or **exit code 0** as final proof. Results must also pass owner, mode, content, health, and idempotence checks matching the role's scope.

## 2. Core Concepts

| Component | Explanation | Example |
| --- | --- | --- |
| **Scenario** | Config and playbooks for one test suite | **molecule/default/** |
| **Driver** | Creates, controls, and destroys test instances | Docker, Podman, delegated/default depending on plugin |
| **Platform** | Defines target instance/OS/image | Python container |
| **Provisioner** | Tool applying the role onto the platform | Ansible |
| **Verifier** | Tool verifying post-deploy state | Ansible using stat/assert |
| **Create** | Provisions the instance | Starts container |
| **Converge** | Executes the role | Creates config file |
| **Idempotence** | Re-runs role and checks changed count | Zero changes when inputs unchanged |
| **Verify** | Compares actual state against requirements | Mode, content, owner |
| **Destroy** | Cleans up test instance | Removes test container |

General lifecycle:

~~~mermaid
flowchart TD
    A[Pin source commit and dependencies] --> B[Lint and syntax]
    B --> C[Create test instance]
    C --> D[Converge role]
    D --> E{Converge passes?}
    E -- No --> F[Collect filtered error logs]
    E -- Yes --> G[Re-run to test idempotence]
    G --> H{No extra changes?}
    H -- No --> F
    H -- Yes --> I[Verify state]
    I --> J{Meets requirements?}
    J -- No --> F
    J -- Yes --> K[Record PASS result]
    F --> L[Destroy / cleanup]
    K --> L
~~~

This lesson uses the **Ansible verifier**, meaning verification checks are themselves a playbook. Other test frameworks can be used when warranted, without adding needless dependencies for a small role.

### Driver and Privilege Boundaries

The Docker daemon typically holds broad privileges over the Docker host. Consequently, PR Molecule jobs must run on **isolated runners**, never use a production Docker socket, and never mount secret directories into test containers. Roles testing only file operations need no **privileged: true**.

If a role manages the kernel, firewall, systemd, or network stack, a minimal Python container cannot represent it accurately. Choose a VM or suitable integration environment rather than granting broad Docker privileges carelessly.

## 3. Hands-On Exercise: Contract for the `app_config` Role

Build role **app_config** to manage a synthetic configuration file. Output contract:

| Item | Value |
| --- | --- |
| Directory | **/etc/example-molecule** |
| File | **/etc/example-molecule/app.conf** |
| Owner and group | **root:root** inside test container |
| Directory mode | **0755** |
| File mode | **0644**, because data is non-sensitive |
| Required content | **name=demo-app**, **port=8080**, **environment=lab** |
| Second run | Reports zero changes when inputs stay constant |
| Secrets | None |
| Scope | Strictly a Molecule-managed test container |

**Never use mode 0644 for files containing passwords or private keys.** When applications use real secrets, design dedicated owner/group/mode, use Vault/secret managers, and verify zero leaks.

Project structure:

~~~text
ansible-project/
├── .github/
│   └── workflows/
│       └── molecule-role.yml
├── requirements-molecule.in
├── requirements-molecule.lock
└── roles/
    └── app_config/
        ├── defaults/
        │   └── main.yml
        ├── tasks/
        │   └── main.yml
        ├── templates/
        │   └── app.conf.j2
        └── molecule/
            └── default/
                ├── molecule.yml
                ├── converge.yml
                └── verify.yml
~~~

These paths describe a **practice layout** for learners to build in their own project. Authoring this lesson does not require creating or running those files inside the curriculum workspace.

## 4. Prepare Tools and Versions

You need Python, Ansible, Molecule, the Docker driver plugin, and access to a Docker daemon. On Linux/macOS:

~~~bash
python3 -m venv .venv
. .venv/bin/activate

python --version
docker version
~~~

**requirements-molecule.in** lists top-level requirements:

~~~text
ansible-core
molecule
molecule-plugins[docker]
ansible-lint
yamllint
~~~

This **.in** file is unpinned. In an isolated lab, you can use it to explore the tooling:

~~~bash
python -m pip install -r requirements-molecule.in

ansible-playbook --version
molecule --version
ansible-lint --version
yamllint --version
~~~

**CI should never install floating latest packages uncontrollably on every run.** Use a resolved, reviewed, and tested **requirements-molecule.lock** or an Execution Environment/runner image pinned by immutable digest. If using extra collections/SDKs, pin them against the `ansible-core` compatibility matrix.

Some Docker driver versions require extra dependencies such as the Docker SDK and Ansible connection plugin. When hitting missing library or driver errors, check your pinned versions, driver metadata, and **ansible-doc** rather than installing random packages on the runner.

## 5. Declare Role Defaults

**roles/app_config/defaults/main.yml**:

~~~yaml
---
app_config_name: demo-app
app_config_port: 8080
app_config_environment: lab
app_config_dir: /etc/example-molecule
~~~

The role accepts variables from Ansible inventory/playbooks while defaults supply safe lab values. Tests must not rely on production secrets or hostvars. If a scenario overrides variables, update expected verification criteria accordingly.

## 6. Write Role Tasks

**roles/app_config/tasks/main.yml**:

~~~yaml
---
- name: Validate app_config inputs
  ansible.builtin.assert:
    that:
      - app_config_name is string
      - app_config_name is match('^[a-z][a-z0-9-]*$')
      - app_config_port is integer
      - app_config_port >= 1
      - app_config_port <= 65535
      - app_config_environment in ['lab', 'staging', 'production']
      - app_config_dir == '/etc/example-molecule'
    fail_msg: Invalid input data for app_config.

- name: Create configuration directory
  ansible.builtin.file:
    path: "{{ app_config_dir }}"
    state: directory
    owner: root
    group: root
    mode: '0755'

- name: Render sample configuration
  ansible.builtin.template:
    src: app.conf.j2
    dest: "{{ app_config_dir }}/app.conf"
    owner: root
    group: root
    mode: '0644'
~~~

**Ansible `file`/`template`** follow a desired-state contract. Once directory and file match, subsequent runs normally report no changes. The role omits **become** because the test container runs as root; if changing user/container, re-evaluate permissions and test.

**mode** values are quoted strings, avoiding YAML numeric misinterpretation. The directory path is pinned for the lab to prevent tests from writing into unintended paths.

### Jinja2 Template

**roles/app_config/templates/app.conf.j2**:

~~~jinja2
# Managed by Ansible. Non-secret training data.
[app]
name={{ app_config_name }}
port={{ app_config_port }}
environment={{ app_config_environment }}
~~~

The template intentionally **omits timestamps, random IDs, or non-deterministic lookups**. With unchanged inputs, rendered files remain identical. For real applications, add syntax validation before replacing files, manage handlers, and verify services post-deploy.

## 7. Define the Molecule Scenario

**roles/app_config/molecule/default/molecule.yml**:

~~~yaml
---
driver:
  name: docker

platforms:
  - name: app-config-instance
    image: docker.io/library/python:3.12-slim
    pre_build_image: true
    command: sleep infinity

provisioner:
  name: ansible

verifier:
  name: ansible

scenario:
  test_sequence:
    - dependency
    - destroy
    - syntax
    - create
    - converge
    - idempotence
    - verify
    - destroy
~~~

**Explanation:**

- **driver: docker** uses the driver from **molecule-plugins[docker]**.
- **image** is a Python image suitable for a file-only role needing no systemd.
- **pre_build_image: true** uses the pre-built image directly without asking Molecule to build a custom Dockerfile.
- **command: sleep infinity** keeps the instance alive so Ansible can run tasks.
- **provisioner/verifier: ansible** uses Ansible playbooks for deployment and verification.
- **test_sequence** explicitly lists the required gates, including idempotence, verify, and destroy.

The **python:3.12-slim** tag is unpinned by digest, fine for illustration yet insufficient for long-term reproducible CI. In formal CI, pin an approved digest and verify CPU architecture and Python compatibility with `ansible-core`.

Different Molecule releases vary in default sequences and driver capabilities. If your installed version rejects an action or option, consult **molecule --help** and version-matched documentation. **Never silently remove idempotence or verify** just to make tests pass.

### Why Avoid `privileged`?

The role modifies only files inside the container's own filesystem. It needs no kernel access, host Docker socket, privileged network namespace, or external mounts. Enabling privileged increases risk without adding test value for this role.

## 8. Converge Playbook

**roles/app_config/molecule/default/converge.yml**:

~~~yaml
---
- name: Apply role onto Molecule container
  hosts: all
  gather_facts: false

  roles:
    - role: app_config
~~~

The playbook runs the role against Molecule's generated inventory. If the role cannot be found, check project layout, roles path, role name, and Molecule logs. Never substitute **hosts: production** or put production SSH keys into scenarios.

**Converge PASS** means Ansible executed the role under test conditions. It **does not prove file contents are right**; for example, a template rendering the wrong port without syntax errors can still let converge succeed.

## 9. Verify Playbook: Checking Real State

**roles/app_config/molecule/default/verify.yml**:

~~~yaml
---
- name: Verify files created by app_config
  hosts: all
  gather_facts: false

  tasks:
    - name: Read directory metadata
      ansible.builtin.stat:
        path: /etc/example-molecule
        follow: false
      register: dir_state

    - name: Read file metadata
      ansible.builtin.stat:
        path: /etc/example-molecule/app.conf
        follow: false
        get_checksum: true
      register: file_state

    - name: Check owner, group, and mode
      ansible.builtin.assert:
        that:
          - dir_state.stat.exists
          - dir_state.stat.isdir
          - dir_state.stat.mode == '0755'
          - file_state.stat.exists
          - file_state.stat.isreg
          - file_state.stat.pw_name == 'root'
          - file_state.stat.gr_name == 'root'
          - file_state.stat.mode == '0644'
          - file_state.stat.size > 0
        fail_msg: File or directory violates policy.

    - name: Read small non-sensitive demo file contents
      ansible.builtin.slurp:
        src: /etc/example-molecule/app.conf
      register: file_data
      no_log: true

    - name: Verify configuration content
      ansible.builtin.assert:
        that:
          - "'[app]' in config_text"
          - "'name=demo-app' in config_text"
          - "'port=8080' in config_text"
          - "'environment=lab' in config_text"
        fail_msg: Rendered configuration does not match.
      vars:
        config_text: "{{ file_data.content | b64decode }}"
      no_log: true
~~~

**slurp** is used here because the demo file is small and non-sensitive. For production files holding secrets or large payloads, verify permissions, checksums, parsers, or service health without **returning plaintext to the runner**. **no_log** limits Ansible log output; it does not replace filesystem permissions.

Verify checks independent expected values: **demo-app/8080/lab**. Copying the same buggy formula from the role into verify would let both be wrong together while still passing tests. Therefore tests should assert actual state against the **business contract**, not just the role's internal variables.

## 10. Run Molecule Step by Step

From the role directory:

~~~bash
cd roles/app_config

molecule --version
molecule list -s default

# Create test container
molecule create -s default

# Apply role
molecule converge -s default

# Check re-run causes zero changes
molecule idempotence -s default

# Verify post-deploy state
molecule verify -s default

# Clean up test environment
molecule destroy -s default
~~~

To run the entire sequence:

~~~bash
molecule test -s default
~~~

**molecule test** follows the scenario's `test_sequence`. While learning or debugging, running steps individually lets you inspect resources before destroy; in CI, run the full sequence for clean results and container cleanup.

Interpreting failures:

| Failing Step | Primary Meaning | First Thing to Check |
| --- | --- | --- |
| **create** | Driver/daemon/image/container error | Docker daemon, socket permissions, image pull |
| **converge** | Role failed to apply | Variables, modules, Python, owner/path, task error |
| **idempotence** | Re-run produced unexpected `changed` | Template timestamps, commands, handlers |
| **verify** | Actual state incorrect | Content, permissions, owner, config |
| **destroy** | Leftover test resources | Container state, cleanup, runner permissions |

When running manually, ensure **destroy** runs after debugging. On self-hosted runners, configure periodic cleanup of stale containers in case jobs abort or lose power.

## 11. Reading Idempotence Properly

The goal is zero changes on the second run when state already matches:

~~~text
Run 1:
  directory  changed=true
  template   changed=true

Run 2:
  directory  changed=false
  template   changed=false
~~~

Common causes of idempotence failures:

- Templates containing **now()**, fresh UUIDs, or render timestamps.
- **command/shell** tasks always reporting `changed` even when nothing changed.
- Unpinned modules/packages drifting in version.
- Tasks writing files with non-deterministic item ordering.
- Handlers triggered by tasks reporting spurious changes.

**Do not "fix" this by slapping `changed_when: false` on every task.** That hides real mutations and blinds Molecule to drift. Prefer declarative modules, state comparisons, and accurate change conditions.

Custom modules or plugins can also report **changed=false** while writing changes. Hence, **idempotence PASS does not prove verify PASS**, nor does it prove absence of external side effects.

## 12. Distinguishing Syntax, Check Mode, and Idempotence

| Check | Question Answered | Limitation |
| --- | --- | --- |
| **--syntax-check** | Can the playbook parse? | Applies no real state |
| **--check** | Do modules predict changes without writing? | Not all modules support full simulation |
| **idempotence** | After apply, does a re-run change anything? | Does not guarantee semantically correct output |
| **verify** | Does post-apply result meet the contract? | Depends on assertion quality |

For example, if a role creates a directory and the next task reads a file inside it: **check mode** may fail on the read step because the creation task never actually wrote the directory. That is a simulation limit, not proof that real application will fail.

Molecule can also support check-mode checks depending on version/config, yet **do not equate it with idempotence**. When requiring a **--check** gate, execute against an appropriate instance/lab and verify tests cause no side effects.

## 13. Add Tests for Invalid Inputs and Drift

The default scenario tests only the **happy path**. Reliable roles also cover negative cases:

| Case | Data/Scenario | Expected Outcome |
| --- | --- | --- |
| Valid | port=8080, name=demo-app | Converge and verify PASS |
| Bad port | port=70000 | Assert FAILS before creating files |
| Bad type | port as string **"8080"** | FAILS when contract requires integer |
| Bad name | name contains disallowed characters | FAILS |
| Bad environment | environment=unknown | FAILS |
| Mode drift | File changed to 0666 in lab | Verify FAILS |
| Content drift | port changed to 9000 in file | Verify FAILS |
| Re-run with old inputs | State already valid | Idempotence PASSES |

Negative tests have **expected failures**: a deliberately failing assertion counts as PASS only when the test runner verifies the **exact expected failure condition**. Never drop an intentionally failing playbook directly into a required `test_sequence` without checking expected failure status.

### Test Drift Detection

After converge on the lab container, alter file permissions via a controlled test action and run verify. If verify still passes, your verification lacks a critical check. Then run converge to restore mode `0644` and re-check idempotence.

**Never alter permissions on production** or use real host volumes to reproduce failures. Everything occurs inside Molecule-managed test instances.

## 14. CI with GitHub Actions

Reference workflow at **.github/workflows/molecule-role.yml**. It assumes a reviewed, pinned **requirements-molecule.lock**, the role and scenario above, and an accessible Docker daemon on the runner.

~~~yaml
name: Molecule role tests

on:
  pull_request:
    paths:
      - "roles/app_config/**"
      - "requirements-molecule.lock"
      - ".github/workflows/molecule-role.yml"
  push:
    branches:
      - main
    paths:
      - "roles/app_config/**"
      - "requirements-molecule.lock"
      - ".github/workflows/molecule-role.yml"

permissions:
  contents: read

jobs:
  test-role:
    runs-on: ubuntu-latest
    timeout-minutes: 30

    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install reviewed toolchain
        run: |
          python -m pip install -r requirements-molecule.lock

      - name: Report runtime versions
        run: |
          ansible-playbook --version
          molecule --version
          docker version

      - name: Static checks
        run: |
          yamllint roles/app_config
          ansible-lint roles/app_config

      - name: Molecule test
        working-directory: roles/app_config
        run: molecule test -s default
~~~

**Required hardening for real use:**

- **requirements-molecule.lock** must not be a placeholder: it needs resolved, tested versions/hashes.
- **actions/checkout@v4** and **actions/setup-python@v5** use tags for learning clarity; pin actions to approved **full commit SHAs** for supply-chain security.
- **ubuntu-latest** changes runner images over time; for strict reproducibility, pin runner images and tools appropriately.
- Pin Docker images by approved digest.
- If the role uses collections beyond **ansible.builtin**, install from a version-pinned **requirements.yml** or package into an Execution Environment.
- **Branch protection / required status checks** must be configured on GitHub; a running workflow does not block merges on failure by itself.
- Add lint/test triggers for changes outside the role directory affecting shared variables, collections, or custom plugins; overly narrow **paths filters** can miss relevant changes.

### Never Expose Production Credentials to PR Jobs

PRs can contain untrusted code. The CI runner's Docker daemon carries broad host power; Molecule jobs must:

1. Run on isolated runners, ideally ephemeral and disconnected from production networks.
2. Receive zero production SSH keys, Vault passwords, or cloud tokens.
3. Never share self-hosted runners with jobs holding production secrets/privileges when running PR code.
4. Never mount **~/.ssh**, production **/var/run/docker.sock**, or sensitive directories into test containers.
5. Keep GitHub token permissions minimal at **contents: read**.
6. Avoid running untrusted PR content with elevated permissions, especially avoiding abusing **pull_request_target** with PR code checkouts.

Only after PR checks pass and code is reviewed and merged should a separate deployment pipeline handle staging and production approvals.

## 15. Test Matrix: When One Container Is Not Enough

A file-only role can be tested in a Python container, whereas roles managing packages, services, networking, or OS-specific paths need broader scenarios.

| Test Category | When Needed | Suitable Environment |
| --- | --- | --- |
| File/template | Fast PR feedback | Python container with compatible Ansible connection |
| Package/service | Across distros and init systems | Full-featured container or VM |
| systemd | Needs service lifecycle | Managed test VM/systemd setup |
| Firewall/kernel | Kernel or network namespace dependent | Sandbox VM |
| Windows/WinRM | Windows/NTFS behavior | Windows lab VM |
| Network devices | Firmware/CLI/connection plugins | Appropriate vendor lab/simulator |
| Cloud API | SDK, IAM, regions, quotas | Mock API or isolated cloud sandbox |

You can create **molecule/debian**, **molecule/enterprise-linux**, and **molecule/negative-tests** directories with dedicated platforms and verifiers. **A scenario name does not change the OS on its own**: each scenario must declare matching platforms, drivers, variables, and execution evidence.

To test multiple `ansible-core` versions, use separate virtual environments and lockfiles. Never install two versions on top of each other in one virtualenv. PRs can run a small **smoke matrix**, while nightly/release suites cover broader OSes and platforms.

## 16. Observe and Record Test Evidence

A passing Molecule result is most valuable when you can identify **which revision ran in which environment**.

| Field | Value to Record |
| --- | --- |
| Git revision | Commit SHA of the role |
| Toolchain | `ansible-core`, Python, Molecule, driver plugin |
| Collections | Names and versions used |
| Scenario | `default` or matrix scenario name |
| Instance | Driver, OS/image digest |
| Steps | syntax, converge, idempotence, verify, destroy |
| Assertions | File content, mode, owner, and related rules |
| Result | Passed/failed per phase |
| Security | Zero secrets, access-controlled logs with retention |

Illustrative non-sensitive manifest:

~~~yaml
---
role_test:
  commit: "REPLACE_WITH_REAL_COMMIT"
  scenario: default
  driver: docker
  image_digest: "REPLACE_WITH_REAL_DIGEST"
  ansible_core: "REPLACE_WITH_TESTED_VERSION"
  molecule: "REPLACE_WITH_TESTED_VERSION"
  result: "REPLACE_WITH_ACTUAL_RESULT"
  checks:
    - lint
    - syntax
    - converge
    - idempotence
    - verify_content
    - verify_permissions
~~~

**REPLACE_WITH...** strings are not real results. Pipelines must collect values from actual runs rather than writing **passed** before verification finishes.

**Do not crank up verbosity and dump full `hostvars`/credentials** just to collect larger logs. When troubleshooting, retain failing task details, filtered stdout, versions, and minimal metadata to reproduce; keep **no_log** on tasks touching secrets.

## 17. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| **Unknown driver docker** | Missing plugin or version mismatch | Check **molecule-plugins[docker]** and dependency set |
| Docker daemon unavailable | Runner lacks socket, permissions, or service | Run **docker version**, check runner permissions, Docker daemon |
| Cannot pull image | Registry, auth, TLS, or network issue | Verify image ref/digest and registry policy |
| Container exits immediately | Command/entrypoint does not stay alive | Check **sleep infinity** and container logs |
| Python interpreter error | Image lacks compatible Python | Verify runtime image, interpreter, and Ansible support |
| Role not found | Wrong layout or working directory | Inspect role path, molecule scenario, Molecule logs |
| Converge FAILS | Module, variable, ownership, or file permissions | Read task failure; do not enable privileged blindly |
| Idempotence FAILS | Task always reports changed or render is unstable | Compare task results between both passes |
| Verify FAILS | Content/mode/owner mismatch | Inspect actual state before editing assertions |
| Passes locally, fails in CI | Toolchain, runner, or image differs | Pin dependencies, log versions and image digest |
| Check mode passes, apply fails | Module does not simulate everything | Run real converge and verify |
| CI skips running when expected | `paths` filter excludes related edits | Include triggers for shared dependencies/plugins |
| CI runs but does not block merge | Required status checks not enabled | Configure branch protection |
| Orphaned containers left behind | Cancelled job or failed destroy | Runner cleanup pruning by label/run ID |
| systemd test on slim image | Image lacks service manager | Use an appropriate VM environment |
| Test leaks token in logs | Missing `no_log`, stray `debug` | Test with synthetic tokens and protect artifacts |

**Never work around failures by dropping verify/idempotence, granting broad privileged flags, or setting `changed_when: false` unconditionally.** Those shortcuts strip the tests of value.

## 18. Safe Development and Deployment Lifecycle

Suggested workflow:

~~~mermaid
flowchart TD
    A[Edit role and tests] --> B[Lint + syntax]
    B --> C[Local Molecule test]
    C --> D{PASS?}
    D -- No --> A
    D -- Yes --> E[Open PR]
    E --> F[CI runs on isolated runner]
    F --> G{Required checks PASS?}
    G -- No --> A
    G -- Yes --> H[Review and merge]
    H --> I[Integration test on staging]
    I --> J{Post-check passes?}
    J -- No --> K[Investigate and fix]
    J -- Yes --> L[Production approval]
    L --> M[Canary + verify]
    M --> N{Canary healthy?}
    N -- No --> K
    N -- Yes --> O[Batched rollout]
~~~

Molecule shortens feedback loops **before staging**, yet is not a production approval tool. Whenever a role modifies firewalls, access control, sudo, SSH, or databases, retain prior configs/versions and test rollback in a representative environment.

A trustworthy test suite satisfies **correctness, repeatability, bounded scope, and security** simultaneously.

## 19. Practice Exercises

**Exercise 1 — Converge vs Verify.** Describe a scenario where converge passes yet `app.conf` contains wrong data. Write an assertion catching that mistake.

**Exercise 2 — Author a Scenario.** Write `molecule.yml` for the Docker driver using a Python image without privileged mode, with a test sequence covering create, converge, idempotence, verify, and destroy. Explain why the Docker socket must not be mounted into the test container.

**Exercise 3 — Catch Wrong Permissions.** After converge, alter the test file mode to `0666`. Run verify and observe failure; then run converge to restore `0644`.

**Exercise 4 — Idempotence.** Add a timestamp to the template and predict the second run. Why is **`changed_when: false`** the wrong fix?

**Exercise 5 — Negative Tests.** Create a case with **`app_config_port=70000`** and specify how a test passes when the role is supposed to FAIL before writing any file.

**Exercise 6 — CI.** Author a workflow with checkout, Python setup, lockfile installation, yamllint/ansible-lint, and `molecule test`. Identify three ways a PR job could accidentally gain access to production secrets.

**Exercise 7 — OS Differences.** A role manages systemd yet the scenario uses `python:3.12-slim`. Select a suitable VM or image and explain the limitations of Docker containers.

**Exercise 8 — Expand Matrix.** Draft a matrix testing the role across two `ansible-core` versions and two OSes, listing which dependencies/images must be pinned.

**Exercise 9 — Reproduce CI Failure.** Passes locally, fails in CI at `create`. List checks for Docker daemon, plugin versions, image pull, networking, and resource limits.

**Exercise 10 — Secret Verification.** A role creates a file holding a token. Design a verify playbook checking owner/mode/health without placing the plaintext token into logs or artifacts.

**Exercise 11 — Evidence.** Draft a manifest recording commit, scenario, image digest, toolchain, and per-gate status. Explain why **passed** must never be filled in prior to test execution.

**Exercise 12 — Production Gate.** A role passed Molecule yet failed readiness on staging. Explain why a production canary must not proceed and list investigation steps.

## 20. Acceptance Checklist

- [ ] Role clearly separates `defaults`, `tasks`, and `templates`.
- [ ] Scenario uses a driver/plugin compatible with the pinned Molecule version.
- [ ] Test environment uses synthetic data with no production secrets.
- [ ] Converge creates the expected file and state.
- [ ] Idempotence produces zero unexpected changes.
- [ ] Verify checks file content, owner/group/mode, and business criteria.
- [ ] At least one negative test and one drift-detection test exist.
- [ ] Toolchain and container images are pinned and reproducible across local and CI.
- [ ] CI runs appropriate lint/syntax checks alongside Molecule tests.
- [ ] GitHub token uses least privilege; no production credentials exposed.
- [ ] Docker daemon/runner is isolated for PR code.
- [ ] Destroy cleans up test instances, with stale-container cleanup configured.
- [ ] Branch protection and required status checks are enforced.
- [ ] Gaps not covered relative to real OS/production environments are documented.
- [ ] Staging and canary still require independent post-checks before rollout.

## 21. Key Takeaways

- **Molecule tests roles across a full lifecycle:** creating instances, converging the role, checking idempotence, verifying state, and destroying instances.
- **Lint, syntax, converge, idempotence, and verify serve different purposes**; never skip one gate simply because another passed.
- **Small, reproducible scenarios without real secrets** fit PR CI workflows.
- **Verify must inspect actual state**, rather than trusting module `changed` reports alone.
- **Pin dependencies and container images** to eliminate local-vs-CI drift.
- **Never add privileged mode or host Docker socket mounts** just to force tests to pass.
- **CI requires branch protection and separate trust boundaries**; Molecule does not replace deployment approvals.
- **Staging and canary remain essential** for OS services, firewalls, networking, and business integrations beyond a container's fidelity.

When integrated cleanly into CI, Molecule gives Ansible roles a clear test contract: **creates the right state, re-runs without redundant changes, detects drift, and respects security boundaries**. That is the foundation for consistent multi-machine configuration without testing blindly in production.
