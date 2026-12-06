# Understanding `--check` Simulation Scope by Module Support Level

Before deploying a playbook across multiple hosts, operators need to know what changes Ansible expects to make. **Check mode**, enabled with the **`--check`** command-line option, allows certain modules to evaluate the current state and predict changes without applying them to the managed node.

However, check mode is **neither a complete replica of a real run nor a sandbox that guarantees no side effects**. The level of simulation depends on each module, each task, and the data available at runtime. Some modules have full support, some have partial support, and some have no support. A task that depends on the result of a preceding task may be skipped or take a different conditional branch because the predicted state does not match actual execution data.

This lesson belongs to the **Check Mode** chapter of the Ansible module and focuses on how to accurately read the simulation scope of `--check` according to module support levels. You will learn how to combine check mode with diff mode, understand `register`, `when`, handlers, task-level `check_mode`, and test in a lab before expanding a rollout. The goal is to use simulation output as a useful review signal while clearly identifying parts that still require verification via a controlled run.

## 1. What is check mode?

Run a playbook with:

```bash
ansible-playbook -i inventory.ini site.yml --check
```

Ansible places the run into **check mode**. Modules that support this mode can inspect the current state and predict whether the task would make changes. For example, the `ansible.builtin.copy` module can compare the source content against the destination file and report that it would change the file in a real run.

A simulated result might look like:

```text
TASK [Tao file cau hinh]
changed: [web01]

PLAY RECAP
web01 : ok=1 changed=1 unreachable=0 failed=0
```

In check mode, `changed` here means **the module predicts a change if applied**, not that the file has been successfully written on the system. Read the output together with the module name, its check mode support, and task conditions.

### 1.1. What is check mode useful for?

- Estimating which state-managing tasks are likely to make changes.
- Catching certain configuration, parameter, path, or input data errors before a real run.
- Viewing the scope of expected changes when combined with `--diff`.
- Narrowing the rollout with `--limit` to review a single group or host first.
- Supporting pull request workflows, change approvals, and periodic infrastructure checks.

### 1.2. What does check mode NOT guarantee?

- It does not guarantee that every task is executed and fully simulated.
- It does not guarantee that every `when` expression sees the same result as in a real run.
- It does not prove that a service will start, an application will work, or an API will return the expected response.
- It does not guarantee no side effects from modules, lookups, plugins, or tasks forced to run normally.
- It does not replace permission checks, connectivity checks, staging tests, or rollback plans.
- It does not automatically ensure sensitive data is safe to display in diffs or logs.

**Right mental model:** `--check` is an execution mode with simulation behavior determined by the capabilities of each Ansible component. The results aid review, but you must inspect exactly which tasks were simulated, which were skipped, and which still need separate verification.

## 2. Enabling check mode and limiting execution scope

### 2.1. Enabling from the command line

```bash
ansible-playbook -i inventory.ini site.yml --check
```

You can combine it with a host limit:

```bash
ansible-playbook -i inventory.ini site.yml \
  --limit web01 --check
```

`--limit` only narrows the set of hosts targeted by the playbook. It does not increase a module's check mode support level.

### 2.2. Combining with syntax-check and list-hosts

The following two commands serve different purposes from check mode:

```bash
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --list-hosts
```

- `--syntax-check` checks syntax and certain structural issues in the playbook.
- `--list-hosts` lists the hosts selected by the playbook.
- `--check` runs the playbook in the simulation mode supported by the modules.

None of these three commands proves that the deployed application will work properly. A review workflow typically uses all three to verify different aspects.

### 2.3. Inspecting the effective configuration

You can inspect the Ansible configuration in use:

```bash
ansible --version
ansible-config dump --only-changed
```

Especially when running in CI or an Execution Environment, confirm the exact `ansible-core` version, inventory, plugins, and configuration being used. Results on a local developer machine may differ from the pipeline runner.

## 3. Module check mode support levels

Ansible documents check mode support in each module's documentation. In practice, distinguish three categories:

| Support level | Behavior | How to read the result |
| --- | --- | --- |
| Full support or appropriate for the module's purpose | The module can inspect state and predict changes without applying the managed change | `ok`/`changed` results have predictive value, but real-world conditions still need verification |
| Partial support | The module simulates only some cases or relies on currently available data | Read check mode notes in the docs; do not extrapolate results to all branches |
| No support | The task may be skipped in check mode or provide no useful prediction | Not seeing the task run does not mean a real run does nothing |

Module documentation typically includes a **Check mode** or `check_mode` section. Depending on the version, a module may mark support as `full`, `partial`, or `none`. Always check the installed version.

### 3.1. State-managing modules that are usually helpful in check mode

Modules such as:

- `ansible.builtin.copy`
- `ansible.builtin.template`
- `ansible.builtin.file`
- `ansible.builtin.lineinfile`
- `ansible.builtin.package`
- `ansible.builtin.service` or `ansible.builtin.systemd_service`

typically have documented check mode capabilities, but you should not assume all parameters and states are simulated identically. For instance, a file-management module can predict that a file needs to be created, whereas a service module cannot prove the actual process will start successfully from simulation alone.

Look up each module:

```bash
ansible-doc -t module ansible.builtin.copy
ansible-doc -t module ansible.builtin.template
ansible-doc -t module ansible.builtin.service
ansible-doc -t module ansible.builtin.command
```

Read the **Attributes** section and **check mode** notes in the output. Do not rely on memory that a module "usually supports it" to conclude a specific task is fully simulated.

### 3.2. Unsupported or partially supported modules

If a module does not support check mode, the task may be skipped when the play runs with `--check`. If a module has partial support, it may skip an action or rely on current data without simulating the full sequence of operations.

This creates a hazard: overall output may show `failed=0`, yet an important task was never actually checked. Therefore, when reviewing, inspect the list of executed tasks, skipped tasks, and module messages; do not rely solely on Play Recap.

## 4. Key example: command and shell have partial check mode

`ansible.builtin.command` and `ansible.builtin.shell` cannot generally determine whether an arbitrary command is safe to run or predict its side effects. Consequently, their check mode is limited.

### 4.1. Typical command tasks may be skipped

Example:

```yaml
- name: Chay lenh cap nhat metadata
  ansible.builtin.command:
    argv:
      - /usr/local/bin/update-metadata
      - --apply
```

In check mode, a command task without suitable prediction metadata is usually skipped because Ansible does not know what the command will modify. In a real run, the program can still execute and alter the system.

Never interpret `skipping` output as meaning the program does not need to run or has no impact.

### 4.2. creates and removes assist prediction in some cases

The command module can use `creates` or `removes` to provide a state signal:

```yaml
- name: Tao marker neu chua ton tai
  ansible.builtin.command:
    argv:
      - /usr/bin/touch
      - /tmp/ansible-check-demo.marker
    creates: /tmp/ansible-check-demo.marker
```

When the `creates` file already exists, Ansible knows the command does not need to run according to module logic. When the file does not exist, check mode can predict the task will change without executing the file-creation command.

However, `creates` only expresses a condition based on file existence; it does not analyze marker content, verify the file holds valid data, or prove the program will succeed in a real run.

Similarly, `removes` allows checking a condition based on the existence of a path to be removed. Read the module documentation before relying on these conditions in critical workflows.

### 4.3. Avoid using shell just to get check mode

If a dedicated state-managing module exists, prefer that module. For example, using `ansible.builtin.file` to ensure a directory exists is usually clearer and more predictable than calling `mkdir -p` via shell.

```yaml
- name: Dam bao thu muc ton tai
  ansible.builtin.file:
    path: /opt/demo-api
    state: directory
    mode: "0755"
```

Dedicated modules typically declare desired state, provide idempotence, and support check/diff mode better than general-purpose shell commands.

## 5. How does check mode affect register and when?

A subtle issue is that a subsequent task may depend on the result of a previous task. If the earlier task is skipped or only partially predicted, the `register` variable will not necessarily have the same structure and data as in a real run.

Example:

```yaml
- name: Chay cong cu kiem tra
  ansible.builtin.command:
    argv: [/usr/local/bin/app-check]
  register: app_check

- name: Hien thi neu kiem tra thanh cong
  ansible.builtin.debug:
    msg: "Application passed"
  when: app_check.rc == 0
```

If the command task is skipped in check mode, you cannot assume `app_check.rc` has the same value as when the program runs normally. The debug task may be skipped or the condition may fail to evaluate as expected.

### 5.1. Using the ansible_check_mode variable

Ansible provides the special variable `ansible_check_mode` to determine whether the playbook is running in check mode:

```yaml
- name: Bao cao che do chay
  ansible.builtin.debug:
    msg: >-
      {{ 'Dang check mode' if ansible_check_mode
         else 'Dang chay binh thuong' }}
```

You can use it in conditionals:

```yaml
- name: Chi chay buoc kiem tra phu khi khong o check mode
  ansible.builtin.command:
    argv:
      - /usr/local/bin/verify-live-state
  when: not ansible_check_mode
  changed_when: false
```

Be careful: `when: not ansible_check_mode` causes the task **not to be checked in check mode**. This can be appropriate for a step that only makes sense once the system has actually changed, but it must not be treated as having verified that the task is safe or correct.

### 5.2. Branching for check mode

Some playbooks may need an alternative state-reading step when in check mode:

```yaml
- name: Doc trang thai bang command khi chay that
  ansible.builtin.command:
    argv: [/usr/local/bin/app-status, --json]
  register: app_status
  changed_when: false
  when: not ansible_check_mode

- name: Bao cao rang trang thai live chua duoc doc
  ansible.builtin.debug:
    msg: "Check mode: bo qua truy van trang thai phu thuoc thay doi live"
  when: ansible_check_mode
```

This is a way to make data limitations explicit, not a replacement simulation. If later tasks need `app_status`, adjust the logic so it does not access data not produced in check mode or explicitly provide simulated input data.

### 5.3. Do not set fake defaults to mask unchecked states

Avoid patterns like:

```yaml
when: app_status.rc | default(0) == 0
```

if `rc` is absent because the prior task was skipped. Defaulting to 0 can mislead the playbook into thinking "the check succeeded". Instead, check `ansible_check_mode`, `is skipped`, or an appropriate existence condition; explicitly record that the state has not been evaluated.

## 6. Task-level check mode with check_mode

You can adjust check mode behavior for a single task using the `check_mode` attribute.

### 6.1. Forcing a task to run only in simulation mode

```yaml
- name: Luon mo phong task nay
  ansible.builtin.copy:
    content: "demo\n"
    dest: /tmp/ansible-check-mode.txt
  check_mode: true
```

`check_mode: true` forces the task to run in check mode even when the playbook is executed normally. The module still needs check mode support to make useful predictions; this does not make an unsupported module fully simulated.

### 6.2. Forcing a task to run for real even when the playbook uses --check

```yaml
- name: Lay mot thong tin can thiet bang lenh chi doc
  ansible.builtin.command:
    argv: [/usr/bin/hostname]
  register: controller_target_name
  changed_when: false
  check_mode: false
```

`check_mode: false` instructs this task to run normally even when the entire playbook is invoked with `--check`. That **means the task can actually execute** during a run where the operator thinks only simulation is happening.

Use this only when the action is proven read-only, has acceptable impact, and is genuinely required to supply data to other tasks. Never set `check_mode: false` on restart tasks, file deletions, account modifications, or deployment commands just so "check mode runs every task".

### 6.3. Decision table

| Attribute | Effect |
| --- | --- |
| Not declared | Follows the playbook's overall execution mode |
| `check_mode: true` | Forces the task into check mode |
| `check_mode: false` | Forces the task to run normally, even when the playbook runs with `--check` |

Before using either explicit value, ask: can the task cause changes, read secrets, connect to external systems, and will its output be logged?

## 7. Diff mode: viewing expected content changes

The **`--diff`** option instructs Ansible to show differences for modules that support diff mode. It is commonly helpful with file-management modules such as `copy`, `template`, `lineinfile`, or other modules capable of reporting diffs.

Run them together:

```bash
ansible-playbook -i inventory.ini site.yml --check --diff
```

The output can show both current content and expected content. That lets reviewers inspect specific changes rather than only seeing that a task might be `changed`.

### 7.1. Template example

```yaml
- name: Tao file app.conf tu template
  ansible.builtin.template:
    src: templates/app.conf.j2
    dest: /tmp/app.conf
    owner: root
    group: root
    mode: "0644"
```

In check/diff mode, the module can render the template on the control node, compare it with the destination file on the managed node, and display the difference if the module supports it. This is useful review information to confirm whether Jinja2 variables produced the right configuration.

### 7.2. Diff has limitations

- Not all modules support diff mode.
- No diff does not mean no changes.
- Some modules only provide diff information under specific conditions.
- A diff of a large file can be hard to review or produce very long output.
- Sensitive data can appear in diffs if left unprotected.

Do not use `--diff` unconditionally in pipelines handling passwords, tokens, private keys, connection strings, or files containing sensitive information.

### 7.3. Protecting data with no_log

Example of a template task that may contain secrets:

```yaml
- name: Tao cau hinh co secret
  ansible.builtin.template:
    src: templates/secret-app.conf.j2
    dest: /etc/demo-api/secret-app.conf
    mode: "0600"
  no_log: true
```

`no_log: true` helps restrict task output containing sensitive data. Still, understand your environment's logging/callback policy and test to be sure data is not printed through another path. It does not encrypt the destination file; use Ansible Vault or a secret manager to protect data at rest and in distribution.

## 8. Handlers in check mode

Handlers are triggered by notifying tasks when the task reports changed. In check mode, a supporting module can **predict** changed; therefore handlers can be notified in simulation.

Example:

```yaml
tasks:
  - name: Tao file cau hinh
    ansible.builtin.copy:
      content: "mode=demo\n"
      dest: /tmp/demo.conf
    notify: Simulate reload

handlers:
  - name: Simulate reload
    ansible.builtin.debug:
      msg: "Handler duoc notify"
```

If copy predicts the file will change, the handler can be queued. However, if the handler uses a module that does not support check mode, it may be skipped or produce no useful prediction.

**Do not assume a handler actually restarted a service** just because check mode output includes a handler line. Distinguish:

- The source task predicted changed.
- The handler was notified in the simulated flow.
- Whether the handler's module supports check mode.
- Whether a real run completes and the service works properly.

When you need to verify a service after a change, test on staging/lab and confirm with a health check after real execution.

## 9. Tasks that can cause side effects even during review

Check mode should not be treated as an absolute security boundary. A playbook can invoke lookup plugins, external plugins, or tasks forced to run for real. Those components can read files, contact external services, or perform actions not simulated the way you expect.

### 9.1. Lookups and control node data

Standard lookup plugins execute on the control node / Execution Environment. For example, `lookup('ansible.builtin.file', ...)` reads a local file. Check mode does not turn every lookup into a simulated operation; the plugin can still be evaluated to supply data to the task.

If a lookup calls an external service or reads a secret, verify permissions, logging, network access, and when that plugin executes.

### 9.2. Command/shell and tasks forced to run normally

A task with `check_mode: false` still runs normally during a `--check` run. In addition, some plugins/actions have their own behavior. Do not infer safety solely from `--check` being on the command line.

### 9.3. Other risks

- A task may read sensitive files or metadata and place them into variables/logs.
- A custom plugin might not honor expected simulation behavior.
- An external API or service may receive queries, write logs, or count requests even if the main module simulates changes.
- Runtime variables and conditions can alter execution branches.
- A module might not simulate the side effects of a multi-step procedure.

Therefore, before running `--check`, review the playbook, plugins, and tasks with `check_mode: false`; do not treat the CLI flag as a protective layer replacing permission and side-effect review.

## 10. Lab: observing check mode and diff mode

This lab uses `localhost` with a local connection and files in `/tmp`. It lets you inspect `copy` module predictions without needing a remote VM.

### 10.1. Project structure

```text
ansible-check-mode-lab/
├── inventory.ini
└── site.yml
```

File `inventory.ini`:

```ini
[lab]
localhost ansible_connection=local
```

### 10.2. Playbook site.yml

```yaml
---
- name: Quan sat check mode va diff mode
  hosts: lab
  gather_facts: false

  vars:
    demo_content: |
      application: demo-api
      environment: lab
      port: 8080

  tasks:
    - name: Dam bao file cau hinh co noi dung mong muon
      ansible.builtin.copy:
        dest: /tmp/ansible-check-mode-lab.yml
        content: "{{ demo_content }}"
        mode: "0644"
      register: config_copy
      notify: Simulate reload

    - name: Bao cao che do va ket qua du bao
      ansible.builtin.debug:
        msg:
          check_mode: "{{ ansible_check_mode }}"
          changed_predicted_or_applied: "{{ config_copy.changed | default(false) }}"

  handlers:
    - name: Simulate reload
      ansible.builtin.debug:
        msg: "Handler duoc notify boi task copy"
```

The handler uses `debug` to illustrate the notify flow; the lab does not start or reload any system service.

### 10.3. Running syntax check and check/diff

```bash
ansible --version
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --check --diff
```

If the destination file does not yet exist, copy can report predicted `changed` and diff shows the expected content. However, the copy task does not write the file in check mode. The debug handler may be notified depending on the module's simulation behavior and version.

Read the `check_mode` value in debug: it shows the playbook actually ran in check mode. The `changed_predicted_or_applied` field here represents the `changed` flag returned by the module in the current mode; with `--check`, read it as a prediction.

### 10.4. Running for real and running again

Run normally:

```bash
ansible-playbook -i inventory.ini site.yml
```

On the first run, the file is created and the copy task typically reports changed; the debug handler runs. Run it a second time:

```bash
ansible-playbook -i inventory.ini site.yml
```

If the content remains identical, copy usually reports `changed: false` and the handler does not run. At this point you can run again:

```bash
ansible-playbook -i inventory.ini site.yml --check --diff
```

If the actual state matches, check mode typically predicts no changes needed. This lets you observe the difference between **predicting before applying** and **confirming the achieved state after a real run**.

### 10.5. Trying command with creates

Add a task:

```yaml
- name: Du doan tao marker neu chua ton tai
  ansible.builtin.command:
    argv:
      - /usr/bin/touch
      - /tmp/ansible-check-mode-lab.marker
    creates: /tmp/ansible-check-mode-lab.marker
```

In check mode, Ansible can predict the command needs to run when the marker does not yet exist without executing `touch`. Only a real run creates the marker. Afterward, check mode can recognize that the file exists and predict the command does not need to run.

Verify the file with `stat` or a read-only command after a real run. Do not use check mode to conclude that an arbitrary program executed successfully.

## 11. Diagnosing when simulation output differs from a real run

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Task disappears or is skipped in check mode | Module lacks check mode support or insufficient info to simulate | Check `ansible-doc`, identify tasks needing separate testing |
| Check mode reports changed but file did not change | It is a prediction; task did not apply changes | Run normally in lab/staging and verify the file |
| Subsequent task reports register variable undefined | Preceding task was skipped or result lacks expected fields | Audit `when`, check `ansible_check_mode`, avoid accessing missing fields |
| `when` branch differs from real run | Condition depends on state only present after real changes | Separate prediction steps from live verification; do not assume identical data |
| Command yields no check mode result | Command/shell lacks sufficient `creates`/`removes` or full simulation support | Use an idempotent module, or design a separate read-only check |
| Service handler does not behave as expected | Handler module has different check mode support or source task did not report changed | Check docs for both source and handler modules; test in staging |
| Diff is empty despite task changed | Module lacks diff support or has no diff content | Do not infer no change; consult module documentation |
| Diff leaks password/token | Sensitive content included in output | Restrict diff, use `no_log`, Vault/secret manager, and audit logs |
| Check mode still invokes a command | Task has `check_mode: false` or plugin has custom behavior | Review all invoked tasks/plugins and execution permissions |
| Syntax-check passes but check mode fails | Valid syntax but runtime data, connection, or module issue | Inspect per-task output and execution environment |
| Check mode passes but real run fails | Simulation does not fully verify services, APIs, permissions, or side effects | Run real test on staging, check health and logs |

### 11.1. Investigation workflow

```text
Does the task appear in output?
          |
          +-- No --> Check when, tags, host pattern,
          |          and check-mode support
          |
          v
Does the module support check mode?
          |
          v
Is the result a prediction or actual state?
          |
          v
Do register/when/handlers depend on a skipped task?
          |
          v
Is there check_mode: false or a plugin side effect?
          |
          v
Compare against a staging run and managed node state
```

## 12. Controlled change review workflow

Check mode is most valuable when placed inside a multi-step workflow:

1. **Inspect scope:** confirm inventory, host groups, and `--limit`.
2. **Check structure:** run `--syntax-check`; inspect `--list-hosts`.
3. **Review simulation:** run `--check` to see which tasks modules predict as changed, skipped, or failed.
4. **Review content:** add `--diff` for non-secret files and supported modules.
5. **Check module support:** identify which critical tasks are partial/none and which tasks are forced to run for real.
6. **Test in staging:** run for real with a narrow scope, verify application state and logs.
7. **Controlled rollout:** use `serial`, `--limit`, health checks, and a rollback procedure.
8. **Post-apply verification:** read file state, service status, endpoints, and business outcomes.

Example commands:

```bash
ansible-playbook -i inventories/staging/hosts.yml site.yml --syntax-check
ansible-playbook -i inventories/staging/hosts.yml site.yml --list-hosts
ansible-playbook -i inventories/staging/hosts.yml site.yml --limit web01 --check --diff
```

The paths above are examples for a repository with a staging inventory. Replace them with your project's actual layout.

### 12.1. Do not use check mode as the sole approval criterion

A change may require verification across multiple layers:

- Did the configuration render properly?
- Did the module predict accurately?
- Did the service reload/restart successfully?
- Is the endpoint responding properly?
- Do metrics and logs show the application is stable?
- Can the remaining hosts continue serving traffic while a batch is updating?

Check mode mainly helps preview the changes that Ansible/modules know how to simulate. Application behavior checks usually need to be executed on staging or an appropriate test environment.

## 13. Self-check exercises

**Q1.** You run `--check` and a copy task reports changed. Has the file on the managed node been written?

**Answer:** No. `changed` is a prediction in check mode, not proof that the change was applied.

**Q2.** Does a command task skipped in check mode prove the command is unnecessary?

**Answer:** No. The module may be unable to simulate the command. Check its check mode support and design a separate verification.

**Q3.** Why might `register` lack `rc` in check mode?

**Answer:** The preceding task may have been skipped or did not execute the module in a way that produces an `rc` field. Subsequent tasks must account for skipped status and the current mode.

**Q4.** What does `check_mode: false` do when running a playbook with `--check`?

**Answer:** It forces that specific task to run normally. That task can make real changes, so use it only for actions evaluated as safe and necessary.

**Q5.** Should `--diff` be enabled unconditionally for playbooks containing secrets?

**Answer:** No. Diff can display sensitive data. Control output, use `no_log` appropriately, and avoid diffing secret files.

**Q6.** If a handler is notified in check mode, can you conclude the service restarted successfully?

**Answer:** No. Handlers are also subject to check mode and module support; verify the service during a real run.

**Q7.** How do `syntax-check`, `check`, and `diff` differ?

**Answer:** Syntax-check validates playbook structure/syntax; check mode simulates tasks according to support level; diff mode displays differences for supported modules.

## 14. Checklist before relying on --check output

- [ ] Verified inventory, host pattern, and `--limit` scope.
- [ ] Ran `--syntax-check` and `--list-hosts` separately.
- [ ] Checked check mode support level for each critical module using docs for the exact version.
- [ ] Distinguished simulated tasks, partial tasks, and skipped tasks.
- [ ] Inspected `command`/`shell`, `creates`, `removes`, and tasks with `check_mode: false`.
- [ ] Audited `when` expressions, `register` data, and dependencies that may be missing when prior tasks are skipped.
- [ ] Verified handlers notified by predicted changed tasks and whether handler modules have appropriate support.
- [ ] Used `--diff` selectively; did not expose passwords, tokens, private keys, or secret configurations.
- [ ] Audited lookups/plugins that may read data or contact external services.
- [ ] Tested critical tasks on localhost or staging in the appropriate execution mode.
- [ ] Verified actual state and health after applying changes.
- [ ] Have a batched rollout plan and error-handling strategy before wide deployment.

**Key takeaway:** `--check` helps Ansible predict changes based on each module's support level; `--diff` helps review content differences when provided by the module. Simulation results are not proof that every task was checked or that the system will work properly after deployment. By understanding module limits, reading skipped/changed states, protecting secrets, and verifying on staging, you can use check mode as a reliable review step in infrastructure operations.
