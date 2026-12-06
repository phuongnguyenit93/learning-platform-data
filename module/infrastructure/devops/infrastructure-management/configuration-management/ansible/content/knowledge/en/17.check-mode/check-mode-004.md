# Distinguishing `--syntax-check` from Actual Behavior Verification

## 1. Lesson objectives

An Ansible playbook can be **valid YAML syntax yet still deploy incorrectly**: the inventory selects the wrong hosts, Jinja2 variables produce an unintended path, the account lacks permissions, a module rejects a parameter, a service fails to start, or the new configuration causes the application to return errors. Conversely, a successful run on localhost is also insufficient to prove a playbook is safe across hundreds of different machines.

This lesson belongs to the **Check Mode** chapter in the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE** module. It connects inventory, connections, playbooks, modules, Jinja2 variables, roles, and collections to a verification workflow prior to applying infrastructure changes.

After this lesson, you will be able to:

1. Explain accurately what `ansible-playbook --syntax-check` checks and what it does not check.
2. Distinguish `--syntax-check`, `--list-hosts`, `--list-tasks`, `--check`, and `--diff`.
3. Use `assert`, `validate`, health checks, and test-environment runs to verify behavior.
4. Recognize the limits of check mode, modules without check mode support, and tasks dependent on runtime results.
5. Build a layered verification workflow that progressively gets closer to production.
6. Interpret results and decide when it is permissible to proceed to the next deployment step.

**Principle:** Each check provides only one kind of evidence. Never use a successful `syntax-check` result to conclude that a playbook can connect, has valid data, or will leave the application working.

## 2. Verification layers and the questions they answer

| Layer | Tool/measure | Primary question | Applies real changes? |
| --- | --- | --- | --- |
| 1. Syntax parsing | `--syntax-check` | Can the playbook be parsed and is its basic structure valid? | Does not run deployment tasks |
| 2. Execution scope | `--list-hosts`, `--list-tasks`, `ansible-inventory` | Which hosts and tasks will be targeted? | No |
| 3. Static quality | `ansible-lint`, review, YAML checks | Are there convention violations, error-prone configs, or statically detectable issues? | Does not execute playbook |
| 4. Simulation | `--check`, `--diff` | What changes do supporting modules predict? | No for check-mode-supported tasks; does not guarantee the entire play is completely safe |
| 5. Data constraints | `assert`, `validate`, schema checks | Do inputs and config contents satisfy the defined contract? | Depends on placement and module; validators typically test a temporary file |
| 6. Trial execution | Local lab, VM/staging, integration tests | Do modules, permissions, connections, and the application actually work? | May make changes in the test environment |
| 7. Post-deployment confirmation | Health checks, metrics, logs, smoke tests | Does the service meet operational criteria after the change? | Yes, after changes have been applied |

A good pipeline does not necessarily run every layer for every change. However, it must select evidence appropriate to the **impact level, host scope, rollback capability, and module type**.

## 3. What does `--syntax-check` check?

The command:

```bash
ansible-playbook -i inventory.ini site.yml --syntax-check
```

instructs Ansible to read the playbook and perform syntax/structural checks before running tasks. It is helpful for catching issues early, such as:

- Invalid YAML indentation or malformed mappings/lists.
- Malformed play/task structures.
- Unrecognized keyword names or declarations rejected by Ansible.
- Parse errors in parts of the playbook that Ansible can load during the check phase.
- Some role/include/import reference errors detectable when Ansible processes the related content.

If the command exits with code `0`, that is evidence the **syntax check step passed** in the current Ansible environment. It is not yet evidence that tasks will run successfully.

### Example of a playbook with a syntax error

```yaml
---
- name: Kiểm tra cấu trúc task
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Tạo thư mục
      ansible.builtin.file:
        path: /tmp/syntax-lab
        state: directory
       mode: '0755'
```

The `mode` key is misaligned relative to the other parameters. Running:

```bash
ansible-playbook -i 'localhost,' broken.yml --syntax-check
```

will cause Ansible to report a YAML parse or structural error. Fix it:

```yaml
---
- name: Kiểm tra cấu trúc task
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Tạo thư mục
      ansible.builtin.file:
        path: /tmp/syntax-lab
        state: directory
        mode: '0755'
```

Now the syntax can pass validation, yet **no directory has been created** by `--syntax-check`.

### Example where syntax is valid but configuration may be wrong

```yaml
- name: Tạo thư mục
  ansible.builtin.file:
    path: /opt/myapp
    state: directory
    mode: '0755'
```

The structure above is valid. However, a real run can fail if the user lacks write permission on `/opt`. Or the task succeeds yet creates the directory on the wrong machine due to an incorrect inventory/host pattern. These are **runtime and execution-scope issues**, not YAML syntax issues.

## 4. What `--syntax-check` does NOT prove

| Question | Why syntax check is not enough | Appropriate verification |
| --- | --- | --- |
| Do hosts exist and match intended scope? | Parsing a playbook does not verify intended inventory selection | `ansible-inventory` and `--list-hosts` |
| Can SSH/WinRM connect? | Syntax check does not open full sessions to each managed node | `ansible ping`, `wait_for_connection`, or trial task run |
| Is Python/the interpreter on the managed node suitable? | Does not run remote modules to confirm runtime | Check interpreter and test module on a representative host |
| Do variables hold the right values? | Values may come from inventory, Vault, extra vars, or runtime-only facts | `assert`, controlled debug, and variable source inspection |
| Will the module run on that OS? | Parsing does not prove package dependencies, permissions, or module behavior | Run module in an equivalent lab/staging environment |
| Is the config file valid? | Playbook YAML is not Nginx/JSON/systemd/application syntax | `validate` or the application's dedicated checker |
| Will the service start and function? | Does not execute restart/reload tasks or send service requests | Health checks, smoke tests, logs, and metrics |
| Is the playbook idempotent? | Does not run twice to compare state | Run for real in a test environment and re-run to observe `changed` |
| Are task side effects safe? | Does not evaluate APIs, databases, or external commands | Integration tests, locking/idempotency, and operational review |
| Could secrets leak in output? | Syntax check does not simulate full execution logs | Review `diff`/`no_log`, CI logs, and secret handling |

Furthermore, dynamic include/vars structures resolved at runtime can cause errors to appear only when the corresponding execution branch runs. A syntax check result does not replace testing every inventory, variable set, and parameter combination used in real environments.

## 5. Checking scope before checking behavior

Before simulating or running tasks, you need to know which machines the play targets. A syntactically valid playbook can still touch production by mistake if the wrong inventory or host pattern is selected.

### 5.1. Checking inventory

```bash
ansible-inventory -i inventory.ini --graph
ansible-inventory -i inventory.ini --list
```

- `--graph` helps visualize host groups and inventory relationships.
- `--list` outputs inventory data processed by Ansible; output can contain addresses, users, and sensitive variables, so control logs accordingly.

When using dynamic inventory, verify cloud/CMDB sources, filters, and caching per your workflow. `--list` can invoke plugins or APIs to build inventory, so this step can interact with external sources even before running configuration tasks.

### 5.2. Checking host pattern

```bash
ansible-playbook -i inventory.ini site.yml --list-hosts
```

This command lists hosts selected by the plays. Cross-check the output against the approved list. Do not proceed if an unexpected production group, database, or out-of-scope host appears.

### 5.3. Checking tasks to be loaded

```bash
ansible-playbook -i inventory.ini site.yml --list-tasks
```

This lists tasks from the playbook/roles that Ansible can resolve at that stage. With dynamic includes, some tasks are only loaded at runtime once conditions/variables are available, so the list is not always a complete map of every possible branch.

### 5.4. Combining into a preflight

```bash
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --list-hosts
ansible-playbook -i inventory.ini site.yml --list-tasks
```

These three commands sequentially verify parsing, host scope, and listable tasks. They **do not modify target machine configuration**, though dynamic inventory processing can interact with external inventory APIs/sources as noted.

## 6. `--check` is not `--syntax-check`

`--check` is also called **check mode** or prediction mode. It asks modules that support check mode to simulate whether changes are needed without applying them according to supported behavior.

```bash
ansible-playbook -i 'localhost,' site.yml --check
```

Comparison:

| Property | `--syntax-check` | `--check` |
| --- | --- | --- |
| Parses YAML/playbook structure | Yes | Yes when playbook is loaded |
| Executes task logic | No | Yes for task/module check-mode behavior |
| Connects and runs modules remotely | Not a full verification | May connect and run modules in check mode |
| Predicts file state | No | Yes if module supports it |
| Guarantees zero side effects | Not applicable since tasks do not run | No; unsupported modules/tasks may still have effects |
| Confirms application works | No | No |

**Check mode is not an absolute safety sandbox.** Modules can have full, partial, or no support. Tasks using `command`/`shell`, custom plugins, external APIs, and logic depending on registered variables must be evaluated carefully. Do not assume all tasks are free of side effects merely because `--check` was passed.

### 6.1. Modules supporting check mode

Modules declaring desired state such as `ansible.builtin.copy`, `template`, and `file` can usually predict changes. Example:

```yaml
- name: Dự đoán tạo thư mục
  ansible.builtin.file:
    path: /tmp/check-mode-lab
    state: directory
    mode: '0755'
```

Running `--check` can report the task as `changed` if the directory does not exist yet, even though the filesystem has not actually been modified. On tasks that depend on prior task results, check mode may not provide enough simulated state to determine later outcomes.

### 6.2. Unsupported or limited-support modules

A module without check mode support may be skipped during a check run or fail to predict impacts as expected. A partially supported module may only check certain states.

Read module documentation, especially:

- `Attributes` or `check_mode` info.
- `diff_mode` if you need to view differences.
- `Support: full/partial/none` (depending on how docs display it).
- Specific parameters and OS-specific limitations.

No single check mode result proves all modules in a playbook were fully simulated.

## 7. `--diff` only shows differences; it does not turn a run into a dry run

Usage:

```bash
ansible-playbook -i inventory.ini site.yml --diff
```

`--diff` asks modules that support it to show differences between before and after states. Without `--check`, the playbook can still **apply real changes**.

| Command | Purpose | Applies real changes? |
| --- | --- | --- |
| `site.yml --diff` | Run and display diff | **Possibly yes** |
| `site.yml --check --diff` | Predict and display expected diff | No for check-mode-supported tasks |
| `site.yml --check` | Predict state without requesting diff content | No for supported tasks |

Diff can expose old and new file content, including passwords/tokens if tasks are unprotected. For sensitive tasks, consider `diff: false` and `no_log: true` at the task level, audit controller/CI logs, and avoid printing registered results containing secrets.

**Do not enable `--diff` globally without caution** on playbooks containing credentials, private keys, rendered Vault files, or sensitive internal configurations.

## 8. Why check mode sometimes cannot simulate a task chain

Example:

```yaml
---
- name: Ví dụ phụ thuộc kết quả runtime
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Tạo dữ liệu demo
      ansible.builtin.command:
        argv:
          - /usr/bin/printf
          - '{"ready": true}\n'
      register: generated
      changed_when: false

    - name: Kiểm tra dữ liệu vừa tạo
      ansible.builtin.assert:
        that:
          - (generated.stdout | from_json).ready
```

In a real run, the first task produces `stdout` for the next task to validate. In check mode, `command` may not run as usual; `generated.stdout` may be absent or fail to reflect real data. Consequently, the subsequent `assert` task may be skipped, fail due to undefined variables, or fail to verify runtime logic as intended.

This illustrates the limitation of depending on data generated by a task that does not execute in check mode. Workarounds:

- Independently test expressions and input data using deterministic fixtures.
- Use `assert` to verify variables that already exist and are valid.
- Test the real task chain on localhost/staging.
- Do not add defaults that treat every missing value as valid; that can mask errors.

You can check `check_mode` in tasks to detect whether Ansible is currently simulating or executing normally; modules may implement mode-specific logic accordingly.

## 9. Using `assert` to enforce a data contract

`--syntax-check` does not verify whether variable values are semantically valid. `ansible.builtin.assert` stops a play early if preconditions fail.

Example:

```yaml
---
- name: Kiểm tra biến trước khi triển khai
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    app_port: "8080"
    app_name: "catalog"

  tasks:
    - name: Xác nhận tên ứng dụng
      ansible.builtin.assert:
        that:
          - app_name is string
          - (app_name | trim | length) > 0
        fail_msg: "app_name phải là chuỗi không rỗng"

    - name: Xác nhận cổng là số hợp lệ
      ansible.builtin.assert:
        that:
          - app_port is string
          - app_port is match('^[0-9]+$')
          - (app_port | int) >= 1
          - (app_port | int) <= 65535
        fail_msg: "app_port phải là số nguyên từ 1 đến 65535"
```

`assert` runs during task execution; `--syntax-check` does not evaluate conditions against runtime data. When run with `--check`, assert can still execute if the required variables are already present, though it does not prove runtime data-producing tasks will succeed.

For variables coming from inventory, Vault, APIs, or extra vars, verify variable sources and precedence according to Ansible rules—do not merely check that a variable name exists.

## 10. Verifying config with the application's real validator

A config file can be valid YAML/JSON yet fail to match the application schema. Use a specialized validator when the module supports it.

Nginx template example:

```yaml
- name: Cài Nginx config sau khi test cú pháp
  ansible.builtin.template:
    src: templates/nginx.conf.j2
    dest: /etc/nginx/nginx.conf
    owner: root
    group: root
    mode: '0644'
    validate: '/usr/sbin/nginx -t -c %s'
  become: true
  notify: Reload nginx
```

`validate` in `copy`/`template` substitutes the temporary file path at `%s` and runs the check program on the **managed node**. If the validator fails, the new content does not replace the destination according to module flow. The validator command must exist on the target machine and must not assume shell expansion, pipes, or redirection like bash.

A validator proves what it actually checks—for example, Nginx syntax. It does not necessarily prove upstream connectivity, certificates, include file read permissions, or real requests will succeed. Add appropriate integration/health checks.

## 11. Practice: a progressive verification workflow on localhost

This lab uses `debug`, `assert`, and `copy` modules on `localhost`. The test file written is `/tmp/ansible-check-mode-lab.txt`, containing no secrets; it restarts no services and requires no SSH to another machine.

Create `check-mode-lab.yml`:

```yaml
---
- name: Thực hành phân biệt syntax check và runtime
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    app_name: catalog
    app_port: "8080"
    lab_path: /tmp/ansible-check-mode-lab.txt

  tasks:
    - name: Xác nhận biến trước khi dùng
      ansible.builtin.assert:
        that:
          - app_name is string
          - app_name | length > 0
          - app_port is match('^[0-9]+$')
          - (app_port | int) >= 1
          - (app_port | int) <= 65535

    - name: Tạo file cấu hình lab
      ansible.builtin.copy:
        dest: "{{ lab_path }}"
        content: |
          app={{ app_name }}
          port={{ app_port | int }}
        mode: '0600'
      register: config_file

    - name: Xác minh kết quả sau khi ghi
      ansible.builtin.assert:
        that:
          - config_file is succeeded
          - config_file.dest == lab_path

    - name: Báo trạng thái task
      ansible.builtin.debug:
        msg:
          - "changed={{ config_file.changed }}"
          - "destination={{ config_file.dest }}"
```

### 11.1. Check syntax first

```bash
ansible --version
ansible-playbook -i 'localhost,' check-mode-lab.yml --syntax-check
```

The command does not create the lab file. If syntax is invalid, stop and fix before continuing.

### 11.2. Inspect scope and tasks

```bash
ansible-playbook -i 'localhost,' check-mode-lab.yml --list-hosts
ansible-playbook -i 'localhost,' check-mode-lab.yml --list-tasks
```

Expected listed host is `localhost`; tasks are assert, copy, assert, and debug. No file has been created by these two list commands.

### 11.3. Simulate check mode

```bash
ansible-playbook -i 'localhost,' check-mode-lab.yml --check
```

`assert` can verify declared variables. In check mode, `copy` predicts a change if the file does not exist, yet **does not write the real file** if the module supports check mode. The assert after copy relies on the `register` variable returned by copy in simulation mode; fields may differ from a real run. If a check depends on file state after writing, verify it in a separate runtime run.

### 11.4. Simulate with diff

```bash
ansible-playbook -i 'localhost,' check-mode-lab.yml --check --diff
```

Because the lab data is non-sensitive, you can observe the predicted content. Do not run a similar command on playbooks with secrets unless diff is appropriately disabled.

### 11.5. Real run in the lab environment

```bash
ansible-playbook -i 'localhost,' check-mode-lab.yml
```

Now the `copy` module creates the file in `/tmp`. Both asserts verify runtime results and debug reports status.

Run again:

```bash
ansible-playbook -i 'localhost,' check-mode-lab.yml
```

If content and mode are already correct, `copy` usually reports `ok`/`changed: false`. This is evidence of idempotency in the lab environment. It does not prove identical results on a different OS, account, or filesystem.

### 11.6. Testing invalid data

Replace `app_port: "8080"` with `app_port: "eight"` and run the lab. The first assert task fails before the copy task executes. Restore valid data after testing.

This demonstrates `assert` can block inputs that violate the contract. It differs from `syntax-check`: both are useful, but they verify different layers.

## 12. Real-world testing for multi-host playbooks

After a localhost lab, test in an environment closer to production:

1. **Pick a representative host:** matching the deployment group's OS, package versions, connection, user, and permissions.
2. **Use realistic inventory and variables:** verify group_vars/host_vars, extra vars, Vault IDs, and exact collection versions.
3. **Run preflight:** `--syntax-check`, `--list-hosts`, `--list-tasks`, and inspect inventory sources.
4. **Run check mode:** treat results strictly as predictions from supporting modules; record tasks skipped or unpredictable.
5. **Run in staging:** execute tasks in a recoverable environment, observing changed states, logs, handlers, and services.
6. **Post-change checks:** verify files, permissions, service state, API/health, metrics, and logs.
7. **Re-run:** check whether tasks are idempotent; repeated runs must not cause drift or endless restarts.
8. **Open a controlled rollout:** limit hosts, batches, change windows, and stop thresholds.

Example selecting a representative host:

```bash
ansible-playbook -i inventory.ini site.yml --limit app01 --syntax-check
ansible-playbook -i inventory.ini site.yml --limit app01 --list-hosts
ansible-playbook -i inventory.ini site.yml --limit app01 --check
```

Note: `--limit` affects which hosts are selected during playbook execution; it does not replace reviewing the entire inventory. Once staging passes and deployment is approved, use appropriate batching and health checks.

## 13. `ansible-lint` and additional static review

`--syntax-check` does not check all quality conventions. `ansible-lint` can catch issues around style, FQCNs, task naming, risky shell usage, and structure depending on rule set/version.

Run in a project with ansible-lint installed:

```bash
ansible-lint
```

Or target a specific file:

```bash
ansible-lint site.yml
```

Results depend on ansible-lint version, project configuration, profile, and enabled rules. Do not blindly disable rules when encountering warnings; understand the cause and adjust intentionally.

Manual review remains necessary for:

- Host patterns and variables that could expand beyond intended scope.
- `become`, file permissions, and secret handling.
- `command`/`shell` tasks with side effects or lack of idempotency.
- Handlers that could restart multiple services or impact quorum.
- `when` conditions, loops, and retries that could skip or multiply effects.
- Tasks lacking check mode support or relying on runtime data.
- `run_once`, `serial`, delegation, and side effects on external systems.

## 14. Common misconceptions

| Misconception | Reality | Remedy |
| --- | --- | --- |
| Passing syntax check means the playbook works | Only parsing/structure; runtime, permissions, and connectivity are unverified | Also run inventory checks, check mode, and staging |
| Check mode is like a sandbox | Unsupported modules or external tasks can still have effects | Inspect check_mode support and test separately |
| Passing `--diff` means nothing changes | Diff does not automatically dry-run; omitting `--check` can still modify real files | Use `--check --diff` deliberately |
| A task reporting changed in check mode changed the file | It is a prediction | Run for real in lab/staging to confirm |
| Every module supports check mode | Support may be full, partial, or none | Check specific module documentation |
| Assert passing means the service is healthy | Assert only checks the given expressions/data | Call health endpoints or run smoke tests |
| Valid JSON/YAML syntax means valid config | Does not verify application schema and semantics | Use dedicated validators and integration tests |
| Succeeding on first run means idempotent | Must re-run and compare results | Run at least twice on staging |
| Testing on localhost is enough | OS, permissions, network, and services may differ | Test on a representative host and equivalent staging |
| Diff logs won't contain secrets because Vault is used | Templates render plaintext at runtime | Use `diff: false`, `no_log: true`, and control output |

## 15. Applied exercises with answers

### Exercise 1. Distinguishing syntax and permissions

The following playbook passes `--syntax-check` but fails with a permission error on a real run:

```yaml
- name: Tạo thư mục ứng dụng
  ansible.builtin.file:
    path: /opt/myapp
    state: directory
```

**Question:** Why? Add a verification approach.

**Answer:** Valid syntax does not prove the user has permission to write to `/opt`. Check connection user, filesystem permissions, and potentially use `become: true` per policy. Execute on staging / a representative host to confirm.

### Exercise 2. Choosing the right check command

You need to know which hosts the playbook will select without running any tasks yet.

**Answer:** Use `ansible-playbook site.yml --list-hosts` and cross-check inventory; `--syntax-check` answers the parsing question, not the host list.

### Exercise 3. Check mode predicts changed

`copy` reports changed under `--check` because the file does not exist. Was the file created?

**Answer:** No, assuming the module supports check mode as expected. `changed` here is a prediction of the resulting state if run for real, not proof the file was written.

### Exercise 4. Why diff can make real changes

You run:

```bash
ansible-playbook -i inventory.ini site.yml --diff
```

**Answer:** `--diff` only requests displaying differences; it does not enable check mode. The playbook can still apply changes; use `--check --diff` when simulation is needed and the module supports it.

### Exercise 5. Is a passing assert enough?

An assert task confirms `app_port` is in the range 1–65535, yet the application fails to bind the port.

**Answer:** Assert checked the numeric range as written; it did not check whether the port is already in use, bind privileges, firewall rules, or service startup. Test the application and run health checks after deployment.

### Exercise 6. Task chain depending on register

A `command` task produces stdout, and the next task parses JSON. When running `--check`, the second task fails with an undefined variable. Why?

**Answer:** command may not execute in check mode, so `register` lacks the runtime data of a real run. Validate input fixtures separately and test the task chain on staging / local lab.

### Exercise 7. Selecting evidence for a config file

You need to be sure a new Nginx file has valid syntax before placing it at the destination.

**Answer:** Use `validate` on the `template`/`copy` task with `nginx -t` pointing to `%s`; then reload via handler and check health. `--syntax-check` only checks playbook syntax, not Nginx content.

### Exercise 8. Why run a second time?

A file-copy playbook succeeds on the first run. Can you conclude it is idempotent?

**Answer:** Not yet. Re-run against the same state and see if unexpected `changed` results appear. Also inspect handlers, services, and external resources to confirm there are no repeated side effects.

### Self-assessment checklist

- [ ] I understand `--syntax-check` only verifies basic parsing/structure and does not run tasks.
- [ ] I check inventory and host patterns before running.
- [ ] I distinguish `--check` from `--diff` and do not use diff alone as a dry run.
- [ ] I check module check-mode support before trusting predicted outcomes.
- [ ] I use `assert` to validate data and `validate` to verify files with real tools.
- [ ] I verify connectivity, permissions, OS, and dependencies via staging or a representative host.
- [ ] I verify services after changes via health checks/logs/metrics.
- [ ] I re-run to observe idempotency and control secrets in output.

## 16. Official references

1. [Ansible — ansible-playbook CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-playbook.html): `--syntax-check`, `--list-hosts`, `--list-tasks`, `--check`, and `--diff` options.
2. [Ansible — Validating tasks: check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): check/diff mode behavior, limits, and `ansible_check_mode`.
3. [Ansible — Playbook Keywords](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html): `check_mode`, `diff`, and task control keywords.
4. [Ansible — Inventory plugins and ansible-inventory CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html): inspecting inventory data and structure.
5. [Ansible — Error handling](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html): handling failed/unreachable hosts in plays.
6. [`ansible.builtin.assert` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html): verifying expressions and data conditions.
7. [`ansible.builtin.template` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html): `validate` and check/diff mode support.
8. [Ansible Lint documentation](https://docs.ansible.com/projects/lint/): static check rules and lint configuration.

**Practical rule:** `--syntax-check` answers "can the playbook be parsed?". `--check` answers "what changes do supporting modules predict?". Verifying real behavior still requires checking the right hosts, right variables, connectivity, permissions, validators, staging, and health checks. Combine the right layers of evidence before expanding a rollout across your entire infrastructure.
