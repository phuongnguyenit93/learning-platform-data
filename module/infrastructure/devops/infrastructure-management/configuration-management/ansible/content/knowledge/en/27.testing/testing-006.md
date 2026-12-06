# Creating a Molecule Scenario for a Role or Collection in Ansible

An Ansible role may succeed on its first run yet fail on re-runs, work only on its author's machine, or omit post-deployment state checks. For example, an Nginx role might create the config file yet forget to start the service; a user-creation role might report `changed` on every run even when inputs stay constant. When sharing roles across multiple inventories, operating systems, and pipelines, these bugs quickly propagate.

**Molecule** helps build test environments and structure the **create environment → configure with Ansible → verify outcomes → clean up** workflow into a repeatable *scenario*. This is a key part of the **Testing** chapter in module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`: after learning how to organize roles/collections, manage inventories, playbooks, Jinja2 variables, and Ansible Vault, we need to prove changes take effect consistently before rolling out across fleets.

After this lesson, you will be able to:

- Understand Molecule's role and distinguish scenario, role, collection, driver, provisioner, and verifier.
- Create the `molecule/<scenario>/` layout and explain `molecule.yml`, `converge.yml`, `verify.yml`, `prepare.yml`, and `cleanup.yml`.
- Write a hands-on `localhost` scenario to test **convergence**, **idempotency**, and resulting file state after a role runs.
- Reference a role inside an Ansible collection by its fully qualified collection name (FQCN).
- Select suitable test environments for roles depending on systemd, package managers, Docker, cloud, or network devices.
- Design CI testing, classify failures, protect secrets, and prevent scenarios from touching production.

## 1. What Does Molecule Test?

Molecule is a test orchestration tool for **Ansible roles**, and can also be used within collection repositories. A scenario is a set of configs and playbooks describing the **test target**, **preparation**, **role execution**, and **acceptance criteria**.

```mermaid
flowchart TD
    A["Role / collection code"] --> B["Molecule scenario"]
    B --> C["Prepare test instance or environment"]
    C --> D["Converge: run role"]
    D --> E["Idempotence: re-run role"]
    E --> F["Verify: inspect actual state"]
    F --> G{"All criteria met?"}
    G -->|Yes| H["Cleanup / destroy"]
    G -->|No| I["Preserve logs, investigate failure"]
    I --> H
```

Three concepts are often confused:

| Concept | Meaning | Example |
|---|---|---|
| **Convergence** | Role runs and brings the system to desired state without unexpected errors. | `/etc/nginx/nginx.conf` is created. |
| **Idempotency** | Re-running the role with identical inputs and environment causes no redundant changes. | Second run does not modify the file if content is unchanged. |
| **Verification** | Inspects **actual outcomes** against the role's contract rather than relying solely on exit code. | File has expected content and permissions, and service runs. |

Convergence alone does not prove verification: a `template` task can succeed while writing to the wrong path or producing invalid app config. Idempotency alone does not prove correctness either: a no-op role always reports zero changes yet creates none of the required configuration.

Molecule does not replace all system testing. It excels at role/component testing, whereas multi-hundred-node integration, SLOs, failover, end-to-end security, and performance testing require additional workflows.

## 2. Components of a Scenario

Depending on your Molecule version and installed plugins, configuration details vary. Key components to recognize:

| Component | Responsibility |
|---|---|
| `molecule.yml` | Declares scenario, driver, platforms, provisioner, verifier, and action sequence. |
| **Driver** | Coordinates creating/destroying test environments or using team-managed infrastructure. May be default/delegated or plugins like Docker, Podman, Vagrant, or cloud. |
| **Platform** | One or more target instances/hosts, e.g., `test-ubuntu` or `localhost`. |
| **Provisioner** | Executes playbooks to converge the system to desired state; typically Ansible. |
| **Verifier** | Checks outcomes, e.g., `ansible.builtin.assert`, `stat`, `uri` inside the verify playbook. |
| `create.yml` / `destroy.yml` | Creates and tears down resources when a scenario manages instances via playbooks or matching providers. |
| `prepare.yml` | Sets up test prerequisites the role is **not responsible for creating**, such as fixtures, mock repos, or test users. |
| `converge.yml` | Invokes the role or primary tasks under test. |
| `verify.yml` | Checks postconditions: files/services/APIs, permissions, content, system state. |
| `cleanup.yml` | Cleans up test state or fixtures; never used to mask role bugs. |
| `side_effect.yml` | Simulates external events or mutations to test resilience when required by a scenario. |

A scenario **does not need every file** listed above. With container drivers, instance creation is often plugin-managed; with pre-existing environments, operations teams may handle create/destroy externally. Which files are optional depends on the driver and `test_sequence`.

### Common Molecule Commands

```bash
# Run the full test sequence for the default scenario
molecule test

# Target a scenario by name
molecule test -s default

# Run the converge playbook
molecule converge -s default

# Run verification, typically after converge
molecule verify -s default

# Check idempotence as supported by Molecule
molecule idempotence -s default

# List scenarios/instances recognized by Molecule
molecule list
```

`molecule test` runs the sequence configured for the scenario; whether `lint`, `create`, `destroy`, `idempotence`, or `verify` runs depends on config and version. Never run only `converge` and assume the role is fully tested.

## 3. Preparing the Testing Environment

On the controller, you need Python, `ansible-core`, Molecule, and the collections/plugins used by the role. Create an isolated Python environment for the project and install versions verified in your team's dependency file.

Example on a Unix shell:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install ansible-core molecule ansible-lint
ansible --version
molecule --version
```

In PowerShell, virtual environment activation syntax differs; if running Molecule on a Windows controller, verify Ansible/Molecule and plugin compatibility with your actual runtime. Linux or Linux CI environments are generally more convenient.

If the role uses collections outside `ansible.builtin`:

```bash
ansible-galaxy collection install -r collections/requirements.yml
```

The project must provide `collections/requirements.yml` with matching collection names and versions. Never assume installing `molecule` alone installs the Docker driver, external collections, or VM management tools.

**The primary hands-on exercise below uses the local driver**, requiring neither Docker nor VM creation privileges, and writes only inside a test directory. It demonstrates scenario structure and testing principles. For roles managing real services, you will swap in containers/VMs later.

## 4. Building a Sample Role Testable on `localhost`

Let's create a `demo_marker` role: it accepts a file path and message string, then uses `ansible.builtin.copy` to write the file. Though simple, it demonstrates convergence, file permissions, and idempotency.

### 4.1. Directory Structure

```text
roles/
└── demo_marker/
    ├── defaults/
    │   └── main.yml
    ├── tasks/
    │   └── main.yml
    └── molecule/
        └── default/
            ├── molecule.yml
            ├── converge.yml
            ├── verify.yml
            └── cleanup.yml
```

`roles/demo_marker` is the **role root**; invoke Molecule from here or configure project paths according to your Molecule version. Never create experimental role files inside a production project; keep this as a dedicated learning workspace.

**`defaults/main.yml`**

```yaml
---
demo_marker_path: /etc/demo-marker.conf
demo_marker_message: managed-by-ansible
```

These two variables form the role's public interface. The default `/etc/demo-marker.conf` is a **hypothetical production path**; the scenario overrides it to a local test directory so neither root privileges nor system modifications are needed.

**`tasks/main.yml`**

```yaml
---
- name: Write marker with desired configuration
  ansible.builtin.copy:
    dest: "{{ demo_marker_path }}"
    content: "{{ demo_marker_message }}\n"
    mode: "0644"
```

`copy` with `content` synchronizes the declared text. Once the file has matching content and attributes, subsequent runs typically report no `changed`, making idempotency easy to verify.

**Scope limitation:** this demo role only manages a single file; it does not validate inputs. Production roles also require considering permissions, owner/group, destination writability, sensitive data, and application side effects.

## 5. Creating the `default` Scenario for the Role

### 5.1. Configuring `molecule/default/molecule.yml`

```yaml
---
driver:
  name: default

platforms:
  - name: local-sandbox
    ansible_connection: local

provisioner:
  name: ansible

verifier:
  name: ansible

scenario:
  test_sequence:
    - dependency
    - syntax
    - converge
    - idempotence
    - verify
    - cleanup
```

Design of the scenario:

- **`default` driver:** uses the existing environment—here the controller via local connection—without requiring Molecule to provision/destroy VMs.
- **Single `local-sandbox` platform:** Ansible executes locally.
- **`ansible` provisioner/verifier:** uses Ansible playbooks for both execution and verification.
- **`test_sequence`:** runs only the actions required for this lab. `create` and `destroy` are omitted since no external infra is provisioned; instead, `cleanup` removes test artifacts.

Default driver naming and platform config syntax can vary across Molecule/plugin versions. Pin versions in your project and check the corresponding driver documentation if your environment does not support this local setup. To use Docker or VMs, select the matching driver, collections, and lifecycle playbooks rather than copying this config verbatim.

### 5.2. Writing `molecule/default/converge.yml`

```yaml
---
- name: Apply role to isolated test environment
  hosts: all
  connection: local
  gather_facts: false

  pre_tasks:
    - name: Create scenario artifact directory
      ansible.builtin.file:
        path: "{{ playbook_dir }}/.work"
        state: directory
        mode: "0700"

  roles:
    - role: demo_marker
      vars:
        demo_marker_path: "{{ playbook_dir }}/.work/marker.txt"
        demo_marker_message: molecule-lab
```

`playbook_dir` points to the folder containing `converge.yml`, placing the test file at `molecule/default/.work/marker.txt` rather than `/etc/demo-marker.conf`. `connection: local` keeps execution on the controller. Creating the workspace directory fits in `pre_tasks` because the role is responsible only for writing the file, not provisioning the test directory.

Molecule's job here is invoking the role **through its variable API just like real usage**. Never test by duplicating role logic directly inside `converge.yml`: if the role code changes, duplicated tests stay green without testing real code.

### 5.3. Writing `molecule/default/verify.yml`

```yaml
---
- name: Verify postconditions after converge
  hosts: all
  connection: local
  gather_facts: false

  tasks:
    - name: Read marker file status
      ansible.builtin.stat:
        path: "{{ playbook_dir }}/.work/marker.txt"
      register: marker_file

    - name: Ensure file exists with proper permissions
      ansible.builtin.assert:
        that:
          - marker_file.stat.exists
          - marker_file.stat.isreg
          - marker_file.stat.mode == "0644"
        fail_msg: "Role failed to create marker file with right permissions."

    - name: Read marker file content
      ansible.builtin.slurp:
        src: "{{ playbook_dir }}/.work/marker.txt"
      register: marker_raw

    - name: Compare content against role contract
      ansible.builtin.assert:
        that:
          - (marker_raw.content | b64decode | trim) == "molecule-lab"
        fail_msg: "Marker content does not match expected configuration."
```

These `assert` tasks check **real state on the system**. `stat` verifies regular file type and mode; `slurp` reads contents (returned base64-encoded), and `b64decode` decodes for comparison. `trim` ignores the trailing newline since the demo checks only the text value.

For files holding real secrets, **never** `debug` or log `slurp` output; restrict reading plaintext too. Secret tests should verify correctness without leaking values, using `no_log: true` where needed.

### 5.4. Writing `molecule/default/cleanup.yml`

```yaml
---
- name: Remove scenario-specific artifacts
  hosts: all
  connection: local
  gather_facts: false
  tasks:
    - name: Delete test directory
      ansible.builtin.file:
        path: "{{ playbook_dir }}/.work"
        state: absent
```

`cleanup` deletes **only the directory created by the scenario**, never system files, VMs, or other user data. Here the path is anchored to `playbook_dir`; avoid passing unvalidated arbitrary path variables to `state: absent`.

In CI, still review worker write permissions, note that `.work` could be read by backup/indexing jobs, and avoid concurrent runs colliding on the same directory. Every CI job needs an isolated workspace.

## 6. Running and Interpreting Results

Change into the role root `roles/demo_marker` and run:

```bash
# Confirm Molecule detects the scenario
molecule list

# Run full test sequence
molecule test -s default
```

To inspect individual steps while iterating:

```bash
# Check syntax and run converge
molecule syntax -s default
molecule converge -s default

# Verify role re-runs idempotently
molecule idempotence -s default

# Verify state with verify.yml
molecule verify -s default

# Clean up lab artifacts
molecule cleanup -s default
```

Individual commands must follow a sensible order: `verify` will fail if `converge` has not created the file; `cleanup` deletes test data. Exact orchestration and supported action names should be checked against your installed Molecule version.

### Expected Results

| Step | Expected observation | Meaning |
|---|---|---|
| `syntax` | Playbook parses without syntax errors | Does not yet prove business correctness. |
| First `converge` | Tasks creating dir/file may report `changed` | Establishes desired state on the test target. |
| `idempotence` | Next run reports no unexpected changes | Role is stable given identical inputs. |
| `verify` | Existence, mode, and content assertions pass | Actual state fulfills the written contract. |
| `cleanup` | `.work` is removed | Leaves workspace free of test artifacts. |

Molecule relies on Ansible's `changed` flags to assess idempotency. Hardcoding `changed_when: false` can make pass 2 appear "green" while still mutating the system. Never use `changed_when: false` to hide a non-idempotent role; fix the condition or module causing the change.

Conversely, some actions are **intentionally non-idempotent**, such as rotating secrets per run, writing timestamps, or mandatory service restarts. In those cases, redesign the test contract, isolate those tasks in a dedicated scenario, or document the exception clearly rather than deleting the idempotence check without explanation.

### When the Scenario Cannot Find the Role

A common error is Molecule running while Ansible reports `demo_marker` cannot be found. Verify the project uses a standard role layout, run from the **role root**, and inspect role search paths, `ansible.cfg`, and exact role name. For collections, use FQCNs rather than copying role code into the test playbook.

## 7. Creating a Scenario for a Role Inside a Collection

When using Ansible Galaxy collections, roles are referenced by FQCN `namespace.collection.role`, e.g., `acme.platform.demo_marker`. A collection can contain multiple roles, plugins, and modules; each scenario must make clear **which component is under test**.

Example collection layout:

```text
ansible_collections/
└── acme/
    └── platform/
        ├── galaxy.yml
        ├── roles/
        │   └── demo_marker/
        │       ├── defaults/main.yml
        │       └── tasks/main.yml
        └── extensions/
            └── molecule/
                └── default/
                    ├── molecule.yml
                    ├── converge.yml
                    ├── verify.yml
                    └── cleanup.yml
```

Some versions/integrations also place scenarios under `roles/<role>/molecule/`. How Molecule discovers scenarios from a **collection root** and supports `extensions/molecule` depends on the tool version. In pipelines, standardize one layout and invoke Molecule from the right working directory instead of relying on an accidental IDE default.

For a collection-level scenario, example `converge.yml`:

```yaml
---
- name: Converge role inside collection
  hosts: all
  connection: local
  gather_facts: false

  pre_tasks:
    - name: Prepare test directory
      ansible.builtin.file:
        path: "{{ playbook_dir }}/.work"
        state: directory
        mode: "0700"

  tasks:
    - name: Run role via FQCN
      ansible.builtin.include_role:
        name: acme.platform.demo_marker
      vars:
        demo_marker_path: "{{ playbook_dir }}/.work/marker.txt"
        demo_marker_message: molecule-lab
```

`molecule.yml`, `verify.yml`, and `cleanup.yml` follow the same principles as a standalone role. The difference lies in **how Ansible resolves the role**: `acme.platform` must be installed or mapped under `ANSIBLE_COLLECTIONS_PATH` matching `ansible_collections/acme/platform`, and invoked via FQCN.

In CI, run Molecule from the collection working directory as supported by your version, or under the role itself. Crucially, tests must load the **collection code at the commit under test**, rather than accidentally picking up an older globally installed copy on the controller.

### Choosing Scenario Scope in a Collection

| Target in collection | What the scenario should focus on | Verification examples |
|---|---|---|
| `web` role | Role inputs and system state after converge | Nginx running, config valid, idempotent |
| `database` role | Packages, files, services, permissions, dependencies | Service active, DB config valid |
| `firewall` role | Rules and allowed/blocked network flows | Rule resources match, management path preserved |
| Custom module/plugin | Input/output schemas and API interaction | Dedicated unit/integration tests outside Molecule where suitable |
| Multiple cooperating roles | Cross-role interaction in one environment | Service A successfully connects to Service B |

Molecule excels for roles and configuration flows. **Not every plugin in a collection must be tested with Molecule**: custom action/filter/lookup/module code often suits unit tests, integration tests, or dedicated frameworks to exercise functions and APIs.

## 8. Moving from Local Scenarios to Docker, VMs, and OS Matrices

A localhost lab tests role usage and assertions, yet cannot prove a role works on real Ubuntu, Debian, Rocky Linux, or Windows hosts. Platform selection must match the managed resources.

| Need | Suggested test environment | Limitation |
|---|---|---|
| Variables, simple templates, unprivileged file ops | Local/delegated | Does not reproduce package managers, systemd, or other OSes |
| Linux userspace and filesystem roles | Suitable Docker/Podman | Containers typically lack systemd or VM kernel semantics |
| Roles managing systemd, reboots, kernel/network | VMs (Vagrant/cloud/appropriate driver) | Higher resource cost; requires lifecycle/cost controls |
| Multi-distro roles | Multiple Ubuntu/Debian/Rocky/AlmaLinux platforms | Each OS/version needs a verified image or VM |
| Switch/router roles | Simulated lab or dedicated test hardware | Cannot run `ios_config` inside an arbitrary Linux container |
| Windows roles | Windows VM + WinRM/PSRP | Cannot verify PowerShell/Windows services inside Linux containers |

### Example Platform Configuration with Docker

Once your team has installed a compatible Molecule Docker driver and Docker engine, `molecule.yml` may look like:

```yaml
---
driver:
  name: docker

platforms:
  - name: test-python
    image: python:3.12-slim
    pre_build_image: true

provisioner:
  name: ansible

verifier:
  name: ansible
```

This is an **illustrative driver config** and will not run with core Molecule alone. Depending on version, the Docker driver may reside in a separate plugin package (e.g., `molecule-plugins[docker]`) and require compatible Docker connection plugins/collections. To test `demo_marker` inside the container, remove `connection: local` from `converge.yml`/`verify.yml` and target paths inside the instance; leaving `connection: local` causes the role to act on the controller instead of the test target.

`python:3.12-slim` works for demonstrating file operations, yet **is not suitable for testing systemd**. Roles using `ansible.builtin.systemd_service` or `service` require an environment with a real init/service manager or fixtures specifically built for those checks.

### How Should a Multi-OS Role Structure Scenarios?

Suppose role `time_sync` claims support for Ubuntu 22.04/24.04, Debian 12, and Rocky Linux 9. Rather than assuming one Ubuntu container proves support everywhere, create:

- `molecule/ubuntu/`: checks Ubuntu packages, config paths, and service names.
- `molecule/debian/`: checks Debian paths, permissions, and behavior.
- `molecule/rocky/`: checks Rocky Linux service names and packages.
- `molecule/unsupported/`: verifies the role rejects out-of-matrix OSes before making changes.

Where scenarios share verification logic, you can reuse explicit helper playbooks or test roles while keeping per-platform outcome criteria distinct. Using the same role and input variables, test across every OS difference the role **claims to support**.

## 9. Designing `verify.yml` Around the Contract, Not Implementation Details

Good tests verify **observable behavior**. For an Nginx role, criteria might include:

```yaml
---
- name: Verify Nginx on Linux test instance
  hosts: all
  gather_facts: false
  tasks:
    - name: Check configuration file was created
      ansible.builtin.stat:
        path: /etc/nginx/nginx.conf
      register: nginx_conf

    - name: Require configuration file to exist
      ansible.builtin.assert:
        that:
          - nginx_conf.stat.exists
          - nginx_conf.stat.isreg

    - name: Check service responds to local HTTP
      ansible.builtin.uri:
        url: http://127.0.0.1/
        status_code: 200
        timeout: 5
      register: web_result
      retries: 10
      delay: 2
      until: web_result.status is defined and web_result.status == 200
```

This assumes the instance runs Nginx listening on port 80. If the role manages a reverse proxy on port 8080, HTTPS, or a different web root, align postconditions with the **role's public interface**. Avoid asserting against internal private variables that do not affect external behavior unless part of a documented contract.

### What to Assert and What Not to Rely On

| Should verify | Why | Do not rely solely on |
|---|---|---|
| Files exist with right content/permissions | Reflects actual desired state | `copy` task exiting 0 |
| Service responds or emits valid health signal | Verifies real runtime impact | `systemctl start` having been invoked |
| Re-running produces no redundant changes | Measures idempotency | Blanket `changed_when: false` |
| Invalid preconditions are rejected early | Protects operators | Valid YAML syntax |
| Rollback or failure paths where critical | Verifies error consequences | Testing only the happy path |
| Output leaks no secrets | Reduces CI exposure | Encrypting source vars with Vault alone |

To test failure paths, use a dedicated scenario or controlled `side_effect` step—for example, stopping a mock dependency to verify the role reports a clear failure. Never inject failures against shared machines or production to test `rescue`.

## 10. Handling Idempotence Tests and Environment Differences

Molecule idempotence typically re-runs converge and checks whether any task reports changes. If pass 2 fails, inspect per-task logs and pinpoint **which change is unwanted**.

### Non-Idempotent Example

```yaml
- name: Append configuration line on every run
  ansible.builtin.shell: |
    echo "managed=true" >> /tmp/app.conf
```

This appends a line on every run. Even though the script always succeeds, it duplicates lines and lacks `creates` or state checks. A better pattern:

```yaml
- name: Ensure file has known content
  ansible.builtin.copy:
    dest: /tmp/app.conf
    content: "managed=true\n"
    mode: "0644"
```

Or use `lineinfile`, `template`, or a dedicated module when preserving other sections of a file. Never set `changed_when: false` while a task still modifies the system; fix the **behavior** rather than the reporting.

### Common Causes of Idempotence Failures

1. **Timestamps or random values** re-rendered into templates on each run.
2. **`shell`/`command` tasks** writing files or restarting without guards.
3. **Handlers notified every run** because the parent task always reports `changed`.
4. **Unstable defaults**, such as installing `latest` when a repo updates between runs.
5. **OS or filesystem differences** normalizing modes, owners, or paths unexpectedly.
6. **External environment mutations** between steps, such as a service rewriting its own config.

Not every time-varying task is a bug. For instance, a role explicitly tasked with refreshing a token per execution follows a different contract. Separate it from static-config idempotency scenarios and define its own explicit acceptance criteria.

## 11. Integrating Molecule into CI/CD

When roles or collections live in Git, Molecule serves as a strong quality gate prior to merge or release.

```mermaid
flowchart TD
    A["Commit / Pull request"] --> B["YAML syntax + ansible-lint"]
    B --> C["Molecule local or container scenario"]
    C --> D["Converge + idempotence + verify"]
    D --> E{"All required scenarios pass?"}
    E -->|No| F["Report failure, fix role"]
    E -->|Yes| G["Review / merge"]
    G --> H["VM tests, staging, and controlled rollout"]
```

Conceptual steps in a Linux CI job:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-test.txt
ansible-lint
molecule test -s default
```

`requirements-test.txt` is a **project-managed** dependency file pinning `ansible-core`, Molecule, drivers, `ansible-lint`, and required libraries. This lesson does not create it; to run a real CI job, assemble the dependency list and pin compatible versions. If the role/collection has collection dependencies, install them before running scenarios.

### Testing Strategy by Speed and Risk

| Test layer | When to run | Scope |
|---|---|---|
| `yamllint`, `ansible-lint`, syntax | Every commit/PR | Structure and common authoring issues |
| Molecule local | Every PR | Variables, templates, files, basic idempotency |
| Molecule Docker | Every PR or integration branch | Compatible Linux userspace behavior |
| Molecule VM matrix | Pre-release or OS-touching PRs | systemd, package managers, real OS behavior |
| Staging integration | Pre-production rollout | Multi-role/multi-node interactions, permissions, secrets, networking |
| Canary production | Per approved release workflow | Live state and impact observation on real systems |

For a role under development, a local scenario beats having no tests. However, never extrapolate local test passes into claims of "supports Ubuntu, Debian, Rocky, and Windows". Every target platform requires matching evidence.

### Protecting the Test Environment

- **Never point scenarios at production inventories** or shared hosts merely for convenience.
- Use credentials scoped strictly to test resources; separate dev/staging/prod secrets.
- When using Docker/cloud, grant least-privilege test resource creation/deletion rights, cap costs, and enforce cleanup policies.
- Never print decrypted variables, Ansible Vault passwords, or private keys into CI logs. Test secret-handling roles with dummy values and `no_log: true` where appropriate.
- Never let `destroy.yml` delete hosts or cloud resources outside those created and tagged by the scenario.
- Give each pipeline run a unique workspace/instance name so concurrent jobs never collide.

## 12. Debugging Common Failures

| Symptom | Possible cause | Where to check |
|---|---|---|
| `molecule: command not found` | Not installed in virtualenv or shell points to wrong Python | Activate venv and run `molecule --version`. |
| Scenario not detected | Wrong working directory or `molecule/<name>` path | Check role/collection root and `molecule list`. |
| Driver not recognized | Missing driver plugin or incompatible version | Check Molecule/plugin packages and version docs. |
| Role not found | Wrong name, missing `ANSIBLE_ROLES_PATH`, or unrecognized collection | Check search paths, FQCN, and working directory. |
| Converge runs on controller instead of container | `connection: local` left in playbook with Docker driver | Verify `hosts`, connection settings, and platform instance. |
| Converge passes, verify fails | Postconditions differ from actual state | Inspect files/services/APIs and expected values. |
| Idempotence fails | Task mutates every run | Identify `changed` task; eliminate timestamps, appends, unconditional restarts. |
| `--check` passes yet real run fails | Check mode does not fully simulate packages or services | Test real converge in an isolated environment. |
| systemd service test fails in container | Image lacks systemd or required privileges | Use a VM or verified systemd-enabled test environment. |
| Verify cannot find file | Cleanup ran early or file lives on a different host | Check test sequence and connection target. |
| CI tests collide | Shared instance names, local dirs, or cloud resources | Isolate workspaces/namespaces per job. |
| Destroy fails or risks deleting wrong resources | Driver/`destroy.yml` lacks ownership scoping | Destroy only scenario-created resources; validate identifiers first. |

## 13. Reinforcement Exercises

**Exercise 1 — Distinguishing phases.** A role creates a file on pass 1 yet reports `changed` on every pass 2. `verify` still passes. What did the scenario uncover?

> **Suggested answer:** Convergence and verification passed, while idempotency failed. Locate the task causing redundant changes and fix it with a state-declarative module or proper guards.

**Exercise 2 — Choosing the environment.** A role installs `chrony` and runs `systemd_service` on Ubuntu/Rocky. A scenario using `python:3.12-slim` fails on systemd. Can you conclude the role is broken?

> **Suggested answer:** Not yet. A minimal container without systemd fails the role's environment contract. Test on a VM or systemd-enabled runner matching the supported OSes.

**Exercise 3 — Role in a collection.** Collection `acme.platform` contains role `web`. Which role name should `converge.yml` use?

> **Suggested answer:** `acme.platform.web`, while ensuring the collection sits on `ANSIBLE_COLLECTIONS_PATH` and tests load the commit under development.

**Exercise 4 — Testing sensitive data.** A role renders a Vault-encrypted password into a file on the instance. Should `verify.yml` `debug` the password variable to compare it?

> **Suggested answer:** No. Use dummy values and non-leaking verification checks, secure target file permissions and logs/artifacts, and apply `no_log` where needed. Vault protects secrets at rest, not automatically in runtime outputs.

**Exercise 5 — Exit criteria.** `converge` for an Nginx role exits with code 0. Why is `verify` still needed?

> **Suggested answer:** Task success alone does not prove the endpoint serves expected HTTP responses, configuration is valid, or the service is truly ready. `verify` inspects observable state.

**Exercise 6 — Cleanup safety.** A delegated scenario's `cleanup.yml` deletes a path from variable `test_dir` without validation. What is the risk?

> **Suggested answer:** If overridden to a path outside test scope, cleanup could delete unintended data. Use fixed fixture paths, isolated workspaces, and strict ownership tags on scenario resources.

**Exercise 7 — Testing unsupported OSes.** A role documents support only for Ubuntu 24.04 and Debian 12. What should you test besides the two passing cases?

> **Suggested answer:** Distros/versions outside the matrix should **fail fast with a clear reason and make zero configuration changes**. Also verify assumptions around privileges, systemd, package repos, and inputs.

## 14. Key Takeaways for Creating Molecule Scenarios

1. **A scenario is a test contract:** it defines the environment, how the role runs, and postconditions that must hold.
2. **Verify three dimensions:** the role runs cleanly, re-runs stably, and yields the required real state.
3. **Start small and isolated:** use local for simple file/template checks; choose Docker/VMs based on services, OSes, and required privileges.
4. **Load collection code by FQCN:** avoid accidentally testing a stale globally installed version.
5. **Never use tests to mask runtime bugs:** fix task behavior for idempotency, verify real state, and never substitute check mode for real execution.
6. **Integrate Molecule into CI with lint/syntax and safe lifecycle management:** especially when scenarios provision VMs/containers, handle secrets, or run destroy steps.

Further reading: [Molecule documentation](https://ansible.readthedocs.io/projects/molecule/), [Molecule configuration](https://ansible.readthedocs.io/projects/molecule/configuration/), [Molecule getting started](https://ansible.readthedocs.io/projects/molecule/getting-started/), [Ansible — Testing strategies](https://docs.ansible.com/ansible/latest/reference_appendices/test_strategies.html), [Ansible Lint](https://ansible.readthedocs.io/projects/lint/).
