# Handling Tasks Dependent on Uncreated Results in Check Mode

When running a playbook with `--check`, Ansible simulates the changes tasks might make instead of applying them to target hosts. This mode is useful when reviewing package updates, configuration rendering, or multi-host deployments. However, **check mode does not fully simulate every data flow in a playbook**.

A common failure occurs when a later task depends on an earlier task's result via `register`. The first task may create a file, run a command, query an API, or install a tool; the subsequent task reads `stdout`, `stat`, or a response field. In check mode, the first task may be skipped or return only a prediction, leaving the runtime data needed by the later task uncreated.

This lesson belongs to the **Check Mode** chapter of the Ansible infrastructure configuration automation module. It focuses on identifying dependencies, distinguishing simulated output from real output, using `ansible_check_mode` and task-level `check_mode`, separating read-only probes from side-effecting operations, and designing honest, verifiable dry runs.

## 1. What does check mode simulate?

Running a playbook in check mode:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --check
```

Ansible places the run into check mode. For modules that support check mode, the module tries to read the current state and predict needed changes without applying them to the host. For example, `template` can compare rendered content with the existing file and report `changed` if the content would differ.

| Task group | Typical behavior in check mode |
| --- | --- |
| Module supporting check mode | Can predict changes without applying them |
| Module without check mode support | Usually does not run and produces no equivalent simulated result |
| Task with `check_mode: false` | Runs normally; can modify the host despite `--check` |
| Task with `check_mode: true` | Forced to run in simulation mode even during a normal playbook run |

Check mode is a **per-module capability**, not a sandbox guaranteeing all actions are harmless. Modules supporting check mode may provide full or partial predictions; unsupported modules do not gain predictive output simply because the playbook was invoked with `--check`.

### Configuration simulation example

```yaml
- name: Xem trước file cấu hình ứng dụng
  ansible.builtin.template:
    src: catalog.yml.j2
    dest: /etc/catalog/catalog.yml
    owner: root
    group: root
    mode: '0640'
```

In check mode, the module can report that the file needs updating without writing new content to the host. This is an ideal case for combining `--check` and `--diff`; you still need to verify whether the module supports both modes and avoid exposing secret data.

## 2. Why can result-dependent tasks fail?

Consider a playbook that creates release metadata and then uses the result:

```yaml
- name: Tạo metadata phát hành
  ansible.builtin.command:
    cmd: /usr/local/bin/catalog-release prepare
  register: release_prepare

- name: In mã phát hành
  ansible.builtin.debug:
    msg: "Release: {{ release_prepare.stdout }}"
```

In a normal run, the command executes, generates metadata, and returns the release ID via stdout. In check mode, `command` does not inherently know whether the command modifies the system and typically does not run in a way that produces runtime output. The next task therefore lacks `stdout` or receives an unusable result.

This is not a YAML error. The playbook parses cleanly, yet **the runtime dependency breaks under simulation**.

Common symptoms:
- The earlier task is `skipped` or lacks required result fields.
- The later task fails with an undefined variable or missing key error.
- A `when` conditional reads the registered variable without the expected field.
- The playbook succeeds in a real run but stops midway at a dependent task in check mode.

Do not rush to add `ignore_errors` to hide the failure. Identify the data-producing task, the module's check mode capability, and the exact field required by the subsequent task.

## 3. Understanding `register` variables in check mode

`register` saves a task's result as a variable on the current host. The variable structure depends on the module; it commonly includes fields like `rc`, `stdout`, `stderr`, `changed`, `failed`, `skipped`, or module-specific data.

Example of a version-reading probe:

```yaml
- name: Đọc phiên bản catalog
  ansible.builtin.command: /usr/local/bin/catalog --version
  register: catalog_version
  changed_when: false

- name: Hiển thị phiên bản
  ansible.builtin.debug:
    msg: "Catalog version: {{ catalog_version.stdout }}"
```

If `--version` is read-only and allowed to run in check mode, the registered result can supply stdout. However, if the task is skipped, do not assume the registered variable contains the full fields of a successful run. The variable may still be created with a skipped status; that does not mean `stdout` exists.

You can guard the consuming task:

```yaml
- name: In phiên bản khi probe có output
  ansible.builtin.debug:
    msg: "{{ catalog_version.stdout }}"
  when:
    - catalog_version is defined
    - catalog_version is not skipped
    - catalog_version.stdout is defined
```

These conditions prevent accessing nonexistent fields. They **do not create missing data**; if the probe is skipped, the debug task will also be skipped.

Do not infer that a task executed simply because its registered variable exists. Inspect the result status and the exact field you intend to use.

## 4. Mapping dependencies before handling them

| Data-producing task | Next task needs | Risk in check mode |
| --- | --- | --- |
| `command` creates artifact | `stdout` containing path/ID | Command skipped; ID never created |
| `stat` checks file | `stat.exists` | File predicted to be created earlier does not actually exist |
| `package` installs runtime | Version check command | Binary is not actually installed under simulation |
| `uri` POST creates resource | ID in response | POST has side effects; should not be forced just to get an ID |
| `template` renders file | Handler or file check task | New file may exist only as predicted state |
| `setup` or `package_facts` | Facts/package state | Usually more suitable if read-only and environment supports it |

For each task pair, answer:
1. Is the first task read-only or does it have side effects?
2. Does the module support check mode?
3. Which data field does the subsequent task need?
4. Can that field be obtained from a read-only probe?
5. In a dry run, should the dependent branch be skipped or separated into its own check step?
6. Can mock data be used for logic testing without pretending a real resource exists?

Mapping dependencies this way fixes the issue at the source instead of scattering conditionals or ignores.

## 5. Using `ansible_check_mode` to choose the right branch

`ansible_check_mode` is an Ansible boolean magic variable:
- `true` when the playbook is running in check mode.
- `false` during normal execution.

If a task can create real resources, such as an API POST, skip it in check mode:

```yaml
- name: Tạo node trong inventory service
  ansible.builtin.uri:
    url: https://inventory-api.example.net/v1/nodes
    method: POST
    body_format: json
    body:
      hostname: "{{ inventory_hostname }}"
    status_code:
      - 200
      - 201
  register: node_create
  when: not ansible_check_mode
```

In check mode the task is skipped, preventing side effects. Tasks using the response ID must be gated by the same branch:

```yaml
- name: In ID node sau khi tạo
  ansible.builtin.debug:
    msg: "Node ID: {{ node_create.json.id }}"
  when:
    - not ansible_check_mode
    - node_create is defined
    - node_create.json is defined
    - node_create.json.id is defined
```

The POST task in the first example registers `node_create`. In check mode, the ID task is also skipped. This is an honest outcome: the dry run validated input data, without creating the node.

If you need to check the API during check mode, use an independent GET probe:

```yaml
- name: Kiểm tra API health trong check mode
  ansible.builtin.uri:
    url: https://inventory-api.example.net/health
    method: GET
    status_code: 200
  when: ansible_check_mode
```

The health probe does not replace the POST response ID and does not prove the node was created.

## 6. Task-level `check_mode` attribute

`check_mode` can override the global mode for a single task:

| Declaration | Behavior |
| --- | --- |
| Not declared | Task follows global mode and module support |
| `check_mode: true` | Forces task into simulation even if playbook runs normally |
| `check_mode: false` | Forces task to run normally even if playbook has `--check` |

### 6.1. Forcing a task into simulation mode

This can be used to predict changes for a single task even during a normal run:

```yaml
- name: Dự đoán cấu hình sẽ thay đổi
  ansible.builtin.template:
    src: catalog.yml.j2
    dest: /etc/catalog/catalog.yml
  check_mode: true
  register: config_prediction

- name: Báo kết quả dự đoán
  ansible.builtin.debug:
    msg: "File cấu hình sẽ thay đổi."
  when: config_prediction.changed | default(false)
```

The module must support check mode for the prediction to be meaningful. `config_prediction.changed` is an expected state, not proof the real file was written.

### 6.2. Forcing a task to run normally in check mode

This choice requires caution:

```yaml
- name: Đọc phiên bản bằng lệnh chỉ đọc
  ansible.builtin.command: /usr/local/bin/catalog --version
  register: catalog_version
  changed_when: false
  check_mode: false
```

This example is safe only if `--version` is genuinely read-only—modifying no files, creating no locks, and triggering no services. When `check_mode: false` is set, the task executes normally and **can alter the real system**, even when invoked with `ansible-playbook --check`.

Never force a mutating task to run merely because a later task needs data. Commands that create artifacts, POST to APIs, install packages via shell, or restart services can cause side effects while the operator expects a dry run.

Rules:
- Verified read-only probe: may consider `check_mode: false`.
- Task with side effects: skip in check mode or design a separate check branch.
- Module supporting check mode: let the module predict.
- Downstream task depending on post-change state: separate prediction from post-deployment verification.

## 7. Read-only probes that still require prerequisites

Version probe example:

```yaml
- name: Kiểm tra phiên bản catalog đang cài
  hosts: appservers
  gather_facts: false
  tasks:
    - name: Đọc phiên bản
      ansible.builtin.command: /usr/local/bin/catalog --version
      register: installed_version
      changed_when: false
      check_mode: false

    - name: Hiển thị version nếu có
      ansible.builtin.debug:
        msg: "{{ installed_version.stdout }}"
      when:
        - installed_version is defined
        - installed_version.stdout is defined
        - installed_version.stdout | length > 0
```

A read-only probe task should be able to run in check mode. However, if the `catalog` binary is only installed by a preceding package task in the same play, the package task may only simulate; the binary does not exist yet and the probe still fails.

Solutions:
- Read package state using appropriate facts if that is what you need to know.
- Skip runtime probes when prerequisites are absent.
- Split installation and verification into clear runs/phases.
- Use fixtures or mocks at the testing layer to verify dependent logic rather than installing real prerequisites in a dry run.

`check_mode: false` does not conjure nonexistent prerequisites.

## 8. Distinguishing predicted data from real resources

A check-mode-supporting task can return `changed: true` to signal that the module predicts a change. A later task can use that value to report the plan:

```yaml
- name: Dự đoán nội dung file
  ansible.builtin.template:
    src: app.conf.j2
    dest: /etc/catalog/app.conf
  check_mode: true
  register: template_preview

- name: Báo file sẽ thay đổi
  ansible.builtin.debug:
    msg: "Cấu hình dự kiến được cập nhật."
  when:
    - template_preview is defined
    - template_preview.changed | default(false)
```

The debug task only reports a prediction and does not assume the file was written. Specific result field structures depend on the module; use fields supported and documented by the module.

Check mode can simulate file changes, but it does not prove the application reloaded or the health endpoint is working. End-to-end verification requires a controlled real deployment.

## 9. Combining with `when`, handlers, and loops

### Conditionals based on register

```yaml
- name: Kiểm tra cấu hình catalog
  ansible.builtin.command: /usr/local/bin/catalog config-check
  register: config_check
  changed_when: false
  check_mode: false

- name: In stderr khi kiểm tra trả lỗi
  ansible.builtin.debug:
    msg: "{{ config_check.stderr }}"
  when:
    - config_check is defined
    - config_check.rc is defined
    - config_check.rc != 0
```

This example is only suitable if `config-check` is read-only and prerequisites exist. If the first task returns a non-zero code, it fails by default and the next task will not run automatically; use `block/rescue` or an explicit error policy if you want to capture failure output.

### Handlers do not prove a service actually reloaded

In check mode, a module may predict the template will change and handler notification may be simulated. Handlers also run in check mode; service modules do not perform a real reload. Thus, a handler in a dry run does not prove the daemon loaded the configuration.

Use template `validate` to check candidate files before replacement. After a real deployment, inspect the service and endpoints to verify the outcome.

### Loops and register

When a task has both `loop` and `register`, results are usually stored in a `results` list. If items are skipped or the module provides no output, do not assume every element shares the same fields.

```yaml
- name: Đọc version các công cụ đã cài
  ansible.builtin.command: "{{ item }} --version"
  loop:
    - /usr/bin/git
    - /usr/bin/curl
  loop_control:
    label: "{{ item }}"
  register: tool_versions
  changed_when: false
  check_mode: false

- name: In version các lệnh thành công
  ansible.builtin.debug:
    msg: "{{ result.item }}: {{ result.stdout }}"
  loop: "{{ tool_versions.results }}"
  loop_control:
    loop_var: result
  when:
    - result.rc is defined
    - result.rc == 0
    - result.stdout is defined
```

These are read-only commands; the binaries must already be present. If a command does not exist, the command task can fail. Never use `check_mode: false` for installation or mutating commands.

## 10. Anti-patterns to avoid

| Practice | Problem | Better approach |
| --- | --- | --- |
| Forcing every task with `check_mode: false` | Dry run can alter the real system | Force only verified read-only probes |
| Using `ignore_errors` to hide missing stdout | Masks broken dependencies | Check register status and design proper branches |
| Assigning fake IDs and using them like real resources | Falsely reports that resources were created | Separate prediction and deployment branches |
| Assuming `command` always runs in check mode | Task may be skipped | Check module support and use intentional probes |
| Relying on simulated `changed` to claim service health | No real changes occurred | Canary and post-deployment health checks |
| Forcing prerequisite installation in dry run | Causes unintended side effects | Prepare in a separate deployment phase |
| Checking only `register is defined` | Variable may be a skipped result lacking fields | Check status and specific fields |
| Using broad diffs on secret data | Can leak secrets | Limit hosts, set `diff: false` on sensitive tasks |

## 11. Workflow for designing playbooks with dependencies

1. **List dependencies:** which task creates data, and which field does the next task need?
2. **Check check mode support:** verify module behavior in documentation.
3. **Separate read-only probes:** use `setup`, `package_facts`, `stat`, read-only commands, or GET APIs where appropriate.
4. **Guard consuming tasks:** check that register is defined, not skipped, and has the needed field.
5. **Create clear dry-run branches:** use `ansible_check_mode` to skip side-effecting tasks and report limitations.
6. **Force normal execution only when safe:** `check_mode: false` strictly for verified read-only probes.
7. **Validate outputs:** use check mode and module validation when available.
8. **Run a real canary:** after review, deploy to one host or small group and verify services.
9. **Expand conditionally:** proceed only when health checks and system observations pass.

Preflight example:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --limit app01 --check --diff
```

Simulated check runs and real runs have different impacts. `--check` does not replace staging tests; `--diff` can expose passwords, tokens, or sensitive configuration content.

## 12. Hands-on exercises and self-check questions

### Exercise 1: creating a missing dependency in check mode

Create a lab playbook containing:
1. A `command` task that creates a metadata file in a temporary directory and registers output.
2. A subsequent task that reads the output and prints the file path.

Run normally, then run with `--check` to observe that the first task may not produce runtime output. Record how the subsequent task is affected. Operate only inside the lab directory.

### Exercise 2: replacing with a read-only probe

Replace the file-creating task with a state-reading command such as `/usr/bin/git --version`. Set `changed_when: false` and `check_mode: false` after confirming the command is read-only. Run check mode and confirm register has stdout.

### Exercise 3: distinguishing prediction and deployment

1. Use `template` with `register` and `check_mode: true`.
2. Use `debug` reading `result.changed` to report the file would change.
3. Run the playbook normally and in check mode to compare.
4. Verify the task only reports a prediction without writing the file in simulation mode.
5. Run for real on a lab host and verify files/services.
6. Document which modules support check mode and which tasks need separate probes.

### Self-check questions

**1. Why can a subsequent task fail when running a playbook with `--check`?**  
The prior task may not execute or may not produce runtime results; the register variable lacks the field needed by the later task.

**2. Is `register` guaranteed not to exist when a task is skipped?**  
No. The variable can exist with a skipped status while lacking normal output fields.

**3. What is `ansible_check_mode` used for?**  
Detecting that the current run is in check mode and selecting appropriate branches, such as skipping side-effecting API POST calls.

**4. Is `check_mode: false` safe when used with `--check`?**  
Only when the task is intentionally meant to run normally and its side effects have been evaluated. It can modify the real system during a dry run.

**5. Does `check_mode: true` mean the task applies changes immediately?**  
No. It forces the task into simulation mode; the module must support check mode for the prediction to be meaningful.

**6. Does `ignore_errors` solve missing stdout?**  
No. It only alters error handling and can conceal the fact that required data was never created.

**7. Does check mode confirm the application is healthy after reload?**  
No. It applies no real changes; a canary deployment and subsequent health checks are required.

**8. When should you split plays instead of adding many check mode conditions?**  
When a prerequisite-creating task must run for real before verification, or when preparation and verification have different lifecycles, permissions, and impacts.

Check mode is effective when playbooks are designed with awareness of **simulation capabilities and data dependencies**. Distinguish predictions from runtime output, guard consuming tasks by checking register status, force normal execution only for verified read-only probes, and clearly report what cannot be simulated. A dry run then delivers trustworthy information for change review without causing unexpected side effects on hosts.

## Official references

- [Ansible — Validating tasks: check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbooks_checkmode.html)
- [Ansible — Conditionals, including registered variables](https://docs.ansible.com/projects/ansible/latest/playbooks_conditionals.html)
- [Ansible — ansible.builtin.command module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/command_module.html)
- [Ansible — ansible.builtin.template module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html)
- [Ansible — Playbook keywords: check_mode](https://docs.ansible.com/projects/ansible-core/devel/reference_appendices/playbooks_keywords.html)
