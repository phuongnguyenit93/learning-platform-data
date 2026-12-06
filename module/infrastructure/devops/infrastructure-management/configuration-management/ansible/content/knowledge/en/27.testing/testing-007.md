# Organizing `create`, `prepare`, `converge`, `verify`, and `destroy` in Scenarios

An Ansible playbook may finish without errors yet still generate wrong configuration, pick up the wrong variable, or report changes on every single run. To test roles and playbooks systematically, you need to **provision a test environment → prepare preconditions → apply configuration → verify outcomes → tear down resources**. In the Ansible ecosystem, **Molecule** structures this lifecycle into **scenarios** and actions such as `create`, `prepare`, `converge`, `verify`, and `destroy`.

This lesson belongs to the **Testing** chapter in the Ansible infrastructure configuration automation track. It ties together inventories, SSH connections, playbooks, modules, Jinja2 variables, roles, collections, Vault, and pre-change validation for consistent multi-host operations. The focus is building a self-contained scenario repeatable on developer workstations and in CI/CD while understanding the boundaries of each step.

> **Principle:** Every scenario must make three things explicit: **what environment is being tested, what Ansible code is running, and what conditions prove the outcome is right**. "The playbook finished" is not enough to declare configuration correct.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the **Molecule scenario** concept and organize multiple scenarios for a single role.
- Distinguish the responsibilities of `create`, `prepare`, `converge`, `verify`, and `destroy`.
- Build the `molecule/default/` structure and author each corresponding playbook.
- Configure `scenario.test_sequence` and inspect execution order with `molecule matrix`.
- Understand supporting phases: `dependency`, `syntax`, `idempotence`, `side_effect`, and `cleanup`.
- Read and practice an Ansible-native scenario testing a role inside a Podman container.
- Explain why idempotency testing and postcondition verification are **two distinct criteria**.
- Debug phase failures and cleanly tear down test resources.

## 2. Molecule, Scenarios, Actions, and Sequences

**Molecule** is a testing tool for Ansible content such as roles, playbooks, and collections. It invokes Ansible tooling to provision environments, execute automation, and verify state rather than replacing `ansible-playbook`.

A **scenario** is a self-contained test case with its own configuration, inventory, playbooks, and lifecycle. For instance, a web server role might be tested across several contexts:

| Scenario | Question answered |
|---|---|
| `default` | Does the role work in a baseline Linux test environment? |
| `ubuntu` | Does the role handle Ubuntu package and service names properly? |
| `rocky9` | Does the role work on Rocky Linux 9 with systemd? |
| `nonroot` | Are unprivileged user and privilege-escalation requirements handled right? |
| `tls` | Do HTTPS templates and configs pass postconditions? |

A scenario's name **does not automatically provision that OS**. Each scenario must explicitly select the matching image/VM, inventory, connection plugin, and assertions. Testing in a minimal container does not prove compatibility across all OSes or hosts with complex systemd, kernel, or networking setups.

Three Molecule terms to distinguish:

- **Action:** a discrete step with a specific goal, such as `create` or `verify`; many actions map to a playbook of the same name.
- **Sequence:** an ordered list of actions configured for execution.
- **Subcommand:** CLI commands such as `molecule test` or `molecule converge`; depending on the subcommand, Molecule runs one action or a full sequence.

Mental model of the five core phases:

```mermaid
flowchart LR
    A["create<br/>Provision environment"] --> B["prepare<br/>Set up preconditions"]
    B --> C["converge<br/>Apply role"]
    C --> D["verify<br/>Assert state"]
    D --> E["destroy<br/>Tear down environment"]
```

## 3. What Each of the Five Phases Should—and Should Not—Do

| Phase | Purpose | Examples | Common mistake |
|---|---|---|---|
| **`create`** | Provision test environment and wait for connectivity | Create VM or container, set up networking | Pre-creating config files that the role itself should create |
| **`prepare`** | Supply input data, helper tools, fixtures | Install test utilities, sample files, or mock services | Doing the role's primary job upfront |
| **`converge`** | Execute **the actual Ansible code under test** | `include_role` or `import_playbook` | Rewriting a duplicate copy of role logic inside test tasks |
| **`verify`** | Read actual state and assert postconditions | Check files, modes, packages, services, HTTP APIs | Modifying configuration just to make tests pass |
| **`destroy`** | Tear down resources owned by the scenario | Delete test containers/VMs/networks | Deleting external or production resources |

A handy mnemonic: **create builds the stage, prepare sets the props, converge performs the work, verify checks the result, destroy clears the stage**.

Suppose a role is responsible for installing Nginx. If `prepare.yml` pre-installs Nginx and `verify.yml` only checks whether Nginx exists, the test can pass even if the package-install task was deleted from the role. Fix this by installing only **test dependencies** in `prepare`; anything inside the role's scope must happen during `converge`.

## 4. What Other Important Phases Does Molecule Have?

Real test sequences typically include more than five phases:

| Action | Meaning |
|---|---|
| `dependency` | Install required collections/roles for the scenario, typically via Ansible Galaxy |
| `syntax` | Syntax-check playbooks Molecule can parse |
| `idempotence` | Re-run converge and verify no unexpected changes occur |
| `side_effect` | Intentionally inject an event or simulated fault to test handling |
| `cleanup` | Remove fixtures or temporary data before continuing/finishing |

A complete sequence described in Molecule documentation can look like:

```text
dependency → cleanup → destroy → syntax → create → prepare
           → converge → idempotence → side_effect → verify
           → cleanup → destroy
```

**This order is not immutable.** In `molecule.yml`, projects can override `scenario.test_sequence`. To know exactly which actions run, inspect the config and execute `molecule matrix test` instead of guessing from subcommand names.

Why can `destroy` appear twice? The first removes stale resources from a previous aborted run; the second tears down resources created during the current run. That works safely only when limited to resources **owned by the scenario**, requiring explicit naming and scoping.

## 5. End-to-End Example: Testing a Standalone Role on Podman

Let's build a simple role named `my_role` that creates `/tmp/molecule_role_marker` with fixed content and mode `0644`. The scenario will:

1. **create:** start a temporary Linux container with Podman.
2. **prepare:** create an independent fixture file, proving input preconditions are ready.
3. **converge:** invoke `my_role` itself.
4. **verify:** assert both the role's output file (content/mode) and the prepare fixture exist.
5. **destroy:** remove only that container.

This walkthrough uses Molecule's **Ansible-native configuration** from current documentation, using direct inventories and playbooks rather than the legacy `driver.name: docker` style.

### Prerequisites

On a **Linux control node**, ensure compatible Python, `ansible-core`, `molecule`, and Podman are installed; the running user must have permission to run containers and pull or access local images.

Verify the environment first:

```bash
ansible --version
molecule --version
podman --version
```

Install tools per your version documentation before practicing. In pipelines, pin versions of Molecule, Ansible, Python, Podman, images, and collections so runner results stay reproducible.

### Directory Structure

```text
my_role/
├── tasks/
│   └── main.yml
└── molecule/
    └── default/
        ├── molecule.yml
        ├── requirements.yml
        ├── inventory/
        │   └── hosts.yml
        ├── create.yml
        ├── prepare.yml
        ├── converge.yml
        ├── verify.yml
        └── destroy.yml
```

In a **new** role, you can initialize a skeleton with:

```bash
cd my_role
molecule init scenario default
```

Initialization creates starter files; replace their contents to match the example. If a scenario already exists, inspect before running init so you do not overwrite existing work. All files shown here are **illustrative lesson files**, not pre-executed changes on any external host.

## 6. The Actual Role Under Test

`my_role/tasks/main.yml`:

```yaml
---
- name: Ensure the expected role marker exists
  ansible.builtin.copy:
    content: "configured by my_role\n"
    dest: /tmp/molecule_role_marker
    mode: "0644"
```

This is the logic under test. When the file is absent, Ansible creates it. When it already has the right content and mode, re-runs report no changes. Production roles may use Jinja2 templates, handlers, systemd services, Vault files, or packages, while the phase separation remains identical.

## 7. Configuring `molecule.yml` and the Test Sequence

`my_role/molecule/default/molecule.yml`:

```yaml
---
ansible:
  cfg:
    defaults:
      roles_path: ${MOLECULE_PROJECT_DIRECTORY}/../
  executor:
    args:
      ansible_playbook:
        - --inventory=inventory/

dependency:
  name: galaxy
  options:
    requirements-file: ${MOLECULE_SCENARIO_DIRECTORY}/requirements.yml

scenario:
  test_sequence:
    - dependency
    - destroy
    - syntax
    - create
    - prepare
    - converge
    - idempotence
    - verify
    - destroy
```

**Section-by-section breakdown:**

- `MOLECULE_PROJECT_DIRECTORY` points to the role directory. Setting `roles_path` to its parent lets Ansible locate `my_role`.
- `--inventory=inventory/` passes the scenario inventory to the Ansible executor in this setup.
- `MOLECULE_SCENARIO_DIRECTORY` points to the scenario directory to find the requirements file.
- `dependency: galaxy` tells Molecule to install needed collections before creating the environment.
- `scenario.test_sequence` defines **this example's `molecule test` order**, checking syntax, idempotence, and postconditions before destroying the container.

If another configuration omits `prepare` from `test_sequence`, having `prepare.yml` on disk **does not guarantee it runs during `molecule test`**. Likewise, omitting `idempotence` skips automatic re-run verification.

## 8. Scenario Dependencies and Inventory

`my_role/molecule/default/requirements.yml`:

```yaml
---
collections:
  - name: containers.podman
    version: ">=1.10.0"
```

The version constraint mirrors Molecule tutorial examples to illustrate declaring dependencies. For CI, **pin an exact tested version** to prevent surprises from unexpected collection updates.

`my_role/molecule/default/inventory/hosts.yml`:

```yaml
---
all:
  children:
    molecule:
      hosts:
        molecule-role-lab:
          ansible_connection: containers.podman.podman
          container_image: quay.io/centos/centos:stream9
          container_command: sleep 1d
          container_privileged: false
```

Key settings:

- The `molecule` group holds the target test containers.
- `ansible_connection: containers.podman.podman` executes Ansible tasks **inside the container** via the Podman connection plugin.
- `container_image` specifies the image used by `create`.
- `container_command` keeps the container alive during testing.
- `container_privileged: false` avoids requiring privileged containers.

`molecule-role-lab` is a **temporary test resource on the Podman host**. When CI runs jobs in parallel or multiple developers share a host, generate unique names/namespaces to prevent collisions and ensure `destroy` never deletes another run's container.

## 9. `create.yml`: Provisioning and Verifying Connectivity

`my_role/molecule/default/create.yml`:

```yaml
---
- name: Create test containers
  hosts: localhost
  gather_facts: false

  tasks:
    - name: Start containers from Molecule inventory
      containers.podman.podman_container:
        name: "{{ item }}"
        hostname: "{{ item }}"
        image: "{{ hostvars[item].container_image }}"
        command: "{{ hostvars[item].container_command }}"
        privileged: "{{ hostvars[item].container_privileged }}"
        state: started
      loop: "{{ groups['molecule'] }}"

    - name: Wait until test nodes are reachable
      ansible.builtin.wait_for_connection:
        timeout: 30
      delegate_to: "{{ item }}"
      loop: "{{ groups['molecule'] }}"
```

In this example, `create` runs on the **control node's localhost** to invoke Podman. `wait_for_connection` delegates to each test host to confirm Ansible can execute inside the container.

**Never create `/tmp/molecule_role_marker` here:** if `create` produces the file the role is supposed to create, later verification can pass falsely even if `converge` breaks. In cloud/VM scenarios, `create` provisions real infrastructure; always use sandbox accounts and isolated namespaces.

## 10. `prepare.yml`: Setting Up Preconditions Only

`my_role/molecule/default/prepare.yml`:

```yaml
---
- name: Prepare independent test prerequisites
  hosts: molecule
  gather_facts: false

  tasks:
    - name: Create a test-only fixture
      ansible.builtin.copy:
        content: "fixture created by prepare\n"
        dest: /tmp/molecule_prepared_fixture
        mode: "0644"
```

This fixture is **not** a role output file. In real scenarios, `prepare` can install test helper packages, start mock services, seed input data, or adjust test-environment permissions.

Boundaries to respect:

- `prepare` establishes conditions needed for the test to run.
- `converge` establishes the desired state owned by the role.
- `verify` proves the resulting actual state.

If the role is responsible for installing Nginx, do not install Nginx in `prepare` just to help `verify` pass. If the role is supposed to create an application directory, do not pre-create that directory in `prepare` when testing that capability.

## 11. `converge.yml`: Invoking the Role Under Test

`my_role/molecule/default/converge.yml`:

```yaml
---
- name: Converge actual role
  hosts: molecule
  gather_facts: false

  tasks:
    - name: Apply my_role
      ansible.builtin.include_role:
        name: my_role
```

This is the core action of the scenario: `include_role` runs the **actual role code** under test. Writing a standalone `copy` task directly in `converge` to mimic the role breaks test fidelity.

Inside a collection, reference the role by FQCN such as `my_namespace.my_collection.my_role`. For projects testing full playbooks, use `ansible.builtin.import_playbook` inside `converge` to run the real playbook.

`molecule converge` **mutates test instance state**. It is not read-only; previewing impact requires proper test isolation and must never target systems outside the sandbox.

## 12. `verify.yml`: Asserting Postconditions

`my_role/molecule/default/verify.yml`:

```yaml
---
- name: Verify role outcome
  hosts: molecule
  gather_facts: false

  tasks:
    - name: Inspect file created by the role
      ansible.builtin.stat:
        path: /tmp/molecule_role_marker
      register: role_marker

    - name: Assert marker exists and has the correct mode
      ansible.builtin.assert:
        that:
          - role_marker.stat.exists
          - role_marker.stat.isreg
          - role_marker.stat.mode == '0644'
        fail_msg: The role did not create the expected marker

    - name: Read content of role marker
      ansible.builtin.slurp:
        src: /tmp/molecule_role_marker
      register: role_content

    - name: Inspect preparation fixture
      ansible.builtin.stat:
        path: /tmp/molecule_prepared_fixture
      register: fixture

    - name: Assert expected content and completed preparation
      ansible.builtin.assert:
        that:
          - (role_content.content | b64decode | trim) == 'configured by my_role'
          - fixture.stat.exists
          - fixture.stat.isreg
        fail_msg: Role output or preparation is incorrect
```

**What does this prove?** The role created the real file in the test container; it is a regular file with mode `0644` and matching content; and `prepare` created the fixture as expected.

`slurp` fetches the file from the managed node as base64, requiring `b64decode` before comparison. Using `stat` and `assert` replaces naive reliance on `PLAY RECAP: ok=...`. If the file is missing or wrong, `verify` must **fail** rather than fixing the file.

For real applications, add service-level postconditions: systemd `active`, API HTTP 200, listening port, rendered config validity, or expected package version. If a file contains secrets, avoid uncontrolled `slurp`/logging of real values and apply `no_log: true` appropriately.

## 13. `destroy.yml`: Deleting Only Scenario-Owned Resources

`my_role/molecule/default/destroy.yml`:

```yaml
---
- name: Destroy Molecule test containers
  hosts: localhost
  gather_facts: false

  tasks:
    - name: Remove only named test containers
      containers.podman.podman_container:
        name: "{{ item }}"
        state: absent
      loop: "{{ groups['molecule'] }}"
```

In this example, `destroy` runs on the control node and removes only the containers **explicitly listed in the scenario inventory**. When a container is already absent, `state: absent` keeps re-runs safe.

With VMs or cloud infrastructure, delete only the instances, networks, or disks created by that scenario; never use broad "delete all" selectors in shared accounts. Tag/label test resources and maintain failure-cleanup policies so billable resources are not leaked.

**Distinction:** `destroy` tears down the environment, whereas `cleanup` (when present) cleans temporary data or restores fixtures **inside an existing environment**. To inspect instance state after `converge` when debugging, run individual phases and call `destroy` once finished.

## 14. Running the Scenario in Practice

Run these commands from the `my_role` directory in a lab with Molecule/Ansible/Podman installed:

### Inspecting Scenarios and Sequences

```bash
molecule list
molecule matrix test -s default
```

`molecule matrix` prints the sequence from the **actual configuration**, confirming whether `prepare` precedes `converge`, `verify` follows `converge`, and `destroy` runs at the end.

### Running the Full Test

```bash
molecule test -s default
```

With the example `test_sequence`, the steps are:

| Order | Action | Expected result |
|---|---|---|
| 1 | `dependency` | Installs `containers.podman` collection per requirements |
| 2 | `destroy` | Cleans any leftover container for this scenario |
| 3 | `syntax` | Syntax-checks playbooks |
| 4 | `create` | Creates and connects to `molecule-role-lab` |
| 5 | `prepare` | Creates `/tmp/molecule_prepared_fixture` |
| 6 | `converge` | Role creates `/tmp/molecule_role_marker` |
| 7 | `idempotence` | Re-runs converge; expects no `changed` |
| 8 | `verify` | Asserts file, mode, content, and fixture |
| 9 | `destroy` | Removes the test container |

This is the **example's sequence**, not a guarantee that all Molecule configurations behave identically. When any step fails, inspect the exact output and never mark tests complete without a passing `verify`.

### Running Individual Phases for Debugging

```bash
# Create test instance (create sequence may include dependency/prepare).
molecule create -s default

# Run prepare directly on the existing instance.
molecule prepare -s default

# Apply role onto the test instance.
molecule converge -s default

# Inspect current state.
molecule verify -s default

# Tear down resources after inspection.
molecule destroy -s default
```

Subcommands do not always execute **only one** action. For example, `molecule converge` in current Molecule versions may run `dependency`, `create`, `prepare`, and `converge`. Inspect exact sequences beforehand with:

```bash
molecule matrix create -s default
molecule matrix converge -s default
molecule matrix destroy -s default
```

Running `molecule verify` standalone does not recreate an instance; if you already ran `destroy`, `verify` will fail because no target exists.

For deeper diagnostics:

```bash
molecule --debug test -s default
```

Never share raw debug logs containing credentials, tokens, or internal secrets.

## 15. `idempotence` vs. `verify`

**Idempotence** asks: "After applying configuration once, does re-running cause unnecessary changes?" Molecule typically re-runs converge and inspects whether pass 2 reports `changed`.

**Verify** asks: "Does the resulting state meet requirements?" A role might configure port `8081` instead of `8080` and still report `ok` on pass 2 because `8081` is already written. Here `idempotence` **passes**, yet `verify` must **fail** if asserting the expected port.

| Situation | Idempotence | Verify |
|---|---|---|
| Task always reports `changed` even when already right | Likely fails | May pass |
| Creates file with wrong content yet stays stable | May pass | Must fail if asserting expected content |
| File is right yet service is stopped | May pass | Fails if checking service state |
| File has wrong mode yet stays constant across runs | May pass | Fails if asserting mode |
| `prepare` pre-created the role's output | May pass | May **falsely pass** due to flawed test design |

Never force `changed_when: false` arbitrarily just to pass idempotence, as it hides real changes. For tasks designed to change on every run, document the intended behavior and validate it against business requirements.

## 16. Organizing Multiple Scenarios and Shared State

For a standalone role, create multiple scenario directories:

```text
my_role/
├── tasks/main.yml
└── molecule/
    ├── default/
    │   ├── molecule.yml
    │   ├── create.yml
    │   ├── prepare.yml
    │   ├── converge.yml
    │   ├── verify.yml
    │   └── destroy.yml
    └── other_os/
        ├── molecule.yml
        ├── create.yml
        ├── prepare.yml
        ├── converge.yml
        ├── verify.yml
        └── destroy.yml
```

By default, scenarios are **isolated** with separate lifecycles and state. This prevents scenario A from leaving artifacts that accidentally help scenario B pass, though it costs extra time creating multiple VMs.

Molecule supports `shared_state: true` when sharing an environment. With shared state, `default` can own create/destroy while other scenarios run prepare/converge/verify/cleanup on the shared resource. Coordinate inventories, `molecule test --all` ordering, and cleanup carefully; if every scenario destroys the environment, subsequent scenarios lose their infrastructure.

In **collections**, scenarios typically live under `extensions/molecule/<scenario>/`, optionally sharing `extensions/molecule/config.yml`. File placement and initialization commands differ from standalone roles, so follow collection-specific guidelines.

## 17. When Do You Need `side_effect` and `cleanup`?

An integration scenario may need to simulate faults: temporarily dropping database connectivity, stopping an auxiliary service, or changing upstream configuration. In such cases:

- `side_effect` injects the fault or condition to test reaction or resilience.
- `verify` confirms the system satisfies postconditions after the event.
- `cleanup` restores fixtures or deletes temporary test data.
- `destroy` deletes test infrastructure.

Example `cleanup.yml` when a scenario needs to remove its prepare fixture explicitly:

```yaml
---
- name: Clean test fixture
  hosts: molecule
  gather_facts: false
  tasks:
    - name: Remove only the prepare fixture
      ansible.builtin.file:
        path: /tmp/molecule_prepared_fixture
        state: absent
```

If added, place `cleanup` in the right slot in `test_sequence`, such as **after `verify`, before `destroy`**. Never run `cleanup` before `verify` if `verify` inspects data removed by `cleanup`.

Never simulate network outages, data deletion, or service stops on production hosts. `side_effect` scenarios must run inside sandboxes with clean recovery paths.

## 18. Phase-by-Phase Debugging and Avoiding False Passes

| Symptom | Phase to inspect first | Hint |
|---|---|---|
| Missing module `containers.podman.podman_container` | `dependency` / `create` | Check collections and `ansible-galaxy collection list` |
| `podman: command not found` | `create` / `destroy` | Install Podman on control node and verify PATH |
| Container starts yet connection fails | `create` | Check image, connection plugin, container readiness |
| `prepare` never runs despite file existing | Sequence / `prepare` | Check `molecule matrix` and file location |
| `include_role` cannot find `my_role` | `converge` | Check `roles_path`, directory structure, and role name |
| Converge succeeds yet file is wrong | `verify` | Inspect variables, target path, skipped tasks, assertions |
| Pass 2 still reports `changed` | `idempotence` | Find tasks doing restarts, shell writes, timestamps, random values |
| Verify fails with no hosts | `verify` | `create`/`converge` never ran or `destroy` already ran |
| Container lingers after failed test | `destroy` | Check permissions, resource names, cleanup sequence |
| CI fails while laptop passes | Multiple phases | Compare versions, runners, privileges, images, networking, secrets |

Troubleshooting steps:

1. Check `molecule matrix` first to confirm which actions **were actually scheduled**.
2. If `create` fails, fix images/providers, Podman, or connectivity before modifying the role.
3. If `converge` fails, fix **the real role code**, never an easier copy in the test.
4. If `verify` fails, check postconditions; never delete valid assertions just to turn tests green.
5. After investigating, clean up resources using `destroy` with exact scoping.

## 19. Molecule in Git, Pull Requests, and CI/CD

A CI pipeline can follow this sequence:

```mermaid
flowchart LR
    A["PR editing role"] --> B["Lint / syntax"]
    B --> C["Molecule test<br/>sandbox"]
    C --> D["Inspect assertions and results"]
    D --> E["Review / merge"]
    E --> F["Staging / rollout"]
```

For multi-host infrastructure, pay close attention to:

- **Isolation:** CI runners may create/delete only authorized test resources and must never point Molecule at production inventories.
- **Versioning:** keep Ansible, Molecule, collections, Python, and container images/providers consistent and verified.
- **Secrets:** use dummy fixtures; when Vault/secret backends are required, scope CI identities tightly and keep secrets out of logs and artifacts.
- **Repeatability:** keep tests independent of leftover state, run cleanup before/after, and ensure failed runs can be cleanly retried.
- **Correctness:** `verify` must check user-facing behavior rather than only `ok` task counts.
- **Boundaries:** a container test does not reproduce full systemd, kernel, networking, permissions, or production load; staging/integration testing remains necessary.

Git tracks exact role and scenario definitions; PRs explain why changes were made, and CI runs tests automatically. However, **Molecule passing does not mean immediate safe rollout to all of production**: networking, live data, OS builds, and permissions can differ from test sandboxes.

## 20. Self-Check Exercises

### Exercise 1 — `prepare` Masking Role Bugs

A role is supposed to install `nginx`, but `prepare.yml` pre-installs `nginx` and `verify.yml` checks only whether the package exists.

**Question:** Can the test produce a false pass? How do you fix it?

**Answer:** Yes. `prepare` performed the exact work under test. Move package installation into the role; `prepare` should install only test dependencies, never the target package owned by the role.

### Exercise 2 — Sequence Missing Idempotence

```yaml
scenario:
  test_sequence:
    - create
    - prepare
    - converge
    - verify
    - destroy
```

**Question:** Will `molecule test` automatically check a second `converge` pass?

**Answer:** No. `idempotence` is missing from `test_sequence`. Add `idempotence` or run an explicit repeat test and confirm via `molecule matrix`.

### Exercise 3 — Failed Verification

The role writes `hello` into the marker file while `verify` requires `configured by my_role`. When should you fix the role, and when should you update `verify`?

**Answer:** If the real requirement is `configured by my_role`, fix the role; update `verify` only when requirements legitimately changed. Never alter tests to write or accept wrong values just to pass.

### Exercise 4 — Shared State

Two scenarios share one expensive VM. Scenario A destroys the VM before Scenario B finishes verifying.

**Question:** How should this be designed?

**Answer:** Have one scenario manage the shared lifecycle with `shared_state` and an explicit execution order while other scenarios skip `destroy`. If shared state cannot be coordinated safely, give each scenario its own isolated environment.

### Quick Questions

1. How does `create` differ from `prepare`?
2. What code must `converge` invoke so tests reflect production?
3. What should `verify` inspect beyond `PLAY RECAP`?
4. Why can an idempotent role still misconfigure a host?
5. Why can standalone `molecule verify` fail after `molecule destroy`?

**Answers:** (1) `create` provisions infrastructure, `prepare` sets up preconditions. (2) The actual role/playbook under test. (3) Files, permissions, services, APIs, or real postconditions. (4) Wrong state can still remain unchanged across re-runs. (5) The test instance has been deleted, leaving no target to inspect.

## 21. Pre-CI Scenario Checklist

- [ ] Scenario has a clear goal and representative test environment.
- [ ] Inventory targets only test infrastructure with the right connection plugin.
- [ ] `create` provisions only resources owned by the scenario.
- [ ] `prepare` provides fixtures/dependencies without doing the role's primary work.
- [ ] `converge` invokes the real role/playbook under test.
- [ ] `verify` runs explicit read-only assertions and fails when unmet.
- [ ] `idempotence` is included in `test_sequence` where repeatable runs are required.
- [ ] `cleanup`/`destroy` tear down only scenario resources without touching external targets.
- [ ] `molecule matrix test` has been inspected prior to execution.
- [ ] Molecule/Ansible/collection versions and runner environments are consistently managed.
- [ ] Credentials, Vault secrets, and CI logs are protected.
- [ ] Test evidence and separate staging/rollback plans exist for production changes.

## Key Takeaways

- **A scenario** is a self-contained test unit with its own configuration and lifecycle.
- **`create → prepare → converge → verify → destroy`** is the core workflow; the actual sequence is governed by `molecule.yml`.
- **Prepare sets preconditions, converge runs real code, verify checks postconditions.** Mixing these roles causes false passes.
- **`idempotence` tests repeatability, `verify` tests correctness**; both are needed where applicable.
- **Destroy cleans only test resources**, requiring special care in cloud and shared CI environments.
- **Molecule lowers pre-deployment risk**, though it never replaces staging, change previews, and production monitoring.

### References

- [Ansible Molecule — Test a role](https://docs.ansible.com/projects/molecule/getting-started-roles/): role testing walkthrough with Podman, inventory, create/converge/verify/destroy.
- [Ansible Molecule — Workflow Reference](https://docs.ansible.com/projects/molecule/workflow/): actions, sequences, prepare, verify, idempotence, and cleanup.
- [Ansible Molecule — Configuration](https://docs.ansible.com/projects/molecule/configuration/): `scenario.test_sequence`, dependencies, Molecule variables, and `shared_state`.
- [Ansible Molecule — Command Line Reference](https://docs.ansible.com/projects/molecule/usage/): `molecule test`, `matrix`, and selecting scenarios.
- [Ansible Molecule — Test a collection](https://docs.ansible.com/projects/molecule/getting-started-collections/): `extensions/molecule` structure and collection testing.
- [Ansible — Reusing Ansible artifacts](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse.html): using roles and playbooks in Ansible.
