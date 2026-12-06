# Validating Configuration Syntax with validate Before Replacement

## Lesson Objectives

Ansible is often used to deploy configuration files onto tens or hundreds of Linux machines: Nginx, SSH, sudoers, internal applications, or background services. The `ansible.builtin.template` module builds content from variables and Jinja2 templates; `ansible.builtin.copy` transfers content or files to target hosts. Yet producing a file with **valid YAML/Jinja2 syntax** does not guarantee the configuration will be **accepted by the target service**.

A small mistake like a missing brace, malformed JSON, or an invalid directive can prevent a service from restarting. The **`validate`** parameter runs a check command against a **temporary configuration file on the managed node** before Ansible overwrites the active file. Only if the check command exits with a success code does the module proceed to move the file into place according to its mechanism.

This lesson is part of the **Files and Templates** chapter on infrastructure configuration automation with Ansible. After this lesson, you will be able to:

- Explain the sequence render/copy → create temporary file → run `validate` → replace destination file, and distinguish `validate` from `--check`, `--diff`, and `backup`.
- Use `validate: "check_command %s"` with `ansible.builtin.template` or `ansible.builtin.copy`.
- Pick appropriate validation tools: `python3 -m json.tool` for JSON, `visudo -cf` for sudoers, `nginx -t -c` for Nginx configs under suitable conditions.
- Practice with both a valid configuration and an invalid one, confirming the invalid case **does not replace** the active file.
- Design safer workflows when modifying configs across many hosts, with proper permissions, backups, and handlers triggered only after successful changes.

## 1. Why Validate Configuration Before Replacing?

Suppose an operations team deploys a JSON configuration for an application. The current file is valid:

```json
{
  "service": "order-api",
  "port": 8080,
  "enabled": true
}
```

An accidental edit produces JSON missing a closing brace:

```json
{
  "service": "order-api",
  "port": 9090,
  "enabled": true
```

If the broken file overwrites the active config and the system restarts the service, the application may refuse to start. Successfully rendering Jinja2 in a playbook only proves template expressions were evaluated; it **does not mean the application configuration is valid**.

With `validate`, the intended sequence is:

```text
Control node                             Managed node
------------                             ------------
Read inventory, vars
      |
Render Jinja2 template (template)
or prepare content (copy)
      |
      +------ transfer data --------------> Module temporary file
                                          |
                                          | run validator
                                          | e.g. python3 -m json.tool <temp_file>
                                          v
                                     Exit code?
                                      /      \
                                 non-zero     0
                                    /          \
                            FAIL, keep old    Continue updating
                            destination       destination if needed
                                                  |
                                                  v
                                         notify handler if changed
```

This is a **pre-replacement safeguard**. It does not automatically guarantee the application runs properly after reload, does not catch every business logic error, and is not a complete rollback mechanism.

### Distinguishing Layers of Verification

| Verification Layer | Tool / Example | What It Proves |
| --- | --- | --- |
| Playbook syntax | `ansible-playbook --syntax-check` | Playbook structure and parts Ansible parses at that stage |
| Input variables | `ansible.builtin.assert` | Port, environment, or input values satisfy defined constraints |
| Configuration content ready to write | `validate` with format/service checker | Temporary candidate passes validator within the command's scope |
| Change preview | `ansible-playbook --check --diff` | Predicted impact/differences where supported by modules |
| Post-change verification | Handlers, smoke tests, health checks | Service actually reloads/runs and responds as required at check time |

These layers **complement** each other. For example, an Nginx config can pass `nginx -t` yet still fail upstream requests after loading; separate HTTP/health checks remain necessary.

## 2. Syntax and Execution Conditions for validate

The `validate` parameter is supported by file-modifying modules such as `ansible.builtin.template` and `ansible.builtin.copy`. Its value is a **check command** containing the required `%s` placeholder.

Example:

```yaml
- name: Write JSON file with syntax validation
  ansible.builtin.copy:
    content: '{"enabled": true, "port": 8080}'
    dest: /etc/example/app.json
    owner: root
    group: root
    mode: "0644"
    validate: "python3 -m json.tool %s"
  become: true
```

Meaning of each component:

- `content`: new file content; use `template` instead of `copy.content` when complex Jinja2 rendering is needed.
- `dest`: **final** configuration path on the managed node.
- `owner`, `group`, `mode`: ownership and file permissions to specify explicitly.
- `validate`: command executed by the module **on the managed node** with `%s` replaced by the temporary file path.
- `become: true`: executes the task with authorized privileges to write protected files such as `/etc/example/app.json`.

**Important rules:**

1. `%s` must appear in the command. The module substitutes it with the temporary file path created by Ansible, **not** `dest`.
2. The validator must exist on the **machine executing the task**. Over SSH to Linux, that is the Linux managed node; with `connection: local`, it is the controller. Installing the validator on the controller will not help if the task runs over SSH on remote hosts.
3. The validator must return **exit code 0 on acceptance** and non-zero on rejection. Printing "OK" while exiting 0 even on errors means `validate` cannot protect the file.
4. The `validate` command is invoked safely **without passing through a standard shell**. Shell syntax such as `|`, `>`, `&&`, or environment variable expansion is not processed like a Bash command. If multiple steps are needed, deploy a **dedicated, trusted validation script** and invoke that script with `%s`.
5. If the validator returns an error code, the module fails and **does not replace the destination with the new content** in that task. This does not automatically undo earlier tasks that already succeeded.

You do not need to manually create or delete the temporary file. The module manages the temporary file's lifecycle within its execution flow.

## 3. Template Example: Validating sudoers with visudo

A classic case is `sudoers` policy. A syntax error can break privilege escalation for operations accounts; therefore, avoid writing the file directly without validation.

On Linux systems supporting `sudo` and `visudo`, you can manage **a separate drop-in file** rather than overwriting `/etc/sudoers`. Because this modifies sensitive privileges, apply it only in lab/staging with administrator-approved sudoers policy and an emergency recovery path.

Sample project layout:

```text
ansible-project/
  inventory.ini
  sudo-policy.yml
  templates/
    app-deploy.sudoers.j2
```

Contents of `templates/app-deploy.sudoers.j2`:

```jinja2
# Managed by Ansible. Do not edit manually.
{{ deploy_user }} ALL=(root) NOPASSWD: /usr/bin/systemctl restart {{ app_unit }}
```

Contents of `sudo-policy.yml`:

```yaml
---
- name: Deploy sudoers drop-in with syntax validation
  hosts: linux_lab
  gather_facts: false
  become: true

  vars:
    deploy_user: deploy
    app_unit: order-api.service

  tasks:
    - name: Constrain inputs before building policy
      ansible.builtin.assert:
        that:
          - deploy_user is match('^[a-z_][a-z0-9_-]*$')
          - app_unit is match('^[a-zA-Z0-9_.@-]+\.service$')

    - name: Update sudo privileges per approved configuration
      ansible.builtin.template:
        src: templates/app-deploy.sudoers.j2
        dest: /etc/sudoers.d/app-deploy
        owner: root
        group: root
        mode: "0440"
        backup: true
        validate: "/usr/sbin/visudo -cf %s"
```

Analysis:

- `template` renders content from `deploy_user` and `app_unit` on the controller, then transfers the temporary copy to the target host.
- `visudo -cf %s` instructs `visudo` to check the syntax of the **temporary file** before replacing `/etc/sudoers.d/app-deploy`.
- `mode: "0440"` restricts policy file permissions; `/etc/sudoers.d` must exist and be properly included by the main sudoers file.
- `backup: true` preserves a copy of the old destination file on change per module behavior. Backups do not equate to automatic recovery.
- `assert` checks input format; it neither replaces real `visudo` syntax checking nor proves the policy grants the intended permissions.

Before deploying, ensure `/usr/sbin/visudo` exists on target hosts. Actual paths can differ across distributions; verify with administrative tools on the corresponding host. Ensure the sudo daemon can read fragments and keep a **backup administrative access path** available.

Run checks in an authorized environment:

```bash
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini sudo-policy.yml --syntax-check
ansible-playbook -i inventory.ini sudo-policy.yml --list-hosts
ansible-playbook -i inventory.ini sudo-policy.yml --check --diff --limit lab01
```

`--check --diff` previews expected differences yet **does not replace running and verifying the validator in reality**, especially when modules or host paths behave differently in check mode. Only expand scope after applying for real on a test host and verifying sudo permissions with an administrator.

**Limitation to understand:** validating a drop-in with `visudo -cf %s` checks the candidate's syntax, not whether the final merged sudoers policy across all files grants the intended privileges without conflicting lines or whether a specific service unit exists. Verify for real using `visudo -c` against the main configuration, perform controlled permission checks (e.g., `sudo -l` for an authorized user), and conduct security review.

## 4. Nginx Configuration Example: Validate Before Reloading

For Nginx, the standard tool is `nginx -t`. When replacing the **main configuration file**, you can instruct Nginx to check the candidate via `-c`:

```yaml
---
- name: Manage main Nginx configuration
  hosts: web
  become: true
  gather_facts: false

  tasks:
    - name: Validate temporary config before writing nginx.conf
      ansible.builtin.template:
        src: templates/nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        owner: root
        group: root
        mode: "0644"
        backup: true
        validate: "/usr/sbin/nginx -t -c %s"
      notify: Reload nginx

  handlers:
    - name: Reload nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

**Sequence to observe:**

1. `template` renders the new file and transfers a temporary copy to the web host.
2. `nginx -t -c %s` parses the candidate. If the validator exits with an error, the task does not replace the destination file and **emits no new notification from the failed task**.
3. If validation succeeds and the new content differs from the current state, the module updates the file and marks the task `changed`.
4. A `changed` task with `notify` queues the handler; Ansible runs the handler at the appropriate flush point (typically end of play), unless configured otherwise.
5. After reload, verify service health, routes, and backend applications.

**Warning about `nginx -t -c %s`:** Nginx's validator may read additional `include` files, certificates, log paths, or configurations resolved relative to prefix/working directory. When an application spans multiple linked fragments, checking one temporary file alone **does not necessarily represent the final integrated configuration**. Moreover, `nginx -t` may require specific path/system permissions, so test the validator in the actual environment before rollout.

For a fragment under `/etc/nginx/conf.d/`, validating only the isolated file syntax without loading the full configuration tree can miss cross-file errors. A practical pattern is staging the full configuration in a suitable temporary tree for testing, or using a multi-file rollout with a final check step and explicit rollback. Never assume `validate: "nginx -t"` knows the temporary file path automatically: it requires a command **explicitly using `%s`** per module rules.

## 5. Self-Contained Lab: Validating JSON on Localhost

This section requires no remote Linux host and changes no real service configurations. You need Ansible and Python 3 on the machine running `ansible-playbook`. We will prove that a valid file is written to the destination while malformed JSON is rejected and the prior valid file remains intact.

Illustrative directory:

```text
validate-lab/
  validate-json.yml
  lab-output/           # created automatically by playbook
    app.json            # created automatically by playbook
```

Save the following playbook as `validate-json.yml`:

```yaml
---
- name: Practice validating a JSON file before replacement
  hosts: localhost
  connection: ansible.builtin.local
  gather_facts: false

  vars:
    ansible_python_interpreter: "{{ ansible_playbook_python }}"
    lab_dir: "{{ playbook_dir }}/lab-output"
    config_file: "{{ lab_dir }}/app.json"

  tasks:
    - name: Prepare test directory
      ansible.builtin.file:
        path: "{{ lab_dir }}"
        state: directory
        mode: "0700"

    - name: Create valid JSON content with validation
      ansible.builtin.copy:
        dest: "{{ config_file }}"
        content: '{"service":"order-api","port":8080,"enabled":true}'
        mode: "0600"
        validate: "python3 -m json.tool %s"

    - name: Attempt replacement with invalid JSON, expected to be rejected
      ansible.builtin.copy:
        dest: "{{ config_file }}"
        content: '{"service":"order-api","port":9090,'
        mode: "0600"
        validate: "python3 -m json.tool %s"
      register: invalid_copy
      ignore_errors: true

    - name: Read destination file content after rejected attempt
      ansible.builtin.slurp:
        src: "{{ config_file }}"
      register: current_file

    - name: Confirm validator rejected broken file and preserved old file
      ansible.builtin.assert:
        that:
          - invalid_copy is failed
          - (current_file.content | b64decode | from_json).port == 8080
          - (current_file.content | b64decode | from_json).enabled
        success_msg: Validate rejected invalid config; old JSON file intact
```

Run:

```bash
ansible-playbook validate-json.yml --syntax-check
ansible-playbook validate-json.yml
```

Expected outcome: the task attempting to write invalid JSON reports **FAILED** because the validator caught the syntax error; because `ignore_errors: true` is used strictly for this test exercise, the playbook continues to the verification steps. The `assert` task passes if the destination file still holds the initial valid config with `port = 8080`.

**Practice notes:**

- The purpose of `ignore_errors: true` is strictly **observing an intentional failure**. Never use it to mask validation failures in production playbooks, as subsequent tasks would continue running without the expected configuration update.
- If Python 3 is installed at a non-standard path, replace `python3` in `validate` with the confirmed path on the execution host; the module does not use `ansible_python_interpreter` to rewrite binary names inside `validate`.
- The `from_json` check will fail if the destination file is not genuinely valid JSON, making it clear whether the protection worked.
- If the file already exists, rerunning the playbook resets it to the initial valid content before testing the invalid payload. Thus this lab is repeatable without manual file edits.
- This exercise runs on localhost. When moving to managed nodes over SSH, the validator and temporary files reside **on the managed node**.

### Reliable Verification Signals

Never judge solely from the final `PLAY RECAP` line. Check:

| Observation | Meaning |
| --- | --- |
| Valid JSON write task shows `ok`/`changed` | Candidate is valid; destination meets expected state |
| Invalid JSON write task shows `FAILED` | Validator returned an error; read the detailed message |
| `slurp` file-read task succeeds | Destination file still exists for inspection |
| `assert` checking `port == 8080` succeeds | Old file was not overwritten by broken content |
| Rerunning yields consistent results | Lab workflow is repeatable |

If the destination file did not exist initially and validation fails, do not expect a new file to be created; preserving destination state means **no new update is applied**. If a file already existed and validation fails, it keeps its pre-task content absent concurrent external changes.

## 6. Template, copy, lineinfile: Which Module to Choose?

| Problem | Module | Data Model and Validation Capability |
| --- | --- | --- |
| Generate an entire file from Jinja2 variables | `ansible.builtin.template` | `src` template on controller, `dest` on managed node, `validate` checks candidate |
| Send a relatively static file or content | `ansible.builtin.copy` | `src` or `content`, `dest`, `validate` before replacement |
| Modify a single line in an existing file | `ansible.builtin.lineinfile` | Can use `validate` to check the **entire candidate content** after editing |
| Replace multiple lines via regexp | `ansible.builtin.replace` | Can use `validate` on the candidate configuration before writing |
| Manage only permissions or file presence | `ansible.builtin.file` | No content to render; does not use `validate` like the modules above |

Whichever module you choose, check documentation for your running `ansible-core` version to confirm parameters and conditions. For structured configs, managing the **whole file with `template`** is usually easier to review than overlapping `regexp` edits. Conversely, files managed by another service may require surgical edits to avoid overwriting that system's content.

Example editing a single line on a lab machine:

```yaml
- name: Adjust log level only if the whole file remains valid
  ansible.builtin.lineinfile:
    path: /etc/example/app.conf
    regexp: '^log_level='
    line: 'log_level=info'
    backup: true
    validate: "/usr/local/bin/check-app-conf %s"
  become: true
```

Here `check-app-conf` is an **application-provided or operations-built validator**, not a built-in Ansible tool. The executable must exist on the target host with a clearly defined exit code and be tested in staging before use. Adding `validate: ...` pointing to a nonexistent program will not make the module magically understand an application's format.

## 7. Where Does validate Run and Under What Privileges?

Distinguish three locations:

1. **Control node:** where Ansible loads inventory, Jinja2 variables, and source templates. With `template`, template rendering occurs on the controller before content is transferred to the host.
2. **Managed node:** where the module stages the temporary file, runs the `validate` command, and performs replacement at `dest`.
3. **Target service:** the actual process reading the destination file after config updates; it may require reload/restart to pick up changes.

```text
Controller              Linux managed node                 Service
    |                          |                                |
template.j2 + vars             |                                |
    +--- render/send --------> temporary candidate             |
                               |                                |
                               +-- validate %s                 |
                               |    ├─ failed --> stop         |
                               |    └─ passed                   |
                               +-- replace dest (if changed)   |
                               |                                |
                               +-- notify/reload (if changed) -->| read config
                                                                | health check
```

With `become: true`, the module and validate command run under the task's escalated context. This matters for `visudo`, Nginx, or files in `/etc`. Yet enabling `become` does not create the validator binary, grant rights outside sudoers, or fix environment issues.

In addition, `validate` executes against a **temporary candidate**, usually at a different path from the real configuration file. If a checker relies on **filename, base directory, relative includes, or permissions of the final file**, results can differ from post-deployment behavior. That is a design constraint to test, not a reason to drop validation.

### Permissions and File Security

- Declare `owner`, `group`, and `mode` explicitly; for files holding credentials, use a tighter mode than `0644`.
- Avoid leaking secrets into validate logs; a validator may print parts of the checked file upon failure.
- Use `no_log: true` on tasks handling secrets where appropriate, and manage source data with Ansible Vault or a secrets manager.
- Never disable permission checks or skip TLS verification just to make a validator pass.
- Avoid `unsafe_writes: true` unless you understand the risks and face genuine filesystem/container constraints; unsafe writes can expose partially written files to other processes.

## 8. Distinguishing validate from Check Mode, Diff Mode, and Backup

A reliable playbook typically combines multiple mechanisms:

| Mechanism | What It Does | What It Does Not Guarantee |
| --- | --- | --- |
| `validate` | Runs a validator command against the temporary file before replacement | App health after reload; correctness outside validator scope |
| `--syntax-check` | Checks playbook structure | Validity of rendered application configs |
| `--check` | Simulates changes where supported by modules | Production-identical execution or running validators in every scenario |
| `--diff` | Displays content changes where supported by modules | Zero secret leakage or zero side effects |
| `backup: true` | Keeps a copy of old file per module behavior | Automatic recovery on failure; infrastructure-wide transactions |
| `notify` + handler | Reloads/restarts upon change events | Application health after reload or absence of other errors |
| Health check | Verifies real post-deployment effect | Coverage of every business case |

Example production snippet with full checks:

```yaml
- name: Update configuration with validation and backup
  ansible.builtin.template:
    src: templates/app.conf.j2
    dest: /etc/example/app.conf
    owner: root
    group: root
    mode: "0640"
    backup: true
    validate: "/usr/local/bin/check-app-conf %s"
  become: true
  notify: Reload example app
```

`/usr/local/bin/check-app-conf` must be provisioned according to system requirements and is not part of default Ansible. When the file is already valid and unchanged, the module can return `ok` without notifying the handler from this task; when content updates cleanly, it returns `changed` and queues the handler.

**Important caveat:** in a multi-task play, a handler may already have been notified by **another task**. Never infer that "if one task fails validation, the handler can never run"; inspect the entire task flow and playbook error/handler behavior.

## 9. Controlled Multi-Host Rollout Sequence

For production-impacting configs, never roll out to all hosts immediately just because `validate` is present.

Recommended sequence:

1. **Select exact hosts:** inspect `ansible-inventory --graph` and `ansible-playbook --list-hosts`; separate staging from production.
2. **Validate inputs:** use `assert` for critical variables like hostname, port, backend, and path/certificate lists.
3. **Test in lab/staging:** run the validator manually on a similar candidate to confirm exit codes and include paths.
4. **Run Ansible syntax/check/diff:** review predicted differences without treating check mode as sole proof.
5. **Apply for real on one host:** `--limit web01`, enable `backup: true`, verify changes and health checks.
6. **Expand carefully:** for batched rollouts, use `serial` with handlers; evaluate `forks` concurrency and load tolerance.
7. **Observe and recover:** record validation results, backup paths if any, and prepare a revert procedure; use post-reload app metrics to decide whether to proceed.

Sample preparation commands:

```bash
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini deploy-config.yml --syntax-check
ansible-playbook -i inventory.ini deploy-config.yml --list-hosts
ansible-playbook -i inventory.ini deploy-config.yml --check --diff --limit web01
ansible-playbook -i inventory.ini deploy-config.yml --limit web01
```

Use `--diff` cautiously when configs contain secrets: diffs can push file contents into logs/CI. Configure `diff: false` on sensitive tasks and govern `no_log` by policy.

## 10. Limitations of validate and Cases Requiring Custom Design

`validate` is valuable but not a silver bullet:

- **Checks only what the validator knows:** a JSON parser does not verify whether a `port` is supported by the app, already bound, or permitted for the account.
- **Temporary path differs from destination:** validators may depend on filenames, include paths, permissions, or working directories; test in a post-deploy equivalent context.
- **Multiple coupled files:** when two templates must change together, per-file candidate validation does not form an atomic multi-file transaction. Stage the full configuration and test before switching over.
- **Does not guarantee reload success:** runtime state can cause a service to fail despite valid config syntax.
- **No automatic rollback:** `backup: true` only saves old copies; restoring requires an explicit verified step.
- **No substitute for authorization:** a validator will not stop you from targeting the wrong host via faulty inventory or `--limit`.
- **No built-in concurrency lock:** another pipeline could edit the same file after validation. Coordinate changes and write access.
- **Check commands can have side effects:** use only reviewed tools or scripts, preferring check-only modes rather than starting/restarting services inside a validator.

Examples needing extra steps: Nginx configs referencing undeployed certificates; HAProxy configs valid only with matching backends; database configs syntactically valid yet missing required users/extensions; sudoers policies syntactically valid yet overly permissive. Such checks go beyond single-file validation.

## 11. Troubleshooting Common Issues

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Module reports `validate must contain %s` | Command lacks placeholder | Insert `%s` at the candidate path argument position |
| `No such file or directory` running validator | Binary absent on host or at another path | Check installation and path on the managed node, not just controller |
| Validation fails despite valid-looking content | Validator reads includes/auxiliary files, needs privileges, or enforces custom schema | Run validator on an equivalent temp file in staging; inspect exit code and output |
| Used `|` / `&&` / `>` in validate and command failed | Module does not invoke command via a shell | Use a trusted wrapper script accepting `%s` |
| Destination file unchanged after task | Validator returned non-zero or content already matched | Distinguish `failed` from `ok`; inspect task result |
| Task uses `connection: local` and validates controller by mistake | Task is executing on localhost | Check `ansible_connection`, `delegate_to`, and host pattern |
| `visudo` reports error or permission denied | Broken sudoers fragment or improper permissions | Verify command, syntax, root privileges, and sudoers policy |
| `nginx -t -c %s` passes yet reload fails | Config depends on runtime, includes/certs, permissions, or daemon state | Test full integrated config, journal/logs, and health checks |
| Check mode cannot confirm production validator behavior | Module only simulates or lacks a real candidate | Test real apply in staging; do not rely on `--check` as final proof |
| Backup exists without rollback | Backup does not auto-restore | Define explicit restore procedure; verify restored content and permissions |
| Output/diff leaks secret information | File contains tokens/passwords | Restrict logs, use `no_log`/`diff: false` appropriately, use a secrets manager |
| Results differ between web01 and web02 | Differing validator versions, libraries, or auxiliary configs | Check versions and dependencies per host; standardize before rollout |

When errors are hard to pinpoint, test against **one authorized host**, raise verbosity moderately, inspect the validator's message, and confirm which host ran it. Never paste raw logs containing sensitive info into public issues.

## 12. Reinforcement Exercises

1. Create the lab directory and run `validate-json.yml` from Section 5. Explain why the invalid JSON task is marked `failed` while the destination file still holds `port: 8080`.
2. Change the JSON validator string to omit `%s`, observe the error, and explain the placeholder's role.
3. Replace valid JSON with invalid JSON in the first task (in lab only) and observe whether the module creates a new destination file.
4. Write a `template` task for an application configuration using Jinja2 and add `validate: "/usr/local/bin/check-app-conf %s"`. Describe the prerequisites on the managed node and how exit codes are checked.
5. Explain the differences between `ansible-playbook --syntax-check`, `--check`, `--diff`, and `validate`. For a stateful service, what extra checks are needed after reload?
6. For a sudoers fragment, explain why `visudo -cf %s` catches syntax errors yet does not prove the overall privilege policy is safe.
7. For an Nginx config referencing include files and certificates, propose a full staged test approach rather than relying on checking a single file.
8. With 50 production hosts, describe how to combine inventory, `--limit`, `serial`, `backup`, validators, and health checks to scale changes safely.
9. Point out the security issue with enabling `--diff` for a template containing passwords and state how to keep secrets out of logs.

**Completion criteria:** you can configure `validate` with `%s`, understand that validators run against candidates on the task execution host, prove broken configs do not overwrite active files, distinguish validation from check/diff/backup, and combine input validation, scoped rollouts, and runtime checks before multi-host deployment.

## References

- [Ansible — ansible.builtin.template](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/template_module.html): `validate`, `backup`, and `unsafe_writes` when rendering templates.
- [Ansible — ansible.builtin.copy](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/copy_module.html): copying content with validation commands.
- [Ansible — ansible.builtin.lineinfile](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/lineinfile_module.html): syntax checking when editing single lines.
- [Ansible — ansible.builtin.replace](https://docs.ansible.com/ansible/latest/collections/ansible/builtin/replace_module.html): validating candidate content on multi-line replacements.
- [Ansible — Check mode and diff mode](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_checkmode.html): simulation and diff preview mechanisms.
- [Ansible — Error handling and handlers](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_error_handling.html): consequences of task failures and handler handling.
- [Ansible — Protecting sensitive data with Vault](https://docs.ansible.com/ansible/latest/vault_guide/index.html): handling secrets in variable and template files.
