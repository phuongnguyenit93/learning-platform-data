# Triggering Handlers with notify When a Task Reports changed

In Ansible, a task can update a configuration file, install a package, or modify a resource on a target machine. After configuration changes, the associated service usually needs to reload or restart to pick up the new state. If you place a restart task immediately after the configuration task, the service may be restarted on every playbook run, even when the file did not change.

**Handlers** solve this problem. A task uses the **`notify`** keyword to notify a handler when that task reports **`changed`**. Ansible records the notification and executes the handler at the play's handler-processing point, typically after regular tasks finish. As a result, actions like reloading a service only occur when Ansible detects an actual change.

This lesson belongs to the **Handlers** chapter of the Ansible infrastructure configuration automation module. You will learn the relationship between `notify` and the `changed` state, how Ansible deduplicates multiple notifications, handler execution order, `listen`, `changed_when`, `flush_handlers`, and how to verify this behavior when deploying configuration across one or more machines.

## 1. What is a handler and how does it differ from a regular task?

A handler is a special task declared under the `handlers:` key of a play (or in valid handler locations of a role). A handler is invoked by the name or topic that another task notifies via `notify`.

Minimal example:

```yaml
---
- name: Configure web server
  hosts: web
  become: true

  tasks:
    - name: Update nginx configuration
      ansible.builtin.template:
        src: templates/nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        owner: root
        group: root
        mode: "0644"
      notify: Reload nginx

  handlers:
    - name: Reload nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

How to read this:

- The task `Update nginx configuration` uses the `template` module to render and deploy the file.
- If the module reports **`changed: true`**, Ansible adds the `Reload nginx` handler to that host's execution queue.
- If the destination file already matches the new content, the module usually reports `changed: false`, so the handler is not triggered.
- The handler runs during the handler phase of the play, after the regular task group, unless execution calls `meta: flush_handlers` to run early.

Diagram:

```text
Task template/copy
       |
       v
Did the module report changed?
       |
   +---+---+
   |       |
  No      Yes
   |       |
   v       v
Do not   notify handler
notify       |
             v
       Ansible records
       handler for host
             |
             v
     Reach handler phase
             |
             v
        Reload service
```

Key takeaway: **`notify` does not mean running the handler immediately at that task line**. It registers a request to process the handler at the appropriate time.

## 2. Trigger condition: the task must report changed

### 2.1. changed is the signal for notify

A task notifies a handler only when Ansible evaluates that task as having made a change. With state-managing modules such as `copy`, `template`, and `file`, the module usually compares the current state against the desired state.

Example:

```yaml
tasks:
  - name: Ensure application directory exists
    ansible.builtin.file:
      path: /opt/demo-api
      state: directory
      owner: root
      group: root
      mode: "0755"
    become: true
    notify: Restart demo-api
```

If the directory does not exist or attributes need updating, the task can report `changed` and notify. If the directory is already in the desired state, the task usually reports `ok` with `changed: false`; the handler does not run.

In real operational scenarios, changing directory permissions can affect the application. Choose the path and owner/group according to policy before applying.

### 2.2. When a task reports ok, the handler does not run

The following example uses `debug`, a task that does not change state:

```yaml
tasks:
  - name: Print application info
    ansible.builtin.debug:
      msg: "Demo application"
    notify: Restart demo-api

handlers:
  - name: Restart demo-api
    ansible.builtin.service:
      name: demo-api
      state: restarted
```

The `debug` task usually reports `ok` and `changed: false`; therefore, the handler is not invoked by this task alone. Writing `notify` does not automatically turn a task into `changed`.

### 2.3. One task can notify multiple handlers

You can notify multiple handlers from a single task:

```yaml
tasks:
  - name: Update proxy configuration
    ansible.builtin.template:
      src: templates/proxy.conf.j2
      dest: /etc/demo-proxy/proxy.conf
      mode: "0644"
    notify:
      - Validate proxy configuration
      - Reload demo-proxy
```

If the task reports `changed`, both handlers are flagged to run for that host. Handler execution order is normally based on the **declaration order in the handlers list**, not the order of names in the `notify` list. Therefore, if the validate handler must run before reload, declare them in that order under `handlers:` and verify the execution flow.

### 2.4. Multiple tasks notifying the same handler run it only once

Suppose two configuration files both notify `Reload nginx`:

```yaml
tasks:
  - name: Update nginx.conf
    ansible.builtin.template:
      src: templates/nginx.conf.j2
      dest: /etc/nginx/nginx.conf
    notify: Reload nginx

  - name: Update mime.types
    ansible.builtin.copy:
      src: files/mime.types
      dest: /etc/nginx/mime.types
    notify: Reload nginx
```

If both tasks report `changed`, Ansible typically **deduplicates the notifications** and runs the `Reload nginx` handler once during that host's next handler phase. This avoids reloading the service twice just because two related files changed in the same run.

Notification deduplication is **per host**. When a play targets multiple hosts, each host tracks its own notify state and handler execution; a host with changed files can run the handler, while another host with no changes does not.

## 3. When and in what order do handlers run?

### 3.1. Running at the end of a regular task section

Normally, handlers run after Ansible completes the regular tasks in a play section. You do not place a handler like a regular task to call it directly at an arbitrary point.

Example:

```yaml
---
- name: Handler execution timing example
  hosts: web
  tasks:
    - name: Update file A
      ansible.builtin.copy:
        content: "A\n"
        dest: /tmp/a.conf
      notify: Reload demo

    - name: Update file B
      ansible.builtin.copy:
        content: "B\n"
        dest: /tmp/b.conf
      notify: Reload demo

    - name: Next regular task
      ansible.builtin.debug:
        msg: "This task normally runs before the handler"

  handlers:
    - name: Reload demo
      ansible.builtin.debug:
        msg: "Handler runs after regular tasks"
```

When file A or B changes, the handler is queued. The regular `debug` task still runs before the handler is processed. Do not assume the handler has already run right after the first task.

### 3.2. Handler order follows declaration order

If a task notifies two handlers, Ansible runs the handlers in the order they appear in the loaded handler list for the play, not in the order listed under `notify`.

```yaml
handlers:
  - name: Validate service configuration
    ansible.builtin.command:
      argv: ["/usr/sbin/nginx", "-t"]
    changed_when: false

  - name: Reload nginx
    ansible.builtin.service:
      name: nginx
      state: reloaded
```

This declaration places the validation step before the reload step. However, the validation command must match the specific system and configuration files. If validation fails, clarify whether subsequent handlers should run according to your error flow and force-handlers policy; do not use a validate handler as a rollback mechanism.

### 3.3. Handlers can be triggered again across different sections

A play can contain multiple task sections such as `pre_tasks`, `roles`, `tasks`, and `post_tasks`. Notified handlers are processed at the appropriate flush boundaries between these sections. If you need to explicitly run already-notified handlers at a specific point, use `ansible.builtin.meta: flush_handlers` (see section 8).

## 4. Naming handlers and using FQCN consistently

The handler name referenced in `notify` must match the handler's `name`, unless you use a `listen` topic.

```yaml
tasks:
  - name: Create nginx file
    ansible.builtin.template:
      src: templates/nginx.conf.j2
      dest: /etc/nginx/nginx.conf
    notify: Reload nginx

handlers:
  - name: Reload nginx
    ansible.builtin.service:
      name: nginx
      state: reloaded
```

Notes:

- A handler's name is a playbook label, not a module name.
- Handler modules should use FQCN, such as `ansible.builtin.service` or `ansible.builtin.systemd_service`.
- Write handler names consistently to avoid typos or whitespace mismatches.
- Do not declare multiple handlers with the same name across different sources and rely on loading order. Handler names in a play should be clear and unique by design.
- If a handler lives inside a role, referencing it can be affected by role scope and loading order; use `listen` to create a clean event interface when needed.

### 4.1. Using listen to create notification topics

A handler can subscribe to a topic using `listen`:

```yaml
tasks:
  - name: Update web configuration
    ansible.builtin.template:
      src: templates/web.conf.j2
      dest: /etc/nginx/conf.d/web.conf
    notify: web configuration changed

handlers:
  - name: Reload nginx after configuration update
    ansible.builtin.service:
      name: nginx
      state: reloaded
    listen: web configuration changed
```

`notify` sends a notification to the `web configuration changed` topic; any handler with `listen` set to that topic is triggered. This decouples **event names** from **action names**. Multiple handlers can listen to the same topic, such as reloading Nginx and refreshing a related cache.

### 4.2. Multiple handlers can listen to the same topic

```yaml
handlers:
  - name: Reload nginx
    ansible.builtin.service:
      name: nginx
      state: reloaded
    listen: web stack changed

  - name: Reload sidecar agent
    ansible.builtin.service:
      name: web-sidecar
      state: restarted
    listen: web stack changed
```

When a task notifies `web stack changed`, both handlers can be triggered. Execution sequence still follows the loaded/declared handler order. Ensure that handlers sharing a topic genuinely need to run in the same situation; if an action is unrelated, use a separate topic to avoid unintended restarts.

## 5. Using changed_when properly with command and shell

Not every module knows accurately whether it modified the system. The `ansible.builtin.command` and `ansible.builtin.shell` modules typically report `changed` whenever the command executes successfully, even for read-only commands.

### 5.1. changed_when: false for read-only operations

```yaml
tasks:
  - name: Check nginx version
    ansible.builtin.command:
      argv: [nginx, -v]
    register: nginx_version
    changed_when: false

  - name: Report result
    ansible.builtin.debug:
      var: nginx_version.stderr
```

The `nginx -v` command only reads the version; `changed_when: false` tells Ansible that the task did not change state. This is especially important if the task has `notify`: without controlling the changed status, the handler could be triggered simply because the command ran.

### 5.2. Conditional changed_when based on results

A specialized command may modify data and should report `changed` only when output/return code indicates a modification. Example:

```yaml
- name: Run metadata update tool
  ansible.builtin.command:
    argv:
      - /usr/local/bin/update-metadata
      - --report-status
  register: update_result
  changed_when: "'UPDATED' in update_result.stdout"
  notify: Reload application
```

The task only notifies when the `changed_when` condition evaluates to true. The string `UPDATED` here is an **assumed output convention of the tool**; replace it with a condition based on the actual, reliable output of your program.

If the tool returns a non-zero exit code when no change occurred, define `failed_when` appropriately instead of accidentally treating that status as a failure or a change. Do not force a task to always report `changed: true` just to make a handler run.

### 5.3. Do not abuse changed_when to hide real changes

`changed_when: false` tells Ansible not to record the task as changed under your rule, so any handler attached to that task will not be notified. If a command genuinely modifies files or system state, setting `changed_when: false` can prevent required handlers from running.

Choose dedicated state-managing modules like `copy`, `template`, `file`, `package`, or `service` whenever possible. When using commands, build well-grounded `changed_when` and `failed_when` conditions.

## 6. How changed, failed, and skipped affect notify

`notify` depends on the task result status:

| Task status | Is handler notified? | Reason |
| --- | --- | --- |
| `changed: true` and task succeeds | Yes | Task reported a state change |
| `changed: false` / `ok` | No | No change recorded |
| `skipped` | No | Task did not execute the change |
| `failed` | Normally no new notification from the failed task | Task did not complete successfully in the normal flow |
| `unreachable` | No successful module result to notify | Ansible could not execute the task on the host |

One successful task may notify a handler and a later task may fail. When an error occurs on a host, previously notified handlers **do not run by default** on that host. This is critical because configuration files might already be updated while the service has not reloaded yet.

There is a `force_handlers` option at the play level or in corresponding Ansible configuration to request that already-notified handlers still run even if another task fails (except when the host is unreachable or other execution blockers exist). Use this option only after understanding the consequences: a handler might reload a service even when a subsequent validation step failed.

Do not assume "a failed task clears all pending handlers" under every configuration; the `force_handlers` policy, unreachable state, and error flow all affect the outcome. Test the behavior in a lab before using it in deployment pipelines.

## 7. What happens when a handler is notified multiple times?

Ansible **deduplicates handler notifications** per host and per handler processing phase: even if multiple tasks notify the same handler, that handler runs only once at the corresponding processing point.

Example:

```yaml
tasks:
  - name: Update nginx.conf
    ansible.builtin.template:
      src: templates/nginx.conf.j2
      dest: /etc/nginx/nginx.conf
    notify: Reload nginx

  - name: Update upstream.conf
    ansible.builtin.template:
      src: templates/upstream.conf.j2
      dest: /etc/nginx/conf.d/upstream.conf
    notify: Reload nginx

  - name: Update mime.types
    ansible.builtin.copy:
      src: files/mime.types
      dest: /etc/nginx/mime.types
    notify: Reload nginx

handlers:
  - name: Reload nginx
    ansible.builtin.service:
      name: nginx
      state: reloaded
```

If all three files change in a single run on a host, the `Reload nginx` handler normally runs once at the end of the task section. This groups multiple changes to avoid unnecessary operations.

If you use `meta: flush_handlers` between task groups, a handler can run once, then be notified again by a later task that makes changes, and run again at the next flush or handler point. Therefore, "only once" applies **per notification processing cycle**, not once across the entire playbook lifetime regardless of flushes.

## 8. Explicitly running handlers with meta: flush_handlers

Sometimes you need a handler to run **before the next task** executes, such as reloading a new configuration before running a health check. In that case:

```yaml
tasks:
  - name: Update application configuration
    ansible.builtin.template:
      src: templates/app.conf.j2
      dest: /etc/demo-api/app.conf
    notify: Reload demo-api

  - name: Run notified handlers
    ansible.builtin.meta: flush_handlers

  - name: Check endpoint after reload
    ansible.builtin.uri:
      url: http://127.0.0.1:8080/health
      status_code: 200
```

`ansible.builtin.meta: flush_handlers` runs the handlers currently queued for the host at that moment. It does not unconditionally invoke every handler; only handlers that were notified and are still pending are processed.

Notes:

- If no task reported `changed`/notified, `flush_handlers` has no matching handlers to run.
- Handlers that ran during this flush can be notified again by later tasks that make changes.
- Handlers execute in the loaded handler order.
- If a handler fails, subsequent task flow is affected according to Ansible's error handling policy.
- Do not insert a flush after every task just to see log output; doing so can reload the service repeatedly and defeat notification deduplication.

**When to use:** when there is a clear boundary between a configuration change and a step that must immediately verify the post-change state. **When not to use:** merely to force a handler to run when no task actually changed or notified.

## 9. Notifying handlers across roles and reusing with listen

In larger projects, multiple roles may update components of the same stack. Instead of depending on internal handler names of another role, you can standardize on a topic via `listen`.

Example task in role `web_config`:

```yaml
- name: Update website configuration
  ansible.builtin.template:
    src: site.conf.j2
    dest: /etc/nginx/conf.d/site.conf
  notify: web stack changed
```

Handler in role `web_service`:

```yaml
handlers:
  - name: Reload web service
    ansible.builtin.service:
      name: nginx
      state: reloaded
    listen: web stack changed
```

The `web stack changed` topic acts as an event interface. The configuration-producing role does not need to tightly couple to the specific name `Reload web service`. If the system later switches from Nginx to another service, the topic can remain unchanged as long as the event contract holds.

However, understand role and handler loading order within a play; handlers are loaded from roles/imports/includes according to Ansible rules. Do not define two handlers with identical names and expect `notify` to intuitively pick the right one. Use descriptive names, dedicated topics, and verify behavior with a sample playbook.

## 10. Checking handlers in check mode and reading output

Run the playbook with:

```bash
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --list-hosts
ansible-playbook -i inventory.ini site.yml --limit web01 --check --diff
```

Meaning:

- `--syntax-check` catches many playbook syntax and structural errors.
- `--list-hosts` shows which hosts will be targeted.
- `--limit web01` narrows execution to a test host.
- `--check` requests a dry-run simulation where modules support it.
- `--diff` shows file differences when supported by the module and diff data is available.

In check mode, a module may predict `changed` even though the file was not actually written. Therefore, the notifying task may flag the handler in the simulation, **but that does not prove the handler will succeed in a real run**. Some tasks/handlers may be skipped or not fully simulated; check module documentation.

Do not use `--diff` to print files containing passwords, tokens, or private keys. For tasks handling secrets, configure `no_log: true` and manage sensitive data via Vault or a secret manager.

### 10.1. Reading per-host output

When a play runs across multiple hosts, notifications and handlers are tracked separately per host. Example:

```text
TASK [Update nginx configuration] ********
changed: [web01]
ok: [web02]

RUNNING HANDLER [Reload nginx] ********
changed: [web01]
```

How to read this:

- `web01` had a configuration change and notified the handler.
- `web02` did not change, so it did not notify.
- The handler ran on `web01`, not automatically on all hosts in the group.

If output shows `changed` on the configuration task without `RUNNING HANDLER`, check: does `notify` match the exact name/topic, is the handler loaded in the play, did a subsequent task or the host fail, was it skipped by a condition, and is `force_handlers` enabled?

## 11. Practice lab: reload only when the configuration file changes

The lab below uses `localhost` and a file in `/tmp` to observe the `notify` mechanism. It **does not require installing Nginx or running system services**: the handler is a `debug` task simulating a reload action so you can focus strictly on event behavior.

### 11.1. Lab structure

```text
ansible-handlers-lab/
├── inventory.ini
└── site.yml
```

File `inventory.ini`:

```ini
[lab]
localhost ansible_connection=local
```

### 11.2. Playbook site.yml

```yaml
---
- name: Demonstrate notify on changed
  hosts: lab
  gather_facts: false

  vars:
    app_message: "version-1"

  tasks:
    - name: Update demo configuration file
      ansible.builtin.copy:
        dest: /tmp/ansible-handler-demo.conf
        content: |
          app_message={{ app_message }}
        mode: "0644"
      notify: Simulate reload demo

    - name: Regular task running before handler
      ansible.builtin.debug:
        msg: "All configuration tasks completed"

  handlers:
    - name: Simulate reload demo
      ansible.builtin.debug:
        msg: "Handler triggered because configuration file changed"
```

The `debug` handler does not restart a real service; it helps clearly observe when the handler is invoked. The `copy` task writes a file on localhost in the temporary directory.

### 11.3. First run and second run

Run:

```bash
ansible --version
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml
```

On the first run, if the file does not yet exist or differs in content, the `copy` task usually reports `changed`, and then the `Simulate reload demo` handler runs.

Run the same playbook again:

```bash
ansible-playbook -i inventory.ini site.yml
```

Because the file content is already correct, `copy` usually reports `ok` with `changed: false`; the handler does not appear in the output this time. This is the primary verification condition of the lab.

### 11.4. Testing an intentional change

Change:

```yaml
app_message: "version-1"
```

to:

```yaml
app_message: "version-2"
```

Re-run. The `copy` task will update the file and notify the handler; the simulated reload handler runs. Read the sequence: **copy task changed → handler executed**.

You can extend the lab by adding a second `copy` task with the same `notify: Simulate reload demo`. If both files change, the same handler still runs only once during the host's handler phase, unless you flush and then trigger a new notification.

### 11.5. Testing flush_handlers

Add immediately after the `copy` task:

```yaml
    - name: Run handler before verification task
      ansible.builtin.meta: flush_handlers
```

Then add another `debug` task to observe ordering. When the file reports `changed`, the handler runs at the flush point instead of waiting until the end of the regular tasks section. When the file is unchanged, no pending handler runs.

## 12. Common errors and diagnostics

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| File changed but handler did not run | Wrong notify/topic name, handler not loaded, or skipped | Compare exact name/topic, check handler placement and conditions |
| Handler runs on every run | Task always reports changed, e.g., command/shell without proper `changed_when` | Use an idempotent module or define a grounded `changed_when` |
| Handler runs multiple times after flush | New notification occurred after an earlier flush | Review flush points and subsequent tasks causing changes |
| Handler does not run after a task error | Host failed before handler phase and handlers are not forced by default | Investigate the error; consider `force_handlers` when safe and appropriate |
| One host runs handler, another does not | Only the first host had a changed task | This is per-host behavior; compare per-host output |
| Handler not found | Misspelled handler/topic name or handler not in play scope | Check that handler is loaded and use unique names/topics |
| Multiple handlers run in unexpected order | Confusing notify order with handler declaration order | Order `handlers` declarations in the required sequence |
| Using listen but handler does not run | Notify topic does not match `listen` or handler not loaded | Match exact topic string, check role/import/include |
| `changed_when: false` breaks reload | Task actually makes changes but is forced to report unchanged | Choose an idempotent module or write an accurate `changed_when` condition |
| Check mode predicts differently from real run | Module lacks full check mode support or task depends on missing state | Read module docs, test in lab, and verify after execution |
| File changed but service did not reload | Handler failed, was skipped, or flush point not reached | Inspect `RUNNING HANDLER`, service status, and logs |

### 12.1. Investigation sequence

```text
Did the configuration task run?
          |
          v
Did the task result have changed: true?
          |
          +-- No --> Check idempotence / changed_when
          |
          +-- Yes
              |
              v
         Is notify name/topic exact?
              |
              v
         Is the handler loaded?
              |
              v
         Did the host fail before the handler phase?
              |
              v
         Did the handler run and succeed?
              |
              v
         Did the service actually reload/restart?
```

Even after a handler reports success, verify the actual service state and logs. A `debug` handler only proves control flow; a `service` handler reporting `changed` does not by itself prove the application is healthy at the business layer.

## 13. Design conventions for projects and multi-host setups

- **One event, one meaning:** a topic like `web configuration changed` should represent a clear, meaningful operational change.
- **Separate handlers by action:** `Reload nginx`, `Restart worker`, `Refresh proxy map` make output easy to read.
- **Avoid unnecessary restarts:** use `state: started` to ensure a service is running; use handlers for change-driven reload/restart.
- **Validate configuration before triggering:** use the appropriate module's `validate` parameter or a separate check task that proves the configuration is valid.
- **Deduplicate multiple changes:** let multiple tasks notify the same handler when they share a single reload need.
- **Think per host:** one host reporting `changed` does not mean all hosts need the handler.
- **Control error flows:** understand the impact of `force_handlers`, `flush_handlers`, `serial`, and unreachable hosts before deploying.
- **Protect sensitive data:** handlers are not the place to print secrets; avoid debugging sensitive content and control logging.

In `serial` deployments, the play processes host groups in batches. Handlers are processed at the execution boundaries of each play/batch; do not assume every host in the entire inventory reloads in one single pass. Test actual behavior at small scale when changing deployment strategies.

## 14. Self-check exercises

**Q1.** A `copy` task reports `ok` and `changed: false`, even though it has `notify: Reload nginx`. Will the handler run?

**Answer:** No. The task did not report `changed`, so no new notification is generated.

**Q2.** Two tasks both notify `Reload nginx` and both report `changed` on one host. How many times does the handler normally run at the next processing point?

**Answer:** Once, because Ansible deduplicates handler notifications for that host within that phase.

**Q3.** If one task notifies two handlers, does execution order depend on the order of the two names in `notify` or on the `handlers:` list?

**Answer:** On the declaration/loading order in the handler list, not the order of names listed in `notify`.

**Q4.** How can `changed_when: false` affect `notify`?

**Answer:** It marks the task as unchanged; consequently, the handler attached to that task is not triggered from that result.

**Q5.** When should you use `meta: flush_handlers`?

**Answer:** When you need notified handlers to run before a subsequent task that depends on the handler's effect, such as reloading configuration and immediately running a health check.

**Q6.** What does `listen: web stack changed` mean?

**Answer:** The handler subscribes to a topic; tasks notifying that topic can trigger the handler without needing to know its internal name.

**Q7.** A configuration task reported `changed`, but a later task failed on the same host. Will the notified handler definitely run?

**Answer:** Not by default in many cases. You need to check the host status and `force_handlers` configuration; an unreachable host can still prevent handler execution.

## 15. Checklist before accepting handlers in a playbook

- [ ] Tasks notify handlers only when a change is recorded (`changed: true`).
- [ ] Appropriate state-managing modules are preferred over arbitrary shell/command calls.
- [ ] For `command`/`shell`, `changed_when` and `failed_when` accurately reflect the program's output contract.
- [ ] Handler names or `listen` topics match `notify` values exactly.
- [ ] Handlers are declared in the right play/role without colliding names.
- [ ] Handler declaration order is verified when multiple handlers must run sequentially.
- [ ] Multiple tasks notifying the same handler do not cause unnecessary repeated reloads/restarts.
- [ ] `flush_handlers` is used only at genuinely needed boundaries, avoiding breaking notification deduplication.
- [ ] Failures between tasks and the handler phase, as well as the impact of `force_handlers`, have been considered.
- [ ] Check mode/diff is used within module support limits; simulation is not treated as proof of real execution.
- [ ] Service state and logs are verified after handler execution.
- [ ] Secrets are never exposed in handler notifications, debug output, diffs, or logs.

**Remember:** Handlers turn the **task changed** event into a follow-up action such as reload or restart. Using `notify` properly, understanding per-host notification deduplication, ordering handlers intentionally, and controlling error flows ensure playbooks perform only necessary service actions, reduce disruption, and keep configuration consistent across machines.
