# Hiding Sensitive Diffs and Controlling Output in Ansible

## Learning objectives

After this lesson, you will be able to:

- Identify risks when Ansible diffs, stdout, stderr, and logs contain passwords, tokens, private keys, or sensitive data.
- Distinguish `diff: false` and `no_log: true`, understanding each mechanism's limitations.
- Control output from `copy`, `template`, `uri`, `command`, `debug`, and tasks using `register`.
- Combine Ansible Vault / a secret manager with file permissions and log retention policies to protect secrets at rest, in execution, and post-deployment.
- Design a selective `--check --diff` workflow that still provides sufficient review evidence without exposing secrets.
- Verify deployments using metadata and safe signals instead of printing secret contents.

## 1. Why can diffs and output expose secrets?

Diffs help operators see before-and-after content when Ansible updates files. For non-sensitive configurations—such as changing log level from `info` to `warning`—this is helpful review evidence:

```diff
- log_level: info
+ log_level: warning
```

However, configuration files can also contain database passwords, API tokens, private keys, OAuth secrets, credentialed DSNs, cookies, signing keys, or personal data. If a `template` task writes a file with these values and the playbook runs with `--diff`, output can display both old and new contents.

CI runners, callback plugins, orchestration UIs, centralized logging systems, and job artifacts can persist output long after the playbook completes. Anyone with log-read access might lack file-read access on the managed node yet still retrieve secrets from the diff.

Risks also arise from other paths: a `debug` task printing an entire dictionary; `command` returning secrets in `stdout`/`stderr`; an API echoing the request body in an error; or derived variables from a secret appearing in messages. Treat **task output as a data surface that must be controlled**.

## 2. Distinguishing diff: false and no_log: true

| Mechanism | Primary effect | Limitations |
| --- | --- | --- |
| `diff: false` | Disables task diff display when the run has diff mode enabled | Does not hide stdout, stderr, debug, or output from other tasks |
| `no_log: true` | Restricts logging task results to Ansible output/logs | Does not encrypt data, protect target files, or make other debug tasks safe |
| Ansible Vault | Encrypts sensitive data at rest in Vault format | Secrets still require protection once decrypted for execution |
| Owner/group/mode | Restricts file access permissions on the managed node | Does not protect CI logs or the control node |
| Secret manager | Issues, rotates, audits, and revokes secrets | Does not stop a playbook from printing secrets itself |

### 2.1. diff: false — hiding content changes

```yaml
- name: Render file cấu hình có chứa secret
  ansible.builtin.template:
    src: app-config.yml.j2
    dest: /etc/myapp/config.yml
    owner: root
    group: myapp
    mode: "0640"
  diff: false
```

This task does not display a diff when the run enables `--diff`. This is appropriate for files containing passwords, tokens, keys, or restricted data. It does not prevent modules or programs from writing secrets to stdout/stderr, nor does it mask separate `debug` tasks.

### 2.2. no_log: true — restricting task result logging

```yaml
- name: Gọi API bằng token triển khai
  ansible.builtin.uri:
    url: https://deploy.example.internal/api/releases
    method: POST
    headers:
      Authorization: "Bearer {{ deploy_api_token }}"
    body_format: json
    body:
      release: "{{ release_version }}"
    status_code: [200, 201, 202]
  no_log: true
```

`no_log: true` restricts task input/output data from appearing in normal Ansible output. Detailed diagnostic output may also be masked; therefore, prepare a safe signal such as an overall status or a non-sensitive request ID.

`no_log` does not encrypt the token, prevent the server-side API from logging tokens, or protect other debug tasks. It controls task result logging inside Ansible according to Ansible's supported mechanisms.

### 2.3. Using both on secret-bearing tasks

```yaml
- name: Cập nhật file credential của ứng dụng
  ansible.builtin.template:
    src: credentials.yml.j2
    dest: /etc/myapp/credentials.yml
    owner: root
    group: myapp
    mode: "0640"
  diff: false
  no_log: true
```

`diff: false` protects before/after content in diffs; `no_log: true` restricts task result logging. Owner/group/mode protect the destination file. The secret source still needs Vault or a secret manager.

Do not enable `no_log` on every task unnecessarily, because when failures occur, operations teams may lose harmless diagnostic details. Apply it to tasks handling sensitive data and build non-secret observability channels.

## 3. Check mode and diff mode are two different modes

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --check --diff
```

| Option | Goal | Question |
| --- | --- | --- |
| `--check` | Simulate changes with supporting modules | If run, which states might change? |
| `--diff` | Display content differences when modules support it | How do before and after files differ? |

`--check` is not a security mode and does not automatically mask secrets. `--diff` is not a validator or backup; it displays differences provided by modules. Enabling both simultaneously can still expose secrets if tasks are unprotected.

```yaml
- name: Render cấu hình public không chứa secret
  ansible.builtin.template:
    src: app-public.yml.j2
    dest: /etc/myapp/public.yml
    mode: "0644"
  diff: true

- name: Render cấu hình credentials
  ansible.builtin.template:
    src: app-secret.yml.j2
    dest: /etc/myapp/secret.yml
    mode: "0640"
  diff: false
  no_log: true
```

Public files can provide diffs for review; secret files must not. Classification must be based on actual content: a supposedly public file might still contain URLs/tokens or internal details.

### 3.1. Check mode does not fully execute all tasks

Some modules support check mode, while others have partial or no support. `command`/`shell` without guards such as `creates`/`removes` are usually skipped in check mode. Task results may not match a real run and downstream dependent tasks may lack data.

Do not conclude a playbook is fully verified simply because check mode succeeded. Inspect which tasks were skipped, review module capabilities, test on recoverable staging, and verify post-conditions.

### 3.2. Diff can expose old values as well

If an existing file already contains an old password, diff can show both removed lines and new lines. Masking only the new secret in the template is insufficient. For credential files, disable diff for the entire task rather than expecting field-by-field redaction.

## 4. Controlling debug, stdout, and stderr

### 4.1. Never debug an entire object containing secrets

Avoid:

```yaml
- name: Không làm như sau
  ansible.builtin.debug:
    var: app_config
```

If `app_config` contains `db_password` or `api_token`, the entire object can be printed. Having `no_log` on an upstream task does not make this separate debug task safe.

Display only non-sensitive metadata:

```yaml
- name: Hiển thị trạng thái cấu hình
  ansible.builtin.debug:
    msg:
      - "Ứng dụng: {{ app_name }}"
      - "Môi trường: {{ deployment_environment }}"
      - "Secret đã được nạp: {{ app_password is defined }}"
```

Even the existence of a secret can be sensitive in certain environments; display it only when policy permits.

### 4.2. Never pass passwords in argv

Do not pass passwords as command arguments:

```yaml
- name: Không nên truyền password trên command line
  ansible.builtin.command:
    argv:
      - /usr/local/bin/db-admin
      - login
      - --password
      - "{{ db_password }}"
  no_log: true
```

`no_log` restricts Ansible logs but does not remove secrets from process arguments. On applicable systems, process arguments can be observed by users/processes with sufficient privileges. Prefer credential helpers, restricted-permission files, sockets, file descriptors, or secret manager integrations. `stdin` can sometimes be better than argv if the program supports it and does not log input, though it is not an absolute guarantee.

### 4.3. Program output can echo secrets

```yaml
- name: Xoay credential bằng công cụ nội bộ
  ansible.builtin.command:
    argv:
      - /usr/local/sbin/rotate-app-credential
      - --service
      - orders-api
  register: rotation_result
  no_log: true
```

Never follow this with `debug: var=rotation_result`. If diagnostics are needed, the tool should emit safe output returning only status or a non-sensitive request ID. Never put secrets into `fail_msg`, task names, `assert` messages, or debug strings.

### 4.4. API responses and errors

APIs can echo request bodies or headers in error responses. If a task prints the full response, tokens may appear even when the intent was only error reporting. For sensitive API tasks, use `no_log`, avoid debugging full responses, and require server-side redaction.

## 5. Protecting secrets at rest with Ansible Vault

`diff` and `no_log` only control part of the output. They do not replace proper secret storage.

### 5.1. Vault encrypts data at rest

Create a variable file with:

```bash
ansible-vault create inventories/production/group_vars/web/vault.yml
```

The content entered in the editor might look like:

```yaml
vault_db_user: appuser
vault_db_password: <secret-value>
vault_api_token: <secret-value>
```

`<secret-value>` strings are placeholders; never use them as real credentials. You can encrypt an existing file:

```bash
ansible-vault encrypt inventories/production/group_vars/web/vault.yml
```

Or encrypt a single string:

```bash
ansible-vault encrypt_string --name 'vault_db_password'
```

Run the playbook using your organization's approved Vault password retrieval mechanism:

```bash
ansible-playbook -i inventories/production/hosts.yml \
  playbooks/site.yml --ask-vault-pass
```

In CI, never hardcode Vault passwords in shell commands or repositories. Use a credential store / secret injection, restrict readers, and rotate keys. Vault protects data **at rest**; Ansible must decrypt it for runtime use.

### 5.2. Separating normal config from secrets

Regular variable file:

```yaml
app_name: orders-api
db_host: db.internal.example
db_port: 5432
```

Vault file:

```yaml
vault_db_user: orders_app
vault_db_password: <secret-value>
```

Derived variables such as `db_password: "{{ vault_db_password }}"` still hold sensitive data. Renaming a variable does not make it non-secret; do not debug objects containing this variable.

### 5.3. External secret managers

A centralized secret manager can issue credentials tied to runner/host identity, with short lifetimes, least privilege, and audit/revocation capabilities. When using lookups/plugins, determine whether the plugin runs on the control node or managed node, what credentials the execution host holds, and how data is cached.

Whether secrets come from Vault or a secret manager, once passed into modules/templates you must still control diff, no_log, file permissions, and destination logs.

## 6. Protecting files after rendering

Once a template uses secrets, the file on the managed node contains decrypted data. Set explicit permissions:

```yaml
- name: Render credentials cho ứng dụng
  ansible.builtin.template:
    src: credentials.yml.j2
    dest: /etc/myapp/credentials.yml
    owner: root
    group: myapp
    mode: "0640"
  diff: false
  no_log: true
```

Mode `0640` assumes a process in group `myapp` needs to read the file. If only root needs access, use `0600` and adjust how the application receives credentials. Parent directories must have appropriate traverse permissions; never grant `0777` to work around permission errors.

### 6.1. Verifying metadata without reading content

```yaml
- name: Đọc metadata file credentials
  ansible.builtin.stat:
    path: /etc/myapp/credentials.yml
  register: credentials_stat

- name: Xác minh quyền file secret
  ansible.builtin.assert:
    that:
      - credentials_stat.stat.exists
      - credentials_stat.stat.isreg
      - credentials_stat.stat.pw_name == 'root'
      - credentials_stat.stat.gr_name == 'myapp'
      - credentials_stat.stat.mode == '0640'
```

This task checks owner/group/mode without printing content. It does not prove ACLs, SELinux, or process identity permit access; if needed, test read capability under the exact service account using a non-secret test file.

### 6.2. Backups are also sensitive data

If `backup: true` is used on a credential file, the backup copy also contains decrypted secrets. Know where backups live, their access permissions, retention, and deletion process. Do not enable backups out of habit without a policy protecting backup copies.

## 7. Role example: public config and credentials

A role can manage reviewable public files alongside output-restricted secret files.

### 7.1. Input variables

Regular variable file `group_vars/web.yml`:

```yaml
app_name: orders-api
deployment_environment: staging
log_level: info
db_host: db.staging.internal
db_port: 5432
```

Vault-encrypted `group_vars/web/vault.yml`:

```yaml
vault_db_user: orders_app
vault_db_password: <secret-value>
```

Never commit plaintext files with real passwords. Placeholder values only illustrate variable names.

### 7.2. Public template

File `templates/app-public.yml.j2`:

```jinja2
application:
  name: {{ app_name | to_json }}
  environment: {{ deployment_environment | to_json }}
  logging:
    level: {{ log_level | to_json }}
```

Task:

```yaml
- name: Render cấu hình public để review
  ansible.builtin.template:
    src: app-public.yml.j2
    dest: /etc/orders-api/app-public.yml
    owner: root
    group: orders
    mode: "0644"
  diff: true
```

The file is assumed non-sensitive in this example. Still classify actual contents before enabling diff.

### 7.3. Secret template

File `templates/db-secret.yml.j2`:

```jinja2
database:
  host: {{ db_host | to_json }}
  port: {{ db_port | to_json }}
  username: {{ vault_db_user | to_json }}
  password: {{ vault_db_password | to_json }}
```

Task:

```yaml
- name: Render credentials cho orders API
  ansible.builtin.template:
    src: db-secret.yml.j2
    dest: /etc/orders-api/db-secret.yml
    owner: root
    group: orders
    mode: "0640"
  diff: false
  no_log: true
```

`to_json` serializes scalars into YAML-readable representations in this example; for complex data or application-specific schemas, use suitable serialization and validate with the application's parser/schema.

### 7.4. Playbook

```yaml
---
- name: Quản lý cấu hình orders API
  hosts: web
  become: true
  gather_facts: false

  tasks:
    - name: Tạo thư mục ứng dụng
      ansible.builtin.file:
        path: /etc/orders-api
        state: directory
        owner: root
        group: orders
        mode: "0750"

    - name: Render cấu hình public
      ansible.builtin.template:
        src: app-public.yml.j2
        dest: /etc/orders-api/app-public.yml
        owner: root
        group: orders
        mode: "0644"
      diff: true

    - name: Render file credentials
      ansible.builtin.template:
        src: db-secret.yml.j2
        dest: /etc/orders-api/db-secret.yml
        owner: root
        group: orders
        mode: "0640"
      diff: false
      no_log: true

    - name: Đọc metadata file credentials
      ansible.builtin.stat:
        path: /etc/orders-api/db-secret.yml
      register: secret_file_stat

    - name: Kiểm tra quyền file credentials
      ansible.builtin.assert:
        that:
          - secret_file_stat.stat.exists
          - secret_file_stat.stat.pw_name == 'root'
          - secret_file_stat.stat.gr_name == 'orders'
          - secret_file_stat.stat.mode == '0640'
```

The stat/assert tasks only output metadata/booleans without reading contents. If even metadata is sensitive, restrict output or protect the check task. The sample directory uses `root:orders` mode `0750` for group traversal; the secret file uses `0640` for group read access. Confirm the service account belongs to that group.

## 8. Controlling other output scenarios

### 8.1. Release creation API

```yaml
- name: Tạo release bằng API token
  ansible.builtin.uri:
    url: https://deploy.example.internal/api/releases
    method: POST
    headers:
      Authorization: "Bearer {{ deploy_api_token }}"
    body_format: json
    body:
      version: "{{ release_version }}"
    status_code: [200, 201, 202]
  register: release_response
  no_log: true
```

Do not hardcode `changed_when: true` if the API can return an existing object without making changes. Classify changed according to actual API semantics. `no_log` hides task output in Ansible but does not stop the API server from logging headers; the server also needs redaction and logging policies.

If you need a release ID, use a non-sensitive identifier and handle it safely. Never debug the full response if it might contain tokens or internal data.

### 8.2. Loops with sensitive data

```yaml
- name: Đăng ký credential cho các dịch vụ
  ansible.builtin.command:
    argv:
      - /usr/local/bin/credentialctl
      - add
      - --name
      - "{{ item.name }}"
  loop: "{{ credential_definitions }}"
  loop_control:
    label: "{{ item.name }}"
  no_log: true
```

Task results can include each item and loop outcome. Use a non-sensitive label; if credential names also expose internal details, consider masking the entire task. Do not pass secrets in argv; this example only passes the service name.

### 8.3. assert and fail messages

```yaml
- name: Kiểm tra secret đã được cấp
  ansible.builtin.assert:
    that:
      - app_secret is defined
      - app_secret | length > 0
    fail_msg: "Secret chưa được cấp hoặc đang rỗng"
```

The message only describes the condition without printing the value. If even the existence of a secret is sensitive, protect the task and emit only general status signals.

## 9. Safe check mode and diff review workflow

| Task/file group | Check mode | Diff | Output control |
| --- | --- | --- | --- |
| Classified public files | When module supports | Can enable | Review approved content |
| Files with passwords/tokens/keys | Where appropriate | `diff: false` | `no_log: true` for secret tasks |
| API tasks with credentials | Per module support | No file diff needed | `no_log`, do not print headers/bodies |
| Read-only tasks | Per task design | Usually unnecessary | Show only non-sensitive fields |
| Side-effecting commands | May skip or under-predict | No automatic structural diff | Define rc/changed contract and test separately |

Recommended workflow:

1. Select the right inventory, environment, host pattern, and input variables.
2. Classify tasks/files containing secrets or controlled data.
3. Ensure secret tasks have `diff: false` and `no_log: true` where appropriate.
4. Run `--syntax-check` and `--list-hosts` to verify syntax and scope.
5. Run `--check --diff` for non-sensitive changes; keep secret tasks masked.
6. Inspect skipped tasks, test on recoverable staging, and verify post-conditions.
7. Audit file permissions, runner logs, centralized logs, artifacts, and job history access permissions.

Verification commands:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/site.yml --limit web-canary --check --diff
```

The last command can still display diffs from tasks that do not disable diff. If another task debugs a secret, `diff: false` on the template will not stop that leak path.

## 10. Limitations of no_log and diff:false

| Limitation | Remaining risk | Additional safeguard |
| --- | --- | --- |
| Secrets decrypted at runtime | Modules need plaintext values to operate | Restrict runner, process, and job operator permissions |
| Destination file holds secrets | Decrypted file on managed node | Owner/group/mode, ACLs, SELinux, disk encryption if needed |
| Another debug task prints variables | Protecting earlier task does not protect later task | Never debug objects with secrets; review entire play/role |
| Application logs tokens | Logs generated outside Ansible | Redaction and policies in the app/API |
| Command line contains secrets | Process arguments may be observable | Credential helpers, file descriptors, or secret integration |
| Backups contain credentials | Copies also hold decrypted data | Protect permissions, retention, and deletion |
| CI stores job artifacts | Intermediate output/files persist long-term | Restrict read access, retention, and artifact contents |
| Compromised controller/runner | Secrets reside within execution scope | Hardening, patching, privilege separation, and auditing |
| Custom callbacks/plugins | May process results with custom logic | Audit plugins and verify actual logs |

`no_log` does not affect output produced by debug tasks. Never debug secrets even when an upstream task uses `no_log`. For external callbacks/plugins or orchestration systems outside Ansible, verify whether they honor no-log metadata and data retention policies.

## 11. Common errors

| Symptom | Cause | Fix |
| --- | --- | --- |
| Password appears in diff | Task did not disable diff | Set `diff: false` on sensitive tasks |
| Token appears in result | Module returns input/response | `no_log: true` and safe output |
| Secret still leaks after `no_log` task | Another debug/log task prints variable | Remove object debug, audit all output paths |
| No error details after `no_log` | Result was masked | Emit a safe request ID or general status |
| Secret file has broad mode | Mode omitted or old permissions kept | Declare owner/group/mode and check with stat |
| Service cannot read file | Wrong group membership/parent directory/policy | Check process identity, traverse, ACLs/SELinux |
| Plaintext Vault file committed | Unencrypted or copied in clear | Encrypt, check Git history, rotate secret if exposed |
| CI retains old diffs | Long job log/artifact retention | Restrict read permissions, retention, and handle incident |
| API echoes request | Server logs body/headers | `no_log` on task and server-side redaction |
| Unable to review public files | Disabled diff on every task | Classify content, enable diff only where safe |

## 12. Self-check exercises

**Exercise 1 — Distinguishing mechanisms.** A template task creates a file containing a database password. Why should `diff: false` and `no_log: true` be used together? Which leak path does each keyword block?

**Exercise 2 — Debug.** An upstream task has `no_log: true`, yet a later task runs `debug: var=app_config`. If the object contains a secret, can data leak? Why?

**Exercise 3 — Check and diff.** Distinguish `--check` and `--diff`. Why does enabling both together not automatically make a playbook safe?

**Exercise 4 — Secrets on the command line.** A CLI accepts a password via `--password`. Why is `no_log` insufficient? Name safer ways to pass credentials.

**Exercise 5 — File permissions.** A credential file is owned by `root:myapp` with mode `0640`. What conditions must hold for the service account to read it? Why check parent directories?

**Exercise 6 — Vault.** Vault encrypts a variable file; once a template renders on the managed node, does the target file still contain Vault ciphertext? What controls are needed?

**Exercise 7 — Diagnostics.** After enabling `no_log`, an API task fails with the response body hidden. Propose alternative output for operations without revealing tokens.

**Exercise 8 — Review pipeline.** A playbook manages 12 files: 10 public files and 2 credential files. Propose policies for diff, no_log, check mode, file permissions, and CI retention so reviewers still have sufficient evidence.

**Answer guide:** (1) `diff: false` hides before/after content; `no_log` restricts task result logging. (2) Yes, debug is a separate task. (3) check simulates; diff displays content differences. (4) argv can be exposed via process inspection; use credential helpers/file descriptors/secret integration, and stdin only when the program handles it safely. (5) Process belongs to group `myapp`, group has read permission, all parent directories permit traverse, and no other policy blocks it. (6) Target file contains decrypted data; enforce owner/group/mode, ACLs/SELinux, and runtime/log protection. (7) General status, classified status code, or non-sensitive request ID. (8) Enable diff for classified public files; disable diff and enable no_log for secret files; restrict log permissions and retention.

## Summary

Diffs and output aid review, diagnostics, and change auditing, yet can become credential leak vectors. **`diff: false`** prevents showing content differences for a task; **`no_log: true`** restricts logging task results. Both mechanisms complement each other but do not replace Ansible Vault, secret managers, file permissions, and runner controls. Avoid debugging secret-bearing objects, never pass passwords via argv, restrict stdout/stderr and error messages, and classify public versus sensitive files so diff is enabled only where safe. A check mode workflow must target the right hosts, account for skipped tasks, test on staging, and verify permissions and post-conditions after deployment. When data is protected at rest, during execution, and in logs, DevOps teams can review useful changes without exposing secrets via Ansible output.
