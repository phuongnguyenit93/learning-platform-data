# Diagnosing Tasks Always Reporting `changed` or Handlers Not Running

In an Ansible configuration-management playbook, two frustrating symptoms can arise from completely different causes:

- **A task always reports `changed`** even when the operator believes nothing in the configuration changed. Every run reports modifications, cluttering reports, causing unnecessary service restarts, and breaking proof of idempotence.
- **A handler does not run** even though the operator added `notify` to reload or restart an application. New files land on disk, yet the running process keeps old settings, resulting in "Ansible ran green while the service never updated."

This lesson belongs to the **Diagnostics** chapter of the Ansible infrastructure configuration management module. The focus is understanding **who decides `changed`, when Ansible emits a notification, and when handlers execute**, then tracing issues across inventory, Jinja2 variables, playbooks, roles, collections, and per-host results. We also apply re-runs, `--check`, `--diff`, `register`, and safe verification steps for consistent multi-machine operations.

After this lesson, you will know how to:

1. Distinguish **real changes**, **falsely reported changes**, and **legitimate changes caused by drift**.
2. Identify the task/host producing `changed` from run results and module metadata.
3. Adjust `command`, `shell`, templates, packages, and services to report changes only when appropriate.
4. Diagnose notifications that were never sent, never processed, or failed inside a handler.
5. Use `listen`, `meta: flush_handlers`, and `force_handlers` appropriately.
6. Test on `localhost` or staging before applying restart mechanisms in production.

## 1. Two Questions to Separate Before Fixing Anything

When a playbook shows unexpected change or handler behavior, first classify the symptom:

| Symptom | First Question | Direction to Inspect |
| --- | --- | --- |
| Task reports `changed` on every run | Is the module/task actually changing state or reporting it by default? | `register`, `changed_when`, `--diff`, input data |
| Template task reports `ok`, handler does not run | Was there a change to emit `notify`? | Template's `changed=false` result |
| Task reports `changed` yet handler does not run | Was the notification sent and did execution reach the flush point? | `notify`, `when`, errors, scope, handlers, flush |
| Handler runs yet service does not apply config | Did reload/restart succeed and is the service ready? | Service module, logs, service state, health check |
| Only some hosts misbehave | Do host vars, target state, or batch order differ? | Per-host recap, inventory, facts, `serial` |
| Check mode previews handler, real run skips it | Does check-mode `changed` prediction differ from reality? | Real run in lab/staging; compare outputs |

**Foundational rule:** a handler does not run merely because its name appears in YAML. A handler is queued when a task **actually executes, succeeds, reports `changed=true`**, and holds a valid `notify`. Whether that notification executes also depends on play execution flow and errors.

```mermaid
flowchart TD
    A["Task runs on a host"] --> B{"Did task execute?"}
    B -- "No: skipped" --> X["No notification from this task"]
    B -- "Yes" --> C{"Did task succeed?"}
    C -- "No" --> Y["Error handling; handler may be skipped"]
    C -- "Yes" --> D{"changed = true?"}
    D -- "No" --> X
    D -- "Yes" --> E{"Does it notify a handler/listen topic?"}
    E -- "No" --> Z["Task changed state without requesting handler"]
    E -- "Yes" --> F["Handler queued for this host"]
    F --> G["Flush handlers at processing point"]
    G --> H["Handler runs if conditions and host state permit"]
```

A task reporting `changed` without `notify` cannot trigger a handler on its own. Conversely, a task with `notify` that made no change will not emit a notification under normal rules.

## 2. Meaning of `ok`, `changed`, `failed`, and `skipped`

Ansible sends tasks to hosts and receives structured module results. A task may return fields such as:

```yaml
changed: true
failed: false
msg: "Configuration file updated"
```

This structure is illustrative; individual modules can also return `diff`, `stdout`, `stderr`, `rc`, `stat`, or module-specific fields.

| Result | Interpretation | Effect on Handlers |
| --- | --- | --- |
| `ok` / `changed: false` | Task succeeded, reported no change | Normally does not `notify` |
| `changed` / `changed: true` | Task succeeded and reported a change | If `notify` is set, handler is queued |
| `skipped` | Task did not run due to `when`, tags, or conditions | That task emits no notification |
| `failed` | Task failed | Do not assume notifications run; inspect error |
| `unreachable` | Controller could not reach host | Cannot expect handlers to execute on an unreachable host |

Example recap:

```text
PLAY RECAP *************************************************************
web-01 : ok=12 changed=3 unreachable=0 failed=0 skipped=2 rescued=0 ignored=0
web-02 : ok=12 changed=0 unreachable=0 failed=0 skipped=2 rescued=0 ignored=0
```

`changed=3` on `web-01` alone does not tell you **which tasks** changed. Inspect the individual tasks returning `changed` on that host. Never force `changed=0` just to make a recap look tidy: if a task genuinely writes files or restarts services, reporting fake `ok` can be even more dangerous.

## 3. Re-Running to Distinguish Drift from Redundant Changes

**Idempotence** means that once a host is in the desired state, re-running with the same configuration and inputs produces no additional changes. Useful verification steps:

1. Confirm target hosts with `--list-hosts`.
2. Check syntax and collection/role versions.
3. Run the first pass in lab/staging and note which tasks report `changed`.
4. Verify files, services, and endpoints actually match desired state.
5. Run a **second pass against the same host, inventory, variables, code, and dependencies**.
6. If the second pass still reports `changed`, trace each offending task.
7. If someone manually edited a file between runs, that is **drift**; Ansible fixing it on the next run can be completely legitimate.

Never compare two different hosts and conclude a playbook lacks idempotence. Likewise, do not compare two runs if the pipeline bumped artifact versions, tokens, timestamps, or inventory in between.

### Does `--check` Prove Idempotence?

Not completely. `--check` predicts changes based on module support. Some tasks are skipped, some command modules cannot predict outcomes accurately, and tasks marked `check_mode: false` still execute for real. The definitive test is **two real runs in an authorized test environment**, paired with post-run state checks.

## 4. Safe `localhost` Lab: Observing Handlers Properly

This example touches only a `sandbox` directory next to the playbook—no remote SSH, no `/etc` edits, no package installs, and no live service restarts.

Layout:

```text
diagnostics-lab/
├── site.yml
└── templates/
    └── demo.conf.j2
```

**`site.yml`**

```yaml
---
- name: Verify notifications on localhost
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    demo_dir: "{{ playbook_dir }}/sandbox"
    demo_port: 8080
    demo_log_level: info

  tasks:
    - name: Ensure demo directory exists
      ansible.builtin.file:
        path: "{{ demo_dir }}"
        state: directory
        mode: "0755"

    - name: Render demo configuration
      ansible.builtin.template:
        src: templates/demo.conf.j2
        dest: "{{ demo_dir }}/demo.conf"
        mode: "0644"
      register: render_result
      notify: demo configuration updated

    - name: Display template changed flag
      ansible.builtin.debug:
        msg: "Template changed={{ render_result.changed | default(false) }}"

    - name: Verify demo file exists
      ansible.builtin.stat:
        path: "{{ demo_dir }}/demo.conf"
      register: demo_file

    - name: Assert result
      ansible.builtin.assert:
        that:
          - demo_file.stat.exists
          - demo_file.stat.isreg

  handlers:
    - name: Announce configuration applied in lab
      ansible.builtin.debug:
        msg: "Handler ran because config content changed"
      listen: demo configuration updated
```

**`templates/demo.conf.j2`**

```jinja2
listen_port = {{ demo_port }}
log_level = {{ demo_log_level }}
```

Run from `diagnostics-lab/`:

```bash
ansible-playbook -i localhost, -c local site.yml --syntax-check
ansible-playbook -i localhost, -c local site.yml --diff
ansible-playbook -i localhost, -c local site.yml --diff
```

The trailing comma in `localhost,` tells Ansible to treat it as an inline host inventory rather than a filename. Because `site.yml` sets `connection: local`, the lab needs no remote SSH.

### Expected Observations

| Condition | `file` Task | `template` Task | Handler |
| --- | --- | --- | --- |
| First run, `sandbox` missing | `changed` | `changed` | Runs once at flush point |
| Second run, inputs unchanged | `ok` | `ok` | Does not run |
| Manually edit file in `sandbox`, re-run | `ok` | `changed` | Runs to reflect change |
| Intentionally change `demo_port` | `ok` | `changed` | Runs |

Here the handler merely runs `debug`, not a service restart. It tests **notification and handler scheduling** without disruption.

You can safely simulate drift in the lab:

```bash
printf 'listen_port = 9999\nlog_level = debug\n' > sandbox/demo.conf
ansible-playbook -i localhost, -c local site.yml --diff
ansible-playbook -i localhost, -c local site.yml --diff
```

The run after manual editing restores Jinja2 content and fires the handler. The following run sees no drift, reports no template change, and skips the handler. Never make similar manual edits on production files just to demonstrate the rule.

## 5. Cause 1: `command` and `shell` Report `changed` by Default

`ansible.builtin.command` and `ansible.builtin.shell` run arbitrary commands, so Ansible usually cannot infer whether a command modified state or only read data.

Example:

```yaml
- name: Read kernel version
  ansible.builtin.command: uname -r
  register: kernel_result
```

Even though `uname -r` is read-only, the task reports `changed` every run. If it carries `notify`, it will also fire handlers unnecessarily.

### Proper Fix for Read-Only Tasks

```yaml
- name: Read kernel version without marking changed
  ansible.builtin.command:
    argv:
      - uname
      - -r
  register: kernel_result
  changed_when: false
```

`changed_when: false` declares that the operation **made no state change**. Use it only when that statement is strictly true. Never put `changed_when: false` on a command that installs packages, edits files, or restarts services just to hide real changes.

### Use `creates` or `removes` for Specific Conditions

On a Linux lab host, for a task creating a marker only if absent:

```yaml
- name: Create marker after initial setup
  ansible.builtin.command:
    argv:
      - /usr/bin/touch
      - "{{ demo_dir }}/initialized.marker"
    creates: "{{ demo_dir }}/initialized.marker"
```

`creates` skips the command if that path already exists. This helps for one-time actions, though **marker existence does not prove all prior steps succeeded**. Whenever a dedicated state module exists—such as `file`, `package`, `lineinfile`, or `template`—prefer that module.

### Checking Exit Codes and Reporting `changed` Conditionally

A command with a documented exit-code contract can pair `register` with `changed_when` or `failed_when`. Example:

```yaml
- name: Check app config state with read-only command
  ansible.builtin.command:
    argv:
      - /usr/bin/test
      - -f
      - /etc/demo-app/config.yml
  register: config_check
  changed_when: false
  failed_when: config_check.rc not in [0, 1]
```

The command returns `0` when the file exists and `1` when absent. The task **avoids treating a missing file as an execution failure** and does not claim it fixed the file. If the file must be managed, add a dedicated state task. On real hosts paths may differ; this simply illustrates interpreting `rc`.

**Note:** `failed_when` and `changed_when` control how Ansible classifies results; they do not guarantee the external effects of the command.

## 6. Cause 2: Template File Changes on Every Run

`ansible.builtin.template` compares rendered bytes against the target file. If rendered bytes change every run, the task reports `changed` and fires notifications.

A common source of false changes is embedding the **current timestamp** via Jinja2:

```jinja2
service_name = demo-api
generated_at = {{ now().isoformat() }}
```

Every run produces a new `generated_at`, rewriting the file and triggering handlers to restart the service even though operational settings stayed identical.

### Use Stable Versioned Inputs

```yaml
# group_vars/web.yml
demo_release_version: '1.4.2'
demo_port: 8080
```

```jinja2
service_name = demo-api
release_version = {{ demo_release_version }}
listen_port = {{ demo_port }}
```

When `demo_release_version` and `demo_port` remain constant, the template stays unchanged. On a new release, `changed` is genuinely warranted.

Other frequent culprits:

- Generating a fresh UUID or random value on every run.
- Rendering an unsorted list returned in unstable order by an API or plugin.
- Inserting `ansible_date_time` or varying build timestamps into config files.
- `lookup` pulling data from a shifting external source.
- Real input changes from secret rotation.
- Another task or agent modifying the same file, causing **repeated drift**.
- Desired mode/owner/group being reverted by another system between runs.

**Important distinction:** if an external tool modifies the file between runs, `template` is **right** to report `changed`. The real problem is **two management tools fighting over one resource**, not non-idempotent templating.

### Debugging Templates Safely

For files **containing no secrets**, run `--diff`:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --limit web-lab-01 --diff
```

Read the `before/after` blocks to pinpoint which lines actually differ. Never save diffs containing passwords, tokens, or sensitive data. For secret templates, use `no_log: true` and check checksums/metadata per policy instead of printing file contents.

## 7. Cause 3: Service Always Restarts or Reloads

Compare service states carefully:

| State | Typical Semantics | Effect on Subsequent Runs |
| --- | --- | --- |
| `started` | Ensure service is running | Usually unchanged if already running |
| `stopped` | Ensure service is stopped | Usually unchanged if already stopped |
| `restarted` | Request restart whenever task runs | Restarts on **every run** |
| `reloaded` | Request reload whenever task runs | Reloads on **every run** |

Disruptive anti-pattern:

```yaml
- name: Wrong in periodic playbooks - always restarts
  ansible.builtin.service:
    name: demo-app
    state: restarted
```

Whenever the service exists and this task runs, it triggers a restart regardless of whether configs changed. Better pattern:

**`roles/demo_app/tasks/main.yml`**

```yaml
---
- name: Update demo app configuration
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
    state: started
    enabled: true
```

**`roles/demo_app/handlers/main.yml`**

```yaml
---
- name: Restart demo app
  ansible.builtin.service:
    name: demo-app
    state: restarted
```

This example assumes a real `demo-app` service on the lab host and proper privileges; **do not run verbatim on machines lacking that application**.

In production roles, handlers may use `reloaded` if the application supports safe configuration reloads. Never swap restart for reload without verifying the service supports reload and actually picks up the updated parameters.

## 8. Cause 4: Task Has `notify` Yet Never Reports `changed`

Consider:

```yaml
- name: Ensure config file is accurate
  ansible.builtin.template:
    src: app.conf.j2
    dest: /etc/demo-app/app.conf
  notify: Restart demo app
```

If the target file already matches, the module returns `changed: false`. No notification is emitted, so the handler **does not run**. This is **intended behavior**.

Before concluding the handler is broken, ask:

1. Did the source task execute, or was it `skipped`?
2. Did it report `changed: true` or `changed: false`?
3. Did `changed_when: false` or custom logic turn the result into `ok`?
4. Did the template input actually differ?
5. Should the action run even when the file did not change? If so, it belongs in a regular state task rather than a handler.

To ensure the service is running every pass without unneeded restarts, add a `service: state=started` task. **Never fake `changed` on a template** just to force a handler.

### Which Tasks Should Carry `notify`?

Attach `notify` to tasks that **actually modify configuration requiring a reload/restart**. Putting `notify` on a `debug` or read-only `command` that mistakenly reports `changed` will fire handlers for the wrong reason.

A looped task reports `changed` if one or more items change; handler notifications are deduplicated per host within a flush cycle, so there is no need to invoke handlers separately per item.

## 9. Cause 5: Misspelled Handler Name, Missing Handler, or Name Collisions

Ansible must locate either a handler matching the name referenced in `notify`, or a handler subscribed to that topic via `listen`.

Valid example:

```yaml
tasks:
  - name: Render app config
    ansible.builtin.template:
      src: app.conf.j2
      dest: /etc/demo-app/app.conf
    notify: app config changed

handlers:
  - name: Reload application configuration
    ansible.builtin.service:
      name: demo-app
      state: reloaded
    listen: app config changed
```

Here `notify: app config changed` **does not need to match the handler's display name** `Reload application configuration` because the handler subscribes via `listen`.

If no handler matches `app config changed` by name or `listen`, Ansible can raise a missing-handler error when the task actually notifies (depending on error settings). Never assume missing handlers fail silently; read task logs and error output.

### Avoiding Name Collisions Across Roles

In large playbooks, multiple roles may define handlers with generic names like `Restart nginx`. Handler names share play-level namespace; duplicate definitions can shadow or alter which handler resolves based on load order.

Best practices:

- Use scoped names like `web_frontend : restart service` or unique `listen` topics such as `web_frontend.config_changed`.
- Audit handlers across roles and role dependencies.
- Verify the handler is loaded within the play emitting the notification.
- For reusable roles, document the `listen` topics the role exposes.

Scoped topic example:

```yaml
notify: web_frontend.config_changed
```

And on the matching handler:

```yaml
listen: web_frontend.config_changed
```

This is an **arbitrary team-defined string**, not an Ansible keyword or module FQCN.

## 10. Cause 6: Handler Waiting for the Flush Point

A queued notification **does not mean the handler runs immediately after the notifying task**.

Normally Ansible flushes handlers at checkpoints after `pre_tasks`, the `roles/tasks` section, and `post_tasks` in a play. Handler execution order follows **the order handlers were defined/loaded**, not the order `notify` fired.

Example:

```yaml
- name: Render service config
  ansible.builtin.template:
    src: app.conf.j2
    dest: /etc/demo-app/app.conf
  notify: Restart demo app

- name: Check application immediately
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    status_code: 200
```

Within the same `tasks` block, the health check runs **before the restart handler**. If the health check depends on the service loading the new config, flush explicitly.

### Use `meta: flush_handlers` When Dependencies Require It

```yaml
- name: Render application config
  ansible.builtin.template:
    src: app.conf.j2
    dest: /etc/demo-app/app.conf
  notify: Restart demo app

- name: Execute notified handlers before health check
  ansible.builtin.meta: flush_handlers

- name: Check application after applying config
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    status_code: 200
    retries: 6
    delay: 3
  register: app_health
  until: app_health.status == 200
```

`flush_handlers` runs **only handlers already notified and pending**; it will not execute a handler if the source task returned `changed=false`.

If a later task notifies the same handler after the flush, Ansible queues it again for the next flush point. Avoid scattering `flush_handlers` everywhere to compensate for unclear ordering; structure plays cleanly and flush only where genuinely needed.

## 11. Cause 7: Failure Occurs Before Handlers Flush

Consider this sequence:

1. Template task updates a file and emits `notify`.
2. A subsequent task fails before the handler flush point.
3. The host is marked failed and pending handlers are skipped under default behavior.

Result: **the config file changed on disk, yet the service never restarted**—a half-applied state that must be caught.

### How Does `force_handlers` Help?

In a playbook you can set:

```yaml
---
- name: Configure app with error-time handler policy
  hosts: web
  become: true
  force_handlers: true

  tasks:
    - name: Render config
      ansible.builtin.template:
        src: app.conf.j2
        dest: /etc/demo-app/app.conf
      notify: Restart demo app

    - name: Another play step
      ansible.builtin.debug:
        msg: "Non-changing check step"

  handlers:
    - name: Restart demo app
      ansible.builtin.service:
        name: demo-app
        state: restarted
```

`force_handlers: true` tells Ansible to still run notified handlers on a host even after a task fails, where supported. **It does not guarantee handlers can run if the host goes unreachable**, does not restore connectivity, and does not fix the failing task.

Besides play-level `force_handlers`, there are the `--force-handlers` CLI flag and global config setting. Evaluate this as an operational policy: sometimes restarting is essential to apply a written file, while other times an incomplete change makes restarting riskier. Decide based on transaction design, task ordering, and rollback plans.

### When Not to Enable `force_handlers` Reflexively

- When only part of a multi-file change landed while required dependencies failed.
- When reloading/restarting could load an incomplete or invalid config.
- When schema/database migrations require compatibility checks before restarting.
- When changes risk disrupting critical services mid-failure.

In those cases, validate configs before writing, verify preconditions before notifying, roll out in batches, and place flush points intentionally. `force_handlers` is not a substitute for a safe rollout strategy.

## 12. Cause 8: `when`, Tags, `--start-at-task`, and Execution Scope

A handler may be defined properly yet receive no notification because the source task **was never selected to run**.

Example:

```yaml
- name: Update config on web group hosts
  ansible.builtin.template:
    src: app.conf.j2
    dest: /etc/demo-app/app.conf
  when: inventory_hostname in groups.get('web', [])
  notify: Restart demo app
```

If a host is outside group `web`, the task skips and never notifies. Likewise, with `--tags` or `--skip-tags`, the source task may be excluded. With `--start-at-task`, earlier tasks never run, so any notifications they would have raised never exist.

Verification steps:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --list-tasks

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --list-tags
```

`--list-tasks` and `--list-tags` help, yet cannot show every dynamically included task across all runtime conditions. Inspect actual run logs and `when` expressions.

### Multi-Host Diagnostics

If `web-01` notifies while `web-02` does not, compare:

- Each host's template `changed` result.
- `group_vars`/`host_vars` and variable precedence.
- Whether one host skipped via `when` or tags.
- Whether target files had identical content/owner/mode beforehand.
- Whether one host failed or went unreachable before flush.
- Whether `serial` or multiple batches separated execution timing.

Pending handlers are tracked **per host**. One host receiving a notification does not trigger handlers on the rest of the group.

## 13. Debugging with `register`, `assert`, and Safe Logging

Instead of cranking up global verbosity immediately, capture signals from the source task:

```yaml
- name: Render config
  ansible.builtin.template:
    src: app.conf.j2
    dest: /etc/demo-app/app.conf
    mode: "0644"
  register: template_result
  notify: Restart demo app

- name: Display safe template status
  ansible.builtin.debug:
    msg:
      host: "{{ inventory_hostname }}"
      changed: "{{ template_result.changed | default(false) }}"
      failed: "{{ template_result.failed | default(false) }}"
      skipped: "{{ template_result.skipped | default(false) }}"
```

This `debug` prints only status flags; avoid `debug: var=template_result` when tasks handle secrets, as the result object may include sensitive data.

To verify "the file must exist" without mutating state:

```yaml
- name: Inspect config file metadata
  ansible.builtin.stat:
    path: /etc/demo-app/app.conf
  register: app_conf_stat

- name: Confirm config file exists
  ansible.builtin.assert:
    that:
      - app_conf_stat.stat.exists
      - app_conf_stat.stat.isreg
    fail_msg: "Missing config file; inspect render task"
```

On Windows, use Windows modules such as `ansible.windows.win_stat` or `ansible.windows.win_template`. Never apply `/etc` paths and Linux modules mechanically to Windows hosts.

### Using Verbosity When Needed

On **a test host whose output contains no sensitive secrets**, increase detail:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --limit web-lab-01 -vv
```

Check task order, notifications, results, and errors. `-vv`, `-vvv`, and detailed callbacks can expose paths, commands, variables, and messages. Never turn on high verbosity in CI/production with unrestricted log uploads. Use `no_log` properly and protect secrets via Vault/secret managers.

## 14. Role of `changed_when`: Real Fix or Masking Bugs?

`changed_when` lets you define change criteria from task results:

```yaml
- name: Invoke external tool with documented exit codes
  ansible.builtin.command:
    argv:
      - /usr/local/bin/demo-configurator
      - --apply
  register: config_result
  changed_when: config_result.rc == 10
  failed_when: config_result.rc not in [0, 10]
```

**Example assumption:** the demo tool defines exit code `0` = unchanged, `10` = changes applied, anything else = error. That is not a universal Linux or Ansible convention. Use such expressions only when the real tool documents exact exit codes; otherwise you risk masking real failures.

If the task uses `notify`, the evaluated `changed` value determines whether a notification fires. Thus a broken `changed_when` directly causes "handler always runs" or "handler never runs."

**Dangerously wrong example:**

```yaml
- name: Do not do this - writes file while always reporting ok
  ansible.builtin.shell: "echo value > /etc/demo-app/app.conf"
  changed_when: false
  notify: Restart demo app
```

The command still rewrites the file, yet `changed=false` stops the handler from being notified. **Never fix idempotence by forcing every task to `ok`.** Switch to state-aware modules or compute `changed` from actual outcomes.

## 15. Handler Pattern for Roles Managing Multiple Config Files

An application may need a reload if **any one of several files** changes. Instead of creating separate restart handlers per file, point them to a shared `listen` topic.

**`roles/web_config/tasks/main.yml`**

```yaml
---
- name: Render primary config
  ansible.builtin.template:
    src: main.conf.j2
    dest: /etc/demo-app/main.conf
    mode: "0644"
  notify: web_config.changed

- name: Render endpoint config
  ansible.builtin.template:
    src: endpoints.conf.j2
    dest: /etc/demo-app/endpoints.conf
    mode: "0644"
  notify: web_config.changed
```

**`roles/web_config/handlers/main.yml`**

```yaml
---
- name: Reload demo application
  ansible.builtin.service:
    name: demo-app
    state: reloaded
  listen: web_config.changed
```

When both templates change on a host, the handler is **deduplicated and runs once during the flush cycle**. On a second run where neither file changes, the handler does not run.

**Practical prerequisites:** directories/files, service, and config syntax must be valid; the user needs permissions; and the app must support reload. In production, validate configs before firing handlers, because Ansible only knows bytes changed—not whether the application accepts them.

### Adding Syntax Validation Before Applying

With `template`'s `validate` option, you can validate the temporary file before replacing the target if the tool supports standalone file validation:

```yaml
- name: Render web config with validation
  ansible.builtin.template:
    src: nginx.conf.j2
    dest: /etc/nginx/nginx.conf
    mode: "0644"
    validate: "nginx -t -c %s"
  notify: Reload nginx
```

Exact validation commands depend on distro, binary path, and how Nginx validates full config trees. `%s` is where Ansible injects the temp file path. If validation requires include files only present at the final location, verify a suitable validation approach rather than assuming standalone temp validation always works.

Handler:

```yaml
- name: Reload nginx
  ansible.builtin.service:
    name: nginx
    state: reloaded
```

This example **can affect live services**. Use it only in approved environments with proper health checks. Validation reduces risk, yet does not guarantee every config change is business-safe.

## 16. How Windows and Non-Core Modules Differ

`changed`/`notify` semantics apply across Ansible, yet **individual modules decide how to report `changed`**.

Read-only command example on Windows:

```yaml
- name: Read PowerShell version
  ansible.windows.win_command: powershell.exe -NoProfile -Command "$PSVersionTable.PSVersion.ToString()"
  register: ps_version
  changed_when: false
```

With `ansible.windows.win_powershell`, scripts can set `$Ansible.Changed = $false` when guaranteed read-only. For Windows configuration, prefer state-aware modules like `ansible.windows.win_template` and `win_service` rather than running `win_shell` and getting default `changed`.

External collections can vary in versioning and change semantics. When a task suddenly changes behavior after upgrading a collection, compare **before/after versions, module docs, and job output**. Never blame Ansible Core generically for tasks belonging to external collections.

## 17. Diagnostic Workflow When a Handler Does Not Run

Walk through these questions sequentially instead of changing multiple settings at once:

```mermaid
flowchart TD
    A["Handler missing from logs"] --> B{"Did source task run?"}
    B -- "No" --> C["Check when, tags, limit, start-at-task"]
    B -- "Yes" --> D{"Did source task report changed?"}
    D -- "No" --> E["Often expected behavior; check diff/changed_when"]
    D -- "Yes" --> F{"Does notify match handler or listen topic?"}
    F -- "No" --> G["Fix name, topic, handler scope"]
    F -- "Yes" --> H{"Did play reach flush point?"}
    H -- "No" --> I["Check task order; use flush_handlers if needed"]
    H -- "Yes" --> J{"Did host fail or go unreachable?"}
    J -- "Yes" --> K["Check errors, force_handlers policy, connectivity"]
    J -- "No" --> L["Check handler when, tags, module result, and health"]
```

### Specific Verification Questions

1. **Were the right hosts selected?** Check `--list-hosts`, `--limit`, inventory plugins, `serial`.
2. **Did the source task run?** Check `skipped`, `when`, tags, and variable conditions.
3. **Did the source task actually change?** Check `register.changed` and safe diffs.
4. **Did notification name/topic match?** Check `notify` vs `handlers[].name/listen`.
5. **Was the handler loaded?** Check play handlers, roles, and duplicate definitions.
6. **Was the flush point reached?** If health checks need the reload first, consider `meta: flush_handlers`.
7. **Did a failure happen mid-play?** Check failed/unreachable tasks and `force_handlers` policy.
8. **Did the handler itself succeed?** It may have run and failed, or been skipped by `when`.
9. **Did the service pick up the change?** Inspect logs, config syntax, and health—not just `changed`.
10. **Are there dynamic dependencies?** Inspect Git/collection revisions, `group_vars`, Vault, and competing tasks touching the same file.

If the handler genuinely received no notification, fix the **source task** or `notify`. If notified yet not flushed in time, fix **execution order**. If the handler ran yet the app stayed broken, focus on **the service and post-checks**. Avoid triggering handlers with fake changes without understanding the root cause.

## 18. Diagnosing in CI/CD and Multi-Host Environments

CI usually retains a record with commit SHA, Ansible/collection versions, inventory, command, exit code, and `PLAY RECAP`. For handler issues, also capture **the notifying task and per-host `changed` status** rather than only totals.

Example pre-deployment checks in staging:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --list-hosts

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --syntax-check

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml \
  --limit web-lab-01 --check --diff
```

**Use `--diff` only when output contains no secrets.** Templates backed by Ansible Vault can still expose decrypted content during rendering. Set `no_log: true` on sensitive tasks and never upload logs/hostvars containing secrets.

When running for real in staging, execute two passes with identical inputs:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --limit web-lab-01

ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/configure-web.yml --limit web-lab-01
```

The second run should make no changes if state and inputs stayed constant. However, **any legitimate change fixing drift must still be reported accurately**, and handlers must run when affected config files truly change.

Across many hosts, `serial: 1` lets you verify one batch before expanding. Yet `serial` does not drain load balancers, ensure app readiness, or roll back failed handler restarts automatically. Those safeguards must be designed per service.

### Evidence to Retain Without Leaking Secrets

| Evidence | Diagnostic Value | Caution |
| --- | --- | --- |
| Commit and collection versions | Identifies code/module run | Review internal paths |
| Inventory source and limit | Identifies impacted hosts | Restrict access to internal host lists |
| Task name/host/changed/failed | Traces notification source | Do not store secret variables |
| Notified handlers and flush timing | Clarifies ordering and orchestration | Rely on authorized logs/events |
| Service health | Proves app is genuinely ready | Avoid saving responses with tokens |
| Non-sensitive file diffs | Shows config modifications | Never store secret diffs |
| Job exit code | Distinguishes job pass/fail | Never mask errors with `|| true` |

## 19. Common Failures and Remediations

| Symptom | Typical Cause | Remediation |
| --- | --- | --- |
| `command` reports changed every run | Module cannot know command is read-only | Use fact modules or `changed_when: false` if genuinely read-only |
| Task appends to file repeatedly | `shell` appends without checking state | Use `lineinfile`, `blockinfile`, or `template` |
| Template reports changed with unchanged vars | Timestamps/UUIDs, unstable ordering, drift | Stabilize inputs, normalize rendering, find competing writers |
| `service` restarts every run | `state: restarted` in main tasks | Move restart to handler; use `state: started` for baseline |
| Handler skips on second run | Template task reported `changed: false` | Usually expected behavior |
| Handler skips even though file differs | Source task skipped or `changed_when: false` | Check `when`, tags, and module result |
| Handler reported not found | Wrong `notify`/`listen` or handler unloaded | Fix topic, scope, and handler name |
| Wrong handler runs | Duplicate handler names across roles | Scope topics/names uniquely; audit load order |
| Handler has not run before health check | Flush point not reached yet | Add `meta: flush_handlers` where dependency exists |
| Pending handler dropped after failure | Downstream task failed prior to flush | Inspect failure and evaluate `force_handlers` |
| Handler cannot execute | Host unreachable or handler itself failed | Check SSH/WinRM, logs, and service |
| `--check` differs from real run | Module simulation predicts differently | Validate with real runs in staging |
| One host restarts, another does not | Different files, vars, groups, or drift | Inspect results per host |
| Handler runs yet app stays unhealthy | Reload ineffective or service error | Check syntax, state, event logs, and health |
| Recap `changed=0` even though command edited file | Misapplied `changed_when: false` | Remove fake flag; switch to state module |
| CI log lacks notifying task | Only recap or minimal callback saved | Capture controlled event/task metadata |

## 20. Hands-On Exercises

**Exercise 1 — Verify Basic Notifications.** Build the lab from Section 4 and run two passes. Record `changed` task count, `render_result.changed`, and how many times handler `Announce configuration applied in lab` ran in each pass. Explain the difference.

**Exercise 2 — Drift and Convergence.** Edit `sandbox/demo.conf` so its port differs from the template, re-run, and then run once more. Distinguish legitimate drift remediation from redundant repeated changes.

**Exercise 3 — Read-Only `command`.** Add a `uname -r` task on a Linux controller. Observe `changed`, then add `changed_when: false`. Explain why you must not do this on file-writing tasks.

**Exercise 4 — Timestamp in Template.** Add `generated_at = {{ now().isoformat() }}` to the template; run twice and watch the handler. Replace it with a stable version variable and re-test.

**Exercise 5 — Wrong Notification Name.** Change `notify` to a non-existent name in the lab, align it with `listen`, and observe the error vs handler execution when the file changes.

**Exercise 6 — Flush Ordering.** Place a `debug` task immediately after the template and before `meta: flush_handlers`. Observe the ordering difference between regular tasks and handlers, and explain why a health check could run too early.

**Exercise 7 — Handlers and Mid-Play Failures.** In a lab with a suitable mock service, add a failing task after the template and before the flush point. Compare default behavior against `force_handlers: true`, and explain why neither guarantees handlers run on an unreachable host.

**Exercise 8 — Two Files, One Handler.** Build a role with two templates both notifying the same `listen` topic. Change both files in one run and verify the handler runs only once per host in that flush cycle.

**Exercise 9 — Multi-Host.** Using two authorized staging VMs, run the playbook with `serial: 1` and record per-host `changed`/handler status. Explain why a change on one host does not force the other host to restart.

**Exercise 10 — Log Safety.** Put a mock token in a lab template, identify risks from `--diff`, `debug`, and verbosity, and design a diagnostic record holding only task name/host/changed/health without exposing secret content.

### Self-Assessment Questions

1. Will a task with `notify` and `changed: false` trigger its handler?
2. Does `changed_when: false` stop a command from modifying the system?
3. When is `changed=1` completely valid even while testing idempotence?
4. Why can `state: restarted` in main tasks cause downtime on every run?
5. How does `listen` help when handler names and notification topics differ?
6. Do handlers execute in notification order or handler definition order?
7. Does `meta: flush_handlers` force handlers to run if no notification was queued?
8. Can `force_handlers` recover an unreachable host?
9. Why does putting the current timestamp inside a template usually keep firing handlers?
10. Why can `--check` not replace two real runs in a lab?
11. If a handler ran yet the endpoint returns 500, what should you inspect next?
12. Why read per-host results when an inventory has multiple groups and `serial`?
13. When should you use `creates` instead of `changed_when: false`?
14. Why should diffs containing secret files never be uploaded to CI artifacts?

## Key Takeaways

- **Handlers are notified only by tasks that actually execute, succeed, and report `changed=true`**. Having `notify` in YAML alone is not enough.
- **Tasks always reporting `changed`** usually stem from command modules, unconditional service restarts, volatile template data, or external drift; fix the real cause rather than faking the status.
- **A handler not running** may be intended when nothing changed, or stem from skipped tasks, mismatched `notify`, pre-flush execution, mid-play failures, or unreachable hosts.
- **`listen` organizes topics**, `meta: flush_handlers` controls apply timing, and `force_handlers` handles notifications after certain task failures without replacing connectivity recovery.
- **Diagnose on the same host with fixed inputs**, using `register`, safe `--diff`, per-host recaps, and file/service/health postconditions to separate false changes from deployment failures.
- **Never force all `changed` flags to false or log secrets**: honest reporting combined with staging tests keeps Ansible operations consistent and safe.
