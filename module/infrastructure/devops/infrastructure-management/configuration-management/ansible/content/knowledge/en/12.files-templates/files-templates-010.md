# Controlling Backups, Atomic Replacement, and Content Exposure via Diff

## 1. Purpose and Context

When Ansible deploys a configuration file across many machines, three questions must be answered before running: **if the new file is wrong, where do we recover from**, **can a reading process observe partially written content**, and **can log viewers read secret data inside diffs**? Simply writing a `copy` or `template` task and seeing it succeed is not enough to conclude a rollout is safe.

This lesson belongs to the **Files and Templates** chapter in the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE** module. This knowledge works alongside inventory, connections, playbooks, Jinja2 variables, roles/collections, Ansible Vault, check mode, and consistent multi-host rollout workflows.

After this lesson, you will be able to:

1. Use `backup: true`, understand when an old copy exists, where backups are stored, and how to read `backup_file`.
2. Explain **atomic replacement** and the risks of `unsafe_writes`.
3. Use `validate` to check **temporary files** before replacing the destination, and recognize the limits of syntax validation.
4. Distinguish `--check`, `--diff`, `diff: false`, `no_log: true`, and ways to keep secrets out of output.
5. Decide backup/retention policies for ordinary files versus secret-bearing files.
6. Practice `copy` on `localhost` with sample JSON without requiring SSH or cloud accounts.

> **Scope:** Primary examples target POSIX (Linux/macOS) with `ansible.builtin.copy` and `ansible.builtin.template`. For Windows, consult `ansible.windows.win_copy`/`win_template` and Windows-specific filesystem behavior; do not assume identical mechanics.

## 2. Layers of Safety in a File Change

```mermaid
flowchart TD
    A["Source on controller or Jinja2 template"] --> B["Prepare new file content"]
    B --> C{"Is validate set?"}
    C -->|Yes| D["Run validator on temporary file"]
    D --> E{"Validator succeeded?"}
    E -->|No| X["Stop: do not replace destination content"]
    E -->|Yes| F["Evaluate whether content and metadata changed?"]
    C -->|No| F
    F -->|No| N["Keep current content untouched"]
    F -->|Yes| G{"Backup enabled and old file exists?"}
    G -->|Yes| H["Save old file with timestamp"]
    G -->|No| I["Proceed per policy"]
    H --> J["Replace file, preferring atomic"]
    I --> J
    J --> K["Report changed and notify handler if configured"]
    K --> L["Verify service operation"]
```

This diagram illustrates the logical flow; individual modules and filesystems implement internal steps differently. **Backup**, **validation**, **atomic replacement**, and **diff** are distinct mechanisms and cannot substitute for one another.

| Mechanism | Protects Against | Does Not Guarantee |
| --- | --- | --- |
| `backup: true` | Losing access to the previous file version after overwriting | Automatic recovery or survival if the disk itself fails |
| Atomic replacement | A process reading a path seeing a partially written file | Cross-file transactions or absolute durability on power loss |
| `validate` | Moving content that **fails checks** into the destination path | Schema, logic, or full app health beyond what the validator checks |
| `--check` | Predicting changes on supporting tasks | Runtime errors or effects from modules lacking check mode |
| `diff: false` | Content diffs of a specific task appearing in diff output | Zero secret leakage through all other channels |
| `no_log: true` | Sensitive output in ordinary task results/logs | Child processes, other debug tasks, plugins, or external logs |

## 3. Choosing the Right File Management Module

Two most commonly used modules:

- **`ansible.builtin.copy`**: copies `src` from the controller (default) or writes `content`. Best for static files; if content relies on complex Jinja2 variables, module documentation recommends `template`.
- **`ansible.builtin.template`**: renders a `.j2` file on the control node using variables from inventory, play, roles, and facts, delivering output to `dest` on the managed node.

Partial-file editing modules such as `lineinfile`, `blockinfile`, and `replace` also support backups, validation, and unsafe writes, though you must read **each module's documentation** before applying them.

Example non-sensitive configuration:

```yaml
- name: Deploy application configuration
  ansible.builtin.template:
    src: templates/app.conf.j2
    dest: /etc/myapp/app.conf
    owner: root
    group: root
    mode: '0644'
    backup: true
    unsafe_writes: false
  become: true
```

Here `src` is a source on the controller, `dest` is a path on the managed node, `backup` and `unsafe_writes` are **module parameters**, and `become` is a **task keyword**. Create the destination directory and ensure permissions beforehand, e.g., using `ansible.builtin.file` in an appropriate role.

**Unix modes should be quoted**, such as `'0644'` or `'0600'`, preventing YAML from parsing them as unexpected numbers. Permissions on new files should be declared explicitly rather than relying on `umask`.

## 4. Controlling Backups with `backup`

`copy` and `template` accept:

```yaml
backup: true
```

When the destination **already exists** and content needs replacement, Ansible can preserve the old version **on the managed node** with a timestamped name. Depending on module and scenario, the returned result includes `backup_file` holding that path. For `copy`/`template`, the default value of `backup` is **`false`**.

```yaml
- name: Keep old version before replacing non-secret file
  ansible.builtin.copy:
    src: files/myapp.conf
    dest: /etc/myapp/myapp.conf
    mode: '0644'
    backup: true
  become: true
  register: copy_result

- name: Report backup filename if created
  ansible.builtin.debug:
    msg: "Backup: {{ copy_result.backup_file | default('none') }}"
```

Illustrative name:

```text
/etc/myapp/myapp.conf.2026-12-01@10:00:00~
```

Do not assume timestamps will always follow this exact format; read the **actual** path from module output or your storage system.

### 4.1. Scenarios With and Without Backups

| Scenario | Actual Change | Old File Available to Back Up? |
| --- | --- | --- |
| Destination file does not exist | Creates new file | **No**; `backup_file` is normally absent |
| File exists with different content | Replaces file | Can create backup when `backup: true` |
| File already matches content and metadata | No change needed | Normally creates no new backup |
| Running with `--check` | Simulates only on supporting modules | Creates no real backup on managed node |
| `backup: false` | Replaces file without module backup | Creates no timestamped copy via this mechanism |

Backups are **not automatic rollback**. If the new file has valid syntax yet the app fails to start after reload, Ansible does not automatically pick a backup to revert to. You still need service health checks and an explicit recovery procedure.

### 4.2. Backups Can Be Plaintext Copies Containing Old Secrets

If a source file contains passwords or tokens, the **previous** file likely held sensitive data too. Enabling `backup: true` across multiple password rotations can leave **multiple versions of secrets** sitting on the managed node.

Considerations:

- For **ordinary files**, `backup: true` is helpful when combined with standardized retention, permissions, and lookup rules.
- For **secret files**, consider `backup: false` and rely on a secrets manager, encrypted backups, and controlled rollback; if host-side backups are mandatory, secure them and schedule cleanup.
- Inspect owner, group, mode, ACLs, and permissions **of the actual backup file**; do not assume automatic backups inherit identical security policy as the active file.
- Never store backups inside repositories, public CI artifacts, or unprivileged snapshots; restrict operational read access.
- Snapshots on the same disk can be lost simultaneously if the host fails. Critical infrastructure still needs independent backups.

**Distinction:** Git versions **source files and templates**, not all historical runtime data on hosts. Timestamped backups help recover the active pre-change file on a host, complementing—not replacing—Git review or centralized backups.

## 5. Atomic Replacement Reduces Half-Written File Reads

Writing a config file directly over its final path can expose a partially written file to reading processes: the start reflects new data while the end is not yet written. On supporting filesystems, Ansible prepares the new content first and then **replaces the destination path via an atomic operation** to minimize that intermediate window.

Example:

```yaml
- name: Replace config using default safe mechanism
  ansible.builtin.template:
    src: templates/service.conf.j2
    dest: /etc/myapp/service.conf
    owner: root
    group: root
    mode: '0644'
    unsafe_writes: false
  become: true
```

`unsafe_writes: false` is the default for `copy` and `template`. On filesystems supporting atomic replacement, a process opening the destination path sees either the **old version or the new version**, rather than a partially written file.

### 5.1. Atomic Does Not Mean a Complete Transaction

Atomically replacing one file does **not** mean:

1. Multiple files in the same role change simultaneously. Briefly, an application could read one new file and one old file.
2. A process holding an open file descriptor to the old inode automatically sees new content; it may need a reload or reopen.
3. Data is durably synced against every power/disk failure; durability depends on filesystem and system settings.
4. The config is logically valid or the service works; validation, reload/restart, and health checks are still required.
5. Concurrent jobs targeting the same file are coordinated; scheduling/locking is still needed to avoid overlapping deployments.
6. Backups are no longer necessary; atomic replacement does not provide rollback.

## 6. `unsafe_writes`: Only Permits Fallback, Never Forces Direct Writes

Certain Docker bind mounts, container volumes, or specialized filesystems disallow the atomic replacement operation Ansible attempts. When hitting this issue, modules provide:

```yaml
unsafe_writes: true
```

Per official documentation, this parameter **allows Ansible to fall back to unsafe writes when atomic replacement fails**; it **does not force Ansible to always write unsafely**.

| Value | Meaning | Trade-off |
| --- | --- | --- |
| `unsafe_writes: false` | Keeps default safe mechanism; may fail if atomic replacement is impossible | Minimizes race conditions, yet unsupported on some mounts |
| `unsafe_writes: true` | Permits unsafe fallback when atomic replacement fails | Can introduce **race conditions**, half-written reads, or data corruption |

**Never enable `unsafe_writes: true` reflexively on task errors.** Inspect paths/mounts, permissions, container boundaries, filesystems, and whether you can manage the parent directory rather than a bind-mounted file. If fallback is unavoidable, scope it strictly to the specific task, test on a production-like environment, and keep a recovery plan.

### Situation-Based Decision Example

A service reads `/etc/myapp/config.yml` from a single bind-mounted file. Updating via rename can fail because the file path itself is a mount point. Setting `unsafe_writes: true` may let updates proceed, yet the service could read a half-written file. A better pattern, if architecture allows, is managing files inside an atomic-capable directory and updating config/pointers through the orchestrator.

## 7. `validate`: Checking Temporary Files Before Overwriting

`copy` and `template` support `validate`: a command run **on the managed node**, receiving the path to the prepared **temporary file**. If the validator fails, Ansible refuses to move invalid content to the destination.

```yaml
- name: Validate JSON before replacing
  ansible.builtin.template:
    src: templates/app.json.j2
    dest: /etc/myapp/app.json
    owner: root
    group: root
    mode: '0640'
    backup: true
    unsafe_writes: false
    validate: '/usr/bin/python3 -m json.tool %s'
  become: true
```

Here `%s` is the mandatory placeholder for the **temporary file path**; Ansible substitutes it before invoking the validator. The target host must have `/usr/bin/python3` with the standard `json.tool` module. If the interpreter lives elsewhere, adjust the command to match the actual environment.

**Limitations to remember:**

- `validate` passes arguments safely **without invoking a shell**; shell pipes, redirections, and wildcard expansions do not behave like Bash commands.
- `python3 -m json.tool` checks only **JSON syntax**, without knowing required fields, app version support, or service health.
- A validator that mutates state or prints secrets to logs is inappropriate; use a **read-only** checker with reliable exit codes.
- Syntactically valid files can still fail at runtime once installed. Pair with application testing and post-reload health checks.
- `validate` cannot fix filesystems lacking atomic replacement and does not replace backup policies.

Another classic example is running `visudo` with `%s` to validate syntax before replacing sudoers files. Never test directly against sensitive system files in production without an emergency access recovery path.

## 8. Distinguishing `--check`, `--diff`, and `diff: false`

Three options commonly used when reviewing playbooks:

```bash
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --check
ansible-playbook -i inventory.ini site.yml --check --diff
```

| Mechanism | Purpose | Writes Real Changes? |
| --- | --- | --- |
| `--syntax-check` | Parses YAML and playbook structure | Does not execute tasks |
| `--list-hosts` | Shows host patterns and target scope | Does not execute tasks |
| `--check` | Simulates impact on modules **supporting check mode** | Normally no for simulated tasks; not all modules support it |
| `--diff` | Displays content/metadata differences for diff-supporting modules | **Potentially yes**: without `--check`, the playbook still executes for real |
| `--check --diff` | Simulates and prints predicted differences | Does not overwrite on tasks genuinely supporting check mode |
| `diff: false` | Disables diff for a **specific task** | Does not govern whether the task executes for real |

**Dangerous mistake:** `ansible-playbook site.yml --diff` is **not a dry run**. Operators may assume they are only previewing, yet that command can deploy files for real. To simulate, you must include `--check` where modules support it.

Ansible docs confirm `copy` and `template` support check mode and diff mode. However, playbooks often include other tasks like `command` or custom tools that do not simulate fully. Passing `--check` **never replaces** staging, validation, and post-rollout health checks.

### 8.1. Diffs Can Expose Both Old and New Values

Suppose a configuration file holds a database credential. An illustrative diff:

```diff
--- before
+++ after
-db_password=example_old_password
+db_password=example_new_password
```

Both strings here are **fake data**. With real credentials, that diff can end up in:

- Shared terminal screens or scrollback logs.
- CI/CD job logs, AWX/automation controller events, or log aggregators.
- Long-lived artifacts, error alerts, or incident-investigation screenshots.
- Monitoring tools with access to job output even when lacking permission to read files on managed nodes.

Ansible Vault protects **secrets stored in repositories/sources**. Once templates are rendered and written to hosts, content is plaintext; a diff tool unaware of security policies can still print it.

### 8.2. Disabling Diff for Sensitive Tasks

Place `diff: false` **at the same indentation level as the module name**, not nested inside `ansible.builtin.template:`:

```yaml
- name: Deploy secret config without printing diff
  ansible.builtin.template:
    src: templates/secret.json.j2
    dest: /etc/myapp/secret.json
    owner: root
    group: root
    mode: '0600'
    backup: false
    unsafe_writes: false
    validate: '/usr/bin/python3 -m json.tool %s'
  become: true
  diff: false
  no_log: true
```

In this task:

- `diff: false` is a **task keyword**, suppressing diff for the task even if the playbook runs with `--diff`.
- `no_log: true` is a **task keyword** curbing ordinary task output/logging.
- `backup: false` is a **module parameter**: prevents saving extra plaintext timestamped backups via module logic.
- `mode: '0600'` restricts file permissions on Unix; also verify ownership, ACLs, and directory permissions.
- `validate` blocks invalid JSON syntax, while the validator itself must avoid printing sensitive data.

**`no_log: true` does not guarantee every channel is masked.** Per logging documentation, debugging, subprocesses, and other log streams require separate controls. Never `debug` password variables in other tasks, put tokens in task names, print registered results holding secrets, or publish sensitive artifacts.

### 8.3. `diff: false` vs. `backup: false`

| Directive / Keyword | Controls | Does **Not** Protect Against |
| --- | --- | --- |
| `diff: false` | Comparison content in task diff output | Disk copies and sensitive output from other sources |
| `no_log: true` | Task details printed/logged by standard Ansible | External process logs and plaintext files on destination |
| `backup: false` | Timestamped backups created by the module | Diffs or automated snapshots by other systems |
| `mode: '0600'` | Unix-mode access permissions on destination file | Exposure via logs, privileged users, or off-host backups |
| Ansible Vault | Encrypted data in files/sources per Vault usage | Post-render plaintext diffs or task logs |

You may need **all** of these layers together with CI access controls, retention policies, secrets managers, masking, and filesystem permissions.

## 9. Choosing Backup and Diff Policies by Data Classification

| File Type | Ansible Backup | Diff in Output | Additional Policy |
| --- | --- | --- | --- |
| Ordinary config, no secrets | `backup: true` if quick recovery needed | Allowed in controlled environments | Manage owner/mode, validation, and retention |
| Config containing tokens/passwords/keys | Consider `backup: false` or encrypted backup per policy | `diff: false`, typically `no_log: true` | Vault/secrets manager, `0600` mode, no variable debugging |
| Internal config without credentials yet sensitive IPs/hosts | Depends on impact | May need `diff: false` | Restrict job log viewers |
| Config requiring mandatory rollback | **Verified** backup and restore instructions | Depends on content | Test restoration, health checks, and change records |
| Public, easily regenerated file | Often no per-run backup needed | Diff allowed | Still require validation and proper permissions |

These are technical recommendations, not universal rules. When your organization mandates specific retention/recovery policies, follow them and also audit **backups created by underlying platforms**.

## 10. Hands-On Lab on `localhost`

This lab requires no SSH or remote server, creating only a **secret-free** JSON file at `/tmp/ansible-file-safety-lab.json` on a POSIX control node. Goals: observe when files change, when backups appear, how validators work, and what diff prints.

### 10.1. Create the Playbook

Save `file-safety-lab.yml`:

```yaml
---
- name: Practice copy with backup and JSON validation
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Ensure valid lab JSON file
      ansible.builtin.copy:
        dest: /tmp/ansible-file-safety-lab.json
        content: |
          {
            "app": "demo",
            "version": 1,
            "enabled": true
          }
        mode: '0600'
        backup: true
        unsafe_writes: false
        validate: '/usr/bin/python3 -m json.tool %s'
      register: file_update

    - name: Inspect state and backup path if any
      ansible.builtin.debug:
        msg:
          - "changed={{ file_update.changed }}"
          - "backup={{ file_update.backup_file | default('none yet') }}"
```

**Prerequisites:** Ansible and `/usr/bin/python3` with standard `json.tool`. If `python3` is at a different path, update `validate` before running. Never use `/tmp` for real secrets.

### 10.2. Check and First Run

```bash
ansible --version
ansible-playbook -i 'localhost,' file-safety-lab.yml --syntax-check
ansible-playbook -i 'localhost,' file-safety-lab.yml --list-hosts
ansible-playbook -i 'localhost,' file-safety-lab.yml --check --diff
ansible-playbook -i 'localhost,' file-safety-lab.yml
```

With the file initially absent, the real run creates JSON version `1` and reports `changed: true`. `backup: true` **cannot create a prior copy** if no file existed yet, so `backup_file` is normally absent.

Note: whichever Python interpreter runs Ansible does not determine whether `/usr/bin/python3` exists for validation. The validator **uses the explicit path** configured on the execution host.

### 10.3. Second Run When Content Already Matches

```bash
ansible-playbook -i 'localhost,' file-safety-lab.yml
```

When content and metadata are unchanged, `copy` normally reports `changed: false`. That is the module's idempotence. There is no reason to create another timestamped backup merely because the playbook ran again.

### 10.4. Make a Valid Change and Observe Backup

Inside `content`, change only:

```json
"version": 1
```

to:

```json
"version": 2
```

Check and deploy:

```bash
ansible-playbook -i 'localhost,' file-safety-lab.yml --check --diff
ansible-playbook -i 'localhost,' file-safety-lab.yml
```

Expected outcome: Ansible predicts a change, then writes the new version and creates a timestamped backup of version `1`. At this point `file_update.backup_file` should hold the backup path. If no copy appears, check module output, file state, filesystem permissions, and the real environment instead of guessing filenames.

**Use `--diff` in this lab only because the JSON is dummy non-secret data.** When replacing with production files holding sensitive data, disable diff at the task level.

### 10.5. Intentionally Break JSON and Check Validation

Change `content` to:

```json
{
  "app": "demo"
  "version": 3
}
```

`python3 -m json.tool` will reject the JSON missing a comma. Run the playbook on the lab file:

```bash
ansible-playbook -i 'localhost,' file-safety-lab.yml
```

The task will fail validation; the invalid JSON **is not installed at `dest`**. Verify the destination file still holds valid version `2` (if you completed step 10.4). Then fix the JSON again.

**Never test broken files like this against real system configs.** `validate` exists to prevent deploying broken files, not to test breaking production configs.

## 11. Using `template` with Jinja2 Variables

Literal `copy.content` suits labs. Real configurations vary by host/environment and therefore need `template`.

Example **`templates/service.json.j2`**:

```jinja2
{
  "name": {{ app_name | to_json }},
  "port": {{ app_port | int }},
  "enabled": {{ app_enabled | bool | to_json }}
}
```

`to_json` escapes strings properly per JSON rules instead of manual quoting. Variables must be **type- and range-checked** beforehand; `int` or `bool` does not replace input validation.

A deployment task for a **non-secret** config:

```yaml
- name: Write valid JSON configuration
  ansible.builtin.template:
    src: templates/service.json.j2
    dest: /etc/myapp/service.json
    owner: root
    group: root
    mode: '0644'
    backup: true
    unsafe_writes: false
    validate: '/usr/bin/python3 -m json.tool %s'
  become: true
  notify: Reload myapp
```

If content includes secrets, redesign: pull secrets via Vault/secrets manager, enforce tight modes, set `backup: false` until encrypted secret backups exist, and set `diff: false` and `no_log: true` **at the module indentation level**.

### 11.1. Handlers, Service Checks, and Batched Rollouts

A file task reporting `changed: true` can notify a handler; editing a file does not automatically make the application reload it.

```yaml
---
- name: Deploy configuration in batches
  hosts: app_servers
  become: true
  serial: 2

  tasks:
    - name: Write JSON if changed
      ansible.builtin.template:
        src: templates/service.json.j2
        dest: /etc/myapp/service.json
        owner: root
        group: root
        mode: '0644'
        backup: true
        validate: '/usr/bin/python3 -m json.tool %s'
        unsafe_writes: false
      notify: Reload myapp

  handlers:
    - name: Reload myapp
      ansible.builtin.service:
        name: myapp
        state: reloaded
```

`handlers:` sits at the **play level**, not inside a task. This example assumes inventory defines `app_servers`, service `myapp` exists, the target directory exists, and the application supports reload.

`serial: 2` caps each batch at two hosts; it **does not create an atomic transaction across two hosts**. Real deployments need post-reload health checks and failure halts if the service misbehaves. Never assume a validated file means the service will run smoothly.

Before a rollout batch:

```bash
ansible-playbook -i inventory.ini rollout.yml --syntax-check
ansible-playbook -i inventory.ini rollout.yml --list-hosts
ansible-playbook -i inventory.ini rollout.yml --check --limit app01
```

Add `--diff` only after confirming no tasks can expose sensitive content. For multi-file coupled configs, design proper staging/validation and reload ordering.

## 12. Recovering Files When a Deployment Fails

A successful backup does not mean Ansible automatically selects it and rolls back when an application fails. Minimum recovery procedure:

1. **Halt the rollout** before affecting more hosts. Identify host aliases, target addresses, and already-modified scope.
2. Check `backup_file` and secure logs to pick **the right backup on the right host from the right deployment**.
3. Check the old file with an appropriate validator; verify owner, group, mode, ACLs, and secret validity.
4. Restore via an approved task or backup platform; **never guess** backup timestamps.
5. Reload/restart the service per documentation, verify health/metrics, and decide whether to proceed with remaining batches.
6. Record findings and fix the root cause behind the failed configuration.

Illustrative restore task **for reference only**, used after replacing `VERIFIED_BACKUP` with the real path:

```yaml
- name: Restore JSON from backup on managed node
  ansible.builtin.copy:
    src: /etc/myapp/service.json.VERIFIED_BACKUP
    dest: /etc/myapp/service.json
    remote_src: true
    mode: preserve
    validate: '/usr/bin/python3 -m json.tool %s'
  become: true
```

`remote_src: true` instructs `copy` to read `src` **on the managed node** rather than the controller. `mode: preserve` fits remote-source copies under module rules; **verify destination mode/owner after restoration**, because backup permissions may not match desired production permissions.

When a secret file has been exposed or rotated, restoring an old secret may be **forbidden**. Follow incident response playbooks and issue new secrets instead of blindly reverting.

## 13. Pre-Deployment Checklist

- [ ] Inventory, `hosts`, and `--limit` verified with `--list-hosts`; no out-of-scope managed nodes included.
- [ ] `copy.src`/`template.src`, Jinja2 variables, Vault, and role/collection versions reviewed and controlled.
- [ ] File `owner`, `group`, and `mode` explicitly defined; least-privilege modes and ACLs applied for secret files.
- [ ] Decided whether `backup: true` is needed, with retention and backup-file access policies defined.
- [ ] `unsafe_writes` kept `false` unless an approved risk-assessed exception applies.
- [ ] `validate` runs a read-only command with `%s`, reliable exit codes, and proper format checks.
- [ ] `diff: false`/`no_log: true` placed at the proper **task** level for sensitive configs.
- [ ] No secrets printed in task names, debug output, callbacks, logs, or CI artifacts; backup files controlled too.
- [ ] Ran `--syntax-check`, `--list-hosts`, and `--check`; enabled `--diff` only when output viewers are authorized.
- [ ] Handlers, post-change service checks, batched rollout, and verified rollback plan ready.

## 14. Exercises with Answers

### Exercise 1. When Does `backup_file` Exist?

**Scenario:** a playbook sets `backup: true`; on the first run creating the file there is no `backup_file`, and on a second run with unchanged content there is none either.

**Answer:** normal behavior. On the first run **there was no prior file**, and on the second run **no change required replacement**. `backup_file` is returned only when the module actually creates a backup under supported conditions; use `default(...)` or `is defined` when referencing it.

### Exercise 2. Is `--diff` a Preview Mode?

**Answer:** no. Running a playbook with `--diff` alone can still **modify files for real**. For simulation-supporting modules, only `--check --diff` predicts changes while printing diffs. Never use diff on secret-bearing files unless output is suppressed.

### Exercise 3. If Vault Is Used, Can Diff Be Enabled for Password Files?

**Answer:** Vault protects data **at rest**, not rendered values at runtime. Use `diff: false` and `no_log: true` on the task, and restrict outputs, plaintext backups, artifacts, and file permissions.

### Exercise 4. Does `unsafe_writes: true` Mean Always Write Unsafely?

**Answer:** no. It **permits fallback** when atomic replacement fails. Risks include race conditions and applications reading half-written configs. Use only when mounts/architecture cannot be changed and approval is granted.

### Exercise 5. Syntactically Valid JSON Yet Service Fails

**Answer:** `validate` using `json.tool` checks only JSON syntax, not application schemas or dependencies. Validate content contracts, run real config checks, and verify post-reload health.

### Exercise 6. Identify Keyword Levels

```yaml
- name: Write secret
  ansible.builtin.template:
    src: templates/secret.j2
    dest: /etc/myapp/secret.conf
    backup: false
    unsafe_writes: false
  diff: false
  no_log: true
```

**Answer:** `src`, `dest`, `backup`, and `unsafe_writes` belong to the **`template` module** parameter mapping; `diff` and `no_log` are **task keywords** aligned with the module name. `name` describes the task.

### Exercise 7. Why Limit `backup: true` for Secrets?

**Answer:** every rotation can leave **old secrets** in timestamped files on the managed node. If anyone can read backups with looser permissions than the active file, security policy is broken. Require encrypted backups, retention limits, strict access controls, and rotation/revocation workflows.

### Self-Check

- [ ] I know backups live on managed nodes, not automatically in Git or downloaded to the controller.
- [ ] I understand atomic replacement does not synchronize multiple files or multiple hosts simultaneously.
- [ ] I know `unsafe_writes: true` only allows fallback and carries risks.
- [ ] I can configure `validate` with `%s` and distinguish validation from health checks.
- [ ] I understand `--diff` alone still applies real changes.
- [ ] I suppress diff on secrets and govern backup/retention by data classification.
- [ ] I have a rollout, monitoring, and recovery plan for faulty configurations.

## 15. Official References

1. [`ansible.builtin.copy` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/copy_module.html): `backup`, `mode`, `unsafe_writes`, `validate`, `remote_src`, `backup_file`, check/diff mode.
2. [`ansible.builtin.template` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/template_module.html): template rendering, backup, atomic fallback, validation, and diff.
3. [Ansible — Validating tasks: check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): `--check`, `--diff`, and `diff: false`.
4. [Ansible — Logging Ansible output](https://docs.ansible.com/projects/ansible/latest/reference_appendices/logging.html): `no_log`, output management, and limits of secret masking.
5. [Ansible — Playbook Keywords](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html): distinguishing task keywords `diff`, `no_log`, `notify` from module parameters.
6. [`ansible.builtin.lineinfile` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/lineinfile_module.html): backup, validation, and single-line edits.
7. [`ansible.builtin.blockinfile` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/blockinfile_module.html): managing marked configuration blocks and backups.
8. [Ansible — Encrypting content with Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault_encrypting_content.html): protecting sensitive source data.
9. [Ansible — Handlers](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html): notifying reload/restart only on state changes.
10. [Ansible — Strategies and rolling updates](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html): `serial`, multi-host rollouts.

**Takeaway:** `backup` preserves pre-change copies when paired with proper retention; atomic replacement curbs partial-write reads; `validate` enforces user-defined content checks; `diff: false` and `no_log: true` reduce output exposure. For production configs, these four controls must pair with permissions, Vault/secrets management, health checks, and controlled rollback.
