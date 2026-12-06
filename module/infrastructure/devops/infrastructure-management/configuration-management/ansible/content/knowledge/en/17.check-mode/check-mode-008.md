# Detecting Configuration Drift and Confirming with Real Execution in a Test Environment

## Lesson objectives

In Ansible, a playbook describes the desired configuration state; a server may be in a different state due to manual edits, a previous deployment, or another tool. The gap between desired state and actual state is called **configuration drift**.

After this lesson, you will be able to:

- Explain desired state, actual state, and predicted change.
- Use **check mode** (`--check`) to simulate changes supported by modules.
- Use **diff mode** (`--diff`) to view expected content changes.
- Combine `stat`, `assert`, `copy`, and `template` to detect drift.
- Recognize check mode limitations with command/shell, unsupported modules, register, when, and handlers.
- Execute the workflow baseline -> check/diff -> review -> apply on test environment -> verify -> re-run to confirm idempotence.
- Protect secrets from diffs, logs, and reports.

This content belongs to module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**, where Ansible is used to automate infrastructure configuration through inventory, playbooks, modules, Jinja2 variables, roles, collections, and Vault.

## 1. What is configuration drift?

Configuration drift occurs when a managed node's configuration diverges from the state defined by the organization. Examples:

- `/etc/example/app.conf` was edited directly on the server.
- Ports or service parameters were modified outside the playbook.
- File permissions changed from `0640` to `0644`.
- A package was upgraded manually and no longer matches the required version.
- A host has accounts or SSH keys outside policy.
- Machines in the same group have inconsistent configuration contents.

```text
Source of truth / desired state
 (inventory, vars, playbook, roles)
                  |
                  v
            Desired state
                  |
                  | compare
                  v
       Actual state on host
                  |
           +------+------+
           |             |
         Match       Divergence
           |             |
       No change     Configuration drift
                         |
                         v
                   Check / diff
                         |
                         v
                       Review
                         |
                         v
                Apply on test environment
                         |
                         v
                       Verify
```

Distinguish:

| Concept | Meaning | Example |
| --- | --- | --- |
| Desired state | State declared in Ansible code and data | `mode: "0640"` |
| Actual state | Current state on the managed node | Actual mode `0644` |
| Predicted change | Change predicted by the module in check mode | Change mode back to `0640` |

Check mode shows what Ansible **intends to do based on the module and evaluable data**. It is not a comprehensive snapshot of the system and does not prove a real run will succeed.

## 2. How do check mode and diff mode differ?

### 2.1. Check mode: simulating changes

Run:

```bash
ansible-playbook -i inventory.ini site.yml --check
```

Check mode instructs Ansible to run the playbook in simulation mode. For supported modules, Ansible attempts to determine whether tasks will report `changed` or `ok` without applying normal changes to the managed node.

Example:

```yaml
- name: Dua file cau hinh len host
  ansible.builtin.copy:
    src: files/app.conf
    dest: /etc/example/app.conf
    owner: root
    group: root
    mode: "0640"
```

In check mode, the copy module can compare source/destination content and metadata to predict state.

### 2.2. Diff mode: displaying content differences

Run them combined:

```bash
ansible-playbook -i inventory.ini site.yml --check --diff
```

- `--check`: simulates changes.
- `--diff`: asks supporting modules to show differences between current content and predicted content.

For config files, diffs can reveal added, removed, or edited lines. This is a helpful review method for Jinja2 templates, proxy configs, services, or applications.

**Note:** `--diff` alone is not a dry run. Running `--diff` without `--check` still allows the playbook to apply real changes while displaying diffs. To preview without applying, use both.

| Command | Simulates? | Can modify host? | Purpose |
| --- | --- | --- | --- |
| `ansible-playbook site.yml` | No | Yes | Real execution |
| `ansible-playbook site.yml --check` | Yes | Supporting modules simulate; tasks forced to run normally can still have side effects | See tasks predicted to change |
| `ansible-playbook site.yml --diff` | No | Yes | Real execution while displaying diffs if supported |
| `ansible-playbook site.yml --check --diff` | Yes | Supporting modules simulate | Review predicted state and content |

## 3. Modules support check mode at different levels

Ansible module documentation declares check mode support. You may encounter:

1. **Full support:** the module can simulate changes relatively completely.
2. **Partial support:** part of the state can be predicted, while results still depend on data or earlier tasks.
3. **No support:** the module does not simulate in the usual way; the task may be skipped in check mode.

| Module/action | Behavior to understand |
| --- | --- |
| `ansible.builtin.copy` | Supports check/diff for managed files |
| `ansible.builtin.template` | Can simulate rendered files and diff |
| `ansible.builtin.file` | Can predict directory, permission, owner, or link changes within supported scope |
| `ansible.builtin.stat` | Reads metadata without modifying files; useful for baselines |
| `ansible.builtin.assert` | Evaluates conditions on data actually present during the check run |
| `ansible.builtin.command` / `shell` | Cannot infer arbitrary side effects; limited unless using mechanisms like `creates`/`removes` |
| `ansible.builtin.service` | Do not treat check mode as proof the service reloaded or is running properly |
| Custom/collection modules | Must read documentation for the exact module and version in use |

Do not treat the table above as a guarantee across all versions. For critical tasks, consult the official documentation of the exact module and collection in your execution environment.

## 4. Establishing a baseline before comparing

To detect drift, you need to know the current state and what state counts as valid.

Example reading metadata:

```yaml
- name: Doc metadata file cau hinh hien tai
  ansible.builtin.stat:
    path: /etc/example/app.conf
    get_checksum: true
  register: current_config

- name: Hien thi trang thai khong nhay cam
  ansible.builtin.debug:
    msg:
      - "exists={{ current_config.stat.exists }}"
      - "mode={{ current_config.stat.mode | default('missing') }}"
      - "checksum={{ current_config.stat.checksum | default('missing') }}"
```

Common `stat` fields:

| Field | Meaning |
| --- | --- |
| `stat.exists` | Whether the path exists |
| `stat.isreg` | Whether the target is a regular file |
| `stat.isdir` | Whether the target is a directory |
| `stat.mode` | Permissions as a string, e.g., `0640` |
| `stat.uid` / `stat.gid` | Owning UID/GID |
| `stat.pw_name` / `stat.gr_name` | User/group name if resolvable |
| `stat.checksum` | Content checksum when requested and computable |
| `stat.size` | File size |

Not every difference is drift that needs remediation. Timestamp changes may be normal; UIDs/GIDs may differ across OSes if the organization does not pin IDs; content with dynamic fields may change on every render. Desired state should specify which attributes are mandatory: content, permissions, owner, group, packages, services, or networking.

## 5. Detecting drift with stat and assert

Example verifying a file must exist and be a regular file:

```yaml
- name: Kiem tra file cau hinh
  ansible.builtin.stat:
    path: /etc/example/app.conf
  register: app_config_stat

- name: Chan neu file khong ton tai
  ansible.builtin.assert:
    that:
      - app_config_stat.stat.exists
      - app_config_stat.stat.isreg
    fail_msg: "File cau hinh khong ton tai hoac khong phai file thuong."
```

Checking permissions:

```yaml
- name: Kiem tra permission
  ansible.builtin.assert:
    that:
      - app_config_stat.stat.mode == '0640'
    fail_msg: "Configuration drift: mode cua app.conf khong phai 0640."
```

This is a **drift detection check**, not a file remediation. To restore the desired mode, use a state-managing module:

```yaml
- name: Dam bao permission mong muon
  ansible.builtin.file:
    path: /etc/example/app.conf
    state: file
    owner: root
    group: root
    mode: "0640"
  become: true
```

If the goal is reporting only, stop at the verification step. If the goal is remediating drift, let check mode predict first, review, and then apply on a test environment.

## 6. Detecting content drift with copy and template

### 6.1. Copying static files

```yaml
- name: Dua file chuan len host
  ansible.builtin.copy:
    src: files/app.conf
    dest: /etc/example/app.conf
    owner: root
    group: root
    mode: "0640"
    backup: true
  become: true
```

If content or metadata differs from desired state, check mode can report `changed`; diff mode can show the diverging lines. On a real run, copy applies the configured content.

### 6.2. Templates depending on variables and environments

Template `templates/app.conf.j2`:

```jinja2
environment={{ deployment_environment }}
listen_port={{ app_port }}
server_name={{ inventory_hostname }}
```

Task:

```yaml
- name: Render cau hinh theo host
  ansible.builtin.template:
    src: templates/app.conf.j2
    dest: /etc/example/app.conf
    owner: root
    group: root
    mode: "0640"
    backup: true
  become: true
```

If `app_port` or `deployment_environment` varies, predicted content varies. When reviewing diffs, check:

- Whether variables are loaded from inventory, group_vars, host_vars, or extra vars.
- Whether variable precedence causes unintended overrides.
- Whether rendered Jinja2 output matches the intended host/environment.
- Whether the host pattern selects the right machine group.
- Whether the diff contains secrets.

Check mode does not validate the business logic of a template. It only predicts the module would apply content rendered with the resolved Ansible variables.

## 7. Workflow for running --check --diff

Basic command:

```bash
ansible-playbook -i inventory.ini deploy.yml \
  --limit test01 \
  --check \
  --diff
```

Review workflow:

1. Confirm the right inventory and environment.
2. Inspect selected hosts via `--list-hosts`.
3. Validate syntax via `--syntax-check`.
4. Run `--check --diff` on a single test host.
5. Read `changed`, `ok`, `skipped`, `failed` tasks, and warnings.
6. Cross-check diffs against the change request.
7. Check tasks with `check_mode: false` or unsupported modules.
8. Run for real on the test environment only after review.

Combined commands:

```bash
ansible-playbook -i inventory.ini deploy.yml --list-hosts
ansible-playbook -i inventory.ini deploy.yml --syntax-check
ansible-playbook -i inventory.ini deploy.yml --limit test01 --check --diff
```

The output is a **prediction report**, not a certification that a real run is guaranteed to succeed.

## 8. Limitations of check mode

### 8.1. Unsupported modules

Modules without check mode support may be skipped or fail to provide reliable predictions. If a later task depends on that task's output, check mode results may differ from a real run.

### 8.2. command and shell cannot infer arbitrary effects

Ansible cannot know whether an arbitrary script edits files, restarts services, creates users, or calls APIs:

```yaml
- name: Chay script cap nhat cau hinh
  ansible.builtin.command:
    argv:
      - /usr/local/bin/update-config
      - apply
```

Command/shell has limitations in check mode unless the module can use parameters like `creates` or `removes` to infer state.

Example:

```yaml
- name: Tao artifact neu chua ton tai
  ansible.builtin.command:
    argv:
      - /usr/local/bin/build-artifact
    creates: /opt/app/build/artifact.tar
```

`creates` informs Ansible the command need not run when the file already exists. Yet check mode does not verify whether an existing artifact holds valid content.

You can use `removes` when a command should only run if a file exists:

```yaml
- name: Xoa artifact cu neu no dang ton tai
  ansible.builtin.command:
    argv:
      - /usr/local/bin/cleanup-artifact
    removes: /opt/app/build/obsolete.tar
```

In check mode, Ansible can predict the command will run if the specified file exists, or skip if it does not. When applying for real, the command still needs verification in a test environment; `removes` does not prove the script deletes the right resources beyond the checked path.

### 8.3. Tasks can be forced to run for real

A task setting:

```yaml
- name: Task doc du lieu duoc phep chay trong check
  ansible.builtin.command:
    argv:
      - /usr/local/bin/read-only-report
  check_mode: false
```

can execute even when the playbook is invoked with `--check`. This is why check mode is **not a security sandbox**. Use `check_mode: false` only after verifying the command is genuinely read-only and safe.

### 8.4. when and register can differ from a real run

Example:

```yaml
- name: Chuan bi artifact
  ansible.builtin.command:
    argv:
      - /usr/local/bin/prepare-artifact
  register: prepare_result

- name: Kiem tra ket qua chuan bi
  ansible.builtin.debug:
    msg: "Preparation succeeded"
  when: prepare_result.rc == 0
```

If the command is skipped or does not execute in check mode, `prepare_result` may lack the fields of a real run. Downstream conditionals and dependent tasks may skip or fail. For dependent flows, design compatible simulations or test separately in a test environment.

### 8.5. Handlers react only to changed status

Handlers are notified when a task reports `changed`. In check mode, this status is a prediction. Handlers may be queued, yet handler modules also have simulation limitations. Results do not prove a service actually reloaded.

### 8.6. Not a transaction

Check mode:

- Does not guarantee all tasks are simulated.
- Does not guarantee tasks have no side effects.
- Does not roll back if a `check_mode: false` task executes.
- Does not lock hosts against manual edits between check and apply.
- Does not guarantee multiple hosts retain identical state throughout the workflow.

`time-of-check to time-of-use` issues can occur: the system changes after review but before apply. Therefore, keep check and apply close together under change control and on the exact verified hosts.

## 9. Using ansible_check_mode in playbooks

`ansible_check_mode` is a magic variable indicating whether the current run is in check mode:

```yaml
- name: Hien thi che do chay
  ansible.builtin.debug:
    msg: >-
      {{
        'CHECK MODE'
        if ansible_check_mode
        else 'REAL EXECUTION'
      }}
```

It can adjust logic, though you should not diverge the two flows so far that check mode loses value.

A read-only command can be explicitly executed in both modes:

```yaml
- name: Doc phien ban ung dung
  ansible.builtin.command:
    argv:
      - /usr/local/bin/app
      - --version
  register: app_version
  changed_when: false
  check_mode: false
```

Set `check_mode: false` only if the command truly does not modify the system. Read the program's documentation and test in a lab environment first.

Conversely, you can run an external action only during real execution:

```yaml
- name: Chi thuc thi hanh dong ngoai khi chay that
  ansible.builtin.command:
    argv:
      - /usr/local/bin/external-change
  when: not ansible_check_mode
```

If a task is excluded from check mode, document it clearly and verify separately via testing; do not hide a significant impact from reviewers.

## 10. Detecting drift across multiple resource types

| Resource | Common modules | Attributes to check |
| --- | --- | --- |
| Configuration files | `copy`, `template` | Content, owner, group, mode |
| Directories | `file` | Existence, type, owner, group, permissions |
| Packages | `package`, `apt`, `dnf` | Installed version or state |
| Services | `service`, `systemd_service` | Running/enabled and reload/restart action |
| Users/groups | `user`, `group` | UID/GID, shell, group membership |
| SSH keys | `ansible.posix.authorized_key` | Authorized keys present or absent |
| Firewalls | Corresponding collection module | Actual rules vs desired rules |
| Cloud resources | Provider modules | State, configuration, and predicted changes |

Each module has a different level of check mode support. For off-host resources, reading state may require separate API permissions; consult module documentation and real environments.

## 11. Lab: detecting drift and confirming with real execution

This lab runs on localhost, creating files under `/tmp/ansible-check-mode-lab`. The workflow covers drifted baseline, simulation, real apply, verification, and re-run.

Run only in a POSIX environment with write access to `/tmp`.

### 11.1. Preparing a drifted baseline

Create `prepare-lab.yml`:

```yaml
---
- name: Tao baseline co sai lech
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    lab_dir: /tmp/ansible-check-mode-lab

  tasks:
    - name: Tao thu muc lab
      ansible.builtin.file:
        path: "{{ lab_dir }}"
        state: directory
        mode: "0755"

    - name: Tao file sai lech
      ansible.builtin.copy:
        content: |
          environment=dev
          listen_port=8000
          log_level=debug
        dest: "{{ lab_dir }}/app.conf"
        mode: "0644"
```

Run:

```bash
ansible-playbook -i localhost, prepare-lab.yml
```

The baseline intentionally sets environment dev, port 8000, and log level debug.

### 11.2. Declaring desired state

Create `deploy-lab.yml`:

```yaml
---
- name: Dat cau hinh mong muon
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    lab_dir: /tmp/ansible-check-mode-lab
    desired_config: |
      environment=staging
      listen_port=8080
      log_level=info

  tasks:
    - name: Doc metadata truoc cap nhat
      ansible.builtin.stat:
        path: "{{ lab_dir }}/app.conf"
        get_checksum: true
      register: before_config

    - name: Hien thi baseline
      ansible.builtin.debug:
        msg:
          - "exists={{ before_config.stat.exists }}"
          - "mode={{ before_config.stat.mode | default('missing') }}"
          - "checksum={{ before_config.stat.checksum | default('missing') }}"

    - name: Dua file ve desired state
      ansible.builtin.copy:
        content: "{{ desired_config }}"
        dest: "{{ lab_dir }}/app.conf"
        mode: "0640"
        backup: true

    - name: Doc metadata sau task copy
      ansible.builtin.stat:
        path: "{{ lab_dir }}/app.conf"
        get_checksum: true
      register: after_config

    - name: Xac nhan file co metadata dung
      ansible.builtin.assert:
        that:
          - after_config.stat.exists
          - after_config.stat.isreg
          - after_config.stat.mode == '0640'
        fail_msg: "File chua dat metadata mong muon."
```

In check mode, the `copy` task predicts changes, yet the subsequent `stat` task still reads the **actual existing state**, not the future state after a simulated copy. The final assertion can fail if the baseline has the wrong mode. This example is intentional to demonstrate that downstream tasks do not see all predicted changes from upstream tasks.

In real review workflows, separate the preview step from the post-apply verification step. Do not interpret an assertion reading old state as proof that copy applied incorrectly.

### 11.3. Running check and diff

```bash
ansible-playbook -i localhost, deploy-lab.yml --check --diff
```

Observations:

- The `copy` task can report `changed` because content and permissions differ from desired state.
- The predicted diff changes dev/8000/debug to staging/8080/info.
- The `stat` task still reads the existing file because check mode does not write the new file to disk.
- The final assertion may fail because it verifies current unapplied state.

If you only want to review predictions, temporarily move the copy/stat/assert checks into separate playbooks. Keep post-apply assertions inside a real execution run to verify state.

### 11.4. Real apply in the test environment

After reviewing the diff and accepting the change, run:

```bash
ansible-playbook -i localhost, deploy-lab.yml
```

This time copy actually applies the desired state. The stat task reads the post-change state; the assertion should pass if the file was written correctly.

Manual inspection:

```bash
cat /tmp/ansible-check-mode-lab/app.conf
stat -c '%a %U %G %n' /tmp/ansible-check-mode-lab/app.conf
```

Expected content:

```ini
environment=staging
listen_port=8080
log_level=info
```

Expected permissions are `640`. Owner/group depend on the account running the lab; the example omits forcing root so learners can practice with a regular account.

### 11.5. Re-running to confirm idempotence

Run again:

```bash
ansible-playbook -i localhost, deploy-lab.yml
```

If content and permissions already match, the copy task usually returns `ok`, `changed: false`. This indicates the playbook does not generate repeated changes once the system has reached desired state.

Clean up the lab when finished:

```bash
rm -rf /tmp/ansible-check-mode-lab
```

Delete only the lab directory you created.

## 12. Real confirmation in a test environment

Check mode assists with pre-review, but only a real run in a test environment tests all interactions that simulation does not evaluate.

| Step | Action | Evidence to retain |
| --- | --- | --- |
| Baseline | Collect state with stat/facts/read modules | Host, path, metadata, and timestamp |
| Syntax | `--syntax-check` | Syntax result |
| Scope | `--list-hosts` | Selected host list |
| Simulation | `--check --diff` | Task changed/ok/skipped and diffs |
| Review | Confirm content, permissions, hosts, and secrets | Review decision |
| Test apply | Real run on a test host | Task output and results |
| Verify | Stat/assert/health check | Post-apply state |
| Idempotence | Re-run same playbook | No unexpected `changed` |
| Expand | Roll out via batch/serial | Per-host success rate |

After applying, verify file existence, exact content, owner/group/mode, service health, and required functional attributes. `assert` only verifies the expressions you wrote; if an important attribute is omitted, the playbook can still pass while the configuration remains incorrect.

## 13. Drift reports across multiple hosts

A host group can be in varying states:

| Host | Content | Mode | Conclusion |
| --- | --- | --- | --- |
| `web01` | Matches desired | `0640` | Compliant |
| `web02` | Differs from desired | `0644` | Content and permission drift |
| `web03` | Matches desired | `0644` | Permission drift |
| `web04` | Does not exist | — | Missing file |

Running check mode against a group shows which hosts are predicted `changed`. Read results per host; never conclude the entire group is compliant just because a few hosts returned `ok`.

You can limit to a single host:

```bash
ansible-playbook -i production.ini site.yml --limit web02 --check --diff
```

After review and test apply, roll out in batches:

```yaml
- name: Apply configuration gradually
  hosts: web
  serial: 1
  tasks:
    - name: Ensure application configuration
      ansible.builtin.copy:
        src: files/app.conf
        dest: /etc/example/app.conf
        mode: "0640"
      notify: Reload application

  handlers:
    - name: Reload application
      ansible.builtin.service:
        name: example
        state: reloaded
```

`serial: 1` reduces how many hosts are processed simultaneously, but does not provide automatic rollback or replace health checks. For critical services, verify after each batch and halt if health checks fail.

## 14. Securing diffs, logs, and secrets

Diffs can display added or removed lines. If a file contains passwords, tokens, private configuration, or sensitive data, output can become a secret leak vector.

Ways to reduce risk:

- Never put plaintext secrets in the repository.
- Use Ansible Vault or an appropriate secret manager.
- Set `diff: false` on copy/template tasks with sensitive content.
- Use `no_log: true` on tasks that must avoid logging sensitive results.
- Control who can view CI/CD outputs and run artifacts.
- Do not debug full `hostvars` or `ansible_facts` if secrets are present.
- Evaluate backup files because older files may also contain secrets.

Example:

```yaml
- name: Deploy secret-bearing config without diff
  ansible.builtin.template:
    src: secret.conf.j2
    dest: /etc/example/secret.conf
    owner: root
    group: root
    mode: "0600"
  become: true
  diff: false
  no_log: true
```

Disabling diff reduces direct content reviewability; for secrets, substitute metadata checks, fingerprints, or application-level verification without printing secret values.

`no_log` applies only to its task; it does not mask output from other tasks, shell history, temporary files, or systems outside Ansible.

## 15. Common errors

| Symptom | Cause | Resolution |
| --- | --- | --- |
| `--check` reports task skipped | Module/action unsupported or task depends on missing state | Read docs; test separately in test environment |
| Check reports changed but real apply makes no change | State changed between check and apply, or limited prediction | Re-check actual state; run closely together |
| Check reports ok but real apply fails | Check did not verify connectivity, permissions, or all runtime conditions | Test apply on a test host |
| No diff | Module lacks diff support, task skipped, or no differences | Check support and desired state |
| Diff contains secrets | Task allowed content output | Use `diff: false`, `no_log`, Vault |
| Assertion after copy fails in check | Stat reads real state, not simulated future state | Separate review and post-apply verification |
| Command does not run in check | Module cannot infer arbitrary effects | Use a dedicated module or `creates`/`removes` |
| `when` wrong in check | Register from earlier task lacks output | Design compatible flow and test separately |
| Handler does not run as expected | Task did not report changed, was skipped, or failed after notify | Check task result and handler policy |
| Ran diff thinking it was dry run and file changed | Used `--diff` without `--check` | Use both `--check --diff` |
| Permissions keep drifting | Owner/group/mode omitted or `become` missing | Declare explicitly and verify permissions |
| Next run still reports changed | Dynamic content or another tool keeps editing the file | Stabilize template, find drift source |
| Some hosts lack results | Unreachable or outside host scope | Inspect recap, pattern, limit, and connection |

## 16. Pre-apply checklist

1. Are the inventory and host pattern correct?
2. Does desired state have a clear source and have input variables been validated?
3. Which modules support check mode and diff mode?
4. Are there any `command`, `shell`, custom modules, or `check_mode: false` tasks that could cause side effects?
5. Do `when` conditions depend on runtime-only registers/facts?
6. Could diffs contain secrets?
7. Have permissions, owner, group, and backups been reviewed?
8. Are there unexpected skipped tasks or unreachable hosts?
9. Does the test environment match production OS, packages, services, and permissions?
10. Are post-apply verification and re-run idempotence checks planned?
11. Is there a stop/rollback plan if health checks fail?
12. Are results recorded by host, inventory, and playbook version?

## 17. Self-check exercises

### Exercise 1: distinguishing check and diff

Explain the differences between:

- `ansible-playbook site.yml --check`
- `ansible-playbook site.yml --diff`
- `ansible-playbook site.yml --check --diff`

State which command(s) can apply real changes.

### Exercise 2: detecting metadata drift

A file requires mode `0640` yet stat returns `0644`. Write an assert task to flag the drift and a file task to fix the mode. Explain why assert does not fix the file itself.

### Exercise 3: check mode limits

A playbook runs a command to update config and reads output via register. Explain why check mode may lack the output of a real run. Propose using a dedicated module, `creates`/`removes`, or a read-only check.

### Exercise 4: reviewing a diff

Given the diff:

```diff
-environment=dev
-listen_port=8000
-log_level=debug
+environment=production
+listen_port=8080
+log_level=info
```

Verify whether the host is truly production, whether the port conflicts with another service, whether the log level impacts incident investigation, whether the file holds secrets, and whether validation/health checks are needed.

### Exercise 5: complete workflow

Design a workflow for a web server group: baseline, syntax-check, list-hosts, check/diff on a test host, review, apply in a test environment, verify content/mode/service, re-run, and roll out with serial.

### Self-check questions

1. What is configuration drift?
2. Why is check mode not a transaction?
3. Can `--diff` by itself modify the system?
4. When can a module not predict state in check mode?
5. Why can stat after copy in check mode still read old content?
6. What effect does `check_mode: false` have when running `--check`?
7. Why can command/shell not be simulated generically?
8. What do `creates` and `removes` help Ansible infer?
9. Why is a real run in a test environment needed after reviewing diffs?
10. How do you confirm a playbook is idempotent?
11. What data can diffs expose?
12. When one host has drift while another is already compliant, how should results be read?

**Completion criteria:** You can identify drift against desired state, use `--check --diff` properly, explain simulation limitations, apply in a test environment, verify actual state, and demonstrate that a subsequent run produces no unexpected changes.

## References

- [Ansible — Validating tasks: check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible — ansible.builtin.copy](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/copy_module.html)
- [Ansible — ansible.builtin.template](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html)
- [Ansible — ansible.builtin.stat](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/stat_module.html)
- [Ansible — ansible.builtin.assert](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html)
- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
- [Ansible — Using encrypted variables and files](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_using_encrypted_content.html)
