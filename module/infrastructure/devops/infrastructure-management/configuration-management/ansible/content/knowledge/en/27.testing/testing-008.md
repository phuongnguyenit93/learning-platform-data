# Testing Idempotence in Molecule and Evaluating Intentional Exceptions

> **Chapter:** Testing  
> **Module scope:** `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE` — mastering infrastructure configuration automation with inventories, connections, playbooks, modules, and Jinja2 variables; structuring roles/collections, protecting secrets with Ansible Vault, validating changes before execution, and operating multi-host fleets consistently.

## 1. Context: Re-Running a Playbook Must Not Cause Unexpected Changes

An Ansible role setting up an application may install packages, create service accounts, write config files, and ensure the service is running. The first run naturally makes real changes. On re-runs with **identical inputs and an already-converged state**, most configuration tasks should report `ok` and leave the system untouched.

This property is **idempotency**: re-applying the same configuration makes no further changes to the desired state. It can be expressed as:

~~~text
Desired configuration: D
Initial state: S0

converge(S0, D) = S1
converge(S1, D) = S1

First run: may make changes.
Subsequent runs: absent drift or new inputs, no changes needed.
~~~

In practice, however, some operations **intentionally produce side effects on every call**: emitting audit events, running release-triggered data migrations, rotating credentials on demand, or performing deliberate maintenance restarts. Those activities must be distinguished from idempotency bugs and governed by separate acceptance criteria.

**Molecule** orchestrates the test lifecycle for Ansible roles, playbooks, and collections in isolated environments. Molecule's `idempotence` step relies on Ansible's change-reporting mechanism: it re-runs `converge` and fails if any task reports `changed`. Thus testing idempotency goes beyond "running twice"—it requires **interpreting reported changes accurately** and proving the final state is right.

### Lesson Objectives

- Understand idempotency at the task, role, and Molecule scenario levels.
- Configure a scenario combining `converge`, `idempotence`, and `verify`.
- Build an easily observable sample role: changing on pass 1, `changed=0` on pass 2.
- Detect tasks reporting changes inaccurately or mutating state on every run.
- Use declarative modules, `changed_when`, `creates/removes`, handlers, and conditionals properly.
- Evaluate **intentional, scoped, verified** exceptions rather than ignoring failures.
- Combine Molecule with inventories, roles, collections, Vault, and multi-host rollout checks.

## 2. Idempotency: Three Questions Never to Confuse

### 2.1. Did the Task Actually Modify System State?

Consider a declarative task:

~~~yaml
- name: Ensure application directory exists
  ansible.builtin.file:
    path: /opt/myapp
    state: directory
    owner: root
    group: root
    mode: "0755"
~~~

Pass 1 creates the directory and reports `changed`; pass 2 with unchanged owner/mode reports `ok`. If someone changes the mode to `0777` between passes, the role reports `changed` to restore `0755`: that change is **correct**, not an idempotency bug, because the pre-run state input differed.

### 2.2. Did Ansible Report `changed` Accurately?

A read-only command such as `cat` or `java -version` invoked via `ansible.builtin.command` still gets marked `changed` by Ansible by default. That breaks Molecule's idempotence check even though the host was untouched.

~~~yaml
- name: Read Java version (read-only)
  ansible.builtin.command: /usr/bin/java -version
  register: java_version
  changed_when: false
~~~

`changed_when: false` is appropriate **because the command is strictly read-only**. Putting `changed_when: false` on a task that **actually writes files or mutates state** hides observability: Molecule turns green while the host keeps changing. That creates a **false negative**, not an idempotency fix.

### 2.3. Does the Final State Meet Requirements?

`changed=0` does not mean the configuration is right. A role might do nothing on both passes due to an inverted `when`, invalid variables, or omitted tasks. Molecule needs `verify` to validate outcomes independently, checking:

- Configuration files exist with expected content and permissions.
- Services are in the expected state.
- System accounts have the required groups or shells.
- Application endpoints satisfy defined test criteria.

| State after converge | Pass 2 `changed` | `verify` | Interpretation |
|---|---:|---|---|
| System matches target state | 0 | PASS | Both idempotency and correctness verified in scenario |
| System matches target state | Greater than 0 | PASS | Redundant mutation or inaccurate `changed` reporting; investigate |
| System in wrong state | 0 | FAIL | Possible logic bug or skipped tasks; `changed=0` is insufficient |
| System in wrong state | Greater than 0 | FAIL | Configuration unstable and/or desired state unmet |

## 3. How Does Molecule Test Idempotency?

A Molecule scenario structures actions as follows:

~~~mermaid
flowchart LR
    A["create\nProvision lab env"] --> B["prepare\nSet up test fixtures"]
    B --> C["converge\nApply role"]
    C --> D["idempotence\nRe-apply, require changed=0"]
    D --> E["verify\nCheck final state"]
    E --> F["destroy\nClean up lab env"]
~~~

Full sequences can also include `dependency`, `syntax`, `cleanup`, and `side_effect`. **Exact action order and availability depend on scenario configuration and Molecule version**, so never memorize a single fixed sequence for every repository.

### 3.1. Meaning of Each Action

| Action | Performs | Mutates environment state? |
|---|---|---|
| `dependency` | Installs required roles/collections for scenario | May update controller environment |
| `create` | Creates test instances/containers/VMs | Yes |
| `prepare` | Sets up preconditions and fixtures | Yes |
| `converge` | Applies role/playbook under test | Usually on first pass |
| `idempotence` | Re-runs converge logic and inspects change reports | Expected to make no changes |
| `verify` | Runs assertions/tests to prove outcomes | Should be read-only and drift-free |
| `side_effect` | Simulates events or mutations for testing | Intentional |
| `cleanup`, `destroy` | Removes test resources | Yes |

**Core principle:** Molecule does not scan the entire filesystem to prove nothing changed. It relies on Ansible's per-task `changed` reports. When false positives or false negatives occur, inspect how the underlying task reports `changed`.

### 3.2. Distinguishing Check Types

- `molecule syntax`: catches syntax issues and role/module resolution errors; does not verify host state.
- `molecule converge`: applies the role to the test environment; may report changes on pass 1.
- `molecule idempotence`: checks that re-running reports zero changes; requires an already-converged environment.
- `molecule verify`: executes outcome assertions.
- `molecule test`: runs the full sequence configured by the scenario.

Run commands directly from the role directory:

~~~bash
molecule test -s default

# While iterating with an already-created test environment:
molecule converge -s default
molecule idempotence -s default
molecule verify -s default

# View actions scheduled for test
molecule matrix test -s default
~~~

These commands assume the right Molecule version is installed and scenario `default` exists. Use standalone `molecule idempotence` only when the instance is already converged; for repeatable end-to-end CI runs, use `molecule test` with full creation and teardown.

## 4. Designing a Sample Idempotent Role

Suppose a role named `app_config` manages a small application config file. To test without root privileges, this lesson uses `/tmp/molecule_demo/app.conf` inside a **disposable container**. That path is not a production recommendation.

Structure:

~~~text
roles/
└── app_config/
    ├── defaults/
    │   └── main.yml
    ├── tasks/
    │   └── main.yml
    └── molecule/
        └── default/
            ├── molecule.yml
            ├── requirements.yml
            ├── inventory/
            │   └── hosts.yml
            ├── create.yml
            ├── converge.yml
            ├── verify.yml
            └── destroy.yml
~~~

### 4.1. Input Variables

~~~yaml
# roles/app_config/defaults/main.yml
---
app_config_path: /tmp/molecule_demo/app.conf
app_config_port: 8080
~~~

In reusable roles, public variables need clear names, types, and defaults. As the role grows, add `meta/argument_specs.yml` to enforce types, port ranges, and input semantics.

### 4.2. Tasks Using Declarative Modules

~~~yaml
# roles/app_config/tasks/main.yml
---
- name: Ensure configuration directory exists
  ansible.builtin.file:
    path: "{{ app_config_path | dirname }}"
    state: directory
    mode: "0755"

- name: Update application configuration content
  ansible.builtin.copy:
    content: "port={{ app_config_port }}\n"
    dest: "{{ app_config_path }}"
    mode: "0644"
~~~

Given constant `app_config_path` and `app_config_port`:

- Pass 1: `file` creates the directory and `copy` writes content; both may report `changed`.
- Pass 2: if the file is untouched, `file` and `copy` have nothing to change and report `ok`.
- Changing `app_config_port` from `8080` to `9090`: `copy` **must** report `changed` because the desired state changed.

`copy` compares file contents to decide whether updates are needed. Avoid `shell` with `echo port=... > file`, which blindly overwrites on every run and obscures change detection.

### 4.3. Stability Considerations

Writing under `/tmp` suits container labs, yet never guarantees persistence across reboots or tmp cleanup on real hosts. In production, use organization-standard directories with proper owner/group, ACLs, and service permissions. Do not target `/etc` in labs if the container lacks matching permissions.

Molecule runs this same role inside `converge.yml`; avoid duplicating tasks into `converge.yml`, which would stop testing the real production role code.

## 5. Building the Molecule Scenario

The example below uses **Podman** to run test containers with Molecule's **ansible-native** layout. You need Podman, Molecule, Ansible on the controller, and the `containers.podman` collection. Depending on Molecule/provider/OS versions, connection config, images, or Python setup inside containers may need adjustment. These files show how the pieces fit together; adapt them to your environment before running.

### 5.1. Sequence Configuration

~~~yaml
# roles/app_config/molecule/default/molecule.yml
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
    - destroy
~~~

`roles_path` points to the parent directory containing `app_config`; `MOLECULE_PROJECT_DIRECTORY` is provided automatically by Molecule. Putting `idempotence` **after `converge`** and **before `verify`** confirms stability first, then verifies final state.

Note: this config illustrates Molecule versions supporting `ansible: cfg/executor`. Projects using older Molecule configs with `driver`/`provisioner` must consult version-matched docs rather than mixing formats arbitrarily.

### 5.2. Declaring the Collection for Container Lifecycle

~~~yaml
# roles/app_config/molecule/default/requirements.yml
---
collections:
  - name: containers.podman
~~~

In real pipelines, pin a collection version tested with your Ansible/Molecule releases (e.g., via `version`). Installing the collection provides only the Podman modules/plugins; the Podman runtime itself must be installed and working on the controller.

### 5.3. Test Environment Inventory

~~~yaml
# roles/app_config/molecule/default/inventory/hosts.yml
---
all:
  children:
    molecule:
      hosts:
        molecule-app:
          ansible_connection: containers.podman.podman
          container_image: quay.io/centos/centos:stream9
          container_command: sleep 1d
          container_privileged: false
~~~

The container is an ephemeral test resource, not a production host. Choose an image with a Python runtime compatible with Ansible modules; if an image lacks Python or role prerequisites, build a custom image or add them in `prepare` before `converge` rather than letting versions shift silently between runs.

### 5.4. Provisioning and Destroying the Environment

~~~yaml
# roles/app_config/molecule/default/create.yml
---
- name: Create test container
  hosts: localhost
  gather_facts: false
  tasks:
    - name: Create Podman container
      containers.podman.podman_container:
        name: "{{ item }}"
        hostname: "{{ item }}"
        image: "{{ hostvars[item].container_image }}"
        command: "{{ hostvars[item].container_command }}"
        privileged: "{{ hostvars[item].container_privileged | default(false) }}"
        state: started
      loop: "{{ groups['molecule'] }}"

    - name: Wait for container connectivity
      ansible.builtin.wait_for_connection:
        timeout: 30
      delegate_to: "{{ item }}"
      loop: "{{ groups['molecule'] }}"
~~~

~~~yaml
# roles/app_config/molecule/default/destroy.yml
---
- name: Remove test container
  hosts: localhost
  gather_facts: false
  tasks:
    - name: Delete Podman container
      containers.podman.podman_container:
        name: "{{ item }}"
        state: absent
      loop: "{{ groups['molecule'] }}"
~~~

`create` and `destroy` keep the test environment isolated so repeated CI runs start cleanly. Never use production containers as Molecule instances. If a role manages `systemd`, networking, or kernel settings, minimal containers cannot reflect real hosts; use VMs or systemd/privilege-enabled containers with explicitly scoped tests.

### 5.5. Converge Calling the Real Role

~~~yaml
# roles/app_config/molecule/default/converge.yml
---
- name: Apply app_config role
  hosts: molecule
  gather_facts: false

  tasks:
    - name: Invoke role under test
      ansible.builtin.include_role:
        name: app_config
      vars:
        app_config_path: /tmp/molecule_demo/app.conf
        app_config_port: 8080
~~~

Here `include_role` points directly to the role code. Avoid rewriting file-creation tasks inside `converge.yml`, which would allow role defects to slip past tests.

### 5.6. Independent Outcome Verification

~~~yaml
# roles/app_config/molecule/default/verify.yml
---
- name: Verify state after converge
  hosts: molecule
  gather_facts: false

  tasks:
    - name: Inspect configuration file status
      ansible.builtin.stat:
        path: /tmp/molecule_demo/app.conf
      register: app_config_stat

    - name: Read configuration file content
      ansible.builtin.slurp:
        src: /tmp/molecule_demo/app.conf
      register: app_config_raw

    - name: Assert expected file and content
      ansible.builtin.assert:
        that:
          - "app_config_stat.stat.exists"
          - "app_config_stat.stat.isreg"
          - "app_config_stat.stat.mode == '0644'"
          - "(app_config_raw.content | b64decode | trim) == 'port=8080'"
        fail_msg: "Configuration or file permissions are incorrect."
~~~

`stat` retrieves attributes, `slurp` fetches base64-encoded content, and `assert` checks concrete criteria. `verify` never edits the file. For secrets, avoid `slurp` plus logging decoded text; choose non-exposing checks and set `no_log` where appropriate.

If the role manages a service, `verify` should also check service state or endpoint readiness. For collection roles, use the real FQCN (e.g., `acme.platform.app_config`) and verify the collection is available on the controller.

## 6. Running Tests and Reading Idempotence Results

From `roles/app_config`:

~~~bash
# Initialize scenario (if not yet present) using matching Molecule version
molecule init scenario default

# After configuring files from Section 5:
molecule test -s default
~~~

Use `init` only to scaffold a new scenario; **never overwrite an existing scenario directory**. In repositories with established conventions, create the files directly per team structure and run `molecule test`.

When the scenario behaves properly, the flow looks like:

~~~text
create:       test container created
converge:     directory and file on first pass -> changed > 0
idempotence:  role re-applied -> changed = 0
verify:       file matches content and mode -> PASS
destroy:      test container removed
~~~

Expected recap on the second converge pass:

~~~text
PLAY RECAP
molecule-app : ok=... changed=0 unreachable=0 failed=0
~~~

`ok` and `skipped` counts vary by tooling/version; focus on `changed=0` and `failed=0` during idempotence, followed by passing assertions in `verify`.

### 6.1. When Idempotence Fails

If Molecule reports a non-idempotent task, do not skip or remove the `idempotence` action. Read the task name reporting `changed`, then run:

~~~bash
# Converge and keep test state
molecule converge -s default

# Re-run on same instance and inspect tasks reporting changed
molecule converge -s default

# Run standalone idempotence check to confirm failure
molecule idempotence -s default

# Increase diagnostic detail if needed
molecule --debug test -s default
~~~

Because some `converge` sequences trigger `dependency`/`create` automatically, confirm **whether the instance was reset**. Comparing two converge passes is valid only when they share the exact same instance and inputs without external edits in between.

In CI, preserve task names, recaps, and verification results; avoid saving full `-vvv` output where secrets could surface.

## 7. Common Causes of Idempotence Failures

| Symptom | Common cause | Fix |
|---|---|---|
| Read-only `command` task always `changed` | `command` assumes execution mutated state | Add `changed_when: false` **only if truly read-only** |
| `shell: echo ... >> file` runs every pass | Appends text on every invocation | Switch to `lineinfile`, `blockinfile`, or `template` |
| `service: state: restarted` always `changed` | Restart is an unconditional imperative action | Declare `started` as desired state; restart via handler on config change |
| `template` reports `changed` every run | Output contains timestamps, random values, or unstable ordering | Remove volatile metadata, use stable inputs, inspect controlled diffs |
| Task embeds timestamp in filename | Generates a new path every run | Use stable names or move operation into a release workflow |
| `apt` or `package` reports `changed` | State/version or cache update mutates system | Check backend, caches, version pinning, and inputs |
| `lineinfile` inserts duplicate lines | `regexp` does not match existing line | Write a stable, specific `regexp` and test across multiple runs |
| Handler runs on every pass | Notifying task always `changed` or config varies dynamically | Fix the parent task causing `changed`/notify and check handler |
| `user` mutates every pass | Unstable home/group/shell or external account manager conflict | Standardize state ownership and audit inventory precedence |
| Pass 2 flips task A then task B reverts it | Two tasks or roles manage the same path with conflicting states | Resolve ownership and contract conflicts |
| Always `changed=0` even when file is wrong | Overbroad `changed_when: false` or skipped tasks | Add independent `verify`; fix logic instead of forcing green recaps |

### 7.1. Choosing Declarative Modules Over Manual Commands

Avoid:

~~~yaml
- name: Overwrite config via shell every run
  ansible.builtin.shell: "echo port=8080 > /tmp/molecule_demo/app.conf"
~~~

Prefer:

~~~yaml
- name: Maintain configuration
  ansible.builtin.copy:
    dest: /tmp/molecule_demo/app.conf
    content: "port=8080\n"
    mode: "0644"
~~~

When no dedicated module exists and a command is unavoidable, guard execution with `creates` or `removes`:

~~~yaml
- name: Create marker only if absent
  ansible.builtin.command:
    argv:
      - /usr/bin/touch
      - /tmp/molecule_demo/initialized
    creates: /tmp/molecule_demo/initialized
~~~

This assumes the parent directory exists. `creates` prevents re-execution, though it does not prove the marker holds right data or the app initialized properly. For complex tasks, add independent verification and prefer desired-state modules whenever possible.

### 7.2. Handlers Clarify When Restarts Are Needed

Proper pattern:

~~~yaml
- name: Render application configuration
  ansible.builtin.template:
    src: app.conf.j2
    dest: /etc/myapp/app.conf
    mode: "0644"
  notify: Restart myapp

- name: Ensure service is running
  ansible.builtin.service:
    name: myapp
    state: started
    enabled: true

# handlers/main.yml
- name: Restart myapp
  ansible.builtin.service:
    name: myapp
    state: restarted
~~~

`Restart myapp` runs when the template changes and notifies the handler; a second converge pass with an unchanged template skips the restart because no notification fires. This preserves both idempotency and service stability.

If the notifying task **always** reports `changed` because it runs shell commands, the handler will still fire repeatedly. Fix the source of `changed` first instead of merely hiding restarts inside handlers.

### 7.3. Risks of Volatile Data

Jinja2 templates containing `{{ now() }}`, per-run UUIDs, or unordered lists generate different output every render. Keep infrastructure configuration inputs deterministic; if a release timestamp must be recorded, capture it once in the pipeline and pass it in as a fixed **per-release** variable rather than recomputing it during converge.

## 8. Intentional Exceptions: When Are They Acceptable?

Not every automation step models static configuration state. Examples:

- Emitting an **audit event** for each release so governance systems record the deployment.
- Triggering a **migration** or canary check for a newly published release.
- **Rotating tokens/credentials** on request, where producing a fresh output is the operational goal.
- Performing an intentional **forced restart** during a maintenance window regardless of config file diffs.

The key is clear classification:

| Category | Examples | Expected on pass 2 converge |
|---|---|---|
| Desired-state configuration | Package present, file content/mode, service started | **No `changed`** when inputs/state stay constant |
| Read-only inspection | Reading versions, probing health status | **No `changed`**, accurately reflecting read-only behavior |
| Triggered change actions | New release deploy, maintenance restart, on-demand secret rotation | Runs only when an **explicit trigger/condition** fires |
| External side-effect events | Sending release webhooks/audit events | Accepted **within release workflows**, separated from static-state converge |

A task that "appends to a log on every run" **is not automatically a valid exception** just because the author wants it. You must justify the business requirement, scope, timing, audit trail, and impact of repeated runs.

### 8.1. Exception Evaluation Criteria

For every task proposed as an intentional non-idempotent exception, document:

1. **Purpose:** what outcome cannot be expressed as standard desired state?
2. **Trigger:** what release version, explicit flag, change request, or job activates it?
3. **Scope:** which hosts, environments, resources, and execution permissions apply?
4. **Re-run impact:** will retries/CI reruns send duplicate webhooks, double-rotate secrets, or over-restart services?
5. **Verification:** what checks prove the action succeeded beyond `changed`?
6. **Security:** are passwords/tokens involved, and where are Vault/secret manager and `no_log` required?
7. **Approval and rollback:** how are operators protected if the action disrupts service or is irreversible?

**Rule of thumb:** move side-effecting actions into dedicated deploy/maintenance actions or playbooks. Keep role `converge` as close to pure desired state as possible.

### 8.2. Design Pattern Using an Explicit Trigger Flag

For example, emitting an audit event only when the orchestrator enables `app_deploy_emit_event`:

~~~yaml
# Illustrative snippet in a release playbook, not inside role app_config.
- name: Emit deployment audit event when requested
  ansible.builtin.uri:
    url: "{{ app_deploy_audit_url }}"
    method: POST
    body_format: json
    body:
      deployment_id: "{{ app_deploy_id }}"
      environment: "{{ app_deploy_environment }}"
    status_code:
      - 200
      - 201
      - 202
      - 204
  delegate_to: localhost
  run_once: true
  when: app_deploy_emit_event | default(false) | bool
  no_log: true
~~~

This example requires a real audit endpoint, valid credentials, and deduplication via `deployment_id` or a receiver-supported idempotency key. Do not run it in the default lab. When sending POSTs, the server may process an event while the network drops the response; blind retries can create duplicates. Agree on receiver semantics before adding retries.

Here the **exception is isolated by release context and trigger**, so static role idempotency testing is not polluted by event emission.

### 8.3. Should You Use the `molecule-idempotence-notest` Tag?

Some traditional Molecule configurations use `molecule-idempotence-notest` to skip a task **only during the idempotence action**. Example in versions/configs that support it:

~~~yaml
- name: Emit intentional signal during release step
  ansible.builtin.debug:
    msg: "Example placement for side-effect task"
  tags:
    - molecule-idempotence-notest
~~~

**This illustrates only tag syntax**, not a tested exception: `debug` makes no changes anyway. Molecule docs describe this tag under provisioners in *pre-ansible-native* setups. Under ansible-native or other plugins/providers, **verify that tag filtering actually applies** rather than assuming. A cleaner, more reliable design is keeping side effects out of `converge` in separate actions or sequences.

Never attach `molecule-idempotence-notest` to tasks managing packages, templates, users, or services just to make pipelines green. That hides drift or redundant restarts and defeats the test.

## 9. Testing Exceptions Separately Instead of Dropping Checks

When a release workflow includes a non-idempotent action, create a **dedicated scenario** for it:

~~~mermaid
flowchart TD
    A["Configuration scenario"] --> B["converge role"]
    B --> C["idempotence: changed=0"]
    C --> D["verify: file/service state"]
    E["Release scenario"] --> F["Send explicit trigger"]
    F --> G["Verify single event recorded"]
    G --> H["Test retries and permissions"]
~~~

A sequence can incorporate `side_effect` and `verify` for specialized actions:

~~~yaml
# Illustrative sequence config; requires matching side_effect.yml.
scenario:
  test_sequence:
    - create
    - converge
    - idempotence
    - verify
    - side_effect
    - verify
    - destroy
~~~

Testing side effects must use mock environments or safe endpoints, never emitting live events to production. If `side_effect` modifies configuration state, do not assume the subsequent `verify` asserts identical conditions; you may need phased verification or a follow-up `converge` to prove the role restores desired state.

For credential rotation, tests can confirm the new credential works, the old one is rejected per policy, and the system picks up the new secret—using dummy values in isolated labs without printing secrets to Molecule logs. For DB migrations, verify schema version, safe re-run/retry behavior, and rollback or forward-fix procedures where applicable.

### Decision Table When Molecule Reports `changed` on Pass 2

| Task reporting `changed` on pass 2 | Appropriate action | What to avoid |
|---|---|---|
| Read-only `command` | Set `changed_when: false` | Accepting failures or disabling the whole check |
| `template` semantically unchanged yet output differs | Stabilize input data | Hiding with `changed_when: false` |
| Unconditional service restart | Use `started` + handler on real change | Skipping restarts in tests while production still restarts |
| Release-versioned migration | Separate workflow or guard by version | Running migrations on every converge |
| Release-scoped audit event | Separate trigger, test side effects and duplicates | Marking idempotence passed without testing the event |
| On-demand credential rotation | Dedicated job, verification, and secret protection | Unconditional rotation inside configuration roles |
| Drift injected by another actor between runs | Identify drift source and stabilize fixtures | Treating every `changed` as a role bug |

## 10. Designing Multiple Scenarios to Avoid False Conclusions

A role passing in one test container may not fit every Linux/Windows host or cloud target. For multi-host roles, create scenarios covering distinct input conditions:

| Scenario | Condition | What it proves |
|---|---|---|
| `default` | Default configuration | Pass 2 `changed=0`, content/mode accurate |
| `custom_port` | Custom port via vars | Desired state right, pass 2 unchanged |
| `missing_input` | Omit required variable in another role | Role fails fast on input check without side effects |
| `service_enabled` | Real systemd and service | Handler restarts only when config actually changes |
| `intentional_event` | Release-triggered audit | Event fires expected number of times, retries safely |
| `drift_repair` | Edit file post-converge, re-run | Role repairs drift and stabilizes afterward |

**Do not force every scenario to share resources.** Isolated environments eliminate cross-test contamination. If `shared_state` is enabled, coordinate shared create/destroy ownership and cleanup so later scenarios do not inherit unexpected drift.

### 10.1. Testing Drift Repair

A test stronger than merely "running twice" is:

1. Converge with `app_config_port: 8080`, verify file contains `port=8080`.
2. Converge pass 2, require `changed=0`.
3. In the test instance, manually modify the file to `port=9999` to simulate drift.
4. Converge again, verify `copy` reports `changed` and restores `port=8080`.
5. Converge one more time, require `changed=0`.
6. Verify exact file content and mode `0644`.

**Step 4 reporting `changed` is right** because the input state was altered. Observing both drift recovery and post-recovery stability demonstrates role behavior far better than a single metric.

### 10.2. Testing Intended Variable Changes

If `app_config_port` changes to `9090`, re-running the role **must modify** the config file. Once the new state converges, running again with `9090` must return to `changed=0`. This is a legitimate update caused by **new inputs**, not an idempotency defect.

When authoring scenarios, pin inputs per pass. If variables come from shifting inventories, `host_vars`, or extra vars, idempotence comparisons no longer share identical preconditions.

## 11. Integrating Molecule into CI and Change Management

For roles shared across playbooks or collections, structure pipelines as:

~~~text
Commit / Pull Request
    |
    +--> ansible-lint / syntax check
    |
    +--> molecule test: default
    |       create -> converge -> idempotence -> verify -> destroy
    |
    +--> molecule test: custom_port
    |
    +--> Collection packaging check (if role is in a collection)
    |
    +--> Review results and authorize canary rollout
            |
            +--> --check --diff against real inventory (where supported)
            |
            +--> Apply with --limit to one host
            |
            +--> Monitor then expand in controlled batches
~~~

### 11.1. CI Requirements

- **Reproducible environments:** pin `ansible-core`, Molecule, collections, Podman/VM runtimes, and Python dependencies.
- **Never use production resources as labs:** scenarios provision disposable test-scoped resources only.
- **Keep secrets out of logs:** use Vault/secret managers, limit verbosity, and apply `no_log` appropriately.
- **Collect evidence:** archive `molecule test` results, failed task names, assertions, and recaps; never store decrypted plaintext secrets.
- **Guarantee cleanup:** tear down containers/VMs reliably, even after step failures, preventing resource leaks.
- **Fail meaningfully:** investigate idempotence failures. Document approved exceptions with event semantics, dedicated scenarios, reviewers, and verification points.

### 11.2. Molecule Idempotence vs. `--check --diff`

| Mechanism | Goal | Limitation |
|---|---|---|
| `molecule idempotence` | Check change reports on re-apply in a test environment | Relies on Ansible `changed`; test env may differ from production |
| `molecule verify` | Confirm desired outcomes | Checks only assertions you actually wrote |
| `ansible-playbook --check` | Simulate changes against target inventory | Not all modules support check mode completely |
| `--diff` | View content diffs where supported | May expose secrets; does not cover all mutations |
| Canary rollout | Verify behavior in near-production systems | Has live impact; requires strict scoping and monitoring |

Molecule catches role defects before touching real hosts; `--check` previews planned changes against live inventories. They complement each other without replacing canary validation and live monitoring.

## 12. Hands-On Exercises

**Context:** Role `app_config` has two tasks creating a directory and `port=8080`. One teammate later adds a `date` command to inspect system time; another adds an unconditional service restart task. The Molecule pipeline starts failing idempotence.

### Tasks

1. Build role `app_config` per Section 4 and scenario `default` with `converge`, `idempotence`, and `verify`.
2. Run `molecule test -s default`; note which tasks report `changed` on pass 1 and require `changed=0` on pass 2.
3. Add `ansible.builtin.command: date` to demonstrate a read-only command reporting `changed` by default. Confirm Molecule idempotence fails; fix with `changed_when: false` and explain why that is right.
4. Replace `copy` with a `shell` task overwriting the file every run and observe change reports; revert to the declarative module to fix the root cause.
5. Assuming the role manages a real service: compare direct `state: restarted` with `state: started` plus a handler triggered by template changes.
6. Add assertions verifying file mode and content after converge; demonstrate why `changed=0` cannot replace `verify`.
7. Update `app_config_port` to `9090`. Explain why pass 1 after changing the variable should report `changed` while the subsequent pass stabilizes.
8. Simulate drift by changing the file to `port=9999` in the lab; verify the role restores `port=8080` and stabilizes afterward.
9. Design a requirement to send a **per-release** audit event separated from the config role, defining its trigger, idempotency key, and retry testing.
10. Write an exception review documenting purpose, approver, affected resources, trigger conditions, observability, rollback, and credential protection.
11. Describe how to integrate both scenarios into CI prior to running `--check --diff` and canary rollouts.

### Self-Check Questions

- Why can a read-only `command` task still fail Molecule's idempotence step?
- Why shouldn't `changed_when: false` be added blindly to every task?
- Can a role reporting `changed=0` with wrong config contents be considered successfully tested?
- Why does `state: started` suit desired state whereas `state: restarted` belongs in handlers or explicit triggers?
- When can a task reporting `changed` on pass 2 be **correct** behavior?
- What separates an intentional exception from sweeping a bug under the rug?
- Why does Molecule testing not replace a real canary run?

**Acceptance criteria:** Scenario runs functioning `idempotence` and `verify` steps; you distinguish true changes from false change reports; fix at least two causes of repeated changes; verify drift repair and variable updates; and document exceptions with explicit triggers, scope, and dedicated tests.

## 13. Conclusion and References

**Idempotency is the state contract of automation.** Given identical inputs and a converged state, configuration roles must re-run without mutating the system. Molecule verifies this by re-running `converge` and requiring tasks to stop reporting `changed`. Yet `changed=0` alone never proves correctness; combine it with `verify` and drift-repair tests.

For **intentional** operations like deployment events, migrations, maintenance restarts, or secret rotations, separate those actions from regular converge, define triggers and verification criteria, and enforce security, bounded retries, and multi-host controls. Never use exceptions to conceal non-idempotent configuration tasks.

**Official documentation for your installed Molecule version:**

- [Molecule — Test a role](https://docs.ansible.com/projects/molecule/getting-started-roles/): scenario layout, actions, and Podman examples.
- [Molecule — Workflow Reference](https://docs.ansible.com/projects/molecule/workflow/): `converge`, `idempotence`, `verify`, and sequences.
- [Molecule — Configuration](https://docs.ansible.com/projects/molecule/configuration/): scenario configs and tag behavior in legacy provisioners.
- [Molecule — FAQ](https://docs.ansible.com/projects/molecule/faq/): analyzing idempotence failures via Ansible change reporting.
- [Ansible — Error handling in playbooks](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_error_handling.html): semantics of `changed_when` and `failed_when`.
