# Re-Running Playbooks to Verify Idempotency

An Ansible playbook can succeed on its first run yet still cause disruption when executed again. For instance, if a task restarts a service on every run, the system may suffer brief disconnects even though the configuration file did not change. If a command appends the same line to a file on every run, the file drifts further out of shape. Thus, **"the playbook ran successfully" is not enough to conclude configuration automation is reliable**.

In the **Testing** chapter of the Ansible infrastructure configuration management module, this lesson guides you through **re-running the same playbook against the same desired state to verify idempotency**. This property is crucial when managing inventories, multi-host connections, playbooks, modules, roles, Jinja2 variables, collections, and Ansible Vault. A well-behaved idempotent playbook lets operations teams reuse the exact same logic for deployments, drift checks, and remediation without unnecessary changes.

By the end of this lesson, you will be able to run a two-pass test, interpret `PLAY RECAP`, explain `changed` counts, pinpoint tasks causing repeated changes, fix `command`/`shell` or templates causing false changes, and integrate idempotency verification into safe deployment workflows.

## 1. What Does Idempotency Mean in Ansible?

In configuration management, **idempotency** describes the property that once the target state meets requirements, re-applying the same operation with identical inputs produces no additional changes to that state.

If `F(S, C)` denotes applying desired configuration `C` to system state `S`, the intuition behind idempotency is:

\[
F(F(S,C),C) = F(S,C)
\]

Practical meaning:

- **First run:** Ansible may need to create directories, write files, install packages, and start services to reach the desired state.
- **Second run:** if no one modified the machine or changed variables, roles/collections, packages, templates, or external data sources, state-declarative tasks generally report **`ok`** instead of **`changed`**.
- **Run after drift:** if someone alters a file away from its declaration, Ansible may legitimately report **`changed`** and restore the file. That **does not automatically mean the playbook lacks idempotency**: the actual system state input changed.

In Ansible, `changed: true` is a **signal reported by the module or task logic**. It is useful, though not absolute proof that every effect occurred. For example, a `shell` task may report `changed` by default even when only reading data. Conversely, setting `changed_when: false` can hide a file write from being reported as a change.

### How Idempotency Differs from Other Properties

| Property | Question | Example |
|---|---|---|
| **Success** | Did tasks finish without failing? | `failed=0` in recap |
| **Correctness** | Do files and services meet requirements? | File content matches template and service works |
| **Idempotency** | Does re-running with unchanged inputs/state avoid redundant changes? | Second pass shows `changed=0` |
| **Convergence** | After drift is detected, does the task bring the system back to target? | Manually edited file is restored |
| **Operational safety** | Do changes avoid disruptions or secret leaks? | Restart only when needed; never print tokens in logs |

A playbook showing `failed=0` yet `changed=5` on every run requires investigation. Conversely, a playbook always reporting `changed=0` because someone forced `changed_when: false` does not prove target state is correct.

## 2. Standard Test Procedure: Two Passes on the Same State

To verify idempotency, keep **the same playbook, inventory, hosts, variables, role/collection versions, and external data** across two consecutive runs.

```mermaid
flowchart TD
    A["Prepare test host and fixed inputs"] --> B["Run playbook pass 1"]
    B --> C{"Pass 1 succeeded?"}
    C -- "No" --> X["Fix errors and restart procedure"]
    C -- "Yes" --> D["Verify desired state"]
    D --> E["Re-run same playbook pass 2"]
    E --> F{"failed=0 and changed=0?"}
    F -- "Yes" --> G["Idempotency signal achieved"]
    F -- "No" --> H["Find task changing or failing"]
    H --> I["Fix root cause and re-test"]
    I --> B
```

Step-by-step workflow:

1. **Check target hosts:** confirm inventory and scope with `--list-hosts`; use only authorized test hosts.
2. **Check syntax:** run `--syntax-check` and confirm variables and dependencies are supplied.
3. **Run pass 1 for real:** bring the system to desired state and verify no tasks failed.
4. **Verify state:** inspect files, service state, or health endpoints; do not rely solely on `changed` counts.
5. **Run pass 2 for real:** use the **exact same inputs as pass 1**, without manually modifying hosts in between.
6. **Read recap and task details:** expect `failed=0` and `changed=0` on pass 2 for a stable test.
7. **Investigate remaining changes:** locate the exact task reporting `changed`, inspect dynamic data, and check how the module evaluates state.

**Important rule:** `--check` is only a change-prediction mode and cannot replace the **second actual run**. Tasks lacking check-mode support or handler/application effects can make predictions differ from reality.

## 3. Standalone Lab: Creating Local Config and Re-Running

The following example runs on **localhost** and writes only inside a `sandbox` directory next to the playbook. It installs no packages, touches neither `/etc` nor cloud APIs, and restarts no services.

Create the layout:

```text
idempotence-lab/
├── site.yml
└── templates/
    └── demo.conf.j2
```

**`site.yml`**

```yaml
---
- name: Test idempotent re-runs on localhost
  hosts: localhost
  gather_facts: false
  connection: local

  vars:
    demo_dir: "{{ playbook_dir }}/sandbox"
    demo_port: 8080
    demo_log_level: info

  tasks:
    - name: Ensure sandbox directory exists
      ansible.builtin.file:
        path: "{{ demo_dir }}"
        state: directory
        mode: "0755"

    - name: Render configuration file from template
      ansible.builtin.template:
        src: templates/demo.conf.j2
        dest: "{{ demo_dir }}/demo.conf"
        mode: "0644"

    - name: Write static release metadata
      ansible.builtin.copy:
        dest: "{{ demo_dir }}/release.txt"
        content: "release=1.0.0\n"
        mode: "0644"

    - name: Display managed path
      ansible.builtin.debug:
        msg: "Config directory: {{ demo_dir }}"
```

**`templates/demo.conf.j2`**

```jinja2
port = {{ demo_port }}
log_level = {{ demo_log_level }}
```

From `idempotence-lab/`, run:

```bash
ansible-playbook -i localhost, -c local site.yml --syntax-check
ansible-playbook -i localhost, -c local site.yml --diff
ansible-playbook -i localhost, -c local site.yml --diff
```

`connection: local` is defined directly in the play; `-c local` on the CLI reinforces that no remote host is targeted. The trailing comma in `localhost,` tells Ansible to parse it as an inline host list rather than an inventory filename.

### 3.1. Expectations After Pass 1

If `sandbox` does not exist yet:

- The `file` task creates the directory and reports `changed`.
- The `template` task creates `demo.conf` and reports `changed`.
- The `copy` task creates `release.txt` and reports `changed`.
- The `debug` task only displays a message and normally reports `ok`.

**Illustrative** recap:

```text
PLAY RECAP ****************************************************************
localhost : ok=4 changed=3 unreachable=0 failed=0 skipped=0 rescued=0 ignored=0
```

If the directory or files already existed with matching content, pass 1 may show a lower `changed` count. **There is no requirement that pass 1 must report changes**; what matters is confirming the state is right before evaluating pass 2.

### 3.2. Expectations After Pass 2

Assuming no one edited `sandbox` and variables remain unchanged:

```text
PLAY RECAP ****************************************************************
localhost : ok=4 changed=0 unreachable=0 failed=0 skipped=0 rescued=0 ignored=0
```

No handler or task needs to make changes because:

- The directory already exists with the right mode.
- The templated file has matching content and permissions.
- The release file has matching text and permissions.
- The debug task does not modify the system.

`ok=4` and `changed=0` are expected outcomes for this example when conditions hold; actual output may vary if hosts or parameters differ.

### 3.3. Testing Drift Recovery

After two successful passes, you can **intentionally edit the lab file** and re-run:

```bash
# Run from the lab directory on Linux/WSL
printf 'port = 9999\nlog_level = debug\n' > sandbox/demo.conf
ansible-playbook -i localhost, -c local site.yml --diff
ansible-playbook -i localhost, -c local site.yml --diff
```

The run immediately following the manual edit reports `changed` on the `template` task because Ansible restores the file to its declared content. The subsequent run returns to `changed=0`. This verifies both **convergence** under drift and **idempotency** once converged.

Manual editing applies strictly to `sandbox/demo.conf` in this lab; never perform similar edits on production files just to test drift.

## 4. Reading `PLAY RECAP` Correctly

At the end of a run, Ansible prints a per-host recap. Common fields:

| Field | Meaning | How to interpret in testing |
|---|---|---|
| `ok` | Tasks that succeeded or completed without failure | Includes tasks that reported `changed` |
| `changed` | Tasks that reported making a change | Expected to be 0 on a stable second pass |
| `unreachable` | Host could not be reached | Must be resolved before evaluating idempotency |
| `failed` | Unhandled task failures | Expected to be 0 |
| `skipped` | Tasks skipped due to conditionals/check mode | Does not mean the task was fully verified |
| `rescued` | Tasks that failed but were handled by `rescue` | Investigate why the failure occurred |
| `ignored` | Failures ignored by policy | Should not be treated as proof the playbook is healthy |

Two key points:

1. **Per-host `changed=0`** matters more than aggregate batch totals. If even one host reports `changed=1`, investigate even when most hosts look stable.
2. **Do not look only at the recap.** A `command` task with `changed_when: false` can still rewrite files or call external APIs; the recap alone cannot prove external side effects did not occur.

With multiple plays, inspect host scope and every relevant play/task. Display callbacks and pipeline settings can alter output formatting; avoid building tests that grep for raw log strings without controlling versions and output format.

## 5. Why State-Declarative Modules Repeat Well

Many Ansible modules declare a **desired state** rather than issuing unconditional commands:

```yaml
- name: Ensure configuration directory exists
  ansible.builtin.file:
    path: /etc/demo-app
    state: directory
    owner: root
    group: root
    mode: "0755"

- name: Ensure package is installed
  ansible.builtin.package:
    name: nginx
    state: present

- name: Ensure service is running
  ansible.builtin.service:
    name: nginx
    enabled: true
    state: started
```

Assuming a Linux host with a working package manager, valid service name, sufficient privileges, and compatible configuration:

- `file` changes only when the directory or its attributes differ from the target.
- `package: state=present` installs only if absent; it does not trigger upgrades once installed.
- `service: state=started` starts the service only if stopped, avoiding restarts when already running.

This snippet illustrates module behavior and is **not a self-contained localhost playbook**: it touches `/etc`, installs packages, and manages a real service. Run it only on an authorized lab machine with proper permissions and verified service names.

### `present` vs. `latest`

`state: latest` can report changes on later runs if a repository publishes a newer package or metadata updates. While that may be a **valid update intent**, it ceases to be a constant-state two-pass experiment when dependency sources shift.

Where exact reproducibility is required, define version policies for packages, roles, and collections along with pinned artifact sources, and test idempotency under **consistent versioned inputs**.

## 6. Handlers: Restart Only When Needed, Not on Every Run

A frequent cause of "always changing" playbooks is placing `state: restarted` directly inside an unconditional task:

```yaml
- name: Restart application on every run
  ansible.builtin.service:
    name: demo-app
    state: restarted
```

The module requests a restart whenever the task executes, even if no files changed. The proper pattern for application configuration is to **let the template task notify a handler when content changes**.

**`roles/demo_app/tasks/main.yml`**

```yaml
---
- name: Render application configuration
  ansible.builtin.template:
    src: app.conf.j2
    dest: /etc/demo-app/app.conf
    owner: root
    group: root
    mode: "0644"
  notify: Restart demo app

- name: Ensure service is running
  ansible.builtin.service:
    name: demo-app
    enabled: true
    state: started
```

**`roles/demo_app/handlers/main.yml`**

```yaml
---
- name: Restart demo app
  ansible.builtin.service:
    name: demo-app
    state: restarted
```

Testing on a lab host with the matching application:

| Scenario | Template task | Handler |
|---|---|---|
| Pass 1, file absent | `changed` | Notified and runs at flush point |
| Pass 2, file unchanged | `ok` | Not notified |
| File manually modified away from template | `changed` | Notified so app picks up restored config |
| Template variable intentionally updated | `changed` | Notified because input genuinely changed |

**Handlers do not run immediately where `notify` appears**; Ansible runs them at flush points. A handler can receive multiple notifications yet typically runs once per host per flush cycle. If a health check must run after restart, place it in `post_tasks` or use `ansible.builtin.meta: flush_handlers` at a controlled point.

Note: updating a file that the application reloads automatically may **not require a restart**. Add `notify` only for files that genuinely require a reload or restart per application documentation.

## 7. `command` and `shell` Tasks Causing False Changes

`ansible.builtin.command` and `ansible.builtin.shell` execute arbitrary actions, so Ansible cannot always tell whether a command modified the system. By default, a successful command is marked `changed`.

Misleading example:

```yaml
- name: Print kernel release
  ansible.builtin.command: uname -r
```

This command is read-only yet reports `changed` on every run. Prefer fact modules where available; if a read-only command is required, report its outcome accurately:

```yaml
- name: Read kernel version only
  ansible.builtin.command:
    argv:
      - uname
      - -r
  register: kernel_version_result
  changed_when: false
```

**`changed_when: false` changes only how status is reported.** It does not make a file-writing command idempotent. If the command creates resources, guard it with real state checks or replace it with a declarative module.

### Using `creates` to Avoid Re-Running Creation

Example on a Linux lab:

```yaml
- name: Create one-time marker
  ansible.builtin.command:
    argv:
      - /usr/bin/touch
      - "{{ demo_dir }}/setup.complete"
    creates: "{{ demo_dir }}/setup.complete"
```

If `setup.complete` already exists, Ansible skips running the command. For complex setups, checking a marker alone may not suffice: the marker's existence does not prove every setup step succeeded. Prefer dedicated state-managing modules whenever available.

`removes` can guard commands that should run only while a path still exists; pick the option matching the desired action.

### Never Repeat an Unconditional Append

The snippet below grows the file on every run:

```yaml
- name: Incorrect - append config line on every run
  ansible.builtin.shell: "echo 'max_clients=50' >> /etc/demo-app.conf"
```

Replace it with a file-state-aware module:

```yaml
- name: Ensure exact configuration line is present
  ansible.builtin.lineinfile:
    path: /etc/demo-app.conf
    regexp: '^max_clients='
    line: 'max_clients=50'
    create: true
    mode: "0644"
```

If Ansible manages the entire configuration file, `template` is usually clearer than line-by-line edits. For structured formats (JSON, XML), use appropriate modules or templates to avoid corrupting syntax.

## 8. Volatile Template Data Causing Changes on Every Run

Jinja2 is great for generating configs from inventories, role defaults, and environment vars. However, inserting **current timestamps or random values** into a managed file can produce different bytes on every render.

Unstable example:

```jinja2
service_name = demo-api
generated_at = {{ now().isoformat() }}
```

Pass 2 will still report `changed` because `generated_at` differs from pass 1, even though application requirements did not change.

If you need a traceable version field, pass a **stable value** from the pipeline:

```yaml
# group_vars/api.yml
demo_release_version: '1.2.3'
```

```jinja2
service_name = demo-api
release_version = {{ demo_release_version }}
```

When `demo_release_version` stays constant, the file requires no changes. When the version genuinely bumps, the change is legitimately reported.

Other sources of template volatility include:

- `ansible_date_time` or live timestamps embedded in content.
- `lookup('pipe', 'date ...')`, random values, or freshly generated UUIDs on every pass.
- Unordered lists fetched from APIs and rendered in raw return order.
- Command output reading files with transient metadata.
- Auto-rotating secret variables, dynamic service discovery outputs, or unpinned defaults.

**Solution:** separate **observability metadata** from **desired configuration content**; where list order carries no semantic meaning, consider `sort` before rendering. For data that genuinely changes every run (such as policy-driven token rotation), recognize that pass 2 no longer shares identical inputs.

## 9. Distinguishing `--check --diff` from Real Re-Runs

Different options serve different goals:

| Option | Goal | Limitation |
|---|---|---|
| `--syntax-check` | Catch structural and playbook parsing errors | Does not prove application behavior |
| `--list-hosts` | Confirm host target scope | Does not inspect current config |
| `--check` | Predict which tasks would change in check mode | Unsupported modules may skip or predict inaccurately |
| `--diff` | Show content diffs on supported tasks | Can expose secrets |
| **Real run 1** | Converge hosts to desired state | Modifies the system |
| **Real run 2** | Verify no further changes are needed | Meaningful only when inputs/state remain constant |

Example against a configured staging inventory:

```bash
ansible-playbook -i inventories/staging/hosts.yml site.yml --list-hosts
ansible-playbook -i inventories/staging/hosts.yml site.yml --syntax-check
ansible-playbook -i inventories/staging/hosts.yml site.yml --check --diff
ansible-playbook -i inventories/staging/hosts.yml site.yml --limit staging-01
ansible-playbook -i inventories/staging/hosts.yml site.yml --limit staging-01
```

The last two commands are **real executions**, verifying idempotency on an authorized staging host. Tasks specifying `check_mode: false` can still run for real even under `--check`; inspect playbook contents before assuming a check-mode run is completely read-only.

**Security note:** `--diff` on files containing tokens or passwords can print sensitive data. Use Ansible Vault/secret managers, `no_log: true` where appropriate, and secure CI output. Vault protects secrets at rest, not automatically across every task output during execution.

## 10. Verifying State Without Modifying Resources

Checking `changed=0` is one signal. To verify actual file contents, use **read-only** tasks like `stat`, `slurp`, and `assert`.

Example `verify.yml` reusing configuration from the Section 3 lab:

```yaml
---
- name: Verify lab file after playbook convergence
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    demo_dir: "{{ playbook_dir }}/sandbox"
    demo_port: 8080
    demo_log_level: info

  tasks:
    - name: Gather config file metadata
      ansible.builtin.stat:
        path: "{{ demo_dir }}/demo.conf"
        checksum_algorithm: sha1
      register: demo_conf_stat

    - name: Verify file exists with right mode
      ansible.builtin.assert:
        that:
          - demo_conf_stat.stat.exists
          - demo_conf_stat.stat.isreg
          - demo_conf_stat.stat.mode == '0644'

    - name: Read file content
      ansible.builtin.slurp:
        src: "{{ demo_dir }}/demo.conf"
      register: demo_conf_raw

    - name: Compare against expected template
      ansible.builtin.assert:
        that:
          - (demo_conf_raw.content | b64decode) == lookup('ansible.builtin.template', 'templates/demo.conf.j2')
        fail_msg: "File content differs from template with identical variables"
```

Run:

```bash
ansible-playbook -i localhost, -c local verify.yml
```

This checks **file state** and normally makes no host changes. It proves the file on disk matches the template rendered with the lab variables. It **does not automatically measure** side effects of `command` tasks, external services, or cloud API mutations.

For sensitive files, never print `slurp.content`, `b64decode` results, or secrets into logs. For large text or binary files, compare consistently computed checksums instead of reading full contents into output.

## 11. Verifying Idempotency Across Roles, Collections, and Multiple Hosts

In production repositories, playbooks invoke collection roles, load inventory variables, and target dozens of hosts. Follow these rules for meaningful tests:

### 11.1. Freeze the Input Set

Across both passes, keep constant:

- Playbook, role, and template commits.
- Collection versions from `requirements.yml`.
- Inventory and selected host groups.
- Jinja2 variables, `group_vars`, `host_vars`, extra vars, and Vault secrets.
- Package/image versions or repository policies if they affect outcomes.
- External conditions sufficiently stable—for example, APIs returning deterministically ordered or normalized data.

Do not classify a task reporting `changed` as an idempotency bug if CI issued a fresh token between runs or an administrator applied a legitimate change on the host.

### 11.2. Inspect Per-Host Outcomes

Example play:

```yaml
---
- name: Apply API configuration in batches
  hosts: api
  become: true
  serial: 1

  roles:
    - role: api_base

  post_tasks:
    - name: Verify endpoint after configuration
      ansible.builtin.uri:
        url: "http://127.0.0.1:{{ api_listen_port }}/health"
        status_code: 200
      register: health_result
      retries: 5
      delay: 2
      until: health_result.status == 200
```

In a real system, the role must install and manage an application exposing `/health`. `serial: 1` restricts batch size; any host with changes should be verified before continuing. **Idempotency verification must target the exact same host set across both passes**—never compare pass 1 on `staging-01` against pass 2 on `staging-02`.

The `uri` task checks readiness. When health returns 200, it typically reports `ok`; however, application health and idempotency are separate criteria.

### 11.3. Role of Molecule and CI

A quality pipeline can include these test stages:

1. YAML syntax and Ansible rule linting.
2. Testing roles on a test host/VM/container matching the target OS.
3. Running converge to reach the desired state.
4. Re-running converge on the same state and checking for unexpected changes.
5. Running verify to assert files, services, and health.
6. Testing conditional branches across supported inventories and Ansible/collection versions.

Tools like **Molecule** support converge/verify/idempotence lifecycles depending on version and driver. Check the exact syntax of your toolchain; the core test remains **re-running against an already converged state and evaluating changes**.

When automating, use structured output/callbacks to detect changed tasks per host instead of grepping raw log files for `changed=0` without format guarantees. Configure CI to fail if any task changes outside a documented exception list.

## 12. When Is `changed=0` Not an Absolute Criterion?

For most stable declarative configuration, `changed=0` on pass 2 is the right target. Some workloads have different semantics:

| Task type | Why it may report `changed` every pass | How to test |
|---|---|---|
| Policy-driven token/certificate rotation | Secret input genuinely changes | Pin inputs during idempotency test or test rotation separately |
| External audit event logging | Each run intentionally writes a new record | Do not use `changed` as host state proxy; verify business behavior |
| Deployments generating new build IDs | Pipeline supplies a new value each run | Pin version/build ID when testing idempotency |
| Unconditional `command` tasks | Module lacks state awareness | Use state modules, `creates`/`removes`, or guards |
| Unconditional reload commands | Task explicitly requests action every pass | Move reloads/restarts into handlers |
| Read-only script reporting `changed` | Inaccurate change reporting | Set `changed_when: false` **only if truly non-mutating** |
| External tool rewriting metadata | System state modified outside Ansible | Investigate drift and establish a single source of truth |

If a task legitimately acts on every run (e.g., connectivity probing or audit logging), design and evaluate it separately rather than forcing every `changed` to zero just for clean reports.

### Drift Remediated During a Run Is Not a Bug

Suppose after pass 1, a monitoring script or administrator alters a file managed by Ansible. On the next run, `template` reports `changed` and restores the file. That shows **Ansible converging back to the target**. Run one more pass with stable inputs to confirm no redundant changes remain.

Operationally, resolve the **source of drift** if multiple tools keep overwriting the same resource.

## 13. Finding Root Causes When Pass 2 Still Reports `changed`

Investigate in order:

1. **Identify task and host:** record the exact task name, host, and module reporting `changed`, not just the recap total.
2. **Check input data:** did inventory, extra vars, Vault, timestamps, package versions, or service discovery outputs change?
3. **Inspect what the task actually did:** write a file, adjust mode/owner, run a command, call an API, or restart a service?
4. **Review `--diff` when safe:** compare file contents or attributes; never print diffs containing secrets.
5. **Read module documentation:** verify check-mode behavior, `changed` semantics, and idempotency support.
6. **Fix the root cause:** switch to state modules, stabilize input contracts, fix templates, or place restarts in handlers.
7. **Re-run two passes:** after fixing and converging, verify stability returns.

Quick diagnostic table:

| Symptom | Common cause | Remediation |
|---|---|---|
| Template reports `changed` every run | Contains timestamp/UUID or unstable ordering | Remove volatile data, use stable versions, sort where appropriate |
| File always changes mode/owner | Another task or system tool modifies attributes | Establish single source of truth and align permissions |
| `command` task always `changed` | Lacks state detection | Use proper module, `creates`, or accurate `changed_when` |
| `shell` task appends line every run | Does not check existing file content | Use `lineinfile` or `template` |
| Service restarts every run | Unconditional `state: restarted` | Move to handler, notify only when config changes |
| Package upgrades on pass 2 | Using `latest` and repo published a newer build | Pin/evaluate versions and keep package sources constant |
| Few hosts `changed`, most `ok` | Per-host drift or differing host/group vars | Inspect per-host state and variable precedence |
| Only check mode differs from real run | Module predicts changes or skips | Test for real in an authorized environment |
| Recap `changed=0` yet file is wrong | Task does not manage that resource or suppresses `changed` | Add verification/readiness checks and validate config contract |
| Tasks pass yet API fails post-deploy | Missing health checks or unready dependencies | Verify services, connectivity, and business endpoints |

## 14. Mistakes When Writing Idempotency Tests

### 14.1. Running Pass 2 on a Different Environment

If pass 1 ran on development and pass 2 on production, output differences are normal. The test is valid only across **identical hosts and identical desired configurations**.

### 14.2. Using `--check` Instead of Pass 2

Check mode only simulates and can skip tasks or mispredict commands, cloud APIs, and not-yet-created resources. Run **two real executions on a test environment** to verify true behavior.

### 14.3. Putting `changed_when: false` on Every Task

This merely hides the signal without preventing side effects. If a command restarts a service on every run, reporting `ok` does not stop the restarts.

### 14.4. Skipping Final State Verification

A script may report `ok` while leaving files uncreated or services dead. Check idempotency alongside **correctness**: right file content/permissions, running services, and passing health checks.

### 14.5. Sharing Production Hosts for Uncontrolled Tests

Running two real passes can cause mutations or outages on the first pass. Use lab/staging environments, scope inventory/hosts tightly, preview with `--check --diff`, and coordinate execution windows per organizational policy.

## 15. Hands-On Exercises

**Exercise 1 — Basic two-pass test.** Create `site.yml` and the template from Section 3. Run the playbook twice on localhost and record the recap each time. Explain why pass 1 may show `changed>0` while pass 2 should show `changed=0`.

**Exercise 2 — Fixing drift.** Edit `sandbox/demo.conf` in the lab to a different value. Re-run the playbook, identify the task restoring the file, and prove the subsequent pass makes no changes.

**Exercise 3 — Finding false changes.** Add a task `command: uname -r`. Observe pass 2's recap, then add `changed_when: false` for this genuinely read-only task. Explain why this approach fits only non-mutating commands.

**Exercise 4 — Replacing shell with state modules.** Create a test file by appending the same line across two runs. Replace it with `lineinfile` or `copy/template` and confirm lines stop duplicating.

**Exercise 5 — Timestamps in templates.** Add `generated_at = {{ now().isoformat() }}` to the lab template and run twice. Replace it with a fixed `demo_release_version`, re-run, and compare recaps.

**Exercise 6 — Handlers and services.** On a lab VM with an authorized service, move restart into a handler notified by a template. Run two passes and identify what causes the handler to run or skip.

**Exercise 7 — Multi-host testing.** Using an authorized staging VM group with fixed inventory and vars, run the playbook with appropriate `--limit` or `serial`. Compare per-host `changed` counts; investigate if only one machine exhibits drift.

**Exercise 8 — Verifying final state.** Use `stat`, `slurp`, and `assert` to verify mode, checksum, or content after convergence. Explain why `changed=0` alone does not prove correctness.

### Self-Assessment Questions

1. Is a playbook with `failed=0` on every run necessarily idempotent?
2. Why might pass 1 show `changed>0` while pass 2 is expected to show `changed=0`?
3. When a file is manually edited between two runs, what does `changed=1` on pass 2 indicate?
4. How do `state: started` and `state: restarted` differ in idempotency testing?
5. How can `changed_when: false` mask a command's side effects?
6. Why can a timestamp in Jinja2 make a template change on every pass?
7. When is `creates` appropriate with `command`, and what are marker-file limitations?
8. What does `--check --diff` help prepare, and what does it fail to prove?
9. Why must inventory, variables, package/collection versions, and data sources stay constant when comparing two passes?
10. Beyond the recap, what should you check to confirm a service actually reached the right state?

## Key Takeaways

- **Idempotency** is the ability to re-apply the same configuration to a converged state **without producing redundant changes**.
- **Two real runs on the same hosts and inputs**, paired with post-pass-1 state verification, form the core test.
- **`changed=0` on pass 2** is a good signal, but must be paired with `failed=0` and actual file, service, and health verification.
- **State-declarative modules, stable variables, and handlers** generally keep playbooks safely repeatable compared to unguarded shell/command tasks.
- **Remediated drift is an expected change**; run one more pass after convergence to distinguish it from redundant repeated changes.
- **Inventories, Vault, check mode, diffs, CI, and staging runs** help embed idempotency into consistent multi-host management workflows.
