# Evaluating Tasks with check_mode: false Even When Running --check in Ansible

## 1. Why must some tasks run for real during a check run?

Ansible's `--check` mode helps predict changes a playbook might make without applying most of those changes to managed nodes. This is a helpful step before deploying infrastructure configuration. However, some verification steps need to **execute a real command to return reliable results**, even while the rest of the playbook runs in check mode.

For example, after preparing an Nginx configuration file in check mode, you might want to run `nginx -t` to verify syntax. If the task uses `ansible.builtin.command` without `creates`/`removes`, Ansible usually skips the command during `--check` because `command` cannot safely predict the side effects of an arbitrary command. In that case, operators need a way to declare explicitly that **this specific check task must run normally**.

The **`check_mode: false`** keyword provides that exception. The task executes as in a normal run even when the playbook is invoked with `--check`. This is useful for read-only verification commands, but it can also cause real changes if the task writes files, deletes data, restarts services, or calls side-effecting APIs.

This lesson belongs to the **Check Mode** chapter of module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. It ties together inventory, playbooks, modules, Jinja2 variables, roles/collections, secret protection with Vault, and change-verification workflows before operating across multiple hosts.

After this lesson, you will be able to:

1. Explain how `check_mode: false` works at the task level.
2. Distinguish the playbook's check mode status from a specific task's execution mode.
3. Use `ansible_check_mode` to adapt logic to the check context.
4. Combine `check_mode: false` with `register`, `when`, `assert`, and validators.
5. Identify the risks of forcing a side-effecting task to run for real during `--check`.
6. Design narrow, clearly named exceptions backed by verification evidence.

## 2. Default check mode and task-level exceptions

When running:

```bash
ansible-playbook -i inventory.ini site.yml --check
```

Ansible places the playbook into **check mode**. Modules supporting this mode can simulate changed states without applying real changes. Modules without check mode support are skipped or fail to provide complete results. Simulation capability is a per-module property; not every task has an accurate simulation.

If a task declares:

```yaml
- name: Chạy validator cấu hình Nginx thật
  ansible.builtin.command:
    cmd: nginx -t
  check_mode: false
  changed_when: false
```

That task **opts out of check mode** and runs as though `--check` were absent. The playbook remains in check mode; only this task is forced to execute normally.

| Run mode | Task without override | Task with check_mode: true | Task with check_mode: false |
| --- | --- | --- | --- |
| Normal run | Runs normally | Forced to run in check mode | Runs normally |
| Run with --check | Depends on module support | Runs in check mode | Runs normally; may cause side effects |

`check_mode: false` is a **task-level decision**, not an option that disables check mode for the whole playbook. Neither is it a mock mechanism or a "validator-only mode"; Ansible executes the actual module/action with the declared parameters.

### Decision flow

```mermaid
flowchart TD
    A["Run ansible-playbook --check"] --> B["Playbook in check mode"]
    B --> C["Ansible reads task"]
    C --> D{"Does task have check_mode override?"}
    D -->|"No"| E["Use playbook check mode"]
    D -->|"check_mode: true"| F["Force task into check mode"]
    D -->|"check_mode: false"| G["Force task to run normally"]
    E --> H["Module simulates, skips, or handles per support"]
    F --> H
    G --> I["Module executes for real and may change system"]
```

## 3. Example: running nginx -t while the playbook uses --check

```yaml
---
- name: Kiểm tra thay đổi cấu hình Nginx
  hosts: web
  become: true
  tasks:
    - name: Dự báo nội dung file cấu hình mới
      ansible.builtin.template:
        src: templates/site.conf.j2
        dest: /etc/nginx/conf.d/site.conf
        owner: root
        group: root
        mode: '0644'

    - name: Chạy nginx -t để kiểm tra cú pháp thực tế
      ansible.builtin.command:
        cmd: nginx -t
      check_mode: false
      changed_when: false
```

When running `--check`:

1. The template task uses the module's check mode capability to predict whether the file would change; the file content is not written per normal check mode behavior.
2. The `nginx -t` task is forced to run for real. The validator reads the configuration **currently on the managed node** at that moment and returns the real execution result.
3. Because the new file has not been written in check mode, the validator command may be checking the **old file**, not the predicted content from the template.

This is a critical limitation. `check_mode: false` makes the validator run for real, but does not automatically materialize the predicted template output on the managed node. If you want to validate the rendered content itself, use a different strategy: render to a controlled temporary file and validate that temp file, or use the template module's `validate` parameter during real deployment. Never assume `nginx -t` in this example verified the predicted template content under check mode.

### When is a check command safe?

`nginx -t` is a syntax validation command that does not intentionally alter the running configuration. Even so, you must understand the exact program invoked. Do not take a command named "check", "validate", or "test" as proof that it has no side effects.

Before setting `check_mode: false`, determine:

- Does the command write files, modify databases, restart services, or update remote state?
- Could the command send POST/PUT/DELETE requests to an API?
- Does the command read secrets and print them to stdout/stderr?
- Does the command run across all inventory hosts or delegate to another machine?
- If run repeatedly, does it cause duplicate effects?

## 4. Distinguishing task check_mode from ansible_check_mode

Ansible provides the special variable `ansible_check_mode` to indicate whether the current playbook invocation is in check mode. The variable reflects the playbook run context:

```yaml
- name: Hiển thị trạng thái check mode
  ansible.builtin.debug:
    msg: "Playbook check mode = {{ ansible_check_mode }}"
```

In a normal run, `ansible_check_mode` is `false`; when invoked with `ansible-playbook --check`, it is `true`.

Key distinctions:

- `ansible_check_mode` describes the **playbook invocation context**.
- `check_mode: false` forces a **specific task** to run normally.
- Do not assume `check_mode: false` turns `ansible_check_mode` into `false` across the playbook. It still reflects that the playbook was invoked in check mode.

You can use `ansible_check_mode` to select logic branches:

```yaml
- name: Thông báo đang chạy quy trình kiểm tra
  ansible.builtin.debug:
    msg: "Đang thực hiện kiểm tra trước triển khai"
  when: ansible_check_mode

- name: Thông báo khi triển khai bình thường
  ansible.builtin.debug:
    msg: "Đang chạy quy trình áp dụng cấu hình"
  when: not ansible_check_mode
```

This example only displays messages. When a task with `check_mode: false` runs inside a `--check` playbook, do not use `ansible_check_mode` to conclude that task was simulated; inspect the task's own override.

### Running an extra validator only during a check run

```yaml
- name: Chỉ chạy validator bổ sung trong lần kiểm tra
  ansible.builtin.command:
    cmd: /usr/local/bin/app-config-check --current
  check_mode: false
  changed_when: false
  when: ansible_check_mode
```

In a normal run, the condition is false so the task is skipped. In a `--check` run, the condition is true and the task is forced to execute for real. Ensure the validator is read-only and its output contains no secrets.

## 5. check_mode: true and false

The task keyword can also use `check_mode: true` to force a task into check mode even when the playbook is invoked normally. The two values express opposite override directions:

```yaml
tasks:
  - name: Luôn dự báo thay đổi file cấu hình
    ansible.builtin.template:
      src: app.conf.j2
      dest: /etc/app/app.conf
    check_mode: true

  - name: Luôn chạy validator thật
    ansible.builtin.command:
      cmd: /usr/local/bin/app-config-check /etc/app/app.conf
    check_mode: false
    changed_when: false
```

In this example, the template task always runs in check mode; the validator task always executes normally. Even when the playbook omits `--check`, both tasks behave differently because each task has its own override.

## 6. Combining check_mode: false with register and assert

A task that executes for real can register its result so subsequent tasks use it in conditionals or assertions:

```yaml
---
- name: Kiểm tra dung lượng filesystem trước thay đổi
  hosts: app
  gather_facts: false
  tasks:
    - name: Đọc dung lượng filesystem hiện tại
      ansible.builtin.command:
        cmd: df -P /var
      check_mode: false
      changed_when: false
      register: var_filesystem_result

    - name: Hiển thị kết quả đọc trạng thái
      ansible.builtin.debug:
        var: var_filesystem_result.stdout_lines

    - name: Xác nhận lệnh đọc đã trả kết quả
      ansible.builtin.assert:
        that:
          - var_filesystem_result.rc == 0
        fail_msg: "Không đọc được trạng thái filesystem /var"
```

The `df -P /var` task executes for real even if the playbook runs with `--check`, because its output is needed for analysis. `changed_when: false` accurately reflects the read-only nature of the command without producing a false `changed`. `register` captures stdout/rc; the assert task uses the real result to verify the command.

However, `rc == 0` only confirms the command succeeded; it does not evaluate whether available disk space is sufficient. To verify business conditions, parse structured data or use an appropriate module/fact. Avoid regex parsing on text output when a dedicated module supplies more reliable data.

### Be careful with registered variables from skipped tasks

If a task does not run due to `when` or is skipped by check mode, the registered result may contain only skipped metadata and lack `rc`/`stdout`:

```yaml
- name: Chỉ xử lý kết quả khi validator đã chạy
  ansible.builtin.debug:
    msg: "{{ validator_result.stdout | default('không có output') }}"
  when:
    - validator_result is defined
    - validator_result is not skipped
```

In a `check_mode: false` example, the command task is forced to run for real if task conditions allow. Still, a false `when`, an unreachable host, or a connection error can prevent the data from being available.

## 7. Module check mode support does not mean perfect prediction

Each module has its own level of check mode support:

- **Full support:** the module can simulate changes and report predicted state.
- **Partial support:** the module simulates only partially or requires data dependent on earlier state.
- **No support:** the module does not perform its normal operation in check mode; Ansible may skip the task or be unable to provide a useful prediction.

General overview:

| Module / module group | How to interpret in check mode |
| --- | --- |
| `ansible.builtin.template` | Can predict file changes and provide diff when supported by the module |
| `ansible.builtin.file` | Can simulate certain filesystem changes |
| `ansible.builtin.service` | Can predict state at the module level, but does not prove the real service will start successfully |
| `ansible.builtin.command` | Limited support; `creates`/`removes` can predict some cases, while arbitrary commands are usually skipped |
| Modules calling external APIs | Depends on the collection/module's own check mode support; do not assume zero side effects |

Even modules supporting check mode can lack required data. For example, the first task simulates creating a file without actually writing it; a second task depending on that file cannot read the expected state. Therefore, check mode **is not equivalent to a clone of the post-deployment system**.

`check_mode: false` solves specific cases where a task must execute to gather data or check state. It does not turn the whole playbook into a more accurate simulation environment.

## 8. Combining with diff mode

`--diff` shows content differences for modules supporting diff, which is commonly useful when reviewing configuration files:

```bash
ansible-playbook -i inventory.ini site.yml --check --diff
```

`--check` and `--diff` serve different purposes:

- `--check`: attempts to predict changes without applying them.
- `--diff`: displays content differences that supporting modules can provide.
- `check_mode: false`: forces a task to run normally regardless of the playbook's check mode.

A task with `check_mode: false` can still cause real side effects even when operators pass `--check --diff`. Never treat `--diff` as a safeguard for that task.

Diff can also expose passwords, tokens, private keys, or sensitive config content. When a task handles secrets, use Vault / a secret store, limit output, and apply `no_log: true` appropriately. `no_log` does not encrypt files on disk and does not replace storage access controls.

## 9. Designing a safe exception

A `check_mode: false` task should satisfy these principles:

1. **Small scope:** apply only to the exact task that needs real execution.
2. **Clear purpose:** the task name clearly states it is a status-reading command or validator.
3. **No unintended side effects:** verify command/module behavior in a test environment.
4. **Usable output:** register and verify return code/output if downstream tasks depend on it.
5. **Host-scoped:** avoid accidentally running the validator across the entire inventory.
6. **No secret exposure:** do not print full output containing tokens or sensitive config.
7. **Explained:** include a brief comment explaining why the task needs to opt out of check mode.

Example:

```yaml
- name: Xác minh cú pháp cấu hình hiện tại ngay cả khi chạy --check
  ansible.builtin.command:
    cmd: nginx -t
  check_mode: false
  changed_when: false
  register: nginx_validation
```

Do not put `check_mode: false` on every task just so "check mode runs everything". Doing so defeats the purpose of check mode and can execute real changes during a command the operator believes is safe.

### Example to avoid

```yaml
- name: Cài package dù playbook chạy --check
  ansible.builtin.package:
    name: nginx
    state: present
  check_mode: false
```

This task installs a real package even when the operator passes `--check`. That is a direct change on the managed node and not a verification step. Only use an exception if it is an explicitly approved requirement with appropriate scope and change window; never use it as a default dry-run pattern.

Likewise, never force the following tasks to run for real if they:

- Restart/reboot services or hosts.
- Delete files, users, packages, or data.
- Call APIs that create/delete resources.
- Run migrations or data-writing commands.
- Modify firewalls, routing, credentials, or access permissions.

## 10. Placing exception tasks in playbooks and roles

If a role needs a real validator in check mode, keep the exception adjacent to the task it serves and name it clearly:

```yaml
# roles/nginx/tasks/validate.yml
---
- name: Run Nginx syntax validator even in check mode
  ansible.builtin.command:
    cmd: nginx -t
  check_mode: false
  changed_when: false
  register: nginx_syntax_result

- name: Stop if the current Nginx configuration is invalid
  ansible.builtin.assert:
    that:
      - nginx_syntax_result.rc == 0
    fail_msg: "Nginx configuration validation failed"
```

The task can be invoked from the role:

```yaml
- name: Validate Nginx configuration
  ansible.builtin.import_tasks: validate.yml
```

Keeping validator tasks in a dedicated file helps reviewers locate exceptions without scanning the entire playbook. If a task uses host-specific variables or files, keep conditions and `register` in the same scope to avoid referencing undefined variables.

In multi-OS roles, `when` conditions should select the platform-appropriate module/command. The `nginx -t` validator is inappropriate for Windows; split tasks by OS or use a verified validator path variable.

## 11. Check mode with roles, handlers, and loops

### Roles and import/include

`check_mode: false` on a task inside a role still applies to that task when the role is called in a `--check` playbook. Therefore, review tasks loaded via `import_tasks`, `include_tasks`, `import_role`, or `include_role`; someone reading only the main playbook might miss exceptions inside child task files.

Name tasks so they are easy to search, for example:

- `Run read-only configuration validator even in check mode`
- `Collect current service status during check run`

Do not place a broad exception on an include/role task when only one child task needs real execution, unless you fully understand the override scope.

### Handlers

Handlers are usually queued only when a task reports changed. In check mode, a simulated task may report predicted changed and notify a handler; whether the handler runs depends on the handler/module's check mode behavior and play flow. If a handler has `check_mode: false`, it can perform a real restart/reload during a `--check` run. That is a major risk.

Never put `check_mode: false` on a restart/reboot handler just to test if it runs. Use a read-only validator task, or a test environment where restarts are acceptable.

### Loops

A loop task with `check_mode: false` executes the module normally for each selected item. A list of hundreds of items can trigger hundreds of real executions even while the playbook runs with `--check`.

Limit scope via host patterns, `--limit`, `serial`, or per-item conditionals. Do not set `check_mode: false` on loop tasks that modify many resources if the goal is only to preview changes.

## 12. Inspecting and diagnosing override tasks

When a task appears to change the system during a check mode run, verify:

1. Was the playbook invoked with `--check`?
2. Does the task have `check_mode: false` directly or via a surrounding task structure?
3. Does the module support check mode?
4. Do `when`, loops, delegation, or includes affect execution scope?
5. Does the task invoke a command/API with side effects?
6. Does `changed_when` accurately reflect the actual action?
7. Was any handler notified and does that handler override check mode?

Inspection commands:

```bash
# Check playbook syntax
ansible-playbook -i inventory.ini site.yml --syntax-check

# Confirm host scope
ansible-playbook -i inventory.ini site.yml --list-hosts

# Run check mode and diff after reviewing override tasks
ansible-playbook -i inventory.ini site.yml --check --diff

# Check module documentation
ansible-doc ansible.builtin.command
ansible-doc ansible.builtin.template
```

`--syntax-check` does not execute tasks and does not detect all side effects. `--list-hosts` only shows selected hosts. Before running `--check`, audit all `check_mode: false` tasks and associated handlers; check mode does not automatically make exceptions safe.

## 13. Common mistakes

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Command task skipped in `--check` | Module cannot predict arbitrary commands | Set `check_mode: false` only if command is verified safe |
| Task modifies system despite `--check` | Has `check_mode: false` or other side-effecting logic | Review task overrides and invoked commands |
| Validator runs but checks old file | Earlier file-creation task only simulated in check mode | Render/validate a temp file or distinguish checking current state from predicted content |
| `ansible_check_mode` stays true | Variable reflects playbook invocation, not task override | Do not use this variable to conclude a task was simulated |
| Subsequent task lacks `rc`/`stdout` | Validator was skipped, hit connection error, or variable not created | Check `is defined`, `is not skipped`, and return values |
| A loop causes many real changes | `check_mode: false` applies to every item | Restrict list/hosts or remove override |
| Handler restarts service in `--check` | Handler overrides `check_mode: false` or triggers in execution flow | Never force side-effecting handlers to run in a dry run |
| Diff shows secrets | File holds sensitive data and diff output is logged | Use `no_log` properly, secure logs, and avoid printing secrets |
| Check mode fails to predict task chain | Later task depends on state not yet created by earlier task | Inspect module support and separate checks from mutations |

## 14. Safe review workflow

Before accepting a `check_mode: false` task, reviewers should clarify:

| Question | Required evidence |
| --- | --- |
| Why must the task run for real under `--check`? | Validator/state read requires output unavailable in simulation |
| Does the task have side effects? | Module docs, command behavior, and lab testing |
| Is the scope small? | One specific task, limited host pattern, no unintended wide loops |
| Is output checked? | `register`, return code, assert, or clear conditionals |
| Does it expose secrets? | Control of stdout/stderr, diff, logs, and `no_log` |
| Are related handlers safe? | No unintended restarts/reboots |
| Are operators aware of the exception? | Task name/comment clearly states real-execution behavior |

If you cannot prove the task is necessary and safe to run for real, remove `check_mode: false` and choose another verification method. Seeing a check run skip unsupported tasks is valuable information; do not erase that signal by forcing every task to execute.

## 15. Hands-on exercises

Use a test Linux VM or read-only playbooks on an authorized machine. Do not run package install/removal or service restart examples on production.

1. **Observe the variable:** create a debug task for `ansible_check_mode`, run normally and with `--check`, and record both values.
2. **Default command:** run `command: nginx -t` with no override under `--check`; observe module behavior and explain why the task may be skipped.
3. **Task exception:** add `check_mode: false`, `changed_when: false`, and `register`; re-run `--check` and confirm the real validator returned a result.
4. **Distinguish old/new files:** add a template task beforehand; explain why a task-level validator does not necessarily see the predicted file from check mode.
5. **Force check mode:** set `check_mode: true` on the template task and run the playbook normally; explain why the task still applies no changes.
6. **Side-effect risk:** in a lab, analyze a package/service/API task with `check_mode: false`; describe its impact even when invoked with `--check`. Do not run destructive actions to test.
7. **Loops and handlers:** create a multi-item status-reading task with `check_mode: false`; limit hosts and explain the execution count. Examine how handlers can introduce side effects.
8. **Playbook review:** find every task with `check_mode: false` and document its purpose, module, command, host scope, output, and risks.

**Completion criteria:** you can explain the difference between playbook check mode and task-level overrides, write a read-only validator that runs for real during `--check`, recognize when a validator does not see predicted template content, and identify exceptions capable of modifying the system.

## 16. Official references

- [Ansible — Special variables](https://docs.ansible.com/projects/ansible/latest/reference_appendices/special_variables.html): `ansible_check_mode` variable and execution context.
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): check mode, diff mode, module support, and task `check_mode` overrides.
- [Ansible — Playbook keywords](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html): task-level `check_mode` keyword.
- [Ansible — ansible.builtin.command module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/command_module.html): command prediction limits and `creates`/`removes` parameters.
- [Ansible — ansible.builtin.template module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html): check mode, diff, and `validate` before writing destination files.
