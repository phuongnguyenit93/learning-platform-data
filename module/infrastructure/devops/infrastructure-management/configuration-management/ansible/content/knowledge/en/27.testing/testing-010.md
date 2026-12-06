# Testing Failure Paths, Recovery, and Container Simulation Limits in Ansible

## 1. Why Must Ansible Testing Cover Failure Paths?

An infrastructure configuration playbook looks straightforward when everything goes right: hosts are reachable, packages download cleanly, configs are valid, and services start as expected. In multi-host operations, however, conditions break midway. Networks drop, package repositories return errors, config files hold invalid values, data transformation tasks fail, or a host lacks permissions. Testing only the *happy path* misses risks that directly impact system resilience.

In the **Testing** chapter of the Ansible infrastructure configuration management track, three behavioral areas require verification:

1. **Failure paths:** How does a task fail? Does Ansible continue, stop that host, or halt the entire batch? Which tasks and handlers actually execute?
2. **Recovery:** After a failure, can configuration return to a known-good state, log the incident, and stop the rollout in time? Is recovery verified against actual host state?
3. **Simulation limits:** What can containers, check mode, or test sandboxes verify, and which behaviors require VMs, staging, or near-production infrastructure?

The goal is designing tests with **explicit inputs, controlled fault injection, expected outcomes, and observable evidence**. This lesson combines a `localhost` lab requiring no root privileges with a Docker-based Molecule scenario demonstrating role testing, idempotency, drift repair, and recovery.

> **Lab safety rule:** Inject faults only inside temporary lab directories or authorized test containers. Examples that intentionally fail tasks exist solely to observe Ansible's error-handling mechanics; never run them against production inventories, shared services, or hosts holding live data.

## 2. Classifying Failures Before Writing Recovery Logic

Not every error means the same thing to Ansible:

| Scenario | Status / symptom | Behavior to recognize | Typical test |
|---|---|---|---|
| Task returns `failed` | Module fails, `assert` fails, `fail` executes, or `failed_when` evaluates true. | Tasks inside a `block` can trigger `rescue`. | Inject a failure after writing a new file and verify recovery. |
| Host `UNREACHABLE` | SSH/WinRM/PSRP cannot open a session or run modules. | Not a normal task failure; `block`'s `rescue`/`always` are **not guaranteed to run** when a host is unreachable. | Block network traffic between controller and test VM, inspect recap. |
| Syntax / task definition error | Invalid YAML, bad module name, or unparseable playbook. | Ansible aborts before entering blocks; `rescue` cannot catch it. | `--syntax-check` and `ansible-lint` before execution. |
| Task `skipped` | `when` condition is false, or excluded by tags/limit. | Not equivalent to `failed`; does not trigger `rescue`. | Run a false `when` branch and verify the task did not execute. |
| Task `changed` and `notify` fired | Change recorded, handler queued. | Handlers typically run at flush points; an unrescued failure before flush can prevent handlers from running. | Edit file, inject failure before flush, inspect service state. |
| `ignore_errors: true` | Task may report failure while play continues. | Continuing **does not prove** recovery; can mask errors that should halt rollout. | Compare against `block`/`rescue` with explicit postcondition checks. |
| Runtime variable/config error | Missing required var, wrong type, or template render failure. | Can fail before reaching recovery blocks. | Input `assert` checks and deliberate invalid-var tests. |

Per Ansible documentation, `rescue` handles tasks that enter `failed` status inside a `block`. Invalid task definitions and `UNREACHABLE` hosts do not trigger `rescue` or `always` normally; recovering unreachable hosts requires connection/orchestration handling such as `meta: clear_host_errors` when appropriate.

A playbook can show `rescued=1` in the recap and **exit with status 0** if all `rescue` tasks succeed. Therefore, tests must verify both **post-recovery system state** and the **business impact of the error**, rather than inspecting only the exit code.

## 3. Testing Layers: From Syntax to Production Environments

Do not force every check into a single container. Each layer brings distinct value and boundaries:

| Layer | Tools | What it verifies | Limitation |
|---|---|---|---|
| Static | `ansible-playbook --syntax-check`, `ansible-lint`, YAML review | Playbook syntax, basic structure, certain anti-patterns. | Runs no modules; checks neither networks nor services. |
| Change preview | `--check --diff` on lab inventory | Predicted changes from modules supporting check/diff mode. | Does not replace real installs or post-change verification; incomplete simulation in some modules. |
| Local execution | `hosts: localhost`, `connection: local` | Conditional flows, `block`/`rescue`, files, variables, assertions. | Cannot simulate SSH, systemd, reboots, or cloud APIs. |
| Role/component | Molecule + Docker/Podman | Converge, idempotency, file state, some package/process tasks, simulated drift. | Containers share host kernel and usually lack systemd/PID 1, capabilities, and VM networking. |
| Integration | Test VMs or near-production staging | SSH/WinRM, systemd, reboots, package dependencies, ACLs, networking, realistic workflows. | Higher effort/cost; still differs from production in load, topology, or data. |
| Controlled rollout | Canary, `serial`, health checks, alerting | Live behavior on real platforms, stop triggers, operator runbooks. | Cannot guarantee coverage of every rare edge case. |

Recommended order: **syntax/lint → small logic tests → role/container → VM/staging → approved canary/production**. Passing inside a container certifies only what the container can measure. For roles managing system services or kernel settings, VM/staging verification is mandatory.

```mermaid
flowchart TD
    A["Role / playbook change"] --> B["Syntax + lint"]
    B --> C["Test happy path and failure path"]
    C --> D["Molecule: converge + idempotence + verify"]
    D --> E["Molecule: side effect → drift repair → verify"]
    E --> F{"Involves host/kernel/systemd/SSH?"}
    F -->|Yes| G["VM / staging integration test"]
    F -->|No| H["Review acceptance and scope limits"]
    G --> H
    H --> I["Canary + observation before rollout"]
```

## 4. Designing a Negative-Path Testing Contract

Each test case should specify **where the fault is injected**, **expected outcome**, and **what evidence proves it**. Example for a role updating an app config file:

| Scenario | Fault injection point | Expectation | Evidence |
|---|---|---|---|
| Normal | No fault injected. | Target file gets new config; health check passes. | `slurp`/`stat`, `assert` checks. |
| Invalid app config | Syntax-validation task returns failed. | `rescue` restores old file; bad config is not used. | Before/after checksum/content comparison; logged failed task name. |
| Missing write permissions | Run under unprivileged account. | Task fails with clear error; never silently skipped. | Exit code, file owner/mode before and after. |
| Unreachable host | Block SSH to a lab VM. | Host marked `UNREACHABLE`; workflow does not assume host-side rollback ran. | `UNREACHABLE`, connection output, canary halted. |
| Notified handler then failure | Edit file then fail before flush. | Verify exact expected handler execution behavior per config. | Handler logs, service/file state. |
| Post-converge drift | Test edits file away from desired state. | Next converge restores desired state. | `changed` during repair; `verify` passes. |
| Re-run with unchanged inputs | Converge twice. | Pass 2 makes no unwanted changes. | Molecule idempotence check; recap. |
| Transient dependency outage | Mock endpoint fails then recovers. | Bounded retries then error message once exhausted. | Attempt count, endpoint status. |

Carefully separate **undoing local changes** from **continuing rollout**. Even if Ansible successfully copies back the previous file, a failed deployment check remains a critical incident—the playbook may need to **fail intentionally after recovery** so the pipeline stops. If `rescue` succeeds and returns zero, CI could mark the run green even though the new release never deployed.

## 5. `block`, `rescue`, and `always` Mechanics in Ansible

`block` groups a sequence of tasks; `rescue` handles task failures inside the block; `always` handles cleanup or reporting intended to run after the block regardless of success or failure within block semantics.

```yaml
---
- name: Illustrate error-handling structure
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Perform operation that may fail
      block:
        - name: Validate inputs
          ansible.builtin.assert:
            that:
              - candidate_version | default('') | length > 0

        - name: Simulate failure right after validation
          ansible.builtin.fail:
            msg: "Controlled failure to test rescue"
          when: inject_failure | default(false) | bool

      rescue:
        - name: Log failing task name (no secrets)
          ansible.builtin.debug:
            msg: "Caught failure at: {{ ansible_failed_task.name }}"

      always:
        - name: Report completion of block handling
          ansible.builtin.debug:
            msg: "Completed controlled execution block."
```

`ansible_failed_task.name` and `ansible_failed_result` expose failure metadata inside `rescue`. Never print full `ansible_failed_result` objects if tasks touch passwords, tokens, or sensitive configs.

Two vital caveats:

- `rescue` is **not** a universal `try/catch` guaranteed for every error. `UNREACHABLE` hosts and task definition errors can prevent recovery steps from running; when a host is unreachable, you cannot write files on it.
- Once `rescue` succeeds, Ansible considers the rescued error handled for play continuation, and `any_errors_fatal`/`max_fail_percentage` generally will not trigger for that rescued failure. If deployment failed acceptance criteria, **re-raise the failure** after recovery when policy requires halting rollout.

`always` is useful for emitting non-sensitive metadata, collecting results while connected, or cleaning temporary state that does not hinder investigation. Never delete recovery backups inside `always` before confirming the system actually returned to a safe state.

## 6. Runnable `localhost` Lab: Fault Injection and File Recovery

This example writes only inside `/tmp/ansible-failure-lab` on a Linux controller, requiring neither root nor live services. It supports two modes:

- `inject_failure=true`: writes candidate config, triggers an intentional error, restores stable content, and verifies.
- `inject_failure=false`: applies candidate config, skips rescue, and verifies the new content.

Create `playbooks/failure_path_lab.yml`:

```yaml
---
- name: Test failure path and file recovery in sandbox
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    lab_dir: /tmp/ansible-failure-lab
    inject_failure: true
    abort_after_recovery: false

  tasks:
    - name: Create lab directory
      ansible.builtin.file:
        path: "{{ lab_dir }}"
        state: directory
        mode: "0700"

    - name: Seed known initial configuration
      ansible.builtin.copy:
        content: "mode=stable\n"
        dest: "{{ lab_dir }}/app.conf"
        mode: "0600"

    - name: Initialize recovery tracking flag
      ansible.builtin.set_fact:
        rollback_executed: false

    - name: Apply candidate and exercise failure path
      block:
        - name: Back up existing file on test host
          ansible.builtin.copy:
            src: "{{ lab_dir }}/app.conf"
            dest: "{{ lab_dir }}/app.conf.bak"
            remote_src: true
            mode: "0600"

        - name: Write candidate configuration
          ansible.builtin.copy:
            content: "mode=candidate\n"
            dest: "{{ lab_dir }}/app.conf"
            mode: "0600"

        - name: Inject controlled failure
          ansible.builtin.fail:
            msg: "Simulated failure after writing candidate."
          when: inject_failure | bool

        - name: Verify candidate configuration is valid
          ansible.builtin.command:
            argv:
              - grep
              - -Fxq
              - mode=candidate
              - "{{ lab_dir }}/app.conf"
          changed_when: false

      rescue:
        - name: Restore from created backup
          ansible.builtin.copy:
            src: "{{ lab_dir }}/app.conf.bak"
            dest: "{{ lab_dir }}/app.conf"
            remote_src: true
            mode: "0600"

        - name: Record that recovery branch executed
          ansible.builtin.set_fact:
            rollback_executed: true

        - name: Halt pipeline if policy requires failure after rollback
          ansible.builtin.fail:
            msg: "Restored previous config; candidate deployment failed."
          when: abort_after_recovery | bool

      always:
        - name: Confirm configuration file still exists after block
          ansible.builtin.stat:
            path: "{{ lab_dir }}/app.conf"
          register: config_stat

        - name: Assert post-block file presence
          ansible.builtin.assert:
            that:
              - config_stat.stat.exists
              - config_stat.stat.isreg

    - name: Read back actual file contents
      ansible.builtin.slurp:
        src: "{{ lab_dir }}/app.conf"
      register: config_after

    - name: Assert expected state matches test scenario
      ansible.builtin.assert:
        that:
          - >-
            (config_after.content | b64decode | trim) ==
            ('mode=stable' if inject_failure | bool else 'mode=candidate')
          - (rollback_executed | bool) == (inject_failure | bool)
        success_msg: "File state and execution branch match the scenario."
```

Lab notes:

1. `copy.remote_src: true` reads an **existing file on the target host** (here localhost). `app.conf.bak` must succeed **before** writing the candidate.
2. `fail` simulates an intentional post-write error to exercise `rescue`. It does not simulate power loss, SSH drop, or OS crashes.
3. `slurp` reads base64 content; `b64decode` with `trim` compares against the expected state. The test verifies the **final file state**, not just a rescue message.
4. `abort_after_recovery: false` lets the lab reach the final assertions. Setting `true` intentionally fails the play **after restoring**, skipping post-block assertions—matching production pipelines that halt rollout on failed deploys.
5. The seed task resets `mode=stable` before every run. That is an **intentional fixture reset** for repeatability, so do not treat this playbook as an idempotence test. The Molecule section below tests idempotency separately.

Run on a Linux controller:

```bash
# Failure scenario: rescue restores mode=stable and test passes.
ansible-playbook -i localhost, playbooks/failure_path_lab.yml

# Success scenario: rescue skipped, file becomes mode=candidate.
ansible-playbook -i localhost, playbooks/failure_path_lab.yml \
  -e inject_failure=false

# Strict policy scenario: rollback succeeds yet play must fail.
ansible-playbook -i localhost, playbooks/failure_path_lab.yml \
  -e inject_failure=true -e abort_after_recovery=true
```

In the third run, a failed play exit is **expected by the negative test**, yet you must still confirm the file was restored via an independent read-only check since trailing assertions did not run:

```bash
cat /tmp/ansible-failure-lab/app.conf
# Expected: mode=stable
```

In real projects, replace the simulated `fail` with real config validation (such as an app syntax-check command) and replace the lab folder with managed paths backed by tested restore procedures. Files that did not exist previously, special ACLs, SELinux contexts, or external app state require dedicated rollback design; this example covers restoring **one existing file**.

## 7. Defining Failures and Testing Retries

Not every module defaults to the right business failure rules. `failed_when` defines when task output counts as failed per application logic, while `changed_when` adjusts change reporting for read-only checks.

Example running a validator returning non-zero on error:

```yaml
- name: Run configuration validator tool
  ansible.builtin.command:
    argv:
      - /usr/local/bin/my-service
      - --check-config
      - /etc/my-service/app.conf
  register: config_validation
  changed_when: false
  failed_when: config_validation.rc != 0
```

Paths are illustrative; actual binaries and files must exist on the system. Never apply `failed_when: false` as a blanket rule, which suppresses genuine verification errors.

For dependencies needing brief startup time, use `until` with bounded retries:

```yaml
- name: Probe endpoint within bounded startup window
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    status_code: 200
    return_content: false
  register: health
  retries: 6
  delay: 5
  until: health.status | default(0) == 200
```

If retries exhaust without meeting the condition, the task still fails. This is essential: retries handle **transient startup transitions**, not permanently broken systems. Size timeouts to SLOs and application behavior; never spin indefinitely.

To test retry exhaustion in a lab, point to a mock HTTP endpoint returning 503 and verify attempt counts, elapsed timeout, and failure signals. Never block production services or hammer real third-party APIs to force failure tests.

## 8. Handlers, Post-Notify Failures, and Rollout Stop Signals

Ansible normally runs handlers at specific points after tasks/roles or upon `meta: flush_handlers`. A task with `notify` queues its handler only when it reports `changed`. If an unrescued task fails on the host before handlers flush, queued handlers generally will not execute.

```yaml
---
- name: Illustrate notify order and failure
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Modify lab configuration file
      ansible.builtin.copy:
        content: "feature=enabled\n"
        dest: /tmp/ansible-handler-lab.conf
        mode: "0600"
      notify: Signal configuration applied

    - name: Inject controlled test failure
      ansible.builtin.fail:
        msg: "Simulated failure after notify."
      when: inject_failure | default(false) | bool

  handlers:
    - name: Signal configuration applied
      ansible.builtin.debug:
        msg: "Executed handler for modified configuration."
```

Run with `inject_failure=true` to observe whether the handler fires. Note: a second pass with unchanged file content reports no `changed` and therefore skips notifying even without failures; to test handlers reliably, **reset the fixture** or vary content deliberately before each run.

You can force queued handlers to run despite task failures via `--force-handlers` or `force_handlers: true` on the play. However, **`force_handlers` cannot execute handlers on an unreachable host**. For services like Nginx, forcing a restart when configuration hasn't been validated can worsen outages; validate configs and verify restores before reloading or restarting.

Inside `rescue`, `meta: flush_handlers` flushes queued handlers after files are restored, though it flushes **all pending handlers in the play**, not just one role's handler. Design ordering and conditionals carefully in multi-role plays.

`any_errors_fatal: true` halts other hosts/batches upon an unhandled error; `serial: 1` restricts rollout to one host at a time. Neither option **automatically rolls back** already-changed hosts, and errors caught cleanly by `rescue` generally do not halt the batch. If policy requires "any failed deploy stops further hosts", return failure after recovery and verification.

## 9. How Molecule Tests Roles and Failure Paths

**Molecule** structures Ansible role/playbook test lifecycles. A *scenario* creates a temporary target, runs the role, checks idempotency, injects controlled faults or drift, verifies state, and tears down the environment.

| Action | Purpose | What to verify |
|---|---|---|
| `dependency` | Install dependent roles/collections. | Right libraries, versions, and modules. |
| `create` | Provision test container or VM. | Target exists and connection plugin works. |
| `prepare` | Seed test data and preconditions. | Explicit, repeatable fixtures. |
| `converge` | Run role/playbook under test. | Reaches desired state. |
| `idempotence` | Re-run with unchanged inputs. | No redundant changes produced. |
| `side_effect` | Intentionally inject drift, outage, or controlled failure. | Simulated interference actually took effect. |
| `verify` | Inspect state on host/container. | Postconditions pass via `assert`/test tools. |
| `cleanup` and `destroy` | Clean up test resources. | No lingering instances, volumes, or leftover state. |

A test sequence can look like:

```text
dependency → destroy → create → converge → idempotence
                         ↓
                      verify
                         ↓
             side_effect (inject drift)
                         ↓
              converge → idempotence → verify → destroy
```

Two Molecule config generations appear in documentation: legacy driver syntax and current **Ansible-native** syntax. You can manage Docker via `create.yml`/`destroy.yml` playbooks using `community.docker` without necessarily installing an extra Molecule Docker driver plugin. When adapting examples, check [Molecule Workflow](https://docs.ansible.com/projects/molecule/workflow/) and your project's `molecule --version` to avoid mixing incompatible schemas.

Verify prerequisites on a Linux controller with Ansible, Molecule, Docker daemon, and Docker access:

```bash
ansible --version
molecule --version
molecule --help
docker version
ansible-galaxy collection list community.docker
```

`community.docker` is an external collection not bundled in `ansible-core`. The `community.docker.docker` plugin invokes the Docker CLI to run tasks inside containers, requiring Docker CLI and daemon access on the runner. Docker socket access grants high host privileges: run only on managed test runners.

## 10. Full Docker Molecule Scenario: Converge, Idempotence, Drift Injection, and Recovery

Let's create a sample role `safe_config` enforcing one desired state: `/tmp/safe_config.conf` inside the container must contain `mode=stable`. The scenario runs the role twice, injects drift (`mode=drift`), and re-runs the role to prove self-healing.

### 10.1. Project Structure

```text
safe_config/
├── tasks/
│   └── main.yml
└── molecule/
    └── default/
        ├── molecule.yml
        ├── requirements.yml
        ├── inventory/
        │   └── hosts.yml
        ├── create.yml
        ├── destroy.yml
        ├── converge.yml
        ├── side_effect.yml
        └── verify.yml
```

`tasks/main.yml`:

```yaml
---
- name: Keep sample configuration in desired state
  ansible.builtin.copy:
    content: "mode=stable\n"
    dest: /tmp/safe_config.conf
    mode: "0644"
```

Because this uses `copy`, unchanged content and permissions report `ok` instead of `changed` on subsequent passes. It needs neither systemd nor root, suiting a minimal container.

### 10.2. Ansible-Native Molecule Configuration

`molecule/default/molecule.yml`:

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
    - create
    - converge
    - idempotence
    - verify
    - side_effect
    - converge
    - idempotence
    - verify
    - destroy
```

`molecule/default/requirements.yml`:

```yaml
---
collections:
  - name: community.docker
```

`molecule/default/inventory/hosts.yml`:

```yaml
---
all:
  children:
    molecule:
      hosts:
        molecule-python:
          ansible_connection: community.docker.docker
          ansible_python_interpreter: /usr/local/bin/python
          container_image: python:3.12-slim-bookworm
```

`MOLECULE_PROJECT_DIRECTORY` points to `safe_config` here, so `roles_path` points to its parent directory. `MOLECULE_SCENARIO_DIRECTORY` locates the scenario's requirements file. The inventory names the container `molecule-python` for the connection plugin to target.

`python:3.12-slim-bookworm` includes Python for `copy` and `slurp`; in production CI, pin an approved image digest for reproducibility. Never assume this image includes systemd, SSH, apt services, or a dedicated kernel.

### 10.3. Provisioning and Removing Containers via Playbooks

`molecule/default/create.yml`:

```yaml
---
- name: Create test container
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Ensure Molecule container is running
      community.docker.docker_container:
        name: "{{ item }}"
        image: "{{ hostvars[item].container_image }}"
        command: sleep infinity
        state: started
      loop: "{{ groups['molecule'] }}"

    - name: Wait until connection plugin can execute tasks
      ansible.builtin.wait_for_connection:
        timeout: 45
      delegate_to: "{{ item }}"
      loop: "{{ groups['molecule'] }}"
```

`molecule/default/destroy.yml`:

```yaml
---
- name: Remove scenario-owned test container
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Stop and remove container
      community.docker.docker_container:
        name: "{{ item }}"
        state: absent
      loop: "{{ groups['molecule'] }}"
```

These tasks talk to the Docker API from the controller. `community.docker.docker` runs modules via Docker CLI inside the container, **requiring no SSH daemon**. `wait_for_connection` confirms real task execution rather than equating `started` with readiness.

### 10.4. Running the Role and Verifying State

`molecule/default/converge.yml`:

```yaml
---
- name: Apply role onto container
  hosts: molecule
  gather_facts: false

  roles:
    - safe_config
```

`molecule/default/verify.yml`:

```yaml
---
- name: Verify target file has expected content
  hosts: molecule
  gather_facts: false

  tasks:
    - name: Read configuration file content from container
      ansible.builtin.slurp:
        src: /tmp/safe_config.conf
      register: file_result

    - name: Confirm desired state
      ansible.builtin.assert:
        that:
          - (file_result.content | b64decode | trim) == 'mode=stable'
        fail_msg: "Configuration file is not at mode=stable."
```

`verify` must inspect the **actual file**. A `debug` task printing "role ran" proves nothing about the file.

### 10.5. Side Effect: Injecting Drift to Test Reconciliation

`molecule/default/side_effect.yml`:

```yaml
---
- name: Inject drift in test environment
  hosts: molecule
  gather_facts: false

  tasks:
    - name: Intentionally set file to wrong state
      ansible.builtin.copy:
        content: "mode=drift\n"
        dest: /tmp/safe_config.conf
        mode: "0644"

    - name: Read back file after injecting drift
      ansible.builtin.slurp:
        src: /tmp/safe_config.conf
      register: drift_result

    - name: Confirm drift was injected successfully
      ansible.builtin.assert:
        that:
          - (drift_result.content | b64decode | trim) == 'mode=drift'
```

The test sequence serves two goals:

1. Initial `converge` sets the file correctly; `idempotence` confirms pass 2 makes no changes.
2. `side_effect` corrupts the file; the subsequent `converge` restores `mode=stable`, followed by `idempotence` and `verify` confirming stability.

This tests **drift repair**, which differs from **rolling back a broken candidate deployment** in Section 6. Production roles need both capabilities, so test each mechanism independently.

### 10.6. Execution Commands and Conclusion Limits

From the `safe_config` directory:

```bash
# Inspect configured workflow.
molecule matrix test

# Run full scenario.
molecule test

# For diagnostics in a test runner.
molecule --debug test
```

Molecule accepts `-s default` or `--scenario-name default` when selecting scenarios; verify exact flags with `molecule --help` for your version.

The test passes when the container starts and connects, `converge` writes the file, `idempotence` passes, `side_effect` genuinely corrupts the file, the second `converge` repairs it, `verify` passes, and `destroy` removes the container. On failure, diagnose the exact layer: missing Docker daemon/CLI, image pull, socket permissions, collection version, role name, inventory, or role code.

Passing this test **proves only the logic measured inside this container**—it never certifies systemd services, reboots, multi-host networking, or production cloud IAM.

## 11. Simulation Limits: Where Containers Differ from VMs

Containers isolate execution via namespaces, cgroups, and capabilities while commonly **sharing the host kernel**. Most images run a single foreground process rather than booting a full OS. Consequently, file-oriented roles test well in containers, whereas service/boot/kernel roles require richer environments.

| Topic | What containers typically verify | What needs VMs, staging, or integration envs |
|---|---|---|
| Files and templates | `copy`, `template`, Jinja2 vars, modes, checksums. | SELinux/AppArmor, complex ACLs, NFS/SMB mounts, real persistent storage. |
| OS packages | Basic apt/dnf tasks in images containing a package manager. | Package/kernel upgrades, service dependencies, reboots, real OS images. |
| Services/handlers | Notify flows and error handling; simple daemons without init. | `systemd` PID 1, socket activation, unit dependencies, post-reboot recovery. |
| Networking | Container-internal HTTP or test networks. | Host/VPC firewalls, routing, VPNs, load balancers, real DNS/TLS, network partitions. |
| Kernel and devices | Userspace logic, syscalls allowed to containers. | Kernel modules, udev, host sysctl, devices, cgroups, real reboots. |
| SSH/WinRM | Standalone daemons for partial testing. | Kerberos/AD, UAC, host keys/WinRM policies, multi-zone permissions and routing. |
| Cloud APIs | Mocks/stubs, parameter and branch checks. | IAM, quotas, eventual consistency, fault domains, real costs, provider errors. |
| High availability | Small simulated components/networks. | Quorum, fencing, stateful failover, availability-zone loss, persistent volumes. |

**Systemd example:** `python:3.12-slim-bookworm` running `sleep infinity` lacks systemd as PID 1. `ansible.builtin.systemd_service` will report that the host was not booted with systemd. That reflects a **container fixture limitation**, not a bug on an Ubuntu VM running systemd. To test unit/restart logic, use VMs or properly evaluated init/cgroup-enabled containers.

Running containers with `--privileged` may make some tests pass while exposing broad host access. Never enable privileged mode by default across scenarios. Especially on CI runners, mounting the Docker socket or running privileged containers can let jobs take over the runner host; enforce least privilege.

## 12. Check Mode, Diff Mode, and Differences from Rollback

`ansible-playbook --check` asks supporting modules to **predict changes**. `--diff` displays before/after diffs where supported. They help assess impact before rollout, yet never replace real Molecule or VM runs.

```bash
ansible-playbook -i inventories/lab.ini playbooks/site.yml \
  --syntax-check

ansible-playbook -i inventories/lab.ini playbooks/site.yml \
  --check --diff --limit lab-01
```

Limitations to capture in your test plan:

- Modules lacking check-mode support may skip or report no changes, leaving downstream `register` tasks without real-run data.
- Tasks with explicit `check_mode: false` **execute for real** even under `--check`. Audit exceptions carefully.
- `--diff` can expose passwords, tokens, or config contents in logs. Use `diff: false` and `no_log: true` on secret-bearing tasks and protect runner logs.
- Check mode cannot prove successful reboots, database rollbacks, service recovery, or real dependency retries.
- Never treat `changed=0` in check mode as proof that all hosts are compliant; accuracy depends on each module's support.

Example secret-handling task:

```yaml
- name: Update configuration containing token
  ansible.builtin.template:
    src: app.secret.conf.j2
    dest: /etc/my-app/secret.conf
    owner: root
    group: root
    mode: "0600"
  no_log: true
  diff: false
```

`app.secret.conf.j2`, `/etc/my-app`, and test secrets must belong to an appropriate test environment; this illustrates design rather than a default lab task. Vault protects secrets at rest, not automatically across every decrypted log or output artifact.

## 13. Retry, Rollback, and Reconciliation: Three Distinct Outcomes

- **Retry:** re-attempting a transient failure within bounded counts and delays, e.g., an endpoint returning 503 while starting up.
- **Rollback:** restoring prior files, apps, or configurations when a new change fails. Restoring files does not automatically revert database migrations or package upgrades.
- **Recovery:** bringing a service back to a safe state via rollback, failover, restarts, or dependency fixes.
- **Reconciliation:** re-applying desired state to correct manual drift or external interference, as in Section 10's Molecule scenario.

```mermaid
flowchart TD
    A["Apply change"] --> B{"Health check passes?"}
    B -->|Yes| C["Record successful release"]
    B -->|No| D{"Potentially transient?"}
    D -->|Yes| E["Bounded retry"]
    E --> B
    D -->|No| F["Verified recovery / rollback"]
    F --> G{"System back to safe state?"}
    G -->|Yes| H["Report deploy failed, halt rollout if policy requires"]
    G -->|No| I["Raise incident, do not proceed"]
```

If a role rolls back a config file after running a backward-incompatible schema migration, copying back a backup file is not enough. Test plans must document hard-to-reverse side effects: package upgrades, resource deletions, secret rotations, firewall edits, traffic shifts, databases, and persistent volumes.

After rollback, verify **postconditions** with real measurements (config syntax, service state, HTTP health, file modes, data integrity). A `copy` task reporting `changed` proves only that the module updated a file, not that the service recovered.

## 14. Testing `UNREACHABLE` Differs from Normal Task Failures

A host becomes `UNREACHABLE` when the connection plugin cannot establish or use SSH/WinRM/PSRP. Never simulate this with `ansible.builtin.fail`: `fail` produces a **task failure**, whereas unreachable is a **connection failure**.

In an isolated lab VM, you can test unreachable behavior via an invalid inventory port/host or a test-only firewall rule. Observe:

1. The host task reports `UNREACHABLE`, and subsequent tasks cannot run normally on that host.
2. `rescue`/`always` **are not guaranteed to run** because modules can no longer execute on the host.
3. `ansible.builtin.wait_for_connection` can wait within a bounded window for connectivity to return, failing cleanly on timeout.
4. `meta: clear_host_errors` lets failed/unreachable hosts participate in later tasks/plays **after** the underlying connection issue is fixed; it never opens firewalls or fixes credentials itself.
5. Orchestrators/CI must record the failure and halt rollout per policy without depending on disconnected hosts running reporting tasks.

Example play for a test VM:

```yaml
---
- name: Configure only after host is genuinely reachable
  hosts: lab_hosts
  gather_facts: false

  tasks:
    - name: Wait until Ansible can execute modules on host
      ansible.builtin.wait_for_connection:
        timeout: 60
        sleep: 5

    - name: Apply role after connection succeeds
      ansible.builtin.include_role:
        name: app_baseline
```

`lab_hosts` and `app_baseline` are illustrative and must exist in your lab inventory/repository. `wait_for_connection` does not repair networks or SSH; it only waits until connectivity works. Never put `ignore_unreachable: true` across a whole play just to push forward with unverified hosts.

Across multi-host fleets, use `serial`/canaries to cap blast radius. Never disable SSH, WinRM, or firewalls in production to test unreachable branches; maintain out-of-band recovery whenever testing network failures on VMs.

## 15. Test Matrix for Multi-Host Deployment Roles

A practical test suite varies high-risk axes:

| Axis | Recommended cases | Measurements |
|---|---|---|
| OS/version | Supported Ubuntu/Debian or RHEL; oldest supported and newest target. | Right package manager/modules selected; config actually works. |
| Inventory | Single host, canary, multi-host group, staging config. | No stray hosts touched; `--limit` and `serial` enforce scope. |
| Privileges | With and without `become`; wrong file ACLs or service accounts. | Tasks fail clearly rather than continuing with insufficient rights. |
| Input data | Valid vars, missing vars, wrong types, missing source files. | Clear `assert` validation without corrupting prior state. |
| Idempotency | Single converge and two consecutive converges. | Pass 2 makes zero changes when inputs stay constant. |
| Failure paths | Broken config, non-zero command rc, 503 dependency, timeouts. | `rescue`/retries/stop rollout match contract. |
| Recovery | Backup present, backup missing, failed rollback, rollback passes while release fails. | Postconditions checked; failure status still accurately reported. |
| Secrets | Vault variables, sensitive templates, callbacks, diff mode. | No passwords/tokens in logs or artifacts; strict file modes. |
| Connectivity | Container/local, VM SSH/WinRM, unreachable host. | Distinguishes connection failures from module failures. |
| Concurrent rollout | First host fails, mid-batch host fails, final host passes. | Stop conditions and alert recipients are accurate. |

You do not need a full Cartesian product for a small role. Prioritize by **severity and likelihood**. A static-file role focuses on `template`, permissions, and idempotency; an Nginx role adds `nginx -t`, reload handlers, HTTP health, and rollback on a real service host.

Every test run should record commit/role version, collection/Ansible versions, image digest or VM template, non-secret inputs, injected faults, assertion outcomes, duration, exit status, and cleanup state. If tests pass only after inflating timeouts dramatically, investigate environment issues before raising production timeouts.

## 16. Integrating Failure-Path Testing into CI/CD

A pipeline can layer gates by test depth:

```text
Pull request
  ├─ Gate 1: YAML, --syntax-check, ansible-lint
  ├─ Gate 2: Unit/logic tests (localhost + assert)
  ├─ Gate 3: Molecule container
  │    ├─ converge
  │    ├─ idempotence
  │    ├─ side_effect
  │    └─ verify
  ├─ Gate 4: VM/staging integration
  │    ├─ SSH / WinRM / privileges
  │    ├─ services + reboots / networking
  │    └─ real failure + recovery
  └─ Gate 5: Approved canary → batched rollout
```

Each gate requires **explicit acceptance criteria**. Controlled injected errors may appear in logs, yet tests pass only when postconditions hold. Unintended errors must halt the pipeline. Never use top-level `ignore_errors: true` to force all scenarios green.

CI security and operations:

- Use isolated Docker runners with minimal privileges; never mount SSH private keys or Docker sockets into containers unless strictly required and risk-assessed.
- Pin image, collection, and Ansible versions; upgrade deliberately and record outcomes.
- Issue ephemeral cloud/IAM credentials scoped solely to test accounts and resources when integration tests hit real APIs.
- Keep lab/staging inventories strictly isolated from production; run `--list-hosts` before mutating steps.
- Clean up containers, volumes, and cloud resources after runs; maintain run-ID sweeping for crashed runners to prevent leaks and runaway costs.
- Store artifacts and logs with proper access controls, never exposing Vault secrets, SSH keys, or rendered sensitive values.

One crucial stop condition: if a negative test confirms old config rolled back cleanly while the candidate deployment failed, pipeline status must follow **release policy**. In most rollouts, halt deploying the failing candidate even though recovery succeeded; never equate "rescued" with "new release succeeded".

## 17. Common Testing Pitfalls

| Symptom | Possible cause | Fix |
|---|---|---|
| Molecule cannot find role | `roles_path` or role name mismatches scenario layout. | Check path relative to `MOLECULE_PROJECT_DIRECTORY` and role call. |
| Container runs yet `copy` fails on Python | Image lacks compatible interpreter or wrong `ansible_python_interpreter`. | Use an image with Python and match interpreter in inventory. |
| Systemd task fails in container | No `systemd` as PID 1 or missing cgroup setup. | Use VMs/integration tests for services instead of forcing everything into containers. |
| `idempotence` reports `changed` on pass 2 | `shell` always `changed`, volatile timestamps in templates, non-declarative tasks. | Fix root cause using idempotent modules and accurate `changed_when`. |
| Drift test passes even when role didn't fix file | `verify` inspected logs instead of final file. | Read real state via `slurp`/`stat` and `assert`. |
| `rescue` skipped after SSH loss | Host is `UNREACHABLE`, not a standard task failure. | Handle from controller, distinguishing connection vs. module errors. |
| CI passes despite failed app change | Successful `rescue` cleared error per default play flow. | Re-raise failure after rollback and verification to stop pipeline. |
| `--check` passes yet real run fails | Check mode incomplete or dependencies appear only on real changes. | Run in lab/VMs and canaries; never equate check mode with real success. |
| `--diff` leaks secrets | Secret-bearing template printed in output. | Combine Vault + `diff: false` + `no_log` + artifact ACLs. |
| Tests hang indefinitely | Unbounded retries/timeouts or swallowed failures. | Enforce retry/time budgets and explicit fail conditions. |
| Container test affects CI host | Runner has Docker socket, `--privileged`, or out-of-scope mounts. | Drop privileges, isolate runners, use VMs when capabilities are needed. |
| File restore passes yet app remains broken | Restored file without validating, reloading, or checking dependencies. | Add postcondition checks and incident procedures for incomplete recovery. |

## 18. Hands-On Exercises

**Exercise A — Negative path on `localhost`.** Run `failure_path_lab.yml` with `inject_failure=true` and `false`. Record `app.conf` content and `rollback_executed` each time. Enable `abort_after_recovery=true` to observe a successful rollback where the play still fails.

**Exercise B — Distinguishing `failed` from `unreachable`.** Design two tests: `ansible.builtin.fail` inside a `block`, and an unreachable SSH host in a lab VM. Predict how `rescue`/`always` and recaps differ. Explain why the second case cannot be treated as a successful rollback.

**Exercise C — Molecule verification.** Build role `safe_config` and the Docker scenario from Section 10. Run `molecule test`. Then break the role so it no longer restores `mode=stable` after drift; verify must fail. Restore the role and re-test.

**Exercise D — Container limits.** A role creates a systemd unit file, enables the service, and requires a reboot. List what can be tested in a standard container versus what requires a VM. Explain why enabling privileged containers indiscriminately is unsafe.

**Exercise E — Handlers and policy.** Configure a `copy` task with `notify`, then inject a failure before handlers flush. Compare behavior with and without `--force-handlers`. Discuss why forcing a live service reload with an unvalidated config file is risky.

**Exercise F — Multi-host rollout.** A three-host group runs with `serial: 1`; the canary fails, rolls back cleanly, yet the new release is rejected. Design the pipeline signal to skip remaining hosts and specify what diagnostics to archive for on-call operators.

**Self-Assessment Questions:**

1. Why is happy-path-only testing insufficient for infrastructure playbooks?
2. Which error types does `block`/`rescue` handle, and why isn't it a connection-loss recovery tool?
3. When must a playbook still fail after rollback succeeds?
4. How does `idempotence` differ from `drift repair` and `rollback`?
5. Why should `side_effect` include assertions confirming the fault fixture took effect?
6. Which limitations prevent Docker containers from replacing VMs for services and reboots?
7. Why can't `--check --diff` replace execution tests?
8. Why must `retries`/`delay` be bounded when probing unhealthy endpoints?
9. When can `force_handlers` help, and what are its risks?
10. What measurements prove a system has genuinely recovered?

## 19. References

- [Ansible Community Documentation — Blocks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_blocks.html): `block`, `rescue`, `always`, `ansible_failed_task`, and `ansible_failed_result`.
- [Ansible Community Documentation — Error handling](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html): `failed_when`, `ignore_unreachable`, `clear_host_errors`, and handlers on failed hosts.
- [Ansible Community Documentation — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): simulation conditions and limits.
- [Ansible Molecule — Workflow Reference](https://docs.ansible.com/projects/molecule/workflow/): `create`, `converge`, `idempotence`, `side_effect`, and `verify` lifecycle.
- [Ansible Molecule — Test a role](https://docs.ansible.com/projects/molecule/getting-started-roles/): scenario layout, inventory configuration, test sequence, and verify.
- [Ansible Molecule — Using Docker containers](https://docs.ansible.com/projects/molecule/examples/docker/): provisioning Docker test instances via Ansible playbooks.
- [Ansible Molecule — Configuration](https://docs.ansible.com/projects/molecule/configuration/): customizing test sequences, multiple side effects, and verify steps.
- [Ansible Community Documentation — community.docker.docker connection](https://docs.ansible.com/projects/ansible/latest/collections/community/docker/docker_connection.html): executing tasks inside containers via Docker CLI.
- [Ansible Community Documentation — community.docker.docker_container](https://docs.ansible.com/projects/ansible/latest/collections/community/docker/docker_container_module.html): managing test Docker container lifecycles.
- [Ansible Community Documentation — wait_for_connection](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/wait_for_connection_module.html): waiting for real Ansible connectivity.

**Key takeaway:** Ansible testing must encompass happy paths, controlled failures, verified recovery, and rollout stop signals. Molecule with containers speeds up testing role logic, idempotency, and drift repair; requirements involving systemd, kernels, system privileges, connectivity, and reboots must be verified on VMs or suitable integration environments prior to multi-host deployment.
