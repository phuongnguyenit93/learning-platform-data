# Using meta: flush_handlers When Configuration Must Be Applied Early

## 1. When do you need to flush handlers early?

Ansible handlers are special tasks typically invoked when another task reports **changed** and sends a notification via `notify`. This mechanism is very useful for operations that only need to run when configuration changes, such as reloading a service after writing a file or restarting a daemon after installing a plugin.

In the normal flow, handlers are processed by Ansible at play checkpoints, after their corresponding task sections. Therefore, a task that just modified configuration can finish while the service has not reloaded yet. If subsequent tasks need to use the new configuration immediately within the same play, you can place:

```yaml
- name: Apply notified handlers right here
  ansible.builtin.meta: flush_handlers
```

`ansible.builtin.meta: flush_handlers` instructs Ansible to run **the currently pending notified handlers** at this position. It is an intentional synchronization point between "configuration written" and "service has processed configuration". For example: update Nginx configuration file → flush handler to reload Nginx → call health endpoint to verify → continue deployment steps that depend on the new configuration.

After this lesson, learners will be able to:

- Explain why handlers do not run immediately after the task sending `notify`.
- Distinguish automatic handler checkpoints from manual checkpoints using `meta: flush_handlers`.
- Place flushes at the right position in a task sequence and predict which handlers will run.
- Understand notification deduplication, handler ordering, multiple flushes, and interaction with `serial`.
- Safely handle task failures, skipped handlers, or when `force_handlers` is needed.
- Design playbooks with post-reload/restart verification while avoiding overly frequent flushes.

**Principle:** flush only when a subsequent step genuinely needs the service to have applied the new configuration. Flushing too early or too often can cause multiple service reloads/restarts, increasing deployment duration and creating extra disruption points.

## 2. How Ansible receives notify and queues handlers

### 2.1. Handlers are notified only when a task reports changed

Example:

```yaml
---
- name: Update service configuration
  hosts: app
  become: true
  tasks:
    - name: Write application configuration
      ansible.builtin.template:
        src: templates/app.conf.j2
        dest: /etc/example-app/app.conf
        owner: root
        group: root
        mode: "0640"
      notify: Reload example app

  handlers:
    - name: Reload example app
      ansible.builtin.service:
        name: example-app
        state: reloaded
```

When the template creates or modifies managed content/metadata, the task reports `changed` and sends a notification. Ansible puts the corresponding handler into the queue. If the file is already in the desired state and the task reports `ok`, the handler is not notified and will not run merely because it is declared in `handlers`.

One handler can receive notifications from multiple tasks:

```yaml
tasks:
  - name: Update main configuration file
    ansible.builtin.template:
      src: templates/app.conf.j2
      dest: /etc/example-app/app.conf
    notify: Restart example app

  - name: Update module list
    ansible.builtin.copy:
      src: files/modules.list
      dest: /etc/example-app/modules.list
    notify: Restart example app
```

If both tasks report `changed` before the same handler processing pass, the `Restart example app` handler normally runs **once on that host during that checkpoint**. This deduplicates multiple changes that require the same configuration-apply action.

### 2.2. Execution flow

```mermaid
flowchart TD
    A["Task modifying resource"]
    B{"Did task report changed?"}
    C["Do not notify"]
    D["Queue handler for host"]
    E["Continue regular tasks"]
    F{"Reached handler checkpoint?"}
    G["Pending handlers execute"]
    H["Service reloads/restarts or applies action"]
    I["Continue next section of play"]
    A --> B
    B -- "No" --> C --> E
    B -- "Yes" --> D --> E
    E --> F
    F -- "Not yet, unless early flush" --> E
    F -- "Yes" --> G --> H --> I
```

Handler queues are managed per host. If `web01` changes a file while `web02` does not, only `web01` has a notified handler. This matters when a play runs on multiple hosts: not all hosts necessarily reload the service at the same time.

## 3. Automatic handler checkpoints in a play

In a standard play, Ansible processes handlers at these main points:

1. After all `pre_tasks` finish.
2. After the `roles` and `tasks` sections finish.
3. After `post_tasks` finish.

These sections create checkpoints so handlers notified during each stage can run before the play moves on. Handlers can also be processed earlier wherever `meta: flush_handlers` appears.

Valid structure example:

```yaml
---
- name: Phases within a play
  hosts: app
  gather_facts: false
  pre_tasks:
    - name: Check input preconditions
      ansible.builtin.debug:
        msg: "pre_tasks"
  tasks:
    - name: Update file managed by Ansible
      ansible.builtin.copy:
        content: "setting=true\n"
        dest: /tmp/example-app-setting.conf
      notify: Apply example app configuration
  post_tasks:
    - name: Verify post-task stage
      ansible.builtin.debug:
        msg: "post_tasks"
  handlers:
    - name: Apply example app configuration
      ansible.builtin.debug:
        msg: "Handler processed at checkpoint"
```

In this valid example, the task in `tasks` notifies the handler. The handler will be processed at the checkpoint after the `roles`/`tasks` section, before `post_tasks` runs; afterward, Ansible has another checkpoint after `post_tasks` if new handlers were notified during that stage. Understanding checkpoints helps determine whether a manual flush is actually needed.

## 4. What does `meta: flush_handlers` do?

### 4.1. Runs pending handlers right at the meta task position

```yaml
tasks:
  - name: Write proxy configuration file
    ansible.builtin.template:
      src: templates/proxy.conf.j2
      dest: /etc/nginx/conf.d/proxy.conf
    notify: Reload Nginx

  - name: Run handler right after configuration update
    ansible.builtin.meta: flush_handlers

  - name: Check endpoint after reload
    ansible.builtin.uri:
      url: http://127.0.0.1/health
      status_code: 200
```

If the template reports `changed`, `Reload Nginx` is queued. The meta task instructs Ansible to run the pending handler **before** running the HTTP check task. If the template made no changes, the queue is empty and flushing does not cause the handler to run.

`flush_handlers` is not a command to "run every declared handler". It processes only handlers that have already been notified and are waiting at that moment. A handler that was never notified will not run. There is also no need to call flush if no subsequent task depends on applying the changes immediately.

### 4.2. Flush is a queue checkpoint, not calling a single handler by name

```yaml
- name: Request processing of all pending handlers
  ansible.builtin.meta: flush_handlers
```

You do not pass a handler name to `flush_handlers`. If three handlers have been notified, Ansible processes all pending handlers in handler definition order, not in the order tasks sent notifications. Design handlers so they do not depend on an accidental ordering based on notify sequence.

If you only want one service reloaded early, place the flush point after the relevant task. However, if an earlier task already notified a handler for another service, **that handler is also in the queue and will run during the same flush**. Therefore, manage notify timing explicitly and do not treat flush as a mechanism to invoke a single specific handler.

### 4.3. After a flush, handlers can be notified again

A host can run the same handler multiple times in one play if the handler is notified, flushed, and then a new change notifies the handler again before the next checkpoint:

```yaml
tasks:
  - name: Update stage-one configuration
    ansible.builtin.copy:
      content: "stage=one\n"
      dest: /tmp/example-stage.conf
    notify: Apply stage

  - name: Apply stage one before check step
    ansible.builtin.meta: flush_handlers

  - name: Update stage-two content
    ansible.builtin.copy:
      content: "stage=two\n"
      dest: /tmp/example-stage.conf
    notify: Apply stage

  - name: Apply stage two
    ansible.builtin.meta: flush_handlers

handlers:
  - name: Apply stage
    ansible.builtin.debug:
      msg: "Applying notified change"
```

If both `copy` tasks report `changed`, the handler runs at both flushes. This is intentional when each stage must take effect before the next step starts. However, if reloading the service is expensive or disruptive, consider batching changes and flushing once.

## 5. Practical example: update config, flush early, then health check

Suppose an operations team owns an Nginx drop-in configuration file and needs to confirm the service works after changes. The check address is loopback to verify the service on each individual host, without exposing an endpoint to the Internet.

**Project structure:**

```text
ansible-project/
├── inventory.ini
├── site.yml
└── templates/
    └── app-proxy.conf.j2
```

**`templates/app-proxy.conf.j2`:**

```nginx
server {
    listen 8080;
    server_name _;

    location /health {
        default_type text/plain;
        return 200 "ready";
    }
}
```

**`site.yml`:**

```yaml
---
- name: Deploy Nginx configuration and verify before subsequent steps
  hosts: web
  become: true
  gather_facts: false
  serial: 1

  tasks:
    - name: Ensure drop-in directory exists
      ansible.builtin.file:
        path: /etc/nginx/conf.d
        state: directory
        owner: root
        group: root
        mode: "0755"

    - name: Render proxy configuration for current host
      ansible.builtin.template:
        src: templates/app-proxy.conf.j2
        dest: /etc/nginx/conf.d/app-proxy.conf
        owner: root
        group: root
        mode: "0644"
        backup: true
      notify: Reload Nginx

    - name: Apply notified changes before verification
      ansible.builtin.meta: flush_handlers

    - name: Check health endpoint after reload
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health
        method: GET
        status_code: 200
        return_content: true
      register: health_check
      retries: 5
      delay: 2
      until: health_check.status == 200

    - name: Assert response body
      ansible.builtin.assert:
        that:
          - health_check.content | trim == 'ready'

  handlers:
    - name: Reload Nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

Playbook assumptions:

- Managed nodes already have Nginx installed, the `nginx` service exists, and the `conf.d` layout is included by Nginx.
- Base Nginx configuration is valid; the new file does not conflict with another server block.
- Nginx is already running before the reload handler runs; `state: reloaded` assumes an active service.
- The host has directory write permissions, sudo privileges, and Ansible connectivity.

In a real environment, add an Nginx configuration validation step (`nginx -t`) **before the reload handler**, such as using `template`'s `validate` parameter with a command suited to the Nginx setup on the host. The health check should only run after the handler, because that is when the service has been asked to load the newly written file. `serial: 1` causes this example to process one host per batch; it does not update the entire fleet simultaneously.

### Playbook sequence

| Step | What happens | Consequence |
| --- | --- | --- |
| Create directory | `file` task ensures `conf.d` exists | If unchanged, no handler |
| Render template | New file is created or updated | Notifies `Reload Nginx` only if `changed` |
| Flush | Ansible processes pending handlers on the host | Nginx reloads before the next task runs |
| Health check | `uri` queries the local endpoint | Detects errors in the applied service/configuration |
| Assert | Checks response body | Ensures the endpoint not only returns status 200 but also the expected content |

If a second run makes no file changes, the handler is not notified and the flush does not reload Nginx. The health check still runs to verify the current service. This is idempotent handler usage: reapply configuration only when content changes, while still verifying health afterward.

## 6. Handler order and scope

### 6.1. Handler execution order is definition order

When multiple handlers are pending on the same host, Ansible runs them in the **order they are defined in the handlers list**, not the order of notifications. Example:

```yaml
handlers:
  - name: Validate dependent service
    ansible.builtin.command: /usr/local/bin/check-dependent-config
    changed_when: false

  - name: Restart dependent service
    ansible.builtin.service:
      name: dependent-service
      state: restarted
```

If both handlers are notified, the check handler runs before the restart handler due to definition position. Order the list according to dependencies if that design is safe. In many cases, validation should be a **regular task before the flush** so that if validation fails, the restart handler never runs.

### 6.2. One handler notified by multiple names via `listen`

You can group multiple notifications into one topic:

```yaml
tasks:
  - name: Update application file
    ansible.builtin.template:
      src: templates/app.conf.j2
      dest: /etc/example-app/app.conf
    notify: restart application stack

handlers:
  - name: Restart example app
    ansible.builtin.service:
      name: example-app
      state: restarted
    listen: restart application stack

  - name: Refresh application proxy
    ansible.builtin.service:
      name: example-proxy
      state: reloaded
    listen: restart application stack
```

`listen` lets multiple handlers subscribe to the same topic. When a task notifies the topic and reports `changed`, handlers listening to that topic are queued. A single flush can process both; execution order depends on definition position. Use clear topic names and avoid registering too many unrelated handlers under one shared topic.

### 6.3. Independent hosts, batches, and `serial`

Handlers are queued per host. When using `serial`, each batch has its own subset of hosts; handlers are processed at the checkpoints of the current batch before Ansible advances to the next batch. Example with `serial: 1`:

```text
Batch 1: web01
  update file -> notify -> flush/reload -> health check

Batch 2: web02
  update file -> notify -> flush/reload -> health check

Batch 3: web03
  update file -> notify -> flush/reload -> health check
```

Each host has its own results. If `web02` did not change its file, no reload runs on that host, even though `web01` just reloaded. Do not use handlers as a cluster-wide orchestrator; use proper orchestration/rolling deployment patterns when cross-machine synchronization or failover is required.

## 7. Failures before or after flush

### 7.1. Task fails before checkpoint

By default, if a host hits a failed task, subsequent tasks for that host do not run; previously notified handlers **may not be processed**. This matters when a playbook modifies a config file and then a check task fails before handlers are flushed: the file on disk may have changed while the service is still running the old configuration.

Example:

```yaml
tasks:
  - name: Write configuration file
    ansible.builtin.template:
      src: templates/app.conf.j2
      dest: /etc/example-app/app.conf
    notify: Restart example app

  - name: Check business condition
    ansible.builtin.command: /usr/local/bin/verify-upstream
    changed_when: false
```

If the check task fails, the host can stop before the default checkpoint. When your design must avoid leaving updated files on disk with a stale service, you should:

- Validate new content **before replacing the file** if the module supports it.
- Use a flush at the appropriate point right after prerequisite tasks succeed.
- Include health checks and a rollback plan if reload or post-deploy verification fails.

Do not flush before a mandatory validation step completes; flushing applies all pending handlers, which could cause the service to load invalid configuration.

### 7.2. `force_handlers` and its limits

You can instruct handlers to continue running even if a host had an earlier task failure using:

```yaml
- name: Play with policy to run handlers after task failure
  hosts: web
  force_handlers: true
  tasks:
    # tasks and handlers
```

`force_handlers` can be useful if a change was notified before another task failed and the handler still needs to run to bring the service to a consistent state. However, it **does not fix errors** and does not mean every handler always runs regardless of connectivity. If a host is unreachable, Ansible cannot execute handlers remotely on that host.

Enable forcing only when the handler is safe to run after an error. A task notifying "reload config" with unvalidated configuration can break the service further if forced handlers execute after a check failure. Prioritize task order and validation first.

### 7.3. Failure inside the handler itself

If a reload/restart handler fails, the host reports an error on the handler and subsequent tasks on that host normally do not continue. A health check after a flush only runs if the handler completes. Inspect handler output, service logs, and configuration, then perform a controlled rollback or fix.

Whether a handler runs at an automatic checkpoint or a manual flush, the nature of a handler failure is identical: **the configuration-apply command failed**. Never mask it with `ignore_errors` if the service is not actually healthy.

## 8. Design rules when using flush_handlers

| Do | Avoid |
| --- | --- |
| Flush after a group of related changes is complete and validated | Flushing after every line or file when changes can be coalesced |
| Place health checks immediately after flush when later steps depend on the refreshed service | Assuming a successful template task means the service has loaded the configuration |
| Ensure handlers are idempotent or safe to repeat | Restarting the service multiple times for the same batch of changes |
| Use clear, meaningful handler names/topics | Using an overly broad topic that causes a flush to affect unrelated services |
| Reason about handler queues per host and per batch | Assuming flushing on one host applies across the entire fleet |
| Validate before reload/restart whenever possible | Using `force_handlers` to bypass an unhandled validation error |
| Keep a single source of truth for configuration files | Letting another agent overwrite files after Ansible has flushed |

**A single flush can run multiple pending handlers** from various tasks, and a handler can run again at a later checkpoint if re-notified after an earlier flush. Treat a flush as a deliberate configuration-apply point, not an arbitrary service invocation statement.

## 9. Diagnosing and verifying handler flow

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Template task `changed` but handler does not run immediately | Waiting for default checkpoint or flush task not yet reached | Inspect task order and play checkpoints |
| Flush executes but no handler runs | No task reported `changed`/notified, or handler name/topic mismatch | Check task results, `notify`, handler name, `listen` |
| Handler runs twice | Re-notified after first flush or two independent checkpoints | Find notifying tasks, flush count, and per-task statuses |
| Handlers run in a different order than notify | Ansible executes in handler definition order | Order `handlers` in the required sequence |
| Task after flush still sees old service state | Handler failed to reload cleanly or service reads a different file | Inspect handler result, service logs, include paths |
| A host skips handlers after an error | Host became `failed` or `unreachable` before checkpoint | Check recap, task error, and consider `force_handlers` only when safe |
| Flush reloads an unrelated service | Another handler was already pending on that host | Audit all notifications prior to checkpoint; separate stages more cleanly |
| Handler not invoked due to bad dynamic handler name | Variable in handler name missing/different at load time | Use static names/topics and verify variables when Ansible loads handlers |

Commands to help observe behavior:

```bash
# Syntax check
ansible-playbook -i inventory.ini site.yml --syntax-check

# List tasks and handlers where shown
ansible-playbook -i inventory.ini site.yml --list-tasks

# Run limited to a test host to observe notify/handler
ansible-playbook -i inventory.ini site.yml --limit web01 -v

# Dry run first, where modules support check mode
ansible-playbook -i inventory.ini site.yml --limit web01 --check --diff
```

`--list-tasks` is helpful for inspecting structure but is no substitute for runtime; handlers may not appear like regular tasks in the expected execution order since they are triggered by notifications. `--check` can simulate task changes, though not all modules/service handlers support accurate prediction. Diffs can expose configuration content; protect logs and use `no_log`/`diff: false` when needed.

## 10. Self-check exercises

**Q1.** A template task reports `changed` and notifies `Reload app`. Why is the next task not guaranteed to run after the service has reloaded?

**Q2.** Write a meta task to run pending handlers right before a health check.

**Q3.** Two tasks notify the same handler before a flush. How many times does the handler normally run per host? What changes if a new notification happens after the flush?

**Q4.** Handlers H1 and H2 are both pending, but H2 was notified before H1. In what order does Ansible run them?

**Q5.** Why might `flush_handlers` run another handler that you did not intend to invoke at that spot?

**Q6.** When a task fails after notifying a handler, is the handler guaranteed to run? Which case does `force_handlers` address and which does it not?

**Q7.** Why validate configuration files before flushing instead of relying on a health check after reload?

**Q8.** In a play with `serial: 1` across three hosts, how is the handler queue processed across batches?

**Answer hints:** (1) Handlers are queued and run only at the next checkpoint or flush; subsequent tasks can run before them. (2) `ansible.builtin.meta: flush_handlers`. (3) Normally once per flush cycle on that host; if re-notified after the flush, it can run again at a later checkpoint. (4) Handler definition order. (5) Flush runs all notified and pending handlers on the host; it does not take a handler name. (6) By default a failed host may skip handlers; `force_handlers` requests running handlers after a task failure, but cannot run on unreachable hosts and can be dangerous if config is unvalidated. (7) Pre-validation prevents the service from loading bad config; a health check only detects the aftermath once already applied. (8) Each batch processes handlers at that batch's checkpoint before advancing; each host has its own queue.

## References

- [Ansible — Handlers: running operations on change](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_handlers.html)
- [Ansible — ansible.builtin.meta module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/meta_module.html)
- [Ansible — Playbook strategies and task execution](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_strategies.html)
- [Ansible — Error handling in playbooks](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_error_handling.html)
- [Ansible — Validating tasks with check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
